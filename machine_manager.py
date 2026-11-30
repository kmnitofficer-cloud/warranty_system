"""
Machine & Software License Key Management Module for EquipGuard.
Manages individual hardware machines, customer/location assignments,
and independent Windows & Microsoft Office product license keys.
"""

import re
import logging
from datetime import datetime, date
from typing import List, Dict, Any, Tuple, Optional

import config
from excel_database import excel_db
from warranty_checker import parse_date

logger = logging.getLogger(__name__)


def mask_license_key(key: Optional[str]) -> str:
    """Masks a product key showing only the last segment for security and clarity."""
    if not key or not str(key).strip():
        return "—"
    clean = str(key).strip()
    parts = clean.split("-")
    if len(parts) >= 2:
        return "•••••-" * (len(parts) - 1) + parts[-1]
    if len(clean) > 5:
        return "•" * (len(clean) - 5) + clean[-5:]
    return clean


class MachineManager:
    def generate_next_machine_id(self) -> str:
        """Generates a sequential unique Machine ID (e.g. MAC-1001, MAC-1002)."""
        machines = excel_db.get_machines()
        max_num = 1000
        for m in machines:
            m_id = str(m.get("Machine_ID", "")).strip()
            match = re.search(r"MAC-(\d+)", m_id, re.IGNORECASE)
            if match:
                try:
                    num = int(match.group(1))
                    if num > max_num:
                        max_num = num
                except ValueError:
                    pass
        return f"MAC-{max_num + 1}"

    def validate_machine_input(self, data: Dict[str, Any], is_edit: bool = False, current_id: Optional[str] = None) -> Tuple[bool, str]:
        """Validates machine fields and enforces serial number uniqueness."""
        existing_rec = excel_db.get_machine_by_id(current_id) if is_edit and current_id else {}

        name = str(data.get("Machine_Name", existing_rec.get("Machine_Name", ""))).strip()
        serial = str(data.get("Serial_Number", existing_rec.get("Serial_Number", ""))).strip()
        location = str(data.get("Customer_Location", existing_rec.get("Customer_Location", ""))).strip()

        if not name:
            return False, "Machine Name / Model is required."

        if not serial:
            return False, "Machine Serial Number is required."

        if not location:
            return False, "Customer or Assigned Location is required."

        # Verify Serial Number uniqueness across machines
        existing = excel_db.get_machine_by_serial(serial)
        if existing:
            existing_id = str(existing.get("Machine_ID", "")).strip().upper()
            if not is_edit or (current_id and existing_id != str(current_id).strip().upper()):
                return False, f"A machine with Serial Number '{serial}' already exists (Machine ID: {existing_id}). Duplicate serials are not allowed."

        return True, "Validation successful."

    def add_machine(self, data: Dict[str, Any], user_email: str = "admin@equipguard.io") -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Registers a new hardware machine with optional Windows and Office license keys."""
        is_valid, msg = self.validate_machine_input(data, is_edit=False)
        if not is_valid:
            return False, msg, None

        machine_id = self.generate_next_machine_id()
        now_iso = datetime.now().isoformat()

        record = {
            "Machine_ID": machine_id,
            "Machine_Name": str(data.get("Machine_Name", "")).strip(),
            "Category": str(data.get("Category", "Laptop")).strip() or "Laptop",
            "Brand": str(data.get("Brand", "")).strip(),
            "Model_Number": str(data.get("Model_Number", "")).strip(),
            "Serial_Number": str(data.get("Serial_Number", "")).strip(),
            "Customer_Location": str(data.get("Customer_Location", "")).strip(),
            "Windows_Key": str(data.get("Windows_Key", "")).strip().upper(),
            "Office_Key": str(data.get("Office_Key", "")).strip().upper(),
            "Purchase_Date": str(data.get("Purchase_Date", "")).strip(),
            "Notes": str(data.get("Notes", "")).strip(),
            "Created_At": now_iso,
            "Updated_At": now_iso
        }

        success, save_msg = excel_db.save_machine(record, is_edit=False)
        if not success:
            return False, save_msg, None

        # Also sync to Devices sheet for backward compatibility
        try:
            device_legacy = {
                "Device_ID": machine_id.replace("MAC-", "DEV-"),
                "Device_Name": record["Machine_Name"],
                "Category": record["Category"],
                "Brand": record["Brand"],
                "Model_Number": record["Model_Number"],
                "Serial_Number": record["Serial_Number"],
                "Assigned_User": record["Customer_Location"],
                "Department": "IT",
                "Purchase_Date": record["Purchase_Date"] or now_iso[:10],
                "Warranty_Start_Date": record["Purchase_Date"] or now_iso[:10],
                "Warranty_End_Date": "2030-01-01",
                "Notes": record["Notes"],
                "Created_At": now_iso,
                "Updated_At": now_iso
            }
            excel_db.save_device(device_legacy, is_edit=False)
        except Exception:
            pass

        # Log in audit trail
        has_win = bool(record["Windows_Key"])
        has_off = bool(record["Office_Key"])
        keys_summary = "Windows & Office keys" if has_win and has_off else ("Windows key" if has_win else ("Office key" if has_off else "No keys"))

        excel_db.log_activity(
            user_email=user_email,
            action="Machine Registered",
            device_id=machine_id,
            details=f"Registered machine {record['Machine_Name']} (S/N: {record['Serial_Number']}) for {record['Customer_Location']}. Configured with {keys_summary}."
        )

        return True, f"Machine {machine_id} registered successfully.", record

    def update_machine(self, machine_id: str, data: Dict[str, Any], user_email: str = "admin@equipguard.io") -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Updates an existing machine and its license keys."""
        existing = excel_db.get_machine_by_id(machine_id)
        if not existing:
            return False, f"Machine with ID {machine_id} not found.", None

        is_valid, msg = self.validate_machine_input(data, is_edit=True, current_id=machine_id)
        if not is_valid:
            return False, msg, None

        now_iso = datetime.now().isoformat()

        record = {
            "Machine_ID": machine_id,
            "Machine_Name": str(data.get("Machine_Name", existing.get("Machine_Name", ""))).strip(),
            "Category": str(data.get("Category", existing.get("Category", "Laptop"))).strip() or "Laptop",
            "Brand": str(data.get("Brand", existing.get("Brand", ""))).strip(),
            "Model_Number": str(data.get("Model_Number", existing.get("Model_Number", ""))).strip(),
            "Serial_Number": str(data.get("Serial_Number", existing.get("Serial_Number", ""))).strip(),
            "Customer_Location": str(data.get("Customer_Location", existing.get("Customer_Location", ""))).strip(),
            "Windows_Key": str(data.get("Windows_Key", existing.get("Windows_Key", ""))).strip().upper(),
            "Office_Key": str(data.get("Office_Key", existing.get("Office_Key", ""))).strip().upper(),
            "Purchase_Date": str(data.get("Purchase_Date", existing.get("Purchase_Date", ""))).strip(),
            "Notes": str(data.get("Notes", existing.get("Notes", ""))).strip(),
            "Created_At": existing.get("Created_At", now_iso),
            "Updated_At": now_iso
        }

        success, save_msg = excel_db.save_machine(record, is_edit=True)
        if not success:
            return False, save_msg, None

        excel_db.log_activity(
            user_email=user_email,
            action="Machine Updated",
            device_id=machine_id,
            details=f"Updated machine {machine_id} and license keys for {record['Customer_Location']}."
        )

        return True, f"Machine {machine_id} updated successfully.", record

    def delete_machine(self, machine_id: str, user_email: str = "admin@equipguard.io") -> Tuple[bool, str]:
        """Deletes a machine record."""
        existing = excel_db.get_machine_by_id(machine_id)
        if not existing:
            return False, f"Machine with ID {machine_id} not found."

        success, msg = excel_db.delete_machine(machine_id)
        if not success:
            return False, msg

        excel_db.log_activity(
            user_email=user_email,
            action="Machine Deleted",
            device_id=machine_id,
            details=f"Deleted machine {machine_id} ({existing.get('Machine_Name')})."
        )

        return True, f"Machine {machine_id} deleted successfully."

    def get_all_machines_enriched(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        category: Optional[str] = None,
        license_filter: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Retrieves all machines enriched with masked product keys, license status tags, and filters.
        """
        machines = excel_db.get_machines(start_date=start_date, end_date=end_date)
        enriched = []

        for m in machines:
            cat = str(m.get("Category", "Laptop")).strip()
            if category and category.lower() != "all" and cat.lower() != category.lower():
                continue

            win_key = str(m.get("Windows_Key", "")).strip()
            off_key = str(m.get("Office_Key", "")).strip()

            has_win = bool(win_key)
            has_off = bool(off_key)

            if has_win and has_off:
                lic_status = "Win & Office"
                lic_badge = "badge-success"
            elif has_win:
                lic_status = "Windows Only"
                lic_badge = "badge-primary"
            elif has_off:
                lic_status = "Office Only"
                lic_badge = "badge-warning"
            else:
                lic_status = "No Keys"
                lic_badge = "badge-secondary"

            # Filter by license status if requested
            if license_filter and license_filter.lower() != "all":
                lf = license_filter.lower()
                if lf == "both" and not (has_win and has_off):
                    continue
                elif lf == "windows" and not has_win:
                    continue
                elif lf == "office" and not has_off:
                    continue
                elif lf == "none" and (has_win or has_off):
                    continue

            item = {
                **m,
                "has_windows_key": has_win,
                "has_office_key": has_off,
                "license_status": lic_status,
                "license_badge": lic_badge,
                "masked_windows_key": mask_license_key(win_key),
                "masked_office_key": mask_license_key(off_key),
                "windows_key_display": win_key or "Not Configured",
                "office_key_display": off_key or "Not Configured"
            }
            enriched.append(item)

        # Sort by Machine_ID ascending or Created_At descending
        enriched.sort(key=lambda x: str(x.get("Machine_ID", "")), reverse=True)
        return enriched


# Global Singleton Instance
machine_manager = MachineManager()
