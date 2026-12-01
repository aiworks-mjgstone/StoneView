from .services import Services
from website.models import QuoteRequest

class Handlers():
    def __init__(self):
        self.services = Services()

    def request_quote(self, request):
        name = request.POST.get("name")
        phone = request.POST.get("phone")
        email = request.POST.get("email")
        project = request.POST.get("project")
        material = request.POST.get("material")
        description = request.POST.get("message", "")
        file = request.FILES.get("files")

        # Create a new QuoteRequest object and save it to the database
        quote_request = QuoteRequest(
            name=name,
            phone=phone,
            email=email,
            project=project,
            material=material,
            description=description,
            file=file
        )
        quote_request.save()
