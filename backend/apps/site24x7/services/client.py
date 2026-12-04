import logging
import math
import os
import threading
import time
import uuid
from datetime import datetime, timezone
from urllib.parse import quote, urlsplit

import requests

from apps.core.services.database import get_connection
from apps.integrations.services.datasource_service import decrypt_secret_value, decrypt_secrets
from .config import SITE24X7_ZOHO_DOMAINS, validate_site24x7_endpoint

logger = logging.getLogger(__name__)
REQUEST_TIMEOUT_SECONDS = 30
AVAILABILITY_PERIOD = 5
AVAILABILITY_SYNC_INTERVAL_SECONDS = 300


class Site24x7APIError(RuntimeError):
    pass


class Site24x7ReportsPermissionError(Site24x7APIError):
    pass


def _validated_endpoint(endpoint):
    try:
        return validate_site24x7_endpoint(endpoint)
    except ValueError as error:
        raise Site24x7APIError("The saved Site24x7 API URL is invalid.") from error


def _zoho_domain(endpoint):
    host = urlsplit(_validated_endpoint(endpoint)).hostname or ""
    return SITE24X7_ZOHO_DOMAINS[host]


def refresh_access_token(credentials, endpoint):
    endpoint = _validated_endpoint(endpoint)
    token_url = f"https://accounts.{_zoho_domain(endpoint)}/oauth/v2/token"
    try:
        response = requests.post(
            token_url,
            data={
                "client_id": credentials["clientId"],
                "client_secret": credentials["clientSecret"],
                "refresh_token": credentials["refreshToken"],
                "grant_type": "refresh_token",
            },
            allow_redirects=False,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as error:
        raise Site24x7APIError(
            "Site24x7 OAuth failed. Check the client credentials, refresh token, and data-center region."
        ) from error

    access_token = payload.get("access_token") if isinstance(payload, dict) else None
    if not isinstance(access_token, str) or not access_token:
        raise Site24x7APIError("Site24x7 OAuth did not return an access token.")
    return access_token


def _get_headers(access_token):
    return {
        "Authorization": f"Zoho-oauthtoken {access_token}",
        "Accept": "application/json; version=2.0",
    }


def fetch_monitors(access_token, endpoint):
    endpoint = _validated_endpoint(endpoint)
    api_url = f"{endpoint.rstrip('/')}/monitors"
    try:
        response = requests.get(
            api_url,
            headers=_get_headers(access_token),
            allow_redirects=False,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as error:
        raise Site24x7APIError(
            "Unable to retrieve monitors from Site24x7. Check the token permissions and API region."
        ) from error

    monitors = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(monitors, list):
        raise Site24x7APIError("Site24x7 returned an unexpected monitors response.")
    return monitors


def fetch_current_status(access_token, endpoint):
    """Fetch one account-wide report snapshot containing current response times."""
    endpoint = _validated_endpoint(endpoint)
    url = f"{endpoint.rstrip('/')}/current_status"
    try:
        response = requests.get(
            url,
            headers=_get_headers(access_token),
            params={
                "apm_required": "false",
                "group_required": "false",
                "locations_required": "false",
                "suspended_required": "false",
            },
            allow_redirects=False,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        payload = response.json()
    except requests.HTTPError as error:
        status_code = error.response.status_code if error.response is not None else None
        if status_code in {401, 403}:
            raise Site24x7ReportsPermissionError(
                "Site24x7 denied current status reports. Reauthorize the OAuth connection with the Site24x7.Reports.Read scope."
            ) from error
        logger.warning("Site24x7 current status lookup failed (HTTP %s).", status_code)
        return {}
    except (requests.RequestException, ValueError) as error:
        logger.warning("Site24x7 current status lookup failed: %s", error)
        return {}

    data = payload.get("data") if isinstance(payload, dict) else None
    report_monitors = data.get("monitors") if isinstance(data, dict) else None
    if not isinstance(report_monitors, list):
        logger.warning("Site24x7 returned an unexpected current status response.")
        return {}

    response_times = {}
    for monitor in report_monitors:
        if not isinstance(monitor, dict):
            continue
        attribute_key = str(monitor.get("attribute_key") or "").strip().lower()
        attribute_name = str(monitor.get("attributeName") or "").strip().upper()
        if attribute_key != "response_time" and attribute_name != "RESPONSETIME":
            continue
        monitor_id = monitor.get("monitor_id")
        response_time = _number(monitor.get("attribute_value"))
        if monitor_id is not None and response_time is not None and response_time >= 0:
            response_times[str(monitor_id)] = response_time
    return response_times


def test_site24x7_connection(credentials, endpoint):
    access_token = refresh_access_token(credentials, endpoint)
    monitors = fetch_monitors(access_token, endpoint)
    sample_monitor = next(
        (monitor for monitor in monitors if isinstance(monitor, dict) and monitor.get("monitor_id")),
        None,
    )
    if sample_monitor:
        _availability(access_token, endpoint, sample_monitor["monitor_id"])
    return access_token, monitors


def _number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _monitor_status(state):
    normalized = str(state).strip().lower()
    if normalized in {"0", "up", "healthy", "ok"}:
        return 1.0, "UP"
    if normalized in {"1", "down", "critical"}:
        return 0.0, "DOWN"
    return -1.0, "Unknown"


def _availability(access_token, endpoint, monitor_id):
    endpoint = _validated_endpoint(endpoint)
    url = f"{endpoint.rstrip('/')}/availability/monitor/{quote(str(monitor_id), safe='')}"
    try:
        response = requests.get(
            url,
            headers=_get_headers(access_token),
            params={"period": AVAILABILITY_PERIOD},
            allow_redirects=False,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        payload = response.json()
        data = payload.get("data") or {} if isinstance(payload, dict) else {}
        summary = data.get("summary_details") or {} if isinstance(data, dict) else {}
        value = _number(summary.get("availability_percentage"))
    except requests.HTTPError as error:
        status_code = error.response.status_code if error.response is not None else None
        if status_code in {401, 403}:
            raise Site24x7ReportsPermissionError(
                "Site24x7 denied the availability report. Reauthorize the OAuth connection with the Site24x7.Reports.Read scope."
            ) from error
        logger.warning("Site24x7 availability lookup failed for monitor %s (HTTP %s).", monitor_id, status_code)
        return None
    except (requests.RequestException, ValueError, TypeError, AttributeError) as error:
        logger.warning("Site24x7 availability lookup failed for monitor %s: %s", monitor_id, error)
        return None

    if value is None or not 0 <= value <= 100:
        logger.warning("Site24x7 returned an invalid availability value for monitor %s.", monitor_id)
        return None
    return value


def _metric_rows(monitor, access_token, endpoint, include_availability):
    monitor_id = monitor.get("monitor_id")
    if monitor_id is None:
        logger.warning("Skipping a Site24x7 monitor without a monitor ID.")
        return []

    monitor_id = str(monitor_id)[:100]
    host_name = str(monitor.get("display_name") or monitor_id)[:150]
    status_value, status = _monitor_status(monitor.get("state"))
    rows = [(monitor_id, host_name, "Monitor status", status_value, "state", status)]

    response_time = _number(monitor.get("response_time"))
    if response_time is not None:
        rows.append((monitor_id, host_name, "Response time", response_time, "ms", status))

    availability = _number(
        monitor.get("availability_percentage", monitor.get("availability"))
    )
    if include_availability:
        availability = _availability(access_token, endpoint, monitor_id)
        time.sleep(0.1)
    if availability is not None and 0 <= availability <= 100:
        rows.append((monitor_id, host_name, "Availability", availability, "%", status))
    return rows


def persist_site24x7_metrics(cursor, datasource_id, monitors, access_token, endpoint, recorded_at, include_availability=False):
    metric_rows = []
    availability_lookup_enabled = include_availability
    for monitor in monitors:
        if not isinstance(monitor, dict):
            logger.warning("Skipping a malformed Site24x7 monitor record.")
            continue
        try:
            metric_rows.extend(
                _metric_rows(monitor, access_token, endpoint, availability_lookup_enabled)
            )
        except Site24x7ReportsPermissionError as error:
            logger.error("%s Skipping further availability lookups for this sync.", error)
            availability_lookup_enabled = False
            metric_rows.extend(_metric_rows(monitor, access_token, endpoint, False))

    if not metric_rows:
        return

    cursor.executemany(
        """
        INSERT INTO dbo.NexusSite24x7Metrics
            (metricID, datasourceID, monitorID, hostName, metricName, metricValue, unit, status, recordedAt)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                str(uuid.uuid4()),
                datasource_id,
                monitor_id,
                host_name,
                metric_name,
                metric_value,
                unit,
                status,
                recorded_at,
            )
            for monitor_id, host_name, metric_name, metric_value, unit, status in metric_rows
        ],
    )


def _credentials_from_row(encrypted_secrets, encrypted_access_token):
    if encrypted_secrets:
        credentials = decrypt_secrets(encrypted_secrets)
        if all(credentials.get(key) for key in ("clientId", "clientSecret", "refreshToken")):
            return credentials, None
    if encrypted_access_token:
        return None, decrypt_secret_value(encrypted_access_token)
    raise Site24x7APIError("Site24x7 credentials are missing. Reconfigure this data source.")


def sync_site24x7_datasource(datasource_id, include_availability=False):
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT secretsEncrypted, SITE24X7_ACCESS_TOKEN, SITE24X7_ENDPOINT
            FROM dbo.NexusDataSources
            WHERE UniqueID = ? AND provider = ?
            """,
            datasource_id,
            "Site24x7",
        )
        datasource = cursor.fetchone()
        if not datasource:
            return

        encrypted_secrets, encrypted_access_token, endpoint = datasource
        credentials, legacy_access_token = _credentials_from_row(
            encrypted_secrets, encrypted_access_token
        )
        access_token = (
            refresh_access_token(credentials, endpoint)
            if credentials
            else legacy_access_token
        )
        monitors = fetch_monitors(access_token, endpoint)
        if include_availability:
            try:
                response_times = fetch_current_status(access_token, endpoint)
                for monitor in monitors:
                    if isinstance(monitor, dict):
                        monitor_id = str(monitor.get("monitor_id") or "")
                        if monitor_id in response_times:
                            monitor["response_time"] = response_times[monitor_id]
            except Site24x7ReportsPermissionError as error:
                logger.error("%s Skipping report lookups for this sync.", error)
                include_availability = False
        recorded_at = datetime.now(timezone.utc).replace(tzinfo=None)
        persist_site24x7_metrics(
            cursor,
            datasource_id,
            monitors,
            access_token,
            endpoint,
            recorded_at,
            include_availability=include_availability,
        )
        connection.commit()


def _configured_sync_interval():
    try:
        return max(30, int(os.getenv("SITE24X7_SYNC_INTERVAL_SECONDS", "60")))
    except ValueError as error:
        raise RuntimeError("SITE24X7_SYNC_INTERVAL_SECONDS must be an integer.") from error


def _sync_loop(interval):
    last_availability_sync = {}

    while True:
        try:
            with get_connection() as connection:
                cursor = connection.cursor()
                cursor.execute(
                    "SELECT UniqueID FROM dbo.NexusDataSources WHERE provider = ?",
                    "Site24x7",
                )
                datasource_ids = [str(row[0]) for row in cursor.fetchall()]

            now = time.monotonic()
            for datasource_id in datasource_ids:
                include_availability = (
                    now - last_availability_sync.get(datasource_id, 0)
                    >= AVAILABILITY_SYNC_INTERVAL_SECONDS
                )
                try:
                    sync_site24x7_datasource(
                        datasource_id,
                        include_availability=include_availability,
                    )
                except Exception:
                    logger.exception("Site24x7 sync failed for datasource %s.", datasource_id)
                else:
                    if include_availability:
                        last_availability_sync[datasource_id] = now

            stale_ids = set(last_availability_sync) - set(datasource_ids)
            for datasource_id in stale_ids:
                del last_availability_sync[datasource_id]
        except Exception:
            logger.exception("Site24x7 polling cycle failed.")

        time.sleep(interval)


_worker_lock = threading.Lock()
_worker_started = False


def start_site24x7_sync_worker():
    global _worker_started
    interval = _configured_sync_interval()
    with _worker_lock:
        if _worker_started:
            return
        worker = threading.Thread(
            target=_sync_loop,
            args=(interval,),
            name="site24x7-sync",
            daemon=True,
        )
        worker.start()
        _worker_started = True
