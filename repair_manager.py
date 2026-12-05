"""
Repair Management Module for KMN IT Guard.
Shares the 14-day SLA, Bill Number tracing, Courier Tracking & Send Date,
two-condition completion tracking (Courier Complete + Customer Hand Over Complete),
and linked Machine Software License Key behavior with Warranty Claims, using Job Number
and the dedicated Repairs Excel sheet.
"""

from datetime import date
from typing import List, Dict, Any, Tuple, Optional

from excel_database import excel_db
from claim_manager import ServiceTicketManager


class RepairManager(ServiceTicketManager):
    """Repair Management service storing records in the Repairs sheet keyed by Job_Number."""

    id_field = "Job_Number"
    orig_id_field = "Original_Job_Number"
    date_field = "Repair_Date"
    status_field = "Repair_Status"
    ref_prefix = "REP"
    id_label = "Job Number"
    entity_label = "Repair"
    entity_full_label = "Repair job"

    def _get_all_raw(self, start_date: Optional[str] = None, end_date: Optional[str] = None) -> List[Dict[str, Any]]:
        return excel_db.get_repairs(start_date=start_date, end_date=end_date)

    def _get_by_id(self, record_id: str) -> Optional[Dict[str, Any]]:
        return excel_db.get_repair_by_id(record_id)

    def _get_by_ref_id(self, ref_id: str) -> Optional[Dict[str, Any]]:
        return excel_db.get_repair_by_ref_id(ref_id)

    def _save_raw(self, record: Dict[str, Any], is_edit: bool = False) -> Tuple[bool, str]:
        return excel_db.save_repair(record, is_edit=is_edit)

    def _delete_raw(self, record_id: str, deleted_by: Optional[Dict[str, Any]] = None) -> Tuple[bool, str]:
        return excel_db.delete_repair(record_id, deleted_by=deleted_by)

    def validate_repair_input(
        self,
        data: Dict[str, Any],
        is_edit: bool = False,
        current_id: Optional[str] = None,
        current_ref_id: Optional[str] = None
    ) -> Tuple[bool, str]:
        """Validates Repair Management input fields and unique manual Job Number."""
        return self._validate_ticket_input(data, is_edit=is_edit, current_id=current_id, current_ref_id=current_ref_id)

    def add_repair(self, data: Dict[str, Any], user_email: str = "admin@equipguard.io") -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Validates and persists a new repair job with manual Job Number & 14-day SLA."""
        return self._add_ticket(data, user_email=user_email)

    def update_repair(
        self,
        job_number: str,
        data: Dict[str, Any],
        user_email: str = "admin@equipguard.io"
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Updates an existing repair job with completion tracking and SLA enforcement."""
        return self._update_ticket(job_number, data, user_email=user_email)

    def delete_repair(
        self,
        job_number: str,
        user_email: str = "admin@equipguard.io",
        deleted_by: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, str]:
        """Archives and deletes a repair job into the Audit Recycle Bin."""
        return self._delete_ticket(job_number, user_email=user_email, deleted_by=deleted_by)

    def get_all_repairs_enriched(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        status: Optional[str] = None,
        as_of_date: Optional[date] = None
    ) -> List[Dict[str, Any]]:
        """Retrieves all repair jobs enriched with 14-day SLA and linked machine/sale metadata."""
        return self._get_all_tickets_enriched(
            start_date=start_date, end_date=end_date, status=status, as_of_date=as_of_date
        )


# Global Singleton Instance
repair_manager = RepairManager()
