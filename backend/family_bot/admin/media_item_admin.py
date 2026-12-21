from datetime import timedelta
from functools import cached_property

from django.contrib import admin, messages
from django.core.exceptions import ImproperlyConfigured
from django.db.models import QuerySet
from django.http import HttpRequest
from django.utils.html import format_html

from family_bot.config import media_storage
from family_bot.domain.media import MediaKind
from family_bot.models import MediaItem
from family_bot.services import erase_media
from family_bot.storage.ports import MediaStore, StoreFailed
from family_bot.storage.spaces import SpacesMediaStore

# Long enough to look, short enough that a copied link soon stops working.
LINK_LIFETIME = timedelta(minutes=10)


@admin.register(MediaItem)
class MediaItemAdmin(admin.ModelAdmin):
    """Read-only: photos, videos and PDFs come only from the chat, and show here from the private bucket by short signed
    links. Deleting goes through "Delete for good", which deletes the copy in the bucket too; the plain delete would
    leave it there, so it is turned off."""

    list_display = ("thumbnail", "sent_at", "kind", "author", "caption", "description")
    list_filter = ("kind", "author", ("storage_key", admin.EmptyFieldListFilter))
    list_select_related = ("author",)
    search_fields = ("caption", "description")
    date_hierarchy = "sent_at"
    readonly_fields = ("preview",)
    actions = ("delete_for_good",)

    @cached_property
    def _store(self) -> MediaStore | None:
        """One client for the admin's life: building one for every row of a list is slow. None without the keys,
        so the rows still show (a laptop with no DEV_SPACES_* keys)."""
        try:
            return SpacesMediaStore(media_storage())
        except ImproperlyConfigured:
            return None

    @admin.display(description="")
    def thumbnail(self, item: MediaItem) -> str:
        return self._show(item, height=80)

    @admin.display(description="File")
    def preview(self, item: MediaItem) -> str:
        return self._show(item, height=480)

    def _show(self, item: MediaItem, height: int) -> str:
        if not item.storage_key:
            return "No copy yet"
        if self._store is None:
            return "Storage is not set up"
        url = self._store.link(item.storage_key, LINK_LIFETIME)
        # no-referrer: the bucket's host never learns the admin's address.
        if item.kind == MediaKind.PDF:
            return format_html('<a href="{}" target="_blank" rel="noopener noreferrer">Open PDF</a>', url)
        if item.kind in (MediaKind.PHOTO, MediaKind.IMAGE_FILE):
            return format_html(
                '<a href="{}" target="_blank" rel="noopener noreferrer">'
                '<img src="{}" alt="" loading="lazy" referrerpolicy="no-referrer" style="max-height: {}px"></a>',
                url,
                url,
                height,
            )
        return format_html(
            '<video src="{}" controls preload="metadata" referrerpolicy="no-referrer" style="max-height: {}px"></video>',
            url,
            height,
        )

    @admin.action(description="Delete for good (with the copy in the bucket)", permissions=["delete_for_good"])
    def delete_for_good(self, request: HttpRequest, queryset: QuerySet) -> None:
        if self._store is None:
            self.message_user(request, "Storage is not set up, so nothing was deleted.", messages.ERROR)
            return
        erased, failed = 0, 0
        for item in queryset:
            try:
                erase_media(item, self._store)
                erased += 1
            except StoreFailed:
                failed += 1
        self.message_user(request, f"Deleted {erased} for good.", messages.SUCCESS)
        if failed:
            self.message_user(
                request, f"{failed} kept: the bucket did not delete their copies. Try again.", messages.ERROR
            )

    def has_delete_for_good_permission(self, request: HttpRequest) -> bool:
        # It cannot be undone, so only Viktor and Marina (superusers), never staff who may only look.
        return request.user.is_superuser

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: MediaItem | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: MediaItem | None = None) -> bool:
        return False
