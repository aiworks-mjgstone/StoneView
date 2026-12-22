from django.conf import settings


def seo(request):
    """Gives every page its canonical address: the public site's, whatever host answered."""
    return {"canonical_url": settings.SITE_URL + request.path}
