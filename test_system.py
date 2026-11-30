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
from machine_manager import machine_manager, mask_license_key
from firebase_auth import auth_service
from google_drive import drive_service


def test_database_initialization():
    print("Testing Cloud Excel Database initialization (Pure Cloud, Zero Local Files)...")
    wb = excel_db._create_empty_workbook_memory()
    assert wb is not None
    assert config.SHEET_DEVICES in wb.sheetnames
    assert config.SHEET_NOTIFICATIONS in wb.sheetnames
    assert config.SHEET_ACTIVITY_LOG in wb.sheetnames
    assert config.SHEET_SETTINGS in wb.sheetnames
    print("✓ Cloud schema initialized with all 4 required sheets.")

    # Initialize in-memory database buffer for subsequent test execution
    import io
    buf = io.BytesIO()
    wb.save(buf)
    excel_db._in_memory_bytes = buf.getvalue()
    excel_db._is_connected = True
    excel_db._init_done = True
    excel_db._drive_file_id = "test-mock-drive-file-id"
    drive_service.update_file_bytes = lambda fid, d: True

    # Verify zero seed devices (no fake data)
    devices = excel_db.get_devices()
    assert len(devices) == 0, f"Expected 0 seed devices, got {len(devices)}"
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


def test_device_crud_and_validation():
    print("\nTesting Device Manager CRUD & Validation...")
    today = date.today()

    # Add a valid new device
    new_data = {
        "Device_Name": "Surface Laptop Studio 2",
        "Category": "Laptop",
        "Brand": "Microsoft",
        "Model_Number": "SLS-2024",
        "Serial_Number": "SN-SURFACE-9988",
        "Assigned_User": "Rachel Green",
        "Department": "Operations",
        "Purchase_Date": (today - timedelta(days=10)).isoformat(),
        "Purchase_Price": 2399.00,
        "Supplier": "Microsoft Direct",
        "Warranty_Start_Date": today.isoformat(),
        "Warranty_End_Date": (today + timedelta(days=365)).isoformat(),
        "Notes": "Unit for operations coordinator."
    }
    success, msg, added = device_manager.add_device(new_data, "admin@equipguard.io")
    assert success, f"Failed to add device: {msg}"
    device_id = added["Device_ID"]
    print(f"✓ Successfully added device: {device_id} ({added['Device_Name']})")

    # Test duplicate serial rejection (must reject existing serial SN-SURFACE-9988)
    invalid_data = {
        "Device_Name": "Duplicate Tester",
        "Category": "Laptop",
        "Serial_Number": "SN-SURFACE-9988",
        "Warranty_Start_Date": today.isoformat(),
        "Warranty_End_Date": (today + timedelta(days=365)).isoformat()
    }
    valid, dup_msg = device_manager.validate_device_input(invalid_data)
    assert not valid, "Failed to reject duplicate serial number!"
    print(f"✓ Duplicate serial prevention passed: '{dup_msg}'")

    # Verify device exists in database
    retrieved = excel_db.get_device_by_id(device_id)
    assert retrieved is not None
    assert retrieved["Serial_Number"] == "SN-SURFACE-9988"
    print(f"✓ Verified device {device_id} retrieved correctly from Excel.")

    # Update device
    update_data = dict(retrieved)
    update_data["Department"] = "Finance"
    success_up, msg_up, updated = device_manager.update_device(device_id, update_data, "admin@equipguard.io")
    assert success_up, f"Failed to update device: {msg_up}"
    assert excel_db.get_device_by_id(device_id)["Department"] == "Finance"
    print(f"✓ Successfully updated device {device_id} department to Finance.")

    # Delete device
    success_del, msg_del = device_manager.delete_device(device_id, "admin@equipguard.io")
    assert success_del, f"Failed to delete device: {msg_del}"
    assert excel_db.get_device_by_id(device_id) is None
    print(f"✓ Successfully deleted device {device_id} and verified removal.")


def test_notifications_lifecycle():
    print("\nTesting Notification Manager Lifecycle...")
    count, notifs = notification_manager.run_check()
    print(f"✓ Warranty check completed. New notifications saved: {count}")

    unread = notification_manager.get_unread_count()
    print(f"✓ Total unread notifications: {unread}")

    if unread > 0:
        notif_list = notification_manager.get_notifications(unread_only=True)
        first_id = notif_list[0]["Notification_ID"]
        marked = notification_manager.mark_as_read(first_id)
        assert marked, f"Failed to mark notification {first_id} as read."
        print(f"✓ Marked individual notification {first_id} as read.")

    all_marked = notification_manager.mark_all_as_read()
    print(f"✓ Marked all remaining notifications as read (count: {all_marked}).")
    assert notification_manager.get_unread_count() == 0, "Expected 0 unread notifications after mark all."


def test_reports_excel_and_pdf():
    print("\nTesting Reports, Excel Export & PDF Generation (In-Memory, Zero Disk)...")
    devices = device_manager.get_all_devices_enriched()
    summary = report_service.get_analytics_summary()

    print(f"✓ Analytics summary: Total Devices={summary['total_devices']}, Active={summary['active_warranties']} ({summary['active_percentage']}%), Expiring Soon={summary['expiring_soon']}, Expired={summary['expired_warranties']}.")

    # Generate in-memory Excel Report
    excel_bytes = report_service.generate_excel_report(devices)
    assert len(excel_bytes) > 500, "Generated Excel report is empty or invalid!"
    print(f"✓ In-memory Excel report generated successfully ({len(excel_bytes)} bytes).")

    # Generate in-memory PDF Audit Report
    pdf_bytes = report_service.generate_pdf_report(devices, summary)
    assert len(pdf_bytes) > 500, "Generated PDF report is empty or invalid!"
    print(f"✓ In-memory PDF report generated successfully ({len(pdf_bytes)} bytes).")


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
    print("\nTesting Warranty Claim Management & 14-Day SLA Engine...")
    today = date.today()

    # 1. Validation test
    invalid_ok, inv_msg, _ = claim_manager.add_claim({
        "Customer_Name": "",
        "Customer_Contact": "test@example.com"
    })
    assert not invalid_ok, "Claim without customer name must be rejected!"
    print(f"✓ Empty customer name rejected: '{inv_msg}'.")

    # 2. Add normal claim (e.g. submitted today, deadline = today + 14d)
    claim1_data = {
        "Customer_Name": "Acme Industrial Corp",
        "Customer_Contact": "+1 555-0199",
        "Machine_Name": "ThinkPad P16 Gen 2",
        "Serial_Number": "SN-ACME-8899",
        "Claim_Date": today.isoformat(),
        "Courier_Details": "DHL Express Tracking #987654321",
        "Claim_Status": "Pending",
        "Remarks": "Display flickering issue under load"
    }
    c1_ok, c1_msg, c1_rec = claim_manager.add_claim(claim1_data)
    assert c1_ok, f"Failed to add claim: {c1_msg}"
    claim1_id = c1_rec["Claim_ID"]
    assert claim1_id.startswith("CLM-"), f"Expected CLM- ID, got {claim1_id}"
    print(f"✓ Successfully created claim {claim1_id} for Acme Industrial Corp.")

    # 3. Add Due Soon claim (submitted 12 days ago, 2 days remaining)
    claim_due_soon_date = (today - timedelta(days=12)).isoformat()
    c2_ok, c2_msg, c2_rec = claim_manager.add_claim({
        "Customer_Name": "Global Finance Ltd",
        "Customer_Contact": "support@globalfin.com",
        "Machine_Name": "Dell Latitude 5540",
        "Serial_Number": "SN-GLOB-1234",
        "Claim_Date": claim_due_soon_date,
        "Courier_Details": "FedEx Priority #12345678",
        "Claim_Status": "Processing",
        "Remarks": "Battery replacement pending parts delivery"
    })
    assert c2_ok
    claim2_id = c2_rec["Claim_ID"]

    # 4. Add Overdue claim (submitted 18 days ago, 4 days overdue, must be flagged is_overdue=True in RED)
    claim_overdue_date = (today - timedelta(days=18)).isoformat()
    c3_ok, c3_msg, c3_rec = claim_manager.add_claim({
        "Customer_Name": "Pinnacle Logistics",
        "Customer_Contact": "+1 555-8822",
        "Machine_Name": "HP EliteBook 840 G10",
        "Serial_Number": "SN-PINN-9900",
        "Claim_Date": claim_overdue_date,
        "Courier_Details": "UPS Ground #55667788",
        "Claim_Status": "Pending",
        "Remarks": "Motherboard diagnostics needed"
    })
    assert c3_ok
    claim3_id = c3_rec["Claim_ID"]

    # Verify SLA calculations on all enriched claims
    enriched_claims = claim_manager.get_all_claims_enriched()
    assert len(enriched_claims) >= 3

    # Check normal claim
    e1 = next(c for c in enriched_claims if c["Claim_ID"] == claim1_id)
    assert e1["days_remaining"] == 14
    assert not e1["is_overdue"]
    assert not e1["is_due_soon"]

    # Check due soon claim
    e2 = next(c for c in enriched_claims if c["Claim_ID"] == claim2_id)
    assert e2["days_remaining"] == 2
    assert e2["is_due_soon"]
    assert not e2["is_overdue"]
    print(f"✓ 14-day SLA due soon detection verified (Claim {claim2_id}: {e2['days_remaining']} days remaining).")

    # Check overdue claim (must exceed 14 days and be flagged in RED)
    e3 = next(c for c in enriched_claims if c["Claim_ID"] == claim3_id)
    assert e3["is_overdue"], "Claim > 14 days must be marked overdue!"
    assert e3["days_overdue"] == 4
    assert e3["badge_class"] == "badge-danger", f"Expected red badge class, got {e3['badge_class']}"
    print(f"✓ 14-day SLA overdue red highlight verified (Claim {claim3_id}: Overdue by {e3['days_overdue']} days).")

    # 5. Update claim status to Completed
    up_ok, up_msg, up_rec = claim_manager.update_claim(claim3_id, {
        "Claim_Status": "Completed",
        "Remarks": "Repaired and returned to customer via courier."
    })
    assert up_ok
    assert up_rec["Claim_Status"] == "Completed"
    assert up_rec["Completed_Date"] != ""
    
    # After completion, is_overdue must be False
    e3_updated = next(c for c in claim_manager.get_all_claims_enriched() if c["Claim_ID"] == claim3_id)
    assert not e3_updated["is_overdue"]
    print(f"✓ Claim resolution verified: Completed claim {claim3_id} successfully closed.")

    # 6. Delete claim
    del_ok, del_msg = claim_manager.delete_claim(claim1_id)
    assert del_ok
    assert excel_db.get_claim_by_id(claim1_id) is None
    print(f"✓ Claim deletion verified for {claim1_id}.")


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
    print(f"✓ Filtered Claims Excel report generated successfully ({len(claims_excel)} bytes).")

    # 3. Claims PDF Export with Date Range
    claims_pdf = report_service.generate_claims_pdf_report(claims, claims_sum, start_date=start_str, end_date=end_str)
    assert len(claims_pdf) > 500
    print(f"✓ Filtered Claims PDF audit report generated successfully ({len(claims_pdf)} bytes).")

    # 4. Machines Excel Export with Date Range
    machines = machine_manager.get_all_machines_enriched(start_date=start_str, end_date=end_str)
    mac_excel = report_service.generate_machines_excel_report(machines, start_date=start_str, end_date=end_str)
    assert len(mac_excel) > 500
    print(f"✓ Filtered Machines Excel report generated successfully ({len(mac_excel)} bytes).")

    # 5. Machines PDF Export with Date Range
    mac_pdf = report_service.generate_machines_pdf_report(machines, start_date=start_str, end_date=end_str)
    assert len(mac_pdf) > 500
    print(f"✓ Filtered Machines PDF report generated successfully ({len(mac_pdf)} bytes).")


if __name__ == "__main__":
    print("=" * 70)
    print("EQUIPGUARD AUTOMATED SYSTEM AUDIT & INTEGRITY SUITE")
    print("=" * 70)

    try:
        test_database_initialization()
        test_warranty_calculation_and_deduplication()
        test_device_crud_and_validation()
        test_claim_management_and_14_day_sla()
        test_machine_and_license_management()
        test_filtered_reports_export()
        test_notifications_lifecycle()
        test_reports_excel_and_pdf()
        test_authentication_service()
        print("\n" + "=" * 70)
        print("ALL TESTS PASSED! APPLICATION IS 100% OPERATIONAL AND COMPLIANT.")
        print("=" * 70)
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
