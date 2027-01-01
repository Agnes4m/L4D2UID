from functools import lru_cache
from pathlib import Path
from random import Random

from gsuid_core.utils.image.convert import convert_img_sync
from PIL import Image, ImageDraw

from ..utils.l4_font import l4_font_main
from .pil_utils import ellipsis, plain_text

INK = "#161517"
PAPER = "#ffe8c1"
RED = "#cf311a"
MINT = "#53f6d3"
GOLD = "#ffd269"
MUTED = "#c5b9ab"
W = 900
HEADER = 268
ART = Path(__file__).parent / "texture2d" / "anne" / "survivors.png"
font = lru_cache(maxsize=48)(l4_font_main)


@lru_cache(maxsize=5)
def banner(role):
    with Image.open(ART) as atlas:
        top = round(atlas.height * role / 5) + 3
        bottom = round(atlas.height * (role + 1) / 5) - 3
        return atlas.crop((0, top, atlas.width, bottom)).convert("RGB").resize((W, HEADER), Image.Resampling.LANCZOS)


def label(draw, xy, value, size, color, width, anchor="lm", bold=False):
    value = plain_text(str(value))[:256]
    minimum = max(16, size * 2 // 3)
    while size > minimum and draw.textlength(value, font=font(size)) > width:
        size -= 2
    draw.text(
        xy,
        ellipsis(draw, value, font(size), width),
        anchor=anchor,
        font=font(size),
        fill=color,
        stroke_width=int(bold),
        stroke_fill=color,
    )


def slash(draw, x, y, w, h, color):
    slant = min(18, h // 3)
    draw.polygon([(x + slant, y), (x + w, y), (x + w - slant, y + h), (x, y + h)], fill=color)


def masthead(role, title, sub):
    header = banner(role).copy()
    layer = Image.new("RGBA", (510, 236))
    d = ImageDraw.Draw(layer)
    slash(d, -20, 7, 325, 51, INK)
    label(d, (36, 31), "ANNE   /   电信服", 28, PAPER, 254, bold=True)
    slash(d, -35, 64, 505, 101, "#100f10")
    label(d, (28, 110), title, 68, PAPER, 403, bold=True)
    width = min(433, int(font(23).getlength(sub)) + 65)
    slash(d, 10, 174, width, 43, RED)
    label(d, (39, 194), sub, 23, "white", width - 52)
    layer = layer.rotate(5, resample=Image.Resampling.BICUBIC, expand=True)
    header.paste(layer, (-15, -7), layer)
    return header


def canvas(role, title, sub, height):
    image = Image.new("RGB", (W, height), INK)
    image.paste(masthead(role, title, sub))
    d = ImageDraw.Draw(image)
    rng = Random(17)
    for y in range(HEADER - 6, height, 3):
        x = rng.randrange(1, 13)
        d.line((0, y, x, y), RED)
        d.line((W - x, y, W, y), "#8c281c")
    d.line((0, HEADER - 2, W, HEADER - 2), RED, 5)
    return image


def finish(image, y, note=""):
    d = ImageDraw.Draw(image)
    d.line((30, y, 870, y), RED, 3)
    label(d, (34, y + 27), note or "ANNE   /   电信服", 18, MUTED, 590)
    label(d, (866, y + 27), "anne.trygek.com", 19, PAPER, 220, "rm")
    return convert_img_sync(image.crop((0, 0, W, y + 55)))


def wrap(text, size=23, limit=805):
    current = ""
    for ch in plain_text(text):
        if font(size).getlength(current + ch) > limit:
            yield current
            current = ""
        current += ch
    if current:
        yield current


def report(role, title, sub, rows, note="", columns=()):
    lines = []
    for row in rows:
        if isinstance(row, str):
            lines.extend(wrap(row))
        else:
            lines.append(row)
    if columns:
        lines.insert(0, columns)
    image = canvas(role, title, sub, HEADER + 86 + sum(40 if isinstance(r, str) else 58 for r in lines))
    d = ImageDraw.Draw(image)
    y = HEADER + 12
    for row in lines:
        if isinstance(row, str):
            label(d, (42, y + 19), row, 23, MUTED, 811)
            y += 40
            continue
        key, *values = row
        if not values:
            slash(d, 22, y + 3, 855, 50, RED)
            label(d, (51, y + 26), key, 26, PAPER, 790, bold=True)
        else:
            heading = row is columns
            if heading:
                slash(d, 22, y + 3, 855, 50, RED)
            else:
                d.line((38, y + 56, 862, y + 56), "#504137")
            left = 340 if len(values) > 1 else 434
            label(d, (44, y + 27), key, 26, "white", left - 55)
            gap = (854 - left) // len(values)
            for i, v in enumerate(values):
                label(
                    d,
                    (left + gap * (i + 1), y + 27),
                    v,
                    23 if heading else 26,
                    PAPER if heading else MINT,
                    gap - 9,
                    "rm",
                )
        y += 58
    return finish(image, y + 14, note)
