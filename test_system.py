"""
Comprehensive Automated Test Suite for EquipGuard Device Warranty Management System.
Validates database integrity, CRUD operations, warranty math, de-duplication,
PDF generation, Excel exports, and authentication.
"""

import sys
from pathlib import Path
from datetime import date, timedelta

# Ensure warranty_system is in sys.path
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config
from excel_database import excel_db
from warranty_checker import warranty_checker, parse_date
from notification_manager import notification_manager
from device_manager import device_manager
from reports import report_service
from claim_manager import claim_manager
from repair_manager import repair_manager
from machine_manager import machine_manager, mask_license_key
from sales_manager import sales_manager
from permission_manager import permission_manager
from firebase_auth import auth_service
from google_drive import drive_service


def test_database_initialization():
    print("Testing Cloud Excel Database initialization (Pure Cloud, Zero Local Files)...")
    wb = excel_db._create_empty_workbook_memory()
    assert wb is not None
    assert config.SHEET_CLAIMS in wb.sheetnames
    assert config.SHEET_REPAIRS in wb.sheetnames
    assert config.SHEET_MACHINES in wb.sheetnames
    assert config.SHEET_SALES in wb.sheetnames
    assert config.SHEET_ACTIVITY_LOG in wb.sheetnames
    assert config.SHEET_SETTINGS in wb.sheetnames
    assert config.SHEET_USER_PERMISSIONS in wb.sheetnames
    assert config.SHEET_RECYCLE_BIN in wb.sheetnames
    print("✓ Cloud schema initialized with all 8 sheets: Claims, Repairs, Machines, Sales, Activity_Log, Settings, User_Permissions, Recycle_Bin.")

    # Initialize in-memory database buffer for subsequent test execution
    import io
    buf = io.BytesIO()
    wb.save(buf)
    excel_db._set_memory_bytes(buf.getvalue())
    excel_db._is_connected = True
    excel_db._init_done = True
    excel_db._drive_file_id = "test-mock-drive-file-id"
    drive_service.update_file_bytes = lambda fid, d: True

    # Verify zero seed claims and machines (no fake data)
    claims = excel_db.get_claims()
    machines = excel_db.get_machines()
    assert len(claims) == 0, f"Expected 0 seed claims, got {len(claims)}"
    assert len(machines) == 0, f"Expected 0 seed machines, got {len(machines)}"
    print("✓ Zero local/seed data verified (Clean Cloud Schema).")

    # Verify local file is NOT created
    assert not config.LOCAL_DB_PATH.exists(), "Local database file must NOT be created on disk!"
    print("✓ Local disk clean: No local .xlsx database file created.")


def test_warranty_calculation_and_deduplication():
    print("\nTesting Warranty Calculation & De-duplication Engine...")
    today = date.today()

    # Active device (> 30 days)
    res_active = warranty_checker.calculate_status(today + timedelta(days=45))
    assert res_active["status"] == "Active"
    assert res_active["days_remaining"] == 45
    print("✓ Active calculation (> 30d) passed.")

    # Expiring soon (10 days)
    res_soon = warranty_checker.calculate_status(today + timedelta(days=10))
    assert res_soon["status"] == "Expiring Soon"
    assert res_soon["days_remaining"] == 10
    print("✓ Expiring soon calculation (10d) passed.")

    # Expired device (-5 days)
    res_exp = warranty_checker.calculate_status(today - timedelta(days=5))
    assert res_exp["status"] == "Expired"
    assert res_exp["days_remaining"] == -5
    print("✓ Expired calculation (-5d) passed.")

    # Milestone de-duplication test
    mock_devices = [
        {
            "Device_ID": "TEST-001",
            "Device_Name": "Test Laptop",
            "Serial_Number": "SN-TEST-12345",
            "Warranty_End_Date": (today + timedelta(days=5)).isoformat()
        }
    ]
    # First evaluation: should trigger milestone 30, 14, 7
    first_pass = warranty_checker.evaluate_devices_for_notifications(mock_devices, [])
    assert len(first_pass) == 3, f"Expected 3 milestones (30, 14, 7), got {len(first_pass)}"
    print(f"✓ First evaluation generated {len(first_pass)} milestones.")

    # Second evaluation passing the existing notifications: must return 0 new notifications!
    second_pass = warranty_checker.evaluate_devices_for_notifications(mock_devices, first_pass)
    assert len(second_pass) == 0, f"De-duplication failed! Expected 0 duplicates, got {len(second_pass)}"
    print("✓ De-duplication verified: 0 duplicates generated on subsequent evaluation.")


def test_activity_log_audit():
    print("\nTesting Activity Log Audit Trail...")
    logs = excel_db.get_activity_logs()
    assert len(logs) > 0, "Activity log must contain recorded audit entries!"
    latest = logs[0]
    assert "Action" in latest
    assert "User_Email" in latest
    print(f"✓ Activity log audit trail verified ({len(logs)} total events logged).")


def test_authentication_service():
    print("\nTesting Firebase Authentication Service (Strict Security)...")
    # Empty credentials rejected
    empty_ok, empty_msg, _ = auth_service.sign_in("", "")
    assert not empty_ok, "Failed to reject empty credentials!"
    print(f"✓ Empty credentials properly rejected: '{empty_msg}'.")

    # Invalid / wrong password rejected (must NEVER allow wrong password!)
    bad_ok, bad_msg, _ = auth_service.sign_in("admin@equipguard.io", "WrongPassword!")
    assert not bad_ok, "Security breach: Allowed sign-in with wrong password!"
    print(f"✓ Invalid credentials properly rejected: '{bad_msg}'.")

    # Non-existent user rejected
    none_ok, none_msg, _ = auth_service.sign_in("ghost@company.com", "Password123!")
    assert not none_ok, "Failed to reject unknown user!"
    print(f"✓ Unknown user properly rejected: '{none_msg}'.")


def test_claim_management_and_14_day_sla():
    print("\nTesting Manual Warranty Claim ID, Bill #, Courier, Two-Condition Completion & 14-Day SLA...")
    today = date.today()

    # 1. Validation test: Missing manual Claim_ID must be rejected!
    missing_id_ok, missing_id_msg, _ = claim_manager.add_claim({
        "Claim_ID": "",
        "Customer_Name": "Acme Corp",
        "Customer_Contact": "test@example.com",
        "Machine_Name": "Laptop",
        "Serial_Number": "SN-1",
        "Claim_Date": today.isoformat()
    })
    assert not missing_id_ok, "Claim without manual Claim_ID must be rejected!"
    print(f"✓ Empty manual Claim_ID rejected: '{missing_id_msg}'.")

    # 2. Validation test: Missing customer name rejected
    invalid_ok, inv_msg, _ = claim_manager.add_claim({
        "Claim_ID": "WC-TEST-01",
        "Customer_Name": "",
        "Customer_Contact": "test@example.com"
    })
    assert not invalid_ok, "Claim without customer name must be rejected!"
    print(f"✓ Empty customer name rejected: '{inv_msg}'.")

    # 3. Validation test: Cannot mark Complete without BOTH Courier Complete and Handover Complete!
    premature_ok, premature_msg, _ = claim_manager.add_claim({
        "Claim_ID": "WC-PREM-01",
        "Customer_Name": "Premature Test",
        "Customer_Contact": "+94 77 000 0000",
        "Machine_Name": "Dell Latitude",
        "Serial_Number": "SN-PREM-1",
        "Claim_Date": today.isoformat(),
        "Claim_Status": "Complete",
        "Courier_Complete": True,
        "Handover_Complete": False
    })
    assert not premature_ok, "Must reject Claim_Status='Complete' when Handover Complete is False!"
    print(f"✓ Premature 'Complete' status rejected: '{premature_msg}'.")

    # 4. Add normal claim with Manual Claim ID, Bill Number, Courier Tracking ID & Send Date
    claim1_data = {
        "Claim_ID": "WC-2026-001",
        "Bill_Number": "2085",
        "Customer_Name": "Acme Industrial Corp",
        "Customer_Contact": "+1 555-0199",
        "Machine_Name": "ThinkPad P16 Gen 2",
        "Serial_Number": "SN-ACME-8899",
        "Claim_Date": today.isoformat(),
        "Courier_Tracking_ID": "DHL-987654321",
        "Courier_Send_Date": today.isoformat(),
        "Courier_Complete": False,
        "Handover_Complete": False,
        "Claim_Status": "Pending",
        "Issue": "Display flickering under GPU load",
        "Remarks": "Customer requested urgent check"
    }
    c1_ok, c1_msg, c1_rec = claim_manager.add_claim(claim1_data)
    assert c1_ok, f"Failed to add claim: {c1_msg}"
    claim1_id = c1_rec["Claim_ID"]
    assert claim1_id == "WC-2026-001", f"Expected manual Claim ID WC-2026-001, got {claim1_id}"
    assert c1_rec["Issue"] == "Display flickering under GPU load", f"Expected Issue saved, got {c1_rec.get('Issue')}"
    assert c1_rec["Internal_Ref_ID"].startswith("REF-"), "Background Internal_Ref_ID must be auto-generated!"
    print(f"✓ Created manual claim {claim1_id} (Bill #{c1_rec['Bill_Number']}) with Issue & hidden Ref ID {c1_rec['Internal_Ref_ID']}.")

    # Duplicate manual Claim_ID must be rejected
    dup_c_ok, dup_c_msg, _ = claim_manager.add_claim(claim1_data)
    assert not dup_c_ok, "Duplicate manual Claim_ID must be rejected!"
    print(f"✓ Duplicate manual Claim_ID rejected: '{dup_c_msg}'.")

    # 5. Add Due Soon claim (submitted 12 days ago, 2 days remaining, Courier Complete ONLY => must remain In Progress!)
    claim_due_soon_date = (today - timedelta(days=12)).isoformat()
    c2_ok, c2_msg, c2_rec = claim_manager.add_claim({
        "Claim_ID": "WC-2026-002",
        "Bill_Number": "2086",
        "Customer_Name": "Global Finance Ltd",
        "Customer_Contact": "support@globalfin.com",
        "Machine_Name": "Dell Latitude 5540",
        "Serial_Number": "SN-GLOB-1234",
        "Claim_Date": claim_due_soon_date,
        "Courier_Tracking_ID": "FEDEX-12345678",
        "Courier_Send_Date": claim_due_soon_date,
        "Courier_Complete": True,
        "Handover_Complete": False,
        "Claim_Status": "Pending",
        "Remarks": "Battery replacement pending customer handover"
    })
    assert c2_ok, f"Failed to add claim2: {c2_msg}"
    assert c2_rec["Claim_Status"] == "In Progress", f"Expected 'In Progress' when only Courier Complete is checked, got {c2_rec['Claim_Status']}"
    claim2_id = c2_rec["Claim_ID"]
    print(f"✓ Single condition (Courier Complete only) automatically kept Claim_Status='In Progress'.")

    # 6. Add Overdue claim (submitted 18 days ago, 4 days overdue, must be flagged is_overdue=True in RED)
    claim_overdue_date = (today - timedelta(days=18)).isoformat()
    c3_ok, c3_msg, c3_rec = claim_manager.add_claim({
        "Claim_ID": "WC-2026-003",
        "Customer_Name": "Pinnacle Logistics",
        "Customer_Contact": "+1 555-8822",
        "Machine_Name": "HP EliteBook 840 G10",
        "Serial_Number": "SN-PINN-9900",
        "Claim_Date": claim_overdue_date,
        "Courier_Tracking_ID": "UPS-55667788",
        "Claim_Status": "Pending",
        "Issue": "No POST / motherboard power fault",
        "Remarks": "Motherboard diagnostics needed"
    })
    assert c3_ok
    claim3_id = c3_rec["Claim_ID"]

    # Verify SLA calculations on all enriched claims
    enriched_claims = claim_manager.get_all_claims_enriched()
    assert len(enriched_claims) >= 3

    e1 = next(c for c in enriched_claims if c["Claim_ID"] == claim1_id)
    assert e1["days_remaining"] == 14
    assert not e1["is_overdue"]

    e2 = next(c for c in enriched_claims if c["Claim_ID"] == claim2_id)
    assert e2["days_remaining"] == 2
    assert e2["is_due_soon"]
    print(f"✓ 14-day SLA due soon detection verified (Claim {claim2_id}: {e2['days_remaining']} days remaining).")

    e3 = next(c for c in enriched_claims if c["Claim_ID"] == claim3_id)
    assert e3["is_overdue"], "Claim > 14 days must be marked overdue!"
    assert e3["days_overdue"] == 4
    assert e3["badge_class"] == "badge-danger", f"Expected red badge class, got {e3['badge_class']}"
    print(f"✓ 14-day SLA overdue red highlight verified (Claim {claim3_id}: Overdue by {e3['days_overdue']} days).")

    # 7. Fulfill BOTH conditions (Courier Complete + Customer Hand Over Complete + Handover Date) -> Auto Complete!
    handover_dt = today.isoformat()
    up_ok, up_msg, up_rec = claim_manager.update_claim(claim3_id, {
        "Internal_Ref_ID": c3_rec["Internal_Ref_ID"],
        "Courier_Complete": True,
        "Handover_Complete": True,
        "Handover_Date": handover_dt,
        "Issue": "Replaced motherboard VRMs",
        "Remarks": "Repaired, returned via courier, and handed over to customer."
    })
    assert up_ok, f"Failed to complete claim: {up_msg}"
    assert up_rec["Claim_Status"] == "Complete", f"Expected 'Complete', got {up_rec['Claim_Status']}"
    assert up_rec["Handover_Date"] == handover_dt
    assert up_rec["Issue"] == "Replaced motherboard VRMs", f"Expected updated Issue, got {up_rec.get('Issue')}"

    e3_updated = next(c for c in claim_manager.get_all_claims_enriched() if c["Claim_ID"] == claim3_id)
    assert not e3_updated["is_overdue"]
    print(f"✓ Dual-condition completion verified: Claim {claim3_id} automatically marked 'Complete' on {handover_dt}.")

    # 8. Delete claim
    del_ok, del_msg = claim_manager.delete_claim(claim1_id)
    assert del_ok
    assert excel_db.get_claim_by_id(claim1_id) is None
    print(f"✓ Claim deletion verified for {claim1_id}.")


def test_sales_and_claim_integration():
    print("\nTesting Sales & Billing Invoices + Machine Price Retrieval + Claim Integration...")
    today = date.today()

    # Register a machine with License Keys (simplified Machine schema)
    m_ok, m_msg, m_rec = machine_manager.add_machine({
        "Machine_Name": "Softlogic MAX 111 Button Phone",
        "Serial_Number": "352222794108518",
        "Windows_Key": "WINKEY-TEST-11111",
        "Office_Key": "OFFKEY-TEST-22222"
    })
    assert m_ok, f"Failed to add registered machine: {m_msg}"

    # Reject empty manual Bill_Number
    empty_b_ok, empty_b_msg, _ = sales_manager.add_sale({
        "Bill_Number": "",
        "Customer_Name": "Test Customer",
        "items": [{"item_no": "X1", "description": "Mouse", "quantity": 1, "price": 500}]
    })
    assert not empty_b_ok and "required" in empty_b_msg.lower()

    # Create a multi-product Sales Bill referencing the registered machine + an additional accessory (manual Bill_Number, tracked to Yohan)
    s_ok, s_msg, s_rec = sales_manager.add_sale({
        "Bill_Number": "2086",
        "Customer_Name": "KMN Aqua services (Pvt) Ltd",
        "Customer_Contact": "070 6116116",
        "Invoice_Date": today.isoformat(),
        "Invoice_Time": "12:44PM",
        "items": [
            {
                "machine_id": m_rec["Machine_ID"],
                "item_no": "MOB03047",
                "quantity": 2,
                "price": 4900.00
            },
            {
                "item_no": "ACC-009",
                "description": "Wireless USB Mouse",
                "serial_number": "SN-MSE-9901",
                "quantity": 1,
                "price": 1500.00
            },
            {
                "model_name": "Prolink 1200VA UPS",
                "serial_number": "UPS-9981",
                "warranty_months": 24,
                "sub_warranties": [{"part": "Battery", "warranty_months": 12}],
                "quantity": 1,
                "price": 25000.00
            }
        ]
    }, user_email="yohan@equipguard.io")
    assert s_ok, f"Failed to create sales invoice: {s_msg}"
    assert s_rec["Sales_Person"] == "Yohan", f"Expected Sales_Person 'Yohan', got {s_rec.get('Sales_Person')}"
    assert "4,900.00" in s_rec["Items_Summary"] and "MOB03047" in s_rec["Items_Summary"]
    assert "24mo" in s_rec.get("Warranty_Summary", "") and "Battery: 12mo" in s_rec.get("Warranty_Summary", "")
    assert "4,900.00" in str(s_rec["Unit_Price"])
    bill_no = s_rec["Bill_Number"]
    assert bill_no == "2086", f"Expected manual Bill Number 2086, got {bill_no}"
    expected_total = (2 * 4900.00) + (1 * 1500.00) + 25000.00
    assert float(s_rec["Total_Amount"]) == expected_total, f"Expected {expected_total}, got {s_rec['Total_Amount']}"

    # Verify legacy free-text warranty extraction (e.g., previously saved Bill #2086: '2 Years UPS, 1 Year BATTERY')
    inf_mo, inf_subs = sales_manager._infer_legacy_warranties("2 Years UPS, 1 Year BATTERY")
    assert inf_mo == 24 and inf_subs == [{"part": "Battery", "warranty_months": 12}], f"Legacy inference mismatch: {(inf_mo, inf_subs)}"

    # Verify month-based Green / Yellow / Red warranty calculations (including UPS 24mo vs Battery 12mo)
    w_green = sales_manager.compute_warranty_status(today.isoformat(), 24, as_of_date=today)
    assert w_green["color"] == "green" and w_green["status"] == "Active" and w_green["days_remaining"] >= 700
    inv_14m_ago = (today - timedelta(days=430)).isoformat()
    w_ups_active = sales_manager.compute_warranty_status(inv_14m_ago, 24, as_of_date=today)
    w_bat_expired = sales_manager.compute_warranty_status(inv_14m_ago, 12, as_of_date=today)
    assert w_ups_active["color"] == "green" and w_bat_expired["color"] == "red" and w_bat_expired["status"] == "Expired"
    inv_11_5m_ago = (today - timedelta(days=350)).isoformat()
    w_yellow = sales_manager.compute_warranty_status(inv_11_5m_ago, 12, as_of_date=today)
    assert w_yellow["color"] == "yellow" and w_yellow["status"] == "Expiring Soon"
    print("✓ Verified month-based warranty & sub-component calculations (UPS 24mo Green vs Battery 12mo Red + Expiring Soon Yellow).")

    # Create a second sale tracked to Imasha, rename its Bill_Number, and verify user-wise filtering
    s2_ok, s2_msg, s2_rec = sales_manager.add_sale({
        "Bill_Number": "2087-TEMP",
        "Customer_Name": "Apex Tech Co",
        "Invoice_Date": today.isoformat(),
        "items": [{"item_no": "LAP-01", "description": "Dell Latitude", "quantity": 1, "price": 25000.00}]
    }, user_email="imasha@equipguard.io")
    assert s2_ok and s2_rec["Sales_Person"] == "Imasha"
    ren_ok, ren_msg, ren_rec = sales_manager.update_sale("2087-TEMP", {
        "Original_Bill_Number": "2087-TEMP",
        "Bill_Number": "2087",
    }, user_email="imasha@equipguard.io")
    assert ren_ok and ren_rec["Bill_Number"] == "2087", f"Expected renamed Bill #2087, got {ren_msg}"
    assert len(sales_manager.get_all_sales_enriched(sales_person="Yohan")) == 1
    assert len(sales_manager.get_all_sales_enriched(sales_person="Imasha")) == 1
    assert len(sales_manager.get_all_sales_enriched(sales_person="all")) == 2
    print(f"✓ Created Sales Bill #{bill_no} (Total = LKR {expected_total:,.2f}) & verified user-wise tracking (Yohan / Imasha).")

    # Create a Warranty Claim referencing Bill Number + Serial Number (must auto-pull Machine License Keys!)
    c_ok, c_msg, c_rec = claim_manager.add_claim({
        "Claim_ID": "WC-LINK-9001",
        "Bill_Number": bill_no,
        "Customer_Name": "KMN Aqua services (Pvt) Ltd",
        "Customer_Contact": "070 6116116",
        "Machine_Name": "Softlogic MAX 111 Button Phone",
        "Serial_Number": "352222794108518",
        "Claim_Date": today.isoformat()
    })
    assert c_ok, f"Failed to create bill-linked claim: {c_msg}"
    assert c_rec["Windows_Key"] == "WINKEY-TEST-11111"
    assert c_rec["Office_Key"] == "OFFKEY-TEST-22222"

    enriched = next(c for c in claim_manager.get_all_claims_enriched() if c["Claim_ID"] == "WC-LINK-9001")
    assert enriched["has_linked_sale"] is True
    assert enriched["has_linked_machine"] is True
    print(f"✓ Verified Sales Bill #{bill_no} & Machine License Keys integration on Claim WC-LINK-9001.")


def test_machine_and_license_management():
    print("\nTesting Machine Details & Software License Key Management...")
    today = date.today()

    # 1. Validation test (missing required fields)
    inv_ok, inv_msg, _ = machine_manager.add_machine({
        "Machine_Name": "",
        "Serial_Number": "SN-TEST-1"
    })
    assert not inv_ok
    print(f"✓ Machine validation properly rejected empty name: '{inv_msg}'.")

    # 2. Register Machine with BOTH Windows and Office keys
    m1_ok, m1_msg, m1_rec = machine_manager.add_machine({
        "Machine_Name": "Dell Precision 5680 Workstation",
        "Bill_Number": "2086",
        "Serial_Number": "SN-DELL-5680-WKS",
        "Customer_Location": "Engineering HQ / Lab 4",
        "Category": "Workstation",
        "Brand": "Dell",
        "Model_Number": "Precision 5680",
        "Purchase_Date": today.isoformat(),
        "Windows_Key": "W269N-WFGWX-YVC9B-4J6C9-T83GX",
        "Office_Key": "XQNVK-8JYDB-WJ9W3-YJ8YR-WFG99",
        "Notes": "64GB RAM, RTX 4080 GPU"
    })
    assert m1_ok, f"Failed to register machine: {m1_msg}"
    m1_id = m1_rec["Machine_ID"]
    assert m1_id.startswith("MAC-")
    assert m1_rec["Bill_Number"] == "2086", f"Expected manual Bill Number '2086', got {m1_rec.get('Bill_Number')}"
    assert m1_rec["Windows_Key"] == "W269N-WFGWX-YVC9B-4J6C9-T83GX"
    assert m1_rec["Office_Key"] == "XQNVK-8JYDB-WJ9W3-YJ8YR-WFG99"
    print(f"✓ Successfully registered machine {m1_id} with both Windows & Office keys.")

    # 3. Test Masking of license keys
    masked_win = mask_license_key(m1_rec["Windows_Key"])
    assert "T83GX" in masked_win
    assert "•••••-" in masked_win
    print(f"✓ Key masking verified: '{masked_win}'.")

    # 4. Duplicate serial number prevention
    dup_ok, dup_msg, _ = machine_manager.add_machine({
        "Machine_Name": "Another Machine",
        "Serial_Number": "SN-DELL-5680-WKS",
        "Customer_Location": "Branch B"
    })
    assert not dup_ok, "Duplicate hardware serial number must be rejected!"
    print(f"✓ Duplicate serial prevention verified: '{dup_msg}'.")

    # 5. Register Machine with Windows key ONLY
    m2_ok, m2_msg, m2_rec = machine_manager.add_machine({
        "Machine_Name": "Lenovo ThinkPad X1 Carbon",
        "Serial_Number": "SN-LENOVO-X1C",
        "Customer_Location": "CEO Office",
        "Category": "Laptop",
        "Windows_Key": "VK7JG-NPHTM-C97JM-9MPGT-3V66T",
        "Office_Key": ""
    })
    assert m2_ok
    assert m2_rec["Windows_Key"] != ""
    assert m2_rec["Office_Key"] == ""
    print(f"✓ Single key configuration verified (Windows only).")

    # 6. Register Machine with NO keys
    m3_ok, m3_msg, m3_rec = machine_manager.add_machine({
        "Machine_Name": "Ubuntu Server Pro",
        "Serial_Number": "SN-SRV-LINUX-01",
        "Customer_Location": "Server Room Rack 2",
        "Category": "Server",
        "Windows_Key": "",
        "Office_Key": ""
    })
    assert m3_ok
    assert m3_rec["Windows_Key"] == ""
    assert m3_rec["Office_Key"] == ""
    print(f"✓ Zero key configuration verified (Server without keys).")

    # 7. Update Machine license key independently
    up_m_ok, up_m_msg, up_m_rec = machine_manager.update_machine(m3_rec["Machine_ID"], {
        "Office_Key": "OFFICE-KEY-ADDED-LATER-99"
    })
    assert up_m_ok
    assert up_m_rec["Office_Key"] == "OFFICE-KEY-ADDED-LATER-99"
    print(f"✓ Independent license key editing verified.")

    # 8. Delete machine
    del_m_ok, del_m_msg = machine_manager.delete_machine(m2_rec["Machine_ID"])
    assert del_m_ok
    assert excel_db.get_machine_by_id(m2_rec["Machine_ID"]) is None
    print(f"✓ Machine deletion verified.")


def test_filtered_reports_export():
    print("\nTesting Date-Range Filtered Reports & Export (Excel & PDF)...")
    today = date.today()
    start_str = (today - timedelta(days=30)).isoformat()
    end_str = today.isoformat()

    # 1. Claims Analytics Summary with date range
    claims_sum = report_service.get_claims_analytics_summary(start_date=start_str, end_date=end_str)
    assert "total_claims" in claims_sum
    assert "overdue_count" in claims_sum
    print(f"✓ Filtered Claims Analytics: Total={claims_sum['total_claims']}, Overdue={claims_sum['overdue_count']}, Completed={claims_sum['completed_count']}.")

    # 2. Claims Excel Export with Date Range
    claims = claim_manager.get_all_claims_enriched(start_date=start_str, end_date=end_str)
    claims_excel = report_service.generate_claims_excel_report(claims, start_date=start_str, end_date=end_str)
    assert len(claims_excel) > 500
    import io, openpyxl
    claims_wb = openpyxl.load_workbook(io.BytesIO(claims_excel))
    claims_headers = [cell.value for cell in claims_wb.active[3]]
    assert "Issue" in claims_headers, f"Expected 'Issue' column in Claims Excel report headers: {claims_headers}"
    print(f"✓ Filtered Claims Excel report generated successfully ({len(claims_excel)} bytes, includes 'Issue' column).")

    # 3. Claims PDF Export with Date Range
    claims_pdf = report_service.generate_claims_pdf_report(claims, claims_sum, start_date=start_str, end_date=end_str)
    assert len(claims_pdf) > 500
    print(f"✓ Filtered Claims PDF audit report generated successfully ({len(claims_pdf)} bytes).")

    # 4. Machines Excel Export with Date Range
    machines = machine_manager.get_all_machines_enriched(start_date=start_str, end_date=end_str)
    mac_excel = report_service.generate_machines_excel_report(machines, start_date=start_str, end_date=end_str)
    assert len(mac_excel) > 500
    m_wb = openpyxl.load_workbook(io.BytesIO(mac_excel))
    m_headers = [c.value for c in m_wb.active[3]]
    assert "Bill Number" in m_headers, f"Expected 'Bill Number' header in Machines Excel report: {m_headers}"
    print(f"✓ Filtered Machines Excel report generated successfully ({len(mac_excel)} bytes, includes 'Bill Number').")

    # 5. Machines PDF Export with Date Range
    mac_pdf = report_service.generate_machines_pdf_report(machines, start_date=start_str, end_date=end_str)
    assert len(mac_pdf) > 500
    print(f"✓ Filtered Machines PDF report generated successfully ({len(mac_pdf)} bytes).")

    # 6. Sales Excel & PDF Exports with Date Range & User-wise Sales Profile Filter
    sales = sales_manager.get_all_sales_enriched(start_date=start_str, end_date=end_str, sales_person="Yohan")
    assert len(sales) == 1 and sales[0]["Sales_Person"] == "Yohan"
    sales_excel = report_service.generate_sales_excel_report(sales, start_date=start_str, end_date=end_str, sales_person="Yohan", include_sold_by=True)
    assert len(sales_excel) > 500
    s_wb = openpyxl.load_workbook(io.BytesIO(sales_excel))
    s_headers = [c.value for c in s_wb.active[3]]
    assert "Warranty Coverage" in s_headers and "Sold By" in s_headers, f"Expected 'Warranty Coverage' & 'Sold By' headers: {s_headers}"
    sales_excel_staff = report_service.generate_sales_excel_report(sales, start_date=start_str, end_date=end_str, include_sold_by=False)
    s_staff_headers = [c.value for c in openpyxl.load_workbook(io.BytesIO(sales_excel_staff)).active[3]]
    assert "Sold By" not in s_staff_headers, f"Non-admin Sales Excel must omit 'Sold By': {s_staff_headers}"
    print(f"✓ Filtered Sales Excel report generated successfully for Yohan ({len(sales_excel)} bytes, Sold By admin-only).")

    sales_pdf = report_service.generate_sales_pdf_report(sales, start_date=start_str, end_date=end_str, sales_person="Yohan", include_sold_by=True)
    sales_pdf_staff = report_service.generate_sales_pdf_report(sales, start_date=start_str, end_date=end_str, include_sold_by=False)
    assert len(sales_pdf) > 500 and len(sales_pdf_staff) > 500
    print(f"✓ Filtered Sales PDF report generated successfully for Yohan ({len(sales_pdf)} bytes, Sold By admin-only).")


def test_permissions_and_audit_recycle_bin():
    print("\nTesting Master Admin Permissions & Audit-Only Recycle Bin...")
    today = date.today()
    master_user = permission_manager.enrich_user_session({
        "email": "admin@equipguard.io",
        "display_name": "Master Admin",
        "profile_name": "Admin",
        "role": "Administrator"
    })
    assert master_user["is_master_admin"] is True
    assert permission_manager.has_permission(master_user, "claims", "delete") is True

    yohan_user = permission_manager.enrich_user_session({
        "email": "yohan@equipguard.io",
        "display_name": "Yohan",
        "profile_name": "Yohan",
        "role": "Sales Executive"
    })
    assert yohan_user["is_master_admin"] is False
    assert permission_manager.has_permission(yohan_user, "claims", "delete") is False

    # Non-master admin must not be able to edit permissions
    deny_ok, deny_msg, _ = permission_manager.save_user_permissions(
        {"User_Email": "test@equipguard.io", "Display_Name": "Test", "Role_Level": "Admin"},
        yohan_user
    )
    assert not deny_ok and "Master Admin" in deny_msg

    # Master Admin grants a second Admin account full CRUD (including delete) WITHOUT Master privileges
    ok_sub, msg_sub, _ = permission_manager.save_user_permissions({
        "User_Email": "admin2@equipguard.io",
        "Display_Name": "Kasun (Admin 2)",
        "Role_Level": "Admin",
        "Is_Active": True,
        "create_in_firebase": False,
        "permissions": config.DEFAULT_PERMISSION_PRESETS["Admin"]
    }, master_user)
    assert ok_sub, f"Failed to save Sub-Admin permissions: {msg_sub}"

    admin2 = permission_manager.enrich_user_session({"email": "admin2@equipguard.io", "display_name": "Wrong Fallback"})
    assert admin2["display_name"] == "Kasun (Admin 2)" and admin2["profile_name"] == "Kasun (Admin 2)"
    assert admin2["is_master_admin"] is False
    assert admin2["is_admin_role"] is True
    assert permission_manager.has_permission(admin2, "claims", "delete") is True
    assert permission_manager.has_permission(admin2, "sales", "delete") is True

    # Newly added Staff account logs in & makes a sale -> Sales_Person tracks their Display_Name in Excel
    ok_ram, _, _ = permission_manager.save_user_permissions({
        "User_Email": "raminthi@equipguard.io",
        "Display_Name": "Raminthi",
        "Role_Level": "Staff",
        "Is_Active": True,
        "permissions": config.DEFAULT_PERMISSION_PRESETS["Staff"]
    }, master_user)
    assert ok_ram
    ram_session = permission_manager.enrich_user_session({"email": "raminthi@equipguard.io", "display_name": "raminthi"})
    assert ram_session["profile_name"] == "Raminthi"
    ram_sale_ok, _, ram_sale = sales_manager.add_sale({
        "Bill_Number": "2099-RAM",
        "Customer_Name": "Raminthi Client",
        "Invoice_Date": today.isoformat(),
        "Sales_Person": ram_session["profile_name"],
        "items": [{"model_name": "Mouse", "quantity": 1, "price": 1200.00}]
    }, user_email="raminthi@equipguard.io")
    assert ram_sale_ok and ram_sale["Sales_Person"] == "Raminthi"
    excel_db.delete_sale("2099-RAM", deleted_by=master_user)

    # Master Admin can also configure granular staff permissions
    ok_custom, _, _ = permission_manager.save_user_permissions({
        "User_Email": "viewer@equipguard.io",
        "Display_Name": "Audit Viewer",
        "Role_Level": "Staff",
        "Is_Active": True,
        "permissions": {
            "claims": {"view": True, "add": False, "edit": False, "delete": False},
            "machines": {"view": True, "add": False, "edit": False, "delete": False},
            "sales": {"view": False, "add": False, "edit": False, "delete": False},
            "reports": {"view": True, "export": False}
        }
    }, master_user)
    assert ok_custom
    viewer = permission_manager.enrich_user_session({"email": "viewer@equipguard.io", "display_name": "Audit Viewer"})
    assert permission_manager.has_permission(viewer, "claims", "view") is True
    assert permission_manager.has_permission(viewer, "claims", "add") is False
    assert permission_manager.has_permission(viewer, "sales", "view") is False

    # Create & Delete records by Sub-Admin AND Master Admin -> Both must archive into Recycle_Bin!
    c_ok, _, _ = claim_manager.add_claim({
        "Claim_ID": "WC-AUDIT-01",
        "Customer_Name": "Recycle Test Client",
        "Customer_Contact": "0771234567",
        "Machine_Name": "Lenovo UPS 1200",
        "Serial_Number": "SN-BIN-01",
        "Claim_Date": today.isoformat(),
        "Issue": "Test audit delete"
    }, user_email=admin2["email"])
    assert c_ok
    del_c_ok, _ = claim_manager.delete_claim("WC-AUDIT-01", user_email=admin2["email"], deleted_by=admin2)
    assert del_c_ok

    s_ok, _, _ = sales_manager.add_sale({
        "Bill_Number": "9999",
        "Customer_Name": "Recycle Sale Buyer",
        "Invoice_Date": today.isoformat(),
        "items": [{"model_name": "Test Item", "serial_number": "SN-SALE-9999", "warranty_months": 12, "quantity": 1, "price": 5000}]
    }, user_email=master_user["email"])
    assert s_ok
    del_s_ok, _ = sales_manager.delete_sale("9999", user_email=master_user["email"], deleted_by=master_user)
    assert del_s_ok

    bin_entries = excel_db.get_recycle_bin()
    bin_by_id = {b["Record_ID"]: b for b in bin_entries}
    assert "WC-AUDIT-01" in bin_by_id and bin_by_id["WC-AUDIT-01"]["Deleted_By_Email"] == "admin2@equipguard.io"
    assert bin_by_id["WC-AUDIT-01"]["original_data"]["Customer_Name"] == "Recycle Test Client"
    assert "9999" in bin_by_id and bin_by_id["9999"]["Deleted_By_Email"] == "admin@equipguard.io"
    assert excel_db.get_claim_by_id("WC-AUDIT-01") is None
    assert excel_db.get_sale_by_bill("9999") is None
    print(f"✓ Verified permissions matrix and Audit-Only Recycle Bin tracking ({len(bin_entries)} archived deletions).")


def test_repair_management_and_14_day_sla():
    print("\nTesting Repair Management Module (Manual Job Number, 14-Day SLA, Export & Recycle Bin)...")
    today = date.today()
    master_user = permission_manager.enrich_user_session({
        "email": "admin@equipguard.io",
        "display_name": "Master Admin",
        "profile_name": "Admin",
        "role": "Administrator"
    })

    # 1. Reject empty manual Job_Number
    bad_ok, bad_msg, _ = repair_manager.add_repair({
        "Job_Number": "",
        "Customer_Name": "Repair Client",
        "Customer_Contact": "0771112233",
        "Machine_Name": "Dell Latitude 5540",
        "Serial_Number": "SN-REP-01",
        "Repair_Date": today.isoformat()
    })
    assert not bad_ok and "Job Number" in bad_msg, f"Expected Job Number error, got: {bad_msg}"

    # 2. Add repair job with manual Job Number, Bill Number & Issue
    ok, msg, rec = repair_manager.add_repair({
        "Job_Number": "JOB-2026-001",
        "Bill_Number": "2086",
        "Customer_Name": "Lanka Hardware",
        "Customer_Contact": "071 2223334",
        "Machine_Name": "Prolink 1200VA UPS",
        "Serial_Number": "UPS-9981",
        "Repair_Date": (today - timedelta(days=16)).isoformat(),
        "Issue": "No power on AC mains; suspected inverter board fault",
        "Remarks": "Checked battery fuses"
    }, user_email="admin@equipguard.io")
    assert ok, f"Failed to add repair job: {msg}"
    assert rec["Internal_Ref_ID"].startswith("REP-")

    # 3. Duplicate Job Number rejected
    dup_ok, dup_msg, _ = repair_manager.add_repair({
        "Job_Number": "JOB-2026-001",
        "Customer_Name": "Other",
        "Customer_Contact": "077",
        "Machine_Name": "PC",
        "Serial_Number": "SN-X",
        "Repair_Date": today.isoformat()
    })
    assert not dup_ok and "already exists" in dup_msg.lower()

    # 4. Enforce 2-condition completion rule & SLA overdue detection
    repairs = repair_manager.get_all_repairs_enriched(as_of_date=today)
    target = next(r for r in repairs if r["Job_Number"] == "JOB-2026-001")
    assert target["is_overdue"] is True and target["days_overdue"] == 2
    assert target["Issue"] == "No power on AC mains; suspected inverter board fault"

    fail_comp, fail_msg, _ = repair_manager.update_repair("JOB-2026-001", {
        "Courier_Complete": True,
        "Handover_Complete": False,
        "Repair_Status": "Complete"
    })
    assert not fail_comp, "Repair must NOT mark Complete without both Courier + Handover Complete!"

    ren_ok, ren_msg, ren_rec = repair_manager.update_repair("JOB-2026-001", {
        "Internal_Ref_ID": rec["Internal_Ref_ID"],
        "Original_Job_Number": "JOB-2026-001",
        "Job_Number": "JOB-2026-001A",
        "Courier_Tracking_ID": "DHL-REP-99",
        "Courier_Complete": True,
        "Handover_Complete": True,
        "Handover_Date": today.isoformat(),
        "Repair_Status": "Complete"
    })
    assert ren_ok, f"Failed to rename/complete repair: {ren_msg}"
    assert ren_rec["Job_Number"] == "JOB-2026-001A" and ren_rec["Repair_Status"] == "Complete"

    # 5. Excel & PDF export verification
    import openpyxl, io
    repairs_now = repair_manager.get_all_repairs_enriched(as_of_date=today)
    rep_sum = report_service.get_repairs_analytics_summary(repairs_list=repairs_now)
    rep_excel = report_service.generate_repairs_excel_report(repairs_now)
    r_wb = openpyxl.load_workbook(io.BytesIO(rep_excel))
    r_headers = [c.value for c in r_wb.active[3]]
    assert "Job Number" in r_headers and "Repair Status" in r_headers, f"Unexpected Repair headers: {r_headers}"
    rep_pdf = report_service.generate_repairs_pdf_report(repairs_now, rep_sum)
    assert len(rep_pdf) > 500

    # 6. Delete Repair archives to Recycle_Bin with Entity_Type == 'Repair'
    del_ok, del_msg = repair_manager.delete_repair("JOB-2026-001A", user_email=master_user["email"], deleted_by=master_user)
    assert del_ok, f"Failed to delete repair: {del_msg}"
    bin_by_id = {b["Record_ID"]: b for b in excel_db.get_recycle_bin()}
    assert "JOB-2026-001A" in bin_by_id and bin_by_id["JOB-2026-001A"]["Entity_Type"] == "Repair"
    assert excel_db.get_repair_by_id("JOB-2026-001A") is None
    print("✓ Repair Management CRUD, manual Job Number rename, 14-day SLA, Exports, and Recycle Bin archival passed.")


if __name__ == "__main__":
    print("=" * 70)
    print("EQUIPGUARD AUTOMATED SYSTEM AUDIT & INTEGRITY SUITE")
    print("=" * 70)

    try:
        test_database_initialization()
        test_warranty_calculation_and_deduplication()
        test_claim_management_and_14_day_sla()
        test_machine_and_license_management()
        test_sales_and_claim_integration()
        test_filtered_reports_export()
        test_permissions_and_audit_recycle_bin()
        test_repair_management_and_14_day_sla()
        test_activity_log_audit()
        test_authentication_service()
        print("\n" + "=" * 70)
        print("ALL TESTS PASSED! APPLICATION IS 100% OPERATIONAL AND COMPLIANT.")
        print("=" * 70)
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
