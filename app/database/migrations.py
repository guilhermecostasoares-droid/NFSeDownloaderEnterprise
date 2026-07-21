class Migrations:

    @staticmethod
    def run(database):

        Migrations.create_downloads(database)

        Migrations.upgrade_downloads(database)

        Migrations.create_settings(database)

        Migrations.create_municipios(database)

        Migrations.create_logs(database)

        Migrations.create_operational_audit_log(database)

        Migrations.create_service_invoices(database)

        Migrations.upgrade_service_invoices(database)

        Migrations.create_service_recipients(database)

        Migrations.upgrade_service_recipients(database)

        Migrations.create_appsheet_cache(database)

        Migrations.create_nfse_shared_sync_queue(database)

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
    def create_operational_audit_log(database):

        database.execute("""

        CREATE TABLE IF NOT EXISTS operational_audit_log(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            occurred_at TEXT NOT NULL,

            user_id TEXT DEFAULT '',

            user_name TEXT DEFAULT '',

            action TEXT NOT NULL,

            entity_type TEXT NOT NULL,

            entity_id TEXT DEFAULT '',

            source TEXT DEFAULT '',

            before_payload TEXT DEFAULT '',

            after_payload TEXT DEFAULT '',

            metadata TEXT DEFAULT ''

        )

        """)

        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_operational_audit_when "
            "ON operational_audit_log(occurred_at)"
        )

        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_operational_audit_entity "
            "ON operational_audit_log(entity_type, entity_id)"
        )

        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_operational_audit_user "
            "ON operational_audit_log(user_id, user_name)"
        )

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
            "payment_status": "TEXT DEFAULT ''",
        }

        for name, definition in columns.items():
            if name not in existing:
                database.execute(
                    f"ALTER TABLE service_invoices ADD COLUMN {name} {definition}"
                )

        Migrations.cleanup_entrada_imported_service_invoices(database)
        Migrations.sync_issue_status_from_nfse(database)

        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_service_invoices_issue_date "
            "ON service_invoices(issue_date)"
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_service_invoices_updated "
            "ON service_invoices(updated_at, id)"
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_service_invoices_issue_status "
            "ON service_invoices(issue_status, id)"
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_service_invoices_upload_status "
            "ON service_invoices(upload_status, id)"
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_service_invoices_payment_status "
            "ON service_invoices(payment_status, id)"
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_service_invoices_model "
            "ON service_invoices(model, id)"
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_service_invoices_group "
            "ON service_invoices(management_group, id)"
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_service_invoices_tag "
            "ON service_invoices(management_tag, id)"
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_service_invoices_transport "
            "ON service_invoices(transport_code, id)"
        )

    @staticmethod
    def cleanup_entrada_imported_service_invoices(database):
        # Entrada import now stores only NF cliente. Clear leftover junk fields
        # on entrada-sourced rows that still have no SAP cost.
        database.execute(
            """
            UPDATE service_invoices
            SET
                customer_document = '',
                customer_name = '',
                municipal_service = '',
                national_service = '',
                description = '',
                customer_invoice_issue_date = NULL,
                vehicle_plate = '',
                center = '',
                model = '',
                nfse_access_key = ''
            WHERE source_kind = 'Descarga/Entrada'
              AND COALESCE(service_value, 0) <= 0
              AND NULLIF(TRIM(nfse_number), '') IS NULL
              AND (
                    NULLIF(TRIM(customer_document), '') IS NOT NULL
                 OR NULLIF(TRIM(customer_name), '') IS NOT NULL
                 OR customer_invoice_issue_date IS NOT NULL
                 OR NULLIF(TRIM(description), '') IS NOT NULL
              )
            """
        )

    @staticmethod
    def sync_issue_status_from_nfse(database):
        database.execute(
            """
            UPDATE service_invoices
            SET issue_status = 'Emitida'
            WHERE NULLIF(TRIM(nfse_number), '') IS NOT NULL
            """
        )
        database.execute(
            """
            UPDATE service_invoices
            SET issue_status = 'Emissão Pendente'
            WHERE NULLIF(TRIM(nfse_number), '') IS NULL
              AND COALESCE(service_value, 0) > 0
            """
        )
        database.execute(
            """
            UPDATE service_invoices
            SET issue_status = 'Sem custo SAP'
            WHERE NULLIF(TRIM(nfse_number), '') IS NULL
              AND COALESCE(service_value, 0) <= 0
            """
        )

    # ---------------------------------------------------------

    @staticmethod
    def create_service_recipients(database):

        database.execute("""

        CREATE TABLE IF NOT EXISTS service_recipients(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            code TEXT NOT NULL,

            document TEXT NOT NULL,

            municipal_registration TEXT DEFAULT '',

            name TEXT NOT NULL,

            address_street TEXT DEFAULT '',

            address_number TEXT DEFAULT '',

            address_complement TEXT DEFAULT '',

            address_district TEXT DEFAULT '',

            address_city TEXT DEFAULT '',

            address_state TEXT DEFAULT '',

            address_zip TEXT DEFAULT '',

            municipality_code TEXT DEFAULT '',

            created_at TEXT,

            updated_at TEXT

        )

        """)

        database.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_service_recipients_code "
            "ON service_recipients(code)"
        )

    @staticmethod
    def upgrade_service_recipients(database):
        database.execute(
            "DROP INDEX IF EXISTS idx_service_recipients_document"
        )

    @staticmethod
    def create_appsheet_cache(database):
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS appsheet_cache_meta(
                table_name TEXT PRIMARY KEY,
                synced_at TEXT,
                row_count INTEGER DEFAULT 0,
                status TEXT DEFAULT 'ok',
                message TEXT DEFAULT ''
            )
            """
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS appsheet_cache_rows(
                table_name TEXT NOT NULL,
                row_key TEXT NOT NULL,
                payload TEXT NOT NULL,
                PRIMARY KEY (table_name, row_key)
            )
            """
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_appsheet_cache_rows_table "
            "ON appsheet_cache_rows(table_name)"
        )

    @staticmethod
    def create_nfse_shared_sync_queue(database):
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS nfse_shared_sync_queue(
                record_key TEXT PRIMARY KEY,
                operation TEXT DEFAULT 'upsert',
                queued_at TEXT NOT NULL,
                attempts INTEGER DEFAULT 0,
                last_error TEXT DEFAULT ''
            )
            """
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_nfse_shared_sync_queue_queued "
            "ON nfse_shared_sync_queue(queued_at)"
        )
