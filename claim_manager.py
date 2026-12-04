"""
Warranty Claim & Shared Service Ticket Management Module for KMN IT Guard.
Handles manual Claim IDs / Job Numbers with hidden background reference IDs,
14-day SLA deadline tracking, Bill Number tracing, Courier Tracking ID & Send Date,
two-condition completion tracking (Courier Complete + Customer Hand Over Complete),
and linked Machine Software License Keys.
"""

import re
import logging
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Tuple, Optional

import config
from excel_database import excel_db
from warranty_checker import warranty_checker, parse_date

logger = logging.getLogger(__name__)


def _to_bool(val: Any) -> bool:
    """Normalizes booleans stored in Excel/JSON ('Yes'/'No', True/False, '1'/'0')."""
    if isinstance(val, bool):
        return val
    if val is None:
        return False
    return str(val).strip().lower() in ("true", "yes", "1", "y", "complete", "completed")


def _format_courier_summary(tracking_id: str, send_date: str) -> str:
    """Builds a concise display string from Tracking ID and Send Date."""
    parts = []
    if tracking_id:
        parts.append(f"Tracking: {tracking_id}")
    if send_date:
        parts.append(f"Sent: {send_date}")
    return " | ".join(parts)


class ServiceTicketManager:
    """Base manager shared by Warranty Claims and Repair Management (14-day SLA + Courier/Handover)."""

    id_field: str = "Claim_ID"
    orig_id_field: str = "Original_Claim_ID"
    date_field: str = "Claim_Date"
    status_field: str = "Claim_Status"
    ref_prefix: str = "REF"
    id_label: str = "Warranty Claim ID"
    entity_label: str = "Claim"
    entity_full_label: str = "Warranty claim"

    def _get_all_raw(self, start_date: Optional[str] = None, end_date: Optional[str] = None) -> List[Dict[str, Any]]:
        return excel_db.get_claims(start_date=start_date, end_date=end_date)

    def _get_by_id(self, record_id: str) -> Optional[Dict[str, Any]]:
        return excel_db.get_claim_by_id(record_id)

    def _get_by_ref_id(self, ref_id: str) -> Optional[Dict[str, Any]]:
        return excel_db.get_claim_by_ref_id(ref_id)

    def _save_raw(self, record: Dict[str, Any], is_edit: bool = False) -> Tuple[bool, str]:
        return excel_db.save_claim(record, is_edit=is_edit)

    def _delete_raw(self, record_id: str, deleted_by: Optional[Dict[str, Any]] = None) -> Tuple[bool, str]:
        return excel_db.delete_claim(record_id, deleted_by=deleted_by)

    def generate_internal_ref_id(self) -> str:
        """Generates a background-only unique Internal Reference ID (not shown to users)."""
        records = self._get_all_raw()
        max_num = 1000
        pattern = rf"{re.escape(self.ref_prefix)}-(\d+)"
        for rec in records:
            r_id = str(rec.get("Internal_Ref_ID", "")).strip()
            match = re.search(pattern, r_id, re.IGNORECASE)
            if match:
                try:
                    num = int(match.group(1))
                    if num > max_num:
                        max_num = num
                except ValueError:
                    pass
        return f"{self.ref_prefix}-{max_num + 1}"

    def _validate_ticket_input(
        self,
        data: Dict[str, Any],
        is_edit: bool = False,
        current_id: Optional[str] = None,
        current_ref_id: Optional[str] = None
    ) -> Tuple[bool, str]:
        """Validates required ticket fields, ID uniqueness, dates, and two-condition completion rule."""
        existing: Dict[str, Any] = {}
        if is_edit:
            if current_ref_id:
                existing = self._get_by_ref_id(current_ref_id) or {}
            if not existing and current_id:
                existing = self._get_by_id(current_id) or {}

        record_id = str(data.get(self.id_field, existing.get(self.id_field, ""))).strip()
        customer_name = str(data.get("Customer_Name", existing.get("Customer_Name", ""))).strip()
        customer_contact = str(data.get("Customer_Contact", existing.get("Customer_Contact", ""))).strip()
        machine_name = str(data.get("Machine_Name", existing.get("Machine_Name", ""))).strip()
        serial_number = str(data.get("Serial_Number", existing.get("Serial_Number", ""))).strip()
        ticket_date_val = data.get(self.date_field) or existing.get(self.date_field)
        status = str(data.get(self.status_field, existing.get(self.status_field, "Pending"))).strip()

        if not record_id:
            return False, f"{self.id_label} is required (enter manually)."

        dup = self._get_by_id(record_id)
        if dup:
            dup_ref = str(dup.get("Internal_Ref_ID", "")).strip().upper()
            cur_ref = str(existing.get("Internal_Ref_ID", current_ref_id or "")).strip().upper()
            orig_id = str(existing.get(self.id_field, current_id or "")).strip().upper()
            is_same_record = is_edit and ((cur_ref and dup_ref == cur_ref) or (orig_id and record_id.upper() == orig_id))
            if not is_same_record:
                return False, f"{self.id_label} '{record_id}' already exists. Please enter a unique {self.id_label}."

        if not customer_name:
            return False, "Customer Name is required."
        if not customer_contact:
            return False, "Customer Contact Details (phone or email) are required."
        if not machine_name:
            return False, "Machine Name / Model is required."
        if not serial_number:
            return False, "Machine Serial Number is required."

        ticket_date = parse_date(ticket_date_val)
        if not ticket_date:
            return False, "A valid Item in Date is required (YYYY-MM-DD)."

        if status and status not in config.CLAIM_STATUSES:
            return False, f"Invalid status. Must be one of: {', '.join(config.CLAIM_STATUSES)}"

        courier_done = _to_bool(data.get("Courier_Complete", existing.get("Courier_Complete", False)))
        handover_done = _to_bool(data.get("Handover_Complete", existing.get("Handover_Complete", False)))

        if status.lower() in ("complete", "completed") and not (courier_done and handover_done):
            return False, f"A {self.entity_label.lower()} can only be marked Complete when both Courier Complete and Customer Hand Over Complete are fulfilled."

        handover_date_val = data.get("Handover_Date", existing.get("Handover_Date", ""))
        if handover_date_val and not parse_date(handover_date_val):
            return False, "Customer Hand Over Date must be a valid date (YYYY-MM-DD)."

        send_date_val = data.get("Courier_Send_Date", existing.get("Courier_Send_Date", ""))
        if send_date_val and not parse_date(send_date_val):
            return False, "Courier Send Date must be a valid date (YYYY-MM-DD)."

        return True, "Validation successful."

    def _resolve_status_and_completion(
        self,
        requested_status: str,
        courier_done: bool,
        handover_done: bool,
        handover_date_val: str
    ) -> Tuple[str, str, str]:
        """Enforces two-condition completion rule across Courier Complete and Handover Complete."""
        now_date = date.today().isoformat()
        parsed_handover = parse_date(handover_date_val)
        handover_date_str = parsed_handover.isoformat() if parsed_handover else ""

        if courier_done and handover_done:
            final_status = "Complete"
            if not handover_date_str:
                handover_date_str = now_date
            completed_date = handover_date_str
        elif courier_done or handover_done:
            final_status = requested_status if requested_status.lower() in ("rejected", "cancelled") else "In Progress"
            completed_date = ""
        else:
            if requested_status.lower() in ("complete", "completed"):
                final_status = "Pending"
            elif requested_status.lower() == "processing":
                final_status = "In Progress"
            else:
                final_status = requested_status or "Pending"
            completed_date = ""

        return final_status, handover_date_str, completed_date

    def _build_record(
        self,
        record_id: str,
        internal_ref_id: str,
        data: Dict[str, Any],
        existing: Optional[Dict[str, Any]],
        is_edit: bool
    ) -> Dict[str, Any]:
        """Builds a normalized dict matching CLAIM_COLUMNS / REPAIR_COLUMNS."""
        base = existing or {}
        ticket_date = parse_date(data.get(self.date_field)) or (parse_date(base.get(self.date_field)) if is_edit else None)
        deadline_date = ticket_date + timedelta(days=config.CLAIM_SLA_DAYS) if ticket_date else None
        now_iso = datetime.now().isoformat()

        courier_done = _to_bool(data.get("Courier_Complete", base.get("Courier_Complete", False)))
        handover_done = _to_bool(data.get("Handover_Complete", base.get("Handover_Complete", False)))
        requested_status = str(data.get(self.status_field, base.get(self.status_field, "Pending")) or "Pending").strip()
        raw_handover = str(data.get("Handover_Date", base.get("Handover_Date", "")) or "").strip()
        status, handover_date_str, completed_date = self._resolve_status_and_completion(
            requested_status, courier_done, handover_done, raw_handover
        )

        tracking_id = str(data.get("Courier_Tracking_ID", base.get("Courier_Tracking_ID", "")) or "").strip()
        send_date_parsed = parse_date(data.get("Courier_Send_Date", base.get("Courier_Send_Date", "")))
        send_date_str = send_date_parsed.isoformat() if send_date_parsed else ""
        courier_summary = _format_courier_summary(tracking_id, send_date_str) or str(
            data.get("Courier_Details", base.get("Courier_Details", "")) or ""
        ).strip()

        serial_number = str(data.get("Serial_Number", base.get("Serial_Number", ""))).strip()
        win_key = str(data.get("Windows_Key", base.get("Windows_Key", "")) or "").strip().upper()
        off_key = str(data.get("Office_Key", base.get("Office_Key", "")) or "").strip().upper()

        if serial_number and (not win_key or not off_key):
            matched_machine = excel_db.get_machine_by_serial(serial_number)
            if matched_machine:
                win_key = win_key or str(matched_machine.get("Windows_Key", "") or "").strip().upper()
                off_key = off_key or str(matched_machine.get("Office_Key", "") or "").strip().upper()

        return {
            self.id_field: record_id,
            "Internal_Ref_ID": internal_ref_id,
            "Bill_Number": str(data.get("Bill_Number", base.get("Bill_Number", "")) or "").strip(),
            "Customer_Name": str(data.get("Customer_Name", base.get("Customer_Name", ""))).strip(),
            "Customer_Contact": str(data.get("Customer_Contact", base.get("Customer_Contact", ""))).strip(),
            "Machine_Name": str(data.get("Machine_Name", base.get("Machine_Name", ""))).strip(),
            "Serial_Number": serial_number,
            "Windows_Key": win_key,
            "Office_Key": off_key,
            self.date_field: ticket_date.isoformat() if ticket_date else (base.get(self.date_field, "") if is_edit else now_iso[:10]),
            "Deadline_Date": deadline_date.isoformat() if deadline_date else (base.get("Deadline_Date", "") if is_edit else ""),
            "Courier_Tracking_ID": tracking_id,
            "Courier_Send_Date": send_date_str,
            "Courier_Complete": "Yes" if courier_done else "No",
            "Handover_Complete": "Yes" if handover_done else "No",
            "Handover_Date": handover_date_str,
            "Courier_Details": courier_summary,
            self.status_field: status,
            "Completed_Date": completed_date,
            "Issue": str(data.get("Issue", base.get("Issue", "")) or "").strip(),
            "Remarks": str(data.get("Remarks", base.get("Remarks", "")) or "").strip(),
            "Created_At": base.get("Created_At", now_iso) if is_edit else now_iso,
            "Updated_At": now_iso,
        }

    def _add_ticket(self, data: Dict[str, Any], user_email: str = "admin@equipguard.io") -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Validates and creates a new Claim/Repair record."""
        is_valid, msg = self._validate_ticket_input(data, is_edit=False)
        if not is_valid:
            return False, msg, None

        record_id = str(data.get(self.id_field, "")).strip()
        internal_ref_id = str(data.get("Internal_Ref_ID") or "").strip() or self.generate_internal_ref_id()
        record = self._build_record(record_id, internal_ref_id, data, existing=None, is_edit=False)

        success, save_msg = self._save_raw(record, is_edit=False)
        if not success:
            return False, save_msg, None

        excel_db.log_activity(
            user_email=user_email,
            action=f"{self.entity_label} Created",
            device_id=record_id,
            details=f"New {self.entity_full_label.lower()} {record_id} submitted for {record['Customer_Name']} (Bill #: {record['Bill_Number'] or 'N/A'}, S/N: {record['Serial_Number']}). 14-Day Deadline: {record['Deadline_Date']}."
        )
        return True, f"{self.entity_full_label} {record_id} created successfully.", record

    def _update_ticket(
        self,
        record_id: str,
        data: Dict[str, Any],
        user_email: str = "admin@equipguard.io"
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Updates an existing Claim/Repair record with SLA & completion rule enforcement."""
        ref_id = str(data.get("Internal_Ref_ID", "")).strip()
        orig_id = str(data.get(self.orig_id_field, "")).strip()
        existing = self._get_by_ref_id(ref_id) if ref_id else None
        if not existing and orig_id:
            existing = self._get_by_id(orig_id)
        if not existing:
            existing = self._get_by_id(record_id)
        if not existing:
            return False, f"{self.entity_label} with ID {record_id} not found.", None

        resolved_ref_id = str(existing.get("Internal_Ref_ID") or "").strip() or self.generate_internal_ref_id()
        is_valid, msg = self._validate_ticket_input(
            data,
            is_edit=True,
            current_id=existing.get(self.id_field),
            current_ref_id=resolved_ref_id
        )
        if not is_valid:
            return False, msg, None

        new_id = str(data.get(self.id_field, existing.get(self.id_field, record_id))).strip()
        updated_record = self._build_record(new_id, resolved_ref_id, data, existing=existing, is_edit=True)

        success, save_msg = self._save_raw(updated_record, is_edit=True)
        if not success:
            return False, save_msg, None

        excel_db.log_activity(
            user_email=user_email,
            action=f"{self.entity_label} Updated",
            device_id=new_id,
            details=f"{self.entity_label} {new_id} updated: Status='{updated_record[self.status_field]}', CourierComplete={updated_record['Courier_Complete']}, HandoverComplete={updated_record['Handover_Complete']}."
        )
        return True, f"{self.entity_label} {new_id} updated successfully.", updated_record

    def _delete_ticket(
        self,
        record_id: str,
        user_email: str = "admin@equipguard.io",
        deleted_by: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, str]:
        """Archives and deletes a Claim/Repair record into Audit Recycle Bin."""
        existing = self._get_by_id(record_id) or self._get_by_ref_id(record_id)
        if not existing:
            return False, f"{self.entity_label} with ID {record_id} not found."

        actor = deleted_by or {"email": user_email}
        success, msg = self._delete_raw(record_id, deleted_by=actor)
        if not success:
            return False, msg

        display_id = existing.get(self.id_field, record_id)
        excel_db.log_activity(
            user_email=user_email,
            action=f"{self.entity_label} Deleted",
            device_id=display_id,
            details=f"{self.entity_full_label} {display_id} for {existing.get('Customer_Name')} was archived to Recycle Bin and deleted."
        )
        return True, f"{self.entity_label} {display_id} deleted and archived to Audit Recycle Bin."

    def _get_all_tickets_enriched(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        status: Optional[str] = None,
        as_of_date: Optional[date] = None
    ) -> List[Dict[str, Any]]:
        """Retrieves all records enriched with 14-day SLA calculations and linked machine/sale info."""
        records = self._get_all_raw(start_date=start_date, end_date=end_date)
        machines = excel_db.get_machines()
        sales = excel_db.get_sales()

        machines_by_serial = {
            str(m.get("Serial_Number", "")).strip().upper(): m
            for m in machines if m.get("Serial_Number")
        }
        sales_by_bill = {
            str(s.get("Bill_Number", "")).strip().upper(): s
            for s in sales if s.get("Bill_Number")
        }

        enriched = []
        for rec in records:
            r_status = str(rec.get(self.status_field, "Pending")).strip()
            r_status_low = r_status.lower()

            if status and status.lower() != "all":
                s_filter = status.lower()
                if s_filter == "overdue":
                    if not warranty_checker.calculate_claim_sla(rec, as_of_date=as_of_date).get("is_overdue"):
                        continue
                elif s_filter == "due_soon":
                    if not warranty_checker.calculate_claim_sla(rec, as_of_date=as_of_date).get("is_due_soon"):
                        continue
                elif s_filter in ("complete", "completed"):
                    if r_status_low not in ("complete", "completed"):
                        continue
                elif s_filter in ("in progress", "processing"):
                    if r_status_low not in ("in progress", "processing"):
                        continue
                elif r_status_low != s_filter:
                    continue

            sla = warranty_checker.calculate_claim_sla(rec, as_of_date=as_of_date)
            serial_key = str(rec.get("Serial_Number", "")).strip().upper()
            linked_machine = machines_by_serial.get(serial_key)

            win_key = str(rec.get("Windows_Key") or (linked_machine.get("Windows_Key") if linked_machine else "") or "").strip().upper()
            off_key = str(rec.get("Office_Key") or (linked_machine.get("Office_Key") if linked_machine else "") or "").strip().upper()

            bill_no = str(rec.get("Bill_Number", "") or "").strip()
            linked_sale = sales_by_bill.get(bill_no.upper()) if bill_no else None

            courier_done = _to_bool(rec.get("Courier_Complete"))
            handover_done = _to_bool(rec.get("Handover_Complete"))
            if r_status_low in ("complete", "completed") and not (courier_done and handover_done):
                courier_done = True
                handover_done = True

            merged = {
                **rec,
                **sla,
                "Windows_Key": win_key,
                "Office_Key": off_key,
                "courier_complete": courier_done,
                "handover_complete": handover_done,
                "has_linked_machine": linked_machine is not None,
                "linked_machine_id": linked_machine.get("Machine_ID") if linked_machine else None,
                "has_linked_sale": linked_sale is not None,
                "linked_sale_date": linked_sale.get("Invoice_Date") if linked_sale else None,
                "Courier_Tracking_ID": rec.get("Courier_Tracking_ID") or rec.get("Courier_Details") or "",
                "Courier_Send_Date": str(rec.get("Courier_Send_Date") or "").split("T")[0],
                "Handover_Date": str(rec.get("Handover_Date") or "").split("T")[0],
            }
            enriched.append(merged)

        def sort_priority(item):
            if item.get("is_overdue"):
                return (0, item.get("days_remaining", 0))
            if item.get("is_due_soon"):
                return (1, item.get("days_remaining", 0))
            if str(item.get(self.status_field, "")).lower() in ("complete", "completed"):
                return (3, 0)
            return (2, item.get("days_remaining", 99))

        enriched.sort(key=sort_priority)
        return enriched


class ClaimManager(ServiceTicketManager):
    """Warranty Claim Management service built on ServiceTicketManager."""

    def validate_claim_input(
        self,
        data: Dict[str, Any],
        is_edit: bool = False,
        current_id: Optional[str] = None,
        current_ref_id: Optional[str] = None
    ) -> Tuple[bool, str]:
        """Validates Warranty Claim input fields."""
        return self._validate_ticket_input(data, is_edit=is_edit, current_id=current_id, current_ref_id=current_ref_id)

    def add_claim(self, data: Dict[str, Any], user_email: str = "admin@equipguard.io") -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Validates and creates a warranty claim."""
        return self._add_ticket(data, user_email=user_email)

    def update_claim(
        self,
        claim_id: str,
        data: Dict[str, Any],
        user_email: str = "admin@equipguard.io"
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Updates an existing warranty claim."""
        return self._update_ticket(claim_id, data, user_email=user_email)

    def delete_claim(
        self,
        claim_id: str,
        user_email: str = "admin@equipguard.io",
        deleted_by: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, str]:
        """Archives and deletes a warranty claim record."""
        return self._delete_ticket(claim_id, user_email=user_email, deleted_by=deleted_by)

    def get_all_claims_enriched(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        status: Optional[str] = None,
        as_of_date: Optional[date] = None
    ) -> List[Dict[str, Any]]:
        """Retrieves all warranty claims enriched with SLA and linked machine/sale metadata."""
        return self._get_all_tickets_enriched(
            start_date=start_date, end_date=end_date, status=status, as_of_date=as_of_date
        )


# Global Singleton Instance
claim_manager = ClaimManager()
