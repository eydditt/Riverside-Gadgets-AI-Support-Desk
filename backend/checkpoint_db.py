
from contextlib import contextmanager

from psycopg.rows import dict_row
from langgraph.checkpoint.postgres import PostgresSaver

from database import get_connection


# ==========================================
# POSTGRESQL CHECKPOINT CONNECTION
# ==========================================

@contextmanager
def get_checkpointer():

    with get_connection() as conn:

        conn.autocommit = True
        conn.row_factory = dict_row
        conn.prepare_threshold = 0

        checkpointer = PostgresSaver(conn)

        yield checkpointer


# ==========================================
# INITIALIZE CHECKPOINT TABLES
# ==========================================

def setup_checkpoints():

    with get_checkpointer() as checkpointer:

        checkpointer.setup()

    print("LangGraph checkpoint tables created successfully!")


if __name__ == "__main__":

    setup_checkpoints()
