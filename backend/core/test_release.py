import os
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse


class ReleaseIdentityTests(SimpleTestCase):
    def test_version_returns_provider_commit_without_sensitive_configuration(self):
        with patch.dict(os.environ, {"RENDER_GIT_COMMIT": "06e105e1b94ae3196522c2a89f603e5da7db9f44"}, clear=False):
            response = self.client.get(reverse("version"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "service": "selleros-api",
            "release_sha": "06e105e1b94ae3196522c2a89f603e5da7db9f44",
        })
        self.assertNotIn("DATABASE_URL", response.content.decode())
        self.assertIn("no-store", response["Cache-Control"])

    def test_missing_or_invalid_commit_is_reported_as_unknown(self):
        with patch.dict(os.environ, {"RENDER_GIT_COMMIT": "not-a-sha", "GIT_COMMIT_SHA": "also-invalid"}, clear=False):
            response = self.client.get(reverse("version"))
        self.assertEqual(response.json()["release_sha"], "unknown")

    def test_version_rejects_writes(self):
        self.assertEqual(self.client.post(reverse("version")).status_code, 405)
