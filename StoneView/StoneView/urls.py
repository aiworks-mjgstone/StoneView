from django.urls import path
from website import views



urlpatterns = [
    path("", views.home, name="home"),
    path("signin/", views.signin, name="signin"),
    path("request-quote/", views.request_quote, name="request_quote"),
    path("customer-dashboard/", views.customer_dashboard, name="customer_dashboard"),
    path("admin-dashboard/", views.admin_dashboard, name="admin_dashboard"),

]