"""Safe, non-sensitive release identity for deployment diagnostics."""
from __future__ import annotations

import os
import re

from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe


_SHA_PATTERN = re.compile(r"^[0-9a-fA-F]{7,64}$")


def release_sha() -> str:
    """Return the provider-supplied commit SHA, or ``unknown`` if absent.

    Render exposes ``RENDER_GIT_COMMIT`` during a service build/runtime. The
    fallback is intentionally conservative: a missing identity must never be
    replaced by a guessed or source-tree SHA.
    """

    candidate = (
        os.environ.get("RENDER_GIT_COMMIT", "").strip()
        or os.environ.get("GIT_COMMIT_SHA", "").strip()
    )
    return candidate if _SHA_PATTERN.fullmatch(candidate) else "unknown"


@never_cache
@require_safe
def version(request):
    """Expose only public service identity; never include settings or secrets."""

    return JsonResponse({"service": "selleros-api", "release_sha": release_sha()})
