"""AI Listing endpoints.

Provides HTTP API for generating and improving rental listings via AI.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.ai import ListingInput, ListingOutput
from app.services.ai_listing import generate_listing, improve_description

router = APIRouter(prefix="/ai/listing", tags=["AI Listing Assistant"])


@router.post("/generate", response_model=ListingOutput)
async def generate_listing_endpoint(
    payload: ListingInput,
    user: User = Depends(get_current_user),
) -> ListingOutput:
    try:
        result = await generate_listing(payload.model_dump(mode="json"))
        return ListingOutput(**result)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
        ) from exc


@router.post("/improve", response_model=ListingOutput)
async def improve_description_endpoint(
    description: str,
    details: ListingInput,
    user: User = Depends(get_current_user),
) -> ListingOutput:
    try:
        result = await improve_description(description, details.model_dump(mode="json"))
        return ListingOutput(**result)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
        ) from exc
