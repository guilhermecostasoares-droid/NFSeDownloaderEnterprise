import unittest
from datetime import date

from app.automation.nfse.invoice_utils import (
    find_invoice,
    key_matches_number,
    normalize_number,
    safe_filename,
    xml_identity,
)
from app.models.entities.invoice_request import InvoiceRequest

ACCESS_KEY = "31362071225284506000443260000003908926060003348089"
NFSE_XML = f"""<?xml version="1.0" encoding="UTF-8"?>
<NFSe xmlns="http://www.sped.fazenda.gov.br/nfse">
  <infNFSe Id="NFS{ACCESS_KEY}">
    <nNFSe>39089</nNFSe>
    <dhProc>2026-06-15T10:00:00-03:00</dhProc>
  </infNFSe>
</NFSe>""".encode()


class InvoiceUtilsTest(unittest.TestCase):
    def test_key_matches_number_from_access_key(self):
        self.assertTrue(key_matches_number(ACCESS_KEY, "000039089"))
        self.assertFalse(key_matches_number(ACCESS_KEY, "000039088"))

    def test_normalize_number_strips_leading_zeros(self):
        self.assertEqual(normalize_number("000123"), "123")
        self.assertEqual(normalize_number(""), "0")

    def test_safe_filename_removes_invalid_characters(self):
        self.assertEqual(safe_filename("NF 123/456"), "NF_123_456")

    def test_xml_identity_and_find_invoice(self):
        identity = xml_identity(NFSE_XML)
        invoice = InvoiceRequest("000039089", 2, date(2026, 6, 15))
        self.assertEqual(identity["access_key"], ACCESS_KEY)
        self.assertIs(find_invoice([invoice], identity), invoice)


if __name__ == "__main__":
    unittest.main()
