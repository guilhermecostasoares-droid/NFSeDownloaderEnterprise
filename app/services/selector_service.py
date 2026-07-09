import json
from pathlib import Path

from app.models import (
    ConsultaConfig,
    DownloadConfig,
    LoginConfig,
    PortalConfig,
)


class SelectorService:
    """
    Carrega todos os seletores do portal
    convertendo o JSON em objetos tipados.
    """

    def __init__(self):

        self.file = (
            Path("app")
            / "resources"
            / "selectors"
            / "nfse_portal.json"
        )

        self.data = self.load_data()

        self.portal = self.load()

    # =====================================================

    def load_data(self):

        with open(self.file, encoding="utf-8") as file:
            return json.load(file)

    # =====================================================

    def get(self, section, key, default=None):

        return self.data.get(section, {}).get(key, default)

    # =====================================================

    def load(self) -> PortalConfig:

        data = self.data

        return PortalConfig(

            url=data["portal"]["url"],

            login=LoginConfig(
                username=data["login"]["username"],
                password=data["login"]["password"],
                button=data["login"]["button"],
            ),

            consulta=ConsultaConfig(
                menu=data["consulta"]["menu"],
                competencia=data["consulta"]["competencia"],
                municipio=data["consulta"]["municipio"],
                pesquisar=data["consulta"]["pesquisar"],
            ),

            download=DownloadConfig(
                xml=data["download"]["xml"],
                pdf=data["download"]["pdf"],
            ),
        )
