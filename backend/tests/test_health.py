def test_health_endpoint_status_code(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200


def test_health_endpoint_response_body(client):
    response = client.get("/api/v1/health")
    assert response.json() == {
        "status": "healthy",
        "service": "JobMate AI",
        "version": "0.1.0",
    }


def test_health_endpoint_content_type(client):
    response = client.get("/api/v1/health")
    assert "application/json" in response.headers["content-type"]
