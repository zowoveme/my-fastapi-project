import os
import secrets
import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, HttpUrl

DATABASE = Path(os.getenv("DATA_DIR", Path(__file__).parent / "data")) / "shorturl.db"


@asynccontextmanager
async def lifespan(app: FastAPI):
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DATABASE)) as connection, connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS links (
                short_id TEXT NOT NULL PRIMARY KEY,
                full_url TEXT NOT NULL
            )
        """)
    yield


app = FastAPI(title="Short URL API", lifespan=lifespan)


class URLInput(BaseModel):
    url: HttpUrl


class LinkInfo(BaseModel):
    short_id: str
    full_url: str


class ShortLink(LinkInfo):
    short_url: str


def lookup_url(short_id: str) -> str:
    with closing(sqlite3.connect(DATABASE)) as connection:
        row = connection.execute(
            "SELECT full_url FROM links WHERE short_id = ?", (short_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Short URL not found")
    return row[0]


@app.post("/shorten", response_model=ShortLink, status_code=201)
def shorten_url(payload: URLInput, request: Request):
    full_url = str(payload.url)
    with closing(sqlite3.connect(DATABASE)) as connection, connection:
        for _ in range(5):
            short_id = secrets.token_urlsafe(6)
            cursor = connection.execute(
                "INSERT INTO links (short_id, full_url) VALUES (?, ?) "
                "ON CONFLICT (short_id) DO NOTHING",
                (short_id, full_url),
            )
            if cursor.rowcount:
                break
        else:
            raise HTTPException(status_code=503, detail="Could not allocate a short ID")

    return ShortLink(
        short_id=short_id,
        full_url=full_url,
        short_url=str(request.url_for("follow_short_url", short_id=short_id)),
    )


@app.get("/stats/{short_id}", response_model=LinkInfo)
def link_stats(short_id: str):
    return LinkInfo(short_id=short_id, full_url=lookup_url(short_id))


@app.get("/{short_id}", response_class=RedirectResponse, status_code=307)
def follow_short_url(short_id: str):
    return RedirectResponse(lookup_url(short_id), status_code=307)
