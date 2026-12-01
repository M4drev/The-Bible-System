"""Composição editorial compartilhada pela prévia e pelo MP4."""

import json
from pathlib import Path
from random import Random

from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError


WIDTH, HEIGHT = 720, 1280
VIDEO_WIDTH, VIDEO_HEIGHT = 624, 468
MAX_ANCHOR = 160
PHOTO_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")
FONTS = Path(__file__).with_name("fonts")
CANVAS, WASH, INK = "#1c1c1c", "#252932", "#f2f4f8"
RULE, TICK, BLUE = "#323b49", "#42516a", "#4d7cff"


def credits(root: Path):
    root = root.resolve()
    manifest = read_manifest(root)
    source = manifest.get("source")
    title = source.get("title") if isinstance(source, dict) else None
    title = " ".join(title[:512].split()) if isinstance(title, str) else ""
    for item in manifest_files(manifest):
        if isinstance(item, dict) and item.get("kind") == "thumbnail" and isinstance(item.get("path"), str):
            relative = Path(item["path"])
            if not relative.is_absolute() and ".." not in relative.parts:
                thumbnail = local_photo(root, root / relative)
                if thumbnail:
                    return title, thumbnail
    for ext in PHOTO_EXTENSIONS:
        for candidate in (root / f"thumbnail{ext}", root / "thumbnail" / f"content{ext}"):
            thumbnail = local_photo(root, candidate)
            if thumbnail:
                return title, thumbnail
    return title, None


def read_manifest(root: Path) -> dict:
    path = root / "manifest.json"
    try:
        if not path.is_symlink() and path.is_file() and path.stat().st_size <= 2 * 1024 * 1024:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if isinstance(data, dict):
                return data
    except (OSError, ValueError, RecursionError):
        pass
    return {}


def manifest_files(manifest):
    files = manifest.get("files")
    return files if isinstance(files, list) else []


def local_photo(root: Path, path: Path):
    try:
        if (path.suffix.lower() not in PHOTO_EXTENSIONS or path.resolve(strict=True) != path
                or not path.is_relative_to(root) or not path.is_file()
                or path.stat().st_size > 16 * 1024 * 1024):
            return None
        with Image.open(path, formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height <= 20_000_000:
                return ImageOps.fit(ImageOps.exif_transpose(image).convert("RGB"), (168, 94), Image.Resampling.LANCZOS)
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
        return None
    return None


def wrap(text, font, width):
    lines, line = [], ""
    for word in text.split():
        candidate = f"{line} {word}" if line else word
        if font.getlength(candidate) <= width:
            line = candidate
            continue
        if line:
            lines.append(line)
        line = ""
        for character in word:
            if font.getlength(line + character) > width:
                lines.append(line)
                line = ""
            line += character
    if line:
        lines.append(line)
    return lines


def fitted_text(text, width, max_height, preferred_size, min_size=22):
    for size in range(preferred_size, min_size - 1, -2):
        font = ImageFont.truetype(FONTS / "IBMPlexSerif-Regular.ttf", size)
        lines = wrap(text, font, width)
        spacing = round(size * 1.18)
        if len(lines) * spacing <= max_height:
            return font, lines, spacing
    visible = lines[:max_height // spacing]
    while font.getlength(visible[-1] + "…") > width:
        visible[-1] = visible[-1][:-1]
    visible[-1] += "…"
    return font, visible, spacing


def editorial_background():
    tint = Image.new("RGB", (WIDTH, HEIGHT), CANVAS)
    draw = ImageDraw.Draw(tint)
    base, wash = (28, 28, 28), (37, 41, 50)
    for y in range(600):
        fade = (1 - y / 600) ** 2
        draw.line((0, y, WIDTH, y), fill=tuple(round(a + (b - a) * fade) for a, b in zip(base, wash)))
    rng = Random(23)
    tile = Image.new("RGBA", (90, 90))
    tile.putdata([(color, color, color, rng.randrange(2, 8))
                  for color in (rng.choice((0, 255)) for _ in range(90 * 90))])
    for y in range(0, HEIGHT, 90):
        for x in range(0, WIDTH, 90):
            tint.paste(tile, (x, y), tile)
    draw = ImageDraw.Draw(tint)
    for x, direction in ((47, 1), (672, -1)):
        draw.line((x, 0, x, HEIGHT), fill=RULE)
        for y in range(20, HEIGHT, 28):
            draw.line((x + 3 * direction, y, x + 10 * direction, y), fill=TICK)
        for y in (70, 406, 874, 1207):
            draw.polygon(((x, y - 5), (x + 5, y), (x, y + 5), (x - 5, y)),
                         fill=CANVAS, outline="#566276")
    for y in (70, 406, 874, 1207):
        draw.line((53, y, 666, y), fill=RULE)
    draw.rectangle((73, 69, 130, 71), fill=BLUE)
    draw.rectangle((73, 1206, 646, 1208), fill="#26354e")
    draw.rectangle((73, 1206, 163, 1208), fill=BLUE)
    for x in range(74, 594, 9):
        draw.line((x, 1279, x + 49, 1230), fill="#28334a")
    return tint


def clip_frame(root: Path, anchor: str):
    if len(anchor) > MAX_ANCHOR:
        raise ValueError(f"O texto âncora aceita até {MAX_ANCHOR} caracteres.")
    image = editorial_background()
    draw = ImageDraw.Draw(image)
    if anchor.strip():
        font, lines, spacing = fitted_text(anchor, 574, 245, 56)
        y = 238 - len(lines) * spacing // 2
        for line in lines:
            draw.text((73, y), line, font=font, fill=INK, anchor="lt")
            y += spacing

    title, thumbnail = credits(root)
    if title or thumbnail:
        mono = ImageFont.truetype(FONTS / "IBMPlexMono-Regular.ttf", 16)
        draw.text((73, 957), "VÍDEO ORIGINAL", font=mono, fill=BLUE, anchor="lt")
        draw.line((73, 986, 646, 986), fill=RULE)
        x = 73
        if thumbnail:
            image.paste(thumbnail, (x, 1008))
            draw.rectangle((x - 1, 1007, x + 168, 1102), outline=TICK)
            x += 190
        if title:
            font, lines, spacing = fitted_text(title, 647 - x, 146, 34)
            for index, line in enumerate(lines):
                draw.text((x, 1009 + index * spacing), line, font=font, fill=INK, anchor="lt")
    return image
