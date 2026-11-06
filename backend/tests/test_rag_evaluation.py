from __future__ import annotations

from uuid import uuid4


def test_retrieval_recall_at_three_for_knowledge_questions(client) -> None:
    email = f"evaluation-{uuid4().hex[:8]}@example.com"
    password = "evaluation-password-long"
    registration = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Evaluation User", "password": password},
    )
    assert registration.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    documents = {
        "leave-policy.txt": b"Annual leave policy: employees receive twenty days of paid leave.",
        "expense-policy.txt": b"Expense policy: submit receipts within thirty days of purchase.",
        "security-policy.txt": b"Security policy: report suspected phishing to the security team.",
    }
    for filename, content in documents.items():
        response = client.post(
            "/api/v1/documents/upload",
            headers=headers,
            files={"file": (filename, content, "text/plain")},
        )
        assert response.status_code == 201, response.text

    cases = [
        ("How many days of annual leave are provided?", "leave-policy.txt"),
        ("When should I submit purchase receipts?", "expense-policy.txt"),
        ("Who handles suspected phishing reports?", "security-policy.txt"),
    ]
    hits = 0
    for question, expected_document in cases:
        response = client.post(
            "/api/v1/search",
            headers=headers,
            json={"question": question, "top_k": 3},
        )
        assert response.status_code == 200
        top_three = [result["filename"] for result in response.json()["results"]]
        hits += expected_document in top_three

    recall_at_three = hits / len(cases)
    assert recall_at_three == 1.0
