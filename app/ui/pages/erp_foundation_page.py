from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QDate, QDateTime, Qt, QTime
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDateTimeEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.ui.components.data_table import DataTable

MODULES = {
    "parties": {
        "kind": "party",
        "title": "Relacionamentos",
        "subtitle": "Cadastro mestre unificado para clientes do terminal, transportes, fornecedores, terceiros, transportadoras e pagadores.",
        "headers": ["ID", "Codigo", "Nome", "Documento", "Tipo", "Cliente", "Transportadora", "Fornecedor", "Pagador"],
        "columns": ["id", "code", "name", "document", "party_type", "is_customer", "is_carrier", "is_supplier", "is_payer"],
        "fields": [
            ("code", "Codigo", "text"),
            ("name", "Nome", "text"),
            ("document", "CNPJ/CPF", "text"),
            ("party_type", "Tipo principal", "choice", ["Fornecedor", "Terceiro", "Transportadora", "Cliente", "Pagador", "Parceiro", "Outros"]),
            ("is_customer", "Cliente", "bool"),
            ("is_supplier", "Fornecedor", "bool"),
            ("is_carrier", "Transportadora", "bool"),
            ("is_third_party", "Terceiro", "bool"),
            ("is_payer", "Pagador", "bool"),
            ("email", "Email", "text"),
            ("phone", "Telefone", "text"),
            ("city", "Cidade", "text"),
            ("state", "UF", "text"),
            ("municipal_registration", "Inscricao municipal", "text"),
            ("address_street", "Endereco", "text"),
            ("address_number", "Numero", "text"),
            ("address_district", "Bairro", "text"),
            ("address_zip", "CEP", "text"),
            ("municipality_code", "Municipio IBGE", "text"),
            ("payment_terms", "Condicao pagamento", "text"),
            ("active", "Ativo", "bool"),
            ("notes", "Observacoes", "multiline"),
        ],
    },
    "cost_centers": {
        "kind": "cost_center",
        "title": "Centros de custo",
        "subtitle": "Base gerencial para manutencao, contratos, financeiro e controladoria.",
        "headers": ["ID", "Codigo", "Nome", "Responsavel", "Ativo"],
        "columns": ["id", "code", "name", "manager", "active"],
        "fields": [
            ("code", "Codigo", "text"),
            ("name", "Nome", "text"),
            ("manager", "Responsavel", "text"),
            ("active", "Ativo", "bool"),
            ("notes", "Observacoes", "multiline"),
        ],
    },
    "chart_accounts": {
        "kind": "chart_account",
        "title": "Plano de contas",
        "subtitle": "Classificacao financeira e gerencial de receitas, despesas e resultado.",
        "headers": ["ID", "Codigo", "Nome", "Tipo", "Conta pai", "Ativo"],
        "columns": ["id", "code", "name", "account_type", "parent_code", "active"],
        "fields": [
            ("code", "Codigo", "text"),
            ("name", "Nome", "text"),
            ("account_type", "Tipo", "choice", ["Receita", "Despesa", "Ativo", "Passivo", "Resultado"]),
            ("parent_code", "Conta pai", "text"),
            ("active", "Ativo", "bool"),
            ("notes", "Observacoes", "multiline"),
        ],
    },
    "contracts": {
        "kind": "contract",
        "title": "Contratos",
        "subtitle": "Contratos com clientes, fornecedores, transportadoras e terceiros.",
        "headers": ["ID", "Contrato", "Parte ID", "Tipo", "Status", "Inicio", "Fim", "Valor"],
        "columns": ["id", "contract_number", "party_id", "contract_type", "status", "starts_at", "ends_at", "value"],
        "fields": [
            ("contract_number", "Numero", "text"),
            ("party_id", "Parte ID", "text"),
            ("contract_type", "Tipo", "choice", ["Cliente", "Fornecedor", "Terceiro", "Transportadora"]),
            ("status", "Status", "choice", ["Ativo", "Pendente", "Vencido", "Encerrado", "Cancelado"]),
            ("starts_at", "Inicio", "text"),
            ("ends_at", "Fim", "text"),
            ("value", "Valor", "text"),
            ("billing_rule", "Regra cobranca", "text"),
            ("adjustment_rule", "Regra reajuste", "text"),
            ("cost_center", "Centro de custo", "text"),
            ("notes", "Observacoes", "multiline"),
        ],
    },
    "drivers": {
        "kind": "driver",
        "title": "Condutores",
        "subtitle": "Motoristas e condutores vinculados a frota.",
        "headers": ["ID", "Codigo", "Nome", "CPF", "CNH", "Categoria", "Validade", "Status"],
        "columns": ["id", "code", "name", "document", "cnh_number", "cnh_category", "cnh_expires_at", "status"],
        "fields": [
            ("code", "Codigo", "text"),
            ("name", "Nome", "text"),
            ("document", "CPF", "text"),
            ("cnh_number", "CNH", "text"),
            ("cnh_category", "Categoria", "text"),
            ("cnh_expires_at", "Validade CNH", "text"),
            ("phone", "Telefone", "text"),
            ("status", "Status", "choice", ["Ativo", "Bloqueado", "Inativo"]),
            ("notes", "Observacoes", "multiline"),
        ],
    },
    "vehicles": {
        "kind": "vehicle",
        "title": "Frota",
        "subtitle": "Veiculos proprios, terceiros e agregados.",
        "headers": ["ID", "Codigo", "Placa", "Tipo", "Propriedade", "Status", "Motorista ID", "Terceiro ID"],
        "columns": ["id", "code", "plate", "vehicle_type", "ownership", "status", "driver_id", "third_party_id"],
        "fields": [
            ("code", "Codigo", "text"),
            ("plate", "Placa", "text"),
            ("vehicle_type", "Tipo", "text"),
            ("ownership", "Propriedade", "choice", ["Proprio", "Terceiro", "Agregado"]),
            ("status", "Status", "choice", ["Ativo", "Manutencao", "Bloqueado", "Inativo"]),
            ("driver_id", "Motorista ID", "text"),
            ("third_party_id", "Terceiro ID", "text"),
            ("renavam", "Renavam", "text"),
            ("document_expires_at", "Validade documento", "text"),
            ("odometer", "Hodometro", "text"),
            ("notes", "Observacoes", "multiline"),
        ],
    },
    "maintenance": {
        "kind": "maintenance_order",
        "title": "Ordens de manutencao",
        "subtitle": "OS preventiva/corretiva vinculada a frota/equipamento e financeiro.",
        "headers": ["ID", "OS", "Ativo", "Veiculo ID", "Fornecedor ID", "Tipo", "Status", "Valor", "Pagar ID"],
        "columns": ["id", "order_number", "asset_kind", "vehicle_id", "supplier_id", "maintenance_type", "status", "total_amount", "payable_id"],
        "fields": [
            ("order_number", "Numero OS", "text"),
            ("asset_kind", "Tipo ativo", "choice", ["vehicle", "equipment"]),
            ("vehicle_id", "Veiculo ID", "text"),
            ("equipment_id", "Equipamento ID", "text"),
            ("supplier_id", "Fornecedor ID", "text"),
            ("cost_center", "Centro de custo", "text"),
            ("maintenance_type", "Tipo manutencao", "choice", ["Preventiva", "Corretiva", "Preditiva", "Inspecao"]),
            ("status", "Status", "choice", ["Aberta", "Em andamento", "Concluida", "Cancelada"]),
            ("opened_at", "Abertura", "text"),
            ("due_at", "Vencimento", "text"),
            ("closed_at", "Fechamento", "text"),
            ("description", "Descricao", "multiline"),
            ("total_amount", "Valor total", "text"),
            ("generate_payable", "Gerar contas a pagar", "bool"),
        ],
    },
    "payables": {
        "kind": "account_payable",
        "title": "Contas a pagar",
        "subtitle": "Titulos financeiros vinculados a OS, contratos e terceiros.",
        "headers": ["ID", "Titulo", "Fornecedor ID", "Origem", "Centro custo", "Valor", "Vencimento", "Status"],
        "columns": ["id", "title_number", "supplier_id", "source_type", "cost_center", "amount", "due_date", "status"],
        "fields": [
            ("title_number", "Titulo", "text"),
            ("supplier_id", "Fornecedor ID", "text"),
            ("source_type", "Origem", "text"),
            ("source_id", "Origem ID", "text"),
            ("cost_center", "Centro de custo", "text"),
            ("description", "Descricao", "multiline"),
            ("amount", "Valor", "text"),
            ("due_date", "Vencimento", "text"),
            ("paid_at", "Pagamento", "text"),
            ("status", "Status", "choice", ["Aberto", "Aprovado", "Pago", "Cancelado"]),
        ],
    },
    "financial_automation": {
        "kind": "financial_automation_item",
        "title": "Automacao financeira",
        "subtitle": "Fila de titulos gerados, mantidos, baixados ou bloqueados automaticamente.",
        "headers": ["ID", "Tipo", "Status", "Origem", "Titulo", "Valor", "Vencimento", "Mensagem"],
        "columns": ["id", "item_type", "status", "source_type", "title_number", "amount", "due_date", "message"],
        "fields": [
            ("item_type", "Tipo", "choice", ["Gerado", "Mantido", "Bloqueado", "Baixa", "Info"]),
            ("status", "Status", "choice", ["Aberto", "Resolvido", "Cancelado"]),
            ("source_type", "Origem", "text"),
            ("source_id", "Origem ID", "text"),
            ("title_kind", "Tipo titulo", "choice", ["payable", "receivable"]),
            ("title_id", "Titulo ID", "text"),
            ("title_number", "Titulo", "text"),
            ("party_id", "Parte ID", "text"),
            ("amount", "Valor", "text"),
            ("due_date", "Vencimento", "text"),
            ("message", "Mensagem", "multiline"),
            ("resolved_at", "Resolvido em", "text"),
        ],
    },
    "receivables": {
        "kind": "account_receivable",
        "title": "Contas a receber",
        "subtitle": "Titulos a receber vinculados a clientes, contratos, servicos e documentos fiscais.",
        "headers": ["ID", "Titulo", "Cliente ID", "Origem", "Centro custo", "Valor", "Vencimento", "Status"],
        "columns": ["id", "title_number", "customer_id", "source_type", "cost_center", "amount", "due_date", "status"],
        "fields": [
            ("title_number", "Titulo", "text"),
            ("customer_id", "Cliente/Pagador ID", "text"),
            ("source_type", "Origem", "text"),
            ("source_id", "Origem ID", "text"),
            ("cost_center", "Centro de custo", "text"),
            ("description", "Descricao", "multiline"),
            ("amount", "Valor", "text"),
            ("due_date", "Vencimento", "text"),
            ("received_at", "Recebimento", "text"),
            ("status", "Status", "choice", ["Aberto", "Faturado", "Recebido", "Cancelado"]),
        ],
    },
    "employees": {
        "kind": "employee",
        "title": "RH: colaboradores",
        "subtitle": "Cadastro geral por empresa/filial para RH, financeiro, ASO, funcoes e status operacional.",
        "headers": ["ID", "Codigo", "Nome", "CPF", "Email", "Cargo", "Departamento", "Centro custo", "Status", "ASO"],
        "columns": ["id", "code", "name", "document", "email", "role", "department", "cost_center", "status", "aso_expires_at"],
        "fields": [
            ("code", "Codigo", "text"),
            ("name", "Nome", "text"),
            ("document", "CPF", "text"),
            ("email", "Email", "text"),
            ("phone", "Telefone", "text"),
            ("role", "Cargo", "text"),
            ("department", "Departamento", "text"),
            ("cost_center", "Centro de custo", "text"),
            ("employment_type", "Tipo de vinculo", "choice", ["CLT", "PJ", "Terceiro", "Temporario", "Estagiario", "Outros"]),
            ("admission_date", "Admissao", "text"),
            ("termination_date", "Desligamento", "text"),
            ("status", "Status", "choice", ["Ativo", "Afastado", "Ferias", "Inativo"]),
            ("aso_expires_at", "Validade ASO", "text"),
            ("training_status", "Status treinamento", "text"),
            ("bank_name", "Banco", "text"),
            ("bank_agency", "Agencia", "text"),
            ("bank_account", "Conta", "text"),
            ("pix_key", "Chave PIX", "text"),
            ("salary_amount", "Valor salario/contrato", "text"),
            ("source_type", "Origem", "text"),
            ("source_id", "ID origem", "text"),
            ("notes", "Observacoes", "multiline"),
        ],
    },
    "employee_system_users": {
        "kind": "employee_system_user",
        "title": "Usuarios do sistema",
        "subtitle": "Credenciais e perfis de login vinculados ao cadastro-mestre de colaboradores.",
        "headers": ["ID", "Colaborador", "Usuario", "Email", "CPF", "Perfil", "Origem", "Ativo"],
        "columns": ["id", "employee_id", "user_id", "email", "document", "access_profile", "auth_source", "active"],
        "fields": [
            ("employee_id", "Colaborador", "text"),
            ("user_id", "Usuario/Login", "text"),
            ("username", "Nome de usuario", "text"),
            ("email", "Email", "text"),
            ("document", "CPF", "text"),
            ("role", "Perfil", "text"),
            ("access_profile", "Perfil de acesso", "text"),
            ("auth_source", "Origem autenticacao", "text"),
            ("source_id", "ID origem", "text"),
            ("password_hash", "Hash da senha", "text"),
            ("first_access", "Primeiro acesso", "bool"),
            ("active", "Ativo", "bool"),
            ("last_login_at", "Ultimo login", "text"),
            ("notes", "Observacoes", "multiline"),
        ],
    },
    "opportunities": {
        "kind": "opportunity",
        "title": "Comercial: oportunidades",
        "subtitle": "Pipeline comercial minimo para proposta, negociacao e previsao de receita.",
        "headers": ["ID", "Oportunidade", "Cliente ID", "Titulo", "Etapa", "Valor", "Fechamento"],
        "columns": ["id", "opportunity_number", "customer_id", "title", "stage", "expected_value", "expected_close_at"],
        "fields": [
            ("opportunity_number", "Numero", "text"),
            ("customer_id", "Cliente ID", "text"),
            ("title", "Titulo", "text"),
            ("stage", "Etapa", "choice", ["Prospeccao", "Qualificacao", "Proposta", "Negociacao", "Ganho", "Perdido"]),
            ("expected_value", "Valor previsto", "text"),
            ("expected_close_at", "Fechamento previsto", "text"),
            ("owner", "Responsavel", "text"),
            ("notes", "Observacoes", "multiline"),
        ],
    },
    "transport_docs": {
        "kind": "transport_fiscal_document",
        "title": "Fiscal transporte",
        "subtitle": "Controle e preparacao em homologacao de CT-e, CT-e OS, MDF-e, CIOT, NF-e, NFC-e e NFS-e.",
        "headers": ["ID", "Numero", "Tipo", "Ambiente", "Serie", "Status", "Validacao", "Valor"],
        "columns": ["id", "document_number", "document_type", "environment", "series", "status", "validation_status", "total_amount"],
        "fields": [
            ("document_number", "Numero", "number"),
            ("document_type", "Tipo", "choice", ["CT-e", "CT-e OS", "MDF-e", "CIOT", "SOT", "NF-e", "NFC-e", "NFS-e"]),
            ("status", "Status", "choice", ["Rascunho", "Validado", "Preparado", "Emitido", "Rejeitado", "Cancelado", "Encerrado"]),
            ("environment", "Ambiente", "choice", ["homologacao", "producao"]),
            ("model", "Modelo", "text"),
            ("series", "Serie", "number"),
            ("issuer_cnpj", "CNPJ emitente", "text"),
            ("customer_id", "Cliente ID", "text"),
            ("carrier_id", "Transportadora ID", "text"),
            ("vehicle_id", "Veiculo ID", "text"),
            ("driver_id", "Condutor ID", "text"),
            ("source_type", "Origem", "text"),
            ("source_id", "Origem ID", "text"),
            ("xml_path", "XML", "text"),
            ("pdf_path", "PDF", "text"),
            ("issue_date", "Emissao", "date"),
            ("total_amount", "Valor", "money"),
            ("access_key", "Chave acesso", "text"),
            ("protocol", "Protocolo", "text"),
            ("rejection_code", "Codigo rejeicao", "text"),
            ("rejection_message", "Mensagem rejeicao", "multiline"),
            ("payload_json", "Payload fiscal JSON", "multiline"),
            ("validation_status", "Status validacao", "text"),
            ("validation_errors", "Erros validacao", "multiline"),
            ("signed_xml_path", "XML assinado", "text"),
            ("notes", "Observacoes", "multiline"),
        ],
    },
    "fiscal_certificates": {
        "kind": "fiscal_certificate",
        "title": "Certificados fiscais",
        "subtitle": "Metadados de certificados A1 por filial. A senha nao e armazenada.",
        "headers": ["ID", "Rotulo", "CNPJ/CPF", "Valido ate", "Ambiente", "Ativo"],
        "columns": ["id", "label", "holder_document", "valid_until", "environment", "active"],
        "fields": [
            ("label", "Rotulo", "text"),
            ("certificate_path", "Caminho A1", "text"),
            ("password_env", "Variavel senha", "text"),
            ("subject", "Subject", "multiline"),
            ("issuer", "Emissor", "multiline"),
            ("serial_number", "Serial", "text"),
            ("holder_document", "CNPJ/CPF titular", "text"),
            ("valid_from", "Valido de", "text"),
            ("valid_until", "Valido ate", "text"),
            ("environment", "Ambiente", "choice", ["homologacao", "producao"]),
            ("active", "Ativo", "bool"),
        ],
    },
    "fiscal_series": {
        "kind": "fiscal_series",
        "title": "Series fiscais",
        "subtitle": "Controle de modelo, serie e proximo numero por filial em homologacao.",
        "headers": ["ID", "Tipo", "Modelo", "Serie", "Proximo", "Ambiente", "Ativo"],
        "columns": ["id", "document_type", "model", "series", "next_number", "environment", "active"],
        "fields": [
            ("document_type", "Tipo", "choice", ["CT-e", "CT-e OS", "MDF-e", "CIOT", "SOT", "NF-e", "NFC-e", "NFS-e"]),
            ("model", "Modelo", "text"),
            ("series", "Serie", "text"),
            ("next_number", "Proximo numero", "number"),
            ("environment", "Ambiente", "choice", ["homologacao", "producao"]),
            ("active", "Ativo", "bool"),
        ],
    },
    "fiscal_attempts": {
        "kind": "fiscal_attempt",
        "title": "Tentativas fiscais",
        "subtitle": "Historico tecnico de preparacao, XML assinado, retorno e rejeicoes.",
        "headers": ["ID", "Documento ID", "Tipo", "Ambiente", "Status", "Protocolo", "Chave"],
        "columns": ["id", "fiscal_document_id", "document_type", "environment", "status", "protocol", "access_key"],
        "fields": [
            ("fiscal_document_id", "Documento ID", "text"),
            ("document_type", "Tipo", "text"),
            ("environment", "Ambiente", "choice", ["homologacao"]),
            ("status", "Status", "text"),
            ("request_xml_path", "XML envio", "text"),
            ("signed_xml_path", "XML assinado", "text"),
            ("response_payload", "Retorno", "multiline"),
            ("protocol", "Protocolo", "text"),
            ("access_key", "Chave", "text"),
            ("rejection_code", "Codigo rejeicao", "text"),
            ("rejection_message", "Mensagem rejeicao", "multiline"),
        ],
    },
    "fiscal_profiles": {
        "kind": "fiscal_emission_profile",
        "title": "Perfis de emissao fiscal",
        "subtitle": "Padroes de emissao separados por empresa, filial, tipo de documento, ambiente e serie.",
        "headers": ["ID", "Nome", "Tipo", "Ambiente", "Modelo", "Serie", "CNPJ emitente", "Provedor", "Ativo"],
        "columns": ["id", "name", "document_type", "environment", "model", "series", "issuer_cnpj", "emission_provider", "active"],
        "fields": [
            ("name", "Nome do perfil", "text"),
            ("document_type", "Tipo de documento", "choice", ["CT-e", "CT-e OS", "MDF-e", "CIOT", "SOT", "NF-e", "NFC-e", "NFS-e"]),
            ("environment", "Ambiente", "choice", ["homologacao", "producao"]),
            ("model", "Modelo", "text"),
            ("series", "Serie", "text"),
            ("issuer_cnpj", "CNPJ emitente", "text"),
            ("issuer_state_registration", "IE emitente", "text"),
            ("issuer_municipal_registration", "IM emitente", "text"),
            ("emission_provider", "Provedor/municipio", "text"),
            ("certificate_id", "Certificado ID", "text"),
            ("service_taker_id", "Tomador padrao ID", "text"),
            ("tax_regime", "Regime tributario", "text"),
            ("cfop", "CFOP", "text"),
            ("cst", "CST/CSOSN", "text"),
            ("municipal_service_code", "Codigo servico municipal", "text"),
            ("operation_nature", "Natureza operacao", "text"),
            ("default_payload_json", "Padroes fiscais JSON", "multiline"),
            ("active", "Ativo", "bool"),
            ("notes", "Observacoes", "multiline"),
        ],
    },
    "fiscal_profiles_cte": {
        "kind": "fiscal_emission_profile",
        "title": "Perfis de emissao CT-e",
        "subtitle": "Padroes CT-e por empresa e filial para emitente, serie, CFOP, CST, tomador e payload fiscal.",
        "filters": {"document_type": "CT-e"},
        "defaults": {"document_type": "CT-e", "model": "57"},
        "headers": ["ID", "Nome", "Ambiente", "Modelo", "Serie", "CNPJ emitente", "CFOP", "CST", "Ativo"],
        "columns": ["id", "name", "environment", "model", "series", "issuer_cnpj", "cfop", "cst", "active"],
        "fields": [],
    },
    "fiscal_profiles_nfe": {
        "kind": "fiscal_emission_profile",
        "title": "Perfis NF-e",
        "subtitle": "Padroes NF-e por empresa e filial para emitente, serie, regime tributario, CFOP e CST/CSOSN.",
        "filters": {"document_type": "NF-e"},
        "defaults": {"document_type": "NF-e", "model": "55"},
        "headers": ["ID", "Nome", "Ambiente", "Modelo", "Serie", "CNPJ emitente", "Regime", "CFOP", "Ativo"],
        "columns": ["id", "name", "environment", "model", "series", "issuer_cnpj", "tax_regime", "cfop", "active"],
        "fields": [],
    },
    "fiscal_profiles_nfse": {
        "kind": "fiscal_emission_profile",
        "title": "Perfis NFS-e",
        "subtitle": "Padroes NFS-e por empresa e filial para provedor/municipio, inscricao municipal, serie e codigo de servico.",
        "filters": {"document_type": "NFS-e"},
        "defaults": {"document_type": "NFS-e", "model": "NFS-e"},
        "headers": ["ID", "Nome", "Ambiente", "Serie", "CNPJ emitente", "IM", "Provedor", "Servico", "Ativo"],
        "columns": ["id", "name", "environment", "series", "issuer_cnpj", "issuer_municipal_registration", "emission_provider", "municipal_service_code", "active"],
        "fields": [],
    },
    "cte_profiles": {
        "kind": "cte_profile",
        "title": "Perfis de emissao CT-e",
        "subtitle": "Padroes por filial para autopreencher tomador, CFOP, CST, modal, serie e emitente.",
        "headers": ["ID", "Nome", "UF", "CNPJ emitente", "Serie", "CFOP", "CST", "Tomador ID", "Ativo"],
        "columns": ["id", "name", "uf", "issuer_cnpj", "series", "cfop", "cst", "service_taker_id", "active"],
        "fields": [
            ("name", "Nome do perfil", "text"),
            ("profile_scope", "Escopo", "choice", ["branch", "user"]),
            ("user_id", "Usuario ID", "text"),
            ("invoice_reuse_policy", "Regra NF-e x CT-e", "choice", [
                ("Bloquear mesma filial", "block_same_branch"),
                ("Permitir mesma filial", "allow_same_branch"),
            ]),
            ("environment", "Ambiente", "choice", ["homologacao"]),
            ("uf", "UF", "text"),
            ("issuer_cnpj", "CNPJ emitente", "text"),
            ("issuer_state_registration", "IE emitente", "text"),
            ("series", "Serie", "text"),
            ("cfop", "CFOP", "text"),
            ("cst", "CST", "text"),
            ("modal", "Modal CT-e", "choice", [("Rodoviario", "01"), ("Aereo", "02"), ("Aquaviario", "03"), ("Ferroviario", "04"), ("Dutoviario", "05"), ("Multimodal", "06")]),
            ("service_type", "Tipo servico", "choice", [("Normal", "0"), ("Subcontratacao", "1"), ("Redespacho", "2"), ("Redespacho intermediario", "3"), ("Servico vinculado multimodal", "4")]),
            ("cte_type", "Tipo CT-e", "choice", [("Normal", "0"), ("Complementar", "1"), ("Anulacao", "2"), ("Substituto", "3")]),
            ("globalized", "CT-e globalizado", "choice", [("Nao", "0"), ("Sim", "1")]),
            ("origin_municipality_code", "Municipio origem IBGE", "text"),
            ("destination_municipality_code", "Municipio destino IBGE", "text"),
            ("service_taker_id", "Tomador padrao ID", "text"),
            ("service_taker_role", "Papel tomador", "choice", ["remetente", "destinatario", "expedidor", "recebedor", "outros"]),
            ("freight_components_json", "Componentes frete JSON", "multiline"),
            ("default_payload_json", "Padroes fiscais JSON", "multiline"),
            ("active", "Ativo", "bool"),
        ],
    },
    "cte_batches": {
        "kind": "cte_batch_job",
        "title": "Lotes CT-e",
        "subtitle": "Historico de criacao em lote por chave de NF-e, modo e criterio de rateio.",
        "headers": ["ID", "Lote", "Modo", "Rateio", "Valor frete", "Status", "Documentos"],
        "columns": ["id", "batch_number", "mode", "allocation_method", "total_freight_value", "status", "created_documents"],
        "fields": [
            ("batch_number", "Numero lote", "text"),
            ("mode", "Modo", "choice", ["one_per_invoice", "single_cte"]),
            ("allocation_method", "Rateio", "choice", ["invoice_weight", "volume"]),
            ("total_freight_value", "Valor total frete", "text"),
            ("service_taker_id", "Tomador ID", "text"),
            ("profile_id", "Perfil ID", "text"),
            ("status", "Status", "text"),
            ("requested_keys", "Chaves NF-e", "multiline"),
            ("created_documents", "CT-es criados", "text"),
            ("errors", "Pendencias", "multiline"),
        ],
    },
    "cte_linked_invoices": {
        "kind": "cte_linked_invoice",
        "title": "Documentos de Remetente vinculados ao CT-e",
        "subtitle": "Vinculo muitos-para-muitos entre CT-e e NF-e importadas de terminal_notas_fiscais.",
        "headers": ["ID", "CT-e ID", "Documento remetente", "Chave", "NF", "Emitente", "Destinatario", "Frete rateado"],
        "columns": ["id", "cte_document_id", "sender_document_id", "access_key", "invoice_number", "issuer_name", "recipient_name", "allocated_freight"],
        "fields": [
            ("cte_document_id", "CT-e ID", "text"),
            ("batch_id", "Lote ID", "text"),
            ("sender_document_source", "Origem documento", "text"),
            ("sender_document_id", "Documento remetente ID", "text"),
            ("access_key", "Chave NF-e", "text"),
            ("invoice_number", "Numero NF", "text"),
            ("invoice_series", "Serie NF", "text"),
            ("invoice_model", "Modelo NF", "text"),
            ("issuer_document", "CNPJ emitente", "text"),
            ("issuer_name", "Emitente", "text"),
            ("recipient_document", "CNPJ destinatario", "text"),
            ("recipient_name", "Destinatario", "text"),
            ("total_amount", "Valor NF", "text"),
            ("gross_weight", "Peso NF-e", "text"),
            ("net_weight", "Peso liquido", "text"),
            ("volumes", "Volumes", "text"),
            ("allocated_freight", "Frete rateado", "text"),
            ("xml_path", "XML", "text"),
            ("xml_hash", "Hash XML", "text"),
            ("payload_json", "Payload NF-e", "multiline"),
            ("fiscal_rule_code", "Regra fiscal", "text"),
            ("fiscal_rule_result", "Resultado da regra", "text"),
        ],
    },
    "cte_sync_states": {
        "kind": "cte_sync_state",
        "title": "Sincronizacoes CT-e",
        "subtitle": "Ultimo NSU e status por filial, CNPJ, ambiente e serie.",
        "headers": ["ID", "CNPJ", "Ambiente", "Serie", "Ultimo NSU", "Max NSU", "Status", "Ultima sync"],
        "columns": ["id", "issuer_cnpj", "environment", "series", "last_nsu", "max_nsu", "status", "last_sync_at"],
        "fields": [
            ("issuer_cnpj", "CNPJ emitente", "text"),
            ("environment", "Ambiente", "choice", ["homologacao", "producao"]),
            ("series", "Serie", "text"),
            ("last_nsu", "Ultimo NSU", "text"),
            ("max_nsu", "Max NSU", "text"),
            ("last_sync_at", "Ultima sincronizacao", "text"),
            ("status", "Status", "text"),
            ("message", "Mensagem", "multiline"),
        ],
    },
    "routes": {
        "kind": "route",
        "title": "Rotas",
        "subtitle": "Origem, destino, distancia, tempo estimado e parametros para viagens fiscais.",
        "headers": ["ID", "Codigo", "Nome", "Origem", "Destino", "Distancia km", "Fonte", "Ativa"],
        "columns": ["id", "route_code", "name", "origin_city", "destination_city", "distance_km", "distance_source", "active"],
        "fields": [
            ("route_code", "Codigo", "text"),
            ("name", "Nome", "text"),
            ("origin_zip", "CEP origem", "text"),
            ("origin_address", "Endereco origem", "text"),
            ("origin_city", "Cidade origem", "text"),
            ("origin_state", "UF origem", "text"),
            ("origin_latitude", "Latitude origem", "text"),
            ("origin_longitude", "Longitude origem", "text"),
            ("destination_zip", "CEP destino", "text"),
            ("destination_address", "Endereco destino", "text"),
            ("destination_city", "Cidade destino", "text"),
            ("destination_state", "UF destino", "text"),
            ("destination_latitude", "Latitude destino", "text"),
            ("destination_longitude", "Longitude destino", "text"),
            ("distance_km", "Distancia km", "text"),
            ("distance_source", "Fonte distancia", "text"),
            ("estimated_duration_min", "Duracao min.", "text"),
            ("toll_estimate", "Pedagio estimado", "text"),
            ("active", "Ativa", "bool"),
            ("notes", "Observacoes", "multiline"),
        ],
    },
    "trips": {
        "kind": "trip",
        "title": "Viagens",
        "subtitle": "Controle logistico para MDF-e, CIOT, contratos de terceiros e documentos vinculados.",
        "headers": ["ID", "Viagem", "Status", "Origem", "Destino", "Cavalo", "Motorista", "Docs fiscais"],
        "columns": ["id", "trip_number", "status", "origin_city", "destination_city", "tractor_plate", "driver_name", "fiscal_document_ids"],
        "fields": [
            ("trip_number", "Numero viagem", "text"),
            ("status", "Status", "choice", ["Planejada", "Programada", "Chegada", "Em operacao", "Liberada", "Em transito", "Concluida", "Cancelada"]),
            ("trip_type", "Tipo viagem", "text"),
            ("operation_origin", "Origem operacional", "choice", ["terminal", "usina", "cliente", "terceiro", "outros"]),
            ("route_id", "Rota ID", "text"),
            ("origin_zip", "CEP origem", "text"),
            ("origin_address", "Endereco origem", "text"),
            ("origin_city", "Cidade origem", "text"),
            ("origin_state", "UF origem", "text"),
            ("destination_zip", "CEP destino", "text"),
            ("destination_address", "Endereco destino", "text"),
            ("destination_city", "Cidade destino", "text"),
            ("destination_state", "UF destino", "text"),
            ("distance_km", "Distancia km", "text"),
            ("planned_departure_at", "Saida prevista", "datetime"),
            ("planned_arrival_at", "Chegada prevista", "datetime"),
            ("actual_departure_at", "Saida real", "datetime"),
            ("actual_arrival_at", "Chegada real", "datetime"),
            ("carrier_id", "Transportadora ID", "text"),
            ("vehicle_id", "Veiculo ID", "text"),
            ("tractor_plate", "Placa cavalo", "text"),
            ("trailer_plates", "Placas carretas", "text"),
            ("driver_id", "Motorista ID", "text"),
            ("driver_name", "Motorista", "text"),
            ("driver_document", "CPF motorista", "text"),
            ("shipper_id", "Remetente ID", "text"),
            ("recipient_id", "Destinatario ID", "text"),
            ("cte_document_ids", "CT-e IDs", "text"),
            ("fiscal_document_ids", "Documentos fiscais IDs", "text"),
            ("mdfe_document_id", "MDF-e ID", "text"),
            ("ciot_document_id", "CIOT ID", "text"),
            ("third_party_contract_id", "Contrato terceiro ID", "text"),
            ("cargo_value", "Valor carga", "money"),
            ("freight_value", "Valor frete", "money"),
            ("weight", "Peso", "number"),
            ("volumes", "Volumes", "number"),
            ("source_type", "Origem", "text"),
            ("source_id", "Origem ID", "text"),
            ("notes", "Observacoes", "multiline"),
        ],
    },
    "trip_workflow_events": {
        "kind": "trip_workflow_event",
        "title": "Eventos da viagem",
        "subtitle": "Historico auditavel de etapas: planejada, programada, chegada, operacao, liberacao, transito e conclusao.",
        "headers": ["ID", "Viagem", "De", "Para", "Evento em", "Ator", "Origem"],
        "columns": ["id", "trip_number", "from_status", "to_status", "event_at", "actor", "source"],
        "fields": [
            ("trip_id", "Viagem ID", "text"),
            ("trip_number", "Numero viagem", "text"),
            ("from_status", "Status anterior", "text"),
            ("to_status", "Status destino", "choice", ["Planejada", "Programada", "Chegada", "Em operacao", "Liberada", "Em transito", "Concluida", "Cancelada"]),
            ("event_at", "Evento em", "datetime"),
            ("actor", "Responsavel", "text"),
            ("source", "Origem", "text"),
            ("message", "Mensagem", "multiline"),
        ],
    },
    "trip_productivity": {
        "kind": "trip_productivity_snapshot",
        "title": "Produtividade de viagens",
        "subtitle": "Snapshots de planejado x realizado, atraso, eficiencia de ciclo, frete, distancia e peso.",
        "headers": ["ID", "Viagem", "Status", "Produtividade", "Atraso saida", "Atraso chegada", "Eficiencia"],
        "columns": ["id", "trip_number", "status", "productivity_status", "delay_departure_min", "delay_arrival_min", "cycle_efficiency"],
        "fields": [
            ("trip_id", "Viagem ID", "text"),
            ("trip_number", "Numero viagem", "text"),
            ("status", "Status viagem", "text"),
            ("planned_departure_at", "Saida prevista", "datetime"),
            ("planned_arrival_at", "Chegada prevista", "datetime"),
            ("actual_departure_at", "Saida real", "datetime"),
            ("actual_arrival_at", "Chegada real", "datetime"),
            ("planned_duration_min", "Duracao planejada min.", "number"),
            ("actual_duration_min", "Duracao real min.", "number"),
            ("delay_departure_min", "Atraso saida min.", "number"),
            ("delay_arrival_min", "Atraso chegada min.", "number"),
            ("cycle_efficiency", "Eficiencia ciclo", "number"),
            ("freight_value", "Frete", "money"),
            ("distance_km", "Distancia km", "number"),
            ("weight", "Peso", "number"),
            ("productivity_status", "Status produtividade", "text"),
            ("message", "Mensagem", "multiline"),
        ],
    },
    "branch_parameters": {
        "kind": "branch_parameter",
        "title": "Parametros por filial",
        "subtitle": "Chaves operacionais, fiscais, financeiras e de seguranca controladas por empresa/filial.",
        "headers": ["ID", "Chave", "Grupo", "Valor", "Tipo", "Ativo"],
        "columns": ["id", "parameter_key", "parameter_group", "parameter_value", "value_type", "active"],
        "fields": [
            ("parameter_key", "Chave", "text"),
            ("parameter_group", "Grupo", "choice", ["geral", "operacional", "fiscal", "financeiro", "seguranca", "integracao"]),
            ("parameter_value", "Valor", "text"),
            ("value_type", "Tipo", "choice", ["text", "number", "money", "bool", "json", "date"]),
            ("description", "Descricao", "multiline"),
            ("active", "Ativo", "bool"),
        ],
    },
    "release_checklist": {
        "kind": "release_checklist_item",
        "title": "Checklist de release",
        "subtitle": "Controle de prontidao para release, backup, rollback, permissoes, auditoria e testes.",
        "headers": ["ID", "Release", "Item", "Categoria", "Status", "Severidade", "Responsavel"],
        "columns": ["id", "release_code", "item_key", "category", "status", "severity", "owner"],
        "fields": [
            ("release_code", "Release", "text"),
            ("item_key", "Item", "text"),
            ("category", "Categoria", "text"),
            ("requirement", "Requisito", "multiline"),
            ("status", "Status", "choice", ["Pendente", "Em andamento", "Concluido", "Dispensado"]),
            ("severity", "Severidade", "choice", ["Critica", "Alta", "Media", "Baixa"]),
            ("owner", "Responsavel", "text"),
            ("due_at", "Prazo", "date"),
            ("evidence", "Evidencia", "text"),
            ("resolved_at", "Resolvido em", "datetime"),
            ("notes", "Observacoes", "multiline"),
        ],
    },
    "audit_logs": {
        "kind": "audit_log",
        "title": "Auditoria operacional",
        "subtitle": "Pesquisa por usuario, acao, entidade, origem e payload das alteracoes.",
        "headers": ["ID", "Quando", "Usuario", "Acao", "Entidade", "Registro", "Origem"],
        "columns": ["id", "occurred_at", "user_name", "action", "entity_type", "entity_id", "source"],
        "fields": [
            ("occurred_at", "Quando", "datetime"),
            ("user_id", "Usuario ID", "text"),
            ("user_name", "Usuario", "text"),
            ("action", "Acao", "text"),
            ("entity_type", "Entidade", "text"),
            ("entity_id", "Registro", "text"),
            ("source", "Origem", "text"),
            ("before_payload", "Antes", "multiline"),
            ("after_payload", "Depois", "multiline"),
            ("metadata", "Metadados", "multiline"),
        ],
    },
    "trip_cte_links": {
        "kind": "trip_cte_link",
        "title": "CT-es vinculados a viagens",
        "subtitle": "Vinculos entre viagens e documentos CT-e que alimentam MDF-e, CIOT e contratos.",
        "headers": ["ID", "Viagem ID", "CT-e ID", "Chave", "Numero", "Serie", "Valor"],
        "columns": ["id", "trip_id", "cte_document_id", "access_key", "document_number", "series", "total_amount"],
        "fields": [
            ("trip_id", "Viagem ID", "text"),
            ("cte_document_id", "CT-e ID", "text"),
            ("access_key", "Chave CT-e", "text"),
            ("document_number", "Numero CT-e", "text"),
            ("series", "Serie", "text"),
            ("total_amount", "Valor", "text"),
        ],
    },
    "trip_document_links": {
        "kind": "trip_document_link",
        "title": "Documentos fiscais vinculados a viagens",
        "subtitle": "Vinculos entre viagens e documentos fiscais como CT-e, NFS-e, NF-e e outros documentos aceitos.",
        "headers": ["ID", "Viagem ID", "Documento ID", "Tipo", "Numero", "Serie", "Valor"],
        "columns": ["id", "trip_id", "fiscal_document_id", "document_type", "document_number", "series", "total_amount"],
        "fields": [
            ("trip_id", "Viagem ID", "text"),
            ("fiscal_document_id", "Documento fiscal ID", "text"),
            ("document_type", "Tipo documento", "choice", ["CT-e", "NFS-e", "NF-e", "MDF-e", "CIOT", "Outros"]),
            ("access_key", "Chave de acesso", "text"),
            ("document_number", "Numero", "text"),
            ("series", "Serie", "text"),
            ("total_amount", "Valor", "text"),
        ],
    },
    "trip_readiness": {
        "kind": "trip_readiness_item",
        "title": "Pendencias de viagem",
        "subtitle": "Fila operacional de bloqueios, alertas e aprovacoes calculadas automaticamente.",
        "headers": ["ID", "Viagem", "Tipo", "Severidade", "Categoria", "Status", "Mensagem"],
        "columns": ["id", "trip_number", "item_type", "severity", "category", "status", "message"],
        "fields": [
            ("trip_id", "Viagem ID", "text"),
            ("trip_number", "Numero viagem", "text"),
            ("item_type", "Tipo", "choice", ["Bloqueio", "Alerta", "Aprovado"]),
            ("severity", "Severidade", "choice", ["Critica", "Alta", "Media", "Info"]),
            ("category", "Categoria", "text"),
            ("message", "Mensagem", "multiline"),
            ("status", "Status", "choice", ["Aberto", "Aprovado", "Resolvido", "Ignorado"]),
            ("source", "Origem", "text"),
            ("resolved_at", "Resolvido em", "text"),
        ],
    },
}


class ErpAdminPage(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.current_companies: list[dict] = []
        self.current_branches: list[dict] = []
        self.current_user_access: list[dict] = []
        self.setObjectName("ErpAdminPage")
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title = QLabel("Empresas e filiais")
        title.setStyleSheet("font-size: 22px; font-weight: 700; color: #18212F;")
        subtitle = QLabel("Selecione a filial ativa para filtrar os dados operacionais do ERP.")
        subtitle.setStyleSheet("color: #5c6778; font-size: 13px;")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        selector = QFrame()
        selector.setObjectName("TenantSelector")
        selector_layout = QHBoxLayout(selector)
        selector_layout.setContentsMargins(12, 12, 12, 12)
        selector_layout.setSpacing(10)
        self.company_combo = QComboBox()
        self.branch_combo = QComboBox()
        self.new_company_button = QPushButton("Nova empresa")
        self.new_branch_button = QPushButton("Nova filial")
        self.switch_button = QPushButton("Aplicar filial")
        selector_layout.addWidget(QLabel("Empresa"))
        selector_layout.addWidget(self.company_combo, 1)
        selector_layout.addWidget(QLabel("Filial"))
        selector_layout.addWidget(self.branch_combo, 1)
        selector_layout.addWidget(self.new_company_button)
        selector_layout.addWidget(self.new_branch_button)
        selector_layout.addWidget(self.switch_button)
        layout.addWidget(selector)

        self.companies_table = DataTable(["Nome", "Razao social", "Apelido", "CNPJ", "IE", "IM", "Cidade", "UF", "Ativa"])
        self.branches_table = DataTable(["Nome", "Codigo", "Apelido", "CNPJ", "IE", "IM", "Cidade", "UF", "Ambiente", "Ativa"])

        company_header = QHBoxLayout()
        company_header.addWidget(QLabel("Empresas"), 1)
        self.detail_company_button = QPushButton("Detalhe")
        self.edit_company_button = QPushButton("Editar empresa")
        self.delete_company_button = QPushButton("Excluir empresa")
        company_header.addWidget(self.detail_company_button)
        company_header.addWidget(self.edit_company_button)
        company_header.addWidget(self.delete_company_button)
        layout.addLayout(company_header)
        layout.addWidget(self.companies_table, 1)

        branch_header = QHBoxLayout()
        branch_header.addWidget(QLabel("Filiais"), 1)
        self.detail_branch_button = QPushButton("Detalhe")
        self.edit_branch_button = QPushButton("Editar filial")
        self.delete_branch_button = QPushButton("Excluir filial")
        branch_header.addWidget(self.detail_branch_button)
        branch_header.addWidget(self.edit_branch_button)
        branch_header.addWidget(self.delete_branch_button)
        layout.addLayout(branch_header)
        layout.addWidget(self.branches_table, 1)
        access_header = QHBoxLayout()
        access_header.addWidget(QLabel("Acessos de usuarios por empresa/filial"), 1)
        self.new_access_button = QPushButton("Novo acesso")
        self.detail_access_button = QPushButton("Detalhe")
        self.edit_access_button = QPushButton("Editar acesso")
        self.delete_access_button = QPushButton("Excluir acesso")
        access_header.addWidget(self.new_access_button)
        access_header.addWidget(self.detail_access_button)
        access_header.addWidget(self.edit_access_button)
        access_header.addWidget(self.delete_access_button)
        layout.addLayout(access_header)
        self.user_access_table = DataTable(["Usuario", "Nome", "Empresa", "Filial", "Perfil", "Funcao", "Departamento", "Ativo"])
        layout.addWidget(self.user_access_table, 1)

        self.company_combo.currentIndexChanged.connect(self._reload_branches_combo)
        self.new_company_button.clicked.connect(self._create_company)
        self.new_branch_button.clicked.connect(self._create_branch)
        self.new_access_button.clicked.connect(self._create_user_access)
        self.detail_company_button.clicked.connect(self._show_company_detail)
        self.edit_company_button.clicked.connect(self._edit_company)
        self.delete_company_button.clicked.connect(self._delete_company)
        self.detail_branch_button.clicked.connect(self._show_branch_detail)
        self.edit_branch_button.clicked.connect(self._edit_branch)
        self.delete_branch_button.clicked.connect(self._delete_branch)
        self.detail_access_button.clicked.connect(self._show_user_access_detail)
        self.edit_access_button.clicked.connect(self._edit_user_access)
        self.delete_access_button.clicked.connect(self._delete_user_access)
        self.switch_button.clicked.connect(self._switch_tenant)
        self.companies_table.doubleClicked.connect(lambda _index: self._show_company_detail())
        self.branches_table.doubleClicked.connect(lambda _index: self._show_branch_detail())
        self.user_access_table.doubleClicked.connect(lambda _index: self._show_user_access_detail())

    def refresh(self):
        companies = self.controller.list_companies()
        self.current_companies = companies
        self.company_combo.blockSignals(True)
        self.company_combo.clear()
        for company in companies:
            self.company_combo.addItem(company.get("name") or company.get("company_id"), company.get("company_id"))
        self.company_combo.blockSignals(False)
        self.companies_table.set_data(
            [
                [
                    row.get("name", ""),
                    row.get("legal_name", ""),
                    row.get("nickname", ""),
                    row.get("document", ""),
                    row.get("state_registration", ""),
                    row.get("municipal_registration", ""),
                    row.get("address_city", ""),
                    row.get("address_state", ""),
                    row.get("active", ""),
                ]
                for row in companies
            ],
            record_ids=[row.get("company_id") for row in companies],
        )
        self._reload_branches_combo()
        self._reload_branch_table()
        self._reload_user_access_table()

    def _reload_branches_combo(self):
        company_id = str(self.company_combo.currentData() or "")
        branches = self.controller.list_branches(company_id)
        self.branch_combo.clear()
        for branch in branches:
            self.branch_combo.addItem(branch.get("name") or branch.get("branch_id"), branch.get("branch_id"))
        self._reload_branch_table()

    def _reload_branch_table(self):
        company_id = str(self.company_combo.currentData() or "")
        branches = self.controller.list_branches(company_id)
        self.current_branches = branches
        self.branches_table.set_data(
            [
                [
                    row.get("name", ""),
                    row.get("code", ""),
                    row.get("nickname", ""),
                    row.get("document", ""),
                    row.get("state_registration", ""),
                    row.get("municipal_registration", ""),
                    row.get("address_city", ""),
                    row.get("address_state", ""),
                    row.get("fiscal_environment", ""),
                    row.get("active", ""),
                ]
                for row in branches
            ],
            record_ids=[row.get("branch_id") for row in branches],
        )

    def _reload_user_access_table(self):
        rows = self.controller.list_user_access()
        self.current_user_access = rows
        self.user_access_table.set_data(
            [
                [
                    row.get("user_id", ""),
                    row.get("user_name", ""),
                    row.get("company_name", "") or row.get("company_id", ""),
                    row.get("branch_name", "") or row.get("branch_id", ""),
                    row.get("role", ""),
                    row.get("function_name", ""),
                    row.get("department", ""),
                    row.get("active", ""),
                ]
                for row in rows
            ],
            record_ids=[row.get("id") for row in rows],
        )

    def _switch_tenant(self):
        company_id = str(self.company_combo.currentData() or "")
        branch_id = str(self.branch_combo.currentData() or "")
        if not company_id or not branch_id:
            QMessageBox.warning(self, "Filial", "Selecione empresa e filial.")
            return
        self.controller.switch_tenant(company_id, branch_id)
        QMessageBox.information(self, "Filial", "Filial ativa atualizada.")

    def _create_company(self):
        config = self._company_config("Nova empresa")
        dialog = ErpRecordDialog(config, {"active": 1}, self, controller=self.controller)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.controller.create_company(dialog.values())
            self.refresh()
        except Exception as error:
            QMessageBox.critical(self, "Nova empresa", str(error))

    def _create_branch(self):
        company_id = str(self.company_combo.currentData() or "")
        config = self._branch_config("Nova filial")
        dialog = ErpRecordDialog(
            config,
            {"company_id": company_id, "active": 1},
            self,
            controller=self.controller,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            values = dialog.values()
            values["company_id"] = company_id
            self.controller.create_branch(values)
            self.refresh()
        except Exception as error:
            QMessageBox.critical(self, "Nova filial", str(error))

    def _create_user_access(self):
        company_id = str(self.company_combo.currentData() or "")
        branch_id = str(self.branch_combo.currentData() or "")
        config = {
            "title": "Acesso do usuario",
            "fields": [
                ("user_id", "Usuario/Login", "text"),
                ("user_name", "Nome", "text"),
                ("role", "Perfil", "text"),
                ("function_name", "Funcao", "text"),
                ("department", "Departamento", "text"),
                ("access_profile", "Perfil de acesso", "text"),
                ("permissions_payload", "Permissoes/parametros", "multiline"),
                ("starts_at", "Data inicial", "text"),
                ("ends_at", "Data final", "text"),
                ("active", "Ativo", "bool"),
            ],
        }
        dialog = ErpRecordDialog(
            config,
            {"company_id": company_id, "branch_id": branch_id, "active": 1},
            self,
            controller=self.controller,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            values = dialog.values()
            values["company_id"] = company_id
            values["branch_id"] = branch_id
            self.controller.grant_user_branch_access(values)
            self._reload_user_access_table()
        except Exception as error:
            QMessageBox.critical(self, "Acesso do usuario", str(error))

    def _show_company_detail(self):
        row = self._selected_company()
        if row is None:
            QMessageBox.information(self, "Detalhe da empresa", "Selecione uma empresa.")
            return
        config = self._detail_config(
            self._company_config("Detalhe da empresa"),
            (("company_id", "Empresa ID", "text"),),
        )
        RecordDetailDialog(config, row, self).exec()

    def _edit_company(self):
        row = self._selected_company()
        if row is None:
            QMessageBox.information(self, "Editar empresa", "Selecione uma empresa.")
            return
        dialog = ErpRecordDialog(self._company_config("Editar empresa"), row, self, controller=self.controller)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.controller.update_company(str(row["company_id"]), dialog.values())
            self.refresh()
        except Exception as error:
            QMessageBox.critical(self, "Editar empresa", str(error))

    def _delete_company(self):
        row = self._selected_company()
        if row is None:
            QMessageBox.information(self, "Excluir empresa", "Selecione uma empresa.")
            return
        answer = QMessageBox.question(
            self,
            "Excluir empresa",
            f"Excluir a empresa {row.get('name') or row.get('company_id')}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.controller.delete_company(str(row["company_id"]))
            self.refresh()
        except Exception as error:
            QMessageBox.critical(self, "Excluir empresa", str(error))

    def _show_branch_detail(self):
        row = self._selected_branch()
        if row is None:
            QMessageBox.information(self, "Detalhe da filial", "Selecione uma filial.")
            return
        config = self._detail_config(
            self._branch_config("Detalhe da filial"),
            (
                ("branch_id", "Filial ID", "text"),
                ("company_id", "Empresa ID", "text"),
            ),
        )
        RecordDetailDialog(config, row, self).exec()

    def _edit_branch(self):
        row = self._selected_branch()
        if row is None:
            QMessageBox.information(self, "Editar filial", "Selecione uma filial.")
            return
        dialog = ErpRecordDialog(self._branch_config("Editar filial"), row, self, controller=self.controller)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.controller.update_branch(str(row["branch_id"]), dialog.values())
            self.refresh()
        except Exception as error:
            QMessageBox.critical(self, "Editar filial", str(error))

    def _delete_branch(self):
        row = self._selected_branch()
        if row is None:
            QMessageBox.information(self, "Excluir filial", "Selecione uma filial.")
            return
        answer = QMessageBox.question(
            self,
            "Excluir filial",
            f"Excluir a filial {row.get('name') or row.get('branch_id')}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.controller.delete_branch(str(row["branch_id"]))
            self.refresh()
        except Exception as error:
            QMessageBox.critical(self, "Excluir filial", str(error))

    def _show_user_access_detail(self):
        row = self._selected_user_access()
        if row is None:
            QMessageBox.information(self, "Detalhe do acesso", "Selecione um acesso.")
            return
        config = self._detail_config(
            self._user_access_config("Detalhe do acesso"),
            (("id", "ID", "text"),),
        )
        RecordDetailDialog(config, row, self).exec()

    def _edit_user_access(self):
        row = self._selected_user_access()
        if row is None:
            QMessageBox.information(self, "Editar acesso", "Selecione um acesso.")
            return
        dialog = ErpRecordDialog(self._user_access_config("Editar acesso"), row, self, controller=self.controller)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.controller.update_user_access(int(row["id"]), dialog.values())
            self._reload_user_access_table()
        except Exception as error:
            QMessageBox.critical(self, "Editar acesso", str(error))

    def _delete_user_access(self):
        row = self._selected_user_access()
        if row is None:
            QMessageBox.information(self, "Excluir acesso", "Selecione um acesso.")
            return
        answer = QMessageBox.question(
            self,
            "Excluir acesso",
            f"Excluir o acesso de {row.get('user_id') or row.get('user_name')}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.controller.delete_user_access(int(row["id"]))
            self._reload_user_access_table()
        except Exception as error:
            QMessageBox.critical(self, "Excluir acesso", str(error))

    def _selected_company(self):
        row_index = self.companies_table.selected_row()
        company_id = self.companies_table.record_id_at_row(row_index)
        if not company_id:
            return None
        return next((row for row in self.current_companies if row.get("company_id") == company_id), None)

    def _selected_branch(self):
        row_index = self.branches_table.selected_row()
        branch_id = self.branches_table.record_id_at_row(row_index)
        if not branch_id:
            return None
        return next((row for row in self.current_branches if row.get("branch_id") == branch_id), None)

    def _selected_user_access(self):
        row_index = self.user_access_table.selected_row()
        access_id = self.user_access_table.record_id_at_row(row_index)
        if not access_id:
            return None
        return next((row for row in self.current_user_access if int(row.get("id") or 0) == int(access_id)), None)

    @staticmethod
    def _company_config(title: str) -> dict:
        return {
            "title": title,
            "fields": [
                ("name", "Nome", "text"),
                ("legal_name", "Razao social", "text"),
                ("trade_name", "Nome fantasia", "text"),
                ("nickname", "Apelido", "text"),
                ("document", "CNPJ", "text"),
                ("state_registration", "Inscricao estadual", "text"),
                ("municipal_registration", "Inscricao municipal", "text"),
                ("tax_regime", "Regime tributario", "text"),
                ("email", "Email", "text"),
                ("phone", "Telefone", "text"),
                ("address_street", "Endereco", "text"),
                ("address_number", "Numero", "text"),
                ("address_complement", "Complemento", "text"),
                ("address_district", "Bairro", "text"),
                ("address_city", "Cidade", "text"),
                ("address_state", "UF", "text"),
                ("address_zip", "CEP", "text"),
                ("municipality_code", "Municipio IBGE", "text"),
                ("responsible_name", "Responsavel", "text"),
                ("responsible_email", "Email responsavel", "text"),
                ("active", "Ativa", "bool"),
                ("notes", "Observacoes", "multiline"),
            ],
        }

    @staticmethod
    def _branch_config(title: str) -> dict:
        return {
            "title": title,
            "fields": [
                ("name", "Nome", "text"),
                ("code", "Codigo", "text"),
                ("legal_name", "Razao social", "text"),
                ("trade_name", "Nome fantasia", "text"),
                ("nickname", "Apelido", "text"),
                ("document", "CNPJ", "text"),
                ("state_registration", "Inscricao estadual", "text"),
                ("municipal_registration", "Inscricao municipal", "text"),
                ("municipality_code", "Municipio IBGE", "text"),
                ("address_street", "Endereco", "text"),
                ("address_number", "Numero", "text"),
                ("address_complement", "Complemento", "text"),
                ("address_district", "Bairro", "text"),
                ("address_city", "Cidade", "text"),
                ("address_state", "UF", "text"),
                ("address_zip", "CEP", "text"),
                ("email", "Email", "text"),
                ("phone", "Telefone", "text"),
                ("responsible_name", "Responsavel", "text"),
                ("responsible_email", "Email responsavel", "text"),
                ("fiscal_environment", "Ambiente fiscal", "choice", ["homologacao", "producao"]),
                ("timezone", "Fuso horario", "text"),
                ("sap_terminal", "Terminal SAP", "text"),
                ("sap_node", "No SAP", "text"),
                ("active", "Ativa", "bool"),
                ("notes", "Observacoes", "multiline"),
            ],
        }

    @staticmethod
    def _user_access_config(title: str) -> dict:
        return {
            "title": title,
            "fields": [
                ("user_id", "Usuario/Login", "text"),
                ("user_name", "Nome", "text"),
                ("company_id", "Empresa ID", "text"),
                ("branch_id", "Filial ID", "text"),
                ("role", "Perfil", "text"),
                ("function_name", "Funcao", "text"),
                ("department", "Departamento", "text"),
                ("access_profile", "Perfil de acesso", "text"),
                ("permissions_payload", "Permissoes/parametros", "multiline"),
                ("starts_at", "Data inicial", "text"),
                ("ends_at", "Data final", "text"),
                ("active", "Ativo", "bool"),
            ],
        }

    @staticmethod
    def _detail_config(config: dict, prefix_fields: tuple[tuple, ...]) -> dict:
        existing = {field[0] for field in prefix_fields}
        fields = [*prefix_fields]
        fields.extend(field for field in config["fields"] if field[0] not in existing)
        return {**config, "fields": fields}


class ErpListPage(QWidget):
    def __init__(self, controller, module_key: str):
        super().__init__()
        self.controller = controller
        self.config = self._resolve_config(MODULES[module_key])
        self.current_rows = []
        self._build_ui()
        self.refresh()

    @staticmethod
    def _resolve_config(config: dict) -> dict:
        if config.get("fields"):
            return config
        base = dict(MODULES["fiscal_profiles"])
        base.update(config)
        base["fields"] = MODULES["fiscal_profiles"]["fields"]
        return base

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title_block = QVBoxLayout()
        title = QLabel(self.config["title"])
        title.setStyleSheet("font-size: 22px; font-weight: 700; color: #18212F;")
        subtitle = QLabel(self.config["subtitle"])
        subtitle.setStyleSheet("color: #5c6778; font-size: 13px;")
        title_block.addWidget(title)
        title_block.addWidget(subtitle)
        header.addLayout(title_block, 1)

        self.count_label = QLabel("0 registros")
        self.count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(self.count_label)
        layout.addLayout(header)

        toolbar = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Buscar...")
        self.search_edit.setClearButtonEnabled(True)
        self.new_button = QPushButton("Novo")
        self.detail_button = QPushButton("Detalhe")
        self.edit_button = QPushButton("Editar")
        self.delete_button = QPushButton("Excluir")
        self.refresh_button = QPushButton("Atualizar")
        self.readiness_button = QPushButton("Prontidao")
        self.prepare_button = QPushButton("Preparar automatico")
        self.prepare_planned_button = QPushButton("Preparar planejadas")
        self.create_from_loading_button = QPushButton("Criar por carregamento")
        self.advance_trip_button = QPushButton("Avancar etapa")
        self.trip_productivity_button = QPushButton("Produtividade")
        self.generate_financial_button = QPushButton("Gerar financeiro")
        self.settle_financial_button = QPushButton("Baixar")
        self.due_report_button = QPushButton("Vencimentos")
        self.validate_cte_button = QPushButton("Validar perfil CT-e")
        self.prepare_cte_button = QPushButton("Preparar homologacao")
        self.reprocess_cte_button = QPushButton("Reprocessar rejeicao")
        self.import_nfe_button = QPushButton("Importar NF-e por chave")
        self.install_certificate_button = QPushButton("Instalar A1")
        self.cte_profile_from_certificate_button = QPushButton("Criar pelo A1")
        self.seed_release_button = QPushButton("Gerar checklist")
        self.resolve_release_button = QPushButton("Concluir item")
        self.release_readiness_button = QPushButton("Prontidao release")
        toolbar.addWidget(self.search_edit, 1)
        toolbar.addWidget(self.new_button)
        toolbar.addWidget(self.detail_button)
        toolbar.addWidget(self.edit_button)
        toolbar.addWidget(self.delete_button)
        if self.config["kind"] == "trip":
            toolbar.addWidget(self.readiness_button)
            toolbar.addWidget(self.prepare_button)
            toolbar.addWidget(self.prepare_planned_button)
            toolbar.addWidget(self.create_from_loading_button)
            toolbar.addWidget(self.advance_trip_button)
            toolbar.addWidget(self.trip_productivity_button)
        if self.config["kind"] in {"account_payable", "account_receivable", "financial_automation_item"}:
            toolbar.addWidget(self.generate_financial_button)
            toolbar.addWidget(self.due_report_button)
        if self.config["kind"] in {"account_payable", "account_receivable"}:
            toolbar.addWidget(self.settle_financial_button)
        if self.config["kind"] == "transport_fiscal_document":
            toolbar.addWidget(self.validate_cte_button)
            toolbar.addWidget(self.prepare_cte_button)
            toolbar.addWidget(self.reprocess_cte_button)
        if self.config["kind"] == "cte_linked_invoice":
            toolbar.addWidget(self.import_nfe_button)
        if self.config["kind"] == "fiscal_certificate":
            toolbar.addWidget(self.install_certificate_button)
        if self.config["kind"] == "cte_profile":
            toolbar.addWidget(self.cte_profile_from_certificate_button)
        if self.config["kind"] == "release_checklist_item":
            toolbar.addWidget(self.seed_release_button)
            toolbar.addWidget(self.resolve_release_button)
            toolbar.addWidget(self.release_readiness_button)
        toolbar.addWidget(self.refresh_button)
        layout.addLayout(toolbar)

        self.table = DataTable(self.config["headers"])
        layout.addWidget(self.table, 1)
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #5c6778; font-size: 12px;")
        layout.addWidget(self.status_label)

        self.search_edit.returnPressed.connect(self.refresh)
        self.refresh_button.clicked.connect(self.refresh)
        self.new_button.clicked.connect(self.create_record)
        self.detail_button.clicked.connect(self.show_detail)
        self.edit_button.clicked.connect(self.edit_selected)
        self.delete_button.clicked.connect(self.delete_selected)
        self.readiness_button.clicked.connect(self.show_readiness)
        self.prepare_button.clicked.connect(self.prepare_selected)
        self.prepare_planned_button.clicked.connect(self.prepare_planned)
        self.create_from_loading_button.clicked.connect(self.create_from_loading_transport)
        self.advance_trip_button.clicked.connect(self.advance_trip_workflow)
        self.trip_productivity_button.clicked.connect(self.show_trip_productivity)
        self.generate_financial_button.clicked.connect(self.generate_financial)
        self.settle_financial_button.clicked.connect(self.settle_financial)
        self.due_report_button.clicked.connect(self.show_due_report)
        self.validate_cte_button.clicked.connect(self.validate_cte_profile)
        self.prepare_cte_button.clicked.connect(self.prepare_cte_homologation)
        self.reprocess_cte_button.clicked.connect(self.reprocess_rejected_cte)
        self.import_nfe_button.clicked.connect(self.import_nfe_by_key)
        self.install_certificate_button.clicked.connect(self.install_a1_certificate)
        self.cte_profile_from_certificate_button.clicked.connect(self.create_cte_profile_from_certificate)
        self.seed_release_button.clicked.connect(self.seed_release_checklist)
        self.resolve_release_button.clicked.connect(self.resolve_release_item)
        self.release_readiness_button.clicked.connect(self.show_release_readiness)
        self.table.doubleClicked.connect(self.show_detail)

    def refresh(self):
        term = self.search_edit.text().strip()
        try:
            self.current_rows = self.controller.list_records(
                self.config["kind"],
                term=term,
                filters=self.config.get("filters", {}),
                limit=500,
            )
        except Exception as error:
            self.current_rows = []
            self.table.set_data([])
            self.count_label.setText("0 registros")
            self.status_label.setText(f"Nao foi possivel carregar a tabela: {error}")
            return
        rows = [[self._display(row.get(column)) for column in self.config["columns"]] for row in self.current_rows]
        record_ids = [row["id"] for row in self.current_rows]
        self.table.set_data(rows, record_ids=record_ids)
        self.count_label.setText(f"{len(rows)} registros")
        self.status_label.setText("Dados filtrados pela empresa/filial ativa.")

    def create_record(self):
        record = dict(self.config.get("defaults", {}))
        try:
            record = {**record, **self.controller.preview_auto_values(self.config["kind"], record)}
        except Exception:
            pass
        dialog = ErpRecordDialog(
            self.config,
            record=record,
            parent=self,
            controller=self.controller,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            values = {**self.config.get("defaults", {}), **dialog.values()}
            self.controller.create_record(self.config["kind"], values)
            self.refresh()
        except Exception as error:
            QMessageBox.critical(self, self.config["title"], str(error))

    def create_cte_profile_from_certificate(self):
        try:
            suggestion = self.controller.suggest_cte_profile_from_certificate()
        except Exception as error:
            QMessageBox.critical(self, "Perfil CT-e pelo A1", str(error))
            return
        config = {
            **self.config,
            "title": "Criar perfil CT-e pelo certificado A1",
        }
        dialog = ErpRecordDialog(
            config,
            record=suggestion,
            parent=self,
            controller=self.controller,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.controller.create_record(self.config["kind"], dialog.values())
            self.refresh()
        except Exception as error:
            QMessageBox.critical(self, "Perfil CT-e pelo A1", str(error))

    def show_detail(self):
        row = self._selected_record()
        if row is None:
            QMessageBox.information(self, "Detalhe", "Selecione um registro.")
            return
        fields = [
            ("id", "ID", "text"),
            ("company_id", "Empresa ID", "text"),
            ("branch_id", "Filial ID", "text"),
        ]
        existing = {field[0] for field in fields}
        fields.extend(field for field in self.config["fields"] if field[0] not in existing)
        config = {
            **self.config,
            "title": f"Detalhe - {self.config['title']}",
            "fields": fields,
        }
        RecordDetailDialog(config, row, self).exec()

    def edit_selected(self):
        row = self._selected_record()
        if row is None:
            QMessageBox.information(self, "Editar", "Selecione um registro.")
            return
        dialog = ErpRecordDialog(self.config, row, self, controller=self.controller)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            values = {**self.config.get("defaults", {}), **dialog.values()}
            self.controller.update_record(self.config["kind"], int(row["id"]), values)
            self.refresh()
        except Exception as error:
            QMessageBox.critical(self, self.config["title"], str(error))

    def delete_selected(self):
        row = self._selected_record()
        if row is None:
            QMessageBox.information(self, "Excluir", "Selecione um registro.")
            return
        answer = QMessageBox.question(
            self,
            "Excluir",
            "Deseja excluir o registro selecionado?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.controller.delete_record(self.config["kind"], int(row["id"]))
            self.refresh()
        except Exception as error:
            QMessageBox.critical(self, self.config["title"], str(error))

    def show_readiness(self):
        row = self._selected_record()
        if row is None:
            QMessageBox.information(self, "Prontidao", "Selecione uma viagem.")
            return
        try:
            result = self.controller.evaluate_trip_readiness(int(row["id"]))
        except Exception as error:
            QMessageBox.critical(self, "Prontidao", str(error))
            return
        ReadinessDialog(result, self).exec()

    def prepare_selected(self):
        row = self._selected_record()
        if row is None:
            QMessageBox.information(self, "Preparar automatico", "Selecione uma viagem.")
            return
        try:
            result = self.controller.prepare_trip_master_data(int(row["id"]))
        except Exception as error:
            QMessageBox.critical(self, "Preparar automatico", str(error))
            return
        self.refresh()
        readiness = result.get("readiness") or {}
        actions = result.get("actions") or []
        ReadinessDialog(
            {
                **readiness,
                "preparation_actions": actions,
                "title": "Preparacao automatica da viagem",
            },
            self,
        ).exec()

    def prepare_planned(self):
        try:
            result = self.controller.prepare_planned_operations(limit=200)
        except Exception as error:
            QMessageBox.critical(self, "Preparar planejadas", str(error))
            return
        self.refresh()
        QMessageBox.information(
            self,
            "Preparar planejadas",
            (
                f"Viagens processadas: {result.get('processed', 0)}\n"
                f"Aptas para conferencia: {result.get('ready', 0)}\n"
                f"Bloqueadas: {result.get('blocked', 0)}"
            ),
        )

    def create_from_loading_transport(self):
        transport, ok = QInputDialog.getText(
            self,
            "Criar por carregamento",
            "Numero/ID do transporte de carregamento",
        )
        if not ok or not transport.strip():
            return
        try:
            trip_id = self.controller.create_trip_from_loading_transport(transport.strip(), {})
        except Exception as error:
            QMessageBox.critical(self, "Criar por carregamento", str(error))
            return
        self.refresh()
        QMessageBox.information(
            self,
            "Criar por carregamento",
            f"Viagem {trip_id} criada a partir do transporte {transport.strip()}.",
        )

    def advance_trip_workflow(self):
        row = self._selected_record()
        if row is None:
            QMessageBox.information(self, "Avancar etapa", "Selecione uma viagem.")
            return
        try:
            next_step = self.controller.next_trip_workflow_step(int(row["id"]))
        except Exception as error:
            QMessageBox.critical(self, "Avancar etapa", str(error))
            return
        options = ["Programada", "Chegada", "Em operacao", "Liberada", "Em transito", "Concluida", "Cancelada"]
        suggested = str(next_step.get("next_status") or "")
        if suggested and suggested in options:
            options.remove(suggested)
            options.insert(0, suggested)
        target, ok = QInputDialog.getItem(
            self,
            "Avancar etapa",
            "Nova etapa da viagem",
            options,
            0,
            False,
        )
        if not ok or not target:
            return
        try:
            result = self.controller.advance_trip_workflow(int(row["id"]), target)
        except Exception as error:
            QMessageBox.critical(self, "Avancar etapa", str(error))
            return
        self.refresh()
        productivity = result.get("productivity") or {}
        QMessageBox.information(
            self,
            "Avancar etapa",
            (
                f"{result.get('from_status')} -> {result.get('to_status')}\n"
                f"Evento: {result.get('event_at')}\n"
                f"Produtividade: {productivity.get('productivity_status') or ''}"
            ),
        )

    def show_trip_productivity(self):
        row = self._selected_record()
        try:
            if row is None:
                result = self.controller.trip_productivity_report(limit=500)
                self.refresh()
                QMessageBox.information(
                    self,
                    "Produtividade",
                    (
                        f"Viagens processadas: {result.get('processed', 0)}\n"
                        f"No prazo: {result.get('on_time', 0)}\n"
                        f"Atrasadas: {result.get('delayed', 0)}\n"
                        f"Sem plano: {result.get('pending_plan', 0)}"
                    ),
                )
                return
            result = self.controller.evaluate_trip_productivity(int(row["id"]))
        except Exception as error:
            QMessageBox.critical(self, "Produtividade", str(error))
            return
        QMessageBox.information(
            self,
            "Produtividade",
            (
                f"Status: {result.get('productivity_status')}\n"
                f"Atraso saida: {result.get('delay_departure_min')} min\n"
                f"Atraso chegada: {result.get('delay_arrival_min')} min\n"
                f"Eficiencia ciclo: {result.get('cycle_efficiency')}"
            ),
        )

    def generate_financial(self):
        try:
            result = self.controller.run_automatic_financial_generation(limit=300)
        except Exception as error:
            QMessageBox.critical(self, "Gerar financeiro", str(error))
            return
        self.refresh()
        QMessageBox.information(
            self,
            "Gerar financeiro",
            (
                f"Origens processadas: {result.get('processed', 0)}\n"
                f"Titulos gerados: {result.get('generated', 0)}\n"
                f"Titulos mantidos: {result.get('kept', 0)}\n"
                f"Bloqueios para conferencia: {result.get('blocked', 0)}"
            ),
        )

    def settle_financial(self):
        row = self._selected_record()
        if row is None:
            QMessageBox.information(self, "Baixar", "Selecione um titulo.")
            return
        answer = QMessageBox.question(
            self,
            "Baixar titulo",
            "Registrar baixa do titulo selecionado com a data de hoje?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            if self.config["kind"] == "account_payable":
                self.controller.settle_payable(int(row["id"]))
            else:
                self.controller.settle_receivable(int(row["id"]))
        except Exception as error:
            QMessageBox.critical(self, "Baixar", str(error))
            return
        self.refresh()

    def show_due_report(self):
        try:
            result = self.controller.due_financial_titles_report(limit=500)
        except Exception as error:
            QMessageBox.critical(self, "Vencimentos", str(error))
            return
        QMessageBox.information(
            self,
            "Vencimentos",
            (
                f"A pagar em aberto: {self._display(result.get('total_payable', 0))}\n"
                f"A receber em aberto: {self._display(result.get('total_receivable', 0))}\n"
                f"Fluxo liquido previsto: {self._display(result.get('net_cashflow', 0))}"
            ),
        )

    def validate_cte_profile(self):
        profile_id, ok = QInputDialog.getInt(
            self,
            "Validar perfil CT-e",
            "Perfil CT-e ID",
            min=1,
        )
        if not ok:
            return
        try:
            result = self.controller.validate_cte_homologation_profile(profile_id)
        except Exception as error:
            QMessageBox.critical(self, "Validar perfil CT-e", str(error))
            return
        errors = "\n".join(result.get("errors") or []) or "Perfil valido para homologacao."
        warnings = "\n".join(result.get("warnings") or [])
        QMessageBox.information(
            self,
            "Validar perfil CT-e",
            errors if not warnings else f"{errors}\n\nAlertas:\n{warnings}",
        )

    def prepare_cte_homologation(self):
        row = self._selected_record()
        if row is None:
            QMessageBox.information(self, "Preparar homologacao", "Selecione um CT-e.")
            return
        profile_id, ok = QInputDialog.getInt(
            self,
            "Preparar homologacao",
            "Perfil CT-e ID (0 = automatico)",
            min=0,
        )
        if not ok:
            return
        try:
            result = self.controller.prepare_cte_homologation_document(
                int(row["id"]),
                profile_id=profile_id or None,
            )
        except Exception as error:
            QMessageBox.critical(self, "Preparar homologacao", str(error))
            return
        self.refresh()
        if result.get("errors"):
            QMessageBox.warning(self, "Preparar homologacao", "\n".join(result.get("errors") or []))
            return
        QMessageBox.information(
            self,
            "Preparar homologacao",
            (
                f"Status: {result.get('status')}\n"
                f"Numero: {result.get('document_number')}\n"
                f"Serie: {result.get('series')}\n"
                f"XML: {result.get('request_xml_path')}"
            ),
        )

    def reprocess_rejected_cte(self):
        row = self._selected_record()
        if row is None:
            QMessageBox.information(self, "Reprocessar rejeicao", "Selecione um CT-e rejeitado.")
            return
        try:
            result = self.controller.reprocess_rejected_cte(int(row["id"]))
        except Exception as error:
            QMessageBox.critical(self, "Reprocessar rejeicao", str(error))
            return
        self.refresh()
        QMessageBox.information(
            self,
            "Reprocessar rejeicao",
            f"Status: {result.get('status')}\nXML: {result.get('request_xml_path') or ''}",
        )

    def import_nfe_by_key(self):
        access_key, ok = QInputDialog.getText(
            self,
            "Importar NF-e por chave",
            "Chave de acesso da NF-e",
        )
        if not ok or not access_key.strip():
            return
        certificate_password, ok = QInputDialog.getText(
            self,
            "Importar NF-e por chave",
            "Senha do certificado A1 (opcional se o XML ja estiver na pasta configurada)",
            QLineEdit.EchoMode.Password,
        )
        if not ok:
            return
        try:
            result = self.controller.import_sender_invoice_by_nfe_key(
                access_key.strip(),
                {},
                certificate_password=certificate_password,
            )
        except Exception as error:
            QMessageBox.critical(self, "Importar NF-e por chave", str(error))
            return
        self.refresh()
        action = "criada" if result.get("created") else "atualizada"
        QMessageBox.information(
            self,
            "Importar NF-e por chave",
            (
                f"Linha {action}: ID {result.get('id')}\n"
                f"NF-e: {result.get('invoice_number') or ''}\n"
                f"Emitente: {result.get('issuer_name') or ''}\n"
                f"Destinatario: {result.get('recipient_name') or ''}\n"
                f"XML: {result.get('xml_path') or ''}"
            ),
        )

    def install_a1_certificate(self):
        certificate_path, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar certificado A1",
            "",
            "Certificado A1 (*.pfx *.p12)",
        )
        if not certificate_path:
            return
        password, ok = QInputDialog.getText(
            self,
            "Senha do certificado",
            "Digite a senha do certificado A1:",
            QLineEdit.EchoMode.Password,
        )
        if not ok:
            return
        environment, ok = QInputDialog.getItem(
            self,
            "Ambiente fiscal",
            "Ambiente:",
            ["homologacao", "producao"],
            0,
            False,
        )
        if not ok:
            return
        try:
            certificate_id = self.controller.install_fiscal_certificate(
                label=Path(certificate_path).stem,
                certificate_path=certificate_path,
                password=password,
                environment=environment,
            )
        except Exception as error:
            QMessageBox.critical(self, "Certificado A1", str(error))
            return
        self.refresh()
        QMessageBox.information(
            self,
            "Certificado A1",
            f"Certificado instalado e salvo para consultas fiscais. ID {certificate_id}.",
        )

    def seed_release_checklist(self):
        release_code, ok = QInputDialog.getText(
            self,
            "Gerar checklist",
            "Codigo do release",
        )
        if not ok:
            return
        try:
            result = self.controller.seed_release_checklist(release_code.strip())
        except Exception as error:
            QMessageBox.critical(self, "Gerar checklist", str(error))
            return
        self.refresh()
        QMessageBox.information(
            self,
            "Gerar checklist",
            f"Release: {result.get('release_code')}\nCriados: {result.get('created')}\nMantidos: {result.get('kept')}",
        )

    def resolve_release_item(self):
        row = self._selected_record()
        if row is None:
            QMessageBox.information(self, "Concluir item", "Selecione um item do checklist.")
            return
        evidence, ok = QInputDialog.getText(
            self,
            "Concluir item",
            "Evidencia",
        )
        if not ok:
            return
        try:
            self.controller.resolve_release_item(int(row["id"]), evidence=evidence.strip())
        except Exception as error:
            QMessageBox.critical(self, "Concluir item", str(error))
            return
        self.refresh()

    def show_release_readiness(self):
        release_code, ok = QInputDialog.getText(
            self,
            "Prontidao release",
            "Codigo do release (vazio = todos)",
        )
        if not ok:
            return
        try:
            result = self.controller.release_readiness(release_code.strip())
        except Exception as error:
            QMessageBox.critical(self, "Prontidao release", str(error))
            return
        QMessageBox.information(
            self,
            "Prontidao release",
            (
                f"Pronto: {'Sim' if result.get('ready') else 'Nao'}\n"
                f"Total: {result.get('total', 0)}\n"
                f"Concluidos: {result.get('completed', 0)}\n"
                f"Bloqueios: {result.get('blocked', 0)}"
            ),
        )

    def _selected_record(self):
        row_index = self.table.selected_row()
        record_id = self.table.record_id_at_row(row_index)
        if record_id is None:
            return None
        return next((row for row in self.current_rows if int(row["id"]) == int(record_id)), None)

    @staticmethod
    def _display(value):
        if value is None:
            return ""
        if isinstance(value, float):
            return f"{value:.2f}"
        return str(value)


class ReadinessDialog(QDialog):
    def __init__(self, result: dict, parent=None):
        super().__init__(parent)
        self.result = result or {}
        self.setWindowTitle(str(self.result.get("title") or "Prontidao operacional"))
        self.resize(760, 560)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 14)
        layout.setSpacing(12)

        blocked = bool(self.result.get("blocked"))
        title = QLabel("Bloqueada" if blocked else "Apta para conferencia")
        title.setObjectName("EnterpriseFormTitle")
        title.setStyleSheet(
            "font-size: 20px; font-weight: 700; "
            + ("color: #b91c1c;" if blocked else "color: #166534;")
        )
        subtitle = QLabel(
            "O usuario atua como conferente: o sistema validou cadastros, viagem, fiscal e pendencias."
        )
        subtitle.setWordWrap(True)
        subtitle.setObjectName("EnterpriseFormSubtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        table = QTableWidget(0, 2)
        table.setHorizontalHeaderLabels(["Tipo", "Resultado"])
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        rows = self._rows()
        table.setRowCount(len(rows))
        for row_index, (kind, message) in enumerate(rows):
            table.setItem(row_index, 0, QTableWidgetItem(kind))
            table.setItem(row_index, 1, QTableWidgetItem(message))
        table.resizeRowsToContents()
        layout.addWidget(table, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText("Fechar")
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _rows(self) -> list[tuple[str, str]]:
        rows: list[tuple[str, str]] = []
        for message in self.result.get("preparation_actions") or []:
            rows.append(("Automacao", str(message)))
        for message in self.result.get("blocks") or []:
            rows.append(("Bloqueio", str(message)))
        for message in self.result.get("warnings") or []:
            rows.append(("Alerta", str(message)))
        for message in self.result.get("approved") or []:
            rows.append(("Aprovado", str(message)))
        return rows or [("Resultado", "Nenhum apontamento encontrado.")]


class RecordDetailDialog(QDialog):
    def __init__(self, config: dict, record: dict, parent=None):
        super().__init__(parent)
        self.config = config
        self.record = record or {}
        self.setWindowTitle(config["title"])
        self.resize(820, 560)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 14)
        layout.setSpacing(12)

        header = QFrame()
        header.setObjectName("EnterpriseFormHeader")
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(14, 12, 14, 12)
        title = QLabel(self.config["title"])
        title.setObjectName("EnterpriseFormTitle")
        subtitle = QLabel("Visualizacao completa do registro selecionado.")
        subtitle.setObjectName("EnterpriseFormSubtitle")
        subtitle.setWordWrap(True)
        header_layout.addWidget(title)
        header_layout.addWidget(subtitle)
        layout.addWidget(header)

        fields = self._fields()
        table = QTableWidget(len(fields), 2)
        table.setHorizontalHeaderLabels(["Campo", "Valor"])
        table.verticalHeader().setVisible(False)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        table.setWordWrap(True)
        table.setAlternatingRowColors(True)
        for row_index, (key, label, *_rest) in enumerate(fields):
            label_item = QTableWidgetItem(str(label))
            value_item = QTableWidgetItem(self._display(self.record.get(key)))
            label_item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            value_item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row_index, 0, label_item)
            table.setItem(row_index, 1, value_item)
        table.resizeRowsToContents()
        layout.addWidget(table, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText("Fechar")
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _fields(self) -> list[tuple]:
        fields = list(self.config.get("fields") or [])
        known = {field[0] for field in fields}
        extras = [
            (key, key, "text")
            for key in self.record
            if key not in known and key not in {"created_at", "updated_at"}
        ]
        audit = [
            (key, key, "text")
            for key in ("created_at", "updated_at")
            if key in self.record and key not in known
        ]
        return fields + extras + audit

    @staticmethod
    def _display(value) -> str:
        if value is None:
            return ""
        if isinstance(value, bool):
            return "Sim" if value else "Nao"
        if isinstance(value, float):
            return f"{value:.2f}"
        text = str(value)
        if text in {"0", "1"}:
            return "Sim" if text == "1" else "Nao"
        return text


class ErpRecordDialog(QDialog):
    REF_KINDS = {
        "party_id": "party",
        "customer_id": "party",
        "service_taker_id": "party",
        "certificate_id": "fiscal_certificate",
        "supplier_id": "party",
        "carrier_id": "party",
        "third_party_id": "party",
        "driver_id": "driver",
        "vehicle_id": "vehicle",
        "trip_id": "trip",
        "profile_id": "cte_profile",
        "cte_document_id": "transport_fiscal_document",
        "fiscal_document_id": "transport_fiscal_document",
        "payable_id": "account_payable",
        "source_id": None,
    }

    def __init__(self, config: dict, record: dict | None = None, parent=None, *, controller=None):
        super().__init__(parent)
        self.config = config
        self.record = record or {}
        self.controller = controller
        self.widgets = {}
        self.setWindowTitle(config["title"])
        self.resize(980, 640)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 14)
        layout.setSpacing(12)

        header = QFrame()
        header.setObjectName("EnterpriseFormHeader")
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(14, 12, 14, 12)
        title = QLabel(self.config["title"])
        title.setObjectName("EnterpriseFormTitle")
        subtitle = QLabel("Preencha os dados por blocos. Use a lupa nos campos de referencia para consultar cadastros.")
        subtitle.setObjectName("EnterpriseFormSubtitle")
        subtitle.setWordWrap(True)
        header_layout.addWidget(title)
        header_layout.addWidget(subtitle)
        layout.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        host = QWidget()
        host_layout = QVBoxLayout(host)
        host_layout.setContentsMargins(0, 0, 8, 0)
        host_layout.setSpacing(12)

        groups = self._group_fields()
        for section, fields in groups:
            box = QGroupBox(section)
            box.setObjectName("EnterpriseFormSection")
            grid = QGridLayout(box)
            grid.setContentsMargins(12, 16, 12, 12)
            grid.setHorizontalSpacing(10)
            grid.setVerticalSpacing(8)
            position = 0
            for field in fields:
                key, label, widget_kind, *extra = field
                effective_kind = self._effective_widget_kind(key, widget_kind)
                widget = self._make_widget(key, effective_kind, extra)
                self.widgets[key] = widget
                self._wire_auto_fill(key, widget)
                field_block = self._field_block(label, widget)
                span = 4 if effective_kind == "multiline" else 1
                row = position // 4
                column = position % 4
                if column + span > 4:
                    position += 4 - column
                    row = position // 4
                    column = 0
                grid.addWidget(field_block, row, column, 1, span)
                position += span
            host_layout.addWidget(box)

        host_layout.addStretch()
        scroll.setWidget(host)
        layout.addWidget(scroll, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Gravar")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Fechar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _field_block(self, label: str, widget: QWidget) -> QWidget:
        block = QWidget()
        block.setObjectName("EnterpriseFieldBlock")
        layout = QVBoxLayout(block)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        caption = QLabel(label)
        caption.setObjectName("EnterpriseFieldLabel")
        layout.addWidget(caption)
        layout.addWidget(widget)
        return block

    def _group_fields(self) -> list[tuple[str, list[tuple]]]:
        sections = [
            ("Identificacao", []),
            ("Relacionamentos", []),
            ("Fiscal e documentos", []),
            ("Datas e valores", []),
            ("Endereco e contato", []),
            ("Detalhes", []),
        ]
        by_name = {name: fields for name, fields in sections}
        for field in self.config["fields"]:
            key = str(field[0])
            label = str(field[1])
            widget_kind = str(field[2])
            target = self._section_for(key, label, widget_kind)
            by_name[target].append(field)
        return [(name, fields) for name, fields in sections if fields]

    def _section_for(self, key: str, label: str, widget_kind: str) -> str:
        text = f"{key} {label}".casefold()
        if widget_kind == "multiline" or any(token in text for token in ("observ", "erro", "payload", "retorno", "descricao", "descrição", "subject")):
            return "Detalhes"
        if key.endswith("_id") or key in {"company_id", "branch_id", "cost_center"}:
            return "Relacionamentos"
        if any(token in text for token in ("cnpj", "cpf", "ie", "im", "fiscal", "xml", "pdf", "chave", "protocolo", "serie", "cfop", "cst", "certificado")):
            return "Fiscal e documentos"
        if any(token in text for token in ("data", "date", "valor", "amount", "vencimento", "pagamento", "recebimento", "odometro", "hodometro", "total", "saida", "chegada", "inicio", "fim", "departure", "arrival")):
            return "Datas e valores"
        if any(token in text for token in ("email", "telefone", "phone", "cidade", "uf", "endereco", "bairro", "cep", "municipio")):
            return "Endereco e contato"
        return "Identificacao"

    def _make_widget(self, key: str, widget_kind: str, extra: list):
        value = self.record.get(key, "")
        if widget_kind == "choice":
            combo = QComboBox()
            for option in extra[0]:
                if isinstance(option, tuple):
                    text, data = option
                else:
                    text = data = option
                combo.addItem(text, data)
            index = combo.findData(value)
            if index >= 0:
                combo.setCurrentIndex(index)
            return combo
        if widget_kind == "bool":
            checkbox = QCheckBox()
            checkbox.setChecked(str(value if value != "" else "0") in {"1", "true", "True"})
            return checkbox
        if widget_kind == "multiline":
            edit = QTextEdit()
            edit.setPlainText(str(value or ""))
            edit.setFixedHeight(76)
            return edit
        ref_kind = self._ref_kind_for(key)
        if ref_kind:
            return ErpReferenceField(
                controller=self.controller,
                target_kind=ref_kind,
                value=value,
                parent=self,
                on_selected=lambda row, field_key=key: self._apply_reference_autofill(field_key, row),
            )
        if widget_kind == "date":
            edit = QDateEdit()
            edit.setCalendarPopup(True)
            edit.setDisplayFormat("yyyy-MM-dd")
            edit.setMinimumDate(QDate(1900, 1, 1))
            edit.setSpecialValueText("")
            edit.setMinimumHeight(30)
            parsed = QDate.fromString(str(value or "")[:10], "yyyy-MM-dd")
            edit.setDate(parsed if parsed.isValid() else edit.minimumDate())
            return edit
        if widget_kind == "datetime":
            edit = QDateTimeEdit()
            edit.setCalendarPopup(True)
            edit.setDisplayFormat("yyyy-MM-dd HH:mm")
            edit.setMinimumDateTime(QDateTime(QDate(1900, 1, 1), QTime(0, 0)))
            edit.setSpecialValueText("")
            edit.setMinimumHeight(30)
            parsed = QDateTime.fromString(str(value or "")[:16].replace("T", " "), "yyyy-MM-dd HH:mm")
            edit.setDateTime(parsed if parsed.isValid() else edit.minimumDateTime())
            return edit
        if widget_kind in {"money", "decimal"}:
            edit = QDoubleSpinBox()
            edit.setRange(-999999999.99, 999999999.99)
            edit.setDecimals(2 if widget_kind == "money" else 3)
            edit.setSingleStep(1.0)
            edit.setMinimumHeight(30)
            try:
                edit.setValue(float(str(value or "0").replace(",", ".")))
            except ValueError:
                edit.setValue(0)
            return edit
        if widget_kind == "integer":
            edit = QDoubleSpinBox()
            edit.setRange(-999999999, 999999999)
            edit.setDecimals(0)
            edit.setSingleStep(1)
            edit.setMinimumHeight(30)
            try:
                edit.setValue(float(str(value or "0").replace(",", ".")))
            except ValueError:
                edit.setValue(0)
            return edit
        edit = QLineEdit()
        edit.setText("" if value is None else str(value))
        edit.setMinimumHeight(30)
        if widget_kind == "zip":
            edit.setInputMask("00000-000;_")
            edit.setPlaceholderText("00000-000")
        elif widget_kind == "document":
            edit.setPlaceholderText("CPF/CNPJ")
        return edit

    @classmethod
    def _effective_widget_kind(cls, key: str, widget_kind: str) -> str:
        if widget_kind != "text":
            return widget_kind
        text = key.casefold()
        if text.endswith("_zip") or text in {"address_zip", "origin_zip", "destination_zip"}:
            return "zip"
        if text in {"document", "driver_document", "holder_document", "issuer_cnpj"} or "cnpj" in text or "cpf" in text:
            return "document"
        if any(token in text for token in ("amount", "value", "valor", "freight", "cargo", "salary", "toll", "odometer")):
            return "money"
        if any(token in text for token in ("weight", "volumes", "distance_km", "latitude", "longitude")):
            return "decimal"
        if text.endswith("_id") or text in {"next_number", "estimated_duration_min"}:
            return "integer"
        if any(token in text for token in ("departure_at", "arrival_at", "event_at", "resolved_at", "last_login_at")):
            return "datetime"
        if any(token in text for token in ("due_date", "paid_at", "received_at", "valid_", "expires_at", "issue_date", "opened_at", "closed_at", "starts_at", "ends_at", "admission_date", "termination_date")):
            return "date"
        return "text"

    def _ref_kind_for(self, key: str) -> str | None:
        if key in self.REF_KINDS:
            return self.REF_KINDS[key]
        if not key.endswith("_id"):
            return None
        return None

    def _wire_auto_fill(self, key: str, widget) -> None:
        if isinstance(widget, QLineEdit) and self._effective_widget_kind(key, "text") == "zip":
            widget.editingFinished.connect(lambda field_key=key: self._lookup_zip(field_key))
        if isinstance(widget, QLineEdit) and key == "driver_name":
            widget.editingFinished.connect(self._lookup_driver_by_name)
        if isinstance(widget, QLineEdit) and key == "tractor_plate":
            widget.editingFinished.connect(self._lookup_vehicle_by_plate)

    def _lookup_zip(self, key: str) -> None:
        widget = self.widgets.get(key)
        if not isinstance(widget, QLineEdit) or self.controller is None:
            return
        digits = "".join(char for char in widget.text() if char.isdigit())
        if len(digits) != 8:
            return
        try:
            data = self.controller.lookup_postal_code(digits)
        except Exception:
            return
        if not data:
            return
        if key.startswith("origin_"):
            mapping = {"origin_address": "street", "origin_city": "city", "origin_state": "state"}
        elif key.startswith("destination_"):
            mapping = {"destination_address": "street", "destination_city": "city", "destination_state": "state"}
        else:
            mapping = {
                "address_street": "street",
                "address_district": "district",
                "city": "city",
                "state": "state",
                "municipality_code": "municipality_code",
            }
        self._fill_from_mapping(data, mapping)
        number = self.widgets.get("address_number")
        if isinstance(number, QLineEdit) and not number.text().strip():
            number.setFocus()

    def _lookup_driver_by_name(self) -> None:
        widget = self.widgets.get("driver_name")
        if not isinstance(widget, QLineEdit) or self.controller is None:
            return
        term = widget.text().strip()
        if len(term) < 3:
            return
        try:
            rows = self.controller.list_records("driver", term=term, limit=10) or []
        except Exception:
            return
        needle = " ".join(term.casefold().split())
        row = next(
            (
                item
                for item in rows
                if " ".join(str(item.get("name") or "").casefold().split()) == needle
            ),
            None,
        )
        if row:
            self._apply_reference_autofill("driver_id", row)

    def _lookup_vehicle_by_plate(self) -> None:
        widget = self.widgets.get("tractor_plate")
        if not isinstance(widget, QLineEdit) or self.controller is None:
            return
        plate = widget.text().strip()
        if len(plate) < 6:
            return
        try:
            rows = self.controller.list_records("vehicle", term=plate, limit=10) or []
        except Exception:
            return
        normalized = plate.upper().replace("-", "").replace(" ", "")
        row = next(
            (
                item
                for item in rows
                if str(item.get("plate") or "").upper().replace("-", "").replace(" ", "") == normalized
            ),
            None,
        )
        if row:
            self._apply_reference_autofill("vehicle_id", row)

    def _apply_reference_autofill(self, key: str, row: dict | None) -> None:
        if not row:
            return
        if key == "driver_id":
            self._set_widget_value("driver_id", row.get("id"), overwrite=True)
            self._set_widget_value("driver_name", row.get("name"), overwrite=True)
            self._set_widget_value("driver_document", row.get("document"), overwrite=True)
            return
        if key == "vehicle_id":
            self._set_widget_value("vehicle_id", row.get("id"), overwrite=True)
            self._set_widget_value("tractor_plate", row.get("plate"), overwrite=True)
            self._set_widget_value("driver_id", row.get("driver_id"))
            return
        if key in {
            "party_id",
            "customer_id",
            "supplier_id",
            "carrier_id",
            "third_party_id",
            "shipper_id",
            "recipient_id",
            "service_taker_id",
        }:
            self._set_widget_value(key, row.get("id"), overwrite=True)
            self._fill_from_mapping(
                row,
                {
                    "name": "name",
                    "document": "document",
                    "city": "city",
                    "state": "state",
                    "address_zip": "address_zip",
                    "address_street": "address_street",
                    "address_number": "address_number",
                    "address_district": "address_district",
                    "municipality_code": "municipality_code",
                    "email": "email",
                    "phone": "phone",
                },
            )

    def _fill_from_mapping(self, source: dict, mapping: dict[str, str]) -> None:
        for field, source_key in mapping.items():
            value = source.get(source_key)
            if value not in (None, ""):
                self._set_widget_value(field, value)

    def _set_widget_value(self, key: str, value, *, overwrite: bool = False) -> None:
        if value in (None, "") or key not in self.widgets:
            return
        widget = self.widgets[key]
        if isinstance(widget, ErpReferenceField):
            if overwrite or not widget.value():
                widget.set_value(value, notify=False)
            return
        if isinstance(widget, QLineEdit):
            if overwrite or not widget.text().strip():
                widget.setText(str(value))
            return
        if isinstance(widget, QDoubleSpinBox):
            if overwrite or widget.value() == 0:
                try:
                    widget.setValue(float(str(value).replace(",", ".")))
                except ValueError:
                    pass
            return
        if isinstance(widget, QDateEdit):
            parsed = QDate.fromString(str(value)[:10], "yyyy-MM-dd")
            if parsed.isValid() and (overwrite or widget.date() == widget.minimumDate()):
                widget.setDate(parsed)

    def values(self) -> dict:
        result = {}
        for key, widget in self.widgets.items():
            if isinstance(widget, QComboBox):
                result[key] = widget.currentData()
            elif isinstance(widget, QCheckBox):
                result[key] = widget.isChecked()
            elif isinstance(widget, QTextEdit):
                result[key] = widget.toPlainText()
            elif isinstance(widget, ErpReferenceField):
                result[key] = widget.value()
            elif isinstance(widget, QDateEdit):
                result[key] = "" if widget.date() == widget.minimumDate() else widget.date().toString("yyyy-MM-dd")
            elif isinstance(widget, QDateTimeEdit):
                result[key] = (
                    ""
                    if widget.dateTime() == widget.minimumDateTime()
                    else widget.dateTime().toString("yyyy-MM-ddTHH:mm:ss")
                )
            elif isinstance(widget, QDoubleSpinBox):
                result[key] = int(widget.value()) if widget.decimals() == 0 else widget.value()
            else:
                result[key] = widget.text()
        return result


class ErpReferenceField(QWidget):
    def __init__(self, *, controller, target_kind: str, value=None, parent=None, on_selected=None):
        super().__init__(parent)
        self.controller = controller
        self.target_kind = target_kind
        self.on_selected = on_selected
        self._suppress_notify = False
        self._rows: list[dict] = []
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.key_edit = QLineEdit()
        self.key_edit.setObjectName("RefLookupKey")
        self.key_edit.setText("" if value is None else str(value))
        self.key_edit.setPlaceholderText("ID/codigo")
        self.key_edit.editingFinished.connect(self.refresh_label)
        self.label = QLabel("")
        self.label.setObjectName("RefLookupLabel")
        self.button = QPushButton("...")
        self.button.setObjectName("RefLookupButton")
        self.button.setFixedWidth(38)
        self.button.clicked.connect(self.open_lookup)
        layout.addWidget(self.key_edit, 0)
        layout.addWidget(self.label, 1)
        layout.addWidget(self.button, 0)
        self.refresh_label()

    def value(self) -> str:
        return self.key_edit.text().strip()

    def set_value(self, value, *, notify: bool = True) -> None:
        self.key_edit.setText("" if value is None else str(value))
        self._suppress_notify = not notify
        self.refresh_label()
        self._suppress_notify = False

    def refresh_label(self):
        value = self.value()
        if not value or self.controller is None:
            self.label.setText("")
            return
        rows = self._load_rows(value, limit=25)
        match = next((row for row in rows if self._matches_value(row, value)), None)
        self.label.setText(self._row_label(match) if match else "")
        if match and self.on_selected is not None and not self._suppress_notify:
            self.on_selected(match)

    def open_lookup(self):
        if self.controller is None:
            return
        dialog = ErpReferenceLookupDialog(
            controller=self.controller,
            target_kind=self.target_kind,
            initial_term=self.value(),
            parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        row = dialog.selected_row()
        if row is None:
            return
        self.key_edit.setText(str(row.get("id") or row.get("code") or ""))
        self.label.setText(self._row_label(row))
        if self.on_selected is not None:
            self.on_selected(row)

    def _load_rows(self, term: str, *, limit: int) -> list[dict]:
        try:
            return list(self.controller.list_records(self.target_kind, term=term, limit=limit) or [])
        except Exception:
            return []

    @staticmethod
    def _matches_value(row: dict, value: str) -> bool:
        value = str(value)
        return any(str(row.get(key) or "") == value for key in ("id", "code", "document", "plate"))

    @staticmethod
    def _row_label(row: dict | None) -> str:
        if not row:
            return ""
        return str(
            row.get("name")
            or row.get("legal_name")
            or row.get("title")
            or row.get("plate")
            or row.get("document_number")
            or row.get("batch_number")
            or row.get("title_number")
            or row.get("id")
            or ""
        )


class ErpReferenceLookupDialog(QDialog):
    def __init__(self, *, controller, target_kind: str, initial_term: str = "", parent=None):
        super().__init__(parent)
        self.controller = controller
        self.target_kind = target_kind
        self.rows: list[dict] = []
        self.setWindowTitle("Consulta ao cadastro")
        self.resize(900, 540)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        toolbar = QHBoxLayout()
        toolbar.addWidget(QLabel("Pesquisar"))
        self.search = QLineEdit(initial_term)
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText("Digite codigo, nome, documento, placa ou qualquer trecho")
        self.filter_button = QPushButton("Filtrar")
        self.filter_button.clicked.connect(self.refresh)
        toolbar.addWidget(self.search, 1)
        toolbar.addWidget(self.filter_button)
        layout.addLayout(toolbar)

        self.table = QTableWidget(0, 6)
        self.table.setObjectName("RefLookupTable")
        self.table.setHorizontalHeaderLabels(["ID", "Codigo", "Nome", "Documento", "Cidade/Placa", "Status"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.doubleClicked.connect(self.accept)
        layout.addWidget(self.table, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Selecionar")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Fechar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.search.returnPressed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        term = self.search.text().strip()
        try:
            self.rows = list(self.controller.list_records(self.target_kind, term=term, limit=500) or [])
        except Exception:
            self.rows = []
        self.table.setRowCount(len(self.rows))
        for row_index, row in enumerate(self.rows):
            values = [
                row.get("id", ""),
                row.get("code", ""),
                ErpReferenceField._row_label(row),
                row.get("document", "") or row.get("holder_document", ""),
                row.get("city", "") or row.get("address_city", "") or row.get("plate", ""),
                row.get("status", "") or row.get("active", ""),
            ]
            for column, value in enumerate(values):
                self.table.setItem(row_index, column, QTableWidgetItem(str(value or "")))
        if self.rows:
            self.table.selectRow(0)

    def selected_row(self) -> dict | None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self.rows):
            return None
        return self.rows[row]
