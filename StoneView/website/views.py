from django.shortcuts import render
from .handlers import Handlers
"""Pages Redirects"""

def home(request):
    return render(request, "homepage.html")

def signin(request):
    return render(request, "signin.html")

def customer_dashboard(request):
    return render(request, "customer.html")

def admin_dashboard(request):
    return render(request, "admin.html")

""" Business Logic """
def request_quote(request):
   if request.method == "POST":
       handlers = Handlers()
       handlers.request_quote(request)
       return render(request, "quote_success.html")