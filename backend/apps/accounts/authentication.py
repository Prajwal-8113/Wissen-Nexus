import pyodbc
from rest_framework.authentication import SessionAuthentication

from apps.core.services.database import get_connection


class NexusPrincipal:
    """Minimal authenticated principal backed by the existing Nexus user table."""

    is_authenticated = True
    is_anonymous = False

    def __init__(self, unique_id, username, is_admin=False):
        self.pk = str(unique_id)
        self.unique_id = str(unique_id)
        self.username = username
        self.is_admin = bool(is_admin)

    def __str__(self):
        return self.username


class NexusSessionAuthentication(SessionAuthentication):
    """Authenticate the existing Django session cookie and enforce Django CSRF."""

    def authenticate(self, request):
        # Enforce CSRF for public write endpoints too (signup and login).
        self.enforce_csrf(request)

        user_id = request.session.get("nexus_user_id")
        if not user_id:
            return None

        with get_connection() as connection:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT uniqueID, username, isAdmin FROM dbo.NexusUsers WHERE uniqueID = ?",
                user_id,
            )
            row = cursor.fetchone()

        if not row:
            request.session.flush()
            return None

        request._request.nexus_user_id = str(row[0])
        request._request.nexus_username = row[1]
        return NexusPrincipal(row[0], row[1], is_admin=bool(row[2])), None

    def authenticate_header(self, request):
        return "NexusSession"
