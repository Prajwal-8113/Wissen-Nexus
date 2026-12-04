from .services.config import validate_site24x7_endpoint


def validate_site24x7_credentials(endpoint, secrets_obj):
    secrets_obj = secrets_obj or {}
    client_id = (secrets_obj.get("clientId") or "").strip()
    client_secret = (secrets_obj.get("clientSecret") or "").strip()
    refresh_token = (secrets_obj.get("refreshToken") or "").strip()
    if not client_id or not client_secret or not refresh_token:
        raise ValueError("Client ID, client secret, and refresh token are required for Site24x7.")
    validate_site24x7_endpoint(endpoint)
    return endpoint, {
        "clientId": client_id,
        "clientSecret": client_secret,
        "refreshToken": refresh_token,
    }
