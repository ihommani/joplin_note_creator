# Import Custom Tags Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an optional `tags: list[str]` field to the import JSON entry, so custom Joplin tags can be applied to notes at import time alongside the existing fabric tag.

**Architecture:** Extend `NoteImportEntry` with a `tags` field (default `[]`), then merge those tags into the `tag_titles` list that `NoteImporter._import_single` passes to `create_note`. No adapter, port, API, or CLI changes required.

**Tech Stack:** Python, Pydantic v2, pytest

---

### Task 1: Add `tags` field to `NoteImportEntry`

**Files:**
- Modify: `src/domain/model/import_entry.py`
- Modify: `tests/unit/domain/model/test_import_entry.py`

- [ ] **Step 1: Write the failing tests**

Add to `tests/unit/domain/model/test_import_entry.py`:

```python
def test_import_entry_defaults_tags_to_empty_list():
    entry = NoteImportEntry(title="My Article", url="https://example.com", fabric_pattern="summarize")
    assert entry.tags == []


def test_import_entry_stores_tags():
    entry = NoteImportEntry(
        title="My Article",
        url="https://example.com",
        fabric_pattern="summarize",
        tags=["kubernetes", "networking"],
    )
    assert entry.tags == ["kubernetes", "networking"]
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/unit/domain/model/test_import_entry.py::test_import_entry_defaults_tags_to_empty_list tests/unit/domain/model/test_import_entry.py::test_import_entry_stores_tags -v
```

Expected: FAIL — `NoteImportEntry` has no `tags` field.

- [ ] **Step 3: Add the field to the model**

Replace the contents of `src/domain/model/import_entry.py` with:

```python
from pydantic import BaseModel


class NoteImportEntry(BaseModel):
    model_config = {"frozen": True}

    title: str
    url: str
    fabric_pattern: str
    notebook: str = "mailbox"
    tags: list[str] = []
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/unit/domain/model/test_import_entry.py -v
```

Expected: all PASS, output pristine.

- [ ] **Step 5: Commit**

```bash
git add src/domain/model/import_entry.py tests/unit/domain/model/test_import_entry.py
git commit -m "feat: add optional tags field to NoteImportEntry"
```

---

### Task 2: Pass custom tags through to `create_note`

**Files:**
- Modify: `src/domain/services/note_importer.py`
- Modify: `tests/functional/test_note_importer.py`

- [ ] **Step 1: Write the failing tests**

Add to `tests/functional/test_note_importer.py`:

```python
def test_custom_tags_are_applied_alongside_fabric_tag():
    importer, repo = make_importer()
    entry = NoteImportEntry(
        title="My Article",
        url="https://example.com",
        fabric_pattern="summarize",
        tags=["kubernetes", "networking"],
    )

    result = importer.import_all([entry])

    note = repo.get(result.created[0].note_id)
    tag_titles = {t.title for t in note.tags}
    assert "fabric_summarize" in tag_titles
    assert "kubernetes" in tag_titles
    assert "networking" in tag_titles


def test_empty_tags_list_does_not_affect_fabric_tag():
    importer, repo = make_importer()
    entry = NoteImportEntry(
        title="My Article",
        url="https://example.com",
        fabric_pattern="summarize",
        tags=[],
    )

    result = importer.import_all([entry])

    note = repo.get(result.created[0].note_id)
    tag_titles = {t.title for t in note.tags}
    assert tag_titles == {"fabric_summarize"}
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/functional/test_note_importer.py::test_custom_tags_are_applied_alongside_fabric_tag tests/functional/test_note_importer.py::test_empty_tags_list_does_not_affect_fabric_tag -v
```

Expected: `test_custom_tags_are_applied_alongside_fabric_tag` FAIL — custom tags not applied. `test_empty_tags_list_does_not_affect_fabric_tag` PASS (coincidentally — `tags=[]` already has no effect). That's fine: the first test failing confirms the feature is missing.

- [ ] **Step 3: Merge `entry.tags` into the tag list**

In `src/domain/services/note_importer.py`, change `_import_single` so the tag list construction reads:

```python
tag_titles = [f"{FABRIC_TAG_PREFIX}{entry.fabric_pattern}"] + list(entry.tags)
```

The full updated method:

```python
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
```

- [ ] **Step 4: Run the full test suite**

```bash
uv run pytest -v
```

Expected: all PASS, output pristine.

- [ ] **Step 5: Commit**

```bash
git add src/domain/services/note_importer.py tests/functional/test_note_importer.py
git commit -m "feat: apply custom tags from import entry alongside fabric tag"
```
