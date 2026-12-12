import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.api.routes import health
from app.core.config import DEMO_DISCLAIMER, Settings, get_settings
from app.db.session import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        description=f"Living digital twin and intelligent blood coordination. {DEMO_DISCLAIMER}",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # /health stays unversioned so infrastructure checks never need to change.
    app.include_router(health.router)
    app.include_router(api_router, prefix=settings.api_prefix)

    # Single-service deployment: when STATIC_DIR points at the built frontend, serve the SPA
    # from the same origin as the API. Without it (local development) "/" redirects to /docs.
    static_env = os.environ.get("STATIC_DIR")
    static_dir = Path(static_env) if static_env else None
    if static_dir and (static_dir / "index.html").is_file():
        if (static_dir / "assets").is_dir():
            app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa(full_path: str) -> FileResponse:
            if full_path.startswith(("api/", "docs", "openapi")):
                raise HTTPException(status_code=404)
            candidate = (static_dir / full_path).resolve()
            if full_path and candidate.is_file() and static_dir.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(static_dir / "index.html")
    else:

        @app.get("/", include_in_schema=False)
        def root() -> RedirectResponse:
            return RedirectResponse(url="/docs")

    return app


app = create_app()
