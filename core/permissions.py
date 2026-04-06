# core/permissions.py
# ── Role-based permission classes ────────────────────────────
#
# Role hierarchy:  viewer < analyst < admin
#
# Usage in views:
#   permission_classes = [IsAdmin]
#   permission_classes = [IsAnalyst]
#   permission_classes = [IsViewer]

from rest_framework.permissions import BasePermission


class IsActive(BasePermission):
    """Base: user must be authenticated and active."""
    message = "Account inactive or unauthenticated."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_active
        )


class IsViewer(IsActive):
    """viewer, analyst, admin — basic read access."""
    message = "Authentication required."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and \
               request.user.role in ('viewer', 'analyst', 'admin')


class IsAnalyst(IsActive):
    """analyst and admin — analytics access."""
    message = "Analyst or Admin role required."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and \
               request.user.role in ('analyst', 'admin')


class IsAdmin(IsActive):
    """admin only — full management access."""
    message = "Admin role required."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and \
               request.user.role == 'admin'


class IsAdminOrReadOnly(IsActive):
    """
    Safe HTTP methods (GET/HEAD/OPTIONS) → viewer/analyst/admin
    Unsafe methods (POST/PUT/PATCH/DELETE) → admin only
    """
    message = "Admin role required to modify data."

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.method in ('GET', 'HEAD', 'OPTIONS'):
            return request.user.role in ('viewer', 'analyst', 'admin')
        return request.user.role == 'admin'
