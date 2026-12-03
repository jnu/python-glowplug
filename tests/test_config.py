import pytest
from pydantic import ValidationError
from sqlalchemy.dialects.mssql.pyodbc import MSDialect_pyodbc
from sqlalchemy.engine import make_url

from glowplug import MsSqlSettings, PostgresSettings

# Exercises every character that has meaning in a URL, in ODBC connection
# strings, or in configparser interpolation (used by alembic).
TRICKY_PASSWORD = "p@ss:w/o?r#d;x}{%41+ &="


def odbc_connection_string(uri: str) -> str:
    """Build the ODBC string pyodbc would receive, without needing a server."""
    url = make_url(uri)
    (conn_str,), _ = MSDialect_pyodbc().create_connect_args(url)
    return conn_str


class TestMsSqlSettings:
    def test_defaults_to_driver_18(self):
        settings = MsSqlSettings(password="pw", database="app")
        assert settings.driver.sync_uri == (
            "mssql+pyodbc://sa:pw@127.0.0.1:1433/app"
            "?driver=ODBC+Driver+18+for+SQL+Server"
        )

    def test_accepts_driver_17(self):
        settings = MsSqlSettings(
            password="pw",
            database="app",
            odbc_driver="ODBC Driver 17 for SQL Server",
        )
        conn_str = odbc_connection_string(settings.driver.sync_uri)
        assert conn_str.startswith("DRIVER={ODBC Driver 17 for SQL Server};")

    def test_rejects_unknown_driver(self):
        with pytest.raises(ValidationError):
            MsSqlSettings(
                password="pw",
                database="app",
                odbc_driver="ODBC Driver 99 for SQL Server",
            )

    def test_extra_params_reach_odbc_connection_string(self):
        settings = MsSqlSettings(
            password="pw",
            database="app",
            odbc_driver="ODBC Driver 18 for SQL Server",
            extra_params={
                "TrustServerCertificate": True,
                "Encrypt": False,
                "LoginTimeout": 30,
            },
        )
        conn_str = odbc_connection_string(settings.driver.sync_uri)
        assert "TrustServerCertificate=yes" in conn_str
        assert "Encrypt=no" in conn_str
        assert "LoginTimeout=30" in conn_str

    def test_extra_params_kept_for_maintenance_connection(self):
        settings = MsSqlSettings(
            password="pw",
            database="app",
            extra_params={"TrustServerCertificate": True},
        )
        path, database = settings.driver._split_path()
        assert database == "app"
        conn_str = odbc_connection_string(f"mssql+pyodbc://{path}")
        assert "Database=master" in conn_str
        assert "TrustServerCertificate=yes" in conn_str

    @pytest.mark.parametrize(
        "key, hint",
        [
            ("DRIVER", "odbc_driver"),
            ("Server", "host"),
            ("port", "port"),
            ("Database", "database"),
            ("UID", "user"),
            ("PWD", "password"),
            ("odbc_connect", "extra_params"),
        ],
    )
    def test_reserved_extra_params_are_rejected(self, key, hint):
        with pytest.raises(ValidationError, match=hint):
            MsSqlSettings(password="pw", database="app", extra_params={key: "x"})

    def test_special_characters_in_credentials(self):
        settings = MsSqlSettings(
            user="dom\\us@er", password=TRICKY_PASSWORD, database="app"
        )
        driver = settings.driver

        url = make_url(driver.sync_uri)
        assert url.username == "dom\\us@er"
        assert url.password == TRICKY_PASSWORD
        assert url.host == "127.0.0.1"
        assert url.database == "app"
        assert make_url(driver.async_uri).password == TRICKY_PASSWORD

        path, database = driver._split_path()
        assert database == "app"
        maint = make_url(f"mssql+pyodbc://{path}")
        assert maint.password == TRICKY_PASSWORD
        assert maint.database == "master"

    def test_alembic_gets_exact_url(self, tmp_path):
        settings = MsSqlSettings(
            password=TRICKY_PASSWORD,
            database="app",
            extra_params={"Application Name": "{glowplug}"},
        )
        driver = settings.driver
        driver.alembic_config = str(tmp_path / "alembic.ini")
        assert driver.alembic.config.get_main_option("sqlalchemy.url") == (
            driver.sync_uri
        )


class TestPostgresSettings:
    def test_special_characters_in_credentials(self):
        settings = PostgresSettings(
            user="us@er",
            password=TRICKY_PASSWORD,
            database="app",
            sslmode="require",
        )
        driver = settings.driver

        for uri in (driver.sync_uri, driver.async_uri):
            url = make_url(uri)
            assert url.username == "us@er"
            assert url.password == TRICKY_PASSWORD
            assert url.host == "localhost"
            assert url.database == "app"

        assert make_url(driver.async_uri).query == {"ssl": "require"}

    def test_alembic_gets_exact_url(self, tmp_path):
        settings = PostgresSettings(password=TRICKY_PASSWORD, database="app")
        driver = settings.driver
        driver.alembic_config = str(tmp_path / "alembic.ini")
        assert driver.alembic.config.get_main_option("sqlalchemy.url") == (
            driver.sync_uri
        )
