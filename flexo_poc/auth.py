"""Authentication helpers for Flexo MMS instances."""

import requests
from typing import Optional

from flexo_poc.config import InstanceConfig, HTTP_TIMEOUT


class AuthError(Exception):
    """Raised when authentication fails."""
    pass


def get_token(config: InstanceConfig) -> str:
    """Get a JWT token from the Flexo auth service.

    Parameters
    ----------
    config : InstanceConfig
        Configuration for the Flexo instance.

    Returns
    -------
    str
        JWT token for authenticating subsequent API calls.

    Raises
    ------
    AuthError
        If authentication fails.
    """
    # Static-token mode: hosted Layer1 services (e.g. try-layer1) accept a
    # pre-issued bearer token directly, with no LDAP /login step.
    if config.token:
        return config.token
    try:
        response = requests.get(
            f"{config.auth_url}/login",
            auth=(config.username, config.password),
            timeout=HTTP_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        if "token" not in data:
            raise AuthError(f"No token in response: {data}")
        return data["token"]
    except requests.RequestException as e:
        raise AuthError(f"Authentication failed for {config.name}: {e}") from e


def auth_headers(token: str) -> dict[str, str]:
    """Create authorization headers for API requests.

    Parameters
    ----------
    token : str
        JWT token from get_token().

    Returns
    -------
    dict[str, str]
        Headers dict with Authorization bearer token.
    """
    return {"Authorization": f"Bearer {token}"}
