from django.db import models
from django.db.models import Q


class MediaItemManager(models.Manager):
    def waiting_for_copy(self, max_bytes: int) -> models.QuerySet:
        """Kept files with no copy in the bucket yet that may still get one: small enough to download, and not
        failed too often."""
        return self.filter(storage_key="", copy_attempts__lt=self.model.MAX_COPY_ATTEMPTS).filter(
            Q(size_bytes__isnull=True) | Q(size_bytes__lte=max_bytes)
        )
