"""Single application entry point: REST API + static website (+ MCP over stdio on demand)."""
from starlette.applications import Starlette
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles
from .api.routes import routes
from .config import ROOT, settings

app = Starlette(routes=routes + [Mount("/", StaticFiles(directory=ROOT / "frontend", html=True), name="frontend")])


def main():
    import uvicorn
    cfg = settings()
    print(f"ResearchRoots on http://{cfg['host']}:{cfg['port']}  (data={cfg['data_provider']}, llm={cfg['llm_provider']})")
    uvicorn.run(app, host=cfg["host"], port=cfg["port"], log_level="warning")


if __name__ == "__main__":
    main()
