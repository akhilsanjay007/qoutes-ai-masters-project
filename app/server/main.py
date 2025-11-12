import time
from typing import Callable

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import ORJSONResponse

from app.api import api_router
from app.api.meta import router as meta_router
from app.api.quotes import router as quotes_router
from app.api.rag import router as rag_router
from app.api.tts import router as tts_router
from app.api.diagnostics import router as diagnostics_router
from app.services.metrics import observe_error, observe_request
from app.api._errors import global_exception_handler


def create_app() -> FastAPI:
    app = FastAPI(title="Quotes API", version="0.1.0", default_response_class=ORJSONResponse)

    # CORS middleware - allow requests from UI container
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # In production, specify exact origins
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(GZipMiddleware, minimum_size=500)

    @app.middleware("http")
    async def timing_middleware(request: Request, call_next: Callable):
        start = time.time()
        try:
            response = await call_next(request)
            return response
        except Exception:
            observe_error()
            raise
        finally:
            duration_ms = (time.time() - start) * 1000.0
            observe_request(duration_ms)

    # Include API routers
    api_router.include_router(meta_router)
    api_router.include_router(quotes_router)
    api_router.include_router(rag_router)
    api_router.include_router(tts_router)
    api_router.include_router(diagnostics_router)
    app.include_router(api_router)

    @app.get("/api/health")
    async def health():
        return {"status": "ok"}

    app.add_exception_handler(Exception, global_exception_handler)

    return app


app = create_app()


