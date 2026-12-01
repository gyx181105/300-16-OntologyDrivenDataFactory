
"""
ODGE 统一异常处理体系。

负责：
1. 标准错误编码
2. 应用层异常类型
3. 异常处理策略建议
4. HTTP 错误响应转换
5. FastAPI 全局异常处理
6. 安全异常日志记录

注意：
本模块属于应用层。
独立 ODGE 算法内核不得直接依赖本模块。
"""

from dataclasses import dataclass
from enum import StrEnum
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.logging import get_logger


log = get_logger("exceptions")


# ============================================================
# 01. 异常处理策略
# ============================================================

class ErrorAction(StrEnum):
    """异常发生后的建议处理策略。"""

    ABORT = "abort"

    RETRY = "retry"

    REVIEW = "review"

    QUARANTINE = "quarantine"

    FIX_INPUT = "fix_input"


# ============================================================
# 02. 错误定义
# ============================================================

@dataclass(frozen=True, slots=True)
class ErrorSpec:
    """不可变的标准错误定义。"""

    code: str

    message: str

    status_code: int

    action: ErrorAction = ErrorAction.ABORT

    retryable: bool = False


# ============================================================
# 03. 标准错误编码
# ============================================================

class ErrorCode(Enum if False else StrEnum):
    """ODGE 全局错误编码。"""

    # --------------------------------------------------------
    # System: 1000 - 1999
    # --------------------------------------------------------

    INTERNAL_ERROR = "ODGE-1000"

    CONFIGURATION_ERROR = "ODGE-1001"

    RESOURCE_NOT_FOUND = "ODGE-1002"

    INVALID_REQUEST = "ODGE-1003"

    UNAUTHORIZED = "ODGE-1004"

    FORBIDDEN = "ODGE-1005"

    STATE_CONFLICT = "ODGE-1006"

    HTTP_ERROR = "ODGE-1007"

    # --------------------------------------------------------
    # Data Source: 2000 - 2999
    # --------------------------------------------------------

    SOURCE_CONNECTION_FAILED = "ODGE-2001"

    UNSUPPORTED_FILE_TYPE = "ODGE-2002"

    FILE_TOO_LARGE = "ODGE-2003"

    DATA_READ_FAILED = "ODGE-2004"

    EMPTY_DATASET = "ODGE-2005"

    # --------------------------------------------------------
    # Profiling: 3000 - 3999
    # --------------------------------------------------------

    PROFILING_FAILED = "ODGE-3001"

    TYPE_INFERENCE_FAILED = "ODGE-3002"

    INVALID_FIELD = "ODGE-3003"

    # --------------------------------------------------------
    # Semantic: 4000 - 4999
    # --------------------------------------------------------

    SEMANTIC_RECOGNITION_FAILED = "ODGE-4001"

    UNKNOWN_SEMANTIC_TYPE = "ODGE-4002"

    MATCHING_FAILED = "ODGE-4003"

    MAPPING_CONFLICT = "ODGE-4004"

    # --------------------------------------------------------
    # Ontology: 5000 - 5999
    # --------------------------------------------------------

    ONTOLOGY_NOT_FOUND = "ODGE-5001"

    CONCEPT_NOT_FOUND = "ODGE-5002"

    ONTOLOGY_CONSTRAINT_VIOLATION = "ODGE-5003"

    ONTOLOGY_VERSION_CONFLICT = "ODGE-5004"

    KEE_SERVICE_UNAVAILABLE = "ODGE-5005"

    # --------------------------------------------------------
    # Governance: 6000 - 6999
    # --------------------------------------------------------

    INVALID_GOVERNANCE_RULE = "ODGE-6001"

    UNSUPPORTED_OPERATOR = "ODGE-6002"

    COMPILATION_FAILED = "ODGE-6003"

    EXECUTION_FAILED = "ODGE-6004"

    REVIEW_REQUIRED = "ODGE-6005"

    APPROVAL_INVALID = "ODGE-6006"

    ROLLBACK_FAILED = "ODGE-6007"

    # --------------------------------------------------------
    # Model Service: 7000 - 7999
    # --------------------------------------------------------

    MODEL_SERVICE_UNAVAILABLE = "ODGE-7001"

    MODEL_TIMEOUT = "ODGE-7002"

    INVALID_MODEL_OUTPUT = "ODGE-7003"

    EMBEDDING_FAILED = "ODGE-7004"

    # --------------------------------------------------------
    # Quality: 8316 - 8999
    # --------------------------------------------------------

    QUALITY_VALIDATION_FAILED = "ODGE-8001"

    UNIT_INCOMPATIBLE = "ODGE-8002"

    CONSTRAINT_VIOLATION = "ODGE-8003"

    # --------------------------------------------------------
    # Storage: 9000 - 9999
    # --------------------------------------------------------

    STORAGE_READ_FAILED = "ODGE-9001"

    STORAGE_WRITE_FAILED = "ODGE-9002"

    DATABASE_ERROR = "ODGE-9003"


# ============================================================
# 04. 错误注册表
# ============================================================

def _spec(
    code: ErrorCode,
    message: str,
    status_code: int,
    action: ErrorAction = ErrorAction.ABORT,
    retryable: bool = False,
) -> ErrorSpec:
    """构建标准错误定义。"""

    return ErrorSpec(
        code=code.value,
        message=message,
        status_code=status_code,
        action=action,
        retryable=retryable,
    )


ERROR_REGISTRY: dict[ErrorCode, ErrorSpec] = {

    # System

    ErrorCode.INTERNAL_ERROR: _spec(
        ErrorCode.INTERNAL_ERROR,
        "Internal system error",
        500,
    ),

    ErrorCode.CONFIGURATION_ERROR: _spec(
        ErrorCode.CONFIGURATION_ERROR,
        "Invalid system configuration",
        500,
    ),

    ErrorCode.RESOURCE_NOT_FOUND: _spec(
        ErrorCode.RESOURCE_NOT_FOUND,
        "Resource not found",
        404,
    ),

    ErrorCode.INVALID_REQUEST: _spec(
        ErrorCode.INVALID_REQUEST,
        "Invalid request parameters",
        422,
        ErrorAction.FIX_INPUT,
    ),

    ErrorCode.UNAUTHORIZED: _spec(
        ErrorCode.UNAUTHORIZED,
        "Authentication required",
        401,
    ),

    ErrorCode.FORBIDDEN: _spec(
        ErrorCode.FORBIDDEN,
        "Access denied",
        403,
    ),

    ErrorCode.STATE_CONFLICT: _spec(
        ErrorCode.STATE_CONFLICT,
        "Resource state conflict",
        409,
    ),

    ErrorCode.HTTP_ERROR: _spec(
        ErrorCode.HTTP_ERROR,
        "HTTP request failed",
        400,
    ),

    # Data Source

    ErrorCode.SOURCE_CONNECTION_FAILED: _spec(
        ErrorCode.SOURCE_CONNECTION_FAILED,
        "Data source connection failed",
        503,
        ErrorAction.RETRY,
        True,
    ),

    ErrorCode.UNSUPPORTED_FILE_TYPE: _spec(
        ErrorCode.UNSUPPORTED_FILE_TYPE,
        "Unsupported file type",
        415,
        ErrorAction.FIX_INPUT,
    ),

    ErrorCode.FILE_TOO_LARGE: _spec(
        ErrorCode.FILE_TOO_LARGE,
        "Uploaded file exceeds size limit",
        413,
        ErrorAction.FIX_INPUT,
    ),

    ErrorCode.DATA_READ_FAILED: _spec(
        ErrorCode.DATA_READ_FAILED,
        "Failed to read source data",
        422,
        ErrorAction.FIX_INPUT,
    ),

    ErrorCode.EMPTY_DATASET: _spec(
        ErrorCode.EMPTY_DATASET,
        "Dataset is empty",
        422,
        ErrorAction.FIX_INPUT,
    ),

    # Profiling

    ErrorCode.PROFILING_FAILED: _spec(
        ErrorCode.PROFILING_FAILED,
        "Data profiling failed",
        500,
    ),

    ErrorCode.TYPE_INFERENCE_FAILED: _spec(
        ErrorCode.TYPE_INFERENCE_FAILED,
        "Field type inference failed",
        422,
        ErrorAction.REVIEW,
    ),

    ErrorCode.INVALID_FIELD: _spec(
        ErrorCode.INVALID_FIELD,
        "Invalid field definition",
        422,
        ErrorAction.FIX_INPUT,
    ),

    # Semantic

    ErrorCode.SEMANTIC_RECOGNITION_FAILED: _spec(
        ErrorCode.SEMANTIC_RECOGNITION_FAILED,
        "Semantic recognition failed",
        500,
    ),

    ErrorCode.UNKNOWN_SEMANTIC_TYPE: _spec(
        ErrorCode.UNKNOWN_SEMANTIC_TYPE,
        "Semantic type could not be resolved",
        422,
        ErrorAction.REVIEW,
    ),

    ErrorCode.MATCHING_FAILED: _spec(
        ErrorCode.MATCHING_FAILED,
        "Semantic matching failed",
        500,
    ),

    ErrorCode.MAPPING_CONFLICT: _spec(
        ErrorCode.MAPPING_CONFLICT,
        "Conflicting semantic mappings",
        409,
        ErrorAction.REVIEW,
    ),

    # Ontology

    ErrorCode.ONTOLOGY_NOT_FOUND: _spec(
        ErrorCode.ONTOLOGY_NOT_FOUND,
        "Ontology not found",
        404,
    ),

    ErrorCode.CONCEPT_NOT_FOUND: _spec(
        ErrorCode.CONCEPT_NOT_FOUND,
        "Ontology concept not found",
        404,
        ErrorAction.REVIEW,
    ),

    ErrorCode.ONTOLOGY_CONSTRAINT_VIOLATION: _spec(
        ErrorCode.ONTOLOGY_CONSTRAINT_VIOLATION,
        "Ontology constraint violation",
        422,
        ErrorAction.REVIEW,
    ),

    ErrorCode.ONTOLOGY_VERSION_CONFLICT: _spec(
        ErrorCode.ONTOLOGY_VERSION_CONFLICT,
        "Ontology version conflict",
        409,
        ErrorAction.REVIEW,
    ),

    ErrorCode.KEE_SERVICE_UNAVAILABLE: _spec(
        ErrorCode.KEE_SERVICE_UNAVAILABLE,
        "Knowledge service unavailable",
        503,
        ErrorAction.RETRY,
        True,
    ),

    # Governance

    ErrorCode.INVALID_GOVERNANCE_RULE: _spec(
        ErrorCode.INVALID_GOVERNANCE_RULE,
        "Invalid governance rule",
        422,
        ErrorAction.REVIEW,
    ),

    ErrorCode.UNSUPPORTED_OPERATOR: _spec(
        ErrorCode.UNSUPPORTED_OPERATOR,
        "Unsupported governance operator",
        422,
        ErrorAction.REVIEW,
    ),

    ErrorCode.COMPILATION_FAILED: _spec(
        ErrorCode.COMPILATION_FAILED,
        "Governance plan compilation failed",
        500,
    ),

    ErrorCode.EXECUTION_FAILED: _spec(
        ErrorCode.EXECUTION_FAILED,
        "Governance execution failed",
        500,
    ),

    ErrorCode.REVIEW_REQUIRED: _spec(
        ErrorCode.REVIEW_REQUIRED,
        "Human review is required",
        409,
        ErrorAction.REVIEW,
    ),

    ErrorCode.APPROVAL_INVALID: _spec(
        ErrorCode.APPROVAL_INVALID,
        "Governance approval is invalid",
        409,
        ErrorAction.REVIEW,
    ),

    ErrorCode.ROLLBACK_FAILED: _spec(
        ErrorCode.ROLLBACK_FAILED,
        "Governance rollback failed",
        500,
    ),

    # Model Service

    ErrorCode.MODEL_SERVICE_UNAVAILABLE: _spec(
        ErrorCode.MODEL_SERVICE_UNAVAILABLE,
        "Model service unavailable",
        503,
        ErrorAction.RETRY,
        True,
    ),

    ErrorCode.MODEL_TIMEOUT: _spec(
        ErrorCode.MODEL_TIMEOUT,
        "Model service request timed out",
        504,
        ErrorAction.RETRY,
        True,
    ),

    ErrorCode.INVALID_MODEL_OUTPUT: _spec(
        ErrorCode.INVALID_MODEL_OUTPUT,
        "Invalid model output",
        502,
        ErrorAction.REVIEW,
    ),

    ErrorCode.EMBEDDING_FAILED: _spec(
        ErrorCode.EMBEDDING_FAILED,
        "Embedding generation failed",
        500,
    ),

    # Quality

    ErrorCode.QUALITY_VALIDATION_FAILED: _spec(
        ErrorCode.QUALITY_VALIDATION_FAILED,
        "Data quality validation failed",
        422,
        ErrorAction.QUARANTINE,
    ),

    ErrorCode.UNIT_INCOMPATIBLE: _spec(
        ErrorCode.UNIT_INCOMPATIBLE,
        "Incompatible measurement units",
        422,
        ErrorAction.REVIEW,
    ),

    ErrorCode.CONSTRAINT_VIOLATION: _spec(
        ErrorCode.CONSTRAINT_VIOLATION,
        "Data constraint violation",
        422,
        ErrorAction.QUARANTINE,
    ),

    # Storage

    ErrorCode.STORAGE_READ_FAILED: _spec(
        ErrorCode.STORAGE_READ_FAILED,
        "Storage read failed",
        500,
    ),

    ErrorCode.STORAGE_WRITE_FAILED: _spec(
        ErrorCode.STORAGE_WRITE_FAILED,
        "Storage write failed",
        500,
    ),

    ErrorCode.DATABASE_ERROR: _spec(
        ErrorCode.DATABASE_ERROR,
        "Database operation failed",
        500,
    ),
}


# ============================================================
# 05. ODGE 基础异常
# ============================================================

class ODGEError(Exception):
    """所有 ODGE 应用层异常的基础类。"""

    default_code = ErrorCode.INTERNAL_ERROR

    def __init__(
        self,
        code: ErrorCode | None = None,
    ) -> None:

        self.error_code = code or self.default_code

        self.spec = ERROR_REGISTRY[self.error_code]

        self.code = self.spec.code

        self.message = self.spec.message

        self.status_code = self.spec.status_code

        self.action = self.spec.action

        self.retryable = self.spec.retryable

        super().__init__(self.message)


# ============================================================
# 06. 业务异常类型
# ============================================================

class ConfigurationError(ODGEError):

    default_code = ErrorCode.CONFIGURATION_ERROR


class ResourceNotFoundError(ODGEError):

    default_code = ErrorCode.RESOURCE_NOT_FOUND


class StateConflictError(ODGEError):

    default_code = ErrorCode.STATE_CONFLICT


class DataSourceError(ODGEError):

    default_code = ErrorCode.DATA_READ_FAILED


class ProfilingError(ODGEError):

    default_code = ErrorCode.PROFILING_FAILED


class SemanticError(ODGEError):

    default_code = ErrorCode.SEMANTIC_RECOGNITION_FAILED


class OntologyError(ODGEError):

    default_code = ErrorCode.ONTOLOGY_NOT_FOUND


class GovernanceError(ODGEError):

    default_code = ErrorCode.EXECUTION_FAILED


class ModelServiceError(ODGEError):

    default_code = ErrorCode.MODEL_SERVICE_UNAVAILABLE


class DataValidationError(ODGEError):

    default_code = ErrorCode.QUALITY_VALIDATION_FAILED


class StorageError(ODGEError):

    default_code = ErrorCode.STORAGE_READ_FAILED


class ReviewRequiredError(GovernanceError):

    default_code = ErrorCode.REVIEW_REQUIRED


# ============================================================
# 07. 请求追踪编号
# ============================================================

def get_request_id(request: Request) -> str:
    """
    获取服务端生成的请求编号。

    后续请求追踪中间件可以提前设置该编号。
    """

    request_id = getattr(
        request.state,
        "request_id",
        None,
    )

    if not isinstance(request_id, str) or not request_id:

        request_id = uuid4().hex

        request.state.request_id = request_id

    return request_id


# ============================================================
# 08. 标准错误响应
# ============================================================

def build_error_response(
    spec: ErrorSpec,
    request_id: str,
    *,
    status_code: int | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """构建统一且不包含敏感原始数据的错误响应。"""

    response_headers = dict(headers or {})

    response_headers["X-Request-ID"] = request_id

    return JSONResponse(
        status_code=(
            status_code
            if status_code is not None
            else spec.status_code
        ),
        headers=response_headers,
        content={
            "success": False,
            "data": None,
            "error": {
                "code": spec.code,
                "message": spec.message,
                "action": spec.action.value,
                "retryable": spec.retryable,
            },
            "request_id": request_id,
        },
    )


# ============================================================
# 09. ODGE 业务异常处理器
# ============================================================

async def odge_exception_handler(
    request: Request,
    exc: ODGEError,
) -> JSONResponse:

    request_id = get_request_id(request)

    error_logger = log.bind(
        request_id=request_id,
        error_type=type(exc).__name__,
        status=exc.code,
    )

    if exc.status_code >= 500:

        error_logger.error(
            "ODGE application error"
        )

    else:

        error_logger.warning(
            "ODGE business exception"
        )

    return build_error_response(
        exc.spec,
        request_id,
    )


# ============================================================
# 10. FastAPI 请求参数校验异常
# ============================================================

async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:

    request_id = get_request_id(request)

    # 不记录 exc.body 或 exc.errors()。
    # 其中可能包含患者数据或敏感输入值。

    log.bind(
        request_id=request_id,
        error_type=type(exc).__name__,
    ).warning(
        "Request validation failed"
    )

    return build_error_response(
        ERROR_REGISTRY[ErrorCode.INVALID_REQUEST],
        request_id,
    )


# ============================================================
# 11. HTTP 异常处理器
# ============================================================

HTTP_ERROR_MAPPING = {
    401: ErrorCode.UNAUTHORIZED,
    403: ErrorCode.FORBIDDEN,
    404: ErrorCode.RESOURCE_NOT_FOUND,
    409: ErrorCode.STATE_CONFLICT,
    413: ErrorCode.FILE_TOO_LARGE,
    415: ErrorCode.UNSUPPORTED_FILE_TYPE,
    422: ErrorCode.INVALID_REQUEST,
}


async def http_exception_handler(
    request: Request,
    exc: HTTPException,
) -> JSONResponse:

    request_id = get_request_id(request)

    code = HTTP_ERROR_MAPPING.get(
        exc.status_code,
        ErrorCode.HTTP_ERROR,
    )

    # 默认不回传 detail，避免第三方异常泄漏。
    # 对本服务主动抛出的短字符串 detail（如 CSV/治理校验），允许安全回传。
    registry_spec = ERROR_REGISTRY[code]
    detail = exc.detail
    safe_detail = (
        detail
        if (
            isinstance(detail, str)
            and 0 < len(detail) <= 400
            and "\n" not in detail
            and "Traceback" not in detail
        )
        else None
    )
    if safe_detail:
        from dataclasses import replace

        spec = replace(registry_spec, message=safe_detail)
    else:
        spec = registry_spec

    log.bind(
        request_id=request_id,
        error_type=type(exc).__name__,
        status=exc.status_code,
    ).warning(
        f"HTTP request failed: {safe_detail}"
        if safe_detail
        else "HTTP request failed"
    )

    return build_error_response(
        spec,
        request_id,
        status_code=exc.status_code,
        headers=exc.headers,
    )


# ============================================================
# 12. 未知系统异常处理器
# ============================================================

async def unhandled_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:

    request_id = get_request_id(request)

    # 不向客户端返回原始异常信息、
    # SQL、文件路径或完整调用栈。

    log.bind(
        request_id=request_id,
        error_type=type(exc).__name__,
    ).error(
        "Unhandled system exception"
    )

    return build_error_response(
        ERROR_REGISTRY[ErrorCode.INTERNAL_ERROR],
        request_id,
    )


# ============================================================
# 13. 全局异常处理器注册
# ============================================================

def register_exception_handlers(
    app: FastAPI,
) -> None:
    """将统一异常处理器注册到 FastAPI。"""

    app.add_exception_handler(
        ODGEError,
        odge_exception_handler,
    )

    app.add_exception_handler(
        RequestValidationError,
        validation_exception_handler,
    )

    app.add_exception_handler(
        HTTPException,
        http_exception_handler,
    )

    app.add_exception_handler(
        Exception,
        unhandled_exception_handler,
    )
