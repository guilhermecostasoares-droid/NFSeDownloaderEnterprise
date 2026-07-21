from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.services.service_recipient_service import ServiceRecipientService
from app.ui.components.data_table import DataTable
from app.ui.pages.service_recipient_dialog import ServiceRecipientDialog

TABLE_HEADERS = [
    "Código",
    "CNPJ/CPF",
    "Inscrição municipal",
    "Razão social",
    "Município",
    "UF",
]

CADASTRO_TOPICS = [
    ("Tomadores de Serviço", "service_recipients"),
]

BRAZILIAN_STATES = [
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO",
    "MA", "MT", "MS", "MG", "PA", "PB", "PR", "PE", "PI",
    "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO",
]


class CadastrosPage(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.current_recipients = []
        self.setObjectName("CadastrosPage")
        self._build_ui()
        self._connect_events()
        self._show_filter_prompt()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        header = QHBoxLayout()
        title_block = QVBoxLayout()
        title_block.setSpacing(4)
        title = QLabel("Cadastros")
        title.setObjectName("CadastrosTitle")
        title.setStyleSheet("font-size: 22px; font-weight: 700; color: #1a2332;")
        subtitle = QLabel(
            "Cadastros auxiliares da aplicação — gerencie tomadores de serviço "
            "utilizados na emissão e gestão de NFS-e."
        )
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("color: #5c6778; font-size: 13px;")
        title_block.addWidget(title)
        title_block.addWidget(subtitle)
        header.addLayout(title_block, 1)

        self.count_badge = QLabel("0 tomadores")
        self.count_badge.setObjectName("CadastrosCountBadge")
        self.count_badge.setAlignment(Qt.AlignCenter)
        self.count_badge.setStyleSheet(
            "background: #eef4fc; color: #2e86de; font-weight: 600; "
            "padding: 8px 16px; border-radius: 20px; min-width: 100px;"
        )
        header.addWidget(self.count_badge, 0, Qt.AlignTop)
        layout.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(16)

        nav_panel = QFrame()
        nav_panel.setObjectName("CadastrosNavPanel")
        nav_panel.setFixedWidth(240)
        nav_layout = QVBoxLayout(nav_panel)
        nav_layout.setContentsMargins(12, 12, 12, 12)
        nav_layout.setSpacing(8)

        nav_title = QLabel("Tópicos")
        nav_title.setStyleSheet("font-weight: 600; color: #1a2332;")
        nav_layout.addWidget(nav_title)

        self.topic_list = QListWidget()
        self.topic_list.setObjectName("CadastrosTopicList")
        for label, key in CADASTRO_TOPICS:
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, key)
            self.topic_list.addItem(item)
        nav_layout.addWidget(self.topic_list, 1)
        body.addWidget(nav_panel)

        self.topic_stack = QStackedWidget()
        self.recipients_panel = self._build_recipients_panel()
        self.topic_stack.addWidget(self.recipients_panel)
        body.addWidget(self.topic_stack, 1)
        layout.addLayout(body, 1)

        self.topic_list.setCurrentRow(0)

    def _build_recipients_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Buscar por código, CNPJ, razão social ou município…")
        self.search_edit.setMinimumHeight(38)
        self.search_edit.setClearButtonEnabled(True)

        self.new_button = QPushButton("Novo")
        self.edit_button = QPushButton("Editar")
        self.delete_button = QPushButton("Excluir")
        self.refresh_button = QPushButton("Atualizar")

        for button in (
            self.new_button,
            self.edit_button,
            self.delete_button,
            self.refresh_button,
        ):
            button.setMinimumHeight(38)
            button.setCursor(Qt.PointingHandCursor)

        toolbar.addWidget(self.search_edit, 1)
        self.uf_filter = QComboBox()
        self.uf_filter.setMinimumWidth(110)
        self.uf_filter.addItem("UF: (todos)", "")
        for value in BRAZILIAN_STATES:
            self.uf_filter.addItem(f"UF: {value}", value)
        self.uf_filter.setToolTip("Filtrar por UF")
        toolbar.addWidget(self.uf_filter)
        self.document_kind_filter = QComboBox()
        self.document_kind_filter.addItem("Documento: todos", "")
        self.document_kind_filter.addItem("Documento: CNPJ", "cnpj")
        self.document_kind_filter.addItem("Documento: CPF", "cpf")
        toolbar.addWidget(self.document_kind_filter)
        toolbar.addWidget(self.new_button)
        toolbar.addWidget(self.edit_button)
        toolbar.addWidget(self.delete_button)
        toolbar.addWidget(self.refresh_button)
        layout.addLayout(toolbar)

        self.table = DataTable(TABLE_HEADERS)
        self.table.setMinimumHeight(420)
        layout.addWidget(self.table, 1)

        self.status_label = QLabel("Carregando tomadores…")
        self.status_label.setStyleSheet("color: #5c6778; font-size: 12px;")
        layout.addWidget(self.status_label)
        return panel

    def _connect_events(self):
        self.topic_list.currentRowChanged.connect(self.topic_stack.setCurrentIndex)
        self.search_edit.returnPressed.connect(self.refresh)
        self.search_edit.textChanged.connect(self._on_search_changed)
        self.uf_filter.currentIndexChanged.connect(self.refresh)
        self.document_kind_filter.currentIndexChanged.connect(self.refresh)
        self.new_button.clicked.connect(self.create_recipient)
        self.edit_button.clicked.connect(self.edit_selected_recipient)
        self.delete_button.clicked.connect(self.delete_selected_recipient)
        self.refresh_button.clicked.connect(self.refresh)
        self.table.doubleClicked.connect(self._edit_selected_from_table)

    def _on_search_changed(self):
        if not self.search_edit.text().strip():
            if self._has_filters():
                self.refresh()
            else:
                self._show_filter_prompt()

    def _has_filters(self):
        return any(
            [
                self.search_edit.text().strip(),
                self.uf_filter.currentData(),
                self.document_kind_filter.currentData(),
            ]
        )

    def refresh(self):
        term = self.search_edit.text().strip()
        uf = str(self.uf_filter.currentData() or "").strip().upper()
        document_kind = str(self.document_kind_filter.currentData() or "").strip()
        if not self._has_filters():
            self._show_filter_prompt()
            return
        recipients = self.controller.list_recipients(
            term=term,
            state=uf,
            document_kind=document_kind,
            limit=500,
        )
        self.current_recipients = recipients
        rows = [
            [
                recipient.code,
                ServiceRecipientService.format_document(recipient.document),
                recipient.municipal_registration,
                recipient.name,
                recipient.address_city,
                recipient.address_state,
            ]
            for recipient in recipients
        ]
        record_ids = [recipient.id for recipient in recipients]
        self.table.set_data(rows, record_ids=record_ids)

        label = "tomador" if len(recipients) == 1 else "tomadores"
        self.count_badge.setText(f"{len(recipients)} {label}")
        suffix = f" para “{term}”" if term else ""
        if uf:
            suffix += f" · UF {uf}"
        if document_kind:
            suffix += f" · {document_kind.upper()}"
        self.status_label.setText(f"Exibindo {len(recipients)} {label}{suffix}.")

    def _show_filter_prompt(self):
        self.current_recipients = []
        self.table.set_data([])
        self.count_badge.setText("0 tomadores")
        self.status_label.setText(
            "Informe uma busca ou selecione UF/tipo de documento para carregar tomadores."
        )

    def _selected_recipient(self):
        row = self.table.selected_row()
        record_id = self.table.record_id_at_row(row)
        if record_id is None:
            return None
        return self._recipient_by_id(record_id)

    def _recipient_by_id(self, recipient_id):
        return next(
            (item for item in self.current_recipients if item.id == recipient_id),
            None,
        )

    def create_recipient(self):
        dialog = ServiceRecipientDialog(parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.controller.create_recipient(dialog.values())
            self.refresh()
            QMessageBox.information(self, "Cadastros", "Tomador adicionado com sucesso.")
        except Exception as error:
            QMessageBox.critical(self, "Cadastros", str(error))

    def edit_selected_recipient(self):
        recipient = self._selected_recipient()
        if recipient is None:
            QMessageBox.information(self, "Editar", "Selecione um tomador na tabela.")
            return
        self.edit_recipient(recipient.id)

    def _edit_selected_from_table(self):
        recipient = self._selected_recipient()
        if recipient is not None:
            self.edit_recipient(recipient.id)

    def edit_recipient(self, recipient_id):
        recipient = self._recipient_by_id(recipient_id)
        if recipient is None:
            QMessageBox.warning(self, "Editar", "Tomador não encontrado na lista atual.")
            return
        dialog = ServiceRecipientDialog(recipient, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.controller.update_recipient(recipient.id, dialog.values())
            self.refresh()
            QMessageBox.information(self, "Editar", "Tomador atualizado com sucesso.")
        except Exception as error:
            QMessageBox.critical(self, "Editar", str(error))

    def delete_selected_recipient(self):
        recipient = self._selected_recipient()
        if recipient is None:
            QMessageBox.information(self, "Excluir", "Selecione um tomador na tabela.")
            return

        document = ServiceRecipientService.format_document(recipient.document)
        answer = QMessageBox.question(
            self,
            "Excluir tomador",
            (
                f"Deseja excluir o tomador {recipient.name}?\n\n"
                f"Código: {recipient.code}\n"
                f"CNPJ/CPF: {document}"
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        try:
            self.controller.delete_recipient(recipient.id)
            self.refresh()
            QMessageBox.information(self, "Excluir", "Tomador excluído com sucesso.")
        except Exception as error:
            QMessageBox.critical(self, "Excluir", str(error))
