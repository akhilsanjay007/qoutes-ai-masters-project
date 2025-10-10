import logging
from fastapi import Request
from fastapi.responses import JSONResponse


logger = logging.getLogger("quotes_api")


async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error at %s", request.url.path)
    return JSONResponse(status_code=500, content={"error": str(exc), "path": str(request.url.path)})


