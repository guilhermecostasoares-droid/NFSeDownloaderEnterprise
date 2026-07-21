from pathlib import Path

for label in ("movimentacoes", "base"):
    html = Path(f"scripts/manual/_html_{label}.html").read_text(encoding="utf-8", errors="replace")
    idx = html.find("var items =")
    print("====", label, "idx", idx)
    if idx >= 0:
        snip = html[idx : idx + 5000]
        Path(f"scripts/manual/_items_snip_{label}.txt").write_text(snip, encoding="utf-8")
        print(snip[:1500])
        print("---")
