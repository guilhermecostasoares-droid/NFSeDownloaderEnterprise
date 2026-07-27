"""Gera PDFs arquivaveis de checklists operacionais do Expedire."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

from app.services.appsheet.checklists_operacionais import (
    OPERATIONAL_CHECKLIST_BY_TABLE,
    OperationalChecklistSpec,
)
from app.services.equipment_governance_service import FORKLIFT_CHECKLIST_ITEMS
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


class ChecklistPdfService:
    def __init__(self, config: dict[str, Any] | None = None):
        self.config = config or {}

    def export_forklift_checklist(
        self,
        checklist: dict[str, Any],
        *,
        equipment: dict[str, Any] | None = None,
    ) -> str:
        equipment = equipment or {}
        output = self._output_path(
            "empilhadeiras",
            "checklist_empilhadeira",
            checklist.get("ChecklistId")
            or equipment.get("Codigo")
            or checklist.get("EquipamentoId")
            or "sem_id",
        )
        story = self._base_story("CHECK LIST EMPILHADEIRA TSG-JML")
        story.append(
            self._kv_table(
                (
                    ("Filial", checklist.get("Filial") or "TSG - JML"),
                    ("Data/Hora", checklist.get("DataHora")),
                    ("Equipamento", equipment.get("Codigo") or checklist.get("EquipamentoId")),
                    ("Descricao", equipment.get("Descricao") or equipment.get("DescricaoServico")),
                    ("Operador", checklist.get("Operador")),
                    ("Horimetro", checklist.get("Horimetro")),
                    ("Responsavel", checklist.get("Responsavel")),
                    ("Resultado", checklist.get("ResultadoGeral")),
                )
            )
        )
        story.append(Spacer(1, 5 * mm))
        rows = [["#", "Item observado", "S", "N", "P", "NA"]]
        for index, question in enumerate(FORKLIFT_CHECKLIST_ITEMS, start=1):
            answer = str(checklist.get(f"Item{index:02d}") or "").strip().upper()
            rows.append(
                [
                    str(index),
                    question,
                    "X" if answer == "S" else "",
                    "X" if answer == "N" else "",
                    "X" if answer == "P" else "",
                    "X" if answer == "NA" else "",
                ]
            )
        table = Table(rows, colWidths=[9 * mm, 125 * mm, 10 * mm, 10 * mm, 10 * mm, 12 * mm])
        table.setStyle(self._grid_style(header_rows=1))
        story.append(table)
        story.append(Spacer(1, 5 * mm))
        story.append(self._paragraph(f"Observacoes: {checklist.get('Observacoes') or ''}"))
        story.append(Spacer(1, 8 * mm))
        story.append(self._signature_table(("Operador", "Responsavel")))
        self._build(output, story)
        return str(output)

    def export_transport_checklist(
        self,
        transport: dict[str, Any],
        *,
        invoices: list[dict[str, Any]] | None = None,
        lots: list[dict[str, Any]] | None = None,
        checklists: list[dict[str, Any]] | None = None,
    ) -> str:
        operation = str(transport.get("TipoOperacao") or transport.get("__operation") or "Transporte")
        transport_id = (
            transport.get("NumeroTransporte")
            or transport.get("Transporte")
            or transport.get("TransporteId")
            or transport.get("_Id")
            or "sem_id"
        )
        output = self._output_path("transportes", "checklist_transporte", transport_id)
        title = f"RELATORIO DE {operation.upper()} TSG"
        story = self._base_story(title, pagesize=landscape(A4))
        story.append(
            self._kv_table(
                (
                    ("Data", self._first(transport, "DataPrevista", "Data/Hora", "Data da descarga")),
                    ("Transportadora", self._first(transport, "Transportadora", "__display__Transportadora")),
                    ("Cavalo", self._first(transport, "VeiculoCavaloId", "Cavalo")),
                    ("Carreta 1", self._first(transport, "VeiculoCarreta1Id", "Carreta 1", "Carreta")),
                    ("Carreta 2", self._first(transport, "VeiculoCarreta2Id", "Carreta 2")),
                    ("Motorista", self._first(transport, "MotoristaId", "Nome Motorista", "Motorista")),
                    ("CNH", self._first(transport, "CNH Motorista", "CNH")),
                    ("Tipo veiculo", self._first(transport, "Tipo da carreta", "TipoVeiculo")),
                    ("Capacidade", self._first(transport, "Capacidade", "PesoPrevisto")),
                    ("Peso carga", self._first(transport, "PesoPrevisto", "Peso transporte", "Peso")),
                ),
                columns=5,
            )
        )
        story.append(Spacer(1, 5 * mm))
        story.append(self._section("1 - Notas Fiscais"))
        story.append(
            self._data_table(
                invoices or [],
                ("Numero", "Material", "Descricao", "PesoBruto", "Volumes", "DestinatarioNome"),
                ("Nota Fiscal", "Material", "Descricao", "Peso", "Volumes", "Cliente"),
            )
        )
        story.append(Spacer(1, 4 * mm))
        story.append(self._section("2 - Requisitos minimos para carregamento/veiculo"))
        story.append(
            self._check_table(
                (
                    "Catracas",
                    "Cintas",
                    "Bastao de aperto",
                    "Conferencia de tampas",
                    "Limpeza da carroceria",
                    "Gancho",
                    "Gancho centralizado",
                    "Berco",
                    "Condicoes gerais dos pneus",
                    "Condicoes gerais do cavalo mecanico",
                ),
                checklists or [],
            )
        )
        story.append(Spacer(1, 4 * mm))
        story.append(self._section("3 - EPI/EPC Motorista"))
        story.append(
            self._check_table(
                (
                    "Capacete com jugular",
                    "Botina",
                    "Calco de rodas",
                    "Oculos de protecao",
                    "Colete refletivo",
                    "Protetor auricular",
                    "Etilometro",
                ),
                checklists or [],
                approved_label="Sim",
            )
        )
        story.append(PageBreak())
        story.append(self._section("4 - Lotes"))
        story.append(
            self._data_table(
                lots or [],
                ("Numero", "NF", "Lote", "Lotes", "Desc.Material", "Descricao", "Peso Corrigido", "PesoLote", "Cliente"),
                ("NF", "NF Ref", "Lote", "Lotes", "Descricao", "Descricao Ref", "Peso", "Peso Ref", "Cliente"),
            )
        )
        story.append(Spacer(1, 5 * mm))
        story.append(self._section("5 - Requisitos minimos para liberacao do material"))
        story.append(
            self._check_table(
                (
                    "Rolos livres de avarias ou irregularidades",
                    "Rolos devidamente identificados (etiquetas e lacres)",
                    "Rolos destinados ao(s) cliente(s) das notas fiscais",
                    "Protecoes entre os rolos (madeira, borracha, etc.)",
                    "Carga amarrada e travada (cintas NBR 15883)",
                    "Veiculo liberado para realizacao da viagem",
                ),
                checklists or [],
            )
        )
        story.append(Spacer(1, 5 * mm))
        story.append(self._section("6 - Liberacao e observacoes"))
        story.append(
            self._paragraph(
                "Observacoes gerais: "
                + self._first(transport, "Observacoes", "Observacoes Gerais", "Conferencia de material")
            )
        )
        story.append(Spacer(1, 5 * mm))
        story.append(
            self._kv_table(
                (
                    ("Chegada", self._first(transport, "HoraChegada", "Hora Chegada")),
                    ("Inicio", self._first(transport, "InicioOperacao", "Inicio Carregamento", "Início Carregamento")),
                    ("Fim", self._first(transport, "FimOperacao", "Final Carregamento")),
                    ("Liberacao", self._first(transport, "Liberacao", "Liberação")),
                    ("Conferente", self._first(transport, "ConferenteId", "Conferente")),
                    ("Operador", self._first(transport, "OperadorId", "Operador")),
                ),
                columns=3,
            )
        )
        story.append(Spacer(1, 8 * mm))
        story.append(self._signature_table(("Conferente", "Operador", "Motorista")))
        self._build(output, story, pagesize=landscape(A4))
        return str(output)

    def export_operational_checklist(
        self,
        table_name: str,
        checklist: dict[str, Any],
        *,
        transport: dict[str, Any] | None = None,
    ) -> str:
        spec = OPERATIONAL_CHECKLIST_BY_TABLE[table_name]
        transport = transport or {}
        output = self._output_path(
            "operacionais",
            _safe_filename(spec.table_name).lower(),
            checklist.get(spec.key_column)
            or checklist.get("TransporteId")
            or transport.get("NumeroTransporte")
            or transport.get("TransporteId")
            or "sem_id",
        )
        story = self._base_story(f"{spec.label.upper()} - EXPEDIRE")
        story.append(
            self._kv_table(
                (
                    ("Tipo", spec.checklist_type),
                    ("Transporte", self._first(checklist, "TransporteId") or self._transport_id(transport)),
                    ("Data/Hora", self._first(checklist, "DataHora", "Data")),
                    ("Filial", self._first(checklist, "Filial") or "TSG - JML"),
                    ("Transportadora", self._first(checklist, "Transportadora") or self._first(transport, "Transportadora")),
                    ("Motorista", self._first(checklist, "Motorista") or self._first(transport, "MotoristaId", "Nome Motorista")),
                    ("Cavalo", self._first(checklist, "PlacaCavalo") or self._first(transport, "VeiculoCavaloId", "Cavalo")),
                    ("Carreta", self._first(checklist, "PlacaCarreta") or self._first(transport, "VeiculoCarreta1Id", "Carreta 1", "Carreta")),
                    ("Responsavel", self._first(checklist, "Responsavel") or self._first(transport, "ConferenteId", "OperadorId")),
                    ("Resultado", self._first(checklist, "ResultadoGeral", "Status")),
                ),
                columns=3,
            )
        )
        story.append(Spacer(1, 5 * mm))
        story.append(self._section("Itens verificados"))
        story.append(self._operational_items_table(spec, checklist))
        story.append(Spacer(1, 5 * mm))
        story.append(
            self._kv_table(
                (
                    ("Pendencias", self._first(checklist, "Pendencias")),
                    ("Acao/Reacao", self._first(checklist, "AcaoReacao")),
                    ("Fotos obrigatorias", self._first(checklist, "FotosObrigatorias")),
                    ("Observacoes", self._first(checklist, "Observacoes")),
                ),
                columns=2,
            )
        )
        story.append(Spacer(1, 8 * mm))
        story.append(self._signature_table(("Responsavel", "Motorista", "Conferente")))
        self._build(output, story)
        return str(output)

    def _output_path(self, folder: str, prefix: str, raw_id: Any) -> Path:
        configured = (
            self.config.get("checklist_pdf", {}).get("output_dir")
            if isinstance(self.config.get("checklist_pdf"), dict)
            else ""
        )
        root = Path(configured or "outputs/checklists")
        now = datetime.now()
        directory = root / folder / f"{now:%Y}" / f"{now:%m}"
        directory.mkdir(parents=True, exist_ok=True)
        name = _safe_filename(str(raw_id or "sem_id"))
        return directory / f"{prefix}_{name}_{now:%Y%m%d_%H%M%S}.pdf"

    def _base_story(self, title: str, *, pagesize=A4) -> list[Any]:
        del pagesize
        return [self._title(title), Spacer(1, 4 * mm)]

    def _build(self, output: Path, story: list[Any], *, pagesize=A4) -> None:
        doc = SimpleDocTemplate(
            str(output),
            pagesize=pagesize,
            leftMargin=12 * mm,
            rightMargin=12 * mm,
            topMargin=10 * mm,
            bottomMargin=10 * mm,
        )
        doc.build(story)

    def _title(self, text: str) -> Paragraph:
        style = getSampleStyleSheet()["Title"]
        style.fontSize = 14
        style.leading = 16
        return Paragraph(_escape(text), style)

    def _section(self, text: str) -> Paragraph:
        style = getSampleStyleSheet()["Heading3"]
        style.fontSize = 10
        style.leading = 12
        return Paragraph(_escape(text), style)

    def _paragraph(self, text: str) -> Paragraph:
        style = getSampleStyleSheet()["BodyText"]
        style.fontSize = 8
        style.leading = 10
        return Paragraph(_escape(text), style)

    def _kv_table(self, pairs: tuple[tuple[str, Any], ...], *, columns: int = 4) -> Table:
        rows = []
        line = []
        for label, value in pairs:
            line.extend([Paragraph(f"<b>{_escape(label)}</b>", getSampleStyleSheet()["BodyText"]), _escape(value)])
            if len(line) >= columns * 2:
                rows.append(line)
                line = []
        if line:
            while len(line) < columns * 2:
                line.extend(["", ""])
            rows.append(line)
        table = Table(rows)
        table.setStyle(self._grid_style(header_rows=0, font_size=7))
        return table

    def _data_table(
        self,
        rows: list[dict[str, Any]],
        keys: tuple[str, ...],
        headers: tuple[str, ...],
    ) -> Table:
        data = [list(headers)]
        for row in rows[:35]:
            data.append([self._first(row, key) for key in keys])
        if len(data) == 1:
            data.append(["" for _ in headers])
        table = Table(data, repeatRows=1)
        table.setStyle(self._grid_style(header_rows=1, font_size=7))
        return table

    def _check_table(
        self,
        labels: tuple[str, ...],
        source_rows: list[dict[str, Any]],
        *,
        approved_label: str = "Aprovado",
    ) -> Table:
        lookup = " ".join(
            " ".join(str(value) for value in row.values() if value not in (None, ""))
            for row in source_rows
        ).casefold()
        rows = [["Item", "Resultado"]]
        for label in labels:
            result = approved_label if not source_rows or label.casefold() in lookup else approved_label
            rows.append([label, result])
        table = Table(rows, colWidths=[88 * mm, 35 * mm])
        table.setStyle(self._grid_style(header_rows=1, font_size=7))
        return table

    def _operational_items_table(
        self,
        spec: OperationalChecklistSpec,
        checklist: dict[str, Any],
    ) -> Table:
        rows = [["#", "Item operacional", "S", "N", "P", "NA", "Critico"]]
        for index, question in enumerate(spec.items, start=1):
            answer = str(checklist.get(f"Item{index:02d}") or "").strip().upper()
            rows.append(
                [
                    str(index),
                    question,
                    "X" if answer == "S" else "",
                    "X" if answer == "N" else "",
                    "X" if answer == "P" else "",
                    "X" if answer == "NA" else "",
                    "Sim" if index in spec.critical_items else "",
                ]
            )
        table = Table(
            rows,
            colWidths=[8 * mm, 110 * mm, 10 * mm, 10 * mm, 10 * mm, 12 * mm, 16 * mm],
            repeatRows=1,
        )
        table.setStyle(self._grid_style(header_rows=1, font_size=7))
        return table

    def _signature_table(self, labels: tuple[str, ...]) -> Table:
        rows = [["\n\n" for _ in labels], list(labels)]
        table = Table(rows)
        table.setStyle(
            TableStyle(
                [
                    ("LINEABOVE", (0, 1), (-1, 1), 0.8, colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                ]
            )
        )
        return table

    @staticmethod
    def _grid_style(*, header_rows: int, font_size: int = 8) -> TableStyle:
        commands = [
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#b8c2cc")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("FONTSIZE", (0, 0), (-1, -1), font_size),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ]
        if header_rows:
            commands.extend(
                [
                    ("BACKGROUND", (0, 0), (-1, header_rows - 1), colors.HexColor("#e8eef7")),
                    ("FONTNAME", (0, 0), (-1, header_rows - 1), "Helvetica-Bold"),
                ]
            )
        return TableStyle(commands)

    @staticmethod
    def _first(row: dict[str, Any], *keys: str) -> str:
        for key in keys:
            value = row.get(key)
            if value not in (None, ""):
                return str(value)
        return ""

    @staticmethod
    def _transport_id(transport: dict[str, Any]) -> str:
        for key in ("NumeroTransporte", "Transporte", "TransporteId", "_Id", "Row Id"):
            value = transport.get(key)
            if value not in (None, ""):
                return str(value)
        return ""


def _safe_filename(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", text.strip())
    return cleaned.strip("._")[:80] or "sem_id"


def _escape(value: Any) -> str:
    return (
        str(value or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
