"""API HTTP simples para o Expedire Mobile sobre as bases Neon do Desktop."""

from __future__ import annotations

import json
import re
import secrets
from datetime import UTC, date, datetime, timedelta
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from app.core.environment import current_environment
from app.core.tenant_context import TenantContext
from app.repositories.postgres_appsheet_cache_repository import (
    PostgresAppSheetCacheRepository,
)
from app.services.appsheet.bi_dashboard_service import (
    consolidate_estoque,
    format_peso,
    parse_peso,
    status_breakdown,
)
from app.services.appsheet.checklists_operacionais import (
    OPERATIONAL_CHECKLIST_BY_TABLE,
    OPERATIONAL_CHECKLIST_SPECS,
    enforce_operational_checklist_row,
)
from app.services.appsheet.estoque_atual import ESTOQUE_ATUAL_TABLE
from app.services.appsheet.schedule_service import SCHEDULE_SOURCES, ScheduleService
from app.services.appsheet.transportes_terminal import (
    build_transportes_terminal_rows,
)
from app.services.auth_service import AuthService
from app.services.centralized_logging_service import centralized_logger
from app.services.equipment_governance_service import (
    EQUIPMENT_TABLE_HEADERS,
    FORKLIFT_CHECKLIST_ITEMS,
    EquipmentGovernanceService,
)
from app.version import version_payload

_TOKENS: dict[str, dict[str, Any]] = {}


class UnauthorizedRequest(RuntimeError):
    pass


def create_server(host: str = "127.0.0.1", port: int = 8787) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, int(port)), MobileApiHandler)


class MobileApiHandler(BaseHTTPRequestHandler):
    server_version = "ExpedireMobileApi/0.1"

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._send_json({"ok": True})

    def do_GET(self) -> None:  # noqa: N802
        try:
            parsed = urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            query = parse_qs(parsed.query)
            if path == "/health":
                self._send_json(
                    {
                        "ok": True,
                        "source": "neon",
                        "version": version_payload(current_environment()),
                    }
                )
            elif path == "/mobile/version":
                self._send_json(version_payload(current_environment()))
            elif path == "/mobile/transportes":
                self._require_user()
                self._send_json(_transportes(query))
            elif path.startswith("/mobile/transportes/") and path.endswith("/children"):
                self._require_user()
                transport_id = unquote(path.split("/")[-2])
                self._send_json(_transport_children(transport_id))
            elif path.startswith("/mobile/transportes/"):
                self._require_user()
                transport_id = unquote(path.rsplit("/", 1)[-1])
                transport = _transporte_por_id(transport_id)
                if transport is None:
                    self._send_json({"message": "Transporte nao encontrado"}, HTTPStatus.NOT_FOUND)
                else:
                    self._send_json(transport)
            elif path == "/mobile/agenda":
                self._require_user()
                self._send_json(_agenda(query))
            elif path == "/mobile/estoque":
                self._require_user()
                self._send_json(_estoque(query))
            elif path.startswith("/mobile/lotes/"):
                self._require_user()
                code = unquote(path.rsplit("/", 1)[-1])
                lot = _lote_por_etiqueta(code)
                if lot is None:
                    self._send_json({"message": "Lote nao encontrado"}, HTTPStatus.NOT_FOUND)
                else:
                    self._send_json(lot)
            elif path == "/mobile/checklists/specs":
                self._require_user()
                self._send_json(_checklist_specs())
            elif path == "/mobile/equipamentos":
                self._require_user()
                self._send_json(_equipamentos(query))
            elif path.startswith("/mobile/equipamentos/") and path.endswith("/children"):
                self._require_user()
                equipment_id = unquote(path.split("/")[-2])
                self._send_json(_equipment_children(equipment_id))
            else:
                self._send_json({"message": "Rota nao encontrada"}, HTTPStatus.NOT_FOUND)
        except UnauthorizedRequest:
            pass
        except Exception as error:  # noqa: BLE001 - API local precisa devolver diagnostico
            centralized_logger.capture_exception(
                error,
                source="mobile_api.get",
                context={"path": self.path},
            )
            self._send_json({"message": str(error)}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_POST(self) -> None:  # noqa: N802
        try:
            parsed = urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            payload = self._read_body()
            if path == "/mobile/login":
                self._send_json(_login(payload))
            elif path == "/mobile/eventos-lote":
                user = self._require_user()
                self._send_json(_registrar_evento(payload, user=user), HTTPStatus.CREATED)
            elif path == "/mobile/eventos-transporte":
                user = self._require_user()
                self._send_json(_registrar_evento_transporte(payload, user=user), HTTPStatus.CREATED)
            elif path == "/mobile/children":
                user = self._require_user()
                self._send_json(_registrar_child(payload, user=user), HTTPStatus.CREATED)
            elif path == "/mobile/children/delete":
                user = self._require_user()
                self._send_json(_excluir_child(payload, user=user))
            elif path == "/mobile/checklists":
                user = self._require_user()
                self._send_json(_registrar_checklist(payload, user=user), HTTPStatus.CREATED)
            elif path == "/mobile/equipamentos/related":
                user = self._require_user()
                self._send_json(_registrar_equipment_related(payload, user=user), HTTPStatus.CREATED)
            else:
                self._send_json({"message": "Rota nao encontrada"}, HTTPStatus.NOT_FOUND)
        except UnauthorizedRequest:
            pass
        except Exception as error:  # noqa: BLE001
            centralized_logger.capture_exception(
                error,
                source="mobile_api.post",
                context={"path": self.path},
            )
            self._send_json({"message": str(error)}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[mobile-api] {self.address_string()} - {fmt % args}")

    def _read_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def _require_user(self) -> dict[str, Any]:
        header = str(self.headers.get("Authorization") or "").strip()
        token = header.removeprefix("Bearer").strip() if header else ""
        user = _TOKENS.get(token) if token else None
        if user is not None:
            return user
        self._send_json({"message": "Login obrigatorio."}, HTTPStatus.UNAUTHORIZED)
        raise UnauthorizedRequest("Login obrigatorio.")

    def _send_json(self, payload: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
        data = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(int(status))
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()
        self.wfile.write(data)


def _cache() -> PostgresAppSheetCacheRepository:
    try:
        tenant = TenantContext.from_config({})
        return PostgresAppSheetCacheRepository(
            company_id=tenant.company_id,
            branch_id=tenant.branch_id,
        )
    except RuntimeError:
        return PostgresAppSheetCacheRepository()


def _login(payload: dict[str, Any]) -> dict[str, Any]:
    cache = _cache()
    users = []
    for table in ("Users", "Operadores Ativos"):
        try:
            users.extend(cache.list_rows(table, limit=2000))
        except Exception:
            pass
    auth = AuthService(sheet_users=users)
    user = auth.authenticate(str(payload.get("username") or ""), str(payload.get("password") or ""))
    if user is None:
        raise ValueError("Usuario ou senha invalidos.")
    token = secrets.token_urlsafe(32)
    _TOKENS[token] = user
    return {"token": token, "user": user}


def _query_value(query: dict[str, list[str]], name: str, default: str = "") -> str:
    return str((query.get(name) or [default])[0] or "").strip()


def _int_query(query: dict[str, list[str]], name: str, default: int) -> int:
    try:
        return int(_query_value(query, name, str(default)))
    except ValueError:
        return default


def _row_provider(cache: PostgresAppSheetCacheRepository):
    def provider(table_name: str) -> list[dict[str, Any]]:
        limit = 5000 if table_name in {"Agendamentos", "Transportes"} else 2000
        return cache.list_rows(table_name, limit=limit)

    return provider


def _transportes(query: dict[str, list[str]]) -> list[dict[str, Any]]:
    cache = _cache()
    rows = build_transportes_terminal_rows(_row_provider(cache))
    operacao = _query_value(query, "operacao").casefold()
    if operacao:
        rows = [
            row
            for row in rows
            if operacao in str(row.get("Operacoes") or row.get("TipoOperacao") or "").casefold()
        ]
    rows = [_with_transport_label(row) for row in rows]
    return rows[: _int_query(query, "limit", 300)]


def _transporte_por_id(transport_id: str) -> dict[str, Any] | None:
    needle = _norm(transport_id)
    if not needle:
        return None
    cache = _cache()
    for row in build_transportes_terminal_rows(_row_provider(cache)):
        values = (
            row.get("TransporteId"),
            row.get("Transporte"),
            row.get("NumeroTransporte"),
            row.get("_Id"),
            row.get("Row Id"),
        )
        if any(_norm(value) == needle for value in values):
            return _with_transport_label(row)
    return None


def _with_transport_label(row: dict[str, Any]) -> dict[str, Any]:
    item = dict(row)
    driver = _first(item, "Motorista", "Nome Motorista") or "Motorista nao informado"
    plates = " / ".join(
        part
        for part in (
            _first(item, "Cavalo", "VeiculoCavaloId", "VeiculoCavaloAtualId"),
            _first(item, "Carreta", "Carreta 1", "VeiculoCarreta1Id", "VeiculoCarreta1AtualId"),
        )
        if part
    ) or "Placa nao informada"
    destination = _first(item, "Destino", "Destinatario", "Destinatário", "DestinatÃ¡rio") or "Destino nao informado"
    status = _first(item, "Status Operacional", "Status Transporte", "Status") or "Sem status"
    item["Label"] = f"{driver} - {plates} - {destination} - {status}"
    return item


def _transport_children(transport_id: str) -> dict[str, Any]:
    cache = _cache()
    transport_id = str(transport_id or "").strip()
    tables = (
        "Agendamentos",
        "AgendamentoEventos",
        "TransporteMotoristas",
        "TransporteVeiculos",
        "Notas Fiscais Transporte",
        "Transportes do Lote",
        "Lotes Operacionais",
        "Eventos do Lote",
        "Fotos Transporte",
        "Checklist Entrada Operacional",
        "Checklist Saida Operacional",
        "Checklist Veiculo Operacional",
    )
    children: dict[str, list[dict[str, Any]]] = {}
    for table in tables:
        rows = cache.find_rows_by_values(
            table,
            ("TransporteId", "Transporte", "NumeroTransporte", "Transportes"),
            {transport_id},
            limit=800,
            match="contains",
        )
        children[table] = rows
    return {"transporteId": transport_id, "children": children}


def _agenda(query: dict[str, list[str]]) -> dict[str, Any]:
    cache = _cache()
    mode = _query_value(query, "mode", "day")
    day = _parse_date(_query_value(query, "day")) or date.today()
    service = ScheduleService(row_provider=_row_provider(cache))
    source = SCHEDULE_SOURCES[0]
    if mode == "week":
        start = day - timedelta(days=day.weekday())
        buckets = service.fetch_week_events(source, start)
        events = [
            _event_to_payload(event)
            for bucket in buckets.values()
            for event in bucket
        ]
        period = {"start": start.isoformat(), "end": (start + timedelta(days=6)).isoformat()}
    elif mode == "month":
        start = day.replace(day=1)
        buckets = service.fetch_month_events(source, start)
        events = [
            _event_to_payload(event)
            for bucket in buckets.values()
            for event in bucket
        ]
        next_month = date(start.year + 1, 1, 1) if start.month == 12 else date(start.year, start.month + 1, 1)
        period = {"start": start.isoformat(), "end": (next_month - timedelta(days=1)).isoformat()}
    else:
        events = [_event_to_payload(event) for event in service.fetch_day_events(source, day)]
        period = {"start": day.isoformat(), "end": day.isoformat()}
    return {
        "mode": mode,
        "day": day.isoformat(),
        "period": period,
        "updatedAt": datetime.now(UTC).astimezone().isoformat(timespec="seconds"),
        "events": events,
    }


def _event_to_payload(event) -> dict[str, Any]:
    raw = dict(event.raw or {})
    title = _with_transport_label(
        {
            "Motorista": raw.get("Motorista") or raw.get("Nome Motorista") or "",
            "Cavalo": raw.get("Cavalo") or raw.get("VeiculoCavaloId") or raw.get("VeiculoCavaloAtualId") or "",
            "Carreta": raw.get("Carreta") or raw.get("Carreta 1") or raw.get("VeiculoCarreta1Id") or raw.get("VeiculoCarreta1AtualId") or "",
            "Destino": raw.get("Destino") or raw.get("Destinatario") or raw.get("DestinatÃ¡rio") or "",
            "Status Operacional": event.status,
        }
    )["Label"]
    return {
        "id": event.record_id,
        "title": title,
        "start": event.start.isoformat(),
        "end": event.end.isoformat(),
        "status": event.status,
        "colorHex": event.color_hex,
        "tableName": event.table_name,
        "transporteId": raw.get("TransporteId") or raw.get("NumeroTransporte") or event.record_id,
        "operacao": raw.get("TipoOperacao") or raw.get("Operacoes") or "",
        "cliente": raw.get("Cliente") or raw.get("Clientes") or raw.get("Nome Cliente") or "",
        "motorista": raw.get("Motorista") or raw.get("Nome Motorista") or "",
        "transportadora": raw.get("Transportadora") or "",
        "destino": raw.get("Destino") or raw.get("Destinatario") or raw.get("Destinatário") or "",
        "peso": raw.get("Peso") or raw.get("Peso transporte") or "",
        "raw": raw,
    }


def _estoque(query: dict[str, list[str]]) -> dict[str, Any]:
    cache = _cache()
    q = _query_value(query, "q")
    limit = _int_query(query, "limit", 5000)
    predicates: list[dict[str, Any]] = []
    for query_name, columns in {
        "localizacao": ("Localizacao Atual", "Localização Atual"),
        "cliente": ("Nome Cliente",),
        "material": ("Material",),
        "status": ("Status Operacional",),
        "statusFiscal": ("Status Fiscal",),
    }.items():
        value = _query_value(query, query_name)
        if value:
            predicates.append({"op": "contains", "columns": columns, "value": value})
    rows = cache.list_rows_filtered(
        ESTOQUE_ATUAL_TABLE,
        predicates=predicates,
        search_text=q,
        limit=limit,
    )
    rows = [
        row
        for row in rows
        if str(row.get("Status Operacional") or row.get("StatusOperacional") or "").strip().casefold()
        != "expedido"
    ]
    rows = _enrich_with_clientes(rows, cache.list_rows("Clientes", limit=5000))
    total_peso = sum(parse_peso(row.get("Peso Atual")) for row in rows)
    return {
        "updatedAt": datetime.now(UTC).astimezone().isoformat(timespec="seconds"),
        "totalLotes": len(rows),
        "totalPeso": total_peso,
        "totalPesoFormatado": format_peso(total_peso),
        "status": status_breakdown(
            rows,
            status_key="Status Operacional",
            peso_key="Peso Atual",
        ),
        "consolidado": consolidate_estoque(rows)[:200],
        "rows": rows,
        "filters": {
            "clientes": _unique(rows, "Nome Cliente"),
            "materiais": _unique(rows, "Material"),
            "localizacoes": _unique(rows, "Localizacao Atual"),
            "statusOperacionais": _unique(rows, "Status Operacional"),
            "statusFiscais": _unique(rows, "Status Fiscal"),
        },
    }


def _enrich_with_clientes(estoque: list[dict[str, Any]], clientes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_name: dict[str, dict[str, Any]] = {}
    for row in clientes:
        name = str(row.get("CLIENTE") or row.get("Nome") or row.get("Nome Cliente") or row.get("Cliente") or "").strip()
        if name:
            by_name[name.casefold()] = row
    enriched: list[dict[str, Any]] = []
    for row in estoque:
        item = dict(row)
        name = str(item.get("Nome Cliente") or "").strip()
        cliente = by_name.get(name.casefold()) if name else None
        item["UF"] = str((cliente or {}).get("UF") or "").strip()
        item["Cidade"] = str((cliente or {}).get("Cidade") or (cliente or {}).get("Mun") or "").strip()
        enriched.append(item)
    return enriched


def _lote_por_etiqueta(code: str) -> dict[str, Any] | None:
    value = str(code or "").strip()
    if not value:
        return None
    lote_from_label = _lote_from_label(value)
    cache = _cache()
    rows = cache.find_rows_by_values(
        ESTOQUE_ATUAL_TABLE,
        ("Lote", "SapRef", "CodigoEtiqueta", "Código Etiqueta"),
        {value, lote_from_label},
        limit=1,
        match="exact",
    )
    if not rows:
        rows = cache.find_rows_by_values(
            ESTOQUE_ATUAL_TABLE,
            ("Lote", "SapRef", "CodigoEtiqueta", "Código Etiqueta"),
            {value, lote_from_label},
            limit=1,
            match="contains",
        )
    return rows[0] if rows else None


def _registrar_evento(payload: dict[str, Any], *, user: dict[str, Any] | None = None) -> dict[str, Any]:
    cache = _cache()
    now = datetime.now().astimezone()
    code = str(payload.get("codigoEtiqueta") or "").strip()
    lote = str(payload.get("lote") or _lote_from_label(code) or code).strip()
    tipo = str(payload.get("tipo") or "").strip() or "Movimentacao"
    status_by_event = {
        "recepcao": "Recepcionado",
        "entrada": "Recepcionado",
        "saida": "Expedido",
        "expedicao": "Expedido",
        "anomalia": "Bloqueado",
        "reclassificacao": "Reclassificado",
        "movimentacao": "Movimentado",
    }
    status_lote = str(payload.get("status") or status_by_event.get(tipo.casefold()) or tipo).strip()
    event = {
        "EventoId": f"MOB-{now.strftime('%Y%m%d%H%M%S%f')}",
        "Lote": lote,
        "SapRef": str(payload.get("sapRef") or lote),
        "Tipo Evento": tipo,
        "Data Evento": now.strftime("%d/%m/%Y %H:%M:%S"),
        "Status": status_lote,
        "Origem": "Expedire Mobile",
        "Transporte": str(payload.get("transporteId") or "").strip(),
        "Localizacao": str(payload.get("localizacao") or "").strip(),
        "Peso": str(payload.get("peso") or "").strip(),
        "CodigoEtiqueta": code,
        "Observacao": str(payload.get("observacao") or "").strip(),
        "TipoAnomalia": str(payload.get("tipoAnomalia") or "").strip(),
        "LoteOriginal": lote,
        "LoteNovo": str(payload.get("loteNovo") or "").strip(),
        "EmpresaId": str((user or {}).get("company_id") or cache.company_id),
        "FilialId": str((user or {}).get("branch_id") or cache.branch_id),
        "CriadoPor": str((user or {}).get("username") or (user or {}).get("name") or ""),
    }
    cache.upsert_rows("Eventos do Lote", [event])
    _atualizar_lote_operacional(cache, lote, payload, status_lote, now)
    transporte_id = str(payload.get("transporteId") or "").strip()
    if transporte_id:
        cache.upsert_rows(
            "Transportes do Lote",
            [
                {
                    "LoteTransporteId": f"{lote}-{transporte_id}-{tipo}",
                    "LoteId": lote,
                    "Lote": lote,
                    "TransporteId": transporte_id,
                    "TipoOperacao": "Saida" if tipo.casefold() in {"saida", "expedicao"} else "Entrada",
                    "TipoVinculo": tipo,
                    "DataVinculo": now.isoformat(timespec="seconds"),
                    "Origem": "Expedire Mobile",
                }
            ],
        )
    images = []
    for image in payload.get("imagens") or payload.get("images") or []:
        if not isinstance(image, dict):
            continue
        image_row = {
            "ImagemAnomaliaId": image.get("ImagemAnomaliaId") or f"IMG-{secrets.token_hex(5).upper()}",
            "EventoId": event["EventoId"],
            "SapRef": event["SapRef"],
            "LoteId": event["Lote"],
            "Lote": event["Lote"],
            "Tipo": event["Tipo Evento"],
            "Imagem": image.get("Imagem") or image.get("url") or image.get("base64") or "",
            "Descricao": image.get("Descricao") or image.get("description") or event["Observacao"],
            "DataHora": event["Data Evento"],
            "UsuarioId": event["CriadoPor"],
        }
        images.append(image_row)
    if images:
        cache.upsert_rows("Imagens", images)
    _audit_mobile(cache, user, action="create", entity_type="Eventos do Lote", entity_id=event["EventoId"], after={"event": event, "images": images})
    return event


def _atualizar_lote_operacional(
    cache: PostgresAppSheetCacheRepository,
    lote: str,
    payload: dict[str, Any],
    status: str,
    now: datetime,
) -> None:
    if not lote:
        return
    rows = cache.find_rows_by_values("Lotes Operacionais", ("Lote", "LoteId"), {lote}, limit=1, match="exact")
    current = dict(rows[0]) if rows else {"Lote": lote, "LoteId": lote, "Origem": "Expedire Mobile"}
    current["StatusOperacional"] = status
    current["Status Operacional"] = status
    if payload.get("peso"):
        current["PesoAtual"] = str(payload.get("peso"))
        current["Peso Atual"] = str(payload.get("peso"))
    if payload.get("localizacao"):
        current["LocalizacaoAtual"] = str(payload.get("localizacao"))
        current["Localizacao Atual"] = str(payload.get("localizacao"))
    tipo = str(payload.get("tipo") or "").casefold()
    if tipo in {"recepcao", "entrada"}:
        current["TemEntrada"] = "Sim"
        current["DataRecepcao"] = now.strftime("%d/%m/%Y %H:%M:%S")
    if tipo in {"saida", "expedicao"}:
        current["DataExpedicao"] = now.strftime("%d/%m/%Y %H:%M:%S")
    if tipo == "anomalia":
        current["StatusBloqueio"] = "Operacional"
        current["MotivoBloqueio"] = str(payload.get("tipoAnomalia") or payload.get("observacao") or "")
    cache.upsert_rows("Lotes Operacionais", [current])


def _registrar_evento_transporte(payload: dict[str, Any], *, user: dict[str, Any] | None = None) -> dict[str, Any]:
    cache = _cache()
    transport_id = str(payload.get("transporteId") or payload.get("TransporteId") or "").strip()
    stage = str(payload.get("stage") or payload.get("tipo") or "").strip().casefold()
    stages = {
        "chegada": ("Chegada", "Motorista no terminal"),
        "inicio": ("InicioOperacao", "Em operacao"),
        "fim": ("FimOperacao", "Operacao finalizada"),
        "liberacao": ("Liberacao", "Liberado"),
    }
    if not transport_id or stage not in stages:
        raise ValueError("Evento de transporte invalido.")
    event_type, status = stages[stage]
    agendamento = _first_row_by_values(cache, "Agendamentos", ("TransporteId", "NumeroTransporte", "Transporte"), transport_id)
    now = datetime.now().astimezone()
    user_id = str((user or {}).get("username") or (user or {}).get("name") or "")
    event = {
        "AgendamentoEventoId": f"MOB-AG-{now.strftime('%Y%m%d%H%M%S%f')}",
        "AgendamentoId": _first(agendamento or {}, "AgendamentoId", "_Id", "Row Id"),
        "TransporteId": transport_id,
        "TipoEvento": event_type,
        "DataHora": now.strftime("%d/%m/%Y %H:%M:%S"),
        "ResponsavelId": user_id,
        "StatusAnterior": _first(agendamento or {}, "Status"),
        "StatusNovo": status,
        "CriadoEm": now.isoformat(timespec="seconds"),
        "CriadoPor": user_id,
    }
    cache.upsert_rows("AgendamentoEventos", [event])
    for table, row in (
        ("Agendamentos", agendamento),
        ("Transportes", _first_row_by_values(cache, "Transportes", ("TransporteId", "NumeroTransporte", "Transporte"), transport_id)),
    ):
        if row:
            updated = dict(row)
            updated["Status"] = status
            updated["AtualizadoEm"] = now.isoformat(timespec="seconds")
            updated["AtualizadoPor"] = user_id
            cache.upsert_rows(table, [updated])
    _audit_mobile(cache, user, action="create", entity_type="AgendamentoEventos", entity_id=event["AgendamentoEventoId"], after=event)
    return event


def _registrar_child(payload: dict[str, Any], *, user: dict[str, Any] | None = None) -> dict[str, Any]:
    cache = _cache()
    table = str(payload.get("tableName") or "").strip()
    if table in {"Lotes Operacionais", "Agendamentos", "Transportes", "Equipamentos"}:
        raise ValueError("Tabelas principais nao podem ser criadas pelo mobile.")
    row = dict(payload.get("values") or {})
    parent = str(payload.get("parentId") or "").strip()
    parent_field = str(payload.get("parentField") or "").strip()
    if parent and parent_field and not row.get(parent_field):
        row[parent_field] = parent
    if not row:
        raise ValueError("Linha filha vazia.")
    cache.upsert_rows(table, [row])
    _audit_mobile(cache, user, action="create", entity_type=table, entity_id=str(next(iter(row.values()), "")), after=row)
    return row


def _excluir_child(payload: dict[str, Any], *, user: dict[str, Any] | None = None) -> dict[str, Any]:
    cache = _cache()
    table = str(payload.get("tableName") or "").strip()
    if table in {"Lotes Operacionais", "Agendamentos", "Transportes", "Equipamentos"}:
        raise ValueError("Tabelas principais nao podem ser excluidas pelo mobile.")
    key = dict(payload.get("key") or {})
    if not table or not key:
        raise ValueError("Exclusao sem tabela ou chave.")
    cache.delete_rows(table, [key])
    _audit_mobile(cache, user, action="delete", entity_type=table, entity_id=str(next(iter(key.values()), "")), before=key)
    return {"ok": True}


def _checklist_specs() -> list[dict[str, Any]]:
    return [
        {
            "tableName": spec.table_name,
            "keyColumn": spec.key_column,
            "label": spec.label,
            "type": spec.checklist_type,
            "items": [
                {
                    "index": index,
                    "column": f"Item{index:02d}",
                    "label": label,
                    "critical": index in spec.critical_items,
                }
                for index, label in enumerate(spec.items, start=1)
            ],
            "requiresPhotos": spec.requires_photos,
            "gateOperations": list(spec.gate_operations),
        }
        for spec in OPERATIONAL_CHECKLIST_SPECS
    ]


def _registrar_checklist(payload: dict[str, Any], *, user: dict[str, Any] | None = None) -> dict[str, Any]:
    cache = _cache()
    table = str(payload.get("tableName") or payload.get("table") or "").strip()
    spec = OPERATIONAL_CHECKLIST_BY_TABLE.get(table)
    if spec is None:
        raise ValueError("Checklist operacional invalido.")
    now = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    row = {header: str(payload.get(header) or "").strip() for header in spec.headers}
    row[spec.key_column] = row.get(spec.key_column) or f"CHK-{secrets.token_hex(5).upper()}"
    row["TransporteId"] = row.get("TransporteId") or str(payload.get("transporteId") or "").strip()
    row["DataHora"] = row.get("DataHora") or now
    row["Filial"] = row.get("Filial") or str((user or {}).get("branch_id") or cache.branch_id)
    row["Responsavel"] = row.get("Responsavel") or str((user or {}).get("name") or (user or {}).get("username") or "")
    answers = payload.get("answers") if isinstance(payload.get("answers"), dict) else {}
    for item in spec.item_columns:
        if item in answers:
            row[item] = answers[item]
    row = enforce_operational_checklist_row(table, row, require_completion=bool(payload.get("complete")))
    cache.upsert_rows(table, [row])
    _audit_mobile(cache, user, action="create", entity_type=table, entity_id=row[spec.key_column], after=row)
    return row


def _equipamentos(query: dict[str, list[str]]) -> list[dict[str, Any]]:
    cache = _cache()
    service = EquipmentGovernanceService({}, cache=cache)
    term = _query_value(query, "q")
    status = _query_value(query, "status")
    equipment_type = _query_value(query, "tipo")
    criticality = _query_value(query, "criticidade")
    if term or status or equipment_type or criticality:
        rows = service.list_equipments(
            term,
            status=status,
            equipment_type=equipment_type,
            criticality=criticality,
        )
        return [item.to_row() for item in rows[: _int_query(query, "limit", 300)]]
    return cache.list_rows("Equipamentos", limit=_int_query(query, "limit", 300))


def _equipment_children(equipment_id: str) -> dict[str, Any]:
    cache = _cache()
    service = EquipmentGovernanceService({}, cache=cache)
    children: dict[str, list[dict[str, Any]]] = {}
    for table in EQUIPMENT_TABLE_HEADERS:
        if table in {"Equipamentos", "Listas"}:
            continue
        try:
            children[table] = service.find_related_rows(table, equipment_id)
        except Exception:
            children[table] = []
    return {
        "equipmentId": equipment_id,
        "forkliftChecklistItems": list(FORKLIFT_CHECKLIST_ITEMS),
        "children": children,
    }


def _registrar_equipment_related(payload: dict[str, Any], *, user: dict[str, Any] | None = None) -> dict[str, Any]:
    cache = _cache()
    service = EquipmentGovernanceService({}, cache=cache)
    table = str(payload.get("tableName") or "").strip()
    equipment_id = str(payload.get("equipmentId") or payload.get("EquipamentoId") or "").strip()
    values = dict(payload.get("values") or payload)
    if not equipment_id:
        equipment_id = str(values.get("EquipamentoId") or "").strip()
    row = service.add_related_row(table, equipment_id, values)
    _audit_mobile(cache, user, action="create", entity_type=table, entity_id=str(next(iter(row.values()), "")), after=row)
    return row


def _audit_mobile(
    cache: PostgresAppSheetCacheRepository,
    user: dict[str, Any] | None,
    *,
    action: str,
    entity_type: str,
    entity_id: str,
    before: Any = None,
    after: Any = None,
) -> None:
    payload = {
        "occurred_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "user_id": str((user or {}).get("id") or (user or {}).get("username") or "mobile"),
        "user_name": str((user or {}).get("name") or (user or {}).get("username") or "Expedire Mobile"),
        "action": action,
        "company_id": str((user or {}).get("company_id") or cache.company_id),
        "branch_id": str((user or {}).get("branch_id") or cache.branch_id),
        "entity_type": entity_type,
        "entity_id": entity_id,
        "source": "expedire_mobile",
        "before_payload": json.dumps(before or {}, ensure_ascii=False, default=str),
        "after_payload": json.dumps(after or {}, ensure_ascii=False, default=str),
        "metadata": json.dumps({"client": "mobile"}, ensure_ascii=False),
    }
    with cache._connect() as conn:  # noqa: SLF001 - API local compartilha infraestrutura do repositorio
        with conn.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS operational_audit_log(
                    id BIGSERIAL PRIMARY KEY,
                    occurred_at TEXT NOT NULL,
                    user_id TEXT DEFAULT '',
                    user_name TEXT DEFAULT '',
                    action TEXT NOT NULL,
                    company_id TEXT DEFAULT 'tsgjml',
                    branch_id TEXT DEFAULT 'tsgjml-matriz',
                    entity_type TEXT NOT NULL,
                    entity_id TEXT DEFAULT '',
                    source TEXT DEFAULT '',
                    before_payload TEXT DEFAULT '',
                    after_payload TEXT DEFAULT '',
                    metadata TEXT DEFAULT ''
                )
                """
            )
            cursor.execute(
                """
                INSERT INTO operational_audit_log(
                    occurred_at, user_id, user_name, action, company_id, branch_id,
                    entity_type, entity_id, source, before_payload, after_payload, metadata
                )
                VALUES (
                    %(occurred_at)s, %(user_id)s, %(user_name)s, %(action)s,
                    %(company_id)s, %(branch_id)s, %(entity_type)s, %(entity_id)s,
                    %(source)s, %(before_payload)s, %(after_payload)s, %(metadata)s
                )
                """,
                payload,
            )


def _first(row: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = row.get(key)
        if value not in (None, ""):
            return str(value).strip()
    return ""


def _norm(value: Any) -> str:
    return str(value or "").strip().casefold()


def _lote_from_label(value: str) -> str:
    text = str(value or "").strip()
    if len(text) < 30:
        return text[:10]
    return f"{text[41:48]}{text[19:22]}"


def _first_row_by_values(
    cache: PostgresAppSheetCacheRepository,
    table_name: str,
    columns: tuple[str, ...],
    value: str,
) -> dict[str, Any] | None:
    if not value:
        return None
    rows = cache.find_rows_by_values(table_name, columns, {value}, limit=5, match="exact")
    if not rows:
        rows = cache.find_rows_by_values(table_name, columns, {value}, limit=5, match="contains")
    needle = _norm(value)
    for row in rows:
        if any(_norm(row.get(column)) == needle for column in columns):
            return row
    return rows[0] if rows else None


def _parse_date(value: str) -> date | None:
    text = str(value or "").strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(text[:10], fmt).date()
        except ValueError:
            continue
    return None


def _unique(rows: list[dict[str, Any]], column: str, limit: int = 200) -> list[str]:
    seen: set[str] = set()
    values: list[str] = []
    for row in rows:
        text = str(row.get(column) or "").strip()
        if not text:
            continue
        key = re.sub(r"\s+", " ", text).casefold()
        if key in seen:
            continue
        seen.add(key)
        values.append(text)
        if len(values) >= limit:
            break
    values.sort(key=str.casefold)
    return values
