from datetime import datetime
from decimal import Decimal

from django.db import models
from django.db.models import Sum


class AIUsageManager(models.Manager):
    def spent_between(self, start: datetime, end: datetime) -> Decimal:
        """Total USD spent on AI calls made in [start, end)."""
        total = self.filter(created_at__gte=start, created_at__lt=end).aggregate(total=Sum("cost_usd"))["total"]
        return total or Decimal(0)
