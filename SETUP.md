# SellerOS Supervisor Kit — setup and operation

1. Open the actual SellerOS root in VS Code (`E:/SellerOS` or `/e/SellerOS` in Git Bash). Check `git status --short --branch`. Do not discard existing changes.
2. Extract AGENTS.md, TASKS.md, PROGRESS.md, REVIEW.md into the repository root. If any already exist, merge intentionally; do not overwrite local instructions. Keep this SETUP.md outside the repository if desired. Check nested AGENTS.md / override files. Start a new Codex conversation rooted at the repository so persistent instructions are discovered.
3. Review the initial task queue and send the bootstrap prompt below to approve it. Codex implements and tests locally, commits changes and pushes only to a verified non-deploying authorized ref. Existing tool approvals still apply; no full-access override is needed.
4. After Codex finishes, send ChatGPT the exact branch, SHA, report path and concise results. ChatGPT can inspect accessible GitHub files/diffs and report evidence; it cannot see local DB, browser, unpushed code, or VS Code session unless you supply evidence. Ask for a review and replacement task/review text. Save the approved changes locally and give Codex the next task.
5. Repeat only for genuine open tasks. Keep completed tasks compact, archive lengthy evidence in docs/testing. Do not deploy until separately authorized; a GitHub push may deploy if configured.

## Bootstrap prompt
Read AGENTS.md, TASKS.md, PROGRESS.md and REVIEW.md from the SellerOS repository root. I approve the initial SUP-01 through SUP-04 batch within its LOCAL_ONLY boundaries and authorize routine local implementation, verification, non-destructive migrations, meaningful commits, and push to a verified non-deploying authorized ref. Check current HEAD and preserve existing changes. Merge existing instructions safely. Execute the approved batch in dependency order, reuse previous evidence, fix recoverable defects, run actual functional checks and record honest results. Update the four files appropriately. Do not deploy, alter hosted data, expose secrets, bypass permissions, or expand ML/provider scope. Do not stop after planning or ask repeated routine approvals. If blocked, complete independent safe work and report the smallest required owner intervention. Return branch, implementation commit SHA, report path, test counts, unresolved blockers, and push/deployment status.

## Everyday prompts (plain chat messages, not Codex built-in commands)
- `next` — execute the next eligible approved task according to AGENTS.md.
- `finish` — execute remaining approved tasks in the current batch, respecting dependencies.
- `resume` — read checkpoint and resume only unfinished work.
- `Read REVIEW.md and fix the approved findings. Retest original failures and update PROGRESS.md.`
- `Local only. Do not deploy.` — restates the default mode.

## Review request to ChatGPT
Review SellerOS on branch [branch] at commit [SHA]. Read TASKS.md, PROGRESS.md, REVIEW.md and [report path]. Compare changed code and evidence with acceptance criteria. Prioritize actual functional correctness and security. Distinguish independently reviewed source from reported local test results. Return only unresolved actionable findings, updated review entries and next task instructions. No deployment authorization.

## Optional automation
A separate Codex SDK/CLI orchestration service can automate handoffs, but is not configured by this kit. It requires its own credentials, permissions, implementation and possibly additional costs. The shared-file process does not automatically start or monitor Codex and cannot remove usage limits. Official docs: https://developers.openai.com/learn/codex and https://developers.openai.com/blog/codex-as-a-platform
