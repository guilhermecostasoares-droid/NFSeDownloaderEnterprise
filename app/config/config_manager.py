import json
from copy import deepcopy
from pathlib import Path

from app.core.environment import current_environment, load_environment_files


class ConfigManager:
    """
    Gerencia todas as configurações da aplicação.

    Valores padrão vivem em settings.json (versionado).
    Preferências locais e dados sensíveis são gravados em
    settings.local.json (ignorado pelo git).
    """

    def __init__(self):
        load_environment_files()
        self.base_path = Path(__file__).parent
        self.config_file = self.base_path / "settings.json"
        self.environment = current_environment()
        self.environment_config_file = self.base_path / f"settings.{self.environment}.json"
        self.local_config_file = self.base_path / "settings.local.json"
        self.example_config_file = self.base_path / "settings.example.json"
        self.config = {}
        self._local_config = {}
        self.load()

    def load(self):
        load_environment_files()
        if not self.config_file.exists():
            if self.example_config_file.exists():
                self.config = json.loads(
                    self.example_config_file.read_text(encoding="utf-8")
                )
            else:
                raise FileNotFoundError(
                    f"Arquivo não encontrado: {self.config_file}"
                )
        else:
            self.config = json.loads(
                self.config_file.read_text(encoding="utf-8")
            )

        if self.environment_config_file.exists():
            environment_config = json.loads(
                self.environment_config_file.read_text(encoding="utf-8")
            )
            self._deep_merge(self.config, environment_config)

        self.config.setdefault("environment", self.environment)

        if self.local_config_file.exists():
            self._local_config = json.loads(
                self.local_config_file.read_text(encoding="utf-8")
            )
            self._deep_merge(self.config, self._local_config)

    @staticmethod
    def _deep_merge(base: dict, overlay: dict) -> None:
        for key, value in overlay.items():
            if isinstance(value, dict) and isinstance(base.get(key), dict):
                ConfigManager._deep_merge(base[key], value)
            else:
                base[key] = value

    def save(self):
        self.local_config_file.write_text(
            json.dumps(
                self._local_config,
                indent=4,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    def get(self, key, default=None):
        return self.config.get(key, default)

    def set(self, key, value):
        self.config[key] = value
        self._local_config[key] = value
        self.save()

    def exists(self, key):
        return key in self.config

    def remove(self, key):
        if key in self.config:
            del self.config[key]
        if key in self._local_config:
            del self._local_config[key]
            self.save()

    def all(self):
        return deepcopy(self.config)

    def reset(self):
        self.load()
