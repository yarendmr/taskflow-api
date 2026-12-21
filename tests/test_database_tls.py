"""Production database transport security tests."""

import certifi

from app.db.session import make_database_url


def test_production_database_url_validates_tls_certificate():
    url = make_database_url("production")

    assert url.query["sslmode"] == "verify-full"
    assert url.query["sslrootcert"] == certifi.where()


def test_local_database_url_does_not_force_tls():
    url = make_database_url("development")

    assert "sslmode" not in url.query
    assert "sslrootcert" not in url.query
