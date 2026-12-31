"""Makes the web versions of the club photos on the landing page.

    python make_photos.py path/to/folder

The folder holds the originals, named like the PHOTOS below (canopy.jpg, night-run.jpg and so on).
Each photo becomes a full-size and a 640 px WebP in static/photos. Photos with a glass side also get
a wide version seen through ribbed glass, which fills the rest of the screen beside the sharp photo.
"""
import argparse
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

OUTPUT = Path(__file__).parent / "static" / "photos"
MAX_WIDTH = 1800

# name: (side of the photo that the glass continues on, brightness)
PHOTOS = {
    "canopy": ("left", 1),
    "night-run": ("right", 2.1),  # taken in the dark
    "floodlights": ("left", 1),
    "arena": (None, 1),
    "supper": (None, 1),
    "penang": ("left", 1),
    "hyrox": (None, 1),
    "bibs": (None, 1),
    "table": (None, 1),
}

GLASS_HEIGHT = 720
GLASS_WIDTH = 1728   # 2.4 times as wide as it is high, enough for very wide screens
RIB = 45             # landing.css counts on this: 16 ribs to the height, and 38.4 to the width


# The photo at one end, then its mirror image again and again until the picture is wide enough
def widen(photo, side):
    photo = photo.resize((round(photo.width * GLASS_HEIGHT / photo.height), GLASS_HEIGHT), Image.Resampling.LANCZOS)
    wide = Image.new("RGB", (GLASS_WIDTH, GLASS_HEIGHT))
    tile, left = photo, 0
    while left < GLASS_WIDTH:
        wide.paste(tile, (GLASS_WIDTH - left - photo.width if side == "left" else left, 0))
        tile, left = ImageOps.mirror(tile), left + photo.width
    return wide


# Every rib is a lens: it squeezes a wider strip of the picture into its own width.
# Its left edge catches the light and its right edge falls into shade.
# The glass gets thicker away from the photo, so only light and colour are left behind the text.
def through_glass(wide, side, photo_width):
    thickness = Image.new("L", (GLASS_WIDTH, 1))
    for x in range(GLASS_WIDTH):
        away = (GLASS_WIDTH - photo_width - x) if side == "left" else (x - photo_width)
        thickness.putpixel((x, 0), min(max(round(away / (RIB * 3) * 255), 0), 255))
    soft = Image.composite(wide.filter(ImageFilter.GaussianBlur(48)), wide.filter(ImageFilter.GaussianBlur(6)), thickness.resize(wide.size))
    glass = Image.new("RGB", wide.size)
    # Ribs are counted from the photo's outer edge, so they line up with the photo at every screen size
    start = GLASS_WIDTH % RIB - RIB if side == "left" else 0
    for x in range(GLASS_WIDTH):
        rib = (x - start) // RIB
        across = ((x - start) % RIB + 0.5) / RIB
        source = start + rib * RIB + RIB * (0.5 + (across - 0.5) * 3.2)
        source = min(max(round(source), 0), GLASS_WIDTH - 1)
        column = soft.crop((source, 0, source + 1, GLASS_HEIGHT))
        light = 1.32 - 0.62 * across + (0.3 if across < 0.07 else 0)
        glass.paste(column.point(lambda value, light=light: min(255, round(value * light))), (x, 0))
    return glass


def main():
    parser = argparse.ArgumentParser(description="Make the landing page photos.")
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    OUTPUT.mkdir(exist_ok=True)
    for name, (side, brightness) in PHOTOS.items():
        # convert() and a new file leave out the camera's hidden data, such as the location
        photo = ImageOps.exif_transpose(Image.open(folder / f"{name}.jpg")).convert("RGB")
        if brightness != 1:
            photo = ImageEnhance.Brightness(photo).enhance(brightness)
        for width, suffix in ((min(photo.width, MAX_WIDTH), ""), (640, "-640")):
            size = (width, round(photo.height * width / photo.width))
            photo.resize(size, Image.Resampling.LANCZOS).save(OUTPUT / f"{name}{suffix}.webp", quality=80)
        if side:
            glass = through_glass(widen(photo, side), side, photo.width * GLASS_HEIGHT // photo.height)
            glass.save(OUTPUT / f"{name}-glass.webp", quality=72)
        print(name, photo.size)


if __name__ == "__main__":
    main()
