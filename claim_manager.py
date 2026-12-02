"""
Warranty Claim Management Module for EquipGuard.
Handles manual Warranty Claim IDs with hidden background reference IDs,
14-day SLA deadline tracking, Bill Number tracing, Courier Tracking ID & Send Date,
two-condition completion tracking (Courier Complete + Customer Hand Over Complete),
and linked Machine Software License Keys.
"""

import re
import uuid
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


class ClaimManager:
    def generate_internal_ref_id(self) -> str:
        """Generates a background-only unique Internal Reference ID (not shown to users)."""
        claims = excel_db.get_claims()
        max_num = 1000
        for c in claims:
            r_id = str(c.get("Internal_Ref_ID", "")).strip()
            match = re.search(r"REF-(\d+)", r_id, re.IGNORECASE)
            if match:
                try:
                    num = int(match.group(1))
                    if num > max_num:
                        max_num = num
                except ValueError:
                    pass
        return f"REF-{max_num + 1}"

    def validate_claim_input(
        self,
        data: Dict[str, Any],
        is_edit: bool = False,
        current_id: Optional[str] = None,
        current_ref_id: Optional[str] = None
    ) -> Tuple[bool, str]:
        """
        Validates required claim fields:
        - Manual Claim ID (required and unique)
        - Customer Name, Customer Contact, Machine Name/Model, Serial Number, Warranty Claim Date
        - Completion rule: Status cannot be Complete unless both Courier Complete and Handover Complete are True.
        """
        existing = {}
        if is_edit:
            if current_ref_id:
                existing = excel_db.get_claim_by_ref_id(current_ref_id) or {}
            if not existing and current_id:
                existing = excel_db.get_claim_by_id(current_id) or {}

        claim_id = str(data.get("Claim_ID", existing.get("Claim_ID", ""))).strip()
        customer_name = str(data.get("Customer_Name", existing.get("Customer_Name", ""))).strip()
        customer_contact = str(data.get("Customer_Contact", existing.get("Customer_Contact", ""))).strip()
        machine_name = str(data.get("Machine_Name", existing.get("Machine_Name", ""))).strip()
        serial_number = str(data.get("Serial_Number", existing.get("Serial_Number", ""))).strip()
        claim_date_val = data.get("Claim_Date") or existing.get("Claim_Date")
        status = str(data.get("Claim_Status", existing.get("Claim_Status", "Pending"))).strip()

        if not claim_id:
            return False, "Warranty Claim ID is required (enter manually)."

        # Enforce Claim_ID uniqueness
        dup = excel_db.get_claim_by_id(claim_id)
        if dup:
            dup_ref = str(dup.get("Internal_Ref_ID", "")).strip().upper()
            cur_ref = str(existing.get("Internal_Ref_ID", current_ref_id or "")).strip().upper()
            orig_id = str(existing.get("Claim_ID", current_id or "")).strip().upper()
            is_same_record = is_edit and ((cur_ref and dup_ref == cur_ref) or (orig_id and claim_id.upper() == orig_id))
            if not is_same_record:
                return False, f"Warranty Claim ID '{claim_id}' already exists. Please enter a unique Claim ID."

        if not customer_name:
            return False, "Customer Name is required."

        if not customer_contact:
            return False, "Customer Contact Details (phone or email) are required."

        if not machine_name:
            return False, "Machine Name / Model is required."

        if not serial_number:
            return False, "Machine Serial Number is required."

        claim_date = parse_date(claim_date_val)
        if not claim_date:
            return False, "A valid Item in Date is required (YYYY-MM-DD)."

        if status and status not in config.CLAIM_STATUSES:
            return False, f"Invalid claim status. Must be one of: {', '.join(config.CLAIM_STATUSES)}"

        courier_done = _to_bool(data.get("Courier_Complete", existing.get("Courier_Complete", False)))
        handover_done = _to_bool(data.get("Handover_Complete", existing.get("Handover_Complete", False)))

        if status.lower() in ("complete", "completed") and not (courier_done and handover_done):
            return False, "A claim can only be marked Complete when both Courier Complete and Customer Hand Over Complete are fulfilled."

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
        """
        Enforces two-condition completion rule:
        - Both Courier Complete and Customer Hand Over Complete => Status = 'Complete'
        - Only one condition completed => Status = 'In Progress'
        - Neither completed => keeps 'Pending' / 'In Progress' / 'Rejected' / 'Cancelled'
        """
        now_date = date.today().isoformat()
        parsed_handover = parse_date(handover_date_val)
        handover_date_str = parsed_handover.isoformat() if parsed_handover else ""

        if courier_done and handover_done:
            final_status = "Complete"
            if not handover_date_str:
                handover_date_str = now_date
            completed_date = handover_date_str
        elif courier_done or handover_done:
            if requested_status.lower() in ("rejected", "cancelled"):
                final_status = requested_status
            else:
                final_status = "In Progress"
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

    def add_claim(self, data: Dict[str, Any], user_email: str = "admin@equipguard.io") -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Validates and persists a new customer warranty claim with manual Claim ID & 14-day SLA."""
        is_valid, msg = self.validate_claim_input(data, is_edit=False)
        if not is_valid:
            return False, msg, None

        claim_id = str(data.get("Claim_ID", "")).strip()
        internal_ref_id = str(data.get("Internal_Ref_ID") or "").strip() or self.generate_internal_ref_id()
        claim_date = parse_date(data.get("Claim_Date"))
        deadline_date = claim_date + timedelta(days=config.CLAIM_SLA_DAYS) if claim_date else None
        now_iso = datetime.now().isoformat()

        courier_done = _to_bool(data.get("Courier_Complete", False))
        handover_done = _to_bool(data.get("Handover_Complete", False))
        requested_status = str(data.get("Claim_Status", "Pending")).strip() or "Pending"
        status, handover_date_str, completed_date = self._resolve_status_and_completion(
            requested_status,
            courier_done,
            handover_done,
            str(data.get("Handover_Date", "")).strip()
        )

        tracking_id = str(data.get("Courier_Tracking_ID", "")).strip()
        send_date_parsed = parse_date(data.get("Courier_Send_Date"))
        send_date_str = send_date_parsed.isoformat() if send_date_parsed else ""
        courier_summary = _format_courier_summary(tracking_id, send_date_str) or str(data.get("Courier_Details", "")).strip()

        serial_number = str(data.get("Serial_Number", "")).strip()
        win_key = str(data.get("Windows_Key", "")).strip().upper()
        off_key = str(data.get("Office_Key", "")).strip().upper()

        # Pull license keys from registered machine by serial number if not explicitly supplied
        if serial_number and (not win_key or not off_key):
            matched_machine = excel_db.get_machine_by_serial(serial_number)
            if matched_machine:
                win_key = win_key or str(matched_machine.get("Windows_Key", "")).strip().upper()
                off_key = off_key or str(matched_machine.get("Office_Key", "")).strip().upper()

        claim_record = {
            "Claim_ID": claim_id,
            "Internal_Ref_ID": internal_ref_id,
            "Bill_Number": str(data.get("Bill_Number", "")).strip(),
            "Customer_Name": str(data.get("Customer_Name", "")).strip(),
            "Customer_Contact": str(data.get("Customer_Contact", "")).strip(),
            "Machine_Name": str(data.get("Machine_Name", "")).strip(),
            "Serial_Number": serial_number,
            "Windows_Key": win_key,
            "Office_Key": off_key,
            "Claim_Date": claim_date.isoformat() if claim_date else now_iso[:10],
            "Deadline_Date": deadline_date.isoformat() if deadline_date else "",
            "Courier_Tracking_ID": tracking_id,
            "Courier_Send_Date": send_date_str,
            "Courier_Complete": "Yes" if courier_done else "No",
            "Handover_Complete": "Yes" if handover_done else "No",
            "Handover_Date": handover_date_str,
            "Courier_Details": courier_summary,
            "Claim_Status": status,
            "Completed_Date": completed_date,
            "Issue": str(data.get("Issue", "") or "").strip(),
            "Remarks": str(data.get("Remarks", "")).strip(),
            "Created_At": now_iso,
            "Updated_At": now_iso
        }

        success, save_msg = excel_db.save_claim(claim_record, is_edit=False)
        if not success:
            return False, save_msg, None

        excel_db.log_activity(
            user_email=user_email,
            action="Claim Created",
            device_id=claim_id,
            details=f"New warranty claim {claim_id} submitted for {claim_record['Customer_Name']} (Bill #: {claim_record['Bill_Number'] or 'N/A'}, S/N: {serial_number}). 14-Day Deadline: {claim_record['Deadline_Date']}."
        )

        return True, f"Warranty claim {claim_id} created successfully.", claim_record

    def update_claim(
        self,
        claim_id: str,
        data: Dict[str, Any],
        user_email: str = "admin@equipguard.io"
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Updates an existing warranty claim with completion tracking and SLA enforcement."""
        ref_id = str(data.get("Internal_Ref_ID", "")).strip()
        orig_id = str(data.get("Original_Claim_ID", "")).strip()
        existing = excel_db.get_claim_by_ref_id(ref_id) if ref_id else None
        if not existing and orig_id:
            existing = excel_db.get_claim_by_id(orig_id)
        if not existing:
            existing = excel_db.get_claim_by_id(claim_id)
        if not existing:
            return False, f"Claim with ID {claim_id} not found.", None

        resolved_ref_id = str(existing.get("Internal_Ref_ID") or "").strip() or self.generate_internal_ref_id()

        is_valid, msg = self.validate_claim_input(
            data,
            is_edit=True,
            current_id=existing.get("Claim_ID"),
            current_ref_id=resolved_ref_id
        )
        if not is_valid:
            return False, msg, None

        new_claim_id = str(data.get("Claim_ID", existing.get("Claim_ID", claim_id))).strip()
        claim_date = parse_date(data.get("Claim_Date")) or parse_date(existing.get("Claim_Date"))
        deadline_date = claim_date + timedelta(days=config.CLAIM_SLA_DAYS) if claim_date else None
        now_iso = datetime.now().isoformat()

        courier_done = _to_bool(data.get("Courier_Complete", existing.get("Courier_Complete", False)))
        handover_done = _to_bool(data.get("Handover_Complete", existing.get("Handover_Complete", False)))
        requested_status = str(data.get("Claim_Status", existing.get("Claim_Status", "Pending"))).strip()
        raw_handover_date = str(data.get("Handover_Date", existing.get("Handover_Date", "")) or "").strip()

        status, handover_date_str, completed_date = self._resolve_status_and_completion(
            requested_status,
            courier_done,
            handover_done,
            raw_handover_date
        )

        tracking_id = str(data.get("Courier_Tracking_ID", existing.get("Courier_Tracking_ID", "")) or "").strip()
        raw_send_date = data.get("Courier_Send_Date", existing.get("Courier_Send_Date", ""))
        send_date_parsed = parse_date(raw_send_date)
        send_date_str = send_date_parsed.isoformat() if send_date_parsed else ""
        courier_summary = _format_courier_summary(tracking_id, send_date_str) or str(
            data.get("Courier_Details", existing.get("Courier_Details", "")) or ""
        ).strip()

        serial_number = str(data.get("Serial_Number", existing.get("Serial_Number", ""))).strip()
        win_key = str(data.get("Windows_Key", existing.get("Windows_Key", "")) or "").strip().upper()
        off_key = str(data.get("Office_Key", existing.get("Office_Key", "")) or "").strip().upper()

        if serial_number and (not win_key or not off_key):
            matched_machine = excel_db.get_machine_by_serial(serial_number)
            if matched_machine:
                win_key = win_key or str(matched_machine.get("Windows_Key", "") or "").strip().upper()
                off_key = off_key or str(matched_machine.get("Office_Key", "") or "").strip().upper()

        updated_record = {
            "Claim_ID": new_claim_id,
            "Internal_Ref_ID": resolved_ref_id,
            "Bill_Number": str(data.get("Bill_Number", existing.get("Bill_Number", "")) or "").strip(),
            "Customer_Name": str(data.get("Customer_Name", existing.get("Customer_Name", ""))).strip(),
            "Customer_Contact": str(data.get("Customer_Contact", existing.get("Customer_Contact", ""))).strip(),
            "Machine_Name": str(data.get("Machine_Name", existing.get("Machine_Name", ""))).strip(),
            "Serial_Number": serial_number,
            "Windows_Key": win_key,
            "Office_Key": off_key,
            "Claim_Date": claim_date.isoformat() if claim_date else existing.get("Claim_Date", ""),
            "Deadline_Date": deadline_date.isoformat() if deadline_date else existing.get("Deadline_Date", ""),
            "Courier_Tracking_ID": tracking_id,
            "Courier_Send_Date": send_date_str,
            "Courier_Complete": "Yes" if courier_done else "No",
            "Handover_Complete": "Yes" if handover_done else "No",
            "Handover_Date": handover_date_str,
            "Courier_Details": courier_summary,
            "Claim_Status": status,
            "Completed_Date": completed_date,
            "Issue": str(data.get("Issue", existing.get("Issue", "")) or "").strip(),
            "Remarks": str(data.get("Remarks", existing.get("Remarks", "")) or "").strip(),
            "Created_At": existing.get("Created_At", now_iso),
            "Updated_At": now_iso
        }

        success, save_msg = excel_db.save_claim(updated_record, is_edit=True)
        if not success:
            return False, save_msg, None

        excel_db.log_activity(
            user_email=user_email,
            action="Claim Updated",
            device_id=new_claim_id,
            details=f"Claim {new_claim_id} updated: Status='{status}', CourierComplete={updated_record['Courier_Complete']}, HandoverComplete={updated_record['Handover_Complete']}."
        )

        return True, f"Claim {new_claim_id} updated successfully.", updated_record

    def delete_claim(
        self,
        claim_id: str,
        user_email: str = "admin@equipguard.io",
        deleted_by: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, str]:
        """Archives and deletes a warranty claim record."""
        existing = excel_db.get_claim_by_id(claim_id) or excel_db.get_claim_by_ref_id(claim_id)
        if not existing:
            return False, f"Claim with ID {claim_id} not found."

        actor = deleted_by or {"email": user_email}
        success, msg = excel_db.delete_claim(claim_id, deleted_by=actor)
        if not success:
            return False, msg

        excel_db.log_activity(
            user_email=user_email,
            action="Claim Deleted",
            device_id=existing.get("Claim_ID", claim_id),
            details=f"Warranty claim {existing.get('Claim_ID', claim_id)} for {existing.get('Customer_Name')} was archived to Recycle Bin and deleted."
        )

        return True, f"Claim {existing.get('Claim_ID', claim_id)} deleted and archived to Audit Recycle Bin."

    def get_all_claims_enriched(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        status: Optional[str] = None,
        as_of_date: Optional[date] = None
    ) -> List[Dict[str, Any]]:
        """
        Retrieves all warranty claims enriched with 14-day SLA calculations,
        normalized completion booleans, linked machine license keys, and linked sales bill info.
        """
        claims = excel_db.get_claims(start_date=start_date, end_date=end_date)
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
        for c in claims:
            c_status = str(c.get("Claim_Status", "Pending")).strip()
            c_status_low = c_status.lower()

            if status and status.lower() != "all":
                s_filter = status.lower()
                if s_filter == "overdue":
                    sla_info = warranty_checker.calculate_claim_sla(c, as_of_date=as_of_date)
                    if not sla_info.get("is_overdue"):
                        continue
                elif s_filter == "due_soon":
                    sla_info = warranty_checker.calculate_claim_sla(c, as_of_date=as_of_date)
                    if not sla_info.get("is_due_soon"):
                        continue
                elif s_filter in ("complete", "completed"):
                    if c_status_low not in ("complete", "completed"):
                        continue
                elif s_filter in ("in progress", "processing"):
                    if c_status_low not in ("in progress", "processing"):
                        continue
                elif c_status_low != s_filter:
                    continue

            sla = warranty_checker.calculate_claim_sla(c, as_of_date=as_of_date)
            serial_key = str(c.get("Serial_Number", "")).strip().upper()
            linked_machine = machines_by_serial.get(serial_key)

            win_key = str(c.get("Windows_Key") or (linked_machine.get("Windows_Key") if linked_machine else "") or "").strip().upper()
            off_key = str(c.get("Office_Key") or (linked_machine.get("Office_Key") if linked_machine else "") or "").strip().upper()

            bill_no = str(c.get("Bill_Number", "") or "").strip()
            linked_sale = sales_by_bill.get(bill_no.upper()) if bill_no else None

            courier_done = _to_bool(c.get("Courier_Complete"))
            handover_done = _to_bool(c.get("Handover_Complete"))
            # Backward compat for pre-existing completed rows
            if c_status_low in ("complete", "completed") and not (courier_done and handover_done):
                courier_done = True
                handover_done = True

            merged = {
                **c,
                **sla,
                "Windows_Key": win_key,
                "Office_Key": off_key,
                "courier_complete": courier_done,
                "handover_complete": handover_done,
                "has_linked_machine": linked_machine is not None,
                "linked_machine_id": linked_machine.get("Machine_ID") if linked_machine else None,
                "has_linked_sale": linked_sale is not None,
                "linked_sale_date": linked_sale.get("Invoice_Date") if linked_sale else None,
                "Courier_Tracking_ID": c.get("Courier_Tracking_ID") or c.get("Courier_Details") or "",
                "Courier_Send_Date": str(c.get("Courier_Send_Date") or "").split("T")[0],
                "Handover_Date": str(c.get("Handover_Date") or "").split("T")[0],
            }
            enriched.append(merged)

        def sort_priority(item):
            if item.get("is_overdue"):
                return (0, item.get("days_remaining", 0))
            if item.get("is_due_soon"):
                return (1, item.get("days_remaining", 0))
            if str(item.get("Claim_Status", "")).lower() in ("complete", "completed"):
                return (3, 0)
            return (2, item.get("days_remaining", 99))

        enriched.sort(key=sort_priority)
        return enriched


# Global Singleton Instance
claim_manager = ClaimManager()
