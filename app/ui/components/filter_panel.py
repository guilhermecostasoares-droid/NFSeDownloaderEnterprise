from PySide6.QtCore import QDate, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFrame,
    QGridLayout,
    QLabel,
    QPushButton,
)


class FilterPanel(QFrame):
    """
    Painel corporativo de filtros.
    """

    filterApplied = Signal(dict)
    filterCleared = Signal()

    def __init__(self):
        super().__init__()

        self.setObjectName("FilterPanel")

        layout = QGridLayout(self)

        layout.setContentsMargins(15, 15, 15, 15)
        layout.setHorizontalSpacing(15)
        layout.setVerticalSpacing(12)

        #
        # Data Inicial
        #

        layout.addWidget(QLabel("Data Inicial"), 0, 0)

        self.dateStart = QDateEdit()

        self.dateStart.setCalendarPopup(True)

        self.dateStart.setDate(QDate.currentDate())

        layout.addWidget(self.dateStart, 1, 0)

        #
        # Data Final
        #

        layout.addWidget(QLabel("Data Final"), 0, 1)

        self.dateEnd = QDateEdit()

        self.dateEnd.setCalendarPopup(True)

        self.dateEnd.setDate(QDate.currentDate())

        layout.addWidget(self.dateEnd, 1, 1)

        #
        # Município
        #

        layout.addWidget(QLabel("Município"), 0, 2)

        self.city = QComboBox()

        self.city.addItem("Todos")

        layout.addWidget(self.city, 1, 2)

        #
        # Status
        #

        layout.addWidget(QLabel("Status"), 0, 3)

        self.status = QComboBox()

        self.status.addItems([
            "Todos",
            "Concluído",
            "Erro",
            "Pendente",
        ])

        layout.addWidget(self.status, 1, 3)

        #
        # Tipo
        #

        layout.addWidget(QLabel("Documento"), 2, 0)

        self.document = QComboBox()

        self.document.addItems([
            "Todos",
            "XML",
            "PDF",
            "XML + PDF",
        ])

        layout.addWidget(self.document, 3, 0)

        #
        # Prestador
        #

        layout.addWidget(QLabel("Prestador"), 2, 1)

        self.provider = QComboBox()

        self.provider.addItem("Todos")

        layout.addWidget(self.provider, 3, 1)

        #
        # Tomador
        #

        layout.addWidget(QLabel("Tomador"), 2, 2)

        self.customer = QComboBox()

        self.customer.addItem("Todos")

        layout.addWidget(self.customer, 3, 2)

        #
        # Botões
        #

        self.btnApply = QPushButton("Aplicar")

        self.btnApply.clicked.connect(self.apply_filters)

        layout.addWidget(self.btnApply, 3, 3)

        self.btnClear = QPushButton("Limpar")

        self.btnClear.clicked.connect(self.clear_filters)

        layout.addWidget(self.btnClear, 3, 4)

    # =====================================================

    def apply_filters(self):

        filtros = {

            "start_date":
                self.dateStart.date().toPython(),

            "end_date":
                self.dateEnd.date().toPython(),

            "city":
                self.city.currentText(),

            "status":
                self.status.currentText(),

            "document":
                self.document.currentText(),

            "provider":
                self.provider.currentText(),

            "customer":
                self.customer.currentText(),
        }

        self.filterApplied.emit(filtros)

    # =====================================================

    def clear_filters(self):

        self.dateStart.setDate(QDate.currentDate())

        self.dateEnd.setDate(QDate.currentDate())

        self.city.setCurrentIndex(0)

        self.status.setCurrentIndex(0)

        self.document.setCurrentIndex(0)

        self.provider.setCurrentIndex(0)

        self.customer.setCurrentIndex(0)

        self.filterCleared.emit()

    # =====================================================

    def load_cities(self, cities):

        self.city.clear()

        self.city.addItem("Todos")

        self.city.addItems(sorted(cities))

    # =====================================================

    def load_providers(self, providers):

        self.provider.clear()

        self.provider.addItem("Todos")

        self.provider.addItems(sorted(providers))

    # =====================================================

    def load_customers(self, customers):

        self.customer.clear()

        self.customer.addItem("Todos")

        self.customer.addItems(sorted(customers))