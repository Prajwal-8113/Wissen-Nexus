from urllib.parse import urlsplit

SITE24X7_ZOHO_DOMAINS = {
    "www.site24x7.com": "zoho.com",
    "www.site24x7.in": "zoho.in",
    "www.site24x7.eu": "zoho.eu",
    "www.site24x7.com.au": "zoho.com.au",
    "www.site24x7.com.sg": "zoho.com.sg",
    "www.site24x7.sa": "zoho.sa",
    "www.site24x7.cn": "zoho.com.cn",
}
SITE24X7_API_HOSTS = frozenset(SITE24X7_ZOHO_DOMAINS)


def validate_site24x7_endpoint(endpoint):
    message = "Use a supported Site24x7 HTTPS API URL ending in /api."
    if not isinstance(endpoint, str):
        raise ValueError(message)
    endpoint = endpoint.strip()
    try:
        parsed = urlsplit(endpoint)
        valid = (
            parsed.scheme.lower() == "https"
            and parsed.hostname is not None
            and parsed.hostname.lower() in SITE24X7_API_HOSTS
            and parsed.username is None
            and parsed.password is None
            and parsed.port is None
            and not parsed.query
            and not parsed.fragment
            and parsed.path.rstrip("/") == "/api"
        )
    except ValueError as error:
        raise ValueError(message) from error
    if not valid:
        raise ValueError(message)
    return endpoint.rstrip("/")
