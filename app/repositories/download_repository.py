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
                upload,
                status,
                tempo,
                data_execucao
                , numero_nfse
                , chave_acesso
                , nota_cliente
                , data_nf_cliente
                , arquivo_origem
                , xml_path
                , pdf_path
                , detalhes
                , data_emissao
                , upload_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                download.municipio,
                download.xml_int,
                download.pdf_int,
                download.upload_int,
                download.status,
                download.tempo,
                download.data_execucao.isoformat()
                if download.data_execucao
                else None,
                download.numero_nfse,
                download.chave_acesso,
                download.nota_cliente,
                download.data_nf_cliente.isoformat()
                if download.data_nf_cliente
                else None,
                download.arquivo_origem,
                download.xml_path,
                download.pdf_path,
                download.detalhes,
                download.data_emissao.isoformat()
                if download.data_emissao
                else None,
                download.upload_status,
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

    # ======================================================
    # Indicadores da Dashboard
    # ======================================================

    def dashboard_statistics(self):

        row = self.query(
            """
            SELECT
                COALESCE(SUM(CASE WHEN xml = 1 THEN 1 ELSE 0 END), 0) AS xml,
                COALESCE(SUM(CASE WHEN pdf = 1 THEN 1 ELSE 0 END), 0) AS pdf,
                COALESCE(SUM(
                    CASE
                        WHEN DATE(data_execucao) = DATE('now', 'localtime')
                        THEN 1 ELSE 0
                    END
                ), 0) AS downloads,
                COALESCE(SUM(CASE WHEN status = 'Erro' THEN 1 ELSE 0 END), 0) AS errors
            FROM downloads
            """
        )[0]

        return {
            "xml": row["xml"],
            "pdf": row["pdf"],
            "downloads": row["downloads"],
            "errors": row["errors"],
        }
