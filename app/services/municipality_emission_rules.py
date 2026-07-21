"""Regras de município para emissão nacional vs portal municipal."""

from __future__ import annotations

# Municípios que geram NFS-e no padrão nacional via portal próprio,
# mas NÃO aceitam DPS pelo Emissor/WebService Nacional (SEFIN).
# Fonte: documentação de prefeituras / provedores (Emissor Nacional = Não).
MUNICIPALITIES_WITHOUT_NATIONAL_EMITTER = {
    "3136207": "João Monlevade/MG",
}


def national_emitter_block_message(municipality_code: str) -> str | None:
    code = "".join(ch for ch in str(municipality_code or "") if ch.isdigit())
    name = MUNICIPALITIES_WITHOUT_NATIONAL_EMITTER.get(code)
    if not name:
        return None
    return (
        f"O município {name} (IBGE {code}) está no Ambiente Nacional, "
        "mas não aderiu ao Emissor Nacional.\n\n"
        "Por isso a SEFIN rejeita a DPS com o erro E0037 "
        "(município inexistente no cadastro de convênio para emissão via API).\n\n"
        "Use a emissão pelo Portal municipal João Monlevade "
        "(Gestão → Emitir → Portal municipal)."
    )


def explain_sefin_municipality_error(message: str, municipality_code: str = "") -> str:
    text = str(message or "")
    if "E0037" not in text and "convênio municipal" not in text.lower():
        return text
    blocked = national_emitter_block_message(municipality_code)
    if blocked:
        return blocked
    return (
        f"{text}\n\n"
        "O município informado em Configurações não está habilitado "
        "para emissão pelo WebService Nacional (SEFIN).\n"
        "Confira o código IBGE ou use o portal municipal da prefeitura."
    )
