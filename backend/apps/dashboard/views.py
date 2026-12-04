from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsNexusAdmin
from apps.core.services.database import get_connection


def _dashboard_overview(request):
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """SELECT UniqueID, displayName, provider, updatedAt
               FROM dbo.NexusDataSources
               WHERE ownerUniqueID = ?
               ORDER BY updatedAt DESC, UniqueID""",
            request.user.unique_id,
        )
        datasource_rows = cursor.fetchall()

        cursor.execute(
            """WITH LatestMetrics AS (
                SELECT m.datasourceID,m.monitorID,m.metricName,m.metricValue,m.status,m.recordedAt,
                    ROW_NUMBER() OVER (
                        PARTITION BY m.datasourceID,m.monitorID,m.metricName
                        ORDER BY m.recordedAt DESC,m.metricID DESC
                    ) AS readingRank
                FROM dbo.NexusSite24x7Metrics m
                INNER JOIN dbo.NexusDataSources s ON s.UniqueID=m.datasourceID
                WHERE s.ownerUniqueID=? AND s.provider=? AND m.monitorID IS NOT NULL)
               SELECT COUNT(CASE WHEN metricName='Monitor status' THEN 1 END),
                      COALESCE(SUM(CASE WHEN metricName='Monitor status' AND status='UP' THEN 1 ELSE 0 END),0),
                      COALESCE(SUM(CASE WHEN metricName='Monitor status' AND status<>'UP' THEN 1 ELSE 0 END),0),
                      AVG(CASE WHEN metricName='Availability' THEN metricValue END),MAX(recordedAt)
               FROM LatestMetrics WHERE readingRank=1""",
            request.user.unique_id,
            "Site24x7",
        )
        row = cursor.fetchone()

        cursor.execute(
            """SELECT
                   COUNT(CASE WHEN m.status = 'UP' THEN 1 END),
                   COUNT(CASE WHEN m.status = 'DOWN' THEN 1 END),
                   COUNT(CASE WHEN m.status IN ('UP', 'DOWN') THEN 1 END),
                   COUNT(DISTINCT CASE WHEN m.status IN ('UP', 'DOWN') THEN m.monitorID END)
               FROM dbo.NexusSite24x7Metrics m
               INNER JOIN dbo.NexusDataSources s ON s.UniqueID = m.datasourceID
               WHERE s.ownerUniqueID = ? AND s.provider = ?
                 AND m.metricName = 'Monitor status'
                 AND m.recordedAt >= DATEADD(hour, -24, SYSUTCDATETIME())""",
            request.user.unique_id,
            "Site24x7",
        )
        status_sample_row = cursor.fetchone()

        cursor.execute(
            """WITH LatestMetrics AS (
                   SELECT m.datasourceID, m.monitorID, m.hostName, m.metricName,
                          m.metricValue, m.unit, m.status, m.recordedAt,
                          ROW_NUMBER() OVER (
                              PARTITION BY m.datasourceID, m.monitorID, m.metricName
                              ORDER BY m.recordedAt DESC, m.metricID DESC
                          ) AS readingRank
                   FROM dbo.NexusSite24x7Metrics m
                   INNER JOIN dbo.NexusDataSources s ON s.UniqueID = m.datasourceID
                   WHERE s.ownerUniqueID = ? AND s.provider = ? AND m.monitorID IS NOT NULL
               )
               SELECT datasourceID, monitorID, hostName, metricName, metricValue,
                      unit, status, recordedAt
               FROM LatestMetrics
               WHERE readingRank = 1
               ORDER BY hostName, metricName""",
            request.user.unique_id,
            "Site24x7",
        )
        metric_rows = cursor.fetchall()

    datasources = [
        {
            "id": str(source[0]),
            "name": source[1],
            "type": source[2],
            "updatedAt": source[3].isoformat(sep=" ", timespec="seconds") if source[3] else None,
        }
        for source in datasource_rows
    ]
    metrics = [
        {
            "datasourceId": str(metric[0]),
            "monitorId": metric[1],
            "host": metric[2],
            "name": metric[3],
            "value": metric[4],
            "unit": metric[5],
            "status": metric[6],
            "recordedAt": metric[7].isoformat(sep=" ", timespec="seconds"),
        }
        for metric in metric_rows
    ]
    up_samples, down_samples, status_samples, covered_monitors = (int(value or 0) for value in status_sample_row)
    observed_availability = (
        round(up_samples * 100 / status_samples, 2)
        if status_samples
        else None
    )
    return Response({
        "monitors": {"total": row[0], "up": row[1], "alerts": row[2]},
        "availability": round(row[3], 1) if row[3] is not None else None,
        "observedAvailability": observed_availability,
        "availabilitySamples": status_samples,
        "availabilityCoveredMonitors": covered_monitors,
        "lastSyncedAt": row[4].isoformat(sep=" ", timespec="seconds") if row[4] else None,
        "dataSources": datasources,
        "metrics": metrics,
    })


def _datasource_analysis(request, datasource_id):
    datasource_id = str(datasource_id)
    user_id = request.user.unique_id
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT displayName,provider FROM dbo.NexusDataSources WHERE UniqueID=? AND ownerUniqueID=?",
            datasource_id,
            user_id,
        )
        source = cursor.fetchone()
        if not source:
            return Response({"message": "Data source was not found."}, status=404)
        if source[1] != "Site24x7":
            return Response(
                {"message": "Analysis is currently available for Site24x7 data sources."},
                status=400,
            )
        cursor.execute(
            """WITH LatestMetrics AS (
                SELECT monitorID,hostName,metricName,metricValue,unit,status,recordedAt,
                    ROW_NUMBER() OVER (
                        PARTITION BY monitorID,metricName
                        ORDER BY recordedAt DESC,metricID DESC
                    ) AS readingRank
                FROM dbo.NexusSite24x7Metrics
                WHERE datasourceID=? AND monitorID IS NOT NULL)
               SELECT hostName,metricName,metricValue,unit,status,recordedAt
               FROM LatestMetrics WHERE readingRank=1 ORDER BY hostName,metricName""",
            datasource_id,
        )
        metrics = [
            {
                "host": row[0],
                "name": row[1],
                "value": row[2],
                "unit": row[3],
                "status": row[4],
                "recordedAt": row[5].isoformat(sep=" ", timespec="seconds"),
            }
            for row in cursor.fetchall()
        ]
        cursor.execute(
            "SELECT MAX(recordedAt) FROM dbo.NexusSite24x7Metrics WHERE datasourceID=? AND monitorID IS NOT NULL",
            datasource_id,
        )
        synced = cursor.fetchone()[0]

    return Response({
        "datasource": {
            "id": datasource_id,
            "name": source[0],
            "lastSyncedAt": synced.isoformat(sep=" ", timespec="seconds") if synced else None,
        },
        "metrics": metrics,
    })



def _admin_overview(request):
    hour_bucket = "DATEADD(hour, DATEDIFF(hour, 0, m.recordedAt), 0)"
    cutoff = "DATEADD(hour, -23, GETUTCDATE())"

    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """SELECT COUNT(*), COALESCE(SUM(CASE WHEN isAdmin = 1 THEN 1 ELSE 0 END), 0)
               FROM dbo.NexusUsers"""
        )
        user_row = cursor.fetchone()

        cursor.execute(
            """SELECT provider, COUNT(*)
               FROM dbo.NexusDataSources
               GROUP BY provider
               ORDER BY provider"""
        )
        providers = [{"name": row[0], "count": int(row[1])} for row in cursor.fetchall()]

        cursor.execute(
            """SELECT TOP (8) s.displayName, s.provider, u.username, s.updatedAt
               FROM dbo.NexusDataSources s
               LEFT JOIN dbo.NexusUsers u ON u.uniqueID = s.ownerUniqueID
               ORDER BY s.updatedAt DESC, s.UniqueID DESC"""
        )
        recent_sources = [
            {
                "name": row[0],
                "provider": row[1],
                "owner": row[2] or "Unknown account",
                "updatedAt": row[3].isoformat(sep=" ", timespec="seconds") if row[3] else None,
            }
            for row in cursor.fetchall()
        ]

        cursor.execute(
            """WITH LatestMetrics AS (
                   SELECT m.datasourceID, m.monitorID, m.metricName, m.metricValue,
                          m.status, m.recordedAt,
                          ROW_NUMBER() OVER (
                              PARTITION BY m.datasourceID, m.monitorID, m.metricName
                              ORDER BY m.recordedAt DESC, m.metricID DESC
                          ) AS readingRank
                   FROM dbo.NexusSite24x7Metrics m
                   INNER JOIN dbo.NexusDataSources s ON s.UniqueID = m.datasourceID
                   WHERE s.provider = ? AND m.monitorID IS NOT NULL
               )
               SELECT COUNT(CASE WHEN metricName = 'Monitor status' THEN 1 END),
                      COALESCE(SUM(CASE WHEN metricName = 'Monitor status' AND status = 'UP' THEN 1 ELSE 0 END), 0),
                      COALESCE(SUM(CASE WHEN metricName = 'Monitor status' AND status = 'DOWN' THEN 1 ELSE 0 END), 0),
                      COALESCE(SUM(CASE WHEN metricName = 'Monitor status' AND status NOT IN ('UP', 'DOWN') THEN 1 ELSE 0 END), 0),
                      AVG(CASE WHEN metricName = 'Availability' THEN metricValue END),
                      MAX(recordedAt)
               FROM LatestMetrics
               WHERE readingRank = 1""",
            "Site24x7",
        )
        monitor_row = cursor.fetchone()

        cursor.execute(
            f"""SELECT {hour_bucket} AS bucketAt, AVG(m.metricValue) AS averageAvailability,
                       COUNT(*) AS readingCount
                FROM dbo.NexusSite24x7Metrics m
                INNER JOIN dbo.NexusDataSources s ON s.UniqueID = m.datasourceID
                WHERE s.provider = ? AND m.metricName = 'Availability'
                  AND m.monitorID IS NOT NULL AND m.recordedAt >= {cutoff}
                GROUP BY {hour_bucket}
                ORDER BY bucketAt""",
            "Site24x7",
        )
        availability_history = [
            {
                "at": row[0].isoformat(sep=" ", timespec="seconds"),
                "value": round(float(row[1]), 2),
                "readings": int(row[2]),
            }
            for row in cursor.fetchall()
        ]

        cursor.execute(
            f"""WITH BucketedStatus AS (
                    SELECT m.datasourceID, m.monitorID, m.status, {hour_bucket} AS bucketAt,
                           ROW_NUMBER() OVER (
                               PARTITION BY m.datasourceID, m.monitorID, {hour_bucket}
                               ORDER BY m.recordedAt DESC, m.metricID DESC
                           ) AS readingRank
                    FROM dbo.NexusSite24x7Metrics m
                    INNER JOIN dbo.NexusDataSources s ON s.UniqueID = m.datasourceID
                    WHERE s.provider = ? AND m.metricName = 'Monitor status'
                      AND m.monitorID IS NOT NULL AND m.recordedAt >= {cutoff}
                )
                SELECT bucketAt,
                       SUM(CASE WHEN status = 'UP' THEN 1 ELSE 0 END) AS upCount,
                       SUM(CASE WHEN status = 'DOWN' THEN 1 ELSE 0 END) AS downCount,
                       SUM(CASE WHEN status NOT IN ('UP', 'DOWN') THEN 1 ELSE 0 END) AS unknownCount
                FROM BucketedStatus
                WHERE readingRank = 1
                GROUP BY bucketAt
                ORDER BY bucketAt""",
            "Site24x7",
        )
        health_history = [
            {
                "at": row[0].isoformat(sep=" ", timespec="seconds"),
                "up": int(row[1] or 0),
                "down": int(row[2] or 0),
                "unknown": int(row[3] or 0),
            }
            for row in cursor.fetchall()
        ]

    def to_iso(value):
        return value.isoformat(sep=" ", timespec="seconds") if value else None

    return Response({
        "accounts": {
            "total": int(user_row[0] or 0),
            "admins": int(user_row[1] or 0),
        },
        "dataSources": {
            "total": sum(provider["count"] for provider in providers),
            "byProvider": providers,
            "recent": recent_sources,
        },
        "monitoring": {
            "monitors": {
                "total": int(monitor_row[0] or 0),
                "up": int(monitor_row[1] or 0),
                "down": int(monitor_row[2] or 0),
                "unknown": int(monitor_row[3] or 0),
            },
            "availability": round(float(monitor_row[4]), 1) if monitor_row[4] is not None else None,
            "lastSyncedAt": to_iso(monitor_row[5]),
            "history": {
                "availability": availability_history,
                "health": health_history,
                "hours": 24,
            },
        },
    })


def _admin_analysis(request):
    day_bucket = "DATEADD(day, DATEDIFF(day, 0, m.recordedAt), 0)"
    cutoff = "DATEADD(month, -3, SYSUTCDATETIME())"

    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            f"""SELECT s.UniqueID, s.displayName, s.provider, u.username,
                       COUNT(m.metricID),
                       COUNT(DISTINCT CASE WHEN m.metricName = 'Monitor status' THEN m.monitorID END),
                       COALESCE(SUM(CASE WHEN m.metricName = 'Monitor status' AND m.status = 'UP' THEN 1 ELSE 0 END), 0),
                       COALESCE(SUM(CASE WHEN m.metricName = 'Monitor status' AND m.status = 'DOWN' THEN 1 ELSE 0 END), 0),
                       COALESCE(SUM(CASE WHEN m.metricName = 'Monitor status' AND m.status NOT IN ('UP', 'DOWN') THEN 1 ELSE 0 END), 0),
                       AVG(CASE WHEN m.metricName = 'Availability' THEN m.metricValue END),
                       MIN(m.recordedAt), MAX(m.recordedAt)
                FROM dbo.NexusDataSources s
                LEFT JOIN dbo.NexusUsers u ON u.uniqueID = s.ownerUniqueID
                LEFT JOIN dbo.NexusSite24x7Metrics m
                  ON m.datasourceID = s.UniqueID AND m.recordedAt >= {cutoff}
                GROUP BY s.UniqueID, s.displayName, s.provider, u.username
                ORDER BY s.displayName, s.UniqueID"""
        )
        source_analysis = [
            {
                "id": str(row[0]),
                "name": row[1],
                "provider": row[2],
                "owner": row[3] or "Unknown account",
                "metricReadings": int(row[4] or 0),
                "monitorCount": int(row[5] or 0),
                "upReadings": int(row[6] or 0),
                "downReadings": int(row[7] or 0),
                "unknownReadings": int(row[8] or 0),
                "availability": round(float(row[9]), 2) if row[9] is not None else None,
                "firstReadingAt": row[10].isoformat(sep=" ", timespec="seconds") if row[10] else None,
                "lastReadingAt": row[11].isoformat(sep=" ", timespec="seconds") if row[11] else None,
                "hasTelemetry": int(row[4] or 0) > 0,
            }
            for row in cursor.fetchall()
        ]

        cursor.execute(
            f"""SELECT {day_bucket} AS bucketAt, AVG(m.metricValue), MIN(m.metricValue),
                       MAX(m.metricValue), COUNT(*)
                FROM dbo.NexusSite24x7Metrics m
                INNER JOIN dbo.NexusDataSources s ON s.UniqueID = m.datasourceID
                WHERE s.provider = ? AND m.metricName = 'Availability'
                  AND m.monitorID IS NOT NULL AND m.recordedAt >= {cutoff}
                GROUP BY {day_bucket}
                ORDER BY bucketAt""",
            "Site24x7",
        )
        availability = [
            {
                "at": row[0].isoformat(sep=" ", timespec="seconds"),
                "average": round(float(row[1]), 2),
                "minimum": round(float(row[2]), 2),
                "maximum": round(float(row[3]), 2),
                "readings": int(row[4]),
            }
            for row in cursor.fetchall()
        ]

        cursor.execute(
            f"""SELECT {day_bucket} AS bucketAt, AVG(m.metricValue), MAX(m.metricValue), COUNT(*)
                FROM dbo.NexusSite24x7Metrics m
                INNER JOIN dbo.NexusDataSources s ON s.UniqueID = m.datasourceID
                WHERE s.provider = ? AND m.metricName = 'Response time'
                  AND m.monitorID IS NOT NULL AND m.recordedAt >= {cutoff}
                GROUP BY {day_bucket}
                ORDER BY bucketAt""",
            "Site24x7",
        )
        response_time = [
            {
                "at": row[0].isoformat(sep=" ", timespec="seconds"),
                "averageMs": round(float(row[1]), 2),
                "maximumMs": round(float(row[2]), 2),
                "readings": int(row[3]),
            }
            for row in cursor.fetchall()
        ]

        cursor.execute(
            f"""SELECT CASE WHEN m.metricValue >= 100 THEN 9
                                  ELSE CONVERT(int, FLOOR(m.metricValue / 10.0)) END AS binIndex,
                       COUNT_BIG(*)
                FROM dbo.NexusSite24x7Metrics m
                INNER JOIN dbo.NexusDataSources s ON s.UniqueID = m.datasourceID
                WHERE s.provider = ? AND m.metricName = 'Availability'
                  AND m.monitorID IS NOT NULL AND m.recordedAt >= {cutoff}
                GROUP BY CASE WHEN m.metricValue >= 100 THEN 9
                              ELSE CONVERT(int, FLOOR(m.metricValue / 10.0)) END
                ORDER BY binIndex""",
            "Site24x7",
        )
        availability_bin_counts = {int(row[0]): int(row[1]) for row in cursor.fetchall()}
        availability_distribution = [
            {
                "label": f"{index * 10}–{(index + 1) * 10}%" if index < 9 else "90–100%",
                "count": availability_bin_counts.get(index, 0),
            }
            for index in range(10)
        ] if availability_bin_counts else []

        cursor.execute(
            f"""SELECT MIN(m.metricValue), MAX(m.metricValue), COUNT_BIG(*)
                FROM dbo.NexusSite24x7Metrics m
                INNER JOIN dbo.NexusDataSources s ON s.UniqueID = m.datasourceID
                WHERE s.provider = ? AND m.metricName = 'Response time'
                  AND m.monitorID IS NOT NULL AND m.recordedAt >= {cutoff}""",
            "Site24x7",
        )
        response_min, response_max, response_count = cursor.fetchone()
        response_time_distribution = []
        if response_count:
            response_min = float(response_min)
            response_max = float(response_max)
            if response_min == response_max:
                response_time_distribution = [{
                    "label": f"{response_min:g}",
                    "count": int(response_count),
                }]
            else:
                response_bin_count = 10
                response_bin_width = (response_max - response_min) / response_bin_count
                cursor.execute(
                    f"""SELECT CASE WHEN m.metricValue >= ? THEN ?
                                         ELSE CONVERT(int, FLOOR((m.metricValue - ?) / ?)) END AS binIndex,
                               COUNT_BIG(*)
                        FROM dbo.NexusSite24x7Metrics m
                        INNER JOIN dbo.NexusDataSources s ON s.UniqueID = m.datasourceID
                        WHERE s.provider = ? AND m.metricName = 'Response time'
                          AND m.monitorID IS NOT NULL AND m.recordedAt >= {cutoff}
                        GROUP BY CASE WHEN m.metricValue >= ? THEN ?
                                      ELSE CONVERT(int, FLOOR((m.metricValue - ?) / ?)) END
                        ORDER BY binIndex""",
                    response_max, response_bin_count - 1, response_min, response_bin_width,
                    "Site24x7", response_max, response_bin_count - 1, response_min, response_bin_width,
                )
                response_bin_counts = {int(row[0]): int(row[1]) for row in cursor.fetchall()}
                response_time_distribution = [
                    {
                        "label": f"{response_min + index * response_bin_width:.3g}–{response_min + (index + 1) * response_bin_width:.3g}",
                        "count": response_bin_counts.get(index, 0),
                    }
                    for index in range(response_bin_count)
                ]
        cursor.execute(
            f"""WITH DailyStatus AS (
                    SELECT m.datasourceID, m.monitorID, m.status, {day_bucket} AS bucketAt,
                           ROW_NUMBER() OVER (
                               PARTITION BY m.datasourceID, m.monitorID, {day_bucket}
                               ORDER BY m.recordedAt DESC, m.metricID DESC
                           ) AS readingRank
                    FROM dbo.NexusSite24x7Metrics m
                    INNER JOIN dbo.NexusDataSources s ON s.UniqueID = m.datasourceID
                    WHERE s.provider = ? AND m.metricName = 'Monitor status'
                      AND m.monitorID IS NOT NULL AND m.recordedAt >= {cutoff}
                )
                SELECT bucketAt,
                       SUM(CASE WHEN status = 'UP' THEN 1 ELSE 0 END),
                       SUM(CASE WHEN status = 'DOWN' THEN 1 ELSE 0 END),
                       SUM(CASE WHEN status NOT IN ('UP', 'DOWN') THEN 1 ELSE 0 END),
                       COUNT(*)
                FROM DailyStatus
                WHERE readingRank = 1
                GROUP BY bucketAt
                ORDER BY bucketAt""",
            "Site24x7",
        )
        health = [
            {
                "at": row[0].isoformat(sep=" ", timespec="seconds"),
                "up": int(row[1] or 0),
                "down": int(row[2] or 0),
                "unknown": int(row[3] or 0),
                "total": int(row[4] or 0),
            }
            for row in cursor.fetchall()
        ]

        cursor.execute(
            f"""SELECT metricName, unit, COUNT(*)
                FROM dbo.NexusSite24x7Metrics
                WHERE recordedAt >= {cutoff}
                GROUP BY metricName, unit
                ORDER BY metricName, unit"""
        )
        metric_types = [
            {"name": row[0], "unit": row[1], "readings": int(row[2])}
            for row in cursor.fetchall()
        ]

        cursor.execute(
            f"""SELECT TOP (10) s.displayName, m.monitorID, MAX(m.hostName),
                       COUNT(*), SUM(CASE WHEN m.status = 'DOWN' THEN 1 ELSE 0 END)
                FROM dbo.NexusSite24x7Metrics m
                INNER JOIN dbo.NexusDataSources s ON s.UniqueID = m.datasourceID
                WHERE s.provider = ? AND m.metricName = 'Monitor status'
                  AND m.status IN ('UP', 'DOWN') AND m.monitorID IS NOT NULL
                  AND m.recordedAt >= {cutoff}
                GROUP BY s.displayName, m.datasourceID, m.monitorID
                HAVING SUM(CASE WHEN m.status = 'DOWN' THEN 1 ELSE 0 END) > 0
                ORDER BY SUM(CASE WHEN m.status = 'DOWN' THEN 1 ELSE 0 END) DESC,
                         s.displayName, m.monitorID""",
            "Site24x7",
        )
        top_down_monitors = [
            {
                "source": row[0],
                "monitorId": row[1],
                "host": row[2],
                "statusReadings": int(row[3]),
                "downReadings": int(row[4]),
                "downPercent": round((int(row[4]) / int(row[3])) * 100, 1) if row[3] else 0,
            }
            for row in cursor.fetchall()
        ]

    first_readings = [source["firstReadingAt"] for source in source_analysis if source["firstReadingAt"]]
    last_readings = [source["lastReadingAt"] for source in source_analysis if source["lastReadingAt"]]
    total_readings = sum(source["metricReadings"] for source in source_analysis)
    monitors_seen = sum(source["monitorCount"] for source in source_analysis)

    return Response({
        "periodMonths": 3,
        "summary": {
            "dataSources": len(source_analysis),
            "sourcesWithTelemetry": sum(1 for source in source_analysis if source["hasTelemetry"]),
            "monitorsSeen": monitors_seen,
            "metricReadings": total_readings,
            "firstReadingAt": min(first_readings) if first_readings else None,
            "lastReadingAt": max(last_readings) if last_readings else None,
        },
        "sources": source_analysis,
        "daily": {
            "availability": availability,
            "health": health,
            "responseTime": response_time,
        },
        "distributions": {
            "availability": availability_distribution,
            "responseTime": response_time_distribution,
        },
        "metricTypes": metric_types,
        "topDownMonitors": top_down_monitors,
    })


class DashboardOverviewView(APIView):
    def get(self, request):
        return _dashboard_overview(request)


class DatasourceAnalysisView(APIView):
    def get(self, request, datasource_id):
        return _datasource_analysis(request, datasource_id)



class AdminOverviewView(APIView):
    permission_classes = [IsNexusAdmin]

    def get(self, request):
        return _admin_overview(request)



class AdminAnalysisView(APIView):
    permission_classes = [IsNexusAdmin]

    def get(self, request):
        return _admin_analysis(request)
