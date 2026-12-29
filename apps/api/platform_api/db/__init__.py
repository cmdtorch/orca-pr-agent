"""The database: `models` (tables), `engine` (connection) and `migrate` (change of the structure at an update).

The code of the server is synchronous: `with Session(engine) as session:`. A route of the API is a plain `def`, and
async code of the worker calls the database through `asyncio.to_thread`.
"""
