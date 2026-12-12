"""Doodle styles. Each has draw(frame_index, mask_half, view) -> Canvas."""
from .crayon import CrayonStyle
from .paint import PaintStyle

STYLES = {"crayon": CrayonStyle, "paint": PaintStyle}
