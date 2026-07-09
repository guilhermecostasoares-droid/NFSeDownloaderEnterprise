import time
from datetime import date
from threading import Event

from playwright.sync_api import Page

from app.automation.sap.upload_attachment import SapUploadAttachmentMixin
from app.automation.sap.upload_filter import SapUploadFilterMixin
from app.automation.sap.upload_grid import SapUploadGridMixin
from app.automation.sap.upload_models import (
    DEFAULT_SAP_PORTAL_URL,
    SapUploadError,
    SapUploadItem,
)
from app.automation.sap.upload_navigation import SapUploadNavigationMixin
from app.automation.sap.upload_shared import SapUploadSharedMixin


class SapUploadService(
    SapUploadSharedMixin,
    SapUploadNavigationMixin,
    SapUploadFilterMixin,
    SapUploadGridMixin,
    SapUploadAttachmentMixin,
):
    """Automação do Portal Logística para anexar XML/PDF de NFS-e."""

    DEFAULT_URL = DEFAULT_SAP_PORTAL_URL

    def __init__(self, page: Page, *, url: str | None=None, timeout: int=30000, cancel_event: Event | None=None, on_log=None, filter_start_date: date | None=None, filter_end_date: date | None=None):
        self.page = page
        self.url = url or self.DEFAULT_URL
        self.timeout = timeout
        self.cancel_event = cancel_event
        self.on_log = on_log or (lambda _level, _message: None)
        self._filter_start_date = filter_start_date
        self._filter_end_date = filter_end_date
        self._last_filter_range: tuple[date, date] | None = None
        self._manual_screen_wait_logged = False

    @staticmethod
    def format_sap_date(value: date) -> str:
        months = ('jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez')
        return f'{value.day} de {months[value.month - 1]} de {value.year}'

    def wait_for_login(self, callback=None, timeout=300000):
        self.page.goto(self.url, wait_until='domcontentloaded', timeout=timeout)
        deadline = time.monotonic() + timeout / 1000
        notified = False
        while time.monotonic() < deadline:
            self._raise_if_cancelled()
            if self._portal_ready():
                return
            if callback and (not notified):
                callback(self.url)
                notified = True
            self.page.wait_for_timeout(1000)
        raise SapUploadError('Login no Portal Logística não foi confirmado a tempo.')

    def wait_for_nfse_attach_screen(self):
        self._ensure_nfse_attach_tab()

    def upload(self, item: SapUploadItem):
        self._raise_if_cancelled()
        self._ensure_filter_date(item.customer_invoice_issue_date)
        self._search_customer_invoice(item.customer_invoice)
        row = self._select_customer_invoice_row(item.customer_invoice)
        attachment_status = self._row_attachment_status(row)
        if attachment_status == 'uploaded':
            self.on_log('INFO', f'NF cliente {item.customer_invoice} ja possui anexo no SAP; pulando upload.')
            return
        if attachment_status == 'pending':
            self.on_log('INFO', f'NF cliente {item.customer_invoice} esta com anexo pendente no SAP.')
        self._ensure_files(item)
        self._attach_files(item.xml_path, item.pdf_path, row)

    def check_upload_status(self, customer_invoice: str, customer_invoice_issue_date: date):
        self._raise_if_cancelled()
        self._ensure_filter_date(customer_invoice_issue_date)
        self._search_customer_invoice(customer_invoice)
        row = self._wait_customer_invoice_row(customer_invoice)
        if row is None:
            raise SapUploadError(f'NF cliente {customer_invoice} nao encontrada no periodo filtrado.')
        return self._row_attachment_status(row) or 'unknown'


__all__ = ["SapUploadError", "SapUploadItem", "SapUploadService"]
