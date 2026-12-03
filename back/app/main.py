
"""
ODGE - Ontology-Driven Governance Engine

FastAPI 应用入口。

负责：
1. 应用工厂
2. 应用生命周期管理
3. 配置中心加载
4. 运行目录初始化
5. 日志系统初始化
6. 全局异常处理
7. 请求上下文追踪
8. CORS 跨域配置
9. 基础健康检查
10. API V1 路由注册

本文件仅负责应用组装，不实现核心业务算法。
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from time import perf_counter
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from infrastructure.database.session import DatabaseManager
from infrastructure.database.bootstrap import bootstrap

from app.core.config import (
    Settings,
    get_settings,
    initialize_directories,
)

from app.core.exceptions import (
    get_request_id,
    register_exception_handlers,
)

from app.core.logging import (
    get_logger,
    log_context,
    setup_logging,
    shutdown_logging,
)


# ============================================================
# 01. 应用生命周期管理
# ============================================================

@asynccontextmanager
async def lifespan(
    app: FastAPI,
) -> AsyncIterator[None]:
    """管理应用启动、运行和关闭过程。"""

    settings: Settings = app.state.settings

    app.state.ready = False

    # 初始化数据存储目录
    initialize_directories(settings)

    # 初始化日志系统
    setup_logging(settings)

    log = get_logger("application")

    database = None
    try:

        log.info("ODGE application starting")
        from infrastructure.model_gateway.usage_ledger import configure as configure_llm_usage

        configure_llm_usage(settings.database.path)
        # 元数据库在所有环境都需要（认证、数据集、用量账本读取依赖）。
        # bootstrap 为幂等 create_all，正式迁移方案落地前用于服务器首启建表。
        database = DatabaseManager(settings)
        await database.initialize()
        await bootstrap(database)
        app.state.database = database

        # ----------------------------------------------------
        # 后续资源初始化位置
        # ----------------------------------------------------
        #
        # 1. SQLite metadata database
        # 2. DuckDB compute engine
        # 3. Ontology provider
        # 4. Embedding service
        # 5. LLM client
        # 6. Job runner
        #
        # 当前阶段不初始化尚未实现的模块。

        app.state.started_at = perf_counter()

        app.state.ready = True

        log.info("ODGE application started")

        # 应用运行阶段
        yield

    finally:

        app.state.ready = False

        log.info("ODGE application stopping")

        # ----------------------------------------------------
        # 后续资源释放位置
        # ----------------------------------------------------
        #
        # 1. Database connections
        # 2. DuckDB connections
        # 3. HTTP clients
        # 4. Background workers

        log.info("ODGE application stopped")

        if database is not None:
            await database.close()
        shutdown_logging()


# ============================================================
# 02. 请求追踪中间件
# ============================================================

def register_request_middleware(
    app: FastAPI,
) -> None:
    """注册请求追踪及性能统计中间件。"""

    log = get_logger("http")

    @app.middleware("http")
    async def request_context_middleware(
        request: Request,
        call_next,
    ) -> Response:

        # 服务端生成唯一请求编号
        request_id = uuid4().hex

        request.state.request_id = request_id

        start_time = perf_counter()

        with log_context(
            request_id=request_id,
        ):

            try:

                response = await call_next(request)

            except Exception as exc:

                duration_ms = round(
                    (perf_counter() - start_time) * 1000,
                    3,
                )

                log.bind(
                    request_id=request_id,
                    operation=request.method,
                    duration_ms=duration_ms,
                    error_type=type(exc).__name__,
                    status="failed",
                ).error(
                    "HTTP request failed"
                )

                # 交给全局异常处理器
                raise

            duration_ms = round(
                (perf_counter() - start_time) * 1000,
                3,
            )

            response.headers["X-Request-ID"] = (
                request_id
            )

            response.headers["X-Process-Time-Ms"] = (
                str(duration_ms)
            )

            request_logger = log.bind(
                request_id=request_id,
                operation=request.method,
                duration_ms=duration_ms,
                status=response.status_code,
            )

            if response.status_code >= 500:

                request_logger.error(
                    "HTTP request completed"
                )

            elif response.status_code >= 400:

                request_logger.warning(
                    "HTTP request completed"
                )

            else:

                request_logger.info(
                    "HTTP request completed"
                )

            return response


# ============================================================
# 03. CORS 跨域配置
# ============================================================

def register_cors(
    app: FastAPI,
    settings: Settings,
) -> None:
    """配置前后端跨域访问。"""

    app.add_middleware(
        CORSMiddleware,

        allow_origins=settings.app.cors_origins,

        allow_credentials=True,

        allow_methods=[
            "GET",
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
            "OPTIONS",
        ],

        allow_headers=[
            "Authorization",
            "Content-Type",
            "Accept",
        ],

        expose_headers=[
            "X-Request-ID",
            "X-Process-Time-Ms",
        ],
    )


# ============================================================
# 04. 基础系统路由
# ============================================================

def register_system_routes(
    app: FastAPI,
    settings: Settings,
) -> None:
    """
    注册应用基础系统接口。

    注意：
    /api/v1/system/info 已迁移至 api/v1/router.py。
    此处不再重复注册。
    """

    # --------------------------------------------------------
    # Root
    # --------------------------------------------------------

    @app.get(
        "/",
        tags=["System"],
        summary="Application information",
    )
    async def root(
        request: Request,
    ) -> dict[str, Any]:

        return {
            "success": True,
            "data": {
                "name": settings.app.name,
                "full_name": settings.app.full_name,
                "version": settings.app.version,
                "status": "running",
                "api_prefix": settings.app.api_prefix,
            },
            "error": None,
            "request_id": get_request_id(request),
        }

    # --------------------------------------------------------
    # Liveness
    # --------------------------------------------------------

    @app.get(
        "/health",
        tags=["System"],
        summary="Application liveness",
    )
    async def health(
        request: Request,
    ) -> dict[str, Any]:

        return {
            "success": True,
            "data": {
                "status": "healthy",
                "service": settings.app.name,
                "version": settings.app.version,
            },
            "error": None,
            "request_id": get_request_id(request),
        }

    # --------------------------------------------------------
    # Readiness
    # --------------------------------------------------------

    @app.get(
        "/ready",
        tags=["System"],
        summary="Application readiness",
    )
    async def readiness(
        request: Request,
        response: Response,
    ) -> dict[str, Any]:

        ready = getattr(
            request.app.state,
            "ready",
            False,
        )

        if not ready:
            response.status_code = 503

        return {
            "success": ready,
            "data": {
                "status": (
                    "ready"
                    if ready
                    else "not_ready"
                ),
            } if ready else None,
            "error": (
                None
                if ready
                else {
                    "code": "ODGE-1007",
                    "message": "Application is not ready",
                    "action": "retry",
                    "retryable": True,
                }
            ),
            "request_id": get_request_id(request),
        }


# ============================================================
# 05. Application Factory
# ============================================================

def create_app(
    settings: Settings | None = None,
) -> FastAPI:
    """创建并配置 FastAPI 应用实例。"""

    settings = settings or get_settings()

    docs_enabled = (
        settings.app.environment != "production"
    )

    app = FastAPI(
        title=settings.app.full_name,

        description=(
            "ODGE - Ontology-Driven Governance Engine. "
            "An ontology-driven intelligent data "
            "governance platform."
        ),

        version=settings.app.version,

        # 禁止向客户端暴露内部异常调用栈
        debug=False,

        lifespan=lifespan,

        docs_url=(
            "/docs"
            if docs_enabled
            else None
        ),

        redoc_url=(
            "/redoc"
            if docs_enabled
            else None
        ),

        openapi_url=(
            f"{settings.app.api_prefix}/openapi.json"
            if docs_enabled
            else None
        ),
    )

    # --------------------------------------------------------
    # Application State
    # --------------------------------------------------------

    app.state.settings = settings

    app.state.ready = False

    app.state.started_at = None

    # --------------------------------------------------------
    # Exception Handlers
    # --------------------------------------------------------

    register_exception_handlers(app)

    # --------------------------------------------------------
    # Middleware
    # --------------------------------------------------------

    register_request_middleware(app)

    register_cors(app, settings)

    # --------------------------------------------------------
    # Basic System Routes
    # --------------------------------------------------------

    register_system_routes(
        app,
        settings,
    )

    # --------------------------------------------------------
    # API V1 Routes
    # --------------------------------------------------------

    app.include_router(
        api_router,
        prefix=settings.app.api_prefix,
    )

    # 业务路由在 production 同样挂载；仅关闭 /docs（见上方 docs_enabled）。
    from fastapi import Depends, HTTPException
    from app.api.v1 import projects, datasets, governance, auth, course_ai

    async def browser_origin(request: Request):
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            if origin and origin not in settings.app.cors_origins:
                raise HTTPException(403, "Origin rejected")

    app.include_router(
        auth.router,
        prefix=settings.app.api_prefix,
        dependencies=[Depends(browser_origin)],
    )
    for module in (projects, datasets, governance, course_ai):
        app.include_router(
            module.router,
            prefix=settings.app.api_prefix,
            dependencies=[
                Depends(browser_origin),
                Depends(auth.active_user),
            ],
        )

    return app


# ============================================================
# 06. ASGI Application
# ============================================================

app = create_app()


# ============================================================
# 07. Local Development Entry
# ============================================================

if __name__ == "__main__":

    import uvicorn

    settings = get_settings()

    uvicorn.run(
        app,
        host=settings.app.host,
        port=settings.app.port,
        reload=False,
        access_log=False,
    )
