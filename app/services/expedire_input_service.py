"""Modelos e importacao de inputs iniciais do Expedire."""

from __future__ import annotations

import shutil
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from app.services.appsheet.canonical_operations import (
    JANELAS_COLUMNS,
    JANELAS_TABLE,
    TRANSPORTE_MOTORISTAS_COLUMNS,
    TRANSPORTE_MOTORISTAS_TABLE,
    TRANSPORTE_VEICULOS_COLUMNS,
    TRANSPORTE_VEICULOS_TABLE,
    TRANSPORTES_COLUMNS,
    TRANSPORTES_TABLE,
)
from app.services.appsheet.eventos_lote import EVENTOS_LOTE_COLUMNS, EVENTOS_LOTE_TABLE
from app.services.appsheet.lotes_operacionais import (
    ANOMALIA_IMAGENS_COLUMNS,
    IMAGENS_TABLE,
    LOTES_OPERACIONAIS_COLUMNS,
    LOTES_OPERACIONAIS_TABLE,
    LOTES_TRANSPORTES_COLUMNS,
    LOTES_TRANSPORTES_TABLE,
    build_evento_resolve_from_resolucao,
    build_lote_patches_from_eventos,
    build_lote_unlock_from_resolucao,
    imagem_resolucao_date,
    merge_lote_with_event_patch,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_DIR = PROJECT_ROOT / "app" / "resources" / "templates" / "inputs"

_AUDIT_COLUMNS = frozenset(
    {"CriadoEm", "AtualizadoEm", "CriadoPor", "AtualizadoPor", "OrigemLegado", "IdLegado"}
)

# Campos de auditoria sao preenchidos na importacao; nao entram no modelo.
_LOTE_INPUT_COLUMNS = tuple(
    column
    for column in LOTES_OPERACIONAIS_COLUMNS
    if column not in {"CriadoEm", "AtualizadoEm"}
)
_TRANSPORTES_INPUT_COLUMNS = tuple(
    column for column in TRANSPORTES_COLUMNS if column not in _AUDIT_COLUMNS
)
_JANELAS_INPUT_COLUMNS = tuple(
    column
    for column in JANELAS_COLUMNS
    if column
    not in _AUDIT_COLUMNS
    | {"BloqueadoPor", "BloqueadoEm", "DesbloqueadoPor", "DesbloqueadoEm"}
)
_TRANSPORTE_MOTORISTAS_INPUT_COLUMNS = tuple(
    column for column in TRANSPORTE_MOTORISTAS_COLUMNS if column not in _AUDIT_COLUMNS
)
_TRANSPORTE_VEICULOS_INPUT_COLUMNS = tuple(
    column for column in TRANSPORTE_VEICULOS_COLUMNS if column not in _AUDIT_COLUMNS
)
_LOTES_TRANSPORTES_INPUT_COLUMNS = tuple(LOTES_TRANSPORTES_COLUMNS)
_IMAGENS_INPUT_COLUMNS = tuple(ANOMALIA_IMAGENS_COLUMNS)


class ExpedireInputError(ValueError):
    pass


@dataclass(frozen=True)
class InputSheetSpec:
    sheet_name: str
    target_table: str
    required: tuple[str, ...]
    columns: tuple[str, ...]


@dataclass(frozen=True)
class InputTemplateSpec:
    template_id: str
    label: str
    tag: str
    description: str
    file_name: str
    sheets: tuple[InputSheetSpec, ...]

    @property
    def path(self) -> Path:
        return TEMPLATE_DIR / self.file_name


INPUT_SPECS: tuple[InputTemplateSpec, ...] = (
    InputTemplateSpec(
        template_id="cadastros_base",
        label="Cadastros base",
        tag="Cadastros",
        description="Clientes, transportadores e localizacoes usadas pelas operacoes.",
        file_name="expedire_input_cadastros_base.xlsx",
        sheets=(
            InputSheetSpec(
                "Clientes",
                "Clientes",
                ("CNPJ", "CLIENTE"),
                ("CNPJ", "CLIENTE", "Cidade", "UF", "Endereco", "CEP", "Status", "Tipo"),
            ),
            InputSheetSpec(
                "Transportadores",
                "Transportadores",
                ("CNPJ26", "Nome"),
                ("CNPJ26", "Nome", "Email", "Mun", "UF", "IE", "Status", "Tipo"),
            ),
            InputSheetSpec(
                "Localizacoes",
                "Localização",
                ("Chave", "Localização"),
                ("Chave", "Localização", "Endereco", "Area", "Status", "Observacoes"),
            ),
        ),
    ),
    InputTemplateSpec(
        template_id="produtos",
        label="Produtos",
        tag="Cadastros",
        description="Cadastro de materiais/produtos usado para preencher descricao em Prioridades Materiais.",
        file_name="expedire_input_produtos.xlsx",
        sheets=(
            InputSheetSpec(
                "Produtos",
                "Produtos",
                ("Material", "Descrição"),
                (
                    "Material",
                    "Descrição",
                    "Cliente",
                    "Aço",
                    "Bitola",
                    "GV",
                    "NQ",
                ),
            ),
        ),
    ),
    InputTemplateSpec(
        template_id="frota_condutores",
        label="Frota e condutores",
        tag="Cadastros",
        description="Motoristas, veiculos, cavalos/carretas consolidados e documentos basicos.",
        file_name="expedire_input_frota_condutores.xlsx",
        sheets=(
            InputSheetSpec(
                "Motoristas",
                "Motoristas",
                ("CPF", "Nome"),
                (
                    "CPF",
                    "Nome",
                    "CNH",
                    "Empresa",
                    "Situacao Motorista",
                    "Vencimento CNH",
                    "Vencimento credencial",
                    "Status",
                ),
            ),
            InputSheetSpec(
                "Veiculos",
                "Veiculos",
                ("VeiculoId", "Placa"),
                (
                    "VeiculoId",
                    "TipoVeiculo",
                    "Placa",
                    "Renavam",
                    "Chassi",
                    "Marca",
                    "Modelo",
                    "TaraKg",
                    "PBTKg",
                    "TransportadoraId",
                    "Status",
                    "Observacoes",
                ),
            ),
        ),
    ),
    InputTemplateSpec(
        template_id="operacao_transportes",
        label="Operacao de transportes",
        tag="Operacao",
        description=(
            "Agenda inicial de transportes, janelas e vinculos de motoristas/veiculos."
        ),
        file_name="expedire_input_operacao_transportes.xlsx",
        sheets=(
            InputSheetSpec(
                TRANSPORTES_TABLE,
                TRANSPORTES_TABLE,
                ("TransporteId", "TipoOperacao"),
                _TRANSPORTES_INPUT_COLUMNS,
            ),
            InputSheetSpec(
                JANELAS_TABLE,
                JANELAS_TABLE,
                ("JanelaId", "TipoOperacao", "DataHora"),
                _JANELAS_INPUT_COLUMNS,
            ),
            InputSheetSpec(
                TRANSPORTE_MOTORISTAS_TABLE,
                TRANSPORTE_MOTORISTAS_TABLE,
                ("TransporteId", "MotoristaId"),
                _TRANSPORTE_MOTORISTAS_INPUT_COLUMNS,
            ),
            InputSheetSpec(
                TRANSPORTE_VEICULOS_TABLE,
                TRANSPORTE_VEICULOS_TABLE,
                ("TransporteId", "VeiculoId"),
                _TRANSPORTE_VEICULOS_INPUT_COLUMNS,
            ),
        ),
    ),
    InputTemplateSpec(
        template_id="fiscal_lotes",
        label="Fiscal e lotes",
        tag="Operacao",
        description=(
            "Notas fiscais, lotes operacionais, vinculos M:N (NF e transportes) "
            "e eventos do lote."
        ),
        file_name="expedire_input_fiscal_lotes.xlsx",
        sheets=(
            InputSheetSpec(
                "Notas Fiscais",
                "Notas Fiscais",
                ("NotaFiscalId", "NF"),
                (
                    "NotaFiscalId",
                    "NF",
                    "Serie",
                    "ChaveAcesso",
                    "TipoNota",
                    "NaturezaOperacao",
                    "Origem",
                    "DataEmissao",
                    "DataRecepcao",
                    "EmitenteCNPJ",
                    "EmitenteNome",
                    "Cliente",
                    "NomeCliente",
                    "TransporteId",
                    "XMLStatus",
                    "StatusFiscal",
                    "StatusOperacional",
                ),
            ),
            InputSheetSpec(
                "Lotes Operacionais",
                "Lotes Operacionais",
                ("Lote",),
                _LOTE_INPUT_COLUMNS,
            ),
            InputSheetSpec(
                "Notas Fiscais do Lote",
                "Notas Fiscais do Lote",
                ("LoteId", "NotaFiscalId"),
                (
                    "LoteNotaFiscalId",
                    "NotaFiscalId",
                    "LoteId",
                ),
            ),
            InputSheetSpec(
                LOTES_TRANSPORTES_TABLE,
                LOTES_TRANSPORTES_TABLE,
                ("LoteId", "TransporteId"),
                _LOTES_TRANSPORTES_INPUT_COLUMNS,
            ),
            InputSheetSpec(
                EVENTOS_LOTE_TABLE,
                EVENTOS_LOTE_TABLE,
                ("EventoId", "Lote", "Tipo Evento", "Data Evento"),
                EVENTOS_LOTE_COLUMNS,
            ),
        ),
    ),
    InputTemplateSpec(
        template_id="governanca_operadores",
        label="Governanca e operadores",
        tag="Governanca",
        description="Operadores, equipamentos e controles essenciais de governanca.",
        file_name="expedire_input_governanca_operadores.xlsx",
        sheets=(
            InputSheetSpec(
                "Users",
                "Users",
                ("CPF", "Nome"),
                ("CPF", "Nome", "Email", "Usuario", "Funcao", "Filial", "Celular", "Status"),
            ),
            InputSheetSpec(
                "Operadores Ativos",
                "Operadores Ativos",
                ("OperadorId", "Nome"),
                (
                    "OperadorId",
                    "Nome",
                    "CPF",
                    "Email",
                    "Celular",
                    "Funcao",
                    "VencimentoCNH",
                    "Ativo",
                ),
            ),
            InputSheetSpec(
                "Equipamentos",
                "Equipamentos",
                ("EquipamentoId", "Descricao"),
                (
                    "EquipamentoId",
                    "Tipo",
                    "Descricao",
                    "Fabricante",
                    "Modelo",
                    "Serie",
                    "Status",
                    "Responsavel",
                    "Observacoes",
                ),
            ),
        ),
    ),
    InputTemplateSpec(
        template_id="imagens_anomalia",
        label="Imagens de anomalia",
        tag="Operacao",
        description=(
            "Evidencias fotograficas ja registradas: informe o caminho/diretorio "
            "do arquivo na coluna Imagem e o EventoId do Eventos do Lote. "
            "Preencha DataResolucao para desbloquear o lote em Lotes Operacionais "
            "(StatusOperacional=OK) e resolver o evento."
        ),
        file_name="expedire_input_imagens_anomalia.xlsx",
        sheets=(
            InputSheetSpec(
                IMAGENS_TABLE,
                IMAGENS_TABLE,
                ("Imagem", "Lote"),
                _IMAGENS_INPUT_COLUMNS,
            ),
        ),
    ),
)


class ExpedireInputService:
    def __init__(self, terminal_service: Any):
        self.terminal_service = terminal_service

    def list_specs(self) -> list[InputTemplateSpec]:
        return list(INPUT_SPECS)

    def get_spec(self, template_id: str) -> InputTemplateSpec:
        for spec in INPUT_SPECS:
            if spec.template_id == template_id:
                return spec
        raise ExpedireInputError("Modelo de input nao encontrado.")

    def template_path(self, template_id: str) -> Path:
        spec = self.get_spec(template_id)
        if not spec.path.exists():
            raise ExpedireInputError(
                f"Modelo nao encontrado em {spec.path}. Gere os modelos novamente."
            )
        return spec.path

    def copy_template(self, template_id: str, destination: str | Path) -> Path:
        source = self.template_path(template_id)
        target = Path(destination)
        if target.is_dir():
            target = target / source.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        return target

    def import_workbook(self, template_id: str, workbook_path: str | Path) -> dict[str, Any]:
        spec = self.get_spec(template_id)
        path = Path(workbook_path)
        if not path.exists():
            raise ExpedireInputError("Arquivo de input nao encontrado.")
        workbook = load_workbook(path, data_only=True)
        prepared_by_table: dict[str, list[dict[str, Any]]] = {}
        errors: list[str] = []
        for sheet_spec in spec.sheets:
            sheet_name = self._resolve_sheet_name(workbook.sheetnames, sheet_spec.sheet_name)
            if sheet_name is None:
                errors.append(f"Aba ausente: {sheet_spec.sheet_name}")
                continue
            rows = self._rows_from_sheet(workbook[sheet_name], sheet_spec)
            prepared_by_table[sheet_spec.target_table] = [
                self._stamp_row(row) for row in rows
            ]
        if errors:
            raise ExpedireInputError("; ".join(errors))

        # Lotes Operacionais e a fonte operacional; Base de Lotes foi descontinuada.
        imported: dict[str, int] = {}
        for table_name, prepared in prepared_by_table.items():
            if prepared:
                self._add_input_rows(table_name, prepared)
            imported[table_name] = len(prepared)

        unlocked = self._unlock_lotes_from_imagens(
            prepared_by_table.get(IMAGENS_TABLE) or []
        )
        updated_lotes = self._apply_lote_updates_from_eventos(
            prepared_by_table.get(EVENTOS_LOTE_TABLE) or []
        )
        self._refresh_estoque_atual()
        return {
            "template_id": spec.template_id,
            "label": spec.label,
            "imported": imported,
            "unlocked_lotes": unlocked,
            "updated_lotes_from_eventos": updated_lotes,
            "total_rows": sum(imported.values()),
        }

    def _add_input_rows(self, table_name: str, rows: list[dict[str, Any]]) -> None:
        """Persiste linhas de input sem regras de liberacao operacional ao vivo.

        Planilhas historicas ja trazem Status=Liberado e Destino operacional;
        o fluxo normal de add_rows exigiria checklists e reescreveria Destino
        de descarga.
        """
        terminal = self.terminal_service
        if table_name == "Transportes":
            rows = [self._normalize_transport_for_input(row) for row in rows]
        prepare = getattr(terminal, "prepare_new_row", None)
        prepared = (
            [prepare(table_name, row) for row in rows]
            if callable(prepare)
            else [dict(row) for row in rows]
        )
        cache = getattr(terminal, "cache", None)
        if cache is not None and hasattr(cache, "upsert_rows"):
            cache.upsert_rows(table_name, prepared)
            clear = getattr(terminal, "_clear_lookup_caches", None)
            if callable(clear):
                clear()
            return
        terminal.add_rows(table_name, rows)

    @staticmethod
    def _normalize_transport_for_input(row: dict[str, Any]) -> dict[str, Any]:
        updated = dict(row)
        legacy_current_fields = {
            "MotoristaId": "MotoristaAtualId",
            "VeiculoCavaloId": "VeiculoCavaloAtualId",
            "VeiculoCarreta1Id": "VeiculoCarreta1AtualId",
            "VeiculoCarreta2Id": "VeiculoCarreta2AtualId",
        }
        for legacy, current in legacy_current_fields.items():
            if updated.get(legacy) and not updated.get(current):
                updated[current] = updated.get(legacy)
        return updated

    def _apply_lote_updates_from_eventos(self, events: list[dict[str, Any]]) -> int:
        """Atualiza datas e UltimoEvento em Lotes Operacionais a partir dos eventos."""
        patches = build_lote_patches_from_eventos(events)
        if not patches:
            return 0

        lots = self._load_lotes_operacionais_index()
        if not lots:
            return 0

        updates: list[dict[str, Any]] = []
        for lote_key, patch in patches.items():
            current = lots.get(lote_key.casefold())
            if current is None:
                continue
            merged = merge_lote_with_event_patch(current, patch)
            if merged is not None:
                updates.append(merged)

        if not updates:
            return 0

        edit = getattr(self.terminal_service, "edit_rows", None)
        cache = getattr(self.terminal_service, "cache", None)
        chunk_size = 500
        for offset in range(0, len(updates), chunk_size):
            chunk = updates[offset : offset + chunk_size]
            if callable(edit):
                edit(LOTES_OPERACIONAIS_TABLE, chunk)
            elif cache is not None and hasattr(cache, "upsert_rows"):
                cache.upsert_rows(LOTES_OPERACIONAIS_TABLE, chunk)
            else:
                add = getattr(self.terminal_service, "add_rows", None)
                if callable(add):
                    add(LOTES_OPERACIONAIS_TABLE, chunk)
        return len(updates)

    def _load_lotes_operacionais_index(self) -> dict[str, dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        cache = getattr(self.terminal_service, "cache", None)
        if cache is not None and hasattr(cache, "list_rows"):
            try:
                rows = cache.list_rows(LOTES_OPERACIONAIS_TABLE, limit=None) or []
            except Exception:
                rows = []
        if not rows:
            try:
                rows = (
                    self.terminal_service.fetch_rows(
                        LOTES_OPERACIONAIS_TABLE, limit=None
                    )
                    or []
                )
            except Exception:
                return {}
        indexed: dict[str, dict[str, Any]] = {}
        for row in rows:
            for key in (
                str(row.get("Lote") or "").strip(),
                str(row.get("LoteId") or "").strip(),
                str(row.get("SapRefAtual") or "").strip(),
            ):
                if key:
                    indexed[key.casefold()] = row
        return indexed

    def _unlock_lotes_from_imagens(self, rows: list[dict[str, Any]]) -> int:
        """Desbloqueia Lotes Operacionais quando DataResolucao vem preenchida no input."""
        unlocked = 0
        for row in rows:
            data_resolucao = imagem_resolucao_date(row)
            if not data_resolucao:
                continue
            lote_key = str(
                row.get("Lote") or row.get("LoteId") or row.get("SapRef") or ""
            ).strip()
            if lote_key and self._unlock_lote_operacional(lote_key, data_resolucao):
                unlocked += 1
            self._resolve_evento_for_imagem(row, data_resolucao)
        return unlocked

    def _unlock_lote_operacional(self, lote_key: str, data_resolucao: str) -> bool:
        lot = self._find_lote_operacional(lote_key)
        payload = build_lote_unlock_from_resolucao(
            lot or {},
            data_resolucao=data_resolucao,
        )
        if payload is None or lot is None:
            return False
        edit = getattr(self.terminal_service, "edit_rows", None)
        if not callable(edit):
            return False
        edit(LOTES_OPERACIONAIS_TABLE, [payload])
        return True

    def _resolve_evento_for_imagem(
        self,
        row: dict[str, Any],
        data_resolucao: str,
    ) -> None:
        event = None
        evento_id = str(row.get("EventoId") or "").strip()
        if evento_id:
            event = self._find_table_row(
                EVENTOS_LOTE_TABLE, "EventoId", evento_id
            )
        if event is None:
            lote_key = str(
                row.get("Lote") or row.get("LoteId") or row.get("SapRef") or ""
            ).strip()
            if lote_key:
                event = self._find_open_anomaly_event(lote_key)
        payload = build_evento_resolve_from_resolucao(
            event or {},
            data_resolucao=data_resolucao,
        )
        if payload is None or event is None:
            return
        edit = getattr(self.terminal_service, "edit_rows", None)
        if callable(edit):
            edit(EVENTOS_LOTE_TABLE, [payload])

    def _find_lote_operacional(self, lote_key: str) -> dict[str, Any] | None:
        needle = str(lote_key or "").strip().casefold()
        if not needle:
            return None
        try:
            rows = self.terminal_service.fetch_rows(
                LOTES_OPERACIONAIS_TABLE, limit=None
            ) or []
        except Exception:
            return None
        for row in rows:
            candidates = (
                str(row.get("Lote") or "").strip(),
                str(row.get("LoteId") or "").strip(),
                str(row.get("SapRefAtual") or "").strip(),
            )
            if any(value.casefold() == needle for value in candidates if value):
                return dict(row)
        return None

    def _find_table_row(
        self,
        table_name: str,
        column: str,
        value: str,
    ) -> dict[str, Any] | None:
        needle = str(value or "").strip()
        if not needle:
            return None
        try:
            rows = self.terminal_service.fetch_rows(table_name, limit=None) or []
        except Exception:
            return None
        for row in rows:
            if str(row.get(column) or "").strip() == needle:
                return dict(row)
        return None

    def _find_open_anomaly_event(self, lote_key: str) -> dict[str, Any] | None:
        needle = str(lote_key or "").strip().casefold()
        if not needle:
            return None
        try:
            rows = self.terminal_service.fetch_rows(EVENTOS_LOTE_TABLE, limit=None) or []
        except Exception:
            return None
        for row in rows:
            lote = str(row.get("Lote") or row.get("LoteId") or "").strip().casefold()
            if lote != needle:
                continue
            tipo = str(row.get("Tipo Evento") or row.get("TipoEvento") or "").casefold()
            if not (tipo.startswith("anom") or tipo.startswith("avar")):
                continue
            status = str(row.get("Status") or "").strip().casefold()
            if status in {
                "resolvida",
                "resolvido",
                "fechada",
                "fechado",
                "cancelada",
                "cancelado",
            }:
                continue
            return dict(row)
        return None

    def _refresh_estoque_atual(self) -> None:
        # Nao forcar rebuild completo: Estoque Atual projeta sob demanda a partir
        # de Lotes Operacionais. Um replace_table de dezenas de milhares de linhas
        # trava o processo apos inputs grandes.
        try:
            clear = getattr(self.terminal_service, "_clear_lookup_caches", None)
            if callable(clear):
                clear()
            cache = getattr(self.terminal_service, "cache", None)
            if cache is not None and hasattr(cache, "mark_error"):
                # Invalida snapshot virtual antigo sem rewrite massivo.
                try:
                    cache.mark_error("Estoque Atual", "stale_after_input")
                except Exception:
                    pass
        except Exception:
            return

    def _rows_from_sheet(self, sheet, spec: InputSheetSpec) -> list[dict[str, Any]]:
        headers = [
            self._clean_header(sheet.cell(row=1, column=column).value)
            for column in range(1, sheet.max_column + 1)
        ]
        header_map = {
            header: index + 1
            for index, header in enumerate(headers)
            if header
        }
        missing = [column for column in spec.required if column not in header_map]
        if missing:
            raise ExpedireInputError(
                f"Aba {spec.sheet_name}: colunas obrigatorias ausentes: {', '.join(missing)}"
            )
        rows: list[dict[str, Any]] = []
        for row_index in range(2, sheet.max_row + 1):
            payload: dict[str, Any] = {}
            for column in spec.columns:
                col_index = header_map.get(column)
                if not col_index:
                    continue
                value = sheet.cell(row=row_index, column=col_index).value
                payload[column] = self._clean_value(value)
            if not any(value not in (None, "") for value in payload.values()):
                continue
            if any(not str(payload.get(column) or "").strip() for column in spec.required):
                raise ExpedireInputError(
                    f"Aba {spec.sheet_name}: linha {row_index} sem campo obrigatorio."
                )
            rows.append(payload)
        return rows

    @staticmethod
    def _stamp_row(row: dict[str, Any]) -> dict[str, Any]:
        updated = dict(row)
        now = datetime.now(UTC).astimezone().isoformat(timespec="seconds")
        updated.setdefault("Origem", "Input Expedire")
        updated.setdefault("CriadoEm", now)
        updated["AtualizadoEm"] = now
        lote = str(updated.get("Lote") or "").strip()
        if lote:
            updated.setdefault("LoteId", lote)
            updated.setdefault("SapRefAtual", lote)
            updated.setdefault("SapRef", lote)
        if "StatusFiscal" in updated or "StatusOperacional" in updated:
            from app.services.appsheet.fiscal_status import (
                coerce_status_fiscal_ag_re,
                legacy_status_fiscal_to_operacional,
            )

            raw_fiscal = updated.get("StatusFiscal")
            legacy_operacional = legacy_status_fiscal_to_operacional(raw_fiscal)
            if legacy_operacional and not str(updated.get("StatusOperacional") or "").strip():
                updated["StatusOperacional"] = legacy_operacional
            if "StatusFiscal" in updated:
                coerced = coerce_status_fiscal_ag_re(
                    raw_fiscal,
                    fallback=updated.get("TipoEstoque") or updated.get("TipoNota"),
                )
                updated["StatusFiscal"] = coerced
        lote_id = str(updated.get("LoteId") or lote or "").strip()
        nf = str(updated.get("NF") or updated.get("NFAtual") or "").strip()
        if (lote or lote_id) and nf and not str(updated.get("LoteNotaFiscalId") or "").strip():
            from app.services.appsheet.lotes_operacionais import make_lote_nota_fiscal_id

            updated["LoteNotaFiscalId"] = make_lote_nota_fiscal_id(lote or lote_id, nf)
        if (
            lote_id
            and str(updated.get("NotaFiscalId") or "").strip()
            and not str(updated.get("LoteNotaFiscalId") or "").strip()
        ):
            from app.services.appsheet.lotes_operacionais import make_lote_nota_fiscal_id

            updated["LoteNotaFiscalId"] = make_lote_nota_fiscal_id(
                lote_id, updated.get("NotaFiscalId")
            )

        chave = "".join(char for char in str(updated.get("ChaveAcesso") or "") if char.isdigit())
        if len(chave) == 44:
            updated["ChaveAcesso"] = chave
            if not str(updated.get("NotaFiscalId") or "").strip():
                updated["NotaFiscalId"] = chave

        transporte_id = str(updated.get("TransporteId") or "").strip()
        if lote_id and transporte_id and not str(updated.get("LoteTransporteId") or "").strip():
            from app.services.appsheet.lotes_operacionais import make_lote_transporte_id

            updated["LoteTransporteId"] = make_lote_transporte_id(lote_id, transporte_id)
            updated.setdefault("TipoVinculo", "Alocacao")
            updated.setdefault("DataVinculo", now)

        motorista_id = str(updated.get("MotoristaId") or "").strip()
        if transporte_id and motorista_id:
            updated.setdefault(
                "TransporteMotoristaId",
                f"{transporte_id}|{motorista_id}",
            )
            updated.setdefault("DocumentoMotorista", motorista_id)
            updated.setdefault("Status", "Atual")
            updated.setdefault("TipoVinculo", "Operacional")
            updated.setdefault("InicioVigencia", now)

        veiculo_id = str(updated.get("VeiculoId") or "").strip()
        if transporte_id and veiculo_id:
            posicao = str(updated.get("Posicao") or "").strip() or "Cavalo"
            updated.setdefault("Posicao", posicao)
            updated.setdefault(
                "TransporteVeiculoId",
                f"{transporte_id}|{veiculo_id}|{posicao}",
            )
            updated.setdefault("Status", "Atual")
            updated.setdefault("InicioVigencia", now)

        imagem = str(updated.get("Imagem") or "").strip()
        if imagem:
            updated["Imagem"] = imagem
            if not str(updated.get("TipoEvento") or "").strip() and str(
                updated.get("TipoAnomalia") or ""
            ).strip():
                updated["TipoEvento"] = "Anomalia"
        return updated

    @staticmethod
    def _resolve_sheet_name(sheetnames: list[str], expected: str) -> str | None:
        if expected in sheetnames:
            return expected
        # Modelos antigos usavam o singular nesta aba.
        aliases = {
            "Transportes do Lote": ("Transporte do Lote",),
        }
        for alias in aliases.get(expected, ()):
            if alias in sheetnames:
                return alias
        return None

    @staticmethod
    def _clean_header(value: Any) -> str:
        text = str(value or "").strip()
        return unicodedata.normalize("NFC", text)

    @staticmethod
    def _clean_value(value: Any) -> Any:
        if value is None:
            return ""
        if isinstance(value, datetime):
            return value.isoformat(sep=" ", timespec="seconds")
        return value
