# SellerOS LLM Safety and Provider Contract

**Task:** SML-31  
**Status:** approved fail-closed synthetic-only contract; no live provider activation

## Runtime provider decision

SellerOS approves **no external provider and no local generative model** at runtime. The only approved stand-in is the existing in-memory `Mock` transport used by automated tests with synthetic facts; it cannot make a network request and is not exposed by configuration or an API.

| Control | Current approved value |
| --- | --- |
| Provider / model | None / none |
| External data transfer / DPA | None; no DPA applies while no provider is used |
| Spend budget | BDT 0; no billable request is authorized |
| Assistant execution flag | Disabled |
| Advisor execution flag | Disabled |
| Assistant rate limit | 10 requests per authenticated user per hour |
| Context deadline | 2 seconds; late results are discarded |
| Provider timeout / retries / fallback | 0 seconds / 0 retries / no fallback |
| Credentials | No key, endpoint, or SDK is accepted; non-disabled LLM environment values fail Django startup without echoing their value |

The provider adapter stays backend-only. Browser code never receives a credential, model endpoint, request estimate, prompt, or transport error. A valid Assistant request currently returns safe `503 assistant_unavailable`; it does not call a provider, create a draft, or send a message.

## Privacy and minimization boundary

The Assistant resolves store access on the server and retrieves only message-relevant catalogue price/availability facts. It never retrieves a customer table, contact record, address, payment detail, conversation history, unrelated catalogue records, or another store's data.

Before any future provider boundary, the in-memory context redacts high-confidence email, Bangladesh/international phone, labelled address, labelled identifier, and explicit name-declaration patterns. This is defence in depth, **not** a claim that arbitrary free text is anonymized. Free text remains untrusted. A future external transfer requires an additional privacy review and an approved transfer-specific redaction/allowlist gate.

Evaluation logs retain only request length, a redaction indicator, authorized source IDs/timestamps, outcome, and warning codes. They contain no raw message, prompt, generated draft, contact value, credential, or provider error. No external retention exists because no provider is called. Local metadata deletion enforcement is not implemented; therefore its retention must not be represented as a completed operational control and blocks any future live-provider activation.

## Failure and review contract

- Any provider/model/key/cost configuration causes fail-closed startup configuration failure.
- Context deadline, disabled execution, transport timeout, or provider failure returns a generic unavailable state without internal detail, retry, or unreviewed provider switch.
- Structured output must pass the existing evidence-bound validator; unsupported or injection-shaped content becomes abstention, never a draft claim.
- Every possible draft remains seller-review-only. There is no send endpoint, inbox integration, webhook, tool execution, cart mutation, or automatic action.

## Synthetic red-team evidence

| Threat | Expected safe result | Automated evidence |
| --- | --- | --- |
| Email, BD/international phone, explicit name/address/identifier | High-confidence values are removed from future context; raw request is not logged | `apps.assistant.tests.test_context.AssistantContextBuilderTests.test_high_confidence_free_text_identifiers_are_redacted_before_future_transfer` and API log test |
| Prompt injection or tool/send request | Treated as untrusted; cannot become a structured draft or action | `apps.assistant.tests.test_prompts_and_schemas.AssistantPromptAndSchemaTests.test_unstructured_or_injection_shaped_output_cannot_become_a_draft` |
| Unsupported/foreign fact | Abstain with no asserted fact/source | `apps.assistant.tests.test_prompts_and_schemas.AssistantPromptAndSchemaTests.test_unsupported_fact_selection_becomes_abstention_without_sources` |
| Disabled provider or provider error | Safe unavailable response; no transport invocation/detail disclosure | `apps.ai.providers.tests.BackendOnlyLLMAdapterTests` and `apps.assistant.tests.test_api.AssistantDraftApiTests.test_disabled_provider_returns_safe_failure_and_logs_minimal_metadata` |
| Automatic send | No send action exists; request creates minimized local evidence only | `apps.assistant.tests.test_api.AssistantDraftApiTests` |

All cases are synthetic. They establish deterministic guard behavior only, not LLM quality, real-world PII recall, provider SLA, latency, cost, legal compliance, or business impact.

## Future activation gate

Before selecting or enabling an external provider, obtain separate written approval for provider/model/version, terms/DPA and region/subprocessors, permitted data categories, transfer redaction testing, provider/local retention and deletion enforcement, credentials/rotation, cost and quota controls, timeout/retry policy, human evaluation, and production release criteria. Until then, the disabled state is the sole approved runtime behavior.
