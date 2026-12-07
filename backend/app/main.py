from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings


def create_app() -> FastAPI:
    """Cria e configura a instância principal do FastAPI."""
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="API inteligente para controle de compras, leitura de NFC-e, finanças e nutrição.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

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
