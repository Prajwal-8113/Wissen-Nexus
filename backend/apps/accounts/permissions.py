from rest_framework.permissions import BasePermission


class IsNexusAdmin(BasePermission):
    """Allow only authenticated accounts whose database role is administrator."""

    message = "Administrator access is required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            getattr(user, "is_authenticated", False)
            and getattr(user, "is_admin", False)
        )
