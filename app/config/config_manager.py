import json
from pathlib import Path


class ConfigManager:
    """
    Gerencia todas as configurações da aplicação.
    """

    def __init__(self):

        self.base_path = Path(__file__).parent

        self.config_file = self.base_path / "settings.json"

        self.config = {}

        self.load()

    # ---------------------------------------------------------

    def load(self):

        if not self.config_file.exists():

            raise FileNotFoundError(
                f"Arquivo não encontrado: {self.config_file}"
            )

        with open(
            self.config_file,
            "r",
            encoding="utf-8",
        ) as f:

            self.config = json.load(f)

    # ---------------------------------------------------------

    def save(self):

        with open(
            self.config_file,
            "w",
            encoding="utf-8",
        ) as f:

            json.dump(
                self.config,
                f,
                indent=4,
                ensure_ascii=False,
            )

    # ---------------------------------------------------------

    def get(self, key, default=None):

        return self.config.get(key, default)

    # ---------------------------------------------------------

    def set(self, key, value):

        self.config[key] = value

        self.save()

    # ---------------------------------------------------------

    def exists(self, key):

        return key in self.config

    # ---------------------------------------------------------

    def remove(self, key):

        if key in self.config:

            del self.config[key]

            self.save()

    # ---------------------------------------------------------

    def all(self):

        return self.config

    # ---------------------------------------------------------

    def reset(self):

        self.load()