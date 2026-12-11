import os
import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

DATABASE = Path(os.getenv("DATA_DIR", Path(__file__).parent / "data")) / "todo.db"


def connect() -> sqlite3.Connection:
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


@asynccontextmanager
async def lifespan(app: FastAPI):
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect()) as connection, connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                completed INTEGER NOT NULL DEFAULT 0 CHECK (completed IN (0, 1))
            )
        """)
    yield


app = FastAPI(title="ToDo API", lifespan=lifespan)


class ItemInput(BaseModel):
    title: str = Field(min_length=1)
    description: str | None = None
    completed: bool = False


class Item(ItemInput):
    id: int


def item_or_404(connection: sqlite3.Connection, item_id: int) -> dict:
    row = connection.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return dict(row)


@app.post("/items", response_model=Item, status_code=201)
def create_item(item: ItemInput):
    with closing(connect()) as connection, connection:
        cursor = connection.execute(
            "INSERT INTO items (title, description, completed) VALUES (?, ?, ?)",
            (item.title, item.description, item.completed),
        )
        return item_or_404(connection, cursor.lastrowid)


@app.get("/items", response_model=list[Item])
def list_items():
    with closing(connect()) as connection:
        return [dict(row) for row in connection.execute("SELECT * FROM items ORDER BY id")]


@app.get("/items/{item_id}", response_model=Item)
def get_item(item_id: int):
    with closing(connect()) as connection:
        return item_or_404(connection, item_id)


@app.put("/items/{item_id}", response_model=Item)
def update_item(item_id: int, item: ItemInput):
    with closing(connect()) as connection, connection:
        connection.execute(
            "UPDATE items SET title = ?, description = ?, completed = ? WHERE id = ?",
            (item.title, item.description, item.completed, item_id),
        )
        return item_or_404(connection, item_id)


@app.delete("/items/{item_id}", status_code=204, response_class=Response)
def delete_item(item_id: int):
    with closing(connect()) as connection, connection:
        cursor = connection.execute("DELETE FROM items WHERE id = ?", (item_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Task not found")
    return Response(status_code=204)
