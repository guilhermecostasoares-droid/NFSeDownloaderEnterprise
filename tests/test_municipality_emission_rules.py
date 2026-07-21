import unittest

from app.services.municipality_emission_rules import (
    explain_sefin_municipality_error,
    national_emitter_block_message,
)


class MunicipalityEmissionRulesTest(unittest.TestCase):
    def test_joao_monlevade_is_blocked_for_national_emitter(self):
        message = national_emitter_block_message("3136207")
        self.assertIsNotNone(message)
        self.assertIn("João Monlevade", message)
        self.assertIn("Portal municipal", message)

    def test_other_municipality_not_preblocked(self):
        self.assertIsNone(national_emitter_block_message("3106200"))

    def test_explain_e0037_for_joao_monlevade(self):
        explained = explain_sefin_municipality_error(
            "SEFIN HTTP 400: E0037 — convênio municipal",
            "3136207",
        )
        self.assertIn("Emissor Nacional", explained)
        self.assertIn("Portal municipal", explained)


if __name__ == "__main__":
    unittest.main()
