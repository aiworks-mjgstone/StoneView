import base64
import io
import json
import re
from datetime import datetime
from ipaddress import ip_address
from urllib.parse import unquote

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from PIL import Image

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
            "quote_id": self._quote_id(request.POST.get("quote_id", "")),
        }

    @staticmethod
    def _quote_id(entered):
        """The quote number as typed ("1042" or "#1042"), or None when it is not one."""
        match = re.fullmatch(r"#?\s*(\d{1,9})", entered.strip())
        return int(match.group(1)) if match else None

    def find_customer(self, data):
        """Returns the customer matching the form's email, phone and quote ID, or None."""
        if not data["email"] or not data["phone"] or data["quote_id"] is None:
            return None
        return self.services.find_customer(data["email"], data["phone"], data["quote_id"])

    def customer_quotes(self, customer):
        """Returns (quotes, pdfs_unavailable) for the signed-in customer."""
        return self.services.customer_quotes(int(customer["customer_id"]))

    def customer_quote(self, customer, quote_id):
        """One of the signed-in customer's quotes, or None if it is not theirs."""
        return self.services.customer_quote(int(customer["customer_id"]), quote_id)

    def open_quote_pdf(self, quote, signed=False):
        return self.services.open_quote_pdf(quote, signed)

    def customer_profile(self, customer):
        return self.services.customer_profile(int(customer["customer_id"]))

    def today(self):
        return self.services.today()

    ACCEPTANCE_TEXT_FIELDS = (
        "name", "site_address", "contact_name", "contact_mobile",
        "invoice_name", "invoice_tel", "invoice_address", "invoice_email",
    )
    ACCEPTANCE_REQUIRED = {
        "signature": "your signature",
        "name": "your name",
        "contact_mobile": "a contact mobile number",
        "measure_date": "a measure date from today onwards",
        "invoice_name": "the name of the person or company to invoice",
    }
    DATE_FORMAT = "%d/%m/%Y"

    def read_acceptance_form(self, request):
        """Collects the acceptance form. Dates are formatted as they are printed on the quote."""
        post = request.POST
        # Each value has to fit on one line of the acceptance page
        data = {field: " ".join(post.get(field, "").split())[:120] for field in self.ACCEPTANCE_TEXT_FIELDS}
        data["signature"] = post.get("signature", "")
        # The acceptance date is always today; it is not taken from the browser
        data["date"] = self.today().strftime(self.DATE_FORMAT)
        # Entered as dd/mm/yyyy; kept only if it is a real date from today onwards
        try:
            measure = datetime.strptime(post.get("measure_date", "").strip(), self.DATE_FORMAT).date()
            data["measure_date"] = measure.strftime(self.DATE_FORMAT) if measure >= self.today() else ""
        except ValueError:
            data["measure_date"] = ""
        return data

    def missing_acceptance_fields(self, data):
        """Returns descriptions of the required acceptance fields that are empty or not valid."""
        missing = [label for field, label in self.ACCEPTANCE_REQUIRED.items() if not data[field]]
        if data["invoice_email"]:
            try:
                validate_email(data["invoice_email"])
            except ValidationError:
                missing.append("a valid invoice email address")
        return missing

    SIGNATURE_PREFIX = "data:image/png;base64,"
    MAX_SIGNATURE_BYTES = 1024 * 1024
    MAX_SIGNATURE_PIXELS = 4000

    def read_signature(self, data_url):
        """Validates the signature pad's PNG data URL and returns it as an image.

        Raises ValueError, with a message for the customer, if it is not a PNG,
        is too large or nothing was drawn.
        """
        if not data_url.startswith(self.SIGNATURE_PREFIX):
            raise ValueError("The signature is missing.")
        try:
            raw = base64.b64decode(data_url[len(self.SIGNATURE_PREFIX):], validate=True)
        except ValueError:
            raise ValueError("The signature could not be read.") from None
        if len(raw) > self.MAX_SIGNATURE_BYTES:
            raise ValueError("The signature image is too large.")
        try:
            image = Image.open(io.BytesIO(raw))
            if image.format != "PNG" or max(image.size) > self.MAX_SIGNATURE_PIXELS:
                raise ValueError
            image = image.convert("RGBA")
        except Exception:
            raise ValueError("The signature could not be read.") from None
        # The pad is transparent where nothing was drawn
        if image.getchannel("A").getbbox() is None:
            raise ValueError("Please sign before accepting the quote.")
        return image

    def accept_quote(self, quote, data):
        """Validates the signature, then has the quote signed and saved. Raises ValueError if it is unusable."""
        return self.services.accept_quote(quote, data, self.read_signature(data["signature"]))

    # ---- Manage gallery: kitchen and bathroom projects ----

    PROJECT_LIMITS = {"title": 80, "location": 80, "about": 1200}
    PROJECT_REQUIRED = {"title": "a title", "location": "a location", "about": "a description of the project"}
    MAX_PROJECT_PICTURES = 60

    def is_project_section(self, section):
        return self.services.is_project_section(section)

    def read_project_form(self, request):
        """Collects the project form, sent as JSON. Returns None if the body cannot be read."""
        try:
            body = json.loads(request.body)
        except ValueError:
            return None
        if not isinstance(body, dict):
            return None
        data = {field: str(body.get(field) or "").strip()[:limit] for field, limit in self.PROJECT_LIMITS.items()}
        # Title and location are single lines
        for field in ("title", "location"):
            data[field] = " ".join(data[field].split())
        pictures = body.get("pictures")
        pictures = pictures if isinstance(pictures, list) else []
        # File names only, each once, in the order they were chosen
        data["pictures"] = list(dict.fromkeys(name for name in pictures if isinstance(name, str) and name))
        return data

    def missing_project_fields(self, data):
        """Returns descriptions of the required project fields that are empty."""
        return [label for field, label in self.PROJECT_REQUIRED.items() if not data[field]]

    def media_images(self):
        return self.services.media_images()

    def open_media_thumbnail(self, file_name):
        return self.services.open_media_thumbnail(file_name)

    def projects(self, section):
        return self.services.projects(section)

    def create_project(self, section, data):
        return self.services.create_project(section, data)

    def delete_project(self, section, project_id):
        return self.services.delete_project(section, project_id)

    def open_project_picture(self, file_name, size=None):
        return self.services.open_project_picture(file_name, size)

    def homepage_background(self):
        return self.services.homepage_background()

    # ---- Security incidents ----

    # Addresses that browsers and search engines ask for on their own; a miss is not an incident
    ROUTINE_PATHS = ("/robots.txt", "/sitemap.xml", "/apple-touch-icon", "/.well-known/", "/browserconfig.xml")

    def is_routine_request(self, request):
        return request.path.startswith(self.ROUTINE_PATHS)

    # What marks an unlisted address as a hacker script's, not a mistyped or out-of-date link.
    # Only these are recorded as incidents; any other miss is an ordinary "page not found".
    # Each is looked for in the address as asked for, query string included, in lower case.
    PROBE_PATTERNS = re.compile(
        "|".join((
            # Files of software this site does not run, and files no visitor is ever sent to
            r"\.(php\d?|phtml|asp|aspx|ashx|asmx|jsp|jspx|do|action|cgi|pl|cfm|sh|bash|exe|dll)(\b|$)",
            r"\.(env|ini|conf|config|cfg|ya?ml|toml|sql|sqlite3?|db|bak|backup|old|orig|save|swp|log"
            r"|pem|key|crt|p12|pfx|zip|rar|7z|tar|t?gz|bz2)(\b|$)",
            # Hidden files and folders (/.env, /.git/config, /.aws/credentials)
            r"/\.(?!well-known/)[a-z0-9_]",
            # WordPress, database consoles, server panels and other well-known targets
            r"/(wp-(admin|login|content|includes|json|config)|wordpress|xmlrpc|phpmyadmin|pma|myadmin|adminer"
            r"|mysql|dbadmin|cgi-bin|vendor|phpunit|laravel|telescope|_ignition|_profiler|actuator|jolokia"
            r"|solr|jenkins|manager/html|jmx-console|web-inf|meta-inf|server-status|server-info|hnap1|boaform"
            r"|owa|ecp|autodiscover|remote/login|cpanel|webmail|plesk|console|druid|nacos|geoserver|struts"
            r"|shell|webshell|backdoor|c99|r57|eval-stdin|debug|trace\.axd|elmah\.axd|aws|credentials"
            r"|id_rsa|passwd|shadow|etc/|proc/self)(/|\b|$)",
            # Administration and API addresses, which this site does not have
            r"/(admin|administrator|admins?panel|manage|manager|management|dashboard|login|user/login"
            r"|api|apis|rest|graphql|graphiql|swagger|openapi|api-docs|v[1-9])(/|\b|$)",
            # Climbing out of the site's folders
            r"\.\./|\.\.\\|%2e%2e|%252e|%00",
            # Code and commands smuggled into the address
            r"<script|javascript:|onerror=|union[\s+]+(all[\s+]+)?select|select[\s+].+[\s+]from|sleep\(|benchmark\("
            r"|information_schema|\bor\b[\s+]+1=1|'[\s+]*or[\s+]*'|\$\{|jndi:|base64_decode|\beval\(|system\("
            r"|\bcmd=|\bexec=|;\s*(cat|ls|id|wget|curl)\b|\|\s*(cat|ls|id|wget|curl)\b|php://|file://|data:text",
        ))
    )
    # An unlisted address is only ever opened or submitted to by hand; anything else is a tool at work
    VISITOR_METHODS = ("GET", "HEAD", "POST")

    def is_probe_request(self, request):
        """Whether a request for an unlisted address looks like a hacker script's probe."""
        if request.method not in self.VISITOR_METHODS:
            return True
        asked = request.get_full_path()
        # Looked at as sent and as it reads once decoded, so %2e%2e and ../ are both seen
        return any(self.PROBE_PATTERNS.search(text.lower()) for text in (asked, unquote(asked)))

    @staticmethod
    def client_ip(request):
        """The visitor's IP address, or None if it cannot be read.

        In production nginx passes requests on through a local socket, so the connection has
        no address of its own and the visitor's is in the X-Real-IP header, which nginx sets
        itself. The header is believed only then: on a direct connection anyone could write
        another visitor's address in it and have their attempts recorded against it."""
        address = request.META.get("REMOTE_ADDR") or ""
        try:
            local = not address or ip_address(address).is_loopback
        except ValueError:
            local = False
        if local:
            address = request.META.get("HTTP_X_REAL_IP", "").strip() or address
        try:
            return str(ip_address(address))
        except ValueError:
            return None

    def report_incident(self, request):
        """Records the unlisted address that was requested. Returns the time it was recorded at."""
        return self.services.report_incident(
            request.method,
            # The address as it was asked for, with its query string; cut so a huge one cannot bloat the record
            request.get_full_path()[:2000],
            self.client_ip(request),
            request.META.get("HTTP_X_FORWARDED_FOR", "")[:200] or None,
            request.META.get("HTTP_USER_AGENT", "")[:500] or None,
        )
