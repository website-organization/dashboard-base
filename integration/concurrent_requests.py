from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Lock

from sqlalchemy import event

from app.database import database


def simultaneous_requests(case, table, operations):
    engine = database.engine
    barrier, lock, connections = Barrier(len(operations)), Lock(), []

    def synchronize(connection, cursor, statement, parameters, context, many):
        if "FROM " + table not in statement or "FOR UPDATE" not in statement:
            return
        with lock:
            if len(connections) >= len(operations):
                return
            connections.append(id(connection.connection.driver_connection))
        barrier.wait(timeout=15)

    database.session.remove()
    event.listen(engine, "before_cursor_execute", synchronize)
    try:
        with ThreadPoolExecutor(max_workers=len(operations)) as executor:
            futures = [executor.submit(operation) for operation in operations]
            outcomes = [future.result(timeout=25) for future in futures]
    finally:
        event.remove(engine, "before_cursor_execute", synchronize)
    case.assertEqual(len(set(connections)), len(operations))
    return outcomes
