from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


def _health(request):
    return Response({"status": "ok"})


class HealthView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return _health(request)
