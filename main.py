#!/usr/bin/env python3
"""Night Shift Operator: retro-futuristic mission patch.

Pure-stdlib procedural illustration. Renders at 2x supersampling with
scanline span fills, box-downscales to 1024x1024, writes a PNG via
zlib+struct. Deterministic, no randomness.
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = 1024 * S
H = 1024 * S
canvas = bytearray(W * H * 3)

# Retro palette
NAVY_DARK = (7, 18, 38)    # ground
NAVY = (13, 36, 68)        # patch field
NAVY_DEEP = (9, 26, 52)    # inner field
CREAM = (244, 231, 199)
ORANGE = (232, 106, 44)    # burnt orange
ORANGE_SOFT = (240, 150, 70)
TEAL = (32, 150, 145)
TEAL_DARK = (18, 96, 104)
INK = (10, 24, 48)


def _span(y, x0, x1, color):
    if y < 0 or y >= H:
        return
    if x0 < 0:
        x0 = 0
    if x1 > W:
        x1 = W
    if x1 <= x0:
        return
    i = (y * W + x0) * 3
    canvas[i:i + (x1 - x0) * 3] = bytes(color) * (x1 - x0)


def fill_all(color):
    canvas[:] = bytes(color) * (W * H)


def circle(cx, cy, r, color):
    cx, cy, r = cx * S, cy * S, r * S
    y0, y1 = int(cy - r), int(cy + r) + 1
    r2 = r * r
    for y in range(y0, y1):
        dy = y + 0.5 - cy
        d2 = r2 - dy * dy
        if d2 < 0:
            continue
        dx = math.sqrt(d2)
        _span(y, int(cx - dx), int(cx + dx) + 1, color)


def ring(cx, cy, r_out, r_in, color):
    cx, cy = cx * S, cy * S
    ro, ri = r_out * S, r_in * S
    y0, y1 = int(cy - ro), int(cy + ro) + 1
    for y in range(y0, y1):
        dy = y + 0.5 - cy
        d2 = ro * ro - dy * dy
        if d2 < 0:
            continue
        dxo = math.sqrt(d2)
        d2i = ri * ri - dy * dy
        if d2i <= 0:
            _span(y, int(cx - dxo), int(cx + dxo) + 1, color)
        else:
            dxi = math.sqrt(d2i)
            _span(y, int(cx - dxo), int(cx - dxi) + 1, color)
            _span(y, int(cx + dxi), int(cx + dxo) + 1, color)


def polygon(points, color):
    pts = [(x * S, y * S) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys)) + 1
    n = len(pts)
    for y in range(y0, y1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                xs.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, int(xs[i]), int(xs[i + 1]) + 1, color)


def thick_line(p1, p2, width, color):
    (x1, y1), (x2, y2) = p1, p2
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length == 0:
        circle(x1, y1, width / 2, color)
        return
    nx, ny = -dy / length * width / 2, dx / length * width / 2
    polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
             (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color)
    circle(x1, y1, width / 2, color)
    circle(x2, y2, width / 2, color)


def polyline(points, width, color, closed=False):
    seq = list(points) + ([points[0]] if closed else [])
    for a, b in zip(seq, seq[1:]):
        thick_line(a, b, width, color)


def rounded_rect(x, y, w, h, r, color):
    # scanline with corner radius
    xs, ys, ws, hs, rs = x * S, y * S, w * S, h * S, r * S
    for yy in range(int(ys), int(ys + hs) + 1):
        yc = yy + 0.5
        inset = 0.0
        if yc < ys + rs:
            d = rs - (yc - ys)
            inset = rs - math.sqrt(max(0.0, rs * rs - d * d))
        elif yc > ys + hs - rs:
            d = rs - (ys + hs - yc)
            inset = rs - math.sqrt(max(0.0, rs * rs - d * d))
        _span(yy, int(xs + inset), int(xs + ws - inset) + 1, color)


def rect(x, y, w, h, color):
    for yy in range(int(y * S), int((y + h) * S) + 1):
        _span(yy, int(x * S), int((x + w) * S) + 1, color)


def sparkle(cx, cy, r, color):
    polygon([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22),
             (cx + r, cy), (cx + r * 0.22, cy + r * 0.22),
             (cx, cy + r), (cx - r * 0.22, cy + r * 0.22),
             (cx - r, cy), (cx - r * 0.22, cy - r * 0.22)], color)


# ---- stroke font: polylines in a unit box, y down ----
FONT = {
    "N": [[(0, 1), (0, 0), (1, 1), (1, 0)]],
    "I": [[(0.5, 0), (0.5, 1)], [(0.12, 0), (0.88, 0)], [(0.12, 1), (0.88, 1)]],
    "G": [[(0.92, 0.28), (0.66, 0.04), (0.32, 0.04), (0.08, 0.28),
           (0.08, 0.74), (0.32, 0.96), (0.74, 0.96), (0.94, 0.78),
           (0.94, 0.56), (0.56, 0.56)]],
    "H": [[(0.05, 0), (0.05, 1)], [(0.95, 0), (0.95, 1)],
          [(0.05, 0.5), (0.95, 0.5)]],
    "T": [[(0, 0), (1, 0)], [(0.5, 0), (0.5, 1)]],
    "S": [[(0.9, 0.16), (0.62, 0.02), (0.24, 0.05), (0.07, 0.3),
           (0.22, 0.5), (0.78, 0.55), (0.93, 0.74), (0.78, 0.95),
           (0.32, 0.99), (0.08, 0.86)]],
    "F": [[(0.08, 1), (0.08, 0), (0.95, 0)], [(0.08, 0.48), (0.75, 0.48)]],
    "O": [[(0.3, 0.02), (0.7, 0.02), (0.96, 0.26), (0.96, 0.74),
           (0.7, 0.98), (0.3, 0.98), (0.04, 0.74), (0.04, 0.26), (0.3, 0.02)]],
    "P": [[(0.08, 1), (0.08, 0), (0.68, 0), (0.94, 0.2), (0.94, 0.42),
           (0.68, 0.56), (0.08, 0.56)]],
    "E": [[(0.92, 0), (0.08, 0), (0.08, 1), (0.92, 1)],
          [(0.08, 0.5), (0.72, 0.5)]],
    "R": [[(0.08, 1), (0.08, 0), (0.68, 0), (0.94, 0.2), (0.94, 0.42),
           (0.68, 0.56), (0.08, 0.56)], [(0.55, 0.56), (0.95, 1)]],
    "A": [[(0.02, 1), (0.5, 0), (0.98, 1)], [(0.24, 0.66), (0.76, 0.66)]],
    "0": [[(0.32, 0.02), (0.68, 0.02), (0.9, 0.26), (0.9, 0.74),
           (0.68, 0.98), (0.32, 0.98), (0.1, 0.74), (0.1, 0.26), (0.32, 0.02)]],
    "3": [[(0.12, 0.12), (0.45, 0.02), (0.78, 0.1), (0.88, 0.3),
           (0.66, 0.48), (0.4, 0.5)], [(0.66, 0.48), (0.9, 0.68),
           (0.8, 0.92), (0.42, 0.99), (0.1, 0.88)]],
    " ": [],
}


def draw_glyph(ch, origin, right, up, w, h, stroke, color):
    """origin = glyph centre; right/up are unit vectors."""
    if ch == ":":
        for fy in (0.3, 0.7):
            px = origin[0] + up[0] * (0.5 - fy) * h
            py = origin[1] + up[1] * (0.5 - fy) * h
            circle(px, py, stroke * 0.62, color)
        return
    for stroke_pts in FONT[ch]:
        pts = []
        for fx, fy in stroke_pts:
            lx = (fx - 0.5) * w
            ly = (0.5 - fy) * h
            pts.append((origin[0] + right[0] * lx + up[0] * ly,
                        origin[1] + right[1] * lx + up[1] * ly))
        polyline(pts, stroke, color)


def arc_text(text, cx, cy, radius, spread_deg, top, w, h, stroke, color):
    n = len(text)
    for i, ch in enumerate(text):
        t = 0.0 if n == 1 else i / (n - 1)
        theta = math.radians(-spread_deg + 2 * spread_deg * t)
        st, ct = math.sin(theta), math.cos(theta)
        if top:
            origin = (cx + radius * st, cy - radius * ct)
            up = (st, -ct)
            right = (ct, st)
        else:
            origin = (cx + radius * st, cy + radius * ct)
            up = (-st, -ct)
            right = (ct, -st)
        draw_glyph(ch, origin, right, up, w, h, stroke, color)


def straight_text(text, cx, cy, w, h, stroke, color, tracking=1.28):
    total = w * tracking * (len(text) - 1)
    for i, ch in enumerate(text):
        origin = (cx - total / 2 + i * w * tracking, cy)
        draw_glyph(ch, origin, (1, 0), (0, -1), w, h, stroke, color)


def orbit_point(cx, cy, a, b, tilt, t):
    x, y = a * math.cos(t), b * math.sin(t)
    ct, st = math.cos(tilt), math.sin(tilt)
    return (cx + x * ct - y * st, cy + x * st + y * ct)


def draw():
    cx = cy = 512
    fill_all(NAVY_DARK)
    # sparse stars on the ground outside the patch
    for sx, sy, sr in [(70, 90, 5), (150, 60, 3.5), (930, 80, 5), (960, 210, 3.5),
                       (60, 880, 4), (120, 950, 3), (940, 910, 5), (880, 965, 3)]:
        sparkle(sx, sy, sr * 2.4, TEAL)

    # ---- patch body ----
    circle(cx, cy, 478, CREAM)                 # embroidered border
    # stitch dashes around the cream border
    for i in range(72):
        a = i / 72 * 2 * math.pi
        p1 = (cx + 458 * math.cos(a), cy + 458 * math.sin(a))
        a2 = a + 0.045
        p2 = (cx + 458 * math.cos(a2), cy + 458 * math.sin(a2))
        thick_line(p1, p2, 7, NAVY)
    circle(cx, cy, 440, ORANGE)                # orange keyline ring base
    circle(cx, cy, 428, NAVY)                  # lettering band field
    ring(cx, cy, 428, 420, TEAL)
    circle(cx, cy, 312, NAVY_DEEP)             # inner field
    ring(cx, cy, 312, 302, ORANGE)

    # stars inside the inner field
    for sx, sy, sr in [(300, 330, 9), (716, 318, 7), (272, 560, 6),
                       (742, 600, 8), (356, 250, 6), (664, 726, 6)]:
        sparkle(sx, sy, sr, CREAM)
    for sx, sy in [(330, 430), (700, 450), (620, 262), (410, 742)]:
        circle(sx, sy, 4, TEAL)

    # crescent moon, upper right behind the operator
    circle(648, 372, 74, ORANGE_SOFT)
    circle(616, 348, 66, NAVY_DEEP)

    # orbit ring (behind the head), tilted ellipse
    tilt = math.radians(-16)
    pts = [orbit_point(cx, 520, 272, 104, tilt, i / 90 * 2 * math.pi)
           for i in range(90)]
    polyline(pts, 9, TEAL, closed=True)

    # ---- operator: owl-robot head ----
    # ear tufts / antenna fins
    polygon([(372, 408), (404, 300), (462, 378)], TEAL_DARK)
    polygon([(652, 408), (620, 300), (562, 378)], TEAL_DARK)
    polygon([(388, 392), (408, 330), (444, 378)], ORANGE)
    polygon([(636, 392), (616, 330), (580, 378)], ORANGE)
    # head shell
    rounded_rect(356, 356, 312, 300, 96, TEAL)
    # side ear caps (headphones)
    rounded_rect(330, 470, 44, 104, 20, ORANGE)
    rounded_rect(650, 470, 44, 104, 20, ORANGE)
    circle(352, 522, 11, CREAM)
    circle(672, 522, 11, CREAM)
    # face plate
    rounded_rect(392, 404, 240, 216, 78, CREAM)
    # brow band
    rounded_rect(392, 404, 240, 52, 26, NAVY)
    rect(392, 430, 240, 26, NAVY)
    for bx in (462, 512, 562):
        circle(bx, 430, 9, ORANGE if bx == 512 else TEAL)
    # eyes: big night-vision discs
    for ex in (462, 562):
        circle(ex, 516, 44, NAVY)
        circle(ex, 516, 33, TEAL)
        circle(ex, 516, 17, INK)
        circle(ex - 12, 502, 8, CREAM)
    # beak / nose diamond
    polygon([(512, 556), (538, 584), (512, 614), (486, 584)], ORANGE)
    # cheek vents
    for vx in (424, 600):
        for k in range(3):
            thick_line((vx - 14, 578 + k * 16), (vx + 14, 578 + k * 16), 7, TEAL_DARK)
    # antenna with star beacon
    thick_line((512, 356), (512, 296), 12, CREAM)
    sparkle(512, 272, 30, ORANGE)
    circle(512, 272, 9, CREAM)

    # front arc of the orbit sweeping across the lower head
    front = [orbit_point(cx, 520, 272, 104, tilt, math.radians(d))
             for d in range(18, 163, 3)]
    polyline(front, 9, TEAL)
    # satellite riding the orbit, upper left
    sx, sy = orbit_point(cx, 520, 272, 104, tilt, math.radians(215))
    polygon([(sx, sy - 26), (sx + 20, sy), (sx, sy + 26), (sx - 20, sy)], CREAM)
    circle(sx, sy, 8, ORANGE)
    thick_line((sx - 20, sy), (sx - 52, sy + 14), 8, CREAM)
    thick_line((sx + 20, sy), (sx + 52, sy - 14), 8, CREAM)

    # ---- console bar with shift readout ----
    rounded_rect(346, 688, 332, 66, 30, NAVY)
    for i, dc in enumerate([ORANGE, TEAL, CREAM]):
        circle(386 + i * 34, 721, 10, dc)
    straight_text("03:00", 586, 721, 26, 38, 7.5, CREAM)

    # ---- arc lettering ----
    arc_text("NIGHT SHIFT", cx, cy, 370, 56, True, 44, 62, 13, CREAM)
    arc_text("OPERATOR", cx, cy, 370, 44, False, 44, 62, 13, CREAM)
    # divider stars between the two arcs
    sparkle(cx - 370, cy, 17, ORANGE)
    sparkle(cx + 370, cy, 17, ORANGE)


def downscale():
    out = bytearray(1024 * 1024 * 3)
    src = canvas
    row = W * 3
    for y in range(1024):
        r0 = (2 * y) * row
        r1 = r0 + row
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            out[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3] + 2) >> 2
            out[o + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4] + 2) >> 2
            out[o + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5] + 2) >> 2
            o += 3
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = 1024 * 3
    for y in range(1024):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    draw()
    path = os.path.join(out_dir, "entry.png")
    write_png(path, downscale())
    os.chmod(path, 0o644)


if __name__ == "__main__":
    main()
