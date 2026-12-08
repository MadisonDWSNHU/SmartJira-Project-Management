"""FastAPI application entrypoint and CLI sync runner for SmartJira."""

import argparse
import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import (
    get_redoc_html,
    get_swagger_ui_html,
    get_swagger_ui_oauth2_redirect_html,
)
from fastapi.responses import FileResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.database.daemon import send_sync_times_to_daemon
from app.database.setup import ensure_tables_exist
from app.routers.daemon import router as daemon_router
from app.routers.development import router as development_router
from app.routers.jira import router as jira_router
from app.routers.serializers import router as serializers_router
from app.routers.sync import router as sync_router
from app.routers.user import router as users_router
from app.sync.core import sync_all, sync_project
from app.utils.env_config import FRONTEND_URL, PORT_TO_RUN

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(application: FastAPI):
    """Initialize the database and restore scheduler jobs."""
    del application
    log.info("Initializing Smart Jira database tables...")
    ensure_tables_exist()

    try:
        await asyncio.to_thread(send_sync_times_to_daemon)
        log.info("Scheduler jobs rehydrated from the database.")
    except Exception: # pylint: disable=broad-exception-caught
        log.exception("Failed to rehydrate scheduler jobs.")

    yield

# FastAPI Application Setup
app = FastAPI(
    title="Mock Jira Sync API",
    docs_url=None,
    redoc_url=None,
    swagger_ui_parameters={"docExpansion": "none"},
    lifespan=lifespan,
)

FAVICON_PATH = Path(__file__).with_name("favicon.ico")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return FileResponse(FAVICON_PATH, media_type="image/vnd.microsoft.icon")


@app.get("/docs", include_in_schema=False)
def swagger_docs(request: Request):
    root_path = request.scope.get("root_path", "").rstrip("/")
    return get_swagger_ui_html(
        openapi_url=f"{root_path}{app.openapi_url}",
        title=f"{app.title} - Swagger UI",
        swagger_favicon_url=f"{root_path}/favicon.ico",
        oauth2_redirect_url=f"{root_path}{app.swagger_ui_oauth2_redirect_url}",
        swagger_ui_parameters=app.swagger_ui_parameters,
    )


@app.get("/docs/oauth2-redirect", include_in_schema=False)
def swagger_oauth2_redirect():
    return get_swagger_ui_oauth2_redirect_html()


@app.get("/redoc", include_in_schema=False)
def redoc_docs(request: Request):
    root_path = request.scope.get("root_path", "").rstrip("/")
    return get_redoc_html(
        openapi_url=f"{root_path}{app.openapi_url}",
        title=f"{app.title} - ReDoc",
        redoc_favicon_url=f"{root_path}/favicon.ico",
    )


HTTP_ERROR_TYPES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    409: "conflict",
    422: "validation_error",
    429: "rate_limited",
    500: "internal_error",
    502: "upstream_error",
    503: "service_unavailable",
    504: "upstream_timeout",
}


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(
    request: Request,
    error: StarletteHTTPException,
):
    """Return all explicit HTTP errors in the API error format."""
    del request
    return JSONResponse(
        status_code=error.status_code,
        content={
            "error": {
                "type": HTTP_ERROR_TYPES.get(
                    error.status_code,
                    "http_error",
                ),
                "message": error.detail,
            }
        },
        headers=error.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    error: RequestValidationError,
):
    """Return a safe, consistent response for invalid request values."""
    del request, error
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "type": "validation_error",
                "message": "Some request values are missing or invalid.",
            }
        },
    )


@app.exception_handler(Exception)
async def unexpected_exception_handler(
    request: Request,
    error: Exception,
):
    """Log technical details while returning a safe response to the UI."""
    log.error(
        "Unhandled error for %s %s",
        request.method,
        request.url.path,
        exc_info=(type(error), error, error.__traceback__),
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "type": "internal_error",
                "message": "An unexpected error occurred.",
            }
        },
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(jira_router)
app.include_router(sync_router)
app.include_router(users_router)
app.include_router(serializers_router)
app.include_router(daemon_router)
app.include_router(development_router)


@app.get("/")
def root():
    """Return a simple health-style message for the API root."""
    return {"message": "Mock Jira Sync API is running"}



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Mock Jira API and sync runner")
    parser.add_argument("--mode", choices=["server", "sync"], default="server")
    parser.add_argument("--project-id", type=int, help="Sync a single mock Jira project")
    args = parser.parse_args()
    if args.mode == "server":
        uvicorn.run("app.main:app", host="0.0.0.0", port=PORT_TO_RUN)
    else:
        ensure_tables_exist()
        if args.project_id is not None:
            log.info("Sync result: %s", sync_project(args.project_id, "cli"))
        else:
            results, errors = sync_all("cli")
            log.info("Sync results: %s", results)
            if errors:
                parser.exit(1, f"Project sync failures: {errors}\n")
