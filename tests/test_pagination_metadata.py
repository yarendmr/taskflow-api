
from sqlalchemy.orm import Session

from app.api.v1.routers import tasks as tasks_router
from app.services.task_service import count_project_tasks

PROJECTS_URL = "/api/v1/projects"


def auth_headers(client, email="pagination@example.com"):
    """Register a user and return authentication headers."""

    password = "SecurePass123!"

    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
        },
    )
    assert response.status_code == 201

    response = client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": password,
        },
    )
    assert response.status_code == 200

    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def create_project(client, headers, name="Test Project"):
    """Create a project and return its ID."""

    response = client.post(
        PROJECTS_URL,
        headers=headers,
        json={"name": name},
    )

    assert response.status_code == 201
    return response.json()["id"]


def create_task(
    client,
    headers,
    project_id,
    title="Test Task",
    priority="medium",
):
    """Create a task and return its ID."""

    response = client.post(
        f"{PROJECTS_URL}/{project_id}/tasks",
        headers=headers,
        json={
            "title": title,
            "priority": priority,
        },
    )

    assert response.status_code == 201
    return response.json()["id"]


def test_project_total_count_is_optional(client):
    """Count projects only when requested."""

    headers = auth_headers(client)

    for number in range(3):
        create_project(
            client,
            headers,
            name=f"Project {number}",
        )

    normal_response = client.get(
        PROJECTS_URL,
        headers=headers,
    )

    assert normal_response.status_code == 200
    assert "X-Total-Count" not in normal_response.headers

    response = client.get(
        PROJECTS_URL,
        headers=headers,
        params={
            "offset": 1,
            "limit": 1,
            "include_total": True,
        },
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.headers["X-Total-Count"] == "3"


def test_project_count_respects_ownership(client):
    """Users must only see their own project count."""

    first_user = auth_headers(
        client,
        "first@example.com",
    )

    second_user = auth_headers(
        client,
        "second@example.com",
    )

    create_project(client, first_user, "First Project")
    create_project(client, first_user, "Second Project")
    create_project(client, second_user, "Other Project")

    response = client.get(
        PROJECTS_URL,
        headers=first_user,
        params={"include_total": True},
    )

    assert response.status_code == 200
    assert response.headers["X-Total-Count"] == "2"


def test_project_count_is_zero_when_empty(client):
    """An empty project collection must have total zero."""

    headers = auth_headers(client)

    response = client.get(
        PROJECTS_URL,
        headers=headers,
        params={"include_total": True},
    )

    assert response.status_code == 200
    assert response.json() == []
    assert response.headers["X-Total-Count"] == "0"


def test_task_total_count_is_optional(client):
    """Task count must ignore pagination limits."""

    headers = auth_headers(client)
    project_id = create_project(client, headers)

    for number in range(3):
        create_task(
            client,
            headers,
            project_id,
            title=f"Task {number}",
        )

    url = f"{PROJECTS_URL}/{project_id}/tasks"

    normal_response = client.get(
        url,
        headers=headers,
    )

    assert normal_response.status_code == 200
    assert "X-Total-Count" not in normal_response.headers

    response = client.get(
        url,
        headers=headers,
        params={
            "offset": 1,
            "limit": 1,
            "include_total": True,
        },
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.headers["X-Total-Count"] == "3"


def test_task_count_respects_filters(client):
    """Count only tasks matching all requested filters."""

    headers = auth_headers(client)
    project_id = create_project(client, headers)

    first_id = create_task(
        client,
        headers,
        project_id,
        "Rapor A",
        "high",
    )

    create_task(
        client,
        headers,
        project_id,
        "Rapor B",
        "high",
    )

    second_id = create_task(
        client,
        headers,
        project_id,
        "Rapor C",
        "low",
    )

    third_id = create_task(
        client,
        headers,
        project_id,
        "Notlar",
        "high",
    )

    url = f"{PROJECTS_URL}/{project_id}/tasks"

    for task_id in (first_id, second_id, third_id):
        response = client.patch(
            f"{url}/{task_id}",
            headers=headers,
            json={"status": "done"},
        )
        assert response.status_code == 200

    response = client.get(
        url,
        headers=headers,
        params={
            "status": "done",
            "priority": "high",
            "search": "rapor",
            "offset": 1,
            "limit": 1,
            "include_total": True,
        },
    )

    assert response.status_code == 200

    # One task matches, but offset skips it.
    assert response.json() == []

    # Total count must ignore offset and limit.
    assert response.headers["X-Total-Count"] == "1"


def test_task_count_empty_and_inaccessible(client):
    """Empty projects return zero; inaccessible projects return 404."""

    first_user = auth_headers(
        client,
        "owner@example.com",
    )

    project_id = create_project(client, first_user)

    url = f"{PROJECTS_URL}/{project_id}/tasks"

    response = client.get(
        url,
        headers=first_user,
        params={"include_total": True},
    )

    assert response.status_code == 200
    assert response.json() == []
    assert response.headers["X-Total-Count"] == "0"

    second_user = auth_headers(
        client,
        "outsider@example.com",
    )

    response = client.get(
        url,
        headers=second_user,
        params={"include_total": True},
    )

    assert response.status_code == 404
    assert "X-Total-Count" not in response.headers


def test_count_service_returns_none_for_missing_project(
    test_engine,
):
    """Counting an inaccessible project must return None."""

    with Session(test_engine) as db:
        result = count_project_tasks(
            db=db,
            project_id=999999,
            owner_id=999999,
        )

    assert result is None


def test_task_count_handles_project_disappearing(
    client,
    monkeypatch,
):
    """Handle a project disappearing between list and count."""

    headers = auth_headers(client)
    project_id = create_project(client, headers)

    monkeypatch.setattr(
        tasks_router,
        "count_project_tasks",
        lambda **kwargs: None,
    )

    response = client.get(
        f"{PROJECTS_URL}/{project_id}/tasks",
        headers=headers,
        params={"include_total": True},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Project not found.",
    }
