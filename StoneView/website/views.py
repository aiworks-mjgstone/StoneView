from django.shortcuts import render

# Create your views here.
def home(request):
    return render(request, "homepage.html")

def signin(request):
    return render(request, "signin.html")

def customer_dashboard(request):
    return render(request, "customer.html")

def admin_dashboard(request):
    return render(request, "admin.html")