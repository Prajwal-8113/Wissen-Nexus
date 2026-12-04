import logging

import pyodbc
from django.db import DatabaseError
from django.http import JsonResponse

from apps.site24x7.services.client import Site24x7APIError

logger = logging.getLogger(__name__)


class ApiExceptionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith("/api/"):
            response["Cache-Control"] = "no-store, max-age=0"
            response["Pragma"] = "no-cache"
        return response

    def process_exception(self, request, exception):
        if isinstance(exception, Site24x7APIError):
            return JsonResponse({"message": str(exception)}, status=502)
        if isinstance(exception, (pyodbc.Error, DatabaseError)):
            logger.error("SQL Server request failed.")
            return JsonResponse({"message": "The database is temporarily unavailable."}, status=503)
        if isinstance(exception, RuntimeError):
            logger.error("A required server setting or saved credential is unavailable.")
            return JsonResponse({"message": "The API is not fully configured. Check the backend settings."}, status=500)
        if isinstance(exception, ValueError):
            return JsonResponse({"message": str(exception)}, status=400)
        return None
