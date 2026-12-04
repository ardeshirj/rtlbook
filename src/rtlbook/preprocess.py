"""Page image cleanup before OCR."""

from __future__ import annotations

from PIL import Image


def otsu_threshold(img: Image.Image) -> int:
    hist = img.histogram()[:256]
    total = sum(hist)
    sum_all = sum(i * h for i, h in enumerate(hist))
    w_bg = sum_bg = 0
    best, thr = 0.0, 128
    for t in range(256):
        w_bg += hist[t]
        if w_bg == 0 or w_bg == total:
            continue
        sum_bg += t * hist[t]
        m_bg, m_fg = sum_bg / w_bg, (sum_all - sum_bg) / (total - w_bg)
        var = w_bg * (total - w_bg) * (m_bg - m_fg) ** 2
        if var > best:
            best, thr = var, t
    return thr


def binarize(img: Image.Image) -> Image.Image:
    """Global Otsu binarization. Tinted page backgrounds otherwise confuse Tesseract's own
    thresholding on some lines (seen as garbage lines at ~25% confidence)."""
    img = img.convert("L")
    thr = otsu_threshold(img)
    return img.point(lambda v: 255 if v > thr else 0)


def crop_margins(img: Image.Image, frac: float) -> Image.Image:
    """Cut a fixed fraction off each edge, e.g. to drop decorative page frames."""
    if frac <= 0:
        return img
    w, h = img.size
    dx, dy = int(w * frac), int(h * frac * 0.8)
    return img.crop((dx, dy, w - dx, h - dy))


def prepare(img: Image.Image, *, binarize_: bool = True, crop: float = 0.0) -> Image.Image:
    img = crop_margins(img, crop)
    return binarize(img) if binarize_ else img


RULE_MIN_WIDTH = 0.2  # a printed rule is at least this share of the page's width...
RULE_BAND = 6  # ...in a band this many pixels high at 300 dpi (a rule set slightly askew, or wavy, is in each row in part)
RULE_MAX_THICK = 12  # ...at most this many pixels thick...
RULE_BREAK = 8  # ...its breaks (worn type, a scan's specks) at most this many pixels...
RULE_FILL = 0.9  # ...nearly solid along its length...
RULE_CLEAR = 0.25  # ...with at most this share dark just above and just below it (a line of text's baseline has
                   # its letters' bodies above)


def horizontal_rules(img: Image.Image, dpi: int = 300) -> list[tuple[int, int, int, int]]:
    """Printed horizontal rules on a binarized page, as boxes (x0, y0, x1, y1): the line under a running head, the
    short rule above the notes. Long runs of dark pixels in a thin band of rows, thin, solid and clear of text above
    and below."""
    import numpy as np

    dark = np.asarray(img.convert("L")) < 128
    h, w = dark.shape
    scale = dpi / 300
    band_h = max(1, round(RULE_BAND * scale))
    if h < band_h:
        return []
    band = np.lib.stride_tricks.sliding_window_view(dark, band_h, axis=0).any(axis=-1)  # row y: rows y .. y+band_h-1
    min_w, gap, thick = RULE_MIN_WIDTH * w, RULE_BREAK * scale, RULE_MAX_THICK * scale
    runs = {}  # band top: its longest run (x0, x1), small breaks bridged
    for y in np.flatnonzero(band.sum(axis=1) >= min_w * RULE_FILL):
        edges = np.diff(np.concatenate(([0], band[y].astype(np.int8), [0])))
        starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
        cut = np.flatnonzero(starts[1:] - ends[:-1] > gap)  # breaks too wide to bridge
        x0s, x1s = starts[np.concatenate(([0], cut + 1))], ends[np.concatenate((cut, [len(ends) - 1]))]
        k = int(np.argmax(x1s - x0s))
        if x1s[k] - x0s[k] >= min_w and band[y, x0s[k]:x1s[k]].mean() >= RULE_FILL:
            runs[int(y)] = (int(x0s[k]), int(x1s[k]))
    rules, group = [], []
    pad = max(2, round(4 * scale))
    for y in sorted(runs) + [None]:
        if group and (y is None or y - group[-1] > 4 * scale):
            x0, x1 = min(runs[r][0] for r in group), max(runs[r][1] for r in group)
            rows = np.flatnonzero(dark[group[0]:group[-1] + band_h, x0:x1].mean(axis=1) > 0.05) + group[0]
            y0, y1 = (int(rows[0]), int(rows[-1]) + 1) if len(rows) else (group[0], group[-1] + band_h)
            clear = lambda a, b: a >= 0 and b <= h and dark[a:b, x0:x1].mean() <= RULE_CLEAR
            if y1 - y0 <= thick and clear(y0 - 3 * pad, y0 - pad) and clear(y1 + pad, y1 + 3 * pad):
                rules.append((x0, y0, x1, y1))
            group = []
        if y is not None:
            group.append(y)
    return rules


def erase(img: Image.Image, boxes: list[tuple[int, int, int, int]], pad: int = 2) -> Image.Image:
    """A copy with the boxes painted white (rules taken out before reading: next to a line, Tesseract's layout can
    take the two together for a picture and lose the line)."""
    if not boxes:
        return img
    from PIL import ImageDraw

    out = img.copy()
    draw = ImageDraw.Draw(out)
    for x0, y0, x1, y1 in boxes:
        draw.rectangle((x0 - pad, y0 - pad, x1 + pad, y1 - 1 + pad), fill=255)
    return out
