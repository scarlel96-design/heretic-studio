"""Generate branded Windows NSIS BMPs, macOS DMG background PNG, and 256px icon.

Uses Pillow to render Heretic Studio's cobalt-blue & obsidian brand aesthetic
consistently across Windows NSIS (header/sidebar), macOS DMG, and Linux icons.
License: AGPL-3.0-or-later.
"""

from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent
ASSET_DIR = REPO_ROOT / "src-tauri" / "installer-assets"
ICON_DIR = REPO_ROOT / "src-tauri" / "icons"
APP_VERSION = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _lerp_color(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _gradient_bg(w: int, h: int, top_left: tuple[int, int, int], bottom_right: tuple[int, int, int]) -> Image.Image:
    img = Image.new("RGBA", (w, h))
    px = img.load()
    for y in range(h):
        ty = y / max(1, h - 1)
        for x in range(w):
            tx = x / max(1, w - 1)
            t = 0.65 * ty + 0.35 * tx
            r, g, b = _lerp_color(top_left, bottom_right, t)
            px[x, y] = (r, g, b, 255)
    return img


def _add_glow(base: Image.Image, cx: int, cy: int, radius: int, color: tuple[int, int, int], alpha: int) -> None:
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=(*color, alpha))
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=max(4, radius // 2)))
    base.alpha_composite(overlay)


def _draw_logo_mark(size: int) -> Image.Image:
    scale = 4
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    # Rounded square gradient mask
    grad = _gradient_bg(s, s, (47, 107, 255), (29, 78, 216))
    mask = Image.new("L", (s, s), 0)
    md = ImageDraw.Draw(mask)
    rad = int(s * 0.22)
    md.rounded_rectangle((0, 0, s - 1, s - 1), radius=rad, fill=255)
    img.paste(grad, (0, 0), mask)

    # Subtle top specular highlight
    spec = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    sd = ImageDraw.Draw(spec)
    sd.rounded_rectangle((scale * 2, scale * 2, s - scale * 2, s // 2), radius=rad, fill=(255, 255, 255, 28))
    img.alpha_composite(spec)

    # Crisp white H glyph
    d = ImageDraw.Draw(img)
    stem = int(s * 0.155)
    x1 = int(s * 0.225)
    x2 = int(s * 0.62)
    y1 = int(s * 0.21)
    y2 = int(s * 0.79)
    bar_y1 = int(s * 0.435)
    bar_y2 = int(s * 0.565)
    r_inner = max(2, int(s * 0.025))
    d.rounded_rectangle((x1, y1, x1 + stem, y2), radius=r_inner, fill=(255, 255, 255, 255))
    d.rounded_rectangle((x2, y1, x2 + stem, y2), radius=r_inner, fill=(255, 255, 255, 255))
    d.rectangle((x1 + stem // 2, bar_y1, x2 + stem // 2, bar_y2), fill=(255, 255, 255, 255))

    return img.resize((size, size), Image.Resampling.LANCZOS)


def build_nsis_sidebar(out_path: Path) -> None:
    """NSIS MUI_WELCOMEFINISHPAGE_BITMAP (164x314, 24-bit BMP)."""
    w, h = 164, 314
    img = _gradient_bg(w, h, (8, 13, 28), (15, 29, 64))
    _add_glow(img, 82, 86, 68, (47, 107, 255), 115)
    _add_glow(img, 140, 260, 56, (56, 189, 248), 55)

    # True RGBA alpha compositing via separate transparent overlay layer
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for y in range(28, h, 28):
        od.line((0, y, w, y), fill=(148, 163, 184, 20), width=1)
    for x in range(28, w, 28):
        od.line((x, 0, x, h), fill=(148, 163, 184, 20), width=1)
    od.line((w - 1, 0, w - 1, h), fill=(47, 107, 255, 110), width=1)

    f_title = _load_font(15, bold=True)
    f_sub = _load_font(10, bold=False)
    f_ver = _load_font(10, bold=True)

    ver = f"v{APP_VERSION}"
    vw = od.textlength(ver, font=f_ver)
    pill_x1 = int((w - vw) / 2 - 10)
    pill_x2 = int((w + vw) / 2 + 10)
    od.rounded_rectangle((pill_x1, 152, pill_x2, 172), radius=10, fill=(47, 107, 255, 72), outline=(96, 165, 250, 160), width=1)
    img.alpha_composite(overlay)

    mark = _draw_logo_mark(60)
    img.alpha_composite(mark, ((w - 60) // 2, 54))

    text_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    td = ImageDraw.Draw(text_layer)
    title = "Heretic Studio"
    tw = td.textlength(title, font=f_title)
    td.text(((w - tw) / 2, 128), title, font=f_title, fill=(248, 250, 252, 255))
    td.text(((w - vw) / 2, 155), ver, font=f_ver, fill=(219, 234, 254, 255))

    tagline1 = "Desktop GUI for"
    tagline2 = "Heretic v2.x"
    t1w = td.textlength(tagline1, font=f_sub)
    t2w = td.textlength(tagline2, font=f_sub)
    td.text(((w - t1w) / 2, 244), tagline1, font=f_sub, fill=(148, 163, 184, 235))
    td.text(((w - t2w) / 2, 259), tagline2, font=f_sub, fill=(203, 213, 225, 245))

    lic = "AGPL-3.0-or-later"
    lw = td.textlength(lic, font=f_sub)
    td.text(((w - lw) / 2, 286), lic, font=f_sub, fill=(100, 116, 139, 235))
    img.alpha_composite(text_layer)

    img.convert("RGB").save(out_path, format="BMP")


def build_nsis_header(out_path: Path) -> None:
    """NSIS MUI_HEADERIMAGE_BITMAP (150x57, 24-bit BMP)."""
    w, h = 150, 57
    img = _gradient_bg(w, h, (11, 18, 36), (22, 41, 86))
    _add_glow(img, 122, 28, 34, (47, 107, 255), 110)

    mark = _draw_logo_mark(32)
    img.alpha_composite(mark, (w - 44, (h - 32) // 2))

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    f_title = _load_font(12, bold=True)
    f_ver = _load_font(9, bold=False)
    od.text((12, 14), "Heretic Studio", font=f_title, fill=(248, 250, 252, 255))
    od.text((12, 31), f"v{APP_VERSION} · Setup", font=f_ver, fill=(147, 197, 253, 240))
    od.line((0, h - 1, w, h - 1), fill=(47, 107, 255, 130), width=1)
    img.alpha_composite(overlay)

    img.convert("RGB").save(out_path, format="BMP")


def build_macos_dmg_background(out_path: Path) -> None:
    """High-DPI macOS DMG background (660x400)."""
    w, h = 660, 400
    img = _gradient_bg(w, h, (9, 14, 28), (15, 25, 50))
    _add_glow(img, 180, 210, 120, (47, 107, 255), 85)
    _add_glow(img, 480, 210, 110, (56, 189, 248), 65)
    _add_glow(img, 330, 55, 130, (37, 99, 235), 48)

    # True alpha-composited grid & glass drop zones
    grid = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    for y in range(40, h, 40):
        gd.line((0, y, w, y), fill=(148, 163, 184, 16), width=1)
    for x in range(40, w, 40):
        gd.line((x, 0, x, h), fill=(148, 163, 184, 16), width=1)
    img.alpha_composite(grid)

    glass = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cd = ImageDraw.Draw(glass)
    # Subtle glass drop cards behind appPosition (180, 210) and applicationFolderPosition (480, 210)
    cd.rounded_rectangle((96, 124, 264, 296), radius=22, fill=(15, 23, 42, 130), outline=(96, 165, 250, 110), width=2)
    cd.rounded_rectangle((396, 124, 564, 296), radius=22, fill=(15, 23, 42, 130), outline=(56, 189, 248, 110), width=2)

    f_h1 = _load_font(20, bold=True)
    f_sub = _load_font(12, bold=False)
    f_pill = _load_font(11, bold=True)
    f_hint = _load_font(13, bold=True)
    f_foot = _load_font(10, bold=False)

    ver = f"v{APP_VERSION} · Apple Silicon"
    vw = cd.textlength(ver, font=f_pill)
    px2 = w - 34
    px1 = int(px2 - vw - 22)
    cd.rounded_rectangle((px1, 30, px2, 54), radius=12, fill=(30, 58, 138, 135), outline=(96, 165, 250, 150), width=1)

    # Sleek directional arrow between 264 and 396 at y=210
    ay = 210
    cd.line((286, ay, 368, ay), fill=(96, 165, 250, 230), width=3)
    cd.polygon([(376, ay), (362, ay - 9), (362, ay + 9)], fill=(96, 165, 250, 245))
    cd.line((296, ay - 8, 304, ay, 296, ay + 8), fill=(56, 189, 248, 130), width=2)
    img.alpha_composite(glass)

    # Top brand mark & crisp typography layer
    mark = _draw_logo_mark(36)
    img.alpha_composite(mark, (36, 26))

    text_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    td = ImageDraw.Draw(text_layer)
    td.text((84, 24), "Heretic Studio", font=f_h1, fill=(248, 250, 252, 255))
    td.text((84, 49), "Drag Heretic Studio into Applications to install", font=f_sub, fill=(148, 163, 184, 245))
    td.text((px1 + 11, 35), ver, font=f_pill, fill=(219, 234, 254, 255))

    lbl = "Drag to install"
    lw = td.textlength(lbl, font=f_hint)
    td.text(((w - lw) / 2, 232), lbl, font=f_hint, fill=(191, 219, 254, 235))

    foot = "AGPL-3.0-or-later · Upstream: p-e-w/heretic (external CLI) · Unsigned ad-hoc build"
    fw = td.textlength(foot, font=f_foot)
    td.text(((w - fw) / 2, 364), foot, font=f_foot, fill=(148, 163, 184, 215))
    img.alpha_composite(text_layer)

    img.save(out_path, format="PNG", optimize=True)


def main() -> None:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    build_nsis_sidebar(ASSET_DIR / "nsis-sidebar.bmp")
    build_nsis_header(ASSET_DIR / "nsis-header.bmp")
    build_macos_dmg_background(ASSET_DIR / "dmg-background.png")
    # Also write a crisp 256x256 icon for Linux DEB/AppImage & Windows high-DPI
    _draw_logo_mark(256).save(ICON_DIR / "256x256.png", format="PNG", optimize=True)
    print("Generated installer assets:")
    for p in (
        ASSET_DIR / "nsis-sidebar.bmp",
        ASSET_DIR / "nsis-header.bmp",
        ASSET_DIR / "dmg-background.png",
        ICON_DIR / "256x256.png",
    ):
        print(f"  {p.relative_to(REPO_ROOT).as_posix()} ({p.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
