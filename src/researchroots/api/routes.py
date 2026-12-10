"""REST API. Every response that depends on papers names its corpus and data source."""
import asyncio
from collections import OrderedDict
import json
import re
import time
import uuid
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from .. import __version__
from ..agent import AIDisabled, expand_query, filter_relevant, make_provider, relate, summarize
from ..agent.providers import ProviderError
from ..config import ROOT, RUNTIME, settings
from ..data import RetrievalError, load_snapshot, search_openalex

EVALUATIONS = {  # existing, genuine experiment results shown on the Evaluation page
    "native_qwen3_1.7b": "experiments/stage41_qwen_frozen/evaluation_results.json",
    "compact_qwen3_1.7b": "experiments/sprint_compact_frozen_v2/evaluation_results.json",
    "native_qwen3_14b (backup model)": "experiments/native_qwen3_14b_20261210/evaluation_results.json",
}


class Corpora:
    """Snapshot is always available; live corpora are kept in memory (and on disk for MCP)."""
    def __init__(self, limit=8):
        self.items, self.limit = OrderedDict(), limit
        self.snapshot = load_snapshot()

    def add(self, corpus):
        self.items[corpus.id] = corpus
        self.items.move_to_end(corpus.id)
        while len(self.items) > self.limit:
            self.items.popitem(last=False)
        return corpus

    def get(self, corpus_id):
        if corpus_id == "snapshot":
            return self.snapshot
        if corpus_id not in self.items:
            raise KeyError(corpus_id)
        return self.items[corpus_id]

    def file_for(self, corpus):
        """None for the snapshot (the MCP server loads it by default)."""
        if corpus.id == "snapshot":
            return None
        return corpus.save(settings()["state_dir"] / "corpora" / f"{corpus.id}.json")


corpora = None
agent_lock = asyncio.Lock()


def registry():
    global corpora
    if corpora is None:
        corpora = Corpora()
    return corpora


def clean_topic(text):
    """Split glued acronyms ("hybridRL" -> "hybrid RL") and squeeze whitespace."""
    return " ".join(re.sub(r"(?<=[a-z])(?=[A-Z]{2,}\b)", " ", str(text)).split())[:200]


def seed_judge(cfg):
    """LLM relevance check for keyword seed candidates (runs inside the search thread); None without AI."""
    try:
        provider = make_provider(cfg)
    except ValueError:
        return None
    if provider is None:
        return None
    return lambda topic, papers: asyncio.run(filter_relevant(provider, topic, papers))


def error(message, status):
    return JSONResponse({"error": message}, status_code=status)


async def read_json(request, limit=20000):
    body = await request.body()
    if len(body) > limit:
        raise ValueError("request too large")
    data = json.loads(body or b"{}")
    if not isinstance(data, dict):
        raise ValueError("JSON object expected")
    return data


def ranked_row(row, mode):
    return {"rank": row["rank"], "id": row["id"], "title": row["title"], "publication_date": row["publication_date"],
            "citation_count": row["citation_count"], "score": row[mode]["score"],
            "components": row[mode]["normalized_components"], "raw_components": row["raw"],
            "effective_weights": row[mode]["effective_weights"]}


def surname(paper):
    name = next((a.get("name") for a in paper.authors if a.get("name")), None)
    return name.split()[-1] if name else "Unknown"


def corpus_payload(c, top, extra=()):
    """Top-`top` papers of each ranking (plus `extra` papers, e.g. cited by the agent) and the edges among them."""
    established = [ranked_row(r, "established") for r in c.established[:top]]
    emerging = [ranked_row(r, "emerging") for r in c.emerging[:top]]
    shown = {r["id"] for r in established} | {r["id"] for r in emerging} | {pid for pid in extra if pid in c.papers}
    est_rank = {r["id"]: r["rank"] for r in c.established}
    emg_rank = {r["id"]: r["rank"] for r in c.emerging}
    nodes = []
    for pid in sorted(shown):
        p = c.papers[pid]
        year = (p.publication_date or "")[:4]
        nodes.append({"id": pid, "title": p.title, "year": year, "citations": p.citation_count,
                      "authors": [a.get("name") for a in p.authors[:3] if a.get("name")],
                      "label": f"{surname(p)}, {year or 'n.d.'}",
                      "established_rank": est_rank.get(pid), "emerging_rank": emg_rank.get(pid)})
    edges = [{"source": a, "target": b} for a, b in c.graph.edges() if a in shown and b in shown]
    return {"corpus_id": c.id, "topic": c.topic, "as_of": c.as_of, "provenance": c.provenance,
            "stats": c.stats, "shown": top, "corpus_size": len(c.papers),
            "established": established, "emerging": emerging,
            "graph": {"nodes": nodes, "edges": edges, "direction": "citing -> cited"}}


def find_corpus(request):
    try:
        return registry().get(request.path_params["corpus_id"])
    except KeyError:
        raise LookupError("unknown corpus; run a new search") from None


async def get_corpus(request: Request):
    try:
        c = find_corpus(request)
    except LookupError as exc:
        return error(str(exc), 404)
    top = min(max(int(request.query_params.get("top", settings()["max_papers"])), 5), 200)
    return JSONResponse(corpus_payload(c, top))


async def explore(request: Request):
    """Build a corpus for a topic: live OpenAlex if requested, snapshot otherwise or on failure."""
    try:
        data = await read_json(request)
        topic = clean_topic(data.get("topic", ""))
        source = data.get("source") or settings()["data_provider"]
        max_papers = min(max(int(data.get("max_papers", settings()["max_papers"])), 10), 200)
        keywords = [str(k)[:120] for k in data.get("keywords") or []][:5]
    except (ValueError, TypeError):
        return error("invalid request", 400)
    notice = None
    if source in ("openalex", "live") and topic:
        start = time.monotonic()
        try:
            cfg = settings()
            corpus = await asyncio.to_thread(search_openalex, topic, keywords or None, max_papers,
                                             cfg["openalex_api_key"], cfg["state_dir"] / "openalex_cache",
                                             choose_seeds=seed_judge(cfg))
            corpus.provenance["seconds"] = round(time.monotonic() - start, 2)
            payload = corpus_payload(registry().add(corpus), max_papers)
            if len(corpus.papers) < max_papers:
                payload["notice"] = (f"OpenAlex returned {len(corpus.papers)} unique papers for this topic "
                                     f"(requested {max_papers}). Add keywords to broaden the search.")
            return JSONResponse(payload)
        except RetrievalError as exc:
            notice = f"Live search unavailable ({exc}). Showing the frozen MBRL demonstration dataset instead."
    elif source in ("openalex", "live"):
        notice = "No topic given. Showing the frozen MBRL demonstration dataset."
    payload = corpus_payload(registry().snapshot, max_papers)
    payload["notice"] = notice or "Snapshot mode: frozen 200-paper model-based reinforcement learning dataset."
    payload["fallback"] = notice is not None and bool(topic)
    return JSONResponse(payload)


async def search(request: Request):
    try:
        c = find_corpus(request)
    except LookupError as exc:
        return error(str(exc), 404)
    items, total = c.search(request.query_params.get("q", "")[:300], 20)
    return JSONResponse({"items": items, "total": total})


async def paper(request: Request):
    try:
        c = find_corpus(request)
        p = c.resolve(request.path_params["paper_id"])
    except LookupError as exc:
        return error(str(exc), 404)
    except ValueError as exc:
        return error(str(exc), 404)
    ranks = {mode: next((r["rank"] for r in rows if r["id"] == p.id), None)
             for mode, rows in (("established", c.established), ("emerging", c.emerging))}
    def titled(ids):
        return [{"id": i, "title": c.papers[i].title} for i in sorted(ids) if i in c.papers]
    return JSONResponse(c.details(p, 6000) | {"counts_by_year": p.counts_by_year, "ranks": ranks,
                        "references_in_corpus": titled(c.graph.successors(p.id)),
                        "cited_by_in_corpus": titled(c.graph.predecessors(p.id)), "corpus_id": c.id})


async def ai_call(coro):
    try:
        return JSONResponse(await coro)
    except AIDisabled as exc:
        return JSONResponse({"ai_enabled": False, "message": str(exc)})
    except ProviderError as exc:
        return JSONResponse({"ai_enabled": True, "error": exc.kind, "message": str(exc)}, status_code=503)
    except ValueError as exc:
        return error(str(exc), 400)


async def paper_summary(request: Request):
    try:
        c = find_corpus(request)
        data = await read_json(request)
        p = c.resolve(str(data.get("paper_id", "")))
    except (LookupError, ValueError) as exc:
        return error(str(exc), 404)
    return await ai_call(summarize(make_provider(), c.details(p, 6000)))


async def relation(request: Request):
    try:
        c = find_corpus(request)
        data = await read_json(request)
        a, b = c.resolve(str(data.get("a", ""))), c.resolve(str(data.get("b", "")))
    except (LookupError, ValueError) as exc:
        return error(str(exc), 404)
    if a.id == b.id:
        return error("choose two different papers", 400)
    return await ai_call(relate(make_provider(), c, a, b))


async def keywords(request: Request):
    try:
        topic = clean_topic((await read_json(request)).get("topic", ""))
    except ValueError:
        return error("invalid request", 400)
    if not topic:
        return error("topic required", 400)
    async def run():
        provider = make_provider()
        return {"keywords": await expand_query(provider, topic), "ai_enabled": provider is not None}
    return await ai_call(run())


async def agent(request: Request):
    """Run the MCP tool-calling agent (native or compact) over the selected corpus."""
    try:
        c = find_corpus(request)
        data = await read_json(request)
        query, mode = str(data.get("query", "")).strip(), data.get("mode", "native")
        if not 1 <= len(query) <= 2000 or mode not in ("native", "compact"):
            raise ValueError("query (1-2000 chars) and mode native|compact required")
    except (LookupError, ValueError) as exc:
        return error(str(exc), 400)
    cfg = settings()
    if cfg["llm_provider"] in ("", "none"):
        return JSONResponse({"ai_enabled": False, "message": "AI features are disabled (LLM_PROVIDER=none)."})
    if mode == "compact" and not cfg["ollama_enabled"]:
        return error("the compact pipeline needs a local Ollama server, which this deployment does not have; use the native agent", 400)
    if agent_lock.locked():
        return error("one agent request at a time; retry shortly", 429)
    async with agent_lock:
        notice = None
        if data.get("search"):
            # Retrieval step: LLM keywords for the question, live OpenAlex search, and the result becomes the corpus.
            try:
                keywords = await expand_query(make_provider(cfg), query[:200])
                keywords = keywords[1:] or keywords  # search the LLM keywords, not the whole question sentence
            except (ProviderError, AIDisabled, ValueError):
                keywords = [query[:200]]
            try:
                corpus = await asyncio.to_thread(search_openalex, clean_topic(query), keywords, cfg["max_papers"],
                                                 cfg["openalex_api_key"], cfg["state_dir"] / "openalex_cache",
                                                 choose_seeds=seed_judge(cfg))
                c = registry().add(corpus)
                notice = f"Searched OpenAlex for: {', '.join(keywords)} ({len(corpus.papers)} papers)."
            except RetrievalError as exc:
                notice = f"Live search unavailable ({exc}); the agent used the corpus currently shown."
        run_id = str(uuid.uuid4())
        out = cfg["state_dir"] / "runs" / run_id
        corpus_file = registry().file_for(c)
        if mode == "compact":
            from ..agent.compact import CompactQwen, run_compact
            # The web app uses the configured local model; larger models get a longer deadline than the evaluated 1.7B setup.
            result = await run_compact(query, CompactQwen(cfg["ollama_base_url"], cfg["ollama_model"], timeout=240), out,
                                       corpus_file=corpus_file, deadline=600)
        else:
            from ..agent.native import run_agent
            provider = make_provider(cfg)
            budget = 64000 if cfg["llm_provider"] == "ollama" else 32000  # matches the web app's 16k-token local context
            result = await run_agent(query, provider, out, corpus_file=corpus_file, max_context_chars=budget, snap=True)
    answer = result["answer"] or {}
    cited = [a.get("paper_id") for a in answer.get("assessments", [])]
    cited += [pid for r in answer.get("relationships", []) for pid in (r.get("source_id"), r.get("target_id"))]
    cited = list(dict.fromkeys(pid for pid in cited if pid in c.papers))
    return JSONResponse({"run_id": run_id, "corpus_id": c.id, "answer": result["answer"], "metrics": result["metrics"],
                         "notice": notice, "agent_papers": cited, "corpus": corpus_payload(c, cfg["max_papers"], cited),
                         "trace": execution_trace(out / "trace.jsonl")},
                        status_code=200 if result["answer"] else 503)


def clip(value, limit):
    """Pretty JSON (or text) cut to `limit` characters, with the full length."""
    text = value if isinstance(value, str) else json.dumps(value, indent=1, ensure_ascii=False)
    return {"text": text[:limit] + ("\n… (truncated)" if len(text) > limit else ""), "chars": len(text)}


def execution_trace(path, limit=3000):
    """The agent's own trace.jsonl, reduced to what the page shows: which MCP tools were called,
    with what arguments, and what they returned. Holds no credentials (the agent never logs them)."""
    steps = []
    try:
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, ValueError):
        return steps
    for r in rows:
        e = r.get("event")
        if e == "mcp_discovery":
            steps.append({"kind": "discovery", "tools": r.get("tools", [])})
        elif e == "model_reply":
            u = r.get("usage") or {}
            steps.append({"kind": "model", "step": r.get("step"), "provider": r.get("provider"),
                          "latency_s": r.get("latency_s"), "calls": [c.get("name") for c in r.get("calls") or []],
                          "input_tokens": u.get("input_tokens"), "output_tokens": u.get("output_tokens"),
                          "thinking_tokens": u.get("thinking_tokens")})
        elif e == "tool_result":
            res = r.get("result") or r.get("response") or {}  # native / compact pipeline
            steps.append({"kind": "tool", "step": r.get("step"), "name": r.get("name"), "arguments": r.get("arguments"),
                          "is_error": bool(res.get("is_error")), "output": clip(res.get("data"), limit)})
        elif e in ("validation_rejected", "provider_error", "forced_finalization", "evidence_snapped", "accepted_structured_answer",
                   "rejected", "execution_error", "timeout"):  # the last three: failures, so a failed run still explains itself
            causes = "; ".join(f"{c.get('type')}: {c.get('message')}" for c in r.get("root_causes") or [])
            detail = r.get("error") or r.get("message") or causes or r.get("kind") or r.get("exception_type") or r.get("scope") or r.get("changes") or ""
            steps.append({"kind": "event", "event": e, "detail": clip(detail, 600)["text"] if detail != "" else ""})
    return steps


async def evaluation(request: Request):
    """Existing measured results; nothing here is generated at request time."""
    rows = []
    for name, rel in EVALUATIONS.items():
        path = ROOT / rel
        if not path.exists():
            continue
        d = json.loads(path.read_text(encoding="utf-8"))
        rows.append({"name": name, "file": rel, "provider": d.get("provider"), "model": d.get("model"),
                     "agent_task_passed": d.get("agent_task_passed"), "agent_task_total": d.get("agent_task_total"),
                     "protocol_passed": d.get("protocol_passed"), "protocol_total": d.get("protocol_total"),
                     "schema_invalid_outputs": d.get("schema_invalid_outputs"),
                     "unsupported_evidence_outputs": d.get("unsupported_evidence_outputs"),
                     "mean_task_latency_s": d.get("mean_task_latency_s"),
                     "cases": [{"id": x["id"], "passed": x["passed"], "failures": x.get("failures", [])} for x in d.get("cases", [])]})
    return JSONResponse({"evaluations": rows, "note": "Frozen 12-task agent suite (evaluation/cases.json). Results are historical measurements."})


async def status(request: Request):
    cfg = settings()
    provider = None
    try:
        provider = make_provider(cfg)
        llm = {"provider": cfg["llm_provider"], "enabled": provider is not None,
               "model": getattr(provider, "model", None)}
    except ValueError as exc:
        llm = {"provider": cfg["llm_provider"], "enabled": False, "error": str(exc)}
    if cfg["llm_provider"] == "groq":
        llm["credentials_present"] = bool(cfg["groq_api_key"])
    elif cfg["llm_provider"] == "gemini":
        llm["credentials_present"] = bool(cfg["gemini_api_key"])
    llm["ollama_model"] = cfg["ollama_model"]  # used by the compact pipeline
    if llm.get("credentials_present") is False:
        llm["enabled"] = False  # no key: the UI must not offer AI
    snap = registry().snapshot
    return JSONResponse({"status": "ok", "version": __version__,
                         "data": {"default_provider": cfg["data_provider"], "openalex_key_present": bool(cfg["openalex_api_key"]),
                                  "snapshot": {"topic": snap.topic, "papers": len(snap.papers), "as_of": snap.as_of},
                                  "live_corpora_cached": len(registry().items), "max_papers": cfg["max_papers"]},
                         "llm": llm, "mcp": {"transport": "stdio", "tools": 6},
                         "providers": provider_choices(cfg), "simulated_outages": sorted(cfg["simulate_down"]),
                         "primary_url": cfg["primary_url"] or None})


# LLM providers the page can switch between at run time. "name" is the provider's own name,
# used for simulated outages; the id is the LLM_PROVIDER value.
PROVIDERS = {"gemini": "gemini", "ollama": "local", "groq": "groq"}


def provider_choices(cfg):
    """Providers this deployment can use: cloud ones need a key; Ollama needs a reachable local server (checked by health)."""
    out = []
    for pid in PROVIDERS:
        model = cfg[f"{pid}_model"]
        usable = bool(cfg[f"{pid}_api_key"]) if pid in ("gemini", "groq") else bool(cfg["ollama_enabled"])
        if usable:
            out.append({"id": pid, "model": model, "active": cfg["llm_provider"] == pid})
    return out


async def switch_provider(request: Request):
    """Switch the LLM used by every AI feature without a restart (failure recovery)."""
    try:
        pid = str((await read_json(request)).get("provider", ""))
    except ValueError:
        return error("invalid request", 400)
    if pid not in [p["id"] for p in provider_choices(settings())]:
        return error(f"provider '{pid}' is not configured on this deployment", 400)
    RUNTIME["llm_provider"] = pid
    return JSONResponse({"llm_provider": pid})


async def drill(request: Request):
    """Failure drill: make one component behave as if it were down (or restore it). In memory only."""
    try:
        data = await read_json(request)
        component, down = str(data.get("component", "")), bool(data.get("down"))
    except ValueError:
        return error("invalid request", 400)
    if component not in PROVIDERS.values():
        return error("component must be gemini, local or groq", 400)
    current = set(settings()["simulate_down"])
    current = current | {component} if down else current - {component}
    RUNTIME["simulate_down"] = current
    return JSONResponse({"simulated_outages": sorted(current)})


async def tools(request: Request):
    """The tool list exactly as the MCP server reports it (initialize + list_tools over stdio)."""
    from ..mcp.client import connect
    start = time.monotonic()
    try:
        async with connect(timeout=25) as session:
            listed = await session.list_tools()
    except Exception:
        return JSONResponse({"status": "unavailable", "component": "MCP server"}, status_code=503)
    return JSONResponse({"status": "ok", "transport": "stdio (official MCP Python SDK)", "seconds": round(time.monotonic() - start, 2),
                         "count": len(listed.tools),
                         "tools": [{"name": t.name, "description": t.description or "",
                                    "parameters": sorted((t.inputSchema or {}).get("properties", {})),
                                    "required": (t.inputSchema or {}).get("required", [])} for t in listed.tools]})


async def probe(name, check, limit=8):
    """Run one component check; returns {component, ok, detail, seconds}."""
    start = time.monotonic()
    try:
        detail = await asyncio.wait_for(check(), limit)
        ok = True
    except Exception as exc:
        ok, detail = False, (str(exc) or type(exc).__name__)[:200]
    return {"component": name, "ok": ok, "detail": detail, "seconds": round(time.monotonic() - start, 2)}


async def health_check(request: Request):
    """Check every component separately so a failure names the component that failed."""
    import httpx
    from ..mcp.client import call, connect
    cfg = settings()

    async def get(url, headers=None):
        async with httpx.AsyncClient(timeout=6) as client:
            r = await client.get(url, headers=headers)
        if r.status_code >= 400:
            raise RuntimeError(f"HTTP {r.status_code}")
        return r

    def simulated(name):
        if name in cfg["simulate_down"]:
            raise RuntimeError("unreachable (simulated outage, failure drill)")

    async def mcp():
        async with connect(timeout=25) as session:  # starting the stdio server is slow on a small cloud instance
            n = len((await session.list_tools()).tools)
            result = await call(session, "rank_candidates", {"limit": 1})
        if result["is_error"]:
            raise RuntimeError("tool call failed")
        return f"{n} tools listed, rank_candidates answered"

    async def openalex():
        params = "?per_page=1" + (f"&api_key={cfg['openalex_api_key']}" if cfg["openalex_api_key"] else "")
        await get("https://api.openalex.org/works" + params)
        return "api.openalex.org reachable"

    async def gemini():
        simulated("gemini")
        if not cfg["gemini_api_key"]:
            raise RuntimeError("GEMINI_API_KEY not set")
        await get(f"https://generativelanguage.googleapis.com/v1beta/models/{cfg['gemini_model']}", {"x-goog-api-key": cfg["gemini_api_key"]})
        return f"{cfg['gemini_model']} available (metadata call, no tokens used)"

    async def ollama():
        simulated("local")
        tags = (await get(cfg["ollama_base_url"].rstrip("/") + "/api/tags")).json()
        names = [m.get("name") for m in tags.get("models", [])]
        if cfg["ollama_model"] not in names:
            raise RuntimeError(f"{cfg['ollama_model']} not installed")
        return f"{cfg['ollama_model']} installed"

    async def groq():
        simulated("groq")
        await get("https://api.groq.com/openai/v1/models", {"Authorization": "Bearer " + cfg["groq_api_key"]})
        return f"{cfg['groq_model']} reachable"

    async def primary():
        await get(cfg["primary_url"] + "/health")
        return cfg["primary_url"] + " answers /health"

    checks = [("MCP tool server", mcp), ("OpenAlex data API", openalex)]
    if cfg["gemini_api_key"] or cfg["llm_provider"] == "gemini":
        checks.append(("LLM: Gemini", gemini))
    if cfg["ollama_enabled"] or cfg["llm_provider"] == "ollama":
        checks.append(("LLM: Ollama (local)", ollama))
    if cfg["groq_api_key"]:
        checks.append(("LLM: Groq", groq))
    if cfg["primary_url"]:
        checks.append(("Primary cloud deployment", primary))
    results = await asyncio.gather(*(probe(n, f, 30 if f is mcp else 8) for n, f in checks))
    return JSONResponse({"active_llm": cfg["llm_provider"], "components": results,
                         "failed": [r["component"] for r in results if not r["ok"]]})


async def ready(request: Request):
    """Real MCP check: start the stdio server, list tools and call one."""
    from ..mcp.client import call, connect
    try:
        async with connect(timeout=25) as session:  # the stdio server takes ~10 s to start on Render Free
            tools = await session.list_tools()
            result = await call(session, "rank_candidates", {"limit": 1})
        return JSONResponse({"status": "ok", "tools": len(tools.tools), "tool_names": [t.name for t in tools.tools],
                             "engine_ready": not result["is_error"]})
    except Exception:
        return JSONResponse({"status": "unavailable", "component": "MCP"}, status_code=503)


async def health(request: Request):
    registry()
    return JSONResponse({"status": "ok"})


routes = [
    Route("/health", health), Route("/ready", ready),
    Route("/api/status", status), Route("/api/evaluation", evaluation),
    Route("/api/tools", tools), Route("/api/health-check", health_check),
    Route("/api/provider", switch_provider, methods=["POST"]), Route("/api/drill", drill, methods=["POST"]),
    Route("/api/explore", explore, methods=["POST"]), Route("/api/keywords", keywords, methods=["POST"]),
    Route("/api/corpus/{corpus_id}", get_corpus),
    Route("/api/corpus/{corpus_id}/search", search),
    Route("/api/corpus/{corpus_id}/paper/{paper_id:path}", paper),
    Route("/api/corpus/{corpus_id}/summary", paper_summary, methods=["POST"]),
    Route("/api/corpus/{corpus_id}/relation", relation, methods=["POST"]),
    Route("/api/corpus/{corpus_id}/agent", agent, methods=["POST"]),
]
