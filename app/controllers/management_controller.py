from pathlib import Path

import pandas as pd
from PySide6.QtCore import QObject, Signal

from app.automation.nfse.management_sync_worker import ManagementSyncWorker
from app.automation.sap.management_upload_worker import ManagementUploadWorker
from app.services.municipal_transport_template_export_service import (
    MunicipalTransportTemplateExportService,
)
from app.services.nfse_xml_management_service import NfseXmlManagementService


class ManagementController(QObject):
    login_required = Signal(str)
    progress = Signal(int, int, str)
    item_completed = Signal(dict)
    log = Signal(str, str)
    completed = Signal(dict)
    failed = Signal(str)
    cancelled = Signal()
    running_changed = Signal(bool)

    def __init__(self, container):
        super().__init__()
        self.container = container
        self.worker = None
        self.xml_parser = NfseXmlManagementService()
        self.municipal_transport_export = MunicipalTransportTemplateExportService()

    def list_records(self, term="", filters=None):
        filters = dict(filters or {})
        filters["term"] = term
        if any(str(value or "").strip() for value in filters.values()):
            return self.container.service_invoice_repository.filter_records(filters)
        return self.container.service_invoice_repository.last()

    def import_spreadsheet(self, file_path):
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError("Planilha nao encontrada.")
        if path.suffix.lower() in {".csv", ".tsv"}:
            sep = "\t" if path.suffix.lower() == ".tsv" else None
            dataframe = pd.read_csv(path, sep=sep, dtype=str, engine="python")
        else:
            excel = pd.ExcelFile(path)
            sheet_name = "XML" if "XML" in excel.sheet_names else excel.sheet_names[0]
            dataframe = pd.read_excel(path, sheet_name=sheet_name, dtype=str)
        dataframe = dataframe.fillna("")
        if dataframe.empty:
            raise ValueError("A planilha esta vazia.")

        columns = {self._normalize(column): column for column in dataframe.columns}

        def col(*names):
            for name in names:
                match = columns.get(self._normalize(name))
                if match:
                    return match
            return None

        records = []
        for index, row in dataframe.iterrows():
            customer_invoice_col = col("NF cliente", "NF", "Nota fiscal", "Referencia", "Referência")
            if not customer_invoice_col:
                raise ValueError("A planilha precisa ter a coluna 'NF cliente', 'NF' ou 'Referencia'.")
            customer_invoice = self._clean(row.get(customer_invoice_col, ""))
            if not customer_invoice:
                continue
            records.append(
                {
                    "customer_invoice": customer_invoice,
                    "customer_document": self._clean(row.get(col("CNPJ Tomador", "Tomador", "Cnpj10") or "", "")),
                    "municipal_service": self._clean(row.get(col("Servico", "Serviço", "CodigoTributacaoMunicipio") or "", "")),
                    "national_service": self._clean(row.get(col("Servico Nacional", "Serviço Nacional") or "", "")),
                    "service_value": self._money(row.get(col("Valor", "Vlr Custo Corrigido", "ValorServicos") or "", "")),
                    "transport_code": self._clean(row.get(col("Transporte", "TR") or "", "")),
                    "description": self._clean(row.get(col("Obs", "Descricao", "Descrição", "Detalhes", "Discriminacao") or "", "")),
                    "source_row": self._int(row.get(col("Linha") or "", "")) or int(index) + 2,
                    "source_file": str(path.resolve()),
                    "nfse_number": self._clean(row.get(col("NFS-e emitida", "NFS-e", "Numero NFS-e", "Número NFS-e", "Numero") or "", "")),
                    "nfse_access_key": self._clean(row.get(col("Chave NFS-e", "Chave NFSe", "Chave de acesso") or "", "")),
                    "verification_code": self._clean(row.get(col("CodigoVerificacao", "Codigo Verificacao", "Código Verificação") or "", "")),
                    "issue_date": self._date(row.get(col("DataEmissao", "Data emissao", "Data emissão", "Data de emissao", "Data de emissão") or "", "")),
                    "customer_invoice_issue_date": self._date(row.get(col("Data NF cliente", "Data emissao NF cliente", "Data emissão NF cliente", "Data de emissao da nota fiscal do cliente", "Data de emissão da nota fiscal do cliente") or "", "")),
                    "competence": self._clean(row.get(col("Competencia", "Competência") or "", "")),
                    "provider_document": self._clean(row.get(col("Cnpj", "CNPJ Prestador") or "", "")),
                    "provider_name": self._clean(row.get(col("RazaoSocial", "Razao Social Prestador", "Razão Social Prestador") or "", "")),
                    "customer_name": self._clean(row.get(col("RazaoSocial12", "Razao social", "Razão social", "Cliente") or "", "")),
                    "issue_status": self._clean(row.get(col("Status", "Emissao", "Emissão", "Status19") or "", "")) or "Importada",
                    "issue_details": self._clean(row.get(col("Detalhes") or "", "")),
                    "net_value": self._money(row.get(col("ValorLiquidoNfse", "Valor Liquido", "Valor Líquido") or "", "")),
                    "iss_value": self._money(row.get(col("ValorIss", "ValorIss7") or "", "")),
                    "center": self._clean(row.get(col("Centro") or "", "")),
                    "vehicle_plate": self._clean(row.get(col("Placa", "Placa veiculo", "Placa veículo", "Placa do veiculo", "Placa do veículo") or "", "")),
                    "model": self._clean(row.get(col("Modelo") or "", "")),
                    "management_group": self._clean(row.get(col("Grupo", "Gestao", "Gestão", "Tipo gestao", "Tipo gestão") or "", "")),
                    "management_tag": self._clean(row.get(col("Tag", "Categoria") or "", "")),
                    "source_kind": "XMLNFSE" if "Numero" in dataframe.columns and "Discriminacao" in dataframe.columns else "Planilha",
                    "xml_path": self._clean(row.get(col("XML Path", "Arquivo XML") or "", "")),
                    "pdf_path": self._clean(row.get(col("PDF Path", "Arquivo PDF") or "", "")),
                    "upload_status": self._clean(row.get(col("Upload") or "", "")),
                }
            )
        self.container.service_invoice_repository.upsert_many_values(records)
        return len(records)

    def sync_xml_folder(self, folder_path=None):
        folder = Path(folder_path or self.container.config.get("xml_folder", "downloads/xml"))
        if not folder.exists():
            raise FileNotFoundError("Pasta de XMLs nao encontrada.")
        records = []
        errors = 0
        for path in sorted(folder.glob("*.xml")):
            try:
                records.append(self.xml_parser.parse_file(path).as_record())
            except Exception:
                errors += 1
        self.container.service_invoice_repository.upsert_many_values(records)
        return {"processed": len(records) + errors, "imported": len(records), "errors": errors}

    def update_record(self, record_id, values):
        self.container.service_invoice_repository.update_management_fields(record_id, values)

    def export_municipal_transport_template(self, records, output_path):
        return self.municipal_transport_export.export(records, output_path)

    def update_customer_invoice_date_from_description(self, record):
        issue_date = self.xml_parser.customer_invoice_date_from_description(
            record.description
        )
        if issue_date is None:
            return False
        self.container.service_invoice_repository.update_management_fields(
            record.id,
            {"customer_invoice_issue_date": issue_date},
        )
        return True

    def update_filtered_customer_invoice_dates(self, records):
        updated = 0
        skipped = 0
        for record in records:
            if self.update_customer_invoice_date_from_description(record):
                updated += 1
            else:
                skipped += 1
        return {"updated": updated, "skipped": skipped}

    def start_portal_scan(self, certificate_path, certificate_password, reset_nsu=False):
        if self.is_running():
            raise RuntimeError("Ja existe uma varredura de gestao em execucao.")
        if not certificate_path:
            raise ValueError("Selecione o arquivo do certificado digital A1 (.pfx ou .p12).")
        if not Path(certificate_path).is_file():
            raise ValueError("O arquivo do certificado selecionado nao foi encontrado.")
        if not certificate_password:
            raise ValueError("Digite a senha do certificado digital.")

        config = self.container.config
        root = Path(config.get("download_folder", "downloads")).resolve()
        options = {
            "xml_folder": str(Path(config.get("xml_folder", root / "xml")).resolve()),
            "timeout": int(config.get("timeout", 30000)),
            "api_interval": float(config.get("api_interval", 1.0)),
            "last_nsu": 0 if reset_nsu else int(config.get("management_adn_last_nsu", 0)),
        }
        config.set("certificate_path", str(Path(certificate_path).resolve()))
        self.worker = ManagementSyncWorker(
            options,
            certificate_path,
            certificate_password,
            self,
        )
        self.worker.xml_found.connect(self._save_xml_record)
        self.worker.progress.connect(self.progress)
        self.worker.log.connect(self.log)
        self.worker.completed.connect(self._on_completed)
        self.worker.failed.connect(self._on_failed)
        self.worker.cancelled.connect(self._on_cancelled)
        self.worker.checkpoint.connect(self._save_checkpoint)
        self.worker.finished.connect(lambda: self.running_changed.emit(False))
        self.running_changed.emit(True)
        self.worker.start()

    def start_logistics_status_check(self, records):
        self._start_logistics_worker(records, "check")

    def start_logistics_upload(self, records):
        uploadable = [
            record
            for record in records
            if str(record.upload_status or "").strip().lower() != "sim"
        ]
        if not uploadable:
            raise ValueError("Nao ha registros pendentes de upload no intervalo filtrado.")
        self._start_logistics_worker(uploadable, "upload")

    def cancel(self):
        if self.is_running():
            self.worker.cancel()

    def is_running(self):
        return self.worker is not None and self.worker.isRunning()

    def _save_xml_record(self, record):
        self.container.service_invoice_repository.upsert_values(**record)

    def _start_logistics_worker(self, records, action):
        if self.is_running():
            raise RuntimeError("Ja existe uma acao de gestao em execucao.")
        records = list(records or [])
        if not records:
            raise ValueError("Nao ha registros no intervalo filtrado.")
        dates = [
            record.customer_invoice_issue_date
            for record in records
            if record.customer_invoice_issue_date is not None
        ]
        config = self.container.config
        root = Path(config.get("download_folder", "downloads")).resolve()
        options = {
            "download_folder": str(root),
            "timeout": int(config.get("timeout", 30000)),
            "login_timeout": int(config.get("login_timeout", 300000)),
            "browser_channel": config.get("browser_channel", "msedge"),
            "sap_portal_url": config.get(
                "sap_portal_url",
                "https://portallogistica.arcelormittal.com.br/sap/bc/ui5_ui5/"
                "SAP/ZBMTM_COLL_PORT/index.html?sap-client=310&sap-language=PT",
            ),
            "filter_start_date": min(dates) if dates else None,
            "filter_end_date": max(dates) if dates else None,
        }
        self.worker = ManagementUploadWorker(records, options, action, self)
        self.worker.login_required.connect(self.login_required)
        self.worker.progress.connect(self.progress)
        self.worker.item_completed.connect(self._save_upload_result)
        self.worker.item_completed.connect(self.item_completed)
        self.worker.log.connect(self.log)
        self.worker.completed.connect(self._on_completed)
        self.worker.failed.connect(self._on_failed)
        self.worker.cancelled.connect(self._on_cancelled)
        self.worker.finished.connect(lambda: self.running_changed.emit(False))
        self.running_changed.emit(True)
        self.worker.start()

    def _save_upload_result(self, result):
        if result.get("status") == "Ignorado":
            return
        self.container.service_invoice_repository.update_upload_status(
            result.get("id"),
            result.get("upload_status", ""),
            result.get("details", ""),
        )

    def _on_completed(self, stats):
        self.completed.emit(stats)

    def _on_failed(self, message):
        self.failed.emit(message)

    def _on_cancelled(self):
        self.cancelled.emit()

    def _save_checkpoint(self, nsu):
        self.container.config.set("management_adn_last_nsu", int(nsu))

    @staticmethod
    def _normalize(value):
        text = str(value or "").strip().lower()
        replacements = str.maketrans("áàâãéêíóôõúçÁÀÂÃÉÊÍÓÔÕÚÇ", "aaaaeeioooucAAAAEEIOOOUC")
        return " ".join(text.translate(replacements).split())

    @staticmethod
    def _clean(value):
        text = str(value or "").strip()
        if text.endswith(".0") and text[:-2].isdigit():
            return text[:-2]
        return "" if text.lower() == "nan" else text

    @classmethod
    def _money(cls, value):
        text = cls._clean(value).replace("R$", "").replace(" ", "")
        if not text:
            return 0.0
        if "," in text and "." in text:
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", ".")
        try:
            return round(float(text), 2)
        except ValueError:
            return 0.0

    @classmethod
    def _int(cls, value):
        text = cls._clean(value)
        if not text:
            return None
        try:
            return int(float(text))
        except ValueError:
            return None

    @classmethod
    def _date(cls, value):
        text = cls._clean(value)
        if not text:
            return None
        try:
            return pd.to_datetime(text).date()
        except Exception:
            return None
