"""Engine helpers can be imported without initializing Qt."""

from .pipeline import FaceFusionPipeline

__all__ = ['FaceSwapWorker', 'FaceFusionPipeline']


def __getattr__(name):
    if name == 'FaceSwapWorker':
        from .worker import FaceSwapWorker
        return FaceSwapWorker
    raise AttributeError(name)
