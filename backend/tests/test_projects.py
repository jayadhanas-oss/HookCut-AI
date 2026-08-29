from unittest.mock import patch

VALID_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


def test_create_project_requires_no_auth(client):
    """Anonymous users can submit a project without any Authorization header."""
    with patch("app.routers.projects.process_project.delay"):
        response = client.post(
            "/api/projects",
            json={"youtube_url": VALID_URL, "rights_confirmed": True},
        )
    assert response.status_code == 201


def test_create_project_requires_rights_confirmation(client):
    response = client.post(
        "/api/projects",
        json={"youtube_url": VALID_URL, "rights_confirmed": False},
    )
    assert response.status_code == 422


def test_create_project_rejects_invalid_url(client):
    response = client.post(
        "/api/projects",
        json={"youtube_url": "https://example.com/not-youtube", "rights_confirmed": True},
    )
    assert response.status_code == 422


@patch("app.routers.projects.process_project.delay")
def test_create_project_enqueues_job(mock_delay, client):
    response = client.post(
        "/api/projects",
        json={"youtube_url": VALID_URL, "rights_confirmed": True},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "pending"
    assert body["rights_confirmed"] is True
    # The public id is an unguessable UUID, not a sequential database id.
    assert len(body["id"]) == 36
    mock_delay.assert_called_once()


@patch("app.routers.projects.process_project.delay")
def test_get_project_by_public_id(mock_delay, client):
    create = client.post(
        "/api/projects",
        json={"youtube_url": VALID_URL, "rights_confirmed": True},
    )
    public_id = create.json()["id"]

    detail = client.get(f"/api/projects/{public_id}")
    assert detail.status_code == 200
    assert detail.json()["id"] == public_id


def test_get_project_not_found(client):
    response = client.get("/api/projects/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404


def test_get_project_rejects_garbage_id(client):
    response = client.get("/api/projects/not-a-uuid")
    assert response.status_code == 404


@patch("app.routers.projects.process_project.delay")
def test_guest_projects_are_isolated_by_unguessable_id(mock_delay, client):
    """Two anonymous visitors each get their own project; neither id guesses the other."""
    first = client.post(
        "/api/projects",
        json={"youtube_url": VALID_URL, "rights_confirmed": True},
    )
    second = client.post(
        "/api/projects",
        json={"youtube_url": VALID_URL, "rights_confirmed": True},
    )
    first_id = first.json()["id"]
    second_id = second.json()["id"]

    assert first_id != second_id

    # There is no endpoint that lists all projects, so knowing one id never
    # reveals another visitor's project.
    assert client.get("/api/projects").status_code == 405


@patch("app.routers.projects.process_project.delay")
def test_get_clips_for_new_project_is_empty(mock_delay, client):
    create = client.post(
        "/api/projects",
        json={"youtube_url": VALID_URL, "rights_confirmed": True},
    )
    public_id = create.json()["id"]

    clips = client.get(f"/api/projects/{public_id}/clips")
    assert clips.status_code == 200
    assert clips.json() == []


def test_download_unknown_clip_not_found(client):
    response = client.get("/api/clips/00000000-0000-0000-0000-000000000000/download")
    assert response.status_code == 404


@patch("app.routers.projects.process_project.delay")
def test_delete_project(mock_delay, client):
    create = client.post(
        "/api/projects",
        json={"youtube_url": VALID_URL, "rights_confirmed": True},
    )
    public_id = create.json()["id"]

    delete_response = client.delete(f"/api/projects/{public_id}")
    assert delete_response.status_code == 204

    get_response = client.get(f"/api/projects/{public_id}")
    assert get_response.status_code == 404
