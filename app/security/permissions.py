"""
Lightweight role/permission system.

Kept intentionally simple (role -> set of permission strings) rather than a
full RBAC engine, since a single-operator userbot rarely needs more — but
it's structured so a `Role` table could replace the static map later without
touching call sites.
"""
from __future__ import annotations

from enum import Enum


class Permission(str, Enum):
    VIEW_DASHBOARD = "dashboard:view"
    MANAGE_SESSIONS = "sessions:manage"
    MANAGE_PLUGINS = "plugins:manage"
    MANAGE_DIAMONDS = "diamonds:manage"
    VIEW_LOGS = "logs:view"
    MANAGE_SETTINGS = "settings:manage"
    ADMIN = "admin:*"


class Role(str, Enum):
    OWNER = "owner"
    OPERATOR = "operator"
    VIEWER = "viewer"


ROLE_PERMISSIONS: dict[Role, set[Permission]] = {
    Role.OWNER: set(Permission),  # everything, including ADMIN
    Role.OPERATOR: {
        Permission.VIEW_DASHBOARD,
        Permission.MANAGE_SESSIONS,
        Permission.MANAGE_PLUGINS,
        Permission.MANAGE_DIAMONDS,
        Permission.VIEW_LOGS,
    },
    Role.VIEWER: {
        Permission.VIEW_DASHBOARD,
        Permission.VIEW_LOGS,
    },
}


def has_permission(role: Role, permission: Permission) -> bool:
    granted = ROLE_PERMISSIONS.get(role, set())
    return Permission.ADMIN in granted or permission in granted


def require_permission(role: Role, permission: Permission) -> None:
    from app.utils.exceptions import PermissionDeniedError

    if not has_permission(role, permission):
        raise PermissionDeniedError(f"Role '{role.value}' lacks permission '{permission.value}'")
