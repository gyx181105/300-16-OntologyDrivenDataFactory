"""
ODGE 2.0 模型计算设备管理。

支持：
- macOS Intel CPU
- Apple Silicon MPS
- Linux / Windows CUDA
- 通用 CPU

禁止在用户明确指定的设备不可用时，
静默切换到其他设备。
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class DeviceInfo:
    """计算设备信息。"""

    device: str

    cuda_available: bool

    mps_available: bool

    device_name: str

    supports_fp16: bool

    supports_bf16: bool


def resolve_device(
    requested: str = "auto",
) -> DeviceInfo:

    import torch

    cuda_available = torch.cuda.is_available()

    mps_backend = getattr(
        torch.backends,
        "mps",
        None,
    )

    mps_available = bool(
        mps_backend
        and mps_backend.is_available()
    )

    requested = requested.lower().strip()

    if requested not in {
        "auto",
        "cpu",
        "mps",
        "cuda",
    }:
        raise ValueError(
            f"Unsupported device: {requested}"
        )

    if requested == "auto":

        if cuda_available:
            device = "cuda"

        elif mps_available:
            device = "mps"

        else:
            device = "cpu"

    else:
        device = requested

    if device == "cuda":

        if not cuda_available:
            raise RuntimeError(
                "CUDA device is unavailable"
            )

        return DeviceInfo(
            device="cuda",
            cuda_available=True,
            mps_available=mps_available,
            device_name=torch.cuda.get_device_name(0),
            supports_fp16=True,
            supports_bf16=(
                torch.cuda.is_bf16_supported()
            ),
        )

    if device == "mps":

        if not mps_available:
            raise RuntimeError(
                "Apple MPS device is unavailable"
            )

        return DeviceInfo(
            device="mps",
            cuda_available=cuda_available,
            mps_available=True,
            device_name="Apple Metal Performance Shaders",
            supports_fp16=True,
            supports_bf16=False,
        )

    return DeviceInfo(
        device="cpu",
        cuda_available=cuda_available,
        mps_available=mps_available,
        device_name="CPU",
        supports_fp16=False,
        supports_bf16=False,
    )