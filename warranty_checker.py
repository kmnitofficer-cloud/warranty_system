"""
Warranty Calculation & Milestone Alert Engine.
Dynamically computes remaining days, status, and milestone notifications (30, 14, 7, 3, 0 days).
Enforces strict de-duplication so no duplicate alert is generated for the same device & milestone.
"""

import uuid
import logging
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Tuple, Optional

import config

logger = logging.getLogger(__name__)


def parse_date(date_val: Any) -> Optional[date]:
    """Parses various date formats safely into a datetime.date object."""
    if not date_val:
        return None
    if isinstance(date_val, date) and not isinstance(date_val, datetime):
        return date_val
    if isinstance(date_val, datetime):
        return date_val.date()

    date_str = str(date_val).strip()
    if not date_str:
        return None

    # Handle ISO formats and common date formats
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(date_str[:19], fmt).date()
        except ValueError:
            continue
    return None


class WarrantyChecker:
    @staticmethod
    def calculate_status(warranty_end_date_val: Any, as_of_date: Optional[date] = None) -> Dict[str, Any]:
        """
        Calculates dynamic warranty status, remaining days, and UI presentation tags.
        - Active: > 30 days
        - Expiring Soon: 0 <= days <= 30
        - Expired: days < 0
        """
        target_today = as_of_date or date.today()
        end_date = parse_date(warranty_end_date_val)

        if not end_date:
            return {
                "status": "Unknown",
                "days_remaining": None,
                "urgency": "low",
                "badge_class": "badge-secondary",
                "countdown_text": "No warranty date",
                "is_expired": False,
                "is_urgent": False
            }

        days_remaining = (end_date - target_today).days

        if days_remaining < 0:
            status = "Expired"
            urgency = "critical"
            badge_class = "badge-danger"
            days_ago = abs(days_remaining)
            countdown_text = f"Expired {days_ago} day{'s' if days_ago != 1 else ''} ago"
            is_expired = True
            is_urgent = True
        elif days_remaining <= 3:
            status = "Expiring Soon"
            urgency = "critical"
            badge_class = "badge-danger"
            countdown_text = "Expires today!" if days_remaining == 0 else f"Expires in {days_remaining} day{'s' if days_remaining != 1 else ''}"
            is_expired = False
            is_urgent = True
        elif days_remaining <= 7:
            status = "Expiring Soon"
            urgency = "high"
            badge_class = "badge-warning"
            countdown_text = f"Expires in {days_remaining} days"
            is_expired = False
            is_urgent = True
        elif days_remaining <= config.WARRANTY_EXPIRING_SOON_DAYS:  # 30 days
            status = "Expiring Soon"
            urgency = "medium" if days_remaining <= 14 else "low"
            badge_class = "badge-warning"
            countdown_text = f"Expires in {days_remaining} days"
            is_expired = False
            is_urgent = False
        else:
            status = "Active"
            urgency = "low"
            badge_class = "badge-success"
            countdown_text = f"{days_remaining} days remaining"
            is_expired = False
            is_urgent = False

        return {
            "status": status,
            "days_remaining": days_remaining,
            "urgency": urgency,
            "badge_class": badge_class,
            "countdown_text": countdown_text,
            "is_expired": is_expired,
            "is_urgent": is_urgent,
            "formatted_end_date": end_date.strftime("%b %d, %Y")
        }

    @staticmethod
    def calculate_claim_sla(claim_data: Dict[str, Any], as_of_date: Optional[date] = None) -> Dict[str, Any]:
        """
        Calculates 14-day handling SLA tracking for a warranty claim.
        - 14 days from Claim_Date
        - Displays remaining days
        - Overdue claims (> 14 days) are highlighted in RED
        - Approaching deadline (<= 3 days) highlighted in AMBER
        - Completed claims are marked completed
        """
        target_today = as_of_date or date.today()
        claim_date_val = claim_data.get("Claim_Date") or claim_data.get("Repair_Date")
        claim_date = parse_date(claim_date_val)
        status = str(claim_data.get("Claim_Status") or claim_data.get("Repair_Status") or "Pending").strip()
        sla_days = config.CLAIM_SLA_DAYS

        if not claim_date:
            return {
                "deadline_date": None,
                "formatted_deadline": "N/A",
                "days_remaining": None,
                "days_elapsed": 0,
                "days_overdue": 0,
                "is_overdue": False,
                "is_due_soon": False,
                "is_completed": status.lower() in ("complete", "completed", "resolved"),
                "badge_class": "badge-secondary",
                "countdown_text": "No claim date",
                "sla_status": "unknown"
            }

        deadline_date = claim_date + timedelta(days=sla_days)
        days_elapsed = (target_today - claim_date).days
        days_remaining = (deadline_date - target_today).days

        is_completed = status.lower() in ("complete", "completed", "resolved")
        is_rejected = status.lower() in ("rejected", "cancelled")

        if is_completed:
            return {
                "deadline_date": deadline_date.isoformat(),
                "formatted_deadline": deadline_date.strftime("%b %d, %Y"),
                "days_remaining": days_remaining,
                "days_elapsed": days_elapsed,
                "days_overdue": 0,
                "is_overdue": False,
                "is_due_soon": False,
                "is_completed": True,
                "badge_class": "badge-success",
                "countdown_text": "Complete",
                "sla_status": "completed"
            }

        if is_rejected:
            return {
                "deadline_date": deadline_date.isoformat(),
                "formatted_deadline": deadline_date.strftime("%b %d, %Y"),
                "days_remaining": days_remaining,
                "days_elapsed": days_elapsed,
                "days_overdue": 0,
                "is_overdue": False,
                "is_due_soon": False,
                "is_completed": False,
                "badge_class": "badge-secondary",
                "countdown_text": status,
                "sla_status": "closed"
            }

        # Active claim: Pending or Processing
        if days_remaining < 0:
            overdue_days = abs(days_remaining)
            badge_class = "badge-danger"
            countdown_text = f"Overdue by {overdue_days} day{'s' if overdue_days != 1 else ''}"
            is_overdue = True
            is_due_soon = False
            sla_status = "overdue"
        elif days_remaining == 0:
            badge_class = "badge-danger"
            countdown_text = "Deadline is today!"
            is_overdue = False
            is_due_soon = True
            sla_status = "due_today"
        elif days_remaining <= 3:
            badge_class = "badge-warning"
            countdown_text = f"Due in {days_remaining} day{'s' if days_remaining != 1 else ''}"
            is_overdue = False
            is_due_soon = True
            sla_status = "due_soon"
        else:
            badge_class = "badge-primary"
            countdown_text = f"{days_remaining} days remaining"
            is_overdue = False
            is_due_soon = False
            sla_status = "on_track"

        return {
            "deadline_date": deadline_date.isoformat(),
            "formatted_deadline": deadline_date.strftime("%b %d, %Y"),
            "days_remaining": days_remaining,
            "days_elapsed": days_elapsed,
            "days_overdue": abs(days_remaining) if is_overdue else 0,
            "is_overdue": is_overdue,
            "is_due_soon": is_due_soon,
            "is_completed": False,
            "badge_class": badge_class,
            "countdown_text": countdown_text,
            "sla_status": sla_status
        }

    @staticmethod
    def evaluate_devices_for_notifications(
        devices: List[Dict[str, Any]],
        existing_notifications: List[Dict[str, Any]],
        as_of_date: Optional[date] = None
    ) -> List[Dict[str, Any]]:
        """
        Scans all devices against milestone thresholds (30, 14, 7, 3, 0 days).
        Ensures strict de-duplication: checks existing notifications so no duplicate
        alert is generated for the exact same device and milestone!
        """
        target_today = as_of_date or date.today()
        new_notifications = []

        # Build de-duplication lookup set: (device_id, milestone)
        existing_keys = set()
        for notif in existing_notifications:
            d_id = str(notif.get("Device_ID", "")).strip().upper()
            m_stone = str(notif.get("Milestone", "")).strip().lower()
            if d_id and m_stone:
                existing_keys.add((d_id, m_stone))

        milestones = [30, 14, 7, 3, 0]

        for device in devices:
            device_id = str(device.get("Device_ID", "")).strip().upper()
            device_name = device.get("Device_Name", "Unknown Device")
            serial_number = device.get("Serial_Number", "N/A")
            end_date_val = device.get("Warranty_End_Date")

            end_date = parse_date(end_date_val)
            if not end_date or not device_id:
                continue

            days_remaining = (end_date - target_today).days

            # Determine applicable milestones
            for milestone_days in milestones:
                milestone_key = f"{milestone_days}_days" if milestone_days > 0 else "expired"

                # Check if this milestone has already been sent for this device
                if (device_id, milestone_key) in existing_keys:
                    continue

                # Condition to trigger notification:
                # - For 30 days: triggered when days_remaining <= 30
                # - For 14 days: triggered when days_remaining <= 14
                # - For 7 days: triggered when days_remaining <= 7
                # - For 3 days: triggered when days_remaining <= 3
                # - For expired: triggered when days_remaining <= 0
                should_trigger = False
                if milestone_days == 0 and days_remaining <= 0:
                    should_trigger = True
                elif milestone_days > 0 and days_remaining <= milestone_days:
                    should_trigger = True

                if should_trigger:
                    urgency = config.MILESTONE_URGENCY.get(milestone_days, "medium")
                    if milestone_days == 0:
                        msg = f"Warranty for {device_name} (S/N: {serial_number}) expired on {end_date.strftime('%b %d, %Y')}."
                    else:
                        msg = f"Warranty for {device_name} (S/N: {serial_number}) expires in {days_remaining} day{'s' if days_remaining != 1 else ''} ({end_date.strftime('%b %d, %Y')})."

                    notification_record = {
                        "Notification_ID": f"NOTIF-{uuid.uuid4().hex[:8].upper()}",
                        "Device_ID": device_id,
                        "Device_Name": device_name,
                        "Serial_Number": serial_number,
                        "Milestone": milestone_key,
                        "Notification_Date": datetime.now().isoformat(),
                        "Warranty_End_Date": end_date.isoformat(),
                        "Days_Remaining": days_remaining,
                        "Message": msg,
                        "Urgency": urgency,
                        "Status": "unread"
                    }

                    new_notifications.append(notification_record)
                    # Mark in existing keys so we don't repeat in this same batch
                    existing_keys.add((device_id, milestone_key))

        return new_notifications


warranty_checker = WarrantyChecker()
