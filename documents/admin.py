from django.contrib import admin
from .models import Document, PageChunk

class PageChunkInline(admin.TabularInline):
    model = PageChunk
    extra = 0
    readonly_fields = ("page_number", "chunk_index", "content", "created_at")

@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "total_pages", "uploaded_at")
    list_filter = ("status",)
    search_fields = ("title", "file_hash")
    inlines = (PageChunkInline,)

admin.site.register(PageChunk)
