"""Importacao da planilha SAP (Registros / Exportacao SAPUI5) para Lotes Operacionais."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from app.services.appsheet.fiscal_status import status_fiscal_for_cliente
from app.services.appsheet.numeric_codes import normalize_numeric_code
from app.services.appsheet.eventos_lote import EVENTOS_LOTE_TABLE
from app.services.appsheet.lotes_operacionais import (
    LOTES_NOTAS_FISCAIS_TABLE,
    LOTES_OPERACIONAIS_TABLE,
    LOTES_TRANSPORTES_TABLE,
    NOTAS_FISCAIS_TABLE,
    build_lote_transporte_row,
    make_lote_nota_fiscal_id,
    make_lote_transporte_id,
)

# Colunas tipicas da exportacao SAPUI5 (Registros.xlsx).
SAP_SHEET_ALIASES: dict[str, tuple[str, ...]] = {
    "numero_nf": ("numero nf", "número nf", "nf", "notafiscal", "nota fiscal"),
    "data_nf": ("data nf", "data nota fiscal", "dataemissao"),
    "documento": ("documento",),
    "remessa": ("remessa",),
    "unidade_origem": ("unidade de origem", "unidade origem"),
    "terminal_origem": ("terminal origem",),
    "transporte": ("transporte", "numerotransporte", "numero transporte"),
    "placa": ("placa veiculo", "placa veículo", "placa"),
    "tipo_nf": ("tipo nf", "tiponf", "agre", "ag/re"),
    "bloqueado": ("bloqueado", "bloqueio"),
    "motivo_bloqueio": ("motivo bloqueio", "motivobloqueio"),
    "material": ("material", "codigo", "código"),
    "status_nf": ("status nf", "statusnf", "status nota fiscal"),
    "desc_material": ("desc.material", "desc material", "descricao material", "descrição material"),
    "lote": ("lote", "lotes"),
    "quantidade": ("quantidade", "peso", "qtd"),
    "um": ("um", "unidade"),
    "cliente": ("cliente", "cnpj"),
    "nome_cliente": ("nome cliente", "nomecliente", "cliente nome"),
    "cidade_cliente": ("cidade do cliente", "cidade cliente"),
    "data_recebimento": ("data recebimento", "datarecebimento"),
    "data_expedicao": ("data expedicao", "data expedição", "dataexpedicao"),
    "zret": ("zret",),
}

ENTRADA_EVENT_TYPES = frozenset({"entrada", "recepcao", "recepção"})


@dataclass
class SapLotesImportResult:
    path: str
    rows_read: int = 0
    lotes_added: int = 0
    lotes_updated: int = 0
    links_added: int = 0
    links_updated: int = 0
    nfs_added: int = 0
    nfs_updated: int = 0
    lote_nf_links_added: int = 0
    lote_nf_links_updated: int = 0
    transports_matched: int = 0
    skipped_without_lote: int = 0
    errors: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "rows_read": self.rows_read,
            "lotes_added": self.lotes_added,
            "lotes_updated": self.lotes_updated,
            "links_added": self.links_added,
            "links_updated": self.links_updated,
            "nfs_added": self.nfs_added,
            "nfs_updated": self.nfs_updated,
            "lote_nf_links_added": self.lote_nf_links_added,
            "lote_nf_links_updated": self.lote_nf_links_updated,
            "transports_matched": self.transports_matched,
            "skipped_without_lote": self.skipped_without_lote,
            "errors": list(self.errors),
        }


class SapLotesSpreadsheetImportError(ValueError):
    pass


class SapLotesSpreadsheetImportService:
    """Lê a planilha SAP e alimenta Lotes Operacionais + Transportes do Lote."""

    def __init__(self, terminal_service: Any):
        self.terminal_service = terminal_service

    def import_workbook(
        self,
        workbook_path: str | Path,
        *,
        transport_record: dict[str, Any] | None = None,
    ) -> SapLotesImportResult:
        path = Path(workbook_path)
        if not path.exists():
            raise SapLotesSpreadsheetImportError(f"Arquivo nao encontrado: {path}")

        parsed = self.parse_workbook(path)
        result = SapLotesImportResult(path=str(path), rows_read=len(parsed))
        if not parsed:
            raise SapLotesSpreadsheetImportError(
                "Nenhuma linha valida encontrada. Esperado cabecalho com Lote e Transporte."
            )

        entrada_by_lote = self._entrada_lote_ids()
        clientes_by_sap = self._clientes_by_armazenagem1()
        armazem_codes = self._armazem_tsgjml_codes(clientes_by_sap)
        existing_nfs_by_number = self._index_notas_fiscais_by_nf()
        existing_lotes = self._index_existing(LOTES_OPERACIONAIS_TABLE, "Lote")

        # 1) Historico: uma linha por Lote|NF em Notas Fiscais + Notas Fiscais do Lote.
        nota_rows: list[dict[str, Any]] = []
        lote_nf_rows: list[dict[str, Any]] = []
        touched_lotes: set[str] = set()
        for row in parsed:
            lote = str(row.get("lote") or "").strip()
            nf = normalize_numeric_code(row.get("numero_nf"))
            if not lote or not nf:
                continue
            touched_lotes.add(lote)
            nota_id = self._resolve_nota_fiscal_id(nf, existing_nfs_by_number)
            nota_rows.append(
                self._row_to_nota_fiscal(
                    row,
                    nota_fiscal_id=nota_id,
                    clientes_by_sap=clientes_by_sap,
                    armazem_codes=armazem_codes,
                )
            )
            lote_nf_rows.append(
                self._row_to_lote_nota(
                    row,
                    nota_fiscal_id=nota_id,
                    clientes_by_sap=clientes_by_sap,
                    armazem_codes=armazem_codes,
                )
            )

        if nota_rows:
            deduped_nfs: dict[str, dict[str, Any]] = {}
            for item in nota_rows:
                key = str(item.get("NotaFiscalId") or "").strip().casefold()
                if key:
                    deduped_nfs[key] = item
            nf_upsert = self._upsert_by_key(
                NOTAS_FISCAIS_TABLE,
                list(deduped_nfs.values()),
                key_column="NotaFiscalId",
            )
            result.nfs_added = nf_upsert["added"]
            result.nfs_updated = nf_upsert["updated"]
            # Atualiza indice com IDs recem criados/atualizados.
            for item in nf_upsert["rows"]:
                nf_key = normalize_numeric_code(item.get("NF"))
                if nf_key:
                    existing_nfs_by_number[nf_key] = item

        if lote_nf_rows:
            link_nf_upsert = self._upsert_by_key(
                LOTES_NOTAS_FISCAIS_TABLE,
                lote_nf_rows,
                key_column="LoteNotaFiscalId",
            )
            result.lote_nf_links_added = link_nf_upsert["added"]
            result.lote_nf_links_updated = link_nf_upsert["updated"]
            self._refresh_eh_atual_for_lotes(touched_lotes)

        # 2) Lotes Operacionais: permanece a linha com maior Data NF (por lote).
        newest_by_lote = self._newest_rows_by_lote(parsed)
        operational_rows: list[dict[str, Any]] = []
        for row in newest_by_lote.values():
            lote = str(row.get("lote") or "").strip()
            nf = normalize_numeric_code(row.get("numero_nf"))
            data_nf = self._format_date(row.get("data_nf"))
            current = existing_lotes.get(lote.casefold())
            if current and not self._is_newer_or_equal_nf(
                data_nf,
                current.get("DataNFAtual") or current.get("DataRecebimento"),
            ):
                # Mantem lote atual se a NF importada for mais antiga.
                continue
            nota_id = self._resolve_nota_fiscal_id(nf, existing_nfs_by_number) if nf else ""
            operational_rows.append(
                self._row_to_operational(
                    row,
                    entrada_by_lote=entrada_by_lote,
                    clientes_by_sap=clientes_by_sap,
                    armazem_codes=armazem_codes,
                    nota_fiscal_id=nota_id,
                )
            )
        if operational_rows:
            upserted = self._upsert_by_key(
                LOTES_OPERACIONAIS_TABLE,
                operational_rows,
                key_column="Lote",
            )
            result.lotes_added = upserted["added"]
            result.lotes_updated = upserted["updated"]
        result.skipped_without_lote = sum(
            1 for row in parsed if not str(row.get("lote") or "").strip()
        )

        # 3) Transportes do Lote (quando ja existe descarga com o mesmo NumeroTransporte).
        transport_index = self._discharge_transports_by_number()
        if transport_record:
            number = self._digits(
                transport_record.get("NumeroTransporte") or transport_record.get("Transporte")
            )
            if number:
                transport_index[number] = transport_record

        link_rows: list[dict[str, Any]] = []
        matched_numbers: set[str] = set()
        for row in parsed:
            lot = str(row.get("lote") or "").strip()
            number = self._digits(row.get("transporte"))
            if not lot or not number:
                continue
            transport = transport_index.get(number)
            if not transport:
                continue
            matched_numbers.add(number)
            link = self._row_to_transporte_link(row, transport)
            if link.get("LoteTransporteId"):
                link_rows.append(link)

        if link_rows:
            link_upsert = self._upsert_by_key(
                LOTES_TRANSPORTES_TABLE,
                link_rows,
                key_column="LoteTransporteId",
            )
            result.links_added = link_upsert["added"]
            result.links_updated = link_upsert["updated"]
        result.transports_matched = len(matched_numbers)
        return result

    def link_lotes_for_transport(self, transport: dict[str, Any]) -> list[dict[str, Any]]:
        """Vincula lotes ja importados (NumeroTransporteSap) a um transporte de descarga."""
        if not self._is_discharge(transport):
            return []
        number = self._digits(
            transport.get("NumeroTransporte") or transport.get("Transporte")
        )
        if not number:
            return []
        lots = self._lotes_for_transport_number(number)
        if not lots:
            return []
        now = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        transport_id = str(
            transport.get("TransporteId")
            or transport.get("NumeroTransporte")
            or transport.get("Transporte")
            or number
        ).strip()
        link_rows: list[dict[str, Any]] = []
        for lot in lots:
            lote = str(lot.get("Lote") or lot.get("LoteId") or "").strip()
            if not lote:
                continue
            link_rows.append(
                build_lote_transporte_row(
                    lote=lote,
                    transporte_id=transport_id,
                    tipo_operacao="Descarga",
                    tipo_vinculo="Recepcao SAP",
                    data_vinculo=now,
                    origem="Import SAP",
                    lote_id=lot.get("LoteId") or lote,
                )
            )
        if not link_rows:
            return []
        upserted = self._upsert_by_key(
            LOTES_TRANSPORTES_TABLE,
            link_rows,
            key_column="LoteTransporteId",
        )
        return upserted["rows"]

    def refresh_tem_entrada(self, lotes: set[str] | None = None) -> int:
        """Atualiza TemEntrada / MaterialEmTransito a partir de Eventos do Lote."""
        entrada_ids = self._entrada_lote_ids()
        try:
            rows = self.terminal_service.fetch_rows(LOTES_OPERACIONAIS_TABLE, limit=None) or []
        except Exception:
            return 0
        target = {str(item or "").strip().casefold() for item in (lotes or set()) if str(item or "").strip()}
        updates: list[dict[str, Any]] = []
        for row in rows:
            lote = str(row.get("Lote") or row.get("LoteId") or "").strip()
            if not lote:
                continue
            if target and lote.casefold() not in target and str(row.get("LoteId") or "").casefold() not in target:
                continue
            tem_entrada = lote.casefold() in entrada_ids or str(row.get("LoteId") or "").casefold() in entrada_ids
            desired_tem = "Sim" if tem_entrada else "Nao"
            desired_transito = "Nao" if tem_entrada else "Sim"
            if (
                str(row.get("TemEntrada") or "").strip() == desired_tem
                and str(row.get("MaterialEmTransito") or "").strip() == desired_transito
            ):
                continue
            merged = dict(row)
            merged["TemEntrada"] = desired_tem
            merged["MaterialEmTransito"] = desired_transito
            if not tem_entrada and not str(merged.get("StatusOperacional") or "").strip():
                merged["StatusOperacional"] = "Em transito"
            updates.append(merged)
        if updates:
            self.terminal_service.edit_rows(LOTES_OPERACIONAIS_TABLE, updates)
        return len(updates)

    @classmethod
    def parse_workbook(cls, workbook_path: str | Path) -> list[dict[str, Any]]:
        workbook = load_workbook(Path(workbook_path), data_only=True, read_only=True)
        try:
            sheet = workbook[workbook.sheetnames[0]]
            rows = list(sheet.iter_rows(values_only=True))
        finally:
            workbook.close()
        if not rows:
            return []
        header_idx, mapping = cls._find_header(rows)
        if mapping.get("lote") is None or mapping.get("transporte") is None:
            raise SapLotesSpreadsheetImportError(
                "Cabecalho invalido: planilha precisa das colunas Lote e Transporte."
            )
        # Mantem todas as linhas Lote+NF (historico). Em duplicata exata, fica a de Data NF maior.
        by_pair: dict[str, dict[str, Any]] = {}
        for raw in rows[header_idx + 1 :]:
            if not raw or all(cell in (None, "") for cell in raw):
                continue
            item = {
                key: cls._cell(raw, index)
                for key, index in mapping.items()
                if index is not None
            }
            lote = str(item.get("lote") or "").strip()
            nf = normalize_numeric_code(item.get("numero_nf"))
            if not lote:
                continue
            pair_key = f"{lote.casefold()}|{nf}"
            current = by_pair.get(pair_key)
            if current is None or cls._nf_sort_key(item) >= cls._nf_sort_key(current):
                by_pair[pair_key] = item
        return list(by_pair.values())

    def _row_to_operational(
        self,
        row: dict[str, Any],
        *,
        entrada_by_lote: set[str],
        clientes_by_sap: dict[str, str] | None = None,
        armazem_codes: set[str] | None = None,
        nota_fiscal_id: str = "",
    ) -> dict[str, Any]:
        lote = str(row.get("lote") or "").strip()
        material = normalize_numeric_code(row.get("material"))
        nf = normalize_numeric_code(row.get("numero_nf"))
        transporte = self._digits(row.get("transporte"))
        qty = self._number_text(row.get("quantidade"))
        blocked = self._is_blocked(row.get("bloqueado"))
        tem_entrada = lote.casefold() in entrada_by_lote
        cliente_codigo = normalize_numeric_code(row.get("cliente")) or str(
            row.get("cliente") or ""
        ).strip()
        nome_cliente = self._resolve_cliente_nome(
            cliente_codigo,
            fallback=str(row.get("nome_cliente") or "").strip(),
            clientes_by_sap=clientes_by_sap,
        )
        status_fiscal = status_fiscal_for_cliente(
            nome_cliente,
            cliente_codigo=cliente_codigo,
            armazem_codes=armazem_codes,
        )
        data_nf = self._format_date(row.get("data_nf"))
        return {
            "Lote": lote,
            "LoteId": lote,
            "LoteOriginal": lote,
            "Material": material,
            "MaterialOriginal": material,
            "DescricaoMaterial": str(row.get("desc_material") or "").strip(),
            "Cliente": cliente_codigo,
            "NomeCliente": nome_cliente,
            "NFAtual": nf,
            "NotaFiscalAtualId": nota_fiscal_id,
            "TipoEstoque": "",
            "StatusFiscal": status_fiscal,
            "StatusOperacional": "Recebido" if tem_entrada else "Em transito",
            "StatusBloqueio": "Fiscal" if blocked else "",
            "MotivoBloqueio": str(row.get("motivo_bloqueio") or "").strip() if blocked else "",
            "PesoAtual": qty,
            "PesoRecebido": qty,
            "NumeroTransporteSap": transporte,
            "TemEntrada": "Sim" if tem_entrada else "Nao",
            "MaterialEmTransito": "Nao" if tem_entrada else "Sim",
            "DataNFAtual": data_nf,
            "DataRecebimento": self._format_date(row.get("data_recebimento")) or data_nf,
            "DataExpedicao": self._format_date(row.get("data_expedicao")),
            "SapRefAtual": lote,
            "Origem": "Import SAP",
            "AtualizadoEm": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        }

    def _row_to_nota_fiscal(
        self,
        row: dict[str, Any],
        *,
        nota_fiscal_id: str,
        clientes_by_sap: dict[str, str] | None = None,
        armazem_codes: set[str] | None = None,
    ) -> dict[str, Any]:
        nf = normalize_numeric_code(row.get("numero_nf"))
        cliente_codigo = normalize_numeric_code(row.get("cliente")) or str(
            row.get("cliente") or ""
        ).strip()
        nome_cliente = self._resolve_cliente_nome(
            cliente_codigo,
            fallback=str(row.get("nome_cliente") or "").strip(),
            clientes_by_sap=clientes_by_sap,
        )
        status_fiscal = status_fiscal_for_cliente(
            nome_cliente,
            cliente_codigo=cliente_codigo,
            armazem_codes=armazem_codes,
        )
        data_nf = self._format_date(row.get("data_nf"))
        return {
            "NotaFiscalId": nota_fiscal_id,
            "NF": nf,
            "TipoNota": status_fiscal,
            "Origem": "Import SAP",
            "DataEmissao": data_nf,
            "DataRecepcao": self._format_date(row.get("data_recebimento")) or data_nf,
            "Cliente": cliente_codigo,
            "NomeCliente": nome_cliente,
            "TransporteId": self._digits(row.get("transporte")),
            "StatusFiscal": str(row.get("status_nf") or "").strip() or status_fiscal,
            "StatusOperacional": "",
            "StatusBloqueio": "Fiscal" if self._is_blocked(row.get("bloqueado")) else "",
            "MotivoBloqueio": str(row.get("motivo_bloqueio") or "").strip()
            if self._is_blocked(row.get("bloqueado"))
            else "",
            "PesoVinculado": self._number_text(row.get("quantidade")),
            "NotaFiscalAtual": "Sim",
            "AtualizadoEm": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        }

    def _row_to_lote_nota(
        self,
        row: dict[str, Any],
        *,
        nota_fiscal_id: str,
        clientes_by_sap: dict[str, str] | None = None,
        armazem_codes: set[str] | None = None,
    ) -> dict[str, Any]:
        del clientes_by_sap, armazem_codes
        lote = str(row.get("lote") or "").strip()
        nf = normalize_numeric_code(row.get("numero_nf"))
        return {
            "LoteNotaFiscalId": make_lote_nota_fiscal_id(lote, nf),
            "LoteId": lote,
            "NotaFiscalId": nota_fiscal_id,
        }

    def _row_to_transporte_link(
        self,
        row: dict[str, Any],
        transport: dict[str, Any],
    ) -> dict[str, Any]:
        lote = str(row.get("lote") or "").strip()
        transport_id = str(
            transport.get("TransporteId")
            or transport.get("NumeroTransporte")
            or transport.get("Transporte")
            or ""
        ).strip()
        if not lote or not transport_id:
            return {}
        return build_lote_transporte_row(
            lote=lote,
            transporte_id=transport_id,
            tipo_operacao=str(transport.get("TipoOperacao") or "Descarga").strip() or "Descarga",
            tipo_vinculo="Recepcao SAP",
            data_vinculo=self._format_date(row.get("data_nf") or row.get("data_recebimento"))
            or datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
            origem="Import SAP",
            lote_id=lote,
        )

    def _upsert_by_key(
        self,
        table_name: str,
        rows: list[dict[str, Any]],
        *,
        key_column: str,
    ) -> dict[str, Any]:
        existing = self._index_existing(table_name, key_column)
        to_add: list[dict[str, Any]] = []
        to_edit: list[dict[str, Any]] = []
        for row in rows:
            key = str(row.get(key_column) or "").strip()
            if not key:
                continue
            current = existing.get(key.casefold())
            if current:
                merged = dict(current)
                payload = {k: v for k, v in row.items() if v not in (None, "")}
                payload.pop("Transportes", None)
                merged.update(payload)
                if current.get("_RowNumber"):
                    merged["_RowNumber"] = current["_RowNumber"]
                to_edit.append(merged)
            else:
                payload = dict(row)
                payload.pop("Transportes", None)
                if "CriadoEm" not in payload:
                    payload["CriadoEm"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
                to_add.append(payload)
        if to_add:
            self.terminal_service.add_rows(table_name, to_add)
        if to_edit:
            self.terminal_service.edit_rows(table_name, to_edit)
        return {
            "added": len(to_add),
            "updated": len(to_edit),
            "rows": to_add + to_edit,
        }

    def _index_existing(self, table_name: str, column: str) -> dict[str, dict[str, Any]]:
        indexed: dict[str, dict[str, Any]] = {}
        try:
            rows = self.terminal_service.fetch_rows(table_name, limit=None) or []
        except Exception:
            rows = []
        for row in rows:
            key = str(row.get(column) or "").strip().casefold()
            if key and key not in indexed:
                indexed[key] = row
        return indexed

    def refresh_nomes_clientes(self, lotes: set[str] | None = None) -> int:
        """Atualiza NomeCliente dos lotes com base em Clientes.Armazenagem1."""
        clientes_by_sap = self._clientes_by_armazenagem1()
        if not clientes_by_sap:
            return 0
        try:
            rows = self.terminal_service.fetch_rows(LOTES_OPERACIONAIS_TABLE, limit=None) or []
        except Exception:
            return 0
        target = {
            str(item or "").strip().casefold()
            for item in (lotes or set())
            if str(item or "").strip()
        }
        updates: list[dict[str, Any]] = []
        for row in rows:
            lote = str(row.get("Lote") or row.get("LoteId") or "").strip()
            if not lote:
                continue
            if target and lote.casefold() not in target and str(row.get("LoteId") or "").casefold() not in target:
                continue
            codigo = normalize_numeric_code(row.get("Cliente"))
            if not codigo:
                continue
            nome = clientes_by_sap.get(codigo)
            if not nome:
                continue
            if str(row.get("NomeCliente") or "").strip() == nome:
                continue
            merged = dict(row)
            merged["NomeCliente"] = nome
            merged["AtualizadoEm"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
            updates.append(merged)
        if updates:
            self.terminal_service.edit_rows(LOTES_OPERACIONAIS_TABLE, updates)
        return len(updates)

    def _index_notas_fiscais_by_nf(self) -> dict[str, dict[str, Any]]:
        indexed: dict[str, dict[str, Any]] = {}
        try:
            rows = self.terminal_service.fetch_rows(NOTAS_FISCAIS_TABLE, limit=None) or []
        except Exception:
            rows = []
        for row in rows:
            nf = normalize_numeric_code(row.get("NF") or row.get("Numero"))
            if nf and nf not in indexed:
                indexed[nf] = row
        return indexed

    @staticmethod
    def _resolve_nota_fiscal_id(
        nf: str,
        existing_by_nf: dict[str, dict[str, Any]],
    ) -> str:
        current = existing_by_nf.get(nf) or {}
        existing_id = str(current.get("NotaFiscalId") or "").strip()
        if existing_id:
            return existing_id
        return f"NF-{nf}" if nf else ""

    @classmethod
    def _newest_rows_by_lote(cls, rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        newest: dict[str, dict[str, Any]] = {}
        for row in rows:
            lote = str(row.get("lote") or "").strip()
            if not lote:
                continue
            key = lote.casefold()
            current = newest.get(key)
            if current is None or cls._nf_sort_key(row) >= cls._nf_sort_key(current):
                newest[key] = row
        return newest

    @classmethod
    def _nf_sort_key(cls, row: dict[str, Any]) -> tuple[str, str]:
        data_nf = cls._sortable_date(row.get("data_nf"))
        nf = normalize_numeric_code(row.get("numero_nf"))
        return (data_nf, nf)

    @classmethod
    def _is_newer_or_equal_nf(cls, candidate: Any, current: Any) -> bool:
        cand = cls._sortable_date(candidate)
        cur = cls._sortable_date(current)
        if not cur:
            return True
        if not cand:
            return False
        return cand >= cur

    @classmethod
    def _sortable_date(cls, value: Any) -> str:
        if isinstance(value, datetime):
            return value.strftime("%Y-%m-%d %H:%M:%S")
        if isinstance(value, date):
            return value.strftime("%Y-%m-%d")
        text = str(value or "").strip()
        if not text:
            return ""
        for fmt in (
            "%d/%m/%Y %H:%M:%S",
            "%d/%m/%Y",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d",
            "%Y%m%d",
        ):
            try:
                parsed = datetime.strptime(text, fmt)
                return parsed.strftime("%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue
        return text

    def _refresh_eh_atual_for_lotes(self, lotes: set[str]) -> None:
        """No-op: EhAtual saiu da junção; a NF atual vive em Lotes Operacionais.NFAtual."""
        del lotes
        return

    def _clientes_by_armazenagem1(self) -> dict[str, str]:
        """Mapa codigo SAP (Armazenagem1) -> nome CLIENTE."""
        try:
            rows = self.terminal_service.fetch_rows("Clientes", limit=None) or []
        except Exception:
            rows = []
        lookup: dict[str, str] = {}
        for row in rows:
            codigo = normalize_numeric_code(
                row.get("Armazenagem1")
                or row.get("armazenagem1")
                or row.get("Armazenagem 1")
            )
            nome = str(
                row.get("CLIENTE")
                or row.get("Cliente")
                or row.get("Nome")
                or ""
            ).strip()
            if codigo and nome and codigo not in lookup:
                lookup[codigo] = nome
        return lookup

    @classmethod
    def _armazem_tsgjml_codes(cls, clientes_by_sap: dict[str, str] | None) -> set[str]:
        from app.services.appsheet.fiscal_status import is_armazem_tsgjml

        codes: set[str] = set()
        for codigo, nome in (clientes_by_sap or {}).items():
            if is_armazem_tsgjml(nome, cliente_codigo=codigo):
                codes.add(str(codigo))
        return codes

    def refresh_status_fiscal(self, lotes: set[str] | None = None) -> int:
        """Recalcula StatusFiscal AG/RE e limpa TipoEstoque."""
        clientes_by_sap = self._clientes_by_armazenagem1()
        armazem_codes = self._armazem_tsgjml_codes(clientes_by_sap)
        try:
            rows = self.terminal_service.fetch_rows(LOTES_OPERACIONAIS_TABLE, limit=None) or []
        except Exception:
            return 0
        target = {
            str(item or "").strip().casefold()
            for item in (lotes or set())
            if str(item or "").strip()
        }
        updates: list[dict[str, Any]] = []
        for row in rows:
            lote = str(row.get("Lote") or row.get("LoteId") or "").strip()
            if not lote:
                continue
            if target and lote.casefold() not in target and str(row.get("LoteId") or "").casefold() not in target:
                continue
            codigo = normalize_numeric_code(row.get("Cliente"))
            nome = str(row.get("NomeCliente") or "").strip()
            if not nome and codigo and clientes_by_sap:
                nome = clientes_by_sap.get(codigo, "")
            desired = status_fiscal_for_cliente(
                nome,
                cliente_codigo=codigo,
                armazem_codes=armazem_codes,
            )
            current_fiscal = str(row.get("StatusFiscal") or "").strip().upper()
            current_tipo = str(row.get("TipoEstoque") or "").strip()
            if current_fiscal == desired and not current_tipo:
                if nome and str(row.get("NomeCliente") or "").strip() == nome:
                    continue
            merged = dict(row)
            merged["StatusFiscal"] = desired
            merged["TipoEstoque"] = ""
            if nome:
                merged["NomeCliente"] = nome
            merged["AtualizadoEm"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
            updates.append(merged)
        if updates:
            self.terminal_service.edit_rows(LOTES_OPERACIONAIS_TABLE, updates)
        return len(updates)

    @staticmethod
    def _resolve_cliente_nome(
        cliente_codigo: str,
        *,
        fallback: str = "",
        clientes_by_sap: dict[str, str] | None = None,
    ) -> str:
        codigo = normalize_numeric_code(cliente_codigo)
        if codigo and clientes_by_sap:
            nome = str(clientes_by_sap.get(codigo) or "").strip()
            if nome:
                return nome
        return str(fallback or "").strip()

    def _entrada_lote_ids(self) -> set[str]:
        try:
            events = self.terminal_service.fetch_rows(EVENTOS_LOTE_TABLE, limit=None) or []
        except Exception:
            events = []
        result: set[str] = set()
        for event in events:
            tipo = self._normalize_event_tipo(
                event.get("Tipo Evento") or event.get("TipoEvento")
            )
            if tipo not in ENTRADA_EVENT_TYPES and "entrada" not in tipo and "recep" not in tipo:
                continue
            lote = str(event.get("Lote") or event.get("Lotes") or event.get("LoteId") or "").strip()
            if lote:
                result.add(lote.casefold())
        return result

    def _discharge_transports_by_number(self) -> dict[str, dict[str, Any]]:
        try:
            rows = self.terminal_service.fetch_rows("Transportes", limit=None) or []
        except Exception:
            rows = []
        indexed: dict[str, dict[str, Any]] = {}
        for row in rows:
            if not self._is_discharge(row):
                continue
            number = self._digits(row.get("NumeroTransporte") or row.get("Transporte"))
            if number:
                indexed[number] = row
        return indexed

    def _lotes_for_transport_number(self, number: str) -> list[dict[str, Any]]:
        target = self._digits(number)
        if not target:
            return []
        try:
            rows = self.terminal_service.fetch_rows(LOTES_OPERACIONAIS_TABLE, limit=None) or []
        except Exception:
            return []
        matches: list[dict[str, Any]] = []
        seen: set[str] = set()
        for row in rows:
            sap_number = self._digits(row.get("NumeroTransporteSap") or row.get("Transportes"))
            if sap_number != target:
                continue
            lote = str(row.get("Lote") or row.get("LoteId") or "").strip()
            if not lote or lote.casefold() in seen:
                continue
            seen.add(lote.casefold())
            matches.append(row)
        return matches

    @staticmethod
    def _is_discharge(transport: dict[str, Any] | None) -> bool:
        if not isinstance(transport, dict):
            return False
        return str(transport.get("TipoOperacao") or "").strip().casefold() == "descarga"

    @classmethod
    def _find_header(cls, rows: list[tuple[Any, ...]]) -> tuple[int, dict[str, int | None]]:
        for index, row in enumerate(rows[:30]):
            normalized = [cls._norm_header(cell) for cell in row]
            if not any(normalized):
                continue
            mapping: dict[str, int | None] = {key: None for key in SAP_SHEET_ALIASES}
            # 1) exact alias match
            for col_idx, header in enumerate(normalized):
                if not header:
                    continue
                for field_name, aliases in SAP_SHEET_ALIASES.items():
                    if mapping[field_name] is not None:
                        continue
                    if header in aliases:
                        mapping[field_name] = col_idx
            # 2) fallback: longest alias contained in header
            for col_idx, header in enumerate(normalized):
                if not header:
                    continue
                if any(index == col_idx for index in mapping.values() if index is not None):
                    continue
                best_field = None
                best_len = -1
                for field_name, aliases in SAP_SHEET_ALIASES.items():
                    if mapping[field_name] is not None:
                        continue
                    for alias in aliases:
                        if len(alias) < 5:
                            continue
                        if alias in header and len(alias) > best_len:
                            best_field = field_name
                            best_len = len(alias)
                if best_field is not None:
                    mapping[best_field] = col_idx
            if mapping["lote"] is not None and mapping["transporte"] is not None:
                return index, mapping
        return 0, {key: None for key in SAP_SHEET_ALIASES}

    @staticmethod
    def _norm_header(value: Any) -> str:
        text = str(value or "").strip().casefold()
        replacements = {
            "á": "a",
            "à": "a",
            "â": "a",
            "ã": "a",
            "é": "e",
            "ê": "e",
            "í": "i",
            "ó": "o",
            "ô": "o",
            "õ": "o",
            "ú": "u",
            "ç": "c",
        }
        for source, target in replacements.items():
            text = text.replace(source, target)
        return " ".join(text.replace("_", " ").split())

    @staticmethod
    def _cell(row: tuple[Any, ...], index: int | None) -> Any:
        if index is None or index >= len(row):
            return ""
        return row[index]

    @staticmethod
    def _digits(value: Any) -> str:
        return "".join(char for char in str(value or "") if char.isdigit())

    @staticmethod
    def _number_text(value: Any) -> str:
        if value in (None, ""):
            return ""
        if isinstance(value, (int, float)):
            text = f"{float(value):.3f}".rstrip("0").rstrip(".")
            return text
        return str(value).strip()

    @staticmethod
    def _is_blocked(value: Any) -> bool:
        text = str(value or "").strip().casefold()
        return text not in {"", "0", "nao", "não", "false", "n", "no"}

    @staticmethod
    def _format_date(value: Any) -> str:
        if value in (None, ""):
            return ""
        if isinstance(value, datetime):
            return value.strftime("%d/%m/%Y %H:%M:%S")
        if isinstance(value, date):
            return value.strftime("%d/%m/%Y")
        text = str(value).strip()
        if len(text) == 8 and text.isdigit():
            return f"{text[6:8]}/{text[4:6]}/{text[:4]}"
        for fmt in (
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d",
            "%d/%m/%Y %H:%M:%S",
            "%d/%m/%Y",
        ):
            try:
                parsed = datetime.strptime(text, fmt)
                if "H" in fmt:
                    return parsed.strftime("%d/%m/%Y %H:%M:%S")
                return parsed.strftime("%d/%m/%Y")
            except ValueError:
                continue
        return text

    @staticmethod
    def _normalize_event_tipo(value: Any) -> str:
        text = str(value or "").strip().casefold()
        for source, target in (
            ("ç", "c"),
            ("ã", "a"),
            ("á", "a"),
            ("é", "e"),
            ("í", "i"),
            ("ó", "o"),
            ("ú", "u"),
        ):
            text = text.replace(source, target)
        return " ".join(text.split())


def make_lote_transporte_id_safe(lote: Any, transporte_id: Any) -> str:
    """Compat helper for callers that only need the key."""
    return make_lote_transporte_id(lote, transporte_id)
