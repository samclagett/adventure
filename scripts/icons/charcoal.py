"""Turns the clean app-icon masks into charcoal-style icons: green lines on white.

Called by make_app_icons.cjs:  python3 charcoal.py <mask folder> <public/icons folder>
The mask folder holds main.png, maskable.png and small.png (black sketch on white, 1024 px).

The look (Sam, 2026-12-02, option H): like a charcoal or crayon drawing by a practised hand. Slightly wobbly, ragged
edges; line weight that swells and thins like hand pressure; the line gone over twice so it's a little uneven and darker where the passes overlap; and specks of
paper showing through. A fixed random seed keeps the result the same on every run.
"""
import base64
import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

INK = (0x13, 0x36, 0x21)  # the app's icon green (was the icon background before)
PAPER = (255, 255, 255)
SEED = 5

# Strength of the charcoal effect: option H (crisp edges with clear line weight variation).
WOBBLE = 1.3  # how far edges wander, in mask pixels
SOFT = 3.0  # edge softness before the grain bites into it
GRAIN = 1.0  # how much paper tooth shows
OFFSET = 1.5  # how far the second pass of the line sits from the first
OPACITY = 0.92  # one pass of charcoal; overlaps get darker
WEIGHT = 3.5  # how much line weight swells and thins along a line, in mask pixels


def charcoal(mask: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """mask: 1 where the sketch is, 0 elsewhere. Returns charcoal coverage 0..1, same size."""
    n = mask.shape[0]
    k = n / 1024
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)

    def blur(a, s):
        im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(s))
        return np.asarray(im, dtype=np.float32) / 255

    def noise(sigma, sx=1, sy=1):
        """Smooth random noise, mean 0 and spread 1. sx/sy stretch it to make streaks."""
        raw = rng.random((int(n / sy) + 8, int(n / sx) + 8)).astype(np.float32)
        im = Image.fromarray((raw * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(sigma))
        im = im.resize((n + 8 * sx, n + 8 * sy), Image.BICUBIC).crop((0, 0, n, n))
        a = np.asarray(im, dtype=np.float32)
        return (a - a.mean()) / (a.std() + 1e-6)

    def sample(img, dx, dy):
        """Moves each pixel by (dx, dy), with smooth (bilinear) sampling."""
        x = np.clip(xx + dx, 0, n - 1.001)
        y = np.clip(yy + dy, 0, n - 1.001)
        x0, y0 = x.astype(int), y.astype(int)
        fx, fy = x - x0, y - y0
        return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy)
                + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)

    # The paper's texture, shared by both passes (the paper doesn't move between them).
    tooth = 0.6 * noise(0.8 * k + 0.3) + 0.4 * noise(2.2 * k, 2, 1)

    # Line weight: a slow, random "pressure" field that makes lines swell and thin along their length.
    def grow(a, r):
        f = ImageFilter.MaxFilter if r > 0 else ImageFilter.MinFilter
        im = Image.fromarray((a * 255).astype(np.uint8)).filter(f(2 * abs(r) + 1))
        return np.asarray(im, dtype=np.float32) / 255
    if WEIGHT > 0:
        thick, thin = grow(mask, int(WEIGHT * 0.9 * k)), grow(mask, -int(WEIGHT * k))
        press = np.clip(noise(4, 6, 6) * 1.1, -1, 1)
        mask = np.where(press > 0, mask + (thick - mask) * press, mask + (thin - mask) * -press)

    def one_pass(dx0, dy0, thinner):
        w = WOBBLE * k
        moved = sample(mask, noise(6, 7, 7) * w + dx0 * k, noise(6, 7, 7) * w + dy0 * k)
        soft = blur(moved, SOFT * k)
        v = soft - 0.5 - thinner - GRAIN * 0.11 * tooth - 0.05 * noise(3 * k)
        return np.clip(v * 7 + 0.5, 0, 1)

    first = one_pass(0, 0, 0.0)
    second = one_pass(OFFSET, -OFFSET * 0.7, 0.08)
    cover = 1 - (1 - OPACITY * first) * (1 - OPACITY * 0.8 * second)

    # Flecks of paper showing through the middle of the line, dragged slightly sideways.
    flecks = 0.7 * noise(0.9 * k + 0.3) + 0.5 * noise(1.4 * k, 3, 1)
    cover *= 1 - np.clip((flecks - (2.3 - 0.5 * GRAIN)) * 1.2, 0, 0.85)

    # No stray specks away from the drawing.
    near = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * int(6 * k) + 1))
    return cover * (np.asarray(near, dtype=np.float32) / 255)


def to_rgb(cover: np.ndarray) -> Image.Image:
    c = cover[..., None]
    rgb = np.array(PAPER, np.float32) * (1 - c) + np.array(INK, np.float32) * c
    return Image.fromarray(rgb.round().astype(np.uint8))


def main(mask_dir: Path, out_dir: Path) -> None:
    rng = np.random.default_rng(SEED)
    art = {}
    for name in ("main", "maskable", "small"):
        m = 1 - np.asarray(Image.open(mask_dir / f"{name}.png").convert("L"), dtype=np.float32) / 255
        art[name] = to_rgb(charcoal(m, rng))

    def save(name, size, file):
        art[name].resize((size, size), Image.LANCZOS).save(out_dir / file, optimize=True)

    save("main", 180, "apple-touch-icon.png")
    save("main", 192, "icon-192.png")
    save("main", 512, "icon-512.png")
    save("maskable", 512, "icon-maskable-512.png")
    save("small", 32, "favicon-32.png")

    # icon.svg (modern browser tabs): the charcoal texture can't be vector, so it wraps a 128 px picture.
    buf = io.BytesIO()
    art["small"].resize((128, 128), Image.LANCZOS).save(buf, "PNG", optimize=True)
    data = base64.b64encode(buf.getvalue()).decode()
    (out_dir / "icon.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96">'
        f'<image width="96" height="96" href="data:image/png;base64,{data}"/></svg>\n')


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
