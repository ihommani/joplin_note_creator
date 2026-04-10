# src/adapters/joplin/note_repository.py
from datetime import datetime, timezone
from urllib.parse import urlencode

import httpx

from src.ports.note_repository import NoteRepository
from src.domain.model.note import Note, Tag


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
        self._client = httpx.Client(timeout=30.0)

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
        # Step 1: Fetch all tags with pagination
        matching_tags = self._fetch_all_tags_with_prefix(prefix)

        if not matching_tags:
            return []

        # Step 2: Fetch notes for each matching tag, deduplicating by id
        note_ids_seen = set()
        notes = []

        for tag in matching_tags:
            tag_notes = self._fetch_notes_for_tag(tag["id"])
            for note_data in tag_notes:
                if note_data["id"] not in note_ids_seen:
                    note_ids_seen.add(note_data["id"])
                    # Fetch full metadata and tags for this note
                    full_note = self._fetch_note_details(note_data["id"])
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
        url = self._build_url(f"/notes/{note_id}")
        response = self._client.put(url, json={"body": body})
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
        # Step 1: Check if tag already exists (with pagination)
        tag_id = self._find_tag_by_title(tag_title)

        # Step 2: If not found, create it
        if tag_id is None:
            tag_id = self._create_tag(tag_title)

        # Step 3: Attach tag to note
        url = self._build_url(f"/tags/{tag_id}/notes")
        response = self._client.post(url, json={"id": note_id})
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
        url = self._build_url(f"/tags/{tag_id}/notes/{note_id}")
        response = self._client.delete(url)
        response.raise_for_status()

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

    def _epoch_ms_to_datetime(self, epoch_ms: int) -> datetime:
        """
        Convert epoch milliseconds (Joplin format) to datetime.

        Args:
            epoch_ms: Milliseconds since epoch

        Returns:
            datetime object with UTC timezone
        """
        return datetime.fromtimestamp(epoch_ms / 1000, tz=timezone.utc)

    def _fetch_all_tags_with_prefix(self, prefix: str) -> list[dict]:
        """
        Fetch all tags from Joplin and filter by prefix.

        Handles pagination automatically.

        Args:
            prefix: Tag prefix to filter for

        Returns:
            List of tag dicts: {"id": "...", "title": "..."}
        """
        all_tags = []
        page = 1

        while True:
            params = {"page": page, "fields": "id,title"}
            url = self._build_url("/tags", params)
            try:
                response = self._client.get(url)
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

    def _fetch_notes_for_tag(self, tag_id: str) -> list[dict]:
        """
        Fetch all notes for a given tag.

        Handles pagination automatically.

        Args:
            tag_id: ID of the tag

        Returns:
            List of note dicts: {"id": "...", "title": "...", "body": "...", "parent_id": "..."}
        """
        all_notes = []
        page = 1

        while True:
            params = {"page": page, "fields": "id,title,body,parent_id"}
            url = self._build_url(f"/tags/{tag_id}/notes", params)
            response = self._client.get(url)
            response.raise_for_status()

            data = response.json()
            items = data.get("items", [])
            all_notes.extend(items)

            if not data.get("has_more", False):
                break

            page += 1

        return all_notes

    def _fetch_note_details(self, note_id: str) -> Note:
        """
        Fetch full details of a note including all its tags.

        Args:
            note_id: ID of the note

        Returns:
            Note domain object
        """
        # Fetch note metadata
        url = self._build_url(f"/notes/{note_id}", {"fields": "id,title,body,parent_id,created_time,updated_time"})
        response = self._client.get(url)
        response.raise_for_status()
        note_data = response.json()

        # Fetch note tags
        tags = self._fetch_tags_for_note(note_id)

        # Build Note domain object
        return Note(
            id=note_data["id"],
            title=note_data["title"],
            body=note_data["body"],
            folder_id=note_data["parent_id"],
            tags=tags,
            created_time=self._epoch_ms_to_datetime(note_data["created_time"]),
            updated_time=self._epoch_ms_to_datetime(note_data["updated_time"]),
        )

    def _fetch_tags_for_note(self, note_id: str) -> list[Tag]:
        """
        Fetch all tags for a given note.

        Handles pagination automatically.

        Args:
            note_id: ID of the note

        Returns:
            List of Tag domain objects
        """
        all_tags = []
        page = 1

        while True:
            params = {"page": page, "fields": "id,title"}
            url = self._build_url(f"/notes/{note_id}/tags", params)
            response = self._client.get(url)
            response.raise_for_status()

            data = response.json()
            items = data.get("items", [])

            for item in items:
                all_tags.append(Tag(id=item["id"], title=item["title"]))

            if not data.get("has_more", False):
                break

            page += 1

        return all_tags

    def _find_tag_by_title(self, title: str) -> str | None:
        """
        Find a tag by title.

        Handles pagination automatically.

        Args:
            title: Title of the tag to find

        Returns:
            Tag ID if found, None otherwise
        """
        page = 1

        while True:
            params = {"page": page, "fields": "id,title"}
            url = self._build_url("/tags", params)
            response = self._client.get(url)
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

    def _create_tag(self, title: str) -> str:
        """
        Create a new tag.

        Args:
            title: Title of the new tag

        Returns:
            ID of the created tag

        Raises:
            httpx.HTTPStatusError: If the API returns an error
        """
        url = self._build_url("/tags")
        response = self._client.post(url, json={"title": title})
        response.raise_for_status()
        data = response.json()
        return data["id"]
