from functools import cached_property
from typing import Literal
from urllib.parse import quote, quote_plus, urlencode

from pydantic import BaseModel, Field, field_validator

from ..driver.mssql import MsSqlDriver
from ..driver.pg import PostgresDriver
from ..driver.sqlite import SqliteDriver


def _userinfo(user: str, password: str) -> str:
    """URL-encode credentials so characters like @, / and ? are safe in a URL.

    Uses `quote` rather than `quote_plus` because SQLAlchemy decodes the
    userinfo with `unquote`, which would turn a `+` back into a literal `+`
    rather than a space.
    """
    return f"{quote(user, safe='')}:{quote(password, safe='')}"


class SqliteSettings(BaseModel):
    """Settings for connecting to SQLite."""

    engine: Literal["sqlite"] = "sqlite"
    path: str = ":memory:"

    @cached_property
    def driver(self) -> SqliteDriver:
        return SqliteDriver(self.path)


PgSslMode = Literal["disable", "allow", "prefer", "require", "verify-ca", "verify-full"]


class PostgresSettings(BaseModel):
    """Settings for connecting to Postgres."""

    engine: Literal["postgres"] = "postgres"
    host: str = "localhost"
    port: int = 5432
    user: str = "postgres"
    password: str
    database: str
    maintenance_db: str | None = None
    sslmode: PgSslMode | None = None

    @cached_property
    def driver(self) -> PostgresDriver:
        url = (
            f"{_userinfo(self.user, self.password)}"
            f"@{self.host}:{self.port}/{self.database}"
        )

        if self.sslmode:
            url += f"?sslmode={self.sslmode}"

        return PostgresDriver(url, maintenance_db=self.maintenance_db)


MsSqlOdbcDriver = Literal[
    "ODBC Driver 17 for SQL Server",
    "ODBC Driver 18 for SQL Server",
]

# Connection parameters that MsSqlSettings sets from its own fields, or that
# SQLAlchemy's pyodbc dialect interprets itself. Passing them in
# `extra_params` would duplicate or silently override the real settings.
_MSSQL_RESERVED_PARAMS = {
    "driver": "odbc_driver",
    "server": "host",
    "host": "host",
    "port": "port",
    "database": "database",
    "uid": "user",
    "user": "user",
    "pwd": "password",
    "password": "password",
    "dsn": None,
    "odbc_connect": None,
}


class MsSqlSettings(BaseModel):
    """Settings for connecting to Microsoft SQL Server.

    `extra_params` are appended to the connection URL's query string, which
    SQLAlchemy passes through to the ODBC connection string. Boolean values
    are rendered as "yes"/"no". For example, ODBC Driver 18 encrypts by
    default, so connecting to a server with a self-signed certificate needs:

        extra_params={"TrustServerCertificate": True}
    """

    engine: Literal["mssql"] = "mssql"
    odbc_driver: MsSqlOdbcDriver = "ODBC Driver 18 for SQL Server"
    host: str = "127.0.0.1"
    port: int = 1433
    user: str = "sa"
    password: str
    database: str
    maintenance_db: str = "master"
    extra_params: dict[str, str | int | bool] = Field(default_factory=dict)

    @field_validator("extra_params")
    @classmethod
    def _check_extra_params(
        cls, value: dict[str, str | int | bool]
    ) -> dict[str, str | int | bool]:
        for key in value:
            if key.lower() not in _MSSQL_RESERVED_PARAMS:
                continue
            field = _MSSQL_RESERVED_PARAMS[key.lower()]
            hint = f"; set `{field}` instead" if field else ""
            raise ValueError(f"`{key}` cannot be set in extra_params{hint}")
        return value

    @cached_property
    def driver(self) -> MsSqlDriver:
        params: dict[str, str] = {"driver": self.odbc_driver}
        for key, value in self.extra_params.items():
            if isinstance(value, bool):
                value = "yes" if value else "no"
            params[key] = str(value)
        query = urlencode(params, quote_via=quote_plus)
        path = (
            f"{_userinfo(self.user, self.password)}@{self.host}:{self.port}"
            f"/{self.database}?{query}"
        )
        return MsSqlDriver(path, maintenance_db=self.maintenance_db)
