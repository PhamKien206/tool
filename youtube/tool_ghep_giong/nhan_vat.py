"""
THƯ VIỆN NHÂN VẬT CHIBI (bản 3) cho ve3.py
==========================================
Mỗi nhân vật gồm THÂN (đầu, tóc, áo, tay chân theo tư thế) và MẶT (mắt, mày, miệng theo biểu cảm).
Đổi biểu cảm = xóa mặt cũ rồi vẽ mặt mới, thân giữ nguyên, nên người xem luôn nhận ra nhân vật.

Tọa độ cục bộ: cao khoảng 110 đơn vị (đỉnh tóc y=-58, bàn chân y=52), tâm ngang x=0, y hướng xuống.
Phần tử dùng đúng định dạng phần tử trong ve.json (circle, ellipse, path, arc, line, dots...).

Thêm biểu cảm: viết thêm một nhánh trong face_parts() và thêm tên vào BIEU_CAM.
Thêm tư thế: thêm một nhánh trong _tay_chan() và thêm tên vào TU_THE.
Thêm kiểu tóc: thêm nhánh trong _toc() và tên vào KIEU_TOC.
"""
import hashlib
import math
import unicodedata

BIEU_CAM = {
    "binh_thuong": "bình thường", "vui": "vui", "buon": "buồn", "soc": "sốc", "gian": "giận",
    "suy_nghi": "suy nghĩ", "khinh_bi": "khinh bỉ", "so": "sợ", "dac_thang": "đắc thắng",
    "ngai": "ngại ngùng, đỏ mặt", "khoc": "khóc", "cuoi_nhe": "cười nhẹ", "nham_mat": "nhắm mắt (yên bình)",
}
TU_THE = {
    "dung": "đứng", "chi_tay": "chỉ tay", "om_dau": "ôm đầu", "chay": "chạy", "ngoi": "ngồi",
    "gio_tay": "giơ hai tay", "chong_nanh": "chống nạnh", "tay_cam": "tay chống cằm",
    "vay_tay": "vẫy tay", "vay_tay2": "vẫy tay (nhịp 2)", "om": "dang tay ôm (về phía trước mặt)",
    "nam_tay": "chìa tay nắm tay", "che_mat": "hai tay che mặt", "dua_do": "hai tay đưa món quà",
}
KIEU_TOC = ["ngan", "dai", "xu", "buoc", "duoi_ngua"]
AO = ["orange", "blue", "green", "purple", "red", "teal"]
MAU_TOC = ["#3b2a20", "#1f1f1f", "#6b4226", "#8a5a2b"]

# tên tiếng Anh / cách viết khác -> tên chuẩn
_ALIAS = {
    "happy": "vui", "smile": "vui", "sad": "buon", "shock": "soc", "shocked": "soc", "surprised": "soc",
    "kinh_ngac": "soc", "ngac_nhien": "soc", "bat_ngo": "soc", "angry": "gian", "tuc": "gian",
    "thinking": "suy_nghi", "think": "suy_nghi", "nghi": "suy_nghi", "to_mo": "suy_nghi",
    "smug": "khinh_bi", "contempt": "khinh_bi", "che": "khinh_bi", "scared": "so", "afraid": "so",
    "fear": "so", "lo": "so", "lo_lang": "so", "triumphant": "dac_thang", "proud": "dac_thang",
    "tu_hao": "dac_thang", "neutral": "binh_thuong", "normal": "binh_thuong",
    "stand": "dung", "point": "chi_tay", "chi": "chi_tay", "head": "om_dau", "run": "chay",
    "sit": "ngoi", "cheer": "gio_tay", "hips": "chong_nanh", "chin": "tay_cam",
    "shy": "ngai", "blush": "ngai", "e_then": "ngai", "xau_ho": "ngai", "ngai_ngung": "ngai", "do_mat": "ngai",
    "cry": "khoc", "crying": "khoc", "nuc_no": "khoc", "smile": "cuoi_nhe", "mim_cuoi": "cuoi_nhe",
    "hanh_phuc": "cuoi_nhe", "am_ap": "cuoi_nhe", "yen_binh": "nham_mat", "calm": "nham_mat",
    "wave": "vay_tay", "vay": "vay_tay", "hug": "om", "om_chat": "om", "hold_hand": "nam_tay",
    "cover_face": "che_mat", "give": "dua_do", "tang_qua": "dua_do",
}


def khong_dau(s):
    s = str(s or "").strip().lower().replace("đ", "d")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return "_".join(s.replace("-", " ").split())


def chuan_ten(s, bang, mac_dinh):
    k = khong_dau(s)
    k = _ALIAS.get(k, k)
    return k if k in bang else mac_dinh


def ngoai_hinh(cid, khai_bao=None):
    """Ngoại hình cố định theo id (băm id), ghi đè được bằng khai báo trong ve.json "characters"."""
    h = int(hashlib.md5(str(cid).encode("utf-8")).hexdigest(), 16)
    a = {"toc": KIEU_TOC[h % len(KIEU_TOC)], "mau_toc": MAU_TOC[(h >> 4) % len(MAU_TOC)],
         "ao": AO[(h >> 8) % len(AO)], "da": "#f6d2b0", "kinh": False, "ink": "black", "vay": False}
    for k, v in (khai_bao or {}).items():
        if k in a:
            a[k] = v
    a["toc"] = a["toc"] if a["toc"] in KIEU_TOC else "ngan"
    return a


# ---------------------------------------------------------------- tiện ích dựng phần tử
def C(c, r, **k):
    return {"type": "circle", "c": list(c), "r": r, **k}


def E(c, rx, ry, **k):
    return {"type": "ellipse", "c": list(c), "rx": rx, "ry": ry, **k}


def P(pts, **k):
    return {"type": "path", "points": [list(map(float, p)) for p in pts], **k}


def A(c, r, a0, a1, **k):
    return {"type": "arc", "c": list(c), "r": r, "start": a0, "end": a1, **k}


def D(pts, r=2.5, **k):
    return {"type": "dots", "points": [list(p) for p in pts], "r": r, **k}


HEAD = (0, -30)
HR = 21


def _toc(a, sau):
    """Tóc: sau=True -> phần sau đầu (vẽ trước đầu), sau=False -> mái trên đầu (vẽ sau đầu)."""
    ink, mt = a["ink"], a["mau_toc"]
    t = a["toc"]
    hx, hy = HEAD
    if sau:
        if t == "dai":
            return [P([[-22, -40], [-26, -22], [-25, -4], [-14, -2], [0, -6], [14, -2], [25, -4], [26, -22], [22, -40]],
                      smooth=True, closed=True, color=ink, fill=mt, w=4)]
        if t == "buoc":
            return [C([hx + 15, hy - 22], 8, color=ink, fill=mt, w=4)]
        if t == "duoi_ngua":
            return [P([[14, -46], [30, -40], [34, -22], [30, -6], [24, -18], [22, -34]], smooth=True, closed=True,
                      color=ink, fill=mt, w=4)]
        return []
    if t == "xu":
        pts = [[-22, -30], [-25, -42], [-16, -45], [-14, -56], [-4, -50], [2, -60], [8, -50], [17, -55], [17, -44],
               [26, -42], [22, -30], [12, -38], [0, -36], [-12, -38]]
        return [P(pts, closed=True, color=ink, fill=mt, w=4)]
    # ngắn / dài / búi: mái tóc úp trên đỉnh đầu, mép dưới so le như tóc mái
    pts = [[-22, -28], [-23, -40], [-15, -50], [0, -54], [15, -50], [23, -40], [22, -28], [16, -36], [8, -33],
           [1, -38], [-6, -34], [-14, -37]]
    return [P(pts, smooth=True, closed=True, color=ink, fill=mt, w=4)]


def _tay_chan(pose, a):
    """Tay, chân, ghế... theo tư thế. Trả về (phần vẽ trước thân, phần vẽ sau thân).
    Phần chân có cờ "_chan" để body_parts vẽ chân dưới váy khi nhân vật mặc váy."""
    ink, da = a["ink"], a["da"]
    arm = dict(color=ink, w=5.5)
    leg = dict(color=ink, w=6)

    def hand(p):
        return C(p, 3.6, color=ink, fill=da, w=2.5)

    def shoe(p, flip=1):
        return E(p, 5.5, 3.2, color=ink, fill="#4a4a4a", w=2.5)

    sau, truoc = [], []
    L0, R0 = [-13, -3], [13, -3]
    if pose == "chay":
        truoc += [P([[-6, 20], [-15, 34], [-27, 38]], **leg), P([[6, 20], [17, 33], [24, 48]], **leg),
                  shoe([-29, 39]), shoe([27, 49]),
                  P([L0, [-23, 6], [-27, 17]], **arm), hand([-27, 17]),
                  P([R0, [23, 7], [29, -4]], **arm), hand([29, -4]),
                  P([[-42, -14], [-30, -14]], color="gray", w=3), P([[-46, 0], [-32, 0]], color="gray", w=3),
                  P([[-42, 14], [-30, 14]], color="gray", w=3)]
        return sau, truoc
    if pose == "ngoi":
        sau.append({"type": "rect", "x": -16, "y": 22, "width": 26, "height": 28, "radius": 3, "color": ink,
                    "fill": "lightbrown", "w": 3.5})
        truoc += [P([[-6, 20], [12, 22], [13, 47]], **leg), P([[5, 20], [21, 22], [22, 47]], **leg),
                  shoe([16, 48]), shoe([25, 48])]
    else:
        truoc += [dict(x, _chan=True) for x in (P([[-6, 20], [-8, 34], [-9, 48]], **leg),
                                                 P([[6, 20], [8, 34], [9, 48]], **leg),
                                                 shoe([-11, 49]), shoe([11, 49]))]
    if pose == "vay_tay":
        truoc += [P([L0, [-19, 8], [-20, 18]], **arm), hand([-20, 18]),
                  P([R0, [26, -14], [30, -36]], **arm), hand([30, -36])]
    elif pose == "vay_tay2":
        truoc += [P([L0, [-19, 8], [-20, 18]], **arm), hand([-20, 18]),
                  P([R0, [28, -12], [40, -30]], **arm), hand([40, -30])]
    elif pose == "om":
        truoc += [P([L0, [-4, 2], [14, 4]], **arm), hand([14, 4]),
                  P([R0, [26, -2], [38, -2]], **arm), hand([38, -2])]
    elif pose == "nam_tay":
        truoc += [P([L0, [-19, 8], [-20, 18]], **arm), hand([-20, 18]),
                  P([R0, [24, 6], [34, 12]], **arm), hand([34, 12])]
    elif pose == "che_mat":
        truoc += [P([L0, [-20, -6], [-7, -24]], **arm), hand([-7, -26]),
                  P([R0, [20, -6], [7, -24]], **arm), hand([7, -26])]
    elif pose == "dua_do":
        truoc += [P([L0, [-10, 6], [2, 6]], **arm), P([R0, [22, 6], [14, 6]], **arm),
                  {"type": "rect", "x": -4, "y": -6, "width": 22, "height": 16, "radius": 2, "color": ink,
                   "fill": "red", "w": 3},
                  P([[7, -6], [7, 10]], color="yellow", w=3), P([[-4, 2], [18, 2]], color="yellow", w=3),
                  hand([2, 6]), hand([14, 6])]
    elif pose == "chi_tay":
        truoc += [P([L0, [-19, 8], [-20, 18]], **arm), hand([-20, 18]),
                  P([R0, [27, -10], [40, -19]], **arm), P([[40, -19], [47, -23]], color=ink, w=3.5), hand([40, -19])]
    elif pose == "om_dau":
        truoc += [P([L0, [-28, -12], [-21, -36]], **arm), hand([-21, -36]),
                  P([R0, [28, -12], [21, -36]], **arm), hand([21, -36])]
    elif pose == "gio_tay":
        truoc += [P([L0, [-24, -20], [-30, -38]], **arm), hand([-30, -38]),
                  P([R0, [24, -20], [30, -38]], **arm), hand([30, -38])]
    elif pose == "chong_nanh":
        truoc += [P([L0, [-27, 7], [-12, 16]], **arm), hand([-12, 16]),
                  P([R0, [27, 7], [12, 16]], **arm), hand([12, 16])]
    elif pose == "tay_cam":
        truoc += [P([L0, [-19, 8], [-20, 18]], **arm), hand([-20, 18]),
                  P([R0, [21, 6], [7, -12]], **arm), hand([7, -12])]
    else:  # dung, ngoi
        truoc += [P([L0, [-19, 8], [-20, 18]], **arm), hand([-20, 18]),
                  P([R0, [19, 8], [20, 18]], **arm), hand([20, 18])]
    return sau, truoc


def body_parts(a, pose="dung"):
    """Thân nhân vật (không có mặt)."""
    ink = a["ink"]
    sau, truoc = _tay_chan(pose, a)
    lean = 4 if pose == "chay" else 0
    if a.get("vay") and pose != "ngoi":
        chan = [x for x in truoc if x.get("_chan")]; truoc = [x for x in truoc if not x.get("_chan")]
        torso = P([[-13, -7], [13, -7], [15, 10], [21, 32], [0, 35], [-21, 32], [-15, 10]], smooth=False,
                  closed=True, color=ink, fill=a["ao"], w=4.5, shade=True)
        out = sau + chan + _toc(a, True) + [torso]
    else:
        torso = P([[-14 + lean, -7], [14 + lean, -7], [12, 22], [-12, 22]], smooth=False, closed=True, color=ink,
                  fill=a["ao"], w=4.5, shade=True)
        out = sau + _toc(a, True) + [torso]
    out += truoc
    out += [C(HEAD, HR, color=ink, fill=a["da"], w=4.5)]
    out += _toc(a, False)
    if a.get("kinh"):
        out += [C([-8, -30], 6, color=ink, w=2.5), C([8, -30], 6, color=ink, w=2.5),
                P([[-2, -31], [2, -31]], color=ink, w=2.5)]
    return out


def face_parts(expr="binh_thuong", blink=False, ink="black"):
    """Mặt theo biểu cảm. blink=True: mắt nhắm (chớp mắt)."""
    k = dict(color=ink, w=3)
    ex, ey = 8, -31
    dark = "#7a2430"

    def eyes_dot(dy=0, dx=0, r=2.6):
        if blink:
            return [P([[-ex - 3 + dx, ey + dy], [-ex + 3 + dx, ey + dy]], **k),
                    P([[ex - 3 + dx, ey + dy], [ex + 3 + dx, ey + dy]], **k)]
        return [D([[-ex + dx, ey + dy], [ex + dx, ey + dy]], r, color=ink)]

    def eyes_big(r=5, pr=1.8):
        if blink:
            return eyes_dot()
        return [C([-ex, ey], r, color=ink, fill="white", w=2.5), C([ex, ey], r, color=ink, fill="white", w=2.5),
                D([[-ex, ey + 0.5], [ex, ey + 0.5]], pr, color=ink)]

    cheeks = [C([-14, -23], 3, color="#f4a6a6", fill="#f4a6a6", w=1, wobble=False),
              C([14, -23], 3, color="#f4a6a6", fill="#f4a6a6", w=1, wobble=False)]
    if expr == "vui":
        eyes = eyes_dot() if blink else [A([-ex, ey + 1.5], 4, 200, 340, **k), A([ex, ey + 1.5], 4, 200, 340, **k)]
        mouth = [P([[-8, -23], [-4, -16], [0, -14.5], [4, -16], [8, -23]], smooth=True, closed=True, color=ink,
                   fill=dark, w=3)]
        return cheeks + eyes + mouth
    if expr == "buon":
        return eyes_dot(dy=1) + [P([[-12, -36], [-5, -39]], **k), P([[12, -36], [5, -39]], **k),
                                 A([0, -16], 6, 215, 325, **k),
                                 P([[-10, -27], [-11.5, -23], [-10, -21.5], [-8.5, -23]], smooth=True, closed=True,
                                   color="blue", fill="lightblue", w=1.5)]
    if expr == "soc":
        return eyes_big() + [A([-ex, -40], 5, 200, 340, **k), A([ex, -40], 5, 200, 340, **k),
                             E([0, -19], 4, 5.5, color=ink, fill=dark, w=3)]
    if expr == "gian":
        return eyes_dot(dy=1) + [P([[-13, -39], [-4, -35]], color=ink, w=3.8), P([[13, -39], [4, -35]], color=ink, w=3.8),
                                 P([[-7, -19], [-3, -22], [1, -20], [4, -22], [7, -19]], **k),
                                 C([-14, -23], 3, color="#f08080", fill="#f08080", w=1, wobble=False),
                                 C([14, -23], 3, color="#f08080", fill="#f08080", w=1, wobble=False)]
    if expr == "suy_nghi":
        return eyes_dot(dy=-2, dx=2) + [A([ex + 1, -39], 5, 200, 330, **k), P([[-12, -37], [-5, -37]], **k),
                                         P([[0, -21], [8, -22]], **k)]
    if expr == "khinh_bi":
        lids = [] if blink else [P([[-12, -32.5], [-4, -32.5]], color=ink, w=3.2), P([[4, -32.5], [12, -32.5]], color=ink, w=3.2)]
        return eyes_dot(dy=1, r=2.2) + lids + [A([ex, -40], 5, 200, 330, **k), P([[-12, -37], [-5, -36]], **k),
                                               P([[-6, -21], [2, -21], [8, -25]], smooth=True, **k)]
    if expr == "so":
        return eyes_big(r=4.5, pr=1.2) + [P([[-12, -38], [-5, -41]], **k), P([[12, -38], [5, -41]], **k),
                                          P([[-7, -20], [-3.5, -22], [0, -20], [3.5, -22], [7, -20]], **k),
                                          P([[22, -44], [19.5, -38], [22, -35], [24.5, -38]], smooth=True, closed=True,
                                            color="blue", fill="lightblue", w=2)]
    if expr == "dac_thang":
        eyes = eyes_dot() if blink else [A([-ex, ey - 1.5], 4, 20, 160, **k), A([ex, ey - 1.5], 4, 20, 160, **k)]
        return cheeks + eyes + [A([-ex, -39], 5, 200, 340, **k), A([ex, -39], 5, 200, 340, **k),
                                P([[-10, -24], [-5, -17], [0, -15.5], [5, -17], [10, -24]], smooth=True, closed=True,
                                  color=ink, fill="white", w=3),
                                P([[-8.5, -21.5], [8.5, -21.5]], color=ink, w=2)]
    blush = [E([-14, -23], 4.5, 2.6, color="#f28b9b", fill="#f7a8b4", w=1, wobble=False),
             E([14, -23], 4.5, 2.6, color="#f28b9b", fill="#f7a8b4", w=1, wobble=False)]
    if expr == "ngai":
        eyes = eyes_dot(dy=2) if blink else [A([-ex, ey + 3], 3.5, 200, 340, **k), A([ex, ey + 3], 3.5, 200, 340, **k)]
        return blush + eyes + [P([[-10, -24], [-7, -26], [-4, -24], [-1, -26]], color="#f08080", w=1.8),
                               A([0, -22], 3.5, 30, 150, **k)]
    if expr == "khoc":
        tears = [P([[-ex, -27], [-ex - 1, -18], [-ex + 1, -10]], smooth=True, color="#5aa9e6", w=3.2),
                 P([[ex, -27], [ex + 1, -18], [ex - 1, -10]], smooth=True, color="#5aa9e6", w=3.2)]
        return [A([-ex, ey - 1], 4, 20, 160, **k), A([ex, ey - 1], 4, 20, 160, **k),
                P([[-12, -38], [-5, -41]], **k), P([[12, -38], [5, -41]], **k),
                E([0, -18], 5, 3.5, color=ink, fill=dark, w=3)] + tears
    if expr == "cuoi_nhe":
        return cheeks + eyes_dot() + [A([0, -26], 6, 25, 155, **k)]
    if expr == "nham_mat":
        return cheeks + [A([-ex, ey - 1], 4, 20, 160, **k), A([ex, ey - 1], 4, 20, 160, **k),
                         A([0, -26], 5, 30, 150, **k)]
    # bình thường
    return eyes_dot() + [A([0, -27], 6, 30, 150, **k)]


# ---------------------------------------------------------------- ký hiệu cảm xúc kiểu truyện tranh
KY_HIEU = {"!": "chấm than (sốc)", "?": "dấu hỏi (thắc mắc)", "tim": "trái tim (thích)", "gian": "gân giận",
           "mo_hoi": "giọt mồ hôi (sợ, lo)", "buon": "vạch u ám (buồn)", "toc_do": "đường tốc độ",
           "lap_lanh": "lấp lánh (đắc thắng)"}

# cảm xúc của câu -> (biểu cảm nhân vật, ký hiệu)
_CAM_XUC = [
    (("soc", "kinh_ngac", "bat_ngo", "ngac_nhien", "surprise", "shock", "wow", "kinh_hoang", "sung_sot"), ("soc", "!")),
    (("to_mo", "thac_mac", "hoi", "curious", "confused", "question", "nghi_ngo", "hoai_nghi", "skeptic"), ("suy_nghi", "?")),
    (("suy_nghi", "think", "nghi"), ("suy_nghi", "?")),
    (("ngai", "e_then", "xau_ho", "shy", "do_mat"), ("ngai", "tim")),
    (("khoc", "cry", "nuc_no", "dau_kho", "dau_long"), ("khoc", "buon")),
    (("hanh_phuc", "am_ap", "diu_dang", "mim_cuoi", "nho_nhung", "nho"), ("cuoi_nhe", None)),
    (("vui", "thich", "yeu", "happy", "love", "excit", "hao_hung", "hai_long"), ("vui", "tim")),
    (("gian", "tuc", "angry", "buc", "phan_no"), ("gian", "gian")),
    (("so", "lo", "cang_thang", "scared", "afraid", "worr", "nervous", "hoang"), ("so", "mo_hoi")),
    (("buon", "sad", "that_vong", "tiec"), ("buon", "buon")),
    (("khinh", "che", "coi_thuong", "smug", "contempt"), ("khinh_bi", None)),
    (("dac_thang", "tu_hao", "proud", "triumph", "chien_thang", "thanh_cong"), ("dac_thang", "lap_lanh")),
    (("nhanh", "gap", "hurry", "fast", "voi"), (None, "toc_do")),
    (("binh_thuong", "neutral", "calm", "ke", "binh_tinh"), ("binh_thuong", None)),
]


def cam_xuc(emotion):
    """Cảm xúc tự do (vd "kinh ngạc", "tò mò") -> (biểu cảm, ký hiệu) hoặc (None, None)."""
    k = khong_dau(emotion)
    if not k:
        return None, None
    for keys, res in _CAM_XUC:
        if any(k == x or k.startswith(x) or x in k for x in keys):
            return res
    return None, None


def symbol_parts(kind):
    """Ký hiệu trong ô -50..50."""
    if kind == "!":
        return [P([[0, -42], [0, 12]], color="red", w=11), D([[0, 34]], 7, color="red"),
                P([[-34, -30], [-22, -20]], color="red", w=5), P([[34, -30], [22, -20]], color="red", w=5),
                P([[-40, 2], [-26, 2]], color="red", w=5), P([[40, 2], [26, 2]], color="red", w=5)]
    if kind == "?":
        return [P([[-18, -22], [-14, -36], [0, -42], [16, -34], [16, -18], [2, -8], [0, 10]], smooth=True,
                  color="orange", w=10), D([[0, 32]], 7, color="orange")]
    if kind == "tim":
        return [P([[0, 38], [-30, 8], [-38, -14], [-26, -32], [-8, -30], [0, -16], [8, -30], [26, -32], [38, -14],
                   [30, 8]], smooth=True, closed=True, color="red", fill="pink", w=6, shade=True)]
    if kind == "gian":
        out = []
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            out.append(A([sx * 30, sy * 30], 22, 0 if sx < 0 else 90, 90 if sx < 0 else 180,
                         color="red", w=7) if sy < 0 else
                       A([sx * 30, sy * 30], 22, 270 if sx < 0 else 180, 360 if sx < 0 else 270, color="red", w=7))
        return out
    if kind == "mo_hoi":
        return [P([[0, -40], [-20, 6], [-16, 26], [0, 34], [16, 26], [20, 6]], smooth=True, closed=True, color="blue",
                  fill="lightblue", w=6), A([0, 14], 10, 120, 200, color="white", w=4)]
    if kind == "buon":
        return [P([[x, -36], [x - 6, -18], [x + 6, 0], [x - 6, 18], [x, 36]], smooth=True, color="purple", w=5)
                for x in (-26, 0, 26)]
    if kind == "toc_do":
        return [P([[-46, y], [40, y]], color="gray", w=6) for y in (-26, 0, 26)]
    # lap_lanh
    return [{"type": "star", "c": [-16, -6], "r": 28, "points": 4, "inner": 0.3, "color": "orange",
             "fill": "lightyellow", "w": 5},
            {"type": "star", "c": [28, -30], "r": 14, "points": 4, "inner": 0.3, "color": "orange",
             "fill": "lightyellow", "w": 4},
            {"type": "star", "c": [24, 26], "r": 12, "points": 4, "inner": 0.3, "color": "orange",
             "fill": "lightyellow", "w": 4}]


# ---------------------------------------------------------------- đồ cầm tay (video truyện)
DO_CAM = {"o": "ô (dù) che trên đầu", "bo_hoa": "bó hoa", "vali": "vali kéo", "thu": "lá thư",
          "ly": "ly cà phê", "dien_thoai": "điện thoại", "cap": "cặp sách"}
_DO_ALIAS = {"umbrella": "o", "du": "o", "flowers": "bo_hoa", "hoa": "bo_hoa", "suitcase": "vali",
             "letter": "thu", "la_thu": "thu", "coffee": "ly", "ca_phe": "ly", "cup": "ly", "phone": "dien_thoai",
             "bag": "cap", "cap_sach": "cap", "balo": "cap"}
_TAY_PHAI = {"chi_tay": (40, -19), "nam_tay": (34, 12), "vay_tay": (30, -36), "vay_tay2": (40, -30),
             "om": (38, -2), "gio_tay": (30, -38), "chay": (29, -4), "tay_cam": (7, -12), "che_mat": (7, -26)}


def do_cam_parts(vat, pose="dung", mau=None, ink="black"):
    """Đồ vật nhân vật cầm ở tay phải (hoặc kéo bên trái với vali), tọa độ cục bộ như body_parts."""
    k = khong_dau(vat)
    k = _DO_ALIAS.get(k, k)
    hx, hy = _TAY_PHAI.get(pose, (20, 18))
    if k == "o":
        c = mau or "yellow"
        top = (8, -80)
        pts = [[top[0] - 54, top[1] + 6]]
        for i in range(0, 181, 12):
            a = math.radians(180 + i)
            pts.append([top[0] + 54 * math.cos(a), top[1] + 6 + 44 * math.sin(a)])
        scal = []
        for i in range(4):
            x0 = top[0] - 54 + i * 27
            scal += [[x0, top[1] + 6], [x0 + 13.5, top[1] + 13], [x0 + 27, top[1] + 6]]
        return [P([[hx, hy], [top[0] + 2, top[1] + 8]], color=ink, w=3),
                P(pts + scal[::-1], closed=True, color=ink, fill=c, w=4),
                P([[top[0], top[1] - 38], [top[0], top[1] - 46]], color=ink, w=3),
                P([[top[0] - 20, top[1] + 8], [top[0] - 6, top[1] - 34]], color=ink, w=2),
                P([[top[0] + 20, top[1] + 8], [top[0] + 6, top[1] - 34]], color=ink, w=2),
                P([[hx, hy], [hx + 3, hy + 5], [hx - 1, hy + 7]], color=ink, w=3)]
    if k == "bo_hoa":
        c = mau or "pink"
        out = [P([[hx - 2, hy + 6], [hx + 6, hy - 22]], color="green", w=3),
               P([[hx + 2, hy + 6], [hx + 14, hy - 18]], color="green", w=3),
               P([[hx, hy + 6], [hx - 6, hy - 18]], color="green", w=3),
               P([[hx - 7, hy - 4], [hx + 9, hy - 4], [hx + 4, hy + 10], [hx - 3, hy + 10]], closed=True, color=ink,
                 fill="#fff3d6", w=2.5)]
        for dx, dy in ((-7, -22), (6, -27), (16, -20), (0, -16), (10, -14)):
            out += [C([hx + dx, hy + dy], 5.5, color=ink, fill=c, w=2), C([hx + dx, hy + dy], 2, color="#ffe066",
                                                                            fill="#ffe066", w=1, wobble=False)]
        return out
    if k == "vali":
        c = mau or "teal"
        return [{"type": "rect", "x": -46, "y": 14, "width": 24, "height": 36, "radius": 4, "color": ink, "fill": c,
                 "w": 3},
                P([[-34, 14], [-34, 4], [-22, 4]], color=ink, w=3),
                P([[-40, 22], [-40, 44]], color=ink, w=2), P([[-28, 22], [-28, 44]], color=ink, w=2),
                C([-42, 51], 2.5, color=ink, fill="#333333", w=1), C([-26, 51], 2.5, color=ink, fill="#333333", w=1)]
    if k == "thu":
        return [{"type": "rect", "x": hx - 3, "y": hy - 12, "width": 18, "height": 12, "radius": 1, "color": ink,
                 "fill": mau or "white", "w": 2.5},
                P([[hx - 3, hy - 12], [hx + 6, hy - 5], [hx + 15, hy - 12]], color=ink, w=2),
                C([hx + 6, hy - 6], 2, color="red", fill="red", w=1, wobble=False)]
    if k == "ly":
        return [P([[hx - 6, hy - 14], [hx + 6, hy - 14], [hx + 4, hy + 2], [hx - 4, hy + 2]], closed=True, color=ink,
                  fill=mau or "white", w=2.5),
                P([[hx - 6.5, hy - 9], [hx + 6.2, hy - 9]], color="#8b5a2b", w=2.5),
                P([[hx - 2, hy - 18], [hx, hy - 23], [hx - 2, hy - 28]], smooth=True, color="gray", w=1.6)]
    if k == "dien_thoai":
        return [{"type": "rect", "x": hx - 4, "y": hy - 16, "width": 9, "height": 16, "radius": 2, "color": ink,
                 "fill": mau or "#333333", "w": 2},
                {"type": "rect", "x": hx - 2.5, "y": hy - 14, "width": 6, "height": 11, "radius": 1, "color": "#9fd3ff",
                 "fill": "#9fd3ff", "w": 1}]
    if k == "cap":
        c = mau or "brown"
        return [{"type": "rect", "x": hx - 6, "y": hy - 2, "width": 22, "height": 16, "radius": 3, "color": ink,
                 "fill": c, "w": 3},
                P([[hx, hy - 2], [hx + 2, hy - 7], [hx + 9, hy - 7], [hx + 11, hy - 2]], color=ink, w=2.5)]
    return []
