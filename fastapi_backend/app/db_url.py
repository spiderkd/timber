from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

_SSL_REQUIRED_MODES = {"require", "verify-ca", "verify-full"}
_LIBPQ_ONLY_PARAMS = {"sslmode", "channel_binding", "ssl"}


def build_asyncpg_engine_config(raw_url: str) -> tuple[str, dict[str, Any]]:
    """Normalize a database URL for SQLAlchemy + asyncpg and derive connect_args.

    Keeps non-PostgreSQL URLs (e.g. sqlite+aiosqlite in unit tests) untouched.
    Strips libpq-only TLS parameters that asyncpg rejects in the URL query string
    and translates them into asyncpg-compatible ``connect_args``. Also disables
    asyncpg's statement cache when routing through a ``-pooler`` PgBouncer host.
    """
    parsed = urlparse(raw_url)
    if not parsed.scheme.startswith(("postgresql", "postgres")):
        return raw_url, {}

    query_pairs = parse_qsl(parsed.query, keep_blank_values=True)
    params = {k.lower(): v.lower() for k, v in query_pairs}

    filtered_query = urlencode(
        [(k, v) for k, v in query_pairs if k.lower() not in _LIBPQ_ONLY_PARAMS]
    )
    clean_url = urlunparse(
        parsed._replace(scheme="postgresql+asyncpg", query=filtered_query)
    )

    connect_args: dict[str, Any] = {}
    hostname = parsed.hostname or ""

    if (
        params.get("sslmode") in _SSL_REQUIRED_MODES
        or params.get("ssl") in {"true", "1", *_SSL_REQUIRED_MODES}
        or hostname.endswith(".neon.tech")
    ):
        connect_args["ssl"] = "require"

    if "-pooler" in hostname:
        connect_args["statement_cache_size"] = 0

    return clean_url, connect_args
