"""FastAPI application entry point — composes context routers & CopilotKit endpoints."""

from fastapi import FastAPI

app = FastAPI(title="Silo API")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


# Register bounded context routers and CopilotKit endpoints here.
