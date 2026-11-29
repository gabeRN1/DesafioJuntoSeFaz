"""Testes do uso do IP real atrás de proxy."""
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.core.rate_limit import trust_proxy_headers


def make_app(hosts: list[str]) -> TestClient:
    app = FastAPI()
    trust_proxy_headers(app, hosts)

    @app.get("/ip")
    def ip(request: Request) -> dict[str, str]:
        return {"ip": request.client.host}

    return TestClient(app)


def test_forwarded_ip_is_used_when_proxy_is_trusted():
    client = make_app(["*"])
    response = client.get("/ip", headers={"X-Forwarded-For": "203.0.113.9"})
    assert response.json()["ip"] == "203.0.113.9"


def test_forwarded_header_is_ignored_without_trusted_proxy():
    client = make_app([])
    response = client.get("/ip", headers={"X-Forwarded-For": "203.0.113.9"})
    assert response.json()["ip"] != "203.0.113.9"
