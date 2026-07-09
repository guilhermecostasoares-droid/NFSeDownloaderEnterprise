from copy import copy
from pathlib import Path

from openpyxl import load_workbook


class MunicipalTransportTemplateExportService:
    TEMPLATE = (
        Path(__file__).resolve().parents[1]
        / "resources"
        / "templates"
        / "modelo_nota_municipal_transportadora.xlsx"
    )

    SHEET_NAME = "Base Municipal"
    DATA_START_ROW = 2
    DEFAULT_REASON = "Pagamento de frete principal"
    DEFAULT_CTR_SERIES = "E"
    DEFAULT_NFE_SERIES = "00"

    def export(self, records, output_path):
        if not self.TEMPLATE.is_file():
            raise FileNotFoundError(f"Modelo nao encontrado: {self.TEMPLATE}")
        records = list(records or [])
        workbook = load_workbook(self.TEMPLATE)
        sheet = workbook[self.SHEET_NAME]
        row_style = self._capture_row_style(sheet, self.DATA_START_ROW)

        if sheet.max_row >= self.DATA_START_ROW:
            sheet.delete_rows(
                self.DATA_START_ROW,
                sheet.max_row - self.DATA_START_ROW + 1,
            )

        for offset, record in enumerate(records):
            row = self.DATA_START_ROW + offset
            self._write_row(sheet, row, record, row_style)

        path = Path(output_path)
        if path.suffix.lower() != ".xlsx":
            path = path.with_suffix(".xlsx")
        path.parent.mkdir(parents=True, exist_ok=True)
        workbook.save(path)
        return path

    def _write_row(self, sheet, row, record, row_style):
        values = [
            self._digits(record.customer_document),
            self._int_identifier(record.nfse_number),
            record.center or None,
            self.DEFAULT_CTR_SERIES,
            None,
            record.issue_date,
            float(record.service_value or 0),
            self._iss_percent(record),
            self._digits(record.provider_document),
            record.provider_name,
            record.customer_invoice or None,
            self.DEFAULT_NFE_SERIES,
            self.DEFAULT_REASON,
            self._int_identifier(record.nfse_number),
            record.verification_code,
        ]
        for column, value in enumerate(values, start=1):
            cell = sheet.cell(row=row, column=column, value=value)
            self._apply_style(cell, row_style.get(column))

    @staticmethod
    def _capture_row_style(sheet, row):
        styles = {}
        for column in range(1, sheet.max_column + 1):
            cell = sheet.cell(row=row, column=column)
            styles[column] = {
                "font": copy(cell.font),
                "fill": copy(cell.fill),
                "border": copy(cell.border),
                "alignment": copy(cell.alignment),
                "number_format": cell.number_format,
                "protection": copy(cell.protection),
            }
        return styles

    @staticmethod
    def _apply_style(cell, style):
        if not style:
            return
        cell.font = copy(style["font"])
        cell.fill = copy(style["fill"])
        cell.border = copy(style["border"])
        cell.alignment = copy(style["alignment"])
        cell.number_format = style["number_format"]
        cell.protection = copy(style["protection"])

    @staticmethod
    def _digits(value):
        digits = "".join(char for char in str(value or "") if char.isdigit())
        return int(digits) if digits else None

    @staticmethod
    def _int_identifier(value):
        digits = "".join(char for char in str(value or "") if char.isdigit())
        return int(digits) if digits else None

    @staticmethod
    def _iss_percent(record):
        if record.service_value:
            return round((record.iss_value or 0) / record.service_value * 100, 2)
        return None
