import pytest


@pytest.mark.parametrize("path", ["/filter", "/authors/new", "/papers/new", "/health"])
def test_pages_load(client, path):
    assert client.get(path).status_code == 200


def test_root_redirects_to_filter(client):
    r = client.get("/")
    assert r.status_code == 302 and r.headers["Location"].endswith("/filter")


def test_404_page(client):
    assert client.get("/nope").status_code == 404
