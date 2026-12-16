#!/usr/bin/env python3
"""
VẼ VIDEO BẢN 3 (ve.json có "version": 3)
========================================
Gọi qua ve_video.py (tự chuyển sang đây khi ve.json là bản 3). Khác bản 2:
  - "Giọng trước, hình sau": tạo giọng Edge-TTS trước (có mốc từng từ), vẽ đúng theo độ dài giọng thật,
    nên ghep_giong.py không phải co giãn hình và hiệu ứng nhấn mạnh khớp đúng từ khóa (lệch <= 1 khung hình).
  - Nét có lực bút (dày giữa, mảnh hai đầu), tốc độ không đều, nhấc bút giữa các nét, nhiều kiểu bút.
  - Mặc định KHÔNG hiện bút ("tay": "tat", người dùng yêu cầu 08/12/2026). "tay": "but" = cây bút chì đi theo đầu nét; "tay": "tay" = bàn tay cầm bút.
  - Hình vẽ xong vẫn sống: bật nảy 105%, thở, chớp mắt, lắc lư; nhấn mạnh theo từ khóa; ký hiệu cảm xúc.
  - Nhân vật chibi giữ nguyên ngoại hình, đổi biểu cảm bằng cách vẽ lại mặt (nhan_vat.py).
  - Máy quay ảo zoom/pan theo vùng đang vẽ; 5 kiểu chuyển cảnh; 4 loại giấy.
  - Chữ viết tay Itim (đủ dấu tiếng Việt) hiện từng chữ, số đếm tăng dần.
  - Render song song theo từng khung (giữa hai lần xóa), mỗi khung một tiến trình.
Tài liệu: tool_ghep_giong/README.md
"""
import json, math, os, queue, re, shutil, subprocess, sys, threading, time, types
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

TOOL_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOL_DIR)
sys.path.insert(0, TOOL_DIR)
import ghep_giong as G  # noqa: E402
import nhan_vat as NV  # noqa: E402
import ve_video as V  # noqa: E402
from ghep_giong import Loi  # noqa: E402

SS, FPS = V.SS, V.FPS
POP = 0.35          # thời gian bật ra của phần tử "pop"
BOUNCE = 0.2        # bật nảy 105% -> 100% khi vẽ xong
LIFT = 0.08         # nhấc bút giữa hai nét (giây, tối đa)
GAP_EL = 0.06       # nghỉ giữa hai phần tử (tay lướt sang chỗ mới)
TR_SCENE, TR_CLEAR = 0.6, 0.5   # độ dài chuyển cảnh (giữa hai cảnh / khi xóa trong cảnh)

LAYOUT3 = {
    # vùng an toàn TikTok 9:16: 220px trên, 380px dưới, 140px phải -> đơn vị: trên 204, phải 870; phụ đề ở dưới
    "9:16": {"title_y": 262, "title_size": 64, "title_x": 455, "title_maxw": 790, "top": 330, "bottom": 1270,
             "left": 40, "right": 870, "safe_top": 204},
    "16:9": {"title_y": 58, "title_size": 40, "title_x": 500, "title_maxw": 900, "top": 100, "bottom": 405,
             "left": 30, "right": 970, "safe_top": 0},
}
SUB_MARGIN = {"9:16": 400}   # phụ đề cách đáy 400px (trên vùng 380px bị giao diện TikTok che)

PAPERS = {"giay_trang": "giấy kem trơn (mặc định)", "giay_ke": "giấy kẻ ô",
          "giay_cu": "giấy cũ ngả vàng (hồi tưởng)", "giay_toi": "bảng tối, phấn trắng (đoạn căng thẳng)"}
TRANS = {"lat_trang": "lật trang giấy (có bóng, cong mép)", "xoa_bang": "tay cầm giẻ xóa bảng",
         "giay_moi": "kéo tờ giấy mới đè lên", "zoom_xuyen": "zoom xuyên vào một chi tiết",
         "vo_giay": "vo tròn tờ giấy ném đi (hợp với 'nhưng mà...', 'sai rồi')", "cat": "cắt thẳng (không hiệu ứng)"}
TRANS_ORDER = ["giay_moi", "lat_trang", "xoa_bang", "zoom_xuyen", "vo_giay"]
TRANS_SFX = {"lat_trang": "lat_giay", "xoa_bang": "xoa", "giay_moi": "vut", "zoom_xuyen": "vut", "vo_giay": "vo_giay"}
EMPH = {"khoanh_tron": "vòng tròn quanh hình/chữ", "gach_chan": "gạch chân", "mui_ten": "mũi tên chỉ vào",
        "highlight": "tô bút highlight vàng", "cham_than": "dấu ! và tia sáng", "tia_sang": "tia sáng quanh hình"}
PENS = {"da": "bút dạ (mặc định)", "bi": "bút bi (nét mảnh)", "chi": "bút chì (có vân)",
        "highlight": "bút highlight bán trong suốt"}
FILLS = {"mau_nuoc": "loang kiểu màu nước (mặc định)", "gach": "gạch chéo", "quet": "quét ngang", "mo": "hiện mờ dần"}
CAMS = {"tu_dong": "tự zoom vào chi tiết nhỏ (mặc định)", "zoom_in": "zoom vào vùng câu này vẽ",
        "zoom_out": "lùi ra toàn cảnh", "pan": "lia ngang qua vùng câu này vẽ", "tinh": "đứng yên"}
_ALIAS = {
    "lat": "lat_trang", "page": "lat_trang", "flip": "lat_trang", "page_turn": "lat_trang",
    "xoa": "xoa_bang", "erase": "xoa_bang", "giay": "giay_moi", "slide": "giay_moi", "new_page": "giay_moi",
    "zoom": "zoom_xuyen", "zoom_through": "zoom_xuyen", "vo": "vo_giay", "crumple": "vo_giay", "cut": "cat",
    "circle": "khoanh_tron", "vong_tron": "khoanh_tron", "khoanh": "khoanh_tron", "underline": "gach_chan",
    "gach": "gach_chan", "arrow": "mui_ten", "to_vang": "highlight", "to_sang": "highlight", "!": "cham_than",
    "exclaim": "cham_than", "sparkle": "tia_sang", "lap_lanh": "tia_sang",
    "zoomin": "zoom_in", "zoom_vao": "zoom_in", "zoomout": "zoom_out", "lui_ra": "zoom_out", "toan_canh": "zoom_out",
    "lia": "pan", "static": "tinh", "auto": "tu_dong",
    "grid": "giay_ke", "old": "giay_cu", "dark": "giay_toi", "bang_den": "giay_toi", "trang": "giay_trang",
}
BUT_HOI = ("nhưng", "sai", "không phải", "thật ra", "but ", "wrong", "actually", "however")
PEN_W = {"da": 1.0, "bi": 0.6, "chi": 0.65, "highlight": 1.0}
PEN_TAPER = {"da": 0.55, "bi": 0.35, "chi": 0.45, "highlight": 1.0}
ANIM_OF_ICON = {"sun": "pulse", "heart": "pulse", "planet": "float", "earth": "float", "moon": "float",
                "cloud": "float", "rocket": "float", "plane": "float", "satellite": "float", "comet": "float",
                "tree": "sway", "palm": "sway", "tower": "sway", "person": "sway", "gear": "spin", "galaxy": "spin",
                "atom": "spin", "snowflake": "spin", "lightning": "shake", "boom": "shake", "warning": "shake",
                "star": "blink", "sparkle": "blink", "bulb": "pulse", "fire": "pulse", "drop": "float"}
ACCENT_SKIP = {"black", "gray", "lightgray", "white", "muc", "navy", None, ""}

ITIM = os.path.join(TOOL_DIR, "fonts", "Itim-Regular.ttf")
_ORIG_COL = V.col
REMAP = {}
DARK_MAP = {"#222222": "#f3efe4", "#000000": "#f3efe4", "#1d3a8a": "#bcd3ff", "#1f3a68": "#a9c2f2",
            "#8a8a8a": "#cfcfcf", "#8b5a2b": "#e0b88c", "#2b2b2b": "#f3efe4"}
DARK_MAP = {tuple(int(k[i:i + 2], 16) for i in (1, 3, 5)): tuple(int(v[i:i + 2], 16) for i in (1, 3, 5))
            for k, v in DARK_MAP.items()}


def col3(c, default="black"):
    r = _ORIG_COL(c, default)
    return REMAP.get(r, r)


_SETUP = False


def setup():
    """Bảng màu bản 3 + màu phấn cho giấy tối. Chỉ đổi trong tiến trình đang vẽ bản 3."""
    global _SETUP
    if _SETUP:
        return
    V.PALETTE.update({"muc": "#1d3a8a", "orange": "#f08c2b", "red": "#e03b3b", "vang": "#ffe066",
                      "highlight": "#ffe066"})
    V.col = col3
    if not os.path.exists(ITIM):
        raise Loi(f"Thiếu font viết tay {ITIM}. Tải Itim-Regular.ttf (Google Fonts, giấy phép OFL) vào thư mục fonts.")
    _SETUP = True


def chuan(s, table, default=None):
    k = NV.khong_dau(s)
    k = _ALIAS.get(k, k)
    return k if k in table else default


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def norm_w(w):
    return re.sub(r"[^\w]", "", str(w).lower())


_itim = {}


def itim(px):
    px = max(6, int(px))
    if px not in _itim:
        _itim[px] = ImageFont.truetype(ITIM, px)
    return _itim[px]


# ---------------------------------------------------------------- giấy
_papers = {}


def paper(kind, W, H):
    key = (kind, W, H)
    if key in _papers:
        return _papers[key]
    g = np.random.default_rng(11)
    base = {"giay_trang": (251, 247, 238), "giay_ke": (250, 248, 242), "giay_cu": (238, 224, 188),
            "giay_toi": (38, 50, 48)}.get(kind, (251, 247, 238))
    low = Image.fromarray(g.normal(0, 1, (H // 90 + 2, W // 90 + 2)).astype(np.float32), "F")
    low = np.asarray(low.resize((W, H), Image.BICUBIC))
    grain = g.normal(0, 1.0, (H, W)).astype(np.float32)
    yy = np.linspace(-1, 1, H, dtype=np.float32)[:, None]; xx = np.linspace(-1, 1, W, dtype=np.float32)[None]
    vig = (xx ** 2 * 0.6 + yy ** 2 * 0.4)
    if kind == "giay_cu":
        off = low * 5 + grain * 2.2 - vig * 22
    elif kind == "giay_toi":
        off = low * 4.5 + grain * 2.6 - vig * 14
    else:
        off = low * 1.6 + grain * 1.3 - vig * 5
    a = np.clip(np.array(base, np.float32)[None, None] + off[..., None] * np.array([1, 1, 1.12], np.float32), 0, 255)
    im = Image.fromarray(a.astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    if kind == "giay_ke":
        step = 46 * W / 1080
        for i in range(1, int(W / step) + 1):
            d.line([(i * step, 0), (i * step, H)], fill=(212, 224, 240), width=max(1, int(W / 720)))
        for j in range(1, int(H / step) + 1):
            d.line([(0, j * step), (W, j * step)], fill=(212, 224, 240), width=max(1, int(W / 720)))
    if kind == "giay_cu":  # vết ố
        for _ in range(7):
            x, y, r = g.uniform(0, W), g.uniform(0, H), g.uniform(40, 160) * W / 1080
            st = Image.new("L", (W, H), 0); ImageDraw.Draw(st).ellipse([x - r, y - r, x + r, y + r], fill=int(g.uniform(14, 30)))
            st = st.filter(ImageFilter.GaussianBlur(r * 0.5))
            im = Image.composite(Image.new("RGB", (W, H), (150, 110, 60)), im, st)
    if kind == "giay_toi":  # bụi phấn
        dust = Image.fromarray(np.clip(g.normal(0, 1, (H // 6, W // 6)) * 30 + 10, 0, 255).astype(np.uint8), "L")
        dust = dust.resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.25))
        im = Image.composite(Image.new("RGB", (W, H), (200, 210, 205)), im, dust)
    p1 = im
    p2 = im.resize((W * SS, H * SS), Image.BICUBIC)
    _papers[key] = (p2, p1)
    return _papers[key]


# ---------------------------------------------------------------- nét bút có lực
class Shape:
    __slots__ = ("P", "cum", "wp", "tcum", "T", "L", "color", "fill", "shade", "hatch", "t0", "t1", "dl", "closed",
                 "w")

    def __init__(self, s, K, pen, rng):
        P = np.asarray(s["pts"], float)
        if len(P) == 1:
            P = np.vstack([P, P + 0.01])
        seg = np.hypot(*np.diff(P, axis=0).T)
        self.P = P; self.cum = np.concatenate([[0], np.cumsum(seg)]); self.L = float(self.cum[-1])
        base = max(1.0, s["w"] * K * PEN_W.get(pen, 1.0))
        if self.L < 0.5:
            self.wp = np.full(len(P), base)
            self.tcum = np.array([0.0, 4.0 * K] + [4.0 * K] * (len(P) - 2))
        else:
            lo = PEN_TAPER.get(pen, 0.55)
            tl = max(1.0, min(self.L * 0.3, 26 * K))
            f = np.clip(np.minimum(self.cum / tl, (self.L - self.cum) / tl), 0, 1)
            ph = rng.uniform(0, 6.28)
            self.wp = base * (lo + (1 - lo) * np.sqrt(f)) * (1 + (0.07 if pen != "highlight" else 0) *
                                                             np.sin(self.cum / (31 * K) + ph))
            if pen == "highlight":
                self.wp = np.full(len(P), base)
            wt = seg.copy()
            if len(P) > 2:  # chậm ở góc cua, nhanh ở đoạn thẳng
                ang = np.arctan2(np.diff(P[:, 1]), np.diff(P[:, 0]))
                turn = np.abs((np.diff(ang) + np.pi) % (2 * np.pi) - np.pi)
                wt[1:] *= 1 + 1.7 * np.clip(turn / 0.5, 0, 1)
            self.tcum = np.concatenate([[0], np.cumsum(wt)])
        self.T = float(self.tcum[-1]) or 1.0
        self.color = s["color"]; self.fill = s.get("fill"); self.shade = s.get("shade"); self.hatch = s.get("hatch")
        self.closed = s.get("closed", False); self.w = s["w"]
        self.t0 = self.t1 = 0.0; self.dl = 0.0

    def point(self, l):
        return np.array([np.interp(l, self.cum, self.P[:, 0]), np.interp(l, self.cum, self.P[:, 1])])

    def length_at(self, T):
        if T <= self.t0:
            return 0.0
        if T >= self.t1:
            return self.L
        return float(np.interp((T - self.t0) / max(1e-6, self.t1 - self.t0) * self.T, self.tcum, self.cum))


def draw_range(d, s, l0, l1, ox, oy, color=None):
    """Vẽ đoạn nét từ độ dài l0 tới l1 với bề dày thay đổi."""
    c = color if color is not None else s.color + (255,)
    if s.L < 0.5:
        x, y = s.P[0] - (ox, oy); r = s.wp[0] / 2
        d.ellipse([x - r, y - r, x + r, y + r], fill=c); return
    i0 = int(np.searchsorted(s.cum, l0, "right")); i1 = int(np.searchsorted(s.cum, l1, "left"))
    pts = [s.point(l0)] + [s.P[i] for i in range(i0, i1)] + [s.point(l1)]
    ws = [float(np.interp(l0, s.cum, s.wp))] + [float(s.wp[i]) for i in range(i0, i1)] + \
         [float(np.interp(l1, s.cum, s.wp))]
    prev = None
    for p, w in zip(pts, ws):
        x, y = p[0] - ox, p[1] - oy; r = w / 2
        if prev is not None:
            d.line([prev, (x, y)], fill=c, width=max(1, int(round(w))))
        d.ellipse([x - r, y - r, x + r, y + r], fill=c)
        prev = (x, y)


class Strokes:
    """Một bộ nét: lịch vẽ từng nét (có nhấc bút), vẽ dần, vị trí đầu bút, dựng lớp hoàn chỉnh (tô màu)."""

    def __init__(self, shapes, K, pen="da", rng=None):
        rng = rng if rng is not None else np.random.default_rng(1)
        self.sh = [Shape(s, K, pen, rng) for s in shapes]; self.K = K; self.pen = pen
        self.has_fill = any(s.fill for s in self.sh)
        P = np.vstack([s.P for s in self.sh]); m = max(s.wp.max() for s in self.sh) + 6
        self.box = (P[:, 0].min() - m, P[:, 1].min() - m, P[:, 0].max() + m, P[:, 1].max() + m)
        self.units = sum(s.L for s in self.sh) / K

    def schedule(self, t0, t1):
        n = len(self.sh); tot = sum(s.T for s in self.sh) or 1.0
        lift = min(LIFT, 0.3 * (t1 - t0) / max(1, n - 1)) if n > 1 else 0.0
        dt = max(1e-3, (t1 - t0) - lift * (n - 1)); t = t0
        for s in self.sh:
            s.t0 = t; s.t1 = t + dt * s.T / tot; t = s.t1 + lift; s.dl = 0.0
        self.t0, self.t1 = t0, t1

    def draw_until(self, d, T, ox, oy):
        box = None
        for s in self.sh:
            if T < s.t0:
                break
            l = s.length_at(T)
            if l > s.dl or (s.dl == 0 and l >= s.L):
                draw_range(d, s, s.dl, l, ox, oy)
                pts = np.vstack([s.point(s.dl), s.point(l)]); m = s.wp.max()
                b = (pts[:, 0].min() - m, pts[:, 1].min() - m, pts[:, 0].max() + m, pts[:, 1].max() + m)
                box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
                s.dl = max(l, 1e-6)
        return box

    def pen_at(self, T):
        sh = self.sh
        if T <= sh[0].t0:
            return sh[0].P[0], sh[0].color
        for i, s in enumerate(sh):
            if s.t0 <= T < s.t1:
                return s.point(s.length_at(T)), s.color
            if i + 1 < len(sh) and s.t1 <= T < sh[i + 1].t0:  # nhấc bút: lướt sang nét sau
                k = ease((T - s.t1) / max(1e-6, sh[i + 1].t0 - s.t1))
                return s.P[-1] * (1 - k) + sh[i + 1].P[0] * k, s.color
        return sh[-1].P[-1], sh[-1].color

    def build_final(self, box, fill_style="mau_nuoc"):
        """Lớp hoàn chỉnh: tô màu (kiểu màu nước / gạch chéo) + bóng khối + viền có lực bút, đúng thứ tự trên dưới."""
        x0, y0 = int(box[0]) // 2 * 2, int(box[1]) // 2 * 2
        Wl, Hl = int(box[2]) - x0 + 4, int(box[3]) - y0 + 4
        Wl += Wl % 2; Hl += Hl % 2
        lay = Image.new("RGBA", (Wl, Hl), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        ink = Image.new("L", lay.size, 0); di = ImageDraw.Draw(ink)
        fm = Image.new("L", lay.size, 0); dfm = ImageDraw.Draw(fm)
        shades = []
        for s in self.sh:
            pts = s.P - (x0, y0)
            if s.fill and len(pts) > 2:
                poly = [tuple(p) for p in pts]
                d.polygon(poly, fill=s.fill + (255,)); di.polygon(poly, fill=0); dfm.polygon(poly, fill=255)
                hatch = s.hatch or fill_style == "gach"
                if s.shade or hatch:
                    shades.append((pts, {"shade": bool(s.shade), "hatch": hatch, "color": s.color}))
            draw_range(d, s, 0, s.L, x0, y0); draw_range(di, s, 0, s.L, x0, y0, color=255)
        if shades:
            V.shade_layer(lay, ink, shades, self.K)
        if self.has_fill and fill_style == "mau_nuoc":  # màu nước: sắc độ loang lổ nhẹ + mép đậm hơn
            arr = np.asarray(lay).astype(np.float32)
            f = (np.asarray(fm, np.float32) / 255) * (np.asarray(ink) == 0)
            g = np.random.default_rng(int(x0 * 7 + y0) % 9973)
            nz = Image.fromarray(g.normal(0, 1, (Hl // 90 + 2, Wl // 90 + 2)).astype(np.float32), "F")
            nz = np.asarray(nz.resize((Wl, Hl), Image.BICUBIC))
            rim = np.asarray(fm.filter(ImageFilter.GaussianBlur(max(2, 5 * self.K / 2.16))), np.float32) / 255
            rim = np.clip((1 - rim) * 2.2, 0, 1) * f
            k = 1 - (0.03 * nz * f + 0.09 * rim)
            arr[..., :3] *= k[..., None]
            lay = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
        return lay, x0, y0


def strokes_box_union(boxes):
    b = np.array(boxes, float)
    return b[:, 0].min(), b[:, 1].min(), b[:, 2].max(), b[:, 3].max()


# ---------------------------------------------------------------- phần tử
def shapes_from_parts(parts, c, scale, flip, rng, K, rot=0.0, default_w=6):
    """Danh sách phần tử con (tọa độ cục bộ) -> nét (px x2), giống cách dựng icon."""
    out = []; cr, sr = math.cos(math.radians(rot)), math.sin(math.radians(rot)); fx = -1 if flip else 1
    for part in parts:
        part = dict(part); part.setdefault("w", default_w)
        for s in V.shapes_of(part, rng):
            P = s["pts"] * scale; P[:, 0] *= fx
            P = np.stack([c[0] + P[:, 0] * cr - P[:, 1] * sr, c[1] + P[:, 0] * sr + P[:, 1] * cr], 1)
            if s["wob"] and len(P) > 1:
                P = V.wobble(P, rng, 0.9)
            s["pts"] = P * K
            if len(P) == 1:
                s["w"] = s["w"] * max(1.0, scale * 0.8)
            else:
                s["w"] = s["w"] * max(0.6, min(1.6, scale * 0.85)) if part.get("_scale_w") else s["w"]
            out.append(s)
    return out


def el_shapes(el, rng, K):
    out = []
    for s in V.shapes_of(el, rng):
        P = s["pts"]
        if s["wob"] and len(P) > 1:
            P = V.wobble(P, rng, 1.1)
        s["pts"] = P * K
        out.append(s)
    return out


class E3:
    """Một phần tử vẽ bản 3: vẽ trên lớp riêng, ghép mỗi khung hình; vẽ xong thì bật nảy rồi in xuống giấy
    (hoặc tiếp tục sống nếu có anim)."""
    uses_hand = True

    def __init__(self, el, ctx, rng):
        self.el = el; self.ctx = ctx; self.K = ctx.K; t = el.get("type")
        self.pop = bool(el.get("pop")); self.anim = el.get("anim") or None
        if self.anim and self.anim not in V.ANIMS and self.anim != "tho":
            raise Loi(f"anim '{self.anim}' không hợp lệ. Dùng: {', '.join(V.ANIMS)}, tho")
        self.bounce = el.get("nay", True); self.is_title = False; self.predrawn = False; self.hl = False
        self.state = 0; self.td = None; self.phase = float(rng.uniform(0, 6.28))
        self.lay2 = self.lay1 = self.final2 = self.final1 = None; self.tfill = None; self.remove_at = None
        self.fill_style = chuan(el.get("to"), FILLS, "mau_nuoc"); self._field = None; self.tag = el.get("_tag")
        self.pen = chuan(el.get("but"), PENS, "da")
        if self.pen == "highlight":
            self.hl = True
        if t == "text":
            self.kind = "count" if el.get("dem") else "text"
            self._init_text()
            n = len(str(el.get("text", "")).replace(" ", ""))
            self.cost = float(el.get("dur", min(1.5, 0.35 + 0.045 * n) if self.kind == "text" else 1.0))
            if self.kind == "count":
                self.uses_hand = False
        elif t == "image":
            self.kind = "image"; self.uses_hand = False
            im = V.Elem(el, self.K, rng, ctx.base_dir)
            self.final2, self.ox, self.oy = im.layer, im.ox, im.oy
            self.cost = float(el.get("dur", 0.6))
        else:
            self.kind = "strokes"
            shapes = el["_shapes"] if "_shapes" in el else el_shapes(el, rng, self.K)
            if not shapes:
                raise Loi(f"Phần tử không có nét nào: {el}")
            self.st = Strokes(shapes, self.K, self.pen, rng)
            units = self.st.units
            base = min(1.4, max(0.4, units / 2400)) if t in ("icon", "_parts") else min(1.4, max(0.25, units / 1600))
            self.cost = float(el.get("dur", base + (0.3 if self.st.has_fill else 0)))
            b = self.st.box; self.ox, self.oy = int(b[0]) // 2 * 2, int(b[1]) // 2 * 2
            zl = ctx.lay; za = (zl["right"] - zl["left"]) * (zl["bottom"] - zl["top"])
            if (b[2] - b[0]) * (b[3] - b[1]) / self.K ** 2 > 0.25 * za:
                self.bounce = False
        if self.pop:
            self.cost = float(el.get("dur", POP)); self.uses_hand = False

    # ---------- chữ
    def _init_text(self):
        el, K = self.el, self.K
        size = float(el.get("size", 48)) * K * 1.12
        text = str(el.get("text", ""))
        f = itim(size)
        miss = V.missing_glyphs(f, text)
        if miss:
            f = V.font("bold", size)
            print(f"  [!] Font Itim thiếu ký tự '{''.join(miss)}' trong '{text[:20]}', dùng font dự phòng")
        bold = el.get("bold", True) and el.get("font") != "regular"
        maxw = float(el.get("maxw", self.ctx.lay["right"] - self.ctx.lay["left"] - 20)) * K
        if el.get("fit"):
            while size > float(el["fit"]) * K and f.getlength(text) > maxw:
                size *= 0.95; f = itim(size)
        sw = max(1, int(size * 0.03)) if bold else 0
        if self.kind == "count":
            text = text  # bố cục theo số cuối
        lines = V.wrap_text(text, f, maxw).split("\n")
        asc, desc = f.getmetrics(); lh = int(size * 1.16)
        widths = [f.getlength(l) for l in lines]; wmax = max(widths) if widths else 1
        pad = int(size * (0.38 if el.get("bg") else 0.14)) + 4 + sw
        Wl = int(math.ceil(wmax)) + 2 * pad; Hl = lh * (len(lines) - 1) + asc + desc + 2 * pad
        Wl += Wl % 2; Hl += Hl % 2
        color = V.col(el.get("color"), "muc") + (255,)
        align = el.get("align", "center")
        txt = Image.new("RGBA", (Wl, Hl), (0, 0, 0, 0)); d = ImageDraw.Draw(txt); boxes = []
        for i, line in enumerate(lines):
            xl = pad + (wmax - widths[i]) * {"center": 0.5, "left": 0.0, "right": 1.0}.get(align, 0.5)
            yl = pad + i * lh
            d.text((xl, yl), line, font=f, fill=color, stroke_width=sw, stroke_fill=color)
            for j, ch in enumerate(line):
                if ch.strip():
                    a, b = xl + f.getlength(line[:j]), xl + f.getlength(line[:j + 1])
                    boxes.append((int(a - sw - 2), int(yl - sw), int(math.ceil(b + sw + 2)), int(yl + asc + desc + sw)))
        bg = None
        if el.get("bg"):
            bg = Image.new("RGBA", (Wl, Hl), (0, 0, 0, 0))
            ImageDraw.Draw(bg).rounded_rectangle([pad * 0.4, pad * 0.5, Wl - pad * 0.4, Hl - pad * 0.4],
                                                 radius=int(size * 0.22), fill=V.col(el["bg"]) + (255,))
        x, y = el.get("x", 500) * K, el.get("y", 500) * K
        ox = {"center": x - Wl / 2, "left": x - pad, "right": x - Wl + pad}.get(align, x - Wl / 2)
        self.ox = int(ox) // 2 * 2; self.oy = int(y - Hl / 2) // 2 * 2
        self.txt, self.bg, self.boxes, self.font_, self.sw, self.tcolor = txt, bg, boxes, f, sw, color
        full = Image.new("RGBA", (Wl, Hl), (0, 0, 0, 0))
        if bg:
            full.alpha_composite(bg)
        full.alpha_composite(txt); self.final2 = full
        if self.kind == "count":
            m = re.search(r"\d[\d.,]*\d|\d", text)
            self._num = None
            if m:
                s = m.group(0); vi = self.ctx.lang == "vi"
                th, dec = (".", ",") if vi else (",", ".")
                if vi and re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
                    num, nd = float(s.replace(".", "")), 0
                elif not vi and re.fullmatch(r"\d{1,3}(,\d{3})+", s):
                    num, nd = float(s.replace(",", "")), 0
                else:
                    nd = len(s.split(dec)[1]) if dec in s else 0
                    num = float(s.replace(th, "").replace(dec, "."))
                self._num = (m.start(), m.end(), num, nd, th, dec, text)

    def _count_layer(self, frac):
        st, en, num, nd, th, dec, text = self._num
        v = num * ease_out(frac)
        s = f"{v:,.{nd}f}".replace(",", "\x00").replace(".", dec).replace("\x00", th if num >= 1000 else "")
        t = text[:st] + s + text[en:]
        lay = Image.new("RGBA", self.final2.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        if self.bg:
            lay.alpha_composite(self.bg)
        d.text((lay.width / 2, lay.height / 2), t, font=self.font_, fill=self.tcolor, anchor="mm",
               stroke_width=self.sw, stroke_fill=self.tcolor)
        return lay

    # ---------- hình học
    def box2(self):
        if self.kind == "strokes":
            return self.st.box
        return (self.ox, self.oy, self.ox + self.final2.width, self.oy + self.final2.height)

    def bbox_units(self):
        b = self.box2()
        return tuple(v / self.K for v in b)

    def schedule(self, ts, dur):
        self.ts, self.te = ts, ts + max(1.0 / FPS, dur)
        if self.kind == "strokes" and not self.pop:
            fl = min(0.3, 0.35 * (self.te - ts)) if self.st.has_fill else 0.0
            self.tfill = self.te - fl
            self.st.schedule(ts, self.tfill)

    def hand_window(self):
        if not self.uses_hand or self.predrawn or self.kind not in ("strokes", "text"):
            return None
        return (self.ts, self.te)

    def pen_at(self, T):
        """Vị trí đầu bút (px x1 trên giấy) và màu bút ở thời điểm T."""
        if self.kind == "strokes":
            if self.tfill is not None and T >= self.tfill and self.st.has_fill:
                b = self.st.box; k = min(1.0, (T - self.tfill) / max(1e-6, self.te - self.tfill))
                if self.fill_style == "mau_nuoc":
                    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2; r = 0.35 * min(b[2] - b[0], b[3] - b[1]) * k
                    p = np.array([cx + r * math.cos(k * 11), cy + r * math.sin(k * 11)])
                else:
                    p = np.array([b[0] + (b[2] - b[0]) * k, (b[1] + b[3]) / 2 + (b[3] - b[1]) * 0.3 * math.sin(k * 25)])
                return p / SS, self.st.sh[0].color
            p, c = self.st.pen_at(T)
            return p / SS, c
        # chữ: đầu bút chạy theo từng chữ cái, nhấp nhô như đang viết nét
        n = len(self.boxes)
        if not n:
            return np.array([self.ox, self.oy]) / SS, self.tcolor[:3]
        q = min(0.9999, max(0.0, (T - self.ts) / max(1e-6, self.te - self.ts))) * n
        i = int(q); fr = q - i; x0, y0, x1, y1 = self.boxes[i]
        x = x0 + (x1 - x0) * fr; y = y0 + (y1 - y0) * (0.3 + 0.45 * abs(math.sin(fr * 3 * math.pi)))
        return np.array([self.ox + x, self.oy + y]) / SS, self.tcolor[:3]

    # ---------- vẽ dần
    def _ensure_lay(self):
        if self.lay2 is None:
            if self.kind == "strokes":
                b = self.st.box
                Wl, Hl = int(b[2] - self.ox) + 4, int(b[3] - self.oy) + 4
            else:
                Wl, Hl = self.final2.size
            Wl += Wl % 2; Hl += Hl % 2
            self.lay2 = Image.new("RGBA", (Wl, Hl), (0, 0, 0, 0)); self.d2 = ImageDraw.Draw(self.lay2)
            self.lay1 = Image.new("RGBA", (Wl // 2, Hl // 2), (0, 0, 0, 0))
            self._revealed = 0.0; self._bgrev = 0

    def _sync1(self, box):
        """Cập nhật bản x1 của lớp đang vẽ, chỉ vùng vừa đổi."""
        if box is None:
            return
        x0 = max(0, int(box[0] - self.ox) // 2 * 2 - 2); y0 = max(0, int(box[1] - self.oy) // 2 * 2 - 2)
        x1 = min(self.lay2.width, int(math.ceil((box[2] - self.ox) / 2)) * 2 + 4)
        y1 = min(self.lay2.height, int(math.ceil((box[3] - self.oy) / 2)) * 2 + 4)
        if x1 > x0 and y1 > y0:
            self.lay1.paste(self.lay2.crop((x0, y0, x1, y1)).reduce(SS), (x0 // 2, y0 // 2))

    def _build_fill(self):
        if self.final1 is None:
            lay, x0, y0 = self.st.build_final(self.st.box, self.fill_style)
            self.final2, self.fx, self.fy = lay, x0, y0; self.final1 = lay.reduce(SS)

    def _finalize(self):
        if self.kind == "strokes":
            if self.st.has_fill and not self.hl:
                self._build_fill(); return
            else:
                if self.lay2 is None:
                    self._ensure_lay()
                self.st.schedule(-2, -1); self.d2 = ImageDraw.Draw(self.lay2)
                for s in self.st.sh:
                    draw_range(self.d2, s, 0, s.L, self.ox, self.oy)
                self.final2 = self.lay2; self.fx, self.fy = self.ox, self.oy
        else:
            self.fx, self.fy = self.ox, self.oy
        self.fx = self.fx // 2 * 2; self.fy = self.fy // 2 * 2
        self.final1 = self.final2.reduce(SS) if self.final2.width % 2 == 0 and self.final2.height % 2 == 0 else \
            self.final2.resize((max(1, self.final2.width // 2), max(1, self.final2.height // 2)), Image.BOX)

    def finish(self, T=None):
        """Vẽ xong ngay (ảnh xem trước, phần tử vẽ sẵn ở khung đầu)."""
        if self.state >= 2:
            return
        self._finalize(); self.state = 2; self.td = -10.0 if T is None else T

    def advance(self, T):
        if self.state >= 2 or T < self.ts:
            return
        if self.pop or self.kind == "count":
            if self.state == 0:
                self._finalize(); self.state = 2 if self.pop else 1; self.td = self.ts
            if self.kind == "count" and T >= self.te:
                self.state = 2; self.td = self.te
            return
        self.state = 1
        if self.kind == "image":
            if T >= self.te:
                self._finalize(); self.state = 2; self.td = self.te
            return
        self._ensure_lay()
        if self.kind == "strokes":
            box = self.st.draw_until(self.d2, min(T, self.tfill), self.ox, self.oy)
            self._sync1(box)
            if T >= self.te:
                self._finalize(); self.state = 2; self.td = self.te
            return
        # chữ: nền (nếu có) quét ngang trong 25% thời gian đầu, rồi hiện từng chữ cái
        span = max(1e-6, self.te - self.ts); p = min(1.0, (T - self.ts) / span)
        if self.bg is not None:
            pb = min(1.0, p / 0.25); xb = int(self.bg.width * pb)
            if xb > self._bgrev:
                self.lay2.alpha_composite(self.bg.crop((self._bgrev, 0, xb, self.bg.height)), (self._bgrev, 0))
                self._bgrev = xb
            p = max(0.0, (p - 0.25) / 0.75)
        n = len(self.boxes); q = p * n
        if q > self._revealed:
            i0, i1 = int(self._revealed), min(n - 1, int(q))
            for i in range(i0, i1 + 1):
                x0, y0, x1, y1 = self.boxes[i]
                fr = 1.0 if i < int(q) else q - int(q)
                xe = int(x0 + (x1 - x0) * fr)
                if xe > x0:
                    self.lay2.alpha_composite(self.txt.crop((x0, y0, xe, y1)), (x0, y0))
            self._revealed = q
            self.lay1 = self.lay2.reduce(SS)
        if T >= self.te:
            self._finalize(); self.state = 2; self.td = self.te

    # ---------- ghép vào khung hình
    def _field_mask(self, a):
        f = self._field
        if f is None:
            w, h = self.final1.size
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            al = np.asarray(self.final1.getchannel("A"), np.float32)
            if self.fill_style == "mau_nuoc":
                m = al > 10; cy, cx = (yy[m].mean(), xx[m].mean()) if m.any() else (h / 2, w / 2)
                r = np.hypot(xx - cx, yy - cy); r /= (r[m].max() if m.any() else r.max()) or 1
                g = np.random.default_rng(3)
                nz = Image.fromarray(g.normal(0, 1, (h // 30 + 2, w // 30 + 2)).astype(np.float32), "F")
                f = r + 0.22 * np.asarray(nz.resize((w, h), Image.BICUBIC))
            elif self.fill_style in ("quet", "gach"):
                f = (xx + (0.4 * yy if self.fill_style == "gach" else 0)) / max(1.0, w + (0.4 * h if self.fill_style == "gach" else 0))
            else:
                f = np.zeros((h, w), np.float32)
            self._field = f = f.astype(np.float32)
        if self.fill_style == "mo":
            m = np.full(f.shape, a, np.float32)
        else:
            m = np.clip((a * 1.35 - f) / 0.25, 0, 1)
        al = np.asarray(self.final1.getchannel("A"), np.float32) / 255
        return Image.fromarray((m * al * 255).astype(np.uint8), "L")

    def composite(self, im, T, still=False):
        if self.state == 0 or self.state == 3 or (self.remove_at is not None and T >= self.remove_at):
            return
        if self.state == 1:
            if self.kind == "count":
                fr = (T - self.ts) / max(1e-6, self.te - self.ts)
                lay = self._count_layer(fr).reduce(SS); x, y = self.fx // 2, self.fy // 2
                sc = 1.0
                if T - self.ts < 0.25:
                    q = (T - self.ts) / 0.25 - 1; sc = max(0.05, 1 + 2.70158 * q ** 3 + 1.70158 * q ** 2)
                if sc != 1.0:
                    lay, dx, dy = V.affine(lay, 0, sc); x, y = x + dx, y + dy
                im.paste(lay, (int(x), int(y)), lay); return
            if self.kind == "image":
                if self.final1 is None:
                    self._finalize()
                a = min(1.0, (T - self.ts) / max(1e-6, self.te - self.ts))
                im.paste(self.final1, (self.fx // 2, self.fy // 2), self.final1.getchannel("A").point(lambda v: int(v * a)))
                return
            self._paste(im, self.lay1, self.ox // 2, self.oy // 2)
            if self.kind == "strokes" and self.st.has_fill and T >= self.tfill and not self.hl:
                self._build_fill()
                a = (T - self.tfill) / max(1e-6, self.te - self.tfill)
                im.paste(self.final1, (self.fx // 2, self.fy // 2), self._field_mask(a))
            return
        lay = self.current1(T, still); x, y = self.fx // 2, self.fy // 2
        sc, ang, dx, dy, alpha, bottom = (1.0, 0.0, 0.0, 0.0, 1.0, False) if still else self.motion(T)
        if ang or abs(sc - 1) > 1e-4:
            lay, ox, oy = V.affine(lay, ang, sc, bottom); x, y = x + ox, y + oy
        if alpha < 0.999:
            lay = lay.copy(); lay.putalpha(lay.getchannel("A").point(lambda v: int(v * alpha)))
        self._paste(im, lay, int(round(x + dx)), int(round(y + dy)))

    def current1(self, T, still=False):
        return self.final1

    def _paste(self, im, lay, x, y):
        if self.hl:
            paste_multiply(im, lay, x, y, 0.75)
        else:
            im.paste(lay, (x, y), lay)

    def motion(self, T):
        tt = T - self.td; u = self.ctx.W / 1000
        sc, ang, dx, dy, alpha, bottom = 1.0, 0.0, 0.0, 0.0, 1.0, False
        start = 0.0
        if self.pop and tt < POP:
            q = tt / POP - 1; sc = max(0.05, 1 + 2.70158 * q ** 3 + 1.70158 * q ** 2); start = POP
        elif self.bounce and not self.predrawn and 0 <= tt < BOUNCE:
            sc = 1 + 0.05 * math.sin(math.pi * tt / BOUNCE); start = BOUNCE
        if self.anim:
            k = ease((tt - start) / 0.5) if not self.predrawn else 1.0
            amp = float(self.el.get("anim_amp", 1)); spd = float(self.el.get("anim_speed", 1))
            Tm = T * spd; ph = self.phase; tau = 2 * math.pi
            if self.anim == "float":
                dy = -k * amp * 9 * u * math.sin(tau * Tm / 2.4 + ph)
            elif self.anim == "pulse":
                sc *= 1 + k * amp * 0.06 * math.sin(tau * Tm / 1.1 + ph)
            elif self.anim == "spin":
                ang = -amp * 30 * spd * max(0.0, tt - start)
            elif self.anim == "sway":
                ang = k * amp * 5 * math.sin(tau * Tm / 2.2 + ph); bottom = True
            elif self.anim == "shake":
                dx = k * amp * 3 * u * math.sin(Tm * 41 + ph); dy = k * amp * 2.5 * u * math.sin(Tm * 53 + 2 * ph)
            elif self.anim == "blink":
                alpha = 1 - k * amp * 0.55 * (0.5 + 0.5 * math.sin(tau * Tm / 0.9 + ph))
            elif self.anim == "tho":  # thở: phồng xẹp 1,5%, neo ở chân
                sc *= 1 + k * amp * 0.015 * math.sin(tau * Tm / 3.4 + ph); bottom = True
        return sc, ang, dx, dy, alpha, bottom

    def can_bake(self, T):
        if self.state != 2 or self.anim or isinstance(self, CharE3) or self.remove_at is not None:
            return False
        return T >= self.td + (POP if self.pop else BOUNCE) + 1e-6


def paste_multiply(im, lay, x, y, strength=1.0):
    """Ghép kiểu bút highlight: nhân màu (chữ bên dưới vẫn đậm)."""
    W, H = im.size
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + lay.width), min(H, y + lay.height)
    if x1 <= x0 or y1 <= y0:
        return
    sub = lay.crop((x0 - x, y0 - y, x1 - x, y1 - y))
    region = im.crop((x0, y0, x1, y1))
    white = Image.new("RGB", sub.size, (255, 255, 255))
    white.paste(sub.convert("RGB"), (0, 0), sub.getchannel("A").point(lambda v: int(v * strength)))
    im.paste(ImageChops.multiply(region, white), (x0, y0))


class CharE3(E3):
    """Nhân vật chibi: thân + mặt. Sống suốt khung (thở, chớp mắt); đổi biểu cảm = xóa mặt, vẽ mặt mới."""
    def __init__(self, el, ctx, rng, registry):
        self.cid = str(el.get("id") or "ban")
        self.app = NV.ngoai_hinh(self.cid, (registry or {}).get(self.cid))
        self.pose = NV.chuan_ten(el.get("pose"), NV.TU_THE, "dung")
        self.expr = NV.chuan_ten(el.get("expression"), NV.BIEU_CAM, "binh_thuong")
        self.size = float(el.get("size", 300)); self.c = list(el.get("c", [200, 1050])); self.flip = bool(el.get("flip"))
        self.scale = self.size / 110.0
        self._rng_seed = abs(hash(self.cid)) % 10007
        body = shapes_from_parts(NV.body_parts(self.app, self.pose), self.c, self.scale, self.flip,
                                 np.random.default_rng(self._rng_seed), ctx.K, default_w=6)
        for s in body:
            s["w"] *= max(0.7, min(1.5, self.scale * 0.55))
        face = self._face_shapes(self.expr, False, ctx.K)
        self._body = body
        el2 = dict(el, type="_parts", _shapes=body + face, anim="tho")
        super().__init__(el2, ctx, rng)
        self.changes = []; self._cache = {}; self._facefin = {}
        self.cost = float(el.get("dur", 1.1))
        self._bodyfin = None

    def _face_shapes(self, expr, blink, K):
        sh = shapes_from_parts(NV.face_parts(expr, blink, self.app["ink"]), self.c, self.scale, self.flip,
                               np.random.default_rng(self._rng_seed + hash((expr, blink)) % 997), K, default_w=3)
        for s in sh:
            s["w"] *= max(0.7, min(1.5, self.scale * 0.55))
        return sh

    def head_top_right(self):
        hx = self.c[0] + (-1 if self.flip else 1) * 0.30 * self.size; hy = self.c[1] - 0.58 * self.size
        return hx, hy

    def face_center(self):
        return self.c[0], self.c[1] + (-30 / 110) * self.size

    def add_change(self, t, expr):
        expr = NV.chuan_ten(expr, NV.BIEU_CAM, None)
        last = self.changes[-1][1] if self.changes else self.expr
        if expr and expr != last:
            st = Strokes(self._face_shapes(expr, False, self.K), self.K, "da")
            st.schedule(t + 0.12, t + 0.45)
            self.changes.append((t, expr, st))
            return True
        return False

    def expressions(self):
        return [self.expr] + [c[1] for c in self.changes]

    def hand_windows(self):
        out = []
        w = super().hand_window()
        if w:
            out.append((w[0], w[1], self.pen_at))
        for t, expr, st in self.changes:
            out.append((t + 0.12, t + 0.45, lambda T, st=st: (st.pen_at(T)[0] / SS, st.pen_at(T)[1])))
        return out

    def _fin(self, shapes_key):
        box = self.st.box
        if shapes_key == "body":
            if self._bodyfin is None:
                self._bodyfin = Strokes(self._body, self.K, "da").build_final(box)[0]
            return self._bodyfin
        if shapes_key not in self._facefin:
            expr, blink = shapes_key
            self._facefin[shapes_key] = Strokes(self._face_shapes(expr, blink, self.K), self.K, "da").build_final(box)[0]
        return self._facefin[shapes_key]

    def _combo(self, expr, blink):
        key = (expr, blink)
        if key not in self._cache:
            lay = self._fin("body").copy(); lay.alpha_composite(self._fin(key))
            self._cache[key] = lay.reduce(SS)
        return self._cache[key]

    def current1(self, T, still=False):
        expr = self.expr
        for t, e, st in self.changes:
            if T >= t:
                if T < t + 0.45 and not still:  # đang đổi mặt
                    prev = expr
                    body = self._fin("body")
                    lay = body.copy()
                    if T < t + 0.12:  # xóa mặt cũ
                        f = self._fin((prev, False)).copy(); a = 1 - (T - t) / 0.12
                        f.putalpha(f.getchannel("A").point(lambda v: int(v * a))); lay.alpha_composite(f)
                    else:  # vẽ mặt mới từng nét
                        d = ImageDraw.Draw(lay); bx, by = self.fx, self.fy
                        for s in st.sh:
                            if T < s.t0:
                                break
                            draw_range(d, s, 0, max(1e-3, s.length_at(T)), bx, by)
                    return lay.reduce(SS)
                expr = e
        blink = False
        if not still and expr not in ("vui", "dac_thang"):
            blink = ((T + self.phase) % 3.4) < 0.13
        return self._combo(expr, blink)

    def last_expr(self):
        return self.changes[-1][1] if self.changes else self.expr


# ---------------------------------------------------------------- bàn tay
_hands = {}
SKIN, SKIN_D, HAND_INK = (243, 198, 162), (226, 170, 132), (107, 69, 50)


def _capsule(d, p0, p1, r, fill):
    d.line([p0, p1], fill=fill, width=int(2 * r))
    for x, y in (p0, p1):
        d.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def hand_sprite(mode, color, tilt, W):
    """Bàn tay cầm bút (tự vẽ, không dùng hình có bản quyền). mode: tay | but (chỉ cây bút chì, không tay) | xoa (cầm giẻ xóa) | gie (chỉ cục giẻ, không tay).
    Thiết kế trong khung cục bộ: đầu bút ở (0,0), thân bút hướng lên, cẳng tay chĩa sang phải; rồi xoay cả hình
    40° để bút nghiêng lên phải, cẳng tay đi xuống góc dưới phải. Trả về (ảnh RGBA, tọa độ đầu bút trong ảnh)."""
    key = (mode, tuple(color), int(tilt), W)
    if key in _hands:
        return _hands[key]
    bkey = (mode, int(tilt), W)
    if bkey in _hands:  # hình gốc đã có: chỉ tô màu nắp và đầu bút
        img, anchor, arm, penp = _hands[bkey]
        if penp:
            img = img.copy(); d = ImageDraw.Draw(img); pc_ = tuple(int(v) for v in color[:3]) + (255,)
            ink = HAND_INK + (255,)
            for pp in penp:
                d.polygon(pp, fill=pc_, outline=ink, width=2)
        res = (img, anchor, arm)
        if len(_hands) > 200:
            _hands.clear()
        _hands[key] = res
        return res
    s = W / 1080 * 2.0  # vẽ x2 rồi thu nhỏ
    rot = math.radians(40 + tilt); cr, sr = math.cos(rot), math.sin(rot)

    def R(x, y):
        return (s * (x * cr - y * sr), s * (x * sr + y * cr))

    def poly(pts):
        return [R(*p) for p in pts]

    def smooth(pts, k=8):
        P = V.catmull(np.array(pts, float), closed=True, k=k)
        return [tuple(p) for p in P]

    caps_back, caps_front, polys_back, pen = [], [], [], []
    arm_dir = np.array([1.0, 0.32]); arm_dir /= np.linalg.norm(arm_dir); nrm = np.array([-arm_dir[1], arm_dir[0]])
    if mode in ("tay", "xoa"):
        base = np.array([70.0, -175.0]) if mode == "tay" else np.array([40.0, -90.0])
        L = 200.0  # chỉ cổ tay; cẳng tay + ống áo vẽ thẳng lên khung hình (paste_hand), luôn chạm mép màn hình
        a0, a1 = base + nrm * 52, base - nrm * 52
        b0, b1 = base + arm_dir * L + nrm * 54, base + arm_dir * L - nrm * 54
        polys_back.append(("arm", poly([a0, b0, b1, a1]), SKIN))
        arm_local = (base + arm_dir * (L - 30), arm_dir, 54.0)
    if mode == "tay":
        polys_back.append(("palm", poly(smooth([(-30, -150), (-6, -214), (44, -250), (112, -236), (138, -170),
                                                (110, -112), (52, -112), (6, -126)])), SKIN))
        caps_back += [((20, -54), (54, -112), 15), ((46, -74), (84, -126), 15), ((70, -96), (104, -140), 13.5)]
        caps_front += [((-14, -84), (-34, -150), 14.5), ((12, -64), (40, -158), 15.5)]
        pen = [poly([(-15, -36), (-15, -330), (15, -330), (15, -36)]), poly([(-15, -36), (-15, -72), (15, -72), (15, -36)]),
               poly([(-16, -268), (-16, -338), (16, -338), (16, -268)]), poly([(0, 0), (-13, -37), (13, -37)])]
    pencil = None
    if mode == "but":  # bút chì: ruột chì (màu nét) | gỗ vót | thân vàng lục giác | đai kim loại | tẩy hồng
        scal = [(-15 + 7.5 * i, -62 if i % 2 == 0 else -70) for i in range(5)]  # mép sơn lượn sóng chỗ vót
        pencil = {"wood": poly([(-7, -22), (-15, -70), (15, -70), (7, -22)]),
                  "body": poly([(-15, -330), (15, -330)] + scal[::-1]),
                  "facets": [poly([(x, -66), (x, -330)]) for x in (-5, 5)],
                  "ferrule": poly([(-16, -326), (-16, -360), (16, -360), (16, -326)]),
                  "bands": [poly([(-16, y), (16, y)]) for y in (-337, -349)],
                  "eraser": poly(smooth([(-15, -358), (-15, -384), (-8, -392), (8, -392), (15, -384), (15, -358)], k=4))}
        pen = [poly([(0, 0), (-7, -22), (7, -22)])]  # chỉ ruột chì đổi theo màu nét
        pts_extra = [p for k in ("wood", "body", "ferrule", "eraser") for p in pencil[k]]
    block = felt = None
    if mode in ("xoa", "gie"):
        block = poly([(-130, -45), (130, -45), (130, 50), (-130, 50)]); felt = poly([(-130, 18), (130, 18), (130, 50), (-130, 50)])
    if mode == "xoa":
        polys_back.append(("palm", poly(smooth([(-70, -40), (-40, -100), (30, -120), (90, -100), (110, -50), (60, -30)])), SKIN))
        caps_front += [((-90, -40), (-20, -70), 17), ((-60, -30), (10, -58), 17), ((-30, -26), (40, -50), 16)]
    caps_back = [(R(*p0), R(*p1), r * s) for p0, p1, r in caps_back]
    caps_front = [(R(*p0), R(*p1), r * s) for p0, p1, r in caps_front]
    pts = [(0, 0)]
    for _, pl, _ in polys_back:
        pts += pl
    for p0, p1, r in caps_back + caps_front:
        pts += [(p0[0] - r, p0[1] - r), (p0[0] + r, p0[1] + r), (p1[0] - r, p1[1] - r), (p1[0] + r, p1[1] + r)]
    for pl in pen:
        pts += pl
    if block:
        pts += block
    if pencil:
        pts += pts_extra
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    m = int(50 * s); x0, y0 = int(min(xs)) - m, int(min(ys)) - m
    Wd, Hd = int(max(xs)) - x0 + 2 * m, int(max(ys)) - y0 + 2 * m
    Wd += Wd % 2; Hd += Hd % 2

    def T(p):
        return (p[0] - x0, p[1] - y0)

    def TP(pl):
        return [T(p) for p in pl]
    img = Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    sil = Image.new("L", (Wd, Hd), 0); ds = ImageDraw.Draw(sil)
    ow = 4.5 * s; ink = HAND_INK + (255,)
    for _, pl, _ in polys_back:
        ds.polygon(TP(pl), fill=255)
    for p0, p1, r in caps_back + caps_front:
        _capsule(ds, T(p0), T(p1), r + ow, 255)
    for pl in pen + ([block] if block else []) + ([pencil[k] for k in ("wood", "body", "ferrule", "eraser")] if pencil else []):
        ds.polygon(TP(pl), fill=255)
    small = sil.resize((max(1, Wd // 8), max(1, Hd // 8)), Image.BILINEAR).filter(ImageFilter.GaussianBlur(14 * s / 8))
    sh = small.resize((Wd, Hd), Image.BILINEAR).point(lambda v: int(v * 0.28))
    img.paste((25, 18, 12, 255), (int(22 * s), int(30 * s)), sh)
    img.paste((0, 0, 0, 0), (0, 0), sil)  # bóng chỉ nằm ngoài hình
    # lớp sau: viền gộp rồi tô
    for _, pl, _ in polys_back:
        d.polygon(TP(pl), fill=ink); d.line(TP(pl) + [TP(pl)[0]], fill=ink, width=int(2 * ow), joint="curve")
    for p0, p1, r in caps_back:
        _capsule(d, T(p0), T(p1), r + ow, ink)
    for name, pl, c in polys_back:
        d.polygon(TP(pl), fill=c + (255,))
    for p0, p1, r in caps_back:
        _capsule(d, T(p0), T(p1), r, SKIN + (255,))
    for (p0, p1, r) in caps_back:  # khe giữa các ngón cong
        q = T(p1); d.arc([q[0] - r, q[1] - r, q[0] + r, q[1] + r], 120, 260, fill=ink, width=max(1, int(2.5 * s)))
    if block:
        d.polygon(TP(block), fill=(201, 139, 74, 255), outline=ink, width=int(4 * s))
        d.polygon(TP(felt), fill=(85, 85, 85, 255), outline=ink, width=int(4 * s))
    pc_ = tuple(int(v) for v in color[:3])
    if pencil:
        lw = int(4 * s)
        d.polygon(TP(pencil["wood"]), fill=(240, 205, 158, 255), outline=ink, width=lw)
        d.polygon(TP(pencil["body"]), fill=(247, 196, 48, 255), outline=ink, width=lw)
        for f in pencil["facets"]:
            d.line(TP(f), fill=(214, 152, 26, 255), width=int(3 * s))
        d.polygon(TP(pencil["eraser"]), fill=(240, 138, 150, 255), outline=ink, width=lw)
        d.polygon(TP(pencil["ferrule"]), fill=(196, 198, 204, 255), outline=ink, width=lw)
        for b in pencil["bands"]:
            d.line(TP(b), fill=(130, 132, 140, 255), width=int(3 * s))
        d.polygon(TP(pen[0]), fill=pc_ + (255,), outline=ink, width=int(3 * s))
    elif pen:
        d.polygon(TP(pen[0]), fill=(246, 246, 246, 255), outline=ink, width=int(4 * s))
        d.polygon(TP(pen[1]), fill=(70, 70, 70, 255), outline=ink, width=int(3 * s))
        d.polygon(TP(pen[2]), fill=pc_ + (255,), outline=ink, width=int(4 * s))
        d.polygon(TP(pen[3]), fill=pc_ + (255,), outline=ink, width=int(3 * s))
    for p0, p1, r in caps_front:
        _capsule(d, T(p0), T(p1), r + ow, ink)
    for p0, p1, r in caps_front:
        _capsule(d, T(p0), T(p1), r, SKIN + (255,))
        q = T(p0); d.ellipse([q[0] - r * 0.55, q[1] - r * 0.55, q[0] + r * 0.45, q[1] + r * 0.45], fill=(250, 220, 200, 255))
    img = img.reduce(2)
    arm = None
    if mode in ("tay", "xoa"):
        p0, dv, hw = arm_local; q = R(*p0)
        sd = (dv[0] * cr - dv[1] * sr, dv[0] * sr + dv[1] * cr)
        arm = ((q[0] - x0) / 2 - (-x0 / 2), (q[1] - y0) / 2 - (-y0 / 2), sd, hw * s / 2)
    penp = None
    if pen:  # phần đổi màu theo nét đang vẽ (x1): bút dạ = nắp + đầu bút, bút chì = ruột chì
        penp = [[((x - x0) / 2, (y - y0) / 2) for x, y in pen[i]] for i in ((0,) if pencil else (2, 3))]
    _hands[bkey] = (img, (-x0 / 2, -y0 / 2), arm, penp)
    return hand_sprite(mode, color, tilt, W)


SLEEVE = (63, 111, 181)


def paste_hand(im, mode, pos, color, tilt, W):
    if mode == "tat" or pos is None:
        return
    spr, (ax, ay), arm = hand_sprite(mode, color, round(tilt / 4) * 4, W)
    if arm:  # cẳng tay + ống áo kéo dài ra khỏi màn hình
        sx, sy, (dx, dy), hw = arm
        x, y = pos[0] + sx, pos[1] + sy; nx, ny = -dy, dx; L = 2.6 * max(im.size); u = W / 1080
        d = ImageDraw.Draw(im, "RGBA")

        def quad(l0, l1, w0, w1, off=(0, 0)):
            return [(x + dx * l0 + nx * w0 + off[0], y + dy * l0 + ny * w0 + off[1]),
                    (x + dx * l1 + nx * w1 + off[0], y + dy * l1 + ny * w1 + off[1]),
                    (x + dx * l1 - nx * w1 + off[0], y + dy * l1 - ny * w1 + off[1]),
                    (x + dx * l0 - nx * w0 + off[0], y + dy * l0 - ny * w0 + off[1])]
        d.polygon(quad(0, L, hw, hw * 1.25, (11 * u, 15 * u)), fill=(25, 18, 12, 60))
        im.paste(spr, (int(pos[0] - ax), int(pos[1] - ay)), spr)
        o = 2.3 * u
        d.polygon(quad(-2, L, hw + o, hw * 1.25 + o), fill=HAND_INK + (255,))
        d.polygon(quad(-2, 150 * u, hw, hw * 1.06), fill=SKIN + (255,))
        d.polygon(quad(150 * u, 168 * u, hw * 1.08, hw * 1.09), fill=(238, 238, 238, 255))
        d.line([quad(150 * u, 168 * u, hw * 1.08, hw * 1.09)[i] for i in (0, 3)], fill=HAND_INK + (255,), width=max(1, int(2 * u)))
        d.polygon(quad(168 * u, L, hw * 1.09, hw * 1.25), fill=SLEEVE + (255,))
        d.line([quad(168 * u, L, hw * 1.09, hw * 1.25)[i] for i in (0, 3)], fill=HAND_INK + (255,), width=max(1, int(2 * u)))
    else:
        im.paste(spr, (int(pos[0] - ax), int(pos[1] - ay)), spr)


# ---------------------------------------------------------------- chuyển cảnh
_grids = {}


def _grid(W, H):
    if (W, H) not in _grids:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        _grids[(W, H)] = (xx, yy)
    return _grids[(W, H)]


def tr_lat_trang(old, new, p, ctx):
    W, H = old.size; xx, yy = _grid(W, H); u = W / 1000
    nx, ny = 0.8, 0.6
    proj = xx * nx + yy * ny; dmax = W * nx + H * ny
    d = dmax - (dmax + 120 * u) * ease(p)
    o = np.asarray(old); nw = np.asarray(new).astype(np.float32)
    keep = proj < d
    k = 2 * (d - proj); xr = xx + k * nx; yr = yy + k * ny
    flap = keep & (xr < W) & (yr < H)
    dist = np.maximum(0, proj - d)
    out = nw * (1 - 0.42 * np.exp(-dist / (55 * u)))[..., None]
    out = np.where(keep[..., None], o, out)
    L = max(1.0, dmax - d)
    sh = 0.78 + 0.2 * np.sqrt(np.clip((d - proj) / (0.5 * L + 1), 0, 1))
    back = np.array([236, 229, 212], np.float32)
    out = np.where(flap[..., None], back[None, None] * sh[..., None], out)
    # bóng mép tờ đang lật đổ xuống trang cũ
    edge = keep & ~flap & (np.abs(np.maximum(xr - W, yr - H)) < 40 * u)
    out = np.where(edge[..., None], out * 0.85, out)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


def tr_giay_moi(old, new, p, ctx):
    W, H = old.size; e = ease_out(p); u = W / 1000
    out = old.copy(); top = int(H * (1 - e))
    sh = Image.new("L", (W, int(60 * u)), 0)
    for i in range(sh.height):
        ImageDraw.Draw(sh).line([(0, i), (W, i)], fill=int(110 * (i / sh.height) ** 2))
    out.paste((0, 0, 0), (0, top - sh.height), sh)
    ang = 3.5 * (1 - e)
    if ang > 0.05:
        lay, dx, dy = V.affine(new.convert("RGBA"), ang, 1.0)
        out.paste(lay, (dx, top + dy), lay)
    else:
        out.paste(new, (0, top))
    return out


def tr_zoom_xuyen(old, new, p, ctx, focus=None):
    W, H = old.size; fx, fy = focus or (W / 2, H / 2)
    z = math.exp(math.log(7) * (ease(p) ** 1.6))
    w, h = W / z, H / z; x0 = min(max(0, fx - w * fx / W), W - w); y0 = min(max(0, fy - h * fy / H), H - h)
    a = old.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + w, y0 + h))
    k = ease((p - 0.5) / 0.5)
    if k <= 0:
        return a
    z2 = 1.25 - 0.25 * k; w2, h2 = W / z2, H / z2
    b = new.resize((W, H), Image.BILINEAR, box=((W - w2) / 2, (H - h2) / 2, (W + w2) / 2, (H + h2) / 2))
    return Image.blend(a, b, k)


def tr_xoa_bang(old, new, p, ctx, state):
    W, H = old.size; sw, sh_ = W // 4, H // 4
    if "path" not in state:
        rows = 6; pts = []
        for i in range(rows):
            y = sh_ * (0.08 + 0.86 * i / (rows - 1)); xa, xb = sw * 0.05, sw * 0.95
            pts += [(xa, y), (xb, y + sh_ * 0.03)] if i % 2 == 0 else [(xb, y), (xa, y + sh_ * 0.03)]
        P = np.array(pts); cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
        state.update(path=P, cum=cum, mask=Image.new("L", (sw, sh_), 0), done=0.0)
    P, cum = state["path"], state["cum"]; L = cum[-1] * min(1.0, p / 0.92)
    m = state["mask"]; d = ImageDraw.Draw(m); r = sw * 0.16
    l0 = state["done"]
    for l in np.linspace(l0, L, max(2, int((L - l0) / 3) + 2)):
        x, y = np.interp(l, cum, P[:, 0]), np.interp(l, cum, P[:, 1])
        d.ellipse([x - r, y - r * 0.8, x + r, y + r * 0.8], fill=255)
    state["done"] = L
    big = m.resize((W, H), Image.BILINEAR).filter(ImageFilter.GaussianBlur(6))
    if p < 1:
        big = big.point(lambda v: int(v * (0.88 + 0.12 * p)))
    out = Image.composite(new, old, big)
    x, y = np.interp(L, cum, P[:, 0]) * 4, np.interp(L, cum, P[:, 1]) * 4
    if p < 0.97 and ctx.hand != "tat":
        paste_hand(out, "xoa" if ctx.hand == "tay" else "gie", (x, y), (90, 90, 90), 0, W)
    return out


def tr_vo_giay(old, new, p, ctx, state):
    W, H = old.size; u = W / 1000
    out = new.copy()
    q = min(1.0, p / 0.6); s = 1 - 0.64 * ease(q)
    sw, sh_ = max(8, int(W * s)), max(8, int(H * s))
    small = old.resize((sw, sh_), Image.BILINEAR)
    g = np.random.default_rng(5); gx, gy = 7, 11
    if "disp" not in state:
        state["disp"] = g.normal(0, 1, (gy + 1, gx + 1, 2))
    disp = state["disp"] * 0.06 * q
    mesh = []
    for j in range(gy):
        for i in range(gx):
            bx0, by0 = int(sw * i / gx), int(sh_ * j / gy); bx1, by1 = int(sw * (i + 1) / gx), int(sh_ * (j + 1) / gy)

            def src(ii, jj):
                return (sw * ii / gx + disp[jj, ii, 0] * sw, sh_ * jj / gy + disp[jj, ii, 1] * sh_)
            quad = src(i, j) + src(i, j + 1) + src(i + 1, j + 1) + src(i + 1, j)
            mesh.append(((bx0, by0, bx1, by1), quad))
    warped = small.transform((sw, sh_), Image.MESH, mesh, Image.BILINEAR).convert("RGBA")
    dd = ImageDraw.Draw(warped)
    for _ in range(int(14 * q)):  # nếp nhăn
        x0, y0 = g.uniform(0, sw), g.uniform(0, sh_); x1, y1 = x0 + g.normal(0, sw * 0.3), y0 + g.normal(0, sh_ * 0.3)
        dd.line([(x0, y0), (x1, y1)], fill=(120, 110, 95, int(110 * q)), width=max(1, int(3 * u)))
    th = np.linspace(0, 2 * np.pi, 72, endpoint=False); hw, hh = sw / 2, sh_ / 2
    rr = np.minimum(hw / np.maximum(1e-3, np.abs(np.cos(th))), hh / np.maximum(1e-3, np.abs(np.sin(th))))
    rc = min(hw, hh) * (0.95 + 0.1 * np.sin(th * 7 + 1) * q)
    r = rr * (1 - q) + rc * q
    poly = [(hw + r[i] * np.cos(th[i]), hh + r[i] * np.sin(th[i])) for i in range(len(th))]
    mask = Image.new("L", (sw, sh_), 0); ImageDraw.Draw(mask).polygon(poly, fill=255)
    warped.putalpha(mask)
    cx, cy = W / 2, H / 2; ang = 0.0
    if p > 0.6:
        k = ease((p - 0.6) / 0.4); cx += k * W * 0.85; cy += k * H * 0.55; ang = -260 * k
        warped, _, _ = V.affine(warped, ang, 1 - 0.3 * k)
    shadow = Image.new("RGBA", warped.size, (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 255), (0, 0), warped.getchannel("A").filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * 0.35)))
    x, y = int(cx - warped.width / 2), int(cy - warped.height / 2)
    out.paste(shadow, (x + int(18 * u), y + int(24 * u)), shadow); out.paste(warped, (x, y), warped)
    return out


def transition(kind, old, new, p, ctx, state, focus=None):
    if kind == "lat_trang":
        return tr_lat_trang(old, new, p, ctx)
    if kind == "giay_moi":
        return tr_giay_moi(old, new, p, ctx)
    if kind == "zoom_xuyen":
        return tr_zoom_xuyen(old, new, p, ctx, focus)
    if kind == "xoa_bang":
        return tr_xoa_bang(old, new, p, ctx, state)
    if kind == "vo_giay":
        return tr_vo_giay(old, new, p, ctx, state)
    return new


# ---------------------------------------------------------------- chuẩn hóa kịch bản bản 3
def normalize(spec):
    """Gộp trường "visual" (theo prompt biên tập kịch bản) vào câu; chọn chuyển cảnh, nhấn mạnh tự động."""
    spec["version"] = 3
    for sc in spec["scenes"]:
        sc["paper"] = chuan(sc.get("paper") or spec.get("paper"), PAPERS, "giay_trang")
        for se in sc["sentences"]:
            vis = se.get("visual") or {}
            for k in ("character", "emphasis", "camera", "transition_after", "transition", "paper", "sfx", "emotion"):
                if se.get(k) is None and vis.get(k) is not None:
                    se[k] = vis[k]
            if isinstance(se.get("emphasis"), dict):
                se["emphasis"] = [se["emphasis"]]
            if isinstance(se.get("sfx"), str):
                se["sfx"] = [se["sfx"]]
            if se.get("paper"):
                se["paper"] = chuan(se["paper"], PAPERS, None)
    # nhấn mạnh tự động: cảnh nào chưa có thì gắn vào nhãn chữ trùng với lời đọc
    for sc in spec["scenes"]:
        if any(se.get("emphasis") for se in sc["sentences"]):
            continue
        done = False
        for se in sc["sentences"]:
            spoken = [norm_w(w) for w in G.speak_text(se["text"]).split()]
            for i, el in enumerate(se.get("draw", [])):
                if el.get("type") != "text" or el.get("dem"):
                    continue
                words = [w for w in str(el.get("text", "")).replace("\n", " ").split() if norm_w(w) in spoken and len(norm_w(w)) >= 2]
                if words:
                    w = next((x for x in words if re.search(r"\d", x)), max(words, key=len))
                    se["emphasis"] = [{"word": w, "type": "khoanh_tron" if re.search(r"\d", w) else "gach_chan",
                                       "target": i, "_auto": True}]
                    done = True; break
            if done:
                break
        if not done:
            se = sc["sentences"][0]
            ws = [w for w in G.speak_text(se["text"]).split() if len(norm_w(w)) >= 4] or G.speak_text(se["text"]).split()
            se["emphasis"] = [{"word": ws[len(ws) // 2], "type": "tia_sang", "_auto": True}]
    return spec


def make_groups(spec):
    """Chia video thành các "khung" (từ đầu cảnh hoặc từ một lần xóa tới lần xóa sau)."""
    groups = []; f = 0
    for si, sc in enumerate(spec["scenes"]):
        cur_paper = sc["paper"]
        for k, se in enumerate(sc["sentences"]):
            if k == 0 or se.get("clear"):
                if se.get("paper"):
                    cur_paper = se["paper"]
                groups.append({"gi": len(groups), "si": si, "ks": [], "paper": cur_paper, "scene_start": k == 0,
                               "f0": f, "n": 0, "trans": None})
            groups[-1]["ks"].append(k); groups[-1]["n"] += se["_n"]; f += se["_n"]
    # chuyển cảnh: theo yêu cầu, không trùng kiểu liền trước, ưu tiên kiểu ít dùng
    used = {k: 0 for k in TRANS_ORDER}; prev = None; warns = []
    for g in groups[1:]:
        sc = spec["scenes"][g["si"]]; se = sc["sentences"][g["ks"][0]]
        pg = groups[g["gi"] - 1]; psc = spec["scenes"][pg["si"]]; pse = psc["sentences"][pg["ks"][-1]]
        req = se.get("transition") or pse.get("transition_after") or (psc.get("transition_after") if g["scene_start"] else None)
        kind = chuan(req, TRANS, None) if req else None
        if req and not kind:
            warns.append(f"{se['id']}: kiểu chuyển cảnh '{req}' không có, dùng tự động ({', '.join(TRANS)})")
        if not kind:
            t = G.hien_thi(se["text"]).lower()
            if t.startswith(BUT_HOI) and prev != "vo_giay":
                kind = "vo_giay"
            elif g["paper"] == "giay_cu" and g["paper"] != pg["paper"] and prev != "lat_trang":
                kind = "lat_trang"
            elif g["paper"] == "giay_toi" and g["paper"] != pg["paper"] and prev != "zoom_xuyen":
                kind = "zoom_xuyen"
            else:
                cands = [k for k in TRANS_ORDER if k != prev]
                kind = min(cands, key=lambda k: (used[k], TRANS_ORDER.index(k)))
        elif kind == prev and kind != "cat":
            alt = min([k for k in TRANS_ORDER if k != prev], key=lambda k: (used[k], TRANS_ORDER.index(k)))
            warns.append(f"{se['id']}: '{kind}' trùng kiểu chuyển cảnh liền trước, đổi sang '{alt}'")
            kind = alt
        g["trans"] = kind; used[kind] = used.get(kind, 0) + 1; prev = kind
    return groups, warns


# ---------------------------------------------------------------- dựng một khung
class Ctx:
    def __init__(self, spec, base_dir, W, H):
        self.W, self.H = W, H; self.K = W * SS / 1000; self.u = W / 1000; self.Hu = 1000 * H / W
        self.lay = LAYOUT3[spec["format"]]; self.lang = spec["language"]; self.base_dir = base_dir
        self.hand = chuan(spec.get("tay", "tat"), {"tay": 1, "but": 1, "tat": 1}, "tat")
        self.registry = spec.get("characters") or {}


def _word_time(se, phrase):
    """Thời điểm (giây, tính từ đầu câu) bắt đầu đọc cụm từ phrase. None nếu không tìm thấy."""
    words = se.get("_words") or []
    toks = [norm_w(t) for t in str(phrase).split() if norm_w(t)]
    if not toks or not words:
        return None
    ws = [norm_w(w["w"]) for w in words]
    for fn in (lambda x: x, NV.khong_dau):
        a = [fn(w) for w in ws]; b = [fn(t) for t in toks]
        for i in range(len(a) - len(b) + 1):
            if a[i:i + len(b)] == b:
                return words[i]["s"]
        for i, w in enumerate(a):  # khớp một phần (vd "3000" trong "3000năm")
            if b[0] and (w.startswith(b[0]) or b[0].startswith(w) and len(w) >= 2):
                return words[i]["s"]
    return None


def _emph_el(kind, bb, ctx):
    """Dựng phần tử nhấn mạnh quanh khung bb (đơn vị)."""
    x0, y0, x1, y1 = bb; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; w, h = x1 - x0, y1 - y0
    lay = ctx.lay
    if kind == "khoanh_tron":
        return {"type": "arc", "c": [cx, cy], "r": w / 2 + 24, "ry": h / 2 + 20, "start": -150, "end": 238, "rot": -4,
                "color": "red", "w": 7, "dur": 0.4, "nay": False}
    if kind == "gach_chan":
        return {"type": "path", "points": [[x0 - 8, y1 + 10], [cx, y1 + 18], [x1 + 14, y1 + 8]], "smooth": True,
                "color": "red", "w": 7, "dur": 0.32, "nay": False}
    if kind == "highlight":
        return {"type": "path", "points": [[x0 - 6, cy + 2], [x1 + 8, cy - 2]], "but": "highlight", "color": "vang",
                "w": max(14, h * 0.62), "dur": 0.3, "nay": False, "wobble": False}
    if kind == "mui_ten":
        room = {"trai": x0 - lay["left"], "phai": lay["right"] - x1, "duoi": lay["bottom"] - y1, "tren": y0 - lay["top"]}
        side = max(room, key=room.get); L = min(150, max(70, room[side] - 10))
        if side == "trai":
            a, b = [x0 - L, cy + 55], [x0 - 12, cy]
        elif side == "phai":
            a, b = [x1 + L, cy + 55], [x1 + 12, cy]
        elif side == "duoi":
            a, b = [cx + 60, y1 + L], [cx, y1 + 12]
        else:
            a, b = [cx + 60, y0 - L], [cx, y0 - 12]
        return {"type": "arrow", "from": a, "to": b, "bend": 30, "color": "red", "w": 7, "dur": 0.35, "nay": False}
    if kind == "cham_than":
        x = min(lay["right"] - 40, x1 + 35); y = max(lay["top"] + 30, y0 - 25)
        return {"type": "_parts", "_parts": NV.symbol_parts("!"), "c": [x, y], "size": 80, "pop": True, "anim": "shake",
                "anim_amp": 0.6}
    # tia_sang
    parts = []
    for i in range(8):
        a = math.radians(i * 45 + 22); r0, r1 = 0.5, 0.72
        parts.append({"type": "line", "from": [math.cos(a) * 50 * r0 * 2, math.sin(a) * 50 * r0 * 2],
                      "to": [math.cos(a) * 50 * r1 * 2, math.sin(a) * 50 * r1 * 2], "color": "orange", "w": 6})
    return {"type": "_parts", "_parts": parts, "c": [cx, cy], "size": max(w, h) * 1.15 + 40, "pop": True,
            "anim": "pulse", "anim_amp": 0.5, "_size_is_box": True}


class GroupPlan:
    pass


def _parts_el(el, ctx, rng):
    sz = float(el.get("size", 80)); sc = sz / 100.0
    shapes = shapes_from_parts(el["_parts"], el["c"], sc, el.get("flip"), rng, ctx.K)
    if el.get("_size_is_box"):
        for s in shapes:
            s["w"] = 6
    return dict(el, type="_parts", _shapes=shapes)


def build_group(spec, groups, gi, ctx):
    """Dựng phần tử, lịch vẽ, máy quay, tay, SFX cho một khung."""
    global REMAP
    g = groups[gi]; sc = spec["scenes"][g["si"]]; lay = ctx.lay
    REMAP = DARK_MAP if g["paper"] == "giay_toi" else {}
    rng = np.random.default_rng([int(spec.get("seed", 7)), gi])
    pl = GroupPlan(); pl.g = g; pl.elems = []; pl.static = []; pl.sfx = []; pl.warns = []; pl.logs = []
    pl.cam = []; pl.events = []; pl.chars = {}; pl.T0 = g["f0"] / FPS; pl.T1 = (g["f0"] + g["n"]) / FPS
    TR = (TR_SCENE if g["scene_start"] else TR_CLEAR) if g["trans"] and g["trans"] != "cat" else 0.0
    pl.TR = TR

    def title_elems():
        out = []
        if sc.get("title"):
            e = E3({"type": "text", "text": sc["title"], "x": lay["title_x"], "y": lay["title_y"],
                    "size": sc.get("title_size", lay["title_size"]), "color": sc.get("title_color", "muc"),
                    "maxw": lay["title_maxw"], "fit": 44, "dur": 0.7, "nay": True}, ctx, rng)
            e.is_title = True; out.append(e)
            b = e.bbox_units()
            h = E3(_emph_el("highlight", (b[0] + 18, b[1] + 14, b[2] - 18, b[3] - 14), ctx), ctx, rng)
            h.is_title = True; h.uses_hand = True; out.append(h)
        note = spec.get("note")
        if note:
            note = note if isinstance(note, dict) else {"text": note}
            e = E3({"type": "text", "x": lay["title_x"], "y": 165 if spec["format"] == "9:16" else 18, "size": 24,
                    "color": "gray", "bold": False, "maxw": lay["title_maxw"], "dur": 0.3, "nay": False, **note}, ctx, rng)
            e.is_title = True; out.append(e)
        return out

    if not g["scene_start"]:
        pl.static = title_elems()  # tiêu đề đã viết ở khung trước của cảnh: in sẵn
    placed = []   # (el, bbox) để cảnh báo chồng chữ
    accents = set()
    first_el_of_video = gi == 0
    for j, k in enumerate(g["ks"]):
        se = sc["sentences"][k]; S = se["_f0"] / FPS; D = se["_n"] / FPS
        t0 = S + 0.12 + (TR * 0.85 if j == 0 else 0)
        seq = []
        if k == 0:
            seq += title_elems()
        new_here = []
        expr, sym = NV.cam_xuc(se.get("emotion"))

        def add_char(cd, from_draw=False):
            cid = str(cd.get("id") or "ban")
            old = pl.chars.get(cid)
            pose = NV.chuan_ten(cd.get("pose"), NV.TU_THE, None)
            same_place = not cd.get("c") or (old is not None and math.dist(cd["c"], old.c) < 12)
            if old is not None and (pose is None or pose == old.pose) and same_place:
                ex = cd.get("expression")
                if ex and old.add_change(S + 0.1, ex):
                    pl.events.append(S + 0.1)
                return old
            el = dict(cd); el["id"] = cid
            if not el.get("expression") and expr:
                el["expression"] = expr
            if old is not None:
                el.setdefault("c", old.c); el.setdefault("size", old.size); el.setdefault("flip", old.flip)
                el.setdefault("expression", old.last_expr()); old.remove_at = S + 0.12 + 0.01
            if not el.get("c"):
                cands = [[180, 1060], [700, 1060], [180, 700], [700, 700]]
                def ov(c):
                    x0, y0, x1, y1 = c[0] - 110, c[1] - 170, c[0] + 110, c[1] + 160
                    return sum(max(0, min(x1, b[2]) - max(x0, b[0])) * max(0, min(y1, b[3]) - max(y0, b[1]))
                               for _, b in placed)
                el["c"] = min(cands, key=ov)
                el.setdefault("flip", el["c"][0] > 500)
            ch = CharE3(el, ctx, rng, ctx.registry); pl.chars[cid] = ch
            seq.append(ch); new_here.append(ch)
            placed.append((el, ch.bbox_units()))
            return ch

        if se.get("character"):
            add_char(se["character"] if isinstance(se["character"], dict) else {"id": str(se["character"])})
        for di, el in enumerate(se.get("draw", [])):
            if el.get("type") in ("nhan_vat", "character"):
                add_char(el, True); continue
            el = dict(el)
            if not el.get("color") and el.get("type") not in ("icon", "image"):
                el["color"] = "muc"
            if el.get("color") not in ACCENT_SKIP and el.get("type") != "icon":
                accents.add(str(el.get("color")).replace("light", ""))
            e = E3(el, ctx, rng); e.tag = ("draw", k, di)
            seq.append(e); new_here.append(e)
            x0, y0, x1, y1 = e.bbox_units()
            nm = f"'{el.get('type')}' {str(el.get('name', el.get('text', ''))):.20}"
            if x0 < -2 or x1 > 1002 or y0 < -2 or y1 > ctx.Hu + 2:
                pl.warns.append(f"{se['id']}: {nm} ra ngoài khung")
            elif y1 > lay["bottom"] + 15:
                pl.warns.append(f"{se['id']}: {nm} đè vùng phụ đề (đáy y={y1:.0f} > {lay['bottom']})")
            elif x1 > lay["right"] + 10 and spec["format"] == "9:16":
                pl.warns.append(f"{se['id']}: {nm} lấn vùng nút bấm TikTok bên phải (x={x1:.0f} > {lay['right']})")
            elif y0 < lay["top"] - 40 and not el.get("allow_top"):
                pl.warns.append(f"{se['id']}: {nm} đè vùng tiêu đề (đỉnh y={y0:.0f} < {lay['top']})")
            if el.get("type") != "dots" and not el.get("overlap"):
                bb = (x0, y0, x1, y1)
                for el2, bb2 in placed:
                    if "text" not in (el.get("type"), el2.get("type")):
                        continue
                    ix = min(bb[2], bb2[2]) - max(bb[0], bb2[0]); iy = min(bb[3], bb2[3]) - max(bb[1], bb2[1])
                    small = min((bb[2] - bb[0]) * (bb[3] - bb[1]), (bb2[2] - bb2[0]) * (bb2[3] - bb2[1]))
                    if ix > 0 and iy > 0 and ix * iy > 0.12 * small:
                        pl.warns.append(f"{se['id']}: '{str(el.get('text', el.get('name', el.get('type')))):.20}' chồng lên "
                                        f"'{str(el2.get('text', el2.get('name', el2.get('type')))):.20}'")
                placed.append((el, bb))
        # vẽ sẵn hình chính ở khung hình đầu tiên của video (không mở bằng trang giấy trắng)
        if first_el_of_video:
            drawn = [e for e in seq if e.tag and e.kind == "strokes" and not e.pop]
            main = next((e for e in drawn if e.el.get("type") not in ("rect", "dots", "line", "arrow")), None) or \
                next(iter(drawn), None) or next((e for e in seq if not e.is_title and e.kind == "strokes"), None)
            if main is not None:
                main.predrawn = True; seq.remove(main); seq.insert(0, main)
            first_el_of_video = False
        # lịch vẽ tuần tự
        avail = max(0.3, S + D * 0.85 - t0)
        normal = [e for e in seq if not e.predrawn]
        nat = sum(e.cost for e in normal if not e.is_title) + GAP_EL * max(0, len(normal) - 1)
        tit = sum(e.cost for e in normal if e.is_title)
        scale = min(1.25, max(0.05, (avail - tit)) / nat) if nat else 1.0
        if scale < 0.5:
            pl.warns.append(f"{se['id']}: vẽ quá nhiều cho câu ngắn (phải vẽ nhanh x{1 / scale:.1f}), nên chia bớt hoặc dùng pop")
        t = t0
        for e in seq:
            if e.predrawn:
                e.schedule(S - 1, 0.01); continue
            dur = e.cost * (1.0 if e.is_title else scale)
            e.schedule(t, dur); t += dur + GAP_EL * (1.0 if e.is_title else scale)
        pl.elems += seq
        # máy quay
        pl.cam.append((S, se.get("camera"), [e.bbox_units() for e in new_here if not e.is_title and not e.pop], D))
        # nhấn mạnh theo mốc từ
        for em in se.get("emphasis") or []:
            kind = chuan(em.get("type"), EMPH, "khoanh_tron"); word = em.get("word", "")
            tw = _word_time(se, word)
            if tw is None:
                pl.warns.append(f"{se['id']}: không thấy từ '{word}' trong lời đọc để nhấn mạnh; nhấn ở giữa câu")
                tw = (se.get("_lead", 0) + D * 0.45)
            tgt = None; tv = em.get("target")
            frame_items = [e for e in pl.elems if not e.is_title and not isinstance(e, CharE3) and e.tag]
            if isinstance(tv, int) and 0 <= tv < len(se.get("draw", [])):
                tgt = next((e for e in seq if e.tag == ("draw", k, tv)), None)
            elif isinstance(tv, str):
                tgt = next((e for e in reversed(frame_items) if e.el.get("id") == tv), None)
            if tgt is None and word:
                nw_ = NV.khong_dau(word)
                tgt = next((e for e in reversed(frame_items) if e.kind in ("text", "count") and
                            nw_ in NV.khong_dau(e.el.get("text", ""))), None)
            if tgt is None:
                cands = [e for e in seq if not e.is_title and e.kind in ("strokes", "character")] or \
                        [e for e in frame_items if e.kind == "strokes"]
                if cands:
                    tgt = max(cands, key=lambda e: (e.bbox_units()[2] - e.bbox_units()[0]) * (e.bbox_units()[3] - e.bbox_units()[1]))
            if tgt is None:
                pl.warns.append(f"{se['id']}: không có hình nào để nhấn mạnh từ '{word}'"); continue
            Tw = S + tw
            # hình được nhấn phải vẽ xong trước lúc đọc tới từ: dồn lịch các phần tử đứng trước nó
            if tgt in seq and tgt.te > Tw - 0.04 and not tgt.predrawn:
                idx = seq.index(tgt); before = [e for e in seq[:idx + 1] if not e.predrawn]
                st0 = before[0].ts; tot = tgt.te - st0; room = max(0.25, Tw - 0.04 - st0)
                f_ = room / tot if tot > 0 else 1
                if f_ < 1:
                    tt = st0
                    for e in before:
                        dd = (e.te - e.ts) * f_; e.schedule(tt, dd); tt += dd + GAP_EL * f_
                    for e in seq[idx + 1:]:
                        if not e.predrawn:
                            dd = e.te - e.ts; e.schedule(tt, dd); tt += dd + GAP_EL
            bb = tgt.bbox_units() if not isinstance(tgt, CharE3) else (
                tgt.c[0] - tgt.size * 0.3, tgt.c[1] - tgt.size * 0.55, tgt.c[0] + tgt.size * 0.3, tgt.c[1] + tgt.size * 0.5)
            el = _emph_el(kind, bb, ctx)
            if el["type"] == "_parts":
                el = _parts_el(el, ctx, rng)
            e = E3(el, ctx, rng); e.is_emph = True
            e.schedule(Tw, e.cost if not e.pop else POP)
            pl.elems.append(e); pl.events.append(Tw)
            lag = math.ceil(Tw * FPS - 1e-9) / FPS - Tw
            pl.logs.append({"sid": se["id"], "word": word, "type": kind, "t_word": round(Tw, 3),
                            "t_ve": round(Tw + lag, 3), "lech": round(lag, 3), "auto": bool(em.get("_auto"))})
            pl.sfx.append({"t": round(Tw, 3), "loai": "ting" if kind != "cham_than" else "bup", "vol": 0.45})
        # cảm xúc: đổi mặt nhân vật + ký hiệu truyện tranh
        chars_now = [c for c in pl.chars.values() if c.remove_at is None]
        if expr and chars_now and not (isinstance(se.get("character"), dict) and se["character"].get("expression")):
            ch = chars_now[-1]
            if ch not in new_here and ch.add_change(S + 0.15, expr):
                pl.events.append(S + 0.15)
        if sym:
            if chars_now:
                ch = chars_now[-1]; size = max(60, ch.size * 0.26)
                hx, hy = ch.face_center(); r = ch.size * 0.3; chb = tuple(ch.bbox_units())
                cands = [(hx + r, hy - r * 0.9), (hx - r, hy - r * 0.9), (hx, hy - r * 1.35), (hx + r * 1.2, hy)]

                def ov(p):
                    x0, y0, x1, y1 = p[0] - size / 2, p[1] - size / 2, p[0] + size / 2, p[1] + size / 2
                    bad = 0 if (lay["left"] < x0 and x1 < lay["right"] and lay["top"] < y0 and y1 < lay["bottom"]) else 1e6
                    return bad + sum(max(0, min(x1, b[2]) - max(x0, b[0])) * max(0, min(y1, b[3]) - max(y0, b[1]))
                                     for _, b in placed if tuple(b) != chb)
                x, y = min(cands, key=ov)
                ts = max(S + 0.3, ch.te if ch in new_here else S + 0.3)
            else:
                mains = [e for e in seq if not e.is_title and e.kind == "strokes"]
                if not mains:
                    mains = [e for e in pl.elems if not e.is_title and e.kind == "strokes"][-1:]
                if mains:
                    b = mains[0].bbox_units(); x, y = min(lay["right"] - 40, b[2]), max(lay["top"] + 30, b[1]); size = 70
                    ts = max(S + 0.35, mains[0].te if mains[0] in seq else 0)
                else:
                    x = None
            if x is not None:
                x = min(lay["right"] - size * 0.5, max(lay["left"] + size * 0.5, x))
                y = min(lay["bottom"] - size * 0.5, max(lay["top"] + size * 0.3, y))
                el = _parts_el({"type": "_parts", "_parts": NV.symbol_parts(sym), "c": [x, y], "size": size,
                                "pop": True, "anim": "shake" if sym in ("!", "gian") else "float", "anim_amp": 0.7}, ctx, rng)
                ts = max(ts, pl.T0 + TR + 0.05)  # không bật ra giữa lúc chuyển cảnh
                e = E3(el, ctx, rng); e.schedule(min(ts, S + D - 0.4), POP); pl.elems.append(e)
                placed.append(({"type": "_sym"}, (x - size / 2, y - size / 2, x + size / 2, y + size / 2)))
                pl.events.append(e.ts); pl.sfx.append({"t": round(e.ts, 3), "loai": "bup", "vol": 0.5})
        for name in se.get("sfx") or []:
            pl.sfx.append({"t": round(S + 0.15, 3), "loai": NV.khong_dau(name), "vol": 0.6})
    # chuyển động phụ: khung nào chưa có thì gắn cho hình chính
    if not any(e.anim for e in pl.elems if not getattr(e, "is_emph", False)):
        cands = [e for e in pl.elems if e.kind == "strokes" and not e.is_title and not e.hl and
                 e.el.get("type") not in ("rect", "line", "arrow", "dots")]
        if cands:
            m = max(cands, key=lambda e: (e.bbox_units()[2] - e.bbox_units()[0]) * (e.bbox_units()[3] - e.bbox_units()[1]))
            nm = str(m.el.get("name", "")).split("_")[0]
            m.anim = ANIM_OF_ICON.get(nm, "float"); m.el = dict(m.el, anim_amp=m.el.get("anim_amp", 0.7))
    if len([a for a in accents if a]) > 3:
        pl.warns.append(f"{sc['id']}: khung dùng {len(accents)} màu nhấn ({', '.join(sorted(accents))}), nên tối đa 3")
    # tay: các quãng đang vẽ
    hw = []
    for e in pl.elems:
        if isinstance(e, CharE3):
            hw += e.hand_windows()
        else:
            w = e.hand_window()
            if w:
                hw.append((w[0], w[1], e.pen_at))
    pl.hand = sorted(hw, key=lambda x: x[0])
    # SFX bút: gộp các quãng tay đang vẽ
    iv = sorted((a, b) for a, b, _ in pl.hand)
    merged = []
    for a, b in iv:
        if merged and a - merged[-1][1] < 0.15:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    for a, b in merged:
        if spec.get("drawing_sfx", False) and b - a > 0.12:
            pl.sfx.append({"t": round(a, 3), "loai": "but_ve", "dur": round(b - a, 3), "vol": 0.28})
    for e in pl.elems:
        if e.pop and not getattr(e, "is_emph", False) and e.kind == "strokes" and e.el.get("type") != "_parts":
            pl.sfx.append({"t": round(e.ts, 3), "loai": "bup", "vol": 0.35})
    if g["trans"] in TRANS_SFX:
        pl.sfx.append({"t": round(pl.T0, 3), "loai": TRANS_SFX[g["trans"]], "vol": 0.55})
        pl.events.append(pl.T0)
    pl.elems.sort(key=lambda e: e.ts)
    return pl


def cam_fn(pl, ctx):
    """Hàm máy quay T -> (zoom, tâm x, tâm y) (px x1)."""
    W, H, u = ctx.W, ctx.H, ctx.u; lay = ctx.lay
    zone = (lay["left"], lay["top"], lay["right"], lay["bottom"])
    full = (1.0, W / 2, H / 2)
    keys = []
    for S, mode, boxes, D in pl.cam:
        mode = chuan(mode, CAMS, "tu_dong") if mode else "tu_dong"
        tgt = keys[-1][1] if (keys and not boxes and mode == "tu_dong") else full; pan = None
        if boxes and mode != "zoom_out" and mode != "tinh":
            b = strokes_box_union(boxes); bw, bh = b[2] - b[0], b[3] - b[1]
            cx, cy = (b[0] + b[2]) / 2 * u, (b[1] + b[3]) / 2 * u
            zh = zone[3] - zone[1]; zw = zone[2] - zone[0]
            small = bh < 0.42 * zh and bw < 0.6 * zw
            if mode == "zoom_in" or (mode == "tu_dong" and small):
                zmax = 1.45 if mode == "zoom_in" else 1.28
                z = max(1.08, min(zmax, 0.7 * min(zw / max(1, bw), zh / max(1, bh))))
                tgt = (z, cx, cy)
            elif mode == "pan":
                tgt = (1.18, cx, cy); pan = (b[0] * u, b[2] * u)
        keys.append((S, tgt, pan, D, mode))
    T0, T1 = pl.T0, pl.T1
    start = full
    if pl.g["gi"] == 0:
        pre = [e for e in pl.elems if e.predrawn]
        if pre:
            b = pre[0].bbox_units(); start = (1.22, (b[0] + b[2]) / 2 * u, (b[1] + b[3]) / 2 * u)

    def clamp(z, cx, cy):
        hw, hh = W / (2 * z), H / (2 * z)
        return z, min(max(cx, hw), W - hw), min(max(cy, hh), H - hh)

    def at(T):
        cur = start; prev_end = T0
        for i, (S, tgt, pan, D, mode) in enumerate(keys):
            if T < S:
                break
            dur = 1.1 if (i == 0 and pl.g["gi"] == 0) else 0.6
            k = ease((T - S) / dur)
            t2 = tgt
            if pan:
                pk = ease((T - S) / max(0.5, D)); t2 = (tgt[0], pan[0] + (pan[1] - pan[0]) * pk, tgt[2])
            cur = tuple(c + (t - c) * k for c, t in zip(cur, t2)) if T < S + dur else t2
        # cuối khung: lùi ra toàn cảnh
        k = ease((T - (T1 - 0.7)) / 0.6)
        if k > 0:
            cur = tuple(c + (f - c) * k for c, f in zip(cur, full))
        return clamp(cur[0], cur[1], cur[2])
    return at


def hand_fn(pl, ctx):
    items = pl.hand; W, H = ctx.W, ctx.H; rest = np.array([W * 1.15, H * 1.05])

    def at(T):
        if ctx.hand == "tat" or not items:
            return None
        prev = None
        for i, (a, b, fn) in enumerate(items):
            if a <= T < b:
                p, c = fn(T); return p, c
            if b <= T:
                prev = (b, fn)
        nxt = next(((a, fn) for a, b, fn in items if a > T), None)
        if prev and nxt and nxt[0] - prev[0] <= 0.7:
            p0, c = prev[1](prev[0] - 1e-4); p1, _ = nxt[1](nxt[0])
            k = ease((T - prev[0]) / max(1e-6, nxt[0] - prev[0])); return p0 * (1 - k) + p1 * k, c
        if prev and T - prev[0] < 0.35:
            p0, c = prev[1](prev[0] - 1e-4); k = ease((T - prev[0]) / 0.35); return p0 * (1 - k) + rest * k, c
        if nxt and nxt[0] - T < 0.35:
            p1, c = nxt[1](nxt[0]); k = ease(1 - (nxt[0] - T) / 0.35); return rest * (1 - k) + p1 * k, c
        return None
    return at


class Canvas3:
    def __init__(self, kind, W, H):
        self.W, self.H = W, H; p2, p1 = paper(kind, W, H)
        self.c2 = p2.copy(); self.c1 = p1.copy()

    def bake(self, e):
        lay, x, y = e.final2, e.fx, e.fy
        if e.hl:
            paste_multiply(self.c2, lay, x, y, 0.75)
        else:
            self.c2.paste(lay, (x, y), lay)
        x0, y0 = max(0, x // 2 * 2), max(0, y // 2 * 2)
        x1, y1 = min(self.W * SS, x + lay.width + 2), min(self.H * SS, y + lay.height + 2)
        x1 -= (x1 - x0) % 2; y1 -= (y1 - y0) % 2
        if x1 > x0 and y1 > y0:
            self.c1.paste(self.c2.crop((x0, y0, x1, y1)).reduce(SS), (x0 // 2, y0 // 2))


def still_of(pl, ctx, T=None):
    """Khung cuối của một khung (không máy quay, không tay), các hình sống ở tư thế nghỉ."""
    global REMAP
    REMAP = DARK_MAP if pl.g["paper"] == "giay_toi" else {}
    cv = Canvas3(pl.g["paper"], ctx.W, ctx.H)
    for e in pl.static:
        e.finish(); cv.bake(e); e.state = 3
    live = []
    for e in pl.elems:
        if e.remove_at is not None:
            continue
        e.finish()
        if e.anim or isinstance(e, CharE3):
            live.append(e)
        else:
            cv.bake(e); e.state = 3
    im = cv.c1.copy()
    for e in live:
        e.composite(im, pl.T1 if T is None else T, still=True)
    return im


def focus_of(pl, ctx):
    """Điểm zoom xuyên: mắt nhân vật nếu có, không thì tâm hình lớn nhất."""
    u = ctx.u
    chars = [c for c in pl.chars.values() if c.remove_at is None]
    if chars:
        x, y = chars[-1].face_center(); return x * u, y * u
    cands = [e for e in pl.elems if e.kind == "strokes" and not e.is_title]
    if cands:
        e = max(cands, key=lambda e: (e.bbox_units()[2] - e.bbox_units()[0]) * (e.bbox_units()[3] - e.bbox_units()[1]))
        b = e.bbox_units(); return (b[0] + b[2]) / 2 * u, (b[1] + b[3]) / 2 * u
    return ctx.W / 2, ctx.H / 2


def render_group(job):
    """Tiến trình con: vẽ một khung ra một đoạn mp4. Trả về ảnh cuối, SFX, nhật ký."""
    setup()
    t_start = time.time()
    spec, groups, gi = job["spec"], job["groups"], job["gi"]
    W, H = job["W"], job["H"]
    ctx = Ctx(spec, job["base_dir"], W, H)
    old = focus = None
    c0, c1 = job.get("c0", 0), job.get("c1", groups[gi]["n"])
    TRf = (TR_SCENE if groups[gi]["scene_start"] else TR_CLEAR) * FPS
    if groups[gi]["trans"] and groups[gi]["trans"] != "cat" and gi > 0 and c0 < TRf:
        ppl = build_group(spec, groups, gi - 1, ctx)
        old = still_of(ppl, ctx); focus = focus_of(ppl, ctx)
    pl = build_group(spec, groups, gi, ctx)
    if job.get("still_only"):
        final = still_of(pl, ctx)
        return {"gi": gi, "c0": 0, "final": final.tobytes(), "size": final.size, "sfx": pl.sfx, "logs": pl.logs,
                "warns": pl.warns, "trans": pl.g["trans"], "events": sorted(pl.events),
                "exprs": sorted({x for c in pl.chars.values() for x in c.expressions()}),
                "chars": {}, "anims": 0, "secs": time.time() - t_start}
    cv = Canvas3(pl.g["paper"], W, H)
    for e in pl.static:
        e.finish(); cv.bake(e); e.state = 3
    for e in pl.elems:
        if e.predrawn:
            e.finish(pl.T0)
            e.td = pl.T0 - 1
    cam = cam_fn(pl, ctx); hand = hand_fn(pl, ctx)
    proc = q = wt = None; werr = []
    if job.get("out"):
        cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
               "-i", "-", "-c:v", "libx264", "-preset", "ultrafast", "-crf", str(job.get("crf", 18)), "-pix_fmt",
               "yuv420p", "-g", str(FPS * 2), "-threads", "1", job["out"]]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        q = queue.Queue(maxsize=6)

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
    elems = pl.elems; tstate = {}; n = pl.g["n"]; f0 = pl.g["f0"]
    motion_frames = 0
    for i in range(c0, c1):  # đoạn giữa khung: lần lặp đầu tự "tua" mọi phần tử tới thời điểm c0
        T = (f0 + i) / FPS
        for e in elems:
            if e.state < 2 and T >= e.ts:
                e.advance(T)
        for e in elems:
            if e.can_bake(T):
                cv.bake(e); e.state = 3
        im = cv.c1.copy()
        for e in elems:
            if 1 <= e.state <= 2:
                e.composite(im, T)
        z, cx, cy = cam(T)
        if z > 1.002:  # máy quay đang zoom/pan (z = 1 thì khung đứng yên, không tốn công phóng ảnh)
            bw, bh = W / z, H / z; x0, y0 = cx - bw / 2, cy - bh / 2
            im = im.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + bw, y0 + bh))
        else:
            x0 = y0 = 0.0
        hp = hand(T)
        if hp is not None:
            (px, py), pc = hp
            hpp = hand(T - 0.1)
            vx = (px - hpp[0][0]) if hpp else 0.0
            tilt = max(-12.0, min(12.0, -vx / (W * 0.04) * 6))
            paste_hand(im, ctx.hand, ((px - x0) * z, (py - y0) * z), pc, tilt, W)
        if old is not None and T < pl.T0 + pl.TR:
            im = transition(pl.g["trans"], old, im, (T - pl.T0) / pl.TR, ctx, tstate, focus)
        if q is not None:
            q.put(im.tobytes())
    if proc:
        q.put(None); wt.join()
        if proc.wait() != 0 or werr:
            raise Loi(f"FFmpeg lỗi khi xuất đoạn hình khung {gi + 1}.")
    first, last = c0 == 0, c1 >= n
    final = still_of(pl, ctx) if last else None
    exprs = sorted({x for c in pl.chars.values() for x in c.expressions()})
    anims = sum(1 for e in pl.elems if e.anim or isinstance(e, CharE3))
    return {"gi": gi, "c0": c0, "final": final.tobytes() if final else None, "size": final.size if final else None,
            "sfx": pl.sfx if first else [], "logs": pl.logs if first else [],
            "warns": pl.warns if first else [], "trans": pl.g["trans"], "events": sorted(pl.events) if first else [],
            "exprs": exprs,
            "chars": {c.cid: {"pose": c.pose, "ao": c.app["ao"], "toc": c.app["toc"]} for c in pl.chars.values()},
            "anims": anims, "secs": time.time() - t_start}


# ---------------------------------------------------------------- giọng trước, hình sau
def time_sentences(spec, work, use_voice=True, quiet=False):
    """Độ dài từng câu theo giọng thật (Edge-TTS, có cache trong _tam) hoặc ước tính nếu không có mạng."""
    lang = spec["language"]; G.CUR_LANG = lang
    a = types.SimpleNamespace(engine="edge", voice=spec["voice"], rate=spec["rate"], cam_xuc=bool(spec.get("cam_xuc")))
    sents = [se for sc in spec["scenes"] for se in sc["sentences"]]
    ok = False
    if use_voice:
        os.makedirs(work, exist_ok=True)
        try:
            if a.cam_xuc:
                G.tu_dong_giong(sents)
            G.edge_all(sents, work, a.voice, a.rate, a.cam_xuc); ok = True
        except Loi as ex:
            print(f"\n  [!] Chưa tạo được giọng ({str(ex).splitlines()[0]}).\n"
                  "      Vẽ theo thời lượng ƯỚC TÍNH; khi ghép giọng tool sẽ co giãn hình như bản 2.")
    f = 0
    for sc in spec["scenes"]:
        ss = sc["sentences"]
        for k, se in enumerate(ss):
            lead = G.LEAD if k == 0 else 0.0
            if k == len(ss) - 1:
                tail = G.TAIL
            else:
                tail = G.GAP_HOI if a.cam_xuc and G.hien_thi(se["text"]).endswith("?") else G.GAP_SENT
            if ok:
                pcm, words = G.load_voice(se, a, work, None); vd = G.secs(pcm)
            else:
                vd = V.est_voice(se["text"], spec["rate"], lang, se.get("giong"))
                words = G.even_words(G.hien_thi(se["text"]), vd)
            D = max(lead + vd + tail, float(se.get("min_dur", 0)))
            se["_n"] = max(1, int(round(D * FPS))); se["_f0"] = f; f += se["_n"]
            se["_lead"] = lead; se["_voice"] = round(vd, 3)
            se["_words"] = [{"w": w["w"], "s": round(lead + w["s"], 3), "e": round(lead + w["e"], 3)} for w in words]
    spec["_timing"] = "exact" if ok else "uoc_tinh"
    return ok


def content_checks(spec, logs, events_all):
    """Kiểm tra kịch bản theo khung giữ chân người xem (chỉ cảnh báo, không chặn)."""
    w = []; lang = spec["language"]
    sents = [se for sc in spec["scenes"] for se in sc["sentences"]]
    lo, hi = (6, 18) if lang == "vi" else (6, 22)
    for se in sents:
        n = len(G.speak_text(se["text"]).split())
        if n < lo or n > hi:
            w.append(f"{se['id']}: câu {n} từ (nên {lo}–{hi} từ)")
    s0 = sents[0]
    hook_end = (s0["_f0"] + s0["_n"]) / FPS
    if s0.get("_voice", 0) + s0.get("_lead", 0) > 3.2:
        w.append(f"Hook (câu 1) đọc hết {s0['_voice'] + s0['_lead']:.1f} s, nên dưới 3 s")
    if not G.hien_thi(sents[-1]["text"]).rstrip().endswith("?"):
        w.append("Câu cuối chưa phải câu hỏi mời bình luận")
    total = (sents[-1]["_f0"] + sents[-1]["_n"]) / FPS
    if spec["format"] == "9:16" and not (45 <= total <= 75):
        w.append(f"Độ dài {total:.0f} s, nên 45–75 s")
    ev = sorted(set([0.0] + [round(e, 2) for e in events_all] + [total]))
    gaps = [(b - a, a) for a, b in zip(ev, ev[1:])]
    big = [(d, a) for d, a in gaps if d > 8.0]
    for d, a in big:
        w.append(f"Quãng {a:.0f}s–{a + d:.0f}s ({d:.0f} s) không có điểm bất ngờ (chuyển cảnh, nhấn mạnh, cảm xúc); nên 5–8 s một lần")
    if any(re.search(r"\d", se["text"]) for se in sents) and not spec.get("sources"):
        w.append('Kịch bản có số liệu nhưng chưa ghi "sources" (nguồn để kiểm tra)')
    return w, hook_end, total, max([d for d, _ in gaps] or [0])


def write_package3(spec, out_dir, W, H, res, groups, render_secs):
    scenes = []
    for sc in spec["scenes"]:
        ss = sc["sentences"]
        for se in ss:
            se["v_start"] = round(se["_f0"] / FPS, 3); se["v_end"] = round((se["_f0"] + se["_n"]) / FPS, 3)
        scenes.append({"id": sc["id"], "title": sc.get("title", ""), "paper": sc["paper"], "start": ss[0]["v_start"],
                       "end": ss[-1]["v_end"], "draw_end": ss[-1]["v_end"],
                       "sentences": [{"id": se["id"], "text": se["text"], "v_start": se["v_start"], "v_end": se["v_end"],
                                      **({"emotion": se["emotion"]} if se.get("emotion") else {}),
                                      **({"giong": se["giong"]} if se.get("giong") else {})} for se in ss]})
    sfx = sorted([x for r in res for x in r["sfx"]], key=lambda x: x["t"])
    meta = {"version": 3, "sync": "sentence", "timing": spec["_timing"], "language": spec["language"],
            "title": spec.get("title", ""), "nguon": spec.get("nguon", ""), "voice": spec["voice"], "rate": spec["rate"],
            "cam_xuc": spec.get("cam_xuc", False), "drawing_sfx": spec.get("drawing_sfx", False),
            "fps": FPS, "width": W, "height": H,
            "video": "video_khong_tieng.mp4", "sub_margin": SUB_MARGIN.get(spec["format"]),
            "vung_an_toan": {"tren": 220, "duoi": 380, "phai": 140} if spec["format"] == "9:16" else None,
            "sfx": sfx, "nhan_manh": [x for r in res for x in r["logs"]],
            "chuyen_canh": [{"t": round(g["f0"] / FPS, 3), "kieu": g["trans"]} for g in groups if g["trans"]],
            "nhan_vat": {k: v for r in res for k, v in r["chars"].items()},
            "bieu_cam": sorted({x for r in res for x in r["exprs"]}),
            "chuyen_dong_phu": {spec["scenes"][g["si"]]["id"]: 0 for g in groups},
            "thoi_gian_ve": round(render_secs, 1), "sources": spec.get("sources", []), "scenes": scenes}
    for g, r in zip(groups, res):
        meta["chuyen_dong_phu"][spec["scenes"][g["si"]]["id"]] += r["anims"]
    with open(os.path.join(out_dir, "kich_ban.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    lines = ["# Lời đọc. Có thể sửa chữ sau [mã câu]; giữ nguyên mã.", ""]
    for i, sc in enumerate(spec["scenes"], 1):
        lines.append(f"# Cảnh {i}: {sc.get('title', '')}")
        lines += [f"[{se['id']}] {se['text']}" for se in sc["sentences"]] + [""]
    if spec.get("sources"):
        lines.append("# NGUỒN SỐ LIỆU (để kiểm tra):")
        for s in spec["sources"]:
            lines.append(f"#   - {s if isinstance(s, str) else json.dumps(s, ensure_ascii=False)}")
    with open(os.path.join(out_dir, "kich_ban.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return meta


def finals_dict(spec, groups, res):
    finals = {}; cnt = {}
    for g, r in zip(groups, res):
        sid = spec["scenes"][g["si"]]["id"]
        im = Image.frombytes("RGB", tuple(r["size"]), r["final"])
        last = g is groups[-1] or groups[g["gi"] + 1]["si"] != g["si"]
        if last:
            finals[sid] = im
        else:
            cnt[sid] = cnt.get(sid, 0) + 1; finals[f"{sid}.{cnt[sid]}"] = im
    return finals


def chunks_of(groups, workers, only=None):
    """Chia các khung thành đoạn ~2–3 giây cho các tiến trình làm đều tay. Đoạn đầu khung chứa trọn chuyển cảnh."""
    sel = [g for g in groups if only is None or g["gi"] in only]
    tot = sum(g["n"] for g in sel) or 1
    ch = max(45, int(math.ceil(tot / (workers * 2.2))))
    out = []
    for g in sel:
        n = g["n"]; first = int((TR_SCENE if g["scene_start"] else TR_CLEAR) * FPS) + 2 if g["trans"] else 0
        cuts = [0]
        while n - cuts[-1] > ch * 1.4:
            cuts.append(cuts[-1] + max(ch, first if len(cuts) == 1 else 0))
        cuts.append(n)
        out += [(g["gi"], a, b) for a, b in zip(cuts, cuts[1:])]
    return out


def run_groups(spec, groups, base_dir, W, H, seg_dir=None, workers=None, crf=18, only=None, still_only=False):
    """Vẽ các khung song song. Trả về (kết quả theo khung, danh sách file đoạn theo thứ tự)."""
    # số tiến trình = số nhân thật (máy có siêu phân luồng: một nửa số luồng); nhiều hơn chỉ tranh nhau CPU với ffmpeg
    workers = workers or max(1, min(len(groups) * 4, (os.cpu_count() or 2) // 2, 8))
    if still_only:
        parts = [(g["gi"], 0, g["n"]) for g in groups if only is None or g["gi"] in only]
    else:
        parts = chunks_of(groups, workers, only)
    jobs = []
    for gi, c0, c1 in parts:
        out = os.path.join(seg_dir, f"k{gi:03d}_{c0:05d}.mp4") if seg_dir else None
        jobs.append({"spec": spec, "groups": groups, "gi": gi, "c0": c0, "c1": c1, "W": W, "H": H,
                     "base_dir": base_dir, "out": out, "crf": crf, "still_only": still_only})
    workers = min(workers, len(jobs))
    print(f"  Vẽ {len({j['gi'] for j in jobs})} khung, chia {len(jobs)} đoạn, {workers} tiến trình song song...", flush=True)
    rs = []; done = 0
    if workers == 1:
        for j in jobs:
            rs.append(render_group(j)); done += 1
            print(f"\r  Vẽ hình    [{'#' * int(28 * done / len(jobs)):<28}] {done}/{len(jobs)}", end="", flush=True)
    else:
        from concurrent.futures import as_completed
        with ProcessPoolExecutor(workers) as ex:
            for fu in as_completed([ex.submit(render_group, j) for j in jobs]):
                rs.append(fu.result()); done += 1
                print(f"\r  Vẽ hình    [{'#' * int(28 * done / len(jobs)):<28}] {done}/{len(jobs)}", end="", flush=True)
    print()
    by = {}
    for r in sorted(rs, key=lambda r: (r["gi"], r["c0"])):
        m = by.setdefault(r["gi"], {**r, "secs": 0.0})
        if r["c0"]:
            for k in ("sfx", "logs", "warns", "events"):
                m[k] = m[k] + r[k]
        if r["final"] is not None:
            m["final"], m["size"] = r["final"], r["size"]
        m["secs"] += r["secs"]
    segs = [j["out"] for j in sorted(jobs, key=lambda j: (j["gi"], j["c0"]))]
    return [by[k] for k in sorted(by)], segs


def concat(segs, out):
    lst = out + ".ds.txt"
    with open(lst, "w", encoding="utf-8") as f:
        f.write("".join(f"file '{os.path.abspath(s)}'\n" for s in segs))
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out],
                       capture_output=True, text=True)
    os.remove(lst)
    if r.returncode != 0:
        raise Loi(f"FFmpeg lỗi khi nối các đoạn hình:\n{r.stderr[-800:]}")


def prepare(spec, out_dir, use_voice=True):
    setup()
    normalize(spec)
    work = os.path.join(out_dir, "_tam")
    time_sentences(spec, work, use_voice)
    groups, twarns = make_groups(spec)
    return groups, twarns


def print_report(spec, res, groups, twarns, content=True):
    warns = twarns + [w for r in res for w in r["warns"]]
    events = [e for r in res for e in r["events"]]
    cw = content_checks(spec, [x for r in res for x in r["logs"]], events)[0] if content else []
    for w in warns:
        print("  [!] " + w)
    for w in cw:
        print("  [kịch bản] " + w)
    kinds = [g["trans"] for g in groups if g["trans"]]
    logs = [x for r in res for x in r["logs"]]
    exprs = sorted({x for r in res for x in r["exprs"]})
    print(f"  Chuyển cảnh: {len(kinds)} lần, {len(set(kinds))} kiểu ({', '.join(kinds) or 'không có'})")
    if logs:
        print(f"  Nhấn mạnh: {len(logs)} lần, lệch tối đa {max(x['lech'] for x in logs) * 1000:.0f} ms so với giọng đọc")
    if exprs:
        print(f"  Biểu cảm nhân vật: {len(exprs)} ({', '.join(exprs)})")
    return warns + cw


def main_v3(a, spec, spec_path):
    """Gọi từ ve_video.main khi ve.json là bản 3."""
    setup()
    base = os.path.dirname(spec_path); W, H = V.FORMATS[spec["format"]]
    ten = V.ten_goi(spec, spec_path)
    if a.xem_truoc:
        groups, tw = prepare(spec, os.path.join(base, "_xem_truoc_tam"), use_voice=False)
        shutil.rmtree(os.path.join(base, "_xem_truoc_tam"), ignore_errors=True)
        res, _ = run_groups(spec, groups, base, W, H, still_only=True)
        print_report(spec, res, groups, tw)
        V.contact_sheet(finals_dict(spec, groups, res), a.xem_truoc, W, H)
        print(f"Xem trước: {a.xem_truoc}  (ảnh cuối mỗi khung; thời lượng ước tính)")
        return
    out = os.path.abspath(a.out) if a.out else (os.path.dirname(spec_path) if a.chi_thumbnail else
                                                  os.path.join(ROOT, "file_yeu_cau", ten))
    if a.chi_thumbnail:
        groups, tw = prepare(spec, out, use_voice=os.path.isdir(os.path.join(out, "_tam")))
        res, _ = run_groups(spec, groups, base, W, H, still_only=True)
        thumb(spec, groups, res, os.path.join(out, "thumbnail.png"), W, H)
        print(f"Đã tạo lại {os.path.join(out, 'thumbnail.png')}")
        return
    if getattr(a, "xem_thu", False):
        return xem_thu(spec, spec_path, out, getattr(a, "canh", None))
    if not spec.get("post"):
        print('  [!] ve.json chưa có mục "post" (tiêu đề, mô tả, hashtag): sẽ không có file đăng bài.')
    os.makedirs(out, exist_ok=True)
    print(f"Vẽ gói (bản 3): {out}\n  {len(spec['scenes'])} cảnh, {sum(len(s['sentences']) for s in spec['scenes'])} câu, "
          f"khung {spec['format']}")
    t_voice = time.time()
    groups, tw = prepare(spec, out, use_voice=not getattr(a, "khong_giong", False))
    print(f"  Thời lượng theo {'giọng thật' if spec['_timing'] == 'exact' else 'ước tính'} "
          f"({time.time() - t_voice:.0f} s), {len(groups)} khung")
    t0 = time.time()
    import tempfile  # đoạn hình tạm để ở ổ hệ thống (ghi nhanh hơn ổ Windows khi chạy trong WSL)
    seg_dir = tempfile.mkdtemp(prefix="ve3_doan_")
    res, segs = run_groups(spec, groups, base, W, H, seg_dir)
    vid = os.path.join(out, "video_khong_tieng.mp4")
    concat(segs, vid)
    shutil.rmtree(seg_dir, ignore_errors=True)
    secs = time.time() - t0
    print(f"  Vẽ hình xong: {groups[-1]['f0'] / FPS + groups[-1]['n'] / FPS:.0f} s video, mất {secs:.1f} giây")
    print_report(spec, res, groups, tw)
    write_package3(spec, out, W, H, res, groups, secs)
    finals = finals_dict(spec, groups, res)
    thumb(spec, groups, res, os.path.join(out, "thumbnail.png"), W, H, finals)
    V.contact_sheet(finals, os.path.join(out, "_xem_truoc.png"), W, H)
    if os.path.normpath(os.path.dirname(spec_path)) != os.path.normpath(out):
        with open(os.path.join(out, "ve.json"), "w", encoding="utf-8") as f:
            json.dump(json.load(open(spec_path, encoding="utf-8-sig")), f, ensure_ascii=False, indent=1)
    total = (groups[-1]["f0"] + groups[-1]["n"]) / FPS
    print(f"XONG gói {ten}: {total:.0f} giây ({'khớp đúng giọng, ghép không cần co giãn' if spec['_timing'] == 'exact' else 'ước tính'}).")
    print(f"GOI={out}")


def thumb(spec, groups, res, path, W, H, finals=None):
    global REMAP
    finals = finals or finals_dict(spec, groups, res)
    th = spec.get("thumbnail") if isinstance(spec.get("thumbnail"), dict) else {}
    sid = str(th.get("scene") or spec["scenes"][0]["id"])
    base, _, idx = sid.partition(".")
    gs = [g for g in groups if spec["scenes"][g["si"]]["id"] == base] or groups[:1]
    g = gs[min(len(gs), int(idx)) - 1] if idx.isdigit() else gs[-1]
    kind = g["paper"]
    saved = V._paper.get((W, H)); REMAP = {}
    V._paper[(W, H)] = paper(kind, W, H)
    try:
        V.make_thumbnail(spec, finals, path, W, H)
    finally:
        if saved:
            V._paper[(W, H)] = saved
        else:
            V._paper.pop((W, H), None)


# ---------------------------------------------------------------- trang xem thử
def xem_thu(spec, spec_path, out, canh=None):
    """Vẽ nhanh từng cảnh (nửa độ phân giải, có giọng) + trang xem_thu.html, không cần vẽ cả video."""
    base = os.path.dirname(spec_path); W, H = V.FORMATS[spec["format"]]; W2, H2 = W // 2, H // 2
    os.makedirs(out, exist_ok=True)
    groups, tw = prepare(spec, out)
    want = set(canh.split(",")) if canh else None
    sel = [g for g in groups if not want or spec["scenes"][g["si"]]["id"] in want]
    d = os.path.join(out, "_xem_thu"); os.makedirs(d, exist_ok=True)
    t0 = time.time()
    res_sel, segs_all = run_groups(spec, groups, base, W2, H2, d, crf=24, only={g["gi"] for g in sel})
    a = types.SimpleNamespace(engine="edge", voice=spec["voice"], rate=spec["rate"], cam_xuc=bool(spec.get("cam_xuc")))
    cards = []
    for sc in spec["scenes"]:
        gs = [g for g in sel if g["si"] == spec["scenes"].index(sc)]
        if not gs:
            continue
        segs = [x for x in segs_all if any(os.path.basename(x).startswith(f"k{g['gi']:03d}_") for g in gs)]
        vid = os.path.join(d, f"{sc['id']}.mp4"); tmp = vid + ".hinh.mp4"; concat(segs, tmp)
        # tiếng của cảnh
        pcm = bytearray()
        for k, se in enumerate(sc["sentences"]):
            if spec["_timing"] == "exact":
                p, _ = G.load_voice(se, a, os.path.join(out, "_tam"), None)
            else:
                p = b""
            seg = G.silence(se["_lead"]) + p
            n_s = int(round(se["_n"] / FPS * G.SR)) * 2
            seg = (bytes(seg) + G.silence(se["_n"] / FPS))[:n_s]; pcm += seg
        wav = vid + ".wav"
        import wave as _w
        with _w.open(wav, "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(G.SR); wf.writeframes(bytes(pcm))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-i", wav, "-c:v", "copy", "-c:a", "aac", "-shortest",
                        vid], check=True)
        os.remove(tmp); os.remove(wav)
        for s in segs:
            os.remove(s)
        t_sc = sc["sentences"][0]["_f0"] / FPS
        cards.append((sc, os.path.basename(vid), [(se["id"], se["text"], se["_f0"] / FPS - t_sc) for se in sc["sentences"]]))
    html = ["<!DOCTYPE html><html lang='vi'><head><meta charset='utf-8'><title>Xem thử: " + (spec.get("title") or "") +
            "</title><style>body{font-family:system-ui,sans-serif;background:#222;color:#eee;margin:20px}"
            ".g{display:flex;flex-wrap:wrap;gap:18px}.c{background:#333;border-radius:10px;padding:12px;width:300px}"
            "video{width:100%;border-radius:6px;background:#000}h3{margin:4px 0 8px}li{cursor:pointer;margin:4px 0;"
            "font-size:14px}li:hover{color:#ffd400}small{color:#aaa}</style></head><body>",
            f"<h1>{spec.get('title', '')}</h1><p><small>Nửa độ phân giải, có giọng đọc. Bấm vào câu để tua tới câu đó. "
            f"Vẽ trong {time.time() - t0:.0f} giây.</small></p><div class='g'>"]
    for sc, vid, ss in cards:
        html.append(f"<div class='c'><h3>{sc['id']}: {sc.get('title', '')}</h3><small>giấy: {sc['paper']}</small>"
                    f"<video id='{sc['id']}' src='_xem_thu/{vid}' controls preload='metadata'></video><ol>")
        for sid, text, t in ss:
            html.append(f"<li onclick=\"var v=document.getElementById('{sc['id']}');v.currentTime={t:.2f};v.play()\">"
                        f"<small>{t:4.1f}s</small> {text}</li>")
        html.append("</ol></div>")
    html.append("</div></body></html>")
    p = os.path.join(out, "xem_thu.html")
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(html))
    print_report(spec, res_sel, sel, tw, content=not want)
    print(f"Trang xem thử: {p}")
    return p
