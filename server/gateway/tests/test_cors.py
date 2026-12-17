"""CORS tests: the browser client (http://localhost:5173) posts GraphQL to
the gateway cross-origin, so the gateway must answer CORS preflight and
carry the allow-origin header on the actual request.
"""

import importlib

from fastapi.testclient import TestClient

_app_module = importlib.import_module("_gateway_app.main")

client = TestClient(_app_module.app)


def test_options_preflight_to_graphql_is_allowed():
    response = client.options(
        "/graphql",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_pages_origin_is_allowed_by_default():
    """The GitHub Pages build (https://szun.github.io) talks to a locally
    running gateway during development, so it must be in the default allowlist."""
    response = client.options(
        "/graphql",
        headers={
            "Origin": "https://szun.github.io",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "https://szun.github.io"


def test_post_to_graphql_carries_allow_origin_header():
    response = client.post(
        "/graphql",
        json={"query": "{ health }"},
        headers={"Origin": "http://localhost:5173"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"