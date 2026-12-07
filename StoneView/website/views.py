from django.contrib import messages
from django.shortcuts import redirect, render
from .handlers import Handlers

"""Pages Redirects"""


def home(request):
    return render(request, "homepage.html")


def signin(request):
    return render(request, "signin.html")


def track_order(request):
    return render(request, "track_order.html")


def customer_dashboard(request):
    return render(request, "customer.html", {"customer_name": "Jacob"})


def admin_dashboard(request):
    return render(request, "admin.html")


def request_quote_form(request):
    return render(request, "RequestQuote.html")


def signout(request):
    return render(request, "homepage.html")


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
