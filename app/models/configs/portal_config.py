from dataclasses import dataclass


# ==========================================================
# Login
# ==========================================================

@dataclass(slots=True)
class LoginConfig:

    username: str

    password: str

    button: str


# ==========================================================
# Consulta
# ==========================================================

@dataclass(slots=True)
class ConsultaConfig:

    menu: str

    competencia: str

    municipio: str

    pesquisar: str


# ==========================================================
# Download
# ==========================================================

@dataclass(slots=True)
class DownloadConfig:

    xml: str

    pdf: str


# ==========================================================
# Portal
# ==========================================================

@dataclass(slots=True)
class PortalConfig:

    url: str

    login: LoginConfig

    consulta: ConsultaConfig

    download: DownloadConfig