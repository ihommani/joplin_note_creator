from src.domain.model.instruction import FABRIC_TAG_PREFIX, ProcessingInstruction
from src.domain.model.result import NoteFailure, ProcessedNote, ProcessingResult
from src.ports.content_extractor import ContentExtractor
from src.ports.llm_runner import LlmRunner
from src.ports.note_repository import NoteRepository


class NoteProcessor:
    def __init__(self, note_repository: NoteRepository, content_extractor: ContentExtractor, llm_runner: LlmRunner) -> None:
        self._note_repository = note_repository
        self._content_extractor = content_extractor
        self._llm_runner = llm_runner

    def process_all(self) -> ProcessingResult:
        notes = self._note_repository.find_notes_by_tag_prefix(FABRIC_TAG_PREFIX)
        processed: list[ProcessedNote] = []
        failed: list[NoteFailure] = []
        for note in notes:
            try:
                fabric_tags = [t for t in note.tags if t.title.startswith(FABRIC_TAG_PREFIX)]
                instruction = ProcessingInstruction.from_tag(fabric_tags[0])
                content = self._content_extractor.extract(note.body)
                llm_result = self._llm_runner.run(content, instruction.instruction_name)
                new_body = f"> Source: {note.body}\n\n{llm_result.content}"
                self._note_repository.update_note_body(note.id, new_body)
                self._note_repository.remove_tag(note.id, fabric_tags[0].id)
                self._note_repository.add_tag(note.id, f"generated-with-fabric-{instruction.instruction_name}")
                self._note_repository.add_tag(note.id, f"fabric-model_{llm_result.model_name}")
                self._note_repository.add_tag(note.id, "to_read")
                processed.append(ProcessedNote(note_id=note.id, note_title=note.title, instruction=instruction.instruction_name))
            except Exception as exc:
                failed.append(NoteFailure(note_id=note.id, note_title=note.title, reason=str(exc)))
        return ProcessingResult(processed=processed, failed=failed)
