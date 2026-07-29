from app.core.tenant_context import TenantContext


class BaseRepository:
    """
    Classe base para todos os repositórios.

    Recebe uma instância do Database por injeção
    de dependência.
    """

    table_name = ""
    model = None
    scoped = False

    # ======================================================

    def __init__(self, db, tenant_context: TenantContext | None = None):

        self.db = db
        self.tenant_context = tenant_context or TenantContext()

    @property
    def company_id(self) -> str:
        return self.tenant_context.company_id

    @property
    def branch_id(self) -> str:
        return self.tenant_context.branch_id

    def scope_values(self) -> tuple[str, str]:
        return (self.company_id, self.branch_id)

    def scope_where(self, alias: str = "") -> str:
        prefix = f"{alias}." if alias else ""
        return f"{prefix}company_id = ? AND {prefix}branch_id = ?"

    def append_scope(self, where: list[str], parameters: list) -> None:
        where.append(self.scope_where())
        parameters.extend(self.scope_values())

    # ======================================================
    # Executa SQL
    # ======================================================

    def execute(self, sql, parameters=()):

        return self.db.execute(sql, parameters)

    # ======================================================
    # Consulta SQL
    # ======================================================

    def query(self, sql, parameters=()):

        return self.db.query(sql, parameters)

    # ======================================================
    # Buscar por ID
    # ======================================================

    def find_by_id(self, record_id):

        rows = self.query(
            f"""
            SELECT *
            FROM {self.table_name}
            WHERE id = ?
            {self._base_scope_and()}
            """,
            self._base_params(record_id),
        )

        if not rows:
            return None

        if self.model:
            return self.model.from_row(rows[0])

        return rows[0]

    # ======================================================
    # Listar Todos
    # ======================================================

    def find_all(self):

        rows = self.query(
            f"""
            SELECT *
            FROM {self.table_name}
            {self._base_scope_where()}
            ORDER BY id DESC
            """,
            self.scope_values() if self.scoped else (),
        )

        if self.model:

            return [

                self.model.from_row(row)

                for row in rows

            ]

        return rows

    # ======================================================
    # Existe?
    # ======================================================

    def exists(self, record_id):

        result = self.query(
            f"""
            SELECT COUNT(*) AS total
            FROM {self.table_name}
            WHERE id = ?
            {self._base_scope_and()}
            """,
            self._base_params(record_id),
        )

        return result[0]["total"] > 0

    # ======================================================
    # Quantidade
    # ======================================================

    def count(self):

        result = self.query(
            f"""
            SELECT COUNT(*) AS total
            FROM {self.table_name}
            {self._base_scope_where()}
            """,
            self.scope_values() if self.scoped else (),
        )

        return result[0]["total"]

    # ======================================================
    # Excluir
    # ======================================================

    def delete(self, record_id):

        self.execute(
            f"""
            DELETE
            FROM {self.table_name}
            WHERE id = ?
            {self._base_scope_and()}
            """,
            self._base_params(record_id),
        )

    # ======================================================
    # Limpar
    # ======================================================

    def clear(self):

        self.execute(
            f"""
            DELETE FROM {self.table_name}
            {self._base_scope_where()}
            """
            ,
            self.scope_values() if self.scoped else (),
        )

    def _base_scope_where(self) -> str:
        return "WHERE company_id = ? AND branch_id = ?" if self.scoped else ""

    def _base_scope_and(self) -> str:
        return "AND company_id = ? AND branch_id = ?" if self.scoped else ""

    def _base_params(self, *values):
        if not self.scoped:
            return values
        return (*values, *self.scope_values())
