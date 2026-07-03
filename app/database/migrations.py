class Migrations:

    @staticmethod
    def run(database):

        Migrations.create_downloads(database)

        Migrations.create_settings(database)

        Migrations.create_municipios(database)

        Migrations.create_logs(database)

    # ---------------------------------------------------------

    @staticmethod
    def create_downloads(database):

        database.execute("""

        CREATE TABLE IF NOT EXISTS downloads(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            municipio TEXT,

            xml INTEGER DEFAULT 0,

            pdf INTEGER DEFAULT 0,

            status TEXT,

            tempo REAL,

            data_execucao TEXT

        )

        """)

    # ---------------------------------------------------------

    @staticmethod
    def create_settings(database):

        database.execute("""

        CREATE TABLE IF NOT EXISTS configuracoes(

            chave TEXT PRIMARY KEY,

            valor TEXT

        )

        """)

    # ---------------------------------------------------------

    @staticmethod
    def create_municipios(database):

        database.execute("""

        CREATE TABLE IF NOT EXISTS municipios(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            nome TEXT UNIQUE

        )

        """)

    # ---------------------------------------------------------

    @staticmethod
    def create_logs(database):

        database.execute("""

        CREATE TABLE IF NOT EXISTS logs(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            nivel TEXT,

            mensagem TEXT,

            data_hora TEXT

        )

        """)