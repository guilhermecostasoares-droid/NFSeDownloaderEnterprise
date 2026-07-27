"""Paineis de filtro avancado por tabela (mesma dinamica do Estoque Atual)."""

from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QLabel, QLineEdit, QVBoxLayout

from app.ui.components.advanced_filter_panel import AdvancedFilterPanel
from app.ui.components.inventory_filter_panel import InventoryFilterPanel


class ClientesFilterPanel(AdvancedFilterPanel):
    def __init__(self, parent=None):
        super().__init__("Filtros de clientes", parent)

    def _build_fields(self, root: QVBoxLayout) -> None:
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        self.cliente = self._searchable_combo("Cliente")
        self.cnpj = QLineEdit()
        self.cnpj.setPlaceholderText("CNPJ")
        self.cnpj.setClearButtonEnabled(True)
        self.cidade = self._searchable_combo("Cidade")
        self.uf = self._searchable_combo("UF")
        self.cep = QLineEdit()
        self.cep.setPlaceholderText("CEP")
        self.cep.setClearButtonEnabled(True)

        grid.addWidget(QLabel("Cliente"), 0, 0)
        grid.addWidget(self.cliente, 1, 0)
        grid.addWidget(QLabel("CNPJ"), 0, 1)
        grid.addWidget(self.cnpj, 1, 1)
        grid.addWidget(QLabel("Cidade"), 0, 2)
        grid.addWidget(self.cidade, 1, 2)
        grid.addWidget(QLabel("UF"), 0, 3)
        grid.addWidget(self.uf, 1, 3)
        grid.addWidget(QLabel("CEP"), 2, 0)
        grid.addWidget(self.cep, 3, 0)

        root.addLayout(grid)

    def set_catalog_options(self, options: dict | None):
        payload = dict(options or {})
        self._fill_combo(self.cliente, payload.get("clientes") or [])
        self._fill_combo(self.cidade, payload.get("cidades") or [])
        self._fill_combo(self.uf, payload.get("ufs") or [])
        self._catalog_loaded = True

    def populate_values(self, rows: list[dict]):
        if self._catalog_loaded:
            return
        sample = list(rows or [])
        self._fill_combo(
            self.cliente,
            self._unique_from_rows(sample, "CLIENTE", "Cliente", "Nome"),
        )
        self._fill_combo(self.cidade, self._unique_from_rows(sample, "Cidade"))
        self._fill_combo(self.uf, self._unique_from_rows(sample, "UF"))

    def selected_filters(self) -> dict:
        return {
            "cliente": self._combo_text(self.cliente),
            "cnpj": self.cnpj.text().strip(),
            "cidade": self._combo_text(self.cidade),
            "uf": self._combo_text(self.uf),
            "cep": self.cep.text().strip(),
        }

    def clear_filters(self):
        self._reset_combos(self.cliente, self.cidade, self.uf)
        self.cnpj.clear()
        self.cep.clear()
        self.filters_changed.emit()

    def _row_matches(self, row: dict, filters: dict) -> bool:
        if not self._contains(row, filters["cliente"], "CLIENTE", "Cliente", "Nome"):
            return False
        if not self._contains(row, filters["cnpj"], "CNPJ"):
            return False
        if not self._contains(row, filters["cidade"], "Cidade"):
            return False
        if not self._exact_ci(row, filters["uf"], "UF"):
            return False
        if not self._contains(row, filters["cep"], "CEP"):
            return False
        return True

    @staticmethod
    def _unique_from_rows(rows: list[dict], *columns: str) -> list[str]:
        values: list[str] = []
        seen: set[str] = set()
        for row in rows:
            for column in columns:
                text = str(row.get(column) or "").strip()
                if not text:
                    continue
                key = text.casefold()
                if key in seen:
                    break
                seen.add(key)
                values.append(text)
                break
        return sorted(values, key=str.casefold)

    @staticmethod
    def _merge_unique(*groups: list[str]) -> list[str]:
        values: list[str] = []
        seen: set[str] = set()
        for group in groups:
            for raw in group or []:
                text = str(raw or "").strip()
                if not text:
                    continue
                key = text.casefold()
                if key in seen:
                    continue
                seen.add(key)
                values.append(text)
        values.sort(key=str.casefold)
        return values


class MotoristasFilterPanel(AdvancedFilterPanel):
    def __init__(self, parent=None):
        super().__init__("Filtros de motoristas", parent)

    def _build_fields(self, root: QVBoxLayout) -> None:
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        self.nome = self._searchable_combo("Nome")
        self.cpf = QLineEdit()
        self.cpf.setPlaceholderText("CPF")
        self.cpf.setClearButtonEnabled(True)
        self.empresa = self._searchable_combo("Empresa")
        self.situacao = self._searchable_combo("Situação")
        self.cnh_de = self._date_edit()
        self.cnh_ate = self._date_edit()
        self.credencial_de = self._date_edit()
        self.credencial_ate = self._date_edit()

        grid.addWidget(QLabel("Nome"), 0, 0)
        grid.addWidget(self.nome, 1, 0)
        grid.addWidget(QLabel("CPF"), 0, 1)
        grid.addWidget(self.cpf, 1, 1)
        grid.addWidget(QLabel("Empresa"), 0, 2)
        grid.addWidget(self.empresa, 1, 2)
        grid.addWidget(QLabel("Situação"), 0, 3)
        grid.addWidget(self.situacao, 1, 3)

        grid.addWidget(QLabel("Venc. CNH (de)"), 2, 0)
        grid.addWidget(self.cnh_de, 3, 0)
        grid.addWidget(QLabel("Venc. CNH (até)"), 2, 1)
        grid.addWidget(self.cnh_ate, 3, 1)
        grid.addWidget(QLabel("Venc. credencial (de)"), 2, 2)
        grid.addWidget(self.credencial_de, 3, 2)
        grid.addWidget(QLabel("Venc. credencial (até)"), 2, 3)
        grid.addWidget(self.credencial_ate, 3, 3)

        root.addLayout(grid)

    def set_catalog_options(self, options: dict | None):
        payload = dict(options or {})
        self._fill_combo(self.nome, payload.get("nomes") or [])
        self._fill_combo(self.empresa, payload.get("empresas") or [])
        self._fill_combo(self.situacao, payload.get("situacoes") or [])
        self._catalog_loaded = True

    def populate_values(self, rows: list[dict]):
        if self._catalog_loaded:
            return
        sample = list(rows or [])
        self._fill_combo(
            self.nome,
            ClientesFilterPanel._unique_from_rows(sample, "Nome", "Nome Motorista"),
        )
        self._fill_combo(
            self.empresa,
            ClientesFilterPanel._unique_from_rows(sample, "Empresa"),
        )
        self._fill_combo(
            self.situacao,
            ClientesFilterPanel._unique_from_rows(
                sample, "Situação Motorista", "Situacao Motorista", "Situação"
            ),
        )

    def selected_filters(self) -> dict:
        return {
            "nome": self._combo_text(self.nome),
            "cpf": self.cpf.text().strip(),
            "empresa": self._combo_text(self.empresa),
            "situacao": self._combo_text(self.situacao),
            "cnh_de": self._date_or_none(self.cnh_de),
            "cnh_ate": self._date_or_none(self.cnh_ate),
            "credencial_de": self._date_or_none(self.credencial_de),
            "credencial_ate": self._date_or_none(self.credencial_ate),
        }

    def clear_filters(self):
        self._reset_combos(self.nome, self.empresa, self.situacao)
        self.cpf.clear()
        self._reset_dates(
            self.cnh_de, self.cnh_ate, self.credencial_de, self.credencial_ate
        )
        self.filters_changed.emit()

    def _row_matches(self, row: dict, filters: dict) -> bool:
        if not self._contains(row, filters["nome"], "Nome", "Nome Motorista"):
            return False
        if not self._contains(row, filters["cpf"], "CPF"):
            return False
        if not self._contains(row, filters["empresa"], "Empresa"):
            return False
        if not self._exact_ci(
            row,
            filters["situacao"],
            "Situação Motorista",
            "Situacao Motorista",
            "Situação",
        ):
            return False
        if not self._date_in_range_columns(
            row,
            filters["cnh_de"],
            filters["cnh_ate"],
            "Vencimento CNH",
            "VencimentoCNH",
        ):
            return False
        if not self._date_in_range_columns(
            row,
            filters["credencial_de"],
            filters["credencial_ate"],
            "Vencimento credencial",
            "Vencimento Credencial",
            "VencimentoCredencial",
        ):
            return False
        return True


class TransportesTerminalFilterPanel(AdvancedFilterPanel):
    def __init__(self, parent=None):
        super().__init__("Filtros de transportes terminal", parent)

    def _build_fields(self, root: QVBoxLayout) -> None:
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        self.transporte = QLineEdit()
        self.transporte.setPlaceholderText("Número do transporte")
        self.transporte.setClearButtonEnabled(True)
        self.status = self._multi_select("Status")
        self.operacoes = self._multi_select("Operações")
        self.transportadora = self._multi_select("Transportadora")
        self.destino = self._multi_select("Destino")
        self.motorista = self._multi_select("Motorista")
        self.data_de = self._date_edit()
        self.data_ate = self._date_edit()
        self.agendamento_de = self._date_edit()
        self.agendamento_ate = self._date_edit()

        grid.addWidget(QLabel("Transporte"), 0, 0)
        grid.addWidget(self.transporte, 1, 0)
        grid.addWidget(QLabel("Status"), 0, 1)
        grid.addWidget(self.status, 1, 1)
        grid.addWidget(QLabel("Operações"), 0, 2)
        grid.addWidget(self.operacoes, 1, 2)
        grid.addWidget(QLabel("Transportadora"), 0, 3)
        grid.addWidget(self.transportadora, 1, 3)

        grid.addWidget(QLabel("Destino"), 2, 0)
        grid.addWidget(self.destino, 3, 0)
        grid.addWidget(QLabel("Motorista"), 2, 1)
        grid.addWidget(self.motorista, 3, 1)
        grid.addWidget(QLabel("Data prevista (de)"), 2, 2)
        grid.addWidget(self.data_de, 3, 2)
        grid.addWidget(QLabel("Data prevista (até)"), 2, 3)
        grid.addWidget(self.data_ate, 3, 3)

        grid.addWidget(QLabel("Data agendamento (de)"), 4, 0)
        grid.addWidget(self.agendamento_de, 5, 0)
        grid.addWidget(QLabel("Data agendamento (até)"), 4, 1)
        grid.addWidget(self.agendamento_ate, 5, 1)

        root.addLayout(grid)

    def set_catalog_options(self, options: dict | None):
        payload = dict(options or {})
        self._fill_multi(self.status, payload.get("status") or [])
        self._fill_multi(self.operacoes, payload.get("operacoes") or [])
        self._fill_multi(self.transportadora, payload.get("transportadoras") or [])
        self._fill_multi(self.destino, payload.get("destinos") or [])
        self._fill_multi(self.motorista, payload.get("motoristas") or [])
        self._catalog_loaded = True

    def populate_values(self, rows: list[dict]):
        sample = list(rows or [])
        status_values = ClientesFilterPanel._unique_from_rows(
            sample, "Status Transporte", "Status"
        )
        operacoes_values = ClientesFilterPanel._unique_from_rows(
            sample, "Operacoes", "Operações", "TipoOperacao"
        )
        transportadora_values = ClientesFilterPanel._unique_from_rows(
            sample, "Transportadora"
        )
        destino_values = ClientesFilterPanel._unique_from_rows(sample, "Destino")
        motorista_values = ClientesFilterPanel._unique_from_rows(sample, "Motorista")
        if status_values:
            self._merge_multi(self.status, status_values)
        if operacoes_values:
            self._merge_multi(self.operacoes, operacoes_values)
        if transportadora_values:
            self._merge_multi(self.transportadora, transportadora_values)
        if destino_values:
            self._merge_multi(self.destino, destino_values)
        if motorista_values:
            self._merge_multi(self.motorista, motorista_values)
        if self._catalog_loaded:
            return
        self._fill_multi(self.status, status_values)
        self._fill_multi(self.operacoes, operacoes_values)
        self._fill_multi(self.transportadora, transportadora_values)
        self._fill_multi(self.destino, destino_values)
        self._fill_multi(self.motorista, motorista_values)

    def selected_filters(self) -> dict:
        return {
            "transporte": self.transporte.text().strip(),
            "status": self.status.selected_values(),
            "operacoes": self.operacoes.selected_values(),
            "transportadora": self.transportadora.selected_values(),
            "destino": self.destino.selected_values(),
            "motorista": self.motorista.selected_values(),
            "data_de": self._date_or_none(self.data_de),
            "data_ate": self._date_or_none(self.data_ate),
            "agendamento_de": self._date_or_none(self.agendamento_de),
            "agendamento_ate": self._date_or_none(self.agendamento_ate),
        }

    def clear_filters(self):
        self._reset_multis(
            self.status,
            self.operacoes,
            self.transportadora,
            self.destino,
            self.motorista,
        )
        self.transporte.clear()
        self._reset_dates(
            self.data_de, self.data_ate, self.agendamento_de, self.agendamento_ate
        )
        self.filters_changed.emit()

    def _row_matches(self, row: dict, filters: dict) -> bool:
        if not self._contains(
            row, filters["transporte"], "Transporte", "TransporteId", "NumeroTransporte"
        ):
            return False
        if not self._in_ci(row, filters["status"], "Status Transporte", "Status"):
            return False
        if not self._in_ci(
            row, filters["operacoes"], "Operacoes", "Operações", "TipoOperacao"
        ):
            return False
        if not self._in_ci(row, filters["transportadora"], "Transportadora"):
            return False
        if not self._in_ci(row, filters["destino"], "Destino"):
            return False
        if not self._in_ci(row, filters["motorista"], "Motorista"):
            return False
        if not self._date_in_range_columns(
            row,
            filters["data_de"],
            filters["data_ate"],
            "Data Prevista",
            "DataPrevista",
            "Data prevista",
        ):
            return False
        if not self._date_in_range_columns(
            row,
            filters.get("agendamento_de"),
            filters.get("agendamento_ate"),
            "DataAgendamento",
            "Data Agendamento",
            "Data/Hora",
        ):
            return False
        return True

    def _merge_multi(self, widget, values: list[str]) -> None:
        current = list(widget.options())
        self._fill_multi(widget, ClientesFilterPanel._merge_unique(current, values))


class EventosLoteFilterPanel(AdvancedFilterPanel):
    def __init__(self, parent=None):
        super().__init__("Filtros de eventos do lote", parent)

    def _build_fields(self, root: QVBoxLayout) -> None:
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        self.lote = QLineEdit()
        self.lote.setPlaceholderText("Lote")
        self.lote.setClearButtonEnabled(True)
        self.tipo_evento = self._searchable_combo("Tipo evento")
        self.status = self._searchable_combo("Status")
        self.origem = self._searchable_combo("Origem")
        self.transporte = QLineEdit()
        self.transporte.setPlaceholderText("Transporte")
        self.transporte.setClearButtonEnabled(True)
        self.localizacao = self._searchable_combo("Localização")
        self.data_de = self._date_edit()
        self.data_ate = self._date_edit()

        grid.addWidget(QLabel("Lote"), 0, 0)
        grid.addWidget(self.lote, 1, 0)
        grid.addWidget(QLabel("Tipo evento"), 0, 1)
        grid.addWidget(self.tipo_evento, 1, 1)
        grid.addWidget(QLabel("Status"), 0, 2)
        grid.addWidget(self.status, 1, 2)
        grid.addWidget(QLabel("Origem"), 0, 3)
        grid.addWidget(self.origem, 1, 3)

        grid.addWidget(QLabel("Transporte"), 2, 0)
        grid.addWidget(self.transporte, 3, 0)
        grid.addWidget(QLabel("Localização"), 2, 1)
        grid.addWidget(self.localizacao, 3, 1)
        grid.addWidget(QLabel("Data evento (de)"), 2, 2)
        grid.addWidget(self.data_de, 3, 2)
        grid.addWidget(QLabel("Data evento (até)"), 2, 3)
        grid.addWidget(self.data_ate, 3, 3)

        root.addLayout(grid)

    def set_catalog_options(self, options: dict | None):
        payload = dict(options or {})
        self._fill_combo(self.tipo_evento, payload.get("tipos_evento") or [])
        self._fill_combo(self.status, payload.get("status") or [])
        self._fill_combo(self.origem, payload.get("origens") or [])
        self._fill_combo(self.localizacao, payload.get("localizacoes") or [])
        self._catalog_loaded = True

    def populate_values(self, rows: list[dict]):
        if self._catalog_loaded:
            return
        sample = list(rows or [])
        self._fill_combo(
            self.tipo_evento,
            ClientesFilterPanel._unique_from_rows(
                sample, "Tipo Evento", "TipoEvento"
            ),
        )
        self._fill_combo(
            self.status,
            ClientesFilterPanel._unique_from_rows(sample, "Status"),
        )
        self._fill_combo(
            self.origem,
            ClientesFilterPanel._unique_from_rows(sample, "Origem"),
        )
        self._fill_combo(
            self.localizacao,
            ClientesFilterPanel._unique_from_rows(
                sample, "Localizacao", "Localização"
            ),
        )

    def selected_filters(self) -> dict:
        return {
            "lote": self.lote.text().strip(),
            "tipo_evento": self._combo_text(self.tipo_evento),
            "status": self._combo_text(self.status),
            "origem": self._combo_text(self.origem),
            "transporte": self.transporte.text().strip(),
            "localizacao": self._combo_text(self.localizacao),
            "data_de": self._date_or_none(self.data_de),
            "data_ate": self._date_or_none(self.data_ate),
        }

    def clear_filters(self):
        self._reset_combos(self.tipo_evento, self.status, self.origem, self.localizacao)
        self.lote.clear()
        self.transporte.clear()
        self._reset_dates(self.data_de, self.data_ate)
        self.filters_changed.emit()

    def _row_matches(self, row: dict, filters: dict) -> bool:
        if not self._contains(row, filters["lote"], "Lote", "SapRef"):
            return False
        if not self._exact_ci(
            row, filters["tipo_evento"], "Tipo Evento", "TipoEvento"
        ):
            return False
        if not self._exact_ci(row, filters["status"], "Status"):
            return False
        if not self._exact_ci(row, filters["origem"], "Origem"):
            return False
        if not self._contains(
            row, filters["transporte"], "Transporte", "TransporteId"
        ):
            return False
        if not self._contains(
            row, filters["localizacao"], "Localizacao", "Localização"
        ):
            return False
        if not self._date_in_range_columns(
            row,
            filters["data_de"],
            filters["data_ate"],
            "Data Evento",
            "DataEvento",
            "DataHora",
        ):
            return False
        return True


class TransportadoresFilterPanel(AdvancedFilterPanel):
    def __init__(self, parent=None):
        super().__init__("Filtros de transportadoras", parent)

    def _build_fields(self, root: QVBoxLayout) -> None:
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        self.nome = self._searchable_combo("Nome")
        self.cnpj = QLineEdit()
        self.cnpj.setPlaceholderText("CNPJ")
        self.cnpj.setClearButtonEnabled(True)
        self.municipio = self._searchable_combo("Município")
        self.uf = self._searchable_combo("UF")
        self.email = QLineEdit()
        self.email.setPlaceholderText("E-mail")
        self.email.setClearButtonEnabled(True)

        grid.addWidget(QLabel("Nome"), 0, 0)
        grid.addWidget(self.nome, 1, 0)
        grid.addWidget(QLabel("CNPJ"), 0, 1)
        grid.addWidget(self.cnpj, 1, 1)
        grid.addWidget(QLabel("Município"), 0, 2)
        grid.addWidget(self.municipio, 1, 2)
        grid.addWidget(QLabel("UF"), 0, 3)
        grid.addWidget(self.uf, 1, 3)
        grid.addWidget(QLabel("E-mail"), 2, 0)
        grid.addWidget(self.email, 3, 0)

        root.addLayout(grid)

    def set_catalog_options(self, options: dict | None):
        payload = dict(options or {})
        self._fill_combo(self.nome, payload.get("nomes") or [])
        self._fill_combo(self.municipio, payload.get("municipios") or [])
        self._fill_combo(self.uf, payload.get("ufs") or [])
        self._catalog_loaded = True

    def populate_values(self, rows: list[dict]):
        if self._catalog_loaded:
            return
        sample = list(rows or [])
        self._fill_combo(
            self.nome,
            ClientesFilterPanel._unique_from_rows(
                sample, "Nome", "Transportadora", "Razao Social"
            ),
        )
        self._fill_combo(
            self.municipio,
            ClientesFilterPanel._unique_from_rows(sample, "Mun", "Municipio", "Cidade"),
        )
        self._fill_combo(self.uf, ClientesFilterPanel._unique_from_rows(sample, "UF"))

    def selected_filters(self) -> dict:
        return {
            "nome": self._combo_text(self.nome),
            "cnpj": self.cnpj.text().strip(),
            "municipio": self._combo_text(self.municipio),
            "uf": self._combo_text(self.uf),
            "email": self.email.text().strip(),
        }

    def clear_filters(self):
        self._reset_combos(self.nome, self.municipio, self.uf)
        self.cnpj.clear()
        self.email.clear()
        self.filters_changed.emit()

    def _row_matches(self, row: dict, filters: dict) -> bool:
        if not self._contains(
            row, filters["nome"], "Nome", "Transportadora", "Razao Social"
        ):
            return False
        if not self._contains(row, filters["cnpj"], "CNPJ26", "CNPJ"):
            return False
        if not self._contains(
            row, filters["municipio"], "Mun", "Municipio", "Cidade"
        ):
            return False
        if not self._exact_ci(row, filters["uf"], "UF"):
            return False
        if not self._contains(row, filters["email"], "Email", "E-mail"):
            return False
        return True


class TransportesFilterPanel(AdvancedFilterPanel):
    def __init__(self, parent=None):
        super().__init__("Filtros de transportes", parent)

    def _build_fields(self, root: QVBoxLayout) -> None:
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        self.transporte = QLineEdit()
        self.transporte.setPlaceholderText("Número do transporte")
        self.transporte.setClearButtonEnabled(True)
        self.tipo_operacao = self._multi_select("Tipo operação")
        self.status = self._multi_select("Status")
        self.transportadora = self._multi_select("Transportadora")
        self.destino = self._multi_select("Destino")
        self.motorista = self._multi_select("Motorista")
        self.data_de = self._date_edit()
        self.data_ate = self._date_edit()
        self.agendamento_de = self._date_edit()
        self.agendamento_ate = self._date_edit()

        grid.addWidget(QLabel("Transporte"), 0, 0)
        grid.addWidget(self.transporte, 1, 0)
        grid.addWidget(QLabel("Tipo operação"), 0, 1)
        grid.addWidget(self.tipo_operacao, 1, 1)
        grid.addWidget(QLabel("Status"), 0, 2)
        grid.addWidget(self.status, 1, 2)
        grid.addWidget(QLabel("Transportadora"), 0, 3)
        grid.addWidget(self.transportadora, 1, 3)

        grid.addWidget(QLabel("Destino"), 2, 0)
        grid.addWidget(self.destino, 3, 0)
        grid.addWidget(QLabel("Motorista"), 2, 1)
        grid.addWidget(self.motorista, 3, 1)
        grid.addWidget(QLabel("Data prevista (de)"), 2, 2)
        grid.addWidget(self.data_de, 3, 2)
        grid.addWidget(QLabel("Data prevista (até)"), 2, 3)
        grid.addWidget(self.data_ate, 3, 3)

        grid.addWidget(QLabel("Data agendamento (de)"), 4, 0)
        grid.addWidget(self.agendamento_de, 5, 0)
        grid.addWidget(QLabel("Data agendamento (até)"), 4, 1)
        grid.addWidget(self.agendamento_ate, 5, 1)

        root.addLayout(grid)

    def set_catalog_options(self, options: dict | None):
        payload = dict(options or {})
        self._fill_multi(self.tipo_operacao, payload.get("tipos_operacao") or [])
        self._fill_multi(self.status, payload.get("status") or [])
        self._fill_multi(self.transportadora, payload.get("transportadoras") or [])
        self._fill_multi(self.destino, payload.get("destinos") or [])
        self._fill_multi(self.motorista, payload.get("motoristas") or [])
        self._catalog_loaded = True

    def populate_values(self, rows: list[dict]):
        sample = list(rows or [])
        tipo_values = ClientesFilterPanel._unique_from_rows(
            sample, "TipoOperacao", "Tipo Operacao"
        )
        status_values = ClientesFilterPanel._unique_from_rows(sample, "Status")
        transportadora_values = ClientesFilterPanel._unique_from_rows(
            sample, "Transportadora"
        )
        destino_values = ClientesFilterPanel._unique_from_rows(sample, "Destino")
        motorista_values = ClientesFilterPanel._unique_from_rows(
            sample, "MotoristaId", "Motorista", "Nome Motorista"
        )
        if tipo_values:
            self._merge_multi(self.tipo_operacao, tipo_values)
        if status_values:
            self._merge_multi(self.status, status_values)
        if transportadora_values:
            self._merge_multi(self.transportadora, transportadora_values)
        if destino_values:
            self._merge_multi(self.destino, destino_values)
        if motorista_values:
            self._merge_multi(self.motorista, motorista_values)
        if self._catalog_loaded:
            return
        self._fill_multi(self.tipo_operacao, tipo_values)
        self._fill_multi(self.status, status_values)
        self._fill_multi(self.transportadora, transportadora_values)
        self._fill_multi(self.destino, destino_values)
        self._fill_multi(self.motorista, motorista_values)

    def selected_filters(self) -> dict:
        return {
            "transporte": self.transporte.text().strip(),
            "tipo_operacao": self.tipo_operacao.selected_values(),
            "status": self.status.selected_values(),
            "transportadora": self.transportadora.selected_values(),
            "destino": self.destino.selected_values(),
            "motorista": self.motorista.selected_values(),
            "data_de": self._date_or_none(self.data_de),
            "data_ate": self._date_or_none(self.data_ate),
            "agendamento_de": self._date_or_none(self.agendamento_de),
            "agendamento_ate": self._date_or_none(self.agendamento_ate),
        }

    def clear_filters(self):
        self._reset_multis(
            self.tipo_operacao,
            self.status,
            self.transportadora,
            self.destino,
            self.motorista,
        )
        self.transporte.clear()
        self._reset_dates(
            self.data_de, self.data_ate, self.agendamento_de, self.agendamento_ate
        )
        self.filters_changed.emit()

    def _row_matches(self, row: dict, filters: dict) -> bool:
        if not self._contains(
            row,
            filters["transporte"],
            "NumeroTransporte",
            "TransporteId",
            "Transporte",
        ):
            return False
        if not self._in_ci(
            row, filters["tipo_operacao"], "TipoOperacao", "Tipo Operacao"
        ):
            return False
        if not self._in_ci(row, filters["status"], "Status"):
            return False
        if not self._in_ci(row, filters["transportadora"], "Transportadora"):
            return False
        if not self._in_ci(row, filters["destino"], "Destino"):
            return False
        if not self._in_ci(
            row, filters["motorista"], "MotoristaId", "Motorista", "Nome Motorista"
        ):
            return False
        if not self._date_in_range_columns(
            row,
            filters["data_de"],
            filters["data_ate"],
            "DataPrevista",
            "Data Prevista",
            "Data prevista",
        ):
            return False
        if not self._date_in_range_columns(
            row,
            filters.get("agendamento_de"),
            filters.get("agendamento_ate"),
            "DataAgendamento",
            "Data Agendamento",
        ):
            return False
        return True

    def _merge_multi(self, widget, values: list[str]) -> None:
        current = list(widget.options())
        self._fill_multi(widget, ClientesFilterPanel._merge_unique(current, values))


class VeiculosFilterPanel(AdvancedFilterPanel):
    def __init__(self, parent=None):
        super().__init__("Filtros de veículos", parent)

    def _build_fields(self, root: QVBoxLayout) -> None:
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        self.placa = QLineEdit()
        self.placa.setPlaceholderText("Placa")
        self.placa.setClearButtonEnabled(True)
        self.tipo = self._searchable_combo("Tipo")
        self.marca = self._searchable_combo("Marca")
        self.status = self._searchable_combo("Status")
        self.proprietario = self._searchable_combo("Proprietário")
        self.carroceria = self._searchable_combo("Carroceria")

        grid.addWidget(QLabel("Placa"), 0, 0)
        grid.addWidget(self.placa, 1, 0)
        grid.addWidget(QLabel("Tipo"), 0, 1)
        grid.addWidget(self.tipo, 1, 1)
        grid.addWidget(QLabel("Marca"), 0, 2)
        grid.addWidget(self.marca, 1, 2)
        grid.addWidget(QLabel("Status"), 0, 3)
        grid.addWidget(self.status, 1, 3)

        grid.addWidget(QLabel("Proprietário"), 2, 0)
        grid.addWidget(self.proprietario, 3, 0)
        grid.addWidget(QLabel("Carroceria"), 2, 1)
        grid.addWidget(self.carroceria, 3, 1)

        root.addLayout(grid)

    def set_catalog_options(self, options: dict | None):
        payload = dict(options or {})
        self._fill_combo(self.tipo, payload.get("tipos") or [])
        self._fill_combo(self.marca, payload.get("marcas") or [])
        self._fill_combo(self.status, payload.get("status") or [])
        self._fill_combo(self.proprietario, payload.get("proprietarios") or [])
        self._fill_combo(self.carroceria, payload.get("carrocerias") or [])
        self._catalog_loaded = True

    def populate_values(self, rows: list[dict]):
        if self._catalog_loaded:
            return
        sample = list(rows or [])
        self._fill_combo(
            self.tipo,
            ClientesFilterPanel._unique_from_rows(sample, "TipoVeiculo", "Tipo"),
        )
        self._fill_combo(
            self.marca,
            ClientesFilterPanel._unique_from_rows(sample, "Marca"),
        )
        self._fill_combo(
            self.status,
            ClientesFilterPanel._unique_from_rows(sample, "Status"),
        )
        self._fill_combo(
            self.proprietario,
            ClientesFilterPanel._unique_from_rows(
                sample, "ProprietarioNome", "Proprietario", "Empresa"
            ),
        )
        self._fill_combo(
            self.carroceria,
            ClientesFilterPanel._unique_from_rows(
                sample, "TipoCarroceria", "Carroceria"
            ),
        )

    def selected_filters(self) -> dict:
        return {
            "placa": self.placa.text().strip(),
            "tipo": self._combo_text(self.tipo),
            "marca": self._combo_text(self.marca),
            "status": self._combo_text(self.status),
            "proprietario": self._combo_text(self.proprietario),
            "carroceria": self._combo_text(self.carroceria),
        }

    def clear_filters(self):
        self._reset_combos(
            self.tipo, self.marca, self.status, self.proprietario, self.carroceria
        )
        self.placa.clear()
        self.filters_changed.emit()

    def _row_matches(self, row: dict, filters: dict) -> bool:
        if not self._contains(row, filters["placa"], "Placa"):
            return False
        if not self._exact_ci(row, filters["tipo"], "TipoVeiculo", "Tipo"):
            return False
        if not self._contains(row, filters["marca"], "Marca"):
            return False
        if not self._exact_ci(row, filters["status"], "Status"):
            return False
        if not self._contains(
            row,
            filters["proprietario"],
            "ProprietarioNome",
            "Proprietario",
            "Empresa",
        ):
            return False
        if not self._contains(
            row, filters["carroceria"], "TipoCarroceria", "Carroceria"
        ):
            return False
        return True


class ChecklistFilterPanel(AdvancedFilterPanel):
    def __init__(self, parent=None):
        super().__init__("Filtros de checklists", parent)

    def _build_fields(self, root: QVBoxLayout) -> None:
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        self.transporte = QLineEdit()
        self.transporte.setPlaceholderText("Transporte")
        self.transporte.setClearButtonEnabled(True)
        self.tipo = self._searchable_combo("Tipo checklist")
        self.status = self._searchable_combo("Status")
        self.resultado = self._searchable_combo("Resultado")
        self.responsavel = self._searchable_combo("Responsável")
        self.data_de = self._date_edit()
        self.data_ate = self._date_edit()

        grid.addWidget(QLabel("Transporte"), 0, 0)
        grid.addWidget(self.transporte, 1, 0)
        grid.addWidget(QLabel("Tipo checklist"), 0, 1)
        grid.addWidget(self.tipo, 1, 1)
        grid.addWidget(QLabel("Status"), 0, 2)
        grid.addWidget(self.status, 1, 2)
        grid.addWidget(QLabel("Resultado"), 0, 3)
        grid.addWidget(self.resultado, 1, 3)

        grid.addWidget(QLabel("Responsável"), 2, 0)
        grid.addWidget(self.responsavel, 3, 0)
        grid.addWidget(QLabel("Data (de)"), 2, 1)
        grid.addWidget(self.data_de, 3, 1)
        grid.addWidget(QLabel("Data (até)"), 2, 2)
        grid.addWidget(self.data_ate, 3, 2)

        root.addLayout(grid)

    def set_catalog_options(self, options: dict | None):
        payload = dict(options or {})
        self._fill_combo(self.tipo, payload.get("tipos") or [])
        self._fill_combo(self.status, payload.get("status") or [])
        self._fill_combo(self.resultado, payload.get("resultados") or [])
        self._fill_combo(self.responsavel, payload.get("responsaveis") or [])
        self._catalog_loaded = True

    def populate_values(self, rows: list[dict]):
        if self._catalog_loaded:
            return
        sample = list(rows or [])
        self._fill_combo(
            self.tipo,
            ClientesFilterPanel._unique_from_rows(
                sample, "Tipo Checklist", "TipoChecklist", "Tipo"
            ),
        )
        self._fill_combo(
            self.status,
            ClientesFilterPanel._unique_from_rows(sample, "Status"),
        )
        self._fill_combo(
            self.resultado,
            ClientesFilterPanel._unique_from_rows(
                sample, "Resultado", "ResultadoGeral"
            ),
        )
        self._fill_combo(
            self.responsavel,
            ClientesFilterPanel._unique_from_rows(sample, "Responsavel", "Responsável"),
        )

    def selected_filters(self) -> dict:
        return {
            "transporte": self.transporte.text().strip(),
            "tipo": self._combo_text(self.tipo),
            "status": self._combo_text(self.status),
            "resultado": self._combo_text(self.resultado),
            "responsavel": self._combo_text(self.responsavel),
            "data_de": self._date_or_none(self.data_de),
            "data_ate": self._date_or_none(self.data_ate),
        }

    def clear_filters(self):
        self._reset_combos(self.tipo, self.status, self.resultado, self.responsavel)
        self.transporte.clear()
        self._reset_dates(self.data_de, self.data_ate)
        self.filters_changed.emit()

    def _row_matches(self, row: dict, filters: dict) -> bool:
        if not self._contains(
            row, filters["transporte"], "Transporte", "TransporteId"
        ):
            return False
        if not self._exact_ci(
            row, filters["tipo"], "Tipo Checklist", "TipoChecklist", "Tipo"
        ):
            return False
        if not self._exact_ci(row, filters["status"], "Status"):
            return False
        if not self._exact_ci(
            row, filters["resultado"], "Resultado", "ResultadoGeral"
        ):
            return False
        if not self._contains(
            row, filters["responsavel"], "Responsavel", "Responsável"
        ):
            return False
        if not self._date_in_range_columns(
            row,
            filters["data_de"],
            filters["data_ate"],
            "Data",
            "DataHora",
            "Data Evento",
        ):
            return False
        return True


class AmbShellFilterPanel(AdvancedFilterPanel):
    """Filtro generico padrao Estoque Atual (shells AMB + tabelas sem painel dedicado)."""

    STATUS_COLUMNS = (
        "Status",
        "StatusLocal",
        "EstadoDecisao",
        "StatusEquipamento",
        "Status Cliente",
        "XMLStatus",
        "Severidade",
        "Ativo",
    )
    PRIORIDADE_COLUMNS = ("Prioridade", "Criticidade", "Severidade")
    RESPONSAVEL_COLUMNS = (
        "Responsavel",
        "Operador",
        "Fornecedor",
        "ProprietarioNome",
        "EmitenteNome",
        "Motorista",
    )
    CODIGO_COLUMNS = (
        "ReqAmb",
        "RequisitoId",
        "Codigo",
        "CodigoPeca",
        "EquipamentoId",
        "RegistroId",
        "Numero",
        "Placa",
        "Lote",
    )
    TEXTO_COLUMNS = (
        "Titulo",
        "Descricao",
        "Nome",
        "Frente",
        "Material",
        "Cliente",
        "Categoria",
        "TipoManutencao",
        "Tipo",
    )

    def __init__(self, parent=None, title: str = "Filtros avancados"):
        super().__init__(title, parent)

    def _build_fields(self, root: QVBoxLayout) -> None:
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        self.status = self._searchable_combo("Status")
        self.prioridade = self._searchable_combo("Prioridade")
        self.responsavel = self._searchable_combo("Responsavel")
        self.req = QLineEdit()
        self.req.setPlaceholderText("Codigo / REQ / ID...")
        self.req.setClearButtonEnabled(True)
        self.titulo = QLineEdit()
        self.titulo.setPlaceholderText("Titulo / nome / descricao contem...")
        self.titulo.setClearButtonEnabled(True)

        grid.addWidget(QLabel("Status"), 0, 0)
        grid.addWidget(self.status, 1, 0)
        grid.addWidget(QLabel("Prioridade"), 0, 1)
        grid.addWidget(self.prioridade, 1, 1)
        grid.addWidget(QLabel("Responsavel"), 0, 2)
        grid.addWidget(self.responsavel, 1, 2)
        grid.addWidget(QLabel("Codigo / REQ"), 0, 3)
        grid.addWidget(self.req, 1, 3)
        grid.addWidget(QLabel("Texto"), 2, 0)
        grid.addWidget(self.titulo, 3, 0, 1, 2)
        root.addLayout(grid)

    def set_catalog_options(self, options: dict | None):
        payload = dict(options or {})
        self._fill_combo(self.status, payload.get("status") or [])
        self._fill_combo(self.prioridade, payload.get("prioridades") or [])
        self._fill_combo(self.responsavel, payload.get("responsaveis") or [])
        self._catalog_loaded = True

    @staticmethod
    def _unique_from_columns(rows: list[dict], columns: tuple[str, ...]) -> list[str]:
        values: list[str] = []
        seen: set[str] = set()
        for row in rows or []:
            for column in columns:
                text = str(row.get(column) or "").strip()
                if not text:
                    continue
                key = text.casefold()
                if key in seen:
                    continue
                seen.add(key)
                values.append(text)
                break
        values.sort(key=str.casefold)
        return values

    def populate_values(self, rows: list[dict]):
        if self._catalog_loaded:
            return
        sample = list(rows or [])
        self._fill_combo(self.status, self._unique_from_columns(sample, self.STATUS_COLUMNS))
        self._fill_combo(
            self.prioridade, self._unique_from_columns(sample, self.PRIORIDADE_COLUMNS)
        )
        self._fill_combo(
            self.responsavel, self._unique_from_columns(sample, self.RESPONSAVEL_COLUMNS)
        )
        self._catalog_loaded = True

    def selected_filters(self) -> dict:
        return {
            "status": self._combo_text(self.status),
            "prioridade": self._combo_text(self.prioridade),
            "responsavel": self._combo_text(self.responsavel),
            "req": self.req.text().strip(),
            "titulo": self.titulo.text().strip(),
        }

    def clear_filters(self):
        self._reset_combos(self.status, self.prioridade, self.responsavel)
        self.req.clear()
        self.titulo.clear()
        self.filters_changed.emit()

    def _row_matches(self, row: dict, filters: dict) -> bool:
        if not self._exact_ci(row, filters["status"], *self.STATUS_COLUMNS):
            return False
        if not self._exact_ci(row, filters["prioridade"], *self.PRIORIDADE_COLUMNS):
            return False
        if not self._contains(row, filters["responsavel"], *self.RESPONSAVEL_COLUMNS):
            return False
        if not self._contains(row, filters["req"], *self.CODIGO_COLUMNS):
            return False
        if not self._contains(row, filters["titulo"], *self.TEXTO_COLUMNS):
            return False
        return True


class MateriaisTransitoFilterPanel(AdvancedFilterPanel):
    def __init__(self, parent=None):
        super().__init__("Filtros de materiais em transito", parent)

    def _build_fields(self, root: QVBoxLayout) -> None:
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        self.transporte = QLineEdit()
        self.transporte.setPlaceholderText("Transporte")
        self.transporte.setClearButtonEnabled(True)
        self.status = self._searchable_combo("Status")
        self.destino = self._searchable_combo("Destino")
        self.transportadora = self._searchable_combo("Transportadora")
        self.data_de = self._date_edit()
        self.data_ate = self._date_edit()
        grid.addWidget(QLabel("Transporte"), 0, 0)
        grid.addWidget(self.transporte, 1, 0)
        grid.addWidget(QLabel("Status"), 0, 1)
        grid.addWidget(self.status, 1, 1)
        grid.addWidget(QLabel("Destino"), 0, 2)
        grid.addWidget(self.destino, 1, 2)
        grid.addWidget(QLabel("Transportadora"), 0, 3)
        grid.addWidget(self.transportadora, 1, 3)
        grid.addWidget(QLabel("Data (de)"), 2, 0)
        grid.addWidget(self.data_de, 3, 0)
        grid.addWidget(QLabel("Data (ate)"), 2, 1)
        grid.addWidget(self.data_ate, 3, 1)
        root.addLayout(grid)

    def set_catalog_options(self, options: dict | None):
        payload = dict(options or {})
        self._fill_combo(self.status, payload.get("status") or [])
        self._fill_combo(self.destino, payload.get("destinos") or [])
        self._fill_combo(self.transportadora, payload.get("transportadoras") or [])
        self._catalog_loaded = True

    def populate_values(self, rows: list[dict]):
        if self._catalog_loaded:
            return
        sample = list(rows or [])
        self._fill_combo(self.status, ClientesFilterPanel._unique_from_rows(sample, "Status"))
        self._fill_combo(self.destino, ClientesFilterPanel._unique_from_rows(sample, "Destino"))
        self._fill_combo(
            self.transportadora,
            ClientesFilterPanel._unique_from_rows(sample, "Transportadora"),
        )
        self._catalog_loaded = True

    def selected_filters(self) -> dict:
        return {
            "transporte": self.transporte.text().strip(),
            "status": self._combo_text(self.status),
            "destino": self._combo_text(self.destino),
            "transportadora": self._combo_text(self.transportadora),
            "data_de": self._date_or_none(self.data_de),
            "data_ate": self._date_or_none(self.data_ate),
        }

    def clear_filters(self):
        self.transporte.clear()
        self._reset_combos(self.status, self.destino, self.transportadora)
        self._reset_dates(self.data_de, self.data_ate)
        self.filters_changed.emit()

    def _row_matches(self, row: dict, filters: dict) -> bool:
        if not self._contains(
            row, filters["transporte"], "TransporteId", "NumeroTransporte"
        ):
            return False
        if not self._exact_ci(row, filters["status"], "Status"):
            return False
        if not self._contains(row, filters["destino"], "Destino"):
            return False
        if not self._contains(row, filters["transportadora"], "Transportadora"):
            return False
        if not self._date_in_range_columns(
            row, filters["data_de"], filters["data_ate"], "Data Prevista"
        ):
            return False
        return True


def create_filter_panel(table_name: str, parent=None) -> AdvancedFilterPanel | None:
    """Factory dos paineis por nome de tabela."""
    mapping = {
        "Estoque Atual": InventoryFilterPanel,
        "Clientes": ClientesFilterPanel,
        "Motoristas": MotoristasFilterPanel,
        "Transportes Terminal": TransportesTerminalFilterPanel,
        "Eventos do Lote": EventosLoteFilterPanel,
        "Transportadores": TransportadoresFilterPanel,
        "Transportes": TransportesFilterPanel,
        "Veiculos": VeiculosFilterPanel,
        "Checklist Normalizado": ChecklistFilterPanel,
        "Checklist Entrada Operacional": ChecklistFilterPanel,
        "Checklist Saida Operacional": ChecklistFilterPanel,
        "Checklist Veiculo Operacional": ChecklistFilterPanel,
        "Materiais em Transito": MateriaisTransitoFilterPanel,
        "Inventario Rotativo": AmbShellFilterPanel,
        "Reconciliacao SAP": AmbShellFilterPanel,
        "SAP Fiori Operacoes": AmbShellFilterPanel,
        "Equipamentos Indicadores": AmbShellFilterPanel,
        "Alertas Preventiva": AmbShellFilterPanel,
        "Pecas Criticas Alertas": AmbShellFilterPanel,
    }
    name = str(table_name or "").strip()
    cls = mapping.get(name)
    if cls is None:
        try:
            from app.services.appsheet.amb_workspace import AMB_SHELL_TABLES

            if name in AMB_SHELL_TABLES:
                cls = AmbShellFilterPanel
        except Exception:
            cls = None
    if cls is None:
        from app.ui.components.advanced_filter_panel import ADVANCED_FILTER_TABLES

        # Qualquer tabela no padrao Estoque Atual recebe painel generico.
        if name in ADVANCED_FILTER_TABLES:
            cls = AmbShellFilterPanel
    if cls is None:
        return None
    return cls(parent)
