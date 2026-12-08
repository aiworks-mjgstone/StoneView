from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from .services import Services


class Handlers():
    def __init__(self):
        self.services = Services()

    REQUIRED_FIELDS = ("name", "phone", "email")

    def read_quote_form(self, request):
        """Collects the contact form fields, trimmed of surrounding whitespace."""
        post = request.POST
        return {
            "name": post.get("name", "").strip(),
            "phone": post.get("phone", "").strip(),
            "email": post.get("email", "").strip(),
            "site_address": post.get("site_address", "").strip(),
            "project": post.get("project", "").strip(),
            "material": post.get("material", "").strip(),
            "description": post.get("message", "").strip(),
        }

    def missing_fields(self, data):
        """Returns the required fields that were left empty or are not valid."""
        missing = [field for field in self.REQUIRED_FIELDS if not data[field]]
        if data["email"]:
            try:
                validate_email(data["email"])
            except ValidationError:
                missing.append("email")
        return missing

    def request_quote(self, request, data=None):
        if data is None:
            data = self.read_quote_form(request)
        return self.services.create_quote_request(data, request.FILES.getlist("files"))

    def read_track_form(self, request):
        """Collects the track-order form fields."""
        return {
            "email": request.POST.get("email", "").strip(),
            "phone": request.POST.get("phone", "").strip(),
        }

    def find_customer(self, data):
        """Returns the customer matching the form's email and phone, or None."""
        if not data["email"] or not data["phone"]:
            return None
        return self.services.find_customer(data["email"], data["phone"])

    def customer_quotes(self, customer):
        """Returns (quotes, pdfs_unavailable) for the signed-in customer."""
        return self.services.customer_quotes(int(customer["customer_id"]))

    def customer_quote(self, customer, quote_id):
        """One of the signed-in customer's quotes, or None if it is not theirs."""
        return self.services.customer_quote(int(customer["customer_id"]), quote_id)

    def open_quote_pdf(self, quote):
        return self.services.open_quote_pdf(quote)
