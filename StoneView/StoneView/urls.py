from django.contrib.staticfiles.views import serve as serve_static
from django.templatetags.static import static
from django.urls import path, re_path
from django.views.generic import RedirectView
from website import pages, views

urlpatterns = [
    # browsers request /favicon.ico on their own, whatever the page's <link> says
    path("favicon.ico", RedirectView.as_view(url=static("images/favicon.png"))),
    path("", views.home, name="home"),
    path("sitemap.xml", views.sitemap, name="sitemap"),
    path("robots.txt", views.robots, name="robots"),
    # The information pages, at the addresses the previous website used
    path("products/", views.products, name="products"),
    path("about-us/", views.about_us, name="about_us"),
    path("faq-s/", views.faq, name="faq"),
    path("kitchens/", views.gallery, {"section": "kitchen"}, name="kitchens"),
    path("bathrooms/", views.gallery, {"section": "bathroom"}, name="bathrooms"),
    path("gallery/picture/", views.gallery_picture, name="gallery_picture"),
    path("signin/", views.signin, name="signin"),
    path("track-order/", views.track_order, name="track_order"),
    path("signout/", views.signout, name="signout"),
    path("request-quote/", views.request_quote, name="request_quote"),
    path("request-quote-form/", views.request_quote_form, name="request_quote_form"),
    path("customer-dashboard/", views.customer_dashboard, name="customer_dashboard"),
    path(
        "customer-dashboard/quotes/<int:quote_id>/pdf/",
        views.quote_pdf,
        name="quote_pdf",
    ),
    path(
        "customer-dashboard/quotes/<int:quote_id>/accept/",
        views.quote_accept,
        name="quote_accept",
    ),
    # path("manage-gallery/", views.manage_gallery, name="manage_gallery"),
    # path("manage-gallery/media/", views.manage_gallery_media, name="manage_gallery_media"),
    # path("manage-gallery/media/thumbnail/", views.manage_gallery_thumbnail, name="manage_gallery_thumbnail"),
    # path("manage-gallery/projects/<str:section>/", views.manage_gallery_projects, name="manage_gallery_projects"),
    # path("manage-gallery/projects/<str:section>/<str:project_id>/", views.manage_gallery_project, name="manage_gallery_project"),
    # Images, CSS and JavaScript from the staticfiles folder. In production nginx
    # answers /static/ itself and this is never reached; it is here so the pages
    # keep their styling when the site runs without nginx and with DJANGO_DEBUG=0,
    # and so those requests are not recorded as incidents by the catch-all below
    re_path(r"^static/(?P<path>.*)$", serve_static, {"insecure": True}),
    # Addresses of the previous website that have no page of their own any more
    *(re_path(pattern, views.old_address, {"to": to}) for pattern, to in pages.OLD_ADDRESSES),
    # Keep this last. Every address not listed above is answered here: a hacker script's
    # probe is recorded in the security database (incidents collection) and shown the
    # Nice Try page, anything else gets an ordinary "page not found"
    re_path(r"^.*$", views.nice_try, name="nice_try"),
]
