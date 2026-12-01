from django.contrib import admin
from django.urls import path
from website import views



urlpatterns = [
    path("", views.home, name="home"),
    path("admin/", admin.site.urls),    
    path("signin/", views.signin, name="signin"),

]