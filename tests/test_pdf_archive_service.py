import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from app.services.pdf_archive_service import (
    copy_pdfs_to_folder,
    partition_records_by_pdf,
    unique_destination,
)


class PdfArchiveServiceTest(unittest.TestCase):
    def test_partitions_ready_and_missing_pdfs(self):
        with tempfile.TemporaryDirectory() as folder:
            ready = Path(folder) / "DANFSe_1.pdf"
            ready.write_bytes(b"%PDF-ready")
            records = [
                SimpleNamespace(pdf_path=str(ready), nfse_number="1"),
                SimpleNamespace(pdf_path="", nfse_number="2"),
                SimpleNamespace(pdf_path=str(Path(folder) / "missing.pdf"), nfse_number="3"),
            ]

            available, missing = partition_records_by_pdf(records)

            self.assertEqual(len(available), 1)
            self.assertEqual(available[0][0].nfse_number, "1")
            self.assertEqual([item.nfse_number for item in missing], ["2", "3"])

    def test_copies_ready_pdfs_and_reports_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            source_dir = Path(folder) / "source"
            destination = Path(folder) / "dest"
            source_dir.mkdir()
            pdf = source_dir / "DANFSe_10.pdf"
            pdf.write_bytes(b"%PDF-10")
            records = [
                SimpleNamespace(pdf_path=str(pdf), nfse_number="10"),
                SimpleNamespace(pdf_path="", nfse_number="11"),
            ]

            result = copy_pdfs_to_folder(records, destination)

            self.assertEqual(result["copied"], 1)
            self.assertEqual(result["missing"], 1)
            self.assertTrue((destination / "DANFSe_10.pdf").is_file())
            self.assertEqual(result["missing_records"][0].nfse_number, "11")

    def test_unique_destination_avoids_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder)
            first = destination / "nota.pdf"
            first.write_bytes(b"a")

            second = unique_destination(destination, "nota.pdf")

            self.assertEqual(second.name, "nota_2.pdf")


if __name__ == "__main__":
    unittest.main()
