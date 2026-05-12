"""Custom exceptions for MCP Notes."""


class MCP_NotesError(Exception):
    """Base exception for MCP Notes."""

    pass


class NoteNotFoundError(MCP_NotesError):
    """Raised when a note ID is not found."""

    def __init__(self, note_id: str) -> None:
        self.note_id = note_id
        super().__init__(f"Note not found: {note_id}")


class NoteAlreadyExistsError(MCP_NotesError):
    """Raised when attempting to create a note with a duplicate ID."""

    def __init__(self, note_id: str) -> None:
        self.note_id = note_id
        super().__init__(f"Note already exists: {note_id}")


class InvalidNoteDataError(MCP_NotesError):
    """Raised when note data validation fails."""

    def __init__(self, message: str) -> None:
        super().__init__(f"Invalid note data: {message}")


class SearchError(MCP_NotesError):
    """Raised when search operation fails."""

    def __init__(self, message: str) -> None:
        super().__init__(f"Search error: {message}")


class BackendError(MCP_NotesError):
    """Raised when backend operation fails."""

    def __init__(self, message: str) -> None:
        super().__init__(f"Backend error: {message}")
