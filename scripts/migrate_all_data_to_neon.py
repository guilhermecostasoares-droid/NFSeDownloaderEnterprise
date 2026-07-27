"""Migra todos os dados persistidos do Expedire para Neon/PostgreSQL."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SQLITE_PATH = PROJECT_ROOT / "database" / "nfse_enterprise.db"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from app.database.migrations import Migrations  # noqa: E402

from postgres_common import postgres_dsn  # noqa: E402

CADASTRO_TABLES = (
    "Clientes",
    "Localização",
    "Motoristas",
    "Transportadores",
    "Users",
    "Veiculos",
)

EMPTY_OPERATIONAL_TABLES = (
    "Agendamentos",
    "AgendamentoEventos",
    "Transportes",
    "TransporteMotoristas",
    "TransporteVeiculos",
    "Eventos do Lote",
    "Checklist Entrada Operacional",
    "Notas Fiscais Transporte",
    "Base de Lotes",
    "Checklist Veiculo Operacional",
    "Janelas",
)

OPERATIONAL_TABLE_COLUMNS = {
    "Agendamentos": (
        "AgendamentoId",
        "TransporteId",
        "JanelaId",
        "TipoOperacao",
        "Status",
        "DataAgendada",
        "InicioPrevisto",
        "FimPrevisto",
        "ResponsavelAgendamentoId",
        "Observacoes",
        "OrigemLegado",
        "IdLegado",
        "CriadoEm",
        "CriadoPor",
        "AtualizadoEm",
        "AtualizadoPor",
    ),
    "AgendamentoEventos": (
        "AgendamentoEventoId",
        "AgendamentoId",
        "TransporteId",
        "TipoEvento",
        "DataHora",
        "ResponsavelId",
        "StatusAnterior",
        "StatusNovo",
        "Observacoes",
        "CriadoEm",
        "CriadoPor",
    ),
    "Transportes": (
        "TransporteId",
        "TipoOperacao",
        "NumeroTransporte",
        "Status",
        "Transportadora",
        "Destino",
        "Cliente",
        "Material",
        "PesoPrevisto",
        "Volumes",
        "OperadorId",
        "ConferenteId",
        "ResponsavelId",
        "Observacoes",
        "CriadoEm",
        "AtualizadoEm",
        "CriadoPor",
        "AtualizadoPor",
    ),
    "TransporteMotoristas": (
        "TransporteMotoristaId",
        "TransporteId",
        "MotoristaId",
        "NomeMotorista",
        "DocumentoMotorista",
        "CNHMotorista",
        "TipoVinculo",
        "InicioVigencia",
        "FimVigencia",
        "Status",
        "ResponsavelId",
        "MotivoAlteracao",
        "Observacoes",
        "CriadoEm",
        "CriadoPor",
    ),
    "TransporteVeiculos": (
        "TransporteVeiculoId",
        "TransporteId",
        "VeiculoId",
        "Placa",
        "TipoVeiculo",
        "Posicao",
        "InicioVigencia",
        "FimVigencia",
        "Status",
        "ResponsavelId",
        "MotivoAlteracao",
        "Observacoes",
        "CriadoEm",
        "CriadoPor",
    ),
    "Eventos do Lote": (
        "EventoId",
        "Lote",
        "SapRef",
        "Tipo Evento",
        "Data Evento",
        "Status",
        "Origem",
        "Transporte",
        "Localizacao",
        "Peso",
        "Imagem",
        "Observacao",
    ),
    "Checklist Entrada Operacional": (
        "ChecklistEntradaId",
        "TransporteId",
        "DataHora",
        "Filial",
        "Responsavel",
        "Motorista",
        "PlacaCavalo",
        "PlacaCarreta",
        "Transportadora",
        "ResultadoGeral",
        "Item01",
        "Item02",
        "Item03",
        "Item04",
        "Item05",
        "Item06",
        "Item07",
        "Item08",
        "Item09",
        "Item10",
        "Pendencias",
        "AcaoReacao",
        "Observacoes",
        "FotosObrigatorias",
        "PDFArquivo",
        "Status",
    ),
    "Notas Fiscais Transporte": (
        "NotaFiscalId",
        "TransporteId",
        "ChaveAcesso",
        "Numero",
        "Serie",
        "Modelo",
        "NaturezaOperacao",
        "DataEmissao",
        "EmitenteCNPJ",
        "EmitenteNome",
        "EmitenteIE",
        "EmitenteEndereco",
        "EmitenteMunicipio",
        "EmitenteUF",
        "DestinatarioCNPJ",
        "DestinatarioNome",
        "DestinatarioIE",
        "DestinatarioEndereco",
        "DestinatarioMunicipio",
        "DestinatarioUF",
        "ValorProdutos",
        "ValorFrete",
        "ValorSeguro",
        "ValorDesconto",
        "ValorIPI",
        "ValorICMS",
        "ValorTotal",
        "PesoLiquido",
        "PesoBruto",
        "Volumes",
        "TransportadoraCNPJ",
        "TransportadoraNome",
        "PlacaVeiculo",
        "UFVeiculo",
        "ItensJSON",
        "XMLConteudo",
        "XMLArquivo",
        "XMLHash",
        "XMLStatus",
        "XMLImportadoEm",
        "Status",
        "CriadoEm",
        "CriadoPor",
        "AtualizadoEm",
        "AtualizadoPor",
    ),
    "Base de Lotes": (
        "Lote",
        "NF",
        "Nome Cliente",
        "Produto",
        "Material",
        "Descricao Material",
        "Status Fiscal",
        "Tipo Estoque",
        "Peso Atual",
        "Peso Recebido",
        "Status Operacional",
        "Localizacao Atual",
        "Carregamento",
        "Transporte Entrada",
        "Transporte Saida",
        "Data Recebimento",
        "Data Expedicao",
        "Avariado",
        "Ultimo Evento",
        "SapRef",
    ),
    "Checklist Veiculo Operacional": (
        "ChecklistVeiculoId",
        "TransporteId",
        "DataHora",
        "Filial",
        "Responsavel",
        "Motorista",
        "PlacaCavalo",
        "PlacaCarreta",
        "Transportadora",
        "ResultadoGeral",
        "Item01",
        "Item02",
        "Item03",
        "Item04",
        "Item05",
        "Item06",
        "Item07",
        "Item08",
        "Item09",
        "Item10",
        "Item11",
        "Pendencias",
        "AcaoReacao",
        "Observacoes",
        "FotosObrigatorias",
        "PDFArquivo",
        "Status",
    ),
    "Janelas": (
        "JanelaId",
        "TipoOperacao",
        "DataHora",
        "FimPrevisto",
        "Dia",
        "Hora",
        "Status",
        "Disponivel",
        "Bloqueada",
        "TipoVeiculo",
        "MotivoBloqueio",
        "BloqueadoPor",
        "BloqueadoEm",
        "DesbloqueadoPor",
        "DesbloqueadoEm",
        "AgendamentoId",
        "TransporteId",
        "Observacoes",
        "CriadoEm",
        "AtualizadoEm",
    ),
}

RELATIONAL_TABLES = (
    "configuracoes",
    "municipios",
    "logs",
    "downloads",
    "service_invoices",
    "service_recipients",
    "nfse_shared_sync_queue",
    "operational_audit_log",
)


class PgMigrationDb:
    def __init__(self, conn):
        self.conn = conn

    def execute(self, sql: str, parameters=()):
        query = sql.replace("?", "%s").replace("BIGSERIAL", "BIGSERIAL")
        with self.conn.cursor() as cursor:
            cursor.execute(query, parameters)
            self.conn.commit()
            return cursor


def main() -> int:
    if not SQLITE_PATH.exists():
        raise SystemExit(f"SQLite nao encontrado para migracao: {SQLITE_PATH}")
    sqlite_conn = sqlite3.connect(SQLITE_PATH)
    sqlite_conn.row_factory = sqlite3.Row
    try:
        with psycopg.connect(postgres_dsn(), connect_timeout=20) as pg_conn:
            Migrations.run(PgMigrationDb(pg_conn))
            with pg_conn.cursor() as cursor:
                restore_empty_operational_tables(cursor)
                migrate_relational_tables(sqlite_conn, cursor)
                migrate_cadastro_cache(sqlite_conn, cursor)
                refresh_terminal_tables(cursor)
                fix_sequences(cursor)
            pg_conn.commit()
            print_counts(pg_conn)
    finally:
        sqlite_conn.close()
    return 0


def restore_empty_operational_tables(cursor) -> None:
    for table_name in EMPTY_OPERATIONAL_TABLES:
        cursor.execute("DELETE FROM appsheet_cache_rows WHERE table_name = %s", (table_name,))
        cursor.execute(
            """
            INSERT INTO appsheet_cache_meta(table_name, synced_at, row_count, status, message)
            VALUES (%s, '', 0, 'ok', '')
            ON CONFLICT(table_name) DO UPDATE SET
                synced_at = excluded.synced_at,
                row_count = 0,
                status = 'ok',
                message = ''
            """,
            (table_name,),
        )


def migrate_relational_tables(sqlite_conn: sqlite3.Connection, cursor) -> None:
    for table_name in RELATIONAL_TABLES:
        if not sqlite_table_exists(sqlite_conn, table_name):
            continue
        columns = sqlite_columns(sqlite_conn, table_name)
        rows = sqlite_conn.execute(f'SELECT * FROM "{table_name}" ORDER BY rowid').fetchall()
        cursor.execute(f'TRUNCATE "{table_name}" RESTART IDENTITY CASCADE')
        if not rows:
            print(f"{table_name}: 0")
            continue
        placeholders = ", ".join(["%s"] * len(columns))
        quoted_columns = ", ".join(f'"{column}"' for column in columns)
        sql = f'INSERT INTO "{table_name}" ({quoted_columns}) VALUES ({placeholders})'
        cursor.executemany(sql, [tuple(row[column] for column in columns) for row in rows])
        print(f"{table_name}: {len(rows)}")


def migrate_cadastro_cache(sqlite_conn: sqlite3.Connection, cursor) -> None:
    for table_name in CADASTRO_TABLES:
        rows = sqlite_conn.execute(
            """
            SELECT row_key, payload
            FROM appsheet_cache_rows
            WHERE table_name = ?
            ORDER BY row_key
            """,
            (table_name,),
        ).fetchall()
        if not rows:
            cursor.execute(
                "SELECT COUNT(*) FROM appsheet_cache_rows WHERE table_name = %s",
                (table_name,),
            )
            existing = int(cursor.fetchone()[0])
            if existing:
                print(f"cache {table_name}: preservado Neon ({existing})")
                continue
        cursor.execute("DELETE FROM appsheet_cache_rows WHERE table_name = %s", (table_name,))
        payload_rows = []
        for row in rows:
            payload = row["payload"]
            try:
                payload = json.loads(payload)
            except TypeError:
                pass
            payload_rows.append((table_name, row["row_key"], Jsonb(payload)))
        if payload_rows:
            cursor.executemany(
                """
                INSERT INTO appsheet_cache_rows(table_name, row_key, payload)
                VALUES (%s, %s, %s)
                ON CONFLICT(table_name, row_key) DO UPDATE SET payload = excluded.payload
                """,
                payload_rows,
            )
        meta = sqlite_conn.execute(
            """
            SELECT synced_at, status, message
            FROM appsheet_cache_meta
            WHERE table_name = ?
            """,
            (table_name,),
        ).fetchone()
        cursor.execute(
            """
            INSERT INTO appsheet_cache_meta(table_name, synced_at, row_count, status, message)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT(table_name) DO UPDATE SET
                synced_at = excluded.synced_at,
                row_count = excluded.row_count,
                status = excluded.status,
                message = excluded.message
            """,
            (
                table_name,
                meta["synced_at"] if meta else "",
                len(rows),
                meta["status"] if meta else "ok",
                meta["message"] if meta else "",
            ),
        )
        print(f"cache {table_name}: {len(rows)}")


def refresh_terminal_tables(cursor) -> None:
    cursor.execute(
        """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
          AND table_name LIKE 'terminal_%'
          AND table_name NOT IN ('terminal_table_catalog', 'terminal_column_catalog')
        """
    )
    for (table_name,) in cursor.fetchall():
        cursor.execute(f'DROP TABLE IF EXISTS "{table_name}" CASCADE')
    cursor.execute("DROP TABLE IF EXISTS terminal_table_catalog, terminal_column_catalog")
    cursor.execute(
        """
        CREATE TABLE terminal_table_catalog(
            source_table text PRIMARY KEY,
            target_table text NOT NULL,
            classification text NOT NULL,
            source_row_count integer NOT NULL,
            materialized_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE terminal_column_catalog(
            source_table text NOT NULL,
            target_table text NOT NULL,
            source_column text NOT NULL,
            target_column text NOT NULL,
            PRIMARY KEY(source_table, source_column)
        )
        """
    )
    for table_name in (*CADASTRO_TABLES, *EMPTY_OPERATIONAL_TABLES):
        target = f"terminal_{slug(table_name)}"
        rows = table_payloads(cursor, table_name)
        columns = list(OPERATIONAL_TABLE_COLUMNS.get(table_name, ()))
        if not columns:
            columns = sorted({key for row in rows for key in row})
        create_terminal_table(cursor, table_name, target, columns, rows)


def table_payloads(cursor, table_name: str) -> list[dict[str, Any]]:
    cursor.execute(
        "SELECT payload FROM appsheet_cache_rows WHERE table_name = %s ORDER BY row_key",
        (table_name,),
    )
    result = []
    for (payload,) in cursor.fetchall():
        if isinstance(payload, dict):
            result.append(payload)
    return result


def create_terminal_table(
    cursor,
    source_table: str,
    target_table: str,
    columns: list[str],
    rows: list[dict[str, Any]],
) -> None:
    column_defs = ", ".join(f'"{slug(column)}" text' for column in columns)
    comma = ", " if column_defs else ""
    cursor.execute(
        f"""
        CREATE TABLE "{target_table}"(
            source_table text NOT NULL,
            source_row_key text PRIMARY KEY,
            raw_payload jsonb NOT NULL,
            materialized_at timestamptz NOT NULL DEFAULT now()
            {comma}{column_defs}
        )
        """
    )
    cursor.execute(
        """
        INSERT INTO terminal_table_catalog(source_table, target_table, classification, source_row_count)
        VALUES (%s, %s, %s, %s)
        """,
        (
            source_table,
            target_table,
            "cadastro" if source_table in CADASTRO_TABLES else "operacional_vazia",
            len(rows),
        ),
    )
    for column in columns:
        cursor.execute(
            """
            INSERT INTO terminal_column_catalog(source_table, target_table, source_column, target_column)
            VALUES (%s, %s, %s, %s)
            """,
            (source_table, target_table, column, slug(column)),
        )
    if not rows:
        return
    insert_columns = ["source_table", "source_row_key", "raw_payload", *[slug(c) for c in columns]]
    placeholders = ", ".join(["%s"] * len(insert_columns))
    quoted = ", ".join(f'"{c}"' for c in insert_columns)
    values = []
    seen_keys: dict[str, int] = {}
    for index, row in enumerate(rows):
        key = row_key(row, index)
        repeat = seen_keys.get(key, 0)
        seen_keys[key] = repeat + 1
        if repeat:
            key = f"{key}#{repeat + 1}"
        values.append((source_table, key, Jsonb(row), *[row.get(c) for c in columns]))
    cursor.executemany(f'INSERT INTO "{target_table}" ({quoted}) VALUES ({placeholders})', values)


def fix_sequences(cursor) -> None:
    for table_name in (
        "downloads",
        "municipios",
        "logs",
        "operational_audit_log",
        "service_invoices",
        "service_recipients",
    ):
        cursor.execute(
            "SELECT setval(pg_get_serial_sequence(%s, 'id'), COALESCE((SELECT MAX(id) FROM "
            + f'"{table_name}"'
            + "), 0) + 1, false)",
            (table_name,),
        )


def print_counts(conn) -> None:
    with conn.cursor() as cursor:
        for table_name in (*RELATIONAL_TABLES, "appsheet_cache_meta", "appsheet_cache_rows"):
            cursor.execute(f'SELECT COUNT(*) FROM "{table_name}"')
            print(f"final {table_name}: {cursor.fetchone()[0]}")


def sqlite_table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    return (
        conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table_name,)).fetchone()
        is not None
    )


def sqlite_columns(conn: sqlite3.Connection, table_name: str) -> list[str]:
    return [row["name"] for row in conn.execute(f'PRAGMA table_info("{table_name}")')]


def slug(value: str) -> str:
    import re
    import unicodedata

    normalized = unicodedata.normalize("NFKD", str(value))
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-zA-Z0-9]+", "_", ascii_text).strip("_").lower()
    if not text:
        text = "campo"
    if text[0].isdigit():
        text = f"c_{text}"
    return text[:55]


def row_key(row: dict[str, Any], index: int) -> str:
    for column in ("_Id", "Row Id", "Row ID", "Key", "Chave", "VeiculoId", "CPF", "CNPJ", "CNPJ26"):
        value = row.get(column)
        if value not in (None, ""):
            return f"{column}:{value}"
    return f"idx:{index}"


if __name__ == "__main__":
    raise SystemExit(main())
