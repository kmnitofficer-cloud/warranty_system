"""
Excel Database Engine for Device Warranty Management System.
Cloud-First Architecture: Loads directly from Google Drive into memory and writes back
to Google Drive via Google Drive API v3. Strictly NO local data files and NO dummy seed data.
"""

import os
import io
import json
import logging
import threading
from pathlib import Path
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional, Tuple

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

import config
from google_drive import drive_service

logger = logging.getLogger(__name__)

# Thread lock for concurrency protection
db_lock = threading.Lock()
drive_upload_lock = threading.Lock()

# Header styling for professional Excel appearance
HEADER_FILL = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
THIN_BORDER = Border(
    left=Side(style='thin', color='E2E8F0'),
    right=Side(style='thin', color='E2E8F0'),
    top=Side(style='thin', color='E2E8F0'),
    bottom=Side(style='thin', color='E2E8F0')
)


class ExcelDatabase:
    def __init__(self):
        self.excel_filename = config.EXCEL_FILENAME
        self._in_memory_bytes: Optional[bytes] = None
        self._bytes_version: int = 0
        self._sheet_cache: Dict[str, List[Tuple[Any, ...]]] = {}
        self._cached_version: int = -1
        self._drive_file_id: Optional[str] = None
        self._is_connected: bool = False
        self._init_done: bool = False
        self.async_drive_writes: bool = False
        self._pending_sync_thread: Optional[threading.Thread] = None

    def _set_memory_bytes(self, data: Optional[bytes]):
        """Stores updated workbook bytes and invalidates parsed sheet cache."""
        self._in_memory_bytes = data
        self._bytes_version += 1
        self._sheet_cache = {}
        self._cached_version = -1

    def _get_sheet_rows(self, sheet_name: str) -> List[Tuple[Any, ...]]:
        """Returns cached worksheet rows for the current in-memory workbook version."""
        if self._cached_version != self._bytes_version:
            wb = self._load_workbook(data_only=True)
            cache: Dict[str, List[Tuple[Any, ...]]] = {}
            if wb:
                for title in wb.sheetnames:
                    cache[title] = list(wb[title].iter_rows(values_only=True))
            self._sheet_cache = cache
            self._cached_version = self._bytes_version
        return self._sheet_cache.get(sheet_name, [])

    def is_connected(self) -> bool:
        """Returns True if the database is actively connected to Google Drive."""
        return self._is_connected and self._in_memory_bytes is not None

    def init_database(self, force_refresh: bool = False):
        """
        Initializes the cloud-only database from Google Drive.
        Strictly NO local files and NO dummy seed devices are created.
        If Google Drive is connected:
            Loads workbook from Drive into memory, or creates a clean empty workbook in Drive if not found.
        If Google Drive is disconnected:
            Database remains disconnected and empty until credentials are provided.
        """
        with db_lock:
            if self._init_done and not force_refresh:
                return

            if not drive_service.is_configured():
                logger.warning("Google Drive is not configured. Cloud database is offline (no local data fallback).")
                self._is_connected = False
                self._in_memory_bytes = None
                self._init_done = True
                return

            # Test connection
            conn_ok, msg, _ = drive_service.test_connection()
            if not conn_ok:
                logger.warning(f"Google Drive connection test failed: {msg}")
                self._is_connected = False
                self._in_memory_bytes = None
                self._init_done = True
                return

            # 1. Check direct configured Google Drive File ID if present
            cfg_file_id = getattr(config, "GOOGLE_DRIVE_FILE_ID", None)
            if cfg_file_id:
                logger.info(f"Loading database from Google Drive by configured ID: {cfg_file_id}...")
                bytes_data = drive_service.download_file_bytes(cfg_file_id)
                if bytes_data:
                    self._set_memory_bytes(bytes_data)
                    self._drive_file_id = cfg_file_id
                    self._verify_and_repair_sheets_memory()
                    self._is_connected = True
                    self._init_done = True
                    return

            # 2. Search for existing file in Google Drive by filename
            file_id = drive_service.find_file(self.excel_filename)
            if not file_id and self.excel_filename != "Device_Warranty_Database.xlsx":
                file_id = drive_service.find_file("Device_Warranty_Database.xlsx")

            if file_id:
                logger.info(f"Loading database from Google Drive (ID: {file_id})...")
                bytes_data = drive_service.download_file_bytes(file_id)
                if bytes_data:
                    self._set_memory_bytes(bytes_data)
                    self._drive_file_id = file_id
                    self._verify_and_repair_sheets_memory()
                    self._is_connected = True
                    self._init_done = True
                    return

            # If not found in Google Drive, create clean empty workbook (NO seed devices) and upload to Drive
            logger.info("Database file not found in Google Drive. Creating empty schema in Google Drive...")
            wb = self._create_empty_workbook_memory()
            buf = io.BytesIO()
            wb.save(buf)
            self._set_memory_bytes(buf.getvalue())

            new_file_id = drive_service.upload_file_bytes(self._in_memory_bytes, self.excel_filename)
            if new_file_id:
                self._drive_file_id = new_file_id
                self._is_connected = True
                logger.info(f"Initialized new cloud database in Google Drive with ID: {new_file_id}")
            else:
                self._is_connected = False
                logger.error("Failed to upload initial empty database to Google Drive.")

            self._init_done = True

    def _create_empty_workbook_memory(self) -> openpyxl.Workbook:
        """Creates an empty workbook with styled sheets and default system settings, but ZERO seed devices/claims."""
        wb = openpyxl.Workbook()
        wb.remove(wb.active)

        # 1. Claims Sheet (Warranty Claims & 14-Day SLA)
        ws_claims = wb.create_sheet(title=config.SHEET_CLAIMS)
        self._setup_sheet_headers(ws_claims, config.CLAIM_COLUMNS)

        # 2. Repairs Sheet (Repair Management & 14-Day SLA)
        ws_repairs = wb.create_sheet(title=config.SHEET_REPAIRS)
        self._setup_sheet_headers(ws_repairs, config.REPAIR_COLUMNS)

        # 2. Machines Sheet (Hardware & Windows/Office Licenses)
        ws_machines = wb.create_sheet(title=config.SHEET_MACHINES)
        self._setup_sheet_headers(ws_machines, config.MACHINE_COLUMNS)

        # 3. Sales Sheet (Billing & Invoices)
        ws_sales = wb.create_sheet(title=config.SHEET_SALES)
        self._setup_sheet_headers(ws_sales, config.SALES_COLUMNS)

        # 4. Activity_Log Sheet
        ws_activity = wb.create_sheet(title=config.SHEET_ACTIVITY_LOG)
        self._setup_sheet_headers(ws_activity, config.ACTIVITY_LOG_COLUMNS)

        # 5. Settings Sheet
        ws_settings = wb.create_sheet(title=config.SHEET_SETTINGS)
        self._setup_sheet_headers(ws_settings, config.SETTINGS_COLUMNS)

        # 6. User Permissions Sheet (Master Admin Governance)
        ws_perms = wb.create_sheet(title=config.SHEET_USER_PERMISSIONS)
        self._setup_sheet_headers(ws_perms, config.USER_PERMISSION_COLUMNS)

        # 7. Recycle Bin Sheet (Audit-Only Delete Archive)
        ws_bin = wb.create_sheet(title=config.SHEET_RECYCLE_BIN)
        self._setup_sheet_headers(ws_bin, config.RECYCLE_BIN_COLUMNS)

        # Populate Default System Configuration Settings
        default_settings = [
            ("system_name", config.APP_NAME, "Display title for the warranty system", datetime.now().isoformat()),
            ("claim_sla_days", str(config.CLAIM_SLA_DAYS), "Handling period SLA days for warranty claims", datetime.now().isoformat()),
            ("currency_symbol", config.DEFAULT_CURRENCY, "Currency symbol for sales and prices", datetime.now().isoformat()),
            ("company_name", config.COMPANY_NAME, "Company name for invoices and PDF reports", datetime.now().isoformat()),
            ("admin_email", "admin@equipguard.io", "Primary administrator contact email", datetime.now().isoformat()),
            ("browser_notifications_enabled", "true", "Enable HTML5 desktop browser notifications", datetime.now().isoformat()),
        ]
        for row in default_settings:
            ws_settings.append(row)

        # Log system initialization in Activity Log
        ws_activity.append([
            f"ACT-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            datetime.now().isoformat(),
            "system",
            "Cloud Database Initialized",
            "SYSTEM",
            "Google Drive cloud database schema created with Claims, Machines, and Sales support."
        ])

        self._auto_fit_columns(ws_claims)
        self._auto_fit_columns(ws_repairs)
        self._auto_fit_columns(ws_machines)
        self._auto_fit_columns(ws_sales)
        self._auto_fit_columns(ws_activity)
        self._auto_fit_columns(ws_settings)
        self._auto_fit_columns(ws_perms)
        self._auto_fit_columns(ws_bin)

        return wb

    def _setup_sheet_headers(self, ws, headers: List[str]):
        """Applies headers and professional styling to a worksheet."""
        ws.append(headers)
        for col_num in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_num)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = THIN_BORDER
        ws.row_dimensions[1].height = 28

    def _auto_fit_columns(self, ws):
        """Adjusts column widths based on maximum non-empty contents."""
        max_col = ws.max_column or 1
        max_row = ws.max_row or 1
        col_widths = [12] * max_col
        for row in ws.iter_rows(min_row=1, max_row=max_row, max_col=max_col, values_only=True):
            if not any(v not in (None, "") for v in row):
                continue
            for idx, v in enumerate(row):
                if v not in (None, ""):
                    l = len(str(v)) + 4
                    if l > col_widths[idx]:
                        col_widths[idx] = l
        for idx, width in enumerate(col_widths, start=1):
            ws.column_dimensions[get_column_letter(idx)].width = min(width, 65)

    def _find_last_non_empty_row(self, ws) -> int:
        """Finds the last row index (>= 1) containing any non-empty cell."""
        max_row = ws.max_row or 1
        for r_idx in range(max_row, 0, -1):
            row_vals = [ws.cell(row=r_idx, column=c).value for c in range(1, (ws.max_column or 1) + 1)]
            if any(v not in (None, "") for v in row_vals):
                return r_idx
        return 1

    def _compact_worksheet(self, ws) -> bool:
        """Moves any scattered data rows cleanly to rows 2..N and removes trailing blank Google Sheets rows."""
        max_row = ws.max_row or 1
        max_col = ws.max_column or 1
        if max_row <= 1:
            return False

        non_empty_data = []
        has_gaps_or_blanks = False
        seen_blank = False
        for r_idx in range(2, max_row + 1):
            vals = [ws.cell(row=r_idx, column=c).value for c in range(1, max_col + 1)]
            if any(v not in (None, "") for v in vals):
                if seen_blank:
                    has_gaps_or_blanks = True
                non_empty_data.append(vals)
            else:
                seen_blank = True

        # Trailing empty rows beyond actual data (common when opened in Google Sheets)
        if max_row > (1 + len(non_empty_data)):
            has_gaps_or_blanks = True

        if not has_gaps_or_blanks:
            return False

        ws.delete_rows(2, max_row - 1)
        for offset, vals in enumerate(non_empty_data, start=2):
            for c_idx, val in enumerate(vals, start=1):
                ws.cell(row=offset, column=c_idx, value=val)
        return True

    def _append_row_clean(self, ws, row_values: List[Any]):
        """Writes a new record immediately after the last non-empty row, pruning blank trailing rows."""
        last_row = self._find_last_non_empty_row(ws)
        if (ws.max_row or 1) > last_row:
            ws.delete_rows(last_row + 1, ws.max_row - last_row)
        target_row = last_row + 1
        for col_idx, val in enumerate(row_values, start=1):
            ws.cell(row=target_row, column=col_idx, value=val)

    def _verify_and_repair_sheets_memory(self):
        """Ensures clean 5-sheet schema (Claims, Machines, Sales, Activity_Log, Settings) without losing existing data."""
        if not self._in_memory_bytes:
            return
        try:
            wb = openpyxl.load_workbook(io.BytesIO(self._in_memory_bytes))
            changed = False
            sheets_map = {
                config.SHEET_CLAIMS: config.CLAIM_COLUMNS,
                config.SHEET_REPAIRS: config.REPAIR_COLUMNS,
                config.SHEET_MACHINES: config.MACHINE_COLUMNS,
                config.SHEET_SALES: config.SALES_COLUMNS,
                config.SHEET_ACTIVITY_LOG: config.ACTIVITY_LOG_COLUMNS,
                config.SHEET_SETTINGS: config.SETTINGS_COLUMNS,
                config.SHEET_USER_PERMISSIONS: config.USER_PERMISSION_COLUMNS,
                config.SHEET_RECYCLE_BIN: config.RECYCLE_BIN_COLUMNS
            }
            for title, cols in sheets_map.items():
                if title not in wb.sheetnames:
                    ws = wb.create_sheet(title=title)
                    self._setup_sheet_headers(ws, cols)
                    changed = True
                else:
                    ws = wb[title]
                    existing_headers = [str(cell.value).strip() for cell in ws[1] if cell.value is not None]
                    for col_name in cols:
                        if col_name not in existing_headers:
                            next_col = len(existing_headers) + 1
                            cell = ws.cell(row=1, column=next_col, value=col_name)
                            cell.fill = HEADER_FILL
                            cell.font = HEADER_FONT
                            cell.alignment = Alignment(horizontal="center", vertical="center")
                            cell.border = THIN_BORDER
                            existing_headers.append(col_name)
                            changed = True

            # Migrate existing Claims rows cleanly for new fields (Internal_Ref_ID, Courier_Tracking_ID, completion flags)
            if config.SHEET_CLAIMS in wb.sheetnames:
                ws_c = wb[config.SHEET_CLAIMS]
                c_headers = [str(cell.value).strip() if cell.value is not None else "" for cell in ws_c[1]]
                col_idx_map = {h: idx + 1 for idx, h in enumerate(c_headers) if h}
                for r_idx in range(2, ws_c.max_row + 1):
                    c_id = ws_c.cell(row=r_idx, column=col_idx_map.get("Claim_ID", 1)).value
                    if not c_id:
                        continue
                    # Backfill Internal_Ref_ID if missing
                    if "Internal_Ref_ID" in col_idx_map:
                        ref_cell = ws_c.cell(row=r_idx, column=col_idx_map["Internal_Ref_ID"])
                        if not ref_cell.value:
                            ref_cell.value = f"REF-{1000 + r_idx - 1}"
                            changed = True
                    # Backfill Courier_Tracking_ID from legacy Courier_Details
                    if "Courier_Tracking_ID" in col_idx_map and "Courier_Details" in col_idx_map:
                        tr_cell = ws_c.cell(row=r_idx, column=col_idx_map["Courier_Tracking_ID"])
                        det_val = ws_c.cell(row=r_idx, column=col_idx_map["Courier_Details"]).value
                        if not tr_cell.value and det_val:
                            tr_cell.value = str(det_val).strip()
                            changed = True
                    # Backfill Courier_Complete and Handover_Complete
                    status_val = str(ws_c.cell(row=r_idx, column=col_idx_map.get("Claim_Status", 1)).value or "").strip().lower()
                    is_done = status_val in ("complete", "completed")
                    for flag_col in ("Courier_Complete", "Handover_Complete"):
                        if flag_col in col_idx_map:
                            f_cell = ws_c.cell(row=r_idx, column=col_idx_map[flag_col])
                            if f_cell.value is None or str(f_cell.value).strip() == "":
                                f_cell.value = "Yes" if is_done else "No"
                                changed = True

            # Permanently remove obsolete sheets
            obsolete = ["Devices", "Notifications"]
            for obs in obsolete:
                if obs in wb.sheetnames:
                    wb.remove(wb[obs])
                    changed = True
                    logger.info(f"Removed obsolete legacy sheet '{obs}'.")

            # Prune deprecated/unnecessary columns that contain no data
            for title, allowed_cols in sheets_map.items():
                if title not in wb.sheetnames:
                    continue
                ws = wb[title]
                col_count = ws.max_column or 0
                for col_idx in range(col_count, 0, -1):
                    hdr = str(ws.cell(row=1, column=col_idx).value or "").strip()
                    if hdr and hdr not in allowed_cols:
                        has_data = any(
                            ws.cell(row=r_idx, column=col_idx).value not in (None, "")
                            for r_idx in range(2, (ws.max_row or 1) + 1)
                        )
                        if not has_data:
                            ws.delete_cols(col_idx, 1)
                            changed = True
                            logger.info(f"Removed empty deprecated column '{hdr}' from sheet '{title}'.")

            # Enforce clean sheet order: Claims, Machines, Sales, Activity_Log, Settings
            desired_order = [
                config.SHEET_CLAIMS,
                config.SHEET_MACHINES,
                config.SHEET_SALES,
                config.SHEET_ACTIVITY_LOG,
                config.SHEET_SETTINGS
            ]
            current_sheets = {ws.title: ws for ws in wb.worksheets}
            ordered = [current_sheets[t] for t in desired_order if t in current_sheets]
            for ws in wb.worksheets:
                if ws not in ordered:
                    ordered.append(ws)
            if [ws.title for ws in wb.worksheets] != [ws.title for ws in ordered]:
                wb._sheets = ordered
                changed = True

            # Compact blank/Google-Sheets-padded rows on every sheet
            for ws in wb.worksheets:
                if self._compact_worksheet(ws):
                    changed = True

            if changed:
                self._save_workbook(wb, sync_drive=True)
        except Exception as e:
            logger.error(f"Error checking sheets in memory: {e}")

    def _load_workbook(self, data_only: bool = False) -> Optional[openpyxl.Workbook]:
        """Loads the active workbook from in-memory byte buffer."""
        if not self._in_memory_bytes:
            self.init_database()
        if not self._in_memory_bytes:
            return None
        try:
            return openpyxl.load_workbook(io.BytesIO(self._in_memory_bytes), data_only=data_only)
        except Exception as e:
            logger.error(f"Failed to load workbook from memory: {e}")
            return None

    def _save_workbook(self, wb: openpyxl.Workbook, sync_drive: bool = True) -> bool:
        """Serializes workbook to memory and optionally syncs directly to Google Drive."""
        try:
            buf = io.BytesIO()
            wb.save(buf)
            new_bytes = buf.getvalue()
            self._set_memory_bytes(new_bytes)

            if not sync_drive:
                self._schedule_background_drive_sync(new_bytes)
                return True

            with drive_upload_lock:
                if self._drive_file_id:
                    return drive_service.update_file_bytes(self._drive_file_id, new_bytes)
                elif drive_service.is_configured():
                    file_id = drive_service.find_file(self.excel_filename)
                    if file_id:
                        self._drive_file_id = file_id
                        return drive_service.update_file_bytes(file_id, new_bytes)
                    else:
                        new_id = drive_service.upload_file_bytes(new_bytes, self.excel_filename)
                        self._drive_file_id = new_id
                        return bool(new_id)
            return True
        except Exception as e:
            logger.error(f"Failed to save workbook to Google Drive: {e}")
            return False

    def _schedule_background_drive_sync(self, snapshot_bytes: bytes):
        """Uploads latest workbook snapshot to Google Drive without blocking interactive UI saves."""
        if not drive_service.is_configured():
            return

        def _worker():
            with drive_upload_lock:
                # Skip if a newer write has already updated the buffer
                if self._in_memory_bytes is not snapshot_bytes:
                    return
                if self._drive_file_id:
                    drive_service.update_file_bytes(self._drive_file_id, snapshot_bytes)
                else:
                    file_id = drive_service.find_file(self.excel_filename)
                    if file_id:
                        self._drive_file_id = file_id
                        drive_service.update_file_bytes(file_id, snapshot_bytes)

        t = threading.Thread(target=_worker, daemon=True)
        self._pending_sync_thread = t
        t.start()

    def flush_drive_sync(self, timeout: float = 15.0):
        """Waits for any in-flight background Google Drive sync thread to finish."""
        t = self._pending_sync_thread
        if t and t.is_alive():
            t.join(timeout=timeout)

    # =========================================================================
    # Shared Service Ticket CRUD Helpers (Warranty Claims & Repair Management)
    # =========================================================================

    def _get_ticket_records(
        self,
        sheet_name: str,
        date_field: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Reads all records from a Claims or Repairs sheet, optionally filtered by date range."""
        self.init_database()
        if not self.is_connected():
            return []

        with db_lock:
            records = []
            try:
                rows = self._get_sheet_rows(sheet_name)
                if len(rows) <= 1:
                    return []

                headers = [str(h).strip() for h in rows[0]]
                for r in rows[1:]:
                    if not r or not r[0]:
                        continue
                    item = {}
                    for i, h in enumerate(headers):
                        val = r[i] if i < len(r) else None
                        if isinstance(val, (datetime, date)):
                            val = val.isoformat()
                        item[h] = val

                    if start_date or end_date:
                        r_date = str(item.get(date_field, "")).split("T")[0]
                        if start_date and r_date < str(start_date).split("T")[0]:
                            continue
                        if end_date and r_date > str(end_date).split("T")[0]:
                            continue

                    records.append(item)
            except Exception as e:
                logger.error(f"Error reading {sheet_name} from cloud: {e}")
            return records

    def _get_ticket_by_field(
        self,
        sheet_name: str,
        date_field: str,
        field_name: str,
        target_val: str
    ) -> Optional[Dict[str, Any]]:
        """Finds a ticket record by case-insensitive equality on field_name."""
        if not target_val:
            return None
        target = str(target_val).strip().upper()
        for rec in self._get_ticket_records(sheet_name, date_field):
            if str(rec.get(field_name, "")).strip().upper() == target:
                return rec
        return None

    def _save_ticket_record(
        self,
        sheet_name: str,
        default_columns: List[str],
        id_field: str,
        entity_label: str,
        record_data: Dict[str, Any],
        is_edit: bool = False
    ) -> Tuple[bool, str]:
        """Inserts or updates a Claim/Repair row in Google Drive (matches Internal_Ref_ID first, then primary ID)."""
        self.init_database()
        if not self.is_connected():
            return False, f"Google Drive is disconnected. Connect Google Drive service account to save {entity_label.lower()}s."

        with db_lock:
            try:
                wb = self._load_workbook(data_only=False)
                if not wb:
                    return False, "Could not open Google Drive database workbook."

                if sheet_name not in wb.sheetnames:
                    ws = wb.create_sheet(title=sheet_name)
                    self._setup_sheet_headers(ws, default_columns)
                else:
                    ws = wb[sheet_name]

                headers = [str(cell.value).strip() if cell.value is not None else "" for cell in ws[1]]
                primary_id = str(record_data.get(id_field, "")).strip()
                ref_id = str(record_data.get("Internal_Ref_ID", "")).strip()
                ref_col_idx = headers.index("Internal_Ref_ID") if "Internal_Ref_ID" in headers else None

                row_idx_to_update = None
                if is_edit:
                    if ref_id and ref_col_idx is not None:
                        for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                            if row and ref_col_idx < len(row) and row[ref_col_idx] and str(row[ref_col_idx]).strip().upper() == ref_id.upper():
                                row_idx_to_update = row_idx
                                break
                    if not row_idx_to_update and primary_id:
                        for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                            if row and row[0] and str(row[0]).strip().upper() == primary_id.upper():
                                row_idx_to_update = row_idx
                                break

                row_values = []
                for h in headers:
                    val = record_data.get(h)
                    if isinstance(val, (datetime, date)):
                        val = val.isoformat()
                    row_values.append(val)

                if row_idx_to_update:
                    for col_idx, val in enumerate(row_values, start=1):
                        ws.cell(row=row_idx_to_update, column=col_idx, value=val)
                    msg = f"{entity_label} {primary_id} updated successfully in Google Drive."
                else:
                    self._append_row_clean(ws, row_values)
                    msg = f"{entity_label} {primary_id} created successfully in Google Drive."

                self._auto_fit_columns(ws)
                saved = self._save_workbook(wb, sync_drive=(not self.async_drive_writes))
                if not saved:
                    return False, "Failed to upload updated database to Google Drive."
                return True, msg
            except Exception as e:
                logger.error(f"Error saving {entity_label.lower()}: {e}")
                return False, f"Failed to save {entity_label.lower()}: {str(e)}"

    def _delete_ticket_record(
        self,
        sheet_name: str,
        entity_type: str,
        entity_label: str,
        record_id: str,
        deleted_by: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, str]:
        """Archives a Claim/Repair row to Recycle_Bin and removes it from its active sheet."""
        self.init_database()
        if not self.is_connected():
            return False, "Google Drive is disconnected."

        with db_lock:
            try:
                wb = self._load_workbook(data_only=False)
                if not wb or sheet_name not in wb.sheetnames:
                    return False, "Could not open Google Drive database."

                ws = wb[sheet_name]
                headers = [str(cell.value).strip() if cell.value is not None else "" for cell in ws[1]]
                ref_col_idx = headers.index("Internal_Ref_ID") if "Internal_Ref_ID" in headers else None
                target_str = str(record_id).strip().upper()

                target_row = None
                actual_id = record_id
                for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                    if row and row[0] and str(row[0]).strip().upper() == target_str:
                        target_row = row_idx
                        actual_id = str(row[0]).strip()
                        break
                    if ref_col_idx is not None and row and ref_col_idx < len(row) and row[ref_col_idx] and str(row[ref_col_idx]).strip().upper() == target_str:
                        target_row = row_idx
                        actual_id = str(row[0] or record_id).strip()
                        break

                if not target_row:
                    return False, f"{entity_label} with ID {record_id} not found."

                self._archive_and_delete_row(wb, ws, target_row, entity_type, actual_id, deleted_by=deleted_by)
                saved = self._save_workbook(wb, sync_drive=(not self.async_drive_writes))
                if not saved:
                    return False, f"Failed to sync {entity_label.lower()} deletion to Google Drive."
                return True, f"{entity_label} {record_id} moved to Audit Recycle Bin and removed."
            except Exception as e:
                logger.error(f"Error deleting {entity_label.lower()}: {e}")
                return False, f"Failed to delete {entity_label.lower()}: {str(e)}"

    # =========================================================================
    # Warranty Claims CRUD Operations (14-Day Handling SLA)
    # =========================================================================

    def get_claims(self, start_date: Optional[str] = None, end_date: Optional[str] = None) -> List[Dict[str, Any]]:
        """Reads all warranty claims from the Claims sheet, optionally filtered by claim date range."""
        return self._get_ticket_records(config.SHEET_CLAIMS, "Claim_Date", start_date=start_date, end_date=end_date)

    def get_claim_by_id(self, claim_id: str) -> Optional[Dict[str, Any]]:
        """Finds a claim by unique Claim_ID."""
        return self._get_ticket_by_field(config.SHEET_CLAIMS, "Claim_Date", "Claim_ID", claim_id)

    def get_claim_by_ref_id(self, ref_id: str) -> Optional[Dict[str, Any]]:
        """Finds a claim by its background Internal_Ref_ID."""
        return self._get_ticket_by_field(config.SHEET_CLAIMS, "Claim_Date", "Internal_Ref_ID", ref_id)

    def save_claim(self, claim_data: Dict[str, Any], is_edit: bool = False) -> Tuple[bool, str]:
        """Inserts or updates a claim record in Google Drive (matches Internal_Ref_ID first, then Claim_ID)."""
        return self._save_ticket_record(
            config.SHEET_CLAIMS, config.CLAIM_COLUMNS, "Claim_ID", "Claim", claim_data, is_edit=is_edit
        )

    # =========================================================================
    # Repair Management CRUD Operations (14-Day Handling SLA)
    # =========================================================================

    def get_repairs(self, start_date: Optional[str] = None, end_date: Optional[str] = None) -> List[Dict[str, Any]]:
        """Reads all repairs from the Repairs sheet, optionally filtered by repair date range."""
        return self._get_ticket_records(config.SHEET_REPAIRS, "Repair_Date", start_date=start_date, end_date=end_date)

    def get_repair_by_id(self, job_number: str) -> Optional[Dict[str, Any]]:
        """Finds a repair by unique Job_Number."""
        return self._get_ticket_by_field(config.SHEET_REPAIRS, "Repair_Date", "Job_Number", job_number)

    def get_repair_by_ref_id(self, ref_id: str) -> Optional[Dict[str, Any]]:
        """Finds a repair by its background Internal_Ref_ID."""
        return self._get_ticket_by_field(config.SHEET_REPAIRS, "Repair_Date", "Internal_Ref_ID", ref_id)

    def save_repair(self, repair_data: Dict[str, Any], is_edit: bool = False) -> Tuple[bool, str]:
        """Inserts or updates a repair record in Google Drive (matches Internal_Ref_ID first, then Job_Number)."""
        return self._save_ticket_record(
            config.SHEET_REPAIRS, config.REPAIR_COLUMNS, "Job_Number", "Repair", repair_data, is_edit=is_edit
        )

    def delete_repair(self, job_number: str, deleted_by: Optional[Dict[str, Any]] = None) -> Tuple[bool, str]:
        """Archives a repair record to Recycle_Bin and deletes it by Job_Number or Internal_Ref_ID."""
        return self._delete_ticket_record(config.SHEET_REPAIRS, "Repair", "Repair", job_number, deleted_by=deleted_by)

    def _archive_and_delete_row(
        self,
        wb,
        ws,
        target_row: int,
        entity_type: str,
        record_id: str,
        deleted_by: Optional[Dict[str, Any]] = None,
    ):
        """Archives the full deleted row snapshot into Recycle_Bin BEFORE removing it from active sheets."""
        headers = [str(cell.value).strip() if cell.value is not None else "" for cell in ws[1]]
        raw_vals = [ws.cell(row=target_row, column=i).value for i in range(1, len(headers) + 1)]
        row_dict: Dict[str, Any] = {}
        for idx, h in enumerate(headers):
            if not h:
                continue
            val = raw_vals[idx] if idx < len(raw_vals) else None
            if isinstance(val, (datetime, date)):
                val = val.isoformat()
            row_dict[h] = val

        if entity_type in ("Claim", "Repair"):
            summary = f"{row_dict.get('Customer_Name') or 'Unknown'} — {row_dict.get('Machine_Name') or ''} (S/N: {row_dict.get('Serial_Number') or '—'})"
        elif entity_type == "Sale":
            summary = f"Bill #{row_dict.get('Bill_Number') or record_id} • {row_dict.get('Customer_Name') or 'Unknown'} ({row_dict.get('Currency') or config.DEFAULT_CURRENCY} {row_dict.get('Total_Amount') or 0})"
        elif entity_type == "Machine":
            summary = f"{row_dict.get('Machine_Name') or 'Machine'} (S/N: {row_dict.get('Serial_Number') or '—'})"
        else:
            summary = f"{row_dict.get('Device_Name') or record_id} (S/N: {row_dict.get('Serial_Number') or '—'})"

        actor = deleted_by if isinstance(deleted_by, dict) else {}
        actor_email = str(actor.get("email") or "admin@equipguard.io").strip().lower()
        actor_name = str(actor.get("display_name") or actor.get("profile_name") or actor_email.split("@")[0].title()).strip()
        actor_role = str(actor.get("role_level") or actor.get("role") or "Administrator").strip()

        if config.SHEET_RECYCLE_BIN not in wb.sheetnames:
            ws_bin = wb.create_sheet(title=config.SHEET_RECYCLE_BIN)
            self._setup_sheet_headers(ws_bin, config.RECYCLE_BIN_COLUMNS)
        else:
            ws_bin = wb[config.SHEET_RECYCLE_BIN]

        max_bin = 1000
        for r in ws_bin.iter_rows(min_row=2, values_only=True):
            if r and r[0] and str(r[0]).upper().startswith("BIN-"):
                try:
                    num = int(str(r[0]).split("-")[1])
                    if num > max_bin:
                        max_bin = num
                except (IndexError, ValueError):
                    pass
        trash_id = f"BIN-{max_bin + 1}"

        bin_record = {
            "Trash_ID": trash_id,
            "Entity_Type": entity_type,
            "Record_ID": str(record_id or "").strip(),
            "Summary": summary.strip(),
            "Deleted_By_Email": actor_email,
            "Deleted_By_Name": actor_name,
            "Deleted_By_Role": actor_role,
            "Deleted_At": datetime.now().isoformat(),
            "Original_Data_JSON": json.dumps(row_dict, default=str),
        }

        bin_headers = [str(cell.value).strip() if cell.value is not None else "" for cell in ws_bin[1]]
        ws_bin.append([bin_record.get(h) for h in bin_headers])
        ws.delete_rows(target_row, 1)

    def delete_claim(self, claim_id: str, deleted_by: Optional[Dict[str, Any]] = None) -> Tuple[bool, str]:
        """Archives a claim record to Recycle_Bin and deletes it by Claim_ID or Internal_Ref_ID."""
        return self._delete_ticket_record(config.SHEET_CLAIMS, "Claim", "Claim", claim_id, deleted_by=deleted_by)

    # =========================================================================
    # Sales & Billing Invoices CRUD Operations
    # =========================================================================

    def get_sales(self, start_date: Optional[str] = None, end_date: Optional[str] = None) -> List[Dict[str, Any]]:
        """Reads all sales invoices from the Sales sheet, optionally filtered by Invoice_Date range."""
        self.init_database()
        if not self.is_connected():
            return []

        with db_lock:
            sales = []
            try:
                rows = self._get_sheet_rows(config.SHEET_SALES)
                if len(rows) <= 1:
                    return []

                headers = [str(h).strip() for h in rows[0]]
                for r in rows[1:]:
                    if not r or not r[0]:
                        continue
                    item = {}
                    for i, h in enumerate(headers):
                        val = r[i] if i < len(r) else None
                        if isinstance(val, (datetime, date)):
                            val = val.isoformat()
                        item[h] = val

                    if start_date or end_date:
                        inv_date = str(item.get("Invoice_Date", "")).split("T")[0]
                        if start_date and inv_date < str(start_date).split("T")[0]:
                            continue
                        if end_date and inv_date > str(end_date).split("T")[0]:
                            continue

                    sales.append(item)
            except Exception as e:
                logger.error(f"Error reading sales from cloud: {e}")
            return sales

    def get_sale_by_bill(self, bill_number: str) -> Optional[Dict[str, Any]]:
        """Finds a sales invoice by unique Bill_Number."""
        if not bill_number:
            return None
        sales = self.get_sales()
        target = str(bill_number).strip().upper()
        for s in sales:
            if str(s.get("Bill_Number", "")).strip().upper() == target:
                return s
        return None

    def save_sale(self, sale_data: Dict[str, Any], is_edit: bool = False, original_bill: Optional[str] = None) -> Tuple[bool, str]:
        """Inserts or updates a sales invoice record in Google Drive (matches Sale_ID or original Bill_Number)."""
        self.init_database()
        if not self.is_connected():
            return False, "Google Drive is disconnected. Connect Google Drive service account to save sales."

        with db_lock:
            try:
                wb = self._load_workbook(data_only=False)
                if not wb:
                    return False, "Could not open Google Drive database workbook."

                if config.SHEET_SALES not in wb.sheetnames:
                    ws = wb.create_sheet(title=config.SHEET_SALES)
                    self._setup_sheet_headers(ws, config.SALES_COLUMNS)
                else:
                    ws = wb[config.SHEET_SALES]

                headers = [str(cell.value).strip() if cell.value is not None else "" for cell in ws[1]]
                bill_no = str(sale_data.get("Bill_Number", "")).strip()
                sale_id = str(sale_data.get("Sale_ID", "")).strip()
                match_bill = str(original_bill or bill_no).strip()
                sale_id_idx = headers.index("Sale_ID") if "Sale_ID" in headers else None

                row_idx_to_update = None
                if is_edit:
                    if sale_id and sale_id_idx is not None:
                        for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                            if row and sale_id_idx < len(row) and row[sale_id_idx] and str(row[sale_id_idx]).strip().upper() == sale_id.upper():
                                row_idx_to_update = row_idx
                                break
                    if not row_idx_to_update and match_bill:
                        for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                            if row and row[0] and str(row[0]).strip().upper() == match_bill.upper():
                                row_idx_to_update = row_idx
                                break

                row_values = []
                for h in headers:
                    val = sale_data.get(h)
                    if isinstance(val, (datetime, date)):
                        val = val.isoformat()
                    row_values.append(val)

                if row_idx_to_update:
                    for col_idx, val in enumerate(row_values, start=1):
                        ws.cell(row=row_idx_to_update, column=col_idx, value=val)
                    msg = f"Sales Invoice #{bill_no} updated successfully in Google Drive."
                else:
                    self._append_row_clean(ws, row_values)
                    msg = f"Sales Invoice #{bill_no} saved successfully in Google Drive."

                self._auto_fit_columns(ws)
                saved = self._save_workbook(wb, sync_drive=(not self.async_drive_writes))
                if not saved:
                    return False, "Failed to upload updated database to Google Drive."
                return True, msg
            except Exception as e:
                logger.error(f"Error saving sale: {e}")
                return False, f"Failed to save sale: {str(e)}"

    def delete_sale(self, bill_number: str, deleted_by: Optional[Dict[str, Any]] = None) -> Tuple[bool, str]:
        """Archives a sales invoice record to Recycle_Bin and deletes it by Bill_Number."""
        self.init_database()
        if not self.is_connected():
            return False, "Google Drive is disconnected."

        with db_lock:
            try:
                wb = self._load_workbook(data_only=False)
                if not wb or config.SHEET_SALES not in wb.sheetnames:
                    return False, "Could not open Google Drive database."

                ws = wb[config.SHEET_SALES]
                target_str = str(bill_number).strip().upper()
                target_row = None
                actual_bill = bill_number
                for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                    if row and row[0] and str(row[0]).strip().upper() == target_str:
                        target_row = row_idx
                        actual_bill = str(row[0]).strip()
                        break

                if not target_row:
                    return False, f"Invoice #{bill_number} not found."

                self._archive_and_delete_row(wb, ws, target_row, "Sale", actual_bill, deleted_by=deleted_by)
                saved = self._save_workbook(wb, sync_drive=(not self.async_drive_writes))
                if not saved:
                    return False, "Failed to sync sale deletion to Google Drive."
                return True, f"Invoice #{bill_number} moved to Audit Recycle Bin and removed from active sales."
            except Exception as e:
                logger.error(f"Error deleting sale: {e}")
                return False, f"Failed to delete sale: {str(e)}"

    # =========================================================================
    # Machines & Software License Keys CRUD Operations
    # =========================================================================

    def get_machines(self, start_date: Optional[str] = None, end_date: Optional[str] = None) -> List[Dict[str, Any]]:
        """Reads all machine records with Windows & Office product keys from the Machines sheet."""
        self.init_database()
        if not self.is_connected():
            return []

        with db_lock:
            machines = []
            try:
                rows = self._get_sheet_rows(config.SHEET_MACHINES)
                if len(rows) <= 1:
                    return []

                headers = [str(h).strip() for h in rows[0]]
                for r in rows[1:]:
                    if not r or not r[0]:
                        continue
                    item = {}
                    for i, h in enumerate(headers):
                        val = r[i] if i < len(r) else None
                        if isinstance(val, (datetime, date)):
                            val = val.isoformat()
                        item[h] = val

                    # Date Range Filter (Created_At or Purchase_Date)
                    if start_date or end_date:
                        m_date = str(item.get("Purchase_Date") or item.get("Created_At") or "").split("T")[0]
                        if m_date:
                            if start_date and m_date < str(start_date).split("T")[0]:
                                continue
                            if end_date and m_date > str(end_date).split("T")[0]:
                                continue

                    machines.append(item)
            except Exception as e:
                logger.error(f"Error reading machines from cloud: {e}")
            return machines

    def get_machine_by_id(self, machine_id: str) -> Optional[Dict[str, Any]]:
        """Finds a machine by Machine_ID."""
        machines = self.get_machines()
        target = str(machine_id).strip().upper()
        for m in machines:
            if str(m.get("Machine_ID", "")).strip().upper() == target:
                return m
        return None

    def get_machine_by_serial(self, serial_number: str) -> Optional[Dict[str, Any]]:
        """Finds a machine by Serial_Number."""
        machines = self.get_machines()
        target = str(serial_number).strip().upper()
        for m in machines:
            if str(m.get("Serial_Number", "")).strip().upper() == target:
                return m
        return None

    def save_machine(self, machine_data: Dict[str, Any], is_edit: bool = False) -> Tuple[bool, str]:
        """Inserts or updates a machine record with Windows and Office license keys."""
        self.init_database()
        if not self.is_connected():
            return False, "Google Drive is disconnected. Connect Google Drive service account to save machines."

        with db_lock:
            try:
                wb = self._load_workbook(data_only=False)
                if not wb:
                    return False, "Could not open Google Drive database workbook."

                if config.SHEET_MACHINES not in wb.sheetnames:
                    ws = wb.create_sheet(title=config.SHEET_MACHINES)
                    self._setup_sheet_headers(ws, config.MACHINE_COLUMNS)
                else:
                    ws = wb[config.SHEET_MACHINES]

                headers = [cell.value for cell in ws[1]]
                machine_id = machine_data.get("Machine_ID")

                row_idx_to_update = None
                if is_edit or machine_id:
                    for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                        if row and row[0] and str(row[0]).strip().upper() == str(machine_id).strip().upper():
                            row_idx_to_update = row_idx
                            break

                row_values = []
                for h in headers:
                    val = machine_data.get(h)
                    if isinstance(val, (datetime, date)):
                        val = val.isoformat()
                    row_values.append(val)

                if row_idx_to_update:
                    for col_idx, val in enumerate(row_values, start=1):
                        ws.cell(row=row_idx_to_update, column=col_idx, value=val)
                    msg = f"Machine {machine_id} updated successfully in Google Drive."
                else:
                    self._append_row_clean(ws, row_values)
                    msg = f"Machine {machine_id} added successfully to Google Drive."

                self._auto_fit_columns(ws)
                saved = self._save_workbook(wb, sync_drive=(not self.async_drive_writes))
                if not saved:
                    return False, "Failed to upload updated database to Google Drive."
                return True, msg
            except Exception as e:
                logger.error(f"Error saving machine: {e}")
                return False, f"Failed to save machine: {str(e)}"

    def delete_machine(self, machine_id: str, deleted_by: Optional[Dict[str, Any]] = None) -> Tuple[bool, str]:
        """Archives a machine record to Recycle_Bin and deletes it by Machine_ID."""
        self.init_database()
        if not self.is_connected():
            return False, "Google Drive is disconnected."

        with db_lock:
            try:
                wb = self._load_workbook(data_only=False)
                if not wb or config.SHEET_MACHINES not in wb.sheetnames:
                    return False, "Could not open Google Drive database."

                ws = wb[config.SHEET_MACHINES]
                target_row = None
                actual_id = machine_id
                for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                    if row and row[0] and str(row[0]).strip().upper() == str(machine_id).strip().upper():
                        target_row = row_idx
                        actual_id = str(row[0]).strip()
                        break

                if not target_row:
                    return False, f"Machine with ID {machine_id} not found."

                self._archive_and_delete_row(wb, ws, target_row, "Machine", actual_id, deleted_by=deleted_by)
                saved = self._save_workbook(wb, sync_drive=(not self.async_drive_writes))
                if not saved:
                    return False, "Failed to sync machine deletion to Google Drive."
                return True, f"Machine {machine_id} moved to Audit Recycle Bin and removed from active machines."
            except Exception as e:
                logger.error(f"Error deleting machine: {e}")
                return False, f"Failed to delete machine: {str(e)}"

    # =========================================================================
    # Device CRUD Operations (Legacy Compatibility)
    # =========================================================================

    def get_devices(self) -> List[Dict[str, Any]]:
        """Reads all device records from the Devices sheet in Google Drive."""
        self.init_database()
        if not self.is_connected():
            return []

        with db_lock:
            devices = []
            try:
                wb = self._load_workbook(data_only=True)
                if not wb or config.SHEET_DEVICES not in wb.sheetnames:
                    return []
                ws = wb[config.SHEET_DEVICES]
                rows = list(ws.iter_rows(values_only=True))
                if len(rows) <= 1:
                    return []

                headers = [str(h).strip() for h in rows[0]]
                for r in rows[1:]:
                    if not r or not r[0]:
                        continue
                    item = {}
                    for i, h in enumerate(headers):
                        val = r[i] if i < len(r) else None
                        if isinstance(val, (datetime, date)):
                            val = val.isoformat()
                        item[h] = val
                    devices.append(item)
            except Exception as e:
                logger.error(f"Error reading devices from cloud: {e}")
            return devices

    def get_device_by_id(self, device_id: str) -> Optional[Dict[str, Any]]:
        """Finds a device by its unique Device_ID."""
        devices = self.get_devices()
        for d in devices:
            if str(d.get("Device_ID", "")).strip().upper() == str(device_id).strip().upper():
                return d
        return None

    def get_device_by_serial(self, serial_number: str) -> Optional[Dict[str, Any]]:
        """Finds a device by its Serial_Number."""
        devices = self.get_devices()
        target = str(serial_number).strip().upper()
        for d in devices:
            if str(d.get("Serial_Number", "")).strip().upper() == target:
                return d
        return None

    def save_device(self, device_data: Dict[str, Any], is_edit: bool = False) -> Tuple[bool, str]:
        """
        Inserts or updates a device record in the Devices sheet.
        Persists directly to Google Drive.
        """
        self.init_database()
        if not self.is_connected():
            return False, "Google Drive is disconnected. Connect Google Drive service account to save devices."

        with db_lock:
            try:
                wb = self._load_workbook(data_only=False)
                if not wb:
                    return False, "Could not open Google Drive database workbook."

                if config.SHEET_DEVICES not in wb.sheetnames:
                    return False, f"Sheet '{config.SHEET_DEVICES}' does not exist (migrated to Machines)."

                ws = wb[config.SHEET_DEVICES]
                headers = [cell.value for cell in ws[1]]
                device_id = device_data.get("Device_ID")

                row_idx_to_update = None
                if is_edit or device_id:
                    for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                        if row and row[0] and str(row[0]).strip().upper() == str(device_id).strip().upper():
                            row_idx_to_update = row_idx
                            break

                row_values = []
                for h in headers:
                    val = device_data.get(h)
                    if isinstance(val, (datetime, date)):
                        val = val.isoformat()
                    row_values.append(val)

                if row_idx_to_update:
                    for col_idx, val in enumerate(row_values, start=1):
                        ws.cell(row=row_idx_to_update, column=col_idx, value=val)
                    msg = f"Device {device_id} updated successfully in Google Drive."
                else:
                    ws.append(row_values)
                    msg = f"Device {device_id} added successfully to Google Drive."

                self._auto_fit_columns(ws)
                saved = self._save_workbook(wb)
                if not saved:
                    return False, "Failed to upload updated database to Google Drive."
                return True, msg

            except Exception as e:
                logger.error(f"Error saving device: {e}")
                return False, f"Failed to save device: {str(e)}"

    def delete_device(self, device_id: str) -> Tuple[bool, str]:
        """Deletes a device record by Device_ID directly from Google Drive."""
        self.init_database()
        if not self.is_connected():
            return False, "Google Drive is disconnected."

        with db_lock:
            try:
                wb = self._load_workbook(data_only=False)
                if not wb:
                    return False, "Could not open Google Drive database."

                if config.SHEET_DEVICES not in wb.sheetnames:
                    return False, f"Sheet '{config.SHEET_DEVICES}' does not exist (migrated to Machines)."

                ws = wb[config.SHEET_DEVICES]
                target_row = None
                for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                    if row and row[0] and str(row[0]).strip().upper() == str(device_id).strip().upper():
                        target_row = row_idx
                        break

                if not target_row:
                    return False, f"Device with ID {device_id} not found."

                ws.delete_rows(target_row, 1)
                saved = self._save_workbook(wb, sync_drive=(not self.async_drive_writes))
                if not saved:
                    return False, "Failed to sync deletion to Google Drive."
                return True, f"Device {device_id} deleted successfully from Google Drive."
            except Exception as e:
                logger.error(f"Error deleting device: {e}")
                return False, f"Failed to delete device: {str(e)}"

    # =========================================================================
    # Notifications Operations
    # =========================================================================

    def get_notifications(self) -> List[Dict[str, Any]]:
        """Reads all notification records from the Notifications sheet."""
        self.init_database()
        if not self.is_connected():
            return []

        with db_lock:
            notifs = []
            try:
                wb = self._load_workbook(data_only=True)
                if not wb or config.SHEET_NOTIFICATIONS not in wb.sheetnames:
                    return []
                ws = wb[config.SHEET_NOTIFICATIONS]
                rows = list(ws.iter_rows(values_only=True))
                if len(rows) <= 1:
                    return []

                headers = [str(h).strip() for h in rows[0]]
                for r in rows[1:]:
                    if not r or not r[0]:
                        continue
                    item = {}
                    for i, h in enumerate(headers):
                        val = r[i] if i < len(r) else None
                        if isinstance(val, (datetime, date)):
                            val = val.isoformat()
                        item[h] = val
                    notifs.append(item)
            except Exception as e:
                logger.error(f"Error reading notifications: {e}")
            return notifs

    def save_notifications_batch(self, new_notifications: List[Dict[str, Any]]) -> int:
        """Appends a batch of new notifications to Google Drive."""
        if not new_notifications:
            return 0

        self.init_database()
        if not self.is_connected():
            return 0

        with db_lock:
            count = 0
            try:
                wb = self._load_workbook(data_only=False)
                if not wb or config.SHEET_NOTIFICATIONS not in wb.sheetnames:
                    return 0
                ws = wb[config.SHEET_NOTIFICATIONS]
                headers = [cell.value for cell in ws[1]]

                for notif in new_notifications:
                    row_vals = []
                    for h in headers:
                        val = notif.get(h)
                        if isinstance(val, (datetime, date)):
                            val = val.isoformat()
                        row_vals.append(val)
                    ws.append(row_vals)
                    count += 1

                self._save_workbook(wb, sync_drive=False)
            except Exception as e:
                logger.error(f"Error saving batch notifications: {e}")
            return count

    def mark_notification_read(self, notification_id: str) -> bool:
        """Marks a notification as 'read' in Google Drive."""
        self.init_database()
        if not self.is_connected():
            return False

        with db_lock:
            try:
                wb = self._load_workbook(data_only=False)
                if not wb or config.SHEET_NOTIFICATIONS not in wb.sheetnames:
                    return False
                ws = wb[config.SHEET_NOTIFICATIONS]
                headers = [cell.value for cell in ws[1]]
                status_col_idx = headers.index("Status") + 1 if "Status" in headers else None

                if not status_col_idx:
                    return False

                for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                    if row and row[0] and str(row[0]).strip() == str(notification_id).strip():
                        ws.cell(row=row_idx, column=status_col_idx, value="read")
                        self._save_workbook(wb, sync_drive=False)
                        return True
                return False
            except Exception as e:
                logger.error(f"Error marking notification read: {e}")
                return False

    def mark_all_notifications_read(self) -> int:
        """Marks all unread notifications as 'read'."""
        self.init_database()
        if not self.is_connected():
            return 0

        with db_lock:
            updated_count = 0
            try:
                wb = self._load_workbook(data_only=False)
                if not wb or config.SHEET_NOTIFICATIONS not in wb.sheetnames:
                    return 0
                ws = wb[config.SHEET_NOTIFICATIONS]
                headers = [cell.value for cell in ws[1]]
                status_col_idx = headers.index("Status") + 1 if "Status" in headers else None

                if not status_col_idx:
                    return 0

                for row_idx in range(2, ws.max_row + 1):
                    val = ws.cell(row=row_idx, column=status_col_idx).value
                    if val != "read":
                        ws.cell(row=row_idx, column=status_col_idx, value="read")
                        updated_count += 1

                if updated_count > 0:
                    self._save_workbook(wb, sync_drive=False)
            except Exception as e:
                logger.error(f"Error marking all notifications read: {e}")
            return updated_count

    # =========================================================================
    # Activity Log Operations
    # =========================================================================

    def log_activity(self, user_email: str, action: str, device_id: str, details: str):
        """Appends a new audit record to the Activity_Log sheet."""
        self.init_database()
        if not self.is_connected():
            return

        with db_lock:
            try:
                wb = self._load_workbook(data_only=False)
                if not wb:
                    return
                ws = wb[config.SHEET_ACTIVITY_LOG]
                log_id = f"ACT-{datetime.now().strftime('%Y%m%d%H%M%S')}"
                self._append_row_clean(ws, [
                    log_id,
                    datetime.now().isoformat(),
                    user_email or "system",
                    action,
                    device_id or "N/A",
                    details
                ])
                self._save_workbook(wb, sync_drive=False)
            except Exception as e:
                logger.error(f"Error logging activity: {e}")

    def get_activity_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Reads recent activity log entries sorted newest first."""
        self.init_database()
        if not self.is_connected():
            return []

        with db_lock:
            logs = []
            try:
                rows = self._get_sheet_rows(config.SHEET_ACTIVITY_LOG)
                if len(rows) <= 1:
                    return []

                headers = [str(h).strip() for h in rows[0]]
                for r in reversed(rows[1:]):
                    if not r or not r[0]:
                        continue
                    item = {}
                    for i, h in enumerate(headers):
                        val = r[i] if i < len(r) else None
                        if isinstance(val, (datetime, date)):
                            val = val.isoformat()
                        item[h] = val
                    logs.append(item)
                    if len(logs) >= limit:
                        break
            except Exception as e:
                logger.error(f"Error reading activity logs: {e}")
            return logs

    # =========================================================================
    # Settings Operations
    # =========================================================================

    def get_setting(self, key: str, default: Any = None) -> Any:
        """Retrieves a system configuration setting from the Settings sheet."""
        self.init_database()
        if not self.is_connected():
            return default

        with db_lock:
            try:
                wb = self._load_workbook(data_only=True)
                if not wb or config.SHEET_SETTINGS not in wb.sheetnames:
                    return default
                ws = wb[config.SHEET_SETTINGS]
                for row in ws.iter_rows(min_row=2, values_only=True):
                    if row and row[0] and str(row[0]).strip() == key:
                        return row[1]
            except Exception as e:
                logger.error(f"Error getting setting {key}: {e}")
            return default

    def set_setting(self, key: str, value: Any, description: str = "") -> bool:
        """Sets or updates a configuration key in the Settings sheet."""
        self.init_database()
        if not self.is_connected():
            return False

        with db_lock:
            try:
                wb = self._load_workbook(data_only=False)
                if not wb:
                    return False
                ws = wb[config.SHEET_SETTINGS]
                found = False
                for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                    if row and row[0] and str(row[0]).strip() == key:
                        ws.cell(row=row_idx, column=2, value=str(value))
                        ws.cell(row=row_idx, column=4, value=datetime.now().isoformat())
                        if description:
                            ws.cell(row=row_idx, column=3, value=description)
                        found = True
                        break
                if not found:
                    ws.append([key, str(value), description, datetime.now().isoformat()])
                return self._save_workbook(wb)
            except Exception as e:
                logger.error(f"Error setting setting {key}: {e}")
                return False

    def sync_to_drive(self) -> Tuple[bool, str]:
        """Synchronously pushes in-memory database to Google Drive."""
        if not drive_service.is_configured() or not self._in_memory_bytes:
            return False, "Google Drive is not configured."
        return drive_service.sync_file_bytes(self._in_memory_bytes, self.excel_filename)

    def sync_from_drive(self) -> Tuple[bool, str]:
        """Synchronously pulls latest database from Google Drive."""
        if not drive_service.is_configured():
            return False, "Google Drive is not configured."
        file_id = drive_service.find_file(self.excel_filename)
        if not file_id:
            return False, "File not found in Google Drive."
        data = drive_service.download_file_bytes(file_id)
        if data:
            self._in_memory_bytes = data
            self._drive_file_id = file_id
            self._is_connected = True
            return True, f"Downloaded latest cloud database from Google Drive (File ID: {file_id[:8]}...)."
        return False, "Failed to download cloud database."

    # =========================================================================
    # User Permissions & Audit-Only Recycle Bin Operations
    # =========================================================================

    def get_user_permissions(self) -> List[Dict[str, Any]]:
        """Reads all saved user permission rows from the User_Permissions sheet."""
        self.init_database()
        if not self.is_connected():
            return []

        with db_lock:
            rows_out = []
            try:
                rows = self._get_sheet_rows(config.SHEET_USER_PERMISSIONS)
                if len(rows) <= 1:
                    return []
                headers = [str(h).strip() for h in rows[0]]
                for r in rows[1:]:
                    if not r or not r[0]:
                        continue
                    item = {}
                    for i, h in enumerate(headers):
                        if not h:
                            continue
                        val = r[i] if i < len(r) else None
                        if isinstance(val, (datetime, date)):
                            val = val.isoformat()
                        item[h] = val
                    rows_out.append(item)
            except Exception as e:
                logger.error(f"Error reading user permissions: {e}")
            return rows_out

    def save_user_permission(self, record: Dict[str, Any]) -> Tuple[bool, str]:
        """Inserts or updates a user's permission configuration by User_Email."""
        self.init_database()
        if not self.is_connected():
            return False, "Google Drive is disconnected."

        with db_lock:
            try:
                wb = self._load_workbook(data_only=False)
                if not wb:
                    return False, "Could not open Google Drive database."
                if config.SHEET_USER_PERMISSIONS not in wb.sheetnames:
                    ws = wb.create_sheet(title=config.SHEET_USER_PERMISSIONS)
                    self._setup_sheet_headers(ws, config.USER_PERMISSION_COLUMNS)
                else:
                    ws = wb[config.SHEET_USER_PERMISSIONS]

                headers = [str(cell.value).strip() if cell.value is not None else "" for cell in ws[1]]
                target_email = str(record.get("User_Email", "")).strip().lower()
                if not target_email:
                    return False, "User Email is required."

                row_idx_to_update = None
                for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                    if row and row[0] and str(row[0]).strip().lower() == target_email:
                        row_idx_to_update = row_idx
                        break

                vals = [record.get(h) for h in headers]
                if row_idx_to_update:
                    for col_num, v in enumerate(vals, start=1):
                        ws.cell(row=row_idx_to_update, column=col_num, value=v)
                else:
                    ws.append(vals)

                if not self._save_workbook(wb, sync_drive=(not self.async_drive_writes)):
                    return False, "Failed to sync user permissions to Google Drive."
                return True, f"Permissions updated for {target_email}."
            except Exception as e:
                logger.error(f"Error saving user permission: {e}")
                return False, f"Failed to save user permission: {str(e)}"

    def get_recycle_bin(self) -> List[Dict[str, Any]]:
        """Reads all deleted audit snapshots from Recycle_Bin (newest first, read-only audit)."""
        self.init_database()
        if not self.is_connected():
            return []

        with db_lock:
            entries = []
            try:
                rows = self._get_sheet_rows(config.SHEET_RECYCLE_BIN)
                if len(rows) <= 1:
                    return []
                headers = [str(h).strip() for h in rows[0]]
                for r in reversed(rows[1:]):
                    if not r or not r[0]:
                        continue
                    item: Dict[str, Any] = {}
                    for i, h in enumerate(headers):
                        if not h:
                            continue
                        val = r[i] if i < len(r) else None
                        if isinstance(val, (datetime, date)):
                            val = val.isoformat()
                        item[h] = val
                    raw_json = item.get("Original_Data_JSON") or "{}"
                    try:
                        item["original_data"] = json.loads(raw_json) if isinstance(raw_json, str) else raw_json
                    except Exception:
                        item["original_data"] = {}
                    entries.append(item)
            except Exception as e:
                logger.error(f"Error reading Recycle Bin: {e}")
            return entries


# Singleton instance
excel_db = ExcelDatabase()
