from uuid import UUID

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR


async def unhandled_exception_handler(request: Request, _: Exception) -> JSONResponse:
    """Return a safe error envelope and preserve the request ID for support follow-up."""
    request_id = getattr(request.state, "request_id", None)
    return JSONResponse(
        status_code=HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": "internal_error",
                "message": "Something went wrong. Please try again later.",
                "request_id": str(request_id) if isinstance(request_id, UUID) else None,
            }
        },
    )
