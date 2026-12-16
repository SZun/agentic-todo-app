async def test_health(schema):
    result = await schema.execute("{ health }")
    assert result.data == {"health": "ok"}
    assert not result.errors
