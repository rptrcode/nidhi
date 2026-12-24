"""Compose the Nidhi Wealth FastAPI application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.database import database_path
from app.core.exceptions import AuthenticationError, ConflictError, NotFoundError, SignInThrottledError
from app.modules import accounts, auth, backups, transactions


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Initialize feature storage before accepting requests."""
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    accounts.initialize_schema(path)
    transactions.initialize_schema(path)
    application.state.database_path = path
    application.state.auth = auth.configure_auth(path)
    yield


app = FastAPI(
    title="Nidhi Wealth API", version="0.1.0", lifespan=lifespan,
    docs_url=None, redoc_url=None, openapi_url=None,
)
protected = APIRouter(dependencies=[Depends(auth.require_owner)])
protected.include_router(accounts.router)
protected.include_router(transactions.router)
protected.include_router(backups.router)
app.include_router(protected)
app.include_router(auth.router)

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
