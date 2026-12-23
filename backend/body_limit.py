"""Refuse oversized request bodies before anything parses them.

FastAPI reads and decodes the whole JSON body before the rate limiter runs, so
one large anonymous request could use up all of the instance's memory.
"""

from starlette.responses import JSONResponse

MAX_BODY_BYTES = 256 * 1024  # real requests are tiny; Stripe events fit too


class BodyLimitMiddleware:
    def __init__(self, app, max_bytes: int = MAX_BODY_BYTES):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        too_large = JSONResponse({"detail": "Request is too large"}, status_code=413)
        declared = dict(scope["headers"]).get(b"content-length", b"")
        if declared.isdigit() and int(declared) > self.max_bytes:
            return await too_large(scope, receive, send)

        # Chunked bodies don't declare a size, so count while reading.
        body, more = b"", True
        while more:
            message = await receive()
            if message["type"] != "http.request":
                return  # client disconnected
            body += message.get("body", b"")
            more = message.get("more_body", False)
            if len(body) > self.max_bytes:
                return await too_large(scope, receive, send)

        replayed = False

        async def replay():
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": body, "more_body": False}

        await self.app(scope, replay, send)
