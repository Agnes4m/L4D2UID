import math
import random
import re
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw

_IMAGE_CACHE: dict[Path, Image.Image] = {}


def prepare_bg(
    texture_dir: Optional[Path] = None,
    w: int = 900,
    h: int = 1200,
) -> Image.Image:
    """创建背景图：不拉伸，宽度固定，高度不够则平铺、超出则居中裁剪"""
    if texture_dir is None:
        texture_dir = Path(__file__).parent / "texture2d" / "anne" / "bg"
    bg_files = list(texture_dir.glob("*.png"))
    if not bg_files:
        bg = Image.new("RGBA", (w, h), (10, 14, 23))
        overlay = Image.new("RGBA", bg.size, (10, 14, 23, 210))
        return Image.alpha_composite(bg, overlay)

    src = Image.open(random.choice(bg_files)).convert("RGBA")
    sw, sh = src.size

    # 1. 按宽度缩放（保持比例）
    ratio = w / sw
    new_w = w
    new_h = int(sh * ratio)
    src = src.resize((new_w, new_h), Image.LANCZOS)

    # 2. 高度处理
    if new_h < h:
        # 平铺至足够高度
        tiles = math.ceil(h / new_h)
        canvas = Image.new("RGBA", (w, new_h * tiles))
        for i in range(tiles):
            canvas.paste(src, (0, i * new_h))
        src = canvas
        # 从顶部开始裁剪
        src = src.crop((0, 0, w, h))
    elif new_h > h:
        # 居中裁剪
        top = (new_h - h) // 2
        src = src.crop((0, top, w, top + h))

    overlay = Image.new("RGBA", (w, h), (10, 14, 23, 210))
    return Image.alpha_composite(src, overlay)


class Colors:
    PRIMARY = (83, 246, 211)
    SECONDARY = (45, 212, 191)
    TEXT_DARK = (255, 241, 217)
    TEXT_LIGHT = (255, 241, 217)
    TEXT_GRAY = (107, 114, 128)
    TEXT_LIGHT_GRAY = (205, 190, 172)
    BG_LIGHT = (39, 34, 33)
    BG_DARK = (10, 14, 23)
    ACCENT_BLUE = (83, 246, 211)
    ACCENT_CYAN = (83, 246, 211)
    ACCENT_TEAL = (45, 212, 191)
    ACCENT_RED = (251, 113, 133)
    ACCENT_GREEN = (52, 211, 153)
    ACCENT_YELLOW = (250, 204, 21)
    ACCENT_PURPLE = (167, 139, 250)
    PROFESSIONAL_BG = (39, 34, 33)
    PROFESSIONAL_CARD = (39, 34, 33)
    PROFESSIONAL_BORDER = (101, 76, 60)
    PROFESSIONAL_TITLE = (83, 246, 211)


def load_image(path: Path) -> Image.Image:
    if path not in _IMAGE_CACHE:
        img = Image.open(path)
        if img.mode != "RGBA":
            img = img.convert("RGBA")
        _IMAGE_CACHE[path] = img
    return _IMAGE_CACHE[path].copy()


# core_font 是简体中文字体，emoji 与泰文/塔纳等异体字会渲染成方块，绘图前统一白名单过滤
_FONT_SAFE_RE = re.compile(
    "[^"
    "\u0020-\u007e"  # ASCII
    "\u00a0-\u04ff"  # 拉丁补充 / 希腊 / 西里尔
    "\u2000-\u206f"  # 通用标点
    "\u2100-\u214f"  # 字母式符号
    "\u2190-\u21ff"  # 箭头
    "\u2460-\u24ff"  # 带圈字符
    "\u25a0-\u25ff"  # 几何图形
    "\u2605\u2606\u266a\u266b"  # ★ ☆ ♪ ♫
    "\u3000-\u303f"  # 中日标点
    "\u3041-\u3096"  # 平假名
    "\u30a1-\u30fa"  # 片假名
    "\u3400-\u4dbf"  # CJK 扩展 A
    "\u4e00-\u9fff"  # CJK
    "\uff01-\uff5e"  # 全角
    "]"
)


def plain_text(text: str) -> str:
    """只保留中文字体能渲染的字符，避免昵称里的生僻字符变方块。"""
    return _FONT_SAFE_RE.sub("", text).strip()


def ellipsis(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> str:
    """按像素宽度截断，超出补省略号。"""
    if draw.textlength(text, font=font) <= max_w:
        return text
    while text and draw.textlength(text + "…", font=font) > max_w:
        text = text[:-1]
    return text + "…"
