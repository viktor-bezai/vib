import tempfile

from django.core.files.base import ContentFile
from django.test import TestCase, override_settings

from accounts.models import VIBUser

OWNER_LINK = "/api/v1/accounts/resume/download/"


class ResumeDownloadTests(TestCase):
    """The resume button, and the older link with the email that people may have saved."""

    def setUp(self) -> None:
        media = tempfile.TemporaryDirectory()
        self.addCleanup(media.cleanup)
        storages = {
            "default": {
                "BACKEND": "django.core.files.storage.FileSystemStorage",
                "OPTIONS": {"location": media.name},
            },
            "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
        }
        override = override_settings(STORAGES=storages)
        override.enable()
        self.addCleanup(override.disable)

    def add_resume(self, user: VIBUser, content: bytes) -> None:
        user.resume.save("cv.pdf", ContentFile(content))

    def test_both_links_download_the_owners_resume(self) -> None:
        other = VIBUser.objects.create_user("other@example.com")
        self.add_resume(other, b"other")
        owner = VIBUser.objects.create_superuser("owner@example.com")
        self.add_resume(owner, b"owner")

        for link in (OWNER_LINK, f"/api/v1/accounts/resume/{owner.email}/download/"):
            with self.subTest(link=link):
                response = self.client.get(link)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["Content-Type"], "application/pdf")
                self.assertIn("attachment", response["Content-Disposition"])
                self.assertEqual(b"".join(response.streaming_content), b"owner")

    def test_no_owner_or_no_resume_is_not_found(self) -> None:
        self.assertEqual(self.client.get(OWNER_LINK).status_code, 404)
        VIBUser.objects.create_superuser("owner@example.com")
        self.assertEqual(self.client.get(OWNER_LINK).status_code, 404)
