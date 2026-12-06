from .db import Pool


def execute(conn, sql):
    if "BAD" in sql:
        raise RuntimeError("syntax error near BAD")
    return [sql]


def run_query(pool: Pool, sql: str):
    conn = pool.acquire()
    result = execute(conn, sql)
    pool.release(conn)
    return result
