"""FastAPI application factory and lifespan wiring."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import load_settings
from app.infrastructure.container import ApplicationContainer
from app.interfaces.api.routes import router as application_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create and dispose application dependencies with the FastAPI lifespan."""
    settings = load_settings()
    container = ApplicationContainer(settings)
    await container.start()
    app.state.container = container
    try:
        yield
    finally:
        await container.stop()


def create_app() -> FastAPI:
    """Create a configured FastAPI application instance."""
    settings = load_settings()
    app = FastAPI(title=settings.app_name, lifespan=lifespan)
    app.include_router(application_router)
    return app


app = create_app()
