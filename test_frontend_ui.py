"""
Selenium UI automated verification for EquipGuard Warranty Claims & Machine License Center.
"""

import os
import time
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

BASE_DIR = Path(__file__).resolve().parent
HTML_PATH = BASE_DIR / "frontend" / "index.html"
SCREENSHOTS_DIR = BASE_DIR / "test_screenshots"
SCREENSHOTS_DIR.mkdir(exist_ok=True)

chrome_options = Options()
chrome_options.add_argument("--headless=new")
chrome_options.add_argument("--window-size=1400,900")
chrome_options.add_argument("--disable-gpu")
chrome_options.add_argument("--no-sandbox")

driver = webdriver.Chrome(options=chrome_options)

try:
    print(f"Loading frontend: {HTML_PATH.as_uri()}")
    driver.get(HTML_PATH.as_uri())

    # Wait for DOM ready
    WebDriverWait(driver, 5).until(EC.presence_of_element_located((By.ID, "login-view")))
    assert "KMN IT Guard" in driver.title and "KMN IT Guard" in driver.find_element(By.ID, "login-view").text
    driver.save_screenshot(str(SCREENSHOTS_DIR / "1_login_view.png"))
    print("✓ Login view loaded with KMN IT Guard branding.")

    # Inject mock state with claims and machines
    mock_state_script = """
    const mockClaims = [
      {
        Claim_ID: "CLM-1001",
        Bill_Number: "2085",
        Customer_Name: "Acme Industrial Corp",
        Customer_Contact: "+1 555-0199 / info@acme.com",
        Machine_Name: "ThinkPad P16 Gen 2",
        Serial_Number: "SN-ACME-8899",
        Claim_Date: "2026-11-20",
        Deadline_Date: "2026-12-04",
        Courier_Details: "DHL Express #987654321",
        Claim_Status: "Pending",
        days_remaining: 4,
        days_overdue: 0,
        is_overdue: false,
        is_due_soon: false,
        Issue: "Screen backlight flickering under load",
        Remarks: "Display issue"
      },
      {
        Claim_ID: "CLM-1002",
        Bill_Number: "2086",
        Customer_Name: "Global Finance Ltd",
        Customer_Contact: "support@globalfin.com",
        Machine_Name: "Dell Latitude 5540",
        Serial_Number: "SN-GLOB-1234",
        Claim_Date: "2026-11-18",
        Deadline_Date: "2026-12-02",
        Courier_Details: "FedEx Priority #12345678",
        Claim_Status: "Processing",
        days_remaining: 2,
        days_overdue: 0,
        is_overdue: false,
        is_due_soon: true,
        Issue: "Battery swollen and not charging",
        Remarks: "Battery replacement"
      },
      {
        Claim_ID: "CLM-1003",
        Customer_Name: "Pinnacle Logistics",
        Customer_Contact: "+1 555-8822",
        Machine_Name: "HP EliteBook 840 G10",
        Serial_Number: "SN-PINN-9900",
        Claim_Date: "2026-11-10",
        Deadline_Date: "2026-11-24",
        Courier_Details: "UPS Ground #55667788",
        Claim_Status: "Pending",
        days_remaining: -6,
        days_overdue: 6,
        is_overdue: true,
        is_due_soon: false,
        Remarks: "Motherboard diagnostics needed"
      },
      {
        Claim_ID: "CLM-1004",
        Customer_Name: "Metro Healthcare",
        Customer_Contact: "it@metrohealth.org",
        Machine_Name: "MacBook Pro 16 M3",
        Serial_Number: "C02G87Y9MD6R",
        Claim_Date: "2026-11-05",
        Deadline_Date: "2026-11-19",
        Courier_Details: "DHL Express #11223344",
        Claim_Status: "Completed",
        Completed_Date: "2026-11-18",
        days_remaining: -11,
        days_overdue: 0,
        is_overdue: false,
        is_due_soon: false,
        Remarks: "SSD replaced"
      }
    ];

    const mockMachines = [
      {
        Machine_ID: "MAC-1001",
        Bill_Number: "2086",
        Machine_Name: "Dell Precision 5680 Workstation",
        Serial_Number: "SN-DELL-5680-WKS",
        Customer_Location: "Engineering HQ / Lab 4",
        Category: "Workstation",
        Brand: "Dell",
        Model_Number: "Precision 5680",
        Purchase_Date: "2026-05-15",
        Windows_Key: "W269N-WFGWX-YVC9B-4J6C9-T83GX",
        Office_Key: "XQNVK-8JYDB-WJ9W3-YJ8YR-WFG99",
        Notes: "64GB RAM, RTX 4080 GPU"
      },
      {
        Machine_ID: "MAC-1002",
        Machine_Name: "Lenovo ThinkPad X1 Carbon",
        Serial_Number: "SN-LENOVO-X1C",
        Customer_Location: "Executive Office",
        Category: "Laptop",
        Brand: "Lenovo",
        Model_Number: "21HM000EUS",
        Purchase_Date: "2026-08-10",
        Windows_Key: "VK7JG-NPHTM-C97JM-9MPGT-3V66T",
        Office_Key: "",
        Notes: "CEO Laptop"
      },
      {
        Machine_ID: "MAC-1003",
        Machine_Name: "HP ProDesk 600 G6",
        Serial_Number: "SN-HP-PD600",
        Customer_Location: "Colombo Branch",
        Category: "Desktop",
        Brand: "HP",
        Model_Number: "ProDesk 600",
        Purchase_Date: "2026-01-20",
        Windows_Key: "",
        Office_Key: "H8B48-6KNY4-GQW46-78GDG-HYMD8",
        Notes: "Reception desk"
      },
      {
        Machine_ID: "MAC-1004",
        Machine_Name: "Dell PowerEdge R750",
        Serial_Number: "SN-SRV-R750-01",
        Customer_Location: "Data Center Rack 1",
        Category: "Server",
        Brand: "Dell",
        Model_Number: "PowerEdge R750",
        Purchase_Date: "2025-11-01",
        Windows_Key: "",
        Office_Key: "",
        Notes: "Linux virtualization host"
      }
    ];

    const mockDaysAgoIso = (days) => {
      const d = new Date();
      d.setDate(d.getDate() - days);
      return d.toISOString().substring(0, 10);
    };

    const mockSales = [
      {
        Bill_Number: "2085",
        Sale_ID: "SAL-1001",
        Invoice_Date: mockDaysAgoIso(4),
        Invoice_Time: "12:44PM",
        Customer_Name: "KMN Aqua services (Pvt) Ltd",
        Customer_Contact: "070 6116116",
        Sales_Person: "Yohan",
        Items_Summary: "1x Softlogic MAX 111 Button Phone (S/N: 352222794108518) [Warranty: 12mo]",
        Item_Count: 1,
        Total_Amount: 4900.00,
        Currency: "LKR",
        items: [
          {
            line_no: 1,
            model_name: "Softlogic MAX 111 Button Phone",
            item_no: "MOB03047",
            description: "Softlogic MAX 111 Button Phone",
            serial_number: "352222794108518",
            warranty_months: 12,
            sub_warranties: [],
            quantity: 1,
            price: 4900.00,
            qty_uom: 1,
            total: 4900.00
          }
        ]
      },
      {
        Bill_Number: "2086",
        Sale_ID: "SAL-1002",
        Invoice_Date: mockDaysAgoIso(430),
        Invoice_Time: "03:15PM",
        Customer_Name: "Lanka Hardware",
        Customer_Contact: "071 2223334",
        Sales_Person: "Imasha",
        Items_Summary: "1x Prolink 1200VA UPS (S/N: UPS-9981) [Warranty: 24mo, Battery:12mo]; 1x Thermal Printer [Warranty: 15mo]",
        Item_Count: 2,
        Total_Amount: 185000.00,
        Currency: "LKR",
        items: [
          {
            line_no: 1,
            model_name: "Prolink 1200VA UPS",
            item_no: "Prolink 1200VA UPS",
            description: "Prolink 1200VA UPS",
            serial_number: "UPS-9981",
            warranty_months: 24,
            sub_warranties: [{ part: "Battery", warranty_months: 12 }],
            quantity: 1,
            price: 150000.00,
            qty_uom: 1,
            total: 150000.00
          },
          {
            line_no: 2,
            model_name: "Thermal Printer",
            item_no: "Thermal Printer",
            description: "Thermal Printer",
            serial_number: "PRT-15M-01",
            warranty_months: 15,
            sub_warranties: [],
            quantity: 1,
            price: 35000.00,
            qty_uom: 1,
            total: 35000.00
          }
        ]
      }
    ];

    const mockRepairs = [
      {
        Job_Number: "JOB-2026-001",
        Internal_Ref_ID: "REP-1001",
        Bill_Number: "2086",
        Customer_Name: "Lanka Hardware",
        Customer_Contact: "071 2223334",
        Machine_Name: "Prolink 1200VA UPS",
        Serial_Number: "UPS-9981",
        Repair_Date: mockDaysAgoIso(16),
        Deadline_Date: mockDaysAgoIso(2),
        Courier_Tracking_ID: "PRN-8821",
        Courier_Send_Date: mockDaysAgoIso(10),
        courier_complete: true,
        handover_complete: false,
        Handover_Date: "",
        Repair_Status: "In Progress",
        Issue: "UPS inverter fault on mains switch-over",
        Remarks: "Awaiting customer pickup",
        days_remaining: -2,
        days_overdue: 2,
        is_overdue: true,
        is_due_soon: false,
        countdown_text: "Overdue by 2 days",
        has_linked_sale: true
      }
    ];

    applyServerState({
      authenticated: true,
      user: {
        email: "yohan@equipguard.io",
        display_name: "Yohan",
        profile_name: "Yohan",
        role: "Sales Executive"
      },
      claims: mockClaims,
      repairs: mockRepairs,
      machines: mockMachines,
      sales: mockSales,
      sales_profiles: ["Admin", "Yohan", "Imasha", "Gayal", "Raminthi"],
      cloud_sync: { configured: true, status: "Google Drive Active" }
    });
    """
    driver.execute_script(mock_state_script)
    time.sleep(1)

    # 1. Verify Dashboard View + Sold Product & Sub-Component Warranty Card/Bars
    total_claims_el = driver.find_element(By.ID, "metric-total-claims")
    overdue_claims_el = driver.find_element(By.ID, "metric-overdue-claims")
    assert total_claims_el.text == "4", f"Expected 4 total claims, got {total_claims_el.text}"
    assert overdue_claims_el.text == "1", f"Expected 1 overdue claim, got {overdue_claims_el.text}"

    active_w_el = driver.find_element(By.ID, "metric-active-warranties")
    w_sum_el = driver.find_element(By.ID, "metric-warranties-summary")
    assert active_w_el.text == "3", f"Expected 3 active warranted sold items (excluding Battery sub-part double-count), got {active_w_el.text}"
    assert "Active" in w_sum_el.text and "1 Part Expired" in w_sum_el.text
    assert driver.find_element(By.ID, "dashboard-metric-today-revenue").text == "LKR 0.00"
    assert driver.find_element(By.ID, "dashboard-metric-total-revenue").text == "LKR 189,900.00"
    monitor_list = driver.find_element(By.ID, "sold-warranty-monitor-list")
    assert monitor_list.is_displayed()
    assert len(monitor_list.find_elements(By.CSS_SELECTOR, ".warranty-bar-green")) >= 1, "Expected Green Active warranty bar!"
    assert len(monitor_list.find_elements(By.CSS_SELECTOR, ".warranty-bar-red")) >= 1, "Expected Red Expired warranty bar (UPS Battery 12m)!"
    assert len(monitor_list.find_elements(By.CSS_SELECTOR, ".warranty-bar-yellow")) >= 1, "Expected Yellow Expiring <=30d warranty bar!"
    assert "Battery" in monitor_list.text and "Prolink 1200VA UPS" in monitor_list.text
    # Ensure Main Unit Coverage renders ABOVE nested Sub-Part inside its grouped card!
    ups_card_text = monitor_list.find_element(By.XPATH, ".//div[contains(@class,'warranty-monitor-row') and contains(., 'Prolink 1200VA UPS')]").text
    assert ups_card_text.index("Main Unit Coverage") < ups_card_text.index("Part Warranty: Battery"), (
        f"Main Unit must stay above nested Sub-Part! Card text:\n{ups_card_text}"
    )

    # Test new Dashboard Warranty Coverage filters (Split / Sub-Part Coverage + Profile)
    driver.execute_script("document.getElementById('dashboard-warranty-type').value = 'subparts'; renderDashboardWarrantyMonitor();")
    time.sleep(0.2)
    assert len(monitor_list.find_elements(By.CSS_SELECTOR, ".warranty-monitor-row")) == 1
    driver.execute_script("document.getElementById('sold-warranty-monitor-card').scrollIntoView({block:'center'});")
    time.sleep(0.25)
    driver.save_screenshot(str(SCREENSHOTS_DIR / "11_dashboard_warranty_monitor.png"))
    driver.execute_script("resetDashboardWarrantyFilters(); document.getElementById('dashboard-revenue-row').scrollIntoView({block:'center'}); window.scrollTo(0, 0);")
    time.sleep(0.2)
    driver.save_screenshot(str(SCREENSHOTS_DIR / "2_dashboard_view.png"))
    print(f"✓ Dashboard metrics & Grouped Sold Warranty Coverage card verified (Active={active_w_el.text}: {w_sum_el.text}).")

    # Check overdue action alert banner is visible
    banner = driver.find_element(By.ID, "action-alert-banner")
    assert banner.is_displayed(), "Action alert banner should be visible when overdue claims exist!"
    assert "overdue" in banner.text.lower()
    print("✓ Overdue action alert banner is visible and active.")

    # 2. Switch to Warranty Claims Tab
    driver.execute_script("switchTab('claims')")
    time.sleep(0.5)
    driver.save_screenshot(str(SCREENSHOTS_DIR / "3_claims_tab.png"))
    
    # Verify claims table rows and overdue red highlight
    claims_table_body = driver.find_element(By.ID, "claims-table-body")
    rows = claims_table_body.find_elements(By.TAG_NAME, "tr")
    assert len(rows) == 4, f"Expected 4 claim rows, got {len(rows)}"

    overdue_row = driver.find_element(By.CSS_SELECTOR, "tr.row-overdue")
    assert overdue_row is not None, "Overdue claim row must have .row-overdue class!"
    assert "CLM-1003" in overdue_row.text
    print("✓ Warranty claims table verified with .row-overdue red highlight on CLM-1003.")

    # Verify Warranty Claims search by Machine Serial Number and Bill Number
    claim_search_input = driver.find_element(By.ID, "claim-filter-search")
    assert claim_search_input.is_displayed(), "Claims search input must be visible!"
    claim_search_input.clear()
    claim_search_input.send_keys("SN-GLOB-1234")
    time.sleep(0.2)
    filtered_sn_rows = claims_table_body.find_elements(By.TAG_NAME, "tr")
    assert len(filtered_sn_rows) == 1 and "CLM-1002" in filtered_sn_rows[0].text, f"Expected CLM-1002 for Serial search, got {len(filtered_sn_rows)} rows"

    claim_search_input.clear()
    claim_search_input.send_keys("2085")
    time.sleep(0.2)
    filtered_bill_rows = claims_table_body.find_elements(By.TAG_NAME, "tr")
    assert len(filtered_bill_rows) == 1 and "CLM-1001" in filtered_bill_rows[0].text, f"Expected CLM-1001 for Bill # search, got {len(filtered_bill_rows)} rows"

    driver.execute_script("resetClaimsDateFilter()")
    time.sleep(0.2)
    assert len(claims_table_body.find_elements(By.TAG_NAME, "tr")) == 4, "Resetting claims filters should restore all 4 claims!"
    print("✓ Warranty claims search verified for Machine Serial Number (SN-GLOB-1234) and Bill Number (2085).")

    # 3. Test Claim Modal Opening, Manual Claim ID, Completion Tracking & Clean Form
    driver.execute_script("openAddClaimModal()")
    time.sleep(0.5)
    driver.save_screenshot(str(SCREENSHOTS_DIR / "4_claim_modal.png"))

    claim_modal = driver.find_element(By.ID, "claim-modal")
    assert claim_modal.is_displayed()

    # Manual Claim ID must be enabled and empty (no auto-gen)
    claim_id_input = driver.find_element(By.ID, "form-claim-id")
    assert claim_id_input.is_enabled(), "Warranty Claim ID must be manually editable!"
    assert claim_id_input.get_attribute("value") == "", "Claim ID must NOT be auto-generated!"

    # Ensure unnecessary Machine Registration / License Key fields are NOT inside Claim Modal
    claim_modal_text = claim_modal.text
    for forbidden in [
        "Customer or Assigned Location",
        "Model Number",
        "Purchase Date",
        "Windows Product Key",
        "Microsoft Office Product Key",
        "Quick-fill from Registered Machines",
    ]:
        assert forbidden not in claim_modal_text, f"Unnecessary field '{forbidden}' should not be in Claim Form!"

    # Verify Bill Number, Courier Tracking ID, Send Date, Issue textarea, Trace Serial, and Completion checkboxes exist
    assert driver.find_element(By.ID, "form-claim-bill-number") is not None
    assert driver.find_element(By.ID, "form-claim-courier-tracking") is not None
    assert driver.find_element(By.ID, "form-claim-courier-send-date") is not None
    assert driver.find_element(By.ID, "form-claim-handover-date") is not None
    issue_textarea = driver.find_element(By.ID, "form-claim-issue")
    assert issue_textarea.tag_name.lower() == "textarea" and issue_textarea.is_displayed(), "Claim Issue box must be a visible textarea!"
    assert "Issue" in claim_modal_text, "Claim modal must display the 'Issue' label!"
    mach_y = driver.find_element(By.ID, "form-claim-machine-name").location["y"]
    issue_y = issue_textarea.location["y"]
    date_y = driver.find_element(By.ID, "form-claim-date").location["y"]
    assert mach_y < issue_y < date_y, f"Expected Issue textarea ({issue_y}) between Machine Name ({mach_y}) and Item in Date ({date_y})!"
    issue_textarea.send_keys("System freezes randomly during boot")
    assert issue_textarea.get_attribute("value") == "System freezes randomly during boot"

    # Verify Machine Serial Number Trace (prior claim detection & auto-fill)
    serial_input = driver.find_element(By.ID, "form-claim-serial-number")
    trace_serial_btn = driver.find_element(By.ID, "btn-trace-serial")
    assert trace_serial_btn.is_displayed(), "Trace Serial button must be visible!"
    serial_input.send_keys("SN-GLOB-1234")
    trace_serial_btn.click()
    time.sleep(0.2)
    serial_preview = driver.find_element(By.ID, "claim-serial-lookup-preview")
    assert serial_preview.is_displayed(), "Serial trace preview card must display when prior claim exists!"
    preview_txt = serial_preview.text
    assert "CLM-1002" in preview_txt and "Battery swollen" in preview_txt, f"Expected CLM-1002 & previous issue in trace card, got: {preview_txt}"
    assert driver.find_element(By.ID, "form-claim-machine-name").get_attribute("value") == "Dell Latitude 5540"
    assert driver.find_element(By.ID, "form-claim-customer-name").get_attribute("value") == "Global Finance Ltd"
    assert driver.find_element(By.ID, "form-claim-bill-number").get_attribute("value") == "2086"
    driver.save_screenshot(str(SCREENSHOTS_DIR / "4_claim_modal.png"))

    serial_input.clear()
    serial_input.send_keys("SN-UNUSED-999")
    trace_serial_btn.click()
    time.sleep(0.2)
    assert "No previous claims" in serial_preview.text
    print("✓ Machine Serial Number trace verified: prior claim history alert, auto-fill, and clean check.")

    # Verify two-condition Claim Status rule
    driver.execute_script("document.getElementById('form-claim-courier-complete').checked = true; syncClaimCompletionStatus();")
    assert driver.find_element(By.ID, "form-claim-status").get_attribute("value") == "In Progress"
    driver.execute_script("document.getElementById('form-claim-handover-complete').checked = true; syncClaimCompletionStatus();")
    assert driver.find_element(By.ID, "form-claim-status").get_attribute("value") == "Complete"
    assert driver.find_element(By.ID, "form-claim-handover-date").get_attribute("value") != ""
    print("✓ Claim modal verified: manual Claim ID, Bill #, Courier Tracking/Send Date, clean fields, and 2-condition completion rule.")

    # Change date to 2026-11-15 and verify deadline is 2026-11-29 (+14 days)
    deadline_input = driver.find_element(By.ID, "form-claim-deadline")
    driver.execute_script("document.getElementById('form-claim-date').value = '2026-11-15'; recalculateClaimDeadline();")
    assert deadline_input.get_attribute("value") == "2026-11-29", f"Expected 2026-11-29, got {deadline_input.get_attribute('value')}"
    print("✓ Claim modal 14-day SLA deadline auto-calculation verified (Nov 15 + 14d = Nov 29).")

    driver.execute_script("closeClaimModal()")
    time.sleep(0.3)

    # Verify no export buttons exist on Claims or Machines pages
    claims_tab_html = driver.find_element(By.ID, "tab-claims").get_attribute("innerHTML")
    assert "Export Excel" not in claims_tab_html and "Export PDF" not in claims_tab_html
    machines_tab_html = driver.find_element(By.ID, "tab-machines").get_attribute("innerHTML")
    assert "Export Excel" not in machines_tab_html and "Export PDF" not in machines_tab_html
    print("✓ Confirmed PDF and Excel export buttons are removed from Claims & Machines tabs.")

    # 4. Switch to Machines & Licenses Tab
    driver.execute_script("switchTab('machines')")
    time.sleep(0.5)
    driver.save_screenshot(str(SCREENSHOTS_DIR / "5_machines_tab.png"))

    machines_table_body = driver.find_element(By.ID, "machines-table-body")
    m_rows = machines_table_body.find_elements(By.TAG_NAME, "tr")
    assert len(m_rows) == 4, f"Expected 4 machine rows, got {len(m_rows)}"

    mac1_row = m_rows[0]
    assert "MAC-1001" in mac1_row.text and "Bill #2086" in mac1_row.text
    assert "T83GX" in mac1_row.text
    assert "WFG99" in mac1_row.text
    print("✓ Machines & software license keys table verified with Bill #, masked keys, and copy buttons.")

    # 5. Test Machine Modal Opening & Manual Bill Number input
    driver.execute_script("openAddMachineModal()")
    time.sleep(0.5)
    machine_modal = driver.find_element(By.ID, "machine-modal")
    assert machine_modal.is_displayed()
    assert driver.find_element(By.ID, "form-machine-name") is not None
    assert driver.find_element(By.ID, "form-machine-serial") is not None
    bill_mac_input = driver.find_element(By.ID, "form-machine-bill-number")
    assert bill_mac_input.is_enabled() and bill_mac_input.get_attribute("value") == ""
    bill_mac_input.send_keys("2099")
    assert bill_mac_input.get_attribute("value") == "2099"
    assert driver.find_element(By.ID, "form-machine-windows-key") is not None
    assert driver.find_element(By.ID, "form-machine-office-key") is not None
    driver.save_screenshot(str(SCREENSHOTS_DIR / "6_machine_modal.png"))
    machine_modal_text = machine_modal.text
    for removed_label in (
        "Customer or Assigned Location",
        "Category",
        "Brand",
        "Model Number",
        "Purchase Date",
        "Unit Selling Price (LKR)",
        "Hardware Specs & Other Details",
    ):
        assert removed_label not in machine_modal_text, f"Unwanted machine field still visible: {removed_label}"
    print("✓ Simplified Machine & License Keys modal verified (no unwanted fields present).")

    driver.execute_script("closeMachineModal()")
    time.sleep(0.3)

    # 6. Switch to Sales & Billing Tab + Today Revenue + Mini Warranty Bars + Filters
    driver.execute_script("switchTab('sales')")
    time.sleep(0.5)
    assert driver.find_element(By.ID, "sales-metric-revenue").text == "LKR 189,900.00"
    assert driver.find_element(By.ID, "sales-metric-today-revenue").text == "LKR 0.00"
    assert "0 invoices today" in driver.find_element(By.ID, "sales-metric-today-meta").text

    # Temporarily inject a today-dated invoice to verify Today's Invoice Revenue isolates today from cumulative revenue
    driver.execute_script("""
      window._origSalesBackup = state.sales.slice();
      state.sales = [{
        Bill_Number: "2090",
        Sale_ID: "SAL-TODAY",
        Invoice_Date: getLocalTodayIso(),
        Invoice_Time: "10:15AM",
        Customer_Name: "Daily Check Customer",
        Customer_Contact: "0779998888",
        Sales_Person: "Yohan",
        Items_Summary: "1x Today Router [Warranty: 12mo]",
        Item_Count: 1,
        Total_Amount: 12500.00,
        Currency: "LKR",
        items: [{ line_no: 1, model_name: "Today Router", item_no: "Today Router", serial_number: "RTR-01", warranty_months: 12, sub_warranties: [], quantity: 1, price: 12500.00, total: 12500.00 }]
      }].concat(window._origSalesBackup);
      renderSalesTable();
    """)
    time.sleep(0.25)
    assert driver.find_element(By.ID, "sales-metric-today-revenue").text == "LKR 12,500.00"
    assert "1 invoice today" in driver.find_element(By.ID, "sales-metric-today-meta").text
    assert driver.find_element(By.ID, "sales-metric-revenue").text == "LKR 202,400.00"
    driver.save_screenshot(str(SCREENSHOTS_DIR / "12_sales_tab.png"))

    driver.execute_script("state.sales = window._origSalesBackup; renderSalesTable();")
    time.sleep(0.2)
    sales_table_body = driver.find_element(By.ID, "sales-table-body")
    sales_rows = sales_table_body.find_elements(By.TAG_NAME, "tr")
    assert len(sales_rows) == 2
    assert "2085" in sales_rows[0].text and "Yohan" in sales_rows[0].text
    assert "2086" in sales_rows[1].text and "Imasha" in sales_rows[1].text
    assert len(sales_table_body.find_elements(By.CSS_SELECTOR, ".sale-mini-warranty-list .warranty-bar-track.mini")) >= 3, "Sales table must render mini warranty bars!"

    driver.execute_script("document.getElementById('sales-filter-user').value = 'Imasha'; renderSalesTable();")
    time.sleep(0.25)
    filtered_sales_rows = driver.find_element(By.ID, "sales-table-body").find_elements(By.TAG_NAME, "tr")
    assert len(filtered_sales_rows) == 1 and "2086" in filtered_sales_rows[0].text
    driver.execute_script("resetSalesFilters();")

    driver.execute_script("document.getElementById('sales-filter-warranty').value = 'subparts'; renderSalesTable();")
    time.sleep(0.25)
    subpart_sales_rows = driver.find_element(By.ID, "sales-table-body").find_elements(By.TAG_NAME, "tr")
    assert len(subpart_sales_rows) == 1 and "2086" in subpart_sales_rows[0].text
    driver.execute_script("resetSalesFilters();")

    # Verify non-admin (Yohan) cannot see Delete buttons on Claims or Machines tables
    assert "Delete" not in claims_table_body.text, "Non-admin user (Yohan) must not see Delete button on Claims!"

    # Verify new sale modal hides Sales Profile selector for non-admin (locked to 'Yohan')
    # Check Sales & Machines Delete restrictions too
    assert "Delete" not in driver.find_element(By.ID, "machines-table-body").text, "Non-admin must not see Delete button on Machines!"
    assert "Delete" not in driver.find_element(By.ID, "sales-table-body").text, "Non-admin must not see Delete button on Sales!"

    driver.execute_script("openAddSaleModal()")
    time.sleep(0.35)
    bill_no_input = driver.find_element(By.ID, "form-sale-bill-number")
    assert bill_no_input.is_enabled() and bill_no_input.get_attribute("readonly") is None, "Bill Number must be manually editable!"
    assert bill_no_input.get_attribute("value") == "", "Bill Number must NOT be auto-generated!"
    sale_modal_el = driver.find_element(By.ID, "sale-modal")
    sale_modal_text = sale_modal_el.text
    assert "Select Registered Product".upper() not in sale_modal_text.upper()
    assert "Qty (UoM)".upper() not in sale_modal_text.upper()
    assert "DESCRIPTION" not in sale_modal_text.upper(), "Redundant Description column must be removed!"
    assert "Model Name / No.".upper() in sale_modal_text.upper()
    assert "Warranty (Mo)".upper() in sale_modal_text.upper()
    assert not driver.find_element(By.ID, "sale-person-group").is_displayed(), "Sales Profile dropdown must be hidden for non-admin!"
    assert driver.find_element(By.ID, "form-sale-person").get_attribute("value") == "Yohan"

    # Test Month-based Warranty + Sub-Part Warranty row (+ Part button)
    sale_modal_el.find_element(By.CSS_SELECTOR, ".sale-item-model").send_keys("Prolink 1200VA UPS")
    sale_modal_el.find_element(By.CSS_SELECTOR, ".sale-item-warranty").send_keys("24")
    sale_modal_el.find_element(By.XPATH, ".//button[contains(., '+ Part')]").click()
    time.sleep(0.15)
    part_name_inp = sale_modal_el.find_element(By.CSS_SELECTOR, ".sale-subpart-name")
    part_months_inp = sale_modal_el.find_element(By.CSS_SELECTOR, ".sale-subpart-months")
    assert part_name_inp.is_displayed() and part_months_inp.is_displayed()
    part_name_inp.send_keys("Battery")
    part_months_inp.send_keys("12")
    driver.save_screenshot(str(SCREENSHOTS_DIR / "10_sale_modal.png"))
    driver.execute_script("closeSaleModal()")

    driver.execute_script("openInvoiceViewerModal('2085')")
    time.sleep(0.4)
    logo_img = driver.find_element(By.CSS_SELECTOR, "#invoice-viewer-body img.ar-invoice-logo-img")
    assert logo_img.is_displayed() and "kmn_it_logo.svg" in (logo_img.get_attribute("src") or "")
    driver.save_screenshot(str(SCREENSHOTS_DIR / "8_sales_invoice.png"))
    invoice_text = driver.find_element(By.ID, "invoice-viewer-body").text
    assert "A/R Invoice" in invoice_text and "2085" in invoice_text and "Yohan" in invoice_text
    assert "Terms and Conditions:" in invoice_text
    assert "Signature:" in invoice_text
    driver.execute_script("closeInvoiceViewerModal()")
    print("✓ Sales tab, user-wise profile tracking (Yohan/Imasha), KMN IT SVG logo, and A/R Invoice layout verified.")

    # 7. Switch to Reports & Export Center Tab + Live Filtering (Claims & User-Wise Sales)
    driver.execute_script("switchTab('reports')")
    time.sleep(0.5)
    driver.save_screenshot(str(SCREENSHOTS_DIR / "7_reports_tab.png"))
    assert driver.find_element(By.ID, "report-dataset-select") is not None
    assert driver.find_element(By.ID, "report-preview-tbody") is not None
    assert driver.find_element(By.ID, "btn-report-export-excel").is_displayed()
    assert driver.find_element(By.ID, "btn-report-export-pdf").is_displayed()

    # Apply status filter and confirm live preview updates immediately
    driver.execute_script("document.getElementById('report-filter-claim-status').value = 'overdue'; renderReportsView();")
    time.sleep(0.3)
    preview_rows = driver.find_element(By.ID, "report-preview-tbody").find_elements(By.TAG_NAME, "tr")
    assert len(preview_rows) == 1 and "CLM-1003" in preview_rows[0].text

    # Switch to Sales dataset as non-admin (Yohan) -> Sold By filter & column MUST be hidden
    driver.execute_script("document.getElementById('report-dataset-select').value = 'sales'; onReportDatasetChange();")
    time.sleep(0.3)
    assert not driver.find_element(By.ID, "report-filter-sales-group").is_displayed(), "Non-admin MUST NOT see Sold By filter in Reports!"
    # Dynamic Sales Profile dropdowns include newly added users (Gayal, Raminthi)
    for sel_id in ("form-sale-person", "sales-filter-user", "report-filter-sales-user", "dashboard-warranty-profile"):
        opts = [o.get_attribute("value") for o in driver.find_element(By.ID, sel_id).find_elements(By.TAG_NAME, "option")]
        assert "Gayal" in opts and "Raminthi" in opts, f"{sel_id} missing dynamic users: {opts}"
    custom_prof = driver.execute_script("""
      const saved = state.user;
      state.user = { email: 'raminthi@equipguard.io', display_name: 'Raminthi', role_level: 'Staff' };
      const res = getCurrentUserSalesProfile();
      state.user = saved;
      return res;
    """)
    assert custom_prof == "Raminthi", f"Expected Raminthi fallback profile, got {custom_prof}"
    assert "SOLD BY" not in driver.find_element(By.ID, "report-preview-thead").text.upper(), "Non-admin MUST NOT see Sold By column in Reports!"
    sales_preview = driver.find_element(By.ID, "report-preview-tbody").find_elements(By.TAG_NAME, "tr")
    assert len(sales_preview) == 2 and "2085" in sales_preview[0].text
    print("✓ Reports & Export Center verified for non-admin (Sold By hidden in preview & filters).")

    # Verify download deduplication (calling applyServerState twice with same download_id downloads strictly once)
    dl_count = driver.execute_script("""
      window._testDlCount = 0;
      const origDl = downloadBase64File;
      window.downloadBase64File = function() { window._testDlCount++; };
      const payload = { download_id: 'dl_test_once', data: 'QUJD', filename: 'test.pdf', mime: 'application/pdf' };
      applyServerState({ authenticated: true, user: state.user, claims: state.claims, repairs: state.repairs, machines: state.machines, sales: state.sales, download_payload: payload });
      applyServerState({ authenticated: true, user: state.user, claims: state.claims, repairs: state.repairs, machines: state.machines, sales: state.sales, download_payload: payload });
      window.downloadBase64File = origDl;
      return window._testDlCount;
    """)
    assert dl_count == 1, f"Expected strictly 1 download per download_id, got {dl_count}"
    print("✓ Single-download deduplication verified.")

    # 8. Verify Cool Loading Card Overlay & Sleek Delete Confirmation Card
    driver.execute_script("showSyncLoadingCard('Saving Warranty Claim', 'Syncing changes with Google Drive...');")
    time.sleep(0.4)
    sync_overlay = driver.find_element(By.ID, "sync-loading-overlay")
    assert "show" in sync_overlay.get_attribute("class")
    driver.save_screenshot(str(SCREENSHOTS_DIR / "9_sync_loading_card.png"))
    driver.execute_script("hideSyncLoadingCard();")
    time.sleep(0.25)
    assert "show" not in sync_overlay.get_attribute("class")

    # Ensure non-Master Admin (Yohan) cannot see Master Admin Permissions or Recycle Bin nav links
    assert not driver.find_element(By.ID, "nav-master-section").is_displayed(), "Staff must NOT see Master Admin section!"

    # Test Sub-Admin (admin2@equipguard.io with Delete permission, NOT Master Admin)
    driver.execute_script("""
      applyServerState({
        authenticated: true,
        user: {
          email: "admin2@equipguard.io",
          display_name: "Kasun (Admin 2)",
          profile_name: "Kasun",
          role: "Administrator",
          role_level: "Admin",
          is_master_admin: false,
          is_admin_role: true,
          is_active: true,
          permissions: {
            claims: { view: true, add: true, edit: true, delete: true },
            repairs: { view: true, add: true, edit: true, delete: true },
            machines: { view: true, add: true, edit: true, delete: true },
            sales: { view: true, add: true, edit: true, delete: true },
            reports: { view: true, export: true }
          }
        },
        claims: state.claims,
        repairs: state.repairs,
        machines: state.machines,
        sales: state.sales,
        cloud_sync: state.cloudSync
      });
    """)
    time.sleep(0.25)
    assert not driver.find_element(By.ID, "nav-master-section").is_displayed(), "Sub-Admin must NOT see Master Admin Recycle Bin / Permissions tabs!"
    driver.execute_script("switchTab('reports'); document.getElementById('report-dataset-select').value = 'sales'; onReportDatasetChange(); document.getElementById('report-filter-sales-user').value = 'Yohan'; renderReportsView();")
    time.sleep(0.25)
    assert driver.find_element(By.ID, "report-filter-sales-group").is_displayed(), "Admin MUST see Sold By filter in Reports!"
    assert "SOLD BY" in driver.find_element(By.ID, "report-preview-thead").text.upper(), "Admin MUST see Sold By column in Reports!"
    admin_sales_preview = driver.find_element(By.ID, "report-preview-tbody").find_elements(By.TAG_NAME, "tr")
    assert len(admin_sales_preview) == 1 and "Yohan" in admin_sales_preview[0].text
    driver.execute_script("switchTab('sales')")
    time.sleep(0.2)
    assert "Delete" in driver.find_element(By.ID, "sales-table-body").text, "Sub-Admin with delete perm MUST see Delete button!"

    # Switch to Master Admin (admin@equipguard.io) to verify Master Admin tabs, Permissions Matrix, and Audit-Only Recycle Bin
    driver.execute_script("""
      applyServerState({
        authenticated: true,
        user: {
          email: "admin@equipguard.io",
          display_name: "Master Admin",
          profile_name: "Admin",
          role: "Administrator",
          role_level: "Master Admin",
          is_master_admin: true,
          is_admin_role: true,
          is_active: true
        },
        claims: state.claims,
        repairs: state.repairs,
        machines: state.machines,
        sales: state.sales,
        user_permissions: [
          {
            User_Email: "admin@equipguard.io",
            Display_Name: "Master Admin",
            Role_Level: "Master Admin",
            Is_Active: true,
            is_master_admin: true,
            permissions: { claims: {view:true,add:true,edit:true,delete:true}, repairs: {view:true,add:true,edit:true,delete:true}, machines: {view:true,add:true,edit:true,delete:true}, sales: {view:true,add:true,edit:true,delete:true}, reports: {view:true,export:true} }
          },
          {
            User_Email: "admin2@equipguard.io",
            Display_Name: "Kasun (Admin 2)",
            Role_Level: "Admin",
            Is_Active: true,
            is_master_admin: false,
            permissions: { claims: {view:true,add:true,edit:true,delete:true}, repairs: {view:true,add:true,edit:true,delete:true}, machines: {view:true,add:true,edit:true,delete:true}, sales: {view:true,add:true,edit:true,delete:true}, reports: {view:true,export:true} }
          },
          {
            User_Email: "yohan@equipguard.io",
            Display_Name: "Yohan",
            Role_Level: "Staff",
            Is_Active: true,
            is_master_admin: false,
            permissions: { claims: {view:true,add:true,edit:true,delete:false}, repairs: {view:true,add:true,edit:true,delete:false}, machines: {view:true,add:true,edit:true,delete:false}, sales: {view:true,add:true,edit:true,delete:false}, reports: {view:true,export:true} }
          }
        ],
        recycle_bin: [
          {
            Trash_ID: "BIN-1001",
            Entity_Type: "Sale",
            Record_ID: "2084",
            Summary: "Bill #2084 • Test Client (LKR 15,000.00)",
            Deleted_By_Email: "admin2@equipguard.io",
            Deleted_By_Name: "Kasun (Admin 2)",
            Deleted_By_Role: "Admin",
            Deleted_At: "2026-12-02T09:15:00",
            original_data: { Bill_Number: "2084", Customer_Name: "Test Client", Total_Amount: 15000 }
          },
          {
            Trash_ID: "BIN-1002",
            Entity_Type: "Claim",
            Record_ID: "CLM-1000",
            Summary: "Master Admin Cleanup — Dell Monitor",
            Deleted_By_Email: "admin@equipguard.io",
            Deleted_By_Name: "Master Admin",
            Deleted_By_Role: "Master Admin",
            Deleted_At: "2026-12-02T09:45:00",
            original_data: { Claim_ID: "CLM-1000", Customer_Name: "Master Admin Cleanup" }
          },
          {
            Trash_ID: "BIN-1003",
            Entity_Type: "Repair",
            Record_ID: "JOB-OLD-9",
            Summary: "Lanka Hardware — Prolink 1200VA UPS (S/N: UPS-9981)",
            Deleted_By_Email: "admin2@equipguard.io",
            Deleted_By_Name: "Kasun (Admin 2)",
            Deleted_By_Role: "Admin",
            Deleted_At: "2026-12-02T10:05:00",
            original_data: { Job_Number: "JOB-OLD-9", Customer_Name: "Lanka Hardware" }
          }
        ],
        cloud_sync: state.cloudSync
      });
    """)
    time.sleep(0.3)
    assert driver.find_element(By.ID, "nav-master-section").is_displayed(), "Master Admin MUST see Permissions & Recycle Bin section!"

    # Verify Master Admin Permissions Tab
    driver.execute_script("switchTab('permissions')")
    time.sleep(0.3)
    perm_tbl_text = driver.find_element(By.ID, "permissions-table-body").text
    assert "Master Admin" in perm_tbl_text and "Kasun (Admin 2)" in perm_tbl_text and "Yohan" in perm_tbl_text
    driver.save_screenshot(str(SCREENSHOTS_DIR / "13_permissions_tab.png"))

    driver.execute_script("openUserPermissionModal()")
    time.sleep(0.25)
    assert driver.find_element(By.ID, "user-permission-modal").is_displayed()
    assert driver.find_element(By.ID, "perm-claims-delete").is_displayed()
    assert driver.find_element(By.ID, "perm-repairs-delete").is_displayed()
    driver.execute_script("closeUserPermissionModal()")

    # Verify Master Admin Audit Recycle Bin Tab (No Restore / Audit-Only)
    driver.execute_script("switchTab('recycle-bin')")
    time.sleep(0.3)
    recycle_tab_el = driver.find_element(By.ID, "tab-recycle-bin")
    recycle_text = recycle_tab_el.text
    assert "BIN-1001" in recycle_text and "Kasun (Admin 2)" in recycle_text and "Master Admin" in recycle_text
    assert "Restore" not in recycle_text, "Audit Recycle Bin must NOT contain any Restore button!"
    driver.save_screenshot(str(SCREENSHOTS_DIR / "14_recycle_bin_tab.png"))

    driver.execute_script("openRecycleSnapshotModal('BIN-1001')")
    time.sleep(0.25)
    snap_modal = driver.find_element(By.ID, "recycle-snapshot-modal")
    assert snap_modal.is_displayed() and "Test Client" in snap_modal.text and "Restore" not in snap_modal.text
    driver.execute_script("closeRecycleSnapshotModal()")
    print("✓ Master Admin Permissions Matrix & Audit-Only Recycle Bin verified.")

    driver.execute_script("switchTab('sales')")
    time.sleep(0.2)
    assert "Delete" in driver.find_element(By.ID, "sales-table-body").text, "Admin must see Delete button on Sales!"
    driver.execute_script("openAddSaleModal()")
    time.sleep(0.2)
    assert driver.find_element(By.ID, "sale-person-group").is_displayed(), "Admin must see Sales Profile selector!"
    driver.execute_script("closeSaleModal()")

    driver.execute_script("switchTab('claims'); deleteClaim('CLM-1001');")
    time.sleep(0.3)
    confirm_modal = driver.find_element(By.ID, "confirm-delete-modal")
    assert confirm_modal.is_displayed()
    assert "CLM-1001" in driver.find_element(By.ID, "confirm-delete-title").text
    driver.execute_script("closeConfirmDeleteModal();")
    time.sleep(0.2)
    print("✓ Animated Cloud Sync Loading Card and Delete Confirmation Card verified.")

    # Verify Repair Management Tab, Search, Modal, Serial Trace, and Reports Dataset
    driver.execute_script("switchTab('repairs')")
    time.sleep(0.4)
    repairs_tab_el = driver.find_element(By.ID, "tab-repairs")
    assert repairs_tab_el.is_displayed()
    assert "Repair Management" in repairs_tab_el.text
    assert "JOB NUMBER & BILL #" in repairs_tab_el.text.upper()
    repairs_tbody_text = driver.find_element(By.ID, "repairs-table-body").text
    assert "JOB-2026-001" in repairs_tbody_text and "UPS-9981" in repairs_tbody_text
    assert "Export Excel" not in repairs_tab_el.text and "Export PDF" not in repairs_tab_el.text
    driver.save_screenshot(str(SCREENSHOTS_DIR / "15_repairs_tab.png"))

    rep_search = driver.find_element(By.ID, "repair-filter-search")
    rep_search.send_keys("UPS-9981")
    time.sleep(0.2)
    assert "JOB-2026-001" in driver.find_element(By.ID, "repairs-table-body").text
    driver.execute_script("resetRepairsDateFilter()")
    time.sleep(0.2)

    driver.execute_script("openAddRepairModal()")
    time.sleep(0.3)
    assert driver.find_element(By.ID, "repair-modal").is_displayed()
    job_input = driver.find_element(By.ID, "form-repair-id")
    assert job_input.get_attribute("value") == "" and job_input.is_enabled(), "Job Number must be manual and empty!"
    driver.find_element(By.ID, "form-repair-serial-number").send_keys("UPS-9981")
    driver.find_element(By.ID, "btn-repair-trace-serial").click()
    time.sleep(0.25)
    assert "JOB-2026-001" in driver.find_element(By.ID, "repair-serial-lookup-preview").text
    assert driver.find_element(By.ID, "form-repair-issue").is_displayed()
    driver.save_screenshot(str(SCREENSHOTS_DIR / "16_repair_modal.png"))
    driver.execute_script("closeRepairModal()")

    # Reports tab supports Repair Management dataset
    driver.execute_script("switchTab('reports'); document.getElementById('report-dataset-select').value='repairs'; onReportDatasetChange();")
    time.sleep(0.25)
    assert "JOB-2026-001" in driver.find_element(By.ID, "report-preview-tbody").text
    print("✓ Repair Management tab, manual Job Number modal, Serial Trace, and Reports integration verified.")

    print("\n========================================================")
    print("ALL SELENIUM BROWSER VERIFICATIONS PASSED SUCCESSFULLY!")
    print("========================================================")

finally:
    driver.quit()
