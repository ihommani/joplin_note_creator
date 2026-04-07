import uvicorn
from dependency_injector import providers
from fastapi import FastAPI

from src.adapters.content.composite import CompositeContentExtractor
from src.adapters.content.web import WebContentExtractor
from src.adapters.content.youtube import YoutubeContentExtractor
from src.adapters.fabric.llm_runner import FabricLlmRunner
from src.adapters.joplin.note_repository import JoplinNoteRepository
from src.api.routers import config as config_router
from src.api.routers import notes, process
from src.container import container
from src.domain.model.config import AppConfig


def wire_production_container(config: AppConfig) -> None:
    container.note_repository.override(
        providers.Singleton(
            JoplinNoteRepository,
            base_url=f"http://localhost:{config.joplin_port}",
            token=config.joplin_token,
        )
    )
    container.content_extractor.override(
        providers.Singleton(
            CompositeContentExtractor,
            youtube_extractor=YoutubeContentExtractor(),
            web_extractor=WebContentExtractor(),
        )
    )
    container.llm_runner.override(
        providers.Factory(FabricLlmRunner, model=config.model)
    )


def create_app() -> FastAPI:
    app = FastAPI(title="Joplin Note Creator", version="0.1.0")
    app.include_router(process.router)
    app.include_router(notes.router)
    app.include_router(config_router.router)
    return app


app = create_app()


def start() -> None:
    config = AppConfig()
    wire_production_container(config)
    uvicorn.run("src.api.main:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    start()
