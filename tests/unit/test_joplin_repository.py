# tests/unit/test_joplin_repository.py
import pytest
from datetime import datetime, timezone
from unittest.mock import Mock, patch, MagicMock
import httpx

from src.adapters.joplin.note_repository import JoplinNoteRepository, JoplinUnavailableError
from src.domain.model.note import Note, Tag


NOW_EPOCH_MS = 1767225600000  # 2026-01-01 00:00:00 UTC in milliseconds
NOW_DT = datetime(2026, 1, 1, tzinfo=timezone.utc)


class TestDatetimeConversion:
    def test_converts_epoch_milliseconds_to_datetime(self):
        """Convert epoch milliseconds to datetime with UTC timezone"""
        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        dt = repo._epoch_ms_to_datetime(NOW_EPOCH_MS)
        assert dt == NOW_DT

    def test_handles_zero_epoch(self):
        """Epoch 0 should convert to 1970-01-01"""
        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        dt = repo._epoch_ms_to_datetime(0)
        assert dt == datetime(1970, 1, 1, tzinfo=timezone.utc)


class TestUrlBuilding:
    def test_builds_correct_base_url_with_token(self):
        """Verify token is included in query params"""
        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="my-token")
        url = repo._build_url("/tags")
        assert url == "http://localhost:3333/tags?token=my-token"

    def test_builds_url_with_existing_query_params(self):
        """Preserve existing params and add token"""
        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="my-token")
        url = repo._build_url("/tags", {"fields": "id,title"})
        assert url == "http://localhost:3333/tags?fields=id%2Ctitle&token=my-token"

    def test_builds_url_with_page_param(self):
        """Include page parameter for pagination"""
        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="my-token")
        url = repo._build_url("/tags", {"page": 2})
        assert url == "http://localhost:3333/tags?page=2&token=my-token"


class TestFindNotesByTagPrefix:
    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_finds_notes_with_matching_tag_prefix(self, mock_client_class):
        """Find notes where at least one tag starts with prefix"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        def mock_get(url, **kwargs):
            response = Mock()
            if "/tags" in url and "/notes" not in url:
                # GET /tags
                response.json.return_value = {
                    "items": [
                        {"id": "tag-1", "title": "fabric_summarize"},
                        {"id": "tag-2", "title": "to_read"},
                    ],
                    "has_more": False,
                }
            elif "/tags/tag-1/notes" in url:
                # GET /tags/tag-1/notes
                response.json.return_value = {
                    "items": [
                        {
                            "id": "note-1",
                            "title": "Article",
                            "body": "Content here",
                            "parent_id": "folder-1",
                        }
                    ],
                    "has_more": False,
                }
            elif "/notes/note-1/tags" in url:
                # GET /notes/note-1/tags
                response.json.return_value = {
                    "items": [{"id": "tag-1", "title": "fabric_summarize"}],
                    "has_more": False,
                }
            elif "/notes/note-1" in url:
                # GET /notes/note-1
                response.json.return_value = {
                    "id": "note-1",
                    "title": "Article",
                    "body": "Content here",
                    "parent_id": "folder-1",
                    "created_time": NOW_EPOCH_MS,
                    "updated_time": NOW_EPOCH_MS,
                }
            return response

        mock_client.get.side_effect = mock_get

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        notes = repo.find_notes_by_tag_prefix("fabric_")

        assert len(notes) == 1
        assert notes[0].id == "note-1"
        assert notes[0].title == "Article"
        assert notes[0].body == "Content here"
        assert notes[0].folder_id == "folder-1"
        assert len(notes[0].tags) == 1
        assert notes[0].tags[0].title == "fabric_summarize"
        assert notes[0].created_time == NOW_DT
        assert notes[0].updated_time == NOW_DT

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_filters_tags_by_prefix(self, mock_client_class):
        """Only consider tags that match the prefix"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        def mock_get(url, **kwargs):
            response = Mock()
            if "/tags" in url and "/notes" not in url:
                # GET /tags returns all tags
                response.json.return_value = {
                    "items": [
                        {"id": "tag-1", "title": "fabric_summarize"},
                        {"id": "tag-2", "title": "to_read"},
                        {"id": "tag-3", "title": "fabric_youtube"},
                    ],
                    "has_more": False,
                }
            elif "/tags/tag-1/notes" in url or "/tags/tag-3/notes" in url:
                # GET /tags/{fabric tag}/notes returns empty
                response.json.return_value = {"items": [], "has_more": False}
            elif "/tags/tag-2/notes" in url:
                # GET /tags/tag-2/notes (to_read) should not be called
                raise AssertionError("Should not fetch notes for non-matching tag")
            return response

        mock_client.get.side_effect = mock_get

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        notes = repo.find_notes_by_tag_prefix("fabric_")

        assert notes == []
        # Verify we called /tags at least once
        mock_client.get.assert_called()

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_handles_pagination_in_tag_fetch(self, mock_client_class):
        """Fetch all pages of tags when has_more=true"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        tags_page1 = Mock()
        tags_page1.json.return_value = {
            "items": [{"id": "tag-1", "title": "fabric_summarize"}],
            "has_more": True,
        }

        tags_page2 = Mock()
        tags_page2.json.return_value = {
            "items": [{"id": "tag-2", "title": "fabric_youtube"}],
            "has_more": False,
        }

        # For each tag, return empty notes
        notes_response = Mock()
        notes_response.json.return_value = {"items": [], "has_more": False}

        mock_client.get.side_effect = [
            tags_page1,
            tags_page2,
            notes_response,
            notes_response,
        ]

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        notes = repo.find_notes_by_tag_prefix("fabric_")

        assert len(notes) == 0
        # Verify we made multiple calls for pagination
        assert mock_client.get.call_count >= 2

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_deduplicates_notes_from_multiple_tags(self, mock_client_class):
        """If a note matches multiple tags, include it only once"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        def mock_get(url, **kwargs):
            response = Mock()
            if "/tags" in url and "/notes" not in url:
                # GET /tags
                response.json.return_value = {
                    "items": [
                        {"id": "tag-1", "title": "fabric_summarize"},
                        {"id": "tag-2", "title": "fabric_youtube"},
                    ],
                    "has_more": False,
                }
            elif "/tags/tag-1/notes" in url or "/tags/tag-2/notes" in url:
                # Both tags return same note
                response.json.return_value = {
                    "items": [
                        {
                            "id": "note-1",
                            "title": "Multi-tag note",
                            "body": "Content",
                            "parent_id": "folder-1",
                        }
                    ],
                    "has_more": False,
                }
            elif "/notes/note-1/tags" in url:
                # GET /notes/note-1/tags - returns both tags
                response.json.return_value = {
                    "items": [
                        {"id": "tag-1", "title": "fabric_summarize"},
                        {"id": "tag-2", "title": "fabric_youtube"},
                    ],
                    "has_more": False,
                }
            elif "/notes/note-1" in url:
                # GET /notes/note-1
                response.json.return_value = {
                    "id": "note-1",
                    "title": "Multi-tag note",
                    "body": "Content",
                    "parent_id": "folder-1",
                    "created_time": NOW_EPOCH_MS,
                    "updated_time": NOW_EPOCH_MS,
                }
            return response

        mock_client.get.side_effect = mock_get

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        notes = repo.find_notes_by_tag_prefix("fabric_")

        assert len(notes) == 1
        assert notes[0].id == "note-1"
        assert len(notes[0].tags) == 2

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_returns_empty_list_when_no_matching_tags(self, mock_client_class):
        """Return empty list if no tags match prefix"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        tags_response = Mock()
        tags_response.json.return_value = {
            "items": [
                {"id": "tag-1", "title": "to_read"},
                {"id": "tag-2", "title": "archived"},
            ],
            "has_more": False,
        }

        mock_client.get.return_value = tags_response

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        notes = repo.find_notes_by_tag_prefix("fabric_")

        assert notes == []

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_raises_http_error_on_non_2xx_response(self, mock_client_class):
        """Raise HTTPStatusError if Joplin returns error"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        error_response = Mock(spec=httpx.Response)
        error_response.status_code = 401
        error_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Unauthorized", request=Mock(), response=error_response
        )

        mock_client.get.return_value = error_response

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="bad-token")
        with pytest.raises(httpx.HTTPStatusError):
            repo.find_notes_by_tag_prefix("fabric_")

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_raises_joplin_unavailable_error_on_connection_refused(self, mock_client_class):
        """Raise JoplinUnavailableError with base_url context when Joplin is unreachable"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client
        mock_client.get.side_effect = httpx.ConnectError("Connection refused")

        repo = JoplinNoteRepository(base_url="http://localhost:41184", token="token")
        with pytest.raises(JoplinUnavailableError) as exc_info:
            repo.find_notes_by_tag_prefix("fabric_")
        assert "localhost:41184" in str(exc_info.value)


class TestUpdateNoteBody:
    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_updates_note_body(self, mock_client_class):
        """Update note body via PUT /notes/{id}"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        response = Mock()
        response.json.return_value = {"id": "note-1"}
        mock_client.put.return_value = response

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        repo.update_note_body("note-1", "New body text")

        mock_client.put.assert_called_once()
        call_args = mock_client.put.call_args
        assert "note-1" in call_args[0][0]
        assert call_args[1]["json"] == {"body": "New body text"}

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_raises_http_error_on_update_failure(self, mock_client_class):
        """Raise HTTPStatusError if update fails"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        error_response = Mock(spec=httpx.Response)
        error_response.status_code = 404
        error_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Not Found", request=Mock(), response=error_response
        )

        mock_client.put.return_value = error_response

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        with pytest.raises(httpx.HTTPStatusError):
            repo.update_note_body("missing-note", "New body")


class TestAddTag:
    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_adds_existing_tag_to_note(self, mock_client_class):
        """Attach existing tag to note via POST /tags/{tag_id}/notes"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        # Mock GET /tags to find existing tag
        tags_response = Mock()
        tags_response.json.return_value = {
            "items": [{"id": "tag-1", "title": "to_read"}],
            "has_more": False,
        }

        # Mock POST /tags/{tag_id}/notes
        attach_response = Mock()

        mock_client.get.return_value = tags_response
        mock_client.post.return_value = attach_response

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        repo.add_tag("note-1", "to_read")

        # Should call GET /tags
        mock_client.get.assert_called()
        # Should call POST /tags/{tag_id}/notes
        mock_client.post.assert_called_once()
        call_args = mock_client.post.call_args
        assert "tag-1" in call_args[0][0]
        assert call_args[1]["json"] == {"id": "note-1"}

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_creates_new_tag_before_attaching(self, mock_client_class):
        """Create tag if it doesn't exist, then attach"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        # Mock GET /tags (tag doesn't exist)
        tags_response = Mock()
        tags_response.json.return_value = {"items": [], "has_more": False}

        # Mock POST /tags to create
        create_response = Mock()
        create_response.json.return_value = {"id": "tag-new", "title": "new_tag"}

        # Mock POST /tags/{tag_id}/notes to attach
        attach_response = Mock()

        mock_client.get.return_value = tags_response
        mock_client.post.side_effect = [create_response, attach_response]

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        repo.add_tag("note-1", "new_tag")

        # Should call GET /tags, POST /tags, and POST /tags/{tag_id}/notes
        assert mock_client.get.call_count >= 1
        assert mock_client.post.call_count == 2

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_handles_pagination_when_checking_for_existing_tag(self, mock_client_class):
        """Fetch all pages of tags to find existing tag"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        # Page 1: no match
        tags_page1 = Mock()
        tags_page1.json.return_value = {
            "items": [{"id": "tag-1", "title": "to_read"}],
            "has_more": True,
        }

        # Page 2: found it
        tags_page2 = Mock()
        tags_page2.json.return_value = {
            "items": [{"id": "tag-2", "title": "my_new_tag"}],
            "has_more": False,
        }

        # Mock POST /tags/{tag_id}/notes
        attach_response = Mock()

        mock_client.get.side_effect = [tags_page1, tags_page2]
        mock_client.post.return_value = attach_response

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        repo.add_tag("note-1", "my_new_tag")

        # Should paginate through tags until found
        assert mock_client.get.call_count >= 2
        mock_client.post.assert_called_once()

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_raises_http_error_on_tag_creation_failure(self, mock_client_class):
        """Raise HTTPStatusError if tag creation fails"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        tags_response = Mock()
        tags_response.json.return_value = {"items": [], "has_more": False}

        error_response = Mock(spec=httpx.Response)
        error_response.status_code = 400
        error_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Bad Request", request=Mock(), response=error_response
        )

        mock_client.get.return_value = tags_response
        mock_client.post.return_value = error_response

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        with pytest.raises(httpx.HTTPStatusError):
            repo.add_tag("note-1", "new_tag")


class TestRemoveTag:
    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_removes_tag_from_note(self, mock_client_class):
        """Remove tag via DELETE /tags/{tag_id}/notes/{note_id}"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        response = Mock()
        mock_client.delete.return_value = response

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        repo.remove_tag("note-1", "tag-1")

        mock_client.delete.assert_called_once()
        call_args = mock_client.delete.call_args
        assert "tag-1" in call_args[0][0]
        assert "note-1" in call_args[0][0]

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_raises_http_error_on_deletion_failure(self, mock_client_class):
        """Raise HTTPStatusError if deletion fails"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        error_response = Mock(spec=httpx.Response)
        error_response.status_code = 404
        error_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Not Found", request=Mock(), response=error_response
        )

        mock_client.delete.return_value = error_response

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        with pytest.raises(httpx.HTTPStatusError):
            repo.remove_tag("note-1", "tag-1")


class TestCreateNote:
    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_creates_note_in_named_notebook(self, mock_client_class):
        """Resolve folder by name, POST /notes with correct fields, return note ID"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        folders_response = Mock()
        folders_response.json.return_value = {
            "items": [{"id": "folder-1", "title": "mailbox"}],
            "has_more": False,
        }
        create_response = Mock()
        create_response.json.return_value = {"id": "note-new"}

        mock_client.get.return_value = folders_response
        mock_client.post.return_value = create_response

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        repo.add_tag = Mock()

        note_id = repo.create_note("My Article", "https://example.com", "mailbox", ["fabric_summarize"])

        assert note_id == "note-new"
        post_args = mock_client.post.call_args
        assert post_args[1]["json"]["title"] == "My Article"
        assert post_args[1]["json"]["body"] == "https://example.com"
        assert post_args[1]["json"]["parent_id"] == "folder-1"

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_attaches_each_tag_after_creating_note(self, mock_client_class):
        """Call add_tag for each tag_title after note creation"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        folders_response = Mock()
        folders_response.json.return_value = {
            "items": [{"id": "folder-1", "title": "mailbox"}],
            "has_more": False,
        }
        create_response = Mock()
        create_response.json.return_value = {"id": "note-new"}

        mock_client.get.return_value = folders_response
        mock_client.post.return_value = create_response

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        repo.add_tag = Mock()

        repo.create_note("My Article", "https://example.com", "mailbox", ["fabric_summarize"])

        repo.add_tag.assert_called_once_with("note-new", "fabric_summarize")

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_raises_value_error_when_notebook_not_found(self, mock_client_class):
        """Raise ValueError if folder name doesn't exist in Joplin"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        folders_response = Mock()
        folders_response.json.return_value = {
            "items": [{"id": "folder-1", "title": "inbox"}],
            "has_more": False,
        }
        mock_client.get.return_value = folders_response

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")

        with pytest.raises(ValueError, match="mailbox"):
            repo.create_note("My Article", "https://example.com", "mailbox", ["fabric_summarize"])

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_searches_all_folder_pages(self, mock_client_class):
        """Paginate through /folders until folder is found"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        page1 = Mock()
        page1.json.return_value = {
            "items": [{"id": "folder-1", "title": "inbox"}],
            "has_more": True,
        }
        page2 = Mock()
        page2.json.return_value = {
            "items": [{"id": "folder-2", "title": "mailbox"}],
            "has_more": False,
        }
        create_response = Mock()
        create_response.json.return_value = {"id": "note-new"}

        mock_client.get.side_effect = [page1, page2]
        mock_client.post.return_value = create_response

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        repo.add_tag = Mock()

        note_id = repo.create_note("My Article", "https://example.com", "mailbox", ["fabric_summarize"])

        assert note_id == "note-new"
        assert mock_client.get.call_count == 2
        post_args = mock_client.post.call_args
        assert post_args[1]["json"]["parent_id"] == "folder-2"
