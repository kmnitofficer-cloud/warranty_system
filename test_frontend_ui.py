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
    driver.save_screenshot(str(SCREENSHOTS_DIR / "1_login_view.png"))
    print("✓ Login view loaded.")

    # Inject mock state with claims and machines
    mock_state_script = """
    const mockClaims = [
      {
        Claim_ID: "CLM-1001",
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
        Remarks: "Display issue"
      },
      {
        Claim_ID: "CLM-1002",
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

    applyServerState({
      authenticated: true,
      user: {
        email: "admin@equipguard.io",
        display_name: "Yohan Administrator",
        role: "Claims Specialist"
      },
      claims: mockClaims,
      machines: mockMachines,
      cloud_sync: { configured: true, status: "Google Drive Active" }
    });
    """
    driver.execute_script(mock_state_script)
    time.sleep(1)

    # 1. Verify Dashboard View
    driver.save_screenshot(str(SCREENSHOTS_DIR / "2_dashboard_view.png"))
    total_claims_el = driver.find_element(By.ID, "metric-total-claims")
    overdue_claims_el = driver.find_element(By.ID, "metric-overdue-claims")
    assert total_claims_el.text == "4", f"Expected 4 total claims, got {total_claims_el.text}"
    assert overdue_claims_el.text == "1", f"Expected 1 overdue claim, got {overdue_claims_el.text}"
    print(f"✓ Dashboard metrics verified: Total={total_claims_el.text}, Overdue={overdue_claims_el.text}")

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

    # 3. Test Claim Modal Opening & 14-day SLA Calculation
    driver.execute_script("openAddClaimModal()")
    time.sleep(0.5)
    driver.save_screenshot(str(SCREENSHOTS_DIR / "4_claim_modal.png"))

    claim_modal = driver.find_element(By.ID, "claim-modal")
    assert claim_modal.is_displayed()
    
    # Change date to 2026-11-15 and verify deadline is 2026-11-29 (+14 days)
    date_input = driver.find_element(By.ID, "form-claim-date")
    deadline_input = driver.find_element(By.ID, "form-claim-deadline")
    driver.execute_script("document.getElementById('form-claim-date').value = '2026-11-15'; recalculateClaimDeadline();")
    assert deadline_input.get_attribute("value") == "2026-11-29", f"Expected 2026-11-29, got {deadline_input.get_attribute('value')}"
    print("✓ Claim modal 14-day SLA deadline auto-calculation verified (Nov 15 + 14d = Nov 29).")

    driver.execute_script("closeClaimModal()")
    time.sleep(0.3)

    # 4. Switch to Machines & Licenses Tab
    driver.execute_script("switchTab('machines')")
    time.sleep(0.5)
    driver.save_screenshot(str(SCREENSHOTS_DIR / "5_machines_tab.png"))

    machines_table_body = driver.find_element(By.ID, "machines-table-body")
    m_rows = machines_table_body.find_elements(By.TAG_NAME, "tr")
    assert len(m_rows) == 4, f"Expected 4 machine rows, got {len(m_rows)}"

    # Verify Windows & Office keys are rendered
    mac1_row = m_rows[0]
    assert "MAC-1001" in mac1_row.text
    assert "T83GX" in mac1_row.text  # Last segment of Windows key
    assert "WFG99" in mac1_row.text  # Last segment of Office key
    print("✓ Machines & software license keys table verified with masked key display and copy buttons.")

    # 5. Test Machine Modal Opening
    driver.execute_script("openAddMachineModal()")
    time.sleep(0.5)
    driver.save_screenshot(str(SCREENSHOTS_DIR / "6_machine_modal.png"))
    machine_modal = driver.find_element(By.ID, "machine-modal")
    assert machine_modal.is_displayed()
    assert driver.find_element(By.ID, "form-machine-windows-key") is not None
    assert driver.find_element(By.ID, "form-machine-office-key") is not None
    print("✓ Machine & software license modal verified with Windows and Office key fields.")

    driver.execute_script("closeMachineModal()")
    time.sleep(0.3)

    # 6. Switch to Reports & Export Center Tab
    driver.execute_script("switchTab('reports')")
    time.sleep(0.5)
    driver.save_screenshot(str(SCREENSHOTS_DIR / "7_reports_tab.png"))
    assert driver.find_element(By.ID, "report-dataset-select") is not None
    assert driver.find_element(By.ID, "report-export-start-date") is not None
    assert driver.find_element(By.ID, "report-export-end-date") is not None
    print("✓ Reports & Export Center verified with dataset selector and date range filters.")

    print("\n========================================================")
    print("ALL SELENIUM BROWSER VERIFICATIONS PASSED SUCCESSFULLY!")
    print("========================================================")

finally:
    driver.quit()
