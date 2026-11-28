"""Measure rendered element bounds in the original screenshot coordinate space."""

from ui.vision import VisionError


VIEWPORT_SPACE = "viewport-pixels-top-left"
FRAME_GREEN = (73, 108, 61)
CONTROL_FILL = {(103, 91, 181), (28, 80, 99), (120, 164, 212), (104, 140, 196)}
SLIDING_LABEL = {(84, 172, 148), (94, 162, 137), (176, 232, 188), (193, 240, 204), (231, 235, 231)}


def measure_bounds(image, search_box, is_foreground):
    """Return the smallest half-open rectangle containing matching rendered pixels."""
    left, top, right, bottom = search_box
    if not (0 <= left < right <= image.width and 0 <= top < bottom <= image.height):
        raise VisionError("rendered element search region is outside the viewport")
    pixels = image.load()
    min_x, min_y, max_x, max_y = right, bottom, left - 1, top - 1
    for y in range(top, bottom):
        for x in range(left, right):
            if is_foreground(pixels[x, y]):
                min_x, min_y = min(min_x, x), min(min_y, y)
                max_x, max_y = max(max_x, x), max(max_y, y)
    if max_x < min_x or max_y < min_y:
        raise VisionError("rendered element geometry has no observed foreground pixels")
    return [min_x, min_y, max_x + 1, max_y + 1]


def measure_modal_outline(image, search_box):
    """Find the two exterior horizontal frame lines and verify the vertical sides."""
    left, top, right, bottom = search_box
    pixels = image.load()
    lines = []
    for y in range(top, bottom):
        start = left
        for x in range(left, right + 1):
            if x < right and pixels[x, y] == FRAME_GREEN:
                continue
            if x - start >= (right - left) * 0.75:
                lines.append((y, start, x))
            start = x + 1
    if len(lines) != 2 or lines[0][1:] != lines[1][1:]:
        raise VisionError("could not identify an original modal's exterior frame")
    upper, inner_left, inner_right = lines[0]
    lower = lines[1][0]
    x1, x2 = inner_left - 1, inner_right
    if x1 < left or x2 >= right:
        raise VisionError("original modal frame touches its geometry search limits")
    if any(sum(pixels[x, y] == FRAME_GREEN for y in range(upper + 1, lower)) <
           (lower - upper - 1) * 0.95 for x in (x1, x2)):
        raise VisionError("original modal frame is missing its vertical sides")
    return [x1, upper, x2 + 1, lower + 1]
