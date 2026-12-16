from fastapi import FastAPI

from app.api.routes import auth, health, users

app = FastAPI(
    title="EikoFilms API",
    version="0.1.0",
    description=(
        "Diary of movies, series and video games, with semantic search and an AI assistant."
    ),
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(users.router)
