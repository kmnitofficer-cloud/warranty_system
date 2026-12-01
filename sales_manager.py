"""
Sales & Invoicing Management Module for EquipGuard (KMN IT Solutions).
Handles creation, editing, deletion, multi-item billing calculations,
unique Bill Number generation, and integration with Warranty Claims & Machines.
"""

import re
import json
import logging
from datetime import datetime, date
from typing import List, Dict, Any, Tuple, Optional

import config
from excel_database import excel_db
from warranty_checker import parse_date

logger = logging.getLogger(__name__)


class SalesManager:
    def resolve_sales_person(self, raw_profile: Any = None, user_email: str = "") -> str:
        """Resolves standardized Sales Profile name ('Admin', 'Yohan', 'Imasha', etc.)."""
        val = str(raw_profile or "").strip()
        low = val.lower()
        for prof in getattr(config, "SALES_PROFILES", ["Admin", "Yohan", "Imasha"]):
            if low == prof.lower():
                return prof
        if "yohan" in low:
            return "Yohan"
        if "imasha" in low:
            return "Imasha"
        if "admin" in low or "officer" in low:
            return "Admin"
        if val:
            return val

        e_low = str(user_email or "").strip().lower()
        if "yohan" in e_low:
            return "Yohan"
        if "imasha" in e_low:
            return "Imasha"
        if "admin" in e_low or "officer" in e_low or not e_low:
            return "Admin"
        return e_low.split("@")[0].title()

    def generate_next_bill_number(self) -> str:
        """Generates a sequential unique Bill / Invoice Number (starting after 2085 -> 2086)."""
        sales = excel_db.get_sales()
        max_num = 2085
        for s in sales:
            b_no = str(s.get("Bill_Number", "")).strip()
            match = re.search(r"(\d+)$", b_no)
            if match:
                try:
                    num = int(match.group(1))
                    if num > max_num:
                        max_num = num
                except ValueError:
                    pass
        return str(max_num + 1)

    def generate_next_sale_id(self) -> str:
        """Generates a background Sale Reference ID (SAL-1001, SAL-1002)."""
        sales = excel_db.get_sales()
        max_num = 1000
        for s in sales:
            s_id = str(s.get("Sale_ID", "")).strip()
            match = re.search(r"SAL-(\d+)", s_id, re.IGNORECASE)
            if match:
                try:
                    num = int(match.group(1))
                    if num > max_num:
                        max_num = num
                except ValueError:
                    pass
        return f"SAL-{max_num + 1}"

    def _normalize_items(self, raw_items: Any) -> Tuple[List[Dict[str, Any]], float, str, str]:
        """Validates and computes individual line totals and grand total for invoice items."""
        if isinstance(raw_items, str):
            try:
                raw_items = json.loads(raw_items)
            except Exception:
                raw_items = []

        if not isinstance(raw_items, list):
            raw_items = []

        # Build lookup of registered machines by ID or Serial for fallback price lookup
        machines = excel_db.get_machines()
        mac_by_id = {str(m.get("Machine_ID", "")).strip().upper(): m for m in machines if m.get("Machine_ID")}
        mac_by_serial = {str(m.get("Serial_Number", "")).strip().upper(): m for m in machines if m.get("Serial_Number")}

        normalized: List[Dict[str, Any]] = []
        grand_total = 0.0
        summary_parts = []

        for idx, item in enumerate(raw_items, start=1):
            if not isinstance(item, dict):
                continue

            mac_id = str(item.get("machine_id") or item.get("Machine_ID") or "").strip()
            serial = str(item.get("serial_number") or item.get("Serial_Number") or "").strip()
            desc = str(item.get("description") or item.get("Description") or item.get("Machine_Name") or "").strip()
            item_no = str(item.get("item_no") or item.get("Item_No") or mac_id or "").strip()

            linked_mac = mac_by_id.get(mac_id.upper()) or (mac_by_serial.get(serial.upper()) if serial else None)
            if linked_mac:
                if not desc:
                    desc = str(linked_mac.get("Machine_Name", "")).strip()
                if not item_no:
                    item_no = str(linked_mac.get("Model_Number") or linked_mac.get("Machine_ID") or "").strip()
                if not serial:
                    serial = str(linked_mac.get("Serial_Number") or "").strip()

            try:
                qty = float(item.get("quantity") if item.get("quantity") is not None else 1)
            except (ValueError, TypeError):
                qty = 1.0
            if qty <= 0:
                qty = 1.0

            raw_price = item.get("price") if item.get("price") is not None else item.get("Unit_Price")
            if (raw_price is None or raw_price == "") and linked_mac:
                raw_price = linked_mac.get("Unit_Price") or 0.0
            try:
                price = float(raw_price or 0.0)
            except (ValueError, TypeError):
                price = 0.0
            if price < 0:
                price = 0.0

            try:
                qty_uom = float(item.get("qty_uom") if item.get("qty_uom") not in (None, "") else qty)
            except (ValueError, TypeError):
                qty_uom = qty

            line_total = round(qty * price, 2)
            grand_total += line_total

            qty_display = int(qty) if qty == int(qty) else round(qty, 2)
            uom_display = int(qty_uom) if qty_uom == int(qty_uom) else round(qty_uom, 2)

            norm_item = {
                "line_no": idx,
                "machine_id": mac_id or (linked_mac.get("Machine_ID") if linked_mac else ""),
                "item_no": item_no or f"ITM-{idx:03d}",
                "description": desc,
                "serial_number": serial,
                "quantity": qty_display,
                "price": round(price, 2),
                "qty_uom": uom_display,
                "total": line_total
            }
            normalized.append(norm_item)

            model_tag = f" [Model: {item_no}]" if item_no and not item_no.startswith("ITM-") else ""
            sn_tag = f" (S/N: {serial})" if serial else ""
            price_tag = f" @ {config.DEFAULT_CURRENCY} {price:,.2f}"
            summary_parts.append(f"{qty_display}x {desc}{model_tag}{sn_tag}{price_tag}")

        grand_total = round(grand_total, 2)
        items_summary = "; ".join(summary_parts)
        items_json = json.dumps(normalized)
        return normalized, grand_total, items_summary, items_json

    def _compute_unit_price_field(self, items: List[Dict[str, Any]]) -> Any:
        """Returns numeric unit price for single-item invoices or slash-separated prices for multi-item bills."""
        if not items:
            return 0.0
        if len(items) == 1:
            return round(float(items[0].get("price") or 0.0), 2)
        return " / ".join(f"{float(it.get('price') or 0.0):,.2f}" for it in items)

    def validate_sale_input(
        self,
        data: Dict[str, Any],
        is_edit: bool = False,
        current_bill: Optional[str] = None
    ) -> Tuple[bool, str]:
        """Validates customer details, items, quantities, and bill number uniqueness."""
        existing = excel_db.get_sale_by_bill(current_bill) if is_edit and current_bill else {}

        customer_name = str(data.get("Customer_Name", existing.get("Customer_Name", ""))).strip()
        if not customer_name:
            return False, "Customer Name is required for the sales invoice."

        raw_items = data.get("items") if "items" in data else data.get("Items_JSON")
        if raw_items is None and existing:
            raw_items = existing.get("Items_JSON")
        items, _, _, _ = self._normalize_items(raw_items)
        if len(items) == 0:
            return False, "At least one product row must be added to the invoice."

        for idx, it in enumerate(items, start=1):
            if not it.get("description"):
                return False, f"Product row #{idx} is missing a description."
            if float(it.get("quantity", 0)) <= 0:
                return False, f"Product row #{idx} quantity must be greater than 0."

        bill_no = str(data.get("Bill_Number", existing.get("Bill_Number", "")) or "").strip()
        if not bill_no:
            return False, "Bill / Invoice Number is required (enter manually)."
        dup = excel_db.get_sale_by_bill(bill_no)
        if dup and (not is_edit or str(dup.get("Bill_Number", "")).strip().upper() != str(current_bill or "").strip().upper()):
            return False, f"Bill Number '{bill_no}' already exists. Please use a unique Bill Number."

        inv_date_val = data.get("Invoice_Date") or existing.get("Invoice_Date")
        if inv_date_val and not parse_date(inv_date_val):
            return False, "Invoice Date must be a valid date (YYYY-MM-DD)."

        return True, "Validation successful."

    def add_sale(self, data: Dict[str, Any], user_email: str = "admin@equipguard.io") -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Creates a new sales bill/invoice with manual unique Bill Number."""
        is_valid, msg = self.validate_sale_input(data, is_edit=False)
        if not is_valid:
            return False, msg, None

        bill_number = str(data.get("Bill_Number") or "").strip()
        sale_id = self.generate_next_sale_id()

        now = datetime.now()
        inv_date_parsed = parse_date(data.get("Invoice_Date")) or now.date()
        inv_time = str(data.get("Invoice_Time") or now.strftime("%I:%M%p").lstrip("0")).strip()

        raw_items = data.get("items") if "items" in data else data.get("Items_JSON")
        items, grand_total, items_summary, items_json = self._normalize_items(raw_items)
        sales_person = self.resolve_sales_person(data.get("Sales_Person"), user_email)
        unit_price_val = self._compute_unit_price_field(items)

        record = {
            "Bill_Number": bill_number,
            "Sale_ID": sale_id,
            "Invoice_Date": inv_date_parsed.isoformat(),
            "Invoice_Time": inv_time,
            "Customer_Name": str(data.get("Customer_Name", "")).strip(),
            "Customer_Contact": str(data.get("Customer_Contact", "")).strip(),
            "Sales_Person": sales_person,
            "Items_Summary": items_summary,
            "Items_JSON": items_json,
            "Item_Count": len(items),
            "Unit_Price": unit_price_val,
            "Total_Amount": grand_total,
            "Currency": str(data.get("Currency") or config.DEFAULT_CURRENCY).strip(),
            "Notes": str(data.get("Notes", "")).strip(),
            "Created_At": now.isoformat(),
            "Updated_At": now.isoformat()
        }

        success, save_msg = excel_db.save_sale(record, is_edit=False)
        if not success:
            return False, save_msg, None

        excel_db.log_activity(
            user_email=user_email,
            action="Sale Created",
            device_id=f"BILL-{bill_number}",
            details=f"Created Sales Invoice #{bill_number} for {record['Customer_Name']} by {sales_person} ({len(items)} item(s), Total: {record['Currency']} {grand_total:,.2f})."
        )

        record["items"] = items
        return True, f"Sales Invoice #{bill_number} saved successfully.", record

    def update_sale(self, bill_number: str, data: Dict[str, Any], user_email: str = "admin@equipguard.io") -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Updates an existing sales invoice (supports editing/renaming Bill Number cleanly)."""
        orig_bill = str(data.get("Original_Bill_Number") or bill_number or "").strip()
        existing = excel_db.get_sale_by_bill(orig_bill) or excel_db.get_sale_by_bill(bill_number)
        if not existing:
            return False, f"Invoice #{bill_number} not found.", None

        current_bill = str(existing.get("Bill_Number") or orig_bill).strip()
        is_valid, msg = self.validate_sale_input(data, is_edit=True, current_bill=current_bill)
        if not is_valid:
            return False, msg, None

        now = datetime.now()
        inv_date_parsed = parse_date(data.get("Invoice_Date") or existing.get("Invoice_Date")) or now.date()
        inv_time = str(data.get("Invoice_Time") or existing.get("Invoice_Time") or now.strftime("%I:%M%p").lstrip("0")).strip()

        raw_items = data.get("items") if "items" in data else data.get("Items_JSON", existing.get("Items_JSON"))
        items, grand_total, items_summary, items_json = self._normalize_items(raw_items)
        sales_person = self.resolve_sales_person(
            data.get("Sales_Person") if "Sales_Person" in data else existing.get("Sales_Person"),
            user_email
        )
        unit_price_val = self._compute_unit_price_field(items)
        new_bill_no = str(data.get("Bill_Number") or current_bill).strip()

        record = {
            "Bill_Number": new_bill_no,
            "Sale_ID": existing.get("Sale_ID") or self.generate_next_sale_id(),
            "Invoice_Date": inv_date_parsed.isoformat(),
            "Invoice_Time": inv_time,
            "Customer_Name": str(data.get("Customer_Name", existing.get("Customer_Name", ""))).strip(),
            "Customer_Contact": str(data.get("Customer_Contact", existing.get("Customer_Contact", "")) or "").strip(),
            "Sales_Person": sales_person,
            "Items_Summary": items_summary,
            "Items_JSON": items_json,
            "Item_Count": len(items),
            "Unit_Price": unit_price_val,
            "Total_Amount": grand_total,
            "Currency": str(data.get("Currency") or existing.get("Currency") or config.DEFAULT_CURRENCY).strip(),
            "Notes": str(data.get("Notes", existing.get("Notes", "")) or "").strip(),
            "Created_At": existing.get("Created_At", now.isoformat()),
            "Updated_At": now.isoformat()
        }

        success, save_msg = excel_db.save_sale(record, is_edit=True, original_bill=current_bill)
        if not success:
            return False, save_msg, None

        excel_db.log_activity(
            user_email=user_email,
            action="Sale Updated",
            device_id=f"BILL-{record['Bill_Number']}",
            details=f"Updated Sales Invoice #{record['Bill_Number']} (Total: {record['Currency']} {grand_total:,.2f})."
        )

        record["items"] = items
        return True, f"Sales Invoice #{record['Bill_Number']} updated successfully.", record

    def delete_sale(self, bill_number: str, user_email: str = "admin@equipguard.io") -> Tuple[bool, str]:
        """Deletes a sales invoice."""
        existing = excel_db.get_sale_by_bill(bill_number)
        if not existing:
            return False, f"Invoice #{bill_number} not found."

        success, msg = excel_db.delete_sale(bill_number)
        if not success:
            return False, msg

        excel_db.log_activity(
            user_email=user_email,
            action="Sale Deleted",
            device_id=f"BILL-{bill_number}",
            details=f"Sales Invoice #{bill_number} for {existing.get('Customer_Name')} was deleted."
        )

        return True, f"Sales Invoice #{bill_number} deleted successfully."

    def get_all_sales_enriched(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        search: Optional[str] = None,
        sales_person: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Retrieves all sales invoices with parsed line items, Sales Profile, and optional filters."""
        sales = excel_db.get_sales(start_date=start_date, end_date=end_date)
        enriched = []
        q = str(search or "").strip().lower()
        sp_filter = str(sales_person or "").strip().lower()

        for s in sales:
            sp_name = self.resolve_sales_person(s.get("Sales_Person"), "")
            if sp_filter and sp_filter != "all" and sp_name.lower() != sp_filter:
                continue

            raw_json = s.get("Items_JSON") or "[]"
            try:
                items = json.loads(raw_json) if isinstance(raw_json, str) else (raw_json or [])
            except Exception:
                items = []

            if q:
                haystack = " ".join([
                    str(s.get("Bill_Number", "")),
                    str(s.get("Customer_Name", "")),
                    str(s.get("Customer_Contact", "")),
                    sp_name,
                    str(s.get("Items_Summary", "")),
                    str(raw_json)
                ]).lower()
                if q not in haystack:
                    continue

            try:
                total_amt = float(s.get("Total_Amount") or 0.0)
            except (ValueError, TypeError):
                total_amt = 0.0

            inv_date = str(s.get("Invoice_Date", "")).split("T")[0]
            enriched.append({
                **s,
                "Bill_Number": str(s.get("Bill_Number", "")).strip(),
                "Invoice_Date": inv_date,
                "Sales_Person": sp_name,
                "Total_Amount": round(total_amt, 2),
                "Currency": s.get("Currency") or config.DEFAULT_CURRENCY,
                "items": items
            })

        # Sort newest first (by Invoice_Date desc, then Bill_Number desc)
        enriched.sort(
            key=lambda x: (str(x.get("Invoice_Date", "")), str(x.get("Bill_Number", ""))),
            reverse=True
        )
        return enriched


# Global Singleton Instance
sales_manager = SalesManager()
