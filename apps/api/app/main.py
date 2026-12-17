import logging
from contextlib import asynccontextmanager
from time import perf_counter
from uuid import UUID, uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.sources import router as sources_router
from app.api.workspaces import router as workspaces_router
from app.api.answers import router as answers_router
from app.api.public_widget import router as public_widget_router
from app.core.config import settings
from app.core.database import database_pool
from app.core.errors import unhandled_exception_handler
from app.core.logging import configure_logging


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.database_url:
        await database_pool.open()
    try:
        yield
    finally:
        if settings.database_url:
            await database_pool.close()

configure_logging()
logger = logging.getLogger("expert.requests")

app = FastAPI(
    title=settings.app_name,
    description="Evidence-first customer support assistants for organizations.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.dashboard_origins,
    allow_origin_regex=(
        r"^http://(?:localhost|127\.0\.0\.1|10(?:\.\d{1,3}){3}|"
        r"172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}|"
        r"192\.168(?:\.\d{1,3}){2}):3000$"
        if settings.app_env == "development"
        else None
    ),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)
app.add_exception_handler(Exception, unhandled_exception_handler)

app.include_router(workspaces_router, prefix=settings.api_v1_prefix)
app.include_router(sources_router, prefix=settings.api_v1_prefix)
app.include_router(answers_router, prefix=settings.api_v1_prefix)
app.include_router(public_widget_router, prefix=settings.api_v1_prefix)


@app.middleware("http")
async def add_request_context(request: Request, call_next):
    supplied_request_id = request.headers.get("X-Request-ID")
    try:
        request_id = UUID(supplied_request_id) if supplied_request_id else uuid4()
    except ValueError:
        request_id = uuid4()
    request.state.request_id = request_id
    started_at = perf_counter()
    response = await call_next(request)
    if request.url.path.startswith(f"{settings.api_v1_prefix}/public/"):
        origin = request.headers.get("origin")
        if origin:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Vary"] = "Origin"
    response.headers["X-Request-ID"] = str(request_id)
    logger.info(
        "request_completed",
        extra={
            "request_id": str(request_id),
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "duration_ms": round((perf_counter() - started_at) * 1000, 2),
        },
    )
    return response


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    """Basic liveness check; it does not reveal secrets or dependency details."""
    return {"status": "ok", "service": settings.app_name}


@app.get("/ready", tags=["health"])
async def readiness() -> JSONResponse:
    """Configuration readiness only; database/provider probes belong to their adapters."""
    return JSONResponse(
        content={"status": "ok", "service": settings.app_name, "environment": settings.app_env}
    )
