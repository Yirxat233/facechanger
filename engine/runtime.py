"""Shared runtime choices for the desktop and Web launchers."""


def execution_providers() -> list[str]:
    """Only request providers supported by the installed ONNX Runtime."""
    try:
        import onnxruntime
        available = onnxruntime.get_available_providers()
    except ImportError:
        return ["cpu"]
    return (["cuda"] if "CUDAExecutionProvider" in available else []) + ["cpu"]
