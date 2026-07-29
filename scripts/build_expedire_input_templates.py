"""Gera todos os templates Excel de input a partir de INPUT_SPECS."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.appsheet.lotes_operacionais import TIPOS_ANOMALIA  # noqa: E402
from app.services.expedire_input_service import (  # noqa: E402
    INPUT_SPECS,
    TEMPLATE_DIR,
    InputTemplateSpec,
)

DELIVERY_DIR = ROOT / "outputs" / "input_templates"

HEADER_FILL = PatternFill("solid", fgColor="123026")
HEADER_FONT = Font(bold=True, color="FFFFFF")
TITLE_FILL = PatternFill("solid", fgColor="123026")
TITLE_FONT = Font(bold=True, color="FFFFFF", size=16)
SECTION_FILL = PatternFill("solid", fgColor="1F8A4C")
SECTION_FONT = Font(bold=True, color="FFFFFF")

EVENT_TIPOS = (
    "Entrada, Movimentacao, Localizacao, Anomalia, Avaria, "
    "Reclassificacao, Separacao, MarcacaoFisica, Devolucao, Saida"
)


def _sheet_tip(sheet_name: str) -> str:
    if sheet_name == "Eventos do Lote":
        return (
            "Timeline operacional do lote. Uma linha por evento "
            f"(tipos: {EVENT_TIPOS}). SapRef vazio recebe o Lote na importacao."
        )
    if sheet_name == "Lotes Operacionais":
        return (
            "Estado atual do lote fisico. Chave = Lote. "
            "TemEntrada/MaterialEmTransito: Sim/Nao."
        )
    if sheet_name == "TransporteMotoristas":
        return (
            "Vinculo transporte x motorista. Obrigatorios: TransporteId, MotoristaId (CPF). "
            "TransporteMotoristaId e gerado se vazio."
        )
    if sheet_name == "TransporteVeiculos":
        return (
            "Vinculo transporte x veiculo. Obrigatorios: TransporteId, VeiculoId. "
            "Posicao: Cavalo/Carreta. TransporteVeiculoId e gerado se vazio."
        )
    if sheet_name == "Transportes do Lote":
        return (
            "Vinculo M:N lote x transporte. Obrigatorios: LoteId, TransporteId. "
            "LoteTransporteId (Lote|TransporteId) e gerado se vazio. "
            "TipoOperacao: Descarga/Carregamento."
        )
    if sheet_name == "Imagens":
        tipos = "; ".join(TIPOS_ANOMALIA)
        return (
            "Evidencias ja registradas. Obrigatorios: Imagem (caminho/diretorio do arquivo), Lote. "
            "ImagemAnomaliaId e gerado se vazio. "
            "EventoId referencia Eventos do Lote (pai da evidencia). "
            "DataResolucao preenchida desbloqueia o lote em Lotes Operacionais (StatusOperacional=OK) "
            "e marca o Evento do Lote como Resolvida. "
            f"TipoAnomalia: {tipos}."
        )
    return "Preencha a partir da linha 2. Nao altere os cabecalhos."


def build_workbook(spec: InputTemplateSpec) -> Workbook:
    wb = Workbook()
    readme = wb.active
    readme.title = "Leia-me"
    readme["A1"] = f"Expedire - {spec.label}"
    readme["A1"].font = TITLE_FONT
    readme["A1"].fill = TITLE_FILL
    readme["A3"] = spec.description
    readme["A5"] = "Aba"
    readme["B5"] = "Tabela destino"
    readme["C5"] = "Colunas obrigatorias"
    readme["D5"] = "Orientacao"
    for cell in ("A5", "B5", "C5", "D5"):
        readme[cell].font = SECTION_FONT
        readme[cell].fill = SECTION_FILL

    for index, sheet_spec in enumerate(spec.sheets, start=6):
        readme.cell(index, 1, sheet_spec.sheet_name)
        readme.cell(index, 2, sheet_spec.target_table)
        readme.cell(index, 3, ", ".join(sheet_spec.required))
        readme.cell(index, 4, _sheet_tip(sheet_spec.sheet_name))

    for column, width in (("A", 28), ("B", 28), ("C", 48), ("D", 78)):
        readme.column_dimensions[column].width = width

    for sheet_spec in spec.sheets:
        sheet = wb.create_sheet(sheet_spec.sheet_name)
        for col_index, column in enumerate(sheet_spec.columns, start=1):
            cell = sheet.cell(1, col_index, column)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
            sheet.column_dimensions[cell.column_letter].width = 22
        sheet.freeze_panes = "A2"
    return wb


def write_template(spec: InputTemplateSpec) -> tuple[Path, Path]:
    TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
    DELIVERY_DIR.mkdir(parents=True, exist_ok=True)
    wb = build_workbook(spec)
    target = TEMPLATE_DIR / spec.file_name
    delivery = DELIVERY_DIR / spec.file_name
    wb.save(target)
    wb.save(delivery)
    return target, delivery


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "template_id",
        nargs="*",
        help="IDs especificos (padrao: todos).",
    )
    args = parser.parse_args(argv)
    selected = set(args.template_id)
    specs = [
        spec
        for spec in INPUT_SPECS
        if not selected or spec.template_id in selected
    ]
    if selected:
        missing = selected - {spec.template_id for spec in specs}
        if missing:
            raise SystemExit(f"Template(s) nao encontrado(s): {', '.join(sorted(missing))}")

    for spec in specs:
        target, delivery = write_template(spec)
        print(f"OK {spec.template_id}: {target.name}")
        print(f"   copia: {delivery}")
    print(f"Total: {len(specs)} template(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
