"""
Warranty Claim Management Module for EquipGuard.
Handles warranty claim submissions, modifications, 14-day SLA deadline calculations,
overdue monitoring, customer/courier tracking, and activity auditing.
"""

import re
import logging
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Tuple, Optional

import config
from excel_database import excel_db
from warranty_checker import warranty_checker, parse_date

logger = logging.getLogger(__name__)


class ClaimManager:
    def generate_next_claim_id(self) -> str:
        """Generates a sequential unique Claim ID (e.g. CLM-1001, CLM-1002)."""
        claims = excel_db.get_claims()
        max_num = 1000
        for c in claims:
            c_id = str(c.get("Claim_ID", "")).strip()
            match = re.search(r"CLM-(\d+)", c_id, re.IGNORECASE)
            if match:
                try:
                    num = int(match.group(1))
                    if num > max_num:
                        max_num = num
                except ValueError:
                    pass
        return f"CLM-{max_num + 1}"

    def validate_claim_input(self, data: Dict[str, Any], is_edit: bool = False, current_id: Optional[str] = None) -> Tuple[bool, str]:
        """
        Validates required fields: Customer Name, Contact, Machine Name/Model, Serial Number, Claim Date.
        """
        existing = excel_db.get_claim_by_id(current_id) if is_edit and current_id else {}

        customer_name = str(data.get("Customer_Name", existing.get("Customer_Name", ""))).strip()
        customer_contact = str(data.get("Customer_Contact", existing.get("Customer_Contact", ""))).strip()
        machine_name = str(data.get("Machine_Name", existing.get("Machine_Name", ""))).strip()
        serial_number = str(data.get("Serial_Number", existing.get("Serial_Number", ""))).strip()
        claim_date_val = data.get("Claim_Date") or existing.get("Claim_Date")
        status = str(data.get("Claim_Status", existing.get("Claim_Status", "Pending"))).strip()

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
            return False, "A valid Warranty Claim Date is required (YYYY-MM-DD)."

        if status and status not in config.CLAIM_STATUSES:
            return False, f"Invalid claim status. Must be one of: {', '.join(config.CLAIM_STATUSES)}"

        return True, "Validation successful."

    def add_claim(self, data: Dict[str, Any], user_email: str = "admin@equipguard.io") -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Validates and persists a new customer warranty claim with 14-day tracking."""
        is_valid, msg = self.validate_claim_input(data, is_edit=False)
        if not is_valid:
            return False, msg, None

        claim_id = self.generate_next_claim_id()
        claim_date = parse_date(data.get("Claim_Date"))
        deadline_date = claim_date + timedelta(days=config.CLAIM_SLA_DAYS) if claim_date else None
        now_iso = datetime.now().isoformat()
        status = str(data.get("Claim_Status", "Pending")).strip() or "Pending"

        completed_date = now_iso[:10] if status.lower() == "completed" else ""

        claim_record = {
            "Claim_ID": claim_id,
            "Customer_Name": str(data.get("Customer_Name", "")).strip(),
            "Customer_Contact": str(data.get("Customer_Contact", "")).strip(),
            "Machine_Name": str(data.get("Machine_Name", "")).strip(),
            "Serial_Number": str(data.get("Serial_Number", "")).strip(),
            "Claim_Date": claim_date.isoformat() if claim_date else now_iso[:10],
            "Deadline_Date": deadline_date.isoformat() if deadline_date else "",
            "Courier_Details": str(data.get("Courier_Details", "")).strip(),
            "Claim_Status": status,
            "Completed_Date": completed_date,
            "Remarks": str(data.get("Remarks", "")).strip(),
            "Created_At": now_iso,
            "Updated_At": now_iso
        }

        success, save_msg = excel_db.save_claim(claim_record, is_edit=False)
        if not success:
            return False, save_msg, None

        # Log audit trail in Activity Log
        excel_db.log_activity(
            user_email=user_email,
            action="Claim Created",
            device_id=claim_id,
            details=f"New warranty claim submitted for {claim_record['Customer_Name']} ({claim_record['Machine_Name']} S/N: {claim_record['Serial_Number']}). 14-Day Deadline: {claim_record['Deadline_Date']}."
        )

        return True, f"Warranty claim {claim_id} created successfully.", claim_record

    def update_claim(self, claim_id: str, data: Dict[str, Any], user_email: str = "admin@equipguard.io") -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Updates an existing warranty claim."""
        existing = excel_db.get_claim_by_id(claim_id)
        if not existing:
            return False, f"Claim with ID {claim_id} not found.", None

        is_valid, msg = self.validate_claim_input(data, is_edit=True, current_id=claim_id)
        if not is_valid:
            return False, msg, None

        claim_date = parse_date(data.get("Claim_Date")) or parse_date(existing.get("Claim_Date"))
        deadline_date = claim_date + timedelta(days=config.CLAIM_SLA_DAYS) if claim_date else None
        now_iso = datetime.now().isoformat()
        status = str(data.get("Claim_Status", existing.get("Claim_Status", "Pending"))).strip()

        completed_date = existing.get("Completed_Date", "")
        if status.lower() == "completed" and not completed_date:
            completed_date = now_iso[:10]
        elif status.lower() != "completed":
            completed_date = ""

        updated_record = {
            "Claim_ID": claim_id,
            "Customer_Name": str(data.get("Customer_Name", existing.get("Customer_Name", ""))).strip(),
            "Customer_Contact": str(data.get("Customer_Contact", existing.get("Customer_Contact", ""))).strip(),
            "Machine_Name": str(data.get("Machine_Name", existing.get("Machine_Name", ""))).strip(),
            "Serial_Number": str(data.get("Serial_Number", existing.get("Serial_Number", ""))).strip(),
            "Claim_Date": claim_date.isoformat() if claim_date else existing.get("Claim_Date", ""),
            "Deadline_Date": deadline_date.isoformat() if deadline_date else existing.get("Deadline_Date", ""),
            "Courier_Details": str(data.get("Courier_Details", existing.get("Courier_Details", ""))).strip(),
            "Claim_Status": status,
            "Completed_Date": completed_date,
            "Remarks": str(data.get("Remarks", existing.get("Remarks", ""))).strip(),
            "Created_At": existing.get("Created_At", now_iso),
            "Updated_At": now_iso
        }

        success, save_msg = excel_db.save_claim(updated_record, is_edit=True)
        if not success:
            return False, save_msg, None

        excel_db.log_activity(
            user_email=user_email,
            action="Claim Updated",
            device_id=claim_id,
            details=f"Claim {claim_id} status changed to '{status}'. Courier: {updated_record['Courier_Details'] or 'None'}."
        )

        return True, f"Claim {claim_id} updated successfully.", updated_record

    def delete_claim(self, claim_id: str, user_email: str = "admin@equipguard.io") -> Tuple[bool, str]:
        """Deletes a warranty claim record."""
        existing = excel_db.get_claim_by_id(claim_id)
        if not existing:
            return False, f"Claim with ID {claim_id} not found."

        success, msg = excel_db.delete_claim(claim_id)
        if not success:
            return False, msg

        excel_db.log_activity(
            user_email=user_email,
            action="Claim Deleted",
            device_id=claim_id,
            details=f"Warranty claim {claim_id} for {existing.get('Customer_Name')} was deleted."
        )

        return True, f"Claim {claim_id} deleted successfully."

    def get_all_claims_enriched(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        status: Optional[str] = None,
        as_of_date: Optional[date] = None
    ) -> List[Dict[str, Any]]:
        """
        Retrieves all warranty claims enriched with real-time 14-day SLA deadline calculations,
        remaining days, overdue highlight flags, and formatted labels.
        """
        claims = excel_db.get_claims(start_date=start_date, end_date=end_date)
        enriched = []

        for c in claims:
            # Filter by status if specified
            c_status = str(c.get("Claim_Status", "Pending")).strip()
            if status and status.lower() != "all":
                if status.lower() == "overdue":
                    sla_info = warranty_checker.calculate_claim_sla(c, as_of_date=as_of_date)
                    if not sla_info.get("is_overdue"):
                        continue
                elif status.lower() == "due_soon":
                    sla_info = warranty_checker.calculate_claim_sla(c, as_of_date=as_of_date)
                    if not sla_info.get("is_due_soon"):
                        continue
                elif c_status.lower() != status.lower():
                    continue

            sla = warranty_checker.calculate_claim_sla(c, as_of_date=as_of_date)
            merged = {**c, **sla}
            enriched.append(merged)

        # Sort: Overdue first, then due soon, then by claim date descending
        def sort_priority(item):
            if item.get("is_overdue"):
                return (0, item.get("days_remaining", 0))
            if item.get("is_due_soon"):
                return (1, item.get("days_remaining", 0))
            if item.get("Claim_Status", "").lower() == "completed":
                return (3, 0)
            return (2, item.get("days_remaining", 99))

        enriched.sort(key=sort_priority)
        return enriched


# Global Singleton Instance
claim_manager = ClaimManager()
