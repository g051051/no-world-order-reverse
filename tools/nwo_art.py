"""Read the Windows CD's original 24-bit bitmap resources without executing it."""

from struct import pack, unpack_from

BITMAP_RESOURCE = 0x8002
WINDOWS_CD_EXE = "e955bd004a3046e42d2136cbf3e388c0590c4fffac16bbceacd6e55be7baa4e8"


def bitmap_resources(image):
    if len(image) < 64 or image[:2] != b"MZ":
        raise ValueError("not an MZ executable")
    ne, = unpack_from("<I", image, 0x3c)
    if ne + 0x28 > len(image) or image[ne:ne + 2] != b"NE":
        raise ValueError("not a Win16 NE executable")
    start, end = unpack_from("<HH", image, ne + 0x24)
    pos, end = ne + start, ne + end
    if pos + 2 > end or end > len(image):
        raise ValueError("invalid NE resource table")
    shift, = unpack_from("<H", image, pos)
    if shift > 16:
        raise ValueError("unsupported NE resource alignment")
    pos += 2
    resources = {}
    while pos + 2 <= end:
        kind, = unpack_from("<H", image, pos)
        if not kind:
            return resources
        if pos + 8 > end:
            break
        count, = unpack_from("<H", image, pos + 2)
        pos += 8
        if pos + 12 * count > end:
            break
        for _ in range(count):
            offset, size, _, identifier = unpack_from("<4H", image, pos)
            pos += 12
            offset, size = offset << shift, size << shift
            if offset + size > len(image):
                raise ValueError("truncated NE resource")
            if kind == BITMAP_RESOURCE:
                resources[identifier] = image[offset:offset+size]
    raise ValueError("unterminated NE resource table")


def bitmap_file(dib):
    """Wrap a supported uncompressed 24-bit DIB with a browser-readable file header."""
    if len(dib) < 40:
        raise ValueError("truncated bitmap")
    header, width, height, planes, depth, compression = unpack_from("<IiiHHI", dib)
    if (header, planes, depth, compression) != (40, 1, 24, 0) or width < 1 or height < 1:
        raise ValueError("unsupported bitmap layout")
    size = header + ((width * 3 + 3) & ~3) * height
    if size > len(dib):
        raise ValueError("truncated bitmap pixels")
    return pack("<2sIHHI", b"BM", 14 + size, 0, 0, 14 + header) + dib[:size]
