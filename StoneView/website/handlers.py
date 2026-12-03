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
