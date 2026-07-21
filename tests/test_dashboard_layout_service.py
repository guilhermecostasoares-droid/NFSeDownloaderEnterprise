import json
import tempfile
import unittest
from pathlib import Path

from app.config.config_manager import ConfigManager
from app.services.dashboard_layout_service import DashboardLayoutService
from app.services.dashboard_widget_catalog import build_catalog, slugify, widget_id


class MemoryConfig:
    def __init__(self):
        self._data = {}

    def get(self, key, default=None):
        return self._data.get(key, default)

    def set(self, key, value):
        self._data[key] = value


class DashboardLayoutServiceTest(unittest.TestCase):
    def test_slugify_normalizes_model_names(self):
        self.assertEqual(slugify("DEVOLUÇÃO PORTARIA 8"), "devolucao_portaria_8")
        self.assertEqual(widget_id("model", "FOGUETINHO"), "model:foguetinho")

    def test_merge_adds_defaults_for_new_widgets(self):
        service = DashboardLayoutService(MemoryConfig())
        catalog = build_catalog(
            {
                "total": 10,
                "by_status": {"sem_xml": 2},
                "by_model": [{"model": "FOGUETINHO", "count": 8}],
                "by_group": [],
            }
        )
        layout = service.merge({"widgets": {}}, catalog)
        self.assertIn("summary:total", layout["widgets"])
        self.assertIn("status:sem_xml", layout["widgets"])
        self.assertIn("model:foguetinho", layout["widgets"])
        self.assertIn("panel:log", layout["widgets"])

    def test_reset_persists_layout(self):
        config = MemoryConfig()
        service = DashboardLayoutService(config)
        layout = service.reset(
            {
                "total": 3,
                "by_status": {"sem_xml": 1},
                "by_model": [],
                "by_group": [],
            }
        )
        service.save(layout)
        self.assertTrue(layout["widgets"]["summary:total"]["visible"])
        self.assertIn("dashboard_layout", config._data)


if __name__ == "__main__":
    unittest.main()
