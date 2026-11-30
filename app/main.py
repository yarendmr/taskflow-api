
import logging
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.routers import (
    admin,
    auth,
    projects,
    system,
    tasks,
    users,
)
from app.core.config import settings
from app.core.logging_config import configure_logging
from app.core.security_headers import add_security_headers

configure_logging()
logger = logging.getLogger("taskflow")

is_production = settings.app_env == "production"

app = FastAPI(
    title=settings.app_name,
    description=settings.app_description,
    version=settings.app_version,
    debug=False,
    docs_url=None if is_production else "/docs",
    redoc_url=None if is_production else "/redoc",
    openapi_url=(
        None if is_production else "/openapi.json"
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
    ],
    expose_headers=[
        "X-Request-ID",
        "Retry-After",
        "X-Total-Count",
    ],
)

@app.middleware("http")
async def log_http_requests(request: Request, call_next):
    """Log HTTP requests with a request ID and duration."""

    request_id = uuid4().hex
    request.state.request_id = request_id

    start_time = perf_counter()
    status_code = 500
    event = "http_request_failed"

    try:
        response = await call_next(request)

        add_security_headers(response)

        status_code = response.status_code
        event = "http_request_completed"

        response.headers["X-Request-ID"] = request_id

        return response

    finally:
        duration_ms = round(
            (perf_counter() - start_time) * 1000,
            2,
        )

        route = request.scope.get("route")
        path = getattr(route, "path", None) or "<unmatched>"

        logger.info(
            event,
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": path,
                "status_code": status_code,
                "duration_ms": duration_ms,
            },
        )

@app.exception_handler(Exception)
async def unexpected_error_handler(
    request: Request,
    _exc: Exception,
) -> JSONResponse:
    """Return a safe error response with security headers."""

    response = JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error.",
        },
        headers={
            "X-Request-ID": request.state.request_id,
        },
    )

    add_security_headers(response)

    return response

app.include_router(system.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(admin.router)
app.include_router(projects.router)
app.include_router(tasks.router)
