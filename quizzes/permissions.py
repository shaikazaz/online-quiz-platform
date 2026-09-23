from rest_framework import permissions


class IsAdminRole(permissions.BasePermission):
    """
    Anyone (even anonymous) can read (GET/HEAD/OPTIONS).
    Only users with role=admin (or Django superusers) can write.
    """

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (user.is_superuser or getattr(user, "role", None) == "admin")
        )


class IsOwner(permissions.BasePermission):
    """Object-level check: a student may only touch their own Attempt."""

    def has_object_permission(self, request, view, obj):
        return obj.user_id == request.user.id
