import unittest

from app.services.appsheet.postgres_terminal_client import PostgresTerminalClient
from app.services.appsheet.terminal_backend import (
    build_terminal_client,
    resolve_backend_name,
)


class TerminalBackendTests(unittest.TestCase):
    def test_terminal_backend_always_uses_postgres(self):
        for configured_backend in ("postgres", "postgresql", "sqlite", "appsheet", "sheets", ""):
            config = {"appsheet": {"backend": configured_backend}}
            self.assertEqual(resolve_backend_name(config), "postgres")

    def test_build_terminal_client_uses_configured_cache(self):
        postgres_cache = object()
        postgres_client = build_terminal_client(
            {"appsheet": {"backend": "postgres"}},
            cache=postgres_cache,
        )
        self.assertIsInstance(postgres_client, PostgresTerminalClient)
        self.assertIs(postgres_client.cache, postgres_cache)


if __name__ == "__main__":
    unittest.main()
