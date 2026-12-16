#!/usr/bin/env python3
"""
VIDEO TRUYỆN TRANH ĐỘNG (bản 4): truyen.json -> gói video cho ghep_giong.py
==========================================================================
Không còn cây bút vẽ từng nét. Mỗi cảnh là một BỨC TRANH hoàn chỉnh (bối cảnh vẽ bằng code, ảnh của bạn,
hoặc ảnh miễn phí bản quyền tự tìm trên mạng), trong tranh thỉnh thoảng có hành động:
máy quay lia/zoom chậm, cận mặt, nhân vật đi vào, vẫy tay, ôm nhau, khóc, tim bay, mưa rơi, đom đóm...

Chạy (qua ve_video.py / lam_video.py khi file có "version": 4 hoặc "kieu": "truyen"):
    python lam_video.py truyen.json                 làm trọn: tạo giọng, vẽ, ghép giọng, chuyển sang file_thanh_qua
    python ve_video.py truyen.json --xem-truoc a.png  ảnh xem trước mỗi cảnh (vài giây, không cần mạng)

Mô tả đầy đủ các trường: tool_ghep_giong/TRUYEN.md
"""
import json, math, os, re, shutil, subprocess, sys, tempfile, time, types, zlib
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

TOOL_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOL_DIR)
sys.path.insert(0, TOOL_DIR)
import ghep_giong as G  # noqa: E402
from ghep_giong import Loi  # noqa: E402
import ve_video as V  # noqa: E402
import nhan_vat as NV  # noqa: E402
import canh_ve as CV  # noqa: E402

FPS = 30
TR = 0.6                    # giây chuyển cảnh
MARGIN = 110                # lề ảnh nền quanh khung (đơn vị) để máy quay lia
CHUNK = 270                 # số khung hình mỗi đoạn vẽ song song
SUB_MARGIN = {"9:16": 400, "16:9": 70}
SUB_SIZE = {"9:16": 64, "16:9": 54}
CHAR_SIZE = {"9:16": 380, "16:9": 225}
INK = "#3b2b28"
VOICES = {
    "vi": {"nam": "vi-VN-NamMinhNeural", "nu": "vi-VN-HoaiMyNeural"},
    "en": {"nam": "en-US-AndrewNeural", "nu": "en-US-AvaNeural"},
}
RATE = {"vi": "+10%", "en": "+0%"}
DUR = {"di_vao": 1.6, "di_ra": 1.6, "di_den": 1.4, "chay_den": 0.9, "chay_vao": 1.0, "chay_ra": 1.0,
       "lai_gan": 1.4, "om": 1.4, "nam_tay": 1.2, "vay_tay": 1.8, "nhay": 0.9, "gat_dau": 0.8, "lac_dau": 0.9,
       "run": 1.6, "tim": 2.2, "xuat_hien": 0.6, "bien_mat": 0.6, "quay_lai": 0.0, "khoc": 0.0, "lui_lai": 1.0}
HANH_DONG = {
    "di_vao": "đi vào từ mép (tu: trai/phai, den: x)", "di_ra": "đi ra khỏi khung (ve: trai/phai)",
    "di_den": "đi tới x", "chay_den": "chạy tới x", "chay_vao": "chạy vào", "chay_ra": "chạy ra",
    "lai_gan": "bước lại gần nhân vật 'voi'", "lui_lai": "lùi xa nhân vật 'voi'",
    "om": "ôm nhân vật 'voi' (hai người cùng tiến lại, tim bay)", "nam_tay": "nắm tay nhân vật 'voi'",
    "vay_tay": "vẫy tay", "nhay": "nhảy cẫng lên", "gat_dau": "gật đầu", "lac_dau": "lắc đầu", "run": "run rẩy",
    "khoc": "khóc, nước mắt rơi", "tim": "tim bay trên đầu", "quay_lai": "quay mặt hướng khác",
    "xuat_hien": "hiện ra", "bien_mat": "mờ dần biến mất",
}
_HD_ALIAS = {"walk_in": "di_vao", "enter": "di_vao", "vao": "di_vao", "walk_out": "di_ra", "exit": "di_ra",
             "ra": "di_ra", "walk_to": "di_den", "run_to": "chay_den", "approach": "lai_gan", "lai": "lai_gan",
             "hug": "om", "om_chat": "om", "hold_hand": "nam_tay", "wave": "vay_tay", "vay": "vay_tay",
             "jump": "nhay", "nod": "gat_dau", "shake_head": "lac_dau", "tremble": "run", "cry": "khoc",
             "hearts": "tim", "turn": "quay_lai", "appear": "xuat_hien", "hien": "xuat_hien",
             "disappear": "bien_mat", "fade": "bien_mat", "step_back": "lui_lai"}
THOI_TIET = {"mua": "mưa", "tuyet": "tuyết", "la_roi": "lá vàng rơi", "hoa_roi": "cánh hoa anh đào rơi",
             "dom_dom": "đom đóm", "sao": "sao lấp lánh", "": "không"}
HIEU_UNG = {"tim_bay": "tim bay khắp màn hình", "lap_lanh": "lấp lánh", "chop_sang": "chớp trắng",
            "rung": "rung máy quay", "toi_dan": "tối dần (giữ tới hết cảnh)", "sang_dan": "sáng lại"}
LOC = {"hoi_tuong": "hồi tưởng (nâu cũ)", "den_trang": "đen trắng", "mo": "mơ màng (mờ sáng)", "": "không"}
CAMERA = ["tu_dong", "toan_canh", "can_canh[:id]", "can_mat[:id]", "zoom_in", "zoom_out", "pan_trai", "pan_phai", "tinh"]
CHUYEN = {"mo": "mờ chồng", "den": "qua màn đen (thời gian trôi)", "trang": "qua màn trắng (hồi tưởng)",
          "truot": "trượt sang", "cat": "cắt thẳng"}


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def kd(s):
    return NV.khong_dau(s)


# ================================================================ chuẩn hóa truyen.json
def la_truyen(spec):
    return spec.get("version") == 4 or str(spec.get("kieu", "")).lower() in ("truyen", "truyện", "story")


def normalize(spec, base_dir):
    lang = spec["language"]
    fmt = spec["format"]
    spec.setdefault("nghi_cau", 0.2)
    chars = spec.setdefault("characters", {})
    for cid, c in chars.items():
        gioi = kd(c.get("gioi", ""))
        nu = gioi in ("nu", "female", "f", "gai", "con_gai")
        c["_gioi"] = "nu" if nu else "nam"
        c.setdefault("toc", "dai" if nu else "ngan")
        c.setdefault("ao", "pink" if nu else "blue")
        c.setdefault("vay", nu)
    # giọng: người kể + từng nhân vật
    gd = spec.setdefault("giong_doc", {})
    ke = gd.get("ke") or spec["voice"]
    spec["_ke"] = ke if isinstance(ke, dict) else {"voice": ke}
    for cid, c in chars.items():
        g = gd.get(cid)
        if g is None:
            v = VOICES.get(lang, VOICES["vi"])[c["_gioi"]]
            g = {"voice": v}
            if v == spec["_ke"]["voice"]:
                g["pitch"] = 5 if c["_gioi"] == "nam" else 3   # cùng giọng với người kể: cao hơn chút cho khác
        gd[cid] = g if isinstance(g, dict) else {"voice": g}
    for i, sc in enumerate(spec["scenes"], 1):
        sc.setdefault("id", f"s{i:02d}")
        for k, se in enumerate(sc["sentences"], 1):
            se.setdefault("id", f"{sc['id']}_{k:02d}")
            sp = se.get("speaker") or se.get("ai_noi") or se.get("noi")
            se["_sp"] = sp if sp in chars else None
            g = gd.get(sp) if sp in chars else spec["_ke"]
            if sp and sp not in chars and sp not in ("ke", "narrator"):
                print(f"  [!] {se['id']}: speaker '{sp}' không có trong characters, đọc bằng giọng người kể")
            se["voice"] = g.get("voice") or spec["voice"]
            if g.get("pitch"):
                se["pitch_add"] = int(g["pitch"])
            if g.get("rate"):
                se["rate_add"] = int(str(g["rate"]).replace("%", ""))
            se["nghi"] = float(se.get("nghi", spec["nghi_cau"] if k < len(sc["sentences"]) else 0.35))
    # ảnh tìm trên mạng
    need = [sc for sc in spec["scenes"] if isinstance(sc.get("bg"), dict) and sc["bg"].get("tim")]
    if need:
        import tim_anh
        for sc in need:
            try:
                sc["bg"] = tim_anh.giai_quyet(sc["bg"], base_dir, fmt)
            except tim_anh.LoiAnh as ex:
                raise Loi(f"Cảnh {sc['id']}: {ex}")
    spec["_credits"] = [sc["bg"]["_nguon"] for sc in spec["scenes"]
                        if isinstance(sc.get("bg"), dict) and sc["bg"].get("_nguon")]


# ================================================================ thời lượng theo giọng thật
def time_sentences(spec, work, use_voice=True):
    lang = spec["language"]; G.CUR_LANG = lang
    a = types.SimpleNamespace(engine="edge", voice=spec["voice"], rate=spec["rate"], cam_xuc=False)
    sents = [se for sc in spec["scenes"] for se in sc["sentences"]]
    ok = False
    if use_voice:
        os.makedirs(work, exist_ok=True)
        try:
            G.edge_all(sents, work, a.voice, a.rate, False); ok = True
        except Loi as ex:
            print(f"\n  [!] Chưa tạo được giọng ({str(ex).splitlines()[0]}). Vẽ theo thời lượng ƯỚC TÍNH.")
    f = 0
    for sc in spec["scenes"]:
        ss = sc["sentences"]; sc["_f0"] = f
        for k, se in enumerate(ss):
            lead = G.LEAD if k == 0 else 0.0
            tail = (G.TAIL if k == len(ss) - 1 else G.GAP_SENT) + se["nghi"]
            if ok:
                pcm, words = G.load_voice(se, a, work, None); vd = G.secs(pcm)
            else:
                vd = V.est_voice(se["text"], spec["rate"], lang) * (1.0 if se["voice"] == spec["voice"] else 1.0)
                words = G.even_words(G.hien_thi(se["text"]), vd)
            D = lead + vd + tail
            se["_n"] = max(1, int(round(D * FPS))); se["_f0"] = f; f += se["_n"]
            se["_lead"] = lead; se["_voice"] = round(vd, 3)
        sc["_n"] = f - sc["_f0"]
    spec["_timing"] = "exact" if ok else "uoc_tinh"
    spec["_total"] = f
    return ok


# ================================================================ kế hoạch cảnh (chỉ số liệu, gửi được sang tiến trình khác)
class Track:
    """Giá trị đổi mượt theo thời gian: add(t0, dur, đích)."""

    def __init__(self, v0):
        self.v0 = v0; self.segs = []

    def at(self, t):
        v = self.v0
        for t0, d, a, b in self.segs:
            if t < t0:
                break
            if d <= 0 or t >= t0 + d:
                v = b
            else:
                p = ease((t - t0) / d)
                v = tuple(x + (y - x) * p for x, y in zip(a, b)) if isinstance(a, tuple) else a + (b - a) * p
        return v

    def add(self, t0, d, b):
        a = self.at(t0)
        self.segs = [s for s in self.segs if s[0] <= t0]
        self.segs.append((t0, d, a, b))


class Step:
    def __init__(self, v0):
        self.v0 = v0; self.k = []

    def at(self, t):
        v = self.v0
        for t0, x in self.k:
            if t >= t0:
                v = x
        return v

    def add(self, t, v):
        self.k.append((t, v)); self.k.sort(key=lambda z: z[0])


def _item(v):
    """"o" | "o:yellow" | {"vat": "o", "mau": "yellow"} | "" -> (vat, mau) hoặc None"""
    if not v:
        return None
    if isinstance(v, dict):
        return (v.get("vat") or v.get("ten"), v.get("mau"))
    vat, _, mau = str(v).partition(":")
    return (vat.strip(), mau.strip() or None)


def bg_info(spec, sc):
    bg = sc.get("bg") or sc.get("boi_canh") or "nen_mau"
    if isinstance(bg, str):
        bg = {"anh": bg} if re.search(r"\.(png|jpe?g|webp|bmp)$", bg, re.I) else {"ve": bg}
    bg = dict(bg)
    bg.setdefault("thoi_gian", sc.get("thoi_gian", "sang"))
    bg.setdefault("thoi_tiet", sc.get("thoi_tiet", ""))
    return bg


def plan_scene(spec, si, W, H):
    """Toàn bộ chuyển động của một cảnh tính trước theo thời gian (giây tính từ đầu cảnh)."""
    sc = spec["scenes"][si]; fmt = spec["format"]; Hu = 1000 * H / W; doc = fmt == "9:16"
    bg = bg_info(spec, sc)
    san = float(sc.get("san") or (Hu * (0.70 if doc else 0.86)))
    dur = sc["_n"] / FPS
    size0 = float(sc.get("co_nhan_vat") or spec.get("co_nhan_vat") or CHAR_SIZE[fmt])
    # nhân vật
    decl = sc.get("nhan_vat") or []
    decl = [d if isinstance(d, dict) else {"id": d} for d in decl]
    n = len(decl)
    slots = {1: [500], 2: [330, 670], 3: [240, 500, 760], 4: [200, 400, 600, 800]}.get(n, [])
    actors = {}
    for i, d in enumerate(decl):
        cid = d["id"]
        if cid not in spec["characters"]:
            spec["characters"][cid] = {}
            print(f"  [!] {sc['id']}: nhân vật '{cid}' chưa khai báo trong characters, tool tự chọn ngoại hình")
            c = spec["characters"][cid]; c["_gioi"] = "nam"; c.setdefault("toc", "ngan"); c.setdefault("vay", False)
        x = float(d.get("x", slots[i] if i < len(slots) else 500))
        huong = kd(d.get("huong", ""))
        flip = (huong == "trai") if huong in ("trai", "phai") else (x > 500)
        size = float(d.get("size", size0)) * (0.62 if kd(d.get("tuoi", "")) in ("tre_con", "be", "nho") else 1.0)
        an = bool(d.get("an"))
        app = NV.ngoai_hinh(cid, {k: v for k, v in spec["characters"][cid].items() if not k.startswith("_")})
        app["ink"] = INK
        actors[cid] = {"id": cid, "app": app, "size": size, "y": float(d.get("y", san)),
                       "x": Track(x), "alpha": Track(0.0 if an else 1.0),
                       "pose": Step(NV.chuan_ten(d.get("pose") or d.get("tu_the") or "dung", NV.TU_THE, "dung")),
                       "expr": Step(NV.chuan_ten(d.get("bieu_cam") or "binh_thuong", NV.BIEU_CAM, "binh_thuong")),
                       "flip": Step(flip), "item": Step(_item(d.get("cam"))), "fx": [], "seed": (zlib.crc32(cid.encode()) % 1000) / 1000.0}
    # máy quay
    zbase = float(sc.get("zoom", 1.08 if doc else 1.04))
    cam = {"c": Track((500.0, Hu / 2 + (40 if doc else 0), zbase)), "shake": [], "drift": True}
    cam_mode = kd(sc.get("camera", "tu_dong"))
    if cam_mode == "tinh":
        cam["drift"] = False
    fx = []      # hiệu ứng toàn màn hình: (t0, t1, loại)
    weather = Step(kd(bg.get("thoi_tiet", "")) if kd(bg.get("thoi_tiet", "")) in THOI_TIET else "")
    dark = Track(0.0)
    texts = []   # (t0, t1, chữ, kiểu)
    if sc.get("chu"):
        texts.append((0.15, min(dur, 3.2), str(sc["chu"]), "chuong"))
    if si == 0 and spec.get("_title_card"):
        texts.append((0.0, min(dur, 3.6), spec.get("title", ""), "tieu_de"))

    def pos(cid, t):
        return actors[cid]["x"].at(t)

    def face_target(cid, t, close):
        a = actors[cid]
        if close == "mat":
            return (pos(cid, t), a["y"] - a["size"] * 82 / 110, 2.3 if doc else 2.5)
        return (pos(cid, t), a["y"] - a["size"] * 0.6, 1.55 if doc else 1.7)

    sents = sc["sentences"]
    for se in sents:
        t0 = (se["_f0"] - sc["_f0"]) / FPS; tn = se["_n"] / FPS
        tv0 = t0 + se["_lead"]; tv1 = tv0 + se["_voice"]
        sp = se.get("_sp")
        # biểu cảm / tư thế
        if sp in actors and (se.get("cam_xuc") or se.get("emotion")):
            ex, sym = NV.cam_xuc(se.get("cam_xuc") or se.get("emotion"))
            if ex:
                actors[sp]["expr"].add(t0, ex)
            if sym == "tim":
                actors[sp]["fx"].append((tv0, tv0 + 2.0, "tim"))
        for cid, ex in (se.get("bieu_cam") or {}).items():
            if cid in actors:
                actors[cid]["expr"].add(t0, NV.chuan_ten(ex, NV.BIEU_CAM, "binh_thuong"))
        for cid, po in (se.get("tu_the") or {}).items():
            if cid in actors:
                actors[cid]["pose"].add(t0, NV.chuan_ten(po, NV.TU_THE, "dung"))
        for cid, it in (se.get("cam") or {}).items():
            if cid in actors:
                actors[cid]["item"].add(t0, _item(it))
        if sp in actors:
            actors[sp]["fx"].append((tv0, tv1, "noi"))
        # hành động
        acts = se.get("hanh_dong") or []
        acts = [acts] if isinstance(acts, dict) else acts
        for ac in acts:
            cid = ac.get("ai") or sp
            if cid not in actors:
                print(f"  [!] {se['id']}: hành động cho '{cid}' nhưng nhân vật không có trong cảnh {sc['id']}")
                continue
            A = actors[cid]
            lam = kd(ac.get("lam", "")); lam = _HD_ALIAS.get(lam, lam)
            if lam not in HANH_DONG:
                print(f"  [!] {se['id']}: không hiểu hành động '{ac.get('lam')}'. Có: {', '.join(HANH_DONG)}")
                continue
            luc = ac.get("luc", 0)
            ts = tv0 + (tv1 - tv0) * 0.5 if luc == "giua" else (tv1 if luc == "cuoi" else t0 + float(luc or 0))
            d = float(ac.get("dur", DUR.get(lam, 1.0)))
            other = ac.get("voi")
            x_now = pos(cid, ts)
            if lam in ("di_vao", "chay_vao"):
                side = kd(ac.get("tu", "trai" if x_now <= 500 else "phai"))
                start = -260 if side == "trai" else 1260
                dest = float(ac.get("den", x_now))
                if not A["x"].segs:          # chưa đi đâu trong cảnh: đứng sẵn ngoài khung chờ bước vào
                    A["x"].v0 = start
                A["x"].add(ts - 0.001, 0, start); A["x"].add(ts, d, dest)
                A["alpha"].add(ts - 0.001, 0, 1.0)
                A["flip"].add(ts, side != "trai")
                A["fx"].append((ts, ts + d, "chay" if lam == "chay_vao" else "di"))
                if lam == "chay_vao":
                    A["pose"].add(ts, "chay"); A["pose"].add(ts + d, A["pose"].at(ts - 0.01) if A["pose"].at(ts - 0.01) != "chay" else "dung")
            elif lam in ("di_ra", "chay_ra"):
                side = kd(ac.get("ve", ac.get("tu", "phai" if x_now >= 500 else "trai")))
                dest = -280 if side == "trai" else 1280
                A["flip"].add(ts, side == "trai")
                A["x"].add(ts, d, dest)
                A["fx"].append((ts, ts + d, "chay" if lam == "chay_ra" else "di"))
                if lam == "chay_ra":
                    A["pose"].add(ts, "chay")
            elif lam in ("di_den", "chay_den"):
                dest = float(ac.get("den", x_now))
                A["flip"].add(ts, dest < x_now)
                A["x"].add(ts, d, dest)
                A["fx"].append((ts, ts + d, "chay" if lam == "chay_den" else "di"))
                if lam == "chay_den":
                    prev = A["pose"].at(ts - 0.01)
                    A["pose"].add(ts, "chay"); A["pose"].add(ts + d, prev if prev != "chay" else "dung")
            elif lam in ("lai_gan", "lui_lai", "om", "nam_tay"):
                if other not in actors:
                    print(f"  [!] {se['id']}: '{lam}' cần 'voi' là nhân vật trong cảnh")
                    continue
                B = actors[other]; xo = pos(other, ts)
                s_ = 1 if x_now < xo else -1
                gap = {"lai_gan": 0.62, "lui_lai": 1.5, "om": 0.36, "nam_tay": 0.62}[lam] * (A["size"] + B["size"]) / 2
                if lam in ("om", "nam_tay"):
                    mid = (x_now + xo) / 2
                    A["x"].add(ts, d, mid - s_ * gap / 2); B["x"].add(ts, d, mid + s_ * gap / 2)
                    B["flip"].add(ts, s_ > 0); B["fx"].append((ts, ts + d, "di"))
                    po = "om" if lam == "om" else "nam_tay"
                    A["pose"].add(ts + d * 0.6, po); B["pose"].add(ts + d * 0.6, po)
                    if lam == "om":
                        A["fx"].append((ts + d, ts + d + 2.4, "tim"))
                else:
                    A["x"].add(ts, d, xo - s_ * gap)
                A["flip"].add(ts, s_ < 0 if lam != "lui_lai" else s_ < 0)
                A["fx"].append((ts, ts + d, "di"))
            elif lam == "khoc":
                A["expr"].add(ts, "khoc")
                A["fx"].append((ts, max(ts + 2.0, t0 + tn if not ac.get("dur") else ts + d), "khoc"))
            elif lam == "quay_lai":
                A["flip"].add(ts, not A["flip"].at(ts))
            elif lam == "xuat_hien":
                if not A["alpha"].segs:
                    A["alpha"].v0 = 0.0
                A["alpha"].add(ts, d, 1.0)
            elif lam == "bien_mat":
                A["alpha"].add(ts, d, 0.0)
            elif lam == "vay_tay":
                prev = A["pose"].at(ts - 0.01)
                A["fx"].append((ts, ts + d, "vay")); A["pose"].add(ts + d, prev if not prev.startswith("vay") else "dung")
            else:   # nhay, gat_dau, lac_dau, run, tim
                A["fx"].append((ts, ts + d, lam))
        # máy quay
        cm = str(se.get("camera") or "").strip()
        kind, _, who = cm.partition(":")
        kind = kd(kind)
        if kind in ("can_canh", "can_mat", "closeup", "close_up", "face"):
            who = who.strip() or sp or (list(actors)[0] if actors else None)
            if who in actors:
                cam["c"].add(t0, 1.1, face_target(who, tv0 + 0.3, "mat" if kind in ("can_mat", "face") else "canh"))
        elif kind in ("toan_canh", "wide"):
            cam["c"].add(t0, 1.2, (500.0, Hu / 2 + (40 if doc else 0), 1.0))
        elif kind in ("zoom_in", "zoom_out", "pan_trai", "pan_phai"):
            cx, cy, z = cam["c"].at(t0)
            tgt = {"zoom_in": (cx, cy, z * 1.35), "zoom_out": (500.0, Hu / 2, 1.0),
                   "pan_trai": (cx - 140, cy, max(z, 1.12)), "pan_phai": (cx + 140, cy, max(z, 1.12))}[kind]
            cam["c"].add(t0, max(1.0, tn), tgt)
        elif kind == "tinh":
            cam["drift"] = False
        elif cam_mode == "tu_dong" and sp in actors and len(actors) > 1:
            cx, cy, z = cam["c"].at(t0)
            if z < 1.3:   # nghiêng nhẹ về người đang nói
                cam["c"].add(t0, 1.2, (500 + (pos(sp, tv0) - 500) * 0.35, cy, z))
        # hiệu ứng
        hus = se.get("hieu_ung") or []
        hus = [hus] if isinstance(hus, str) else hus
        for hu in hus:
            k = kd(hu)
            if k == "rung":
                cam["shake"].append((t0, t0 + 0.7))
            elif k == "toi_dan":
                dark.add(t0, 1.5, 0.55)
            elif k == "sang_dan":
                dark.add(t0, 1.2, 0.0)
            elif k in HIEU_UNG:
                fx.append((t0 if k != "tim_bay" else tv0, t0 + (0.45 if k == "chop_sang" else 3.2), k))
        if se.get("thoi_tiet") is not None:
            w = kd(se["thoi_tiet"]); weather.add(t0, w if w in THOI_TIET else "")
        if se.get("chu"):
            texts.append((t0, t0 + max(2.5, tn), str(se["chu"]), "chu"))
    props = []
    for p in sc.get("do_vat") or []:
        props.append({"icon": p.get("icon") or p.get("ten"), "x": float(p.get("x", 500)), "y": float(p.get("y", san)),
                      "size": float(p.get("size", 120)), "anim": kd(p.get("anim", "")), "color": p.get("color")})
    zmax = max([cam["c"].v0[2]] + [s[3][2] for s in cam["c"].segs]) * (1.06 if cam["drift"] else 1.0)
    return {"si": si, "id": sc["id"], "bg": bg, "san": san, "dur": dur, "Hu": Hu, "actors": actors, "cam": cam,
            "fx": fx, "weather": weather, "dark": dark, "texts": texts, "props": props, "zmax": zmax,
            "loc": kd(sc.get("loc", "")), "trans": kd(sc.get("chuyen_canh", "")), "seed": 11 + si * 7}


# ================================================================ vẽ phần tử sạch (không rung nét)
_rng = np.random.default_rng(1)


def ve_parts(parts, k, ink_k=0.62):
    """parts (định dạng phần tử ve.json) -> (ảnh RGBA, gốc tọa độ (x0, y0) theo đơn vị cục bộ)."""
    shapes = []
    for p in parts:
        q = dict(p); q["wobble"] = False; q.setdefault("w", 4)
        shapes += V.shapes_of(q, _rng)
    pts = np.vstack([s["pts"] for s in shapes])
    pad = 6
    x0, y0 = pts.min(0) - pad; x1, y1 = pts.max(0) + pad
    SS = 3 if k < 4 else 2
    K = k * SS
    Wp, Hp = max(2, int(math.ceil((x1 - x0) * K))), max(2, int(math.ceil((y1 - y0) * K)))
    im = Image.new("RGBA", (Wp, Hp), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for s in shapes:
        P = (s["pts"] - (x0, y0)) * K
        col = tuple(s["color"]) + (255,)
        if len(P) == 1:
            r = s["w"] * K / 2 * 0.9
            d.ellipse([P[0][0] - r, P[0][1] - r, P[0][0] + r, P[0][1] + r], fill=col)
            continue
        L = [(float(a), float(b)) for a, b in P]
        if s.get("fill") is not None and s["closed"] and len(L) >= 3:
            d.polygon(L, fill=tuple(s["fill"]) + (255,))
        w = s["w"] * K * ink_k
        if w >= 0.6:
            wi = max(1, int(round(w)))
            d.line(L + ([L[1]] if s["closed"] and len(L) > 2 else []), fill=col, width=wi, joint="curve")
            if not s["closed"]:
                for q in (L[0], L[-1]):
                    d.ellipse([q[0] - wi / 2, q[1] - wi / 2, q[0] + wi / 2, q[1] + wi / 2], fill=col)
    im = im.resize((max(1, Wp // SS), max(1, Hp // SS)), Image.LANCZOS)
    return im, (float(x0), float(y0))


# ================================================================ phông chữ
def _font_path(names):
    for d in [os.path.join(TOOL_DIR, "fonts"), "C:/Windows/Fonts", "/mnt/c/Windows/Fonts",
              "/usr/share/fonts/truetype/dejavu"]:
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p):
                return p
    return None


_FONTS = {}


def font(kind, px):
    key = (kind, int(px))
    if key not in _FONTS:
        names = {"itim": ["Itim-Regular.ttf", "segoeui.ttf", "DejaVuSans.ttf"],
                 "dam": ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"]}[kind]
        _FONTS[key] = ImageFont.truetype(_font_path(names), int(px))
    return _FONTS[key]


def text_sprite(text, px, kind="itim", color=(255, 255, 255), stroke=0, maxw=900, shadow=True, line_gap=1.15):
    f = font(kind, px)
    words = str(text).split(); lines = []; cur = ""
    for w in words:
        t = (cur + " " + w).strip()
        if cur and f.getlength(t) > maxw:
            lines.append(cur); cur = w
        else:
            cur = t
    lines.append(cur)
    lh = int(px * line_gap); pad = int(px * 0.5) + stroke
    wmax = int(max(f.getlength(l) for l in lines)) + 2 * pad
    im = Image.new("RGBA", (wmax, lh * len(lines) + 2 * pad), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
        for i, l in enumerate(lines):
            x = (wmax - f.getlength(l)) / 2
            ds.text((x + 3, pad + i * lh + 4), l, font=f, fill=(0, 0, 0, 170), stroke_width=stroke,
                    stroke_fill=(0, 0, 0, 170))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(px * 0.12)))
    d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        x = (wmax - f.getlength(l)) / 2
        d.text((x, pad + i * lh), l, font=f, fill=tuple(color) + (255,), stroke_width=stroke,
               stroke_fill=(30, 20, 20, 255))
    return im


# ================================================================ vẽ một cảnh
class SceneRender:
    def __init__(self, spec, plan, W, H, base_dir):
        self.spec, self.pl, self.W, self.H, self.base = spec, plan, W, H, base_dir
        self.Hu = plan["Hu"]; self.s0 = W / 1000.0
        self.doc = H > W
        self._spr = {}; self._shadow = None; self._heart = {}; self._txt = {}; self._props = {}
        self._make_bg()
        self._vig = self._vignette()
        r = np.random.default_rng(plan["seed"])
        self.parts = {k: r.random((180, 6)) for k in ("mua", "tuyet", "la_roi", "hoa_roi", "dom_dom", "sao")}

    # ---- nền
    def _make_bg(self):
        pl = self.pl; bg = pl["bg"]; m = MARGIN
        zhi = min(2.6, max(1.0, pl["zmax"]))
        wu, hu = 1000 + 2 * m, self.Hu + 2 * m
        self.s_hi = self.s0 * max(1.0, zhi)
        if bg.get("anh"):
            p = bg["anh"] if os.path.isabs(bg["anh"]) else os.path.join(self.base, bg["anh"])
            if not os.path.exists(p):
                raise Loi(f"Cảnh {pl['id']}: không thấy ảnh {p}")
            src = Image.open(p).convert("RGB")
            if kd(bg.get("loc_anh", "")) in ("tranh", "ve", "paint"):
                src = src.filter(ImageFilter.ModeFilter(5)).filter(ImageFilter.SMOOTH_MORE)
            Wt, Ht = int(wu * self.s_hi), int(hu * self.s_hi)
            ar_i, ar_f = src.width / src.height, self.W / self.H
            fit = kd(bg.get("fit", ""))
            if not fit:
                fit = "phu" if max(ar_i / ar_f, ar_f / ar_i) < 1.6 else "mo_nen"
            if fit == "mo_nen":   # ảnh lệch khổ: nền mờ phóng to + ảnh nguyên vẹn ở giữa khung
                back = ImageOps.fit(src, (Wt // 4, Ht // 4)).filter(ImageFilter.GaussianBlur(14)).resize((Wt, Ht))
                fw, fh = int(1000 * self.s_hi * 1.0), int(self.Hu * self.s_hi * 1.0)
                k = min(fw / src.width, fh / src.height)
                fg = src.resize((int(src.width * k), int(src.height * k)), Image.LANCZOS)
                back.paste(fg, (int(m * self.s_hi + (fw - fg.width) / 2), int(m * self.s_hi + (fh - fg.height) / 2)))
                self.bg_hi = back
            else:
                self.bg_hi = ImageOps.fit(src, (Wt, Ht), Image.LANCZOS, centering=(0.5, float(bg.get("tam_y", 0.5))))
        else:
            name = bg.get("ve") or "nen_mau"
            try:
                self.bg_hi, info = CV.ve_boi_canh(name, 1000, self.Hu, m, self.s_hi, bg.get("thoi_gian", "sang"),
                                                  bg.get("thoi_tiet", ""), seed=pl["seed"])
            except ValueError as ex:
                raise Loi(f"Cảnh {pl['id']}: {ex}")
        if self.s_hi > self.s0 * 1.2:
            self.bg_lo = self.bg_hi.resize((int(wu * self.s0 * 1.1), int(hu * self.s0 * 1.1)), Image.LANCZOS)
            self.s_lo = self.s0 * 1.1
        else:
            self.bg_lo, self.s_lo = self.bg_hi, self.s_hi

    def _vignette(self):
        W, H = self.W, self.H
        y, x = np.ogrid[-1:1:H * 1j, -1:1:W * 1j]
        d = np.sqrt(x ** 2 * 0.9 + y ** 2 * 0.9)
        a = (np.clip((d - 0.55) / 0.85, 0, 1) ** 1.6 * 150).astype(np.uint8)
        im = Image.new("RGBA", (W, H), (10, 6, 12, 0)); im.putalpha(Image.fromarray(a, "L"))
        return im

    # ---- máy quay
    def camera(self, t):
        cam = self.pl["cam"]
        cx, cy, z = cam["c"].at(t)
        if cam["drift"]:
            z *= 1 + 0.045 * (1 - math.cos(2 * math.pi * t / 38)) / 2
            cx += 18 * math.sin(2 * math.pi * t / 47)
            cy += 8 * math.sin(2 * math.pi * t / 61)
        for t0, t1 in cam["shake"]:
            if t0 <= t < t1:
                k = (1 - (t - t0) / (t1 - t0)) * 14
                cx += k * math.sin(t * 71); cy += k * math.cos(t * 53)
        z = max(1.0, z)
        hw, hh = 500 / z, self.Hu / 2 / z
        cx = min(max(cx, -MARGIN + hw), 1000 + MARGIN - hw)
        cy = min(max(cy, -MARGIN + hh), self.Hu + MARGIN - hh)
        return cx, cy, z

    # ---- nhân vật
    def sprite(self, A, pose, expr, blink, item=None):
        key = (A["id"], pose, expr, blink, item)
        if key not in self._spr:
            k = self.s0 * min(2.6, max(1.0, self.pl["zmax"])) * A["size"] / 110
            parts = NV.body_parts(A["app"], pose) + NV.face_parts(expr, blink, INK)
            if item:
                parts += NV.do_cam_parts(item[0], pose, item[1], INK)
            im, (x0, y0) = ve_parts(parts, k)
            self._spr[key] = (im, (-x0) * k, (52 - y0) * k, k)
        return self._spr[key]

    def heart(self, px):
        px = max(8, int(px) // 4 * 4)
        if px not in self._heart:
            im, _ = ve_parts(NV.symbol_parts("tim"), px / 100.0, ink_k=0.5)
            self._heart[px] = im
        return self._heart[px]

    def draw_actor(self, im, A, t, cam, ov):
        alpha = A["alpha"].at(t)
        x = A["x"].at(t)
        if alpha <= 0.01 or x < -400 or x > 1400:
            return
        cx, cy, z = cam
        pose = A["pose"].at(t); expr = A["expr"].at(t); flip = A["flip"].at(t)
        dy = 0.0; dx = 0.0; rot = 0.0; sx = 1.0; sy = 1.0
        for t0, t1, k in A["fx"]:
            if not (t0 <= t < t1):
                continue
            u = t - t0
            if k in ("di", "chay"):
                f = 2.4 if k == "di" else 4.2
                dy -= abs(math.sin(math.pi * u * f)) * A["size"] * (0.035 if k == "di" else 0.05)
                rot += 3.5 * math.sin(math.pi * u * f)
            elif k == "nhay":
                p = (u / (t1 - t0)) * 2 % 1
                dy -= 4 * p * (1 - p) * A["size"] * 0.22
            elif k == "gat_dau":
                sy *= 1 - 0.035 * abs(math.sin(math.pi * u * 3))
            elif k == "lac_dau":
                rot += 4 * math.sin(math.pi * u * 5)
            elif k == "run":
                dx += 2.2 * math.sin(u * 60)
            elif k == "noi":
                dy -= abs(math.sin(u * 9)) * A["size"] * 0.008
            elif k == "vay":
                pose = "vay_tay" if int(u * 4) % 2 == 0 else "vay_tay2"
        # thở + chớp mắt
        sy *= 1 + 0.012 * math.sin(2 * math.pi * (t / 3.2 + A["seed"]))
        per = 3.4 + A["seed"] * 1.6
        blink = ((t + A["seed"] * per) % per) < 0.13 and expr not in ("khoc", "nham_mat", "vui", "ngai")
        spr, ax, ay, ks = self.sprite(A, pose, expr, blink, A["item"].at(t))
        pxu = self.s0 * z            # px trên một đơn vị ở khung hình
        k = pxu * A["size"] / 110 / ks
        w, h = max(1, int(spr.width * k * sx)), max(1, int(spr.height * k * sy))
        img = spr.resize((w, h), Image.BILINEAR, reducing_gap=2.0)
        ax2, ay2 = ax * k * sx, ay * k * sy
        if flip:
            img = ImageOps.mirror(img); ax2 = w - ax2
        hw, hh = 500 / z, self.Hu / 2 / z
        X = (x + dx - (cx - hw)) * pxu; Y = (A["y"] + dy - (cy - hh)) * pxu
        Yfoot = (A["y"] - (cy - hh)) * pxu
        # bóng dưới chân
        sw = int(A["size"] * 0.42 * pxu); shh = max(2, int(sw * 0.22))
        if self._shadow is None:
            g = np.linspace(-1, 1, 64); dd = np.sqrt(g[None, :] ** 2 + g[:, None] ** 2)
            a = (np.clip(1 - dd, 0, 1) ** 1.2 * 110).astype(np.uint8)
            self._shadow = Image.new("RGBA", (64, 64), (20, 10, 20, 0)); self._shadow.putalpha(Image.fromarray(a, "L"))
        lift = max(0.0, (A["y"] - (A["y"] + dy)) / (A["size"] * 0.25))
        shd = self._shadow.resize((max(2, int(sw * (1 - 0.4 * lift))), shh))
        if alpha < 1:
            shd.putalpha(shd.getchannel("A").point(lambda v: int(v * alpha)))
        im.paste(shd, (int(X - shd.width / 2), int(Yfoot - shh / 2)), shd)
        if rot:
            img = img.rotate(rot, Image.BICUBIC, expand=True, center=(ax2, ay2))
            # rotate(expand) đổi kích thước: giữ chân đúng chỗ xấp xỉ
            ax2 += (img.width - w) / 2; ay2 += (img.height - h) / 2
        if alpha < 1:
            img.putalpha(img.getchannel("A").point(lambda v: int(v * alpha)))
        im.paste(img, (int(round(X - ax2)), int(round(Y - ay2))), img)
        # hạt theo nhân vật
        head_y = Y - A["size"] * pxu * 82 / 110
        for t0, t1, kk in A["fx"]:
            if not (t0 <= t < t1):
                continue
            u = t - t0
            if kk == "tim":
                for i in range(5):
                    p = (u * 0.7 + i / 5) % 1.0
                    if u < i * 0.25:
                        continue
                    hx = X + math.sin(i * 2.1 + u * 2) * A["size"] * pxu * 0.35
                    hy = head_y - A["size"] * pxu * (0.25 + p * 0.6)
                    hp = self.heart(A["size"] * pxu * (0.14 + 0.05 * (i % 3)))
                    a = min(1.0, (1 - p) * 2.5, (t1 - t) * 2)
                    if a > 0.02:
                        hpi = hp.copy(); hpi.putalpha(hpi.getchannel("A").point(lambda v: int(v * a)))
                        ov.alpha_composite(hpi, (int(hx - hp.width / 2), int(hy - hp.height / 2))) if _inside(
                            ov, hx - hp.width / 2, hy - hp.height / 2, hp) else None
            elif kk == "khoc":
                d = ImageDraw.Draw(ov)
                ex = 8 * A["size"] / 110 * pxu; eyy = Y - A["size"] * pxu * 77 / 110
                for i in range(6):
                    p = (u * 1.3 + i / 6) % 1.0
                    side = -1 if i % 2 else 1
                    tx = X + side * (ex + 3 * pxu) + side * p * 6 * pxu
                    ty = eyy + p * A["size"] * pxu * 0.35
                    r = max(2, A["size"] * pxu * 0.018)
                    d.ellipse([tx - r, ty - r * 1.4, tx + r, ty + r], fill=(120, 190, 245, int(230 * (1 - p))))

    def draw_prop(self, im, P, t, cam):
        cx, cy, z = cam
        key = (P["icon"], P["color"])
        if key not in self._props:
            el = {"type": "icon", "name": P["icon"], "c": [0, 0], "size": 100}
            if P["color"]:
                el["color"] = P["color"]
            k = self.s0 * min(2.6, max(1.0, self.pl["zmax"])) * P["size"] / 100
            try:
                spr, (x0, y0) = ve_parts([el], k)
            except Loi as ex:
                raise Loi(f"Cảnh {self.pl['id']}: {ex}")
            self._props[key] = (spr, -x0 * k, -y0 * k, k)
        spr, ax, ay, ks = self._props[key]
        pxu = self.s0 * z; k = pxu * P["size"] / 100 / ks
        img = spr.resize((max(1, int(spr.width * k)), max(1, int(spr.height * k))), Image.BILINEAR, reducing_gap=2.0)
        dy = 0; rot = 0
        if P["anim"] in ("float", "bay", "noi"):
            dy = 6 * math.sin(t * 2)
        elif P["anim"] in ("sway", "lac"):
            rot = 4 * math.sin(t * 1.6)
        if rot:
            img = img.rotate(rot, Image.BICUBIC, expand=False)
        hw, hh = 500 / z, self.Hu / 2 / z
        X = (P["x"] - (cx - hw)) * pxu - ax * k; Y = (P["y"] + dy - (cy - hh)) * pxu - ay * k
        im.paste(img, (int(X), int(Y)), img)

    # ---- hạt toàn màn hình
    def weather(self, ov, kind, t):
        W, H = self.W, self.H; d = ImageDraw.Draw(ov); R = self.parts.get(kind)
        if kind == "mua":
            n = int(130 * (W * H) / (1080 * 1920) + 40)
            for i in range(n):
                r = R[i % 180]
                v = 1700 + r[1] * 900; L = 40 + r[2] * 45
                y = (r[0] * (H + 200) + v * t) % (H + 200) - 100
                x = (r[3] * (W + 300) - 150 + y * 0.18) % (W + 200) - 100
                d.line([x, y, x - L * 0.18, y - L], fill=(205, 215, 235, int(90 + r[4] * 90)), width=2)
        elif kind == "tuyet":
            for i in range(110):
                r = R[i % 180]
                v = 50 + r[1] * 90; rr = 2.5 + r[2] * 5
                y = (r[0] * (H + 40) + v * t) % (H + 40) - 20
                x = r[3] * W + 30 * math.sin(t * (0.6 + r[4]) + i)
                d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(255, 255, 255, int(170 + r[5] * 80)))
        elif kind in ("la_roi", "hoa_roi"):
            cols = [(240, 170, 190), (250, 200, 210), (235, 150, 175)] if kind == "hoa_roi" else \
                [(230, 140, 50), (210, 100, 40), (240, 180, 60)]
            for i in range(26):
                r = R[i]
                v = 80 + r[1] * 80; sz = (9 + r[2] * 9) * W / 1080
                y = (r[0] * (H + 80) + v * t) % (H + 80) - 40
                x = (r[3] * W + 70 * math.sin(t * (0.5 + r[4]) + i) + t * 30) % (W + 40) - 20
                a = t * (1 + r[5] * 2) + i
                pts = [(x + math.cos(a + q) * sz * (1 if q in (0, math.pi) else 0.45),
                        y + math.sin(a + q) * sz * (1 if q in (0, math.pi) else 0.45))
                       for q in (0, math.pi / 2, math.pi, 3 * math.pi / 2)]
                d.polygon(pts, fill=cols[i % 3] + (220,))
        elif kind == "dom_dom":
            for i in range(28):
                r = R[i]
                x = r[0] * W + 60 * math.sin(t * (0.3 + r[1] * 0.4) + i)
                y = H * (0.35 + r[2] * 0.45) + 40 * math.cos(t * (0.25 + r[3] * 0.3) + i * 2)
                a = 0.5 + 0.5 * math.sin(t * (1.5 + r[4] * 2) + i)
                g = 14 * W / 1080
                d.ellipse([x - g, y - g, x + g, y + g], fill=(255, 240, 140, int(50 * a)))
                d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(255, 250, 200, int(230 * a)))
        elif kind == "sao":
            for i in range(26):
                r = R[i]
                x = r[0] * W; y = r[1] * H * 0.45
                a = max(0.0, math.sin(t * (1 + r[2] * 2) + i * 1.7))
                s = (4 + r[3] * 8) * a * W / 1080
                if s > 0.6:
                    c = (255, 255, 240, int(230 * a))
                    d.polygon([(x, y - s * 2), (x + s * 0.4, y), (x, y + s * 2), (x - s * 0.4, y)], fill=c)
                    d.polygon([(x - s * 2, y), (x, y + s * 0.4), (x + s * 2, y), (x, y - s * 0.4)], fill=c)

    def screen_fx(self, im, ov, t):
        W, H = self.W, self.H
        flash = 0.0
        for t0, t1, k in self.pl["fx"]:
            if not (t0 <= t < t1):
                continue
            u = t - t0
            if k == "tim_bay":
                for i in range(12):
                    st = i * 0.18
                    if u < st:
                        continue
                    p = (u - st) / 2.6
                    if p >= 1:
                        continue
                    r = self.parts["sao"][i + 40]
                    x = r[0] * W + 50 * math.sin(u * 2 + i); y = H * (1.0 - p * 0.9)
                    hp = self.heart(W * (0.05 + r[1] * 0.05))
                    a = min(1.0, (1 - p) * 2)
                    hpi = hp.copy(); hpi.putalpha(hpi.getchannel("A").point(lambda v: int(v * a)))
                    if _inside(ov, x - hp.width / 2, y - hp.height / 2, hp):
                        ov.alpha_composite(hpi, (int(x - hp.width / 2), int(y - hp.height / 2)))
            elif k == "lap_lanh":
                d = ImageDraw.Draw(ov)
                for i in range(18):
                    r = self.parts["sao"][i + 70]
                    x = W * (0.15 + r[0] * 0.7); y = H * (0.25 + r[1] * 0.45)
                    a = max(0.0, math.sin(u * 4 + i))
                    s = (6 + r[2] * 10) * a * W / 1080
                    if s > 0.6:
                        c = (255, 245, 200, int(240 * a))
                        d.polygon([(x, y - s * 2), (x + s * 0.4, y), (x, y + s * 2), (x - s * 0.4, y)], fill=c)
                        d.polygon([(x - s * 2, y), (x, y + s * 0.4), (x + s * 2, y), (x, y - s * 0.4)], fill=c)
            elif k == "chop_sang":
                flash = max(flash, math.sin(math.pi * u / (t1 - t0)))
        return flash

    def text_overlay(self, im, t):
        W, H = self.W, self.H
        for t0, t1, txt, kind in self.pl["texts"]:
            if not (t0 <= t < t1) or not txt:
                continue
            a = min(1.0, (t - t0) / 0.5, (t1 - t) / 0.5)
            key = (txt, kind)
            if key not in self._txt:
                if kind == "tieu_de":
                    self._txt[key] = text_sprite(txt, int(W * (0.075 if not self.doc else 0.085)), "itim",
                                                 (255, 244, 214), stroke=3, maxw=W * 0.8)
                else:
                    self._txt[key] = text_sprite(txt, int(W * (0.05 if not self.doc else 0.068)), "itim",
                                                 (255, 255, 255), stroke=2, maxw=W * 0.82)
            sp = self._txt[key]
            if a < 1:
                sp = sp.copy(); sp.putalpha(sp.getchannel("A").point(lambda v: int(v * a)))
            y = (H * 0.42 - sp.height / 2) if kind == "tieu_de" else (H * (0.17 if self.doc else 0.1))
            if kind == "tieu_de":
                dim = Image.new("RGBA", (W, H), (0, 0, 0, int(110 * a)))
                im.paste(dim, (0, 0), dim)
            im.paste(sp, (int((W - sp.width) / 2), int(y)), sp)

    def frame(self, t):
        pl = self.pl; W, H = self.W, self.H
        cam = self.camera(t); cx, cy, z = cam
        use_hi = z * self.s0 > self.s_lo * 1.05
        src, s = (self.bg_hi, self.s_hi) if use_hi else (self.bg_lo, self.s_lo)
        hw, hh = 500 / z, self.Hu / 2 / z
        a = (1000 / z / W) * s
        im = src.transform((W, H), Image.AFFINE, (a, 0, (cx - hw + MARGIN) * s, 0, a, (cy - hh + MARGIN) * s),
                           resample=Image.BILINEAR)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        objs = [(P["y"], 0, P) for P in pl["props"]] + [(A["y"], 1, A) for A in pl["actors"].values()]
        for _, kind, o in sorted(objs, key=lambda q: (q[0], q[1])):
            if kind == 0:
                self.draw_prop(im, o, t, cam)
            else:
                self.draw_actor(im, o, t, cam, ov)
        wk = pl["weather"].at(t)
        if wk:
            self.weather(ov, wk, t)
        flash = self.screen_fx(im, ov, t)
        im.paste(ov, (0, 0), ov)
        loc = pl["loc"]
        if loc in ("hoi_tuong", "den_trang"):
            g = ImageOps.grayscale(im)
            im = ImageOps.colorize(g, (40, 28, 18), (250, 232, 200)) if loc == "hoi_tuong" else g.convert("RGB")
        elif loc == "mo":
            im = Image.blend(im, im.filter(ImageFilter.GaussianBlur(W / 120)), 0.45)
            im = Image.blend(im, Image.new("RGB", (W, H), (255, 240, 245)), 0.12)
        dk = pl["dark"].at(t)
        if dk > 0.01:
            im = Image.blend(im, Image.new("RGB", (W, H), (8, 6, 16)), dk)
        im.paste(self._vig, (0, 0), self._vig)
        if flash > 0.01:
            im = Image.blend(im, Image.new("RGB", (W, H), (255, 255, 255)), flash * 0.8)
        self.text_overlay(im, t)
        return im


def _inside(ov, x, y, sp):
    return -sp.width < x < ov.width and -sp.height < y < ov.height and x >= 0 and y >= 0 and \
        x + sp.width <= ov.width and y + sp.height <= ov.height


# ================================================================ vẽ song song
_CACHE = {}


def _scene(job, si):
    key = (job["key"], si)
    if key not in _CACHE:
        if len(_CACHE) >= 3:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = SceneRender(job["spec"], job["plans"][si], job["W"], job["H"], job["base"])
    return _CACHE[key]


def trans_kind(spec, plans, si):
    k = plans[si]["trans"]
    if k in CHUYEN:
        return k
    if si == 0:
        return "den"
    a, b = plans[si - 1], plans[si]
    if b["loc"] == "hoi_tuong" or a["loc"] == "hoi_tuong":
        return "trang"
    if b["bg"].get("thoi_gian") != a["bg"].get("thoi_gian") or spec["scenes"][si].get("chu"):
        return "den"
    return "mo"


def render_frame(job, si, t):
    spec, plans = job["spec"], job["plans"]
    im = _scene(job, si).frame(t)
    kind = trans_kind(spec, plans, si)
    if t < TR and kind != "cat":
        p = ease(t / TR)
        if si == 0:
            im = Image.blend(Image.new("RGB", im.size, (0, 0, 0)), im, p)
        else:
            prev = _scene(job, si - 1).frame(plans[si - 1]["dur"] + t)
            if kind == "mo":
                im = Image.blend(prev, im, p)
            elif kind in ("den", "trang"):
                c = Image.new("RGB", im.size, (0, 0, 0) if kind == "den" else (255, 250, 240))
                im = Image.blend(prev, c, min(1, p * 2)) if p < 0.5 else Image.blend(c, im, (p - 0.5) * 2)
            elif kind == "truot":
                off = int(im.width * p); out = prev.copy()
                out.paste(prev.crop((off, 0, im.width, im.height)), (0, 0)); out.paste(im.crop((0, 0, off, im.height)),
                                                                                       (im.width - off, 0))
                im = out
    if si == len(plans) - 1:
        rest = plans[si]["dur"] - t
        if rest < 0.6:
            im = Image.blend(Image.new("RGB", im.size, (0, 0, 0)), im, max(0.0, rest / 0.6))
    return im


def render_job(job):
    W, H = job["W"], job["H"]; t0 = time.time()
    if job.get("still"):
        out = {}
        for si, t in job["still"]:
            out[si] = render_frame(job, si, t).tobytes()
        return {"stills": out, "secs": time.time() - t0}
    si, f0, f1 = job["si"], job["f0"], job["f1"]
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", job["out"]]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for f in range(f0, f1):
            pr.stdin.write(render_frame(job, si, f / FPS).tobytes())
        pr.stdin.close()
    except BrokenPipeError:
        pass
    err = pr.stderr.read().decode("utf-8", "replace"); pr.wait()
    if pr.returncode != 0:
        raise Loi(f"FFmpeg lỗi khi ghi đoạn hình: {err[-600:]}")
    return {"si": si, "f0": f0, "secs": time.time() - t0}


def make_jobs(spec, plans, W, H, base, seg_dir):
    common = {"spec": _slim(spec), "plans": plans, "W": W, "H": H, "base": base, "key": id(plans)}
    jobs = []
    for si, sc in enumerate(spec["scenes"]):
        n = sc["_n"]; parts = max(1, round(n / CHUNK)); step = math.ceil(n / parts)
        for f0 in range(0, n, step):
            jobs.append({**common, "si": si, "f0": f0, "f1": min(n, f0 + step),
                         "out": os.path.join(seg_dir, f"c{si:03d}_{f0:06d}.mp4")})
    return jobs


def _slim(spec):
    return {k: v for k, v in spec.items() if k in ("format", "language", "characters", "scenes", "title")}


def run_jobs(jobs, workers=None):
    workers = workers or max(1, min(len(jobs), (os.cpu_count() or 2) // 2, 8))
    print(f"  Vẽ {len(jobs)} đoạn, {workers} tiến trình song song...", flush=True)
    done = 0; res = []
    if workers == 1:
        for j in jobs:
            res.append(render_job(j)); done += 1
            print(f"\r  Vẽ hình    [{'#' * int(28 * done / len(jobs)):<28}] {done}/{len(jobs)}", end="", flush=True)
    else:
        with ProcessPoolExecutor(workers) as ex:
            for fu in as_completed([ex.submit(render_job, j) for j in jobs]):
                res.append(fu.result()); done += 1
                print(f"\r  Vẽ hình    [{'#' * int(28 * done / len(jobs)):<28}] {done}/{len(jobs)}", end="", flush=True)
    print()
    return res


def stills(spec, plans, W, H, base, pick):
    """pick = [(si, t)] -> {si: Image}"""
    job = {"spec": _slim(spec), "plans": plans, "W": W, "H": H, "base": base, "key": id(plans), "still": pick}
    groups = {}
    workers = max(1, min(len(pick), (os.cpu_count() or 2) // 2, 8))
    for i, p in enumerate(pick):
        groups.setdefault(i % workers, []).append(p)
    out = {}
    if workers == 1:
        r = render_job(job); out.update(r["stills"])
    else:
        with ProcessPoolExecutor(workers) as ex:
            for fu in [ex.submit(render_job, {**job, "still": g}) for g in groups.values()]:
                out.update(fu.result()["stills"])
    return {si: Image.frombytes("RGB", (W, H), b) for si, b in out.items()}


# ================================================================ kiểm tra, gói, thumbnail
def checks(spec):
    w = []; fmt = spec["format"]; total = spec["_total"] / FPS
    sents = [se for sc in spec["scenes"] for se in sc["sentences"]]
    if fmt == "9:16":
        if total > 178:
            w.append(f"Dài {total:.0f} s: YouTube Shorts tối đa 3 phút (180 s), nên cắt bớt dưới 175 s")
        elif total < 100:
            w.append(f"Dài {total:.0f} s: short truyện nên 120–175 s (càng dài càng tốt nhưng dưới 3 phút)")
    else:
        if not (300 <= total <= 620):
            w.append(f"Dài {total / 60:.1f} phút: video YouTube truyện nên 5–10 phút")
    for sc in spec["scenes"]:
        d = sc["_n"] / FPS
        if d > (40 if fmt == "9:16" else 75):
            w.append(f"Cảnh {sc['id']} dài {d:.0f} s một bối cảnh: nên tách cảnh hoặc thêm camera/hành động cho đỡ đơn điệu")
    lo, hi = (4, 26) if spec["language"] == "vi" else (4, 30)
    for se in sents:
        n = len(G.speak_text(se["text"]).split())
        if n > hi:
            w.append(f"{se['id']}: câu {n} từ, dài quá (nên ≤ {hi} từ để phụ đề dễ đọc)")
    return w


def write_package(spec, out, W, H, secs):
    scenes = []
    for sc in spec["scenes"]:
        ss = sc["sentences"]
        for se in ss:
            se["v_start"] = round(se["_f0"] / FPS, 3); se["v_end"] = round((se["_f0"] + se["_n"]) / FPS, 3)
        scenes.append({"id": sc["id"], "title": sc.get("title", ""), "start": ss[0]["v_start"], "end": ss[-1]["v_end"],
                       "draw_end": ss[-1]["v_end"],
                       "sentences": [{"id": se["id"], "text": se["text"], "v_start": se["v_start"], "v_end": se["v_end"],
                                      "voice": se["voice"], "nghi": se["nghi"],
                                      **({"pitch_add": se["pitch_add"]} if se.get("pitch_add") else {}),
                                      **({"rate_add": se["rate_add"]} if se.get("rate_add") else {}),
                                      **({"speaker": se["_sp"]} if se.get("_sp") else {})} for se in ss]})
    meta = {"version": 4, "kieu": "truyen", "sync": "sentence", "timing": spec["_timing"],
            "language": spec["language"], "title": spec.get("title", ""), "nguon": spec.get("nguon", ""),
            "voice": spec["voice"], "rate": spec["rate"], "cam_xuc": False, "fps": FPS, "width": W, "height": H,
            "video": "video_khong_tieng.mp4", "sub_margin": SUB_MARGIN[spec["format"]],
            "sub_size": SUB_SIZE[spec["format"]], "thoi_gian_ve": round(secs, 1),
            "nguon_anh": spec["_credits"], "scenes": scenes}
    mus = spec.get("_music_file")
    if mus:
        meta["music"] = os.path.basename(mus); meta["music_vol"] = float(spec.get("music_vol", 0.13))
    json.dump(meta, open(os.path.join(out, "kich_ban.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    names = {cid: c.get("ten", cid) for cid, c in spec["characters"].items()}
    lines = ["# Lời đọc. Có thể sửa chữ sau [mã câu]; giữ nguyên mã.", ""]
    for i, sc in enumerate(spec["scenes"], 1):
        lines.append(f"# Cảnh {i}: {sc.get('title', '')}")
        for se in sc["sentences"]:
            lines.append(f"[{se['id']}] {se['text']}")
        lines.append("")
    if spec["_credits"]:
        lines.append("# ẢNH TỪ MẠNG (giấy phép cho phép dùng thương mại, cần ghi nguồn):")
        lines += [f"#   - {c['ghi_nguon']}" for c in spec["_credits"]]
    open(os.path.join(out, "kich_ban.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    if spec["_credits"]:
        open(os.path.join(out, "nguon_anh.txt"), "w", encoding="utf-8").write(
            "\n".join(c["ghi_nguon"] + "\n  " + c.get("trang", "") for c in spec["_credits"]) + "\n")
    return meta


def make_thumb(spec, img, path, W, H):
    th = spec.get("thumbnail") if isinstance(spec.get("thumbnail"), dict) else {}
    text = th.get("text") or spec.get("title", "")
    im = img.copy()
    if W > H:
        im = im.resize((1280, 720), Image.LANCZOS)
    w, h = im.size
    grad = Image.new("L", (1, 256)); grad.putdata([int(max(0, (i - 120) / 136) * 200) for i in range(256)])
    dim = Image.new("RGBA", (w, h), (0, 0, 0, 0)); dim.putalpha(grad.resize((w, h)))
    im = im.convert("RGBA"); im.alpha_composite(dim)
    if text:
        words = text.split(); lines = []; cur = ""
        px = int(w * (0.11 if h > w else 0.085)); f = font("dam", px)
        for wd in words:
            t = (cur + " " + wd).strip()
            if cur and f.getlength(t) > w * 0.86:
                lines.append(cur); cur = wd
            else:
                cur = t
        lines.append(cur)
        d = ImageDraw.Draw(im); lh = int(px * 1.12)
        y = h * (0.62 if h > w else 0.55) - lh * len(lines) / 2
        for i, l in enumerate(lines):
            col = (255, 214, 64) if i == len(lines) - 1 else (255, 255, 255)
            d.text(((w - f.getlength(l)) / 2, y + i * lh), l, font=f, fill=col, stroke_width=max(4, px // 12),
                   stroke_fill=(25, 15, 20))
    im.convert("RGB").save(path, quality=92)


def thumb_pick(spec, plans):
    th = spec.get("thumbnail") if isinstance(spec.get("thumbnail"), dict) else {}
    sid = th.get("scene")
    si = next((i for i, sc in enumerate(spec["scenes"]) if sc["id"] == sid), None)
    if si is None:   # cảnh có nhiều nhân vật nhất, ưu tiên giữa truyện
        si = max(range(len(plans)), key=lambda i: (len(plans[i]["actors"]), -abs(i - len(plans) / 2)))
    t = float(th.get("luc", plans[si]["dur"] * 0.6))
    return si, min(t, plans[si]["dur"] - 0.1)


def music_for(spec, out):
    m = spec.get("music", spec.get("nhac", "lang_man"))
    if not m or kd(m) in ("khong", "none", "tat"):
        return None
    if re.search(r"\.(mp3|wav|m4a|ogg|flac)$", str(m), re.I):
        p = m if os.path.isabs(m) else os.path.join(spec["_base"], m)
        if not os.path.exists(p):
            p2 = os.path.join(TOOL_DIR, "nhac", os.path.basename(m))
            p = p2 if os.path.exists(p2) else None
        if not p:
            print(f"  [!] Không thấy file nhạc {m}, bỏ nhạc nền"); return None
    else:
        import nhac_nen
        p = nhac_nen.lay_nhac(kd(m))
    dst = os.path.join(out, "nhac_nen" + os.path.splitext(p)[1])
    shutil.copyfile(p, dst)
    return dst


# ================================================================ chạy
def prepare(spec, spec_path, work, use_voice):
    base = os.path.dirname(spec_path); spec["_base"] = base
    W, H = V.FORMATS[spec["format"]]
    raw = json.load(open(spec_path, encoding="utf-8-sig"))   # load_spec đã đặt tốc độ kiểu video khoa học (+30%)
    spec["rate"] = G.norm_rate(raw.get("rate") or RATE[spec["language"]])
    normalize(spec, base)
    spec["_title_card"] = spec.get("tieu_de_mo_dau", spec["format"] == "16:9")
    time_sentences(spec, work, use_voice)
    plans = [plan_scene(spec, i, W, H) for i in range(len(spec["scenes"]))]
    return W, H, base, plans


def main_v4(a, spec, spec_path):
    t_all = time.time()
    if a.xem_truoc:
        tmp = os.path.join(os.path.dirname(spec_path), "_xem_truoc_tam")
        W, H, base, plans = prepare(spec, spec_path, tmp, use_voice=False)
        shutil.rmtree(tmp, ignore_errors=True)
        pick = [(i, pl["dur"] * 0.65) for i, pl in enumerate(plans)]
        ims = stills(spec, plans, W, H, base, pick)
        V.contact_sheet({spec["scenes"][i]["id"]: ims[i] for i in sorted(ims)}, a.xem_truoc, W, H)
        for w in checks(spec):
            print("  [kịch bản] " + w)
        print(f"Xem trước: {a.xem_truoc}  ({len(plans)} cảnh, ~{spec['_total'] / FPS:.0f} s ước tính)")
        return
    ten = V.ten_goi(spec, spec_path)
    out = os.path.abspath(a.out) if a.out else os.path.join(ROOT, "file_yeu_cau", ten)
    os.makedirs(out, exist_ok=True)
    if not spec.get("post"):
        print('  [!] truyen.json chưa có mục "post" (tiêu đề, mô tả, hashtag): sẽ không có file đăng bài.')
    print(f"Vẽ gói truyện: {out}\n  {len(spec['scenes'])} cảnh, {sum(len(s['sentences']) for s in spec['scenes'])} câu, "
          f"khung {spec['format']}")
    W, H, base, plans = prepare(spec, spec_path, os.path.join(out, "_tam"), not getattr(a, "khong_giong", False))
    print(f"  Thời lượng {spec['_total'] / FPS:.0f} s theo {'giọng thật' if spec['_timing'] == 'exact' else 'ước tính'}")
    if a.chi_thumbnail:
        si, t = thumb_pick(spec, plans)
        make_thumb(spec, stills(spec, plans, W, H, base, [(si, t)])[si], os.path.join(out, "thumbnail.png"), W, H)
        print(f"Đã tạo lại {os.path.join(out, 'thumbnail.png')}"); return
    seg_dir = tempfile.mkdtemp(prefix="truyen_doan_")
    t0 = time.time()
    jobs = make_jobs(spec, plans, W, H, base, seg_dir)
    run_jobs(jobs)
    lst = os.path.join(seg_dir, "ds.txt")
    open(lst, "w").write("".join(f"file '{j['out']}'\n" for j in jobs))
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
                        os.path.join(out, "video_khong_tieng.mp4")], capture_output=True, text=True)
    shutil.rmtree(seg_dir, ignore_errors=True)
    if r.returncode != 0:
        raise Loi(f"FFmpeg lỗi khi nối đoạn: {r.stderr[-600:]}")
    secs = time.time() - t0
    print(f"  Vẽ xong {spec['_total'] / FPS:.0f} s video trong {secs:.0f} giây")
    spec["_music_file"] = music_for(spec, out)
    write_package(spec, out, W, H, secs)
    si, t = thumb_pick(spec, plans)
    pick = [(i, pl["dur"] * 0.65) for i, pl in enumerate(plans)]
    ims = stills(spec, plans, W, H, base, pick)
    timg = stills(spec, plans, W, H, base, [(si, t)])[si]
    make_thumb(spec, timg, os.path.join(out, "thumbnail.png"), W, H)
    V.contact_sheet({spec["scenes"][i]["id"]: ims[i] for i in sorted(ims)}, os.path.join(out, "_xem_truoc.png"), W, H)
    # bản sao truyen.json làm ve.json của gói (dang_bai.py đọc mục post), thêm ghi nguồn ảnh vào mô tả
    raw = json.load(open(spec_path, encoding="utf-8-sig"))
    if spec["_credits"] and isinstance(raw.get("post"), dict):
        lab = "Ảnh minh họa" if spec["language"] == "vi" else "Image credits"
        raw["post"]["description"] = (raw["post"].get("description", "") + f"\n\n{lab}:\n" +
                                      "\n".join("- " + c["ghi_nguon"] for c in spec["_credits"])).strip()
    json.dump(raw, open(os.path.join(out, "ve.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for w in checks(spec):
        print("  [kịch bản] " + w)
    print(f"XONG gói {ten}: {spec['_total'] / FPS:.0f} giây, mất {time.time() - t_all:.0f} giây.")
    print(f"GOI={out}")
