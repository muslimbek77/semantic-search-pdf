"""Keep uploaded files and persistent vectors in sync with ORM deletions."""
import logging
from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from .models import Document

logger = logging.getLogger(__name__)

@receiver(post_delete, sender=Document)
def cleanup_deleted_document(sender, instance, using, **kwargs):
    """Delete the stored PDF and rebuild the index after the DB commit."""
    file_field = instance.file
    file_name = file_field.name
    storage = file_field.storage

    def cleanup():
        if file_name:
            storage.delete(file_name)
        try:
            from .services.index_manager import rebuild_index
            rebuild_index()
        except Exception:
            logger.exception("O'chirilgan hujjat vektor indeksini yangilab bo'lmadi")

    transaction.on_commit(cleanup, using=using)
