import uuid
from datetime import datetime, timezone

import pyodbc
from django.middleware.csrf import get_token
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from werkzeug.security import check_password_hash, generate_password_hash

from apps.core.services.database import get_connection
from .permissions import IsNexusAdmin
from .serializers import LoginSerializer, SignupSerializer
from .throttles import LoginThrottle, SignupThrottle


def _csrf(request):
    return Response({"csrfToken": get_token(request._request)})


def _signup(request):
    serializer = SignupSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    username = serializer.validated_data["username"]
    password = serializer.validated_data["password"]
    unique_id = str(uuid.uuid4())

    try:
        with get_connection() as connection:
            cursor = connection.cursor()
            cursor.execute(
                "INSERT INTO dbo.NexusUsers (uniqueID, username, passwordHash, createdAt) VALUES (?, ?, ?, ?)",
                unique_id,
                username,
                generate_password_hash(password),
                datetime.now(timezone.utc).replace(tzinfo=None),
            )
            connection.commit()
    except pyodbc.IntegrityError:
        return Response(
            {"message": "Unable to create this account. Try another username."},
            status=409,
        )

    return Response({"uniqueID": unique_id, "username": username}, status=201)


def _login(request):
    serializer = LoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    username = serializer.validated_data["username"]
    password = serializer.validated_data["password"]

    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT uniqueID, username, passwordHash, isAdmin FROM dbo.NexusUsers WHERE username = ?",
            username,
        )
        row = cursor.fetchone()

    if not row or not check_password_hash(row[2], password):
        return Response({"message": "Invalid username or password."}, status=401)

    is_admin = bool(row[3])
    request.session.flush()
    request.session["nexus_user_id"] = str(row[0])
    request.session.set_expiry(60 * 60 if is_admin else 60 * 60 * 8)
    return Response({"uniqueID": str(row[0]), "username": row[1], "isAdmin": is_admin})


def _logout(request):
    request.session.flush()
    return Response({"message": "Signed out."})


def _me(request):
    return Response({
        "uniqueID": request.user.unique_id,
        "username": request.user.username,
        "isAdmin": bool(request.user.is_admin),
    })


class CsrfView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return _csrf(request)


class SignupView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [SignupThrottle]

    def post(self, request):
        return _signup(request)


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [LoginThrottle]

    def post(self, request):
        return _login(request)


class AdminSessionView(APIView):
    permission_classes = [IsNexusAdmin]

    def get(self, request):
        return Response({"uniqueID": request.user.unique_id, "isAdmin": True})


class LogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        return _logout(request)


class MeView(APIView):
    def get(self, request):
        return _me(request)
