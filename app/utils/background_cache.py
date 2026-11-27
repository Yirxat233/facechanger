"""Reuse scaled backgrounds across panels until the window size changes."""
from PyQt5.QtCore import Qt


def scaled_background(pixmap, host):
    size = host.size()
    size_key = (size.width(), size.height())
    if getattr(host, '_background_size', None) != size_key:
        host._background_size = size_key
        host._scaled_backgrounds = {}
    key = pixmap.cacheKey()
    cache = host._scaled_backgrounds
    if key not in cache:
        # A window uses a clear background and a blurred background.
        if len(cache) >= 2:
            cache.clear()
        cache[key] = pixmap.scaled(size, Qt.KeepAspectRatioByExpanding,
                                   Qt.SmoothTransformation)
    return cache[key]
