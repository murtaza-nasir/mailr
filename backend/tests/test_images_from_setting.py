""""Always display images from": the senders are an account setting, so every device has them."""


async def test_images_from_is_saved_lower_case_and_checked(client):
    r = await client.patch("/api/v1/me/settings", json={"images_from": ["News@Shop.example", "news@shop.example", "ann@x.example"]})
    assert r.status_code == 200, r.text
    me = (await client.get("/api/v1/auth/session")).json()
    assert me["settings"]["images_from"] == ["news@shop.example", "ann@x.example"]
    bad = await client.patch("/api/v1/me/settings", json={"images_from": ["not an address"]})
    assert bad.status_code == 400


async def test_images_from_defaults_to_empty(client):
    me = (await client.get("/api/v1/auth/session")).json()
    assert me["settings"]["images_from"] == []
