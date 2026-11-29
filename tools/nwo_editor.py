"""The original editor's range panel colors (Windows CD NWO.DLL)."""

from struct import unpack_from

from nwo_catalog import ne_segment

RANGE_HEIGHT = 132  # DS:1178, y=59..191
RANGE_WIDTHS = (0, 25, 50, 75, 100)


def range_weight(distance, span, width, curve):
    """Port 7034 for a scanline at a positive distance from the center."""
    if not distance or width == 100:
        return 256
    if not width:
        return 0
    if width >= 75:
        support = 4096
        shape = (125 - width) * 512 // 25
    else:
        support = (25 + width % 25) * (1 << (6 + width // 25)) // 25 * 8
        if width < 5:
            support = support * (4 * span + width) // (4 * span + 5)
        shape = 1024
    scaled = distance * 4096 // span
    total = 0
    if scaled <= support:
        total = curve[(scaled - 1) * 2048 // support]
        if 4096 - scaled <= support:
            total += curve[(4095 - scaled) * 2048 // support]
    return ((shape - 512) * ((total + 128) >> 8) + (1024 - shape) * 256) >> 9


def range_colors(dll):
    data = ne_segment(dll, 3)
    curve = unpack_from("<2048H", data, 0x0010)
    peak = unpack_from("<3H", data, 0xCC68)
    base = unpack_from("<3H", data, 0xCC6E)
    half = RANGE_HEIGHT // 2
    result = {}
    for width in RANGE_WIDTHS:
        # 30d3 uses a one-percent gradient for the inner seven scanlines at Exact.
        weights = [range_weight(distance, 2 * (half - 1),
                                width or int(distance < 7), curve) for distance in range(half)]
        # The DLL blits the same half both ways from the center. Clamp the
        # extreme 75% shoulder to the RGB byte range.
        half_colors = [[max(0, min(255, (p * w + b * (256 - w)) >> 8))
                        for p, b in zip(peak, base)] for w in weights]
        result[width] = half_colors[::-1] + half_colors
    return result
