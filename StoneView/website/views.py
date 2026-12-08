import logging

from . import security_token
from .handlers import Handlers
from django.contrib import messages
from django.http import Http404, StreamingHttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

logger = logging.getLogger(__name__)

"""Pages Redirects"""


def home(request):
    return render(request, "homepage.html")


def signin(request):
    return render(request, "signin.html")


def track_order(request):
    return render(request, "track_order.html")


# Signed-in pages are never stored by the browser, so the Back button cannot
# bring them back after sign-out
@never_cache
def customer_dashboard(request):
    if request.method == "POST":
        return track_order_signin(request)
    customer = security_token.read_customer(request)
    if customer is None:
        # Not signed in, or the sign-in has expired
        return redirect("track_order")
    quotes, pdfs_unavailable = Handlers().customer_quotes(customer)
    response = render(
        request,
        "customer.html",
        {
            "customer_name": customer["customer_name"],
            "quotes": quotes,
            "pdfs_unavailable": pdfs_unavailable,
        },
    )
    # Each page load pushes the idle time-out back
    return security_token.sign_in(request, response, customer, customer["signed_in_at"])


def _open_quote(request, quote_id):
    """Returns (customer, quote) for a quote the signed-in customer may open.

    customer is None when nobody is signed in. Raises Http404 when the quote is
    not theirs, has expired or has no PDF.
    """
    customer = security_token.read_customer(request)
    if customer is None:
        return None, None
    quote = Handlers().customer_quote(customer, quote_id)
    if quote is None or not quote["can_open"]:
        raise Http404("Quote not available")
    return customer, quote


@require_GET
@never_cache
def quote_pdf(request, quote_id):
    """Streams the quote's PDF from SharePoint. The browser displays it; ?download=1 saves it instead."""
    customer, quote = _open_quote(request, quote_id)
    if customer is None:
        return redirect("track_order")
    upstream = Handlers().open_quote_pdf(quote)
    response = StreamingHttpResponse(upstream.iter_content(chunk_size=64 * 1024), content_type="application/pdf")
    # Release the SharePoint connection when the download ends or is abandoned
    response._resource_closers.append(upstream.close)
    if upstream.headers.get("Content-Length"):
        response["Content-Length"] = upstream.headers["Content-Length"]
    response.headers["Content-Disposition"] = (
        ("attachment" if request.GET.get("download") else "inline")
        + '; filename="' + quote["pdf"]["name"].replace('"', "") + '"'
    )
    return response


def admin_dashboard(request):
    return render(request, "admin.html")


def request_quote_form(request):
    return render(request, "RequestQuote.html")


@never_cache
def signout(request):
    return security_token.sign_out(redirect("home"))


""" Security"""


def track_order_signin(request):
    """Track-order form: finds the customer in PostgreSQL by email and phone,
    signs them in and sends them to their dashboard."""
    handlers = Handlers()
    data = handlers.read_track_form(request)
    try:
        customer = handlers.find_customer(data)
    except Exception:
        logger.exception("Customer lookup failed for %s", data["email"])
        messages.error(
            request,
            "We could not check your details just now. Please try again in a few minutes.",
            extra_tags="track-error",
        )
        return redirect("track_order")
    if customer is None:
        messages.error(
            request,
            "We could not find an order with that email and phone number. Please check them and try again.",
            extra_tags="track-error",
        )
        return redirect("track_order")
    return security_token.sign_in(request, redirect("customer_dashboard"), customer)


""" Business Logic """


def request_quote(request):
    if request.method == "POST":
        handlers = Handlers()
        data = handlers.read_quote_form(request)
        missing = handlers.missing_fields(data)
        if missing:
            # Name, phone and email are required; nothing is saved without them
            labels = {
                "name": "your name",
                "phone": "a phone number",
                "email": "a valid email address",
            }
            messages.error(
                request,
                "Please add "
                + ", ".join(labels[field] for field in dict.fromkeys(missing))
                + " and send the form again.",
                extra_tags="quote-error",
            )
            return redirect("home")
        handlers.request_quote(request, data)
        name = data["name"]
        messages.success(
            request,
            f"Thank you{', ' + name if name else ''}. Your quote request has been received and our team will be in touch shortly.",
            extra_tags="quote-success",
        )
    return redirect("home")
