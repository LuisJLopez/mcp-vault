"""Pydantic models for MCP Notes data structures."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class NoteMetadata(BaseModel):
    """Metadata associated with a note."""

    created_at: datetime = Field(
        default_factory=datetime.now, description="Timestamp when note was created"
    )
    updated_at: datetime = Field(
        default_factory=datetime.now, description="Timestamp when note was last updated"
    )
    word_count: int = Field(default=0, description="Number of words in note content")
    char_count: int = Field(default=0, description="Number of characters in note content")
    custom: dict[str, Any] = Field(default_factory=dict, description="Custom metadata fields")


class Note(BaseModel):
    """Represents a single note."""

    note_id: str = Field(description="Unique identifier for the note")
    title: str = Field(description="Note title")
    content: str = Field(description="Note content")
    tags: list[str] = Field(default_factory=list, description="List of tags associated with the note")
    metadata: NoteMetadata = Field(default_factory=NoteMetadata, description="Note metadata")

    model_config = {"json_schema_extra": {"example": {"note_id": "abc123", "title": "My Note"}}}


class NoteCreateRequest(BaseModel):
    """Request model for creating a note."""

    title: str = Field(min_length=1, max_length=500, description="Note title")
    content: str = Field(description="Note content")
    tags: list[str] = Field(
        default_factory=list, max_length=50, description="Optional tags for the note"
    )


class NoteUpdateRequest(BaseModel):
    """Request model for updating a note."""

    content: str | None = Field(None, description="Updated content (optional)")
    tags: list[str] | None = Field(None, description="Updated tags (optional)")


class SearchResult(BaseModel):
    """Result of a search query."""

    note_id: str = Field(description="ID of matching note")
    title: str = Field(description="Note title")
    content: str = Field(description="Note content (truncated if long)")
    tags: list[str] = Field(description="Note tags")
    relevance_score: float = Field(
        ge=0.0, le=1.0, description="Relevance score (0-1, where 1 is best match)"
    )


class SearchResponse(BaseModel):
    """Response for search queries."""

    query: str = Field(description="The search query")
    results: list[SearchResult] = Field(description="List of matching notes")
    total_count: int = Field(ge=0, description="Total number of results")
    limit: int = Field(ge=1, description="Result limit applied")
    query_time_ms: int = Field(ge=0, description="Query execution time in milliseconds")


class NoteListResponse(BaseModel):
    """Response for listing notes."""

    notes: list[Note] = Field(description="List of notes")
    total: int = Field(ge=0, description="Total number of notes")
    limit: int = Field(ge=1, description="Limit applied")


class TagsResponse(BaseModel):
    """Response for getting all tags."""

    tags: list[str] = Field(description="List of all unique tags")
    count: int = Field(ge=0, description="Total number of unique tags")
