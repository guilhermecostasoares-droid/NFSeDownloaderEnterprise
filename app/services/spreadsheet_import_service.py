import csv
import re
import unicodedata
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.etree import ElementTree

from app.models import InvoiceRequest


class SpreadsheetImportError(ValueError):
    pass


class SpreadsheetImportService:
    """Lê uma fila de NFS-e de Excel ou CSV sem alterar o arquivo original."""

    NUMBER_HEADERS = {
        "numero",
        "numero nfse",
        "numero da nfse",
        "nfse",
        "nfs e",
        "nota",
        "numero nota",
    }
    KEY_HEADERS = {"chave", "chave acesso", "chave de acesso"}
    CITY_HEADERS = {"municipio", "municipio emissor", "cidade"}
    CUSTOMER_INVOICE_HEADERS = {
        "nota cliente",
        "nota fiscal cliente",
        "nota fiscal do cliente",
        "nf cliente",
        "nf do cliente",
        "numero nota cliente",
        "numero da nota fiscal do cliente",
        "numero nf cliente",
    }
    CUSTOMER_INVOICE_DATE_HEADERS = {
        "data nf cliente",
        "data da nf cliente",
        "data nota cliente",
        "data da nota cliente",
        "data nota fiscal cliente",
        "data da nota fiscal cliente",
        "data de emissao nf cliente",
        "data de emissao da nf cliente",
        "data de emissao nota cliente",
        "data de emissao da nota fiscal cliente",
        "data emissao nota fiscal cliente",
        "emissao nf cliente",
        "emissao nota cliente",
    }
    DATE_HEADERS = {
        "data emissao",
        "data de emissao",
        "emissao",
        "data nfse",
        "data da nfse",
    }

    def load(self, file_path: str | Path) -> list[InvoiceRequest]:
        path = Path(file_path)
        if not path.exists():
            raise SpreadsheetImportError("A planilha selecionada não existe.")

        suffix = path.suffix.lower()
        if suffix in {".xlsx", ".xlsm"}:
            rows = self._excel_rows(path)
        elif suffix in {".csv", ".tsv"}:
            rows = self._delimited_rows(path, suffix)
        elif suffix == ".xls":
            raise SpreadsheetImportError(
                "O formato .xls antigo não é aceito. Salve a planilha como .xlsx."
            )
        else:
            raise SpreadsheetImportError(
                "Formato inválido. Use .xlsx, .xlsm, .csv ou .tsv."
            )

        return self._parse(rows)

    def _excel_rows(self, path: Path):
        try:
            with zipfile.ZipFile(path) as archive:
                shared_strings = self._shared_strings(archive)
                date_styles = self._date_style_ids(archive)
                sheet_path = self._first_sheet_path(archive)
                root = ElementTree.fromstring(archive.read(sheet_path))
        except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as error:
            raise SpreadsheetImportError(
                "Não foi possível ler o arquivo Excel. Verifique se ele não está corrompido."
            ) from error

        namespace = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        rows = []
        for row_node in root.findall(".//x:sheetData/x:row", namespace):
            values = []
            for cell in row_node.findall("x:c", namespace):
                reference = cell.get("r", "A1")
                column = self._column_index(reference)
                while len(values) <= column:
                    values.append(None)
                cell_type = cell.get("t", "")
                if cell_type == "inlineStr":
                    parts = cell.findall(".//x:t", namespace)
                    value = "".join(part.text or "" for part in parts)
                else:
                    value_node = cell.find("x:v", namespace)
                    value = value_node.text if value_node is not None else ""
                    if cell_type == "s" and value:
                        value = shared_strings[int(value)]
                    elif (
                        value
                        and int(cell.get("s", 0)) in date_styles
                        and self._looks_like_number(value)
                    ):
                        value = date(1899, 12, 30) + timedelta(days=int(float(value)))
                values[column] = value
            rows.append(values)
        return rows

    @staticmethod
    def _shared_strings(archive):
        try:
            root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
        except KeyError:
            return []
        namespace = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        return [
            "".join(node.text or "" for node in item.findall(".//x:t", namespace))
            for item in root.findall("x:si", namespace)
        ]

    @staticmethod
    def _first_sheet_path(archive):
        workbook = ElementTree.fromstring(archive.read("xl/workbook.xml"))
        namespace = {
            "x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
            "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
        }
        sheet = workbook.find(".//x:sheets/x:sheet", namespace)
        relationship_id = sheet.get(f"{{{namespace['r']}}}id")
        relationships = ElementTree.fromstring(
            archive.read("xl/_rels/workbook.xml.rels")
        )
        package_ns = {"p": "http://schemas.openxmlformats.org/package/2006/relationships"}
        for relation in relationships.findall("p:Relationship", package_ns):
            if relation.get("Id") == relationship_id:
                target = relation.get("Target").lstrip("/")
                return target if target.startswith("xl/") else f"xl/{target}"
        raise KeyError("Primeira planilha não encontrada")

    @staticmethod
    def _date_style_ids(archive):
        try:
            root = ElementTree.fromstring(archive.read("xl/styles.xml"))
        except KeyError:
            return set()
        namespace = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        custom_formats = {
            int(item.get("numFmtId")): item.get("formatCode", "")
            for item in root.findall("x:numFmts/x:numFmt", namespace)
        }
        builtin_date_ids = set(range(14, 23)) | {45, 46, 47}
        result = set()
        cell_xfs = root.find("x:cellXfs", namespace)
        if cell_xfs is None:
            return result
        for style_id, style in enumerate(cell_xfs):
            num_fmt_id = int(style.get("numFmtId", 0))
            code = custom_formats.get(num_fmt_id, "").lower()
            if num_fmt_id in builtin_date_ids or (
                any(token in code for token in ("yy", "dd", "mm"))
                and "0" not in code.replace("[h]", "")
            ):
                result.add(style_id)
        return result

    @staticmethod
    def _column_index(reference):
        letters = re.match(r"[A-Z]+", reference.upper()).group(0)
        index = 0
        for letter in letters:
            index = index * 26 + ord(letter) - ord("A") + 1
        return index - 1

    @staticmethod
    def _looks_like_number(value):
        try:
            float(value)
            return True
        except (TypeError, ValueError):
            return False

    def _delimited_rows(self, path: Path, suffix: str):
        text = path.read_text(encoding="utf-8-sig")
        if suffix == ".tsv":
            delimiter = "\t"
        else:
            try:
                delimiter = csv.Sniffer().sniff(text[:4096], delimiters=",;").delimiter
            except csv.Error:
                delimiter = ";"
        return list(csv.reader(text.splitlines(), delimiter=delimiter))

    def _parse(self, rows) -> list[InvoiceRequest]:
        if not rows:
            raise SpreadsheetImportError("A planilha está vazia.")

        header_index = self._find_header_row(rows)
        if header_index is None:
            raise SpreadsheetImportError(
                "Não encontrei a coluna do número da NFS-e. "
                "Use um cabeçalho como 'Número NFS-e'."
            )

        headers = [self._normalize(value) for value in rows[header_index]]
        number_column = self._find_column(headers, self.NUMBER_HEADERS)
        key_column = self._find_column(headers, self.KEY_HEADERS)
        city_column = self._find_column(headers, self.CITY_HEADERS)
        customer_invoice_column = self._find_column(
            headers, self.CUSTOMER_INVOICE_HEADERS
        )
        customer_invoice_date_column = self._find_column(
            headers, self.CUSTOMER_INVOICE_DATE_HEADERS
        )
        date_column = self._find_column(headers, self.DATE_HEADERS)

        if date_column is None:
            raise SpreadsheetImportError(
                "Não encontrei a coluna 'Data de emissão'. Ela é necessária "
                "para consultar intervalos de até 30 dias no portal."
            )

        invoices = []
        seen = set()
        invalid_date_rows = []
        for index, row in enumerate(rows[header_index + 1 :], start=header_index + 2):
            number = self._identifier(self._cell(row, number_column))
            key = self._identifier(self._cell(row, key_column))
            city = str(self._cell(row, city_column) or "").strip()
            customer_invoice = self._identifier(
                self._cell(row, customer_invoice_column)
            )
            customer_invoice_issue_date = self._date(
                self._cell(row, customer_invoice_date_column)
            )
            if not number and key:
                number = key
            if not number or number in seen:
                continue
            issue_date = self._date(self._cell(row, date_column))
            if issue_date is None:
                invalid_date_rows.append(index)
                continue
            seen.add(number)
            invoices.append(
                InvoiceRequest(
                    number,
                    index,
                    issue_date,
                    key,
                    city,
                    customer_invoice,
                    customer_invoice_issue_date,
                )
            )

        if invalid_date_rows:
            rows_text = ", ".join(map(str, invalid_date_rows[:10]))
            suffix = "..." if len(invalid_date_rows) > 10 else ""
            raise SpreadsheetImportError(
                f"Data de emissão ausente ou inválida na(s) linha(s): {rows_text}{suffix}."
            )

        if not invoices:
            raise SpreadsheetImportError(
                "A coluna foi encontrada, mas não contém números de NFS-e válidos."
            )
        return invoices

    def _find_header_row(self, rows):
        for row_index, row in enumerate(rows[:20]):
            normalized = [self._normalize(value) for value in row]
            if self._find_column(normalized, self.NUMBER_HEADERS) is not None:
                return row_index
        return None

    @staticmethod
    def _find_column(headers, options):
        for index, header in enumerate(headers):
            if any(
                header == option or header.startswith(f"{option} ")
                for option in options
            ):
                return index
        return None

    @staticmethod
    def _cell(row, index):
        if index is None or index >= len(row):
            return ""
        return row[index]

    @staticmethod
    def _identifier(value):
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        text = str(value).strip()
        if text.startswith("'"):
            text = text[1:]
        return re.sub(r"\s+", "", text)

    @staticmethod
    def _normalize(value):
        text = unicodedata.normalize("NFKD", str(value or ""))
        text = "".join(char for char in text if not unicodedata.combining(char))
        text = re.sub(r"[^a-zA-Z0-9]+", " ", text).strip().lower()
        return text

    @staticmethod
    def _date(value):
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        if isinstance(value, (int, float)):
            return date(1899, 12, 30) + timedelta(days=int(value))
        text = str(value or "").strip()
        for pattern in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
            try:
                return datetime.strptime(text, pattern).date()
            except ValueError:
                continue
        return None
