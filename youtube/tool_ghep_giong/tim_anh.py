#!/usr/bin/env python3
"""
TÌM ẢNH MIỄN PHÍ BẢN QUYỀN cho cảnh truyện quá cầu kỳ để vẽ bằng code
=====================================================================
Dùng Openverse (api.openverse.org, không cần tài khoản), CHỈ lấy ảnh có giấy phép cho phép dùng thương mại
và chỉnh sửa: CC0, Public Domain, CC BY, CC BY-SA. Ảnh tải về lưu trong thư mục "anh_tai" cạnh truyen.json
kèm thông tin tác giả; tên tác giả được ghi vào nguon_anh.txt và mô tả bài đăng (CC BY bắt buộc ghi nguồn).

Trong truyen.json:
    "bg": {"tim": "rainy night street illustration", "loai": "illustration", "chon": 1}
        tim   từ khóa (tiếng Anh cho nhiều kết quả)
        loai  illustration (tranh minh họa, mặc định) | photograph (ảnh chụp) | digitized_artwork (tranh vẽ)
        chon  lấy kết quả thứ mấy (1 = đầu tiên), đổi số nếu ảnh không hợp
        loc_anh "tranh"  làm ảnh chụp trông như tranh vẽ

Chạy tay để xem trước các kết quả:
    python tim_anh.py "couple umbrella rain" [illustration] [9:16]
"""
import hashlib, io, json, os, re, sys, urllib.parse, urllib.request

API = "https://api.openverse.org/v1/images/"
UA = "story-video-tool/1.0"
GIAY_PHEP_OK = {"cc0", "pdm", "by", "by-sa"}


class LoiAnh(Exception):
    pass


def _get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json, image/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def tim(q, loai="illustration", fmt="9:16", n=12):
    """Tìm theo thứ tự lùi dần: đúng loại + đúng khổ -> đúng loại -> mọi loại + đúng khổ -> mọi loại."""
    base = {"q": q, "license": ",".join(sorted(GIAY_PHEP_OK)), "page_size": str(n), "mature": "false"}
    asp = "tall" if fmt == "9:16" else "wide"
    for cat, ar in ((loai, asp), (loai, None), (None, asp), (None, None)):
        p = dict(base)
        if cat:
            p["category"] = cat
        if ar:
            p["aspect_ratio"] = ar
        res = json.loads(_get(API + "?" + urllib.parse.urlencode(p))).get("results", [])
        res = [r for r in res if r.get("license") in GIAY_PHEP_OK and r.get("url")]
        if res:
            for r in res:
                r["_loai_tim"] = cat
            return res
    return []


def ghi_nguon(r):
    lic = r.get("license", ""); ver = r.get("license_version") or ""
    ten = {"cc0": "CC0", "pdm": "Public Domain"}.get(lic, f"CC {lic.upper()} {ver}".strip())
    tg = r.get("creator") or "không rõ tác giả"
    return f"\"{r.get('title') or 'ảnh'}\" - {tg} ({r.get('source') or r.get('provider')}), {ten}"


def giai_quyet(bg, base_dir, fmt="9:16"):
    """{"tim": ...} -> {"anh": đường dẫn, "_nguon": {...}, ...}. Có cache theo từ khóa."""
    from PIL import Image
    q = str(bg["tim"]).strip(); loai = bg.get("loai", "illustration"); chon = max(1, int(bg.get("chon", 1)))
    folder = os.path.join(base_dir, "anh_tai"); os.makedirs(folder, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "_", q.lower()).strip("_")[:40] or "anh"
    key = hashlib.md5(f"{q}|{loai}|{chon}|{fmt}".encode()).hexdigest()[:6]
    path = os.path.join(folder, f"{slug}_{key}.jpg"); info_p = path[:-4] + ".json"
    out = {k: v for k, v in bg.items() if k not in ("tim", "loai", "chon")}
    if os.path.exists(path) and os.path.exists(info_p):
        out["anh"] = path; out["_nguon"] = json.load(open(info_p, encoding="utf-8"))
        if out["_nguon"].get("loc_anh") and "loc_anh" not in out:
            out["loc_anh"] = out["_nguon"]["loc_anh"]
        return out
    print(f"  Tìm ảnh: \"{q}\" ({loai or 'mọi loại'})...", flush=True)
    try:
        res = tim(q, loai, fmt)
    except Exception as ex:
        raise LoiAnh(f"Không tìm được ảnh cho \"{q}\" ({ex}). Kiểm tra mạng, hoặc đổi sang bối cảnh vẽ / ảnh của bạn.")
    if not res:
        raise LoiAnh(f"Không có ảnh miễn phí bản quyền nào cho \"{q}\". Thử từ khóa tiếng Anh khác.")
    tried = 0
    for r in res[chon - 1:] + res[:chon - 1]:
        try:
            raw = _get(r["url"], 40)
            im = Image.open(io.BytesIO(raw)); im.load()
            if min(im.size) < 500:
                continue
            im.convert("RGB").save(path, quality=93)   # mã hóa lại: không giữ dữ liệu lạ trong file tải về
        except Exception:
            tried += 1
            if tried > 6:
                break
            continue
        info = {"ghi_nguon": ghi_nguon(r), "trang": r.get("foreign_landing_url", ""), "tac_gia": r.get("creator"),
                "giay_phep": r.get("license"), "giay_phep_url": r.get("license_url"), "tu_khoa": q,
                "kich_thuoc": list(im.size)}
        if loai == "illustration" and r.get("_loai_tim") != "illustration" and "loc_anh" not in out:
            out["loc_anh"] = "tranh"   # không có tranh minh họa, lấy ảnh chụp: làm mềm cho giống tranh
            info["loc_anh"] = "tranh"
        json.dump(info, open(info_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        out["anh"] = path; out["_nguon"] = info
        print(f"    -> {os.path.basename(path)}  {info['ghi_nguon']}")
        return out
    raise LoiAnh(f"Tải ảnh cho \"{q}\" thất bại. Thử lại sau hoặc đổi từ khóa.")


if __name__ == "__main__":
    q = sys.argv[1] if len(sys.argv) > 1 else "couple umbrella rain"
    loai = sys.argv[2] if len(sys.argv) > 2 else "illustration"
    fmt = sys.argv[3] if len(sys.argv) > 3 else "9:16"
    for i, r in enumerate(tim(q, loai, fmt), 1):
        print(f"{i:2d}. {ghi_nguon(r)}\n    {r.get('url')}")
