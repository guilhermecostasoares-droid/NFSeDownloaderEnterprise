import os
import tempfile
import unittest

import pandas as pd
from app.services.service_invoice_import_service import ServiceInvoiceImportService


class ServiceInvoiceImportServiceTest(unittest.TestCase):
    def test_imports_current_issuer_spreadsheet_format(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "modelo_emissao.xlsx")
            pd.DataFrame(
                [
                    {
                        "NF": "1924999",
                        "CNPJ Tomador": "17.469.701/0028-97",
                        "Serviço": "16.02",
                        "Vlr Custo Corrigido": "227,92",
                        "Transporte": "6102277589",
                        "Obs": "Descrição do serviço",
                        "Status": "Com TR",
                        "Serviço Nacional": "160201",
                        "Related NFSeNephos": "",
                        "Leitura NF-e": "31250517469701000981878571153863436260081664",
                    }
                ]
            ).to_excel(path, index=False)

            rows = ServiceInvoiceImportService().load(path)

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].customer_invoice, "1924999")
        self.assertEqual(rows[0].customer_document, "17.469.701/0028-97")
        self.assertEqual(rows[0].municipal_service, "16.02")
        self.assertEqual(rows[0].national_service, "160201")
        self.assertEqual(rows[0].service_value, 227.92)


if __name__ == "__main__":
    unittest.main()
