import pytest

from app.utils import is_safe_next, normalize_doi


@pytest.mark.parametrize("raw", [
    "10.1038/S41586-020-2649-2", "https://doi.org/10.1038/s41586-020-2649-2",
    "http://dx.doi.org/10.1038/s41586-020-2649-2", "doi: 10.1038/s41586-020-2649-2",
])
def test_normalize_doi(raw):
    assert normalize_doi(raw) == "10.1038/s41586-020-2649-2"


@pytest.mark.parametrize("raw", [None, "", "hello", "11.1234/x"])
def test_invalid_doi(raw):
    assert normalize_doi(raw) is None


def test_safe_next():
    assert is_safe_next("/papers/new")
    assert not is_safe_next("https://evil.com")
    assert not is_safe_next("//evil.com")
    assert not is_safe_next(None)
