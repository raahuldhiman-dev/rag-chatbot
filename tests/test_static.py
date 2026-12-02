def test_static_assets_must_revalidate(plain_client):
    # Un-hashed UI files must not be served from a stale browser cache.
    for path in ("/", "/app.js", "/styles.css"):
        res = plain_client.get(path)
        assert res.status_code == 200, path
        assert res.headers["cache-control"] == "no-cache", path


def test_api_responses_not_forced_no_cache(plain_client):
    res = plain_client.get("/health")
    assert res.status_code == 200
    assert "cache-control" not in res.headers


def test_index_has_mobile_drawer_hooks(plain_client):
    html = plain_client.get("/").text
    assert 'id="sidebarToggle"' in html
    assert 'id="sidebarBackdrop"' in html
    assert 'name="viewport"' in html
