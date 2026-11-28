"""Generate the Endfield HUD application icon."""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ASSETS.mkdir(exist_ok=True)

SIZE = 256
img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
draw = ImageDraw.Draw(img)

ink = (23, 25, 27, 255)
paper = (232, 230, 222, 255)
orange = (242, 180, 0, 255)

chamfer = 30
poly = [
    (chamfer, 0), (SIZE - chamfer, 0), (SIZE, chamfer), (SIZE, SIZE - chamfer),
    (SIZE - chamfer, SIZE), (chamfer, SIZE), (0, SIZE - chamfer), (0, chamfer),
]
draw.polygon(poly, fill=ink)

# hazard strip at the top
for x in range(0, SIZE, 32):
    draw.polygon([(x, 0), (x + 16, 0), (x - 6, 18), (x - 22, 18)], fill=orange)

cx = cy = SIZE // 2
for radius, width in ((78, 9), (96, 2)):
    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), outline=paper, width=width)
for x1, y1, x2, y2 in ((cx, 18, cx, 54), (cx, 202, cx, 238), (18, cy, 54, cy), (202, cy, 238, cy)):
    draw.line((x1, y1, x2, y2), fill=paper, width=7)
for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
    draw.line((cx + dx * 60, cy + dy * 60, cx + dx * 82, cy + dy * 82), fill=orange, width=5)
draw.ellipse((cx - 20, cy - 20, cx + 20, cy + 20), fill=orange)

img.save(ASSETS / "endfield.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
img.resize((256, 256), Image.LANCZOS).save(ASSETS / "endfield.png")
print("wrote", ASSETS / "endfield.ico")

