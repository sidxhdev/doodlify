"""Doodle styles. Each has draw(frame_index, mask_half, view, people=..., frame=..., alpha=...) -> Canvas."""
from .aura import AuraStyle
from .crayon import CrayonStyle
from .eyes import EyesStyle
from .paint import PaintStyle
from .ribbon import RibbonStyle
from .rings import RingsStyle
from .spirals import SpiralsStyle
from .sticker import StickerStyle
from .star import StarStyle

STYLES = {"crayon": CrayonStyle, "paint": PaintStyle, "star": StarStyle, "rings": RingsStyle,
          "spirals": SpiralsStyle, "sticker": StickerStyle, "ribbon": RibbonStyle, "eyes": EyesStyle,
          "aura": AuraStyle}
