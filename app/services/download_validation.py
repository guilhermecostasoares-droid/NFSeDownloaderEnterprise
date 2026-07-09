"""Validações puras usadas antes de iniciar a fila de downloads."""

from __future__ import annotations

from pathlib import Path


def validate_download_start(
    invoices,
    *,
    certificate_path,
    certificate_password,
    download_xml=True,
    download_pdf=True,
    upload_to_portal=False,
    is_running=False,
):
    if is_running:
        raise RuntimeError("Já existe uma fila de downloads em execução.")
    if not invoices:
        raise ValueError("Importe uma planilha antes de iniciar.")
    if not download_xml and not download_pdf:
        raise ValueError("Selecione XML, PDF ou ambos.")
    if upload_to_portal:
        missing_customer_invoice = [
            invoice.source_row for invoice in invoices if not invoice.customer_invoice
        ]
        missing_customer_invoice_date = [
            invoice.source_row
            for invoice in invoices
            if invoice.customer_invoice_issue_date is None
        ]
        if missing_customer_invoice:
            rows_text = ", ".join(map(str, missing_customer_invoice[:10]))
            suffix = "..." if len(missing_customer_invoice) > 10 else ""
            raise ValueError(
                "Para anexar no portal logístico, informe a coluna "
                "'Nota fiscal do cliente' em todas as linhas. "
                f"Linhas pendentes: {rows_text}{suffix}."
            )
        if missing_customer_invoice_date:
            rows_text = ", ".join(map(str, missing_customer_invoice_date[:10]))
            suffix = "..." if len(missing_customer_invoice_date) > 10 else ""
            raise ValueError(
                "Para anexar no portal logístico, informe a coluna "
                "'Data de emissão da NF cliente' em todas as linhas. "
                f"Linhas pendentes: {rows_text}{suffix}."
            )
    if not certificate_path:
        raise ValueError("Selecione o arquivo do certificado digital A1 (.pfx ou .p12).")
    if not Path(certificate_path).is_file():
        raise ValueError("O arquivo do certificado selecionado não foi encontrado.")
    if not certificate_password:
        raise ValueError("Digite a senha do certificado digital.")
