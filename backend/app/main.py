import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .api.routes import router
from .config import settings
from .pipeline import NotFound, Pipeline


async def _purge_loop(pipeline: Pipeline) -> None:
    while True:
        await asyncio.sleep(30)
        for session in list(pipeline.sessions.values()):
            session.vault.purge()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.pipeline = Pipeline(settings)
    app.state.pipeline.adapter()  # fail at startup if the configuration is wrong
    task = asyncio.create_task(_purge_loop(app.state.pipeline))
    yield
    task.cancel()
    for session in app.state.pipeline.sessions.values():
        session.vault.clear()


# Interactive docs pages load scripts from a CDN, so only the schema is served (offline-first)
app = FastAPI(title="OmniShield", lifespan=lifespan, docs_url=None, redoc_url=None)
# Blocks DNS-rebinding: a web page cannot reach this API under its own host name
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "backend", "testserver"])
app.include_router(router)


@app.exception_handler(NotFound)
async def not_found(_: Request, exc: NotFound):
    return JSONResponse({"detail": str(exc)}, status_code=404)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError):
    # The default handler echoes the input back, which could contain secrets (SEC-2)
    return JSONResponse({"detail": "Invalid request"}, status_code=422)
