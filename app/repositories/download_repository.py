from app.models import Download
from app.repositories.base_repository import BaseRepository


class DownloadRepository(BaseRepository):
    scoped = True

    """
    Repositório responsável pela tabela downloads.
    """

    # ======================================================

    def __init__(self, db, audit_service=None, tenant_context=None):

        super().__init__(db, tenant_context=tenant_context)

        self.table_name = "downloads"

        self.model = Download

        self.audit_service = audit_service

    # ======================================================
    # Inserir
    # ======================================================

    def insert(self, download: Download):

        cursor = self.execute(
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
                , company_id
                , branch_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                self.company_id,
                self.branch_id,
            ),
        )
        record_id = int(cursor.lastrowid)
        self._audit(
            "create",
            record_id,
            after={
                "municipio": download.municipio,
                "numero_nfse": download.numero_nfse,
                "nota_cliente": download.nota_cliente,
                "status": download.status,
                "upload_status": download.upload_status,
            },
            source="download_repository",
        )
        return record_id

    # ======================================================
    # Buscar por Status
    # ======================================================

    def find_by_status(self, status):

        rows = self.query(
            """
            SELECT *
            FROM downloads
            WHERE status = ?
              AND company_id = ?
              AND branch_id = ?
            ORDER BY id DESC
            """,
            (status, *self.scope_values()),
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

        before = self._find_row(record_id)
        self.execute(
            """
            UPDATE downloads
            SET status = ?
            WHERE id = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            (
                status,
                record_id,
                *self.scope_values(),
            ),
        )
        self._audit(
            "update_status",
            record_id,
            before=before,
            after=self._find_row(record_id),
            source="download_repository",
        )

    # ======================================================
    # Últimos Downloads
    # ======================================================

    def last(self, limit=20):

        rows = self.query(
            """
            SELECT *
            FROM downloads
            WHERE company_id = ?
              AND branch_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (*self.scope_values(), limit),
        )

        return [

            Download.from_row(row)

            for row in rows

        ]

    def filter_records(self, filters=None, limit=500):
        filters = dict(filters or {})
        where = []
        parameters = []
        self.append_scope(where, parameters)

        term = str(filters.get("term") or "").strip()
        if term:
            like_term = f"%{term}%"
            where.append(
                """
                (
                    numero_nfse LIKE ?
                    OR chave_acesso LIKE ?
                    OR nota_cliente LIKE ?
                    OR municipio LIKE ?
                    OR arquivo_origem LIKE ?
                    OR detalhes LIKE ?
                )
                """
            )
            parameters.extend([like_term] * 6)

        status = str(filters.get("status") or "").strip()
        if status:
            where.append("status = ?")
            parameters.append(status)

        upload_status = str(filters.get("upload_status") or "").strip()
        if upload_status:
            where.append("upload_status = ?")
            parameters.append(upload_status)

        executed_start = filters.get("executed_start")
        if executed_start:
            where.append("date(data_execucao) >= date(?)")
            parameters.append(
                executed_start.isoformat()
                if hasattr(executed_start, "isoformat")
                else executed_start
            )

        executed_end = filters.get("executed_end")
        if executed_end:
            where.append("date(data_execucao) <= date(?)")
            parameters.append(
                executed_end.isoformat()
                if hasattr(executed_end, "isoformat")
                else executed_end
            )

        issue_start = filters.get("issue_start")
        if issue_start:
            where.append("date(data_emissao) >= date(?)")
            parameters.append(
                issue_start.isoformat()
                if hasattr(issue_start, "isoformat")
                else issue_start
            )

        issue_end = filters.get("issue_end")
        if issue_end:
            where.append("date(data_emissao) <= date(?)")
            parameters.append(
                issue_end.isoformat()
                if hasattr(issue_end, "isoformat")
                else issue_end
            )

        sql = """
            SELECT *
            FROM downloads
        """
        sql += "\nWHERE " + "\n  AND ".join(where)
        sql += "\nORDER BY id DESC\nLIMIT ?"
        parameters.append(int(limit))

        rows = self.query(sql, tuple(parameters))
        return [Download.from_row(row) for row in rows]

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
            WHERE company_id = ?
              AND branch_id = ?
            """
            ,
            self.scope_values(),
        )[0]

        return {
            "xml": row["xml"],
            "pdf": row["pdf"],
            "downloads": row["downloads"],
            "errors": row["errors"],
        }

    def _find_row(self, record_id):
        rows = self.query(
            """
            SELECT *
            FROM downloads
            WHERE id = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            (record_id, *self.scope_values()),
        )
        return dict(rows[0]) if rows else None

    def _audit(self, action, record_id="", before=None, after=None, source="", metadata=None):
        if self.audit_service is None:
            return
        self.audit_service.log(
            action=action,
            entity_type=self.table_name,
            entity_id=str(record_id or ""),
            before=before,
            after=after,
            source=source,
            metadata=metadata,
        )
