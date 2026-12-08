from django.templatetags.static import static
from django.urls import path
from django.views.generic import RedirectView
from website import views

urlpatterns = [
    # browsers request /favicon.ico on their own, whatever the page's <link> says
    path("favicon.ico", RedirectView.as_view(url=static("images/favicon.png"))),
    path("", views.home, name="home"),
    path("signin/", views.signin, name="signin"),
    path("track-order/", views.track_order, name="track_order"),
    path("signout/", views.signout, name="signout"),
    path("request-quote/", views.request_quote, name="request_quote"),
    path("request-quote-form/", views.request_quote_form, name="request_quote_form"),
    path("customer-dashboard/", views.customer_dashboard, name="customer_dashboard"),
    path("customer-dashboard/quotes/<int:quote_id>/pdf/", views.quote_pdf, name="quote_pdf"),
    path("customer-dashboard/quotes/<int:quote_id>/accept/", views.quote_accept, name="quote_accept"),
    path("admin-dashboard/", views.admin_dashboard, name="admin_dashboard"),
]
