import unittest

from app.services.invoice_status_resolver import (
    ISSUE_EMITTED_VALUE,
    ISSUE_NO_SAP_COST_VALUE,
    ISSUE_PENDING_VALUE,
    UPLOAD_COMPLETED_VALUE,
    is_issue_completed,
    is_issue_pending,
    is_issue_without_sap_cost,
    is_payment_pending,
    is_upload_completed,
    is_upload_pending,
    resolve_issue_display,
    resolve_persisted_issue_status,
)


class InvoiceStatusResolverTest(unittest.TestCase):

    def test_upload_completed_recognizes_canonical_value(self):
        self.assertTrue(is_upload_completed("Sim"))
        self.assertTrue(is_upload_completed(" sim "))
        self.assertFalse(is_upload_completed("Pendente"))
        self.assertFalse(is_upload_completed(""))

    def test_upload_pending_requires_nfse_and_incomplete_upload(self):
        self.assertTrue(
            is_upload_pending(nfse_number="500", upload_status="Pendente")
        )
        self.assertFalse(
            is_upload_pending(nfse_number="500", upload_status=UPLOAD_COMPLETED_VALUE)
        )
        self.assertFalse(is_upload_pending(nfse_number="", upload_status="Pendente"))

    def test_payment_pending_requires_nfse_and_pending_token(self):
        self.assertTrue(
            is_payment_pending(nfse_number="500", payment_status="Pendente")
        )
        self.assertFalse(
            is_payment_pending(nfse_number="500", payment_status="Pago")
        )
        self.assertFalse(is_payment_pending(nfse_number="", payment_status="Pendente"))

    def test_emitida_when_nfse_exists(self):
        self.assertTrue(is_issue_completed(nfse_number="38839", service_value=0))
        self.assertEqual(
            resolve_issue_display(nfse_number="38839", service_value=0),
            ISSUE_EMITTED_VALUE,
        )
        self.assertEqual(
            resolve_persisted_issue_status(nfse_number="38839", service_value=894.25),
            ISSUE_EMITTED_VALUE,
        )

    def test_emissao_pendente_when_sap_value_without_nfse(self):
        self.assertTrue(is_issue_pending(nfse_number="", service_value=894.25))
        self.assertFalse(is_issue_pending(nfse_number="38839", service_value=894.25))
        self.assertEqual(
            resolve_issue_display(nfse_number="", service_value=894.25),
            ISSUE_PENDING_VALUE,
        )

    def test_sem_custo_sap_when_no_nfse_and_no_value(self):
        self.assertTrue(is_issue_without_sap_cost(nfse_number="", service_value=0))
        self.assertFalse(is_issue_without_sap_cost(nfse_number="", service_value=10))
        self.assertEqual(
            resolve_issue_display(nfse_number="", service_value=0),
            ISSUE_NO_SAP_COST_VALUE,
        )


if __name__ == "__main__":
    unittest.main()
