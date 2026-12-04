"""The Django admin page for reports, at /admin/. Useful for removing a bad report."""
from django.contrib import admin

from .models import CommunityReport


@admin.register(CommunityReport)
class CommunityReportAdmin(admin.ModelAdmin):
    list_display = ('kind', 'place', 'name', 'note', 'confirms', 'created_at')
    list_filter = ('kind', 'created_at')
    search_fields = ('note', 'place', 'name')
    readonly_fields = ('id', 'created_at')
    ordering = ('-created_at',)
