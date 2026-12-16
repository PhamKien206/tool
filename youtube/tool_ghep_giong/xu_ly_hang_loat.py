#!/usr/bin/env python3
"""
XỬ LÝ HÀNG LOẠT: file_yeu_cau  ->  ghép giọng  ->  file_thanh_qua
=================================================================
Quy trình:
    1. Gói video Claude tạo (thư mục hoặc file .zip) bỏ vào  file_yeu_cau/
    2. Chạy tool: tool liệt kê các gói đang chờ để bạn kiểm tra và chọn.
    3. Mỗi gói được ghép giọng (gọi ghep_giong.py), video ra tên  <ten_goi>.mp4
    4. Gói xong được chuyển sang  file_thanh_qua/<STT>_<ten_goi>/
    5. Tên gói, tên file, độ dài, giọng... được ghi vào  file_thanh_qua/danh_sach.csv
       Thư mục và video mang số thứ tự trùng cột STT: file_thanh_qua/008_<ten_goi>/008_<ten_goi>.mp4
       Gói lỗi vẫn ở lại file_yeu_cau (cũng được ghi vào danh sách) để chạy lại sau.

Cách dùng:
    python xu_ly_hang_loat.py                 hỏi chọn gói rồi chạy
    python xu_ly_hang_loat.py --tat-ca        chạy hết, không hỏi
    python xu_ly_hang_loat.py --voice vi-VN-HoaiMyNeural --rate +10%
        (các tùy chọn khác như --voice, --rate, --music, --no-subs được chuyển thẳng cho ghep_giong.py)
"""
import argparse, csv, datetime, json, os, re, shutil, subprocess, sys, zipfile

TOOL_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOL_DIR)
YEU_CAU = os.path.join(ROOT, "file_yeu_cau")
THANH_QUA = os.path.join(ROOT, "file_thanh_qua")
DANH_SACH = os.path.join(THANH_QUA, "danh_sach.csv")
COT = ["STT", "Ngày giờ", "Tên gói", "Tiêu đề", "File video", "Độ dài", "Giọng", "Trạng thái", "Ghi chú", "Nguồn ý tưởng"]

sys.path.insert(0, TOOL_DIR)
import ghep_giong as gg  # noqa: E402  (dùng lại find_pkg, Loi)
from dang_bai import viet_dang_bai  # noqa: E402


# ---------------------------------------------------------------- tiện ích
def ten_an_toan(name):
    """Tên gói dùng làm tên file: bỏ ký tự Windows cấm, giữ tiếng Việt."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    return name or "goi_video"


def cho_trong(parent, name):
    """Nếu file_thanh_qua/<name> đã có thì thêm _2, _3..."""
    p, k = os.path.join(parent, name), 2
    while os.path.exists(p):
        p = os.path.join(parent, f"{name}_{k}"); k += 1
    return p


def do_dai(path):
    try:
        s = gg.duration(path)
        return f"{int(s // 60)}:{int(s % 60):02d}"
    except Exception:
        return ""


def doc_meta(pkg):
    try:
        return json.load(open(os.path.join(pkg, "kich_ban.json"), encoding="utf-8-sig"))
    except Exception:
        return {}


def tieu_de(meta):
    t = meta.get("title")
    if not t and meta.get("scenes"):
        t = meta["scenes"][0].get("title", "")
    return t or ""


def stt_tiep_theo():
    """STT kế tiếp = lớn hơn mọi STT trong danh_sach.csv và mọi thư mục 'NNN_...' trong file_thanh_qua."""
    lon = 0
    if os.path.exists(DANH_SACH):
        try:
            with open(DANH_SACH, encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    if str(r.get("STT", "")).strip().isdigit():
                        lon = max(lon, int(r["STT"]))
        except (OSError, csv.Error):
            pass
    if os.path.isdir(THANH_QUA):
        for fn in os.listdir(THANH_QUA):
            m = re.match(r"(\d+)_", fn)
            if m and os.path.isdir(os.path.join(THANH_QUA, fn)):
                lon = max(lon, int(m.group(1)))
    return lon + 1


def ten_co_stt(stt, ten):
    """Tên thư mục/video có số thứ tự đứng trước để Explorer xếp đúng thứ tự làm: 008_ten_goi"""
    return f"{stt:03d}_{ten}"


def ghi_danh_sach(row, stt=None):
    os.makedirs(THANH_QUA, exist_ok=True)
    moi = not os.path.exists(DANH_SACH)
    if stt is None:
        stt = stt_tiep_theo()
    row = {"STT": stt, "Ngày giờ": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), **row}
    try:
        with open(DANH_SACH, "a", encoding="utf-8-sig" if moi else "utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COT)
            if moi:
                w.writeheader()
            w.writerow({k: row.get(k, "") for k in COT})
    except PermissionError:
        print(f"  [!] Không ghi được {DANH_SACH} (đang mở trong Excel?). Tắt Excel rồi chạy lại lần sau.")


# ---------------------------------------------------------------- tìm gói
def giai_nen_zip():
    """Giải nén mọi file .zip trong file_yeu_cau thành thư mục cùng tên, rồi xóa file zip."""
    for fn in sorted(os.listdir(YEU_CAU)):
        if not fn.lower().endswith(".zip"):
            continue
        z = os.path.join(YEU_CAU, fn)
        dst = cho_trong(YEU_CAU, ten_an_toan(fn[:-4]))
        try:
            with zipfile.ZipFile(z) as zf:
                zf.extractall(dst)
            os.remove(z)
            print(f"  Đã giải nén {fn} -> {os.path.basename(dst)}")
        except (zipfile.BadZipFile, OSError) as ex:
            print(f"  [!] Không giải nén được {fn}: {ex}")


def tim_goi():
    """Mỗi thư mục con trực tiếp của file_yeu_cau là một gói."""
    goi = []
    for fn in sorted(os.listdir(YEU_CAU)):
        top = os.path.join(YEU_CAU, fn)
        if not os.path.isdir(top) or fn.startswith((".", "_")):
            continue
        try:
            pkg = gg.find_pkg(top)
        except gg.Loi:
            print(f"  (Bỏ qua '{fn}': không có kich_ban.json)")
            continue
        meta = doc_meta(pkg)
        n = sum(len(sc.get("sentences", [])) for sc in meta.get("scenes", []))
        goi.append({"ten": fn, "top": top, "pkg": pkg, "meta": meta, "so_cau": n})
    return goi


def chon_goi(goi):
    print("\nCác gói đang chờ trong file_yeu_cau:\n")
    for i, g in enumerate(goi, 1):
        print(f"  {i:>2}. {g['ten']:<30} {tieu_de(g['meta'])[:40]:<40} {g['so_cau']} câu")
    print("\nEnter = chạy tất cả  |  gõ số để chọn (vd: 1 3)  |  q = thoát")
    while True:
        s = input("> ").strip().lower()
        if s in ("q", "thoat", "exit"):
            return []
        if not s:
            return goi
        so = re.findall(r"\d+", s)
        if so and all(1 <= int(x) <= len(goi) for x in so):
            return [goi[int(x) - 1] for x in dict.fromkeys(so)]
        print(f"  Gõ số từ 1 đến {len(goi)}, cách nhau bằng dấu cách.")


def don_tam(goi_xong):
    """Video xong thì xóa file trung gian: _tam/, video_khong_tieng.mp4 (hình chưa tiếng), _xem_truoc.png.
    Giữ: video, thumbnail, file đăng bài, ve.json (sửa rồi chạy lại lam_video.py để làm lại), kich_ban.*."""
    shutil.rmtree(os.path.join(goi_xong, "_tam"), ignore_errors=True)
    shutil.rmtree(os.path.join(goi_xong, "_xem_thu"), ignore_errors=True)   # trang xem thử (bản 3)
    for fn in ("video_khong_tieng.mp4", "_xem_truoc.png", "xem_thu.html"):
        try:
            os.remove(os.path.join(goi_xong, fn))
        except OSError:
            pass


# ---------------------------------------------------------------- xử lý 1 gói
def xu_ly(g, extra):
    ten = ten_an_toan(g["ten"])
    stt = stt_tiep_theo()          # giữ số này cho cả thư mục, tên video và dòng danh sách
    ten_stt = ten_co_stt(stt, ten)
    video = f"{ten_stt}.mp4"
    print(f"\n{'=' * 60}\n  GÓI: {g['ten']}\n{'=' * 60}", flush=True)
    cmd = [sys.executable, os.path.join(TOOL_DIR, "ghep_giong.py"), g["pkg"], "-o", video, "--no-open", *extra]
    rc = subprocess.run(cmd).returncode
    meta = g["meta"]
    giong = next((extra[i + 1] for i, x in enumerate(extra[:-1]) if x == "--voice"), meta.get("voice", ""))
    row = {"Tên gói": g["ten"], "Tiêu đề": tieu_de(meta), "Giọng": giong, "Nguồn ý tưởng": meta.get("nguon", "")}
    out = os.path.join(g["pkg"], video)
    if rc != 0 or not os.path.exists(out):
        ghi_danh_sach({**row, "Trạng thái": "LỖI", "Ghi chú": "vẫn ở file_yeu_cau, xem lỗi phía trên"}, stt)
        return False

    # chuyển sang file_thanh_qua/<STT>_<ten_goi>/ (bỏ lớp thư mục lồng nếu giải nén bị lồng)
    dst = cho_trong(THANH_QUA, ten_stt)
    os.makedirs(THANH_QUA, exist_ok=True)
    try:
        shutil.move(g["pkg"], dst)
        if os.path.normpath(g["pkg"]) != os.path.normpath(g["top"]) and os.path.isdir(g["top"]):
            con_file = any(fs for _, _, fs in os.walk(g["top"]))
            if not con_file:
                shutil.rmtree(g["top"])
            else:
                print(f"  (Thư mục {g['top']} còn file khác, giữ nguyên)")
    except OSError as ex:
        ghi_danh_sach({**row, "File video": out, "Trạng thái": "XONG, CHƯA CHUYỂN",
                       "Ghi chú": f"không chuyển được: {ex}"}, stt)
        print(f"  [!] Video đã xong nhưng không chuyển được sang file_thanh_qua: {ex}\n"
              "      (Có thể đang mở file trong thư mục này. Tắt đi rồi chạy lại.)")
        return False

    final = os.path.join(dst, video)
    don_tam(dst)
    try:
        db = viet_dang_bai(dst, final)
        if db:
            print(f"  -> {db}")
    except (OSError, ValueError) as ex:
        print(f"  [!] Không tạo được file đăng bài: {ex}")
    ghi_danh_sach({**row, "File video": os.path.relpath(final, THANH_QUA), "Độ dài": do_dai(final),
                   "Trạng thái": "XONG"}, stt)
    print(f"  -> {final}")
    return True


# ---------------------------------------------------------------- chính
def main():
    ap = argparse.ArgumentParser(description="Chạy hàng loạt các gói trong file_yeu_cau")
    ap.add_argument("--tat-ca", action="store_true", help="chạy hết, không hỏi chọn")
    ap.add_argument("--goi", action="append", help="chỉ chạy gói có tên này (dùng nhiều lần được)")
    a, extra = ap.parse_known_args()

    gg.need_ffmpeg()
    os.makedirs(YEU_CAU, exist_ok=True); os.makedirs(THANH_QUA, exist_ok=True)
    giai_nen_zip()
    goi = tim_goi()
    if not goi:
        print(f"\nKhông có gói nào trong {YEU_CAU}.\n"
              "Bỏ thư mục gói (hoặc file .zip) Claude gửi vào đó rồi chạy lại.")
        return
    if a.goi:
        goi = [g for g in goi if g["ten"] in a.goi]
        if not goi:
            raise gg.Loi(f"Không thấy gói {', '.join(a.goi)} trong {YEU_CAU}")
    chon = goi if (a.tat_ca or a.goi) else chon_goi(goi)
    if not chon:
        print("Đã thoát, không chạy gói nào.")
        return

    ok = [g["ten"] for g in chon if xu_ly(g, extra)]
    loi = [g["ten"] for g in chon if g["ten"] not in ok]
    print(f"\n{'=' * 60}\nXONG {len(ok)}/{len(chon)} gói.")
    if loi:
        print(f"Lỗi (vẫn ở file_yeu_cau): {', '.join(loi)}")
    print(f"Danh sách: {DANH_SACH}")
    if ok and sys.platform == "win32":
        subprocess.Popen(["explorer", os.path.normpath(THANH_QUA)])


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    try:
        main()
    except gg.Loi as e:
        print(f"\n[LỖI] {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nĐã dừng. Gói đang làm dở vẫn ở file_yeu_cau, chạy lại sẽ làm tiếp.")
        sys.exit(130)
