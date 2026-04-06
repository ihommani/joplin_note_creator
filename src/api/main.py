import uvicorn
from fastapi import FastAPI
from src.api.routers import config as config_router
from src.api.routers import notes, process

def create_app() -> FastAPI:
    app = FastAPI(title="Joplin Note Creator", version="0.1.0")
    app.include_router(process.router)
    app.include_router(notes.router)
    app.include_router(config_router.router)
    return app

app = create_app()

def start() -> None:
    uvicorn.run("src.api.main:app", host="127.0.0.1", port=8000, reload=False)
