"""
BỐI CẢNH VẼ BẰNG CODE cho video truyện (truyen.py)
=================================================
Mỗi bối cảnh là một hàm vẽ tranh phẳng (flat illustration): trời, nhà cửa, cây, đồ đạc.
Buổi trong ngày đổi màu cả tranh, đèn và cửa sổ sáng lên vào ban đêm.

    ve_boi_canh("cong_vien", Wu, Hu, m, s, thoi_gian="chieu", thoi_tiet="mua") -> (Image RGB, {"san": y})

Tọa độ theo đơn vị: bề ngang khung hình = 1000, cao = Hu (9:16: 1778, 16:9: 562.5).
Ảnh nền rộng hơn khung một lề m mỗi bên để máy quay lia/zoom.
"san" = tọa độ y mặt đất, nơi nhân vật đứng.

Thêm bối cảnh: viết hàm `bc_<ten>(v)` (xem các hàm dưới), thêm vào BOI_CANH.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

THOI_GIAN = {"sang": "buổi sáng", "chieu": "chiều hoàng hôn", "dem": "đêm", "trua": "buổi trưa"}
_TG_ALIAS = {"morning": "sang", "day": "sang", "ngay": "sang", "trua": "sang", "noon": "sang",
             "sunset": "chieu", "evening": "chieu", "hoang_hon": "chieu", "chieu_ta": "chieu",
             "night": "dem", "toi": "dem", "khuya": "dem", "dem_khuya": "dem"}
THOI_TIET = {"": "quang", "mua": "mưa", "tuyet": "tuyết", "may": "nhiều mây"}


def _rgb(c):
    if isinstance(c, (tuple, list)):
        return tuple(int(x) for x in c[:3])
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _mix(a, b, t):
    a, b = _rgb(a), _rgb(b)
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


class Ve:
    """Bút vẽ theo đơn vị. Ba lớp: trời (không bị chỉnh màu), vật (chỉnh màu theo buổi), ánh sáng (cộng lên sau)."""

    def __init__(self, Wu, Hu, m, s, thoi_gian, thoi_tiet, seed=3, ss=2, ti_le="9:16"):
        self.Wu, self.Hu, self.m, self.ss = Wu, Hu, m, ss
        self.S = s * ss
        self.size = (int(round((Wu + 2 * m) * self.S)), int(round((Hu + 2 * m) * self.S)))
        self.sky = Image.new("RGB", self.size, (200, 220, 240))
        self.obj = Image.new("RGBA", self.size, (0, 0, 0, 0))
        self.light = Image.new("RGBA", self.size, (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.obj)
        self.tg, self.tt = thoi_gian, thoi_tiet
        self.dem = thoi_gian == "dem"
        self.rng = np.random.default_rng(seed)
        self.doc = Hu > Wu            # khung dọc 9:16
        self.san = Hu * (0.70 if self.doc else 0.86)
        self.noi_that = False
        self.x0, self.x1 = -m, Wu + m
        self.y0, self.y1 = -m, Hu + m

    # ---- tọa độ
    def p(self, x, y):
        return ((x + self.m) * self.S, (y + self.m) * self.S)

    def pts(self, pts):
        return [self.p(x, y) for x, y in pts]

    # ---- hình cơ bản (lớp vật, hoặc lớp khác qua tham số d)
    def rect(self, x0, y0, x1, y1, fill, r=0, d=None, outline=None, w=0):
        d = d or self.d
        a, b = self.p(x0, y0), self.p(x1, y1)
        box = [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]
        fill = _rgba(fill)
        if r:
            d.rounded_rectangle(box, radius=r * self.S, fill=fill, outline=_rgba(outline) if outline else None,
                                width=int(w * self.S))
        else:
            d.rectangle(box, fill=fill, outline=_rgba(outline) if outline else None, width=int(w * self.S))

    def poly(self, pts, fill, d=None):
        (d or self.d).polygon(self.pts(pts), fill=_rgba(fill))

    def ell(self, cx, cy, rx, ry, fill, d=None):
        (d or self.d).ellipse([*self.p(cx - rx, cy - ry), *self.p(cx + rx, cy + ry)], fill=_rgba(fill))

    def line(self, pts, fill, w, d=None):
        (d or self.d).line(self.pts(pts), fill=_rgba(fill), width=max(1, int(w * self.S)), joint="curve")

    def grad(self, img, x0, y0, x1, y1, stops):
        """Dải màu dọc trên ảnh img (RGB hoặc RGBA). stops = [(0..1, màu), ...]."""
        a, b = self.p(x0, y0), self.p(x1, y1)
        X0, Y0, X1, Y1 = int(a[0]), int(a[1]), int(b[0]), int(b[1])
        X0, Y0 = max(0, X0), max(0, Y0); X1, Y1 = min(self.size[0], X1), min(self.size[1], Y1)
        h = Y1 - Y0
        if h <= 0 or X1 <= X0:
            return
        t = np.linspace(0, 1, h)
        cols = np.zeros((h, 3))
        ps = [s[0] for s in stops]; cs = np.array([_rgb(s[1]) for s in stops], float)
        for i in range(3):
            cols[:, i] = np.interp(t, ps, cs[:, i])
        arr = np.repeat(cols[:, None, :], X1 - X0, 1).astype(np.uint8)
        tile = Image.fromarray(arr, "RGB")
        if img.mode == "RGBA":
            tile = tile.convert("RGBA")
        img.paste(tile, (X0, Y0))

    def glow(self, cx, cy, r, color, a=0.8):
        """Quầng sáng mềm (lớp ánh sáng), chỉ hiện rõ ban đêm / trong nhà tối."""
        R = int(r * self.S)
        if R < 2:
            return
        g = np.linspace(-1, 1, 2 * R)
        dd = np.sqrt(g[None, :] ** 2 + g[:, None] ** 2)
        al = np.clip(1 - dd, 0, 1) ** 2 * 255 * a
        c = _rgb(color)
        arr = np.zeros((2 * R, 2 * R, 4), np.uint8)
        arr[..., 0], arr[..., 1], arr[..., 2] = c
        arr[..., 3] = al.astype(np.uint8)
        x, y = self.p(cx, cy)
        self.light.alpha_composite(Image.fromarray(arr, "RGBA"), (int(x - R), int(y - R))) if (
            0 <= int(x - R) and 0 <= int(y - R) and int(x + R) <= self.size[0] and int(y + R) <= self.size[1]) else \
            _paste_clip(self.light, Image.fromarray(arr, "RGBA"), int(x - R), int(y - R))

    # ---- chỉnh màu theo buổi và ghép 3 lớp
    def xong(self):
        tg, tt = self.tg, self.tt
        if self.noi_that:
            grade = {"sang": (1, 1, 1), "chieu": (1.0, 0.88, 0.8), "dem": (0.55, 0.5, 0.52)}.get(tg, (1, 1, 1))
        else:
            grade = {"sang": (1, 1, 1), "chieu": (1.0, 0.8, 0.72), "dem": (0.3, 0.36, 0.58)}.get(tg, (1, 1, 1))
        if tt == "mua":
            grade = tuple(g * k for g, k in zip(grade, (0.74, 0.8, 0.88)))
        obj = np.asarray(self.obj).astype(np.float32)
        obj[..., :3] *= np.array(grade, np.float32)
        if tg == "chieu" and not self.noi_that:
            obj[..., 0] += 14; obj[..., 1] += 2
        obj = Image.fromarray(np.clip(obj, 0, 255).astype(np.uint8), "RGBA")
        out = self.sky.convert("RGBA")
        out.alpha_composite(obj)
        lt = np.asarray(self.light).astype(np.float32)
        if lt[..., 3].max() > 0:
            base = np.asarray(out).astype(np.float32)
            k = lt[..., 3:4] / 255.0
            base[..., :3] = base[..., :3] + (lt[..., :3] * k) * (1.0 - base[..., :3] / 320.0)
            out = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGBA")
        out = out.convert("RGB")
        if self.ss > 1:
            out = out.resize((self.size[0] // self.ss, self.size[1] // self.ss), Image.LANCZOS)
        return out


def _rgba(c):
    if c is None:
        return None
    if isinstance(c, (tuple, list)) and len(c) == 4:
        return tuple(int(x) for x in c)
    return _rgb(c) + (255,)


def _paste_clip(dst, src, x, y):
    W, H = dst.size
    sx0, sy0 = max(0, -x), max(0, -y)
    sx1, sy1 = min(src.size[0], W - x), min(src.size[1], H - y)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    dst.alpha_composite(src.crop((sx0, sy0, sx1, sy1)), (x + sx0, y + sy0))


# ================================================================ chi tiết dùng chung
def troi(v, dx=0.0):
    """Bầu trời theo buổi + mặt trời/trăng, mây, sao."""
    tg, tt = v.tg, v.tt
    if tt == "mua":
        stops = {"dem": [(0, "#141b2b"), (1, "#2c3647")], "chieu": [(0, "#5d5a6b"), (1, "#a08f8c")]}.get(
            tg, [(0, "#7d8a99"), (1, "#c3ccd4")])
    else:
        stops = {"sang": [(0, "#6fb2f2"), (0.6, "#a9d4fb"), (1, "#e6f4ff")],
                 "chieu": [(0, "#3f3a78"), (0.45, "#d9707a"), (0.8, "#f7a86b"), (1, "#ffd59a")],
                 "dem": [(0, "#070d24"), (0.6, "#16234d"), (1, "#2a3a6b")]}.get(tg, [(0, "#6fb2f2"), (1, "#e6f4ff")])
    v.grad(v.sky, v.x0, v.y0, v.x1, v.san, stops)
    d = ImageDraw.Draw(v.sky)
    if tt != "mua":
        if tg == "dem":
            n = int(160 * (v.Hu / 1000) * (v.Wu / 1000))
            for _ in range(n):
                x = v.rng.uniform(v.x0, v.x1); y = v.rng.uniform(v.y0, v.san * 0.8)
                r = v.rng.choice([0.9, 1.2, 1.7, 2.4], p=[0.5, 0.3, 0.15, 0.05])
                b = int(v.rng.uniform(170, 255))
                v.ell(x, y, r, r, (b, b, min(255, b + 10), 255), d=d)
            mx, my = v.Wu * 0.78 + dx, v.san * (0.18 if v.doc else 0.22)
            v.glow(mx, my, 150, "#c9d6ff", 0.35)
            v.ell(mx, my, 38, 38, "#f4f1de", d=d)
            v.ell(mx + 14, my - 8, 30, 30, _mix("#070d24", "#16234d", 0.3), d=d) if v.rng.random() < 0.5 else None
        elif tg == "chieu":
            sx, sy = v.Wu * 0.3 + dx, v.san - (60 if not v.doc else 140)
            v.glow(sx, sy, 300, "#ffb36b", 0.5)
            v.ell(sx, sy, 62, 62, "#ffe3a3", d=d)
        else:
            sx, sy = v.Wu * 0.82 + dx, v.san * (0.15 if v.doc else 0.2)
            v.ell(sx, sy, 70, 70, (255, 246, 214, 255), d=d)
            v.ell(sx, sy, 52, 52, "#fff8d8", d=d)
    nm = 4 if tt in ("mua", "may") else (3 if tg != "dem" else 1)
    for i in range(nm):
        cx = v.x0 + (i + 0.5) * (v.x1 - v.x0) / nm + v.rng.uniform(-60, 60)
        cy = v.rng.uniform(v.y0 + 80, v.san * (0.45 if v.doc else 0.55))
        col = {"sang": "#ffffff", "chieu": "#f7c0a8", "dem": "#2d3b66"}.get(tg, "#ffffff")
        if tt == "mua":
            col = {"dem": "#232c3d", "chieu": "#6e6670"}.get(tg, "#9aa5b1")
        may(v, cx, cy, v.rng.uniform(0.8, 1.4), col, d)


def may(v, cx, cy, k, col, d):
    for ox, oy, r in ((-60, 8, 34), (-22, -14, 46), (24, -6, 40), (62, 10, 30), (0, 14, 40)):
        v.ell(cx + ox * k, cy + oy * k, r * k * 1.1, r * k, col, d=d)
    v.rect(cx - 85 * k, cy + 8 * k, cx + 88 * k, cy + 38 * k, col, r=18 * k, d=d)


def cay(v, x, y, h, kieu="tron", la="#5aa56b", than="#7a5236"):
    """Cây: tron (tán tròn), thong (thông), phuong (tán xòe hoa đỏ), dua (dừa)."""
    if kieu == "dua":
        v.line([(x, y), (x + h * 0.08, y - h * 0.5), (x + h * 0.04, y - h)], than, h * 0.05)
        tx, ty = x + h * 0.04, y - h
        for a in range(0, 360, 45):
            r = math.radians(a)
            ex, ey = tx + math.cos(r) * h * 0.45, ty + math.sin(r) * h * 0.22 + h * 0.08
            v.poly([(tx, ty - 6), (ex, ey), (tx + (ex - tx) * 0.5, ty + (ey - ty) * 0.5 + 18)], la)
        return
    v.rect(x - h * 0.05, y - h * 0.55, x + h * 0.05, y, than)
    if kieu == "thong":
        for i, (wk, yk) in enumerate(((0.42, 0.25), (0.34, 0.45), (0.26, 0.65))):
            v.poly([(x - h * wk, y - h * yk), (x + h * wk, y - h * yk), (x, y - h * (yk + 0.4))],
                   _mix(la, "#203d2a", i * 0.12))
        return
    if kieu == "phuong":
        v.line([(x, y - h * 0.5), (x - h * 0.2, y - h * 0.7)], than, h * 0.035)
        v.line([(x, y - h * 0.5), (x + h * 0.22, y - h * 0.72)], than, h * 0.035)
        for ox, oy, r in ((-0.25, -0.72, 0.2), (0.25, -0.74, 0.2), (0, -0.8, 0.24), (-0.1, -0.64, 0.18),
                          (0.14, -0.64, 0.17)):
            v.ell(x + ox * h, y + oy * h, r * h * 1.25, r * h * 0.8, "#3f8a4e")
        for _ in range(26):
            v.ell(x + v.rng.uniform(-0.42, 0.42) * h, y + v.rng.uniform(-0.98, -0.55) * h, h * 0.03, h * 0.025,
                  v.rng.choice(["#e8403a", "#f05a3c", "#d9302c"]))
        return
    for ox, oy, r in ((0, -0.78, 0.3), (-0.2, -0.62, 0.24), (0.2, -0.62, 0.24), (0, -0.55, 0.24)):
        v.ell(x + ox * h, y + oy * h, r * h, r * h * 0.92, la)
    v.ell(x - 0.08 * h, y - 0.86 * h, 0.12 * h, 0.09 * h, _mix(la, "#ffffff", 0.18))


def bui_cay(v, x, y, w, la="#4f9a5e"):
    for i in range(4):
        v.ell(x + (i - 1.5) * w * 0.28, y - w * 0.14, w * 0.22, w * 0.18, _mix(la, "#2e6b3b", (i % 2) * 0.2))


def den_duong(v, x, y, h, flip=False):
    s = -1 if flip else 1
    v.rect(x - 4, y - h, x + 4, y, "#3b4250")
    v.line([(x, y - h), (x + s * 26, y - h - 14), (x + s * 46, y - h - 4)], "#3b4250", 6)
    v.poly([(x + s * 34, y - h - 2), (x + s * 58, y - h - 2), (x + s * 52, y - h + 12), (x + s * 40, y - h + 12)],
           "#2d333d")
    lit = v.dem or v.tg == "chieu" or v.tt == "mua"
    v.ell(x + s * 46, y - h + 12, 9, 5, "#fff0b8" if lit else "#d8d8d8", d=ImageDraw.Draw(v.light) if lit else None)
    if lit:
        v.glow(x + s * 46, y - h + 14, 120, "#ffd27a", 0.55)
        # vệt sáng hình nón xuống đất
        cone = Image.new("RGBA", v.size, (0, 0, 0, 0)); dc = ImageDraw.Draw(cone)
        v.poly([(x + s * 40, y - h + 14), (x + s * 52, y - h + 14), (x + s * 120, y), (x + s * -28, y)],
               (255, 214, 140, 60), d=dc)
        v.light.alpha_composite(cone.filter(ImageFilter.GaussianBlur(10 * v.S)))


def ghe_da(v, x, y, w=150, mau="#a8693e"):
    v.rect(x - w / 2, y - 52, x + w / 2, y - 42, mau, r=3)
    v.rect(x - w / 2, y - 80, x + w / 2, y - 70, mau, r=3)
    v.rect(x - w / 2, y - 66, x + w / 2, y - 56, mau, r=3)
    for sx in (-w / 2 + 12, w / 2 - 12):
        v.rect(x + sx - 4, y - 42, x + sx + 4, y, "#3b4250")
        v.rect(x + sx - 4, y - 84, x + sx + 4, y - 42, "#3b4250")


def toa_nha(v, x0, w, h, mau, san, cua_so=True, mai=None, seed=0, sang_den=0.55):
    v.rect(x0, san - h, x0 + w, san, mau)
    v.rect(x0, san - h, x0 + w, san - h + 8, _mix(mau, "#000000", 0.15))
    if mai:
        v.poly([(x0 - 10, san - h), (x0 + w / 2, san - h - w * 0.35), (x0 + w + 10, san - h)], mai)
    if cua_so:
        rng = np.random.default_rng(seed)
        cw = 22 if w < 160 else 26
        nx = max(1, int((w - 20) // (cw + 18))); ny = max(1, int((h - 50) // (cw * 1.4 + 18)))
        gx = (w - nx * cw) / (nx + 1)
        for i in range(nx):
            for j in range(ny):
                wx = x0 + gx + i * (cw + gx); wy = san - h + 26 + j * (cw * 1.4 + 18)
                if wy + cw * 1.4 > san - 30:
                    continue
                lit = v.dem and rng.random() < sang_den
                v.rect(wx, wy, wx + cw, wy + cw * 1.4, "#cfe3f3" if not v.dem else "#27324d")
                if lit:
                    v.rect(wx, wy, wx + cw, wy + cw * 1.4, "#ffd98a", d=ImageDraw.Draw(v.light))
                    v.glow(wx + cw / 2, wy + cw * 0.7, cw * 1.6, "#ffc76a", 0.3)


def cua_so_trong_nha(v, x0, y0, x1, y1, rem="#e9a0a0"):
    """Cửa sổ nhìn ra trời (trời vẽ ở lớp sky, khoét lỗ trên tường)."""
    v.rect(x0 - 12, y0 - 12, x1 + 12, y1 + 12, "#ffffff")
    a, b = v.p(x0, y0), v.p(x1, y1)
    v.d.rectangle([a[0], a[1], b[0], b[1]], fill=(0, 0, 0, 0))   # khoét lỗ thấy trời
    # ngoài cửa: vài mái nhà xa
    xs = x0
    while xs < x1:
        hh = v.rng.uniform(0.15, 0.4) * (y1 - y0); ww = v.rng.uniform(40, 80)
        v.rect(max(xs, x0), y1 - hh, min(xs + ww, x1), y1, _mix("#8aa0b8", "#5c708a", v.rng.random()))
        xs += ww + 6
    v.rect((x0 + x1) / 2 - 4, y0, (x0 + x1) / 2 + 4, y1, "#ffffff")
    v.rect(x0, (y0 + y1) / 2 - 4, x1, (y0 + y1) / 2 + 4, "#ffffff")
    for side in (-1, 1):
        cx = x0 - 30 if side < 0 else x1 + 30
        v.poly([(cx - 34, y0 - 30), (cx + 34, y0 - 30), (cx + 20 * side + 10, y1 + 40), (cx - 20 * side - 10 + 0, y1 + 40)],
               rem)
    v.rect(x0 - 70, y0 - 40, x1 + 70, y0 - 28, "#8b5a3c", r=4)


def den_ban(v, x, y, lit=None):
    lit = v.dem if lit is None else lit
    v.rect(x - 4, y - 70, x + 4, y, "#5b4636")
    v.ell(x, y, 22, 6, "#5b4636")
    v.poly([(x - 32, y - 70), (x + 32, y - 70), (x + 20, y - 112), (x - 20, y - 112)], "#f3d9a4")
    if lit:
        v.glow(x, y - 80, 220, "#ffcf7a", 0.6)


def san_go(v, y, mau="#c89466"):
    v.rect(v.x0, y, v.x1, v.y1, mau)
    k = 0
    yy = y
    while yy < v.y1:
        v.rect(v.x0, yy, v.x1, yy + 3, _mix(mau, "#000000", 0.12))
        off = (k % 2) * 90
        x = v.x0 + off
        while x < v.x1:
            v.rect(x, yy, x + 3, yy + 38, _mix(mau, "#000000", 0.1))
            x += 180
        yy += 38; k += 1


# ================================================================ các bối cảnh
def bc_bau_troi(v):
    v.san = v.Hu * 0.92
    troi(v)
    for i in range(5):
        x = v.x0 + i * 280 + v.rng.uniform(-40, 40)
        v.ell(x, v.Hu + 40, 260, 120, _mix("#6aa36f", "#4a7f55", i % 2 * 0.4))
    return {}


def bc_cong_vien(v):
    troi(v)
    s = v.san
    v.rect(v.x0, s - 40, v.x1, v.y1, "#7cc27a")
    for i in range(9):
        x = v.x0 + i * 150 + v.rng.uniform(-30, 30)
        cay(v, x, s - 40, v.rng.uniform(150, 230), "tron", _mix("#6fb47a", "#9cc9a4", 0.4))
    v.rect(v.x0, s - 44, v.x1, s - 30, "#6aae68")
    v.poly([(v.x0, s + 50), (v.x1, s - 10), (v.x1, s + 60), (v.x0, s + 130)], "#e8d6b0")
    v.rect(v.x0, s + 120, v.x1, v.y1, "#68b066")
    ghe_da(v, v.Wu * 0.5, s - 6, 170)
    den_duong(v, v.Wu * 0.12, s - 10, 330)
    den_duong(v, v.Wu * 0.9, s + 10, 330, flip=True)
    cay(v, v.x0 + 40, s + 40, 305 if v.doc else 380, "tron", "#4f9a5e")
    cay(v, v.x1 - 30, s + 60, 329 if v.doc else 400, "tron", "#478f56")
    for x in (v.Wu * 0.28, v.Wu * 0.72):
        bui_cay(v, x, s + 12, 120)
    for _ in range(40):
        x = v.rng.uniform(v.x0, v.x1); y = v.rng.uniform(s + 140, v.y1)
        v.ell(x, y, 4, 4, v.rng.choice(["#ffffff", "#ffd1dc", "#fff3a0"]))
    return {}


def bc_duong_pho(v):
    troi(v)
    s = v.san
    x = v.x0
    cols = ["#e7b7a3", "#d9c7a7", "#b9c9d8", "#e3d3b8", "#c8b5d6", "#a9c7b8"]
    k = 0
    while x < v.x1:
        w = v.rng.uniform(130, 210); h = v.rng.uniform(0.35, 0.7) * (s if not v.doc else s * 0.9)
        toa_nha(v, x, w, h, cols[k % len(cols)], s - 30, seed=k)
        # mái hiên
        v.poly([(x + 6, s - 110), (x + w - 6, s - 110), (x + w + 4, s - 84), (x - 4, s - 84)],
               ["#d9534f", "#4a90c2", "#3fa66a", "#e8a33d"][k % 4])
        v.rect(x + w * 0.35, s - 84, x + w * 0.65, s - 30, "#6b4a35")
        x += w + 4; k += 1
    v.rect(v.x0, s - 30, v.x1, s + 10, "#c9c3b8")
    v.rect(v.x0, s + 10, v.x1, v.y1, "#5c6068")
    for xx in np.arange(v.x0, v.x1, 120):
        v.rect(xx, s + 90, xx + 60, s + 98, "#e8e2c8")
    den_duong(v, v.Wu * 0.08, s + 6, 360)
    den_duong(v, v.Wu * 0.92, s + 6, 360, flip=True)
    cay(v, v.Wu * 0.5, s + 4, 300, "tron", "#5aa56b")
    if v.tt == "mua":
        for _ in range(8):  # vũng nước phản chiếu
            xx = v.rng.uniform(v.x0, v.x1); yy = v.rng.uniform(s + 40, v.y1 - 20)
            v.ell(xx, yy, v.rng.uniform(40, 90), 8, "#7c8794")
    return {}


def bc_quan_ca_phe(v):
    v.noi_that = True
    s = v.san
    troi(v)
    v.rect(v.x0, v.y0, v.x1, s, "#e9d8c3")
    v.rect(v.x0, s - 160, v.x1, s, "#8c5a3c")
    v.rect(v.x0, s - 168, v.x1, s - 156, "#6e432b")
    wy0, wy1 = s - (529 if v.doc else 380), s - 200
    cua_so_trong_nha(v, v.Wu * 0.2, wy0, v.Wu * 0.8, wy1, rem="#c96f5a")
    san_go(v, s, "#a87352")
    for lx in (v.Wu * 0.25, v.Wu * 0.5, v.Wu * 0.75):
        v.line([(lx, v.y0), (lx, wy0 - 70)], "#3a2c22", 3)
        v.poly([(lx - 30, wy0 - 70), (lx + 30, wy0 - 70), (lx + 18, wy0 - 100), (lx - 18, wy0 - 100)], "#2f3b33")
        v.ell(lx, wy0 - 68, 10, 6, "#ffe9b0", d=ImageDraw.Draw(v.light))
        v.glow(lx, wy0 - 60, 160, "#ffcf7a", 0.5 if (v.dem or v.tt == "mua") else 0.25)
    for tx in (v.Wu * 0.16, v.Wu * 0.84):   # bàn tròn hai bên
        v.ell(tx, s - 95, 80, 12, "#f3efe6")
        v.rect(tx - 5, s - 95, tx + 5, s - 10, "#3a2c22")
        v.ell(tx, s - 10, 40, 6, "#3a2c22")
        v.rect(tx - 12, s - 126, tx + 12, s - 98, "#ffffff", r=4)
        v.line([(tx + 10, s - 118), (tx + 20, s - 112), (tx + 10, s - 104)], "#ffffff", 3)
    for px in (v.x0 + 50, v.x1 - 50):  # chậu cây
        v.rect(px - 34, s - 70, px + 34, s, "#c46b4b", r=5)
        for i in range(6):
            a = math.radians(200 + i * 28)
            v.ell(px + math.cos(a) * 50, s - 110 + math.sin(a) * 50, 28, 14, "#4f9a5e")
    return {}


def bc_phong(v):
    """Phòng ngủ / phòng khách: tường, cửa sổ có rèm, sàn gỗ, giường, đèn bàn, khung ảnh."""
    v.noi_that = True
    s = v.san
    troi(v)
    v.rect(v.x0, v.y0, v.x1, s, "#f2e4d4")
    for x in np.arange(v.x0, v.x1, 60):   # giấy dán tường sọc mờ
        v.rect(x, v.y0, x + 28, s, "#eedccb")
    wy0, wy1 = s - (588 if v.doc else 400), s - (247 if v.doc else 190)
    cua_so_trong_nha(v, v.Wu * 0.3, wy0, v.Wu * 0.7, wy1)
    v.rect(v.x0, s - 20, v.x1, s, "#d9c1a5")
    san_go(v, s)
    v.ell(v.Wu * 0.5, s + 120, 380, 60, "#d97e7e")    # thảm
    v.ell(v.Wu * 0.5, s + 120, 320, 46, "#e8a0a0")
    # giường bên trái
    bx = v.x0 + 20
    v.rect(bx, s - 160, bx + 260, s + 30, "#8b5a3c", r=10)
    v.rect(bx + 10, s - 70, bx + 300, s + 20, "#ffffff", r=12)
    v.rect(bx + 130, s - 72, bx + 300, s + 20, "#9fc5e8", r=12)
    v.rect(bx + 20, s - 104, bx + 110, s - 64, "#ffffff", r=16)
    # bàn + đèn bên phải
    tx = v.x1 - 140
    v.rect(tx - 90, s - 120, tx + 90, s - 104, "#8b5a3c")
    for sx in (-80, 80):
        v.rect(tx + sx - 6, s - 104, tx + sx + 6, s, "#6e432b")
    den_ban(v, tx + 30, s - 120)
    v.rect(tx - 70, s - 170, tx - 20, s - 122, "#ffffff", r=4)  # khung ảnh trên bàn
    v.rect(tx - 64, s - 164, tx - 26, s - 128, "#f5b7b1")
    v.rect(v.Wu * 0.08, wy0 + 40, v.Wu * 0.2, wy0 + 170, "#8b5a3c")   # tranh treo tường
    v.rect(v.Wu * 0.08 + 8, wy0 + 48, v.Wu * 0.2 - 8, wy0 + 162, "#a8d5ba")
    v.ell(v.Wu * 0.14, wy0 + 90, 18, 18, "#ffe08a")
    return {}


def bc_bai_bien(v):
    troi(v)
    s = v.san
    hz = s - (247 if v.doc else 150)
    sea = {"sang": [(0, "#3d9fd6"), (1, "#8fd3e8")], "chieu": [(0, "#7a5c8e"), (1, "#f0a074")],
           "dem": [(0, "#0d1a3a"), (1, "#22345e")]}.get(v.tg, [(0, "#3d9fd6"), (1, "#8fd3e8")])
    v.grad(v.sky, v.x0, hz, v.x1, s + 40, sea)
    v.d.rectangle([*v.p(v.x0, hz), *v.p(v.x1, s + 40)], fill=(0, 0, 0, 0))
    lightd = ImageDraw.Draw(v.light)
    for i in range(14):   # sóng
        y = hz + 20 + i * (s - hz) / 14
        for _ in range(4):
            x = v.rng.uniform(v.x0, v.x1)
            v.line([(x, y), (x + v.rng.uniform(40, 120), y)], (255, 255, 255, 110), 3,
                   d=ImageDraw.Draw(v.sky))
    if v.tg in ("chieu", "dem"):  # vệt nắng/trăng trên biển
        cx = v.Wu * (0.3 if v.tg == "chieu" else 0.78)
        for i in range(10):
            y = hz + 10 + i * (s - hz) / 10
            w = 20 + i * 14
            v.rect(cx - w, y, cx + w, y + 5, (255, 220, 160, 90) if v.tg == "chieu" else (220, 230, 255, 70),
                   d=lightd)
    v.poly([(v.x0, s + 40), (v.x1, s - 10), (v.x1, v.y1), (v.x0, v.y1)], "#f1d9a8")
    v.poly([(v.x0, s + 40), (v.x1, s - 10), (v.x1, s + 6), (v.x0, s + 56)], "#ffffff")
    cay(v, v.x0 + 60, s + 80, 329 if v.doc else 380, "dua", "#3f8f52", "#8b6a45")
    cay(v, v.x1 - 40, s + 60, 282 if v.doc else 330, "dua", "#47995a", "#8b6a45")
    for _ in range(12):
        v.ell(v.rng.uniform(v.x0, v.x1), v.rng.uniform(s + 80, v.y1), 5, 3, "#e3c48d")
    return {}


def bc_canh_dong(v):
    troi(v)
    s = v.san
    hz = s - (176 if v.doc else 110)
    for i, (k, col) in enumerate(((1.0, "#8fb3c9"), (0.7, "#7aa38f"))):   # núi xa
        pts = [(v.x0, hz)]
        for x in np.linspace(v.x0, v.x1, 9):
            pts.append((x, hz - k * v.rng.uniform(80, 117 if v.doc else 120)))
        pts.append((v.x1, hz))
        v.poly(pts, col)
    v.rect(v.x0, hz, v.x1, v.y1, "#a8cf6a")
    for i in range(18):   # ruộng lúa
        y = hz + (i ** 1.6) * 2.4
        if y > v.y1:
            break
        v.rect(v.x0, y, v.x1, y + 3 + i * 0.4, "#93bd58")
    # mái nhà nhỏ
    hx = v.Wu * 0.72
    v.rect(hx - 60, hz - 50, hx + 60, hz + 4, "#f0e2c4")
    v.poly([(hx - 80, hz - 46), (hx + 80, hz - 46), (hx + 50, hz - 96), (hx - 50, hz - 96)], "#b5532f")
    v.rect(hx - 12, hz - 30, hx + 12, hz + 4, "#6b4a35")
    if v.dem:
        v.rect(hx + 22, hz - 34, hx + 44, hz - 16, "#ffd98a", d=ImageDraw.Draw(v.light))
        v.glow(hx + 33, hz - 25, 60, "#ffc76a", 0.4)
    cay(v, v.Wu * 0.86, hz + 6, 180, "tron", "#5a9a52")
    v.poly([(v.Wu * 0.42, hz), (v.Wu * 0.5, hz), (v.Wu * 0.75, v.y1), (v.Wu * 0.2, v.y1)], "#d8c08a")
    cay(v, v.x0 + 70, s + 60, 305 if v.doc else 360, "tron", "#4b8f4a")
    return {}


def bc_san_truong(v):
    troi(v)
    s = v.san
    by = s - 60
    v.rect(v.x0, by - (329 if v.doc else 260), v.x1, by, "#f5d98c")
    v.rect(v.x0, by - (329 if v.doc else 260), v.x1, by - (317 if v.doc else 248), "#c85a3a")
    toa_nha(v, v.x0, v.x1 - v.x0, 329 if v.doc else 260, "#f5d98c", by, seed=5, sang_den=0.2)
    for x in np.arange(v.x0 + 40, v.x1, 160):
        v.rect(x, by - (329 if v.doc else 260), x + 10, by, "#e8c46a")
    v.rect(v.x0, by, v.x1, v.y1, "#d9cdb5")
    for x in np.arange(v.x0, v.x1, 80):
        v.rect(x, by, x + 2, v.y1, "#cbbfa6")
    v.rect(v.Wu * 0.85 - 4, by - (447 if v.doc else 330), v.Wu * 0.85 + 4, by, "#8a8f99")   # cột cờ
    v.poly([(v.Wu * 0.85 + 4, by - (447 if v.doc else 330)), (v.Wu * 0.85 + 90, by - (429 if v.doc else 315)),
            (v.Wu * 0.85 + 4, by - (411 if v.doc else 300))], "#da251d")
    cay(v, v.x0 + 60, s + 30, 364 if v.doc else 360, "phuong")
    cay(v, v.x1 - 60, s + 50, 329 if v.doc else 330, "phuong")
    ghe_da(v, v.Wu * 0.5, s + 10, 170, "#4f86c6")
    return {}


def bc_lop_hoc(v):
    v.noi_that = True
    s = v.san
    troi(v)
    v.rect(v.x0, v.y0, v.x1, s, "#eef0e6")
    v.rect(v.x0, s - 120, v.x1, s, "#cfd8c6")
    by0, by1 = s - (482 if v.doc else 360), s - (282 if v.doc else 200)
    v.rect(v.Wu * 0.12, by0, v.Wu * 0.88, by1, "#2f5d4a", r=6)
    v.rect(v.Wu * 0.12 - 10, by0 - 10, v.Wu * 0.88 + 10, by0, "#8b5a3c")
    v.rect(v.Wu * 0.12 - 10, by1, v.Wu * 0.88 + 10, by1 + 12, "#8b5a3c")
    d = v.d
    for i in range(3):
        y = by0 + 40 + i * 50
        v.line([(v.Wu * 0.2, y), (v.Wu * (0.5 + 0.1 * i), y)], (235, 240, 230, 200), 4)
    cua_so_trong_nha(v, v.x1 - 60, by0, v.x1 + 120, by1, rem="#e8d9a8")
    san_go(v, s, "#c49a6c")
    for i, x in enumerate((v.Wu * 0.1, v.Wu * 0.9)):   # bàn học
        v.rect(x - 110, s + 30, x + 110, s + 46, "#c98b55")
        v.rect(x - 100, s + 46, x - 88, s + 160, "#7b5236")
        v.rect(x + 88, s + 46, x + 100, s + 160, "#7b5236")
    return {}


def bc_san_thuong(v):
    troi(v)
    s = v.san
    x = v.x0
    k = 0
    base = s - (88 if v.doc else 60)
    while x < v.x1:   # thành phố xa
        w = v.rng.uniform(60, 130); h = v.rng.uniform(120, 305 if v.doc else 220)
        toa_nha(v, x, w, h, _mix("#5d6f8a", "#7c8ca6", v.rng.random()), base, seed=40 + k, sang_den=0.7)
        x += w + 3; k += 1
    v.rect(v.x0, base, v.x1, v.y1, "#9aa3ad")
    v.rect(v.x0, s - 80, v.x1, s - 70, "#5a6370")   # lan can
    for xx in np.arange(v.x0, v.x1, 50):
        v.rect(xx, s - 80, xx + 5, s - 10, "#5a6370")
    v.rect(v.x0, s - 14, v.x1, s - 4, "#5a6370")
    v.rect(v.x0, s, v.x1, v.y1, "#b7bec6")
    if v.dem:   # dây đèn trang trí
        lt = ImageDraw.Draw(v.light)
        for i in range(24):
            xx = v.x0 + i * (v.x1 - v.x0) / 23
            yy = s - 200 + 30 * math.sin(i / 23 * math.pi * 3) ** 2
            v.ell(xx, yy, 5, 5, "#ffe39a", d=lt)
            v.glow(xx, yy, 26, "#ffd27a", 0.5)
    return {}


def bc_nha_ga(v):
    troi(v)
    s = v.san
    roof = s - (411 if v.doc else 300)
    v.rect(v.x0, roof - 40, v.x1, roof, "#6b7686")
    for x in np.arange(v.x0 + 60, v.x1, 260):
        v.rect(x - 8, roof, x + 8, s, "#7d8796")
    v.rect(v.x0, s - 10, v.x1, s + 60, "#c8c2b4")
    v.rect(v.x0, s - 10, v.x1, s, "#e7c84a")
    v.rect(v.x0, s + 60, v.x1, v.y1, "#6b6458")
    for y in (s + 110, s + 170):
        v.rect(v.x0, y, v.x1, y + 8, "#b0b6bd")
    for x in np.arange(v.x0, v.x1, 50):
        v.rect(x, s + 100, x + 20, s + 190, "#5a4b3e")
    cx, cy = v.Wu * 0.5, roof + 70   # đồng hồ
    v.line([(cx, roof), (cx, cy - 34)], "#3b4250", 4)
    v.ell(cx, cy, 36, 36, "#3b4250"); v.ell(cx, cy, 30, 30, "#ffffff")
    v.line([(cx, cy), (cx, cy - 20)], "#222222", 4); v.line([(cx, cy), (cx + 14, cy + 4)], "#222222", 4)
    if v.dem or v.tt == "mua":
        for x in np.arange(v.x0 + 190, v.x1, 260):
            v.glow(x, roof + 20, 140, "#fff0c8", 0.5)
    return {}


def bc_phong_benh(v):
    v.noi_that = True
    s = v.san
    troi(v)
    v.rect(v.x0, v.y0, v.x1, s, "#e4eef0")
    v.rect(v.x0, s - 140, v.x1, s, "#cfe0e3")
    wy0, wy1 = s - (558 if v.doc else 390), s - (252 if v.doc else 200)
    cua_so_trong_nha(v, v.Wu * 0.55, wy0, v.Wu * 0.9, wy1, rem="#b8d4d8")
    v.rect(v.x0, s, v.x1, v.y1, "#d6dcdc")
    for x in np.arange(v.x0, v.x1, 90):
        v.rect(x, s, x + 2, v.y1, "#c6cccc")
    bx0, bx1 = v.x0 + 20, v.Wu * 0.42   # giường bệnh
    v.rect(bx0, s - 90, bx1, s - 40, "#ffffff", r=10)
    v.rect(bx0 + 120, s - 92, bx1, s - 40, "#a9cfe0", r=10)
    v.rect(bx0, s - 40, bx1, s - 28, "#9aa5ad")
    for x in (bx0 + 20, bx1 - 20):
        v.rect(x - 4, s - 28, x + 4, s, "#7d8790")
    v.rect(bx1 - 6, s - 170, bx1 + 6, s - 28, "#9aa5ad")
    ix = bx1 + 70   # cây truyền dịch
    v.rect(ix - 3, s - 360, ix + 3, s, "#9aa5ad")
    v.rect(ix - 22, s - 360, ix + 22, s - 354, "#9aa5ad")
    v.rect(ix + 6, s - 352, ix + 30, s - 310, (210, 235, 245, 230), r=6)
    return {}


def bc_nen_mau(v):
    """Nền trơn dải màu (cho cảnh tiêu đề, hồi tưởng, độc thoại)."""
    stops = {"sang": [(0, "#fde2e4"), (1, "#e2ece9")], "chieu": [(0, "#ffcdb2"), (1, "#b5838d")],
             "dem": [(0, "#1d2442"), (1, "#3a2e5a")]}.get(v.tg, [(0, "#fde2e4"), (1, "#e2ece9")])
    v.grad(v.sky, v.x0, v.y0, v.x1, v.y1, stops)
    return {}


BOI_CANH = {
    "phong": (bc_phong, "phòng ngủ / phòng khách"),
    "quan_ca_phe": (bc_quan_ca_phe, "quán cà phê"),
    "duong_pho": (bc_duong_pho, "đường phố"),
    "cong_vien": (bc_cong_vien, "công viên, ghế đá"),
    "bai_bien": (bc_bai_bien, "bãi biển"),
    "canh_dong": (bc_canh_dong, "đồng quê, ruộng lúa"),
    "san_truong": (bc_san_truong, "sân trường, cây phượng"),
    "lop_hoc": (bc_lop_hoc, "lớp học"),
    "san_thuong": (bc_san_thuong, "sân thượng nhìn thành phố"),
    "nha_ga": (bc_nha_ga, "sân ga"),
    "phong_benh": (bc_phong_benh, "phòng bệnh"),
    "bau_troi": (bc_bau_troi, "bầu trời, đồi cỏ"),
    "nen_mau": (bc_nen_mau, "nền trơn dải màu"),
}
_BC_ALIAS = {"room": "phong", "phong_ngu": "phong", "phong_khach": "phong", "nha": "phong", "cafe": "quan_ca_phe",
             "ca_phe": "quan_ca_phe", "coffee": "quan_ca_phe", "quan": "quan_ca_phe", "street": "duong_pho",
             "pho": "duong_pho", "park": "cong_vien", "beach": "bai_bien", "bien": "bai_bien",
             "countryside": "canh_dong", "que": "canh_dong", "lang_que": "canh_dong", "ruong": "canh_dong",
             "school": "san_truong", "truong": "san_truong", "classroom": "lop_hoc", "lop": "lop_hoc",
             "rooftop": "san_thuong", "station": "nha_ga", "ga": "nha_ga", "san_ga": "nha_ga",
             "hospital": "phong_benh", "benh_vien": "phong_benh", "sky": "bau_troi", "troi": "bau_troi",
             "plain": "nen_mau", "nen": "nen_mau"}


DOC_K = 1.7


def chuan_bc(ten):
    from nhan_vat import khong_dau
    k = khong_dau(ten)
    k = _BC_ALIAS.get(k, k)
    return k if k in BOI_CANH else None


def chuan_tg(tg):
    from nhan_vat import khong_dau
    k = khong_dau(tg or "sang")
    k = _TG_ALIAS.get(k, k)
    return k if k in ("sang", "chieu", "dem") else "sang"


def ve_boi_canh(ten, Wu, Hu, m, s, thoi_gian="sang", thoi_tiet="", seed=3):
    """Trả về (ảnh RGB kích thước (Wu+2m)*s x (Hu+2m)*s, thông tin {"san": y})."""
    k = chuan_bc(ten)
    if not k:
        raise ValueError(f"Không có bối cảnh '{ten}'. Có: {', '.join(BOI_CANH)}")
    tt = "mua" if str(thoi_tiet or "").startswith("mua") else ("may" if thoi_tiet == "may" else "")
    # khung dọc: vẽ trong khung ảo hẹp hơn K lần rồi phóng lên, để nhà cửa đồ đạc to tương xứng với nhân vật
    K = DOC_K if Hu > Wu else 1.0
    v = Ve(Wu / K, Hu / K, m / K, s * K, chuan_tg(thoi_gian), tt, seed=seed)
    info = BOI_CANH[k][0](v) or {}
    info.setdefault("san", v.san)
    info["san"] = info["san"] * K
    return v.xong(), info


if __name__ == "__main__":   # xem thử mọi bối cảnh: python canh_ve.py out.png [16:9]
    import sys
    fmt = sys.argv[2] if len(sys.argv) > 2 else "9:16"
    Hu = 1777.8 if fmt == "9:16" else 562.5
    tiles = []
    for name in BOI_CANH:
        for tg in ("sang", "chieu", "dem"):
            im, info = ve_boi_canh(name, 1000, Hu, 100, 0.3, tg, "mua" if (name == "duong_pho" and tg == "dem") else "")
            tiles.append(im)
    w, h = tiles[0].size; cols = 9 if fmt == "9:16" else 6
    rows = math.ceil(len(tiles) / cols)
    sheet = Image.new("RGB", (cols * w, rows * h), "white")
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * w, (i // cols) * h))
    sheet.save(sys.argv[1] if len(sys.argv) > 1 else "boi_canh.png")
