import json
import logging

from . import pages, security_token
from .handlers import Handlers
from django.conf import settings
from django.contrib import messages
from django.http import Http404, HttpResponse, JsonResponse, StreamingHttpResponse
from django.shortcuts import redirect, render
from django.utils.safestring import mark_safe
from django.urls import Resolver404, resolve
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

logger = logging.getLogger(__name__)

"""Pages Redirects"""


def home(request):
    """The home page. Its background is the picture chosen on the quoting system's Manage Website page, if any."""
    try:
        background = Handlers().homepage_background()
    except Exception:
        # The page still opens, with the site's own picture
        logger.exception("Could not load the home page background")
        background = None
    return render(request, "homepage.html", {"background": background})


def products(request):
    return render(request, "products.html", {"page": "products", "brands": pages.STONE_BRANDS})


def about_us(request):
    return render(request, "about.html", {"page": "about"})


def faq(request):
    """The FAQ's page. The questions are also given to search engines as FAQPage data."""
    structured = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": item["question"], "acceptedAnswer": {"@type": "Answer", "text": item["answer"]}}
            for group in pages.FAQ_GROUPS
            for item in group["questions"]
        ],
    }
    # "<" is written as an escape so the data can never close its own <script> element
    structured = mark_safe(json.dumps(structured).replace("<", "\\u003c"))
    return render(request, "faq.html", {"page": "faq", "groups": pages.FAQ_GROUPS, "structured": structured})


def old_address(request, *groups, to):
    """An address of the previous website that has no page of its own any more: sent on for good.

    A hacker script's attempt under one of those addresses (/kitchens/x.php) is still answered as one."""
    if request.method not in ("GET", "HEAD") or Handlers().is_probe_request(request):
        return nice_try(request)
    return redirect(to, permanent=True)


@require_GET
def sitemap(request):
    """sitemap.xml: the pages search engines are invited to list."""
    urls = "".join(f"<url><loc>{pages.absolute(path)}</loc></url>" for path in pages.SITEMAP_PATHS)
    return HttpResponse(
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
        content_type="application/xml",
    )


@require_GET
def robots(request):
    """robots.txt: everything public may be listed; the signed-in pages are of no use to a search engine."""
    return HttpResponse(
        "User-agent: *\nAllow: /\nDisallow: /customer-dashboard/\nDisallow: /signin/\n\n"
        f"Sitemap: {pages.absolute('/sitemap.xml')}\n",
        content_type="text/plain",
    )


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
    handlers = Handlers()
    quotes, pdfs_unavailable = handlers.customer_quotes(customer)
    try:
        # Prefills the acceptance form
        profile = handlers.customer_profile(customer) or {}
    except Exception:
        logger.exception("Could not load the profile of customer %s", customer["customer_id"])
        profile = {}
    response = render(
        request,
        "customer.html",
        {
            "customer_name": customer["customer_name"],
            "quotes": quotes,
            "pdfs_unavailable": pdfs_unavailable,
            "profile": profile,
            "today": handlers.today(),
        },
    )
    # Each page load pushes the idle time-out back
    return security_token.sign_in(request, response, customer, customer["signed_in_at"])


def _signed_in_quote(request, quote_id):
    """Returns (customer, quote) for one of the signed-in customer's quotes.

    customer is None when nobody is signed in. Raises Http404 when the quote is not theirs.
    """
    customer = security_token.read_customer(request)
    if customer is None:
        return None, None
    quote = Handlers().customer_quote(customer, quote_id)
    if quote is None:
        raise Http404("Quote not found")
    return customer, quote


@require_GET
@never_cache
def quote_pdf(request, quote_id):
    """Streams the quote's PDF from SharePoint. The browser displays it; ?download=1 saves it instead.

    ?copy=signed serves the signed copy of an accepted quote.
    """
    customer, quote = _signed_in_quote(request, quote_id)
    if customer is None:
        return redirect("track_order")
    signed = request.GET.get("copy") == "signed"
    # Expired quotes cannot be opened; a signed copy exists only once accepted
    if not (quote["accepted"] and quote["pdf"]["approved"] if signed else quote["can_open"]):
        raise Http404("Quote not available")
    upstream = Handlers().open_quote_pdf(quote, signed)
    response = StreamingHttpResponse(upstream.iter_content(chunk_size=64 * 1024), content_type="application/pdf")
    # Release the SharePoint connection when the download ends or is abandoned
    response._resource_closers.append(upstream.close)
    if upstream.headers.get("Content-Length"):
        response["Content-Length"] = upstream.headers["Content-Length"]
    filename = (quote["pdf"]["approved"] if signed else quote["pdf"])["name"]
    response.headers["Content-Disposition"] = (
        ("attachment" if request.GET.get("download") else "inline")
        + '; filename="' + filename.replace('"', "") + '"'
    )
    return response


@require_POST
@never_cache
def quote_accept(request, quote_id):
    """Acceptance form: signs the quote PDF and saves it in SharePoint as approved-<name>."""

    def back(level, text):
        messages.add_message(request, level, text, extra_tags="quote-accept")
        return redirect("customer_dashboard")

    try:
        customer, quote = _signed_in_quote(request, quote_id)
    except Http404:
        raise
    except Exception:
        logger.exception("Could not load quote %s to accept it", quote_id)
        return back(messages.ERROR, "We could not save your acceptance just now. Please try again in a few minutes.")
    if customer is None:
        return redirect("track_order")
    if not quote["can_accept"]:
        return back(messages.ERROR, "This quote has already been accepted or can no longer be accepted online.")

    handlers = Handlers()
    data = handlers.read_acceptance_form(request)
    missing = handlers.missing_acceptance_fields(data)
    if missing:
        return back(messages.ERROR, "Your acceptance was not saved. Please add " + ", ".join(missing) + " and try again.")
    try:
        handlers.accept_quote(quote, data)
    except ValueError as error:
        # An unusable signature; the message is written for the customer
        return back(messages.ERROR, str(error))
    except Exception:
        logger.exception("Could not save the acceptance of quote %s", quote_id)
        return back(messages.ERROR, "We could not save your acceptance just now. Please try again in a few minutes.")
    return back(
        messages.SUCCESS,
        f"Thank you. Quote #{quote['quote_id']} is accepted and your signed copy has been saved. "
        "Our team will be in touch to confirm your measure date.",
    )


# The public galleries: what each page says around the projects saved on the Manage gallery page
GALLERIES = {
    "kitchen": {
        "name": "Kitchens",
        "heading": "Kitchen",
        "intro": "Custom benchtops, islands and splashbacks in engineered and natural stone, "
                 "cut and installed by our Gold Coast team.",
        "image": "images/slide2.jpg",
        "other": {"name": "bathrooms", "url": "bathrooms"},
    },
    "bathroom": {
        "name": "Bathrooms",
        "heading": "Bathroom",
        "intro": "Vanity tops, spa surrounds and wall cladding, from a single vanity to a complete renovation.",
        "image": "images/slide3.jpg",
        "other": {"name": "kitchens", "url": "kitchens"},
    },
}


def gallery(request, section):
    """Public gallery of a section's projects, with the pictures chosen for them on the Manage gallery page."""
    try:
        projects, unavailable = Handlers().projects(section), False
    except Exception:
        logger.exception("Could not load the %s projects for the gallery", section)
        projects, unavailable = [], True
    return render(
        request,
        "gallery.html",
        {
            "section": section,
            "gallery": GALLERIES[section],
            "copy": pages.GALLERY_COPY[section],
            "projects": projects,
            "unavailable": unavailable,
        },
    )


@require_GET
def gallery_picture(request):
    """Streams a project picture (?name=<file name>) from SharePoint; ?size=large for the
    full-screen view, ?size=hero for the home page's background."""
    name = request.GET.get("name", "")
    try:
        upstream = Handlers().open_project_picture(name, request.GET.get("size"))
    except Exception:
        logger.exception("Could not load the gallery picture %s", name)
        return HttpResponse(status=502)
    if upstream is None:
        raise Http404("Picture not found")
    response = StreamingHttpResponse(
        upstream.iter_content(chunk_size=64 * 1024),
        content_type=upstream.headers.get("Content-Type", "image/jpeg"),
    )
    response._resource_closers.append(upstream.close)
    response["Cache-Control"] = "public, max-age=86400"
    return response


def manage_gallery(request):
    return render(request, "manage_gallery.html")


@require_GET
@never_cache
def manage_gallery_media(request):
    """The SharePoint pictures a kitchen or bathroom project can use."""
    try:
        images = Handlers().media_images()
    except Exception:
        logger.exception("Could not list the SharePoint media pictures")
        return JsonResponse({"error": "The pictures could not be loaded from SharePoint just now."}, status=502)
    return JsonResponse({"pictures": images})


@require_GET
def manage_gallery_thumbnail(request):
    """Streams a small preview of one media picture (?name=<file name>) from SharePoint."""
    try:
        upstream = Handlers().open_media_thumbnail(request.GET.get("name", ""))
    except Exception:
        logger.exception("Could not load the preview of %s", request.GET.get("name"))
        return JsonResponse({"error": "Preview unavailable."}, status=502)
    if upstream is None:
        raise Http404("Picture not found")
    response = StreamingHttpResponse(
        upstream.iter_content(chunk_size=64 * 1024),
        content_type=upstream.headers.get("Content-Type", "image/jpeg"),
    )
    response._resource_closers.append(upstream.close)
    # A picture's preview does not change, so the browser may keep it for a day
    response["Cache-Control"] = "private, max-age=86400"
    return response


@require_http_methods(["GET", "POST"])
@never_cache
def manage_gallery_projects(request, section):
    """GET lists the section's projects; POST saves a new one. section is "kitchen" or "bathroom"."""
    handlers = Handlers()
    if not handlers.is_project_section(section):
        raise Http404("Unknown section")
    if request.method == "GET":
        try:
            return JsonResponse({"projects": handlers.projects(section)})
        except Exception:
            logger.exception("Could not list the %s projects", section)
            return JsonResponse({"error": "The projects could not be loaded just now."}, status=502)

    data = handlers.read_project_form(request)
    if data is None:
        return JsonResponse({"error": "The form could not be read."}, status=400)
    missing = handlers.missing_project_fields(data)
    if missing:
        return JsonResponse({"error": "Please add " + ", ".join(missing) + "."}, status=400)
    if len(data["pictures"]) > handlers.MAX_PROJECT_PICTURES:
        return JsonResponse(
            {"error": f"A project can have up to {handlers.MAX_PROJECT_PICTURES} pictures."}, status=400
        )
    try:
        project = handlers.create_project(section, data)
    except ValueError as error:
        # A chosen picture has gone from SharePoint; the message is written for staff
        return JsonResponse({"error": str(error)}, status=400)
    except Exception:
        logger.exception("Could not save the %s project %s", section, data["title"])
        return JsonResponse({"error": "The project could not be saved just now. Please try again."}, status=502)
    return JsonResponse({"project": project}, status=201)


@require_http_methods(["DELETE"])
def manage_gallery_project(request, section, project_id):
    """Deletes one project."""
    handlers = Handlers()
    if not handlers.is_project_section(section):
        raise Http404("Unknown section")
    try:
        deleted = handlers.delete_project(section, project_id)
    except Exception:
        logger.exception("Could not delete the %s project %s", section, project_id)
        return JsonResponse({"error": "The project could not be deleted just now. Please try again."}, status=502)
    if not deleted:
        return JsonResponse({"error": "That project no longer exists."}, status=404)
    return JsonResponse({"deleted": True})


def request_quote_form(request):
    return render(request, "RequestQuote.html")


@never_cache
def signout(request):
    return security_token.sign_out(redirect("home"))


""" Security"""


def track_order_signin(request):
    """Track-order form: finds the customer in PostgreSQL by email, phone and quote ID,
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
            "We could not find an order with that email, phone number and quote ID. Please check them and try again.",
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


""" Security """


# Exempt from the CSRF check so that unlisted addresses tried with POST, PUT or DELETE are recorded too
@csrf_exempt
@never_cache
def nice_try(request):
    """Every address that is not listed in urls.py.

    A hacker script's probe (/wp-login.php, /.env, /api/...) is recorded and shown the Nice Try
    page; any other miss, such as a mistyped or out-of-date link, is an ordinary "page not found"."""
    # /kitchens is /kitchens/ typed without its slash, not an attempt on an unlisted address
    if request.method in ("GET", "HEAD") and not request.path.endswith("/"):
        try:
            if resolve(request.path + "/").func not in (nice_try, old_address):
                return redirect(request.path + "/" + ("?" + request.META["QUERY_STRING"] if request.META.get("QUERY_STRING") else ""), permanent=True)
        except Resolver404:
            pass
    handlers = Handlers()
    if handlers.is_routine_request(request):
        return HttpResponse(status=404)
    reported, reported_at = handlers.is_probe_request(request), None
    if reported:
        try:
            reported_at = handlers.report_incident(request)
        except Exception:
            logger.exception("Could not record the incident for %s %s", request.method, request.get_full_path())
    return render(
        request,
        "nice_try.html",
        {
            "reported": reported,
            "reported_at": reported_at,
            # Shown in the showroom's time; the record itself is kept in UTC
            "time_zone": settings.BUSINESS_TIME_ZONE,
            "method": request.method,
            "attempted": request.get_full_path()[:300],
        },
        status=404,
    )
