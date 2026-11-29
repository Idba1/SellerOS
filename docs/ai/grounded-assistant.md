# Grounded Customer Reply Assistant

**Task:** SML-32
**State:** complete internal grounding workflow; runtime generation remains disabled

`apps.assistant.service.generate_grounded_reply` is the single in-process orchestration path for a future reply draft. It passes the minimized, same-store context to the backend-only adapter and then accepts only its structured source selections. The server-side validator renders all visible text from verified current product/variant/price/availability facts; raw provider text is neither returned nor persisted.

The path returns only `draft` or `abstain`, source IDs/timestamps, and warning codes. Ambiguous, foreign, inactive, unsupported, malformed, or injection-shaped selections abstain. Current cached stock is retrieved directly while building each request context; SellerOS has no asynchronous stock-context cache, so it does not invent a stale-after threshold. A later cached/async source would need a separately approved freshness rule before it could enter this workflow.

The mock-first test path uses a synthetic in-memory transport solely to exercise evidence rendering. It has no network path, does not use a real model, and does not establish model quality. The authenticated `/api/v1/assistant/drafts/` endpoint remains fail-closed under SML-31: it rate-limits, redacts/minimizes and logs metadata only, then returns `assistant_unavailable`. The React screen displays that state and has no send, webhook, or automatic-action control.

## Acceptance coverage

| Requirement | Evidence |
| --- | --- |
| Correct grounding and citations | `apps.assistant.tests.test_service.GroundedAssistantServiceTests.test_mock_provider_draft_is_rendered_only_from_verified_sources` |
| Unavailable/current stock | `...test_current_unavailable_stock_is_warned_not_overridden_by_mock` |
| Malformed/injection output | `...test_malformed_or_injection_shaped_mock_output_abstains_without_echoing_it` |
| Cross-store retrieval | `apps.assistant.tests.test_retrieval.AssistantProductStockRetrievalTests.test_foreign_stock_is_not_retrievable_or_disclosed` |
| Free-text redaction | `apps.assistant.tests.test_context.AssistantContextBuilderTests.test_high_confidence_free_text_identifiers_are_redacted_before_future_transfer` |
| Rate limit, deadline, disabled provider | `apps.assistant.tests.test_api.AssistantDraftApiTests` |

There is no live-provider activation, no external message delivery, no customer-contact lookup, and no real-data evaluation in this task.
