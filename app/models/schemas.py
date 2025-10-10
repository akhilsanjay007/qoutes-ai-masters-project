from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class RAGRequest(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: Optional[int] = Field(default=None, ge=1, le=10)


class RetrievedItem(BaseModel):
    text: str
    score: Optional[float] = None
    metadata: Dict[str, Any] = {}


class RAGResponse(BaseModel):
    answer: str
    context: List[RetrievedItem]


class Quote(BaseModel):
    id: Optional[str] = None
    text: str
    author: Optional[str] = None
    source: Optional[str] = None
    categories: List[str] | None = None
    tradition: Optional[str] = None


class RandomQuotesResponse(BaseModel):
    count: int
    items: List[Dict[str, Any]]


class QuoteListResponse(BaseModel):
    page: int
    page_size: int
    total: int
    has_next: bool
    items: List[Dict[str, Any]]


class TraditionsResponse(BaseModel):
    items: List[str]


class CategoryItem(BaseModel):
    name: str
    count: int


class CategoriesResponse(BaseModel):
    total: int
    items: List[CategoryItem]


class AuthorItem(BaseModel):
    name: str
    count: int


class AuthorsResponse(BaseModel):
    total: int
    items: List[AuthorItem]



