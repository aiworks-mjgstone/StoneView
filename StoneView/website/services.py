import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone

from .mappers import Mappers
from .sharepoint import list_generated_quotes, open_file, upload_quote_files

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

    def _describe_quote(self, quote, files):
        """Adds the expiry and the SharePoint PDF to a quote row.

        A quote is valid for QUOTE_VALID_DAYS from its issue date. files is
        {quote_id: {revision: file}}, or None when SharePoint could not be read.
        """
        issued = quote["created_date"]
        valid_until = issued + timedelta(days=settings.QUOTE_VALID_DAYS) if issued else None
        today = datetime.now(ZoneInfo(settings.BUSINESS_TIME_ZONE)).date()
        expired = bool(valid_until and today > valid_until)
        revisions = (files or {}).get(quote["quote_id"], {})
        # The PDF of the quote's current revision, or the newest one there is
        pdf = revisions.get(quote["revision"]) or (revisions[max(revisions)] if revisions else None)
        return {
            "quote_id": quote["quote_id"],
            "name": quote["quote_name"] or f"Quote {quote['quote_id']}",
            "revision": quote["revision"],
            "issued": issued,
            "valid_until": valid_until,
            "expired": expired,
            "days_left": (valid_until - today).days if valid_until and not expired else None,
            "pdf": pdf,
            # Expired quotes cannot be opened, even though their PDF still exists
            "can_open": bool(pdf) and not expired,
        }

    def customer_quotes(self, customer_id):
        """Returns (quotes, pdfs_unavailable). The quotes are still listed when SharePoint is down."""
        quotes = self.mappers.find_quotes_by_customer(customer_id)
        files, unavailable = None, False
        if quotes:
            try:
                files = list_generated_quotes(customer_id)
            except Exception:
                logger.exception("Could not list quote PDFs for customer %s", customer_id)
                unavailable = True
        return [self._describe_quote(quote, files) for quote in quotes], unavailable

    def customer_quote(self, customer_id, quote_id):
        """One of the customer's quotes with its PDF, or None if it is not theirs."""
        quote = self.mappers.find_quote(customer_id, quote_id)
        if quote is None:
            return None
        return self._describe_quote(quote, list_generated_quotes(customer_id))

    def open_quote_pdf(self, quote):
        return open_file(quote["pdf"]["id"])
