import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

from src.domain.model.instruction import FABRIC_TAG_PREFIX, ProcessingInstruction
from src.domain.model.note import Note
from src.domain.model.result import NoteFailure, ProcessedNote, ProcessingResult
from src.ports.content_extractor import ContentExtractor
from src.ports.llm_runner import LlmRunner
from src.ports.note_repository import NoteRepository

logger = logging.getLogger("joplin_note_creator.processor")


class NoteProcessor:
    def __init__(
        self,
        note_repository: NoteRepository,
        content_extractor: ContentExtractor,
        llm_runner: LlmRunner,
        workers: int = 1,
    ) -> None:
        self._note_repository = note_repository
        self._content_extractor = content_extractor
        self._llm_runner = llm_runner
        self._workers = workers

    def process_all(self) -> ProcessingResult:
        notes = self._note_repository.find_notes_by_tag_prefix(FABRIC_TAG_PREFIX)
        logger.info("Found %d pending notes", len(notes))

        if self._workers == 1:
            processed, failed = self._process_sequentially(notes)
        else:
            processed, failed = self._process_in_parallel(notes)

        logger.info("Processing complete: %d processed, %d failed", len(processed), len(failed))
        return ProcessingResult(processed=processed, failed=failed)

    def _process_sequentially(
        self, notes: list[Note]
    ) -> tuple[list[ProcessedNote], list[NoteFailure]]:
        processed: list[ProcessedNote] = []
        failed: list[NoteFailure] = []
        for note in notes:
            result, failure = self._process_single_note(note)
            if result:
                processed.append(result)
            if failure:
                failed.append(failure)
        return processed, failed

    def _process_in_parallel(
        self, notes: list[Note]
    ) -> tuple[list[ProcessedNote], list[NoteFailure]]:
        processed: list[ProcessedNote] = []
        failed: list[NoteFailure] = []
        with ThreadPoolExecutor(max_workers=self._workers) as executor:
            futures = {executor.submit(self._process_single_note, note): note for note in notes}
            for future in as_completed(futures):
                result, failure = future.result()
                if result:
                    processed.append(result)
                if failure:
                    failed.append(failure)
        return processed, failed

    def _process_single_note(
        self, note: Note
    ) -> tuple[ProcessedNote | None, NoteFailure | None]:
        log = logging.LoggerAdapter(logger, {"note_id": note.id[:8]})
        try:
            fabric_tags = [t for t in note.tags if t.title.startswith(FABRIC_TAG_PREFIX)]
            instruction = ProcessingInstruction.from_tag(fabric_tags[0])
            log.info("Processing '%s' with instruction '%s'", note.title, instruction.instruction_name)

            content = self._content_extractor.extract(note.body)
            log.debug("Extracted %d chars from '%s'", len(content), note.title)

            llm_result = self._llm_runner.run(content, instruction.instruction_name)
            log.debug("LLM run complete for '%s' using model '%s'", note.title, llm_result.model_name)

            new_body = f"> Source: {note.body}\n\n{llm_result.content}"
            self._note_repository.update_note_body(note.id, new_body)
            self._note_repository.remove_tag(note.id, fabric_tags[0].id)
            self._note_repository.add_tag(note.id, f"generated-with-fabric-{instruction.instruction_name}")
            self._note_repository.add_tag(note.id, f"fabric-model_{llm_result.model_name}")
            self._note_repository.add_tag(note.id, "to_read")

            log.info("Successfully processed '%s'", note.title)
            return ProcessedNote(note_id=note.id, note_title=note.title, instruction=instruction.instruction_name), None
        except Exception as exc:
            log.warning("Failed to process '%s': %s", note.title, exc)
            return None, NoteFailure(note_id=note.id, note_title=note.title, reason=str(exc))
