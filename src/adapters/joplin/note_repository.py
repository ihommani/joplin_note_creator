# src/adapters/joplin/note_repository.py
import logging
from datetime import datetime, timezone
from urllib.parse import urlencode

import httpx

from src.ports.note_repository import NoteRepository
from src.domain.model.note import Note, Tag

logger = logging.getLogger("joplin_note_creator.repository")


class JoplinUnavailableError(Exception):
    """Raised when the Joplin Web Clipper service cannot be reached."""

    def __init__(self, base_url: str):
        super().__init__(
            f"Cannot connect to Joplin at {base_url}. "
            "Is the Joplin Web Clipper service running?"
        )
        self.base_url = base_url


class JoplinNoteRepository(NoteRepository):
    """Adapter for Joplin REST API (Web Clipper)."""

    def __init__(self, base_url: str, token: str):
        """
        Initialize the Joplin repository adapter.

        Args:
            base_url: Base URL for Joplin API (e.g., http://localhost:3333)
            token: Joplin API token from Web Clipper settings
        """
        self._base_url = base_url
        self._token = token

    def find_notes_by_tag_prefix(self, prefix: str) -> list[Note]:
        """
        Find all notes that have at least one tag starting with the given prefix.

        Implementation:
        1. Fetch all tags (with pagination)
        2. Filter tags by prefix
        3. For each matching tag, fetch its notes (with pagination)
        4. For each note, fetch its full tag list and metadata
        5. Deduplicate notes (a note may match multiple tags)
        6. Build and return Note domain objects

        Args:
            prefix: Tag prefix to search for (e.g., "fabric_")

        Returns:
            List of Note objects that have at least one matching tag
        """
        with httpx.Client(timeout=30.0) as client:
            matching_tags = self._fetch_all_tags_with_prefix(prefix, client)

            if not matching_tags:
                return []

            note_ids_seen = set()
            notes = []

            for tag in matching_tags:
                tag_notes = self._fetch_notes_for_tag(tag["id"], client)
                for note_data in tag_notes:
                    if note_data["id"] not in note_ids_seen:
                        note_ids_seen.add(note_data["id"])
                        full_note = self._fetch_note_details(note_data["id"], client)
                        notes.append(full_note)

            return notes

    def update_note_body(self, note_id: str, body: str) -> None:
        """
        Update a note's body text.

        Args:
            note_id: ID of the note to update
            body: New body text

        Raises:
            httpx.HTTPStatusError: If the API returns an error
        """
        with httpx.Client(timeout=30.0) as client:
            self._log_request("PUT", f"/notes/{note_id}")
            url = self._build_url(f"/notes/{note_id}")
            response = client.put(url, json={"body": body})
            response.raise_for_status()

    def add_tag(self, note_id: str, tag_title: str) -> None:
        """
        Add a tag to a note, creating the tag if it doesn't exist.

        Implementation:
        1. Fetch all tags (with pagination) to check if tag_title already exists
        2. If not found, create it via POST /tags
        3. Attach the tag to the note via POST /tags/{tag_id}/notes

        Args:
            note_id: ID of the note to tag
            tag_title: Title of the tag to add

        Raises:
            httpx.HTTPStatusError: If the API returns an error
        """
        with httpx.Client(timeout=30.0) as client:
            tag_id = self._find_tag_by_title(tag_title, client)

            if tag_id is None:
                tag_id = self._create_tag(tag_title, client)

            self._log_request("POST", f"/tags/{tag_id}/notes")
            url = self._build_url(f"/tags/{tag_id}/notes")
            response = client.post(url, json={"id": note_id})
            response.raise_for_status()

    def remove_tag(self, note_id: str, tag_id: str) -> None:
        """
        Remove a tag from a note.

        Args:
            note_id: ID of the note
            tag_id: ID of the tag to remove

        Raises:
            httpx.HTTPStatusError: If the API returns an error
        """
        with httpx.Client(timeout=30.0) as client:
            self._log_request("DELETE", f"/tags/{tag_id}/notes/{note_id}")
            url = self._build_url(f"/tags/{tag_id}/notes/{note_id}")
            response = client.delete(url)
            response.raise_for_status()

    def create_note(self, title: str, body: str, notebook_name: str, tag_titles: list[str]) -> str:
        """
        Create a note in a named notebook, attaching the given tags.

        Implementation:
        1. Resolve notebook_name to a folder ID via GET /folders
        2. Create the note via POST /notes
        3. For each tag title, find or create the tag, then attach it to the note

        Args:
            title: Note title
            body: Note body (Markdown)
            notebook_name: Human-readable notebook name to place the note in
            tag_titles: List of tag titles to attach

        Returns:
            ID of the created note

        Raises:
            ValueError: If notebook_name does not match any existing folder
            httpx.HTTPStatusError: If the API returns an error
        """
        with httpx.Client(timeout=30.0) as client:
            folder_id = self._find_folder_by_name(notebook_name, client)
            if folder_id is None:
                raise ValueError(f"Notebook not found: {notebook_name!r}")

            self._log_request("POST", "/notes")
            url = self._build_url("/notes")
            response = client.post(url, json={"title": title, "body": body, "parent_id": folder_id})
            response.raise_for_status()
            note_id = response.json()["id"]

            for tag_title in tag_titles:
                tag_id = self._find_tag_by_title(tag_title, client)
                if tag_id is None:
                    tag_id = self._create_tag(tag_title, client)
                self._log_request("POST", f"/tags/{tag_id}/notes")
                attach_url = self._build_url(f"/tags/{tag_id}/notes")
                attach_response = client.post(attach_url, json={"id": note_id})
                attach_response.raise_for_status()

            return note_id

    # Private helper methods

    def _build_url(self, path: str, params: dict | None = None) -> str:
        """
        Build a URL with the token in query params.

        Args:
            path: API path (e.g., "/tags")
            params: Optional query parameters (token is always added)

        Returns:
            Full URL with token
        """
        if params is None:
            params = {}
        params["token"] = self._token
        query_string = urlencode(params)
        return f"{self._base_url}{path}?{query_string}"

    def _log_request(self, method: str, path: str) -> None:
        """Log an outgoing HTTP request at DEBUG level, omitting the auth token."""
        logger.debug("%s %s", method, path)

    def _epoch_ms_to_datetime(self, epoch_ms: int) -> datetime:
        """
        Convert epoch milliseconds (Joplin format) to datetime.

        Args:
            epoch_ms: Milliseconds since epoch

        Returns:
            datetime object with UTC timezone
        """
        return datetime.fromtimestamp(epoch_ms / 1000, tz=timezone.utc)

    def _fetch_all_tags_with_prefix(self, prefix: str, client: httpx.Client) -> list[dict]:
        """
        Fetch all tags from Joplin and filter by prefix.

        Handles pagination automatically.

        Args:
            prefix: Tag prefix to filter for
            client: Active HTTP client

        Returns:
            List of tag dicts: {"id": "...", "title": "..."}
        """
        all_tags = []
        page = 1

        while True:
            params = {"page": page, "fields": "id,title"}
            self._log_request("GET", "/tags")
            url = self._build_url("/tags", params)
            try:
                response = client.get(url)
            except httpx.ConnectError:
                raise JoplinUnavailableError(self._base_url)
            response.raise_for_status()

            data = response.json()
            items = data.get("items", [])

            # Filter by prefix
            for item in items:
                if item["title"].startswith(prefix):
                    all_tags.append(item)

            if not data.get("has_more", False):
                break

            page += 1

        return all_tags

    def _fetch_notes_for_tag(self, tag_id: str, client: httpx.Client) -> list[dict]:
        """
        Fetch all notes for a given tag.

        Handles pagination automatically.

        Args:
            tag_id: ID of the tag
            client: Active HTTP client

        Returns:
            List of note dicts: {"id": "...", "title": "...", "body": "...", "parent_id": "..."}
        """
        all_notes = []
        page = 1

        while True:
            params = {"page": page, "fields": "id,title,body,parent_id"}
            self._log_request("GET", f"/tags/{tag_id}/notes")
            url = self._build_url(f"/tags/{tag_id}/notes", params)
            response = client.get(url)
            response.raise_for_status()

            data = response.json()
            items = data.get("items", [])
            all_notes.extend(items)

            if not data.get("has_more", False):
                break

            page += 1

        return all_notes

    def _fetch_note_details(self, note_id: str, client: httpx.Client) -> Note:
        """
        Fetch full details of a note including all its tags.

        Args:
            note_id: ID of the note
            client: Active HTTP client

        Returns:
            Note domain object
        """
        self._log_request("GET", f"/notes/{note_id}")
        url = self._build_url(f"/notes/{note_id}", {"fields": "id,title,body,parent_id,created_time,updated_time"})
        response = client.get(url)
        response.raise_for_status()
        note_data = response.json()

        tags = self._fetch_tags_for_note(note_id, client)

        return Note(
            id=note_data["id"],
            title=note_data["title"],
            body=note_data["body"],
            folder_id=note_data["parent_id"],
            tags=tags,
            created_time=self._epoch_ms_to_datetime(note_data["created_time"]),
            updated_time=self._epoch_ms_to_datetime(note_data["updated_time"]),
        )

    def _fetch_tags_for_note(self, note_id: str, client: httpx.Client) -> list[Tag]:
        """
        Fetch all tags for a given note.

        Handles pagination automatically.

        Args:
            note_id: ID of the note
            client: Active HTTP client

        Returns:
            List of Tag domain objects
        """
        all_tags = []
        page = 1

        while True:
            params = {"page": page, "fields": "id,title"}
            self._log_request("GET", f"/notes/{note_id}/tags")
            url = self._build_url(f"/notes/{note_id}/tags", params)
            response = client.get(url)
            response.raise_for_status()

            data = response.json()
            items = data.get("items", [])

            for item in items:
                all_tags.append(Tag(id=item["id"], title=item["title"]))

            if not data.get("has_more", False):
                break

            page += 1

        return all_tags

    def _find_tag_by_title(self, title: str, client: httpx.Client) -> str | None:
        """
        Find a tag by title.

        Handles pagination automatically.

        Args:
            title: Title of the tag to find
            client: Active HTTP client

        Returns:
            Tag ID if found, None otherwise
        """
        page = 1

        while True:
            params = {"page": page, "fields": "id,title"}
            self._log_request("GET", "/tags")
            url = self._build_url("/tags", params)
            response = client.get(url)
            response.raise_for_status()

            data = response.json()
            items = data.get("items", [])

            for item in items:
                if item["title"] == title:
                    return item["id"]

            if not data.get("has_more", False):
                break

            page += 1

        return None

    def _create_tag(self, title: str, client: httpx.Client) -> str:
        """
        Create a new tag.

        Args:
            title: Title of the new tag
            client: Active HTTP client

        Returns:
            ID of the created tag

        Raises:
            httpx.HTTPStatusError: If the API returns an error
        """
        self._log_request("POST", "/tags")
        url = self._build_url("/tags")
        response = client.post(url, json={"title": title})
        response.raise_for_status()
        data = response.json()
        return data["id"]

    def _find_folder_by_name(self, name: str, client: httpx.Client) -> str | None:
        """
        Find a notebook folder by its title.

        Handles pagination automatically.

        Args:
            name: Title of the notebook to find
            client: Active HTTP client

        Returns:
            Folder ID if found, None otherwise
        """
        page = 1

        while True:
            params = {"page": page, "fields": "id,title"}
            self._log_request("GET", "/folders")
            url = self._build_url("/folders", params)
            response = client.get(url)
            response.raise_for_status()

            data = response.json()
            items = data.get("items", [])

            for item in items:
                if item["title"] == name:
                    return item["id"]

            if not data.get("has_more", False):
                break

            page += 1

        return None
