"""Normalized records. Unknown values remain null rather than invented zeros."""
from dataclasses import asdict, dataclass, field
from datetime import date
import re
from urllib.parse import unquote


def openalex_id(value):
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"(?:https?://openalex\.org/)?(W\d+)", value.strip(), re.I)
    return "https://openalex.org/" + match[1].upper() if match else None


def doi_id(value):
    if not isinstance(value, str):
        return None
    value = unquote(value).strip().lower()
    value = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", value)
    return "https://doi.org/" + value if re.fullmatch(r"10\.\d{4,9}/\S+", value) else None


def abstract_text(index):
    if not isinstance(index, dict) or not index:
        return None
    words = {}
    for word, positions in index.items():
        if not isinstance(positions, list):
            continue
        for pos in positions:
            if isinstance(pos, int) and not isinstance(pos, bool) and 0 <= pos < 100000:
                words[pos] = word
    return " ".join(str(words[k]) for k in sorted(words)) or None


@dataclass
class Paper:
    id: str
    title: str | None
    authors: list
    publication_date: str | None
    citation_count: int | None
    doi: str | None
    referenced_works: list
    abstract: str | None
    references_available: bool
    counts_by_year: list = field(default_factory=list)
    aliases: list = field(default_factory=list)
    source_updated_date: str | None = None

    def to_dict(self):
        return asdict(self)


def parse_work(raw):
    oid, doi = openalex_id(raw.get("id")), doi_id(raw.get("doi"))
    stable = oid or doi
    if not stable:
        raise ValueError("paper lacks a valid OpenAlex ID or DOI")
    published = raw.get("publication_date")
    try:
        published = date.fromisoformat(published).isoformat()
    except (TypeError, ValueError):
        published = None
    citations = raw.get("cited_by_count")
    if not isinstance(citations, int) or isinstance(citations, bool) or citations < 0:
        citations = None
    refs = raw.get("referenced_works")
    authors = []
    for entry in raw.get("authorships") or []:
        author = entry.get("author") or {}
        authors.append({"id": author.get("id"), "name": author.get("display_name")})
    yearly = []
    for entry in raw.get("counts_by_year") or []:
        y, c = entry.get("year"), entry.get("cited_by_count")
        if isinstance(y, int) and not isinstance(y, bool) and isinstance(c, int) and not isinstance(c, bool) and c >= 0:
            yearly.append({"year": y, "cited_by_count": c})
    return Paper(stable, raw.get("title") or raw.get("display_name"), authors, published,
                 citations, doi, sorted({x for r in refs or [] if (x := openalex_id(r))}),
                 abstract_text(raw.get("abstract_inverted_index")), isinstance(refs, list),
                 sorted(yearly, key=lambda x: x["year"]), [stable], raw.get("updated_date"))


def deduplicate(papers):
    """Union records sharing any OpenAlex ID/DOI, including transitive matches.

    Keep one entire record (newest updated_date, then completeness, stable ID).
    Do not combine citation counts/history from different source snapshots.
    """
    parents = list(range(len(papers)))

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    seen = {}
    for i, p in enumerate(papers):
        for identifier in {p.id, p.doi, *p.aliases} - {None}:
            if identifier in seen:
                parents[root(i)] = root(seen[identifier])
            seen[identifier] = i
    groups = {}
    for i, paper in enumerate(papers):
        groups.setdefault(root(i), []).append(paper)
    result = []
    for group in groups.values():
        winner = max(group, key=lambda p: (p.source_updated_date or "", bool(p.abstract), len(p.referenced_works), p.id))
        # Prefer a genuine OpenAlex node ID even if the winning record was DOI-only.
        aliases = sorted({x for p in group for x in [p.id, p.doi, *p.aliases] if x})
        canonical = next((x for x in aliases if openalex_id(x)), winner.id)
        data = winner.to_dict()
        data.update(id=canonical, aliases=aliases)
        result.append(Paper(**data))
    return sorted(result, key=lambda p: p.id)
