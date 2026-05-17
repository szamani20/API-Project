"""Entry point: re-exports the FastAPI app and supports `python main.py`."""
from app.api import app
from app.config import get_settings

if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "main:app",
        host=settings.api.host,
        port=settings.api.port,
        reload=True,
    )
