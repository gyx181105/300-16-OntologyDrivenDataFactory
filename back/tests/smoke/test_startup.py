
"""
ODGE 系统冒烟测试。

测试范围：
1. 配置中心
2. 应用生命周期
3. 数据目录初始化
4. 基础系统接口
5. API V1 路由
6. 请求追踪
7. 异常处理
8. CORS
9. 基础安全配置

运行方式：
    uv run pytest tests/smoke/ -v

测试原则：
1. 不依赖外部服务
2. 不使用真实业务数据
3. 使用独立临时存储目录
4. 不修改正式运行环境的数据
"""

from collections.abc import Iterator
from pathlib import Path
from uuid import UUID

import pytest

from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import (
    AppConfig,
    DatabaseConfig,
    EmbeddingConfig,
    EngineConfig,
    LLMConfig,
    LoggingConfig,
    OntologyConfig,
    Settings,
    StorageConfig,
)

from app.main import create_app


# ============================================================
# 01. Test Fixtures
# ============================================================

@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    """
    创建独立测试配置。

    所有测试数据存放在 pytest 临时目录中。
    禁止连接外部模型和本体服务。
    """

    data_root = tmp_path / "data"

    return Settings(
        _env_file=None,

        app=AppConfig(
            name="ODGE",
            environment="testing",
            debug=False,
            host="127.0.0.1",
            port=8000,
            api_prefix="/api/v1",
            cors_origins=[
                "http://localhost:3316",
            ],
        ),

        database=DatabaseConfig(
            path=data_root / "metadata" / "test.db",
            echo=False,
        ),

        storage=StorageConfig(
            root=data_root,
        ),

        llm=LLMConfig(
            enabled=False,
            api_key="smoke-test-llm-secret",
        ),

        embedding=EmbeddingConfig(
            enabled=False,
        ),

        ontology=OntologyConfig(
            provider="local",
            local_path=data_root / "ontology",
            kee_api_key="smoke-test-kee-secret",
        ),

        engine=EngineConfig(
            require_human_review=True,
        ),

        logging=LoggingConfig(
            level="INFO",
            enable_console=False,
            enable_file=True,
        ),
    )


@pytest.fixture
def client(
    test_settings: Settings,
) -> Iterator[TestClient]:
    """
    创建 FastAPI 测试客户端。

    使用上下文管理器确保：
    1. 执行 Startup
    2. 执行测试请求
    3. 执行 Shutdown
    """

    application = create_app(test_settings)

    with TestClient(application) as test_client:
        yield test_client


# ============================================================
# 02. Configuration Tests
# ============================================================

def test_configuration(test_settings: Settings) -> None:
    """01. 验证测试配置。"""

    assert test_settings.app.name == "ODGE"

    assert test_settings.app.environment == "testing"

    assert test_settings.app.api_prefix == "/api/v1"

    assert test_settings.llm.enabled is False

    assert test_settings.embedding.enabled is False

    assert test_settings.ontology.provider == "local"

    assert test_settings.engine.require_human_review is True


def test_invalid_configuration() -> None:
    """02. 验证非法配置能够被拒绝。"""

    with pytest.raises(ValidationError):
        EngineConfig(
            matching_top_k=0,
        )

    with pytest.raises(ValidationError):
        AppConfig(
            port=70000,
        )


# ============================================================
# 03. Application Lifecycle Tests
# ============================================================

def test_application_lifecycle(
    test_settings: Settings,
) -> None:
    """03. 验证应用完整生命周期。"""

    application = create_app(test_settings)

    assert application.state.ready is False

    with TestClient(application) as test_client:

        assert application.state.ready is True

        assert application.state.started_at is not None

        response = test_client.get("/health")

        assert response.status_code == 200

    assert application.state.ready is False


def test_storage_initialization(
    client: TestClient,
    test_settings: Settings,
) -> None:
    """04. 验证运行目录自动创建。"""

    for directory in test_settings.storage.directories():

        assert directory.exists(), (
            f"Directory does not exist: {directory}"
        )

        assert directory.is_dir()

    assert test_settings.database.path.parent.is_dir()

    assert test_settings.ontology.local_path.is_dir()


# ============================================================
# 04. Basic System API Tests
# ============================================================

def test_root_endpoint(client: TestClient) -> None:
    """05. 验证应用根接口。"""

    response = client.get("/")

    assert response.status_code == 200

    body = response.json()

    assert body["success"] is True

    assert body["error"] is None

    assert body["data"]["name"] == "ODGE"

    assert body["data"]["status"] == "running"

    assert body["request_id"]


def test_health_endpoint(client: TestClient) -> None:
    """06. 验证存活检查接口。"""

    response = client.get("/health")

    assert response.status_code == 200

    body = response.json()

    assert body["success"] is True

    assert body["data"]["status"] == "healthy"

    assert body["data"]["service"] == "ODGE"

    assert body["error"] is None


def test_readiness_endpoint(client: TestClient) -> None:
    """07. 验证就绪检查接口。"""

    response = client.get("/ready")

    assert response.status_code == 200

    body = response.json()

    assert body["success"] is True

    assert body["data"]["status"] == "ready"


def test_not_ready_endpoint(client: TestClient) -> None:
    """08. 验证未就绪状态返回 HTTP 503。"""

    client.app.state.ready = False

    try:

        response = client.get("/ready")

        assert response.status_code == 503

        body = response.json()

        assert body["success"] is False

        assert body["data"] is None

        assert body["error"]["retryable"] is True

    finally:

        client.app.state.ready = True


# ============================================================
# 05. API V1 Tests
# ============================================================

def test_system_info(client: TestClient) -> None:
    """09. 验证系统信息接口。"""

    response = client.get("/api/v1/system/info")

    assert response.status_code == 200

    body = response.json()

    assert body["success"] is True

    data = body["data"]

    assert data["application"]["name"] == "ODGE"

    assert data["application"]["environment"] == "testing"

    assert data["application"]["uptime_seconds"] >= 0

    assert data["status"]["ready"] is True

    assert "metadata_database" in data["capabilities"]

    assert "compute_engine" in data["capabilities"]

    assert "llm" in data["capabilities"]

    assert "embedding" in data["capabilities"]

    assert "ontology" in data["capabilities"]

    assert (
        data["capabilities"]["llm"]["configured_enabled"]
        is False
    )


def test_api_version(client: TestClient) -> None:
    """10. 验证 API 版本接口。"""

    response = client.get("/api/v1/system/version")

    assert response.status_code == 200

    body = response.json()

    assert body["success"] is True

    assert body["data"]["api_version"] == "v1"

    assert body["data"]["api_prefix"] == "/api/v1"


def test_registered_routes(client: TestClient) -> None:
    """
    11. 验证 API 路由发现。

    回归测试：
    防止 FastAPI 嵌套路由导致公开接口发现为空。
    """

    response = client.get("/api/v1/system/routes")

    assert response.status_code == 200

    body = response.json()

    assert body["success"] is True

    data = body["data"]

    routes = data["routes"]

    assert data["total"] == len(routes)

    assert data["total"] >= 2

    operations = {
        (route["path"], method)
        for route in routes
        for method in route["methods"]
    }

    assert (
        "/api/v1/system/info",
        "GET",
    ) in operations

    assert (
        "/api/v1/system/version",
        "GET",
    ) in operations

    assert (
        "/api/v1/system/routes",
        "GET",
    ) not in operations

    assert len(operations) == len(routes)


def test_openapi_schema(client: TestClient) -> None:
    """12. 验证 OpenAPI 接口定义。"""

    response = client.get("/api/v1/openapi.json")

    assert response.status_code == 200

    schema = response.json()

    assert "openapi" in schema

    assert "paths" in schema

    assert "/health" in schema["paths"]

    assert "/ready" in schema["paths"]

    assert "/api/v1/system/info" in schema["paths"]

    assert "/api/v1/system/version" in schema["paths"]

    assert "/api/v1/system/routes" not in schema["paths"]


def test_api_documentation(client: TestClient) -> None:
    """13. 验证开发环境 API 文档。"""

    swagger = client.get("/docs")

    redoc = client.get("/redoc")

    assert swagger.status_code == 200

    assert redoc.status_code == 200

    assert "text/html" in swagger.headers["content-type"]

    assert "text/html" in redoc.headers["content-type"]


# ============================================================
# 06. Request Tracking Tests
# ============================================================

def test_request_id(client: TestClient) -> None:
    """14. 验证请求编号与响应头一致。"""

    response = client.get("/health")

    assert response.status_code == 200

    assert "X-Request-ID" in response.headers

    request_id = response.headers["X-Request-ID"]

    assert request_id == response.json()["request_id"]

    assert UUID(request_id).version == 4

    second_response = client.get("/health")

    assert (
        second_response.headers["X-Request-ID"]
        != request_id
    )


def test_process_time(client: TestClient) -> None:
    """15. 验证请求处理耗时。"""

    response = client.get("/health")

    assert "X-Process-Time-Ms" in response.headers

    duration_ms = float(
        response.headers["X-Process-Time-Ms"]
    )

    assert duration_ms >= 0


# ============================================================
# 07. Exception Handling Tests
# ============================================================

def test_not_found_exception(client: TestClient) -> None:
    """16. 验证 HTTP 404 统一异常响应。"""

    response = client.get("/not-exist")

    assert response.status_code == 404

    body = response.json()

    assert body["success"] is False

    assert body["data"] is None

    assert isinstance(body["error"], dict)

    assert body["error"]["code"]

    assert body["error"]["message"]

    assert body["request_id"]

    assert (
        response.headers["X-Request-ID"]
        == body["request_id"]
    )


# ============================================================
# 08. CORS Tests
# ============================================================

def test_allowed_cors_origin(client: TestClient) -> None:
    """17. 验证允许的前端跨域请求。"""

    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:3316",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200

    assert (
        response.headers["access-control-allow-origin"]
        == "http://localhost:3316"
    )


def test_rejected_cors_origin(client: TestClient) -> None:
    """18. 验证未授权来源的跨域预检。"""

    response = client.options(
        "/health",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 400

    assert (
        "access-control-allow-origin"
        not in response.headers
    )


# ============================================================
# 09. Basic Security Tests
# ============================================================

def test_sensitive_configuration(
    client: TestClient,
    test_settings: Settings,
) -> None:
    """19. 验证系统接口不泄露测试密钥和存储路径。"""

    response = client.get("/api/v1/system/info")

    assert response.status_code == 200

    response_text = response.text

    assert "smoke-test-llm-secret" not in response_text

    assert "smoke-test-kee-secret" not in response_text

    assert str(test_settings.database.path) not in response_text

    assert str(test_settings.storage.root) not in response_text


def test_production_documentation_disabled(
    test_settings: Settings,
) -> None:
    """20. 验证生产环境关闭调试文档及路由发现。"""

    production_app_config = test_settings.app.model_copy(
        update={
            "environment": "production",
        }
    )

    production_settings = test_settings.model_copy(
        update={
            "app": production_app_config,
        }
    )

    application = create_app(production_settings)

    with TestClient(application) as production_client:

        assert (
            production_client.get("/docs").status_code
            == 404
        )

        assert (
            production_client.get("/redoc").status_code
            == 404
        )

        assert (
            production_client.get(
                "/api/v1/openapi.json"
            ).status_code
            == 404
        )

        assert (
            production_client.get(
                "/api/v1/system/routes"
            ).status_code
            == 404
        )

        assert (
            production_client.get("/health").status_code
            == 200
        )
