from fastapi import FastAPI, status
from fastapi.testclient import TestClient

from app.core.exceptions import AppError, register_exception_handlers


def _build_test_app() -> FastAPI:
    test_app = FastAPI()
    register_exception_handlers(test_app)

    @test_app.get("/app-error")
    def raise_app_error() -> None:
        raise AppError(
            message="Invalid input",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="INVALID_INPUT",
        )

    @test_app.get("/unexpected-error")
    def raise_unexpected_error() -> None:
        raise RuntimeError("boom")

    return test_app


def test_app_error_mapping() -> None:
    client = TestClient(_build_test_app(), raise_server_exceptions=False)
    response = client.get("/app-error")
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert response.json() == {
        "error": {
            "code": "INVALID_INPUT",
            "message": "Invalid input",
        }
    }


def test_unexpected_error_mapping() -> None:
    client = TestClient(_build_test_app(), raise_server_exceptions=False)
    response = client.get("/unexpected-error")
    assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
    assert response.json() == {
        "error": {
            "code": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected internal error occurred.",
        }
    }
