#!/usr/bin/env python3
"""
VẼ VIDEO KIỂU VẼ TAY TỪ FILE KỊCH BẢN VẼ (ve.json)
==================================================
Đầu ra là một gói đúng định dạng của ghep_giong.py:
    video_khong_tieng.mp4, kich_ban.json, kich_ban.txt, thumbnail.png, ve.json (bản sao để vẽ lại)

Cách dùng:
    python ve_video.py ve.json                      vẽ vào file_yeu_cau/<ten>/
    python ve_video.py ve.json --xem-truoc anh.png  chỉ vẽ nhanh ảnh xem trước mỗi cảnh (không xuất video)
    python ve_video.py ve.json --out <thu_muc>      chọn thư mục gói khác

    python ve_video.py ve.json --xem-thu            (bản 3) xem nhanh từng cảnh trên trình duyệt

ve.json có "version": 3 -> vẽ bằng ve3.py (xem README.md). Không có -> vẽ kiểu bản 2 như cũ.
truyen.json có "version": 4 (hoặc "kieu": "truyen") -> video truyện bằng truyen.py (xem TRUYEN.md).
"""
import argparse, json, math, os, queue, re, subprocess, sys, threading, time

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

TOOL_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOL_DIR)
sys.path.insert(0, TOOL_DIR)
import ghep_giong  # noqa: E402
from ghep_giong import Loi, speak_text, norm_rate, LEAD, TAIL, GAP_SENT, LANGS, GIONG, NHAN  # noqa: E402
from hinh_ve import make_icons  # noqa: E402

SS = 2                      # vẽ ở độ phân giải gấp đôi rồi thu nhỏ để nét mịn
FPS = 30
BG = (250, 248, 243)
FORMATS = {"9:16": (1080, 1920), "16:9": (1920, 1080)}
# vùng vẽ an toàn theo đơn vị (bề ngang luôn = 1000): tiêu đề ở trên, phụ đề ở dưới
LAYOUT = {
    "9:16": {"title_y": 250, "title_size": 62, "top": 330, "bottom": 1280},
    "16:9": {"title_y": 58, "title_size": 40, "top": 100, "bottom": 405},
}
PALETTE = {
    "black": "#222222", "gray": "#8a8a8a", "lightgray": "#e4e2dc", "white": "#ffffff",
    "blue": "#2f6fd6", "lightblue": "#cfe0fa", "navy": "#1f3a68",
    "red": "#e0473c", "lightred": "#f9d3cf", "pink": "#e85a9a",
    "orange": "#f08a24", "lightorange": "#fce1c4",
    "yellow": "#f5c518", "lightyellow": "#fdf0b8",
    "green": "#2fa35b", "lightgreen": "#cdefd9", "teal": "#1a9e9e",
    "purple": "#7b4fd6", "lightpurple": "#e3d8fa", "brown": "#8b5a2b", "lightbrown": "#ead8c3",
}
# ước lượng thời gian đọc mỗi câu = giây/từ * số từ + giây/câu, đo từ Edge-TTS ở tốc độ base_rate
SPEECH = {
    "vi": {"per_word": 0.205, "per_sent": 0.55, "base_rate": 5},     # vi-VN-NamMinhNeural
    "en": {"per_word": 0.236, "per_sent": 0.10, "base_rate": 30},    # en-US-AndrewNeural
}


# ---------------------------------------------------------------- màu, font
def col(c, default="black"):
    c = c if c not in (None, "") else default
    if isinstance(c, (list, tuple)):
        return tuple(int(v) for v in c[:3])
    c = str(c).strip().lower()
    c = PALETTE.get(c, c)
    if re.fullmatch(r"#[0-9a-f]{6}", c):
        return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    raise Loi(f"Màu không hợp lệ: '{c}'. Dùng tên ({', '.join(PALETTE)}) hoặc mã #rrggbb.")


FONT_DIRS = [os.path.join(TOOL_DIR, "fonts"), "C:/Windows/Fonts", "/mnt/c/Windows/Fonts",
             "/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/truetype/lato"]
FONT_FILES = {
    "bold": ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"],
    "regular": ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"],
    # Ink Free: font viết tay duy nhất trên Windows có đủ dấu tiếng Việt (Segoe Print, Comic Sans thiếu)
    "hand": ["Inkfree.ttf", "segoeuii.ttf", "DejaVuSans.ttf"],
    "handbold": ["Inkfree.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf"],
}
_fonts = {}


def _glyph(f, ch):
    im = Image.new("L", (int(f.size * 1.6) + 8,) * 2); ImageDraw.Draw(im).text((4, 4), ch, font=f, fill=255)
    return im.tobytes()


def missing_glyphs(f, text):
    """Ký tự font không có (vẽ ra giống ký tự 'không có' U+FFFF)."""
    nd = _glyph(f, "\uffff")
    return sorted({c for c in str(text) if not c.isspace() and _glyph(f, c) == nd})


def font(kind, px):
    key = (kind, int(px))
    if key not in _fonts:
        path = next((os.path.join(d, n) for n in FONT_FILES[kind] for d in FONT_DIRS
                     if os.path.exists(os.path.join(d, n))), None)
        if not path:
            raise Loi(f"Không tìm thấy font cho kiểu '{kind}'. Chép file .ttf vào {FONT_DIRS[0]}")
        _fonts[key] = ImageFont.truetype(path, int(px))
    return _fonts[key]


# ---------------------------------------------------------------- hình học (đơn vị: ngang = 1000)
def ellipse_pts(cx, cy, rx, ry, rot=0.0, a0=-135.0, a1=None):
    if a1 is None:
        a1 = a0 + 368  # vòng kín, chồng nhẹ như vẽ tay
    n = int(max(16, abs(a1 - a0) / 360 * (rx + ry) * 0.9 + 16))
    t = np.radians(np.linspace(a0, a1, n))
    x, y = rx * np.cos(t), ry * np.sin(t)
    r = math.radians(rot); c, s = math.cos(r), math.sin(r)
    return np.stack([cx + x * c - y * s, cy + x * s + y * c], 1)


def catmull(pts, closed=False, k=14):
    P = np.asarray(pts, float)
    if len(P) < 3:
        return P
    if closed:
        P = np.vstack([P[-1], P, P[0], P[1]])
    else:
        P = np.vstack([P[0], P, P[-1]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        t = np.linspace(0, 1, k, endpoint=False)[:, None]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 +
                          (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-2][None])
    return np.vstack(out)


def rounded_rect(x, y, w, h, r):
    r = max(0.0, min(r, w / 2, h / 2))
    if r < 1:
        return np.array([[x, y], [x + w, y], [x + w, y + h], [x, y + h], [x, y + 2]], float)
    parts = [ellipse_pts(x + w - r, y + r, r, r, 0, -90, 0), ellipse_pts(x + w - r, y + h - r, r, r, 0, 0, 90),
             ellipse_pts(x + r, y + h - r, r, r, 0, 90, 180), ellipse_pts(x + r, y + r, r, r, 0, 180, 270)]
    return np.vstack(parts + [np.array([[x + w - r, y]])])


def bezier(a, b, bend):
    """Đường cong từ a đến b, lệch sang trái/phải một đoạn bend (đơn vị)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    m = (a + b) / 2; d = b - a; n = np.array([-d[1], d[0]]) / (np.hypot(*d) or 1)
    c = m + n * bend
    t = np.linspace(0, 1, 40)[:, None]
    return (1 - t) ** 2 * a + 2 * (1 - t) * t * c + t ** 2 * b


def resample(P, step):
    d = np.hypot(*np.diff(P, axis=0).T); cum = np.concatenate([[0], np.cumsum(d)])
    if cum[-1] < step * 2:
        return P
    s = np.linspace(0, cum[-1], int(cum[-1] / step) + 1)
    return np.stack([np.interp(s, cum, P[:, 0]), np.interp(s, cum, P[:, 1])], 1)


def wobble(P, rng, amp=0.9):
    """Rung nhẹ nét cho giống vẽ tay."""
    if len(P) < 2 or amp <= 0:
        return P
    P = resample(P, 3.0)
    d = np.gradient(P, axis=0); n = np.stack([-d[:, 1], d[:, 0]], 1)
    n /= np.maximum(np.hypot(n[:, 0], n[:, 1]), 1e-6)[:, None]
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    f1, f2 = rng.uniform(0, 6.28, 2)
    off = amp * (np.sin(s / 41 + f1) + 0.6 * np.sin(s / 15 + f2)) / 1.6
    return P + n * off[:, None]


# ---------------------------------------------------------------- thư viện hình vẽ sẵn: hinh_ve.py
ICONS = make_icons(ellipse_pts)


# ---------------------------------------------------------------- phần tử -> nét vẽ
def shapes_of(el, rng):
    """Trả về list nét {pts, w, color, fill, closed} theo đơn vị."""
    t = el.get("type")
    w = float(el.get("w", 6)); c = col(el.get("color")); fill = col(el["fill"]) if el.get("fill") else None
    wob = el.get("wobble", True)
    shade, hatch = bool(el.get("shade")), bool(el.get("hatch"))

    def S(pts, closed=False, f=fill, ww=w, cc=c):
        P = np.asarray(pts, float)
        if P.ndim != 2 or P.shape[1] != 2:
            raise Loi(f"Tọa độ sai trong phần tử {el}")
        return {"pts": P, "closed": closed, "w": ww, "color": cc, "fill": f, "wob": wob,
                "shade": shade and f is not None, "hatch": hatch and f is not None}

    if t == "line":
        return [S([el["from"], el["to"]], f=None)]
    if t in ("path", "polygon"):
        closed = el.get("closed", t == "polygon")
        P = np.asarray(el["points"], float)
        if el.get("smooth"):
            P = catmull(P, closed)
        if closed:
            P = np.vstack([P, P[:1]])
        return [S(P, closed, f=fill if closed else None)]
    if t == "circle":
        return [S(ellipse_pts(*el["c"], el["r"], el["r"]), True)]
    if t == "ellipse":
        return [S(ellipse_pts(*el["c"], el["rx"], el["ry"], el.get("rot", 0)), True)]
    if t == "arc":
        return [S(ellipse_pts(*el["c"], el["r"], el.get("ry", el["r"]), el.get("rot", 0), el["start"], el["end"]),
                  f=None)]
    if t == "rect":
        return [S(rounded_rect(el["x"], el["y"], el["width"], el["height"], el.get("radius", 0)), True)]
    if t == "star":
        n = int(el.get("points", 5)); r = el["r"]; ri = r * el.get("inner", 0.45)
        a = np.radians(np.arange(2 * n + 1) * 180 / n - 90)
        rr = np.where(np.arange(2 * n + 1) % 2 == 0, r, ri)
        return [S(np.stack([el["c"][0] + np.cos(a) * rr, el["c"][1] + np.sin(a) * rr], 1), True)]
    if t == "arrow":
        P = bezier(el["from"], el["to"], el.get("bend", 0))
        d = P[-1] - P[-4]; d /= (np.hypot(*d) or 1)
        hs = el.get("head", 16 + 1.5 * w); n = np.array([-d[1], d[0]])
        tip = P[-1]; hl, hr = tip - d * hs + n * hs * 0.6, tip - d * hs - n * hs * 0.6
        out = [S(P, f=None), S([hl, tip, hr], f=None)]
        if el.get("both"):
            d2 = P[0] - P[3]; d2 /= (np.hypot(*d2) or 1); n2 = np.array([-d2[1], d2[0]]); t0 = P[0]
            out.append(S([t0 - d2 * hs + n2 * hs * 0.6, t0, t0 - d2 * hs - n2 * hs * 0.6], f=None))
        return out
    if t == "dots":
        r = float(el.get("r", 4))
        if "points" in el:
            pts = el["points"]
        else:
            x, y, bw, bh = el["box"]; g = np.random.default_rng(el.get("seed", 1))
            pts = np.stack([x + g.random(int(el.get("n", 30))) * bw, y + g.random(int(el.get("n", 30))) * bh], 1)
        return [{"pts": np.asarray([p], float), "closed": False, "w": 2 * r, "color": col(el.get("color"), "black"),
                 "fill": None, "wob": False} for p in pts]
    if t == "icon":
        name = el.get("name")
        if name not in ICONS:
            raise Loi(f"Không có hình '{name}'. Các hình có sẵn: {', '.join(sorted(ICONS))}")
        size = float(el.get("size", 160)); sc = size / 100.0
        rot = math.radians(el.get("rot", 0)); cr, sr = math.cos(rot), math.sin(rot)
        fx = -1 if el.get("flip") else 1
        cx, cy = el["c"]
        out = []
        for part in ICONS[name](el.get("color")):
            if "w" not in part:
                part["w"] = el.get("w", 6)
            if el.get("fill_all"):
                part["fill"] = el["fill_all"]
            if el.get("shade") is False:
                part["shade"] = False
            for s in shapes_of(part, rng):
                P = s["pts"] * sc; P[:, 0] *= fx
                s["pts"] = np.stack([cx + P[:, 0] * cr - P[:, 1] * sr, cy + P[:, 0] * sr + P[:, 1] * cr], 1)
                if len(s["pts"]) == 1:
                    s["w"] = s["w"] * max(1.0, sc * 0.8)
                out.append(s)
        return out
    raise Loi(f"Không hiểu loại phần tử '{t}' trong {el}")


def wrap_text(text, f, maxw):
    lines = []
    for para in str(text).split("\n"):
        cur = ""
        for word in para.split(" "):
            test = (cur + " " + word).strip()
            if cur and f.getlength(test) > maxw:
                lines.append(cur); cur = word
            else:
                cur = test
        lines.append(cur)
    return "\n".join(lines)


class Elem:
    """Một phần tử vẽ: nét (vẽ dần), chữ (lộ dần từ trái sang phải) hoặc ảnh (hiện dần)."""

    def __init__(self, el, K, rng, base_dir):
        self.el = el; self.K = K; self.kind = "strokes"; self.layer = None; self.done = False
        self.drawn = 0.0; self.revealed = 0; self.fade_t = 0.0
        t = el.get("type")
        if t == "text":
            self.kind = "text"; self._build_text()
            n = len(str(el.get("text", "")))
            self.cost = float(el.get("dur", min(1.3, 0.3 + 0.03 * n)))
        elif t == "image":
            self.kind = "image"; self._build_image(base_dir); self.cost = float(el.get("dur", 0.6))
        else:
            self.shapes = []
            for s in shapes_of(el, rng):
                P = wobble(s["pts"], rng) if s["wob"] else s["pts"]
                P = P * K
                cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))]) if len(P) > 1 \
                    else np.array([s["w"] * K])
                s.update(pts=P, cum=cum, wpx=max(1, int(round(s["w"] * K))))
                self.shapes.append(s)
            self.offsets = np.cumsum([0] + [s["cum"][-1] for s in self.shapes])
            self.total = float(self.offsets[-1]) or 1.0
            self.has_fill = any(s["fill"] for s in self.shapes)
            units = self.total / K
            if t == "icon":  # icon chi tiết nhiều nét nhỏ: vẽ nhanh, tối đa ~1.4 giây
                base = min(1.4, max(0.4, units / 2400))
            else:
                base = min(1.4, max(0.25, units / 1600))
            self.cost = float(el.get("dur", base + (0.25 if self.has_fill else 0)))
        self.fade_len = 0.25 if (self.kind == "strokes" and self.has_fill) else (
            self.cost if self.kind == "image" else 0.0)
        # "pop": hiện ra ngay với độ nảy thay vì vẽ từng nét (cho chi tiết phụ, đỡ tốn thời gian)
        self.pop = bool(el.get("pop"))
        if self.pop:
            self.cost = float(el.get("dur", POP_LEN)); self.fade_len = 0.0
        # hoạt cảnh sau khi vẽ xong: phần tử nằm trên lớp riêng, ghép lại mỗi khung hình
        self.anim = el.get("anim") or None
        if self.anim and self.anim not in ANIMS:
            raise Loi(f"anim '{self.anim}' không hợp lệ. Dùng: {', '.join(ANIMS)}")
        self.layered = bool(self.anim or self.pop)
        self.alay = None; self.done_tg = None; self.phase = float(rng.uniform(0, 6.28))
        self._alay1 = None; self._dirty = True

    def init_anim_layer(self):
        """Lớp riêng (độ phân giải x2) cho phần tử có hoạt cảnh."""
        if self.kind == "strokes":
            P = np.vstack([s["pts"] for s in self.shapes]); m = max(s["wpx"] for s in self.shapes) + 8
            x0, y0 = int(P[:, 0].min() - m) // 2 * 2, int(P[:, 1].min() - m) // 2 * 2
            x1, y1 = int(P[:, 0].max() + m) + 2, int(P[:, 1].max() + m) + 2
            self.ax, self.ay = x0, y0
            self.alay = Image.new("RGBA", (x1 - x0 + (x1 - x0) % 2, y1 - y0 + (y1 - y0) % 2), (0, 0, 0, 0))
            self.adraw = ImageDraw.Draw(self.alay)
        else:
            self.ax, self.ay = self.ox, self.oy
            self.alay = Image.new("RGBA", self.layer.size, (0, 0, 0, 0))

    # --- dựng lớp chữ / ảnh
    def _build_text(self):
        el, K = self.el, self.K
        kind = el.get("font") or ("bold" if el.get("bold", True) else "regular")
        if kind == "hand" and el.get("bold"):
            kind = "handbold"
        size = float(el.get("size", 48)) * K * (1.15 if kind.startswith("hand") else 1.0)
        f = font(kind, size)
        if kind != "bold" and missing_glyphs(f, el.get("text", "")):
            miss = "".join(missing_glyphs(f, el.get("text", "")))
            kind = "bold" if el.get("bold", kind != "regular") else "regular"
            f = font(kind, size)
            print(f"  (font thiếu ký tự '{miss}' trong '{str(el.get('text'))[:20]}', đổi sang font {kind})")
        still = missing_glyphs(f, el.get("text", ""))
        if still:
            print(f"  [!] Font không có ký tự '{''.join(still)}' trong '{str(el.get('text'))[:30]}': sẽ hiện ô vuông, hãy bỏ ký tự đó")
        if el.get("fit"):  # thu nhỏ chữ cho vừa một dòng (tiêu đề)
            maxw = float(el.get("maxw", 900)) * K
            while size > float(el["fit"]) * K and f.getlength(str(el.get("text", ""))) > maxw:
                size *= 0.95; f = font(kind, size)
        text = wrap_text(el.get("text", ""), f, float(el.get("maxw", 900)) * K)
        align = el.get("align", "center")
        dd = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
        sp = int(size * 0.18)
        bb = dd.multiline_textbbox((0, 0), text, font=f, align=align, spacing=sp)
        pad = int(size * (0.35 if el.get("bg") else 0.12)) + 4
        Wl, Hl = int(math.ceil(bb[2] - bb[0])) + 2 * pad, int(math.ceil(bb[3] - bb[1])) + 2 * pad
        lay = Image.new("RGBA", (Wl, Hl), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        if el.get("bg"):
            d.rounded_rectangle([pad * 0.4, pad * 0.5, Wl - pad * 0.4, Hl - pad * 0.4], radius=int(size * 0.2),
                                fill=col(el["bg"]) + (255,))
        sw = max(1, int(size * 0.035)) if kind.startswith("hand") else 0  # Ink Free mảnh: tô đậm nét
        d.multiline_text((pad - bb[0], pad - bb[1]), text, font=f, fill=col(el.get("color")) + (255,), align=align,
                         spacing=sp, stroke_width=sw, stroke_fill=col(el.get("color")) + (255,))
        x, y = el.get("x", 500) * K, el.get("y", 500) * K
        ox = {"center": x - Wl / 2, "left": x - pad, "right": x - Wl + pad}.get(align, x - Wl / 2)
        self.layer = lay; self.ox = int(ox) // 2 * 2; self.oy = int(y - Hl / 2) // 2 * 2

    def _build_image(self, base_dir):
        el, K = self.el, self.K
        p = el["src"] if os.path.isabs(el["src"]) else os.path.join(base_dir, el["src"])
        if not os.path.exists(p):
            raise Loi(f"Không thấy ảnh {p}")
        im = Image.open(p).convert("RGBA")
        w = float(el.get("width", 400)) * K; h = im.height * w / im.width
        im = im.resize((int(w) // 2 * 2, int(h) // 2 * 2), Image.LANCZOS)
        self.layer = im; self.ox = int(el["x"] * K - im.width / 2) // 2 * 2
        self.oy = int(el["y"] * K - im.height / 2) // 2 * 2

    def bbox_units(self):
        if self.kind == "strokes":
            P = np.vstack([s["pts"] for s in self.shapes]); m = max(s["wpx"] for s in self.shapes)
            return (P[:, 0].min() - m) / self.K, (P[:, 1].min() - m) / self.K, \
                (P[:, 0].max() + m) / self.K, (P[:, 1].max() + m) / self.K
        return self.ox / self.K, self.oy / self.K, (self.ox + self.layer.width) / self.K, \
            (self.oy + self.layer.height) / self.K

    def _fill_layer(self):
        """Lớp tô màu + nét viền vẽ lại phía trên, hiện dần sau khi vẽ xong nét."""
        P = np.vstack([s["pts"] for s in self.shapes]); m = max(s["wpx"] for s in self.shapes) + 4
        x0, y0 = int(P[:, 0].min() - m) // 2 * 2, int(P[:, 1].min() - m) // 2 * 2
        x1, y1 = int(P[:, 0].max() + m) + 2, int(P[:, 1].max() + m) + 2
        lay = Image.new("RGBA", (x1 - x0 + (x1 - x0) % 2, y1 - y0 + (y1 - y0) % 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        # vẽ lần lượt (tô rồi viền từng hình), ghi lại chỗ nào là nét viền để bóng không phủ lên nét
        ink = Image.new("L", lay.size, 0); di = ImageDraw.Draw(ink); shades = []
        for s in self.shapes:
            pts = s["pts"] - (x0, y0)
            if s["fill"] and len(pts) > 2:
                poly = [tuple(p) for p in pts]
                d.polygon(poly, fill=s["fill"] + (255,)); di.polygon(poly, fill=0)
                if s.get("shade") or s.get("hatch"):
                    shades.append(s)
            draw_poly(d, pts, s["wpx"], s["color"] + (255,)); draw_poly(di, pts, s["wpx"], 255)
        if shades:
            shade_layer(lay, ink, [(s["pts"] - (x0, y0), s) for s in shades], self.K)
        self.layer, self.ox, self.oy = lay, x0, y0


def draw_poly(d, P, wpx, color):
    pts = [tuple(p) for p in P]; r = wpx / 2
    if len(pts) == 1 or (len(pts) == 2 and pts[0] == pts[1]):
        x, y = pts[0]; d.ellipse([x - r, y - r, x + r, y + r], fill=color); return
    d.line(pts, fill=color, width=wpx, joint="curve")
    for x, y in (pts[0], pts[-1]):
        d.ellipse([x - r + 0.5, y - r + 0.5, x + r - 0.5, y + r - 0.5], fill=color)


def shade_layer(lay, ink, items, K):
    """Tô bóng khối: lưỡi liềm tối + gạch chéo phía dưới-phải mỗi hình (ánh sáng từ trên-trái).
    hatch=True: gạch chéo nhạt cả hình. Không phủ lên nét viền (ink)."""
    arr = np.asarray(lay).astype(np.float32)
    free = (np.asarray(ink) == 0).astype(np.float32)
    sp = max(6, int(8.5 * K)); lw = max(2, int(1.4 * K))
    hl = Image.new("L", lay.size, 0); dh = ImageDraw.Draw(hl)
    for k in range(-lay.height, lay.width + lay.height, sp):
        dh.line([(k, lay.height), (k + lay.height, 0)], fill=255, width=lw)
    hatch_full = np.asarray(hl).astype(np.float32) / 255
    for pts, s in items:
        m = Image.new("L", lay.size, 0); ImageDraw.Draw(m).polygon([tuple(p) for p in pts], fill=255)
        bw, bh = float(np.ptp(pts[:, 0])), float(np.ptp(pts[:, 1])); d = 0.17 * min(bw, bh)
        mm = np.asarray(m).astype(np.float32) / 255
        region = np.zeros_like(mm); tint = np.zeros_like(mm)
        if s.get("shade") and d > 3:
            sh = Image.new("L", lay.size, 0); sh.paste(m, (-int(d * 0.7), -int(d)))
            cres = ImageChops.subtract(m, sh).filter(ImageFilter.GaussianBlur(max(1.0, d * 0.18)))
            tint = np.asarray(cres).astype(np.float32) / 255 * mm
            region = (tint > 0.45).astype(np.float32)
        if s.get("hatch"):
            region = np.maximum(region, mm * 0.6)
        tint *= free; hat = hatch_full * region * free * 0.42
        arr[..., :3] *= (1 - 0.16 * tint)[..., None]
        c = np.array(s["color"], np.float32)
        arr[..., :3] = arr[..., :3] * (1 - hat[..., None]) + c * hat[..., None]
    lay.paste(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA"))


# hoạt cảnh sau khi vẽ xong ("anim" của phần tử); anim_amp = độ mạnh, anim_speed = tốc độ (mặc định 1)
ANIMS = {
    "float": "nhún lên xuống nhẹ (vật bay, hành tinh, mây)",
    "pulse": "phình ra thu vào (tim đập, Mặt Trời, con số quan trọng)",
    "spin": "xoay tròn liên tục (bánh răng, thiên hà, nguyên tử)",
    "sway": "đung đưa quanh chân (cây, người, tháp)",
    "shake": "rung lắc (cảnh báo, tia sét, nổ)",
    "blink": "nhấp nháy (sao, đèn, cảnh báo)",
}

POP_LEN = 0.35
_paper = {}


def affine(lay, ang, sc, bottom=False):
    """Xoay ang độ + phóng sc quanh tâm (hoặc giữa cạnh đáy). Khung ra vừa khít hình sau biến đổi
    (không đệm thừa) nên nhanh gấp 3-7 lần đệm cố định. Trả về (ảnh, dx, dy) so với gốc lớp cũ."""
    w, h = lay.size; qx, qy = w / 2, (h if bottom else h / 2)
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    xs, ys = [], []
    for X, Y in ((0, 0), (w, 0), (0, h), (w, h)):
        u, v = X - qx, Y - qy
        xs.append(qx + sc * (c * u - s * v)); ys.append(qy + sc * (s * u + c * v))
    x0, y0 = math.floor(min(xs)) - 1, math.floor(min(ys)) - 1
    W, H = math.ceil(max(xs)) + 1 - x0, math.ceil(max(ys)) + 1 - y0
    a, b, d, e = c / sc, s / sc, -s / sc, c / sc
    out = lay.transform((W, H), Image.AFFINE,
                        (a, b, qx + a * (x0 - qx) + b * (y0 - qy), d, e, qy + d * (x0 - qx) + e * (y0 - qy)),
                        resample=Image.BILINEAR)
    return out, x0, y0


def paper_bg(W, H):
    """Nền giấy (x2 và x1): màu kem, vân sợi mịn, loang nhẹ. Tạo một lần cho mỗi khổ."""
    if (W, H) not in _paper:
        g = np.random.default_rng(11); W2, H2 = W * SS, H * SS
        low = Image.fromarray(g.normal(0, 1, (H // 90 + 2, W // 90 + 2)).astype(np.float32), "F")
        low = np.asarray(low.resize((W2, H2), Image.BICUBIC))
        grain = g.normal(0, 1.0, (H2 // 2, W2 // 2)).astype(np.float32).repeat(2, 0).repeat(2, 1)
        yy = np.linspace(-1, 1, H2, dtype=np.float32)[:, None]; xx = np.linspace(-1, 1, W2, dtype=np.float32)[None]
        vig = (xx ** 2 * 0.6 + yy ** 2 * 0.4) * 5
        off = low * 1.6 + grain * 1.3 - vig
        a = np.clip(np.array(BG, np.float32)[None, None] + off[..., None] * np.array([1, 1, 1.15], np.float32), 0, 255)
        p2 = Image.fromarray(a.astype(np.uint8), "RGB")
        _paper[(W, H)] = (p2, p2.reduce(SS))
    return _paper[(W, H)]


def subpath(P, cum, l0, l1):
    l0, l1 = max(0.0, l0), min(float(cum[-1]), l1)
    if len(P) == 1:
        return P
    i0, i1 = np.searchsorted(cum, l0, "right"), np.searchsorted(cum, l1, "left")
    p0 = [np.interp(l0, cum, P[:, 0]), np.interp(l0, cum, P[:, 1])]
    p1 = [np.interp(l1, cum, P[:, 0]), np.interp(l1, cum, P[:, 1])]
    return np.vstack([p0, P[i0:i1], p1])


# ---------------------------------------------------------------- khung vẽ
def make_pen(color):
    S = 400; im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = S // 2
    d.polygon([(c, c), (c - 9, c - 26), (c + 9, c - 26)], fill=color + (255,))
    d.rounded_rectangle([c - 17, c - 150, c + 17, c - 24], radius=6, fill=(46, 46, 46, 255))
    d.rounded_rectangle([c - 19, c - 200, c + 19, c - 120], radius=7, fill=color + (255,))
    d.rectangle([c - 17, c - 30, c + 17, c - 22], fill=(90, 90, 90, 255))
    return im.rotate(-28, resample=Image.BICUBIC, center=(c, c))


class Canvas:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.paper2, self.paper1 = paper_bg(W, H)
        self.c2 = self.paper2.copy(); self.d2 = ImageDraw.Draw(self.c2)
        self.c1 = self.paper1.copy()
        self._bytes = None; self._pens = {}
        self.live = []   # phần tử có hoạt cảnh (lớp riêng)
        self.tg = 0.0    # thời gian toàn video (giây), dùng cho hoạt cảnh

    def clear(self, snap=None):
        if snap:
            self.c2 = snap[0].copy(); self.c1 = snap[1].copy()
        else:
            self.c2 = self.paper2.copy(); self.c1 = self.paper1.copy()
        self.d2 = ImageDraw.Draw(self.c2); self._bytes = None; self.live = []

    def snapshot(self):
        return self.c2.copy(), self.c1.copy()

    def refresh(self, x0, y0, x1, y1):
        x0 = max(0, int(x0) // 2 * 2); y0 = max(0, int(y0) // 2 * 2)
        x1 = min(self.W * SS, int(math.ceil(x1 / 2)) * 2 + 2); y1 = min(self.H * SS, int(math.ceil(y1 / 2)) * 2 + 2)
        if x1 <= x0 or y1 <= y0:
            return
        self.c1.paste(self.c2.crop((x0, y0, x1, y1)).reduce(SS), (x0 // SS, y0 // SS))
        self._bytes = None

    def paste_layer(self, lay, ox, oy, crop=None):
        if crop:
            lay = lay.crop(crop); ox += crop[0]; oy += crop[1]
        self.c2.paste(lay, (ox, oy), lay)
        self.refresh(ox, oy, ox + lay.width, oy + lay.height)

    def _finish(self, e):
        e.done = True; e.done_tg = self.tg

    def advance(self, e, t):
        """Vẽ phần tử e tới thời điểm t (giây trong câu). Trả về (vị trí bút, lớp mờ dần).
        Phần tử có anim được vẽ lên lớp riêng e.alay (không vào khung chung) để ghép mỗi khung hình."""
        if e.done or t < e.ts:
            return None, None
        if e.layered and e.alay is None:
            if e.pop:  # dựng xong cả hình ngay, phần nảy do _paste_live lo
                if e.kind == "strokes":
                    e._fill_layer()
                e.alay, e.ax, e.ay = e.layer, e.ox, e.oy; self.live.append(e); self._finish(e)
                return None, None
            e.init_anim_layer(); self.live.append(e)
        span = max(1e-6, e.te - e.ts); te_draw = e.te - e.fade_len
        if e.kind == "strokes":
            target = e.total * min(1.0, (t - e.ts) / max(1e-6, te_draw - e.ts))
            pen = None
            if target > e.drawn:
                for s, off in zip(e.shapes, e.offsets):
                    L = s["cum"][-1]
                    a, b = e.drawn - off, target - off
                    if b <= 0 or a >= L:
                        continue
                    sp = subpath(s["pts"], s["cum"], a, b)
                    if e.layered:
                        draw_poly(e.adraw, sp - (e.ax, e.ay), s["wpx"], s["color"] + (255,)); e._dirty = True
                    else:
                        draw_poly(self.d2, sp, s["wpx"], s["color"])
                        m = s["wpx"] + 2
                        self.refresh(sp[:, 0].min() - m, sp[:, 1].min() - m, sp[:, 0].max() + m, sp[:, 1].max() + m)
                    pen = (sp[-1] / SS, s["color"])
                e.drawn = target
            if e.drawn >= e.total:
                if not e.has_fill:
                    self._finish(e); return pen, None
                if e.layer is None:
                    e._fill_layer()
                a = (t - te_draw) / e.fade_len
                if a >= 1:
                    if e.layered:
                        e.alay.alpha_composite(e.layer, (e.ox - e.ax, e.oy - e.ay)); e._dirty = True
                    else:
                        self.paste_layer(e.layer, e.ox, e.oy)
                    self._finish(e); return None, None
                return pen, (e, max(0.0, a))
            return pen, None
        if e.kind == "text":
            p = min(1.0, (t - e.ts) / span); x = int(e.layer.width * p)
            if x > e.revealed:
                box = (e.revealed, 0, x, e.layer.height)
                if e.layered:
                    e.alay.paste(e.layer.crop(box), (e.revealed, 0)); e._dirty = True
                else:
                    self.paste_layer(e.layer, e.ox, e.oy, box)
                e.revealed = x
            if p >= 1:
                self._finish(e); return None, None
            col_ = col(e.el.get("color"))
            return (np.array([e.ox + x, e.oy + e.layer.height * 0.62]) / SS, col_), None
        a = min(1.0, (t - e.ts) / span)  # image
        if a >= 1:
            if e.layered:
                e.alay = e.layer.copy(); e._dirty = True
            else:
                self.paste_layer(e.layer, e.ox, e.oy)
            self._finish(e); return None, None
        return None, (e, a)

    def _paste_live(self, im, e, still=False):
        """Ghép một phần tử có hoạt cảnh vào khung im, theo thời gian self.tg."""
        if e._dirty or e._alay1 is None:
            e._alay1 = e.alay.reduce(SS); e._dirty = False
        lay = e._alay1; x, y = e.ax // SS, e.ay // SS
        if still or e.done_tg is None:
            im.paste(lay, (x, y), lay); return
        tt = self.tg - e.done_tg; k = min(1.0, max(0.0, tt - (POP_LEN if e.pop else 0)) / 0.5)
        k = k * k * (3 - 2 * k)  # hoạt cảnh vào nhẹ, không giật
        amp = float(e.el.get("anim_amp", 1)); spd = float(e.el.get("anim_speed", 1))
        T = self.tg * spd; ph = e.phase; u = self.W / 1000; tau = 2 * math.pi
        dx = dy = ang = 0.0; sc = 1.0; alpha = 1.0; bottom = False
        if e.pop and tt < POP_LEN:  # bật ra có độ nảy (easeOutBack)
            q = tt / POP_LEN - 1; sc = max(0.05, 1 + 2.70158 * q ** 3 + 1.70158 * q ** 2)
        if e.anim == "float":
            dy = -k * amp * 9 * u * math.sin(tau * T / 2.4 + ph)
        elif e.anim == "pulse":
            sc *= 1 + k * amp * 0.06 * math.sin(tau * T / 1.1 + ph)
        elif e.anim == "spin":
            ang = -amp * 30 * spd * tt
        elif e.anim == "sway":
            ang = k * amp * 5 * math.sin(tau * T / 2.2 + ph); bottom = True
        elif e.anim == "shake":
            dx = k * amp * 3 * u * math.sin(T * 41 + ph); dy = k * amp * 2.5 * u * math.sin(T * 53 + 2 * ph)
        elif e.anim == "blink":
            alpha = 1 - k * amp * 0.55 * (0.5 + 0.5 * math.sin(tau * T / 0.9 + ph))
        if ang or sc != 1.0:
            lay, ox, oy = affine(lay, ang, sc, bottom)
            x, y = x + ox, y + oy
        mask = lay if alpha >= 0.999 else lay.getchannel("A").point(lambda v: int(v * alpha))
        im.paste(lay, (int(round(x + dx)), int(round(y + dy))), mask)

    def still(self):
        """Khung hiện tại kèm các phần tử có hoạt cảnh ở tư thế đứng yên (cho ảnh xem trước)."""
        im = self.c1.copy()
        for e in self.live:
            self._paste_live(im, e, still=True)
        return im

    def frame(self, pen=None, fades=()):
        if pen is None and not fades and not self.live:
            if self._bytes is None:
                self._bytes = self.c1.tobytes()
            return self._bytes
        im = self.c1.copy()
        for e in self.live:
            self._paste_live(im, e)
        for e, a in fades:
            if getattr(e, "_fade1", None) is None:
                e._fade1 = e.layer.reduce(SS)
            lay = e._fade1
            al = lay.getchannel("A").point(lambda v: int(v * a))
            im.paste(lay, (e.ox // SS, e.oy // SS), al)
        if pen is not None:
            (x, y), c = pen
            if c not in self._pens:
                self._pens[c] = make_pen(c)
            pi = self._pens[c]; im.paste(pi, (int(x) - pi.width // 2, int(y) - pi.height // 2), pi)
        return im.tobytes()


# ---------------------------------------------------------------- kịch bản
def est_voice(text, rate, lang="vi", giong=None):
    m = SPEECH.get(lang, SPEECH["vi"]); r = int(norm_rate(rate)[:-1]) + GIONG.get(giong or "thuong", GIONG["thuong"])["rate"]
    segs = str(text).split("*"); t = m["per_sent"] * (100 + m["base_rate"]) / (100 + r)
    for i, seg in enumerate(segs):  # cụm *nhấn* đọc chậm hơn và có ngắt trước
        n = len(speak_text(seg).split()); k = 1 / NHAN["cham"] if i % 2 else 1.0
        t += m["per_word"] * n * k * (100 + m["base_rate"]) / (100 + r) + (NHAN["truoc"] if i % 2 and n else 0)
    return t


def load_spec(path):
    try:
        spec = json.load(open(path, encoding="utf-8-sig"))
    except ValueError as ex:
        raise Loi(f"File {path} sai cú pháp JSON: {ex}")
    if not spec.get("scenes"):
        raise Loi("ve.json không có cảnh nào (scenes).")
    fmt = spec.get("format", "9:16")
    if fmt not in FORMATS:
        raise Loi(f"format phải là một trong: {', '.join(FORMATS)}")
    spec["format"] = fmt
    lang = spec.get("language", "vi")
    if lang not in LANGS:
        raise Loi(f"language phải là một trong: {', '.join(LANGS)}")
    spec["language"] = lang; ghep_giong.CUR_LANG = lang
    spec.setdefault("voice", LANGS[lang]["voice"]); spec["rate"] = norm_rate(spec.get("rate") or LANGS[lang]["rate"])
    for i, sc in enumerate(spec["scenes"], 1):
        sc.setdefault("id", f"s{i:02d}")
        if not sc.get("sentences"):
            raise Loi(f"Cảnh {sc['id']} không có câu nào.")
        for k, se in enumerate(sc["sentences"], 1):
            se.setdefault("id", f"{sc['id']}_{k:02d}")
            if se.get("giong") and se["giong"] not in GIONG:
                raise Loi(f"Câu {se['id']}: giong '{se['giong']}' không hợp lệ. Dùng: {', '.join(GIONG)}")
            if not speak_text(se.get("text", "")):
                raise Loi(f"Câu {se['id']} không có lời đọc.")
    return spec


def ten_goi(spec, path):
    t = spec.get("ten") or os.path.splitext(os.path.basename(path))[0]
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", t).strip(" .") or "goi_video"


def plan(spec, base_dir, W, H):
    """Dựng phần tử và lịch vẽ cho từng câu. Trả về list câu (kèm D, elems) và cảnh báo."""
    lang = spec["language"]
    fmt = spec["format"]; lay = LAYOUT[fmt]; K = W * SS / 1000; Hu = 1000 * H / W
    rate = spec["rate"]; rng = np.random.default_rng(spec.get("seed", 7))
    warns, out = [], []
    for sc in spec["scenes"]:
        ss = sc["sentences"]; placed = []
        for k, se in enumerate(ss):
            if se.get("clear"):
                placed = []
            D = est_voice(se["text"], rate, lang, se.get("giong")) + (LEAD if k == 0 else 0) + (TAIL if k == len(ss) - 1 else GAP_SENT)
            D = max(D, float(se.get("min_dur", 0)))
            elems = []
            if k == 0 and sc.get("title"):
                elems.append(Elem({"type": "text", "text": sc["title"], "x": 500, "y": lay["title_y"],
                                   "size": sc.get("title_size", lay["title_size"]), "bold": True,
                                   "color": sc.get("title_color", "black"), "dur": 0.6, "maxw": 920, "fit": 44}, K, rng,
                                  base_dir))
                elems[-1].is_title = True
                note = spec.get("note")
                if note:  # dòng chữ nhỏ cố định suốt video (vd lời miễn trừ), vẽ cùng tiêu đề, không bị "clear" xóa
                    note = note if isinstance(note, dict) else {"text": note}
                    elems.append(Elem({"type": "text", "x": 500, "y": 165 if fmt == "9:16" else 18, "size": 24,
                                       "color": "gray", "font": "regular", "bold": False, "maxw": 900, "dur": 0.3,
                                       **note}, K, rng, base_dir))
                    elems[-1].is_title = True
            for el in se.get("draw", []):
                e = Elem(el, K, rng, base_dir)
                x0, y0, x1, y1 = e.bbox_units()
                if x0 < -2 or x1 > 1002 or y0 < -2 or y1 > Hu + 2:
                    warns.append(f"{se['id']}: '{el.get('type')}' {el.get('name', el.get('text', ''))!s:.20} ra ngoài khung")
                elif y1 > lay["bottom"] + 15:
                    warns.append(f"{se['id']}: '{el.get('type')}' {el.get('name', el.get('text', ''))!s:.20} "
                                 f"đè vùng phụ đề (đáy y={y1:.0f} > {lay['bottom']})")
                elif y0 < lay["top"] - 40 and not el.get("allow_top"):
                    warns.append(f"{se['id']}: '{el.get('type')}' {el.get('name', el.get('text', ''))!s:.20} "
                                 f"đè vùng tiêu đề (đỉnh y={y0:.0f} < {lay['top']})")
                bb = (x0, y0, x1, y1)
                if el.get("type") != "dots" and not el.get("overlap"):
                    for el2, bb2 in placed:
                        if "text" not in (el.get("type"), el2.get("type")):
                            continue
                        ix = min(bb[2], bb2[2]) - max(bb[0], bb2[0]); iy = min(bb[3], bb2[3]) - max(bb[1], bb2[1])
                        small = min((bb[2] - bb[0]) * (bb[3] - bb[1]), (bb2[2] - bb2[0]) * (bb2[3] - bb2[1]))
                        if ix > 0 and iy > 0 and ix * iy > 0.12 * small:
                            warns.append(f"{se['id']}: '{el.get('text', el.get('name', el.get('type')))!s:.20}' "
                                         f"chồng lên '{el2.get('text', el2.get('name', el2.get('type')))!s:.20}'")
                    placed.append((el, bb))
                elems.append(e)
            t0 = 0.12; avail = max(0.3, D * 0.85 - t0); nat = sum(e.cost for e in elems)
            scale = min(1.25, avail / nat) if nat else 1.0
            if scale < 0.5:
                warns.append(f"{se['id']}: vẽ quá nhiều cho câu ngắn (phải vẽ nhanh x{1 / scale:.1f}), nên chia bớt")
            t = t0
            for e in elems:
                dur = e.cost * (1.0 if getattr(e, "is_title", False) else scale)
                e.ts, e.te = t, t + dur; t += dur
            out.append({"scene": sc, "se": se, "first": k == 0, "D": D, "elems": elems,
                        "clear": bool(se.get("clear")) and k > 0})
    return out, warns


def render(spec, base_dir, out_dir=None, preview=None):
    W, H = FORMATS[spec["format"]]
    sents, warns = plan(spec, base_dir, W, H)
    for w in warns:
        print("  [!] " + w)
    cv = Canvas(W, H); scene_finals = {}; title_snap = None
    proc = None
    if not preview:
        os.makedirs(out_dir, exist_ok=True)
        vid = os.path.join(out_dir, "video_khong_tieng.mp4")
        proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                                 f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                                 "-crf", "18", "-pix_fmt", "yuv420p", "-g", str(FPS * 2), vid + ".part.mp4"],
                                stdin=subprocess.PIPE)
        # luồng ghi riêng: Python vẽ khung sau trong lúc ffmpeg đang nhận/nén khung trước
        q = queue.Queue(maxsize=8); werr = []

        def writer():
            while (b := q.get()) is not None:
                if not werr:
                    try:
                        proc.stdin.write(b)
                    except OSError as ex:
                        werr.append(ex)
            try:
                proc.stdin.close()
            except OSError:
                pass
        wt = threading.Thread(target=writer, daemon=True); wt.start()
    frame_no = 0; t_start = time.time(); total_frames = sum(int(round(s["D"] * FPS)) for s in sents)
    for i, s in enumerate(sents):
        if s["first"]:
            cv.clear(); title_snap = None
        elif s["clear"]:
            k = sum(1 for key in scene_finals if key.startswith(s["scene"]["id"] + "."))
            scene_finals[f"{s['scene']['id']}.{k + 1}"] = cv.still()  # chụp trước khi xóa, để xem trước
            cv.clear(title_snap)
        n = int(round(s["D"] * FPS))
        s["se"]["v_start"] = round(frame_no / FPS, 3)
        if preview:
            cv.tg = frame_no / FPS
            for e in s["elems"]:
                while not e.done:
                    cv.advance(e, 1e9)
        else:
            for f in range(n):
                t = (f + 1) / FPS; pen = None; fades = []; cv.tg = (frame_no + f + 1) / FPS
                for e in s["elems"]:
                    p, fd = cv.advance(e, t)
                    pen = p or pen
                    if fd:
                        fades.append(fd)
                q.put(cv.frame(pen, fades))
                if (frame_no + f) % 150 == 0:
                    k = int(28 * (frame_no + f) / total_frames)
                    print(f"\r  Vẽ hình    [{'#' * k}{'.' * (28 - k)}] {(frame_no + f) / FPS:5.0f}s/"
                          f"{total_frames / FPS:.0f}s", end="", flush=True)
            for e in s["elems"]:
                while not e.done:
                    cv.advance(e, 1e9)
        if s["first"]:  # nền chỉ có tiêu đề, dùng khi một câu có "clear": true
            tmp = Canvas(W, H)
            for e in s["elems"][:2]:
                if getattr(e, "is_title", False):
                    tmp.paste_layer(e.layer, e.ox, e.oy)
            title_snap = tmp.snapshot()
        frame_no += n
        s["se"]["v_end"] = round(frame_no / FPS, 3)
        scene_finals[s["scene"]["id"]] = cv.still()
    if proc:
        q.put(None); wt.join()
        if proc.wait() != 0 or werr:
            raise Loi("FFmpeg lỗi khi xuất video vẽ.")
        os.replace(vid + ".part.mp4", vid)
        print(f"\r  Vẽ hình    [{'#' * 28}] {frame_no / FPS:.0f}s, mất {time.time() - t_start:.0f} giây")
    return scene_finals, warns


def contact_sheet(finals, path, W, H):
    tw = 300; th = int(tw * H / W); cols = 5 if W < H else 3
    if W > H:
        tw = 480; th = int(tw * H / W)
    ims = list(finals.items()); rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + 12) + 12, rows * (th + 46) + 12), (60, 60, 60))
    d = ImageDraw.Draw(sheet); f = font("bold", 22)
    for i, (sid, im) in enumerate(ims):
        x = 12 + (i % cols) * (tw + 12); y = 12 + (i // cols) * (th + 46)
        sheet.paste(im.resize((tw, th), Image.LANCZOS), (x, y + 34)); d.text((x, y + 4), sid, font=f, fill="white")
    sheet.save(path)


# màu nền thumbnail: (tia tối, tia sáng), sắc độ (hue) để chọn màu tương phản với hình chính
THUMB_THEMES = {
    "red": ("#7d1020", "#a8182c", 355), "orange": ("#8f3c08", "#c2560e", 25), "green": ("#0f5428", "#18773a", 140),
    "teal": ("#08514f", "#0e7472", 180), "blue": ("#0f2f78", "#1747a6", 220), "purple": ("#341870", "#4f28a0", 268),
}
THUMB_BADGE = {"vi": "BẠN CÓ BIẾT?", "en": "DID YOU KNOW?"}


def _content_mask(crop, cbg):
    """Mặt nạ phần có nét vẽ (khác nền giấy)."""
    diff = np.abs(np.asarray(crop, dtype=np.int16) - np.asarray(cbg, dtype=np.int16)).sum(2)
    return Image.fromarray(np.clip((diff - 12) * 6, 0, 255).astype(np.uint8), "L")


def _grow(mask, r):
    """Nới rộng mặt nạ r px, bo tròn mép (nhanh hơn MaxFilter cỡ lớn)."""
    if r <= 0:
        return mask
    m = mask.filter(ImageFilter.GaussianBlur(r * 0.6))
    return m.point(lambda v: 255 if v > 6 else 0).filter(ImageFilter.GaussianBlur(1.2))


def _sticker(img, mask, fill_r, border, shadow=(10, 14)):
    """Hình cắt kiểu sticker: lấp kín khe hở (fill_r), viền trắng dày `border`, bóng đổ. Trả về RGBA."""
    pad = fill_r + border + 40
    W0, H0 = img.size
    big = Image.new("RGB", (W0 + 2 * pad, H0 + 2 * pad), "white"); big.paste(img, (pad, pad))
    m = Image.new("L", big.size, 0); m.paste(mask, (pad, pad))
    body = _grow(m, fill_r); ring = _grow(body, border)
    sh = Image.new("RGBA", big.size, (0, 0, 0, 0))
    sh.putalpha(ring.point(lambda v: v * 0.55).filter(ImageFilter.GaussianBlur(9)))
    canvas = Image.new("RGBA", (big.width + abs(shadow[0]), big.height + abs(shadow[1])), (0, 0, 0, 0))
    canvas.alpha_composite(sh, shadow)
    white = Image.new("RGBA", big.size, (255, 255, 255, 255)); white.putalpha(ring)
    canvas.alpha_composite(white, (0, 0))
    pic = big.convert("RGBA"); pic.putalpha(body)
    canvas.alpha_composite(pic, (0, 0))
    bb = canvas.getbbox()
    return canvas.crop(bb) if bb else canvas


def _pick_theme(crop, mask, want=None):
    if want in THUMB_THEMES:
        return THUMB_THEMES[want]
    a = np.asarray(crop.convert("HSV"), dtype=np.float32)
    sel = (np.asarray(mask) > 128) & (a[..., 1] > 90) & (a[..., 2] > 60)
    if sel.sum() < 50:
        return THUMB_THEMES["blue"]
    h = a[..., 0][sel] / 255 * 2 * math.pi
    hue = (math.degrees(math.atan2(np.sin(h).mean(), np.cos(h).mean())) % 360 + 180) % 360  # màu đối
    return min(THUMB_THEMES.values(), key=lambda t: min(abs(t[2] - hue), 360 - abs(t[2] - hue)))


def _sunburst(TW, TH, cx, cy, dark, light, n=18):
    im = Image.new("RGB", (TW, TH), col(dark)); d = ImageDraw.Draw(im); R = 2.2 * max(TW, TH)
    for i in range(n):
        a0 = 2 * math.pi * i / n; a1 = a0 + math.pi / n
        d.polygon([(cx, cy), (cx + R * math.cos(a0), cy + R * math.sin(a0)),
                   (cx + R * math.cos(a1), cy + R * math.sin(a1))], fill=col(light))
    yy, xx = np.mgrid[0:TH, 0:TW].astype(np.float32)
    r = np.hypot((xx - cx) / TW, (yy - cy) / TH)
    glow = np.clip(1 - r * 1.6, 0, 1)[..., None] * 70 - np.clip(r - 0.45, 0, 1)[..., None] * 90  # sáng giữa, tối mép
    return Image.fromarray(np.clip(np.asarray(im, np.float32) + glow, 0, 255).astype(np.uint8), "RGB")


def _star4(d, cx, cy, r, fill="#ffd400"):
    pts = []
    for i in range(8):
        a = math.pi / 4 * i - math.pi / 2; rr = r if i % 2 == 0 else r * 0.28
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=col(fill), outline=(20, 20, 20), width=max(3, int(r * 0.09)))


def _thick_arrow(im, p0, p1, bend, color="#e8202f", w=22):
    """Mũi tên cong dày, viền trắng (vẽ lên ảnh RGBA)."""
    (x0, y0), (x1, y1) = p0, p1
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2; nx, ny = -(y1 - y0), x1 - x0; L = math.hypot(nx, ny) or 1
    cx, cy = mx + nx / L * bend, my + ny / L * bend
    ts = np.linspace(0, 0.84, 40)
    pts = [((1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x1, (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y1)
           for t in ts]
    tx, ty = x1 - pts[-1][0], y1 - pts[-1][1]; tl = math.hypot(tx, ty) or 1; tx, ty = tx / tl, ty / tl
    hl = w * 2.6
    head = [(x1, y1), (x1 - tx * hl - ty * hl * 0.7, y1 - ty * hl + tx * hl * 0.7),
            (x1 - tx * hl + ty * hl * 0.7, y1 - ty * hl - tx * hl * 0.7)]
    d = ImageDraw.Draw(im)
    for c, ww, extra in (("white", w + 14, 7), (color, w, 0)):
        d.line(pts, fill=col(c), width=ww, joint="curve")
        for q in (pts[0],):
            d.ellipse([q[0] - ww / 2, q[1] - ww / 2, q[0] + ww / 2, q[1] + ww / 2], fill=col(c))
        hc = (sum(p[0] for p in head) / 3, sum(p[1] for p in head) / 3)
        hh = [(hc[0] + (p[0] - hc[0]) * (1 + extra / 40), hc[1] + (p[1] - hc[1]) * (1 + extra / 40)) for p in head]
        d.polygon(hh, fill=col(c))


def _badge(text, size, bg="#e8202f", fg="white", rot=-5):
    f = font("bold", size); tmp = ImageDraw.Draw(Image.new("L", (1, 1)))
    bb = tmp.textbbox((0, 0), text, font=f); tw, th = bb[2] - bb[0], bb[3] - bb[1]
    px, py = int(size * 0.55), int(size * 0.35)
    im = Image.new("RGBA", (tw + 2 * px + 20, th + 2 * py + 20), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([4, 4, im.width - 4, im.height - 4], radius=int(size * 0.4), fill=(255, 255, 255))
    d.rounded_rectangle([10, 10, im.width - 10, im.height - 10], radius=int(size * 0.35), fill=col(bg))
    d.text((im.width / 2, im.height / 2), text, font=f, fill=col(fg), anchor="mm")
    return im.rotate(rot, resample=Image.BICUBIC, expand=True)


def _icon_cutout(spec, name, color=None, flip=False):
    """Vẽ một icon có sẵn (vd person_wow) ra ảnh RGBA nền trong suốt."""
    mini = {**{k: spec[k] for k in ("format", "language", "voice", "rate")},
            "scenes": [{"id": "t", "sentences": [{"id": "t_01", "text": "a", "draw": [
                {"type": "icon", "name": name, "c": [500, 700], "size": 420, "dur": 0.3,
                 **({"color": color} if color else {}), **({"flip": True} if flip else {})}]}]}]}
    W, H = FORMATS[spec["format"]]
    im = render(mini, ".", preview=True)[0]["t"]
    m = _content_mask(im, paper_bg(W, H)[1]); bb = m.getbbox()
    if not bb:
        return None
    return im.crop(bb), m.crop(bb)


def _balanced(d, words, f, n):
    """Chia words thành n dòng sao cho dòng dài nhất ngắn nhất (dòng cuối không quá cụt)."""
    from itertools import combinations
    best = None
    for cuts in combinations(range(1, len(words)), n - 1):
        idx = (0, *cuts, len(words)); ls = [" ".join(words[a:b]) for a, b in zip(idx, idx[1:])]
        ws = [d.textlength(x, font=f) for x in ls]
        score = max(ws) + (0.25 * (max(ws) - ws[-1]) if n > 1 else 0)
        if best is None or score < best[0]:
            best = (score, ls, max(ws))
    return best[1], best[2]


def _fit_text(d, text, kind, size, maxw, maxh, smin=40):
    best = _fit_words(d, text, kind, size, maxw, maxh, smin)
    # có dấu câu giữa câu -> ưu tiên mỗi vế một dòng nếu chữ không nhỏ đi quá 28%
    parts = [x.strip() for x in re.split(r"(?<=[,.;:!?])\s+", text) if x.strip()]
    if 1 < len(parts) <= 4:
        sz = size
        while sz >= max(smin, best[0].size * 0.72):
            f = font(kind, sz); lh = int(sz * 1.12)
            if lh * len(parts) <= maxh and max(d.textlength(x, font=f) for x in parts) <= maxw:
                return f, parts, lh
            sz -= 4
    return best


def _fit_words(d, text, kind, size, maxw, maxh, smin=40):
    words = text.split()
    while size > smin:
        f = font(kind, size); lh = int(size * 1.12)
        for n in range(1, min(len(words), 5) + 1):
            if lh * n > maxh:
                break
            ls, wmax = _balanced(d, words, f, n)
            if wmax <= maxw:
                return f, ls, lh
        size -= 4
    f = font(kind, smin); return f, wrap_text(text, f, maxw).split("\n"), int(smin * 1.12)


def make_thumbnail(spec, finals, path, W, H):
    """Thumbnail sinh động: nền tia sáng màu tương phản, hình chính cắt kiểu sticker (viền trắng, bóng đổ, hơi nghiêng),
    chữ to viền đen (dòng cuối vàng), dải "BẠN CÓ BIẾT?", nhân vật phản ứng, mũi tên đỏ, tia lấp lánh.
    9:16 -> 1080x1920 (chữ trên, hình giữa, chừa đáy cho nút bấm Shorts/TikTok); 16:9 -> 1280x720 (chữ trái, hình phải).
    Tùy chọn trong ve.json "thumbnail": text, scene, crop, badge ("" = tắt), color (red/orange/green/teal/blue/purple),
    react (tên icon nhân vật, "" = tắt; mặc định person_wow), arrow (false = tắt)."""
    vertical = spec["format"] == "9:16"
    TW, TH = (1080, 1920) if vertical else (1280, 720)
    th = spec.get("thumbnail", {}) if isinstance(spec.get("thumbnail"), dict) else {}
    text = (th.get("text") or spec.get("title") or spec["scenes"][0].get("title", "")).upper()
    sid = th.get("scene") or spec["scenes"][0]["id"]
    src = finals.get(sid) or next(iter(finals.values()))
    lay = LAYOUT[spec["format"]]; k = W / 1000
    paper_src = paper_bg(W, H)[1]
    if th.get("crop"):  # vùng chọn tay, theo đơn vị [x0, y0, x1, y1]
        cbox = tuple(int(v * k) for v in th["crop"])
        crop, cbg = src.crop(cbox), paper_src.crop(cbox)
    else:
        box = (0, int((lay["top"] - 20) * k), W, int(lay["bottom"] * k))
        crop = src.crop(box); cbg = paper_src.crop(box)
        bb = _content_mask(crop, cbg).getbbox()
        if bb:  # cắt sát phần có nét vẽ để hình to, rõ
            m = int(12 * W / 1080)
            bb = (max(0, bb[0] - m), max(0, bb[1] - m), min(crop.width, bb[2] + m), min(crop.height, bb[3] + m))
            crop, cbg = crop.crop(bb), cbg.crop(bb)
    mask = _content_mask(crop, cbg)
    dark, light, _ = _pick_theme(crop, mask, th.get("color"))

    if vertical:
        badge_c, text_box, pic_box = (TW // 2, 215), (60, 300, TW - 60, 800), (45, 850, TW - 45, 1600)
    else:
        badge_c, text_box, pic_box = (300, 70), (40, 140, 610, 690), (640, 40, TW - 30, TH - 30)
    bw, bh = pic_box[2] - pic_box[0], pic_box[3] - pic_box[1]
    # hình chính: sticker, phóng to vừa ô, nghiêng nhẹ
    sc = min(bw / crop.width, bh / crop.height) * 0.93
    pc = crop.resize((max(1, int(crop.width * sc)), max(1, int(crop.height * sc))), Image.LANCZOS)
    pm = mask.resize(pc.size, Image.BILINEAR)
    stk = _sticker(pc, pm, fill_r=int(22 * TW / 1080), border=int(16 * TW / 1080))
    stk = stk.rotate(th.get("tilt", -2.5), resample=Image.BICUBIC, expand=True)
    sc2 = min(1.0, bw / stk.width, bh / stk.height); stk = stk.resize((int(stk.width * sc2), int(stk.height * sc2)), Image.LANCZOS)
    px = pic_box[0] + (bw - stk.width) // 2; py = pic_box[1] + (bh - stk.height) // 2
    cx, cy = px + stk.width / 2, py + stk.height / 2

    im = _sunburst(TW, TH, cx, cy, dark, light).convert("RGBA")
    im.alpha_composite(stk, (px, py))
    d = ImageDraw.Draw(im)
    S = TW / 1080
    # tia lấp lánh quanh hình
    for fx, fy, r in ((0.06, 0.08, 46), (0.95, 0.15, 34), (0.92, 0.9, 50), (0.1, 0.7, 30)):
        _star4(d, px + stk.width * fx, py + stk.height * fy, r * S)
    # nhân vật phản ứng ở góc dưới hình
    react = th.get("react", "person_wow")
    if react:
        try:
            cut = _icon_cutout(spec, react, th.get("react_color"))
        except Loi:
            cut = None
        if cut:
            ci, cm = cut; hh = int((300 if vertical else 230) * S); s3 = hh / ci.height
            ci = ci.resize((int(ci.width * s3), hh), Image.LANCZOS); cm = cm.resize(ci.size, Image.BILINEAR)
            rs = _sticker(ci, cm, fill_r=int(14 * S), border=int(12 * S), shadow=(6, 8))
            if vertical:
                rx, ry = int(40 * S), int(min(TH - 300 * S, py + stk.height - rs.height * 0.55))
            else:
                rx, ry = int(text_box[0]), int(TH - rs.height - 10)
            im.alpha_composite(rs, (rx, ry)); d = ImageDraw.Draw(im)
    # chữ: trắng viền đen, dòng cuối vàng; bóng đổ cứng cho nổi
    tw_, th_ = text_box[2] - text_box[0], text_box[3] - text_box[1]
    reserve = 0 if vertical else 0
    f, lines, lh = _fit_text(d, text, "bold", 156 if vertical else 104, tw_, th_ - reserve)
    sw = max(6, int(f.size * 0.09))
    y = text_box[1] + (th_ - lh * len(lines)) // 2 + lh // 2
    last_y = y
    for li, line in enumerate(lines):
        x = TW / 2 if vertical else text_box[0] + d.textlength(line, font=f) / 2
        fill = col("#ffd400") if li == len(lines) - 1 else (255, 255, 255)
        d.text((x + sw * 0.9, y + sw * 1.1), line, font=f, fill=(0, 0, 0), anchor="mm", stroke_width=sw, stroke_fill=(0, 0, 0))
        d.text((x, y), line, font=f, fill=fill, anchor="mm", stroke_width=sw, stroke_fill=(15, 15, 15))
        last_y = y; y += lh
    # dải nhãn trên cùng
    badge = th.get("badge", THUMB_BADGE.get(spec["language"], ""))
    if badge:
        bg = "#ffd400" if dark == THUMB_THEMES["red"][0] else "#e8202f"
        b = _badge(badge.upper(), int((64 if vertical else 40) * S), bg=bg, fg="black" if bg == "#ffd400" else "white")
        bx = int(badge_c[0] - b.width / 2) if vertical else int(text_box[0])
        im.alpha_composite(b, (max(0, bx), int(badge_c[1] - b.height / 2)))
    # mũi tên đỏ từ chữ chỉ vào hình
    if th.get("arrow", True):
        if vertical:
            _thick_arrow(im, (TW - 150 * S, last_y + lh * 0.45), (px + stk.width * 0.78, py + stk.height * 0.2), -70 * S,
                         w=int(20 * S))
        else:
            _thick_arrow(im, (text_box[2] - 60, last_y + lh * 0.5), (px + stk.width * 0.15, py + stk.height * 0.6), 50,
                         w=14)
    im.convert("RGB").save(path)


def write_package(spec, out_dir, W, H):
    scenes, t = [], 0.0
    for sc in spec["scenes"]:
        ss = sc["sentences"]
        scenes.append({"id": sc["id"], "title": sc.get("title", ""), "start": ss[0]["v_start"],
                       "end": ss[-1]["v_end"], "draw_end": ss[-1]["v_end"],
                       "sentences": [{"id": se["id"], "text": se["text"], "v_start": se["v_start"],
                                      "v_end": se["v_end"], **({"giong": se["giong"]} if se.get("giong") else {})}
                                     for se in ss]})
    meta = {"version": 2, "sync": "sentence", "language": spec["language"], "title": spec.get("title", ""),
            "nguon": spec.get("nguon", ""),
            "voice": spec["voice"], "rate": spec["rate"], "cam_xuc": spec.get("cam_xuc", False),
            "fps": FPS, "width": W, "height": H, "video": "video_khong_tieng.mp4", "scenes": scenes}
    with open(os.path.join(out_dir, "kich_ban.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    lines = ["# Lời đọc. Có thể sửa chữ sau [mã câu]; giữ nguyên mã.", ""]
    for i, sc in enumerate(spec["scenes"], 1):
        lines.append(f"# Cảnh {i}: {sc.get('title', '')}")
        lines += [f"[{se['id']}] {se['text']}" for se in sc["sentences"]] + [""]
    with open(os.path.join(out_dir, "kich_ban.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return meta


def main():
    ap = argparse.ArgumentParser(description="Vẽ video kiểu vẽ tay từ ve.json")
    ap.add_argument("spec", help="file ve.json")
    ap.add_argument("--out", help="thư mục gói (mặc định file_yeu_cau/<ten>)")
    ap.add_argument("--xem-truoc", metavar="PNG", help="chỉ vẽ ảnh xem trước từng cảnh, không xuất video")
    ap.add_argument("--chi-thumbnail", action="store_true", help="chỉ tạo lại thumbnail.png trong thư mục gói")
    ap.add_argument("--xem-thu", action="store_true",
                    help="(bản 3) vẽ nhanh từng cảnh nửa độ phân giải, có giọng, ra trang xem_thu.html")
    ap.add_argument("--canh", help="(bản 3, với --xem-thu) chỉ vẽ các cảnh này, vd s02,s03")
    ap.add_argument("--khong-giong", action="store_true",
                    help="(bản 3) không tạo giọng trước, vẽ theo thời lượng ước tính như bản 2")
    a = ap.parse_args()
    spec_path = os.path.abspath(a.spec); base = os.path.dirname(spec_path)
    spec = load_spec(spec_path); W, H = FORMATS[spec["format"]]
    if spec.get("version") == 4 or str(spec.get("kieu", "")).lower() in ("truyen", "truyện", "story"):
        import truyen  # bản 4: video truyện tranh động (không có bút vẽ), xem TRUYEN.md
        return truyen.main_v4(a, spec, spec_path)
    if spec.get("version") == 3:  # bản 3: giọng trước, hình sau, tay, nhân vật, máy quay, chuyển cảnh
        import ve3
        return ve3.main_v3(a, spec, spec_path)
    if a.xem_truoc:
        finals, warns = render(spec, base, preview=True)
        contact_sheet(finals, a.xem_truoc, W, H)
        print(f"Xem trước: {a.xem_truoc}  ({len(warns)} cảnh báo)")
        return
    ten = ten_goi(spec, spec_path)
    if a.chi_thumbnail:
        out = os.path.abspath(a.out) if a.out else os.path.dirname(spec_path)
        finals, _ = render(spec, base, preview=True)
        make_thumbnail(spec, finals, os.path.join(out, "thumbnail.png"), W, H)
        print(f"Đã tạo lại {os.path.join(out, 'thumbnail.png')}")
        return
    if not spec.get("post"):
        print('  [!] ve.json chưa có mục "post" (tiêu đề, mô tả, hashtag): sẽ không có file đăng bài.')
    out = os.path.abspath(a.out) if a.out else os.path.join(ROOT, "file_yeu_cau", ten)
    print(f"Vẽ gói: {out}\n  {len(spec['scenes'])} cảnh, {sum(len(s['sentences']) for s in spec['scenes'])} câu, "
          f"khung {spec['format']}")
    finals, _ = render(spec, base, out_dir=out)
    meta = write_package(spec, out, W, H)
    make_thumbnail(spec, finals, os.path.join(out, "thumbnail.png"), W, H)
    contact_sheet(finals, os.path.join(out, "_xem_truoc.png"), W, H)
    if os.path.normpath(os.path.dirname(spec_path)) != os.path.normpath(out):
        with open(os.path.join(out, "ve.json"), "w", encoding="utf-8") as f:
            json.dump(json.load(open(spec_path, encoding="utf-8-sig")), f, ensure_ascii=False, indent=1)
    dur = meta["scenes"][-1]["end"]
    print(f"XONG gói {ten}: hình nháp {dur:.0f} giây (độ dài thật tính lại theo giọng khi ghép).")
    print(f"GOI={out}")


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    try:
        main()
    except Loi as e:
        print(f"\n[LỖI] {e}")
        sys.exit(1)
