class Migrations:
    DEFAULT_COMPANY_ID = "tsgjml"
    DEFAULT_BRANCH_ID = "tsgjml-matriz"
    LEGACY_DEFAULT_COMPANY_ID = "default-company"
    LEGACY_DEFAULT_BRANCH_ID = "default-branch"
    SCHEMA_MARKER = "migration.full_schema.20260728"

    @staticmethod
    def run(database):
        if Migrations._migration_done(database, Migrations.SCHEMA_MARKER):
            return
        Migrations.create_enterprise_scope(database)
        Migrations.create_downloads(database)
        Migrations.create_settings(database)
        Migrations.create_logs(database)
        Migrations.create_operational_audit_log(database)
        Migrations.create_service_invoices(database)
        Migrations.create_service_recipients(database)
        Migrations.create_erp_foundation(database)
        Migrations.extend_erp_foundation(database)
        Migrations.create_fiscal_emission_foundation(database)
        Migrations.create_cte_emission_foundation(database)
        Migrations.create_trip_management_foundation(database)
        Migrations.create_enterprise_governance_foundation(database)
        Migrations.create_appsheet_cache(database)
        Migrations.create_nfse_shared_sync_queue(database)
        Migrations.apply_enterprise_scope_columns(database)
        Migrations.sync_service_recipients_to_parties(database)
        Migrations._mark_migration_done(database, Migrations.SCHEMA_MARKER)

    @staticmethod
    def create_enterprise_scope(database):
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS expedire_companies(
                company_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                legal_name TEXT DEFAULT '',
                trade_name TEXT DEFAULT '',
                nickname TEXT DEFAULT '',
                document TEXT DEFAULT '',
                document_root TEXT DEFAULT '',
                document_prefix TEXT DEFAULT '',
                state_registration TEXT DEFAULT '',
                municipal_registration TEXT DEFAULT '',
                tax_regime TEXT DEFAULT '',
                email TEXT DEFAULT '',
                phone TEXT DEFAULT '',
                address_street TEXT DEFAULT '',
                address_number TEXT DEFAULT '',
                address_complement TEXT DEFAULT '',
                address_district TEXT DEFAULT '',
                address_city TEXT DEFAULT '',
                address_state TEXT DEFAULT '',
                address_zip TEXT DEFAULT '',
                address_country TEXT DEFAULT 'Brasil',
                municipality_code TEXT DEFAULT '',
                responsible_name TEXT DEFAULT '',
                responsible_email TEXT DEFAULT '',
                active INTEGER DEFAULT 1,
                notes TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS expedire_branches(
                branch_id TEXT PRIMARY KEY,
                company_id TEXT NOT NULL,
                name TEXT NOT NULL,
                code TEXT DEFAULT '',
                legal_name TEXT DEFAULT '',
                trade_name TEXT DEFAULT '',
                nickname TEXT DEFAULT '',
                document TEXT DEFAULT '',
                document_root TEXT DEFAULT '',
                document_prefix TEXT DEFAULT '',
                branch_order TEXT DEFAULT '',
                state_registration TEXT DEFAULT '',
                municipal_registration TEXT DEFAULT '',
                municipality_code TEXT DEFAULT '',
                address_street TEXT DEFAULT '',
                address_number TEXT DEFAULT '',
                address_complement TEXT DEFAULT '',
                address_district TEXT DEFAULT '',
                address_city TEXT DEFAULT '',
                address_state TEXT DEFAULT '',
                address_zip TEXT DEFAULT '',
                address_country TEXT DEFAULT 'Brasil',
                email TEXT DEFAULT '',
                phone TEXT DEFAULT '',
                responsible_name TEXT DEFAULT '',
                responsible_email TEXT DEFAULT '',
                fiscal_environment TEXT DEFAULT 'homologacao',
                timezone TEXT DEFAULT 'America/Sao_Paulo',
                sap_terminal TEXT DEFAULT '',
                sap_node TEXT DEFAULT '',
                active INTEGER DEFAULT 1,
                config_payload TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_expedire_branches_company ON expedire_branches(company_id)"
        )
        for table_name in ("expedire_companies", "expedire_branches"):
            for column_name, definition in (
                ("legal_name", "TEXT DEFAULT ''"),
                ("trade_name", "TEXT DEFAULT ''"),
                ("nickname", "TEXT DEFAULT ''"),
                ("document_root", "TEXT DEFAULT ''"),
                ("document_prefix", "TEXT DEFAULT ''"),
                ("state_registration", "TEXT DEFAULT ''"),
                ("municipal_registration", "TEXT DEFAULT ''"),
                ("email", "TEXT DEFAULT ''"),
                ("phone", "TEXT DEFAULT ''"),
                ("address_street", "TEXT DEFAULT ''"),
                ("address_number", "TEXT DEFAULT ''"),
                ("address_complement", "TEXT DEFAULT ''"),
                ("address_district", "TEXT DEFAULT ''"),
                ("address_city", "TEXT DEFAULT ''"),
                ("address_state", "TEXT DEFAULT ''"),
                ("address_zip", "TEXT DEFAULT ''"),
                ("address_country", "TEXT DEFAULT 'Brasil'"),
                ("municipality_code", "TEXT DEFAULT ''"),
                ("responsible_name", "TEXT DEFAULT ''"),
                ("responsible_email", "TEXT DEFAULT ''"),
                ("notes", "TEXT DEFAULT ''"),
            ):
                Migrations._add_column_if_missing(
                    database,
                    table_name,
                    column_name,
                    definition,
                )
        Migrations._add_column_if_missing(
            database,
            "expedire_branches",
            "branch_order",
            "TEXT DEFAULT ''",
        )
        for column_name, definition in (
            ("tax_regime", "TEXT DEFAULT ''"),
        ):
            Migrations._add_column_if_missing(
                database,
                "expedire_companies",
                column_name,
                definition,
            )
        for column_name, definition in (
            ("fiscal_environment", "TEXT DEFAULT 'homologacao'"),
            ("timezone", "TEXT DEFAULT 'America/Sao_Paulo'"),
        ):
            Migrations._add_column_if_missing(
                database,
                "expedire_branches",
                column_name,
                definition,
            )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_expedire_companies_document_root ON expedire_companies(document_root)"
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_expedire_companies_document_prefix ON expedire_companies(document_prefix)"
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_expedire_branches_document_root ON expedire_branches(document_root)"
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS expedire_user_branch_access(
                id BIGSERIAL PRIMARY KEY,
                user_id TEXT NOT NULL,
                user_name TEXT DEFAULT '',
                company_id TEXT NOT NULL,
                branch_id TEXT NOT NULL,
                role TEXT DEFAULT '',
                function_name TEXT DEFAULT '',
                department TEXT DEFAULT '',
                access_profile TEXT DEFAULT '',
                permissions_payload TEXT DEFAULT '',
                starts_at TEXT DEFAULT '',
                ends_at TEXT DEFAULT '',
                active INTEGER DEFAULT 1,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        for column_name, definition in (
            ("function_name", "TEXT DEFAULT ''"),
            ("department", "TEXT DEFAULT ''"),
            ("access_profile", "TEXT DEFAULT ''"),
            ("permissions_payload", "TEXT DEFAULT ''"),
            ("starts_at", "TEXT DEFAULT ''"),
            ("ends_at", "TEXT DEFAULT ''"),
            ("updated_at", "TEXT DEFAULT ''"),
        ):
            Migrations._add_column_if_missing(
                database,
                "expedire_user_branch_access",
                column_name,
                definition,
            )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_expedire_user_branch_user ON expedire_user_branch_access(user_id, active)"
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS expedire_branch_settings(
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT NOT NULL,
                setting_key TEXT NOT NULL,
                setting_value TEXT DEFAULT '',
                updated_at TEXT,
                PRIMARY KEY (branch_id, setting_key)
            )
            """
        )
        Migrations._add_column_if_missing(
            database,
            "expedire_branch_settings",
            "company_id",
            "TEXT DEFAULT 'tsgjml'",
        )
        now_sql = "CURRENT_TIMESTAMP"
        database.execute(
            f"""
            INSERT INTO expedire_companies(company_id, name, trade_name, nickname, created_at, updated_at)
            VALUES (?, ?, ?, ?, {now_sql}, {now_sql})
            ON CONFLICT(company_id) DO UPDATE SET
                name = EXCLUDED.name,
                trade_name = EXCLUDED.trade_name,
                nickname = EXCLUDED.nickname,
                updated_at = EXCLUDED.updated_at
            """,
            (Migrations.DEFAULT_COMPANY_ID, "TSGJML", "TSGJML", "TSGJML"),
        )
        database.execute(
            f"""
            INSERT INTO expedire_branches(
                branch_id,
                company_id,
                name,
                code,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, {now_sql}, {now_sql})
            ON CONFLICT(branch_id) DO UPDATE SET
                company_id = EXCLUDED.company_id,
                name = EXCLUDED.name,
                code = EXCLUDED.code,
                updated_at = EXCLUDED.updated_at
            """,
            (
                Migrations.DEFAULT_BRANCH_ID,
                Migrations.DEFAULT_COMPANY_ID,
                "TSGJML Matriz",
                "MATRIZ",
            ),
        )
        Migrations._migrate_legacy_default_scope(database)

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
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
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
        database.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_operational_audit_scope_when
            ON operational_audit_log(company_id, branch_id, occurred_at)
            """
        )
        database.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_operational_audit_action_scope
            ON operational_audit_log(company_id, branch_id, action, entity_type)
            """
        )

    @staticmethod
    def create_enterprise_governance_foundation(database):
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_branch_parameters(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                parameter_key TEXT NOT NULL,
                parameter_group TEXT DEFAULT '',
                parameter_value TEXT DEFAULT '',
                value_type TEXT DEFAULT 'text',
                description TEXT DEFAULT '',
                active INTEGER DEFAULT 1,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_branch_parameters_key_scope
            ON erp_branch_parameters(company_id, branch_id, parameter_key)
            """
        )
        database.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_erp_branch_parameters_group_scope
            ON erp_branch_parameters(company_id, branch_id, parameter_group, active)
            """
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_release_checklist_items(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                release_code TEXT NOT NULL,
                item_key TEXT NOT NULL,
                category TEXT DEFAULT '',
                requirement TEXT NOT NULL,
                status TEXT DEFAULT 'Pendente',
                severity TEXT DEFAULT 'Media',
                owner TEXT DEFAULT '',
                due_at TEXT DEFAULT '',
                evidence TEXT DEFAULT '',
                resolved_at TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_release_checklist_key_scope
            ON erp_release_checklist_items(company_id, branch_id, release_code, item_key)
            """
        )
        database.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_erp_release_checklist_status_scope
            ON erp_release_checklist_items(company_id, branch_id, status, severity, id DESC)
            """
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
    def create_erp_foundation(database):
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_parties(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                code TEXT NOT NULL,
                name TEXT NOT NULL,
                document TEXT DEFAULT '',
                party_type TEXT DEFAULT '',
                email TEXT DEFAULT '',
                phone TEXT DEFAULT '',
                city TEXT DEFAULT '',
                state TEXT DEFAULT '',
                active INTEGER DEFAULT 1,
                notes TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_parties_code_scope
            ON erp_parties(company_id, branch_id, code)
            """
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_erp_parties_type_scope ON erp_parties(company_id, branch_id, party_type, active)"
        )

        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_drivers(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                code TEXT NOT NULL,
                name TEXT NOT NULL,
                document TEXT DEFAULT '',
                cnh_number TEXT DEFAULT '',
                cnh_category TEXT DEFAULT '',
                cnh_expires_at TEXT DEFAULT '',
                phone TEXT DEFAULT '',
                status TEXT DEFAULT 'Ativo',
                notes TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_drivers_code_scope
            ON erp_drivers(company_id, branch_id, code)
            """
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_erp_drivers_status_scope ON erp_drivers(company_id, branch_id, status)"
        )

        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_vehicles(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                code TEXT NOT NULL,
                plate TEXT NOT NULL,
                vehicle_type TEXT DEFAULT '',
                ownership TEXT DEFAULT 'Proprio',
                status TEXT DEFAULT 'Ativo',
                driver_id INTEGER,
                third_party_id INTEGER,
                renavam TEXT DEFAULT '',
                document_expires_at TEXT DEFAULT '',
                odometer DOUBLE PRECISION DEFAULT 0,
                notes TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_vehicles_code_scope
            ON erp_vehicles(company_id, branch_id, code)
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_vehicles_plate_scope
            ON erp_vehicles(company_id, branch_id, plate)
            """
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_erp_vehicles_status_scope ON erp_vehicles(company_id, branch_id, status)"
        )

        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_maintenance_orders(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                order_number TEXT NOT NULL,
                asset_kind TEXT DEFAULT 'vehicle',
                vehicle_id INTEGER,
                equipment_id TEXT DEFAULT '',
                supplier_id INTEGER,
                cost_center TEXT DEFAULT '',
                maintenance_type TEXT DEFAULT 'Corretiva',
                status TEXT DEFAULT 'Aberta',
                opened_at TEXT DEFAULT '',
                due_at TEXT DEFAULT '',
                closed_at TEXT DEFAULT '',
                description TEXT DEFAULT '',
                total_amount DOUBLE PRECISION DEFAULT 0,
                generate_payable INTEGER DEFAULT 0,
                payable_id INTEGER,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_maintenance_orders_number_scope
            ON erp_maintenance_orders(company_id, branch_id, order_number)
            """
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_erp_maintenance_orders_status_scope ON erp_maintenance_orders(company_id, branch_id, status)"
        )

        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_accounts_payable(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                title_number TEXT NOT NULL,
                supplier_id INTEGER,
                source_type TEXT DEFAULT '',
                source_id TEXT DEFAULT '',
                cost_center TEXT DEFAULT '',
                description TEXT DEFAULT '',
                amount DOUBLE PRECISION DEFAULT 0,
                due_date TEXT DEFAULT '',
                paid_at TEXT DEFAULT '',
                status TEXT DEFAULT 'Aberto',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_accounts_payable_title_scope
            ON erp_accounts_payable(company_id, branch_id, title_number)
            """
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_erp_accounts_payable_status_scope ON erp_accounts_payable(company_id, branch_id, status, due_date)"
        )
        Migrations.create_financial_automation_items(database)

    @staticmethod
    def extend_erp_foundation(database):
        for column_name, definition in (
            ("is_customer", "INTEGER DEFAULT 0"),
            ("is_supplier", "INTEGER DEFAULT 0"),
            ("is_carrier", "INTEGER DEFAULT 0"),
            ("is_third_party", "INTEGER DEFAULT 0"),
            ("is_payer", "INTEGER DEFAULT 0"),
            ("municipal_registration", "TEXT DEFAULT ''"),
            ("address_street", "TEXT DEFAULT ''"),
            ("address_number", "TEXT DEFAULT ''"),
            ("address_district", "TEXT DEFAULT ''"),
            ("address_zip", "TEXT DEFAULT ''"),
            ("municipality_code", "TEXT DEFAULT ''"),
            ("payment_terms", "TEXT DEFAULT ''"),
        ):
            Migrations._add_column_if_missing(
                database,
                "erp_parties",
                column_name,
                definition,
            )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_erp_parties_roles_scope ON erp_parties(company_id, branch_id, is_customer, is_supplier, is_payer)"
        )

        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_cost_centers(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                code TEXT NOT NULL,
                name TEXT NOT NULL,
                manager TEXT DEFAULT '',
                active INTEGER DEFAULT 1,
                notes TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_cost_centers_code_scope
            ON erp_cost_centers(company_id, branch_id, code)
            """
        )

        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_chart_accounts(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                code TEXT NOT NULL,
                name TEXT NOT NULL,
                account_type TEXT DEFAULT 'Despesa',
                parent_code TEXT DEFAULT '',
                active INTEGER DEFAULT 1,
                notes TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_chart_accounts_code_scope
            ON erp_chart_accounts(company_id, branch_id, code)
            """
        )

        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_contracts(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                contract_number TEXT NOT NULL,
                party_id INTEGER,
                contract_type TEXT DEFAULT 'Fornecedor',
                status TEXT DEFAULT 'Ativo',
                starts_at TEXT DEFAULT '',
                ends_at TEXT DEFAULT '',
                value DOUBLE PRECISION DEFAULT 0,
                billing_rule TEXT DEFAULT '',
                adjustment_rule TEXT DEFAULT '',
                cost_center TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_contracts_number_scope
            ON erp_contracts(company_id, branch_id, contract_number)
            """
        )

        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_accounts_receivable(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                title_number TEXT NOT NULL,
                customer_id INTEGER,
                source_type TEXT DEFAULT '',
                source_id TEXT DEFAULT '',
                cost_center TEXT DEFAULT '',
                description TEXT DEFAULT '',
                amount DOUBLE PRECISION DEFAULT 0,
                due_date TEXT DEFAULT '',
                received_at TEXT DEFAULT '',
                status TEXT DEFAULT 'Aberto',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_accounts_receivable_title_scope
            ON erp_accounts_receivable(company_id, branch_id, title_number)
            """
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_erp_accounts_receivable_status_scope ON erp_accounts_receivable(company_id, branch_id, status, due_date)"
        )
        Migrations.create_financial_automation_items(database)

        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_employees(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                code TEXT NOT NULL,
                name TEXT NOT NULL,
                document TEXT DEFAULT '',
                email TEXT DEFAULT '',
                phone TEXT DEFAULT '',
                role TEXT DEFAULT '',
                department TEXT DEFAULT '',
                cost_center TEXT DEFAULT '',
                employment_type TEXT DEFAULT '',
                admission_date TEXT DEFAULT '',
                termination_date TEXT DEFAULT '',
                status TEXT DEFAULT 'Ativo',
                aso_expires_at TEXT DEFAULT '',
                training_status TEXT DEFAULT '',
                bank_name TEXT DEFAULT '',
                bank_agency TEXT DEFAULT '',
                bank_account TEXT DEFAULT '',
                pix_key TEXT DEFAULT '',
                salary_amount DOUBLE PRECISION DEFAULT 0,
                source_type TEXT DEFAULT '',
                source_id TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_employees_code_scope
            ON erp_employees(company_id, branch_id, code)
            """
        )
        for column_name, definition in (
            ("email", "TEXT DEFAULT ''"),
            ("phone", "TEXT DEFAULT ''"),
            ("cost_center", "TEXT DEFAULT ''"),
            ("employment_type", "TEXT DEFAULT ''"),
            ("termination_date", "TEXT DEFAULT ''"),
            ("bank_name", "TEXT DEFAULT ''"),
            ("bank_agency", "TEXT DEFAULT ''"),
            ("bank_account", "TEXT DEFAULT ''"),
            ("pix_key", "TEXT DEFAULT ''"),
            ("salary_amount", "DOUBLE PRECISION DEFAULT 0"),
            ("source_type", "TEXT DEFAULT ''"),
            ("source_id", "TEXT DEFAULT ''"),
        ):
            Migrations._add_column_if_missing(
                database,
                "erp_employees",
                column_name,
                definition,
            )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_erp_employees_document_scope ON erp_employees(company_id, branch_id, document)"
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_employee_system_users(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                employee_id INTEGER,
                user_id TEXT NOT NULL,
                username TEXT DEFAULT '',
                email TEXT DEFAULT '',
                document TEXT DEFAULT '',
                role TEXT DEFAULT '',
                access_profile TEXT DEFAULT '',
                auth_source TEXT DEFAULT 'Users',
                source_id TEXT DEFAULT '',
                password_hash TEXT DEFAULT '',
                first_access INTEGER DEFAULT 0,
                active INTEGER DEFAULT 1,
                last_login_at TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_employee_system_users_user_scope
            ON erp_employee_system_users(company_id, branch_id, user_id)
            """
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_erp_employee_system_users_employee ON erp_employee_system_users(employee_id, active)"
        )

        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_opportunities(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                opportunity_number TEXT NOT NULL,
                customer_id INTEGER,
                title TEXT NOT NULL,
                stage TEXT DEFAULT 'Prospeccao',
                expected_value DOUBLE PRECISION DEFAULT 0,
                expected_close_at TEXT DEFAULT '',
                owner TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_opportunities_number_scope
            ON erp_opportunities(company_id, branch_id, opportunity_number)
            """
        )

        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_transport_fiscal_documents(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                document_number TEXT NOT NULL,
                document_type TEXT DEFAULT 'CT-e',
                status TEXT DEFAULT 'Rascunho',
                customer_id INTEGER,
                carrier_id INTEGER,
                vehicle_id INTEGER,
                driver_id INTEGER,
                source_type TEXT DEFAULT '',
                source_id TEXT DEFAULT '',
                xml_path TEXT DEFAULT '',
                pdf_path TEXT DEFAULT '',
                issue_date TEXT DEFAULT '',
                total_amount DOUBLE PRECISION DEFAULT 0,
                notes TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_transport_docs_number_scope
            ON erp_transport_fiscal_documents(company_id, branch_id, document_type, document_number)
            """
        )

    @staticmethod
    def create_financial_automation_items(database):
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_financial_automation_items(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                item_type TEXT NOT NULL,
                status TEXT DEFAULT 'Aberto',
                source_type TEXT DEFAULT '',
                source_id TEXT DEFAULT '',
                title_kind TEXT DEFAULT '',
                title_id INTEGER,
                title_number TEXT DEFAULT '',
                party_id INTEGER,
                amount DOUBLE PRECISION DEFAULT 0,
                due_date TEXT DEFAULT '',
                message TEXT NOT NULL,
                resolved_at TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        for statement in (
            """
            CREATE INDEX IF NOT EXISTS idx_erp_financial_auto_status_scope
            ON erp_financial_automation_items(company_id, branch_id, status, item_type, id DESC)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_erp_financial_auto_source_scope
            ON erp_financial_automation_items(company_id, branch_id, source_type, source_id)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_erp_financial_auto_due_scope
            ON erp_financial_automation_items(company_id, branch_id, due_date, title_kind)
            """,
        ):
            database.execute(statement)

    @staticmethod
    def create_fiscal_emission_foundation(database):
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_fiscal_certificates(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                label TEXT NOT NULL,
                certificate_path TEXT NOT NULL,
                password_env TEXT DEFAULT '',
                subject TEXT DEFAULT '',
                issuer TEXT DEFAULT '',
                serial_number TEXT DEFAULT '',
                holder_document TEXT DEFAULT '',
                valid_from TEXT DEFAULT '',
                valid_until TEXT DEFAULT '',
                environment TEXT DEFAULT 'homologacao',
                active INTEGER DEFAULT 1,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_fiscal_certificates_label_scope
            ON erp_fiscal_certificates(company_id, branch_id, label)
            """
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_fiscal_series(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                document_type TEXT NOT NULL,
                model TEXT DEFAULT '',
                series TEXT NOT NULL,
                next_number INTEGER DEFAULT 1,
                environment TEXT DEFAULT 'homologacao',
                active INTEGER DEFAULT 1,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_fiscal_series_scope
            ON erp_fiscal_series(company_id, branch_id, document_type, series, environment)
            """
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_fiscal_emission_attempts(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                fiscal_document_id INTEGER,
                document_type TEXT DEFAULT '',
                environment TEXT DEFAULT 'homologacao',
                status TEXT DEFAULT 'Preparado',
                request_xml_path TEXT DEFAULT '',
                signed_xml_path TEXT DEFAULT '',
                response_payload TEXT DEFAULT '',
                protocol TEXT DEFAULT '',
                access_key TEXT DEFAULT '',
                rejection_code TEXT DEFAULT '',
                rejection_message TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_erp_fiscal_attempts_document ON erp_fiscal_emission_attempts(company_id, branch_id, fiscal_document_id)"
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_fiscal_emission_profiles(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                name TEXT NOT NULL,
                document_type TEXT NOT NULL,
                environment TEXT DEFAULT 'homologacao',
                model TEXT DEFAULT '',
                series TEXT DEFAULT '',
                issuer_cnpj TEXT DEFAULT '',
                issuer_state_registration TEXT DEFAULT '',
                issuer_municipal_registration TEXT DEFAULT '',
                emission_provider TEXT DEFAULT '',
                certificate_id INTEGER,
                service_taker_id INTEGER,
                tax_regime TEXT DEFAULT '',
                cfop TEXT DEFAULT '',
                cst TEXT DEFAULT '',
                municipal_service_code TEXT DEFAULT '',
                operation_nature TEXT DEFAULT '',
                default_payload_json TEXT DEFAULT '',
                active INTEGER DEFAULT 1,
                notes TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_fiscal_emission_profiles_scope
            ON erp_fiscal_emission_profiles(company_id, branch_id, document_type, name, environment)
            """
        )
        database.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_erp_fiscal_emission_profiles_type_scope
            ON erp_fiscal_emission_profiles(company_id, branch_id, document_type, active, id DESC)
            """
        )
        for column_name, definition in (
            ("environment", "TEXT DEFAULT 'homologacao'"),
            ("model", "TEXT DEFAULT ''"),
            ("series", "TEXT DEFAULT ''"),
            ("issuer_cnpj", "TEXT DEFAULT ''"),
            ("access_key", "TEXT DEFAULT ''"),
            ("protocol", "TEXT DEFAULT ''"),
            ("rejection_code", "TEXT DEFAULT ''"),
            ("rejection_message", "TEXT DEFAULT ''"),
            ("payload_json", "TEXT DEFAULT ''"),
            ("validation_status", "TEXT DEFAULT 'Pendente'"),
            ("validation_errors", "TEXT DEFAULT ''"),
            ("signed_xml_path", "TEXT DEFAULT ''"),
        ):
            Migrations._add_column_if_missing(
                database,
                "erp_transport_fiscal_documents",
                column_name,
                definition,
            )
        for statement in (
            """
            CREATE INDEX IF NOT EXISTS idx_erp_transport_docs_access_key_scope
            ON erp_transport_fiscal_documents(company_id, branch_id, access_key)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_erp_transport_docs_type_env_series_scope
            ON erp_transport_fiscal_documents(company_id, branch_id, document_type, environment, series, document_number)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_erp_transport_docs_source_scope
            ON erp_transport_fiscal_documents(company_id, branch_id, source_type, source_id)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_erp_transport_docs_scope_id
            ON erp_transport_fiscal_documents(company_id, branch_id, id DESC)
            """,
        ):
            database.execute(statement)

    @staticmethod
    def create_cte_emission_foundation(database):
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_cte_profiles(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                name TEXT NOT NULL,
                profile_scope TEXT DEFAULT 'branch',
                user_id TEXT DEFAULT '',
                environment TEXT DEFAULT 'homologacao',
                uf TEXT DEFAULT 'MG',
                issuer_cnpj TEXT DEFAULT '',
                issuer_state_registration TEXT DEFAULT '',
                series TEXT DEFAULT '1',
                cfop TEXT DEFAULT '',
                cst TEXT DEFAULT '',
                modal TEXT DEFAULT '01',
                service_type TEXT DEFAULT '0',
                cte_type TEXT DEFAULT '0',
                globalized TEXT DEFAULT '0',
                origin_municipality_code TEXT DEFAULT '',
                destination_municipality_code TEXT DEFAULT '',
                service_taker_id INTEGER,
                service_taker_role TEXT DEFAULT 'remetente',
                freight_components_json TEXT DEFAULT '',
                default_payload_json TEXT DEFAULT '',
                active INTEGER DEFAULT 1,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_cte_profiles_name_scope
            ON erp_cte_profiles(company_id, branch_id, name)
            """
        )
        database.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_erp_cte_profiles_scope_id
            ON erp_cte_profiles(company_id, branch_id, id DESC)
            """
        )
        database.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_erp_cte_profiles_user_scope
            ON erp_cte_profiles(company_id, branch_id, profile_scope, user_id, active)
            """
        )
        for column_name, definition in (
            ("profile_scope", "TEXT DEFAULT 'branch'"),
            ("user_id", "TEXT DEFAULT ''"),
            ("invoice_reuse_policy", "TEXT DEFAULT 'block_same_branch'"),
        ):
            Migrations._add_column_if_missing(
                database,
                "erp_cte_profiles",
                column_name,
                definition,
            )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_cte_linked_invoices(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                cte_document_id INTEGER,
                batch_id INTEGER,
                sender_document_source TEXT DEFAULT 'terminal_notas_fiscais',
                sender_document_id TEXT DEFAULT '',
                access_key TEXT NOT NULL,
                invoice_number TEXT DEFAULT '',
                invoice_series TEXT DEFAULT '',
                invoice_model TEXT DEFAULT '55',
                issuer_document TEXT DEFAULT '',
                issuer_name TEXT DEFAULT '',
                recipient_document TEXT DEFAULT '',
                recipient_name TEXT DEFAULT '',
                total_amount DOUBLE PRECISION DEFAULT 0,
                gross_weight DOUBLE PRECISION DEFAULT 0,
                net_weight DOUBLE PRECISION DEFAULT 0,
                volumes DOUBLE PRECISION DEFAULT 0,
                allocated_freight DOUBLE PRECISION DEFAULT 0,
                xml_path TEXT DEFAULT '',
                xml_hash TEXT DEFAULT '',
                payload_json TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        for column_name, definition in (
            ("sender_document_source", "TEXT DEFAULT 'terminal_notas_fiscais'"),
            ("sender_document_id", "TEXT DEFAULT ''"),
            ("fiscal_rule_code", "TEXT DEFAULT ''"),
            ("fiscal_rule_result", "TEXT DEFAULT ''"),
        ):
            Migrations._add_column_if_missing(
                database,
                "erp_cte_linked_invoices",
                column_name,
                definition,
            )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_cte_linked_invoices_cte_key_scope
            ON erp_cte_linked_invoices(company_id, branch_id, cte_document_id, access_key)
            """
        )
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_erp_cte_linked_invoices_batch ON erp_cte_linked_invoices(company_id, branch_id, batch_id)"
        )
        database.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_erp_cte_linked_invoices_access_key_scope
            ON erp_cte_linked_invoices(company_id, branch_id, access_key)
            """
        )
        database.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_erp_cte_linked_invoices_sender_doc_scope
            ON erp_cte_linked_invoices(company_id, branch_id, sender_document_source, sender_document_id)
            """
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_cte_batch_jobs(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                batch_number TEXT NOT NULL,
                mode TEXT DEFAULT 'one_per_invoice',
                allocation_method TEXT DEFAULT 'invoice_weight',
                total_freight_value DOUBLE PRECISION DEFAULT 0,
                service_taker_id INTEGER,
                profile_id INTEGER,
                status TEXT DEFAULT 'Criado',
                requested_keys TEXT DEFAULT '',
                created_documents TEXT DEFAULT '',
                errors TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_cte_batch_jobs_number_scope
            ON erp_cte_batch_jobs(company_id, branch_id, batch_number)
            """
        )
        database.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_erp_cte_batch_jobs_status_scope
            ON erp_cte_batch_jobs(company_id, branch_id, status, id DESC)
            """
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_cte_sync_states(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                issuer_cnpj TEXT NOT NULL,
                environment TEXT DEFAULT 'homologacao',
                series TEXT DEFAULT '',
                last_nsu TEXT DEFAULT '0',
                max_nsu TEXT DEFAULT '0',
                last_sync_at TEXT DEFAULT '',
                status TEXT DEFAULT '',
                message TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_cte_sync_states_scope
            ON erp_cte_sync_states(company_id, branch_id, issuer_cnpj, environment, series)
            """
        )
        database.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_erp_cte_sync_states_scope_id
            ON erp_cte_sync_states(company_id, branch_id, id DESC)
            """
        )

    @staticmethod
    def create_trip_management_foundation(database):
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_routes(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                route_code TEXT NOT NULL,
                name TEXT NOT NULL,
                origin_zip TEXT DEFAULT '',
                origin_address TEXT DEFAULT '',
                origin_city TEXT DEFAULT '',
                origin_state TEXT DEFAULT '',
                origin_latitude DOUBLE PRECISION DEFAULT 0,
                origin_longitude DOUBLE PRECISION DEFAULT 0,
                destination_zip TEXT DEFAULT '',
                destination_address TEXT DEFAULT '',
                destination_city TEXT DEFAULT '',
                destination_state TEXT DEFAULT '',
                destination_latitude DOUBLE PRECISION DEFAULT 0,
                destination_longitude DOUBLE PRECISION DEFAULT 0,
                distance_km DOUBLE PRECISION DEFAULT 0,
                distance_source TEXT DEFAULT '',
                estimated_duration_min INTEGER DEFAULT 0,
                toll_estimate DOUBLE PRECISION DEFAULT 0,
                active INTEGER DEFAULT 1,
                notes TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_routes_code_scope
            ON erp_routes(company_id, branch_id, route_code)
            """
        )
        for statement in (
            """
            CREATE INDEX IF NOT EXISTS idx_erp_routes_scope_id
            ON erp_routes(company_id, branch_id, id DESC)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_erp_routes_zip_scope
            ON erp_routes(company_id, branch_id, origin_zip, destination_zip)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_erp_routes_city_scope
            ON erp_routes(company_id, branch_id, origin_city, destination_city)
            """,
        ):
            database.execute(statement)
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_trips(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                trip_number TEXT NOT NULL,
                status TEXT DEFAULT 'Planejada',
                trip_type TEXT DEFAULT '',
                operation_origin TEXT DEFAULT '',
                route_id INTEGER,
                origin_zip TEXT DEFAULT '',
                origin_address TEXT DEFAULT '',
                origin_city TEXT DEFAULT '',
                origin_state TEXT DEFAULT '',
                destination_zip TEXT DEFAULT '',
                destination_address TEXT DEFAULT '',
                destination_city TEXT DEFAULT '',
                destination_state TEXT DEFAULT '',
                distance_km DOUBLE PRECISION DEFAULT 0,
                planned_departure_at TEXT DEFAULT '',
                planned_arrival_at TEXT DEFAULT '',
                actual_departure_at TEXT DEFAULT '',
                actual_arrival_at TEXT DEFAULT '',
                carrier_id INTEGER,
                vehicle_id INTEGER,
                tractor_plate TEXT DEFAULT '',
                trailer_plates TEXT DEFAULT '',
                driver_id INTEGER,
                driver_name TEXT DEFAULT '',
                driver_document TEXT DEFAULT '',
                shipper_id INTEGER,
                recipient_id INTEGER,
                cte_document_ids TEXT DEFAULT '',
                fiscal_document_ids TEXT DEFAULT '',
                mdfe_document_id INTEGER,
                ciot_document_id INTEGER,
                third_party_contract_id INTEGER,
                cargo_value DOUBLE PRECISION DEFAULT 0,
                freight_value DOUBLE PRECISION DEFAULT 0,
                weight DOUBLE PRECISION DEFAULT 0,
                volumes DOUBLE PRECISION DEFAULT 0,
                source_type TEXT DEFAULT '',
                source_id TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_trips_number_scope
            ON erp_trips(company_id, branch_id, trip_number)
            """
        )
        for statement in (
            """
            CREATE INDEX IF NOT EXISTS idx_erp_trips_scope_id
            ON erp_trips(company_id, branch_id, id DESC)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_erp_trips_status_scope
            ON erp_trips(company_id, branch_id, status, planned_departure_at)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_erp_trips_vehicle_scope
            ON erp_trips(company_id, branch_id, tractor_plate)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_erp_trips_route_scope
            ON erp_trips(company_id, branch_id, route_id)
            """,
        ):
            database.execute(statement)
        Migrations._add_column_if_missing(
            database,
            "erp_trips",
            "fiscal_document_ids",
            "TEXT DEFAULT ''",
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_trip_cte_links(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                trip_id INTEGER NOT NULL,
                cte_document_id INTEGER NOT NULL,
                access_key TEXT DEFAULT '',
                document_number TEXT DEFAULT '',
                series TEXT DEFAULT '',
                total_amount DOUBLE PRECISION DEFAULT 0,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_trip_cte_links_scope
            ON erp_trip_cte_links(company_id, branch_id, trip_id, cte_document_id)
            """
        )
        database.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_erp_trip_cte_links_cte_scope
            ON erp_trip_cte_links(company_id, branch_id, cte_document_id)
            """
        )
        database.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_erp_trip_cte_links_scope_id
            ON erp_trip_cte_links(company_id, branch_id, id DESC)
            """
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_trip_document_links(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                trip_id INTEGER NOT NULL,
                fiscal_document_id INTEGER NOT NULL,
                document_type TEXT DEFAULT '',
                access_key TEXT DEFAULT '',
                document_number TEXT DEFAULT '',
                series TEXT DEFAULT '',
                total_amount DOUBLE PRECISION DEFAULT 0,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        database.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_erp_trip_document_links_scope
            ON erp_trip_document_links(company_id, branch_id, trip_id, fiscal_document_id)
            """
        )
        database.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_erp_trip_document_links_document_scope
            ON erp_trip_document_links(company_id, branch_id, fiscal_document_id)
            """
        )
        database.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_erp_trip_document_links_type_scope
            ON erp_trip_document_links(company_id, branch_id, document_type, id DESC)
            """
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_trip_readiness_items(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                trip_id INTEGER NOT NULL,
                trip_number TEXT DEFAULT '',
                item_type TEXT NOT NULL,
                severity TEXT DEFAULT '',
                category TEXT DEFAULT '',
                message TEXT NOT NULL,
                status TEXT DEFAULT 'Aberto',
                source TEXT DEFAULT 'operational_readiness',
                resolved_at TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        for statement in (
            """
            CREATE INDEX IF NOT EXISTS idx_erp_trip_readiness_trip_scope
            ON erp_trip_readiness_items(company_id, branch_id, trip_id, status)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_erp_trip_readiness_status_scope
            ON erp_trip_readiness_items(company_id, branch_id, status, severity, id DESC)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_erp_trip_readiness_type_scope
            ON erp_trip_readiness_items(company_id, branch_id, item_type, category)
            """,
        ):
            database.execute(statement)
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_trip_workflow_events(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                trip_id INTEGER NOT NULL,
                trip_number TEXT DEFAULT '',
                from_status TEXT DEFAULT '',
                to_status TEXT NOT NULL,
                event_at TEXT DEFAULT '',
                actor TEXT DEFAULT '',
                source TEXT DEFAULT 'trip_workflow',
                message TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        for statement in (
            """
            CREATE INDEX IF NOT EXISTS idx_erp_trip_workflow_trip_scope
            ON erp_trip_workflow_events(company_id, branch_id, trip_id, event_at)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_erp_trip_workflow_status_scope
            ON erp_trip_workflow_events(company_id, branch_id, to_status, event_at)
            """,
        ):
            database.execute(statement)
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS erp_trip_productivity_snapshots(
                id BIGSERIAL PRIMARY KEY,
                company_id TEXT DEFAULT 'tsgjml',
                branch_id TEXT DEFAULT 'tsgjml-matriz',
                trip_id INTEGER NOT NULL,
                trip_number TEXT DEFAULT '',
                status TEXT DEFAULT '',
                planned_departure_at TEXT DEFAULT '',
                planned_arrival_at TEXT DEFAULT '',
                actual_departure_at TEXT DEFAULT '',
                actual_arrival_at TEXT DEFAULT '',
                planned_duration_min INTEGER DEFAULT 0,
                actual_duration_min INTEGER DEFAULT 0,
                delay_departure_min INTEGER DEFAULT 0,
                delay_arrival_min INTEGER DEFAULT 0,
                cycle_efficiency DOUBLE PRECISION DEFAULT 0,
                freight_value DOUBLE PRECISION DEFAULT 0,
                distance_km DOUBLE PRECISION DEFAULT 0,
                weight DOUBLE PRECISION DEFAULT 0,
                productivity_status TEXT DEFAULT '',
                message TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        for statement in (
            """
            CREATE INDEX IF NOT EXISTS idx_erp_trip_productivity_trip_scope
            ON erp_trip_productivity_snapshots(company_id, branch_id, trip_id, id DESC)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_erp_trip_productivity_status_scope
            ON erp_trip_productivity_snapshots(company_id, branch_id, productivity_status, id DESC)
            """,
        ):
            database.execute(statement)

    @staticmethod
    def sync_service_recipients_to_parties(database):
        database.execute(
            """
            INSERT INTO erp_parties(
                company_id,
                branch_id,
                code,
                name,
                document,
                party_type,
                is_customer,
                is_payer,
                municipal_registration,
                city,
                state,
                address_street,
                address_number,
                address_district,
                address_zip,
                municipality_code,
                active,
                created_at,
                updated_at
            )
            SELECT
                company_id,
                branch_id,
                code,
                name,
                document,
                'Cliente',
                1,
                1,
                municipal_registration,
                address_city,
                address_state,
                address_street,
                address_number,
                address_district,
                address_zip,
                municipality_code,
                1,
                created_at,
                updated_at
            FROM service_recipients
            WHERE TRIM(code) != ''
            ON CONFLICT(company_id, branch_id, code) DO NOTHING
            """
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

    @staticmethod
    def apply_enterprise_scope_columns(database):
        for table_name in (
            "downloads",
            "service_invoices",
            "service_recipients",
            "appsheet_cache_meta",
            "appsheet_cache_rows",
            "nfse_shared_sync_queue",
            "operational_audit_log",
        ):
            Migrations._add_column_if_missing(
                database,
                table_name,
                "company_id",
                f"TEXT DEFAULT '{Migrations.DEFAULT_COMPANY_ID}'",
            )
            Migrations._add_column_if_missing(
                database,
                table_name,
                "branch_id",
                f"TEXT DEFAULT '{Migrations.DEFAULT_BRANCH_ID}'",
            )
            database.execute(
                f"CREATE INDEX IF NOT EXISTS idx_{table_name}_scope ON {table_name}(company_id, branch_id)"
            )
        Migrations._apply_postgres_scope_constraints(database)
        Migrations._apply_sqlite_scope_indexes(database)
        Migrations._migrate_legacy_default_scope(database)

    @staticmethod
    def _migrate_legacy_default_scope(database):
        marker = "migration.legacy_default_scope_to_tsgjml.v1"
        if Migrations._migration_done(database, marker):
            return
        for table_name, key_columns in (
            ("service_invoices", ("customer_invoice", "transport_code")),
            ("service_recipients", ("code",)),
            ("appsheet_cache_meta", ("table_name",)),
            ("appsheet_cache_rows", ("table_name", "row_key")),
            ("erp_parties", ("code",)),
            ("erp_drivers", ("code",)),
            ("erp_vehicles", ("code",)),
            ("erp_vehicles", ("plate",)),
            ("erp_maintenance_orders", ("order_number",)),
            ("erp_accounts_payable", ("title_number",)),
            ("erp_financial_automation_items", ("source_type", "source_id", "item_type", "title_number")),
            ("erp_cost_centers", ("code",)),
            ("erp_chart_accounts", ("code",)),
            ("erp_contracts", ("contract_number",)),
            ("erp_accounts_receivable", ("title_number",)),
            ("erp_employees", ("code",)),
            ("erp_employee_system_users", ("user_id",)),
            ("erp_opportunities", ("opportunity_number",)),
            ("erp_transport_fiscal_documents", ("document_type", "document_number")),
            ("erp_fiscal_certificates", ("label",)),
            ("erp_fiscal_series", ("document_type", "series", "environment")),
            ("erp_fiscal_emission_profiles", ("document_type", "name", "environment")),
            ("erp_cte_profiles", ("name",)),
            ("erp_cte_linked_invoices", ("cte_document_id", "access_key")),
            ("erp_cte_batch_jobs", ("batch_number",)),
            ("erp_cte_sync_states", ("issuer_cnpj", "environment", "series")),
            ("erp_routes", ("route_code",)),
            ("erp_trips", ("trip_number",)),
            ("erp_trip_cte_links", ("trip_id", "cte_document_id")),
            ("erp_trip_document_links", ("trip_id", "fiscal_document_id")),
        ):
            Migrations._delete_legacy_scope_duplicates(database, table_name, key_columns)
        scoped_tables = (
            "expedire_user_branch_access",
            "downloads",
            "service_invoices",
            "service_recipients",
            "appsheet_cache_meta",
            "appsheet_cache_rows",
            "nfse_shared_sync_queue",
            "operational_audit_log",
            "erp_parties",
            "erp_drivers",
            "erp_vehicles",
            "erp_maintenance_orders",
            "erp_accounts_payable",
            "erp_financial_automation_items",
            "erp_cost_centers",
            "erp_chart_accounts",
            "erp_contracts",
            "erp_accounts_receivable",
            "erp_employees",
            "erp_employee_system_users",
            "erp_opportunities",
            "erp_transport_fiscal_documents",
            "erp_fiscal_certificates",
            "erp_fiscal_series",
            "erp_fiscal_emission_attempts",
            "erp_fiscal_emission_profiles",
            "erp_cte_profiles",
            "erp_cte_linked_invoices",
            "erp_cte_batch_jobs",
            "erp_cte_sync_states",
            "erp_routes",
            "erp_trips",
            "erp_trip_cte_links",
            "erp_trip_document_links",
            "erp_trip_readiness_items",
            "erp_trip_workflow_events",
            "erp_trip_productivity_snapshots",
            "erp_branch_parameters",
            "erp_release_checklist_items",
        )
        for table_name in scoped_tables:
            if not Migrations._has_columns(database, table_name, ("company_id", "branch_id")):
                continue
            database.execute(
                f"""
                UPDATE {table_name}
                SET company_id = ?,
                    branch_id = ?
                WHERE company_id = ?
                  AND branch_id = ?
                """,
                (
                    Migrations.DEFAULT_COMPANY_ID,
                    Migrations.DEFAULT_BRANCH_ID,
                    Migrations.LEGACY_DEFAULT_COMPANY_ID,
                    Migrations.LEGACY_DEFAULT_BRANCH_ID,
                ),
            )
        Migrations._mark_migration_done(database, marker)

    @staticmethod
    def _delete_legacy_scope_duplicates(database, table_name: str, key_columns: tuple[str, ...]):
        if not Migrations._has_columns(database, table_name, ("company_id", "branch_id", *key_columns)):
            return
        if Migrations._is_postgres(database):
            if Migrations._has_columns(database, table_name, ("id",)):
                join_predicate = " AND ".join(
                    f"existing.{column_name} IS NOT DISTINCT FROM legacy.{column_name}"
                    for column_name in key_columns
                )
                database.execute(
                    f"""
                    DELETE FROM {table_name} legacy
                    USING {table_name} existing
                    WHERE legacy.company_id = ?
                      AND legacy.branch_id = ?
                      AND existing.company_id = ?
                      AND existing.branch_id = ?
                      AND legacy.id > existing.id
                      AND {join_predicate}
                    """,
                    (
                        Migrations.LEGACY_DEFAULT_COMPANY_ID,
                        Migrations.LEGACY_DEFAULT_BRANCH_ID,
                        Migrations.LEGACY_DEFAULT_COMPANY_ID,
                        Migrations.LEGACY_DEFAULT_BRANCH_ID,
                    ),
                )
            join_predicate = " AND ".join(
                f"existing.{column_name} IS NOT DISTINCT FROM legacy.{column_name}"
                for column_name in key_columns
            )
            database.execute(
                f"""
                DELETE FROM {table_name} legacy
                USING {table_name} existing
                WHERE legacy.company_id = ?
                  AND legacy.branch_id = ?
                  AND existing.company_id = ?
                  AND existing.branch_id = ?
                  AND {join_predicate}
                """,
                (
                    Migrations.LEGACY_DEFAULT_COMPANY_ID,
                    Migrations.LEGACY_DEFAULT_BRANCH_ID,
                    Migrations.DEFAULT_COMPANY_ID,
                    Migrations.DEFAULT_BRANCH_ID,
                ),
            )
            return
        join_predicate = " AND ".join(
            f"existing.{column_name} = {table_name}.{column_name}" for column_name in key_columns
        )
        database.execute(
            f"""
            DELETE FROM {table_name}
            WHERE company_id = ?
              AND branch_id = ?
              AND EXISTS (
                  SELECT 1
                  FROM {table_name} existing
                  WHERE existing.company_id = ?
                    AND existing.branch_id = ?
                    AND {join_predicate}
              )
            """,
            (
                Migrations.LEGACY_DEFAULT_COMPANY_ID,
                Migrations.LEGACY_DEFAULT_BRANCH_ID,
                Migrations.DEFAULT_COMPANY_ID,
                Migrations.DEFAULT_BRANCH_ID,
            ),
        )

    @staticmethod
    def _migration_done(database, marker: str) -> bool:
        try:
            has_columns = Migrations._has_columns(database, "expedire_branch_settings", ("branch_id", "setting_key"))
        except Exception:
            return False
        if not has_columns:
            return False
        try:
            rows = database.query(
                """
                SELECT 1
                FROM expedire_branch_settings
                WHERE branch_id = ?
                  AND setting_key = ?
                LIMIT 1
                """,
                (Migrations.DEFAULT_BRANCH_ID, marker),
            )
        except Exception:
            return False
        return bool(rows)

    @staticmethod
    def _mark_migration_done(database, marker: str) -> None:
        now_sql = "CURRENT_TIMESTAMP" if Migrations._is_postgres(database) else "datetime('now')"
        database.execute(
            f"""
            INSERT INTO expedire_branch_settings(branch_id, company_id, setting_key, setting_value, updated_at)
            VALUES (?, ?, ?, ?, {now_sql})
            ON CONFLICT(branch_id, setting_key) DO UPDATE SET
                setting_value = EXCLUDED.setting_value,
                updated_at = EXCLUDED.updated_at
            """,
            (
                Migrations.DEFAULT_BRANCH_ID,
                Migrations.DEFAULT_COMPANY_ID,
                marker,
                "done",
            ),
        )

    @staticmethod
    def _has_columns(database, table_name: str, column_names: tuple[str, ...]) -> bool:
        if Migrations._is_postgres(database):
            rows = database.query(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = current_schema()
                  AND table_name = ?
                """,
                (table_name,),
            )
            existing = {str(row["column_name"]) for row in rows}
            return set(column_names).issubset(existing)
        try:
            rows = database.query(f"SELECT * FROM {table_name} LIMIT 0")
        except Exception:
            if hasattr(database, "rollback"):
                database.rollback()
            return False
        description = getattr(getattr(rows, "cursor", None), "description", None)
        if description:
            existing = {column[0] for column in description}
            return set(column_names).issubset(existing)
        try:
            columns = {row["name"] for row in database.query(f"PRAGMA table_info({table_name})")}
            return set(column_names).issubset(columns)
        except Exception:
            if hasattr(database, "rollback"):
                database.rollback()
            return False

    @staticmethod
    def _add_column_if_missing(database, table_name: str, column_name: str, definition: str):
        try:
            database.execute(
                f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}"
            )
        except Exception as error:
            if hasattr(database, "rollback"):
                database.rollback()
            message = str(error).casefold()
            if (
                "duplicate column" in message
                or "already exists" in message
                or "column named" in message
            ):
                return
            raise

    @staticmethod
    def _apply_postgres_scope_constraints(database):
        if not Migrations._is_postgres(database):
            return
        optional_sql = (
            "ALTER TABLE appsheet_cache_meta DROP CONSTRAINT IF EXISTS appsheet_cache_meta_pkey",
            """
            ALTER TABLE appsheet_cache_meta
            ADD CONSTRAINT appsheet_cache_meta_pkey
            PRIMARY KEY (company_id, branch_id, table_name)
            """,
            "ALTER TABLE appsheet_cache_rows DROP CONSTRAINT IF EXISTS appsheet_cache_rows_pkey",
            """
            ALTER TABLE appsheet_cache_rows
            ADD CONSTRAINT appsheet_cache_rows_pkey
            PRIMARY KEY (company_id, branch_id, table_name, row_key)
            """,
            "DROP INDEX IF EXISTS idx_service_invoices_customer",
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_service_invoices_customer_scope
            ON service_invoices(company_id, branch_id, customer_invoice, transport_code)
            """,
            "DROP INDEX IF EXISTS idx_service_recipients_code",
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_service_recipients_code_scope
            ON service_recipients(company_id, branch_id, code)
            """,
        )
        for statement in optional_sql:
            database.execute(statement)

    @staticmethod
    def _apply_sqlite_scope_indexes(database):
        if Migrations._is_postgres(database):
            return
        for statement in (
            "DROP INDEX IF EXISTS idx_service_invoices_customer",
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_service_invoices_customer_scope
            ON service_invoices(company_id, branch_id, customer_invoice, transport_code)
            """,
            "DROP INDEX IF EXISTS idx_service_recipients_code",
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_service_recipients_code_scope
            ON service_recipients(company_id, branch_id, code)
            """,
        ):
            database.execute(statement)

    @staticmethod
    def _is_postgres(database) -> bool:
        connection = getattr(database, "connection", None)
        module = connection.__class__.__module__ if connection is not None else ""
        return module.startswith("psycopg")
