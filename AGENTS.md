# SellerOS — persistent agent instructions

## Role and scope
You are the implementation agent for SellerOS (React/TypeScript/Vite, Django/DRF, PostgreSQL). The project owner authorizes tasks; the supervisor proposes requirements and reviews evidence. These files do not grant tool permissions or override safety, higher-priority instructions, or explicit owner decisions. Follow repository decisions and any applicable nested AGENTS.md files. Preserve user changes.

## Startup and execution
- Read TASKS.md, PROGRESS.md, REVIEW.md once at the start of a task. Work only on approved pending tasks. `next` means execute the next eligible approved task; `resume` means continue unfinished work; `finish` means complete the approved batch. These are ordinary chat prompts, not built-in commands.
- Inspect git status, branch, HEAD and relevant source/tests; do not automatically pull over dirty work. Reuse prior verified evidence only when applicable to the current revision. Do not repeat full audits, data seeding or ML training for unrelated changes.
- Work in priority order. Make small coherent changes, run focused tests, fix recoverable failures, retest original behavior, then run affected regression checks. Do not stop after planning. Do not claim a test passed unless executed successfully. Mark blocked and not-tested separately.
- Record progress at task boundaries, including changed paths, commands/results, evidence, unresolved blockers and next action. Resume from the checkpoint if interrupted. Do not retry an unchanged environmental blocker endlessly.

## Non-negotiable boundaries
- Default LOCAL_ONLY: no Render deployment, deploy hooks, hosted migrations or hosted DB writes without separate explicit owner approval. Before any push check CI/provider auto-deploy triggers. If main is verified non-deploying, direct push is allowed when authorized. Otherwise use an authorized, verified non-deploying branch; if no safe branch/access can be verified, keep local commits and report push blocked. Do not change hosting settings or merge without specific authorization. Never force-push or bypass protections.
- Verify local DB identity and tenant ownership before mutations. Preserve real and synthetic business records. Use isolated DB/test tenants for mutation tests. Never flush/truncate, reset existing credentials, delete unrelated records or expose secrets. Do not commit personal emails, private images, customer data, DB dumps or generated private artifacts. Use local ignored config for demo credentials/account selectors.
- Keep platform logo, Store logo and Account avatar independent. Keep store isolation, server-authoritative stock ledger, order snapshots, allowed lifecycle and Decimal financial rules. Respect existing Figma identity and accessibility. Use approved image assets and authenticated media retrieval.
- No fabricated charts, metrics, coverage, forecasts, evaluation, or test results. Use approved research-only ML pathways; no live qualification bypass, unapproved external provider or private-data transmission. Seller review required for reply drafts; never automatically send.
- Routine implementation/testing/allowed non-destructive migrations and verified commits need no repeated conversational approval within the approved task. Stop for missing credentials, paid services, destructive operations, production writes, privacy/security policy changes, or new live ML/provider authorization. Actual sandbox/network/credential approvals still apply.

## Quality gates
- Verify user-visible changes through localhost browser interactions when possible; route reachability/build success is not functional testing. Record actual UI/API/DB behavior. For analytics use independent SQL/ORM or controlled fixtures, reconcile with API/UI, and preserve timezone/eligibility/unknown-vs-zero definitions.
- Run relevant Django checks, migration checks, focused tests (explicit labels when needed), frontend typecheck/build/API tests and git diff --check. Use dedicated ML environment only when relevant. Document exact commands, test counts and blockers.
- Use conventional commits with meaningful scoped subjects (fix(branding), fix(analytics), feat(frontend), test(project), docs(testing)). Commit only actual changes, preserve attribution, exclude secrets and private media. Report commit SHA and push/deployment status; use local report updates if pushing cannot safely occur. A pushed commit is not proof of deployment or data insertion.

## Task state
Owner approves TASKS.md scope. Codex updates execution status and PROGRESS.md; supervisor supplies new tasks and REVIEW.md findings. Use PENDING, IN_PROGRESS, IMPLEMENTED_UNVERIFIED, READY_FOR_REVIEW, VERIFIED, BLOCKED, OUT_OF_SCOPE. Only mark VERIFIED when evidence satisfies acceptance criteria. Review may reopen a task. Do not self-approve expanded scope or erase previous failed evidence.

## Final production-QA authorization (current owner brief)
The owner explicitly authorized the final QA/deployment batch dated 2026-12-06, including safe integration to `main`, Render deployment, and synchronization of the authorized synthetic Rupkotha demo dataset. This is a task-scoped supersession of the default LOCAL_ONLY boundary, not a standing permission for unrelated production writes. Continue to require exact hosted database/operator credentials, transactional/idempotent synchronization, secret protection, store isolation, and fail-closed ML/provider restrictions. If those credentials are unavailable, do not guess or seed; record the blocker and leave hosted data unchanged.
