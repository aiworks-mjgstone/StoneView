from .services import Services


class Handlers():
    def __init__(self):
        self.services = Services()

    def request_quote(self, request):
        data = {
            "name": request.POST.get("name", ""),
            "phone": request.POST.get("phone", ""),
            "email": request.POST.get("email", ""),
            "project": request.POST.get("project", ""),
            "material": request.POST.get("material", ""),
            "description": request.POST.get("message", ""),
        }
        return self.services.create_quote_request(data, request.FILES.getlist("files"))
