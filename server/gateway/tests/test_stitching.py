"""Stitching tests: the gateway schema forwards every operation to a subgraph.

No services run and no database is involved: ``httpx.MockTransport`` is
injected into the gateway's HTTP client factory (``app.subgraph.create_client``)
so each test captures the forwarded GraphQL document and controls the canned
response.
"""

import importlib
import json

import httpx
import pytest

_subgraph_module = importlib.import_module("_gateway_app.subgraph")
post_graphql = _subgraph_module.post_graphql
SubgraphError = _subgraph_module.SubgraphError

SECTION_ID = "11111111-1111-4111-8111-111111111111"
TODO_ID = "22222222-2222-4222-8222-222222222222"

SECTION = {"id": SECTION_ID, "title": "Work", "order": 1}
TODO = {
    "id": TODO_ID,
    "sectionId": SECTION_ID,
    "title": "Ship the skeleton",
    "priority": "LOW",
    "dueDate": "2026-12-18",
    "completed": False,
    "order": 1,
}


def _install_mock_transport(monkeypatch, handler) -> list[httpx.Request]:
    """Patch the client factory so every subgraph call goes through MockTransport.

    Returns the list of captured requests, each carrying the forwarded JSON
    payload (``query`` + ``variables``).
    """
    captured: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return handler(request)

    def factory(timeout: float) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=timeout, transport=httpx.MockTransport(handle))

    monkeypatch.setattr(_subgraph_module, "create_client", factory)
    return captured


def _forwarded_payload(request: httpx.Request) -> dict:
    return json.loads(request.content)


async def test_sections_query_forwards_to_sections_service(schema, monkeypatch):
    captured = _install_mock_transport(
        monkeypatch,
        lambda request: httpx.Response(200, json={"data": {"sections": [SECTION]}}),
    )

    result = await schema.execute("{ sections { id title order } }")

    assert not result.errors, result.errors
    assert result.data == {"sections": [SECTION]}
    assert len(captured) == 1
    assert "sections" in _forwarded_payload(captured[0])["query"]


async def test_create_todo_forwards_defaults(schema, monkeypatch):
    captured = _install_mock_transport(
        monkeypatch,
        lambda request: httpx.Response(200, json={"data": {"createTodo": TODO}}),
    )

    result = await schema.execute(
        f'mutation {{ createTodo(sectionId: "{SECTION_ID}", title: "Ship the skeleton") '
        "{ id priority } }"
    )

    assert not result.errors, result.errors
    assert result.data["createTodo"]["priority"] == "LOW"

    payload = _forwarded_payload(captured[0])
    # The forwarded document uses a variable for priority, carrying the LOW default.
    assert "priority: $priority" in payload["query"]
    assert "$priority: Priority = LOW" in payload["query"]
    assert payload["variables"]["priority"] == "LOW"


async def test_update_todo_forwards_to_todos_subgraph(schema, monkeypatch):
    updated = {
        "id": TODO_ID,
        "sectionId": SECTION_ID,
        "title": "Ship the inline edit",
        "priority": "HIGH",
        "dueDate": "2026-12-31",
        "completed": True,
        "order": 1,
    }
    captured = _install_mock_transport(
        monkeypatch,
        lambda request: httpx.Response(200, json={"data": {"updateTodo": updated}}),
    )

    result = await schema.execute(
        f'mutation {{ updateTodo(id: "{TODO_ID}", title: "Ship the inline edit", '
        'priority: HIGH, dueDate: "2026-12-31") '
        "{ id sectionId title priority dueDate completed order } }"
    )

    assert not result.errors, result.errors
    assert result.data["updateTodo"] == updated

    assert len(captured) == 1
    payload = _forwarded_payload(captured[0])
    assert "updateTodo" in payload["query"]
    assert payload["variables"] == {
        "id": TODO_ID,
        "title": "Ship the inline edit",
        "priority": "HIGH",
        "dueDate": "2026-12-31",
    }

    # Review Focus #2: clearing the date round-trips as null, no timezone shift.
    cleared = {**updated, "dueDate": None}
    captured = _install_mock_transport(
        monkeypatch,
        lambda request: httpx.Response(200, json={"data": {"updateTodo": cleared}}),
    )

    result = await schema.execute(
        f'mutation {{ updateTodo(id: "{TODO_ID}", title: "Ship it", priority: MEDIUM) '
        "{ id dueDate } }"
    )

    assert not result.errors, result.errors
    payload = _forwarded_payload(captured[0])
    assert payload["variables"]["dueDate"] is None
    assert result.data["updateTodo"]["dueDate"] is None


async def test_subgraph_down_returns_clean_error(schema, monkeypatch):
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    _install_mock_transport(monkeypatch, down)

    result = await schema.execute("{ sections { id title order } }")

    assert result.errors, "a downed subgraph must surface a GraphQL error"
    # Review Focus #3: no retry, no fabricated empty data.
    assert result.data is None


async def test_subgraph_graphql_error_passes_through(schema, monkeypatch):
    _install_mock_transport(
        monkeypatch,
        lambda request: httpx.Response(
            200,
            json={"errors": [{"message": "Section title must not be blank"}]},
        ),
    )

    result = await schema.execute('mutation { createSection(title: "  ") { id } }')

    assert result.errors, "subgraph GraphQL errors must surface"
    assert "blank" in result.errors[0].message
    assert result.data is None


async def test_create_section_duplicate_error_passes_through(schema, monkeypatch):
    """The sections service's duplicate-title error reaches the client verbatim."""
    _install_mock_transport(
        monkeypatch,
        lambda request: httpx.Response(
            200,
            json={"errors": [{"message": 'Section "School" already exists'}]},
        ),
    )

    result = await schema.execute(
        'mutation { createSection(title: "School") { id } }'
    )

    assert result.errors, "the duplicate-title error must surface"
    assert "already exists" in result.errors[0].message
    assert result.data is None


async def test_non_json_response_raises_subgraph_error(monkeypatch):
    """A 2xx response with a non-JSON body must raise SubgraphError, not JSONDecodeError."""
    _install_mock_transport(
        monkeypatch,
        lambda request: httpx.Response(200, text="<html>not JSON</html>"),
    )

    with pytest.raises(SubgraphError):
        await post_graphql("http://subgraph.test/graphql", "{ health }")
