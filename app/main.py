"""Compose the Nidhi Wealth FastAPI application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.core.database import database_path
from app.core.exceptions import AuthenticationError, ConflictError, NotFoundError, SignInThrottledError
from app.modules import accounts, analytics, auth, backups, categories, reminders, transactions

PROJECT_ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = PROJECT_ROOT / "static"
TEMPLATES_DIR = PROJECT_ROOT / "templates"


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Initialize feature storage before accepting requests."""
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    accounts.initialize_schema(path)
    categories.initialize_schema(path)
    transactions.initialize_schema(path)
    reminders.initialize_schema(path)
    analytics.initialize_schema(path)
    application.state.database_path = path
    application.state.account_delete_hooks = (
        transactions.delete_account_records,
        reminders.clear_bill_account_references,
    )
    application.state.category_delete_hooks = (
        transactions.clear_category_references,
        reminders.clear_bill_category_references,
    )
    application.state.auth = auth.configure_auth(path)
    yield


app = FastAPI(
    title="Nidhi Wealth API", version="0.1.0", lifespan=lifespan,
    docs_url=None, redoc_url=None, openapi_url=None,
)
protected = APIRouter(dependencies=[Depends(auth.require_owner)])
protected.include_router(accounts.router)
protected.include_router(categories.router)
protected.include_router(transactions.router)
protected.include_router(transactions.payments_router)
protected.include_router(transactions.incomes_router)
protected.include_router(reminders.router)
protected.include_router(analytics.router)
protected.include_router(backups.router)
app.include_router(protected)
app.include_router(auth.router)

if STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def web_shell() -> FileResponse:
    """Serve the single-page desktop web finance shell."""
    return FileResponse(TEMPLATES_DIR / "base.html", media_type="text/html")

class HealthResponse(BaseModel):
    """Report whether the API process is responding."""

    status: Literal["ok"] = "ok"


@app.get("/api/health", tags=["system"])
def health() -> HealthResponse:
    """Return the API's liveness status."""
    return HealthResponse()


@app.exception_handler(NotFoundError)
async def handle_not_found(_request: Request, error: NotFoundError) -> JSONResponse:
    """Map a missing domain record to HTTP 404."""
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": str(error)},
    )


@app.exception_handler(ConflictError)
async def handle_conflict(_request: Request, error: ConflictError) -> JSONResponse:
    """Map a domain state conflict to HTTP 409."""
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": str(error)},
    )


@app.exception_handler(AuthenticationError)
async def handle_authentication(_request: Request, error: AuthenticationError) -> JSONResponse:
    """Challenge requests without valid owner credentials."""
    return JSONResponse(
        status_code=401, content={"detail": str(error)}, headers={"WWW-Authenticate": "Bearer"}
    )


@app.exception_handler(SignInThrottledError)
async def handle_throttling(_request: Request, error: SignInThrottledError) -> JSONResponse:
    """Tell clients to wait before submitting another login."""
    return JSONResponse(status_code=429, content={"detail": str(error)}, headers={"Retry-After": "60"})


@app.exception_handler(RequestValidationError)
async def handle_validation(_request: Request, error: RequestValidationError) -> JSONResponse:
    """Report validation details without echoing request payloads."""
    return JSONResponse(
        status_code=422,
        content={"detail": [
            {"loc": issue["loc"], "type": issue["type"], "msg": issue["msg"]}
            for issue in error.errors()
        ]},
    )
