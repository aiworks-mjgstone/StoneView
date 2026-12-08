"""Customer sign-in token.

After a customer is found in PostgreSQL, their id, name and email are signed
into a JWT and kept in an HttpOnly cookie. The token expires after
TOKEN_IDLE_MINUTES without a page load and TOKEN_MAX_MINUTES after sign-in.
"""

import time

import jwt
from django.conf import settings

COOKIE_NAME = "mjg_customer"


def _encode(customer, signed_in_at):
    now = int(time.time())
    last_moment = signed_in_at + settings.TOKEN_MAX_MINUTES * 60
    payload = {
        "sub": str(customer["customer_id"]),
        "name": customer["customer_name"],
        "email": customer["email"],
        "signed_in_at": signed_in_at,
        "iat": now,
        "exp": min(now + settings.TOKEN_IDLE_MINUTES * 60, last_moment),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM), payload["exp"] - now


def read_customer(request):
    """Returns the signed-in customer from the cookie, or None if absent, altered or expired."""
    token = request.COOKIES.get(COOKIE_NAME)
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except jwt.InvalidTokenError:
        return None
    return {
        "customer_id": payload["sub"],
        "customer_name": payload.get("name"),
        "email": payload.get("email"),
        "signed_in_at": payload.get("signed_in_at", payload["iat"]),
    }


def sign_in(request, response, customer, signed_in_at=None):
    """Sets the token cookie on the response. Pass signed_in_at to extend an existing sign-in."""
    token, seconds_left = _encode(customer, signed_in_at or int(time.time()))
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=max(seconds_left, 0),
        httponly=True,
        samesite="Lax",
        secure=request.is_secure(),
    )
    return response


def sign_out(response):
    response.delete_cookie(COOKIE_NAME, samesite="Lax")
    return response
