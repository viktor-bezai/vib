from datetime import timedelta

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest
from django.utils.html import format_html

from family_bot.config import media_storage
from family_bot.models import MediaItem
from family_bot.services import erase_media
from family_bot.storage.ports import StoreFailed
from family_bot.storage.spaces import SpacesMediaStore

# Long enough to open and look, short enough that a copied link soon stops working.
LINK_LIFETIME = timedelta(minutes=10)


@admin.register(MediaItem)
class MediaItemAdmin(admin.ModelAdmin):
    """Read-only: photos and videos come only from the chat. Deleting goes through "Delete for good", which deletes
    the copy in the bucket too; the plain delete would leave it there, so it is turned off."""

    list_display = ("sent_at", "kind", "author", "caption", "description", "storage_key")
    list_filter = ("kind", "author", ("storage_key", admin.EmptyFieldListFilter))
    list_select_related = ("author",)
    search_fields = ("caption", "description")
    date_hierarchy = "sent_at"
    readonly_fields = ("copy",)
    actions = ("delete_for_good",)

    @admin.display(description="Copy in the bucket")
    def copy(self, item: MediaItem) -> str:
        if not item.storage_key:
            return "No copy yet."
        url = SpacesMediaStore(media_storage()).link(item.storage_key, LINK_LIFETIME)
        return format_html(
            '<a href="{}" target="_blank" rel="noopener noreferrer">Open (the link works 10 minutes)</a>', url
        )

    @admin.action(description="Delete for good (with the copy in the bucket)")
    def delete_for_good(self, request: HttpRequest, queryset: QuerySet) -> None:
        store = SpacesMediaStore(media_storage())
        erased, failed = 0, 0
        for item in queryset:
            try:
                erase_media(item, store)
                erased += 1
            except StoreFailed:
                failed += 1
        self.message_user(request, f"Deleted {erased} for good.", messages.SUCCESS)
        if failed:
            self.message_user(
                request, f"{failed} kept: the bucket did not delete their copies. Try again.", messages.ERROR
            )

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: MediaItem | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: MediaItem | None = None) -> bool:
        return False
