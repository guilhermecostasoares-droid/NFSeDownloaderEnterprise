import tempfile
import unittest
from pathlib import Path

from app.services.rps_numbering import (
    extract_rps_number_from_xml,
    find_max_rps_in_folder,
)


class RpsNumberingTest(unittest.TestCase):
    def test_extract_from_abrasf_xml(self):
        xml = """<?xml version="1.0"?>
        <GerarNfseResposta xmlns="http://www.abrasf.org.br/nfse.xsd">
          <ListaNfse><CompNfse><Nfse><InfNfse>
            <DeclaracaoPrestacaoServico>
              <InfDeclaracaoPrestacaoServico>
                <Rps><IdentificacaoRps>
                  <Numero>39263</Numero><Serie>1</Serie><Tipo>1</Tipo>
                </IdentificacaoRps></Rps>
              </InfDeclaracaoPrestacaoServico>
            </DeclaracaoPrestacaoServico>
          </InfNfse></Nfse></CompNfse></ListaNfse>
        </GerarNfseResposta>"""
        self.assertEqual(extract_rps_number_from_xml(xml), 39263)

    def test_find_max_in_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "a.xml").write_text(
                "<IdentificacaoRps><Numero>10</Numero></IdentificacaoRps>",
                encoding="utf-8",
            )
            (folder / "b.xml").write_text(
                "<IdentificacaoRps><Numero>25</Numero></IdentificacaoRps>",
                encoding="utf-8",
            )
            self.assertEqual(find_max_rps_in_folder(folder), 25)


if __name__ == "__main__":
    unittest.main()
