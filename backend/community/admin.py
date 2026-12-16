from django.contrib import admin

from .models import AdminSession, Author, Emoji, Event, GroupMenu, Partner, SiteSettings


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ["order", "name", "handle", "headline"]
    list_display_links = ["name"]
    list_editable = ["order"]
    search_fields = ["name", "handle", "headline"]


@admin.register(Partner)
class PartnerAdmin(admin.ModelAdmin):
    list_display = ["order", "__str__", "updated"]
    list_editable = ["order"]
    list_display_links = ["__str__"]


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ["__str__", "group", "menu_version"]

    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()


@admin.register(AdminSession)
class AdminSessionAdmin(admin.ModelAdmin):
    list_display = ["name", "username", "sid", "created", "expires", "agent"]
    readonly_fields = ["token"]


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ["ts", "src", "event", "target", "uname"]
    list_filter = ["event", "src", "admin"]
    search_fields = ["target", "uname"]


admin.site.register(GroupMenu)
admin.site.register(Emoji)
