from app.schema import SCHEMA


async def test_health():
    result = await SCHEMA.execute("{ health }")
    assert result.data == {"health": "ok"}
    assert not result.errors