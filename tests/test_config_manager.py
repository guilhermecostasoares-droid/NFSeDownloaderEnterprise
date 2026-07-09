import json
import tempfile
import unittest
from pathlib import Path

from app.config.config_manager import ConfigManager


class ConfigManagerTest(unittest.TestCase):
    def test_local_settings_override_defaults(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            defaults = {"theme": "light", "certificate_path": ""}
            local = {"certificate_path": str(base / "cert.pfx"), "adn_last_nsu": 42}
            (base / "settings.json").write_text(
                json.dumps(defaults), encoding="utf-8"
            )
            (base / "settings.local.json").write_text(
                json.dumps(local), encoding="utf-8"
            )

            manager = ConfigManager()
            manager.base_path = base
            manager.config_file = base / "settings.json"
            manager.local_config_file = base / "settings.local.json"
            manager.load()

            self.assertEqual(manager.get("theme"), "light")
            self.assertEqual(manager.get("certificate_path"), str(base / "cert.pfx"))
            self.assertEqual(manager.get("adn_last_nsu"), 42)

    def test_set_persists_only_local_file(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            (base / "settings.json").write_text(
                json.dumps({"theme": "light"}), encoding="utf-8"
            )

            manager = ConfigManager()
            manager.base_path = base
            manager.config_file = base / "settings.json"
            manager.local_config_file = base / "settings.local.json"
            manager.load()
            manager.set("adn_last_nsu", 99)

            defaults = json.loads((base / "settings.json").read_text(encoding="utf-8"))
            local = json.loads((base / "settings.local.json").read_text(encoding="utf-8"))

            self.assertNotIn("adn_last_nsu", defaults)
            self.assertEqual(local["adn_last_nsu"], 99)


if __name__ == "__main__":
    unittest.main()
