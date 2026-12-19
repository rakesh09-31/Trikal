"""FastAPI application entrypoint for TRACEX AI."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.ai_intelligence import router as ai_intelligence_router
from app.api.v1.auth import router as auth_router
from app.api.v1.catalog import router as catalog_router
from app.api.v1.collaboration import router as collaboration_router
from app.api.v1.chains import router as chains_router
from app.api.v1.counterparties import router as counterparties_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.documents import router as documents_router
from app.api.v1.extraction import router as extraction_router
from app.api.v1.finance import router as finance_router
from app.api.v1.health import router as health_router
from app.api.v1.logistics import router as logistics_router
from app.api.v1.marketplace import router as marketplace_router
from app.api.v1.network import router as network_router
from app.api.v1.orders import router as orders_router
from app.api.v1.procurement import router as procurement_router
from app.api.v1.production import router as production_router
from app.api.v1.quality import router as quality_router
from app.api.v1.receivables import router as receivables_router
from app.api.v1.reconciliation import router as reconciliation_router
from app.api.v1.social import router as social_router
from app.api.v1.system import record_request_metric, router as system_router
from app.api.v1.traceability import router as traceability_router
from app.api.v1.admin import router as admin_router
from app.api.v1.admin_marketplace import router as admin_marketplace_router
from app.core.config import get_settings
from app.core.logging import configure_logging

settings = get_settings()
configure_logging(settings.LOG_LEVEL)
logger = logging.getLogger("tracex.app")


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Log application startup and shutdown lifecycle events."""
    logger.info(
        "Starting %s (env=%s, prefix=%s, cors_origins=%s)",
        settings.APP_NAME,
        settings.APP_ENV,
        settings.API_V1_PREFIX,
        settings.cors_origins_list,
    )
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


def _error_payload(code: str, message: str, details: object | None = None) -> dict:
    payload: dict = {
        "error": {
            "code": code,
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    }
    if details is not None:
        payload["error"]["details"] = details
    return payload


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    application = FastAPI(
        title=settings.APP_NAME,
        version="0.1.0",
        description="Intelligent Transaction Evidence & Receivables Platform API",
        docs_url="/docs",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    @application.middleware("http")
    async def security_and_correlation_middleware(request: Request, call_next):
        req_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
        response = await call_next(request)
        response.headers["X-Request-Id"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.url.path.startswith(settings.API_V1_PREFIX):
            response.headers["Cache-Control"] = "no-store"
        record_request_metric(response.status_code)
        return response

    @application.exception_handler(StarletteHTTPException)
    async def http_exception_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(
                code=f"HTTP_{exc.status_code}",
                message=str(exc.detail),
            ),
        )

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=_error_payload(
                code="VALIDATION_ERROR",
                message="Request validation failed.",
                details=jsonable_encoder(exc.errors()),
            ),
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server error: %s", exc)
        return JSONResponse(
            status_code=500,
            content=_error_payload(
                code="INTERNAL_SERVER_ERROR",
                message="An unexpected internal error occurred.",
            ),
        )

    @application.get("/", include_in_schema=False)
    def root() -> dict:
        return {
            "application": settings.APP_NAME,
            "status": "ok",
            "version": "0.1.0",
            "environment": settings.APP_ENV,
            "api_prefix": settings.API_V1_PREFIX,
            "health": f"{settings.API_V1_PREFIX}/health",
            "docs": "/docs",
            "openapi": "/openapi.json",
        }

    @application.get(f"{settings.API_V1_PREFIX}/docs", include_in_schema=False)
    def v1_docs_redirect() -> RedirectResponse:
        return RedirectResponse(url="/docs")

    @application.get(f"{settings.API_V1_PREFIX}/openapi.json", include_in_schema=False)
    def v1_openapi_redirect() -> RedirectResponse:
        return RedirectResponse(url="/openapi.json")

    application.include_router(health_router, prefix=settings.API_V1_PREFIX)
    application.include_router(auth_router, prefix=settings.API_V1_PREFIX)
    application.include_router(counterparties_router, prefix=settings.API_V1_PREFIX)
    application.include_router(chains_router, prefix=settings.API_V1_PREFIX)
    application.include_router(dashboard_router, prefix=settings.API_V1_PREFIX)
    application.include_router(documents_router, prefix=settings.API_V1_PREFIX)
    application.include_router(extraction_router, prefix=settings.API_V1_PREFIX)
    application.include_router(reconciliation_router, prefix=settings.API_V1_PREFIX)
    application.include_router(receivables_router, prefix=settings.API_V1_PREFIX)
    application.include_router(network_router, prefix=settings.API_V1_PREFIX)
    application.include_router(social_router, prefix=settings.API_V1_PREFIX)
    application.include_router(catalog_router, prefix=settings.API_V1_PREFIX)
    application.include_router(procurement_router, prefix=settings.API_V1_PREFIX)
    application.include_router(orders_router, prefix=settings.API_V1_PREFIX)
    application.include_router(production_router, prefix=settings.API_V1_PREFIX)
    application.include_router(logistics_router, prefix=settings.API_V1_PREFIX)
    application.include_router(quality_router, prefix=settings.API_V1_PREFIX)
    application.include_router(finance_router, prefix=settings.API_V1_PREFIX)
    application.include_router(collaboration_router, prefix=settings.API_V1_PREFIX)
    application.include_router(ai_intelligence_router, prefix=settings.API_V1_PREFIX)
    application.include_router(traceability_router, prefix=settings.API_V1_PREFIX)
    application.include_router(system_router, prefix=settings.API_V1_PREFIX)
    application.include_router(marketplace_router, prefix=settings.API_V1_PREFIX)
    application.include_router(admin_router, prefix=settings.API_V1_PREFIX)
    application.include_router(admin_marketplace_router, prefix=settings.API_V1_PREFIX)

    # Register CORSMiddleware last so it is the outermost middleware and attaches
    # CORS headers even on error responses and preflight OPTIONS requests.
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_origin_regex=r"^https://trikal(-[a-z0-9-]+)?\.vercel\.app$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    return application


app = create_app()
