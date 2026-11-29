"""Evidence-bound orchestration for a future seller-reviewed draft.

This module has no HTTP, persistence, or provider configuration side effects.
The current runtime policy remains disabled; tests inject only the approved
in-memory mock adapter to verify the complete grounding path.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from apps.ai.providers.adapter import BackendOnlyLLMAdapter

from .context import AssistantReplyContext, FactSource
from .schemas import validate_structured_reply


@dataclass(frozen=True)
class GroundedDraftResult:
    """A validated review result containing no raw provider output."""

    state: str
    draft: str | None
    sources: tuple[FactSource, ...]
    warnings: tuple[str, ...]


def generate_grounded_reply(
    *,
    context: AssistantReplyContext,
    adapter: BackendOnlyLLMAdapter,
    estimated_request_cost_bdt: Decimal,
) -> GroundedDraftResult:
    """Generate only structured selections, then render verified evidence.

    The adapter applies the execution/cost/timeout policy.  Candidate text is
    deliberately never returned, persisted, or logged: the validator accepts
    only schema-conforming source selections and renders safe sentences itself.
    """

    candidate = adapter.generate_draft(
        context=context,
        estimated_request_cost_bdt=estimated_request_cost_bdt,
    )
    validated = validate_structured_reply(context, candidate.text)
    return GroundedDraftResult(
        state=validated.state,
        draft=validated.draft,
        sources=validated.sources,
        warnings=validated.warnings,
    )
