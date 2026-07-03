from app.models import Download
from app.repositories.base_repository import BaseRepository


class DownloadRepository(BaseRepository):
    """
    Repositório responsável pela tabela downloads.
    """

    # ======================================================

    def __init__(self, db):

        super().__init__(db)

        self.table_name = "downloads"

        self.model = Download

    # ======================================================
    # Inserir
    # ======================================================

    def insert(self, download: Download):

        self.execute(
            """
            INSERT INTO downloads
            (
                municipio,
                xml,
                pdf,
                status,
                tempo,
                data_execucao
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                download.municipio,
                download.xml_int,
                download.pdf_int,
                download.status,
                download.tempo,
                download.data_execucao.isoformat()
                if download.data_execucao
                else None,
            ),
        )

    # ======================================================
    # Buscar por Status
    # ======================================================

    def find_by_status(self, status):

        rows = self.query(
            """
            SELECT *
            FROM downloads
            WHERE status = ?
            ORDER BY id DESC
            """,
            (status,),
        )

        return [

            Download.from_row(row)

            for row in rows

        ]

    # ======================================================
    # Atualizar Status
    # ======================================================

    def update_status(
        self,
        record_id,
        status,
    ):

        self.execute(
            """
            UPDATE downloads
            SET status = ?
            WHERE id = ?
            """,
            (
                status,
                record_id,
            ),
        )

    # ======================================================
    # Últimos Downloads
    # ======================================================

    def last(self, limit=20):

        rows = self.query(
            """
            SELECT *
            FROM downloads
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        )

        return [

            Download.from_row(row)

            for row in rows

        ]