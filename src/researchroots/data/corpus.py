"""A Corpus is the current paper set shared by the API, the agent and the MCP server.

It is built either from the frozen MBRL snapshot (offline, reproducible) or from a
live OpenAlex search, and always ranked with the unchanged formulas in `ranking`.
"""
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
from ..models import Paper, deduplicate, doi_id, openalex_id, parse_work
from ..ranking import analyze
from .openalex import SELECT, OpenAlexClient, RetrievalError

ROOT = Path(os.environ.get("RESEARCHROOTS_ROOT", Path(__file__).resolve().parents[3]))
SNAPSHOT_DIR = ROOT / "data/snapshots/mbrl_2026-12-02"
DEFAULT_TOPIC = "model-based reinforcement learning"
STOPWORDS = {"the", "a", "an", "of", "in", "for", "and", "find", "papers", "paper", "on"}


def collect(streams, max_papers):
    """Round-robin over raw OpenAlex work streams; de-duplicate until max_papers."""
    papers, streams = [], [iter(s) for s in streams]
    while streams and len(papers) < max_papers:
        for stream in streams[:]:
            try:
                raw = next(stream)
            except StopIteration:
                streams.remove(stream)
                continue
            papers = deduplicate(papers + [parse_work(raw)])
            if len(papers) >= max_papers:
                break
    return papers


class Corpus:
    def __init__(self, papers, topic, as_of, provenance, corpus_id=None):
        self.topic, self.as_of = topic, as_of
        self.papers = {p.id: p for p in papers}
        self.aliases = {a: p.id for p in papers for a in [p.id, p.doi, *p.aliases] if a}
        result = analyze(papers, date.fromisoformat(as_of))
        self.graph, self.stats = result["graph"], result["stats"]
        self.established, self.emerging = result["established"], result["emerging"]
        self.components = result["components"]
        self.provenance = provenance
        digest = hashlib.sha256(json.dumps([p.to_dict() for p in papers], sort_keys=True).encode()).hexdigest()
        self.id = corpus_id or digest[:16]

    # --- serialization: lets the MCP subprocess load exactly the same paper set ---
    def to_dict(self):
        return {"id": self.id, "topic": self.topic, "as_of": self.as_of, "provenance": self.provenance,
                "papers": [p.to_dict() for p in self.papers.values()]}

    def save(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), ensure_ascii=False), encoding="utf-8")
        return path

    # --- read helpers used by MCP tools and API routes ---
    def resolve(self, identifier):
        normalized = openalex_id(identifier) or doi_id(identifier)
        if normalized not in self.aliases:
            raise ValueError("paper not found in frozen corpus; external reference metadata is unavailable")
        return self.papers[self.aliases[normalized]]

    def brief(self, p):
        return {"id": p.id, "title": p.title, "publication_date": p.publication_date,
                "citation_count": p.citation_count, "abstract_available": bool(p.abstract)}

    def search(self, query, limit):
        terms = set(re.findall(r"[a-z0-9]+", query.lower())) - STOPWORDS
        scored = []
        for p in self.papers.values():
            tokens = set(re.findall(r"[a-z0-9]+", ((p.title or "") + " " + (p.abstract or "")).lower()))
            overlap = len(terms & tokens)
            if terms and overlap:
                scored.append((overlap / len(terms), p))
        scored.sort(key=lambda x: (-x[0], x[1].id))
        return [self.brief(p) | {"lexical_overlap": s} for s, p in scored[:limit]], len(scored)

    def details(self, p, max_chars=2400):
        return self.brief(p) | {"doi": p.doi, "authors": p.authors[:30], "authors_truncated": len(p.authors) > 30,
                                "abstract": p.abstract[:max_chars] if p.abstract else None,
                                "abstract_truncated": bool(p.abstract and len(p.abstract) > max_chars),
                                "references_available": p.references_available,
                                "reference_count": len(p.referenced_works),
                                "source_updated_date": p.source_updated_date}

    def envelope(self, items, total=None, **extra):
        return {"items": items, "total_available": len(items) if total is None else total,
                "truncated": total is not None and total > len(items), "provenance": self.provenance, **extra}


def load_snapshot(snapshot=None, max_papers=200):
    """The frozen 200-paper MBRL corpus; identical to the validated offline replay."""
    client = OpenAlexClient(Path(snapshot or SNAPSHOT_DIR), offline=True, api_key="")
    papers = collect([client.works(DEFAULT_TOPIC, "mixed")], max_papers)
    as_of = max(p["fetched_at"][:10] for p in client.provenance)
    provenance = {"source": "genuine frozen Stage 3 OpenAlex snapshot", "mode": "snapshot", "topic": DEFAULT_TOPIC,
                  "as_of_utc": as_of, "offline": True, "network_requests": 0, "paper_count": len(papers),
                  "snapshot_hashes": {p["cache_file"]: p["response_sha256"] for p in client.provenance},
                  "limitation": "200-paper topic sample; not global academic coverage or originality proof"}
    return Corpus(papers, DEFAULT_TOPIC, as_of, provenance, corpus_id="snapshot")


def paged_works(client, term, sort=None, per_page=100, max_pages=10):
    """Page-numbered OpenAlex results (works without an API key, unlike cursor paging).

    A generator: `collect` stops pulling once enough papers are found, so only the
    pages that are needed are requested.
    """
    query = '"' + term.strip().strip('"') + '"'
    for page in range(1, max_pages + 1):
        params = {"search.title_and_abstract": query, "per_page": per_page, "select": SELECT, "page": page}
        if sort:
            params["sort"] = sort
        body = client.fetch(params)
        yield from body["results"]
        total = body.get("meta", {}).get("count") or 0
        if not body["results"] or page * per_page >= total:
            return


def search_openalex(topic, keywords=None, max_papers=100, api_key=None, cache_dir=None, client_factory=OpenAlexClient):
    """Live OpenAlex search for any topic. Raises RetrievalError if OpenAlex is unavailable."""
    terms = [k.strip() for k in (keywords or [topic]) if k and k.strip()][:5] or [topic]
    client = client_factory(Path(cache_dir or ROOT / "state/openalex_cache"), api_key=api_key,
                            max_requests=30 * len(terms), interval=0.2)
    # Same mixed sampling as the frozen snapshot: relevance, most cited and newest, round-robin.
    streams = [paged_works(client, term, sort) for term in terms
               for sort in (None, "cited_by_count:desc", "publication_date:desc")]
    papers = collect(streams, max_papers)
    if not papers:
        raise RetrievalError("OpenAlex returned no papers for this topic")
    as_of = datetime.now(timezone.utc).date().isoformat()
    provenance = {"source": "live OpenAlex search", "mode": "live", "topic": topic, "keywords": terms,
                  "as_of_utc": as_of, "offline": False, "network_requests": client.requests,
                  "cache_hits": client.cache_hits, "paper_count": len(papers), "requested_papers": max_papers,
                  "limitation": f"{len(papers)}-paper sample from OpenAlex keyword search; rankings are relative to this sample"}
    return Corpus(papers, topic, as_of, provenance)


def load_corpus_file(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    return Corpus([Paper(**p) for p in d["papers"]], d["topic"], d["as_of"], d["provenance"], d["id"])
