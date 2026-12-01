
"""
ODGE 统一日志系统。

负责：
1. 统一日志初始化
2. 控制台与文件日志
3. JSON 结构化日志
4. 日志上下文绑定
5. 算法执行性能计时
6. 基础敏感信息保护
7. 日志轮转与归档

注意：
运行日志不能替代正式的治理审计记录。
禁止将患者原始数据写入日志。
"""

import logging
import re
import sys

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import RLock
from time import perf_counter
from typing import Any

from loguru import logger

from app.core.config import Settings, get_settings


# ============================================================
# 01. 全局状态
# ============================================================

_logging_initialized = False

_logging_lock = RLock()


# ============================================================
# 02. 日志格式
# ============================================================

CONSOLE_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{extra[module]}</cyan> | "
    "job={extra[job_id]} | "
    "<level>{message}</level>"
)


FILE_FORMAT = (
    "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
    "{level: <8} | "
    "{extra[module]} | "
    "project={extra[project_id]} | "
    "job={extra[job_id]} | "
    "request={extra[request_id]} | "
    "{message}"
)


# ============================================================
# 03. 日志上下文
# ============================================================

DEFAULT_CONTEXT = {
    "module": "system",
    "project_id": "-",
    "job_id": "-",
    "request_id": "-",
    "dataset_id": "-",
    "stage": "-",
}


# 只允许经过定义的上下文字段进入日志。
# 不允许任意患者数据或业务对象进入 extra。

ALLOWED_CONTEXT_FIELDS = {
    "module",
    "project_id",
    "job_id",
    "request_id",
    "dataset_id",
    "stage",
    "operation",
    "duration_ms",
    "status",
    "error_type",
    "field_count",
    "row_count",
    "batch_index",
    "batch_total",
    "success_count",
    "failed_count",
}


# ============================================================
# 04. 基础敏感信息过滤
# ============================================================

SENSITIVE_PATTERNS = (
    # 中国大陆身份证号码
    (
        re.compile(
            r"(?<!\d)\d{17}[\dXx](?!\d)"
        ),
        "[REDACTED_ID]",
    ),

    # 中国大陆手机号码
    (
        re.compile(
            r"(?<!\d)1[3-9]\d{9}(?!\d)"
        ),
        "[REDACTED_PHONE]",
    ),

    # Email 地址
    (
        re.compile(
            r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}"
        ),
        "[REDACTED_EMAIL]",
    ),

    # Bearer Token
    (
        re.compile(
            r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+"
        ),
        "Bearer [REDACTED]",
    ),

    # 常见密钥及密码键值
    (
        re.compile(
            r"""(?i)\b(api[_-]?key|password|secret|token)"""
            r"""["']?\s*[:=]\s*"""
            r"""(?:"[^"]*"|'[^']*'|[^\s,;}\]]+)"""
        ),
        r"\1=[REDACTED]",
    ),
)


def redact_sensitive_text(value: str) -> str:
    """对常见敏感信息进行基础过滤。"""

    result = value

    for pattern, replacement in SENSITIVE_PATTERNS:
        result = pattern.sub(
            replacement,
            result,
        )

    return result


def sanitize_context_value(value: Any) -> Any:
    """仅允许简单标量进入日志上下文。"""

    if value is None:
        return None

    if isinstance(value, (bool, int, float)):
        return value

    if isinstance(value, str):
        return redact_sensitive_text(value[:256])

    # 禁止直接序列化 DataFrame、字典、
    # ORM 对象及其他复杂业务数据。
    return "[UNSUPPORTED_CONTEXT_VALUE]"


def sanitize_log_record(
    record: dict[str, Any],
) -> None:
    """在日志输出之前统一处理日志记录。"""

    record["message"] = redact_sensitive_text(
        record["message"]
    )

    safe_extra = DEFAULT_CONTEXT.copy()

    for key, value in record["extra"].items():

        if key not in ALLOWED_CONTEXT_FIELDS:
            continue

        safe_extra[key] = sanitize_context_value(
            value
        )

    # 保留异常类型，不输出原始异常对象。
    # 原始异常信息可能包含 SQL 参数、
    # 患者数据或文件内容。
    exception = record.get("exception")

    if exception is not None:
        safe_extra["error_type"] = (
            exception.type.__name__
        )

        record["exception"] = None

    record["extra"].clear()
    record["extra"].update(safe_extra)


# ============================================================
# 05. 标准 logging 适配器
# ============================================================

# 本仓库自有 logger：允许转发经脱敏后的消息正文。
# uvicorn/sqlalchemy 等仍只记占位，避免泄漏 SQL/请求体。
FIRST_PARTY_LOG_PREFIXES = (
    "odge.",
    "app.",
)


class InterceptHandler(logging.Handler):
    """
    将 Python 标准 logging 日志转发给 Loguru。

    FastAPI、Uvicorn、SQLAlchemy 等第三方组件
    通常使用 Python 标准 logging。
    """

    def emit(
        self,
        record: logging.LogRecord,
    ) -> None:

        try:
            level = logger.level(
                record.levelname
            ).name

        except ValueError:
            level = record.levelno

        context = {
            "module": record.name,
        }

        if record.exc_info and record.exc_info[0]:
            context["error_type"] = (
                record.exc_info[0].__name__
            )

        first_party = any(
            record.name == prefix.rstrip(".")
            or record.name.startswith(prefix)
            for prefix in FIRST_PARTY_LOG_PREFIXES
        )

        if first_party:
            try:
                raw = record.getMessage()
            except Exception:
                raw = ""
            message = redact_sensitive_text(
                (raw or "").replace("\n", " ")[:500]
            ) or "(empty)"
        else:
            # 第三方日志默认不转发原始消息，
            # 避免 SQL、请求参数等敏感信息泄漏。
            message = "Third-party log event"

        logger.bind(**context).log(level, message)


# ============================================================
# 06. 日志系统初始化
# ============================================================

def setup_logging(
    settings: Settings | None = None,
    *,
    force: bool = False,
) -> None:
    """初始化 ODGE 统一日志系统。"""

    global _logging_initialized

    with _logging_lock:

        if _logging_initialized and not force:
            return

        settings = settings or get_settings()

        config = settings.logging

        log_dir: Path = settings.storage.logs_dir

        # 移除 Loguru 默认输出。
        logger.remove()

        logger.configure(
            extra=DEFAULT_CONTEXT.copy(),
            patcher=sanitize_log_record,
        )

        # ----------------------------------------------------
        # 控制台日志
        # ----------------------------------------------------

        if config.enable_console:

            logger.add(
                sys.stderr,
                level=config.level,
                format=CONSOLE_FORMAT,
                colorize=sys.stderr.isatty(),
                backtrace=False,
                diagnose=False,
                enqueue=True,
            )

        # ----------------------------------------------------
        # 文件日志
        # ----------------------------------------------------

        if config.enable_file:

            log_dir.mkdir(
                parents=True,
                exist_ok=True,
            )

            # 系统运行日志
            logger.add(
                log_dir / "application.log",
                level=config.level,
                format=FILE_FORMAT,
                rotation=config.rotation,
                retention=config.retention,
                compression=config.compression,
                encoding="utf-8",
                serialize=True,
                enqueue=True,
                backtrace=False,
                diagnose=False,
            )

            # 独立异常日志
            logger.add(
                log_dir / "error.log",
                level="ERROR",
                format=FILE_FORMAT,
                rotation=config.rotation,
                retention=config.retention,
                compression=config.compression,
                encoding="utf-8",
                serialize=True,
                enqueue=True,
                backtrace=False,
                diagnose=False,
            )

        # ----------------------------------------------------
        # 接管 Python 标准日志
        # ----------------------------------------------------

        logging.basicConfig(
            handlers=[InterceptHandler()],
            level=config.level,
            force=True,
        )

        # 避免 Uvicorn 重复输出日志。
        for name in (
            "uvicorn",
            "uvicorn.error",
            "uvicorn.access",
            "fastapi",
        ):
            standard_logger = logging.getLogger(name)

            standard_logger.handlers.clear()
            standard_logger.propagate = True

        # SQLAlchemy 不输出 SQL 调试信息。
        logging.getLogger(
            "sqlalchemy.engine"
        ).setLevel(logging.WARNING)

        _logging_initialized = True

        logger.bind(
            module="system"
        ).info(
            "ODGE logging system initialized"
        )


# ============================================================
# 07. 统一日志访问入口
# ============================================================

def get_logger(
    module: str = "system",
    **context: Any,
):
    """获取带有模块及任务上下文的日志对象。"""

    safe_context = {
        key: sanitize_context_value(value)
        for key, value in context.items()
        if key in ALLOWED_CONTEXT_FIELDS
    }

    safe_context["module"] = (
        sanitize_context_value(module)
    )

    return logger.bind(**safe_context)


# ============================================================
# 08. 临时日志上下文
# ============================================================

@contextmanager
def log_context(
    **context: Any,
) -> Iterator[None]:
    """
    为当前代码执行范围绑定日志上下文。

    退出上下文后自动恢复。
    """

    safe_context = {
        key: sanitize_context_value(value)
        for key, value in context.items()
        if key in ALLOWED_CONTEXT_FIELDS
    }

    with logger.contextualize(**safe_context):
        yield


# ============================================================
# 09. 算法性能计时
# ============================================================

@contextmanager
def log_duration(
    operation: str,
    *,
    module: str = "engine",
    **context: Any,
) -> Iterator[None]:
    """记录某个操作的开始、结束及执行耗时。"""

    operation_logger = get_logger(
        module,
        **context,
    ).bind(
        operation=operation,
    )

    start_time = perf_counter()

    operation_logger.info(
        "Operation started"
    )

    try:

        yield

    except Exception as exc:

        duration_ms = round(
            (perf_counter() - start_time) * 1000,
            3,
        )

        operation_logger.bind(
            duration_ms=duration_ms,
            status="failed",
            error_type=type(exc).__name__,
        ).error(
            "Operation failed"
        )

        # 不吞掉业务异常。
        raise

    else:

        duration_ms = round(
            (perf_counter() - start_time) * 1000,
            3,
        )

        operation_logger.bind(
            duration_ms=duration_ms,
            status="success",
        ).info(
            "Operation completed"
        )


# ============================================================
# 10. 日志关闭
# ============================================================

def shutdown_logging() -> None:
    """刷新异步日志队列并关闭日志输出。"""

    global _logging_initialized

    with _logging_lock:

        logger.complete()
        logger.remove()

        _logging_initialized = False
