"""
EquipGuard - Device Warranty Management & Notification System.
Main Streamlit Application coordinating backend operations, Google Drive Excel persistence,
Firebase authentication, automated warranty calculation, PDF/Excel reports, and modern HTML frontend.
"""

import os
import json
import time
import base64
import logging
from pathlib import Path
from datetime import datetime, date

import streamlit as st
import streamlit.components.v1 as components

# Configure application logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("EquipGuard")

# Import application core modules
import importlib
import config
if not hasattr(config, "SALES_PROFILES"):
    importlib.reload(config)
from firebase_auth import auth_service
from google_drive import drive_service
from excel_database import excel_db
from warranty_checker import warranty_checker
from notification_manager import notification_manager
from device_manager import device_manager
from claim_manager import claim_manager
from machine_manager import machine_manager
from sales_manager import sales_manager
from reports import report_service

# Set Streamlit Page Configuration
st.set_page_config(
    page_title=f"{config.APP_NAME} - Enterprise Dashboard",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Declare Custom Streamlit Component serving HTML5 / CSS / JS Frontend
equipguard_component = components.declare_component(
    "equipguard_main_component",
    path=str(config.FRONTEND_DIR)
)


def initialize_app_state():
    """Initializes Streamlit session state and automated background checks."""
    # Enable non-blocking background Google Drive uploads during interactive Streamlit CRUD
    excel_db.async_drive_writes = True

    if "initialized" not in st.session_state:
        # Initialize Excel database & Google Drive synchronization
        excel_db.init_database()
        
        # Execute automated warranty checks on application start
        count, new_notifs = notification_manager.run_check()
        if count > 0:
            logger.info(f"System startup check generated {count} new milestone warranty notifications.")

        st.session_state["initialized"] = True
        st.session_state["authenticated"] = False
        st.session_state["user"] = None
        st.session_state["toast"] = None
        st.session_state["error"] = None
        st.session_state["download_payload"] = None
        st.session_state["last_processed_req_id"] = None


def is_admin_user(user_dict: Optional[dict]) -> bool:
    """Returns True only when the authenticated user has Administrator privileges."""
    if not isinstance(user_dict, dict):
        return False
    role = str(user_dict.get("role") or "").strip().lower()
    profile = str(user_dict.get("profile_name") or "").strip().lower()
    email = str(user_dict.get("email") or "").strip().lower()
    return role == "administrator" or profile == "admin" or "admin" in email or "officer" in email


def handle_component_actions(event: dict):
    """Dispatches frontend events to backend business logic and services securely."""
    if not event or not isinstance(event, dict):
        return

    req_id = event.get("requestId")
    if not req_id or req_id == st.session_state.get("last_processed_req_id"):
        return

    st.session_state["last_processed_req_id"] = req_id
    action = event.get("action")
    payload = event.get("payload", {})
    user_email = (st.session_state.get("user") or {}).get("email", "admin@equipguard.io")

    logger.info(f"Processing backend action: {action} by {user_email}")

    # 1. Login Action (Username/Password or Token Session Restoration)
    if action == "login":
        id_token = payload.get("idToken")
        email = payload.get("email") or payload.get("username")
        password = payload.get("password")

        if id_token:
            valid, restored_user = auth_service.verify_id_token(id_token)
            if valid and restored_user:
                st.session_state["authenticated"] = True
                st.session_state["user"] = restored_user
                st.session_state["toast"] = f"Welcome back, {restored_user.get('display_name')}!"
                st.session_state["error"] = None
                logger.info(f"Session restored for {restored_user.get('email')} via session token.")
            else:
                st.session_state["authenticated"] = False
                st.session_state["user"] = None
                st.session_state["error"] = None
        else:
            success, msg, user_dict = auth_service.sign_in(email, password)
            if success and user_dict:
                st.session_state["authenticated"] = True
                st.session_state["user"] = user_dict
                st.session_state["toast"] = f"Welcome back, {user_dict.get('display_name')}!"
                st.session_state["error"] = None
                
                # Asynchronously log user activity in Google Drive Excel
                import threading
                threading.Thread(
                    target=lambda: excel_db.log_activity(
                        email, "User Login", "AUTH", f"User authenticated via {user_dict.get('auth_mode', 'Firebase')}."
                    ),
                    daemon=True
                ).start()
                logger.info(f"User {email} successfully authenticated! Displaying dashboard.")
            else:
                st.session_state["authenticated"] = False
                st.session_state["user"] = None
                st.session_state["error"] = msg or "Authentication failed."
                logger.warning(f"Login failed for {email}: {msg}")

        st.rerun()

    # 2. Logout Action
    elif action == "logout":
        st.session_state["authenticated"] = False
        st.session_state["user"] = None
        st.session_state["toast"] = "Signed out successfully."
        st.session_state["error"] = None

        if user_email:
            import threading
            threading.Thread(
                target=lambda: excel_db.log_activity(user_email, "User Logout", "AUTH", "User signed out."),
                daemon=True
            ).start()

        st.rerun()

    # 3. Add Device Action
    elif action == "add_device":
        success, msg, new_dev = device_manager.add_device(payload, user_email)
        if success:
            st.session_state["toast"] = msg
            st.session_state["error"] = None
        else:
            st.session_state["error"] = msg
        st.rerun()

    # 4. Update Device Action
    elif action == "update_device":
        device_id = payload.get("Device_ID")
        success, msg, updated_dev = device_manager.update_device(device_id, payload, user_email)
        if success:
            st.session_state["toast"] = msg
            st.session_state["error"] = None
        else:
            st.session_state["error"] = msg
        st.rerun()

    # 5. Delete Device Action (Admin Only)
    elif action == "delete_device":
        if not is_admin_user(st.session_state.get("user")):
            st.session_state["error"] = "Permission denied: Only Admin accounts can delete records."
            st.rerun()
        device_id = payload.get("Device_ID")
        success, msg = device_manager.delete_device(device_id, user_email)
        if success:
            st.session_state["toast"] = msg
            st.session_state["error"] = None
        else:
            st.session_state["error"] = msg
        st.rerun()

    # 6. Mark Notification Read Action
    elif action == "mark_notification_read":
        notif_id = payload.get("Notification_ID")
        notification_manager.mark_as_read(notif_id)
        st.rerun()

    # 7. Mark All Notifications Read Action
    elif action == "mark_all_notifications_read":
        notification_manager.mark_all_as_read()
        st.rerun()

    # 8. Export to Excel (.xlsx) Action
    elif action == "export_excel":
        devices = device_manager.get_all_devices_enriched()
        excel_bytes = report_service.generate_excel_report(devices)
        b64_data = base64.b64encode(excel_bytes).decode("utf-8")
        st.session_state["download_payload"] = {
            "data": b64_data,
            "filename": f"EquipGuard_Warranty_Report_{datetime.now().strftime('%Y%m%d')}.xlsx",
            "mime": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        }
        st.rerun()

    # 9. Export to PDF Action
    elif action == "export_pdf":
        devices = device_manager.get_all_devices_enriched()
        summary = report_service.get_analytics_summary()
        pdf_bytes = report_service.generate_pdf_report(devices, summary)
        b64_data = base64.b64encode(pdf_bytes).decode("utf-8")
        st.session_state["download_payload"] = {
            "data": b64_data,
            "filename": f"EquipGuard_Executive_Audit_{datetime.now().strftime('%Y%m%d')}.pdf",
            "mime": "application/pdf"
        }
        st.rerun()

    # 10. Add Warranty Claim Action
    elif action == "add_claim":
        success, msg, new_claim = claim_manager.add_claim(payload, user_email)
        if success:
            st.session_state["toast"] = msg
            st.session_state["error"] = None
        else:
            st.session_state["error"] = msg
        st.rerun()

    # 11. Update Warranty Claim Action
    elif action == "update_claim":
        claim_id = payload.get("Claim_ID")
        success, msg, updated_claim = claim_manager.update_claim(claim_id, payload, user_email)
        if success:
            st.session_state["toast"] = msg
            st.session_state["error"] = None
        else:
            st.session_state["error"] = msg
        st.rerun()

    # 12. Delete Warranty Claim Action (Admin Only)
    elif action == "delete_claim":
        if not is_admin_user(st.session_state.get("user")):
            st.session_state["error"] = "Permission denied: Only Admin accounts can delete warranty claims."
            st.rerun()
        claim_id = payload.get("Claim_ID")
        success, msg = claim_manager.delete_claim(claim_id, user_email)
        if success:
            st.session_state["toast"] = msg
            st.session_state["error"] = None
        else:
            st.session_state["error"] = msg
        st.rerun()

    # 13. Add Machine & Licenses Action
    elif action == "add_machine":
        success, msg, new_machine = machine_manager.add_machine(payload, user_email)
        if success:
            st.session_state["toast"] = msg
            st.session_state["error"] = None
        else:
            st.session_state["error"] = msg
        st.rerun()

    # 14. Update Machine & Licenses Action
    elif action == "update_machine":
        machine_id = payload.get("Machine_ID")
        success, msg, updated_machine = machine_manager.update_machine(machine_id, payload, user_email)
        if success:
            st.session_state["toast"] = msg
            st.session_state["error"] = None
        else:
            st.session_state["error"] = msg
        st.rerun()

    # 15. Delete Machine Action (Admin Only)
    elif action == "delete_machine":
        if not is_admin_user(st.session_state.get("user")):
            st.session_state["error"] = "Permission denied: Only Admin accounts can delete machine records."
            st.rerun()
        machine_id = payload.get("Machine_ID")
        success, msg = machine_manager.delete_machine(machine_id, user_email)
        if success:
            st.session_state["toast"] = msg
            st.session_state["error"] = None
        else:
            st.session_state["error"] = msg
        st.rerun()

    # 16. Add Sales Invoice Action
    elif action == "add_sale":
        active_user = st.session_state.get("user") or {}
        if not is_admin_user(active_user) or not str(payload.get("Sales_Person") or "").strip():
            payload["Sales_Person"] = active_user.get("profile_name") or active_user.get("display_name") or user_email
        success, msg, new_sale = sales_manager.add_sale(payload, user_email)
        if success:
            st.session_state["toast"] = msg
            st.session_state["error"] = None
        else:
            st.session_state["error"] = msg
        st.rerun()

    # 17. Update Sales Invoice Action
    elif action == "update_sale":
        active_user = st.session_state.get("user") or {}
        if not is_admin_user(active_user) and "Sales_Person" in payload:
            payload.pop("Sales_Person", None)
        bill_no = payload.get("Original_Bill_Number") or payload.get("Bill_Number")
        success, msg, updated_sale = sales_manager.update_sale(bill_no, payload, user_email)
        if success:
            st.session_state["toast"] = msg
            st.session_state["error"] = None
        else:
            st.session_state["error"] = msg
        st.rerun()

    # 18. Delete Sales Invoice Action (Admin Only)
    elif action == "delete_sale":
        if not is_admin_user(st.session_state.get("user")):
            st.session_state["error"] = "Permission denied: Only Admin accounts can delete sales invoices."
            st.rerun()
        bill_no = payload.get("Bill_Number")
        success, msg = sales_manager.delete_sale(bill_no, user_email)
        if success:
            st.session_state["toast"] = msg
            st.session_state["error"] = None
        else:
            st.session_state["error"] = msg
        st.rerun()

    # 19. Export Claims to Excel (.xlsx) with Reports Filters
    elif action == "export_claims_excel":
        start_date = payload.get("start_date") or None
        end_date = payload.get("end_date") or None
        status_filter = payload.get("status") or None
        search_q = (payload.get("search") or "").strip().lower()
        claims = claim_manager.get_all_claims_enriched(start_date=start_date, end_date=end_date, status=status_filter)
        if search_q:
            claims = [
                c for c in claims
                if search_q in " ".join([
                    str(c.get("Claim_ID", "")),
                    str(c.get("Bill_Number", "")),
                    str(c.get("Customer_Name", "")),
                    str(c.get("Machine_Name", "")),
                    str(c.get("Serial_Number", "")),
                    str(c.get("Courier_Tracking_ID", ""))
                ]).lower()
            ]
        excel_bytes = report_service.generate_claims_excel_report(claims, start_date=start_date, end_date=end_date)
        b64_data = base64.b64encode(excel_bytes).decode("utf-8")
        date_tag = f"_{start_date}_to_{end_date}" if start_date and end_date else f"_{datetime.now().strftime('%Y%m%d')}"
        st.session_state["download_payload"] = {
            "data": b64_data,
            "filename": f"EquipGuard_Warranty_Claims{date_tag}.xlsx",
            "mime": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        }
        st.rerun()

    # 20. Export Claims to PDF (.pdf) with Reports Filters
    elif action == "export_claims_pdf":
        start_date = payload.get("start_date") or None
        end_date = payload.get("end_date") or None
        status_filter = payload.get("status") or None
        search_q = (payload.get("search") or "").strip().lower()
        claims = claim_manager.get_all_claims_enriched(start_date=start_date, end_date=end_date, status=status_filter)
        if search_q:
            claims = [
                c for c in claims
                if search_q in " ".join([
                    str(c.get("Claim_ID", "")),
                    str(c.get("Bill_Number", "")),
                    str(c.get("Customer_Name", "")),
                    str(c.get("Machine_Name", "")),
                    str(c.get("Serial_Number", "")),
                    str(c.get("Courier_Tracking_ID", ""))
                ]).lower()
            ]
        summary = report_service.get_claims_analytics_summary(start_date=start_date, end_date=end_date)
        pdf_bytes = report_service.generate_claims_pdf_report(claims, summary, start_date=start_date, end_date=end_date)
        b64_data = base64.b64encode(pdf_bytes).decode("utf-8")
        date_tag = f"_{start_date}_to_{end_date}" if start_date and end_date else f"_{datetime.now().strftime('%Y%m%d')}"
        st.session_state["download_payload"] = {
            "data": b64_data,
            "filename": f"EquipGuard_Warranty_Claims_Audit{date_tag}.pdf",
            "mime": "application/pdf"
        }
        st.rerun()

    # 21. Export Machines to Excel (.xlsx) with Reports Filters
    elif action == "export_machines_excel":
        start_date = payload.get("start_date") or None
        end_date = payload.get("end_date") or None
        cat_filter = payload.get("category") or None
        lic_filter = payload.get("license") or None
        search_q = (payload.get("search") or "").strip().lower()
        machines = machine_manager.get_all_machines_enriched(
            start_date=start_date, end_date=end_date, category=cat_filter, license_filter=lic_filter
        )
        if search_q:
            machines = [
                m for m in machines
                if search_q in " ".join([
                    str(m.get("Machine_ID", "")),
                    str(m.get("Machine_Name", "")),
                    str(m.get("Serial_Number", "")),
                    str(m.get("Customer_Location", ""))
                ]).lower()
            ]
        excel_bytes = report_service.generate_machines_excel_report(machines, start_date=start_date, end_date=end_date)
        b64_data = base64.b64encode(excel_bytes).decode("utf-8")
        date_tag = f"_{start_date}_to_{end_date}" if start_date and end_date else f"_{datetime.now().strftime('%Y%m%d')}"
        st.session_state["download_payload"] = {
            "data": b64_data,
            "filename": f"EquipGuard_Machines_Licenses{date_tag}.xlsx",
            "mime": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        }
        st.rerun()

    # 22. Export Machines to PDF (.pdf) with Reports Filters
    elif action == "export_machines_pdf":
        start_date = payload.get("start_date") or None
        end_date = payload.get("end_date") or None
        cat_filter = payload.get("category") or None
        lic_filter = payload.get("license") or None
        search_q = (payload.get("search") or "").strip().lower()
        machines = machine_manager.get_all_machines_enriched(
            start_date=start_date, end_date=end_date, category=cat_filter, license_filter=lic_filter
        )
        if search_q:
            machines = [
                m for m in machines
                if search_q in " ".join([
                    str(m.get("Machine_ID", "")),
                    str(m.get("Machine_Name", "")),
                    str(m.get("Serial_Number", "")),
                    str(m.get("Customer_Location", ""))
                ]).lower()
            ]
        pdf_bytes = report_service.generate_machines_pdf_report(machines, start_date=start_date, end_date=end_date)
        b64_data = base64.b64encode(pdf_bytes).decode("utf-8")
        date_tag = f"_{start_date}_to_{end_date}" if start_date and end_date else f"_{datetime.now().strftime('%Y%m%d')}"
        st.session_state["download_payload"] = {
            "data": b64_data,
            "filename": f"EquipGuard_Machines_Licenses_Audit{date_tag}.pdf",
            "mime": "application/pdf"
        }
        st.rerun()

    # 23. Export Sales to Excel (.xlsx) with Reports Filters
    elif action == "export_sales_excel":
        start_date = payload.get("start_date") or None
        end_date = payload.get("end_date") or None
        search_q = payload.get("search") or None
        sales_person = payload.get("sales_person") or None
        sales = sales_manager.get_all_sales_enriched(
            start_date=start_date, end_date=end_date, search=search_q, sales_person=sales_person
        )
        excel_bytes = report_service.generate_sales_excel_report(
            sales, start_date=start_date, end_date=end_date, sales_person=sales_person
        )
        b64_data = base64.b64encode(excel_bytes).decode("utf-8")
        date_tag = f"_{start_date}_to_{end_date}" if start_date and end_date else f"_{datetime.now().strftime('%Y%m%d')}"
        st.session_state["download_payload"] = {
            "data": b64_data,
            "filename": f"KMN_Sales_Invoices{date_tag}.xlsx",
            "mime": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        }
        st.rerun()

    # 24. Export Sales to PDF (.pdf) with Reports Filters
    elif action == "export_sales_pdf":
        start_date = payload.get("start_date") or None
        end_date = payload.get("end_date") or None
        search_q = payload.get("search") or None
        sales_person = payload.get("sales_person") or None
        sales = sales_manager.get_all_sales_enriched(
            start_date=start_date, end_date=end_date, search=search_q, sales_person=sales_person
        )
        pdf_bytes = report_service.generate_sales_pdf_report(
            sales, start_date=start_date, end_date=end_date, sales_person=sales_person
        )
        b64_data = base64.b64encode(pdf_bytes).decode("utf-8")
        date_tag = f"_{start_date}_to_{end_date}" if start_date and end_date else f"_{datetime.now().strftime('%Y%m%d')}"
        st.session_state["download_payload"] = {
            "data": b64_data,
            "filename": f"KMN_Sales_Invoices_Report{date_tag}.pdf",
            "mime": "application/pdf"
        }
        st.rerun()

    # 25. Clear Download Payload
    elif action == "clear_download_payload":
        st.session_state["download_payload"] = None

    # 26. Force Refresh / Sync from Google Drive
    elif action == "sync_drive":
        if hasattr(excel_db, "flush_drive_sync"):
            excel_db.flush_drive_sync(timeout=10.0)
        excel_db.init_database(force_refresh=True)
        if excel_db.is_connected():
            st.session_state["toast"] = "Synced latest database from Google Drive."
            st.session_state["error"] = None
        else:
            st.session_state["error"] = "Failed to sync from Google Drive."
        st.rerun()


def main():
    initialize_app_state()

    # Prepare complete enriched state package for HTML frontend
    devices = device_manager.get_all_devices_enriched()
    claims = claim_manager.get_all_claims_enriched()
    machines = machine_manager.get_all_machines_enriched()
    sales = sales_manager.get_all_sales_enriched()
    notifications = notification_manager.get_notifications()
    activity_logs = excel_db.get_activity_logs(limit=12)
    analytics = report_service.get_analytics_summary()
    claims_analytics = report_service.get_claims_analytics_summary(
        claims_list=claims, machines_list=machines
    )
    drive_configured = drive_service.is_configured()
    cloud_file_id = excel_db._drive_file_id or drive_service._cached_file_id
    cloud_sync_info = {
        "configured": excel_db.is_connected(),
        "email": drive_service.get_service_account_email() if drive_configured else None,
        "status": "Google Drive Active" if excel_db.is_connected() else "Google Drive Disconnected",
        "file_id": cloud_file_id
    }

    # Consume one-shot messages
    toast_to_send = st.session_state.get("toast")
    error_to_send = st.session_state.get("error")
    toast_id = f"toast_{time.time()}_{abs(hash(toast_to_send))}" if toast_to_send else None

    st.session_state["toast"] = None
    st.session_state["error"] = None

    component_state = {
        "authenticated": st.session_state.get("authenticated", False),
        "user": st.session_state.get("user"),
        "devices": devices,
        "claims": claims,
        "machines": machines,
        "sales": sales,
        "notifications": notifications,
        "activity_logs": activity_logs,
        "analytics": analytics,
        "claims_analytics": claims_analytics,
        "sales_profiles": getattr(config, "SALES_PROFILES", ["Admin", "Yohan", "Imasha"]),
        "cloud_sync": cloud_sync_info,
        "toast": toast_to_send,
        "toast_id": toast_id,
        "error": error_to_send,
        "last_processed_req_id": st.session_state.get("last_processed_req_id"),
        "download_payload": st.session_state.get("download_payload"),
        "timestamp": time.time()
    }

    # Full-screen iframe CSS injection ensuring 100vw, 100vh layout
    st.markdown("""
        <style>
            /* Completely hide Streamlit header, toolbar, hamburger menu, and footer */
            #MainMenu, header, footer, [data-testid="stHeader"], [data-testid="stToolbar"], .stAppToolbar, [data-testid="stDecoration"], [data-testid="stStatusWidget"] {
                display: none !important;
                visibility: hidden !important;
                height: 0 !important;
                width: 0 !important;
                opacity: 0 !important;
            }

            /* Fullscreen reset for parent containers */
            html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"], .main, .block-container, [data-testid="stMainBlockContainer"] {
                padding: 0 !important;
                margin: 0 !important;
                max-width: 100vw !important;
                width: 100vw !important;
                height: 100vh !important;
                overflow: hidden !important;
                background-color: #0F172A !important;
            }

            /* Seamless Full-Screen Fixed Iframe */
            iframe {
                position: fixed !important;
                top: 0 !important;
                left: 0 !important;
                right: 0 !important;
                bottom: 0 !important;
                width: 100vw !important;
                height: 100vh !important;
                min-height: 100vh !important;
                border: none !important;
                margin: 0 !important;
                padding: 0 !important;
                z-index: 999999 !important;
                background-color: #0F172A !important;
            }
        </style>
    """, unsafe_allow_html=True)

    # Mount and execute custom HTML5 component
    event_data = equipguard_component(
        state=component_state,
        key="equipguard_main_component",
        default=None
    )

    # Process user actions coming from the frontend
    if event_data:
        handle_component_actions(event_data)


if __name__ == "__main__":
    main()
