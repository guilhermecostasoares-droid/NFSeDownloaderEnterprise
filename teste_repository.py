from datetime import datetime

from app.models import Download
from app.repositories import DownloadRepository

repo = DownloadRepository()

download = Download(
    municipio="João Monlevade",
    xml=True,
    pdf=True,
    status="Concluído",
    tempo=2.34,
    data_execucao=datetime.now(),
)

repo.insert(download)

print(f"Total de registros: {repo.count()}")

print("\nÚltimos registros:")

for item in repo.last():
    print(item)