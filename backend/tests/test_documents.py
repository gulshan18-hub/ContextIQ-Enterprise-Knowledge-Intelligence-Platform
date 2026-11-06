from __future__ import annotations

from uuid import uuid4


def _register_and_login(client) -> tuple[str, int]:
    email = f"docs-{uuid4().hex[:8]}@example.com"
    password = "a-long-test-password"
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Document Owner", "password": password},
    )
    assert response.status_code == 201
    organization_id = response.json()["organization_id"]
    token_response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert token_response.status_code == 200
    return token_response.json()["access_token"], organization_id


def test_upload_query_and_delete_document(client) -> None:
    token, _ = _register_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}
    content = (
        b"ContextIQ stores annual leave policy in the employee handbook. "
        b"Employees receive twenty days of annual leave each year."
    )
    upload_response = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("handbook.txt", content, "text/plain")},
    )

    assert upload_response.status_code == 201, upload_response.text
    document = upload_response.json()
    assert document["filename"] == "handbook.txt"
    assert document["chunk_count"] == 1

    query_response = client.post(
        "/api/v1/query",
        headers=headers,
        json={"question": "How many days of annual leave do employees receive?"},
    )

    assert query_response.status_code == 200, query_response.text
    result = query_response.json()
    assert "twenty days" in result["answer"]
    assert result["retrieval_mode"] == "keyword"
    assert result["citations"][0]["document_id"] == document["id"]
    assert result["citations"][0]["filename"] == "handbook.txt"

    delete_response = client.delete(
        f"/api/v1/documents/{document['id']}", headers=headers
    )
    assert delete_response.status_code == 204
    assert client.get("/api/v1/documents", headers=headers).json() == []


def test_documents_and_search_are_isolated_by_organization(client) -> None:
    owner_token, _ = _register_and_login(client)
    other_token, _ = _register_and_login(client)
    upload_response = client.post(
        "/api/v1/documents/upload",
        headers={"Authorization": f"Bearer {owner_token}"},
        files={
            "file": (
                "private.txt",
                b"The confidential project code is Project Juniper.",
                "text/plain",
            )
        },
    )
    assert upload_response.status_code == 201

    other_headers = {"Authorization": f"Bearer {other_token}"}
    assert client.get("/api/v1/documents", headers=other_headers).json() == []
    search_response = client.post(
        "/api/v1/search",
        headers=other_headers,
        json={"question": "What is the confidential project code?"},
    )
    assert search_response.status_code == 200
    assert search_response.json()["results"] == []

    delete_response = client.delete(
        f"/api/v1/documents/{upload_response.json()['id']}",
        headers=other_headers,
    )
    assert delete_response.status_code == 404


def test_upload_rejects_unsupported_and_invalid_content(client) -> None:
    token, _ = _register_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}

    unsupported = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("payload.exe", b"not allowed", "application/octet-stream")},
    )
    invalid_text = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("invalid.txt", b"\xff", "text/plain")},
    )

    assert unsupported.status_code == 415
    assert invalid_text.status_code == 422
