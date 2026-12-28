from base64 import b64decode
from binascii import Error
from secrets import compare_digest

from fastapi import Request
from fastapi.responses import JSONResponse


async def reviewer_access(request: Request, call_next):
    state = request.app.state
    if not state.reviewer_access_required or (
        request.method == "GET" and request.scope["path"] == "/api/health"
    ):
        return await call_next(request)

    headers = {"Cache-Control": "no-store"}
    if state.reviewer_credentials is None:
        return JSONResponse(
            {"detail": "Reviewer access is not configured."}, status_code=503, headers=headers
        )

    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    supplied = b""
    if scheme.lower() == "basic":
        try:
            supplied = b64decode(token, validate=True)
        except (Error, ValueError):
            pass

    if not compare_digest(supplied, state.reviewer_credentials):
        headers["WWW-Authenticate"] = 'Basic realm="Browse Topic AI", charset="UTF-8"'
        return JSONResponse(
            {"detail": "Reviewer credentials required."}, status_code=401, headers=headers
        )

    response = await call_next(request)
    response.headers.update(headers)
    return response
