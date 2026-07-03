from pathlib import Path


class ResourceManager:
    BASE_PATH = Path(__file__).resolve().parent.parent

    @classmethod
    def theme(cls, name: str) -> Path:
        return cls.BASE_PATH / "resources" / "themes" / name

    @classmethod
    def icon(cls, name: str) -> Path:
        return cls.BASE_PATH / "resources" / "icons" / name

    @classmethod
    def image(cls, name: str) -> Path:
        return cls.BASE_PATH / "resources" / "images" / name