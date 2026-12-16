import logging
import time

from django.http import HttpResponseForbidden

from .handlers import Handlers

logger = logging.getLogger(__name__)


class CulpritMiddleware:
    """Refuses every request from an IP address in the security database's culprits collection.

    Addresses are added there for repeatedly requesting addresses the site does not have
    (see Services.report_incident) and stay refused until an administrator allows them again."""

    # After a failed look-up the check is skipped for this long, so that the site does not
    # wait on an unreachable MongoDB at every request
    RETRY_SECONDS = 30

    def __init__(self, get_response):
        self.get_response = get_response
        self.skip_until = 0

    def __call__(self, request):
        if time.monotonic() >= self.skip_until:
            try:
                if Handlers().is_blocked(request):
                    # Nothing is said about why: the answer is the same bare refusal every time
                    return HttpResponseForbidden()
            except Exception:
                # The site stays open to everyone rather than closing with the database
                logger.exception("Could not check the culprits collection; requests are let through")
                self.skip_until = time.monotonic() + self.RETRY_SECONDS
        return self.get_response(request)
