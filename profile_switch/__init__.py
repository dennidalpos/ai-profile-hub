"""AI Profile Hub desktop launcher."""

__version__ = "0.1.1"


def version_label():
    """Version shown in the UI, with the build number scripts/build.py embeds in compiled packages."""
    try:
        from . import _build_info
    except ImportError:
        return __version__
    commit = _build_info.COMMIT + ("-dirty" if _build_info.DIRTY else "")
    return f"{__version__} (build {_build_info.BUILD_NUMBER}, {commit})"
