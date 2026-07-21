import unittest

from app.services.appsheet.terminal_backend import (
    is_terminal_configured,
    resolve_backend_name,
)


class TerminalBackendTests(unittest.TestCase):
    def test_terminal_backend_is_always_sqlite(self):
        for configured_backend in ("sqlite", "appsheet", "sheets", ""):
            config = {"appsheet": {"backend": configured_backend}}
            self.assertEqual(resolve_backend_name(config), "sqlite")
            self.assertTrue(is_terminal_configured(config))


if __name__ == "__main__":
    unittest.main()
