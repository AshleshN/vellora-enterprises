import unittest

from config import normalize_database_url


class DatabaseUrlNormalizationTests(unittest.TestCase):
    def test_legacy_postgres_url_uses_installed_psycopg2_driver(self):
        self.assertEqual(
            normalize_database_url("postgres://user:pass@host/db"),
            "postgresql+psycopg2://user:pass@host/db",
        )

    def test_postgresql_url_uses_installed_psycopg2_driver(self):
        self.assertEqual(
            normalize_database_url("postgresql://user:pass@host/db"),
            "postgresql+psycopg2://user:pass@host/db",
        )

    def test_explicit_driver_and_sqlite_urls_are_preserved(self):
        self.assertEqual(
            normalize_database_url("postgresql+psycopg://user:pass@host/db"),
            "postgresql+psycopg://user:pass@host/db",
        )
        self.assertEqual(
            normalize_database_url("sqlite:///local.db"),
            "sqlite:///local.db",
        )


if __name__ == "__main__":
    unittest.main()
