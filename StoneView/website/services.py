import io
import logging
import re
from datetime import datetime, timedelta, timezone as dt_timezone
from ipaddress import ip_address
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone
from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from .mappers import Mappers
from .sharepoint import (
    MEDIA_HERO, MEDIA_LARGE, approved_location, list_generated_quotes, list_media_images, open_file, open_media_thumbnail,
    upload_approved_quote, upload_quote_files,
)

logger = logging.getLogger(__name__)

# ---- Quote acceptance page ----
# The quote PDFs end with a page of blank lines ("Signed ______", "Name ______",
# ...). Each blank is located by its label, so the values land on the lines even
# if the page layout moves. Label printed on the page -> acceptance form field:
ACCEPTANCE_FIELDS = {
    "Signed": "signature",
    "Site address": "site_address",
    "Name": "name",
    "Contact Name": "contact_name",
    "Date": "date",
    "Contact Mobile": "contact_mobile",
    "Measure Date": "measure_date",
    "Name:": "invoice_name",
    "Address:": "invoice_address",
    "Tel:": "invoice_tel",
    "Email:": "invoice_email",
}
ACCEPTANCE_BLANK = re.compile(r"^(.*?)\s*(_{5,})$")
LABEL_FONT = "Helvetica-Bold"  # what the quote template prints its labels in
VALUE_FONT = "Helvetica"
VALUE_SIZE = 8
SIGNATURE_HEIGHT = 26  # points; the room above the "Signed" line
SIGNATURE_INK = (17, 17, 17)  # colour the signature is printed in


# ---- Quote request confirmation email ----
QUOTE_CONFIRMATION = """Hi {name},

Thank you for your quote request. This email confirms that we have received it.

Request details
Reference number: {reference}
Submitted on: {date}
Files received: {files}

Our team will review your request and get back to you with a quote within {reply_time}. If we need any further information, we will contact you at this email address.

If you have any questions in the meantime, or need to update your request, please contact us at {email} or {phone} and quote your reference number.

Kind regards,
{company}
{website}
"""


# ---- Quote request notification for staff ----
QUOTE_NOTIFICATION = """Hi {staff},

A new quote request has been submitted through the website and is awaiting your review.

Request details
Reference number: {reference}
Customer: {customer}
Contact: {email} | {phone}
Submitted on: {submitted}
Files uploaded: {files}

{review}

This is an automated notification from {sender}.
"""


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
        data["reference"] = self._new_reference()
        request_id = self.mappers.insert_quote_request(data)
        file_names = [file.name for file in files or []]
        try:
            self._queue_quote_confirmation(data, file_names)
        except Exception:
            # The request is saved; only its confirmation email is missing
            logger.exception("Could not queue the confirmation email for quote request %s", data["reference"])
        try:
            self._notify_staff_of_quote_request(data, file_names)
        except Exception:
            logger.exception("Could not notify staff of quote request %s", data["reference"])
        return request_id

    def _new_reference(self):
        """A reference number the customer can quote: QR-<date at the showroom>-<the day's running number>,
        e.g. QR-20261215-003 for the third request of 15 December 2026."""
        day = f"{self.today():%Y%m%d}"
        return f"QR-{day}-{self.mappers.next_quote_request_number(day):03d}"

    def _notify_staff_of_quote_request(self, data, file_names):
        """Adds a notification about the quote request, one per member of staff, to StoneFlow's
        notifications collection. viewed is False until that person has seen it."""
        submitted = data["created_at"].astimezone(ZoneInfo(settings.BUSINESS_TIME_ZONE))
        if data["upload_failed"]:
            files = "The customer's files could not be saved; please ask for them again."
        else:
            files = ", ".join(file_names) or "None"
        # There is no page for a quote request yet; its files are in the customer's SharePoint
        # folder, which is the address of any one of them without the file name
        folder = data["files"][0].rsplit("/", 1)[0] if data["files"] else ""
        review = f"Please review the request and prepare a quote: {folder}" if folder else (
            "Please review the request and prepare a quote."
        )
        submitted_text = f"{submitted:%-d %B %Y, %-I:%M %p}"
        self.mappers.insert_notifications([
            {
                "user": user,
                "reference": data["reference"],
                # What the quoting system's home page lists: a heading, one line under it,
                # and the details shown when the notification is opened
                "title": "New quote request",
                "summary": f"{data['name']} · {data['reference']}",
                "details": [
                    {"label": "Reference", "value": data["reference"]},
                    {"label": "Customer", "value": data["name"]},
                    {"label": "Email", "value": data["email"]},
                    {"label": "Phone", "value": data["phone"]},
                    {"label": "Submitted", "value": submitted_text},
                    {"label": "Files", "value": files},
                ],
                "link": folder,
                "link_label": "Open customer files" if folder else "",
                # The same, as a message in full
                "notification": QUOTE_NOTIFICATION.format(
                    staff=staff,
                    reference=data["reference"],
                    customer=data["name"],
                    email=data["email"],
                    phone=data["phone"],
                    submitted=submitted_text,
                    files=files,
                    review=review,
                    sender=settings.NOTIFICATION_SENDER,
                ),
                "date": data["created_at"],
                "viewed": False,
            }
            for staff, user in settings.QUOTE_NOTIFY_STAFF.items()
        ])

    def _queue_quote_confirmation(self, data, file_names):
        """Queues the email confirming a quote request in StoneFlow's email collection.

        StoneFlow sends it: sent is False until it has.
        """
        if data["upload_failed"]:
            files = f"We could not save your files. Please email them to {settings.BUSINESS_EMAIL}."
        else:
            files = ", ".join(file_names) or "None"
        body = QUOTE_CONFIRMATION.format(
            name=data["name"],
            reference=data["reference"],
            date=f"{self.today():%-d %B %Y}",
            files=files,
            reply_time=settings.QUOTE_REPLY_TIME,
            email=settings.BUSINESS_EMAIL,
            phone=settings.BUSINESS_PHONE,
            company=settings.BUSINESS_NAME,
            website=settings.BUSINESS_WEBSITE,
        )
        self.mappers.insert_email({
            "from": settings.QUOTE_EMAIL_FROM,
            "to": data["email"],
            # The quote request this email confirms (customer-quote-requests.reference)
            "reference": data["reference"],
            "subject": settings.QUOTE_EMAIL_SUBJECT,
            "body": body,
            "sent": False,
        })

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

    def _describe_quote(self, quote, files, approved_locations):
        """Adds the expiry and the SharePoint PDF to a quote row.

        A quote is valid for QUOTE_VALID_DAYS from its issue date. files is
        {quote_id: {revision: file}}, or None when SharePoint could not be read.
        approved_locations is {(quote_id, revision): location} from the quote documents in MongoDB.
        """
        issued = quote["created_date"]
        valid_until = issued + timedelta(days=settings.QUOTE_VALID_DAYS) if issued else None
        today = self.today()
        revisions = (files or {}).get(quote["quote_id"], {})
        # The PDF of the quote's current revision, or the newest one there is
        pdf = revisions.get(quote["revision"]) or (revisions[max(revisions)] if revisions else None)
        # Accepted once its signed copy is recorded on the quote's document in MongoDB
        # (or is found in SharePoint, should that record be missing); it then no longer expires
        approved_quote_location = approved_locations.get((quote["quote_id"], quote["revision"]))
        accepted = bool(pdf and (pdf["approved"] or approved_quote_location))
        expired = bool(valid_until and today > valid_until) and not accepted
        can_open = bool(pdf) and not expired
        return {
            "quote_id": quote["quote_id"],
            "name": quote["quote_name"] or f"Quote {quote['quote_id']}",
            "revision": quote["revision"],
            "issued": issued,
            "valid_until": valid_until,
            "expired": expired,
            "accepted": accepted,
            "approved_quote_location": approved_quote_location,
            "days_left": (valid_until - today).days if valid_until and not expired and not accepted else None,
            "pdf": pdf,
            # Expired quotes cannot be opened, even though their PDF still exists
            "can_open": can_open,
            "can_accept": can_open and not accepted,
        }

    @staticmethod
    def today():
        """Today's date at the showroom."""
        return datetime.now(ZoneInfo(settings.BUSINESS_TIME_ZONE)).date()

    def customer_quotes(self, customer_id):
        """Returns (quotes, pdfs_unavailable). The quotes are still listed when SharePoint is down."""
        quotes = self.mappers.find_quotes_by_customer(customer_id)
        files, unavailable = None, False
        approved_locations = self._approved_locations(customer_id) if quotes else {}
        if quotes:
            try:
                files = list_generated_quotes(customer_id)
            except Exception:
                logger.exception("Could not list quote PDFs for customer %s", customer_id)
                unavailable = True
        return [self._describe_quote(quote, files, approved_locations) for quote in quotes], unavailable

    def customer_quote(self, customer_id, quote_id):
        """One of the customer's quotes with its PDF, or None if it is not theirs."""
        quote = self.mappers.find_quote(customer_id, quote_id)
        if quote is None:
            return None
        return self._describe_quote(quote, list_generated_quotes(customer_id), self._approved_locations(customer_id))

    def _approved_locations(self, customer_id):
        """{(quote_id, revision): approved_quote_location}; empty if MongoDB cannot be read."""
        try:
            return self.mappers.find_approved_quote_locations(customer_id)
        except Exception:
            logger.exception("Could not read approved quote locations for customer %s", customer_id)
            return {}

    def open_quote_pdf(self, quote, signed=False):
        """Starts downloading the quote PDF, or its signed copy."""
        return open_file((quote["pdf"]["approved"] if signed else quote["pdf"])["id"])

    def record_approved_quote(self, quote, location):
        """Saves the signed copy's location as approved_quote_location on the quote's MongoDB document."""
        if not self.mappers.set_approved_quote_location(quote["quote_id"], quote["revision"], location):
            logger.warning(
                "No quote document for quote %s revision %s; approved_quote_location %s was not recorded",
                quote["quote_id"], quote["revision"], location,
            )

    def customer_profile(self, customer_id):
        return self.mappers.find_customer(customer_id)

    def accept_quote(self, quote, data, signature):
        """Writes the acceptance onto the quote PDF and saves it in SharePoint as approved-<name>.

        data holds the validated form values and signature the validated signature image.
        """
        # Trim the signature to its ink so it fills the "Signed" line
        signature = signature.crop(signature.getchannel("A").getbbox())
        # The pad draws in gold on a dark background; on the white page the same
        # strokes are printed in dark ink so the signature stays legible
        ink = Image.new("RGBA", signature.size, SIGNATURE_INK)
        ink.putalpha(signature.getchannel("A"))
        signature = ink
        with open_file(quote["pdf"]["id"]) as original:
            signed = self._stamp_acceptance(original.content, data, signature)
        location = upload_approved_quote(quote["pdf"], signed)
        try:
            self.record_approved_quote(quote, location)
        except Exception:
            # The signed copy is saved; the dashboard still finds it in SharePoint
            logger.exception("Could not record approved_quote_location for quote %s", quote["quote_id"])
        return location

    # ---- Manage gallery: kitchen and bathroom projects ----

    def is_project_section(self, section):
        return section in self.mappers.PROJECT_COLLECTIONS

    def media_images(self):
        """The SharePoint pictures a project can use, newest first."""
        return list_media_images()

    def open_media_thumbnail(self, file_name):
        return open_media_thumbnail(file_name)

    @staticmethod
    def _describe_project(document):
        """A project document in the form the Manage gallery page receives."""
        created = document.get("created_at")
        return {
            "id": str(document["_id"]),
            "title": document.get("title", ""),
            "location": document.get("location", ""),
            "about": document.get("about", ""),
            "pictures": document.get("pictures", []),
            "created_at": created.isoformat() if created else None,
        }

    def projects(self, section):
        return [self._describe_project(document) for document in self.mappers.find_projects(section)]

    def create_project(self, section, data):
        """Saves the project in the section's collection and returns it.

        Only the names of the chosen pictures come from the browser; their
        SharePoint details are looked up here. Raises ValueError, with a message
        for staff, if a chosen picture is no longer in SharePoint.
        """
        pictures = []
        if data["pictures"]:
            available = {image["file_name"]: image for image in list_media_images()}
            gone = [name for name in data["pictures"] if name not in available]
            if gone:
                raise ValueError("These pictures are no longer in SharePoint: " + ", ".join(gone))
            pictures = [available[name] for name in data["pictures"]]
        document = {
            "title": data["title"],
            "location": data["location"],
            "about": data["about"],
            "pictures": pictures,
            "created_at": timezone.now(),
        }
        document["_id"] = self.mappers.insert_project(section, document)
        return self._describe_project(document)

    def delete_project(self, section, project_id):
        return self.mappers.delete_project(section, project_id)

    def homepage_background(self):
        """File name of the picture chosen as the home page's background, or None for the site's own."""
        return self.mappers.find_homepage_background()

    PICTURE_SIZES = {"large": MEDIA_LARGE, "hero": MEDIA_HERO}
    # The picture beside the home page's About text, by its file name in the media folder
    ABOUT_PICTURE = "2025-08-21_DNmwpntx4jS_1.jpg"

    def open_project_picture(self, file_name, size=None):
        """Starts downloading a picture for the public pages, or returns None.

        size is "large" for the galleries' full-screen view, "hero" for the
        home page's background, anything else for the small preview. Only
        pictures that a saved project uses, the home page's background and
        its About picture are served, so visitors cannot reach the rest of
        the media folder.
        """
        if not file_name:
            return None
        if (
            file_name != self.ABOUT_PICTURE
            and not self.mappers.is_project_picture(file_name)
            and file_name != self.mappers.find_homepage_background()
        ):
            return None
        if size in self.PICTURE_SIZES:
            return open_media_thumbnail(file_name, self.PICTURE_SIZES[size])
        return open_media_thumbnail(file_name)

    # ---- Security incidents ----

    # How many of the attempts that led to a block are copied onto the culprit's document
    CULPRIT_ATTEMPTS_KEPT = 20
    # Set once the incidents collection has its index, so it is asked for once per process
    _incidents_indexed = False

    def report_incident(self, method, path, ip, forwarded_for, user_agent):
        """Records a request for an address that is not in urls.py. Returns the time it was recorded at.

        An IP address that keeps doing it is added to the culprits and refused from then on."""
        attempted_at = timezone.now()
        self.mappers.insert_incident({
            "attempted_at": attempted_at,
            "method": method,
            "api_attempted": path,
            # The visitor's address (see Handlers.client_ip); None if it could not be read
            "ip": ip,
            # Set by proxies, and by anyone who cares to; kept beside the connection's own address
            "forwarded_for": forwarded_for,
            "user_agent": user_agent,
        })
        try:
            self._block_repeat_offender(ip, attempted_at)
        except Exception:
            # The incident itself is recorded; the address is looked at again on its next attempt
            logger.exception("Could not check whether %s should be blocked", ip)
        return attempted_at

    def _block_repeat_offender(self, ip, attempted_at):
        """Blocks the address once it has made CULPRIT_ATTEMPTS attempts within CULPRIT_WINDOW_MINUTES."""
        # This machine's own address is never blocked: it is what every visitor would appear
        # as if the proxy stopped passing their address on
        if not ip or ip_address(ip).is_loopback:
            return
        if not Services._incidents_indexed:
            self.mappers.index_incidents()
            Services._incidents_indexed = True
        since = attempted_at - timedelta(minutes=settings.CULPRIT_WINDOW_MINUTES)
        # An address that was blocked before and allowed again starts from a clean count:
        # only what it has done since that block is held against it
        culprit = self.mappers.find_culprit(ip)
        blocked_at = (culprit or {}).get("blocked_at")
        if blocked_at:
            if blocked_at.tzinfo is None:
                blocked_at = blocked_at.replace(tzinfo=dt_timezone.utc)
            since = max(since, blocked_at)
        incidents = self.mappers.find_incidents(ip, since)
        if len(incidents) < settings.CULPRIT_ATTEMPTS:
            return
        blocked = self.mappers.block_culprit(ip, {
            "blocked_at": timezone.now(),
            "offense": (
                f"{len(incidents)} requests for addresses the website does not have "
                f"within {settings.CULPRIT_WINDOW_MINUTES} minutes"
            ),
            "attempts": [
                {
                    "attempted_at": incident["attempted_at"],
                    "method": incident.get("method"),
                    "api_attempted": incident.get("api_attempted"),
                    "user_agent": incident.get("user_agent"),
                }
                for incident in incidents[-self.CULPRIT_ATTEMPTS_KEPT:]
            ],
        })
        if blocked:
            logger.warning("Blocked %s after %d requests for addresses the website does not have", ip, len(incidents))

    def is_blocked(self, ip):
        """Whether the address is among the culprits and has not been allowed again."""
        if not ip:
            return False
        return self.mappers.refuse_culprit(ip, timezone.now())

    def blocked_culprits(self):
        return self.mappers.find_blocked_culprits()

    def allow_culprit(self, ip):
        """Lets a blocked address in again. False if it was not blocked."""
        return self.mappers.allow_culprit(ip, timezone.now())

    @staticmethod
    def _find_acceptance_blanks(page):
        """Returns {field: (x, y, width)}: where each blank line starts, its baseline and its length."""
        blanks = {}

        def visit(text, cm, tm, font_dict, font_size):
            match = ACCEPTANCE_BLANK.match(text.strip())
            if not match or match.group(1) not in ACCEPTANCE_FIELDS:
                return
            label, line = match.groups()
            # Text position in page coordinates: text matrix, then the current transformation
            x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
            y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            start = x + stringWidth(label + " ", LABEL_FONT, font_size)
            blanks[ACCEPTANCE_FIELDS[label]] = (start, y, stringWidth(line, LABEL_FONT, font_size))

        page.extract_text(visitor_text=visit)
        return blanks

    def _stamp_acceptance(self, pdf_bytes, values, signature):
        """Returns the PDF with values written on the blank lines and the signature on "Signed"."""
        reader = PdfReader(io.BytesIO(pdf_bytes))
        for index, page in enumerate(reader.pages):
            blanks = self._find_acceptance_blanks(page)
            if "signature" in blanks:
                break
        else:
            raise LookupError("This quote PDF has no acceptance page")

        buffer = io.BytesIO()
        overlay = canvas.Canvas(buffer, pagesize=(float(page.mediabox.width), float(page.mediabox.height)))
        for field, (x, y, width) in blanks.items():
            if field == "signature":
                scale = min((width - 4) / signature.width, SIGNATURE_HEIGHT / signature.height)
                overlay.drawImage(
                    ImageReader(signature), x + 2, y + 1,
                    signature.width * scale, signature.height * scale, mask="auto",
                )
                continue
            text = values.get(field) or ""
            # Long values are set smaller, down to a readable minimum, then cut
            size = VALUE_SIZE
            while size > 5.5 and stringWidth(text, VALUE_FONT, size) > width - 4:
                size -= 0.5
            while text and stringWidth(text, VALUE_FONT, size) > width - 4:
                text = text[:-1]
            overlay.setFont(VALUE_FONT, size)
            overlay.drawString(x + 2, y + 1.5, text)
        overlay.save()

        writer = PdfWriter()
        writer.append(reader)
        writer.pages[index].merge_page(PdfReader(buffer).pages[0])
        result = io.BytesIO()
        writer.write(result)
        return result.getvalue()
