from django.core.files.storage import default_storage
from django.utils import timezone

from .mappers import Mappers


class Services():
    def __init__(self):
        self.mappers = Mappers()

    def create_quote_request(self, data, file=None):
        # The uploaded file is stored on disk; MongoDB keeps only its path
        data["file"] = default_storage.save(f"uploads/{file.name}", file) if file else None
        data["created_at"] = timezone.now()
        return self.mappers.insert_quote_request(data)
