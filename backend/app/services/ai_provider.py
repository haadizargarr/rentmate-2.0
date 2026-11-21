"""AI provider abstraction, OpenAI implementation, and deterministic Mock fallback.

The provider is responsible for sending a prompt to the LLM and returning the raw response
as a string. Errors are wrapped in ``AIProviderError`` which callers can translate
into user-friendly HTTP errors.
"""

from __future__ import annotations

import contextlib
import json
import logging
import re
from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class AIProviderError(RuntimeError):
    """Raised when the underlying LLM request fails or is mis-configured."""


class BaseAIProvider(ABC):
    @abstractmethod
    async def chat(self, messages: list[dict[str, str]]) -> str:
        """Send a chat request and return the assistant's reply.

        ``messages`` follows the OpenAI chat format:
        ``[{"role": "system|user|assistant", "content": "..."}, ...]``.
        """


class OpenAIProvider(BaseAIProvider):
    def __init__(self) -> None:
        if not settings.OPENAI_API_KEY:
            raise AIProviderError("OpenAI API key not configured (OPENAI_API_KEY missing)")
        self.api_key = settings.OPENAI_API_KEY
        self.model = settings.AI_MODEL
        self.timeout = float(settings.AI_REQUEST_TIMEOUT_SECONDS)

    async def chat(self, messages: list[dict[str, str]]) -> str:
        """Send chat messages to OpenAI Chat Completions API."""
        try:
            # If the openai package is installed, use it; otherwise use httpx directly.
            try:
                from openai import APIError, AsyncOpenAI, RateLimitError, TimeoutError

                client = AsyncOpenAI(api_key=self.api_key, timeout=self.timeout)
                response = await client.chat.completions.create(
                    model=self.model,
                    messages=messages,  # type: ignore[arg-type]
                )
                return response.choices[0].message.content or ""
            except ImportError:
                # Direct HTTP client to OpenAI chat completions
                headers = {
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                }
                payload: dict[str, Any] = {
                    "model": self.model,
                    "messages": messages,
                }
                async with httpx.AsyncClient(timeout=self.timeout) as http_client:
                    res = await http_client.post(
                        "https://api.openai.com/v1/chat/completions",
                        headers=headers,
                        json=payload,
                    )
                    res.raise_for_status()
                    data = res.json()
                    choices = data.get("choices", [])
                    if not choices:
                        raise AIProviderError("OpenAI returned no completion choices.") from None
                    content = choices[0].get("message", {}).get("content", "")
                    return str(content) if content else ""
            except (APIError, RateLimitError, TimeoutError) as exc:
                logger.error("OpenAI API error: %s", exc)
                raise AIProviderError(str(exc)) from exc
        except httpx.HTTPStatusError as exc:
            logger.error("OpenAI HTTP status error: %s", exc)
            raise AIProviderError(f"OpenAI HTTP error {exc.response.status_code}") from exc
        except httpx.TimeoutException as exc:
            logger.error("OpenAI request timed out: %s", exc)
            raise AIProviderError("OpenAI request timed out") from exc
        except AIProviderError:
            raise
        except Exception as exc:
            logger.error("Unexpected error in OpenAI provider: %s", exc)
            raise AIProviderError(str(exc)) from exc


class MockAIProvider(BaseAIProvider):
    """Deterministic, high-quality Mock AI provider for local testing and offline fallback.

    Produces structured, schema-compliant completions tailored to each assistant
    without requiring external network requests or paid third-party API subscriptions.
    """

    async def chat(self, messages: list[dict[str, str]]) -> str:
        system_msg = messages[0].get("content", "") if messages else ""
        user_msg = messages[1].get("content", "") if len(messages) > 1 else ""

        # Assistant 4: Rental Support Assistant
        if (
            "RentMate AI Rental Support Assistant" in system_msg
            or "RentMate AI Rental Support Assistant" in user_msg
            or "Authoritative RentMate Knowledge:" in user_msg
        ):
            logger.info("[AI Provider: MOCK] Generating rental support response")
            return self._mock_support(user_msg)

        # Assistant 3: Rental & Expense Assistant (Finance)
        if "RentMate AI Rental & Expense Assistant" in system_msg:
            logger.info("[AI Provider: MOCK] Generating financial explanation response")
            return self._mock_finance(user_msg)

        # Assistant 2: Roommate Compatibility Assistant
        if (
            "Roommate Compatibility Advisor" in system_msg
            or "compatibility_estimate" in system_msg
            or "Profile A" in user_msg
        ):
            logger.info("[AI Provider: MOCK] Generating roommate compatibility response")
            return self._mock_compatibility(user_msg)

        # Assistant 1: Rental Listing Assistant
        if (
            "selling_points" in system_msg
            or "rental listing copywriter" in user_msg.lower()
        ):
            logger.info("[AI Provider: MOCK] Generating deterministic rental listing response")
            return self._mock_listing(user_msg)

        # Generic JSON or text fallback
        logger.info("[AI Provider: MOCK] Generating generic mock completion")
        if "json" in system_msg.lower():
            return json.dumps({
                "message": "Mock completion generated successfully.",
                "status": "ok",
            })
        return (
            "This is a deterministic mock AI response generated by RentMate for local development."
        )

    def _mock_listing(self, user_msg: str) -> str:
        prop_data: dict[str, Any] = {}
        match = re.search(r"\{.*\}", user_msg, re.DOTALL)
        if match:
            with contextlib.suppress(json.JSONDecodeError):
                prop_data = json.loads(match.group(0))

        prop_type = str(prop_data.get("property_type") or "Apartment")
        location = str(prop_data.get("location") or "Prime Residential Neighborhood")
        rent = prop_data.get("monthly_rent")
        if isinstance(rent, (int, float, Decimal)):
            rent_str = f"₹{rent:,.2f}"
        elif rent:
            rent_str = f"₹{rent}"
        else:
            rent_str = "Competitive Price"

        bedrooms = prop_data.get("bedrooms") or 2
        bathrooms = prop_data.get("bathrooms") or 1
        furnishing = str(prop_data.get("furnishing_status") or "Furnished")
        amenities = prop_data.get("amenities") or []
        if not isinstance(amenities, list):
            amenities = []

        amenities_summary = ", ".join(amenities[:4]) if amenities else "parking and security"

        is_improve = "Original description:" in user_msg
        if is_improve:
            title = f"Upgraded {furnishing} {bedrooms}BHK {prop_type} in {location}"
            desc = (
                f"An exceptional rental opportunity in {location}. This upgraded "
                f"{furnishing.lower()} {prop_type.lower()} features {bedrooms} generous "
                f"bedroom(s) and {bathrooms} bathroom(s), designed for comfortable living. "
                f"Features include quality finishes, natural light, and premium conveniences. "
                f"Offered at {rent_str}/month with immediate occupancy available."
            )
        else:
            title = f"Bright & Modern {bedrooms}BHK {prop_type} in {location}"
            desc = (
                f"Experience contemporary living in this beautiful {furnishing.lower()} "
                f"{prop_type.lower()} located in {location}. The home features {bedrooms} bright "
                f"bedroom(s) and {bathrooms} well-maintained bathroom(s). Residents enjoy quality "
                f"amenities including {amenities_summary}. Available for rent at {rent_str}/month. "
                f"Close to transit, grocery markets, and prime neighborhood destinations."
            )

        summary = (
            f"Well-appointed {furnishing.lower()} {bedrooms}-bedroom {prop_type.lower()} in "
            f"{location} available at {rent_str}/month."
        )
        selling_points = [
            f"Desirable location in {location}",
            f"{bedrooms} spacious bedroom(s) with abundant natural light",
            f"{furnishing} interior ready for quick move-in",
            "Convenient access to local transit and daily amenities",
        ]

        return json.dumps({
            "title": title,
            "description": desc,
            "summary": summary,
            "selling_points": selling_points,
            "variations": [
                f"Executive {bedrooms}-Bed {prop_type} in {location}",
                f"Cozy & Connected {bedrooms}BHK Living in {location}",
            ],
        })

    def _mock_compatibility(self, user_msg: str) -> str:
        data_a: dict[str, Any] = {}
        data_b: dict[str, Any] = {}
        match_a = re.search(
            r"--- Profile A ---\s*(\{.*?\})\s*--- Profile B ---", user_msg, re.DOTALL
        )
        match_b = re.search(r"--- Profile B ---\s*(\{.*?\})", user_msg, re.DOTALL)
        if match_a and match_b:
            with contextlib.suppress(json.JSONDecodeError):
                data_a = json.loads(match_a.group(1))
                data_b = json.loads(match_b.group(1))

        clean_a = str(data_a.get("cleanliness") or "Tidy / Regular Cleaning").lower()
        clean_b = str(data_b.get("cleanliness") or "Tidy / Regular Cleaning").lower()
        sleep_a = str(data_a.get("sleep_schedule") or "Flexible Schedule").lower()
        sleep_b = str(data_b.get("sleep_schedule") or "Flexible Schedule").lower()
        guests_a = str(data_a.get("guests_expectation") or "Occasional Guests").lower()
        guests_b = str(data_b.get("guests_expectation") or "Occasional Guests").lower()

        compatible_preferences = [
            "Consistent expectations for keeping communal living spaces tidy.",
            "Shared respect for quiet hours and personal relaxation time.",
        ]
        potential_conflicts: list[str] = []
        differences_to_discuss: list[str] = []
        score = 80

        is_clean_aligned = (
            clean_a == clean_b
            or ("clean" in clean_a and "clean" in clean_b)
            or ("tidy" in clean_a and "tidy" in clean_b)
        )
        if is_clean_aligned:
            compatible_preferences.append(
                "Aligned hygiene standards and chore expectations for shared spaces."
            )
            score += 4
        else:
            differences_to_discuss.append(
                "Agreeing on a shared chore schedule for kitchen and common area cleaning."
            )

        is_sleep_aligned = (
            sleep_a == sleep_b
            or ("night" in sleep_a and "night" in sleep_b)
            or ("early" in sleep_a and "early" in sleep_b)
        )
        if is_sleep_aligned:
            compatible_preferences.append(
                "Complementary daily sleep schedules and morning routines."
            )
            score += 4
        else:
            potential_conflicts.append(
                "Contrasting sleep routines (night owl vs early riser) may require quiet hours."
            )
            differences_to_discuss.append("Agreeing on weeknight quiet hours after 10 PM.")
            score -= 4

        if guests_a == guests_b:
            compatible_preferences.append(
                "Aligned expectations regarding visitor frequency and social hosting."
            )
            score += 4
        else:
            potential_conflicts.append(
                "Different preferences regarding weekend guests and visitor hosting."
            )
            differences_to_discuss.append(
                "Giving advance notice to roommates before hosting overnight guests."
            )
            score -= 4

        recommendations = [
            "Establish a clear roommate living agreement covering quiet hours and visitor rules.",
            "Create a shared household expense tracker for communal essentials and supplies.",
            "Hold a brief monthly check-in to proactively resolve any minor living frictions.",
        ]

        score = max(55, min(95, score))

        fallback_conflict = (
            "Minor variations in daily schedules that can be coordinated with open discussion."
        )
        return json.dumps({
            "overall_summary": (
                "Based on voluntarily provided living preferences, Profile A and Profile B "
                "demonstrate strong lifestyle compatibility with complementary living habits."
            ),
            "compatible_preferences": compatible_preferences,
            "potential_conflicts": potential_conflicts or [fallback_conflict],
            "differences_to_discuss": (
                differences_to_discuss
                or ["Establishing shared household supply purchasing guidelines."]
            ),
            "recommendations": recommendations,
            "compatibility_estimate": score,
        })

    def _mock_finance(self, user_msg: str) -> str:
        summary: dict[str, Any] = {}
        match = re.search(r"Authoritative Financial Records:\s*(\{.*?\})", user_msg, re.DOTALL)
        if match:
            with contextlib.suppress(json.JSONDecodeError):
                summary = json.loads(match.group(1))

        total_paid = summary.get("total_rent_paid", "₹0.00")
        total_outstanding = summary.get("total_rent_outstanding", "₹0.00")
        total_overdue = summary.get("total_rent_overdue", "₹0.00")
        next_payment = summary.get("next_payment", "None scheduled")
        deposit_held = summary.get("security_deposit_held", "₹0.00")
        deposit_agreed = summary.get("security_deposit_agreed", "₹0.00")
        net_balance = summary.get("net_household_balance", "₹0.00 (Settled up)")
        completed_settlements = summary.get("completed_settlements", "₹0.00")

        overdue_note = (
            f" (including {total_overdue} overdue)."
            if total_overdue != "$0.00"
            else " with zero overdue dues.\n"
        )

        return (
            "Here is a summary of your rental and household finances based on your records:\n\n"
            f"• **Rent Payments & Dues**: You have paid a total of {total_paid} towards your rent. "
            f"Your current outstanding balance is {total_outstanding}{overdue_note}"
            f"• **Next Rent Obligation**: {next_payment}.\n"
            f"• **Security Deposits**: Your landlord is holding {deposit_held} in security deposit "
            f"(agreed: {deposit_agreed}). Deposits are tracked separately from monthly rent.\n"
            f"• **Shared Household Ledger**: Your current net balance is {net_balance}.\n"
            f"• **Settlements**: You have completed {completed_settlements} in settlements.\n\n"
            "All figures reflect verified database ledger entries in your account."
        )

    def _mock_support(self, user_msg: str) -> str:
        role = "Tenant"
        role_match = re.search(r"Authenticated User Role:\s*(\w+)", user_msg)
        if role_match:
            role = role_match.group(1).title()

        question = "general platform usage"
        q_match = re.search(r"User Question:\s*([^\n]+)", user_msg)
        if q_match:
            question = q_match.group(1).strip()

        feature = "Dashboard"
        steps = [
            "Navigate to the relevant section from the primary sidebar navigation.",
            "Click the primary action button to open the management form.",
            "Enter the required details and click Save or Submit.",
        ]
        limitations = None

        q_lower = question.lower()
        if "property" in q_lower or "building" in q_lower or "unit" in q_lower:
            feature = "Properties"
            if role in ("Tenant", "Roommate"):
                limitations = "Property creation is restricted to Property Owners and Managers."
                answer = (
                    f"As a {role}, adding or editing properties is restricted. {limitations} "
                    "You can view your assigned accommodation under your Tenancy details."
                )
                steps = ["View your assigned accommodation under Tenants -> My Tenancy."]
            else:
                answer = (
                    "To manage properties in RentMate, open the Properties section to add "
                    "buildings, units, rooms, and beds."
                )
                steps = [
                    "Open the 'Properties' tab in the sidebar.",
                    "Click '+ Add Property' to register a new property.",
                    "Click on any property card to view the hierarchy tree.",
                ]
        elif "expense" in q_lower or "split" in q_lower or "settle" in q_lower:
            feature = "Shared Expenses"
            answer = (
                "In RentMate, roommates can track shared bills and settle balances easily. "
                "Expenses can be split equally, by exact amount, or by percentage."
            )
            steps = [
                "Navigate to 'Shared Expenses' in the sidebar.",
                "Ensure your household is selected in the dropdown.",
                "Click '+ Record Shared Expense' to enter the bill amount and participants.",
                "View net balances on the dashboard and click 'Record Settlement' once paid.",
            ]
        elif "maintenance" in q_lower or "repair" in q_lower or "sink" in q_lower:
            feature = "Maintenance"
            answer = (
                "RentMate provides a complete maintenance lifecycle to report issues and "
                "track repairs."
            )
            steps = [
                "Go to 'Maintenance' in the sidebar navigation.",
                "Click '+ New Request' to create a ticket with category and description.",
                "Property managers and owners will acknowledge the ticket and update its status.",
            ]
        elif "roommate" in q_lower or "compatib" in q_lower or "match" in q_lower:
            feature = "Roommate Match AI"
            answer = (
                "The Roommate Compatibility Assistant helps roommates assess lifestyle alignment. "
                "Comparisons require mutual affirmative consent from both users."
            )
            steps = [
                "Open 'Roommate Match AI' from the sidebar.",
                "Under 'Preferences', update your living habits and toggle consent ON.",
                "Under 'Compatibility', select a consenting candidate and click 'Compare'.",
            ]
        elif "rent" in q_lower or "pay" in q_lower or "deposit" in q_lower or "finance" in q_lower:
            feature = "Finance"
            answer = (
                "The Finance workspace tracks rent charges, payment allocations, receipts, "
                "and security deposits."
            )
            steps = [
                "Navigate to 'Finance' from the sidebar navigation.",
                "Review the Charges, Payments, and Deposits tabs.",
                "Use the AI Finance Assistant for conversational breakdowns of your dues.",
            ]
        else:
            answer = (
                f"Here is how to use RentMate as a {role}: You have access to your dashboard, "
                "active tenancies, household management, and AI assistants via the sidebar."
            )

        return json.dumps({
            "answer": answer,
            "relevant_feature": feature,
            "suggested_steps": steps,
            "related_features": ["Dashboard", "Notifications", "AI Rental Support"],
            "clarification_needed": None,
            "limitations": limitations,
        })


def get_ai_provider() -> BaseAIProvider:
    """Resolve and instantiate the appropriate AI provider.

    Resolution order:
    1. If ``AI_ENABLED`` is False -> raises ``AIProviderError``.
    2. If ``AI_PROVIDER`` is "openai":
       - If ``OPENAI_API_KEY`` is set -> returns ``OpenAIProvider()`` (Live AI).
       - If ``OPENAI_API_KEY`` is missing:
         - If ``AI_FALLBACK_ENABLED`` is True -> returns ``MockAIProvider()`` (Fallback).
         - If ``AI_FALLBACK_ENABLED`` is False -> raises ``AIProviderError`` (Strict mode).
    3. If ``AI_PROVIDER`` is "mock" / "fallback" / "local" -> returns ``MockAIProvider()``.
    4. Otherwise -> raises ``AIProviderError`` for unsupported provider.
    """
    if not settings.AI_ENABLED:
        raise AIProviderError("AI integration is disabled (AI_ENABLED=False)")

    provider_name = settings.AI_PROVIDER.lower().strip()

    if provider_name == "openai":
        if settings.OPENAI_API_KEY and settings.OPENAI_API_KEY.strip():
            logger.info("[AI Provider: LIVE] Using OpenAI provider (model: %s)", settings.AI_MODEL)
            return OpenAIProvider()

        if getattr(settings, "AI_FALLBACK_ENABLED", True):
            logger.info(
                "[AI Provider: MOCK/FALLBACK] OPENAI_API_KEY is not configured; "
                "using deterministic MockAIProvider"
            )
            return MockAIProvider()

        raise AIProviderError("OpenAI API key not configured (OPENAI_API_KEY missing)")

    if provider_name in ("mock", "fallback", "local", "test"):
        logger.info("[AI Provider: MOCK] Operating in deterministic MockAIProvider mode")
        return MockAIProvider()

    raise AIProviderError(f"Unsupported AI provider: {settings.AI_PROVIDER}")
