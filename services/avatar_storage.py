# Where uploaded profile photos are kept.
#
# They are stored in the database, because Vercel throws away files saved on its own disk.
# To move to S3, R2 or similar, rewrite save(), load() and delete(). Nothing else knows where photos live.
import io
import re
import secrets

from PIL import Image, ImageOps

import db

MAX_BYTES = 4 * 1024 * 1024
MAX_PIXELS = 50_000_000
SIZE = 256
EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}


# Checks an uploaded file and returns a small square copy of it.
# Raises ValueError with a message for the user.
def prepare_photo(upload):
    extension = (upload.filename or "").rpartition(".")[2].lower()
    if extension not in EXTENSIONS or upload.mimetype not in MIME_TYPES:
        raise ValueError("Use a JPG, PNG or WebP photo.")
    data = upload.stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("That photo is over 4 MB. Choose a smaller one.")
    try:
        # The name and type above come from the browser and can be wrong. This looks at the file itself.
        photo = Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "WEBP"))
        if photo.width * photo.height > MAX_PIXELS:
            raise ValueError("That photo has too many pixels. Choose a smaller one.")
        photo = ImageOps.fit(ImageOps.exif_transpose(photo).convert("RGB"), (SIZE, SIZE))
    except (OSError, SyntaxError, Image.DecompressionBombError):
        raise ValueError("That file can't be read as a photo.") from None
    # Saving a new file leaves out the hidden data in the original, such as where it was taken
    small = io.BytesIO()
    photo.save(small, "WEBP", quality=85, exif=b"")
    return small.getvalue()


def save(data):
    key = secrets.token_hex(16) + ".webp"  # random, so it says nothing about the owner
    db.save_avatar(key, "image/webp", data)
    return key


# Returns (data, content type), or None
def load(key):
    return db.load_avatar(key) if re.fullmatch(r"[0-9a-f]{32}\.webp", key) else None


def delete(key):
    db.delete_avatar(key)
