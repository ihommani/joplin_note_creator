# Import Custom Tags — Design

**Date:** 2026-05-09

## Problem

The bulk import JSON format has no way to attach arbitrary Joplin tags to created notes. Users who want to pre-tag imported notes (e.g., `kubernetes`, `networking`) must do so manually after import.

## Goal

Add an optional `tags` field to the import JSON entry format. Strings in this list are applied as Joplin tags alongside the existing `fabric_<pattern>` tag.

## Non-goals

- Making `fabric_pattern` optional (notes must still be picked up for fabric processing)
- Tag normalization (tags are applied as-is)
- Changes to the CLI, API router, or Joplin adapter

## Data model change

`src/domain/model/import_entry.py` — add one field:

```python
tags: list[str] = []
```

Optional, defaults to empty list. Fully backward-compatible: existing JSON files without the field continue to work unchanged.

## Service change

`src/domain/services/note_importer.py` — in `_import_single`, build the tag list as:

```python
tag_titles = [f"{FABRIC_TAG_PREFIX}{entry.fabric_pattern}"] + entry.tags
```

No other changes. The adapter's `create_note` already handles creating tags that don't yet exist in Joplin.

## JSON format (updated)

```json
{
  "title": "Connecting to a private GKE cluster",
  "url": "https://...",
  "fabric_pattern": "summarize",
  "notebook": "kubernetes",
  "tags": ["kubernetes", "networking"]
}
```

`tags` is optional. Omitting it is equivalent to `[]`.

## Testing

- Tags in `entry.tags` are passed to `create_note` alongside the fabric tag
- An entry with no `tags` field behaves identically to current behaviour
- Existing tests remain green

## Affected files

| File | Change |
|---|---|
| `src/domain/model/import_entry.py` | Add `tags: list[str] = []` |
| `src/domain/services/note_importer.py` | Merge `entry.tags` into tag list |
| `tests/…` | New test cases for the two scenarios above |
