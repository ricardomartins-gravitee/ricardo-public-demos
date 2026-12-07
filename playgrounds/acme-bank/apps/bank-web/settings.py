"""Settings of bank-web: every address and secret comes from the environment, read once at start."""
import os
from dataclasses import dataclass
from typing import Mapping
from urllib.parse import urlsplit


class ConfigError(Exception):
    """A setting is missing or wrong: the container says which and stops."""


def _endpoint(value: str, setting: str, *services: str) -> str:
    """Permit cleartext only for loopback and the named services on the Lab network."""
    message = f"{setting} must be a valid HTTPS URL or use HTTP with an allowed local address"
    try:
        url = urlsplit(value)
        port = url.port
    except ValueError:
        raise ConfigError(message) from None
    if not url.hostname or port == 0 or any(char.isspace() for char in value) or url.username is not None or url.password is not None:
        raise ConfigError(message)
    if url.scheme == "https" or (url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1", "::1", *services)):
        return value
    raise ConfigError(message)


def _split(value: str) -> tuple[str, ...]:
    return tuple(part.strip().lower() for part in value.split(",") if part.strip())


@dataclass(frozen=True)
class Settings:
    web_client_secret: str
    demo_password: str
    web_client_id: str = "acme-bank-web"
    am_token_url: str = "http://am-gateway:8092/acme-bank/oauth/token"            # as this container reaches it: the code is exchanged here
    am_authorize_url: str = "http://localhost:8092/acme-bank/oauth/authorize"     # as the browser reaches it: the login page is Access Management's own
    ace_url: str = "http://apim-gateway:8082/acme-bank/ace/"
    ace_direct_url: str = "http://bank-agent-direct:8000/"
    mcp_url: str = "http://apim-gateway:8082/acme-bank/mcp"
    toolkit_url: str = "http://apim-gateway:8082/acme-bank/toolkit"   # the studio: a transfer there waits for a person
    mcp_direct_url: str = "http://bank-mcp:8000/"
    llm_url: str = "http://apim-gateway:8082/acme-bank/llm"
    gateway_url: str = "http://apim-gateway:8082"
    dev_llm_api_key: str = ""
    admin_token: str = ""
    apim_management_url: str = "http://apim-management-api:8083"
    apim_org: str = "DEFAULT"
    apim_env: str = "DEFAULT"
    apim_username: str = ""
    apim_password: str = ""
    apim_token: str = ""
    gamma_url: str = "http://localhost:8086"
    traffic_url: str = "http://bank-traffic:8000"
    allowed_hosts: tuple[str, ...] = ("localhost", "127.0.0.1", "[::1]")
    http_port: int = 8000

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> "Settings":
        def read(name: str, default: str = "") -> str:
            return env.get(name, "").strip() or default      # empty is unset, as everywhere in the lab

        missing = [name for name in ("WEB_CLIENT_SECRET", "BANK_DEMO_PASSWORD") if not read(name)]
        if missing:
            raise ConfigError("not set: " + ", ".join(missing))
        port = read("HTTP_PORT", str(cls.http_port))
        if not port.isdecimal():
            raise ConfigError(f"HTTP_PORT is {port!r}: use a port number")
        defaults = cls(web_client_secret="", demo_password="")
        return cls(
            web_client_secret=read("WEB_CLIENT_SECRET"),
            demo_password=read("BANK_DEMO_PASSWORD"),
            web_client_id=read("WEB_CLIENT_ID", defaults.web_client_id),
            am_token_url=_endpoint(read("AM_TOKEN_URL", defaults.am_token_url), "AM_TOKEN_URL", "am-gateway"),
            am_authorize_url=_endpoint(read("AM_AUTHORIZE_URL", defaults.am_authorize_url), "AM_AUTHORIZE_URL"),
            ace_url=_endpoint(read("ACE_URL", defaults.ace_url), "ACE_URL", "apim-gateway"),
            ace_direct_url=_endpoint(read("ACE_DIRECT_URL", defaults.ace_direct_url), "ACE_DIRECT_URL", "bank-agent-direct", "acme-bank-plus-agent-direct"),
            mcp_url=_endpoint(read("MCP_URL", defaults.mcp_url), "MCP_URL", "apim-gateway"),
            toolkit_url=_endpoint(read("TOOLKIT_URL", defaults.toolkit_url), "TOOLKIT_URL", "apim-gateway"),
            mcp_direct_url=_endpoint(read("MCP_DIRECT_URL", defaults.mcp_direct_url), "MCP_DIRECT_URL", "bank-mcp", "acme-bank-plus-mcp"),
            llm_url=_endpoint(read("LLM_URL", defaults.llm_url), "LLM_URL", "apim-gateway"),
            gateway_url=_endpoint(read("GATEWAY_URL", defaults.gateway_url), "GATEWAY_URL", "apim-gateway"),
            dev_llm_api_key=read("DEV_LLM_API_KEY"),
            admin_token=read("ADMIN_TOKEN"),
            apim_management_url=_endpoint(read("APIM_MANAGEMENT_URL", defaults.apim_management_url), "APIM_MANAGEMENT_URL", "apim-management-api"),
            apim_org=read("APIM_ORG", defaults.apim_org),
            apim_env=read("APIM_ENV", defaults.apim_env),
            apim_username=read("APIM_USERNAME"),
            apim_password=read("APIM_PASSWORD"),
            apim_token=read("APIM_TOKEN"),
            gamma_url=_endpoint(read("GAMMA_URL", defaults.gamma_url), "GAMMA_URL"),
            traffic_url=_endpoint(read("TRAFFIC_URL", defaults.traffic_url), "TRAFFIC_URL", "bank-traffic", "acme-bank-plus-traffic"),
            allowed_hosts=_split(read("ALLOWED_HOSTS")) or defaults.allowed_hosts,
            http_port=int(port),
        )
