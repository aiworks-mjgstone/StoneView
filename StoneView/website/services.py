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

    @staticmethod
    def _phone_digits(phone):
        return "".join(ch for ch in phone or "" if ch.isdigit())

    def _same_phone(self, entered, stored):
        """Compares digits only. Full numbers match on their last 9 digits, so
        0412 345 678 and +61 412 345 678 are the same phone."""
        entered, stored = self._phone_digits(entered), self._phone_digits(stored)
        if not entered or not stored:
            return False
        if len(entered) >= 9 and len(stored) >= 9:
            return entered[-9:] == stored[-9:]
        return entered == stored

    def find_customer(self, email, phone):
        """Returns the customer whose email and phone both match, or None."""
        for customer in self.mappers.find_customers_by_email(email):
            if self._same_phone(phone, customer["phone"]):
                return customer
        return None
