from datetime import datetime

from app.core.tenant_context import TenantContext
from app.models import Download
from app.repositories.download_repository import DownloadRepository
from tests.helpers import MemoryDatabase


def test_downloads_are_isolated_by_branch_scope():
    database = MemoryDatabase()
    branch_a = DownloadRepository(
        database,
        tenant_context=TenantContext(company_id="empresa", branch_id="filial-a"),
    )
    branch_b = DownloadRepository(
        database,
        tenant_context=TenantContext(company_id="empresa", branch_id="filial-b"),
    )

    branch_a.insert(
        Download(
            municipio="Cidade A",
            xml=True,
            status="Concluido",
            data_execucao=datetime(2026, 7, 27, 10, 0, 0),
            numero_nfse="100",
        )
    )
    branch_b.insert(
        Download(
            municipio="Cidade B",
            pdf=True,
            status="Erro",
            data_execucao=datetime(2026, 7, 27, 11, 0, 0),
            numero_nfse="200",
        )
    )

    assert [row.numero_nfse for row in branch_a.last(10)] == ["100"]
    assert [row.numero_nfse for row in branch_b.last(10)] == ["200"]
    assert branch_a.dashboard_statistics()["xml"] == 1
    assert branch_a.dashboard_statistics()["errors"] == 0
    assert branch_b.dashboard_statistics()["pdf"] == 1
    assert branch_b.dashboard_statistics()["errors"] == 1
