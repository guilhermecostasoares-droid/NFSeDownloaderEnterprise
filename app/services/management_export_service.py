"""Formatação de linhas exportadas pela tela de gestão."""

from __future__ import annotations

from datetime import date, datetime

from app.services.invoice_status_resolver import resolve_issue_display


def format_date(value: date | None) -> str:
    return value.strftime("%d/%m/%Y") if value else ""


def format_datetime(value: datetime | None) -> str:
    return value.strftime("%d/%m/%Y %H:%M:%S") if value else ""


def management_export_row(record):
    return {
        "NF cliente": record.customer_invoice,
        "Data NF cliente": format_date(record.customer_invoice_issue_date),
        "NFS-e": record.nfse_number,
        "Chave NFS-e": record.nfse_access_key,
        "Data emissao": format_date(record.issue_date),
        "Cod. verificacao": record.verification_code,
        "CNPJ Tomador": record.customer_document,
        "Tomador": record.customer_name,
        "Servico": record.municipal_service,
        "Servico Nacional": record.national_service,
        "Valor": record.service_value,
        "Valor liquido": record.net_value,
        "ISS": record.iss_value,
        "Transporte": record.transport_code,
        "Centro": record.center,
        "Placa": record.vehicle_plate,
        "Modelo": record.model,
        "Grupo": record.management_group,
        "Tag": record.management_tag,
        "Descricao NFS-e": record.description,
        "Emissao": resolve_issue_display(
            nfse_number=record.nfse_number,
            service_value=record.service_value,
            issue_status=record.issue_status,
        ),
        "Pagamento": record.payment_status,
        "XML Path": record.xml_path,
        "PDF Path": record.pdf_path,
        "Upload": record.upload_status,
        "Atualizado em": format_datetime(record.updated_at),
        "Detalhes": record.issue_details,
    }


def download_export_row(record):
    return {
        "Numero NFS-e": record.nfse_number,
        "Chave de acesso": record.nfse_access_key,
        "Data de emissao": format_date(record.issue_date),
        "NF cliente": record.customer_invoice,
        "Data NF cliente": format_date(record.customer_invoice_issue_date),
        "Municipio": "",
    }
