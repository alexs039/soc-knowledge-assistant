def test_health_and_samples_indexed(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["chunks_indexed"] > 0


def test_api_key_required(client):
    r = client.post("/ask", json={"question": "How to block an IP?"}, headers={"X-API-Key": "wrong"})
    assert r.status_code == 401


def test_ask_returns_answer_with_sources(client, llm):
    r = client.post("/ask", json={"question": "SSH brute force: how do I block the IP?"})
    assert r.status_code == 200
    body = r.json()
    assert body["answer"] == llm.answer
    assert body["sources"][0]["source"] == "playbook-ssh-bruteforce.md"
    assert body["steps"][-1] == "generate"


def test_ask_validation(client):
    assert client.post("/ask", json={"question": ""}).status_code == 422


def test_upload_list_delete(client):
    files = {"files": ("vpn.txt", b"VPN access requires MFA with a hardware token.", "text/plain")}
    r = client.post("/documents", files=files)
    assert r.status_code == 200
    assert r.json() == [{"source": "vpn.txt", "chunks": 1}]
    assert "vpn.txt" in client.get("/documents").json()

    assert client.delete("/documents/vpn.txt").status_code == 204
    assert "vpn.txt" not in client.get("/documents").json()
    assert client.delete("/documents/vpn.txt").status_code == 404


def test_upload_rejects_bad_extension(client):
    files = {"files": ("evil.exe", b"MZ...", "application/octet-stream")}
    assert client.post("/documents", files=files).status_code == 415


def test_upload_strips_path(client):
    files = {"files": ("../../etc/notes.md", b"Some notes", "text/markdown")}
    r = client.post("/documents", files=files)
    assert r.json()[0]["source"] == "notes.md"
