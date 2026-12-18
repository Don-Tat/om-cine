"""Shared by the tools that compare JPEGs: even blocks of a photo, and the colour difference CIEDE2000."""
import numpy as np
from PIL import Image, ImageOps
from scipy.ndimage import maximum_filter, minimum_filter

BLOCK = 8                     # pixels a side: hides grain, sharpening and shifts of a pixel
NEIGHBOURS = 5
TO_XYZ = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]])
WHITE = np.array([.9505, 1, 1.089])


def blocks(path, size=BLOCK):
    """The photo the right way up as the mean RGB (0..255) of each size x size block."""
    a = np.asarray(ImageOps.exif_transpose(Image.open(path)).convert('RGB')).astype(np.float32)
    h, w = (x // size * size for x in a.shape[:2])
    return a[:h, :w].reshape(h // size, size, w // size, size, 3).mean((1, 3))


def even(a, limit):
    """Blocks whose neighbours differ by less than limit levels: edges and small shifts do not count there."""
    return np.max([maximum_filter(a[..., c], NEIGHBOURS) - minimum_filter(a[..., c], NEIGHBOURS) for c in range(3)], 0) < limit


def lab(c):
    """CIELAB (D65) of sRGB values 0..1, n x 3."""
    light = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4) @ TO_XYZ.T / WHITE
    f = np.where(light > .008856, np.cbrt(np.maximum(light, 1e-9)), 7.787 * light + 16 / 116)
    return np.stack([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], 1)


def de2000(x, y):
    """CIEDE2000 between sRGB values 0..1, n x 3. About 1 is the smallest difference an eye sees."""
    (l1, a1, b1), (l2, a2, b2) = lab(x).T, lab(y).T
    rad, far = np.radians, 25.0 ** 7
    mean = (np.hypot(a1, b1) + np.hypot(a2, b2)) / 2
    g = 1 + (1 - np.sqrt(mean ** 7 / (mean ** 7 + far))) / 2
    a1, a2 = a1 * g, a2 * g
    c1, c2 = np.hypot(a1, b1), np.hypot(a2, b2)
    h1, h2 = np.degrees(np.arctan2(b1, a1)) % 360, np.degrees(np.arctan2(b2, a2)) % 360
    turn = np.where(c1 * c2 == 0, 0, (h2 - h1 + 180) % 360 - 180)
    dh = 2 * np.sqrt(c1 * c2) * np.sin(rad(turn / 2))
    l, c, h = (l1 + l2) / 2, (c1 + c2) / 2, np.where(c1 * c2 == 0, h1 + h2, (h1 + turn / 2) % 360)
    t = 1 - .17 * np.cos(rad(h - 30)) + .24 * np.cos(rad(2 * h)) + .32 * np.cos(rad(3 * h + 6)) - .2 * np.cos(rad(4 * h - 63))
    sl, sc, sh = 1 + .015 * (l - 50) ** 2 / np.sqrt(20 + (l - 50) ** 2), 1 + .045 * c, 1 + .015 * c * t
    rt = -2 * np.sqrt(c ** 7 / (c ** 7 + far)) * np.sin(rad(60 * np.exp(-((h - 275) / 25) ** 2)))
    return np.sqrt(((l2 - l1) / sl) ** 2 + ((c2 - c1) / sc) ** 2 + (dh / sh) ** 2 + rt * (c2 - c1) / sc * dh / sh)
