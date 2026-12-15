import logging
from time import perf_counter
from uuid import UUID, uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.errors import unhandled_exception_handler
from app.core.logging import configure_logging

configure_logging()
logger = logging.getLogger("expert.requests")

app = FastAPI(
    title=settings.app_name,
    description="Evidence-first customer support assistants for organizations.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.dashboard_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)
app.add_exception_handler(Exception, unhandled_exception_handler)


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
