from django.contrib import messages
from django.shortcuts import redirect, render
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
       name = request.POST.get("name", "").strip()
       messages.success(
           request,
           f"Thank you{', ' + name if name else ''}. Your quote request has been received and our team will be in touch shortly.",
           extra_tags="quote-success",
       )
   return redirect("home")