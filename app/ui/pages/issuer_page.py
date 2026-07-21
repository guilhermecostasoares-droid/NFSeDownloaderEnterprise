from pathlib import Path

import pandas as pd
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.ui.components.data_table import DataTable


class IssuerPage(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.row_by_invoice = {}
        self._build_ui()
        self._connect_events()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel("Emissor de NFS-e")
        title.setStyleSheet("font-size:22px; font-weight:bold;")
        layout.addWidget(title)

        help_text = QLabel(
            "Importe a planilha de emissão e escolha o canal. "
            "Para João Monlevade use o WebService municipal ABRASF "
            "(certificado A1) ou o portal no navegador."
        )
        help_text.setWordWrap(True)
        layout.addWidget(help_text)

        actions = QHBoxLayout()
        self.import_button = QPushButton("Importar planilha de emissão")
        self.municipal_ws_button = QPushButton("Emitir pelo WebService municipal")
        self.portal_button = QPushButton("Emitir pelo portal João Monlevade")
        self.webservice_button = QPushButton("Emitir pelo WebService Nacional")
        self.export_button = QPushButton("Exportar resultado")
        self.cancel_button = QPushButton("Cancelar")
        self.municipal_ws_button.setEnabled(False)
        self.portal_button.setEnabled(False)
        self.webservice_button.setEnabled(False)
        self.export_button.setEnabled(False)
        self.cancel_button.setEnabled(False)
        actions.addWidget(self.import_button)
        actions.addWidget(self.municipal_ws_button)
        actions.addWidget(self.portal_button)
        actions.addWidget(self.webservice_button)
        actions.addWidget(self.export_button)
        actions.addWidget(self.cancel_button)
        actions.addStretch()
        layout.addLayout(actions)

        cert_row = QHBoxLayout()
        self.certificate_edit = QLineEdit()
        self.certificate_edit.setPlaceholderText(
            "Certificado A1 (.pfx / .p12) para webservices"
        )
        self.certificate_edit.setText(
            str(self.controller.container.config.get("certificate_path", "") or "")
        )
        self.certificate_button = QPushButton("Escolher certificado")
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("Senha do certificado")
        self.password_edit.setMaximumWidth(180)
        cert_row.addWidget(self.certificate_edit, 1)
        cert_row.addWidget(self.certificate_button)
        cert_row.addWidget(self.password_edit)
        layout.addLayout(cert_row)

        self.file_label = QLabel("Nenhuma planilha importada.")
        self.file_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.file_label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        layout.addWidget(self.progress)

        self.status_label = QLabel("Aguardando planilha de emissão.")
        layout.addWidget(self.status_label)

        self.table = DataTable(
            [
                "NF cliente",
                "CNPJ Tomador",
                "Serviço",
                "Serviço Nacional",
                "Valor",
                "Transporte",
                "Linha",
                "NFS-e emitida",
                "Status",
                "Detalhes",
            ]
        )
        layout.addWidget(self.table)

    def _connect_events(self):
        self.import_button.clicked.connect(self._choose_file)
        self.certificate_button.clicked.connect(self._choose_certificate)
        self.municipal_ws_button.clicked.connect(self._start_municipal_webservice)
        self.portal_button.clicked.connect(self._start_municipal_portal)
        self.webservice_button.clicked.connect(self._start_national_webservice)
        self.export_button.clicked.connect(self._export_results)
        self.cancel_button.clicked.connect(self.controller.cancel)
        self.controller.imported.connect(self._show_requests)
        self.controller.login_required.connect(self._show_login_message)
        self.controller.progress.connect(self._show_progress)
        self.controller.item_completed.connect(self._show_result)
        self.controller.log.connect(self._show_log)
        self.controller.failed.connect(self._show_error)
        self.controller.completed.connect(self._completed)
        self.controller.cancelled.connect(self._cancelled)
        self.controller.running_changed.connect(self._set_running)

    def _choose_certificate(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar certificado A1",
            "",
            "Certificado A1 (*.pfx *.p12)",
        )
        if file_path:
            self.certificate_edit.setText(file_path)

    def _choose_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Importar planilha de emissão de NFS-e",
            "",
            "Planilhas (*.xlsx *.xlsm *.csv *.tsv *.xls)",
        )
        if not file_path:
            return
        try:
            self.controller.import_spreadsheet(file_path)
        except Exception as error:
            QMessageBox.critical(self, "Planilha inválida", str(error))

    def _show_requests(self, requests, file_path):
        self.file_label.setText(f"{Path(file_path).name} — {len(requests)} nota(s) para emitir")
        self.table.setSortingEnabled(False)
        self.table.clear_rows()
        self.row_by_invoice.clear()
        for request in requests:
            self.table.add_row(
                [
                    request.customer_invoice,
                    request.customer_document,
                    request.municipal_service,
                    request.national_service,
                    f"{request.service_value:.2f}",
                    request.transport_code,
                    request.source_row,
                    request.related_nfse,
                    "Pendente",
                    "",
                ]
            )
            self.row_by_invoice[request.customer_invoice] = self.table.rowCount() - 1
        self.table.setSortingEnabled(True)
        self.portal_button.setEnabled(True)
        self.municipal_ws_button.setEnabled(True)
        self.webservice_button.setEnabled(True)
        self.export_button.setEnabled(True)
        self.status_label.setText("Planilha pronta para emissão.")
        self.progress.setValue(0)

    def _start_municipal_portal(self):
        if not self._confirm_real_issue("portal municipal de João Monlevade"):
            return
        try:
            self._reset_statuses()
            self.controller.start_municipal_portal()
        except Exception as error:
            QMessageBox.warning(self, "Não foi possível iniciar", str(error))

    def _start_municipal_webservice(self):
        if not self._confirm_real_issue("WebService municipal ABRASF"):
            return
        try:
            self._reset_statuses()
            self.controller.start_municipal_webservice(
                certificate_path=self.certificate_edit.text().strip(),
                certificate_password=self.password_edit.text(),
            )
            self.password_edit.clear()
        except Exception as error:
            QMessageBox.warning(self, "Não foi possível iniciar", str(error))

    def _start_national_webservice(self):
        if not self._confirm_real_issue("WebService Nacional (SEFIN)"):
            return
        try:
            self._reset_statuses()
            self.controller.start_national_webservice(
                certificate_path=self.certificate_edit.text().strip(),
                certificate_password=self.password_edit.text(),
            )
            self.password_edit.clear()
        except Exception as error:
            QMessageBox.warning(self, "Não foi possível iniciar", str(error))

    def _confirm_real_issue(self, channel: str) -> bool:
        return (
            QMessageBox.question(
                self,
                "Confirmar emissão de NFS-e",
                "Esta operação pode emitir notas fiscais reais.\n\n"
                f"Canal selecionado: {channel}.\n\n"
                "Deseja iniciar a fila de emissão?",
            )
            == QMessageBox.StandardButton.Yes
        )

    def _reset_statuses(self):
        self.table.setSortingEnabled(False)
        for row in range(self.table.rowCount()):
            self.table.item(row, 7).setText("")
            self.table.item(row, 8).setText("Pendente")
            self.table.item(row, 9).setText("")
        self.table.setSortingEnabled(True)

    def _show_login_message(self, url):
        self.status_label.setText("Aguardando o portal municipal ficar pronto...")
        QMessageBox.information(
            self,
            "Portal municipal",
            "Conclua o login no navegador aberto, se necessário.\n\n"
            "O programa continuará automaticamente quando a tela de emissão estiver pronta.",
        )

    def _show_progress(self, current, total, customer_invoice):
        percent = int((current / total) * 100) if total else 0
        self.progress.setValue(percent)
        self.status_label.setText(
            f"Emitindo NF cliente {customer_invoice} — {current} de {total}."
        )

    def _show_result(self, result):
        row = self._find_row(result.get("customer_invoice", ""))
        if row is None:
            return
        self.table.item(row, 7).setText(result.get("nfse_number", ""))
        self.table.item(row, 8).setText(result.get("status", "Erro"))
        self.table.item(row, 9).setText(result.get("details", ""))
        self._reconcile_missing_nfse_numbers()
        self.export_button.setEnabled(True)

    def _find_row(self, customer_invoice):
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item and item.text() == str(customer_invoice):
                return row
        return None

    def _show_log(self, level, message):
        if level in {"INFO", "SUCCESS", "WARNING"}:
            self.status_label.setText(message)

    def _show_error(self, message):
        self.status_label.setText(message)
        QMessageBox.critical(self, "Falha na emissão", message)

    def _export_results(self):
        if self.table.rowCount() == 0:
            QMessageBox.information(self, "Exportar resultado", "Não há dados para exportar.")
            return
        self._reconcile_missing_nfse_numbers()
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar resultado da emissão",
            "resultado_emissao_nfse.xlsx",
            "Planilha Excel (*.xlsx);;CSV (*.csv)",
        )
        if not file_path:
            return

        headers = [
            self.table.horizontalHeaderItem(column).text()
            for column in range(self.table.columnCount())
        ]
        rows = []
        for row in range(self.table.rowCount()):
            rows.append(
                {
                    headers[column]: (
                        self.table.item(row, column).text()
                        if self.table.item(row, column)
                        else ""
                    )
                    for column in range(self.table.columnCount())
                }
            )

        try:
            dataframe = pd.DataFrame(rows)
            path = Path(file_path)
            if path.suffix.lower() == ".csv":
                dataframe.to_csv(path, index=False, sep=";", encoding="utf-8-sig")
            else:
                if path.suffix.lower() != ".xlsx":
                    path = path.with_suffix(".xlsx")
                dataframe.to_excel(path, index=False)
            QMessageBox.information(
                self,
                "Exportar resultado",
                f"Resultado exportado com sucesso:\n{path}",
            )
        except Exception as error:
            QMessageBox.critical(
                self,
                "Exportar resultado",
                f"Não foi possível exportar o resultado: {error}",
            )

    def _reconcile_missing_nfse_numbers(self):
        rows = []
        for table_row in range(self.table.rowCount()):
            source_line = self._int_item(table_row, 6)
            nfse_number = self._int_item(table_row, 7)
            status = self._text_item(table_row, 8).lower()
            rows.append(
                {
                    "table_row": table_row,
                    "source_line": source_line,
                    "nfse_number": nfse_number,
                    "status": status,
                }
            )

        rows.sort(key=lambda item: (item["source_line"] is None, item["source_line"] or 0))
        self._fill_leading_sequence(rows)
        self._fill_internal_sequence_gaps(rows)
        self._fill_trailing_sequence(rows)

    def _fill_leading_sequence(self, rows):
        first_known_index = next(
            (index for index, row in enumerate(rows) if row["nfse_number"] is not None),
            None,
        )
        if first_known_index is None or first_known_index == 0:
            return
        leading = rows[:first_known_index]
        if not all(row["status"] == "emitida" and row["nfse_number"] is None for row in leading):
            return
        first_number = rows[first_known_index]["nfse_number"]
        if first_number is None or first_number <= len(leading):
            return
        for offset, row in enumerate(reversed(leading), start=1):
            self._set_recovered_nfse_number(row["table_row"], first_number - offset)

    def _fill_internal_sequence_gaps(self, rows):
        known_indexes = [
            index for index, row in enumerate(rows) if row["nfse_number"] is not None
        ]
        for left_index, right_index in zip(known_indexes, known_indexes[1:], strict=False):
            if right_index - left_index <= 1:
                continue
            left_number = rows[left_index]["nfse_number"]
            right_number = rows[right_index]["nfse_number"]
            missing_rows = rows[left_index + 1 : right_index]
            if left_number is None or right_number is None:
                continue
            if right_number - left_number != len(missing_rows) + 1:
                continue
            if not all(
                row["status"] == "emitida" and row["nfse_number"] is None
                for row in missing_rows
            ):
                continue
            for offset, row in enumerate(missing_rows, start=1):
                self._set_recovered_nfse_number(row["table_row"], left_number + offset)

    def _fill_trailing_sequence(self, rows):
        last_known_index = next(
            (
                index
                for index in range(len(rows) - 1, -1, -1)
                if rows[index]["nfse_number"] is not None
            ),
            None,
        )
        if last_known_index is None or last_known_index == len(rows) - 1:
            return
        trailing = rows[last_known_index + 1 :]
        if not all(row["status"] == "emitida" and row["nfse_number"] is None for row in trailing):
            return
        last_number = rows[last_known_index]["nfse_number"]
        if last_number is None:
            return
        for offset, row in enumerate(trailing, start=1):
            self._set_recovered_nfse_number(row["table_row"], last_number + offset)

    def _set_recovered_nfse_number(self, row, number):
        current = self._text_item(row, 7)
        if current:
            return
        self.table.item(row, 7).setText(str(number))
        details = self._text_item(row, 9)
        if "número recuperado" not in details.lower():
            self.table.item(row, 9).setText(
                f"NFS-e {number} emitida. Número recuperado pela sequência da fila."
            )

    def _text_item(self, row, column):
        item = self.table.item(row, column)
        return item.text().strip() if item else ""

    def _int_item(self, row, column):
        text = self._text_item(row, column)
        if not text:
            return None
        try:
            return int(float(text))
        except ValueError:
            return None

    def _completed(self):
        self.status_label.setText("Fila de emissão finalizada.")
        self.progress.setValue(100)

    def _cancelled(self):
        self.status_label.setText("Fila de emissão cancelada.")

    def _set_running(self, running):
        self.import_button.setEnabled(not running)
        ready = not running and bool(self.controller.requests)
        self.municipal_ws_button.setEnabled(ready)
        self.portal_button.setEnabled(ready)
        self.webservice_button.setEnabled(ready)
        self.export_button.setEnabled(not running and self.table.rowCount() > 0)
        self.cancel_button.setEnabled(running)

    def shutdown(self):
        if self.controller.is_running():
            self.controller.cancel()
            self.controller.worker.wait(40000)
