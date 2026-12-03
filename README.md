Glowplug
===

A consistent interface for maintenance operations on database engines not covered by SQLAlchemy.

Chooses opinionated drivers with both async + sync support, as well as support for Alembic.

## Supported operations

 - `exists` - Check if database exists
 - `create` - Create a new database
 - `init` - Create all tables in the given database, optionally dropping first
 - `list_tables` - List tables in the database
 - `is_blank_slate` - Check if database is either missing or exists but is empty
 - `alembic` - Run any of the alembic commands on the given database

## Supported databases

 - SQLite (`aiosqlite`)
 - Postgres (`asyncpg`)
 - MS Sql (`pyodbc` and `aioodbc`)

### MS SQL configuration

`MsSqlSettings` supports `ODBC Driver 17 for SQL Server` (default) and
`ODBC Driver 18 for SQL Server`. Extra ODBC connection parameters can be passed
with `extra_params`; booleans are rendered as `yes`/`no`.

Driver 18 encrypts connections by default, so connecting to a server with a
self-signed certificate (e.g. a local Docker container) requires trusting it:

```python
MsSqlSettings(
    password="...",
    database="app",
    odbc_driver="ODBC Driver 18 for SQL Server",
    extra_params={"TrustServerCertificate": True},
)
```
