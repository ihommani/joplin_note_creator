from datetime import datetime, timezone
import pytest
from src.domain.model.note import Note, Tag
from src.domain.model.result import LlmResult
from src.domain.services.note_processor import NoteProcessor
from tests.stubs.note_repository import InMemoryNoteRepository
from tests.stubs.content_extractor import StubContentExtractor
from tests.stubs.llm_runner import StubLlmRunner

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def make_note(note_id: str, body: str, tag_title: str) -> Note:
    tag = Tag(id=f"tag-{note_id}", title=tag_title)
    return Note(
        id=note_id,
        title=f"Note {note_id}",
        body=body,
        folder_id="f-001",
        tags=[tag],
        created_time=NOW,
        updated_time=NOW,
    )


def make_processor(notes, extractor_responses=None, llm_result=None, extractor_error=None, llm_error=None, workers=1):
    repo = InMemoryNoteRepository(notes)
    extractor = StubContentExtractor(responses=extractor_responses, error=extractor_error)
    runner = StubLlmRunner(result=llm_result, error=llm_error)
    return NoteProcessor(note_repository=repo, content_extractor=extractor, llm_runner=runner, workers=workers), repo


def test_web_page_note_is_successfully_enriched():
    url = "https://example.com/article"
    note = make_note("n-001", url, "fabric_summarize")
    llm_result = LlmResult(content="Summary of article", model_name="llama3")
    processor, repo = make_processor(
        notes=[note],
        extractor_responses={url: "Article full text..."},
        llm_result=llm_result,
    )

    result = processor.process_all()

    enriched = repo.get("n-001")
    assert url in enriched.body
    assert "Summary of article" in enriched.body
    tag_titles = {t.title for t in enriched.tags}
    assert "generated-with-fabric-summarize" in tag_titles
    assert "fabric-model_llama3" in tag_titles
    assert "to_read" in tag_titles
    assert "fabric_summarize" not in tag_titles
    assert len(result.processed) == 1
    assert result.processed[0].note_id == "n-001"
    assert result.processed[0].note_title == "Note n-001"
    assert result.processed[0].instruction == "summarize"
    assert result.failed == []


def test_youtube_note_is_successfully_enriched():
    url = "https://youtube.com/watch?v=abc"
    note = make_note("n-001", url, "fabric_youtube_summary")
    llm_result = LlmResult(content="Summary of video", model_name="llama3")
    processor, repo = make_processor(
        notes=[note],
        extractor_responses={url: "Video transcript..."},
        llm_result=llm_result,
    )

    result = processor.process_all()

    enriched = repo.get("n-001")
    assert url in enriched.body
    assert "Summary of video" in enriched.body
    tag_titles = {t.title for t in enriched.tags}
    assert "generated-with-fabric-youtube_summary" in tag_titles
    assert "fabric_youtube_summary" not in tag_titles
    assert len(result.processed) == 1
    assert result.processed[0].note_id == "n-001"
    assert result.processed[0].instruction == "youtube_summary"


def test_failure_on_one_note_does_not_prevent_others():
    url_ok = "https://example.com/article"
    note_ok = make_note("n-002", url_ok, "fabric_summarize")
    note_fail = make_note("n-001", "https://youtube.com/watch?v=abc", "fabric_youtube_summary")
    llm_result = LlmResult(content="Summary", model_name="llama3")

    repo = InMemoryNoteRepository([note_fail, note_ok])

    class FailForYoutube(StubContentExtractor):
        def extract(self, url: str) -> str:
            if "youtube" in url:
                raise RuntimeError("Transcript unavailable")
            return super().extract(url)

    processor = NoteProcessor(
        note_repository=repo,
        content_extractor=FailForYoutube(responses={url_ok: "Article text..."}),
        llm_runner=StubLlmRunner(result=llm_result),
    )

    result = processor.process_all()

    assert any(n.note_id == "n-002" for n in result.processed)
    assert len(result.failed) == 1
    assert result.failed[0].note_id == "n-001"
    assert result.failed[0].note_title == "Note n-001"
    assert "Transcript unavailable" in result.failed[0].reason
    unchanged = repo.get("n-001")
    assert any(t.title == "fabric_youtube_summary" for t in unchanged.tags)


def test_llm_failure_leaves_note_unchanged_for_retry():
    url = "https://example.com/article"
    note = make_note("n-001", url, "fabric_summarize")
    processor, repo = make_processor(
        notes=[note],
        extractor_responses={url: "Article text..."},
        llm_error=RuntimeError("LLM timeout"),
    )

    result = processor.process_all()

    unchanged = repo.get("n-001")
    assert unchanged.body == url
    assert any(t.title == "fabric_summarize" for t in unchanged.tags)
    assert result.processed == []
    assert len(result.failed) == 1
    assert result.failed[0].note_title == "Note n-001"
    assert "LLM timeout" in result.failed[0].reason


def test_note_without_fabric_tag_is_ignored():
    note = make_note("n-001", "https://example.com", "to_read")
    processor, repo = make_processor(notes=[note])

    result = processor.process_all()

    assert result.processed == []
    assert result.failed == []


def test_empty_repository_returns_empty_result():
    processor, _ = make_processor(notes=[])

    result = processor.process_all()

    assert result.processed == []
    assert result.failed == []


# --- Parallel processing (workers > 1) ---

def test_parallel_processing_enriches_all_notes():
    url_a = "https://example.com/a"
    url_b = "https://example.com/b"
    notes = [
        make_note("n-001", url_a, "fabric_summarize"),
        make_note("n-002", url_b, "fabric_summarize"),
    ]
    llm_result = LlmResult(content="Summary", model_name="llama3")
    processor, repo = make_processor(
        notes=notes,
        extractor_responses={url_a: "Text A", url_b: "Text B"},
        llm_result=llm_result,
        workers=2,
    )

    result = processor.process_all()

    assert len(result.processed) == 2
    assert result.failed == []
    processed_ids = {p.note_id for p in result.processed}
    assert processed_ids == {"n-001", "n-002"}


def test_parallel_processing_isolates_failures():
    url_ok = "https://example.com/ok"
    url_fail = "https://example.com/fail"
    notes = [
        make_note("n-001", url_ok, "fabric_summarize"),
        make_note("n-002", url_fail, "fabric_summarize"),
    ]
    llm_result = LlmResult(content="Summary", model_name="llama3")

    class FailForUrl(StubContentExtractor):
        def extract(self, url: str) -> str:
            if url == url_fail:
                raise RuntimeError("unreachable")
            return super().extract(url)

    repo = InMemoryNoteRepository(notes)
    processor = NoteProcessor(
        note_repository=repo,
        content_extractor=FailForUrl(responses={url_ok: "OK text"}),
        llm_runner=StubLlmRunner(result=llm_result),
        workers=2,
    )

    result = processor.process_all()

    assert len(result.processed) == 1
    assert len(result.failed) == 1
    assert result.processed[0].note_id == "n-001"
    assert result.failed[0].note_id == "n-002"
    assert "unreachable" in result.failed[0].reason
