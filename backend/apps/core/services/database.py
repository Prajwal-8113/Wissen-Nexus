import os

import pyodbc


def _odbc_value(value):
    """Quote ODBC connection-string values, escaping closing braces."""
    return "{" + str(value).replace("}", "}}") + "}"


def get_connection():
    driver = os.getenv("MSSQL_DRIVER", "ODBC Driver 17 for SQL Server")
    server = os.getenv("MSSQL_SERVER")
    database = os.getenv("MSSQL_DATABASE")
    username = os.getenv("MSSQL_USERNAME")
    password = os.getenv("MSSQL_PASSWORD")
    trusted_connection = os.getenv("MSSQL_TRUSTED_CONNECTION", "false").lower() in {"1", "true", "yes"}
    encrypt = os.getenv("MSSQL_ENCRYPT", "yes")
    trust_server_certificate = os.getenv("MSSQL_TRUST_SERVER_CERTIFICATE", "no")
    application_name = os.getenv("MSSQL_APPLICATION_NAME", "Nexus")
    connection_timeout = int(os.getenv("MSSQL_CONNECTION_TIMEOUT", "15"))

    missing = [
        name
        for name, value in {
            "MSSQL_SERVER": server,
            "MSSQL_DATABASE": database,
            **({} if trusted_connection else {
                "MSSQL_USERNAME": username,
                "MSSQL_PASSWORD": password,
            }),
        }.items()
        if not value
    ]
    if missing:
        raise RuntimeError(f"Missing database environment values: {', '.join(missing)}")

    connection_string = (
        f"DRIVER={_odbc_value(driver)};"
        f"SERVER={_odbc_value(server)};"
        f"DATABASE={_odbc_value(database)};"
        f"Encrypt={_odbc_value(encrypt)};"
        f"TrustServerCertificate={_odbc_value(trust_server_certificate)};"
        f"APP={_odbc_value(application_name)};"
    )
    if trusted_connection:
        connection_string += "Trusted_Connection=yes;"
    else:
        connection_string += f"UID={_odbc_value(username)};PWD={_odbc_value(password)};"
    return pyodbc.connect(connection_string, timeout=connection_timeout)

