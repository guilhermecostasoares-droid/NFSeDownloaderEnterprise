import re
import urllib.request
from pathlib import Path

out = Path(__file__).resolve().parents[2] / "docs"
url = "https://mg-joaomonlevade-pm-nfs-backend.cloud.el.com.br:443/nfse/NfseWSService?xsd=1"
body = urllib.request.urlopen(url, timeout=30).read()
(out / "jm_nfse_xsd.xml").write_bytes(body)
text = body.decode("utf-8", "replace")
print("bytes", len(body))
for pattern in ("GerarNfse", "outputXML", "nfseCabecMsg", "nfseDadosMsg", "complexType"):
    print(pattern, text.count(pattern))

# Print GerarNfse-related schema chunks
for match in re.finditer(r".{0,80}GerarNfse.{0,500}", text):
    print("---")
    print(match.group())
