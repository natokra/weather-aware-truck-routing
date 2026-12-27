from rest_framework.response import Response
from rest_framework.views import exception_handler

from .services.providers import UpstreamError


def handler(exc, ctx):
    if isinstance(exc, UpstreamError):
        return Response({"error": f"Upstream service failed: {exc}"}, status=502)
    return exception_handler(exc, ctx)
