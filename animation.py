"""Replace the figure under the stomping foot in the supplied six-frame GIF."""

from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps, ImageSequence

TEMPLATE = Path(__file__).with_name("template.gif")
SCALE = 3
AA = Image.Resampling.LANCZOS
SIZE = (122 * SCALE, 106 * SCALE)

# Coordinates in the original 122 x 80 GIF. Trace the left foot, keeping
# the original character in front of the avatar at every point of contact.
FOOT = (
    [(35, 44), (34.5, 50), (31.5, 57), (30.5, 61), (31.5, 64), (34.5, 66),
     (39, 66), (43, 64), (49.5, 59), (60, 58), (71, 60)],
    [(35, 44), (34, 47), (31.5, 50), (31, 53.5), (32, 58), (35, 62),
     (38, 63.5), (42, 63.5), (48, 58), (59, 57.5), (71, 60)],
    [(28, 44), (29.5, 49), (30, 54), (32, 58), (35, 60), (40, 60.5),
     (43.5, 58.5), (46, 56), (59, 56), (71, 59)],
    [(27, 44), (28.5, 49), (30.5, 53), (34, 56), (38, 56),
     (43, 54.5), (59, 55), (71, 59)],
)

# The small vibration lines under the foot belong to the action.
MARK = (
    [(25, 61), (30, 61), (32, 66), (39, 66), (39, 73), (25, 73)],
    [(28, 59), (33, 59), (36, 63), (40, 63), (40, 68), (28, 68)],
    [(27, 57), (31, 57), (34, 60), (40, 60), (40, 66), (27, 66)],
    [],
)

# Centre x, width, height and rotation. The avatar spreads sideways as
# the foot comes down, then springs back up without sliding on the floor.
POSES = (
    (37, 65, 42, -4),
    (37, 61, 45, -2),
    (37, 55, 49, 1),
    (37, 51, 53, 3),
)


def _avatar(data: bytes) -> Image.Image:
    with Image.open(BytesIO(data), formats=("PNG", "JPEG", "GIF", "WEBP")) as src:
        if src.width * src.height > 4_000_000:
            raise ValueError("avatar too large")
        square = ImageOps.fit(ImageOps.exif_transpose(src).convert("RGBA"),
                              (360, 360), method=AA)
    photo = Image.new("RGB", square.size, "white")
    photo.paste(square, mask=square.getchannel("A"))
    return photo


def _portrait(avatar, pose):
    _, width, height, angle = POSES[pose]
    tile = avatar.rotate(angle, resample=Image.Resampling.BICUBIC, fillcolor="white")
    rim = Image.new("RGBA", (396, 396))
    draw = ImageDraw.Draw(rim)
    draw.ellipse((0, 0, 395, 395), fill="black")
    draw.ellipse((17, 17, 378, 378), fill="white")
    mask = Image.new("L", tile.size)
    ImageDraw.Draw(mask).ellipse((5, 5, 354, 354), fill=255)
    rim.paste(tile, (18, 18), mask)
    return rim.resize((width * SCALE, height * SCALE), AA)


def _composite(source, pose, portrait):
    canvas = Image.new("RGB", SIZE, "white")
    x = POSES[pose][0] * SCALE - portrait.width // 2
    canvas.paste(portrait, (x, 100 * SCALE - portrait.height), portrait)
    outline = [(0, 0), (0, 44), *FOOT[pose], (71, 80), (122, 80), (122, 0)]
    mask = Image.new("L", (244 * SCALE, 160 * SCALE))
    points = [(round(x * 2 * SCALE), round(y * 2 * SCALE)) for x, y in outline]
    draw = ImageDraw.Draw(mask)
    draw.polygon(points, fill=255)
    # Keep the interior white. Around the outline, only carry over ink.
    inner = mask.resize(source.size, Image.Resampling.BOX).filter(ImageFilter.MinFilter(5))
    if MARK[pose]:
        draw.polygon([(x * 2 * SCALE, y * 2 * SCALE) for x, y in MARK[pose]], fill=255)
    art = source.convert("L").resize(mask.size, Image.Resampling.BICUBIC)
    ink = ImageChops.multiply(mask, art.point(lambda v: (128 - v) * 2 + 127))
    ink = ink.resize((122 * SCALE, 80 * SCALE), AA)
    # A one-pixel keyline keeps the motion legible against dark avatars.
    white = ImageChops.lighter(inner.resize(ink.size), ink.filter(ImageFilter.MaxFilter(3)))
    canvas.paste("white", (0, 0, *ink.size), white)
    canvas.paste("black", (0, 0, *ink.size), ink)
    return canvas


def render_gif(data: bytes) -> bytes:
    avatar = _avatar(data)
    frames, durations = [], []
    with Image.open(TEMPLATE) as gif:
        if gif.size != (122, 80) or gif.n_frames != 6:
            raise RuntimeError("Unexpected template dimensions or frame count")
        portraits = [_portrait(avatar, i) for i in range(4)]
        for i, frame in enumerate(ImageSequence.Iterator(gif)):
            pose = min(i, 6 - i)
            frames.append(_composite(frame, pose, portraits[pose]))
            durations.append(frame.info["duration"])
    out = BytesIO()
    frames[0].save(out, "GIF", save_all=True, append_images=frames[1:],
                   duration=durations, loop=0, disposal=1, optimize=False)
    return out.getvalue()
