"""Schemas e migracao para as bases operacionais unificadas."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from typing import Any

from app.services.appsheet.lotes_operacionais import (
    ANOMALIA_IMAGENS_COLUMNS,
    ANOMALIA_IMAGENS_TABLE,
    LOTES_NOTAS_FISCAIS_COLUMNS,
    LOTES_NOTAS_FISCAIS_TABLE,
    LOTES_OPERACIONAIS_COLUMNS,
    LOTES_OPERACIONAIS_TABLE,
    LOTES_TRANSPORTES_COLUMNS,
    LOTES_TRANSPORTES_TABLE,
    NOTAS_FISCAIS_COLUMNS,
    NOTAS_FISCAIS_TABLE,
    build_lote_notas_fiscais_rows,
    build_lotes_operacionais_rows,
    build_notas_fiscais_rows,
)

TRANSPORTES_TABLE = "Transportes"
AGENDAMENTOS_TABLE = "Agendamentos"
AGENDAMENTO_EVENTOS_TABLE = "AgendamentoEventos"
TRANSPORTE_MOTORISTAS_TABLE = "TransporteMotoristas"
TRANSPORTE_VEICULOS_TABLE = "TransporteVeiculos"
JANELAS_TABLE = "Janelas"
VEICULOS_TABLE = "Veiculos"
NOTAS_TRANSPORTE_TABLE = "Notas Fiscais Transporte"
FOTOS_TRANSPORTE_TABLE = "Fotos Transporte"
OPERADORES_ATIVOS_TABLE = "Operadores Ativos"
FORKLIFT_OPERATOR_FUNCTION = "Operador de Empilhadeira"

TRANSPORTES_COLUMNS = (
    "TransporteId", "TipoOperacao", "NumeroTransporte", "Status",
    "Transportadora", "Destino", "PesoPrevisto",
    "Volumes", "Cor Etiqueta Marcação", "DataPrevista", "DataAgendamento", "HoraChegada",
    "InicioOperacao", "FimOperacao", "Liberacao", "OperadorId", "ConferenteId", "ResponsavelId",
    "Observacoes", "OrigemLegado", "IdLegado", "CriadoEm", "AtualizadoEm",
    "CriadoPor", "AtualizadoPor",
)

AGENDAMENTOS_COLUMNS = (
    "AgendamentoId", "TransporteId", "JanelaId", "TipoOperacao", "Status",
    "DataAgendada", "InicioPrevisto", "FimPrevisto",
    "ResponsavelAgendamentoId", "Observacoes", "OrigemLegado", "IdLegado",
    "CriadoEm", "CriadoPor", "AtualizadoEm", "AtualizadoPor",
)

AGENDAMENTO_EVENTOS_COLUMNS = (
    "AgendamentoEventoId", "AgendamentoId", "TransporteId", "TipoEvento",
    "DataHora", "ResponsavelId", "StatusAnterior", "StatusNovo",
    "Observacoes", "CriadoEm", "CriadoPor",
)

TRANSPORTE_MOTORISTAS_COLUMNS = (
    "TransporteMotoristaId", "TransporteId", "MotoristaId", "NomeMotorista",
    "DocumentoMotorista", "CNHMotorista", "TipoVinculo", "InicioVigencia",
    "FimVigencia", "Status", "ResponsavelId", "MotivoAlteracao",
    "Observacoes", "CriadoEm", "CriadoPor",
)

TRANSPORTE_VEICULOS_COLUMNS = (
    "TransporteVeiculoId", "TransporteId", "VeiculoId", "Placa", "TipoVeiculo",
    "Posicao", "InicioVigencia", "FimVigencia", "Status", "ResponsavelId",
    "MotivoAlteracao", "Observacoes", "CriadoEm", "CriadoPor",
)

JANELAS_COLUMNS = (
    "JanelaId", "TipoOperacao", "DataHora", "FimPrevisto", "Dia", "Hora",
    "Status", "Disponivel", "Bloqueada", "MotivoBloqueio", "BloqueadoPor",
    "BloqueadoEm", "DesbloqueadoPor", "DesbloqueadoEm", "TipoVeiculo",
    "Observacoes", "CriadoEm", "AtualizadoEm",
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
    AGENDAMENTOS_TABLE: AGENDAMENTOS_COLUMNS,
    AGENDAMENTO_EVENTOS_TABLE: AGENDAMENTO_EVENTOS_COLUMNS,
    TRANSPORTE_MOTORISTAS_TABLE: TRANSPORTE_MOTORISTAS_COLUMNS,
    TRANSPORTE_VEICULOS_TABLE: TRANSPORTE_VEICULOS_COLUMNS,
    JANELAS_TABLE: JANELAS_COLUMNS,
    NOTAS_FISCAIS_TABLE: NOTAS_FISCAIS_COLUMNS,
    LOTES_OPERACIONAIS_TABLE: LOTES_OPERACIONAIS_COLUMNS,
    LOTES_NOTAS_FISCAIS_TABLE: LOTES_NOTAS_FISCAIS_COLUMNS,
    LOTES_TRANSPORTES_TABLE: LOTES_TRANSPORTES_COLUMNS,
    ANOMALIA_IMAGENS_TABLE: ANOMALIA_IMAGENS_COLUMNS,
    VEICULOS_TABLE: VEICULOS_COLUMNS,
    NOTAS_TRANSPORTE_TABLE: NOTAS_TRANSPORTE_COLUMNS,
    FOTOS_TRANSPORTE_TABLE: FOTOS_TRANSPORTE_COLUMNS,
}


def build_transportes_rows(row_provider: Callable[[str], list[dict[str, Any]]]):
    rows = []
    for table_name, operation in (("Agendamentos", "Carregamento"),):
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
                "Destino": _first(source, "Destino", "CampoLivre2", "Clientes", "Cliente"),
                "PesoPrevisto": _first(source, "Peso transporte", "Peso"),
                "Volumes": _first(source, "Volumes"),
                "Cor Etiqueta Marcação": _first(
                    source,
                    "Cor Etiqueta Marcação",
                    "Cor Etiqueta",
                    "Etiqueta Marcação",
                    "Etiqueta",
                ),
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


def build_coletas_rows(row_provider: Callable[[str], list[dict[str, Any]]]) -> list[dict[str, Any]]:
    return []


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
        function = _first(source, "Funcao", "Função", "Função", "Cargo")
        if function.strip().casefold() != FORKLIFT_OPERATOR_FUNCTION.casefold():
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
    rows = []
    for source in row_provider(NOTAS_TRANSPORTE_TABLE) or []:
        number = _first(source, "Numero", "NF", "Numero NF")
        transport = _first(source, "TransporteId", "Transporte")
        if not number and not transport:
            continue
        chave = _digits(_first(source, "ChaveAcesso", "Leitura NF-e", "Chave"))
        existing_id = _first(source, "NotaFiscalId")
        if len(chave) == 44:
            nota_id = chave
        elif existing_id:
            existing_digits = _digits(existing_id)
            nota_id = existing_digits if len(existing_digits) == 44 else existing_id
        else:
            legacy_id = _first(source, "Row Id", "_Id", "Key", "NF")
            nota_id = _stable_id("NFE", legacy_id, number, transport)
        rows.append(_ordered(NOTAS_TRANSPORTE_COLUMNS, {
            "NotaFiscalId": nota_id,
            "TransporteId": transport,
            "ChaveAcesso": chave,
            "Numero": number,
            "Modelo": _first(source, "Modelo", "Modelo Fiscal"),
            "DataEmissao": _first(source, "DataEmissao", "Data Recepcao", "Data Recepção"),
            "EmitenteNome": _first(source, "EmitenteNome", "Emissor"),
            "DestinatarioCNPJ": _first(source, "DestinatarioCNPJ", "Cliente"),
            "DestinatarioNome": _first(source, "DestinatarioNome", "Destinatario", "Destinatário"),
            "ValorTotal": _first(source, "ValorTotal", "Valor NF"),
            "PesoBruto": _first(source, "PesoBruto", "Peso Nf-e"),
            "Volumes": _first(source, "Volumes"),
            "TransportadoraNome": _first(source, "TransportadoraNome", "Transportadora Responsavel", "Transportadora Responsável", "Transportador"),
            "PlacaVeiculo": _first(source, "PlacaVeiculo", "Veiculo Entrada", "Veículo Entrada"),
            "XMLArquivo": _first(source, "XMLArquivo"),
            "XMLStatus": _first(source, "XMLStatus"),
            "Status": _first(source, "Status NF", "Status"),
        }))
    return _dedupe(rows, ("TransporteId", "ChaveAcesso", "Numero"))


def export_canonical_payload(row_provider: Callable[[str], list[dict[str, Any]]]):
    return {
        TRANSPORTES_TABLE: build_transportes_rows(row_provider),
        NOTAS_FISCAIS_TABLE: build_notas_fiscais_rows(row_provider),
        LOTES_OPERACIONAIS_TABLE: build_lotes_operacionais_rows(row_provider),
        LOTES_NOTAS_FISCAIS_TABLE: build_lote_notas_fiscais_rows(row_provider),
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
