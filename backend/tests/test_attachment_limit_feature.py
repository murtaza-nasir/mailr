"""The session tells the apps the server's attachment limit, so compose checks the same number."""


async def test_session_has_the_attachment_limit(client, monkeypatch):
    from mailr.config import get_settings

    monkeypatch.setattr(get_settings(), "max_attachment_bytes", 12 * 1024 * 1024)
    me = (await client.get("/api/v1/auth/session")).json()
    assert me["features"]["max_attachment_bytes"] == 12 * 1024 * 1024
