"""
Sales & Invoicing Management Module for EquipGuard (KMN IT Solutions).
Handles creation, editing, deletion, multi-item billing calculations,
unique Bill Number generation, and integration with Warranty Claims & Machines.
"""

import re
import json
import calendar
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

    @staticmethod
    def _add_months(start_dt: date, months: int) -> date:
        """Adds calendar months safely, clamping day to month length."""
        total_months = (start_dt.month - 1) + int(months)
        year = start_dt.year + total_months // 12
        month = (total_months % 12) + 1
        day = min(start_dt.day, calendar.monthrange(year, month)[1])
        return date(year, month, day)

    @staticmethod
    def _parse_warranty_months(raw_val: Any) -> int:
        if raw_val in (None, "", False):
            return 0
        try:
            months = int(float(raw_val))
            return max(0, months)
        except (ValueError, TypeError):
            return 0

    _WARRANTY_SUBPART_KEYWORDS = (
        "battery", "batt", "adapter", "charger", "cable", "screen", "display",
        "panel", "keyboard", "ram", "memory", "ssd", "hdd", "fan", "motherboard", "board"
    )

    @classmethod
    def _infer_legacy_warranties(cls, text: Any) -> Tuple[int, List[Dict[str, Any]]]:
        """Parses warranty periods written inside legacy free-text descriptions (e.g. '2 Years UPS, 1 Year BATTERY')."""
        raw = str(text or "").strip()
        if not raw:
            return 0, []

        segments = [seg.strip() for seg in re.split(r"[,;/|]+", raw) if seg.strip()]
        main_months = 0
        subs: List[Dict[str, Any]] = []
        pat = re.compile(r"\b(\d+)\s*(years?|yrs?|months?|mos?)\b", re.IGNORECASE)

        for seg in segments:
            m = pat.search(seg)
            if not m:
                continue
            num = int(m.group(1))
            unit = m.group(2).lower()
            months = num * 12 if unit.startswith("y") else num
            if months <= 0:
                continue

            remainder = pat.sub("", seg).strip(" -:\t").strip()
            is_sub_kw = any(kw in remainder.lower() for kw in cls._WARRANTY_SUBPART_KEYWORDS)
            if is_sub_kw or main_months > 0:
                part_name = remainder.title() if remainder else f"Part {len(subs) + 1}"
                subs.append({"part": part_name, "warranty_months": months})
            else:
                main_months = months

        return main_months, subs

    def _normalize_sub_warranties(self, raw_subs: Any) -> List[Dict[str, Any]]:
        """Normalizes component-level sub-warranties (e.g., UPS Battery: 12 months)."""
        if isinstance(raw_subs, str):
            try:
                raw_subs = json.loads(raw_subs)
            except Exception:
                raw_subs = []
        if not isinstance(raw_subs, list):
            return []

        cleaned: List[Dict[str, Any]] = []
        for sub in raw_subs:
            if not isinstance(sub, dict):
                continue
            part = str(sub.get("part") or sub.get("Part") or sub.get("name") or "").strip()
            months = self._parse_warranty_months(
                sub.get("warranty_months") if "warranty_months" in sub else sub.get("months")
            )
            if part and months > 0:
                cleaned.append({"part": part, "warranty_months": months})
        return cleaned

    def compute_warranty_status(
        self,
        invoice_date_val: Any,
        warranty_months: Any,
        as_of_date: Optional[date] = None
    ) -> Dict[str, Any]:
        """Computes Green/Yellow/Red warranty status and remaining/expired days from Invoice Date + Months."""
        months = self._parse_warranty_months(warranty_months)
        start_dt = parse_date(invoice_date_val)
        today = as_of_date or date.today()

        if months <= 0 or not start_dt:
            return {
                "has_warranty": False,
                "warranty_months": months,
                "start_date": start_dt.isoformat() if start_dt else "",
                "end_date": "",
                "status": "No Warranty",
                "color": "none",
                "days_total": 0,
                "days_remaining": None,
                "percent_remaining": 0,
                "countdown_text": "No warranty"
            }

        end_dt = self._add_months(start_dt, months)
        days_total = max(1, (end_dt - start_dt).days)
        days_remaining = (end_dt - today).days

        if days_remaining < 0:
            days_ago = abs(days_remaining)
            return {
                "has_warranty": True,
                "warranty_months": months,
                "start_date": start_dt.isoformat(),
                "end_date": end_dt.isoformat(),
                "status": "Expired",
                "color": "red",
                "days_total": days_total,
                "days_remaining": days_remaining,
                "percent_remaining": 100,
                "countdown_text": f"Expired {days_ago} day{'s' if days_ago != 1 else ''} ago"
            }

        pct = max(4, min(100, round((days_remaining / days_total) * 100)))
        if days_remaining <= 30:
            status = "Expiring Soon"
            color = "yellow"
        else:
            status = "Active"
            color = "green"

        countdown_text = (
            "Expires today!"
            if days_remaining == 0
            else f"{days_remaining} day{'s' if days_remaining != 1 else ''} left"
        )
        return {
            "has_warranty": True,
            "warranty_months": months,
            "start_date": start_dt.isoformat(),
            "end_date": end_dt.isoformat(),
            "status": status,
            "color": color,
            "days_total": days_total,
            "days_remaining": days_remaining,
            "percent_remaining": pct,
            "countdown_text": countdown_text
        }

    def _build_warranty_summary(self, items: List[Dict[str, Any]], invoice_date_val: Any) -> str:
        """Formats human-readable unit + sub-component warranty summary for Excel."""
        parts: List[str] = []
        for it in items:
            label = it.get("model_name") or it.get("description") or it.get("item_no") or "Item"
            w_months = self._parse_warranty_months(it.get("warranty_months"))
            subs = self._normalize_sub_warranties(it.get("sub_warranties"))
            if w_months <= 0 and not subs:
                continue

            sub_bits = []
            if w_months > 0:
                info = self.compute_warranty_status(invoice_date_val, w_months)
                sub_bits.append(f"{w_months}mo (Exp {info['end_date']})" if info["end_date"] else f"{w_months}mo")
            for sub in subs:
                s_info = self.compute_warranty_status(invoice_date_val, sub["warranty_months"])
                exp_txt = f" Exp {s_info['end_date']}" if s_info["end_date"] else ""
                sub_bits.append(f"{sub['part']}: {sub['warranty_months']}mo{exp_txt}")
            parts.append(f"{label} -> " + " | ".join(sub_bits))
        return "; ".join(parts) if parts else "No Warranty"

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
            raw_model = str(item.get("model_name") or item.get("Model_Name") or item.get("item_no") or item.get("Item_No") or mac_id or "").strip()
            raw_desc = str(item.get("description") or item.get("Description") or item.get("Machine_Name") or "").strip()

            linked_mac = mac_by_id.get(mac_id.upper()) or (mac_by_serial.get(serial.upper()) if serial else None)
            if linked_mac:
                if not raw_model:
                    raw_model = str(linked_mac.get("Model_Number") or linked_mac.get("Machine_Name") or linked_mac.get("Machine_ID") or "").strip()
                if not raw_desc:
                    raw_desc = str(linked_mac.get("Machine_Name", "")).strip()
                if not serial:
                    serial = str(linked_mac.get("Serial_Number") or "").strip()

            # Unified product label for backwards compatibility with legacy Description-based invoices
            if raw_model.startswith("ITM-") and raw_desc:
                model_name = raw_desc
            else:
                model_name = raw_model or raw_desc
            desc = raw_desc or model_name
            item_no = raw_model or model_name

            warranty_months = self._parse_warranty_months(
                item.get("warranty_months") if "warranty_months" in item else item.get("Warranty_Months")
            )
            sub_warranties = self._normalize_sub_warranties(
                item.get("sub_warranties") if "sub_warranties" in item else item.get("Sub_Warranties")
            )
            if warranty_months == 0 and not sub_warranties and raw_desc:
                inf_main, inf_subs = self._infer_legacy_warranties(raw_desc)
                warranty_months = inf_main
                sub_warranties = inf_subs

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
                "model_name": model_name,
                "description": desc,
                "serial_number": serial,
                "warranty_months": warranty_months,
                "sub_warranties": sub_warranties,
                "quantity": qty_display,
                "price": round(price, 2),
                "qty_uom": uom_display,
                "total": line_total
            }
            normalized.append(norm_item)

            extra_desc_tag = f" ({desc})" if (desc and model_name and desc.lower() != model_name.lower()) else ""
            sn_tag = f" (S/N: {serial})" if serial else ""
            w_parts = ([f"{warranty_months}mo"] if warranty_months > 0 else []) + [
                f"{sub['part']}:{sub['warranty_months']}mo" for sub in sub_warranties
            ]
            w_tag = f" [Warranty: {', '.join(w_parts)}]" if w_parts else ""
            price_tag = f" @ {config.DEFAULT_CURRENCY} {price:,.2f}"
            summary_parts.append(f"{qty_display}x {model_name or desc}{extra_desc_tag}{sn_tag}{w_tag}{price_tag}")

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
            if not (it.get("model_name") or it.get("description")):
                return False, f"Product row #{idx} is missing a Model Name / No."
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
        warranty_summary = self._build_warranty_summary(items, inv_date_parsed)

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
            "Updated_At": now.isoformat(),
            "Warranty_Summary": warranty_summary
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
        warranty_summary = self._build_warranty_summary(items, inv_date_parsed)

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
            "Updated_At": now.isoformat(),
            "Warranty_Summary": warranty_summary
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

    def delete_sale(
        self,
        bill_number: str,
        user_email: str = "admin@equipguard.io",
        deleted_by: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, str]:
        """Archives and deletes a sales invoice."""
        existing = excel_db.get_sale_by_bill(bill_number)
        if not existing:
            return False, f"Invoice #{bill_number} not found."

        actor = deleted_by or {"email": user_email}
        success, msg = excel_db.delete_sale(bill_number, deleted_by=actor)
        if not success:
            return False, msg

        excel_db.log_activity(
            user_email=user_email,
            action="Sale Deleted",
            device_id=f"BILL-{bill_number}",
            details=f"Sales Invoice #{bill_number} for {existing.get('Customer_Name')} was archived to Recycle Bin and deleted."
        )

        return True, f"Sales Invoice #{bill_number} deleted and archived to Audit Recycle Bin."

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
            enriched_items = []
            for it in items:
                if not isinstance(it, dict):
                    continue
                w_mo = self._parse_warranty_months(it.get("warranty_months") if "warranty_months" in it else it.get("Warranty_Months"))
                subs_raw = self._normalize_sub_warranties(it.get("sub_warranties") if "sub_warranties" in it else it.get("Sub_Warranties"))
                if w_mo == 0 and not subs_raw:
                    inf_main, inf_subs = self._infer_legacy_warranties(it.get("description") or it.get("Notes") or "")
                    w_mo = inf_main
                    subs_raw = inf_subs
                w_info = self.compute_warranty_status(inv_date, w_mo)
                subs_enriched = []
                for sub in subs_raw:
                    s_info = self.compute_warranty_status(inv_date, sub["warranty_months"])
                    subs_enriched.append({**sub, "warranty_info": s_info})

                model_lbl = str(it.get("model_name") or ("" if str(it.get("item_no", "")).startswith("ITM-") else it.get("item_no", "")) or it.get("description") or "").strip()
                desc_lbl = str(it.get("description") or model_lbl).strip()
                enriched_items.append({
                    **it,
                    "model_name": model_lbl,
                    "description": desc_lbl,
                    "warranty_months": w_mo,
                    "warranty_info": w_info,
                    "sub_warranties": subs_enriched
                })

            w_summary = str(s.get("Warranty_Summary") or "").strip() or self._build_warranty_summary(enriched_items, inv_date)

            enriched.append({
                **s,
                "Bill_Number": str(s.get("Bill_Number", "")).strip(),
                "Invoice_Date": inv_date,
                "Sales_Person": sp_name,
                "Total_Amount": round(total_amt, 2),
                "Currency": s.get("Currency") or config.DEFAULT_CURRENCY,
                "Warranty_Summary": w_summary,
                "items": enriched_items
            })

        # Sort newest first (by Invoice_Date desc, then Bill_Number desc)
        enriched.sort(
            key=lambda x: (str(x.get("Invoice_Date", "")), str(x.get("Bill_Number", ""))),
            reverse=True
        )
        return enriched


# Global Singleton Instance
sales_manager = SalesManager()
