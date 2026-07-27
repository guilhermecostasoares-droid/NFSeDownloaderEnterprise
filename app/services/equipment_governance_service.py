from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

FORKLIFT_CHECKLIST_ITEMS = (
    "O operador esta habilitado a operar o equipamento?",
    "O operador possui identificacao da funcao no cracha?",
    "Os farois dianteiros estao funcionando normalmente?",
    "O stop de freio esta funcionando normalmente?",
    "O operador esta portando os EPIs necessarios a execucao de suas atividades?",
    "O funcionario esta orientado sobre como usar e cuidar devidamente dos EPIs?",
    "O sinal sonoro (buzina) esta funcionando normalmente?",
    "O giroflex esta funcionando?",
    "A empilhadeira possui re sonora e esta funcionando normalmente?",
    "Os pneus estao em boas condicoes para a realizacao das atividades?",
    "O sistema de alimentacao apresenta aspecto ou odor de vazamento de gas?",
    "O sistema de abastecimento apresenta aspecto ou odor de vazamento de combustivel?",
    "O sistema hidraulico apresenta algum aspecto que indique vazamento de oleo?",
    "O sistema de frenagem apresenta algum problema no momento da inspecao?",
    "O sistema de refrigeracao do motor apresenta nivel de agua normal?",
    "O equipamento possui suporte para calcos de parada parcial ou total?",
    "A empilhadeira possui extintor com carga plena e recarga valida?",
    "A empilhadeira esta com os retrovisores em boas condicoes de uso?",
    "O cinto de seguranca esta em boas condicoes de uso e e utilizado?",
    "Torre de elevacao, correntes, pistons e garfos estao em boas condicoes?",
    "Possui equipamentos para isolamento e sinalizacao de area?",
    "Os equipamentos atendem em quantidades e tipos as necessidades?",
    "Os equipamentos estao em bom estado de conservacao?",
    "Possui placa de manutencao de equipamento?",
    "A carga carregada esta dentro da capacidade da empilhadeira?",
    "Empilhadeira possui combustivel/gas para operar com tempo habil e seguranca?",
    "A empilhadeira esta em condicoes de operar normalmente?",
)

FORKLIFT_CHECKLIST_RESPONSE_COLUMNS = tuple(
    f"Item{index:02d}" for index in range(1, len(FORKLIFT_CHECKLIST_ITEMS) + 1)
)

# Itens que, se = N, interditam o equipamento e abrem OS (modelo AMB REQ-35).
FORKLIFT_CRITICAL_ITEMS: tuple[int, ...] = (1, 5, 10, 14, 17, 19, 20, 27)

APPROVED_HOMOLOGATION_STATES = frozenset(
    {
        "aprovado",
        "aprovado com restricao",
        "aprovado com restrição",
    }
)


EQUIPMENT_HEADERS = [
    "EquipamentoId",
    "Tipo",
    "Codigo",
    "Descricao",
    "Fabricante",
    "Modelo",
    "Serie",
    "Ano",
    "CapacidadeKg",
    "CentroCusto",
    "LocalizacaoAtual",
    "Responsavel",
    "Status",
    "Criticidade",
    "HorimetroAtual",
    "DataCadastro",
    "UltimaInspecao",
    "ProximaPreventiva",
    "Observacoes",
]

EQUIPMENT_TABLE_HEADERS = {
    "Equipamentos": EQUIPMENT_HEADERS,
    "Manutencoes": [
        "ManutencaoId",
        "EquipamentoId",
        "TipoManutencao",
        "DataAbertura",
        "DataConclusao",
        "Horimetro",
        "Fornecedor",
        "Responsavel",
        "Status",
        "Custo",
        "DescricaoServico",
        "ProximaAcao",
    ],
    "Homologacoes": [
        "HomologacaoId",
        "EquipamentoId",
        "DataSubmissao",
        "EstadoDecisao",
        "Responsavel",
        "Parecer",
        "Evidencia",
        "DataAprovacao",
        "Validade",
        "GatilhoRehomologacao",
        "Status",
    ],
    "Inspecoes": [
        "InspecaoId",
        "EquipamentoId",
        "DataInspecao",
        "Operador",
        "Horimetro",
        "ChecklistOk",
        "Status",
        "NaoConformidades",
        "AcaoRecomendada",
        "PrazoAcao",
    ],
    "Checklists Empilhadeiras": [
        "ChecklistId",
        "EquipamentoId",
        "DataHora",
        "Filial",
        "Operador",
        "Horimetro",
        "Responsavel",
        "ResultadoGeral",
        *FORKLIFT_CHECKLIST_RESPONSE_COLUMNS,
        "Observacoes",
        "PDFArquivo",
    ],
    "Pecas Criticas": [
        "PecaId",
        "EquipamentoId",
        "CodigoPeca",
        "Descricao",
        "Criticidade",
        "EstoqueAtual",
        "EstoqueMinimo",
        "PontoReposicao",
        "Fornecedor",
        "PrazoEntregaDias",
        "Responsavel",
        "UltimaConferencia",
        "Status",
    ],
    "Documentos": [
        "DocumentoId",
        "EquipamentoId",
        "TipoDocumento",
        "Descricao",
        "Arquivo",
        "DataEmissao",
        "DataValidade",
        "Status",
    ],
    "Movimentacoes": [
        "MovimentacaoId",
        "EquipamentoId",
        "DataHora",
        "Origem",
        "Destino",
        "Operador",
        "Motivo",
        "Status",
        "Observacoes",
    ],
    "Listas": ["Categoria", "Valor"],
}

EQUIPMENT_SHEET_TABLES = {
    table_name: {"sheet_name": table_name} for table_name in EQUIPMENT_TABLE_HEADERS
}


@dataclass(slots=True)
class EquipmentRecord:
    equipment_id: str
    equipment_type: str
    code: str
    description: str
    manufacturer: str
    model: str
    serial: str
    year: str
    capacity_kg: str
    cost_center: str
    current_location: str
    responsible: str
    status: str
    criticality: str
    hourmeter: str
    registration_date: str
    last_inspection: str
    next_preventive: str
    notes: str

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> EquipmentRecord:
        return cls(
            equipment_id=str(row.get("EquipamentoId") or "").strip(),
            equipment_type=str(row.get("Tipo") or "").strip(),
            code=str(row.get("Codigo") or "").strip(),
            description=str(row.get("Descricao") or "").strip(),
            manufacturer=str(row.get("Fabricante") or "").strip(),
            model=str(row.get("Modelo") or "").strip(),
            serial=str(row.get("Serie") or "").strip(),
            year=str(row.get("Ano") or "").strip(),
            capacity_kg=str(row.get("CapacidadeKg") or "").strip(),
            cost_center=str(row.get("CentroCusto") or "").strip(),
            current_location=str(row.get("LocalizacaoAtual") or "").strip(),
            responsible=str(row.get("Responsavel") or "").strip(),
            status=str(row.get("Status") or "").strip(),
            criticality=str(row.get("Criticidade") or "").strip(),
            hourmeter=str(row.get("HorimetroAtual") or "").strip(),
            registration_date=str(row.get("DataCadastro") or "").strip(),
            last_inspection=str(row.get("UltimaInspecao") or "").strip(),
            next_preventive=str(row.get("ProximaPreventiva") or "").strip(),
            notes=str(row.get("Observacoes") or "").strip(),
        )

    def to_row(self) -> dict[str, Any]:
        return {
            "EquipamentoId": self.equipment_id,
            "Tipo": self.equipment_type,
            "Codigo": self.code,
            "Descricao": self.description,
            "Fabricante": self.manufacturer,
            "Modelo": self.model,
            "Serie": self.serial,
            "Ano": self.year,
            "CapacidadeKg": self.capacity_kg,
            "CentroCusto": self.cost_center,
            "LocalizacaoAtual": self.current_location,
            "Responsavel": self.responsible,
            "Status": self.status,
            "Criticidade": self.criticality,
            "HorimetroAtual": self.hourmeter,
            "DataCadastro": self.registration_date,
            "UltimaInspecao": self.last_inspection,
            "ProximaPreventiva": self.next_preventive,
            "Observacoes": self.notes,
        }


class EquipmentGovernanceService:
    def __init__(
        self,
        config: dict[str, Any],
        audit_service: Any | None = None,
        database: Any | None = None,
        cache: Any | None = None,
    ):
        self.config = config
        self.audit_service = audit_service
        if cache is not None:
            self.cache = cache
        elif database is not None:
            from app.repositories.appsheet_cache_repository import AppSheetCacheRepository

            self.cache = AppSheetCacheRepository(database)
        else:
            self.cache = None

    def is_configured(self) -> bool:
        return self.cache is not None

    def list_equipments(
        self,
        term: str = "",
        *,
        status: str = "",
        equipment_type: str = "",
        criticality: str = "",
    ) -> list[EquipmentRecord]:
        if not any(
            str(value or "").strip()
            for value in (term, status, equipment_type, criticality)
        ):
            return []
        rows = self.find_rows("Equipamentos")
        records = [EquipmentRecord.from_row(row) for row in rows if row.get("EquipamentoId") or row.get("Codigo")]
        term_norm = term.strip().lower()
        status_norm = status.strip().casefold()
        type_norm = equipment_type.strip().casefold()
        criticality_norm = criticality.strip().casefold()
        filtered = []
        for record in records:
            if status_norm and record.status.strip().casefold() != status_norm:
                continue
            if type_norm and record.equipment_type.strip().casefold() != type_norm:
                continue
            if criticality_norm and record.criticality.strip().casefold() != criticality_norm:
                continue
            if term_norm and term_norm not in " ".join(
                [
                    record.equipment_id,
                    record.equipment_type,
                    record.code,
                    record.description,
                    record.manufacturer,
                    record.model,
                    record.serial,
                    record.current_location,
                    record.responsible,
                    record.status,
                    record.criticality,
                ]
            ).lower():
                continue
            filtered.append(record)
        return filtered

    def create_equipment(self, values: dict[str, Any]) -> EquipmentRecord:
        normalized = self.normalize_values(values)
        if not normalized.get("EquipamentoId"):
            normalized["EquipamentoId"] = self._new_equipment_id(normalized.get("Tipo"))
        if not normalized.get("DataCadastro"):
            normalized["DataCadastro"] = date.today().isoformat()
        # Novo ativo so opera apos homologacao GA AM (REQ-11/12).
        if str(normalized.get("Status") or "").strip().casefold() == "ativo":
            normalized["Status"] = "Inativo"
        self._validate(normalized)
        existing = self._find_by_code(normalized["Codigo"])
        if existing:
            raise ValueError("Ja existe um equipamento com este codigo.")
        row = self._ordered_row(normalized)
        self.add_rows("Equipamentos", [row])
        record = EquipmentRecord.from_row(row)
        self._audit(
            "create",
            "Equipamentos",
            record.equipment_id,
            after=record.to_row(),
        )
        return record

    def update_equipment(self, equipment_id: str, values: dict[str, Any]) -> EquipmentRecord:
        current = self.get_equipment(equipment_id)
        if current is None:
            raise ValueError("Equipamento nao encontrado.")
        normalized = self.normalize_values(values)
        normalized["EquipamentoId"] = equipment_id
        if not normalized.get("DataCadastro"):
            normalized["DataCadastro"] = current.registration_date
        self._validate(normalized)
        self._assert_can_operate(normalized)
        duplicate = self._find_by_code(normalized["Codigo"])
        if duplicate and duplicate.equipment_id != equipment_id:
            raise ValueError("Ja existe outro equipamento com este codigo.")
        row = self._ordered_row(normalized)
        self.edit_rows("Equipamentos", [row])
        record = EquipmentRecord.from_row(row)
        self._audit(
            "update",
            "Equipamentos",
            equipment_id,
            before=current.to_row(),
            after=record.to_row(),
        )
        return record

    def delete_equipment(self, equipment_id: str) -> None:
        current = self.get_equipment(equipment_id)
        if current is None:
            raise ValueError("Equipamento nao encontrado.")
        self.delete_rows("Equipamentos", [{"EquipamentoId": equipment_id}])
        self._audit(
            "delete",
            "Equipamentos",
            equipment_id,
            before=current.to_row(),
        )

    def get_equipment(self, equipment_id: str) -> EquipmentRecord | None:
        needle = str(equipment_id or "").strip()
        for row in self.find_rows("Equipamentos"):
            if not row.get("EquipamentoId") and not row.get("Codigo"):
                continue
            record = EquipmentRecord.from_row(row)
            if record.equipment_id == needle:
                return record
        return None

    def find_rows(self, table_name: str) -> list[dict[str, Any]]:
        self._validate_table_name(table_name)
        if self.cache is None:
            return []
        return self.cache.list_rows(table_name, limit=None)

    def find_related_rows(self, table_name: str, equipment_id: str) -> list[dict[str, Any]]:
        if table_name not in {
            "Manutencoes",
            "Homologacoes",
            "Inspecoes",
            "Checklists Empilhadeiras",
            "Pecas Criticas",
            "Documentos",
            "Movimentacoes",
        }:
            raise ValueError("Tabela não vinculada ao cadastro do equipamento.")
        finder = getattr(self.cache, "find_rows_by_values", None)
        if callable(finder):
            rows = finder(table_name, ("EquipamentoId",), [equipment_id], limit=500, match="exact") or []
            return [
                r
                for r in rows
                if str(r.get("EquipamentoId") or "").strip() == str(equipment_id).strip()
            ]
        return [
            row
            for row in self.find_rows(table_name)
            if str(row.get("EquipamentoId") or "").strip() == str(equipment_id).strip()
        ]

    def add_related_row(
        self,
        table_name: str,
        equipment_id: str,
        values: dict[str, Any],
    ) -> dict[str, Any]:
        headers = EQUIPMENT_TABLE_HEADERS.get(table_name)
        if not headers or "EquipamentoId" not in headers:
            raise ValueError("Tabela de governança inválida.")
        row = {header: str(values.get(header) or "").strip() for header in headers}
        row["EquipamentoId"] = equipment_id
        key_column = headers[0]
        if not row.get(key_column):
            row[key_column] = f"{table_name[:3].upper()}-{secrets.token_hex(4).upper()}"
        if table_name == "Checklists Empilhadeiras":
            row = self._enforce_forklift_checklist_gates(row)
        if table_name == "Homologacoes":
            self._sync_equipment_status_from_homologation(row)
        self.add_rows(table_name, [row])
        self._audit("create", table_name, row[key_column], after=row)
        return row

    def edit_related_row(self, table_name: str, values: dict[str, Any]) -> dict[str, Any]:
        headers = EQUIPMENT_TABLE_HEADERS.get(table_name)
        if not headers or "EquipamentoId" not in headers:
            raise ValueError("Tabela de governança inválida.")
        row = {header: str(values.get(header) or "").strip() for header in headers}
        key_column = headers[0]
        if not row.get(key_column) or not row.get("EquipamentoId"):
            raise ValueError("Registro vinculado sem identificação.")
        before = next(
            (
                item
                for item in self.find_related_rows(table_name, row["EquipamentoId"])
                if str(item.get(key_column) or "") == row[key_column]
            ),
            None,
        )
        if table_name == "Checklists Empilhadeiras":
            row = self._enforce_forklift_checklist_gates(row)
        if table_name == "Homologacoes":
            self._sync_equipment_status_from_homologation(row)
        self.edit_rows(table_name, [row])
        self._audit("update", table_name, row[key_column], before=before, after=row)
        return row

    def latest_homologation(self, equipment_id: str) -> dict[str, Any] | None:
        rows = self.find_related_rows("Homologacoes", equipment_id)
        if not rows:
            return None
        return rows[-1]

    def is_homologation_approved(self, equipment_id: str) -> bool:
        latest = self.latest_homologation(equipment_id)
        if latest is None:
            return False
        state = str(latest.get("EstadoDecisao") or "").strip().casefold()
        return state in APPROVED_HOMOLOGATION_STATES

    def _assert_can_operate(self, values: dict[str, str]) -> None:
        status = str(values.get("Status") or "").strip().casefold()
        if status not in {"ativo"}:
            return
        equipment_id = str(values.get("EquipamentoId") or "").strip()
        if not equipment_id:
            return
        if not self.is_homologation_approved(equipment_id):
            raise ValueError(
                "Equipamento bloqueado: nenhum dossie de homologacao com EstadoDecisao "
                "Aprovado/Aprovado com restricao. Cadastre a homologacao GA AM antes de ativar."
            )

    def _enforce_forklift_checklist_gates(self, row: dict[str, Any]) -> dict[str, Any]:
        updated = dict(row)
        failed: list[str] = []
        unanswered_critical: list[str] = []
        for index in FORKLIFT_CRITICAL_ITEMS:
            column = f"Item{index:02d}"
            answer = str(updated.get(column) or "").strip().casefold()
            if not answer:
                unanswered_critical.append(f"Item{index:02d}")
                continue
            if answer in {"n", "nao", "não", "reprovado"}:
                label = FORKLIFT_CHECKLIST_ITEMS[index - 1]
                failed.append(f"{index}. {label}")

        resultado = str(updated.get("ResultadoGeral") or "").strip().casefold()
        approving = resultado in {"aprovado", "ok"}

        if failed:
            updated["ResultadoGeral"] = "Interditado"
            equipment_id = str(updated.get("EquipamentoId") or "").strip()
            if equipment_id:
                self._interdict_equipment_and_open_os(
                    equipment_id,
                    failed_items=failed,
                    checklist_id=str(updated.get("ChecklistId") or ""),
                    operator=str(updated.get("Operador") or updated.get("Responsavel") or ""),
                )
            if approving:
                raise ValueError(
                    "Startup de empilhadeira bloqueado: itens criticos reprovados. "
                    "OS de manutencao aberta e equipamento Interditado. "
                    + "; ".join(failed[:5])
                )
            return updated

        unanswered = [
            f"Item{index:02d}"
            for index in range(1, len(FORKLIFT_CHECKLIST_ITEMS) + 1)
            if not str(updated.get(f"Item{index:02d}") or "").strip()
        ]
        if approving and (unanswered or unanswered_critical):
            raise ValueError(
                "Startup de empilhadeira bloqueado: preencha todos os itens criticos "
                "antes de aprovar. "
                f"Pendentes: {', '.join((unanswered_critical or unanswered)[:8])}."
            )
        if not updated.get("ResultadoGeral"):
            updated["ResultadoGeral"] = "Aprovado" if not unanswered else "Parcial"
        return updated

    def _interdict_equipment_and_open_os(
        self,
        equipment_id: str,
        *,
        failed_items: list[str],
        checklist_id: str,
        operator: str,
    ) -> None:
        equipment = self.get_equipment(equipment_id)
        if equipment is not None and equipment.status.casefold() != "interditado":
            updated = equipment.to_row()
            updated["Status"] = "Interditado"
            self.edit_rows("Equipamentos", [updated])

        description = (
            "OS automatica por reprovacao no checklist de startup. "
            f"Checklist={checklist_id or '-'}. "
            + "; ".join(failed_items[:6])
        )
        os_row = {
            "ManutencaoId": f"OS-{secrets.token_hex(4).upper()}",
            "EquipamentoId": equipment_id,
            "TipoManutencao": "Corretiva",
            "DataAbertura": date.today().isoformat(),
            "DataConclusao": "",
            "Horimetro": "",
            "Fornecedor": "",
            "Responsavel": operator,
            "Status": "Aberta",
            "Custo": "",
            "DescricaoServico": description[:500],
            "ProximaAcao": "Inspecionar itens criticos reprovados no startup",
        }
        self.add_rows("Manutencoes", [os_row])
        self._audit("create", "Manutencoes", os_row["ManutencaoId"], after=os_row)

    def _sync_equipment_status_from_homologation(self, row: dict[str, Any]) -> None:
        equipment_id = str(row.get("EquipamentoId") or "").strip()
        if not equipment_id:
            return
        equipment = self.get_equipment(equipment_id)
        if equipment is None:
            return
        state = str(row.get("EstadoDecisao") or "").strip().casefold()
        updated = equipment.to_row()
        if state in APPROVED_HOMOLOGATION_STATES:
            if equipment.status.casefold() == "interditado":
                # Nao reativa automaticamente; apenas permite ativacao manual posterior.
                return
            return
        if state in {"reprovado", "submetido"} and equipment.status.casefold() == "ativo":
            updated["Status"] = "Interditado"
            self.edit_rows("Equipamentos", [updated])
            self._audit(
                "update",
                "Equipamentos",
                equipment_id,
                before=equipment.to_row(),
                after=updated,
            )

    def delete_related_row(self, table_name: str, values: dict[str, Any]) -> None:
        headers = EQUIPMENT_TABLE_HEADERS.get(table_name)
        if not headers:
            raise ValueError("Tabela de governança inválida.")
        key_column = headers[0]
        key = str(values.get(key_column) or "").strip()
        if not key:
            raise ValueError("Registro vinculado sem identificação.")
        self.delete_rows(table_name, [{key_column: key}])
        self._audit("delete", table_name, key, before=values)

    def export_forklift_checklist_pdf(self, values: dict[str, Any]) -> str:
        from app.services.checklist_pdf_service import ChecklistPdfService

        equipment = self.get_equipment(str(values.get("EquipamentoId") or ""))
        equipment_row = equipment.to_row() if equipment else {}
        path = ChecklistPdfService(self.config).export_forklift_checklist(
            dict(values),
            equipment=equipment_row,
        )
        updated = dict(values)
        updated["PDFArquivo"] = path
        if values.get("ChecklistId") and values.get("EquipamentoId"):
            try:
                self.edit_related_row("Checklists Empilhadeiras", updated)
            except Exception:
                pass
        return path

    def add_rows(self, table_name: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        self._validate_table_name(table_name)
        if self.cache is None:
            raise RuntimeError("Banco nao configurado para governanca de equipamentos.")
        self.cache.upsert_rows(table_name, rows)
        return rows

    def edit_rows(self, table_name: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        self._validate_table_name(table_name)
        if self.cache is None:
            raise RuntimeError("Banco nao configurado para governanca de equipamentos.")
        self.cache.upsert_rows(table_name, rows)
        return rows

    def delete_rows(self, table_name: str, keys: list[dict[str, Any]]) -> list[dict[str, Any]]:
        self._validate_table_name(table_name)
        if self.cache is None:
            raise RuntimeError("Banco nao configurado para governanca de equipamentos.")
        self.cache.delete_rows(table_name, keys)
        return keys

    def _ensure_governance_sheet(self, table_name: str) -> None:
        self._validate_table_name(table_name)

    def _audit(
        self,
        action: str,
        entity_type: str,
        entity_id: str = "",
        before: Any = None,
        after: Any = None,
    ) -> None:
        if self.audit_service is None:
            return
        self.audit_service.log(
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            before=before,
            after=after,
            source="equipment_governance_service",
        )

    @staticmethod
    def normalize_values(values: dict[str, Any]) -> dict[str, str]:
        aliases = {
            "equipment_id": "EquipamentoId",
            "equipment_type": "Tipo",
            "code": "Codigo",
            "description": "Descricao",
            "manufacturer": "Fabricante",
            "model": "Modelo",
            "serial": "Serie",
            "year": "Ano",
            "capacity_kg": "CapacidadeKg",
            "cost_center": "CentroCusto",
            "current_location": "LocalizacaoAtual",
            "responsible": "Responsavel",
            "status": "Status",
            "criticality": "Criticidade",
            "hourmeter": "HorimetroAtual",
            "registration_date": "DataCadastro",
            "last_inspection": "UltimaInspecao",
            "next_preventive": "ProximaPreventiva",
            "notes": "Observacoes",
        }
        normalized: dict[str, str] = {}
        for header in EQUIPMENT_HEADERS:
            raw = values.get(header)
            if raw is None:
                for source, target in aliases.items():
                    if target == header and source in values:
                        raw = values.get(source)
                        break
            normalized[header] = str(raw or "").strip()
        if not normalized["Tipo"]:
            normalized["Tipo"] = "Empilhadeira"
        if not normalized["Status"]:
            normalized["Status"] = "Ativo"
        if not normalized["Criticidade"]:
            normalized["Criticidade"] = "Media"
        return normalized

    def _find_by_code(self, code: str) -> EquipmentRecord | None:
        code_norm = code.strip().lower()
        if not code_norm:
            return None
        for row in self.find_rows("Equipamentos"):
            if not row.get("EquipamentoId") and not row.get("Codigo"):
                continue
            record = EquipmentRecord.from_row(row)
            if record.code.strip().lower() == code_norm:
                return record
        return None

    @staticmethod
    def _validate(values: dict[str, str]) -> None:
        errors = []
        if not values.get("Codigo"):
            errors.append("Codigo e obrigatorio.")
        if not values.get("Descricao"):
            errors.append("Descricao e obrigatoria.")
        if values.get("Tipo") not in {"Empilhadeira", "Ponte Rolante", "Paleteira", "Carregador"}:
            errors.append("Tipo de equipamento invalido.")
        if values.get("Status") not in {"Ativo", "Inativo", "Em manutencao", "Interditado"}:
            errors.append("Status invalido.")
        if values.get("Criticidade") not in {"Baixa", "Media", "Alta"}:
            errors.append("Criticidade invalida.")
        if errors:
            raise ValueError("\n".join(errors))

    @staticmethod
    def _ordered_row(values: dict[str, str]) -> dict[str, str]:
        return {header: values.get(header, "") for header in EQUIPMENT_HEADERS}

    @staticmethod
    def _validate_table_name(table_name: str) -> None:
        if table_name not in EQUIPMENT_TABLE_HEADERS:
            raise ValueError(f"Tabela de equipamentos desconhecida: {table_name}.")

    @staticmethod
    def _new_equipment_id(equipment_type: str | None) -> str:
        prefix = "EMP" if str(equipment_type or "").lower().startswith("empilh") else "EQP"
        return f"EQP-{prefix}-{secrets.token_hex(3).upper()}"
