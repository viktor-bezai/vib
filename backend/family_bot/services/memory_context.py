from typing import Protocol

from family_bot.models import Memory


class MemoryContext(Protocol):
    """Strategy: which memories the AI sees in a call. If memory grows, only this changes (to a search)."""

    def memories(self) -> list[Memory]: ...


class AllMemories:
    """For one family, all memories fit in a call, until about 150 of them (docs/PLAN.md, "When it grows")."""

    def memories(self) -> list[Memory]:
        return list(Memory.objects.select_related("topic", "about", "said_by").order_by("kind", "created_at"))
