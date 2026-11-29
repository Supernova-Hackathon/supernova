"""FastAPI application. nginx proxies /api from port 8080 to this app on port 8001."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.routes import customers, products, reports, speech, statements, system, transactions, turn
from app.contracts.errors import KhataError
from app.ledger import seed
from app.providers.router import ParseTimer, install_log_masking

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
install_log_masking()  # every log line has phone numbers masked (A3.5)
log = logging.getLogger("khata")

HTTP_CODES = {
    400: "bad_request",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "audio_too_large",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed.ensure_ready()
    yield


app = FastAPI(title="Hands-Free Khata", lifespan=lifespan)
app.add_middleware(ParseTimer)  # marks the start of each parse request for parse_ms (A5.1)

for module in (system, customers, products, transactions, turn, speech, reports, statements):
    app.include_router(module.router, prefix="/api")


def error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


@app.exception_handler(KhataError)
async def khata_error(_: Request, exc: KhataError) -> JSONResponse:
    return error(exc.http_status, exc.code, exc.message)


@app.exception_handler(StarletteHTTPException)
async def http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    return error(exc.status_code, HTTP_CODES.get(exc.status_code, "http_error"), str(exc.detail))


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    fields = ", ".join(".".join(str(p) for p in e["loc"]) for e in exc.errors())
    return error(422, "invalid_request", f"Invalid fields: {fields}")


@app.exception_handler(Exception)
async def unhandled_error(_: Request, exc: Exception) -> JSONResponse:
    # Log the type only. A message can hold user text or a key.
    log.error("unhandled error: %s", type(exc).__name__)
    return error(500, "internal_error", "Something went wrong. Farithi try karo.")
