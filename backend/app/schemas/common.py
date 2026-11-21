"""Shared pagination schemas."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


def validate_page(page: int, limit: int) -> tuple[int, int]:
    """Coerce/validate pagination parameters (used in services)."""
    page = max(page, 1)
    limit = min(max(limit, 1), 100)
    return page, limit


class PaginationMeta(BaseModel):
    page: int
    limit: int
    total: int
    total_pages: int = 0

    @classmethod
    def build(cls, page: int, limit: int, total: int) -> PaginationMeta:
        return cls(
            page=page,
            limit=limit,
            total=total,
            total_pages=math.ceil(total / limit) if total else 0,
        )


class Page[T](BaseModel):
    """Standard list envelope: ``{"data": [...], "meta": {...}}``."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    data: Sequence[T]
    meta: PaginationMeta


class Item[T](BaseModel):
    """Standard single-resource envelope: ``{"data": {...}}``."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    data: T



class Message(BaseModel):
    message: str


class CountedStats(BaseModel):
    """Simple numeric stats shared by property list/detail responses."""

    rooms_count: int = Field(default=0)
    beds_count: int = Field(default=0)
    buildings_count: int = Field(default=0)
    units_count: int = Field(default=0)
