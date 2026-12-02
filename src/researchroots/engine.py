"""Read-only Stage 4 facade. Imports, but never alters, frozen Stage 3 algorithms."""
from datetime import date
import os
import hashlib
import json
from pathlib import Path
from .client import OpenAlexClient
from .models import parse_work,deduplicate,openalex_id,doi_id
from .graph import build_graph,analyze_graph
from .ranking import DEFAULT,rank_papers

ROOT=Path(os.environ.get("RESEARCHROOTS_ROOT",Path(__file__).resolve().parents[2]))


class ResearchEngine:
    def __init__(self,snapshot=None):
        cache=Path(snapshot or ROOT/"data/snapshots/mbrl_2026-12-02")
        client=OpenAlexClient(cache,offline=True,api_key="")
        papers=[]
        for raw in client.works("model-based reinforcement learning","mixed"):
            papers=deduplicate(papers+[parse_work(raw)])
            if len(papers)>=200:break
        self.papers={p.id:p for p in papers}
        self.aliases={a:p.id for p in papers for a in [p.id,p.doi,*p.aliases] if a}
        self.as_of=max(p["fetched_at"][:10] for p in client.provenance)
        self.graph=build_graph(papers)
        ranks,self.stats=analyze_graph(self.graph,papers,DEFAULT["pagerank_alpha"])
        self.established,self.emerging,self.components=rank_papers(papers,ranks,date.fromisoformat(self.as_of))
        self.provenance={"source":"genuine frozen Stage 3 OpenAlex snapshot","as_of_utc":self.as_of,
                         "offline":True,"network_requests":0,"paper_count":len(papers),
                         "snapshot_hashes":{p["cache_file"]:p["response_sha256"] for p in client.provenance},
                         "limitation":"200-paper topic sample; not global academic coverage or originality proof"}

    def resolve(self,identifier):
        normalized=openalex_id(identifier) or doi_id(identifier)
        if normalized not in self.aliases:raise ValueError("paper not found in frozen corpus; external reference metadata is unavailable")
        return self.papers[self.aliases[normalized]]

    def brief(self,p):
        return {"id":p.id,"title":p.title,"publication_date":p.publication_date,
                "citation_count":p.citation_count,"abstract_available":bool(p.abstract)}

    def search(self,query,limit):
        import re
        terms=set(re.findall(r"[a-z0-9]+",query.lower()))-{"the","a","an","of","in","for","and","find","papers","paper","on"}
        scored=[]
        for p in self.papers.values():
            text=(p.title or "")+" "+(p.abstract or "")
            tokens=set(re.findall(r"[a-z0-9]+",text.lower()))
            overlap=len(terms & tokens)
            if terms and overlap:scored.append((overlap/len(terms),p))
        scored.sort(key=lambda x:(-x[0],x[1].id))
        return [self.brief(p)|{"lexical_overlap":s} for s,p in scored[:limit]],len(scored)

    def details(self,p,max_chars=2400):
        return self.brief(p)|{"doi":p.doi,"authors":p.authors[:30],"authors_truncated":len(p.authors)>30,
                            "abstract":p.abstract[:max_chars] if p.abstract else None,
                            "abstract_truncated":bool(p.abstract and len(p.abstract)>max_chars),
                            "references_available":p.references_available,"reference_count":len(p.referenced_works),
                            "source_updated_date":p.source_updated_date}

    def envelope(self,items,total=None,**extra):
        return {"items":items,"total_available":len(items) if total is None else total,
                "truncated":total is not None and total>len(items),"provenance":self.provenance,**extra}
