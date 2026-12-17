from django.db import models
from django.db.models import Q


class MediaItemManager(models.Manager):
    def waiting_for_copy(self) -> models.QuerySet:
        """Kept files with no copy in the bucket yet that may still get one (MediaItem.can_be_copied), and have not
        failed too often. Oldest first."""
        return (
            self.filter(storage_key="", copy_attempts__lt=self.model.MAX_COPY_ATTEMPTS)
            .filter(Q(size_bytes__isnull=True) | Q(size_bytes__lte=self.model.MAX_DOWNLOAD_BYTES))
            # Message id breaks ties: an album's photos share one time.
            .order_by("sent_at", "message_id")
        )
