from django.contrib import admin

from .models import Block, ConnectionRequest, Report

admin.site.register(ConnectionRequest)
admin.site.register(Block)


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("reported_user", "reporter", "category", "created_at", "reviewed_at")
    list_filter = ("category", "reviewed_at")
    readonly_fields = ("reporter", "reported_user", "category", "details", "created_at")
    search_fields = ("reported_user__username", "reporter__username")

    def save_model(self, request, obj, form, change):
        if change and obj.reviewed_at is None:
            from django.utils import timezone

            obj.reviewed_at = timezone.now()
        super().save_model(request, obj, form, change)
