"""Doodlify engine: photo -> 3D clip -> doodles, or video -> doodles.

    from engine import Settings, process_file
    process_file(Path("me.jpg"), Path("output"), Settings(style="crayon", motion="orbit"))
"""
from .media import DoodlifyError, kind_of
from .pipeline import Settings, output_name, process_file
from .spatial import MOTIONS
from .styles import STYLES

__all__ = ["MOTIONS", "STYLES", "DoodlifyError", "Settings", "kind_of", "output_name", "process_file"]
