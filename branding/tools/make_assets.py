#!/usr/bin/env python3
"""
Regenerates branding/assets: the program icon from branding/icon.svg (icon-small.svg for
tiny sizes) and the artwork inside the browser from branding/logo.svg.

Only needed when the logo changes. Requires Windows, Google Chrome and Pillow:
    pip install pillow
    python branding/tools/make_assets.py
"""

import io
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

_ROOT = Path(__file__).resolve().parent.parent
_SVG = _ROOT / 'logo.svg'
_ICON = _ROOT / 'icon.svg'  # Taskbar, shortcuts and Start menu
_ICON_SMALL = _ROOT / 'icon-small.svg'  # The same with a bigger face
_THEME = _ROOT / 'assets' / 'chrome' / 'app' / 'theme'
_CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
_FONT = r'C:\Windows\Fonts\seguisb.ttf'
_ICON_SIZES = (16, 32, 48, 256)
_SMALL = 32  # Up to this size the simplified drawing is used
_ICON_SMALL_MAX = 48  # The same for the program icon


def small_svg(svg):
    """Drops the outer ring, enlarges the face and thickens it, to stay readable when tiny"""
    outline = re.search(r' d="([^"]+)"', svg).group(1)
    kept = []
    for shape in re.findall(r'M[^M]+', outline):
        xs = [float(x) for x in re.findall(r'-?[\d.]+', shape)[::2]]
        if max(xs) - min(xs) < 238:  # The ring is the only shape this wide
            kept.append(shape)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">'
            '<clipPath id="c"><circle cx="128" cy="128" r="127"/></clipPath>'
            '<g clip-path="url(#c)"><path d="M0 0h256v256H0z"/>'
            '<path transform="translate(128 128) scale(1.08) translate(-128 -126)" fill="#fff" '
            f'fill-rule="evenodd" stroke="#fff" stroke-width="1" d="{"".join(kept)}"/></g></svg>')


def render(svg, size=1024):
    """Renders an SVG with a transparent background"""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        page = Path(tmp, 'logo.html')
        shot = Path(tmp, 'logo.png')
        svg = svg.replace('<svg ', f'<svg width="{size}" height="{size}" ', 1)
        page.write_text(f'<style>body{{margin:0}}svg{{display:block}}</style>{svg}', encoding='utf-8')
        subprocess.run([
            _CHROME, '--headless', '--disable-gpu', '--hide-scrollbars',
            '--default-background-color=00000000', f'--user-data-dir={tmp}\\profile',
            f'--window-size={size},{size}', f'--screenshot={shot}', page.as_uri()
        ], check=True, timeout=45, stderr=subprocess.DEVNULL)
        with Image.open(shot) as image:
            return image.convert('RGBA')


def resized(image, size, small=None, limit=_SMALL):
    """Returns a square copy, using the simplified drawing for small sizes"""
    if small and size <= limit:
        image = small
    return image.resize((size, size), Image.Resampling.LANCZOS)


def save_png(image, name):
    """Saves a PNG inside the theme folder"""
    path = _THEME / name
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, optimize=True)


def _bmp_entry(image):
    """Encodes an icon entry as a 32-bit bitmap plus its 1-bit mask"""
    width, height = image.size
    pixels = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes('raw', 'BGRA')
    mask = bytes(((width + 31) // 32) * 4 * height)
    return struct.pack('<IiiHHIIiiII', 40, width, height * 2, 1, 32, 0, len(pixels), 0, 0, 0, 0) + pixels + mask


def save_ico(image, name, small=None, limit=_SMALL):
    """Saves an icon: bitmaps for small sizes and PNG for 256, as Chromium expects"""
    entries = []
    for size in _ICON_SIZES:
        scaled = resized(image, size, small, limit)
        if size == 256:
            buffer = io.BytesIO()
            scaled.save(buffer, 'PNG', optimize=True)
            entries.append((size, buffer.getvalue()))
        else:
            entries.append((size, _bmp_entry(scaled)))
    offset = 6 + 16 * len(entries)
    header = struct.pack('<HHH', 0, 1, len(entries))
    for size, data in entries:
        header += struct.pack('<BBBBHHII', size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    path = _THEME / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + b''.join(data for _, data in entries))


def document_icon(logo):
    """A sheet of paper with a folded corner and the logo"""
    page = Image.new('RGBA', (1024, 1024))
    draw = ImageDraw.Draw(page)
    draw.polygon([(160, 40), (640, 40), (864, 264), (864, 984), (160, 984)], fill='#f4f6fb', outline='#a9b2c7', width=16)
    draw.polygon([(640, 40), (640, 264), (864, 264)], fill='#cfd6e6', outline='#a9b2c7', width=16)
    page.alpha_composite(resized(logo, 520), (252, 370))
    return page


def padded(logo, size, share):
    """Centers the logo, leaving a transparent margin"""
    canvas = Image.new('RGBA', (size, size))
    inner = round(size * share)
    canvas.alpha_composite(resized(logo, inner), ((size - inner) // 2,) * 2)
    return canvas


def wordmark(scale, color):
    """The product name shown beside the logo"""
    canvas = Image.new('RGBA', (97 * scale * 4, 22 * scale * 4))
    font = ImageFont.truetype(_FONT, 18 * scale * 4)
    ImageDraw.Draw(canvas).text((0, 11 * scale * 4), 'Sylphie', font=font, fill=color, anchor='lm')
    return canvas.resize((97 * scale, 22 * scale), Image.Resampling.LANCZOS)


def main():
    """Entry point"""
    svg = _SVG.read_text(encoding='utf-8')
    logo = render(svg)
    small = render(small_svg(svg))
    icon = render(_ICON.read_text(encoding='utf-8'))
    icon_small = render(_ICON_SMALL.read_text(encoding='utf-8'))
    for size in (16, 24, 48, 64, 128, 256):
        save_png(resized(logo, size, small), f'chromium/product_logo_{size}.png')
    for scale in (1, 2):
        folder = f'default_{scale}00_percent/chromium'
        for size in (16, 32):
            save_png(resized(logo, size * scale, small), f'{folder}/product_logo_{size}.png')
        save_png(wordmark(scale, '#5f6368'), f'{folder}/product_logo_name_22.png')
        save_png(wordmark(scale, '#ffffff'), f'{folder}/product_logo_name_22_white.png')
    save_ico(icon, 'chromium/win/chromium.ico', icon_small, _ICON_SMALL_MAX)
    save_ico(logo, 'chromium/win/app_list.ico', small)
    save_ico(document_icon(logo), 'chromium/win/chromium_doc.ico')
    save_ico(document_icon(logo), 'chromium/win/chromium_pdf.ico')
    save_png(padded(icon, 600, .5), 'chromium/win/tiles/Logo.png')
    save_png(padded(icon, 176, .6), 'chromium/win/tiles/SmallLogo.png')
    for name in ('product_logo.svg', 'product_logo_animation.svg'):
        shutil.copyfile(_SVG, _THEME / 'chromium' / name)


if __name__ == '__main__':
    main()
