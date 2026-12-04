"""
Configuration module for Device Warranty Management & Notification System.
Centralizes environment variables, default settings, file paths, and system constants.
"""

import os
from pathlib import Path

# Base Paths
BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"
CREDENTIALS_DIR = BASE_DIR / "credentials"
DATA_DIR = BASE_DIR / "data"
REPORTS_DIR = BASE_DIR / "reports"
ASSETS_DIR = BASE_DIR / "assets"

# Ensure runtime directories exist
for directory in [CREDENTIALS_DIR, DATA_DIR, REPORTS_DIR, ASSETS_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

# Application Metadata
APP_NAME = "KMN IT Guard"
APP_SUBTITLE = "Enterprise Warranty Claim Tracking & Software License Management System"
APP_VERSION = "2.0.0"

# Database Configuration
EXCEL_FILENAME = "Device_Warranty_Database.xlsx"
LOCAL_DB_PATH = DATA_DIR / EXCEL_FILENAME
GOOGLE_DRIVE_FOLDER_NAME = "Warranty_Claim_System"

# Google Drive Service Account Credentials Path
SERVICE_ACCOUNT_FILE = CREDENTIALS_DIR / "service_account.json"
GOOGLE_DRIVE_SCOPES = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/drive.file"
]

def _load_secret(key: str, default: str = "") -> str:
    """Safely retrieves secrets from Streamlit secrets, environment variables, or secret.toml files."""
    def _is_valid(val) -> bool:
        if val is None:
            return False
        s = str(val).strip()
        return len(s) > 0 and not s.startswith("YOUR_")

    mapping = {
        "FIREBASE_WEB_API_KEY": ["apiKey", "api_key", "FIREBASE_API_KEY"],
        "FIREBASE_PROJECT_ID": ["projectId", "project_id"],
        "FIREBASE_AUTH_DOMAIN": ["authDomain", "auth_domain"],
        "FIREBASE_STORAGE_BUCKET": ["storageBucket", "storage_bucket"],
        "FIREBASE_MESSAGING_SENDER_ID": ["messagingSenderId", "messaging_sender_id"],
        "FIREBASE_APP_ID": ["appId", "app_id"],
        "FIREBASE_MEASUREMENT_ID": ["measurementId", "measurement_id"],
    }

    try:
        import streamlit as st
        if hasattr(st, "secrets") and st.secrets:
            if key in st.secrets and _is_valid(st.secrets[key]):
                return str(st.secrets[key]).strip()
            if "firebase" in st.secrets:
                fb = st.secrets["firebase"]
                if hasattr(fb, "get"):
                    if key in fb and _is_valid(fb[key]):
                        return str(fb[key]).strip()
                    for alias in mapping.get(key, []):
                        if alias in fb and _is_valid(fb[alias]):
                            return str(fb[alias]).strip()
            for alias in mapping.get(key, []):
                if alias in st.secrets and _is_valid(st.secrets[alias]):
                    return str(st.secrets[alias]).strip()
    except Exception:
        pass

    # Environment variables
    if os.environ.get(key) and _is_valid(os.environ.get(key)):
        return str(os.environ.get(key)).strip()
    for alias in mapping.get(key, []):
        if os.environ.get(alias) and _is_valid(os.environ.get(alias)):
            return str(os.environ.get(alias)).strip()

    # Check local TOML files
    candidates = [
        BASE_DIR / ".streamlit" / "secrets.toml",
        BASE_DIR.parent / ".streamlit" / "secrets.toml",
        BASE_DIR / "secret.toml",
        BASE_DIR.parent / "secret.toml",
        BASE_DIR / "secrets.toml",
        BASE_DIR.parent / "secrets.toml"
    ]
    for p in candidates:
        if p.exists():
            try:
                import tomllib
                with open(p, "rb") as f:
                    data = tomllib.load(f)
                    if key in data and _is_valid(data[key]):
                        return str(data[key]).strip()
                    if "firebase" in data and isinstance(data["firebase"], dict):
                        fb = data["firebase"]
                        if key in fb and _is_valid(fb[key]):
                            return str(fb[key]).strip()
                        for alias in mapping.get(key, []):
                            if alias in fb and _is_valid(fb[alias]):
                                return str(fb[alias]).strip()
                    for alias in mapping.get(key, []):
                        if alias in data and _is_valid(data[alias]):
                            return str(data[alias]).strip()
            except Exception:
                pass

    return default


# Firebase Configuration
FIREBASE_WEB_API_KEY = _load_secret("FIREBASE_WEB_API_KEY", "AIzaSyDJxnSGZd0_9JrGCm6TtECPvZSCJqwqpB4")
FIREBASE_AUTH_DOMAIN = _load_secret("FIREBASE_AUTH_DOMAIN", "kmn-it-warranty-2d94c.firebaseapp.com")
FIREBASE_PROJECT_ID = _load_secret("FIREBASE_PROJECT_ID", "kmn-it-warranty-2d94c")
FIREBASE_STORAGE_BUCKET = _load_secret("FIREBASE_STORAGE_BUCKET", "kmn-it-warranty-2d94c.firebasestorage.app")
FIREBASE_MESSAGING_SENDER_ID = _load_secret("FIREBASE_MESSAGING_SENDER_ID", "131012675015")
FIREBASE_APP_ID = _load_secret("FIREBASE_APP_ID", "1:131012675015:web:57a73f89a58e3330b305e2")
FIREBASE_MEASUREMENT_ID = _load_secret("FIREBASE_MEASUREMENT_ID", "G-V7WQEFKEHN")
FIREBASE_SERVICE_ACCOUNT_FILE = CREDENTIALS_DIR / "firebase_admin.json"

# Google Drive Cloud Database File ID (Optional override, defaults to existing shared file)
GOOGLE_DRIVE_FILE_ID = _load_secret("GOOGLE_DRIVE_FILE_ID", "1GdiVLrnV38NvpQMziTDbUGtgDn3vZIcO")

def get_firebase_config() -> dict:
    return {
        "apiKey": FIREBASE_WEB_API_KEY,
        "authDomain": FIREBASE_AUTH_DOMAIN,
        "projectId": FIREBASE_PROJECT_ID,
        "storageBucket": FIREBASE_STORAGE_BUCKET,
        "messagingSenderId": FIREBASE_MESSAGING_SENDER_ID,
        "appId": FIREBASE_APP_ID,
        "measurementId": FIREBASE_MEASUREMENT_ID
    }

# Demo Credentials (Removed - Real Firebase Authentication required)
DEMO_USERS = {}

# Device Categories
DEVICE_CATEGORIES = [
    "Laptop",
    "Desktop",
    "Printer",
    "Monitor",
    "Router",
    "CCTV",
    "UPS",
    "Mobile Phone",
    "Other"
]

# Standard Departments
DEPARTMENTS = [
    "IT",
    "Finance",
    "Human Resources",
    "Operations",
    "Sales & Marketing",
    "Customer Support",
    "Executive",
    "Warehouse",
    "Legal"
]

# Warranty Status Thresholds
WARRANTY_ACTIVE_DAYS = 30       # More than 30 days remaining
WARRANTY_EXPIRING_SOON_DAYS = 30 # 30 days or fewer remaining
# Notification Milestones (days before expiration)
NOTIFICATION_MILESTONES = [30, 14, 7, 3, 0]

# Notification Urgency Mapping
MILESTONE_URGENCY = {
    30: "low",
    14: "medium",
    7: "high",
    3: "critical",
    0: "critical"
}

# Claim Management & 14-Day SLA Configuration
CLAIM_SLA_DAYS = 14
CLAIM_STATUSES = [
    "Pending",
    "In Progress",
    "Processing",
    "Complete",
    "Completed",
    "Rejected",
    "Cancelled"
]

# Company & Invoice Defaults
COMPANY_NAME = "KMN IT SOLUTIONS"
COMPANY_SLOGAN = "SOLUTION SIMPLIFIED"
COMPANY_ADDRESS = "NO. 211, PUTTALAM ROAD, CHILAW"
COMPANY_EMAIL = "INFO@KMNITSOLUTIONS@GMAIL.COM"
COMPANY_PHONE = "070 6116116 / 070 2233322"
DEFAULT_CURRENCY = "LKR"

MACHINE_CATEGORIES = [
    "Laptop",
    "Desktop",
    "Workstation",
    "Server",
    "POS Terminal",
    "Monitor",
    "Printer",
    "Router / Network",
    "Other"
]

# Sales Profiles (User-wise tracking in Sales & Reports)
SALES_PROFILES = ["Admin", "Yohan", "Imasha"]

# Master Admin & Role-Based Permission Defaults
MASTER_ADMIN_EMAILS = ["admin@equipguard.io", "kmnitofficer@gmail.com"]

DEFAULT_PERMISSION_PRESETS = {
    "Master Admin": {
        "claims": {"view": True, "add": True, "edit": True, "delete": True},
        "repairs": {"view": True, "add": True, "edit": True, "delete": True},
        "machines": {"view": True, "add": True, "edit": True, "delete": True},
        "sales": {"view": True, "add": True, "edit": True, "delete": True},
        "reports": {"view": True, "export": True}
    },
    "Admin": {
        "claims": {"view": True, "add": True, "edit": True, "delete": True},
        "repairs": {"view": True, "add": True, "edit": True, "delete": True},
        "machines": {"view": True, "add": True, "edit": True, "delete": True},
        "sales": {"view": True, "add": True, "edit": True, "delete": True},
        "reports": {"view": True, "export": True}
    },
    "Staff": {
        "claims": {"view": True, "add": True, "edit": True, "delete": False},
        "repairs": {"view": True, "add": True, "edit": True, "delete": False},
        "machines": {"view": True, "add": True, "edit": True, "delete": False},
        "sales": {"view": True, "add": True, "edit": True, "delete": False},
        "reports": {"view": True, "export": True}
    }
}

# Excel Database Sheets
SHEET_CLAIMS = "Claims"
SHEET_MACHINES = "Machines"
SHEET_REPAIRS = "Repairs"
SHEET_SALES = "Sales"
SHEET_DEVICES = "Devices"
SHEET_NOTIFICATIONS = "Notifications"
SHEET_ACTIVITY_LOG = "Activity_Log"
SHEET_SETTINGS = "Settings"
SHEET_USER_PERMISSIONS = "User_Permissions"
SHEET_RECYCLE_BIN = "Recycle_Bin"

CLAIM_COLUMNS = [
    "Claim_ID",
    "Internal_Ref_ID",
    "Bill_Number",
    "Customer_Name",
    "Customer_Contact",
    "Machine_Name",
    "Serial_Number",
    "Claim_Date",
    "Deadline_Date",
    "Courier_Tracking_ID",
    "Courier_Send_Date",
    "Courier_Complete",
    "Handover_Complete",
    "Handover_Date",
    "Claim_Status",
    "Completed_Date",
    "Issue",
    "Remarks",
    "Created_At",
    "Updated_At"
]

REPAIR_COLUMNS = [
    "Job_Number",
    "Internal_Ref_ID",
    "Bill_Number",
    "Customer_Name",
    "Customer_Contact",
    "Machine_Name",
    "Serial_Number",
    "Repair_Date",
    "Deadline_Date",
    "Courier_Tracking_ID",
    "Courier_Send_Date",
    "Courier_Complete",
    "Handover_Complete",
    "Handover_Date",
    "Repair_Status",
    "Completed_Date",
    "Issue",
    "Remarks",
    "Created_At",
    "Updated_At"
]

MACHINE_COLUMNS = [
    "Machine_ID",
    "Machine_Name",
    "Serial_Number",
    "Windows_Key",
    "Office_Key",
    "Created_At",
    "Updated_At",
    "Bill_Number"
]

SALES_COLUMNS = [
    "Bill_Number",
    "Sale_ID",
    "Invoice_Date",
    "Invoice_Time",
    "Customer_Name",
    "Customer_Contact",
    "Sales_Person",
    "Items_Summary",
    "Items_JSON",
    "Item_Count",
    "Unit_Price",
    "Total_Amount",
    "Currency",
    "Notes",
    "Created_At",
    "Updated_At",
    "Warranty_Summary"
]

DEVICE_COLUMNS = [
    "Device_ID",
    "Device_Name",
    "Category",
    "Brand",
    "Model_Number",
    "Serial_Number",
    "Assigned_User",
    "Department",
    "Purchase_Date",
    "Purchase_Price",
    "Supplier",
    "Warranty_Start_Date",
    "Warranty_End_Date",
    "Warranty_Duration_Months",
    "Invoice_Number",
    "Notes",
    "Image_URL",
    "Created_At",
    "Updated_At"
]

NOTIFICATION_COLUMNS = [
    "Notification_ID",
    "Device_ID",
    "Device_Name",
    "Serial_Number",
    "Milestone",
    "Notification_Date",
    "Warranty_End_Date",
    "Days_Remaining",
    "Message",
    "Urgency",
    "Status"
]

ACTIVITY_LOG_COLUMNS = [
    "Log_ID",
    "Timestamp",
    "User_Email",
    "Action",
    "Device_ID",
    "Details"
]

SETTINGS_COLUMNS = [
    "Setting_Key",
    "Setting_Value",
    "Description",
    "Updated_At"
]

USER_PERMISSION_COLUMNS = [
    "User_Email",
    "Display_Name",
    "Role_Level",
    "Permissions_JSON",
    "Is_Active",
    "Created_By",
    "Created_At",
    "Updated_At"
]

RECYCLE_BIN_COLUMNS = [
    "Trash_ID",
    "Entity_Type",
    "Record_ID",
    "Summary",
    "Deleted_By_Email",
    "Deleted_By_Name",
    "Deleted_By_Role",
    "Deleted_At",
    "Original_Data_JSON"
]
