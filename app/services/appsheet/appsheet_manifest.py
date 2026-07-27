"""Carrega metadados do Terminal Expedire a partir do manifesto ativo."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote

from app.services.appsheet.amb_workspace import (
    AMB_SHELL_SPECS,
    MATERIAIS_EM_TRANSITO_COLUMNS,
    MATERIAIS_EM_TRANSITO_TABLE,
)
from app.services.appsheet.canonical_operations import (
    CANONICAL_TABLE_HEADERS,
    OPERADORES_ATIVOS_COLUMNS,
    OPERADORES_ATIVOS_TABLE,
)
from app.services.appsheet.lotes_operacionais import (
    IMAGENS_TABLE,
    TIPOS_ANOMALIA,
)
from app.services.appsheet.equipamentos_indicadores import (
    ALERTAS_PREVENTIVA_COLUMNS,
    ALERTAS_PREVENTIVA_TABLE,
    EQUIPAMENTOS_INDICADORES_COLUMNS,
    EQUIPAMENTOS_INDICADORES_TABLE,
    PECAS_ALERTAS_COLUMNS,
    PECAS_CRITICAS_ALERTAS_TABLE,
)
from app.services.appsheet.inventario_rotativo import (
    INVENTARIO_ROTATIVO_COLUMNS,
    INVENTARIO_ROTATIVO_TABLE,
)
from app.services.appsheet.reconciliacao_sap import (
    RECONCILIACAO_SAP_COLUMNS,
    RECONCILIACAO_SAP_TABLE,
    SAP_FIORI_OPERACOES_TABLE,
)
from app.services.appsheet.amb_workspace import COMMON_COLUMNS as AMB_COMMON_COLUMNS

from app.services.appsheet.checklist_normalizado import (
    CHECKLIST_NORMALIZADO_COLUMNS,
    CHECKLIST_NORMALIZADO_TABLE,
)
from app.services.appsheet.checklists_operacionais import OPERATIONAL_CHECKLIST_SPECS
from app.services.appsheet.column_types import ColumnTypeInfo, resolve_appsheet_type
from app.services.appsheet.estoque_atual import ESTOQUE_ATUAL_COLUMNS, ESTOQUE_ATUAL_TABLE
from app.services.appsheet.eventos_lote import EVENTOS_LOTE_COLUMNS, EVENTOS_LOTE_TABLE
from app.services.appsheet.homologacao_terminal import (
    HOMOLOGACAO_TERMINAL_COLUMNS,
    HOMOLOGACAO_TERMINAL_TABLE,
)
from app.services.appsheet.requisitos_amb2026_terminal import (
    REQUISITOS_AMB2026_TERMINAL_COLUMNS,
    REQUISITOS_AMB2026_TERMINAL_TABLE,
)
from app.services.appsheet.table_views import display_columns_for, is_hidden_column, references_for
from app.services.appsheet.terminal_domains import DOMAIN_ORDER, table_domain
from app.services.appsheet.transportes_terminal import (
    TRANSPORTES_TERMINAL_COLUMNS,
    TRANSPORTES_TERMINAL_TABLE,
)
from app.services.equipment_governance_service import EQUIPMENT_TABLE_HEADERS

SKIP_SCHEMA_SUFFIXES = ("_Keys",)
SKIP_SCHEMAS = {
    "ActionRequestProperties",
    "FindRequestProperties",
    "_Per_User_Settings",
}
CREATE_PREFIX = "Create_"
UPDATE_PREFIX = "Update_"
CRUD_OPERATIONS = frozenset({"Find", "Add", "Edit", "Delete"})


@dataclass(slots=True, frozen=True)
class TableColumn:
    name: str
    data_type: str
    required: bool = False
    openapi_format: str | None = None
    enum_values: tuple[str, ...] = ()
    type_info: ColumnTypeInfo | None = None

    def resolved_type(self) -> ColumnTypeInfo:
        if self.type_info is not None:
            return self.type_info
        return resolve_appsheet_type(
            column_name=self.name,
            openapi_type=self.data_type,
            openapi_format=self.openapi_format,
            enum_values=self.enum_values,
        )


@dataclass(slots=True, frozen=True)
class TableDefinition:
    name: str
    domain_id: str
    domain_label: str
    columns: tuple[TableColumn, ...]
    key_columns: tuple[str, ...]
    crud: frozenset[str]
    actions: tuple[str, ...]
    priority: int = 100

    @property
    def display_columns(self) -> tuple[str, ...]:
        names = [column.name for column in self.columns]
        return tuple(display_columns_for(self.name, names))

    @property
    def editable_columns(self) -> tuple[TableColumn, ...]:
        return tuple(
            column
            for column in self.columns
            if not is_hidden_column(column.name)
            and column.resolved_type().appsheet_type.value != "Virtual"
        )

    def column(self, name: str) -> TableColumn | None:
        for item in self.columns:
            if item.name == name:
                return item
        return None


@dataclass(slots=True)
class AppSheetManifest:
    app_title: str
    app_version: str
    tables: dict[str, TableDefinition] = field(default_factory=dict)

    def list_domains(self) -> list[tuple[str, str]]:
        seen: dict[str, str] = {}
        for table in self.tables.values():
            seen[table.domain_id] = table.domain_label
        return [(domain_id, seen[domain_id]) for domain_id, _ in DOMAIN_ORDER if domain_id in seen]

    def tables_for_domain(self, domain_id: str) -> list[TableDefinition]:
        from app.services.appsheet.data_policy import is_hidden_infrastructure_table

        tables = [
            table
            for table in self.tables.values()
            if table.domain_id == domain_id and not is_hidden_infrastructure_table(table.name)
        ]
        return sorted(tables, key=lambda item: (item.priority, item.name.lower()))

    def get_table(self, table_name: str) -> TableDefinition | None:
        return self.tables.get(table_name)

    @classmethod
    def load(cls, openapi_path: Path | None = None) -> AppSheetManifest:
        path = openapi_path or cls.default_openapi_path()
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls.from_openapi(data)

    @staticmethod
    def default_openapi_path() -> Path:
        root = Path(__file__).resolve().parents[3]
        primary = root / "docs" / "terminal-openapi-legacy.json"
        if primary.exists():
            return primary
        return root / "docs" / "terminal-openapi-legacy.json"

    @classmethod
    def from_openapi(cls, data: dict) -> AppSheetManifest:
        schemas = data.get("components", {}).get("schemas", {})
        table_columns_raw: dict[str, list[dict]] = {}
        table_keys: dict[str, list[str]] = {}

        for schema_name, schema in schemas.items():
            if schema_name in SKIP_SCHEMAS:
                continue
            if schema_name.endswith("_Keys"):
                table_name = schema_name[: -len("_Keys")]
                table_name = cls._schema_to_table_name(table_name, schemas)
                required = set(schema.get("required") or [])
                props = schema.get("properties") or {}
                table_keys[table_name] = [
                    prop_name for prop_name in props if prop_name in required or prop_name == "_Id"
                ] or list(props.keys())
                continue

            if schema_name.startswith(CREATE_PREFIX) or schema_name.startswith(UPDATE_PREFIX):
                continue

            table_name = cls._schema_to_table_name(schema_name, schemas)
            props = schema.get("properties") or {}
            if not props:
                continue
            required = set(schema.get("required") or [])
            columns_meta = []
            for prop_name, meta in props.items():
                columns_meta.append(
                    {
                        "name": prop_name,
                        "data_type": cls._resolve_type(meta),
                        "required": prop_name in required,
                        "openapi_format": meta.get("format"),
                        "enum_values": tuple(meta.get("enum") or ()),
                        "one_of": meta.get("oneOf"),
                    }
                )
            table_columns_raw[table_name] = columns_meta

        operations: dict[str, set[str]] = {}
        for path, methods in (data.get("paths") or {}).items():
            parts = path.strip("/").split("/")
            if len(parts) < 2:
                continue
            table_name = unquote(parts[0])
            operation = unquote(parts[1])
            operations.setdefault(table_name, set()).add(operation)

        # Mapa de refs manuais + formula triggers
        ref_map = cls._build_ref_map()

        tables: dict[str, TableDefinition] = {}
        for table_name, columns_meta in sorted(table_columns_raw.items()):
            ops = operations.get(table_name, set())
            crud = frozenset(op for op in ops if op in CRUD_OPERATIONS)
            actions = tuple(sorted(op for op in ops if op not in CRUD_OPERATIONS))
            domain_id, domain_label, priority = table_domain(table_name)
            key_columns = tuple(table_keys.get(table_name) or ("_Id",))
            columns: list[TableColumn] = []
            for meta in columns_meta:
                name = meta["name"]
                ref = ref_map.get((table_name, name)) or cls._infer_common_ref(name)
                is_ref = ref is not None or meta.get("openapi_format") == "uri-reference"
                # oneOf com integer → Number
                openapi_type = meta["data_type"]
                if meta.get("one_of") and openapi_type == "string":
                    for option in meta["one_of"] or []:
                        if option.get("type") in {"integer", "number"}:
                            openapi_type = option["type"]
                            break
                type_info = resolve_appsheet_type(
                    column_name=name,
                    openapi_type=openapi_type,
                    openapi_format=meta.get("openapi_format"),
                    enum_values=meta.get("enum_values") or (),
                    is_key=name in key_columns,
                    is_hidden=name.startswith("Related "),
                    is_ref=is_ref,
                    ref_table=ref[0] if ref else None,
                    ref_key=ref[1] if ref else None,
                )
                columns.append(
                    TableColumn(
                        name=name,
                        data_type=openapi_type,
                        required=bool(meta["required"]),
                        openapi_format=meta.get("openapi_format"),
                        enum_values=tuple(meta.get("enum_values") or ()),
                        type_info=type_info,
                    )
                )
            tables[table_name] = TableDefinition(
                name=table_name,
                domain_id=domain_id,
                domain_label=domain_label,
                columns=tuple(columns),
                key_columns=key_columns,
                crud=crud,
                actions=actions,
                priority=priority,
            )

        if "Base de Lotes" not in tables:
            base_domain_id, base_domain_label, base_priority = table_domain("Base de Lotes")
            base_columns = (
                "Row Id",
                "Lote",
                "Número NF",
                "Numero NF",
                "Material",
                "Desc.Material",
                "Peso Corrigido",
                "Peso Expedido",
                "Transporte",
                "Carregamento",
                "Placa Veículo",
                "Tipo NF",
                "Bloqueado",
                "Cliente",
                "Data NF",
            )
            tables["Base de Lotes"] = TableDefinition(
                name="Base de Lotes",
                domain_id=base_domain_id,
                domain_label=base_domain_label,
                columns=tuple(
                    TableColumn(
                        name=column,
                        data_type="number"
                        if column in {"Peso Corrigido", "Peso Expedido"}
                        else "string",
                        required=column == "Row Id",
                        type_info=resolve_appsheet_type(
                            column_name=column,
                            openapi_type="number"
                            if column in {"Peso Corrigido", "Peso Expedido"}
                            else "string",
                            is_key=column == "Row Id",
                        ),
                    )
                    for column in base_columns
                ),
                key_columns=("Row Id",),
                crud=frozenset({"Find"}),
                actions=(),
                priority=base_priority,
            )

        for programacoes_name in ("Programações",):
            if programacoes_name not in tables:
                domain_id, domain_label, priority = table_domain(programacoes_name)
                program_columns = (
                    "Chave",
                    "Data de Carregamento",
                    "DataPrevista",
                    "Data de entrega",
                    "Data e Hora de Criação",
                    "Color",
                    "Cor Execução",
                    "Status",
                    "Status Execução",
                    "Situação",
                    "Cliente",
                    "Nome Cliente",
                    "Solicitante",
                    "Material",
                    "Quantidade",
                    "Quantidade Total",
                    "Total Separado",
                    "Total Expedido",
                )
                number_columns = {
                    "Quantidade",
                    "Quantidade Total",
                    "Total Separado",
                    "Total Expedido",
                }
                color_enums = ("Red", "Yellow", "Green", "Blue", "Orange", "Gray")
                tables[programacoes_name] = TableDefinition(
                    name=programacoes_name,
                    domain_id=domain_id,
                    domain_label=domain_label,
                    columns=tuple(
                        TableColumn(
                            name=column,
                            data_type="number" if column in number_columns else "string",
                            required=column == "Chave",
                            enum_values=color_enums
                            if column in {"Color", "Cor Execução"}
                            else (),
                            type_info=resolve_appsheet_type(
                                column_name=column,
                                openapi_type="number" if column in number_columns else "string",
                                openapi_format="date"
                                if column in {"Data de Carregamento", "Data de entrega"}
                                else "date-time"
                                if column in {"DataPrevista", "Data e Hora de Criação"}
                                else None,
                                enum_values=color_enums
                                if column in {"Color", "Cor Execução"}
                                else (),
                                is_key=column == "Chave",
                                is_ref=column == "Cliente",
                                ref_table="Clientes" if column == "Cliente" else None,
                                ref_key="CLIENTE" if column == "Cliente" else None,
                                is_enum_list=column == "Cliente",
                            ),
                        )
                        for column in program_columns
                    ),
                    key_columns=("Chave",),
                    crud=frozenset({"Find", "Add", "Edit", "Delete"}),
                    actions=(),
                    priority=priority,
                )

        if "Prioridades Materiais" not in tables:
            domain_id, domain_label, priority = table_domain("Prioridades Materiais")
            material_columns = (
                "Chave",
                "Programação",
                "Material",
                "Info1",
                "Status",
                "Status Execução",
                "Status Fiscal",
                "Cor Execução",
                "Color",
                "Data Prevista",
                "Quantidade Solicitada",
                "Quantidade em estoque",
                "Quantidade Separada",
                "Quantidade Atendida",
                "Quantidade Expedida",
            )
            material_number_columns = {
                "Quantidade Solicitada",
                "Quantidade em estoque",
                "Quantidade Separada",
                "Quantidade Atendida",
                "Quantidade Expedida",
            }
            color_enums = ("Red", "Yellow", "Green", "Blue", "Orange", "Gray")
            tables["Prioridades Materiais"] = TableDefinition(
                name="Prioridades Materiais",
                domain_id=domain_id,
                domain_label=domain_label,
                columns=tuple(
                    TableColumn(
                        name=column,
                        data_type="number" if column in material_number_columns else "string",
                        required=column == "Chave",
                        enum_values=color_enums
                        if column in {"Color", "Cor Execução"}
                        else (),
                        type_info=resolve_appsheet_type(
                            column_name=column,
                            openapi_type="number"
                            if column in material_number_columns
                            else "string",
                            openapi_format="date" if column == "Data Prevista" else None,
                            enum_values=color_enums
                            if column in {"Color", "Cor Execução"}
                            else (),
                            is_key=column == "Chave",
                            is_ref=column == "Programação",
                            ref_table="Programações" if column == "Programação" else None,
                            ref_key="Chave" if column == "Programação" else None,
                        ),
                    )
                    for column in material_columns
                ),
                key_columns=("Chave",),
                crud=frozenset({"Find", "Add", "Edit", "Delete"}),
                actions=(),
                priority=priority,
            )

        if "Produtos" not in tables:
            domain_id, domain_label, priority = table_domain("Produtos")
            produto_columns = (
                "Material",
                "Descrição",
                "Cliente",
                "Aço",
                "Bitola",
                "GV",
                "NQ",
            )
            tables["Produtos"] = TableDefinition(
                name="Produtos",
                domain_id=domain_id,
                domain_label=domain_label,
                columns=tuple(
                    TableColumn(
                        name=column,
                        data_type="string",
                        required=column == "Material",
                        type_info=resolve_appsheet_type(
                            column_name=column,
                            openapi_type="string",
                            is_key=column == "Material",
                        ),
                    )
                    for column in produto_columns
                ),
                key_columns=("Material",),
                crud=frozenset({"Find", "Add", "Edit", "Delete"}),
                actions=(),
                priority=priority,
            )

        if "Clientes" not in tables:
            domain_id, domain_label, priority = table_domain("Clientes")
            cliente_columns = (
                "CNPJ",
                "CLIENTE",
                "Cidade",
                "UF",
                "Endereco",
                "Endereço",
                "CEP",
                "Status",
                "Tipo",
            )
            tables["Clientes"] = TableDefinition(
                name="Clientes",
                domain_id=domain_id,
                domain_label=domain_label,
                columns=tuple(
                    TableColumn(
                        name=column,
                        data_type="string",
                        required=column in {"CNPJ", "CLIENTE"},
                        type_info=resolve_appsheet_type(
                            column_name=column,
                            openapi_type="string",
                            is_key=column == "CNPJ",
                        ),
                    )
                    for column in cliente_columns
                ),
                key_columns=("CNPJ",),
                crud=frozenset({"Find", "Add", "Edit", "Delete"}),
                actions=(),
                priority=priority,
            )

        if "Transportadores" not in tables:
            domain_id, domain_label, priority = table_domain("Transportadores")
            transportador_columns = (
                "CNPJ26",
                "Nome",
                "Email",
                "Mun",
                "UF",
                "IE",
                "Status",
                "Tipo",
            )
            tables["Transportadores"] = TableDefinition(
                name="Transportadores",
                domain_id=domain_id,
                domain_label=domain_label,
                columns=tuple(
                    TableColumn(
                        name=column,
                        data_type="string",
                        required=column in {"CNPJ26", "Nome"},
                        type_info=resolve_appsheet_type(
                            column_name=column,
                            openapi_type="string",
                            is_key=column == "CNPJ26",
                        ),
                    )
                    for column in transportador_columns
                ),
                key_columns=("CNPJ26",),
                crud=frozenset({"Find", "Add", "Edit", "Delete"}),
                actions=(),
                priority=priority,
            )

        for localizacao_name in ("Localização", "Localizacao"):
            if localizacao_name in tables:
                continue
            domain_id, domain_label, priority = table_domain("Localização")
            localizacao_columns = (
                "Chave",
                "Localização",
                "Localizacao",
                "Endereco",
                "Area",
                "Status",
                "Observacoes",
            )
            tables[localizacao_name] = TableDefinition(
                name=localizacao_name,
                domain_id=domain_id,
                domain_label=domain_label,
                columns=tuple(
                    TableColumn(
                        name=column,
                        data_type="string",
                        required=column == "Chave",
                        type_info=resolve_appsheet_type(
                            column_name=column,
                            openapi_type="string",
                            is_key=column == "Chave",
                        ),
                    )
                    for column in localizacao_columns
                ),
                key_columns=("Chave",),
                crud=frozenset({"Find", "Add", "Edit", "Delete"}),
                actions=(),
                priority=priority,
            )

        if "Users" not in tables:
            domain_id, domain_label, priority = table_domain("Users")
            users_columns = (
                "CPF",
                "Nome",
                "Email",
                "Usuario",
                "Usuário",
                "Funcao",
                "Função",
                "Filial",
                "Celular",
                "Status",
            )
            tables["Users"] = TableDefinition(
                name="Users",
                domain_id=domain_id,
                domain_label=domain_label,
                columns=tuple(
                    TableColumn(
                        name=column,
                        data_type="string",
                        required=column == "CPF",
                        type_info=resolve_appsheet_type(
                            column_name=column,
                            openapi_type="string",
                            is_key=column == "CPF",
                        ),
                    )
                    for column in users_columns
                ),
                key_columns=("CPF",),
                crud=frozenset({"Find", "Add", "Edit", "Delete"}),
                actions=(),
                priority=priority,
            )

        if "Motoristas" not in tables:
            domain_id, domain_label, priority = table_domain("Motoristas")
            motorista_columns = (
                "CPF",
                "Nome",
                "CNH",
                "Empresa",
                "Situacao Motorista",
                "Vencimento CNH",
                "Vencimento credencial",
                "Cavalo Atual",
                "Carreta Atual",
                "Ativo",
                "Status",
            )
            tables["Motoristas"] = TableDefinition(
                name="Motoristas",
                domain_id=domain_id,
                domain_label=domain_label,
                columns=tuple(
                    TableColumn(
                        name=column,
                        data_type="string",
                        required=column == "CPF",
                        enum_values=("Ativo", "Inativo") if column == "Ativo" else (),
                        type_info=resolve_appsheet_type(
                            column_name=column,
                            openapi_type="string",
                            enum_values=("Ativo", "Inativo")
                            if column == "Ativo"
                            else (),
                            is_key=column == "CPF",
                        ),
                    )
                    for column in motorista_columns
                ),
                key_columns=("CPF",),
                crud=frozenset({"Find", "Add", "Edit", "Delete"}),
                actions=(),
                priority=priority,
            )
        else:
            # Garante colunas usadas pelos templates de input.
            motoristas = tables["Motoristas"]
            existing = {column.name for column in motoristas.columns}
            extra = [
                column
                for column in (
                    "Empresa",
                    "Situacao Motorista",
                    "Vencimento CNH",
                    "Vencimento credencial",
                    "Status",
                )
                if column not in existing
            ]
            if extra:
                tables["Motoristas"] = TableDefinition(
                    name=motoristas.name,
                    domain_id=motoristas.domain_id,
                    domain_label=motoristas.domain_label,
                    columns=tuple(
                        list(motoristas.columns)
                        + [
                            TableColumn(
                                name=column,
                                data_type="string",
                                type_info=resolve_appsheet_type(
                                    column_name=column,
                                    openapi_type="string",
                                ),
                            )
                            for column in extra
                        ]
                    ),
                    key_columns=motoristas.key_columns,
                    crud=motoristas.crud,
                    actions=motoristas.actions,
                    priority=motoristas.priority,
                )

        virtual_domain_id, virtual_domain_label, virtual_priority = table_domain(ESTOQUE_ATUAL_TABLE)
        tables[ESTOQUE_ATUAL_TABLE] = TableDefinition(
            name=ESTOQUE_ATUAL_TABLE,
            domain_id=virtual_domain_id,
            domain_label=virtual_domain_label,
            columns=tuple(
                TableColumn(
                    name=column,
                    data_type="number"
                    if column in {"Peso Atual", "Peso Recebido", "Peso Expedido"}
                    else "string",
                    required=column == "Lote",
                    type_info=resolve_appsheet_type(
                        column_name=column,
                        openapi_type="number"
                        if column in {"Peso Atual", "Peso Recebido", "Peso Expedido"}
                        else "string",
                        is_key=column == "Lote",
                    ),
                )
                for column in ESTOQUE_ATUAL_COLUMNS
            ),
            key_columns=("Lote",),
            crud=frozenset(),
            actions=(),
            priority=virtual_priority,
        )

        event_domain_id, event_domain_label, event_priority = table_domain(EVENTOS_LOTE_TABLE)
        tables[EVENTOS_LOTE_TABLE] = TableDefinition(
            name=EVENTOS_LOTE_TABLE,
            domain_id=event_domain_id,
            domain_label=event_domain_label,
            columns=tuple(
                TableColumn(
                    name=column,
                    data_type="number" if column == "Peso" else "string",
                    required=column == "EventoId",
                    enum_values=TIPOS_ANOMALIA if column == "TipoAnomalia" else (),
                    type_info=resolve_appsheet_type(
                        column_name=column,
                        openapi_type="number" if column == "Peso" else "string",
                        openapi_format="date-time"
                        if column in {"Data Evento", "DataResolucao"}
                        else None,
                        enum_values=TIPOS_ANOMALIA if column == "TipoAnomalia" else (),
                        is_key=column == "EventoId",
                        is_ref=column == "SapRef",
                        ref_table="Lotes Operacionais" if column == "SapRef" else None,
                        ref_key="Lote" if column == "SapRef" else None,
                    ),
                )
                for column in EVENTOS_LOTE_COLUMNS
            ),
            key_columns=("EventoId",),
            crud=frozenset({"Find", "Add", "Edit", "Delete"}),
            actions=(),
            priority=event_priority,
        )

        transport_domain_id, transport_domain_label, transport_priority = table_domain(
            TRANSPORTES_TERMINAL_TABLE
        )
        tables[TRANSPORTES_TERMINAL_TABLE] = TableDefinition(
            name=TRANSPORTES_TERMINAL_TABLE,
            domain_id=transport_domain_id,
            domain_label=transport_domain_label,
            columns=tuple(
                TableColumn(
                    name=column,
                    data_type="integer"
                    if column in {"Qtd Lotes", "Qtd NFs", "Qtd Saidas"}
                    else "number"
                    if column in {"Peso", "Volumes"}
                    else "string",
                    required=column == "TransporteId",
                    type_info=resolve_appsheet_type(
                        column_name=column,
                        openapi_type="integer"
                        if column in {"Qtd Lotes", "Qtd NFs", "Qtd Saidas"}
                        else "number"
                        if column in {"Peso", "Volumes"}
                        else "string",
                        is_key=column == "TransporteId",
                        is_ref=cls._infer_common_ref(column) is not None,
                        ref_table=(
                            cls._infer_common_ref(column)[0]
                            if cls._infer_common_ref(column)
                            else None
                        ),
                        ref_key=(
                            cls._infer_common_ref(column)[1]
                            if cls._infer_common_ref(column)
                            else None
                        ),
                    ),
                )
                for column in TRANSPORTES_TERMINAL_COLUMNS
            ),
            key_columns=("TransporteId",),
            crud=frozenset(),
            actions=(),
            priority=transport_priority,
        )

        virtual_specs = (
            (
                CHECKLIST_NORMALIZADO_TABLE,
                CHECKLIST_NORMALIZADO_COLUMNS,
                "ChecklistId",
                {"ChecklistId": "string"},
            ),
            (
                HOMOLOGACAO_TERMINAL_TABLE,
                HOMOLOGACAO_TERMINAL_COLUMNS,
                "ItemId",
                {"ItemId": "string"},
            ),
            (
                REQUISITOS_AMB2026_TERMINAL_TABLE,
                REQUISITOS_AMB2026_TERMINAL_COLUMNS,
                "RequisitoId",
                {"RequisitoId": "string"},
            ),
            (
                MATERIAIS_EM_TRANSITO_TABLE,
                MATERIAIS_EM_TRANSITO_COLUMNS,
                "TransporteId",
                {"TransporteId": "string", "Qtd NFs": "number"},
            ),
            (
                INVENTARIO_ROTATIVO_TABLE,
                INVENTARIO_ROTATIVO_COLUMNS,
                "RegistroId",
                {"RegistroId": "string", "PesoSistema": "number", "PesoContado": "number", "DivergenciaKg": "number"},
            ),
            (
                RECONCILIACAO_SAP_TABLE,
                RECONCILIACAO_SAP_COLUMNS,
                "RegistroId",
                {"RegistroId": "string"},
            ),
            (
                SAP_FIORI_OPERACOES_TABLE,
                AMB_COMMON_COLUMNS,
                "RegistroId",
                {"RegistroId": "string"},
            ),
            (
                EQUIPAMENTOS_INDICADORES_TABLE,
                EQUIPAMENTOS_INDICADORES_COLUMNS,
                "EquipamentoId",
                {"EquipamentoId": "string"},
            ),
            (
                ALERTAS_PREVENTIVA_TABLE,
                ALERTAS_PREVENTIVA_COLUMNS,
                "RegistroId",
                {"RegistroId": "string"},
            ),
            (
                PECAS_CRITICAS_ALERTAS_TABLE,
                PECAS_ALERTAS_COLUMNS,
                "RegistroId",
                {"RegistroId": "string"},
            ),
            *(
                (
                    spec.table_name,
                    spec.columns,
                    spec.key_column,
                    {spec.key_column: "string"},
                )
                for spec in AMB_SHELL_SPECS
            ),
        )
        for table_name, columns, key_column, type_overrides in virtual_specs:
            domain_id, domain_label, priority = table_domain(table_name)
            tables[table_name] = TableDefinition(
                name=table_name,
                domain_id=domain_id,
                domain_label=domain_label,
                columns=tuple(
                    TableColumn(
                        name=column,
                        data_type=type_overrides.get(column, "string"),
                        required=column == key_column,
                        type_info=resolve_appsheet_type(
                            column_name=column,
                            openapi_type=type_overrides.get(column, "string"),
                            is_key=column == key_column,
                            is_ref=cls._infer_common_ref(column) is not None,
                            ref_table=(
                                cls._infer_common_ref(column)[0]
                                if cls._infer_common_ref(column)
                                else None
                            ),
                            ref_key=(
                                cls._infer_common_ref(column)[1]
                                if cls._infer_common_ref(column)
                                else None
                            ),
                        ),
                    )
                    for column in columns
                ),
                key_columns=(key_column,),
                crud=frozenset(),
                actions=(),
                priority=priority,
            )

        for table_name, headers in EQUIPMENT_TABLE_HEADERS.items():
            if table_name in tables:
                continue
            domain_id, domain_label, priority = table_domain(table_name)
            key_column = cls._equipment_key_column(table_name, headers)
            tables[table_name] = TableDefinition(
                name=table_name,
                domain_id=domain_id,
                domain_label=domain_label,
            columns=tuple(
                TableColumn(
                    name=column,
                    data_type=cls._equipment_column_type(column),
                    required=column == key_column,
                    enum_values=cls._equipment_enum_values(table_name, column),
                    type_info=resolve_appsheet_type(
                        column_name=column,
                        openapi_type=cls._equipment_column_type(column),
                        enum_values=cls._equipment_enum_values(table_name, column),
                        is_key=column == key_column,
                        is_ref=cls._equipment_ref(column, table_name) is not None,
                        ref_table=(
                            cls._equipment_ref(column, table_name)[0]
                            if cls._equipment_ref(column, table_name)
                            else None
                        ),
                        ref_key=(
                            cls._equipment_ref(column, table_name)[1]
                            if cls._equipment_ref(column, table_name)
                            else None
                        ),
                        ),
                    )
                    for column in headers
                ),
                key_columns=(key_column,),
                crud=frozenset({"Find", "Add", "Edit", "Delete"}),
                actions=(),
                priority=priority,
            )

        for spec in OPERATIONAL_CHECKLIST_SPECS:
            if spec.table_name in tables:
                continue
            domain_id, domain_label, priority = table_domain(spec.table_name)
            tables[spec.table_name] = TableDefinition(
                name=spec.table_name,
                domain_id=domain_id,
                domain_label=domain_label,
                columns=tuple(
                    TableColumn(
                        name=column,
                        data_type=cls._operational_checklist_column_type(column),
                        required=column == spec.key_column,
                        enum_values=cls._operational_checklist_enum_values(column),
                        type_info=resolve_appsheet_type(
                            column_name=column,
                            openapi_type=cls._operational_checklist_column_type(column),
                            enum_values=cls._operational_checklist_enum_values(column),
                            is_key=column == spec.key_column,
                            is_ref=cls._operational_checklist_ref(column) is not None,
                            ref_table=(
                                cls._operational_checklist_ref(column)[0]
                                if cls._operational_checklist_ref(column)
                                else None
                            ),
                            ref_key=(
                                cls._operational_checklist_ref(column)[1]
                                if cls._operational_checklist_ref(column)
                                else None
                            ),
                        ),
                    )
                    for column in spec.headers
                ),
                key_columns=(spec.key_column,),
                crud=CRUD_OPERATIONS,
                actions=(),
                priority=priority,
            )

        canonical_refs = {
            ("Agendamentos", "TransporteId"): ("Transportes", "TransporteId"),
            ("Agendamentos", "JanelaId"): ("Janelas", "JanelaId"),
            ("Agendamentos", "ResponsavelAgendamentoId"): ("Users", "CPF"),
            ("AgendamentoEventos", "AgendamentoId"): ("Agendamentos", "AgendamentoId"),
            ("AgendamentoEventos", "TransporteId"): ("Transportes", "TransporteId"),
            ("AgendamentoEventos", "ResponsavelId"): ("Users", "CPF"),
            ("Transportes", "Transportadora"): ("Transportadores", "CNPJ26"),
            ("Transportes", "OperadorId"): (OPERADORES_ATIVOS_TABLE, "OperadorId"),
            ("Transportes", "ConferenteId"): ("Users", "CPF"),
            ("Transportes", "ResponsavelId"): ("Users", "CPF"),
            ("Transportes", "Destino"): ("Clientes", "CNPJ"),
            ("Transportes", "MotoristaId"): ("Motoristas", "CPF"),
            ("Transportes", "MotoristaAtualId"): ("Motoristas", "CPF"),
            ("Transportes", "VeiculoCavaloId"): ("Veiculos", "VeiculoId"),
            ("Transportes", "VeiculoCavaloAtualId"): ("Veiculos", "VeiculoId"),
            ("Transportes", "VeiculoCarreta1Id"): ("Veiculos", "VeiculoId"),
            ("Transportes", "VeiculoCarreta1AtualId"): ("Veiculos", "VeiculoId"),
            ("Transportes", "VeiculoCarreta2Id"): ("Veiculos", "VeiculoId"),
            ("Transportes", "VeiculoCarreta2AtualId"): ("Veiculos", "VeiculoId"),
            ("TransporteMotoristas", "TransporteId"): ("Transportes", "TransporteId"),
            ("TransporteMotoristas", "MotoristaId"): ("Motoristas", "CPF"),
            ("TransporteMotoristas", "ResponsavelId"): ("Users", "CPF"),
            ("TransporteVeiculos", "TransporteId"): ("Transportes", "TransporteId"),
            ("TransporteVeiculos", "VeiculoId"): ("Veiculos", "VeiculoId"),
            ("TransporteVeiculos", "ResponsavelId"): ("Users", "CPF"),
            ("Notas Fiscais Transporte", "TransporteId"): ("Transportes", "TransporteId"),
            ("Base de Lotes", "Numero NF"): ("Notas Fiscais Transporte", "Numero"),
            ("Base de Lotes", "Número NF"): ("Notas Fiscais Transporte", "Numero"),
            ("Lotes Operacionais", "NotaFiscalAtualId"): ("Notas Fiscais", "NotaFiscalId"),
            ("Notas Fiscais do Lote", "LoteId"): ("Lotes Operacionais", "LoteId"),
            ("Notas Fiscais do Lote", "NotaFiscalId"): ("Notas Fiscais", "NotaFiscalId"),
            ("Transportes do Lote", "LoteId"): ("Lotes Operacionais", "LoteId"),
            ("Transportes do Lote", "Lote"): ("Lotes Operacionais", "Lote"),
            ("Transportes do Lote", "TransporteId"): ("Transportes", "TransporteId"),
            ("Imagens", "EventoId"): ("Eventos do Lote", "EventoId"),
            ("Imagens", "SapRef"): ("Lotes Operacionais", "Lote"),
            ("Imagens", "LoteId"): ("Lotes Operacionais", "LoteId"),
            ("Eventos do Lote", "SapRef"): ("Lotes Operacionais", "Lote"),
            ("Fotos Transporte", "TransporteId"): ("Transportes", "TransporteId"),
            ("Fotos Transporte", "UsuarioId"): ("Users", "CPF"),
            ("Veiculos", "TransportadoraId"): ("Transportadores", "CNPJ26"),
        }
        for table_name, headers in CANONICAL_TABLE_HEADERS.items():
            domain_id, domain_label, priority = table_domain(table_name)
            key_column = headers[0]
            tables[table_name] = TableDefinition(
                name=table_name,
                domain_id=domain_id,
                domain_label=domain_label,
                columns=tuple(
                    TableColumn(
                        name=column,
                        data_type="number" if column in {
                            "Peso", "PesoPrevisto", "Volumes", "TaraKg", "PBTKg",
                            "CapacidadeKg", "ValorProdutos", "ValorFrete", "ValorSeguro",
                            "ValorDesconto", "ValorIPI", "ValorICMS", "ValorTotal",
                            "PesoLiquido", "PesoBruto", "PesoAtual", "PesoRecebido",
                            "PesoExpedido",
                        } else "datetime" if column in {
                            "DataPrevista", "DataHora", "DataAgendada",
                            "InicioPrevisto", "FimPrevisto", "InicioVigencia",
                            "FimVigencia", "BloqueadoEm", "DesbloqueadoEm",
                            "DataVinculo", "DataResolucao",
                        } else "string",
                        required=column == key_column,
                        enum_values=cls._canonical_enum_values(table_name, column),
                        type_info=resolve_appsheet_type(
                            column_name=column,
                            openapi_type="number" if column in {
                                "Peso", "PesoPrevisto", "Volumes", "TaraKg", "PBTKg",
                                "CapacidadeKg", "ValorProdutos", "ValorFrete", "ValorSeguro",
                                "ValorDesconto", "ValorIPI", "ValorICMS", "ValorTotal",
                                "PesoLiquido", "PesoBruto", "PesoAtual", "PesoRecebido",
                                "PesoExpedido",
                            } else "string",
                            openapi_format="date-time"
                            if column in {
                                "DataPrevista", "DataHora", "DataAgendada",
                                "InicioPrevisto", "FimPrevisto", "InicioVigencia",
                                "FimVigencia", "BloqueadoEm", "DesbloqueadoEm",
                                "DataVinculo", "DataResolucao",
                            }
                            else None,
                            enum_values=cls._canonical_enum_values(table_name, column),
                            is_key=column == key_column,
                            is_hidden=column in {
                                "OrigemLegado", "IdLegado", "XMLConteudo", "ItensJSON",
                                "CriadoPor", "AtualizadoPor",
                            } or (table_name == "Lotes Operacionais" and column == "Transportes"),
                            is_ref=(table_name, column) in canonical_refs,
                            ref_table=canonical_refs.get((table_name, column), (None, None))[0],
                            ref_key=canonical_refs.get((table_name, column), (None, None))[1],
                            is_enum_list=(
                                (table_name == "Transportes" and column == "Destino")
                            ),
                        ),
                    )
                    for column in headers
                ),
                key_columns=(key_column,),
                crud=frozenset({"Find", "Add", "Edit", "Delete"}),
                actions=(),
                priority=priority,
            )

        domain_id, domain_label, priority = table_domain(OPERADORES_ATIVOS_TABLE)
        tables[OPERADORES_ATIVOS_TABLE] = TableDefinition(
            name=OPERADORES_ATIVOS_TABLE,
            domain_id=domain_id,
            domain_label=domain_label,
            columns=tuple(
                TableColumn(
                    name=column,
                    data_type="string",
                    required=column == "OperadorId",
                    type_info=resolve_appsheet_type(
                        column_name=column,
                        openapi_type="string",
                        is_key=column == "OperadorId",
                    ),
                )
                for column in OPERADORES_ATIVOS_COLUMNS
            ),
            key_columns=("OperadorId",),
            crud=frozenset(),
            actions=(),
            priority=priority,
        )

        from app.services.appsheet.data_policy import is_active_terminal_table

        tables = {
            table_name: table
            for table_name, table in tables.items()
            if is_active_terminal_table(table_name)
        }

        info = data.get("info") or {}
        return cls(
            app_title=info.get("title", "Expedire Terminal"),
            app_version=info.get("version", ""),
            tables=tables,
        )

    @staticmethod
    def _build_ref_map() -> dict[tuple[str, str], tuple[str, str]]:
        mapping: dict[tuple[str, str], tuple[str, str]] = {}
        for table_name in {
            "Agendamentos",
            "Programações",
            "Motoristas",
            "Cavalos",
            "Base de Lotes",
            "Eventos do Lote",
        }:
            for reference in references_for(table_name):
                if reference.reverse:
                    continue
                mapping[(table_name, reference.source_column)] = (
                    reference.target_table,
                    reference.target_column,
                )
        # Autofill / AppDef refs adicionais
        extras = {
            ("Agendamentos", "Motorista"): ("Motoristas", "CPF"),
            ("Agendamentos", "Carreta 1"): ("Veiculos", "VeiculoId"),
            ("Agendamentos", "Cavalo"): ("Veiculos", "VeiculoId"),
            ("Agendamentos", "Programação"): ("Programações", "Chave"),
            ("Programações", "Solicitante"): ("Users", "Nome"),
            ("Programações", "Cliente"): ("Clientes", "CLIENTE"),
            ("Base de Lotes", "Numero NF"): ("Notas Fiscais Transporte", "Numero"),
            ("Base de Lotes", "Número NF"): ("Notas Fiscais Transporte", "Numero"),
            ("Lotes Operacionais", "NotaFiscalAtualId"): ("Notas Fiscais", "NotaFiscalId"),
            ("Notas Fiscais do Lote", "LoteId"): ("Lotes Operacionais", "LoteId"),
            ("Notas Fiscais do Lote", "NotaFiscalId"): ("Notas Fiscais", "NotaFiscalId"),
            ("Transportes do Lote", "LoteId"): ("Lotes Operacionais", "LoteId"),
            ("Transportes do Lote", "Lote"): ("Lotes Operacionais", "Lote"),
            ("Transportes do Lote", "TransporteId"): ("Transportes", "TransporteId"),
            ("Imagens", "EventoId"): ("Eventos do Lote", "EventoId"),
            ("Imagens", "SapRef"): ("Lotes Operacionais", "Lote"),
            ("Eventos do Lote", "SapRef"): ("Lotes Operacionais", "Lote"),
        }
        mapping.update(extras)
        return mapping

    @staticmethod
    def _resolve_type(meta: dict) -> str:
        if "type" in meta:
            return str(meta["type"])
        ref = meta.get("$ref", "")
        if ref:
            return ref.split("/")[-1]
        return "string"

    @staticmethod
    def _infer_common_ref(column_name: str) -> tuple[str, str] | None:
        normalized = column_name.strip().casefold()
        if normalized in {"motorista", "motoristaid", "motoristaatualid"}:
            return "Motoristas", "CPF"
        if normalized in {"cavalo", "veiculocavaloid", "veiculocavaloatualid"}:
            return "Veiculos", "VeiculoId"
        if normalized in {
            "carreta",
            "carreta 1",
            "carreta 2",
            "veiculocarreta1id",
            "veiculocarreta2id",
            "veiculocarreta1atualid",
            "veiculocarreta2atualid",
        }:
            return "Veiculos", "VeiculoId"
        if normalized in {"transportadora", "transportadoraid"}:
            return "Transportadores", "CNPJ26"
        if normalized in {"cliente", "destino"}:
            return "Clientes", "CNPJ"
        if normalized in {
            "operador",
            "operadorid",
            "conferente",
            "conferenteid",
            "responsavel",
            "responsável",
            "responsavelid",
        }:
            return "Users", "CPF"
        return None

    @staticmethod
    def _equipment_key_column(table_name: str, headers: list[str]) -> str:
        key_by_table = {
            "Equipamentos": "EquipamentoId",
            "Manutencoes": "ManutencaoId",
            "Homologacoes": "HomologacaoId",
            "Inspecoes": "InspecaoId",
            "Checklists Empilhadeiras": "ChecklistId",
            "Pecas Criticas": "PecaId",
            "Documentos": "DocumentoId",
            "Movimentacoes": "MovimentacaoId",
            "Listas": "Categoria",
        }
        return key_by_table.get(table_name) or headers[0]

    @staticmethod
    def _equipment_column_type(column_name: str) -> str:
        if column_name in {"Ano", "PrazoEntregaDias"}:
            return "integer"
        if column_name in {
            "CapacidadeKg",
            "HorimetroAtual",
            "Horimetro",
            "Custo",
            "EstoqueAtual",
            "EstoqueMinimo",
            "PontoReposicao",
        }:
            return "number"
        if column_name in {
            "DataHora",
            "DataCadastro",
            "DataAbertura",
            "DataConclusao",
        }:
            return "datetime"
        if column_name in {
            "DataCadastro",
            "UltimaInspecao",
            "ProximaPreventiva",
            "DataSubmissao",
            "DataAprovacao",
            "Validade",
            "DataInspecao",
            "PrazoAcao",
            "UltimaConferencia",
            "ValidadeCertificacao",
            "DataEmissao",
            "DataValidade",
        }:
            return "date"
        if column_name in {"Arquivo", "Evidencia", "PDFArquivo"} or column_name.endswith("Arquivo"):
            return "string"
        return "string"

    @staticmethod
    def _equipment_ref(column_name: str, table_name: str) -> tuple[str, str] | None:
        if column_name == "EquipamentoId" and table_name != "Equipamentos":
            return "Equipamentos", "EquipamentoId"
        if column_name in {"Responsavel", "Operador"}:
            return "Users", "CPF"
        return None

    @staticmethod
    def _canonical_enum_values(table_name: str, column_name: str) -> tuple[str, ...]:
        if (
            (table_name in {"Transportes", "Agendamentos"} and column_name == "TipoOperacao")
            or (table_name == "Transportes do Lote" and column_name == "TipoOperacao")
        ):
            return ("Descarga", "Carregamento")
        if column_name == "TipoAnomalia" and table_name in {
            IMAGENS_TABLE,
            "Eventos do Lote",
        }:
            return TIPOS_ANOMALIA
        if table_name == "Lotes Operacionais" and column_name == "StatusFiscal":
            return ("AG", "RE")
        if table_name == "Lotes Operacionais" and column_name == "StatusOperacional":
            return ("OK", "NOK", "Expedido", "SAP", "Em transito", "Recebido")
        return ()

    @staticmethod
    def _equipment_enum_values(table_name: str, column_name: str) -> tuple[str, ...]:
        if table_name == "Checklists Empilhadeiras" and column_name.startswith("Item"):
            return ("S", "N", "P", "NA")
        if column_name == "ResultadoGeral":
            return ("Aprovado", "Reprovado", "Parcial", "Interditado")
        if column_name == "EstadoDecisao":
            return ("Submetido", "Aprovado", "Aprovado com restricao", "Reprovado")
        if column_name == "Criticidade":
            return ("Baixa", "Media", "Alta")
        return ()

    @staticmethod
    def _operational_checklist_column_type(column_name: str) -> str:
        if column_name == "DataHora":
            return "datetime"
        return "string"

    @staticmethod
    def _operational_checklist_enum_values(column_name: str) -> tuple[str, ...]:
        if column_name.startswith("Item"):
            return ("S", "N", "P", "NA")
        if column_name == "ResultadoGeral":
            return ("Aprovado", "Reprovado", "Parcial", "Interditado")
        if column_name == "FotosObrigatorias":
            return ("Sim", "Nao", "Nao se aplica")
        if column_name == "Status":
            return ("Aberto", "Concluido", "Arquivado")
        return ()

    @staticmethod
    def _operational_checklist_ref(column_name: str) -> tuple[str, str] | None:
        if column_name == "TransporteId":
            return "Transportes", "TransporteId"
        if column_name == "Responsavel":
            return "Users", "CPF"
        if column_name == "Motorista":
            return "Motoristas", "CPF"
        if column_name == "Transportadora":
            return "Transportadores", "CNPJ26"
        return None

    @staticmethod
    def _schema_to_table_name(schema_name: str, schemas: dict) -> str:
        if schema_name in schemas and schema_name not in SKIP_SCHEMAS:
            title = schemas[schema_name].get("title")
            if title and not title.endswith(" Keys") and "Request" not in title:
                return title
        decoded = schema_name.replace("_", " ")
        return re.sub(r"\s+", " ", decoded).strip()


@lru_cache(maxsize=1)
def get_manifest() -> AppSheetManifest:
    return AppSheetManifest.load()
