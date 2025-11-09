"""FastAPI application entrypoint for Synapse."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.v1 import router as api_router
from app.core.errors import SynapseError
from app.core.logging import configure_logging
from app.services.kafka_producer import shutdown_producer


@asynccontextmanager
async def lifespan(app: FastAPI):  # type: ignore[override]
    configure_logging()
    yield
    await shutdown_producer()


def create_app() -> FastAPI:
    """Application factory."""
    app = FastAPI(title="Synapse API", version="0.1.0", lifespan=lifespan)
    app.include_router(api_router, prefix="/api/v1")

    @app.get("/health", tags=["health"])
    async def health_check() -> dict[str, str]:
        return {"status": "ok"}

    @app.exception_handler(SynapseError)
    async def handle_synapse_error(_: Request, exc: SynapseError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(Exception)
    async def handle_generic_error(_: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    return app


app = create_app()
