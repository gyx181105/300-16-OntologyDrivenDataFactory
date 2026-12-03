
"""
ODGE API V1 统一路由管理。

负责：
1. API V1 路由注册
2. 系统信息接口
3. API 版本信息
4. 公开 API 接口发现

路由发现采用 OpenAPI Schema，
避免依赖 FastAPI 内部路由对象的具体实现。
"""

from time import perf_counter
from typing import Any

from fastapi import APIRouter, Request

from app.core.config import Settings
from app.core.exceptions import get_request_id


# ============================================================
# 01. API V1 主路由
# ============================================================

api_router = APIRouter()


# ============================================================
# 02. System 子路由
# ============================================================

system_router = APIRouter(
    prefix="/system",
    tags=["System"],
)


# ============================================================
# 03. 标准成功响应
# ============================================================

def success_response(
    request: Request,
    data: Any = None,
) -> dict[str, Any]:
    """构建统一 API 成功响应。"""

    return {
        "success": True,
        "data": data,
        "error": None,
        "request_id": get_request_id(request),
    }


# ============================================================
# 04. 系统信息接口
# ============================================================

@system_router.get(
    "/info",
    summary="System information",
)
async def system_info(
    request: Request,
) -> dict[str, Any]:
    """获取应用信息及当前系统能力状态。"""

    settings: Settings = request.app.state.settings

    started_at = getattr(
        request.app.state,
        "started_at",
        None,
    )

    uptime_seconds = (
        round(perf_counter() - started_at, 2)
        if started_at is not None
        else 0.0
    )

    ready = getattr(
        request.app.state,
        "ready",
        False,
    )

    data = {
        "application": {
            "name": settings.app.name,
            "full_name": settings.app.full_name,
            "version": settings.app.version,
            "environment": settings.app.environment,
            "uptime_seconds": uptime_seconds,
        },

        "status": {
            "ready": ready,
            "state": (
                "ready"
                if ready
                else "not_ready"
            ),
        },

        "capabilities": {
            "metadata_database": {
                "type": "sqlite",
                "initialized": False,
            },

            "compute_engine": {
                "type": "duckdb",
                "initialized": False,
            },

            "llm": {
                "configured_enabled": (
                    settings.llm.enabled
                ),
                "provider": settings.llm.provider,
                "initialized": False,
            },

            "embedding": {
                "configured_enabled": (
                    settings.embedding.enabled
                ),
                "provider": settings.embedding.provider,
                "initialized": False,
            },

            "ontology": {
                "provider": settings.ontology.provider,
                "initialized": False,
            },
        },
    }

    return success_response(
        request,
        data,
    )


# ============================================================
# 05. API 版本信息
# ============================================================

@system_router.get(
    "/version",
    summary="API version information",
)
async def api_version(
    request: Request,
) -> dict[str, Any]:
    """获取当前 API 版本及应用版本。"""

    settings: Settings = request.app.state.settings

    return success_response(
        request,
        {
            "application": settings.app.name,
            "application_version": settings.app.version,
            "api_version": "v1",
            "api_prefix": settings.app.api_prefix,
        },
    )


# ============================================================
# 05b. 模型配置（脱敏）
# ============================================================

@system_router.get(
    "/models",
    summary="Model gateway configuration",
)
async def system_models(
    request: Request,
) -> dict[str, Any]:
    """返回当前模型网关配置，不含 API Key 内容。"""

    from infrastructure.model_gateway.configuration import (
        load_models_config,
    )

    config = load_models_config()
    return success_response(
        request,
        config.public_dict(),
    )


@system_router.put(
    "/models",
    summary="Update model gateway settings",
)
async def update_system_models(
    request: Request,
) -> dict[str, Any]:
    """保存模型设置与密钥（写入 runtime store，不写 .env）。"""

    from fastapi import HTTPException
    from fastapi.concurrency import run_in_threadpool

    from app.api.v1.auth import current_user
    from infrastructure.model_gateway.configuration import (
        update_models_settings,
    )

    user = await current_user(request)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin required")

    try:
        payload = await request.json()
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail="Invalid JSON body"
        ) from exc

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=400, detail="Expected JSON object"
        )

    try:
        config = await run_in_threadpool(
            update_models_settings,
            payload,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422, detail=str(exc)
        ) from exc

    return success_response(request, config.public_dict())


@system_router.post(
    "/models/{slot}/probe",
    summary="Probe model connectivity",
)
async def probe_system_model(
    request: Request,
    slot: str,
) -> dict[str, Any]:
    """探测指定模型槽位是否可连通。

    可选 JSON body：provider / model / base_url，用于测试页面草稿而非仅已保存配置。
    """

    from fastapi import HTTPException
    from fastapi.concurrency import run_in_threadpool

    from infrastructure.model_gateway.probe import (
        probe_model_slot,
    )

    override: dict[str, Any] | None = None
    try:
        body = await request.json()
    except Exception:
        body = None
    if isinstance(body, dict):
        override = {
            key: body[key]
            for key in ("provider", "model", "base_url", "api_key")
            if key in body
        } or None

    try:
        result = await run_in_threadpool(
            probe_model_slot,
            slot,
            override,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return success_response(request, result)


@system_router.get(
    "/llm-usage",
    summary="LLM token usage statistics",
)
async def system_llm_usage(
    request: Request,
    limit: int = 100,
) -> dict[str, Any]:
    """汇总大模型调用的 token 消耗（按槽位 / 模型 + 最近明细）。"""

    from fastapi.concurrency import run_in_threadpool

    from infrastructure.model_gateway.usage_ledger import (
        summarize_usage,
    )

    data = await run_in_threadpool(
        summarize_usage,
        limit=limit,
    )
    return success_response(request, data)


# ============================================================
# 06. 公开 API 接口发现
# ============================================================

@system_router.get(
    "/routes",
    summary="Registered API routes",
    include_in_schema=False,
)
async def registered_routes(
    request: Request,
) -> dict[str, Any]:
    """
    基于 OpenAPI Schema 获取公开 V1 API 接口。

    仅用于开发和测试环境。
    不返回隐藏接口及尚未实现的规划接口。
    """

    from app.core.exceptions import (
        ResourceNotFoundError,
    )

    settings: Settings = request.app.state.settings

    if settings.app.environment == "production":
        raise ResourceNotFoundError()

    prefix = settings.app.api_prefix.rstrip("/")

    # 获取 FastAPI 生成的标准 OpenAPI 定义
    schema = request.app.openapi()

    paths = schema.get("paths", {})

    http_methods = {
        "get",
        "post",
        "put",
        "patch",
        "delete",
        "options",
        "head",
        "trace",
    }

    routes: list[dict[str, Any]] = []

    for path, operations in paths.items():

        # 仅返回 V1 业务接口
        if not path.startswith(f"{prefix}/"):
            continue

        for method, operation in operations.items():

            if method.lower() not in http_methods:
                continue

            if not isinstance(operation, dict):
                continue

            routes.append(
                {
                    "path": path,

                    "operation_id": operation.get(
                        "operationId"
                    ),

                    "methods": [
                        method.upper()
                    ],

                    "tags": operation.get(
                        "tags",
                        [],
                    ),

                    "summary": operation.get(
                        "summary"
                    ),

                    "description": operation.get(
                        "description"
                    ),
                }
            )

    routes.sort(
        key=lambda item: (
            item["path"],
            item["methods"][0],
        )
    )

    return success_response(
        request,
        {
            "api_version": "v1",
            "total": len(routes),
            "routes": routes,
        },
    )


# ============================================================
# 07. 注册子路由
# ============================================================

api_router.include_router(
    system_router
)


# ============================================================
# 08. 后续业务路由扩展
# ============================================================

# 后续根据实际研发进度逐步注册：
#
# projects_router
# sources_router
# datasets_router
# metadata_router
# profiling_router
# semantics_router
# mappings_router
# ontology_router
# rules_router
# workflows_router
# jobs_router
# reviews_router
# quality_router
# lineage_router
# exports_router
# benchmarks_router
