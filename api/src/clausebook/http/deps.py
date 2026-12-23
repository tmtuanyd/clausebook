"""What route handlers can ask for."""

import hashlib
import hmac
import secrets
from typing import Annotated

from fastapi import Depends, Request, Response

from clausebook.config import Settings
from clausebook.services.container import Services
from clausebook.services.limits import Caller

COOKIE = "clausebook_visitor"
_COOKIE_DAYS = 30


def get_services(request: Request) -> Services:
    services: Services = request.app.state.services
    return services


ServicesDep = Annotated[Services, Depends(get_services)]


def get_caller(request: Request, response: Response, services: ServicesDep) -> Caller:
    """Identify the visitor by a random cookie, which is created on the first request.

    There are no accounts. The cookie holds 256 random bits, so it cannot be
    guessed, and the database only sees its hash.
    """
    token = request.cookies.get(COOKIE, "")
    if len(token) != 43:
        token = secrets.token_urlsafe(32)
        response.set_cookie(
            COOKIE,
            token,
            max_age=_COOKIE_DAYS * 86_400,
            httponly=True,
            samesite="lax",
            secure=services.settings.secure_cookies,
        )
    owner = hashlib.sha256(token.encode()).hexdigest()
    return Caller(owner=owner, address=address_of(request, services.settings))


CallerDep = Annotated[Caller, Depends(get_caller)]


def address_of(request: Request, settings: Settings) -> str:
    """A keyed hash of the network address.

    X-Forwarded-For is only trusted for as many proxies as the deployment has.
    Anything further left was written by the client and can be forged.
    """
    address = request.client.host if request.client else "unknown"
    forwarded = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",")]
    hops = settings.trusted_proxy_hops
    if hops and len(forwarded) >= hops and forwarded[-hops]:
        address = forwarded[-hops]
    key = settings.hash_secret.get_secret_value().encode()
    return hmac.new(key, address.encode(), hashlib.sha256).hexdigest()
