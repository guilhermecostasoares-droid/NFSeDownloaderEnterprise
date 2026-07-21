"""Schemas e migracao para as bases operacionais unificadas."""

from __future__ import annotations

import hashlib
from typing import Any, Callable

TRANSPORTES_TABLE = "Transportes"
COLETAS_TABLE = "Coletas"
VEICULOS_TABLE = "Veiculos"
NOTAS_TRANSPORTE_TABLE = "Notas Fiscais Transporte"
FOTOS_TRANSPORTE_TABLE = "Fotos Transporte"
OPERADORES_ATIVOS_TABLE = "Operadores Ativos"

TRANSPORTES_COLUMNS = (
    "TransporteId", "TipoOperacao", "NumeroTransporte", "Status",
    "DataPrevista", "DataAgendamento", "HoraChegada", "InicioOperacao",
    "FimOperacao", "Liberacao", "Transportadora", "MotoristaId",
    "VeiculoCavaloId", "VeiculoCarreta1Id", "VeiculoCarreta2Id", "Destino",
    "Cliente", "Material", "PesoPrevisto", "Volumes", "OperadorId",
    "ConferenteId", "ResponsavelId", "Observacoes", "OrigemLegado",
    "IdLegado", "CriadoEm", "AtualizadoEm", "CriadoPor", "AtualizadoPor",
)

COLETAS_COLUMNS = (
    "ColetaId", "TipoEvento", "Lote", "LeituraEtiqueta", "Peso",
    "TransporteId", "DataHora", "EnderecoOrigem", "EnderecoDestino",
    "OperadorId", "Status", "Avariado", "Observacao", "OrigemLegado",
    "IdLegado", "CriadoEm", "CriadoPor",
)

VEICULOS_COLUMNS = (
    "VeiculoId", "TipoVeiculo", "Placa", "Renavam", "Chassi", "Marca",
    "Modelo", "AnoFabricacao", "AnoModelo", "Cor", "TaraKg", "PBTKg",
    "CapacidadeKg", "TipoCarroceria", "ProprietarioNome",
    "ProprietarioDocumento", "ProprietarioEndereco", "DUTNumero",
    "DUTDataEmissao", "DUTArquivo", "CRLVExercicio", "CRLVValidade", "ANTT",
    "TransportadoraId", "Status", "Observacoes", "OrigemLegado", "IdLegado",
    "CriadoEm", "AtualizadoEm",
)

NOTAS_TRANSPORTE_COLUMNS = (
    "NotaFiscalId", "TransporteId", "ChaveAcesso", "Numero", "Serie", "Modelo",
    "NaturezaOperacao", "DataEmissao", "EmitenteCNPJ", "EmitenteNome",
    "EmitenteIE", "EmitenteEndereco", "EmitenteMunicipio", "EmitenteUF",
    "DestinatarioCNPJ", "DestinatarioNome", "DestinatarioIE",
    "DestinatarioEndereco", "DestinatarioMunicipio", "DestinatarioUF",
    "ValorProdutos", "ValorFrete", "ValorSeguro", "ValorDesconto", "ValorIPI",
    "ValorICMS", "ValorTotal", "PesoLiquido", "PesoBruto", "Volumes",
    "TransportadoraCNPJ", "TransportadoraNome", "PlacaVeiculo", "UFVeiculo",
    "ItensJSON", "XMLConteudo", "XMLArquivo", "XMLHash", "XMLStatus",
    "XMLImportadoEm", "Status", "CriadoEm", "CriadoPor", "AtualizadoEm",
    "AtualizadoPor",
)

FOTOS_TRANSPORTE_COLUMNS = (
    "FotoId", "TransporteId", "Imagem", "Tipo", "Descricao", "DataHora",
    "UsuarioId", "OrigemLegado",
)

OPERADORES_ATIVOS_COLUMNS = (
    "OperadorId", "Nome", "CPF", "Email", "Celular", "Funcao", "Foto",
    "Assinatura", "VencimentoCNH", "Ativo",
)

CANONICAL_TABLE_HEADERS = {
    TRANSPORTES_TABLE: TRANSPORTES_COLUMNS,
    COLETAS_TABLE: COLETAS_COLUMNS,
    VEICULOS_TABLE: VEICULOS_COLUMNS,
    NOTAS_TRANSPORTE_TABLE: NOTAS_TRANSPORTE_COLUMNS,
    FOTOS_TRANSPORTE_TABLE: FOTOS_TRANSPORTE_COLUMNS,
}


def build_transportes_rows(row_provider: Callable[[str], list[dict[str, Any]]]):
    rows = []
    for table_name, operation in (("Agendamentos", "Carregamento"), ("Descarga", "Descarga")):
        for source in row_provider(table_name) or []:
            numero = _first(source, "Transporte", "NumeroTransporte", "_Id")
            legacy_id = _first(source, "_Id", "Row Id", "Chave", "Transporte")
            if not numero and not legacy_id:
                continue
            rows.append(_ordered(TRANSPORTES_COLUMNS, {
                "TransporteId": _stable_id("TRN", operation, legacy_id, numero),
                "TipoOperacao": operation,
                "NumeroTransporte": numero,
                "Status": _first(source, "Status do transporte", "Status", "Situacao"),
                "DataPrevista": _first(source, "Data prevista", "Data da descarga", "CampoLivre1"),
                "DataAgendamento": _first(source, "Data Agendamento", "Confirmacao de Agendamento"),
                "HoraChegada": _first(source, "Hora Chegada", "Horario"),
                "InicioOperacao": _first(source, "Inicio Carregamento", "Inicio", "Início Carregamento"),
                "FimOperacao": _first(source, "Final Carregamento", "Final"),
                "Liberacao": _first(source, "Liberacao Transporte", "Liberacao", "Liberação"),
                "Transportadora": _first(source, "Transportadora", "Transportador"),
                "MotoristaId": _first(source, "Motorista", "CPF", "CNH Motorista"),
                "VeiculoCavaloId": _first(source, "Cavalo"),
                "VeiculoCarreta1Id": _first(source, "Carreta 1", "Carreta"),
                "VeiculoCarreta2Id": _first(source, "Carreta 2"),
                "Destino": _first(source, "Destino", "CampoLivre2"),
                "Cliente": _first(source, "Clientes", "Cliente"),
                "Material": _first(source, "Materiais", "Material"),
                "PesoPrevisto": _first(source, "Peso transporte", "Peso"),
                "Volumes": _first(source, "Volumes"),
                "OperadorId": _first(source, "Operador"),
                "ConferenteId": _first(source, "Conferente"),
                "ResponsavelId": _first(source, "Responsavel", "Responsável", "Repsonsavel"),
                "Observacoes": _first(source, "Observacoes Gerais", "Observacoes", "Obs"),
                "OrigemLegado": table_name,
                "IdLegado": legacy_id,
                "CriadoEm": _first(source, "Criacao do Transporte", "Data Agendamento"),
                "AtualizadoEm": _first(source, "_UpdatedAt"),
            }))
    return _dedupe(rows, ("TipoOperacao", "IdLegado", "NumeroTransporte", "DataPrevista"))


def build_coletas_rows(row_provider: Callable[[str], list[dict[str, Any]]]):
    sources = (
        ("Entrada de lotes", "Entrada"),
        ("Coleta Saida", "Saida"),
        ("Coleta Saída", "Saida"),
        ("Rastro Localizacoes", "Movimentacao"),
        ("Rastro Localizações", "Movimentacao"),
    )
    rows = []
    seen_sources = set()
    for table_name, event_type in sources:
        source_rows = row_provider(table_name) or []
        signature = (event_type, len(source_rows), _first(source_rows[0], "_RowNumber") if source_rows else "")
        if signature in seen_sources:
            continue
        seen_sources.add(signature)
        for source in source_rows:
            lote = _first(source, "Lote", "Lotes", "LoteColetado", "LoteRef")
            if not lote:
                continue
            legacy_id = _first(source, "ChaveRecepcao", "ChaveSaida", "_Id", "Row Id", "Chave")
            origem = _first(source, "EnderecoOrigem", "LocalizacaoOrigem", "Localizacao")
            destino = _first(source, "EnderecoDestino", "Endereco", "EndPatio", "Quadra", "Coordenada", "Localizacao")
            rows.append(_ordered(COLETAS_COLUMNS, {
                "ColetaId": _stable_id("COL", event_type, legacy_id, lote, _first(source, "_RowNumber")),
                "TipoEvento": event_type,
                "Lote": lote,
                "LeituraEtiqueta": _first(source, "LeituraBobina", "Codigo de barras", "Leitura"),
                "Peso": _first(source, "PesoRecebido", "PesoLote", "Peso Lote", "Peso"),
                "TransporteId": _first(source, "TransporteEntrada", "TransporteSaida", "Transporte", "Carregamento"),
                "DataHora": _first(source, "DataRecebimento", "DataDeRecebimento", "Data de expedicao", "Data", "DataHora"),
                "EnderecoOrigem": origem,
                "EnderecoDestino": destino if event_type in {"Entrada", "Movimentacao"} else "",
                "OperadorId": _first(source, "Operador", "Usuario", "UserAtual"),
                "Status": _first(source, "StatusOperacional", "Status"),
                "Avariado": _first(source, "Avariado"),
                "Observacao": _first(source, "ObservacaoMigracao", "Observacao", "Obs"),
                "OrigemLegado": table_name,
                "IdLegado": legacy_id,
            }))
    return _dedupe(rows, ("TipoEvento", "Lote", "TransporteId", "DataHora", "IdLegado"))


def build_veiculos_rows(row_provider: Callable[[str], list[dict[str, Any]]]):
    rows = []
    for table_name, vehicle_type in (("Cavalos", "Cavalo"), ("Carretas", "Carreta")):
        for source in row_provider(table_name) or []:
            plate = _first(source, "Cavalo", "Carreta", "Placa")
            second_plate = _first(source, "Carreta 2") if vehicle_type == "Carreta" else ""
            for position, current_plate in enumerate((plate, second_plate), start=1):
                if not current_plate:
                    continue
                suffix = " 2" if position == 2 else ""
                rows.append(_ordered(VEICULOS_COLUMNS, {
                    "VeiculoId": _stable_id("VEI", vehicle_type, current_plate),
                    "TipoVeiculo": vehicle_type,
                    "Placa": current_plate,
                    "Renavam": _first(source, f"Renavam{suffix}", "Renavam"),
                    "Chassi": _first(source, f"Chassi{suffix}", "Chassi"),
                    "Modelo": _first(source, f"Modelo{suffix}", "Modelo"),
                    "TaraKg": _first(source, f"Tara{suffix}", "Tara"),
                    "PBTKg": _first(source, f"PBT{suffix}", "PBT"),
                    "TipoCarroceria": _first(source, "Classe", "Perfil Veiculo", "Tipo"),
                    "ProprietarioNome": _first(source, "Empresa", "Proprietario"),
                    "ProprietarioDocumento": _first(source, "CPF  CNPJ", "CPF CNPJ"),
                    "DUTDataEmissao": _first(source, f"Data DUT Carreta{suffix}", "Data CVRL"),
                    "CRLVExercicio": _first(source, "Ano CRLV Solicitado"),
                    "ANTT": _first(source, "Vinculo ANTT"),
                    "TransportadoraId": _first(source, "Empresa"),
                    "Status": _first(source, "Status"),
                    "Observacoes": _first(source, "Obs"),
                    "OrigemLegado": table_name,
                    "IdLegado": _first(source, "_Id", "Chave", "Cavalo", "Carreta"),
                }))
    return _dedupe(rows, ("TipoVeiculo", "Placa"))


def build_operadores_ativos_rows(row_provider: Callable[[str], list[dict[str, Any]]]):
    rows = []
    for source in row_provider("Users") or []:
        function = _first(source, "Funcao", "Função", "Cargo")
        if "operador" not in function.casefold():
            continue
        rows.append({
            "OperadorId": _first(source, "Usuario", "Usuário", "Numero de Registro", "Númer de Registro", "CPF"),
            "Nome": _first(source, "Nome"),
            "CPF": _first(source, "CPF"),
            "Email": _first(source, "Email"),
            "Celular": _first(source, "Celular"),
            "Funcao": function,
            "Foto": _first(source, "Foto"),
            "Assinatura": _first(source, "Assinatura"),
            "VencimentoCNH": _first(source, "Vencimento CNH"),
            "Ativo": "Sim",
        })
    return rows


def build_notas_rows(row_provider: Callable[[str], list[dict[str, Any]]]):
    xml_by_transport = {}
    for xml_row in row_provider("XML Notas Fiscais") or []:
        transport = _first(xml_row, "Transporte")
        if transport:
            xml_by_transport[transport] = xml_row
    rows = []
    for source in row_provider("Entradas") or []:
        number = _first(source, "NF", "Numero NF")
        transport = _first(source, "Transporte de Entrada", "Transporte", "Carregamento")
        if not number and not transport:
            continue
        xml_row = xml_by_transport.get(transport, {})
        legacy_id = _first(source, "Row Id", "_Id", "Key", "NF")
        rows.append(_ordered(NOTAS_TRANSPORTE_COLUMNS, {
            "NotaFiscalId": _stable_id("NFE", legacy_id, number, transport),
            "TransporteId": transport,
            "ChaveAcesso": _digits(_first(source, "Leitura NF-e", "ChaveAcesso", "Chave")),
            "Numero": number,
            "Modelo": _first(source, "Modelo Fiscal"),
            "DataEmissao": _first(source, "Data Recepcao", "Data Recepção"),
            "EmitenteNome": _first(source, "Emissor"),
            "DestinatarioCNPJ": _first(source, "Cliente"),
            "DestinatarioNome": _first(source, "Destinatario", "Destinatário"),
            "ValorTotal": _first(source, "Valor NF"),
            "PesoBruto": _first(source, "Peso Nf-e"),
            "Volumes": _first(source, "Volumes"),
            "TransportadoraNome": _first(source, "Transportadora Responsavel", "Transportadora Responsável", "Transportador"),
            "PlacaVeiculo": _first(source, "Veiculo Entrada", "Veículo Entrada"),
            "XMLArquivo": _first(xml_row, "Arquivo XML"),
            "XMLStatus": "Localizado" if xml_row else "Pendente",
            "Status": _first(source, "Status NF", "Status"),
        }))
    return _dedupe(rows, ("TransporteId", "ChaveAcesso", "Numero"))


def export_canonical_payload(row_provider: Callable[[str], list[dict[str, Any]]]):
    return {
        TRANSPORTES_TABLE: build_transportes_rows(row_provider),
        COLETAS_TABLE: build_coletas_rows(row_provider),
        VEICULOS_TABLE: build_veiculos_rows(row_provider),
        NOTAS_TRANSPORTE_TABLE: build_notas_rows(row_provider),
    }


def _stable_id(prefix: str, *parts: Any) -> str:
    raw = "|".join(str(part or "").strip().casefold() for part in parts)
    return f"{prefix}-{hashlib.sha1(raw.encode('utf-8')).hexdigest()[:12].upper()}"


def _first(row: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = row.get(key)
        if value not in (None, ""):
            return str(value).strip()
    return ""


def _digits(value: Any) -> str:
    return "".join(char for char in str(value or "") if char.isdigit())


def _ordered(headers, values):
    return {header: values.get(header, "") for header in headers}


def _dedupe(rows, columns):
    result = []
    seen = set()
    for row in rows:
        key = tuple(str(row.get(column) or "").strip().casefold() for column in columns)
        if key in seen:
            continue
        seen.add(key)
        result.append(row)
    return result
