"""The booking desk's key on the hotels MCP proxy, and nowhere else."""

from urllib.parse import quote


def with_api_key(url, key):
    """The proxy URL with the booking desk's key. A studio URL and the desk process are left as they are."""
    if not key or "/acme-hotels/mcp" not in url or "api-key=" in url:
        return url
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}api-key={quote(key, safe='')}"
