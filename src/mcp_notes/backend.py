"""Abstract and concrete implementations of note backends."""

import uuid
from abc import ABC, abstractmethod
from datetime import datetime

from .errors import (
    InvalidNoteDataError,
    NoteNotFoundError,
)
from .models import Note, NoteCreateRequest, NoteMetadata, SearchResult


def calculate_relevance(query: str, note: Note) -> float:
    """Score how well ``note`` matches ``query`` (lowercase, stripped)."""
    score = 0.0

    if query in note.title.lower():
        score += 0.5
        if note.title.lower().startswith(query):
            score += 0.3

    if query in note.content.lower():
        score += 0.2
        count = note.content.lower().count(query)
        score += min(0.1 * count, 0.1)

    query_tag = query.replace(" ", "-").lower()
    if query_tag in note.tags:
        score += 0.2

    return min(score, 1.0)


class BaseNoteBackend(ABC):
    """Abstract base class for note storage backends."""

    @abstractmethod
    async def create_note(self, request: NoteCreateRequest) -> Note:
        """Create a new note.

        Args:
            request: Note creation request with title, content, and tags.

        Returns:
            The created Note object.

        Raises:
            InvalidNoteDataError: If note data is invalid.
        """
        pass

    @abstractmethod
    async def read_note(self, note_id: str) -> Note:
        """Read a note by ID.

        Args:
            note_id: The unique note identifier.

        Returns:
            The Note object.

        Raises:
            NoteNotFoundError: If the note does not exist.
        """
        pass

    @abstractmethod
    async def update_note(self, note_id: str, content: str | None = None, tags: list[str] | None = None) -> Note:
        """Update a note's content and/or tags.

        Args:
            note_id: The unique note identifier.
            content: New content (optional).
            tags: New tags (optional).

        Returns:
            The updated Note object.

        Raises:
            NoteNotFoundError: If the note does not exist.
            InvalidNoteDataError: If update data is invalid.
        """
        pass

    @abstractmethod
    async def delete_note(self, note_id: str) -> bool:
        """Delete a note.

        Args:
            note_id: The unique note identifier.

        Returns:
            True if deletion was successful.

        Raises:
            NoteNotFoundError: If the note does not exist.
        """
        pass

    @abstractmethod
    async def search_notes(
        self, query: str, tags: list[str] | None = None, limit: int = 50
    ) -> tuple[list[SearchResult], int]:
        """Search notes by text query and optional tag filters.

        Args:
            query: The search query string.
            tags: Optional list of tags to filter by.
            limit: Maximum number of results to return.

        Returns:
            Tuple of (SearchResult list, total_count).

        Raises:
            SearchError: If search operation fails.
            InvalidNoteDataError: If query is empty or invalid.
        """
        pass

    @abstractmethod
    async def list_notes(self, limit: int = 100) -> tuple[list[Note], int]:
        """List all notes with optional limit.

        Args:
            limit: Maximum number of notes to return.

        Returns:
            Tuple of (Note list, total_count).
        """
        pass

    @abstractmethod
    async def rename_note(self, note_id: str, new_title: str) -> Note:
        """Rename a note (update its title).

        Args:
            note_id: The unique note identifier.
            new_title: The new title (non-empty).

        Returns:
            The updated Note object.

        Raises:
            NoteNotFoundError: If the note does not exist.
            InvalidNoteDataError: If new_title is empty.
        """
        pass

    @abstractmethod
    async def add_tags(self, note_id: str, tags: list[str]) -> Note:
        """Add tags to a note.

        Args:
            note_id: The unique note identifier.
            tags: Tags to add.

        Returns:
            The updated Note object.

        Raises:
            NoteNotFoundError: If the note does not exist.
        """
        pass

    @abstractmethod
    async def get_tags(self) -> list[str]:
        """Get all unique tags in the vault.

        Returns:
            Sorted list of all unique tag strings.
        """
        pass


class InMemoryBackend(BaseNoteBackend):
    """In-memory implementation of note backend (v0.1.0 default).

    This implementation stores all notes in memory using a dictionary.
    Suitable for development and testing. Data is lost on server restart.
    """

    def __init__(self) -> None:
        """Initialize the in-memory backend."""
        self._notes: dict[str, Note] = {}

    async def create_note(self, request: NoteCreateRequest) -> Note:
        """Create a new note in memory.

        Args:
            request: Note creation request.

        Returns:
            The created Note.

        Raises:
            InvalidNoteDataError: If request data is invalid.
        """
        # Validate request
        if not request.title.strip():
            raise InvalidNoteDataError("Note title cannot be empty")
        if not request.content.strip():
            raise InvalidNoteDataError("Note content cannot be empty")

        # Generate unique ID
        note_id = str(uuid.uuid4())

        # Create metadata
        now = datetime.now()
        metadata = NoteMetadata(
            created_at=now,
            updated_at=now,
            word_count=len(request.content.split()),
            char_count=len(request.content),
        )

        # Create note
        note = Note(
            note_id=note_id,
            title=request.title.strip(),
            content=request.content.strip(),
            tags=sorted({tag.strip().lower() for tag in request.tags if tag.strip()}),
            metadata=metadata,
        )

        self._notes[note_id] = note
        return note

    async def read_note(self, note_id: str) -> Note:
        """Read a note from memory.

        Args:
            note_id: The note ID.

        Returns:
            The Note object.

        Raises:
            NoteNotFoundError: If note not found.
        """
        if note_id not in self._notes:
            raise NoteNotFoundError(note_id)
        return self._notes[note_id]

    async def update_note(self, note_id: str, content: str | None = None, tags: list[str] | None = None) -> Note:
        """Update a note in memory.

        Args:
            note_id: The note ID.
            content: New content (optional).
            tags: New tags (optional).

        Returns:
            The updated Note.

        Raises:
            NoteNotFoundError: If note not found.
            InvalidNoteDataError: If update data is invalid.
        """
        if note_id not in self._notes:
            raise NoteNotFoundError(note_id)

        note = self._notes[note_id]

        if content is not None:
            if not content.strip():
                raise InvalidNoteDataError("Content cannot be empty")
            note.content = content.strip()
            note.metadata.word_count = len(note.content.split())
            note.metadata.char_count = len(note.content)

        if tags is not None:
            note.tags = sorted({tag.strip().lower() for tag in tags if tag.strip()})

        note.metadata.updated_at = datetime.now()
        return note

    async def rename_note(self, note_id: str, new_title: str) -> Note:
        """Rename a note in memory.

        Args:
            note_id: The note ID.
            new_title: New title string.

        Returns:
            The updated Note.

        Raises:
            NoteNotFoundError: If note not found.
            InvalidNoteDataError: If new_title is empty.
        """
        if note_id not in self._notes:
            raise NoteNotFoundError(note_id)
        new_title = new_title.strip()
        if not new_title:
            raise InvalidNoteDataError("New title cannot be empty")
        note = self._notes[note_id]
        note.title = new_title
        note.metadata.updated_at = datetime.now()
        return note

    async def delete_note(self, note_id: str) -> bool:
        """Delete a note from memory.

        Args:
            note_id: The note ID.

        Returns:
            True if deletion succeeded.

        Raises:
            NoteNotFoundError: If note not found.
        """
        if note_id not in self._notes:
            raise NoteNotFoundError(note_id)
        del self._notes[note_id]
        return True

    async def search_notes(
        self, query: str, tags: list[str] | None = None, limit: int = 50
    ) -> tuple[list[SearchResult], int]:
        """Search notes by text and optional tags.

        Args:
            query: Search query string.
            tags: Optional tag filter.
            limit: Max results.

        Returns:
            Tuple of (SearchResult list, total_count).

        Raises:
            SearchError: If search fails.
            InvalidNoteDataError: If query is empty.
        """
        if not query.strip():
            raise InvalidNoteDataError("Search query cannot be empty")

        query_lower = query.strip().lower()
        tag_filter = {tag.strip().lower() for tag in tags} if tags else set()

        results: list[SearchResult] = []

        for note in self._notes.values():
            # Apply tag filter: note must include every requested tag
            if tag_filter and not tag_filter.issubset(note.tags):
                continue

            # Calculate relevance score
            relevance = calculate_relevance(query_lower, note)
            if relevance > 0:
                # Truncate content for display
                truncated_content = note.content[:200] + "..." if len(note.content) > 200 else note.content
                results.append(
                    SearchResult(
                        note_id=note.note_id,
                        title=note.title,
                        content=truncated_content,
                        tags=note.tags,
                        relevance_score=relevance,
                    )
                )

        # Sort by relevance (descending)
        results.sort(key=lambda r: r.relevance_score, reverse=True)

        # Apply limit
        total_count = len(results)
        results = results[:limit]

        return results, total_count

    async def list_notes(self, limit: int = 100) -> tuple[list[Note], int]:
        """List all notes.

        Args:
            limit: Max notes to return.

        Returns:
            Tuple of (Note list, total_count).
        """
        all_notes = list(self._notes.values())
        total_count = len(all_notes)
        return all_notes[:limit], total_count

    async def add_tags(self, note_id: str, tags: list[str]) -> Note:
        """Add tags to a note.

        Args:
            note_id: The note ID.
            tags: Tags to add.

        Returns:
            The updated Note.

        Raises:
            NoteNotFoundError: If note not found.
        """
        if note_id not in self._notes:
            raise NoteNotFoundError(note_id)

        note = self._notes[note_id]
        normalized_tags = {tag.strip().lower() for tag in tags if tag.strip()}
        note.tags = sorted(set(note.tags) | normalized_tags)
        note.metadata.updated_at = datetime.now()
        return note

    async def get_tags(self) -> list[str]:
        """Get all unique tags.

        Returns:
            Sorted list of all unique tags.
        """
        all_tags: set[str] = set()
        for note in self._notes.values():
            all_tags.update(note.tags)
        return sorted(all_tags)
