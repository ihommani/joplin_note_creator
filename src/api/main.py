import logging
from typing import Annotated

import typer
import uvicorn
from dependency_injector import providers
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from src.adapters.content.composite import CompositeContentExtractor
from src.adapters.content.patreon import PatreonContentExtractor
from src.adapters.content.web import WebContentExtractor
from src.adapters.content.youtube import YoutubeContentExtractor
from src.adapters.fabric.llm_runner import FabricLlmRunner
from src.adapters.joplin.note_repository import JoplinNoteRepository, JoplinUnavailableError
from src.api.routers import config as config_router
from src.api.routers import note_import, notes, process
from src.container import container
from src.domain.model.config import AppConfig
from src.domain.services.note_processor import NoteProcessor
from src.logging_config import configure_logging

logger = logging.getLogger("joplin_note_creator.api")


def wire_production_container(config: AppConfig) -> None:
    container.note_repository.override(
        providers.Singleton(
            JoplinNoteRepository,
            base_url=f"http://localhost:{config.joplin_port}",
            token=config.joplin_token,
        )
    )
    patreon_extractor = (
        PatreonContentExtractor(config.patreon_cookies_browser)
        if config.patreon_cookies_browser
        else None
    )
    container.content_extractor.override(
        providers.Singleton(
            CompositeContentExtractor,
            youtube_extractor=YoutubeContentExtractor(),
            web_extractor=WebContentExtractor(),
            patreon_extractor=patreon_extractor,
        )
    )
    container.llm_runner.override(
        providers.Factory(FabricLlmRunner, model=config.model, preserve_language=config.preserve_language)
    )
    container.note_processor.override(
        providers.Factory(
            NoteProcessor,
            note_repository=container.note_repository,
            content_extractor=container.content_extractor,
            llm_runner=container.llm_runner,
            workers=config.workers,
        )
    )


def create_app() -> FastAPI:
    app = FastAPI(title="Joplin Note Creator", version="0.1.0")
    app.include_router(process.router)
    app.include_router(notes.router)
    app.include_router(config_router.router)
    app.include_router(note_import.router)

    @app.exception_handler(JoplinUnavailableError)
    async def joplin_unavailable_handler(request: Request, exc: JoplinUnavailableError) -> JSONResponse:
        logger.warning("Joplin unavailable: %s", exc)
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    return app


app = create_app()

serve_app = typer.Typer()


@serve_app.command()
def start(
    log_level: Annotated[
        str,
        typer.Option("--log-level", help="Log verbosity: silent, warning, info, debug"),
    ] = "info",
) -> None:
    """Start the API server."""
    configure_logging(log_level)
    config = AppConfig()
    wire_production_container(config)
    logger.info("Starting with %d worker(s)", config.workers)
    uvicorn.run("src.api.main:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    serve_app()
