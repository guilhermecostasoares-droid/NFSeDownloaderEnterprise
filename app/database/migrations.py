class Migrations:

    @staticmethod
    def run(database):

        Migrations.create_downloads(database)

        Migrations.upgrade_downloads(database)

        Migrations.create_settings(database)

        Migrations.create_municipios(database)

        Migrations.create_logs(database)

        Migrations.create_service_invoices(database)

        Migrations.upgrade_service_invoices(database)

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

    # ---------------------------------------------------------

    @staticmethod
    def upgrade_downloads(database):

        existing = {
            row["name"]
            for row in database.query("PRAGMA table_info(downloads)")
        }

        columns = {
            "numero_nfse": "TEXT DEFAULT ''",
            "chave_acesso": "TEXT DEFAULT ''",
            "nota_cliente": "TEXT DEFAULT ''",
            "data_nf_cliente": "TEXT",
            "arquivo_origem": "TEXT DEFAULT ''",
            "xml_path": "TEXT DEFAULT ''",
            "pdf_path": "TEXT DEFAULT ''",
            "detalhes": "TEXT DEFAULT ''",
            "data_emissao": "TEXT",
            "upload": "INTEGER DEFAULT 0",
            "upload_status": "TEXT DEFAULT ''",
        }

        for name, definition in columns.items():
            if name not in existing:
                database.execute(
                    f"ALTER TABLE downloads ADD COLUMN {name} {definition}"
                )

        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_downloads_numero_nfse "
            "ON downloads(numero_nfse)"
        )

    # ---------------------------------------------------------

    @staticmethod
    def create_service_invoices(database):

        database.execute("""

        CREATE TABLE IF NOT EXISTS service_invoices(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            customer_invoice TEXT NOT NULL,

            customer_document TEXT DEFAULT '',

            municipal_service TEXT DEFAULT '',

            national_service TEXT DEFAULT '',

            service_value REAL DEFAULT 0,

            transport_code TEXT DEFAULT '',

            description TEXT DEFAULT '',

            source_row INTEGER,

            source_file TEXT DEFAULT '',

            nfse_number TEXT DEFAULT '',

            issue_status TEXT DEFAULT 'Pendente',

            issue_details TEXT DEFAULT '',

            xml_path TEXT DEFAULT '',

            pdf_path TEXT DEFAULT '',

            upload_status TEXT DEFAULT '',

            created_at TEXT,

            updated_at TEXT

        )

        """)

        database.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_service_invoices_customer "
            "ON service_invoices(customer_invoice, transport_code)"
        )

        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_service_invoices_nfse "
            "ON service_invoices(nfse_number)"
        )

    # ---------------------------------------------------------

    @staticmethod
    def upgrade_service_invoices(database):

        existing = {
            row["name"]
            for row in database.query("PRAGMA table_info(service_invoices)")
        }

        columns = {
            "nfse_access_key": "TEXT DEFAULT ''",
            "verification_code": "TEXT DEFAULT ''",
            "issue_date": "TEXT",
            "customer_invoice_issue_date": "TEXT",
            "competence": "TEXT DEFAULT ''",
            "provider_document": "TEXT DEFAULT ''",
            "provider_name": "TEXT DEFAULT ''",
            "customer_name": "TEXT DEFAULT ''",
            "net_value": "REAL DEFAULT 0",
            "iss_value": "REAL DEFAULT 0",
            "center": "TEXT DEFAULT ''",
            "vehicle_plate": "TEXT DEFAULT ''",
            "model": "TEXT DEFAULT ''",
            "management_group": "TEXT DEFAULT ''",
            "management_tag": "TEXT DEFAULT ''",
            "source_kind": "TEXT DEFAULT ''",
        }

        for name, definition in columns.items():
            if name not in existing:
                database.execute(
                    f"ALTER TABLE service_invoices ADD COLUMN {name} {definition}"
                )

        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_service_invoices_issue_date "
            "ON service_invoices(issue_date)"
        )
