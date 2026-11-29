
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
