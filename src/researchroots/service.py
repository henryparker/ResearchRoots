"""Small HTTP boundary for the same agent; no dashboard or ranking changes."""
import asyncio
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import uuid
from dotenv import load_dotenv
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from .agent import run_agent
from .engine import ROOT
from .mcp_client import connect,call
from .providers import GeminiProvider,OllamaProvider,FallbackProvider,MockProvider

load_dotenv(ROOT/".env",override=False)
lock=asyncio.Lock()


async def ready(request):
    try:
        async with connect(timeout=5) as session:
            schemas=await session.list_tools()
            result=await call(session,"rank_candidates",{"limit":1})
        return JSONResponse({"status":"ok","tools":len(schemas.tools),"engine_ready":not result["is_error"],
                             "model_ready":"separate inference probe required","transport":"streamable HTTP" if os.getenv("RESEARCHROOTS_MCP_URL") else "stdio"})
    except Exception:
        return JSONResponse({"status":"unavailable","component":"MCP"},status_code=503)


async def analyze(request:Request):
    if lock.locked():return JSONResponse({"error":"one active request supported; retry later"},status_code=429)
    body=await request.body()
    if len(body)>10000:return JSONResponse({"error":"request too large"},status_code=413)
    try:
        d=json.loads(body)
        query=d["query"]
        if not isinstance(query,str) or not 1<=len(query)<=2000:raise ValueError()
        mode=d.get("provider","gemini")
        url=os.getenv("RESEARCHROOTS_OLLAMA_URL","http://127.0.0.1:11434")
        local=OllamaProvider(base_url=url,timeout=float(os.getenv("RESEARCHROOTS_PROVIDER_TIMEOUT","120")))
        if mode=="gemini":provider=GeminiProvider(model=os.getenv("RESEARCHROOTS_GEMINI_MODEL","gemini-3.5-flash-lite"),free_tier_confirmed=os.getenv("RESEARCHROOTS_GEMINI_FREE_CONFIRMED")=="1")
        elif mode=="local":provider=local
        elif mode=="mock" and os.getenv("RESEARCHROOTS_ALLOW_MOCK")=="1":provider=MockProvider()
        else:return JSONResponse({"error":"provider not enabled"},status_code=400)
        if d.get("fallback") and mode=="gemini":provider=FallbackProvider(provider,local)
    except (KeyError,ValueError,TypeError):return JSONResponse({"error":"invalid request"},status_code=400)
    if lock.locked():return JSONResponse({"error":"one active request supported; retry later"},status_code=429)
    async with lock:
        run_id=str(uuid.uuid4())
        out=Path(os.getenv("RESEARCHROOTS_STATE_DIR",ROOT/"state"))/"runs"/run_id
        result=await run_agent(query,provider,out)
    return JSONResponse({"run_id":run_id,"answer":result["answer"],"metrics":result["metrics"]},status_code=200 if result["answer"] else 503)


async def compact(request:Request):
    """Explicit experimental route; /analyze and the primary agent stay unchanged."""
    if lock.locked():return JSONResponse({"error":"one active request supported; retry later"},status_code=429)
    body=await request.body()
    if len(body)>10000:return JSONResponse({"error":"request too large"},status_code=413)
    try:
        data=json.loads(body);query=data["query"]
        if not isinstance(query,str) or not 1<=len(query)<=2000:raise ValueError()
        from .compact_fallback import CompactQwen,run_compact
        provider=CompactQwen()
    except (KeyError,ValueError,TypeError):return JSONResponse({"error":"invalid compact request"},status_code=400)
    if lock.locked():return JSONResponse({"error":"one active request supported; retry later"},status_code=429)
    async with lock:
        run_id=str(uuid.uuid4())
        out=Path(os.getenv("RESEARCHROOTS_STATE_DIR",ROOT/"state"))/"compact"/run_id
        result=await run_compact(query,provider,out)
    return JSONResponse({"run_id":run_id,"answer":result["answer"],"metrics":result["metrics"],"degraded_result":result["degraded_result"]},status_code=200 if result["answer"] else 503)


app=Starlette(routes=[Route("/compact",compact,methods=["POST"]),Route("/health",ready),Route("/ready",ready),Route("/analyze",analyze,methods=["POST"])])


def main():
    import uvicorn
    uvicorn.run(app,host=os.getenv("RESEARCHROOTS_AGENT_HOST","127.0.0.1"),port=int(os.getenv("PORT","8000")),log_level="warning")


if __name__=="__main__":main()
