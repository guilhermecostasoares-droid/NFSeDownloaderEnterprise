import re
import urllib.request
from pathlib import Path

out = Path(__file__).resolve().parents[2] / "docs"
out.mkdir(exist_ok=True)

urls = {
    "jm_nfse_xsd.xml": (
        "https://mg-joaomonlevade-pm-nfs-backend.cloud.el.com.br:443/nfse/NfseWSService?xsd=1"
    ),
}
for name, url in urls.items():
    body = urllib.request.urlopen(url, timeout=20).read()
    (out / name).write_bytes(body)
    print(name, len(body))
    print(body.decode("utf-8", "replace")[:2500])
    print("====")

wsdl = (out / "jm_nfse_wsdl.xml").read_text(encoding="utf-8")
print("LOCATIONS:")
for item in re.findall(r'location="[^"]+"', wsdl):
    print(item)
print("ACTIONS:")
for item in re.findall(r'soapAction="[^"]+"', wsdl):
    print(item)
