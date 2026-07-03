import json
from pathlib import Path

from app.models import (
    PortalConfig,
    LoginConfig,
    ConsultaConfig,
    DownloadConfig,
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

        self.portal = self.load()

    # =====================================================

    def load(self) -> PortalConfig:

        with open(
            self.file,
            "r",
            encoding="utf-8",
        ) as file:

            data = json.load(file)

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