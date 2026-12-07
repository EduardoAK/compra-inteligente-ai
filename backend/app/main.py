from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.seed import init_db
from app.routers.analytics import router as analytics_router
from app.routers.finance import router as finance_router
from app.routers.invoices import router as invoices_router
from app.routers.nutrition import router as nutrition_router
from app.routers.products import router as products_router
from app.routers.system import router as system_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Inicializa o banco de dados e seed essencial na subida da API."""
    init_db()
    yield


def create_app() -> FastAPI:
    """Cria e configura a instância principal do FastAPI."""
    app = FastAPI(
        title=settings.app_name,
        version="0.2.0",
        description="API inteligente para controle de compras, leitura de NFC-e, finanças e nutrição.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(system_router)
    app.include_router(invoices_router)
    app.include_router(products_router)
    app.include_router(finance_router)
    app.include_router(nutrition_router)
    app.include_router(analytics_router)

    @app.get("/health", tags=["Sistema"])
    def health_check() -> dict[str, str]:
        return {
            "status": "ok",
            "app": settings.app_name,
            "environment": settings.app_env,
            "ai_provider": settings.ai_provider,
        }

    return app


app = create_app()
