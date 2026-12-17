import httpx

DEFAULT_TIMEOUT = 5.0


class SubgraphError(Exception):
    """Raised when a subgraph call fails (non-2xx, timeout, unreachable, or bad body)."""


def create_client(timeout: float) -> httpx.AsyncClient:
    """Build the HTTP client used for one subgraph call.

    A fresh client per call is intentional at this slice (no pooling). Tests
    inject ``httpx.MockTransport`` by monkeypatching this factory.
    """
    return httpx.AsyncClient(timeout=timeout)


async def post_graphql(
    service_url: str,
    query: str,
    variables: dict | None = None,
    *,
    timeout: float = DEFAULT_TIMEOUT,
) -> dict:
    """POST a GraphQL document to a subgraph and return the JSON response.

    Raises `SubgraphError` on non-2xx responses, timeouts, or connection
    failures. No retries, no fallback data.
    """
    payload: dict = {"query": query}
    if variables is not None:
        payload["variables"] = variables

    try:
        async with create_client(timeout) as client:
            response = await client.post(service_url, json=payload)
    except httpx.TimeoutException as exc:
        raise SubgraphError(
            f"Subgraph at {service_url} timed out after {timeout}s"
        ) from exc
    except httpx.HTTPError as exc:
        raise SubgraphError(f"Subgraph at {service_url} is unreachable") from exc

    if not 200 <= response.status_code < 300:
        raise SubgraphError(
            f"Subgraph at {service_url} returned HTTP {response.status_code}"
        )

    try:
        return response.json()
    except ValueError as exc:
        raise SubgraphError(
            f"Subgraph at {service_url} returned a non-JSON response"
        ) from exc
