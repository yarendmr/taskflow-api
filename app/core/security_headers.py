
from starlette.responses import Response

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": (
        "camera=(), microphone=(), geolocation=()"
    ),
}


def add_security_headers(response: Response) -> None:
    """Apply standard security headers to an HTTP response."""

    for header_name, header_value in SECURITY_HEADERS.items():
        response.headers[header_name] = header_value
