"""Gerador PDF simples sem dependencias externas."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any


class SimplePdfDocument:
    def __init__(self, title: str, *, pagesize: tuple[int, int] = (595, 842)):
        self.title = title
        self.width, self.height = pagesize
        self.lines: list[tuple[str, int, bool]] = []

    def heading(self, text: str) -> None:
        self.lines.append((text, 16, True))
        self.lines.append(("", 10, False))

    def section(self, text: str) -> None:
        self.lines.append(("", 8, False))
        self.lines.append((text, 12, True))

    def text(self, text: Any, *, size: int = 9) -> None:
        for line in _wrap(str(text or ""), width=92):
            self.lines.append((line, size, False))

    def key_values(self, pairs: list[tuple[str, Any]]) -> None:
        for label, value in pairs:
            self.text(f"{label}: {value}")

    def checklist(self, items: list[tuple[str, str]]) -> None:
        for index, (label, value) in enumerate(items, start=1):
            self.text(f"{index:02d}. [{value or ' '}] {label}")

    def table(self, headers: list[str], rows: list[list[Any]], *, limit: int = 60) -> None:
        self.text(" | ".join(headers), size=8)
        self.text("-" * min(110, sum(len(item) + 3 for item in headers)), size=8)
        for row in rows[:limit]:
            self.text(" | ".join(str(value or "") for value in row), size=8)

    def save(self, output: str | Path) -> Path:
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        pages = self._paginate()
        objects: list[bytes] = []
        catalog_id = 1
        pages_id = 2
        font_id = 3
        page_ids: list[int] = []
        content_ids: list[int] = []
        next_id = 4
        for _page in pages:
            page_ids.append(next_id)
            content_ids.append(next_id + 1)
            next_id += 2

        objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
        kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
        objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode())
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

        for page_id, content_id, page_lines in zip(page_ids, content_ids, pages, strict=False):
            content = self._page_stream(page_lines)
            objects.append(
                (
                    f"<< /Type /Page /Parent {pages_id} 0 R "
                    f"/MediaBox [0 0 {self.width} {self.height}] "
                    f"/Resources << /Font << /F1 {font_id} 0 R >> >> "
                    f"/Contents {content_id} 0 R >>"
                ).encode()
            )
            objects.append(
                b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream"
            )

        pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for index, obj in enumerate(objects, start=1):
            offsets.append(len(pdf))
            pdf.extend(f"{index} 0 obj\n".encode())
            pdf.extend(obj)
            pdf.extend(b"\nendobj\n")
        xref = len(pdf)
        pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode())
        pdf.extend(b"0000000000 65535 f \n")
        for offset in offsets[1:]:
            pdf.extend(f"{offset:010d} 00000 n \n".encode())
        pdf.extend(
            (
                f"trailer << /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\n"
                f"startxref\n{xref}\n%%EOF\n"
            ).encode()
        )
        output.write_bytes(bytes(pdf))
        return output

    def _paginate(self) -> list[list[tuple[str, int, bool]]]:
        pages: list[list[tuple[str, int, bool]]] = []
        current: list[tuple[str, int, bool]] = []
        y = self.height - 54
        for line in self.lines:
            size = line[1]
            if y < 54:
                pages.append(current)
                current = []
                y = self.height - 54
            current.append(line)
            y -= max(size + 5, 13)
        if current:
            pages.append(current)
        return pages or [[(self.title, 16, True)]]

    def _page_stream(self, lines: list[tuple[str, int, bool]]) -> bytes:
        commands = ["BT", "50 790 Td"]
        y = self.height - 54
        previous_y = y
        for text, size, bold in lines:
            y_move = y - previous_y
            commands.append(f"0 {y_move} Td")
            commands.append(f"/F1 {size} Tf")
            commands.append(f"({_escape_pdf_text(text.upper() if bold else text)}) Tj")
            previous_y = y
            y -= max(size + 5, 13)
        commands.append("ET")
        return "\n".join(commands).encode("latin-1", errors="replace")


def export_generic_record_pdf(
    *,
    title: str,
    record: dict[str, Any],
    output: str | Path,
    sections: list[tuple[str, list[tuple[str, Any]]]] | None = None,
) -> str:
    doc = SimplePdfDocument(title)
    doc.heading(title)
    doc.text(f"Gerado em: {datetime.now():%d/%m/%Y %H:%M:%S}")
    if sections:
        for section, pairs in sections:
            doc.section(section)
            doc.key_values(pairs)
    else:
        doc.key_values([(key, value) for key, value in record.items() if not str(key).startswith("__")])
    return str(doc.save(output))


def _wrap(text: str, *, width: int) -> list[str]:
    words = text.replace("\n", " ").split()
    if not words:
        return [""]
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= width:
            current = candidate
            continue
        if current:
            lines.append(current)
        current = word
    if current:
        lines.append(current)
    return lines


def _escape_pdf_text(text: str) -> str:
    return str(text or "").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
