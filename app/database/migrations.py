class Migrations:
    @staticmethod
    def run(database):
        Migrations.create_downloads(database)
        Migrations.create_settings(database)
        Migrations.create_municipios(database)
        Migrations.create_logs(database)
        Migrations.create_operational_audit_log(database)
        Migrations.create_service_invoices(database)
        Migrations.create_service_recipients(database)
        Migrations.create_appsheet_cache(database)
        Migrations.create_nfse_shared_sync_queue(database)

    @staticmethod
    def create_downloads(database):
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS downloads(
                id BIGSERIAL PRIMARY KEY,
                municipio TEXT,
                xml INTEGER DEFAULT 0,
                pdf INTEGER DEFAULT 0,
                status TEXT,
                tempo DOUBLE PRECISION,
                data_execucao TEXT,
                numero_nfse TEXT DEFAULT '',
                chave_acesso TEXT DEFAULT '',
                arquivo_origem TEXT DEFAULT '',
                xml_path TEXT DEFAULT '',
                pdf_path TEXT DEFAULT '',
                detalhes TEXT DEFAULT '',
                data_emissao TEXT,
                nota_cliente TEXT DEFAULT '',
                upload INTEGER DEFAULT 0,
                upload_status TEXT DEFAULT '',
                data_nf_cliente TEXT
            )
            """
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_downloads_numero_nfse ON downloads(numero_nfse)"
        )

    @staticmethod
    def create_settings(database):
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS configuracoes(
                chave TEXT PRIMARY KEY,
                valor TEXT
            )
            """
        )

    @staticmethod
    def create_municipios(database):
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS municipios(
                id BIGSERIAL PRIMARY KEY,
                nome TEXT UNIQUE
            )
            """
        )

    @staticmethod
    def create_logs(database):
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS logs(
                id BIGSERIAL PRIMARY KEY,
                nivel TEXT,
                mensagem TEXT,
                data_hora TEXT
            )
            """
        )

    @staticmethod
    def create_operational_audit_log(database):
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS operational_audit_log(
                id BIGSERIAL PRIMARY KEY,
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
            """
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_operational_audit_when ON operational_audit_log(occurred_at)"
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_operational_audit_entity ON operational_audit_log(entity_type, entity_id)"
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_operational_audit_user ON operational_audit_log(user_id, user_name)"
        )

    @staticmethod
    def create_service_invoices(database):
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS service_invoices(
                id BIGSERIAL PRIMARY KEY,
                customer_invoice TEXT NOT NULL,
                customer_document TEXT DEFAULT '',
                municipal_service TEXT DEFAULT '',
                national_service TEXT DEFAULT '',
                service_value DOUBLE PRECISION DEFAULT 0,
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
                updated_at TEXT,
                nfse_access_key TEXT DEFAULT '',
                verification_code TEXT DEFAULT '',
                issue_date TEXT,
                competence TEXT DEFAULT '',
                provider_document TEXT DEFAULT '',
                provider_name TEXT DEFAULT '',
                customer_name TEXT DEFAULT '',
                net_value DOUBLE PRECISION DEFAULT 0,
                iss_value DOUBLE PRECISION DEFAULT 0,
                center TEXT DEFAULT '',
                model TEXT DEFAULT '',
                source_kind TEXT DEFAULT '',
                customer_invoice_issue_date TEXT,
                vehicle_plate TEXT DEFAULT '',
                management_group TEXT DEFAULT '',
                management_tag TEXT DEFAULT '',
                payment_status TEXT DEFAULT ''
            )
            """
        )
        database.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_service_invoices_customer ON service_invoices(customer_invoice, transport_code)"
        )
        for name, columns in {
            "idx_service_invoices_nfse": "nfse_number",
            "idx_service_invoices_issue_date": "issue_date",
            "idx_service_invoices_updated": "updated_at, id",
            "idx_service_invoices_issue_status": "issue_status, id",
            "idx_service_invoices_upload_status": "upload_status, id",
            "idx_service_invoices_payment_status": "payment_status, id",
            "idx_service_invoices_model": "model, id",
            "idx_service_invoices_group": "management_group, id",
            "idx_service_invoices_tag": "management_tag, id",
            "idx_service_invoices_transport": "transport_code, id",
        }.items():
            database.execute(f"CREATE INDEX IF NOT EXISTS {name} ON service_invoices({columns})")

    @staticmethod
    def create_service_recipients(database):
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS service_recipients(
                id BIGSERIAL PRIMARY KEY,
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
            """
        )
        database.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_service_recipients_code ON service_recipients(code)"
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
                payload JSONB NOT NULL,
                PRIMARY KEY (table_name, row_key)
            )
            """
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_appsheet_cache_rows_table ON appsheet_cache_rows(table_name)"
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
            "CREATE INDEX IF NOT EXISTS idx_nfse_shared_sync_queue_queued ON nfse_shared_sync_queue(queued_at)"
        )
