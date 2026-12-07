"""
Role-Based Permission & Master Admin Governance Module for EquipGuard.
Handles Master Admin verification, per-user CRUD permissions persisted in Excel,
Firebase user onboarding, and strict backend authorization checks.
"""

import copy
import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import config
from excel_database import excel_db
from firebase_auth import auth_service, resolve_user_profile

logger = logging.getLogger(__name__)

VALID_MODULES = {
    "claims": ("view", "add", "edit", "delete"),
    "repairs": ("view", "add", "edit", "delete"),
    "machines": ("view", "add", "edit", "delete"),
    "sales": ("view", "add", "edit", "delete"),
    "reports": ("view", "export"),
}


class PermissionManager:
    @staticmethod
    def _is_truthy(val: Any, default: bool = True) -> bool:
        if val is None or val == "":
            return default
        if isinstance(val, bool):
            return val
        return str(val).strip().lower() in ("true", "1", "yes", "on", "active")

    def is_master_admin(self, user_dict: Optional[Dict[str, Any]]) -> bool:
        """Returns True exclusively for fixed Master Admin emails (e.g. admin@equipguard.io)."""
        if not isinstance(user_dict, dict):
            return False
        email = str(user_dict.get("email") or "").strip().lower()
        master_list = [e.strip().lower() for e in getattr(config, "MASTER_ADMIN_EMAILS", ["admin@equipguard.io"])]
        return email in master_list

    def normalize_permissions(self, raw_perms: Any, role_level: str = "Staff") -> Dict[str, Dict[str, bool]]:
        """Normalizes a CRUD permission dictionary against a role preset."""
        presets = getattr(config, "DEFAULT_PERMISSION_PRESETS", {})
        base = presets.get(role_level) or presets.get("Staff") or {
            "claims": {"view": True, "add": True, "edit": True, "delete": False},
            "machines": {"view": True, "add": True, "edit": True, "delete": False},
            "sales": {"view": True, "add": True, "edit": True, "delete": False},
            "reports": {"view": True, "export": True},
        }
        result = copy.deepcopy(base)

        parsed = raw_perms
        if isinstance(parsed, str) and parsed.strip():
            try:
                parsed = json.loads(parsed)
            except Exception:
                parsed = {}

        if isinstance(parsed, dict):
            for mod, actions in VALID_MODULES.items():
                mod_vals = parsed.get(mod)
                if isinstance(mod_vals, dict):
                    for act in actions:
                        if act in mod_vals:
                            result[mod][act] = bool(mod_vals[act])

        if role_level == "Master Admin":
            return copy.deepcopy(presets.get("Master Admin", result))
        return result

    def _default_role_for_email(self, email: str) -> str:
        e_low = (email or "").strip().lower()
        master_list = [e.strip().lower() for e in getattr(config, "MASTER_ADMIN_EMAILS", [])]
        if e_low in master_list:
            return "Master Admin"
        if "yohan" in e_low or "imasha" in e_low:
            return "Staff"
        if "admin" in e_low or "officer" in e_low:
            return "Admin"
        return "Staff"

    def get_effective_user_access(self, user_dict: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Resolves live role level, active status, and full CRUD permissions for any signed-in user."""
        if not isinstance(user_dict, dict):
            return {
                "is_master_admin": False,
                "is_admin_role": False,
                "role_level": "Staff",
                "is_active": False,
                "permissions": self.normalize_permissions(None, "Staff"),
            }

        email = str(user_dict.get("email") or "").strip().lower()
        if self.is_master_admin(user_dict):
            return {
                "is_master_admin": True,
                "is_admin_role": True,
                "role_level": "Master Admin",
                "is_active": True,
                "permissions": self.normalize_permissions(None, "Master Admin"),
            }

        saved_rows = excel_db.get_user_permissions()
        matched = next(
            (r for r in saved_rows if str(r.get("User_Email", "")).strip().lower() == email),
            None,
        )

        if matched:
            role_level = str(matched.get("Role_Level") or "Staff").strip()
            if role_level == "Master Admin":
                role_level = "Admin"
            is_active = self._is_truthy(matched.get("Is_Active"), default=True)
            perms = self.normalize_permissions(matched.get("Permissions_JSON"), role_level)
            matched_name = str(matched.get("Display_Name") or "").strip() or None
        else:
            role_level = self._default_role_for_email(email)
            is_active = True
            perms = self.normalize_permissions(None, role_level)
            matched_name = None

        if not is_active:
            perms = {
                mod: {act: False for act in actions}
                for mod, actions in VALID_MODULES.items()
            }

        return {
            "is_master_admin": False,
            "is_admin_role": role_level in ("Master Admin", "Admin"),
            "role_level": role_level,
            "is_active": is_active,
            "display_name": matched_name,
            "permissions": perms,
        }

    def enrich_user_session(self, user_dict: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """Attaches live permission metadata & configured Display_Name onto a user session dictionary."""
        if not isinstance(user_dict, dict):
            return user_dict
        access = self.get_effective_user_access(user_dict)
        enriched = {
            **user_dict,
            "is_master_admin": access["is_master_admin"],
            "is_admin_role": access["is_admin_role"],
            "role_level": access["role_level"],
            "is_active": access["is_active"],
            "permissions": access["permissions"],
        }
        if not access["is_master_admin"] and access.get("display_name"):
            enriched["display_name"] = access["display_name"]
            enriched["profile_name"] = access["display_name"]
        return enriched

    def has_permission(self, user_dict: Optional[Dict[str, Any]], module: str, action: str) -> bool:
        """Strictly checks whether a user is active and permitted for `module`.`action`."""
        if not isinstance(user_dict, dict):
            return False
        access = self.get_effective_user_access(user_dict)
        if not access["is_active"]:
            return False
        if access["is_master_admin"]:
            return True
        return bool(access["permissions"].get(module, {}).get(action, False))

    def list_all_users_with_permissions(self) -> List[Dict[str, Any]]:
        """Returns combined directory of Master Admin, default accounts, and custom managed users."""
        saved_rows = excel_db.get_user_permissions()
        by_email: Dict[str, Dict[str, Any]] = {}

        # Seed default built-in profiles cleanly for display
        builtin_defaults = [
            ("admin@equipguard.io", "Master Admin", "Master Admin"),
            ("yohan@equipguard.io", "Yohan", "Staff"),
            ("imasha@equipguard.io", "Imasha", "Staff"),
        ]
        for b_email, b_name, b_role in builtin_defaults:
            by_email[b_email] = {
                "User_Email": b_email,
                "Display_Name": b_name,
                "Role_Level": b_role,
                "permissions": self.normalize_permissions(None, b_role),
                "Is_Active": True,
                "is_master_admin": b_role == "Master Admin",
                "Created_By": "system",
                "Updated_At": "",
            }

        for row in saved_rows:
            email = str(row.get("User_Email") or "").strip().lower()
            if not email:
                continue
            is_master = email in [e.strip().lower() for e in getattr(config, "MASTER_ADMIN_EMAILS", [])]
            role_level = "Master Admin" if is_master else (str(row.get("Role_Level") or "Staff").strip() or "Staff")
            if role_level == "Master Admin" and not is_master:
                role_level = "Admin"
            disp = str(row.get("Display_Name") or email.split("@")[0].title()).strip()
            by_email[email] = {
                "User_Email": email,
                "Display_Name": disp,
                "Role_Level": role_level,
                "permissions": self.normalize_permissions(row.get("Permissions_JSON"), role_level),
                "Is_Active": True if is_master else self._is_truthy(row.get("Is_Active"), default=True),
                "is_master_admin": is_master,
                "Created_By": str(row.get("Created_By") or ""),
                "Created_At": str(row.get("Created_At") or ""),
                "Updated_At": str(row.get("Updated_At") or ""),
            }

        users = list(by_email.values())
        users.sort(key=lambda u: (0 if u["is_master_admin"] else (1 if u["Role_Level"] == "Admin" else 2), u["Display_Name"].lower()))
        return users

    def save_user_permissions(
        self,
        payload: Dict[str, Any],
        actor_user: Optional[Dict[str, Any]],
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Creates a Firebase login (if requested) and saves CRUD permissions in Google Drive (Master Admin only)."""
        if not self.is_master_admin(actor_user):
            return False, "Permission denied: Only Master Admin can manage users and permissions.", None

        email = str(payload.get("User_Email") or payload.get("email") or "").strip().lower()
        if not email or "@" not in email:
            return False, "A valid User Email address is required.", None

        master_list = [e.strip().lower() for e in getattr(config, "MASTER_ADMIN_EMAILS", [])]
        if email in master_list:
            return False, "Master Admin account always keeps full system access and cannot be restricted.", None

        display_name = str(payload.get("Display_Name") or payload.get("display_name") or "").strip()
        if not display_name:
            prof, _ = resolve_user_profile(email, "")
            display_name = prof

        role_level = str(payload.get("Role_Level") or "Staff").strip()
        if role_level not in ("Admin", "Staff", "Custom"):
            role_level = "Staff"
        if role_level == "Custom":
            role_level = "Staff"

        is_active = self._is_truthy(payload.get("Is_Active"), default=True)
        perms = self.normalize_permissions(payload.get("permissions") or payload.get("Permissions_JSON"), role_level)

        create_firebase = bool(payload.get("create_in_firebase"))
        password = str(payload.get("password") or "")
        fb_note = ""
        if create_firebase or password:
            ok_fb, msg_fb, _ = auth_service.create_user(email, password, display_name)
            if not ok_fb:
                if "already exists" not in msg_fb.lower():
                    return False, msg_fb, None
                fb_note = " (linked to existing Firebase login)"
            else:
                fb_note = " (Firebase login created)"

        now_iso = datetime.now().isoformat()
        actor_email = str((actor_user or {}).get("email") or "admin@equipguard.io").strip().lower()

        record = {
            "User_Email": email,
            "Display_Name": display_name,
            "Role_Level": role_level,
            "Permissions_JSON": json.dumps(perms),
            "Is_Active": "true" if is_active else "false",
            "Created_By": actor_email,
            "Created_At": now_iso,
            "Updated_At": now_iso,
        }
        ok_save, save_msg = excel_db.save_user_permission(record)
        if not ok_save:
            return False, save_msg, None

        excel_db.log_activity(
            user_email=actor_email,
            action="User Permissions Updated",
            device_id=email,
            details=f"Master Admin set {display_name} ({email}) as {role_level} [Active={is_active}]{fb_note}."
        )
        return True, f"Saved permissions for {display_name} ({email}){fb_note}.", {**record, "permissions": perms}


# Global Singleton Instance
permission_manager = PermissionManager()
