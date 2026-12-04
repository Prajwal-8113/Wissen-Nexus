import uuid
from datetime import datetime, timezone

from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.core.services.database import get_connection
from .serializers import DataSourcePayloadSerializer
from .services.datasource_service import datasource_response_new, encrypt_secret_value, encrypt_secrets
from apps.site24x7.services.client import Site24x7APIError, persist_site24x7_metrics, test_site24x7_connection
from .throttles import DatasourceWriteThrottle


def _datasource_collection(request):
    if request.method == "GET":
        with get_connection() as connection:
            cursor = connection.cursor()
            cursor.execute(
                """SELECT UniqueID, displayName, provider, endpoint, logoUrl, settingsJson,
                          secretsEncrypted, CATO_API_KEY, CATO_ACCOUNT_ID, CATO_SITE_IDS,
                          SITE24X7_ACCESS_TOKEN, SOLARWINDS_USERNAME, updatedAt
                   FROM dbo.NexusDataSources
                   WHERE ownerUniqueID = ?
                   ORDER BY updatedAt DESC""",
                request.user.unique_id,
            )
            datasources = [datasource_response_new(row) for row in cursor.fetchall()]
        return Response({"datasources": datasources})

    serializer = DataSourcePayloadSerializer(
        data=request.data,
        context={"user_id": request.user.unique_id},
    )
    serializer.is_valid(raise_exception=True)
    user_id, name, provider, endpoint, secret, account_id, site_ids = serializer.validated_data["validated_payload"]

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    datasource_id = str(uuid.uuid4())
    access_token = monitors = None
    if provider == "Site24x7":
        try:
            access_token, monitors = test_site24x7_connection(secret, endpoint)
        except Site24x7APIError as error:
            return Response({"message": str(error)}, status=400)

    with get_connection() as connection:
        cursor = connection.cursor()
        if provider == "Cato":
            cursor.execute(
                """INSERT INTO dbo.NexusDataSources
                    (UniqueID,ownerUniqueID,displayName,provider,endpoint,logoUrl,settingsJson,secretsEncrypted,
                     CATO_API_URL,CATO_API_KEY,CATO_ACCOUNT_ID,CATO_SITE_IDS,createdAt,updatedAt)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                datasource_id, user_id, name, provider, endpoint, None, None, None,
                endpoint, encrypt_secret_value(secret), account_id, site_ids, now, now,
            )
            settings = {"accountId": account_id, "siteIds": site_ids}
        elif provider == "Site24x7":
            encrypted = encrypt_secrets(secret)
            cursor.execute(
                """INSERT INTO dbo.NexusDataSources
                    (UniqueID,ownerUniqueID,displayName,provider,endpoint,logoUrl,settingsJson,secretsEncrypted,
                     SITE24X7_ENDPOINT,SITE24X7_ACCESS_TOKEN,createdAt,updatedAt)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                datasource_id, user_id, name, provider, endpoint, None, None, encrypted,
                endpoint, None, now, now,
            )
            persist_site24x7_metrics(cursor, datasource_id, monitors, access_token, endpoint, now)
            settings = {}
        elif provider == "Solarwinds":
            cursor.execute(
                """INSERT INTO dbo.NexusDataSources
                    (UniqueID,ownerUniqueID,displayName,provider,endpoint,logoUrl,settingsJson,secretsEncrypted,
                     SOLARWINDS_ENDPOINT,SOLARWINDS_USERNAME,SOLARWINDS_PASSWORD,createdAt,updatedAt)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                datasource_id, user_id, name, provider, endpoint, None, None, None,
                endpoint, encrypt_secret_value(secret), encrypt_secret_value(account_id), now, now,
            )
            settings = {}
        else:
            return Response({"message": "Unsupported data source."}, status=400)
        connection.commit()

    response = {
        "id": datasource_id,
        "databaseId": True,
        "name": name,
        "type": provider,
        "endpoint": endpoint,
        "logoUrl": None,
        "settings": settings,
        "configuredAt": now.isoformat(sep=" ", timespec="seconds"),
    }
    if provider != "Site24x7":
        response["demoData"] = {"hosts": 3, "metrics": 12, "status": "Demo data imported"}
    return Response({"datasource": response}, status=201)


def _datasource_detail(request, datasource_id):
    datasource_id = str(datasource_id)
    user_id = request.user.unique_id

    if request.method == "DELETE":
        with get_connection() as connection:
            cursor = connection.cursor()
            cursor.execute(
                "DELETE FROM dbo.NexusDataSources WHERE UniqueID = ? AND ownerUniqueID = ?",
                datasource_id,
                user_id,
            )
            if cursor.rowcount == 0:
                return Response({"message": "Data source was not found."}, status=404)
            connection.commit()
        return Response({"message": "Data source deleted."})

    serializer = DataSourcePayloadSerializer(
        data=request.data,
        context={"user_id": user_id},
    )
    serializer.is_valid(raise_exception=True)
    validated = serializer.validated_data["validated_payload"]
    validated_user_id, name, provider, endpoint, secret, account_id, site_ids = validated

    access_token = monitors = None
    if provider == "Site24x7":
        try:
            access_token, monitors = test_site24x7_connection(secret, endpoint)
        except Site24x7APIError as error:
            return Response({"message": str(error)}, status=400)

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT 1 FROM dbo.NexusDataSources WHERE UniqueID = ? AND ownerUniqueID = ?",
            datasource_id,
            validated_user_id,
        )
        if not cursor.fetchone():
            return Response({"message": "Data source was not found."}, status=404)

        if provider == "Cato":
            cursor.execute(
                """UPDATE dbo.NexusDataSources
                   SET displayName=?,provider=?,endpoint=?,CATO_API_URL=?,CATO_API_KEY=?,
                       CATO_ACCOUNT_ID=?,CATO_SITE_IDS=?,updatedAt=?
                   WHERE UniqueID=? AND ownerUniqueID=?""",
                name, provider, endpoint, endpoint, encrypt_secret_value(secret),
                account_id, site_ids, now, datasource_id, validated_user_id,
            )
            settings = {"accountId": account_id, "siteIds": site_ids}
        elif provider == "Site24x7":
            encrypted = encrypt_secrets(secret)
            cursor.execute(
                """UPDATE dbo.NexusDataSources
                   SET displayName=?,provider=?,endpoint=?,secretsEncrypted=?,
                       SITE24X7_ENDPOINT=?,SITE24X7_ACCESS_TOKEN=NULL,updatedAt=?
                   WHERE UniqueID=? AND ownerUniqueID=?""",
                name, provider, endpoint, encrypted, endpoint, now, datasource_id, validated_user_id,
            )
            persist_site24x7_metrics(cursor, datasource_id, monitors, access_token, endpoint, now)
            settings = {}
        elif provider == "Solarwinds":
            cursor.execute(
                """UPDATE dbo.NexusDataSources
                   SET displayName=?,provider=?,endpoint=?,SOLARWINDS_ENDPOINT=?,
                       SOLARWINDS_USERNAME=?,SOLARWINDS_PASSWORD=?,updatedAt=?
                   WHERE UniqueID=? AND ownerUniqueID=?""",
                name, provider, endpoint, endpoint, encrypt_secret_value(secret),
                encrypt_secret_value(account_id), now, datasource_id, validated_user_id,
            )
            settings = {}
        else:
            return Response({"message": "Unsupported data source."}, status=400)
        connection.commit()

    response = {
        "id": datasource_id,
        "databaseId": True,
        "name": name,
        "type": provider,
        "endpoint": endpoint,
        "logoUrl": None,
        "settings": settings,
        "configuredAt": now.isoformat(sep=" ", timespec="seconds"),
    }
    if provider != "Site24x7":
        response["demoData"] = {"hosts": 3, "metrics": 12, "status": "Demo data imported"}
    return Response({"datasource": response})


class DatasourceCollectionView(APIView):
    throttle_classes = [UserRateThrottle, DatasourceWriteThrottle]

    def get(self, request):
        return _datasource_collection(request)

    def post(self, request):
        return _datasource_collection(request)


class DatasourceDetailView(APIView):
    throttle_classes = [UserRateThrottle, DatasourceWriteThrottle]

    def post(self, request, datasource_id):
        return _datasource_detail(request, datasource_id)

    def put(self, request, datasource_id):
        return _datasource_detail(request, datasource_id)

    def delete(self, request, datasource_id):
        return _datasource_detail(request, datasource_id)
