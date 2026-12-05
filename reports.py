"""
Reports and Analytics Generation Module.
Computes KPIs, expiration horizons (30, 60, 90 days), category and department matrices,
and generates professional Excel (.xlsx) and PDF audit reports.
"""

import io
import os
import logging
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from reportlab.lib.pagesizes import letter, landscape
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.pdfgen import canvas

import config
from excel_database import excel_db
from device_manager import device_manager
from warranty_checker import parse_date, warranty_checker

logger = logging.getLogger(__name__)


# Styling for Excel Export
THIN_BORDER = Border(
    left=Side(style='thin', color='E2E8F0'),
    right=Side(style='thin', color='E2E8F0'),
    top=Side(style='thin', color='E2E8F0'),
    bottom=Side(style='thin', color='E2E8F0')
)


class NumberedCanvas(canvas.Canvas):
    """Adds 'Page X of Y' footers and headers to multi-page ReportLab PDFs."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))
        
        # Header rule and title
        self.setStrokeColor(colors.HexColor("#E2E8F0"))
        self.setLineWidth(0.5)
        self.line(40, 575, 752, 575)
        self.drawString(40, 580, f"{config.APP_NAME} — Executive Warranty & Asset Audit Report")
        self.drawRightString(752, 580, f"Generated: {datetime.now().strftime('%B %d, %Y')}")

        # Footer rule and page numbering
        self.line(40, 40, 752, 40)
        self.drawString(40, 28, "CONFIDENTIAL — FOR INTERNAL IT AUDITING AND ASSET MANAGEMENT ONLY")
        self.drawRightString(752, 28, f"Page {self._pageNumber} of {page_count}")
        self.restoreState()


class ReportService:
    def get_analytics_summary(self, as_of_date: Optional[date] = None) -> Dict[str, Any]:
        """Calculates comprehensive executive KPIs and distribution matrices."""
        target_today = as_of_date or date.today()
        devices = device_manager.get_all_devices_enriched()
        total_devices = len(devices)

        active_count = 0
        expiring_soon_count = 0
        expired_count = 0

        expiring_30_days = 0
        expiring_60_days = 0
        expiring_90_days = 0
        expiring_this_month = 0

        current_month = target_today.month
        current_year = target_today.year

        category_counts = {cat: 0 for cat in config.DEVICE_CATEGORIES}
        department_counts = {dept: 0 for dept in config.DEPARTMENTS}

        category_status_matrix = {
            cat: {"Active": 0, "Expiring Soon": 0, "Expired": 0, "Total": 0}
            for cat in config.DEVICE_CATEGORIES
        }
        department_status_matrix = {
            dept: {"Active": 0, "Expiring Soon": 0, "Expired": 0, "Total": 0}
            for dept in config.DEPARTMENTS
        }

        total_asset_value = 0.0

        for d in devices:
            status = d.get("status", "Active")
            days_rem = d.get("days_remaining")
            cat = d.get("Category", "Other")
            dept = d.get("Department", "Other")
            price = d.get("Purchase_Price")

            if price and isinstance(price, (int, float)):
                total_asset_value += float(price)

            if cat not in category_counts:
                category_counts[cat] = 0
                category_status_matrix[cat] = {"Active": 0, "Expiring Soon": 0, "Expired": 0, "Total": 0}
            category_counts[cat] += 1
            category_status_matrix[cat]["Total"] += 1
            if status in category_status_matrix[cat]:
                category_status_matrix[cat][status] += 1

            if dept not in department_counts:
                department_counts[dept] = 0
                department_status_matrix[dept] = {"Active": 0, "Expiring Soon": 0, "Expired": 0, "Total": 0}
            department_counts[dept] += 1
            department_status_matrix[dept]["Total"] += 1
            if status in department_status_matrix[dept]:
                department_status_matrix[dept][status] += 1

            if status == "Active":
                active_count += 1
            elif status == "Expiring Soon":
                expiring_soon_count += 1
            elif status == "Expired":
                expired_count += 1

            end_date = parse_date(d.get("Warranty_End_Date"))
            if end_date:
                if end_date.year == current_year and end_date.month == current_month:
                    expiring_this_month += 1

                if days_rem is not None and days_rem >= 0:
                    if days_rem <= 30:
                        expiring_30_days += 1
                    if days_rem <= 60:
                        expiring_60_days += 1
                    if days_rem <= 90:
                        expiring_90_days += 1

        active_percentage = round((active_count / total_devices * 100), 1) if total_devices > 0 else 0.0

        # Sort upcoming expirations
        upcoming = [d for d in devices if d.get("status") in ("Expiring Soon", "Expired")]
        upcoming.sort(key=lambda x: x.get("days_remaining") if x.get("days_remaining") is not None else 9999)

        # Recent devices
        recent_devices = sorted(devices, key=lambda x: str(x.get("Created_At", "")), reverse=True)[:5]

        # Recent activity
        activity_logs = excel_db.get_activity_logs(limit=10)

        # Notifications unread count
        raw_notifs = excel_db.get_notifications()
        unread_notifs = sum(1 for n in raw_notifs if str(n.get("Status", "unread")).strip().lower() == "unread")

        return {
            "total_devices": total_devices,
            "active_warranties": active_count,
            "active_percentage": active_percentage,
            "expiring_soon": expiring_soon_count,
            "expired_warranties": expired_count,
            "expiring_this_month": expiring_this_month,
            "expiring_30_days": expiring_30_days,
            "expiring_60_days": expiring_60_days,
            "expiring_90_days": expiring_90_days,
            "unread_notifications": unread_notifs,
            "total_asset_value": round(total_asset_value, 2),
            "status_distribution": {
                "Active": active_count,
                "Expiring Soon": expiring_soon_count,
                "Expired": expired_count
            },
            "category_distribution": category_counts,
            "category_status_matrix": category_status_matrix,
            "department_status_matrix": department_status_matrix,
            "upcoming_expirations": upcoming[:8],
            "recent_devices": recent_devices,
            "activity_logs": activity_logs
        }

    def generate_excel_report(self, devices: List[Dict[str, Any]], output_path: Optional[str] = None) -> bytes:
        """
        Exports device records and warranty audit data to a professionally styled Excel file.
        """
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Warranty_Inventory"

        # Define styling
        title_font = Font(name="Calibri", size=16, bold=True, color="1E293B")
        meta_font = Font(name="Calibri", size=10, italic=True, color="64748B")
        header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")

        status_fills = {
            "Active": PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid"),       # Light green
            "Expiring Soon": PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid"),# Light amber
            "Expired": PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")       # Light red
        }
        status_fonts = {
            "Active": Font(name="Calibri", size=10, bold=True, color="166534"),
            "Expiring Soon": Font(name="Calibri", size=10, bold=True, color="92400E"),
            "Expired": Font(name="Calibri", size=10, bold=True, color="991B1B")
        }

        # Title rows
        ws.merge_cells("A1:M1")
        ws["A1"] = f"{config.APP_NAME} — Device Warranty Master Inventory"
        ws["A1"].font = title_font
        ws["A1"].alignment = Alignment(vertical="center")

        ws.merge_cells("A2:M2")
        ws["A2"] = f"Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Total Devices: {len(devices)}"
        ws["A2"].font = meta_font

        headers = [
            "Device ID", "Device Name", "Category", "Brand", "Model", "Serial Number",
            "Assigned User", "Department", "Warranty Start", "Warranty End",
            "Days Remaining", "Warranty Status", "Purchase Price", "Supplier", "Invoice #"
        ]

        # Write Headers on Row 4
        ws.append([])
        ws.append(headers)
        header_row = 4
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=header_row, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = THIN_BORDER
        ws.row_dimensions[header_row].height = 26

        # Write Data
        for row_idx, d in enumerate(devices, start=5):
            status = d.get("status", "Active")
            price = d.get("Purchase_Price")
            row_data = [
                d.get("Device_ID", ""),
                d.get("Device_Name", ""),
                d.get("Category", ""),
                d.get("Brand", ""),
                d.get("Model_Number", ""),
                d.get("Serial_Number", ""),
                d.get("Assigned_User", ""),
                d.get("Department", ""),
                d.get("Warranty_Start_Date", ""),
                d.get("Warranty_End_Date", ""),
                d.get("days_remaining", 0),
                status,
                price if price is not None else 0.0,
                d.get("Supplier", ""),
                d.get("Invoice_Number", "")
            ]
            ws.append(row_data)

            # Row styling
            current_row = ws[row_idx]
            is_even = (row_idx % 2 == 0)
            for c_idx, cell in enumerate(current_row, start=1):
                cell.border = THIN_BORDER
                cell.alignment = Alignment(vertical="center")
                if is_even and c_idx != 12:
                    cell.fill = zebra_fill

                # Format price column as currency
                if c_idx == 13:
                    cell.number_format = '"$"#,##0.00'
                    cell.alignment = Alignment(horizontal="right", vertical="center")

            # Color status cell
            status_cell = ws.cell(row=row_idx, column=12)
            if status in status_fills:
                status_cell.fill = status_fills[status]
                status_cell.font = status_fonts[status]
                status_cell.alignment = Alignment(horizontal="center", vertical="center")

        # Auto-adjust column widths
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                val_str = str(cell.value or "")
                if len(val_str) > max_len and cell.row > 2:
                    max_len = len(val_str)
            ws.column_dimensions[col_letter].width = max(max_len + 4, 12)

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        data_bytes = buf.getvalue()

        if output_path:
            with open(output_path, "wb") as f:
                f.write(data_bytes)

        return data_bytes

    def generate_pdf_report(
        self,
        devices: List[Dict[str, Any]],
        summary_data: Optional[Dict[str, Any]] = None,
        output_path: Optional[str] = None
    ) -> bytes:
        """
        Generates an executive PDF warranty audit report using ReportLab.
        Uses landscape letter orientation for optimal table presentation.
        """
        summary = summary_data or self.get_analytics_summary()
        buf = io.BytesIO()

        # Landscape letter: 792 x 612 pt. Margins 36 pt.
        doc = SimpleDocTemplate(
            buf,
            pagesize=landscape(letter),
            leftMargin=36,
            rightMargin=36,
            topMargin=46,
            bottomMargin=46
        )

        styles = getSampleStyleSheet()
        normal = styles["Normal"]

        # Custom typography styles
        title_style = ParagraphStyle(
            "DocTitle",
            parent=normal,
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=24,
            textColor=colors.HexColor("#0F172A")
        )
        subtitle_style = ParagraphStyle(
            "DocSubTitle",
            parent=normal,
            fontName="Helvetica",
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#64748B")
        )
        section_style = ParagraphStyle(
            "SectionTitle",
            parent=normal,
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=16,
            textColor=colors.HexColor("#1E293B")
        )
        table_cell = ParagraphStyle(
            "TableCell",
            parent=normal,
            fontName="Helvetica",
            fontSize=8,
            leading=10,
            textColor=colors.HexColor("#1E293B")
        )
        table_header = ParagraphStyle(
            "TableHeader",
            parent=normal,
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=colors.white
        )
        kpi_number_style = ParagraphStyle(
            "KpiNumber",
            parent=normal,
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=22,
            alignment=1,  # Center
            textColor=colors.HexColor("#2563EB")
        )
        kpi_label_style = ParagraphStyle(
            "KpiLabel",
            parent=normal,
            fontName="Helvetica",
            fontSize=8,
            leading=10,
            alignment=1,
            textColor=colors.HexColor("#64748B")
        )

        elements = []

        # 1. Header Banner
        header_text = Paragraph(f"<b>{config.APP_NAME}</b>", title_style)
        sub_text = Paragraph(
            f"Comprehensive Device Warranty Audit & Asset Compliance Report • Generated: {datetime.now().strftime('%B %d, %Y %I:%M %p')}",
            subtitle_style
        )
        elements.append(header_text)
        elements.append(Spacer(1, 4))
        elements.append(sub_text)
        elements.append(Spacer(1, 14))

        # 2. Executive KPI Cards Table
        kpi_data = [
            [
                Paragraph(str(summary["total_devices"]), kpi_number_style),
                Paragraph(f"{summary['active_warranties']} ({summary['active_percentage']}%)", kpi_number_style),
                Paragraph(str(summary["expiring_soon"]), ParagraphStyle("ExpiringNum", parent=kpi_number_style, textColor=colors.HexColor("#D97706"))),
                Paragraph(str(summary["expired_warranties"]), ParagraphStyle("ExpiredNum", parent=kpi_number_style, textColor=colors.HexColor("#DC2626"))),
                Paragraph(str(summary["expiring_this_month"]), kpi_number_style),
                Paragraph(str(summary["expiring_30_days"]), kpi_number_style)
            ],
            [
                Paragraph("TOTAL DEVICES", kpi_label_style),
                Paragraph("ACTIVE WARRANTIES", kpi_label_style),
                Paragraph("EXPIRING SOON (≤30d)", kpi_label_style),
                Paragraph("EXPIRED WARRANTIES", kpi_label_style),
                Paragraph("EXPIRING THIS MONTH", kpi_label_style),
                Paragraph("HORIZON (≤30 DAYS)", kpi_label_style)
            ]
        ]
        col_width = 720 / 6
        kpi_table = Table(kpi_data, colWidths=[col_width] * 6)
        kpi_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
            ('BOX', (0, 0), (-1, -1), 1, colors.HexColor("#CBD5E1")),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ]))
        elements.append(kpi_table)
        elements.append(Spacer(1, 18))

        # 3. Main Detailed Device Inventory Table
        elements.append(Paragraph("<b>Device Inventory & Warranty Expiration Schedule</b>", section_style))
        elements.append(Spacer(1, 8))

        table_headers = [
            Paragraph("Device ID", table_header),
            Paragraph("Device Name", table_header),
            Paragraph("Category", table_header),
            Paragraph("Serial Number", table_header),
            Paragraph("Assigned User", table_header),
            Paragraph("Department", table_header),
            Paragraph("Warranty End", table_header),
            Paragraph("Remaining", table_header),
            Paragraph("Status", table_header)
        ]

        table_rows = [table_headers]

        for d in devices:
            status = d.get("status", "Active")
            days_rem = d.get("days_remaining")
            rem_str = f"{days_rem}d" if days_rem is not None else "N/A"
            if days_rem is not None and days_rem < 0:
                rem_str = f"-{abs(days_rem)}d"

            # Color-coded badge for status cell
            if status == "Active":
                status_color = "#166534"
                status_bg = "#DCFCE7"
            elif status == "Expiring Soon":
                status_color = "#92400E"
                status_bg = "#FEF3C7"
            else:
                status_color = "#991B1B"
                status_bg = "#FEE2E2"

            status_p = Paragraph(
                f"<font color='{status_color}'><b>{status}</b></font>",
                ParagraphStyle("StatCell", parent=table_cell, alignment=1)
            )

            row = [
                Paragraph(f"<b>{d.get('Device_ID', '')}</b>", table_cell),
                Paragraph(str(d.get("Device_Name", ""))[:26], table_cell),
                Paragraph(str(d.get("Category", "")), table_cell),
                Paragraph(str(d.get("Serial_Number", ""))[:18], table_cell),
                Paragraph(str(d.get("Assigned_User", ""))[:20], table_cell),
                Paragraph(str(d.get("Department", "")), table_cell),
                Paragraph(str(d.get("Warranty_End_Date", ""))[:10], table_cell),
                Paragraph(rem_str, ParagraphStyle("RemCell", parent=table_cell, alignment=1)),
                status_p
            ]
            table_rows.append(row)

        # Widths sum to 720 pt
        col_widths = [55, 125, 65, 85, 100, 80, 75, 55, 80]
        inv_table = Table(table_rows, colWidths=col_widths, repeatRows=1)
        inv_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E293B")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, 0), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ]))
        elements.append(inv_table)

        doc.build(elements, canvasmaker=NumberedCanvas)
        buf.seek(0)
        pdf_bytes = buf.getvalue()

        if output_path:
            with open(output_path, "wb") as f:
                f.write(pdf_bytes)

        return pdf_bytes

    # =========================================================================
    # Warranty Claims Analytics & Reports (14-Day SLA Tracking)
    # =========================================================================

    def _summarize_ticket_kpis(
        self,
        records: List[Dict[str, Any]],
        status_field: str
    ) -> Dict[str, Any]:
        """Computes SLA & status breakdown metrics shared by Warranty Claims and Repair Jobs."""
        total = len(records)
        pending = processing = completed = rejected = overdue = due_soon = on_track = 0
        total_days_elapsed = 0

        for r in records:
            status = str(r.get(status_field, "Pending")).strip().lower()
            is_overdue = r.get("is_overdue", False)
            is_due_soon = r.get("is_due_soon", False)
            days_elapsed = r.get("days_elapsed", 0)
            if isinstance(days_elapsed, (int, float)):
                total_days_elapsed += days_elapsed

            if status in ("complete", "completed", "resolved"):
                completed += 1
            elif status in ("rejected", "cancelled"):
                rejected += 1
            elif status in ("in progress", "processing"):
                processing += 1
            else:
                pending += 1

            if is_overdue:
                overdue += 1
            elif is_due_soon:
                due_soon += 1
            elif status not in ("complete", "completed", "resolved", "rejected", "cancelled"):
                on_track += 1

        return {
            "total": total,
            "active": pending + processing,
            "pending": pending,
            "processing": processing,
            "completed": completed,
            "rejected": rejected,
            "overdue": overdue,
            "due_soon": due_soon,
            "on_track": on_track,
            "sla_compliance_rate": round(((total - overdue) / total * 100), 1) if total > 0 else 100.0,
            "avg_handling_days": round(total_days_elapsed / total, 1) if total > 0 else 0.0,
            "overdue_list": [r for r in records if r.get("is_overdue")][:8],
            "due_soon_list": [r for r in records if r.get("is_due_soon")][:8],
        }

    def get_claims_analytics_summary(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        as_of_date: Optional[date] = None,
        claims_list: Optional[List[Dict[str, Any]]] = None,
        machines_list: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """Calculates executive KPIs and statistics for warranty claims and 14-day SLA monitoring."""
        from claim_manager import claim_manager
        from machine_manager import machine_manager

        claims = claims_list if claims_list is not None else claim_manager.get_all_claims_enriched(
            start_date=start_date, end_date=end_date, as_of_date=as_of_date
        )
        kpis = self._summarize_ticket_kpis(claims, "Claim_Status")

        machines = machines_list if machines_list is not None else machine_manager.get_all_machines_enriched()
        total_machines = len(machines)
        machines_win = sum(1 for m in machines if m.get("has_windows_key"))
        machines_off = sum(1 for m in machines if m.get("has_office_key"))
        machines_both = sum(1 for m in machines if m.get("has_windows_key") and m.get("has_office_key"))
        machines_none = sum(1 for m in machines if not m.get("has_windows_key") and not m.get("has_office_key"))

        return {
            "total_claims": kpis["total"],
            "active_claims": kpis["active"],
            "pending_claims": kpis["pending"],
            "processing_claims": kpis["processing"],
            "completed_claims": kpis["completed"],
            "rejected_claims": kpis["rejected"],
            "overdue_claims": kpis["overdue"],
            "due_soon_claims": kpis["due_soon"],
            "on_track_claims": kpis["on_track"],
            "sla_compliance_rate": kpis["sla_compliance_rate"],
            "avg_handling_days": kpis["avg_handling_days"],
            "status_distribution": {
                "Pending": kpis["pending"],
                "Processing": kpis["processing"],
                "Completed": kpis["completed"],
                "Overdue": kpis["overdue"]
            },
            "overdue_urgent_list": kpis["overdue_list"],
            "due_soon_list": kpis["due_soon_list"],
            "recent_claims": claims[:6],
            "total_machines": total_machines,
            "machines_win": machines_win,
            "machines_off": machines_off,
            "machines_both": machines_both,
            "machines_none": machines_none,
            "overdue_count": kpis["overdue"],
            "completed_count": kpis["completed"],
            "pending_count": kpis["pending"],
            "activity_logs": excel_db.get_activity_logs(limit=8)
        }

    def get_repairs_analytics_summary(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        as_of_date: Optional[date] = None,
        repairs_list: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """Calculates KPIs and 14-day SLA statistics for Repair Management."""
        from repair_manager import repair_manager

        repairs = repairs_list if repairs_list is not None else repair_manager.get_all_repairs_enriched(
            start_date=start_date, end_date=end_date, as_of_date=as_of_date
        )
        kpis = self._summarize_ticket_kpis(repairs, "Repair_Status")
        return {
            "total_claims": kpis["total"],
            "total_repairs": kpis["total"],
            "active_repairs": kpis["active"],
            "pending_claims": kpis["pending"],
            "processing_claims": kpis["processing"],
            "completed_claims": kpis["completed"],
            "rejected_claims": kpis["rejected"],
            "overdue_claims": kpis["overdue"],
            "overdue_repairs": kpis["overdue"],
            "due_soon_claims": kpis["due_soon"],
            "on_track_claims": kpis["on_track"],
            "sla_compliance_rate": kpis["sla_compliance_rate"],
            "avg_handling_days": kpis["avg_handling_days"],
            "overdue_urgent_list": kpis["overdue_list"],
            "due_soon_list": kpis["due_soon_list"],
        }

    def _generate_ticket_excel_report(
        self,
        records: List[Dict[str, Any]],
        start_date: Optional[str],
        end_date: Optional[str],
        sheet_title: str,
        report_title: str,
        id_col_label: str,
        id_field: str,
        date_field: str,
        status_col_label: str,
        status_field: str,
        total_label: str
    ) -> bytes:
        """Shared styled Excel export generator for Warranty Claims and Repair Management."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = sheet_title

        title_font = Font(name="Calibri", size=16, bold=True, color="1E293B")
        meta_font = Font(name="Calibri", size=10, italic=True, color="64748B")
        header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
        overdue_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
        overdue_font = Font(name="Calibri", size=10, bold=True, color="991B1B")
        completed_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
        completed_font = Font(name="Calibri", size=10, bold=True, color="166534")

        ws.merge_cells("A1:S1")
        title_cell = ws["A1"]
        title_cell.value = f"{config.APP_NAME} — {report_title}"
        title_cell.font = title_font
        title_cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[1].height = 34

        ws.merge_cells("A2:S2")
        meta_cell = ws["A2"]
        date_filter_str = f"Date Range: {start_date or 'Beginning'} to {end_date or 'Present'}" if (start_date or end_date) else "All Time Records"
        meta_cell.value = f"{date_filter_str} • Generated: {datetime.now().strftime('%B %d, %Y %I:%M %p')} • {total_label}: {len(records)}"
        meta_cell.font = meta_font
        meta_cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[2].height = 20
        ws.row_dimensions[3].height = 10

        headers = [
            id_col_label,
            "Bill Number",
            "Customer Name",
            "Contact Details",
            "Machine Name / Model",
            "Serial Number",
            "Windows Key",
            "Office Key",
            "Item in Date",
            "14-Day Deadline",
            "SLA Remaining",
            "Tracking ID",
            "Send Date",
            "Courier Complete",
            "Handover Complete",
            "Handover Date",
            status_col_label,
            "Issue",
            "Remarks"
        ]
        ws.append(headers)
        header_row_idx = 4
        ws.row_dimensions[header_row_idx].height = 28
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=header_row_idx, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = THIN_BORDER

        for idx, c in enumerate(records, start=5):
            is_overdue = c.get("is_overdue", False)
            status_val = str(c.get(status_field, "Pending"))
            is_completed = status_val.lower() in ("complete", "completed")

            row_data = [
                c.get(id_field, ""),
                c.get("Bill_Number", "") or "—",
                c.get("Customer_Name", ""),
                c.get("Customer_Contact", ""),
                c.get("Machine_Name", ""),
                c.get("Serial_Number", ""),
                c.get("Windows_Key", "") or "—",
                c.get("Office_Key", "") or "—",
                str(c.get(date_field, ""))[:10],
                str(c.get("Deadline_Date", ""))[:10],
                c.get("countdown_text", ""),
                c.get("Courier_Tracking_ID", "") or c.get("Courier_Details", "") or "—",
                str(c.get("Courier_Send_Date", ""))[:10] or "—",
                c.get("Courier_Complete", "No"),
                c.get("Handover_Complete", "No"),
                str(c.get("Handover_Date", ""))[:10] or "—",
                status_val,
                c.get("Issue", "") or "—",
                c.get("Remarks", "")
            ]
            ws.append(row_data)
            ws.row_dimensions[idx].height = 22

            for col_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=idx, column=col_idx)
                cell.border = THIN_BORDER
                cell.font = Font(name="Calibri", size=10)

                if is_overdue and col_idx in (11, 17):
                    cell.fill = overdue_fill
                    cell.font = overdue_font
                elif is_completed and col_idx == 17:
                    cell.fill = completed_fill
                    cell.font = completed_font
                elif idx % 2 == 0:
                    cell.fill = zebra_fill

                if col_idx in (1, 2, 9, 10, 11, 13, 14, 15, 16, 17):
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="center")

        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                val_str = str(cell.value or "")
                if len(val_str) > max_len:
                    max_len = len(val_str)
            ws.column_dimensions[col_letter].width = max(max_len + 4, 14)

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return buf.getvalue()

    def generate_claims_excel_report(
        self,
        claims: List[Dict[str, Any]],
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> bytes:
        """Exports warranty claims and 14-day SLA deadline details to a styled Excel report."""
        return self._generate_ticket_excel_report(
            records=claims,
            start_date=start_date,
            end_date=end_date,
            sheet_title="Warranty_Claims",
            report_title="Warranty Claims Audit Report",
            id_col_label="Claim ID",
            id_field="Claim_ID",
            date_field="Claim_Date",
            status_col_label="Claim Status",
            status_field="Claim_Status",
            total_label="Total Claims",
        )

    def generate_repairs_excel_report(
        self,
        repairs: List[Dict[str, Any]],
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> bytes:
        """Exports repair management jobs and 14-day SLA deadline details to a styled Excel report."""
        return self._generate_ticket_excel_report(
            records=repairs,
            start_date=start_date,
            end_date=end_date,
            sheet_title="Repair_Management",
            report_title="Repair Management Audit Report",
            id_col_label="Job Number",
            id_field="Job_Number",
            date_field="Repair_Date",
            status_col_label="Repair Status",
            status_field="Repair_Status",
            total_label="Total Repairs",
        )

    def generate_machines_excel_report(
        self,
        machines: List[Dict[str, Any]],
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> bytes:
        """Exports machines and software license keys (Windows & Office) to a styled Excel report."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Machines_and_Licenses"

        title_font = Font(name="Calibri", size=16, bold=True, color="1E293B")
        meta_font = Font(name="Calibri", size=10, italic=True, color="64748B")
        header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")

        # Title Block
        ws.merge_cells("A1:G1")
        title_cell = ws["A1"]
        title_cell.value = f"{config.APP_NAME} — Machine & Software License Keys Audit"
        title_cell.font = title_font
        title_cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[1].height = 34

        # Subtitle
        ws.merge_cells("A2:G2")
        meta_cell = ws["A2"]
        date_filter_str = f"Date Range: {start_date or 'Beginning'} to {end_date or 'Present'}" if (start_date or end_date) else "All Time Records"
        meta_cell.value = f"{date_filter_str} • Generated: {datetime.now().strftime('%B %d, %Y %I:%M %p')} • Total Machines: {len(machines)}"
        meta_cell.font = meta_font
        meta_cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[2].height = 20

        ws.row_dimensions[3].height = 10

        headers = [
            "Machine ID",
            "Bill Number",
            "Machine Name / Model",
            "Serial Number",
            "Windows Product Key",
            "Office Product Key",
            "License Status"
        ]
        ws.append(headers)
        header_row_idx = 4
        ws.row_dimensions[header_row_idx].height = 28
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=header_row_idx, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = THIN_BORDER

        for idx, m in enumerate(machines, start=5):
            row_data = [
                m.get("Machine_ID", ""),
                m.get("Bill_Number", "") or "—",
                m.get("Machine_Name", ""),
                m.get("Serial_Number", ""),
                m.get("Windows_Key", "") or "—",
                m.get("Office_Key", "") or "—",
                m.get("license_status", "No Keys")
            ]
            ws.append(row_data)
            ws.row_dimensions[idx].height = 22

            for col_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=idx, column=col_idx)
                cell.border = THIN_BORDER
                cell.font = Font(name="Calibri", size=10)
                if idx % 2 == 0:
                    cell.fill = zebra_fill
                if col_idx == 3:
                    cell.alignment = Alignment(horizontal="left", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="center", vertical="center")

        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                val_str = str(cell.value or "")
                if len(val_str) > max_len:
                    max_len = len(val_str)
            ws.column_dimensions[col_letter].width = max(max_len + 4, 14)

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return buf.getvalue()

    def _generate_ticket_pdf_report(
        self,
        records: List[Dict[str, Any]],
        summary: Dict[str, Any],
        start_date: Optional[str],
        end_date: Optional[str],
        report_title: str,
        section_heading: str,
        id_col_label: str,
        id_field: str,
        date_field: str,
        status_field: str,
        total_label: str
    ) -> bytes:
        """Shared PDF audit report generator for Warranty Claims and Repair Management."""
        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=landscape(letter),
            leftMargin=36,
            rightMargin=36,
            topMargin=45,
            bottomMargin=45
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("TicketTitle", parent=styles['Normal'], fontName="Helvetica-Bold", fontSize=18, textColor=colors.HexColor("#0F172A"), leading=22)
        subtitle_style = ParagraphStyle("TicketSub", parent=styles['Normal'], fontName="Helvetica", fontSize=9, textColor=colors.HexColor("#64748B"), leading=13)
        section_style = ParagraphStyle("TicketSec", parent=styles['Normal'], fontName="Helvetica-Bold", fontSize=12, textColor=colors.HexColor("#1E293B"), leading=16)
        table_header = ParagraphStyle("TH", parent=styles['Normal'], fontName="Helvetica-Bold", fontSize=8.5, textColor=colors.white, alignment=1)
        table_cell = ParagraphStyle("TD", parent=styles['Normal'], fontName="Helvetica", fontSize=8, textColor=colors.HexColor("#1E293B"), leading=10)

        elements = []

        elements.append(Paragraph(f"<b>{config.APP_NAME}</b> — {report_title}", title_style))
        elements.append(Spacer(1, 4))
        date_str = f"Date Filter: {start_date or 'Start'} to {end_date or 'Present'}" if (start_date or end_date) else "All Historical Records"
        elements.append(Paragraph(f"{date_str} • Generated: {datetime.now().strftime('%B %d, %Y')} • {total_label}: {len(records)}", subtitle_style))
        elements.append(Spacer(1, 14))

        kpi_data = [
            [
                Paragraph(str(summary.get("total_claims", len(records))), ParagraphStyle("KPI1", fontName="Helvetica-Bold", fontSize=16, alignment=1, textColor=colors.HexColor("#2563EB"))),
                Paragraph(str(summary.get("pending_claims", 0)), ParagraphStyle("KPI2", fontName="Helvetica-Bold", fontSize=16, alignment=1, textColor=colors.HexColor("#0284C7"))),
                Paragraph(str(summary.get("processing_claims", 0)), ParagraphStyle("KPI3", fontName="Helvetica-Bold", fontSize=16, alignment=1, textColor=colors.HexColor("#D97706"))),
                Paragraph(str(summary.get("overdue_claims", 0)), ParagraphStyle("KPI4", fontName="Helvetica-Bold", fontSize=16, alignment=1, textColor=colors.HexColor("#DC2626"))),
                Paragraph(str(summary.get("completed_claims", 0)), ParagraphStyle("KPI5", fontName="Helvetica-Bold", fontSize=16, alignment=1, textColor=colors.HexColor("#16A34A"))),
                Paragraph(f"{summary.get('sla_compliance_rate', 100)}%", ParagraphStyle("KPI6", fontName="Helvetica-Bold", fontSize=16, alignment=1, textColor=colors.HexColor("#0F172A")))
            ],
            [
                Paragraph(f"TOTAL {total_label.split()[-1].upper()}", ParagraphStyle("KL1", fontName="Helvetica", fontSize=8, alignment=1, textColor=colors.HexColor("#64748B"))),
                Paragraph("PENDING", ParagraphStyle("KL2", fontName="Helvetica", fontSize=8, alignment=1, textColor=colors.HexColor("#64748B"))),
                Paragraph("PROCESSING", ParagraphStyle("KL3", fontName="Helvetica", fontSize=8, alignment=1, textColor=colors.HexColor("#64748B"))),
                Paragraph("OVERDUE (>14d)", ParagraphStyle("KL4", fontName="Helvetica-Bold", fontSize=8, alignment=1, textColor=colors.HexColor("#DC2626"))),
                Paragraph("COMPLETED", ParagraphStyle("KL5", fontName="Helvetica", fontSize=8, alignment=1, textColor=colors.HexColor("#64748B"))),
                Paragraph("14-DAY SLA RATE", ParagraphStyle("KL6", fontName="Helvetica", fontSize=8, alignment=1, textColor=colors.HexColor("#64748B")))
            ]
        ]
        col_w = 720 / 6
        kpi_table = Table(kpi_data, colWidths=[col_w] * 6)
        kpi_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
            ('BOX', (0, 0), (-1, -1), 1, colors.HexColor("#CBD5E1")),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        elements.append(kpi_table)
        elements.append(Spacer(1, 16))

        elements.append(Paragraph(f"<b>{section_heading}</b>", section_style))
        elements.append(Spacer(1, 8))

        table_rows = [[
            Paragraph(id_col_label, table_header),
            Paragraph("Bill #", table_header),
            Paragraph("Customer", table_header),
            Paragraph("Machine & S/N", table_header),
            Paragraph("Item in Date", table_header),
            Paragraph("Courier Tracking / Send", table_header),
            Paragraph("Handover", table_header),
            Paragraph("Status", table_header),
            Paragraph("14-Day SLA", table_header)
        ]]

        for c in records:
            is_overdue = c.get("is_overdue", False)
            status_text = str(c.get(status_field, "Pending"))
            cd_text = c.get("countdown_text", "")
            status_color = "#DC2626" if is_overdue else ("#16A34A" if status_text.lower() in ("complete", "completed") else "#2563EB")
            tr_id = c.get("Courier_Tracking_ID") or c.get("Courier_Details") or "—"
            send_d = str(c.get("Courier_Send_Date") or "")[:10]
            courier_str = f"{tr_id}" + (f" ({send_d})" if send_d else "")
            ho_done = "Yes" if str(c.get("Handover_Complete", "")).lower() in ("yes", "true") else "No"
            ho_date = str(c.get("Handover_Date") or "")[:10]
            ho_str = f"{ho_done}" + (f" ({ho_date})" if ho_date else "")

            row = [
                Paragraph(f"<b>{c.get(id_field, '')}</b>", table_cell),
                Paragraph(str(c.get("Bill_Number", "") or "—"), table_cell),
                Paragraph(f"{str(c.get('Customer_Name', ''))[:18]}<br/><font size='7' color='#64748B'>{str(c.get('Customer_Contact', ''))[:18]}</font>", table_cell),
                Paragraph(f"{str(c.get('Machine_Name', ''))[:20]}<br/><font size='7' color='#64748B'>S/N: {str(c.get('Serial_Number', ''))[:16]}</font>", table_cell),
                Paragraph(str(c.get(date_field, ""))[:10], table_cell),
                Paragraph(courier_str[:26], table_cell),
                Paragraph(ho_str, table_cell),
                Paragraph(f"<font color='{status_color}'><b>{status_text}</b></font>", table_cell),
                Paragraph(f"<font color='{status_color}'><b>{cd_text}</b></font>", table_cell)
            ]
            table_rows.append(row)

        col_widths = [65, 50, 105, 110, 65, 100, 75, 65, 85]
        t = Table(table_rows, colWidths=col_widths, repeatRows=1)
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E293B")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ]))
        elements.append(t)

        doc.build(elements, canvasmaker=NumberedCanvas)
        buf.seek(0)
        return buf.getvalue()

    def generate_claims_pdf_report(
        self,
        claims: List[Dict[str, Any]],
        summary: Dict[str, Any],
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> bytes:
        """Generates a PDF audit report for warranty claims and 14-day handling status."""
        return self._generate_ticket_pdf_report(
            records=claims,
            summary=summary,
            start_date=start_date,
            end_date=end_date,
            report_title="Warranty Claims Report",
            section_heading="Warranty Claim Records & 14-Day Handling SLA Tracking",
            id_col_label="Claim ID",
            id_field="Claim_ID",
            date_field="Claim_Date",
            status_field="Claim_Status",
            total_label="Total Claims",
        )

    def generate_repairs_pdf_report(
        self,
        repairs: List[Dict[str, Any]],
        summary: Dict[str, Any],
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> bytes:
        """Generates a PDF audit report for repair management jobs and 14-day handling status."""
        return self._generate_ticket_pdf_report(
            records=repairs,
            summary=summary,
            start_date=start_date,
            end_date=end_date,
            report_title="Repair Management Report",
            section_heading="Repair Management Records & 14-Day Handling SLA Tracking",
            id_col_label="Job Number",
            id_field="Job_Number",
            date_field="Repair_Date",
            status_field="Repair_Status",
            total_label="Total Repairs",
        )

    def generate_machines_pdf_report(
        self,
        machines: List[Dict[str, Any]],
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> bytes:
        """Generates a PDF audit report for machine hardware inventory and product license keys."""
        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=landscape(letter),
            leftMargin=36,
            rightMargin=36,
            topMargin=45,
            bottomMargin=45
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("MacTitle", parent=styles['Normal'], fontName="Helvetica-Bold", fontSize=18, textColor=colors.HexColor("#0F172A"), leading=22)
        subtitle_style = ParagraphStyle("MacSub", parent=styles['Normal'], fontName="Helvetica", fontSize=9, textColor=colors.HexColor("#64748B"), leading=13)
        section_style = ParagraphStyle("MacSec", parent=styles['Normal'], fontName="Helvetica-Bold", fontSize=12, textColor=colors.HexColor("#1E293B"), leading=16)
        table_header = ParagraphStyle("TH", parent=styles['Normal'], fontName="Helvetica-Bold", fontSize=8.5, textColor=colors.white, alignment=1)
        table_cell = ParagraphStyle("TD", parent=styles['Normal'], fontName="Helvetica", fontSize=8, textColor=colors.HexColor("#1E293B"), leading=10)

        elements = []

        elements.append(Paragraph(f"<b>{config.APP_NAME}</b> — Machine & License Keys Audit", title_style))
        elements.append(Spacer(1, 4))
        date_str = f"Date Filter: {start_date or 'Start'} to {end_date or 'Present'}" if (start_date or end_date) else "All Historical Records"
        elements.append(Paragraph(f"{date_str} • Generated: {datetime.now().strftime('%B %d, %Y')} • Total Machines: {len(machines)}", subtitle_style))
        elements.append(Spacer(1, 14))

        elements.append(Paragraph("<b>Registered Hardware & Software License Keys (Windows / Office)</b>", section_style))
        elements.append(Spacer(1, 8))

        table_rows = [[
            Paragraph("Machine ID", table_header),
            Paragraph("Bill #", table_header),
            Paragraph("Machine Name / Model", table_header),
            Paragraph("Serial Number", table_header),
            Paragraph("Windows Product Key", table_header),
            Paragraph("Office Product Key", table_header),
            Paragraph("License Status", table_header)
        ]]

        for m in machines:
            row = [
                Paragraph(f"<b>{m.get('Machine_ID', '')}</b>", table_cell),
                Paragraph(str(m.get("Bill_Number") or "—")[:18], table_cell),
                Paragraph(str(m.get("Machine_Name", ""))[:32], table_cell),
                Paragraph(str(m.get("Serial_Number", ""))[:22], table_cell),
                Paragraph(f"<code>{m.get('Windows_Key') or '—'}</code>", table_cell),
                Paragraph(f"<code>{m.get('Office_Key') or '—'}</code>", table_cell),
                Paragraph(str(m.get("license_status", "No Keys")), table_cell)
            ]
            table_rows.append(row)

        col_widths = [65, 58, 152, 100, 135, 135, 75]
        t = Table(table_rows, colWidths=col_widths, repeatRows=1)
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E293B")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ]))
        elements.append(t)

        doc.build(elements, canvasmaker=NumberedCanvas)
        buf.seek(0)
        return buf.getvalue()

    # =========================================================================
    # Sales & Billing Invoices Reports (Excel & PDF)
    # =========================================================================

    def generate_sales_excel_report(
        self,
        sales: List[Dict[str, Any]],
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        sales_person: Optional[str] = None,
        include_sold_by: bool = True
    ) -> bytes:
        """Exports sales invoices and line-item totals to a styled Excel report."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Sales_Invoices"

        title_font = Font(name="Calibri", size=16, bold=True, color="1E293B")
        meta_font = Font(name="Calibri", size=10, italic=True, color="64748B")
        header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")

        total_revenue = sum(float(s.get("Total_Amount") or 0) for s in sales)
        sp_tag = ""
        if include_sold_by:
            sp_tag = f" • Sales Profile: {sales_person}" if sales_person and sales_person.lower() != "all" else " • Sales Profile: All"

        last_col_letter = "K" if include_sold_by else "J"
        ws.merge_cells(f"A1:{last_col_letter}1")
        ws["A1"] = f"{config.COMPANY_NAME} — Sales & Invoices Report"
        ws["A1"].font = title_font
        ws["A1"].alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[1].height = 34

        ws.merge_cells(f"A2:{last_col_letter}2")
        date_filter_str = f"Date Range: {start_date or 'Beginning'} to {end_date or 'Present'}" if (start_date or end_date) else "All Time Records"
        ws["A2"] = f"{date_filter_str}{sp_tag} • Invoices: {len(sales)} • Total Revenue: {config.DEFAULT_CURRENCY} {total_revenue:,.2f}"
        ws["A2"].font = meta_font
        ws.row_dimensions[2].height = 20
        ws.row_dimensions[3].height = 10

        headers = ["Bill Number", "Invoice Date", "Time"]
        if include_sold_by:
            headers.append("Sold By")
        headers.extend([
            "Customer Name",
            "Contact",
            "Items Sold (Model / Serial / Price)",
            "Warranty Coverage",
            "Unit Price (LKR)",
            "Total Amount (LKR)",
            "Notes"
        ])
        ws.append(headers)
        header_row_idx = 4
        ws.row_dimensions[header_row_idx].height = 28
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=header_row_idx, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = THIN_BORDER

        unit_col = 9 if include_sold_by else 8
        total_col = 10 if include_sold_by else 9
        center_cols = (1, 2, 3, 4) if include_sold_by else (1, 2, 3)

        for idx, s in enumerate(sales, start=5):
            items_list = s.get("items") or []
            u_price_cell = s.get("Unit_Price")
            if u_price_cell in (None, ""):
                if len(items_list) == 1:
                    u_price_cell = float(items_list[0].get("price") or 0.0)
                elif len(items_list) > 1:
                    u_price_cell = " / ".join(f"{float(it.get('price') or 0.0):,.2f}" for it in items_list)
                else:
                    u_price_cell = 0.0

            row_data = [
                s.get("Bill_Number", ""),
                str(s.get("Invoice_Date", ""))[:10],
                s.get("Invoice_Time", ""),
            ]
            if include_sold_by:
                row_data.append(s.get("Sales_Person", "") or "Admin")
            row_data.extend([
                s.get("Customer_Name", ""),
                s.get("Customer_Contact", "") or "—",
                s.get("Items_Summary", ""),
                s.get("Warranty_Summary", "") or "No Warranty",
                u_price_cell,
                float(s.get("Total_Amount") or 0.0),
                s.get("Notes", "") or ""
            ])
            ws.append(row_data)
            ws.row_dimensions[idx].height = 22

            for col_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=idx, column=col_idx)
                cell.border = THIN_BORDER
                cell.font = Font(name="Calibri", size=10)
                if idx % 2 == 0:
                    cell.fill = zebra_fill
                if col_idx == unit_col:
                    if isinstance(u_price_cell, (int, float)):
                        cell.number_format = '#,##0.00'
                    cell.alignment = Alignment(horizontal="right", vertical="center")
                elif col_idx == total_col:
                    cell.number_format = '#,##0.00'
                    cell.alignment = Alignment(horizontal="right", vertical="center")
                elif col_idx in center_cols:
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="center")

        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                val_str = str(cell.value or "")
                if len(val_str) > max_len:
                    max_len = len(val_str)
            ws.column_dimensions[col_letter].width = max(max_len + 4, 14)

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return buf.getvalue()

    def generate_sales_pdf_report(
        self,
        sales: List[Dict[str, Any]],
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        sales_person: Optional[str] = None,
        include_sold_by: bool = True
    ) -> bytes:
        """Generates a PDF audit report of Sales Invoices."""
        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=landscape(letter),
            leftMargin=36,
            rightMargin=36,
            topMargin=45,
            bottomMargin=45
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("SalesTitle", parent=styles['Normal'], fontName="Helvetica-Bold", fontSize=18, textColor=colors.HexColor("#0F172A"), leading=22)
        subtitle_style = ParagraphStyle("SalesSub", parent=styles['Normal'], fontName="Helvetica", fontSize=9, textColor=colors.HexColor("#64748B"), leading=13)
        section_style = ParagraphStyle("SalesSec", parent=styles['Normal'], fontName="Helvetica-Bold", fontSize=12, textColor=colors.HexColor("#1E293B"), leading=16)
        table_header = ParagraphStyle("TH", parent=styles['Normal'], fontName="Helvetica-Bold", fontSize=8.5, textColor=colors.white, alignment=1)
        table_cell = ParagraphStyle("TD", parent=styles['Normal'], fontName="Helvetica", fontSize=8, textColor=colors.HexColor("#1E293B"), leading=10)
        table_cell_right = ParagraphStyle("TDR", parent=table_cell, alignment=2)

        total_revenue = sum(float(s.get("Total_Amount") or 0) for s in sales)
        sp_tag = ""
        if include_sold_by:
            sp_tag = f" • Sales Profile: {sales_person}" if sales_person and sales_person.lower() != "all" else " • Sales Profile: All"

        elements = []
        elements.append(Paragraph(f"<b>{config.COMPANY_NAME}</b> — Sales & Billing Invoices Report", title_style))
        elements.append(Spacer(1, 4))
        date_str = f"Date Filter: {start_date or 'Start'} to {end_date or 'Present'}" if (start_date or end_date) else "All Historical Records"
        elements.append(Paragraph(f"{date_str}{sp_tag} • Invoices: {len(sales)} • Total Revenue: {config.DEFAULT_CURRENCY} {total_revenue:,.2f}", subtitle_style))
        elements.append(Spacer(1, 14))

        elements.append(Paragraph("<b>Sales Invoice Ledger</b>", section_style))
        elements.append(Spacer(1, 8))

        header_row = [Paragraph("Bill #", table_header), Paragraph("Date & Time", table_header)]
        if include_sold_by:
            header_row.append(Paragraph("Sold By", table_header))
        header_row.extend([
            Paragraph("Customer Name", table_header),
            Paragraph("Items, Model & Serial", table_header),
            Paragraph("Qty", table_header),
            Paragraph("Unit Price (LKR)", table_header),
            Paragraph("Total Amount (LKR)", table_header)
        ])
        table_rows = [header_row]

        for s in sales:
            dt_str = f"{str(s.get('Invoice_Date', ''))[:10]} {s.get('Invoice_Time', '')}".strip()
            items_list = s.get("items") or []
            u_price_val = s.get("Unit_Price")
            if u_price_val in (None, ""):
                if len(items_list) == 1:
                    u_price_str = f"{float(items_list[0].get('price') or 0.0):,.2f}"
                elif len(items_list) > 1:
                    u_price_str = " / ".join(f"{float(it.get('price') or 0.0):,.2f}" for it in items_list)
                else:
                    u_price_str = "0.00"
            elif isinstance(u_price_val, (int, float)):
                u_price_str = f"{float(u_price_val):,.2f}"
            else:
                u_price_str = str(u_price_val)

            row = [
                Paragraph(f"<b>{s.get('Bill_Number', '')}</b>", table_cell),
                Paragraph(dt_str, table_cell),
            ]
            if include_sold_by:
                row.append(Paragraph(f"<b>{s.get('Sales_Person') or 'Admin'}</b>", table_cell))
            row.extend([
                Paragraph(str(s.get("Customer_Name", ""))[:20], table_cell),
                Paragraph(str(s.get("Items_Summary", ""))[:65], table_cell),
                Paragraph(str(s.get("Item_Count", len(items_list))), ParagraphStyle("C", parent=table_cell, alignment=1)),
                Paragraph(u_price_str, table_cell_right),
                Paragraph(f"<b>{config.DEFAULT_CURRENCY} {float(s.get('Total_Amount') or 0):,.2f}</b>", table_cell_right)
            ])
            table_rows.append(row)

        col_widths = [50, 75, 58, 105, 222, 35, 85, 90] if include_sold_by else [55, 85, 120, 250, 35, 85, 90]
        t = Table(table_rows, colWidths=col_widths, repeatRows=1)
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E293B")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ]))
        elements.append(t)

        doc.build(elements, canvasmaker=NumberedCanvas)
        buf.seek(0)
        return buf.getvalue()


# Singleton instance
report_service = ReportService()
