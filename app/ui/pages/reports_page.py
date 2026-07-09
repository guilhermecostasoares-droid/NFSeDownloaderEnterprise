from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class ReportsPage(QWidget):

    def __init__(self):
        super().__init__()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        title = QLabel("Relatórios")
        title.setStyleSheet("font-size: 22px; font-weight: bold;")
        layout.addWidget(title)

        help_text = QLabel(
            "Exportações detalhadas de gestão e downloads estão disponíveis na tela "
            "Gestão. Use os botões de exportação para gerar planilhas com os filtros "
            "aplicados na grade."
        )
        help_text.setWordWrap(True)
        layout.addWidget(help_text)

        history = QLabel(
            "O histórico de execuções de download fica na tela Histórico, "
            "com status, caminhos dos arquivos e detalhes por NFS-e."
        )
        history.setWordWrap(True)
        history.setStyleSheet("color: #666;")
        layout.addWidget(history)

        layout.addStretch()
