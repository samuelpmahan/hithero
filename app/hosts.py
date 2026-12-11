"""Which site a request is for. One app serves both domains:

- www.helpteachers.net (and helpteachers.net): the teacher site.
- www.helpstudents.net (and helpstudents.net): the SGO site. Its "/" is the
  SGO home page, and its non-SGO pages redirect there (see main.py).

Every API route answers on both domains. (Justin, Dec 2026; the host check
used to be written out twice, in main.py and site.py.)
"""
from fastapi import Request

SGO_HOSTS = {"helpstudents.net", "www.helpstudents.net"}


def requested_host(request: Request) -> str:
    """The host the visitor asked for, lower-cased, without the port. Behind
    Azure's proxy the original host is in X-Forwarded-Host."""
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
    return host.split(",")[0].strip().split(":")[0].lower()


def is_sgo_site(request: Request) -> bool:
    return requested_host(request) in SGO_HOSTS
