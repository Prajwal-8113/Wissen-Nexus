import pyodbc
from django.db import DatabaseError
from rest_framework.exceptions import ParseError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from apps.site24x7.services.client import Site24x7APIError


def _first_message(value):
    if isinstance(value, dict):
        if "message" in value:
            return _first_message(value["message"])
        if "detail" in value:
            return _first_message(value["detail"])
        for nested in value.values():
            message = _first_message(nested)
            if message:
                return message
    elif isinstance(value, (list, tuple)):
        for nested in value:
            message = _first_message(nested)
            if message:
                return message
    elif value is not None:
        return str(value)
    return "The request could not be processed."


def api_exception_handler(exc, context):
    if isinstance(exc, (pyodbc.Error, DatabaseError)):
        return Response({"message": "The database is temporarily unavailable."}, status=503)
    if isinstance(exc, Site24x7APIError):
        return Response({"message": str(exc)}, status=502)
    if isinstance(exc, RuntimeError):
        return Response({"message": "The API is not fully configured. Check the backend settings."}, status=500)
    if isinstance(exc, ValueError):
        return Response({"message": str(exc)}, status=400)
    if isinstance(exc, ParseError):
        return Response({"message": "Invalid request body."}, status=400)

    response = drf_exception_handler(exc, context)
    if response is not None:
        response.data = {"message": _first_message(response.data)}
    return response
