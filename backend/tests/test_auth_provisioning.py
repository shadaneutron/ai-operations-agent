from app.services import provisioning
from tests.conftest import auth_headers, register

SNAPSHOT = [
    {
        "slug": "vodafone-eshop-terms",
        "title": "شروط المتجر الإلكتروني",
        "source_url": "https://web.vodafone.com.eg/ar/e-shop-terms-conditions",
        "language": "ar",
        "fetched_at": "2027-01-02T00:00:00+00:00",
        "content_hash": "abc123",
        "content": "# الاسترجاع\nيتم استرجاع المنتج بنفس حالته عند الشراء من خلال المتجر الإلكتروني.",
    }
]


def test_register_provisions_knowledge_base_and_login_roundtrip(client, monkeypatch):
    monkeypatch.setattr(provisioning, "load_knowledge_snapshot", lambda: SNAPSHOT)

    auth = register(client, "new.user@example.com", "Telecom Ops")
    headers = auth_headers(auth)

    documents = client.get("/api/documents", headers=headers).json()
    assert len(documents) == 1
    assert documents[0]["source_url"] == SNAPSHOT[0]["source_url"]
    assert documents[0]["chunk_count"] >= 1

    rules = client.get("/api/rules", headers=headers).json()
    assert rules, "default automation rules should be provisioned"

    # Wrong password is rejected; correct password logs back in.
    bad = client.post(
        "/api/auth/login", json={"email": "new.user@example.com", "password": "wrong-password"}
    )
    assert bad.status_code == 401
    good = client.post(
        "/api/auth/login", json={"email": "new.user@example.com", "password": "password123"}
    )
    assert good.status_code == 200
    assert good.json()["workspaces"][0]["name"] == "Telecom Ops"

    # Unauthenticated access is rejected.
    assert client.get("/api/requests").status_code == 401
