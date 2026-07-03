class BaseRepository:
    """
    Classe base para todos os repositórios.

    Recebe uma instância do Database por injeção
    de dependência.
    """

    table_name = ""
    model = None

    # ======================================================

    def __init__(self, db):

        self.db = db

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
            """,
            (record_id,),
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
            ORDER BY id DESC
            """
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
            """,
            (record_id,),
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
            """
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
            """,
            (record_id,),
        )

    # ======================================================
    # Limpar
    # ======================================================

    def clear(self):

        self.execute(
            f"""
            DELETE FROM {self.table_name}
            """
        )