import pytest

from api.routes.ingestion import is_allowed_url
from main import assert_production_config


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8000/x.pdf",
        "http://169.254.169.254/latest/meta-data",
        "file:///etc/passwd",
        "https://res.cloudinary.com.evil.example/x.pdf",
    ],
)
def test_ingestion_rejects_hosts_outside_the_allow_list(url):
    assert not is_allowed_url(url)


def test_ingestion_accepts_cloudinary():
    assert is_allowed_url("https://res.cloudinary.com/demo/raw/upload/book.pdf")


def test_production_requires_an_api_key():
    class Production:
        ENVIRONMENT = "production"
        INTERNAL_API_KEY = ""

    with pytest.raises(RuntimeError):
        assert_production_config(Production())
