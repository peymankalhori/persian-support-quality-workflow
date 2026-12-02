# src/graph/persistence.py

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from langgraph.checkpoint.sqlite import SqliteSaver


@contextmanager
def open_checkpointer(
    database_path: str,
) -> Iterator[SqliteSaver]:
    """
    Open a persistent SQLite checkpointer.

    The connection remains open while the workflow is running.
    Checkpoints remain stored in the database after closing it.
    """
    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with SqliteSaver.from_conn_string(str(path)) as checkpointer:
        yield checkpointer