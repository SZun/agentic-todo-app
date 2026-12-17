"""Model shape for the consolidated database: user scoping + auth tables."""


def test_metadata_holds_exactly_the_four_tables():
    from _todo_app.models import Base

    assert set(Base.metadata.tables) == {"sections", "todos", "users", "sessions"}


def test_sections_and_todos_carry_user_id():
    from _todo_app.models import Section, Todo

    assert "user_id" in Section.__table__.c
    assert Section.__table__.c.user_id.nullable is False
    assert "user_id" in Todo.__table__.c
    assert Todo.__table__.c.user_id.nullable is False


def test_existing_todo_columns_unchanged():
    from _todo_app.models import Todo

    columns = Todo.__table__.c.keys()
    assert {"id", "section_id", "title", "priority", "due_date", "completed", "order"} <= set(
        columns
    )


def test_users_has_unique_github_identity():
    from _todo_app.models import User

    columns = User.__table__.c
    assert columns.github_id.unique
    assert columns.github_login.unique
    assert "created_at" in columns


def test_sessions_store_hashed_token_with_expiry():
    from _todo_app.models import Session

    columns = Session.__table__.c
    assert columns.token_hash.unique
    assert "user_id" in columns
    assert "expires_at" in columns
    assert "created_at" in columns