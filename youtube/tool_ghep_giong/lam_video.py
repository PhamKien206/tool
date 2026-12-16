#!/usr/bin/env python3
"""
LÀM VIDEO TỪ ĐẦU ĐẾN CUỐI
=========================
    ve.json  ->  vẽ gói vào file_yeu_cau/<ten>/  ->  ghép giọng  ->  file_thanh_qua/<STT>_<ten>/  + danh_sach.csv

Cách dùng:
    python lam_video.py file_yeu_cau/<ten>/ve.json
    python lam_video.py ve.json --chi-ve              chỉ vẽ gói vào file_yeu_cau, chưa ghép giọng
    python lam_video.py ve.json --voice vi-VN-HoaiMyNeural --music nhac.mp3
        (tùy chọn khác được chuyển cho ghep_giong.py)
"""
import argparse, os, subprocess, sys

TOOL_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOL_DIR)


def main():
    ap = argparse.ArgumentParser(description="Vẽ + ghép giọng + chuyển sang file_thanh_qua")
    ap.add_argument("spec", help="file ve.json")
    ap.add_argument("--chi-ve", action="store_true", help="chỉ vẽ gói, để trong file_yeu_cau")
    a, extra = ap.parse_known_args()
    spec = os.path.abspath(a.spec)

    sys.path.insert(0, TOOL_DIR)
    from ve_video import load_spec, ten_goi
    ten = ten_goi(load_spec(spec), spec)
    out = os.path.join(ROOT, "file_yeu_cau", ten)

    print(f"[1/2] Vẽ hình -> {out}", flush=True)
    rc = subprocess.run([sys.executable, os.path.join(TOOL_DIR, "ve_video.py"), spec, "--out", out]).returncode
    if rc != 0:
        sys.exit(rc)
    if a.chi_ve:
        print(f"\nĐã vẽ xong, gói nằm trong file_yeu_cau/{ten}. Kiểm tra rồi chạy CHAY_TOOL.bat.")
        return
    print("\n[2/2] Ghép giọng + chuyển sang file_thanh_qua", flush=True)
    rc = subprocess.run([sys.executable, os.path.join(TOOL_DIR, "xu_ly_hang_loat.py"), "--goi", ten, *extra]).returncode
    sys.exit(rc)


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    main()
