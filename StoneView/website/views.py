import logging

from . import security_token
from .handlers import Handlers
from django.contrib import messages
from django.shortcuts import redirect, render

logger = logging.getLogger(__name__)

"""Pages Redirects"""


def home(request):
    return render(request, "homepage.html")


def signin(request):
    return render(request, "signin.html")


def track_order(request):
    return render(request, "track_order.html")


def customer_dashboard(request):
    if request.method == "POST":
        return track_order_signin(request)
    customer = security_token.read_customer(request)
    if customer is None:
        # Not signed in, or the sign-in has expired
        return redirect("track_order")
    response = render(request, "customer.html", {"customer_name": customer["customer_name"]})
    # Each page load pushes the idle time-out back
    return security_token.sign_in(request, response, customer, customer["signed_in_at"])


def admin_dashboard(request):
    return render(request, "admin.html")


def request_quote_form(request):
    return render(request, "RequestQuote.html")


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
