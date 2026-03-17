import pytest
from app import app, db, User, validate_user_data


# --- FIXTURES ---

@pytest.fixture
def flask_app():
    app.config.update(
        TESTING=True,
        SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
    )
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(flask_app):
    return flask_app.test_client()


@pytest.fixture
def seed(flask_app):
    user = User(name="Alice Smith", email="alice@example.com", status="active")
    db.session.add(user)
    db.session.commit()
    return user


# --- VALIDATOR TESTS ---

def test_validator_status_defaults_to_active():
    # Arrange
    payload = {"name": "Bob Jones", "email": "bob@example.com"}
    # Act
    ok, result = validate_user_data(payload)
    # Assert
    assert ok is True
    assert result["status"] == "active"


def test_validator_strips_whitespace():
    # Arrange
    payload = {"name": "  Bob Jones  ", "email": " bob@example.com ", "status": "active"}
    # Act
    ok, result = validate_user_data(payload)
    # Assert
    assert ok is True
    assert result["name"] == "Bob Jones"
    assert result["email"] == "bob@example.com"


def test_validator_rejects_empty_name():
    # Arrange
    payload = {"name": "", "email": "bob@example.com", "status": "active"}
    # Act
    ok, result = validate_user_data(payload)
    # Assert
    assert ok is False
    assert "error" in result


def test_validator_rejects_empty_email():
    # Arrange
    payload = {"name": "Bob Jones", "email": "", "status": "active"}
    # Act
    ok, result = validate_user_data(payload)
    # Assert
    assert ok is False
    assert "error" in result


def test_validator_rejects_invalid_status():
    # Arrange
    payload = {"name": "Bob Jones", "email": "bob@example.com", "status": "maybe"}
    # Act
    ok, result = validate_user_data(payload)
    # Assert
    assert ok is False
    assert "error" in result


def test_validator_rejects_non_dict():
    # Arrange
    payload = ["Bob Jones", "bob@example.com", "active"]
    # Act
    ok, result = validate_user_data(payload)
    # Assert
    assert ok is False
    assert "error" in result


# --- ROUTE TESTS ---

def test_get_users_empty(client):
    # Arrange - database is empty
    # Act
    res = client.get("/users")
    # Assert
    assert res.status_code == 200
    assert res.get_json() == []


def test_get_users_with_data(client, seed):
    # Arrange - one user already seeded
    # Act
    res = client.get("/users")
    # Assert
    assert res.status_code == 200
    assert len(res.get_json()) == 1


def test_get_single_user(client, seed):
    # Arrange
    user_id = seed.id
    # Act
    res = client.get(f"/users/{user_id}")
    # Assert
    assert res.status_code == 200
    assert res.get_json()["name"] == "Alice Smith"
    assert res.get_json()["email"] == "alice@example.com"


def test_get_single_user_not_found(client):
    # Arrange
    user_id = 999
    # Act
    res = client.get(f"/users/{user_id}")
    # Assert
    assert res.status_code == 404


def test_create_user(client):
    # Arrange
    payload = {"name": "Bob Jones", "email": "bob@example.com", "status": "active"}
    # Act
    res = client.post("/users", json=payload)
    # Assert
    assert res.status_code == 201
    assert res.get_json()["name"] == "Bob Jones"
    assert res.get_json()["email"] == "bob@example.com"


def test_create_user_duplicate_email(client, seed):
    # Arrange - try to use the seeded user's email
    payload = {"name": "Alice 2", "email": "alice@example.com", "status": "active"}
    # Act
    res = client.post("/users", json=payload)
    # Assert
    assert res.status_code == 409
    assert "error" in res.get_json()


def test_create_user_missing_data(client):
    # Arrange - missing email
    payload = {"name": "Bob Jones", "status": "active"}
    # Act
    res = client.post("/users", json=payload)
    # Assert
    assert res.status_code == 400
    assert "error" in res.get_json()


def test_create_user_invalid_status(client):
    # Arrange
    payload = {"name": "Bob Jones", "email": "bob@example.com", "status": "bad"}
    # Act
    res = client.post("/users", json=payload)
    # Assert
    assert res.status_code == 400
    assert "error" in res.get_json()


def test_create_user_bad_json(client):
    # Arrange
    raw_body = "not json"
    # Act
    res = client.post("/users", data=raw_body, content_type="application/json")
    # Assert
    assert res.status_code == 400


def test_update_user(client, seed):
    # Arrange
    payload = {"name": "Alice Cooper", "email": "alice.c@example.com", "status": "suspended"}
    # Act
    res = client.put(f"/users/{seed.id}", json=payload)
    # Assert
    assert res.status_code == 200
    assert res.get_json()["name"] == "Alice Cooper"
    assert res.get_json()["email"] == "alice.c@example.com"
    assert res.get_json()["status"] == "suspended"


def test_update_user_duplicate_email(client, seed):
    # Arrange - create a second user first
    second_user = User(name="Bob", email="bob@example.com")
    db.session.add(second_user)
    db.session.commit()

    # Try to update seed user to Bob's email
    payload = {"name": "Alice", "email": "bob@example.com", "status": "active"}
    # Act
    res = client.put(f"/users/{seed.id}", json=payload)
    # Assert
    assert res.status_code == 409
    assert "error" in res.get_json()


def test_update_user_not_found(client):
    # Arrange
    payload = {"name": "Ghost", "email": "ghost@example.com", "status": "active"}
    # Act
    res = client.put("/users/999", json=payload)
    # Assert
    assert res.status_code == 404


def test_update_user_invalid_data(client, seed):
    # Arrange - empty email
    payload = {"name": "Alice", "email": "", "status": "active"}
    # Act
    res = client.put(f"/users/{seed.id}", json=payload)
    # Assert
    assert res.status_code == 400


def test_delete_user(client, seed):
    # Arrange
    user_id = seed.id
    # Act
    res = client.delete(f"/users/{user_id}")
    # Assert
    assert res.status_code == 200
    assert "deleted" in res.get_json()["message"]


def test_delete_user_not_found(client):
    # Arrange
    user_id = 999
    # Act
    res = client.delete(f"/users/{user_id}")
    # Assert
    assert res.status_code == 404