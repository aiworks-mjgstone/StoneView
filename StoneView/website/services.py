import logging

from django.utils import timezone

from .mappers import Mappers
from .sharepoint import upload_quote_files

logger = logging.getLogger(__name__)


class Services():
    def __init__(self):
        self.mappers = Mappers()

    def create_quote_request(self, data, files=None):
        # Uploaded files are stored in SharePoint, in a folder named after the
        # customer's email; MongoDB keeps only their links
        data["files"] = []
        data["upload_failed"] = False
        if files:
            try:
                data["files"] = upload_quote_files(data["email"], files)
            except Exception:
                # Keep the quote request even if SharePoint is unavailable
                logger.exception("SharePoint upload failed for quote request from %s", data["email"])
                data["upload_failed"] = True
        data["created_at"] = timezone.now()
        return self.mappers.insert_quote_request(data)
