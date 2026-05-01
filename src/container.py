from dependency_injector import containers, providers

from src.domain.services.note_importer import NoteImporter
from src.domain.services.note_processor import NoteProcessor
from src.ports.content_extractor import ContentExtractor
from src.ports.llm_runner import LlmRunner
from src.ports.note_repository import NoteRepository


class Container(containers.DeclarativeContainer):
    config = providers.Configuration()
    note_repository: providers.Provider = providers.AbstractSingleton(NoteRepository)
    content_extractor: providers.Provider = providers.AbstractSingleton(ContentExtractor)
    llm_runner: providers.Provider = providers.AbstractFactory(LlmRunner)
    note_processor = providers.Factory(
        NoteProcessor,
        note_repository=note_repository,
        content_extractor=content_extractor,
        llm_runner=llm_runner,
    )
    note_importer = providers.Factory(
        NoteImporter,
        note_repository=note_repository,
    )


container = Container()
