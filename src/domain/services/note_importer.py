import logging

from src.domain.model.import_entry import NoteImportEntry
from src.domain.model.instruction import FABRIC_TAG_PREFIX
from src.domain.model.result import CreatedNote, ImportFailure, ImportResult
from src.ports.note_repository import NoteRepository

logger = logging.getLogger("joplin_note_creator.importer")


class NoteImporter:
    def __init__(self, note_repository: NoteRepository) -> None:
        self._note_repository = note_repository

    def import_all(self, entries: list[NoteImportEntry]) -> ImportResult:
        created: list[CreatedNote] = []
        failed: list[ImportFailure] = []
        logger.info("Importing %d notes", len(entries))
        for entry in entries:
            result, failure = self._import_single(entry)
            if result:
                created.append(result)
            if failure:
                failed.append(failure)
        logger.info("Import complete: %d created, %d failed", len(created), len(failed))
        return ImportResult(created=created, failed=failed)

    def _import_single(
        self, entry: NoteImportEntry
    ) -> tuple[CreatedNote | None, ImportFailure | None]:
        try:
            tag_titles = [f"{FABRIC_TAG_PREFIX}{entry.fabric_pattern}"] + list(entry.tags)
            note_id = self._note_repository.create_note(
                entry.title, entry.url, entry.notebook, tag_titles
            )
            logger.info("Created note '%s' in '%s'", entry.title, entry.notebook)
            return CreatedNote(note_id=note_id, note_title=entry.title), None
        except Exception as exc:
            logger.warning("Failed to create note '%s': %s", entry.title, exc)
            return None, ImportFailure(note_title=entry.title, url=entry.url, reason=str(exc))
