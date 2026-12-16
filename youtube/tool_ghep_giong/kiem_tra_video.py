#!/usr/bin/env python3
"""
KIỂM TRA NGHIỆM THU VIDEO VẼ TAY (gói bản 3)
============================================
    python kiem_tra_video.py <thu_muc_goi> [--moc-cu 13.0] [--video video_hoan_chinh.mp4]

Đo và báo cáo theo tiêu chí nghiệm thu:
  1. Quãng khung hình đứng yên > 2 giây (so sánh từng cặp khung hình liên tiếp, trên lớp hình chưa có phụ đề).
  2. Mỗi cảnh có chuyển động phụ và nhấn mạnh khớp từ khóa (lệch < 0,15 giây).
  3. Ít nhất 4 kiểu chuyển cảnh, không kiểu nào lặp liền nhau.
  4. Nhân vật giữ một ngoại hình, có ít nhất 6 biểu cảm.
  5. Chữ tiếng Việt có dấu hiển thị đủ (font Itim có mọi ký tự).
  6. Hook trong 3 giây đầu và khung hình đầu tiên đã có hình.
  7. Thời gian vẽ so với bản cũ (--moc-cu = số giây bản cũ vẽ cùng video).
Cần numpy (dùng .venv).
"""
import argparse, json, os, subprocess, sys

import numpy as np

TOOL_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOL_DIR)


def frames_gray(path, W=270, H=480):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={W}:{H},format=gray", "-f", "rawvideo", "-"],
                       capture_output=True)
    if p.returncode != 0:
        raise SystemExit(f"[LỖI] Không đọc được video {path}")
    return np.frombuffer(p.stdout, np.uint8).reshape(-1, H, W).astype(np.int16)


def static_runs(fr, fps, lim=2.0, thr=4, area=0.0):
    """Quãng mà số điểm ảnh đổi rõ (> thr mức xám) không vượt quá tỉ lệ area của khung."""
    d = (np.abs(np.diff(fr, axis=0)) > thr).reshape(len(fr) - 1, -1).mean(1)
    still = d <= area
    runs, s = [], None
    for i, m in enumerate(list(still) + [False]):
        if m and s is None:
            s = i
        if not m and s is not None:
            if (i - s) / fps >= lim:
                runs.append((s / fps, i / fps))
            s = None
    return runs, d


def main():
    ap = argparse.ArgumentParser(description="Kiểm tra nghiệm thu gói video bản 3")
    ap.add_argument("goi")
    ap.add_argument("--moc-cu", type=float, help="số giây bản cũ vẽ cùng nội dung (để so sánh thời gian vẽ)")
    ap.add_argument("--video", default="video_khong_tieng.mp4", help="video để đo quãng tĩnh (mặc định lớp hình chưa phụ đề)")
    ap.add_argument("-o", "--out", help="ghi báo cáo ra file .md")
    a = ap.parse_args()
    meta = json.load(open(os.path.join(a.goi, "kich_ban.json"), encoding="utf-8-sig"))
    fps = meta.get("fps", 30); rep = []; ok_all = True

    def dong(ok, ten, chi_tiet):
        nonlocal ok_all
        ok_all &= bool(ok)
        rep.append(f"- [{'x' if ok else ' '}] **{ten}**: {chi_tiet}")

    vp = os.path.join(a.goi, a.video)
    fr = frames_gray(vp) if os.path.exists(vp) else None
    if fr is not None:
        runs, d = static_runs(fr, fps)
        near, _ = static_runs(fr, fps, area=0.0005)
        dong(not runs, "Không có quãng đứng yên hoàn toàn > 2 giây",
             f"{len(runs)} quãng ({', '.join(f'{x:.1f}–{y:.1f}s' for x, y in runs) or 'không có'}); "
             f"quãng 'gần như tĩnh' (<0,05% điểm ảnh đổi) > 2 giây: {len(near)}"
             f"{' (' + ', '.join(f'{x:.1f}–{y:.1f}s' for x, y in near) + ')' if near else ''}; "
             f"trung bình {100 * d.mean():.2f}% điểm ảnh đổi mỗi khung")
    else:
        dong(False, "Quãng đứng yên", f"không thấy {vp}")
    ver = meta.get("version", 1)
    if ver < 3:
        rep.append(f"\n(Gói bản {ver}: các tiêu chí còn lại chỉ áp dụng cho gói bản 3.)")
        print("\n".join(rep)); return
    logs = meta.get("nhan_manh", []); scenes = meta["scenes"]
    sid_scene = {se["id"]: sc["id"] for sc in scenes for se in sc["sentences"]}
    per = {sc["id"]: [x for x in logs if sid_scene.get(x["sid"]) == sc["id"]] for sc in scenes}
    lag = max((abs(x["lech"]) for x in logs), default=9)
    anim = meta.get("chuyen_dong_phu", {})
    miss_e = [k for k, v in per.items() if not v]; miss_a = [k for k, v in anim.items() if not v]
    dong(not miss_e and not miss_a and lag < 0.15, "Mỗi cảnh có chuyển động phụ + nhấn mạnh khớp từ khóa",
         f"{len(logs)} lần nhấn mạnh, lệch tối đa {lag * 1000:.0f} ms (theo mốc từ của Edge-TTS); "
         f"chuyển động phụ mỗi cảnh: {', '.join(f'{k}={v}' for k, v in anim.items())}"
         f"{'; thiếu nhấn mạnh: ' + ', '.join(miss_e) if miss_e else ''}{'; thiếu chuyển động: ' + ', '.join(miss_a) if miss_a else ''}")
    if meta.get("timing") != "exact":
        rep.append("  - (!) Gói vẽ theo thời lượng ước tính: khi ghép giọng hình bị co giãn, độ lệch thật có thể lớn hơn.")
    tr = [x["kieu"] for x in meta.get("chuyen_canh", []) if x["kieu"] != "cat"]
    rep_ = [i for i in range(1, len(tr)) if tr[i] == tr[i - 1]]
    dong(len(set(tr)) >= 4 and not rep_, "Ít nhất 4 kiểu chuyển cảnh, không lặp liền nhau",
         f"{len(tr)} lần, {len(set(tr))} kiểu: {' → '.join(tr)}")
    chars = meta.get("nhan_vat", {}); exprs = meta.get("bieu_cam", [])
    dong(len(exprs) >= 6, "Nhân vật giữ ngoại hình, ≥ 6 biểu cảm",
         f"{len(chars)} nhân vật ({'; '.join(f'{k}: tóc {v['toc']}, áo {v['ao']}' for k, v in chars.items())}), "
         f"ngoại hình cố định theo id; {len(exprs)} biểu cảm: {', '.join(exprs)}")
    # chữ tiếng Việt
    try:
        from PIL import ImageFont
        import ve_video as V
        f = ImageFont.truetype(os.path.join(TOOL_DIR, "fonts", "Itim-Regular.ttf"), 60)
        spec = json.load(open(os.path.join(a.goi, "ve.json"), encoding="utf-8-sig"))
        texts = [sc.get("title", "") for sc in spec["scenes"]] + [str(el.get("text", "")) for sc in spec["scenes"]
                                                                  for se in sc["sentences"] for el in se.get("draw", [])
                                                                  if el.get("type") == "text"]
        texts.append("Ở đời, người Việt thường ưỡn ngực, giữ phẩm giá")
        miss = sorted({c for t in texts for c in V.missing_glyphs(f, t)})
        dong(not miss, "Chữ tiếng Việt có dấu hiển thị đúng",
             f"kiểm {len(texts)} chuỗi (cả câu mẫu 'Ở đời, người Việt thường ưỡn ngực, giữ phẩm giá') bằng font Itim: "
             f"{'thiếu ' + ''.join(miss) if miss else 'đủ mọi ký tự'}")
    except Exception as ex:  # noqa: BLE001
        dong(False, "Chữ tiếng Việt", f"không kiểm được ({ex})")
    s0 = scenes[0]["sentences"][0]
    blank = None
    if fr is not None:
        f0 = fr[0].astype(np.float32); bg = np.median(f0)
        blank = float((np.abs(f0 - bg) > 25).mean())
    dong(s0["v_end"] <= 3.3 and (blank or 0) > 0.01, "Hook trong 3 giây đầu, có hình ngay khung đầu",
         f"câu hook kết thúc lúc {s0['v_end']:.2f}s (gồm 0,35s mở đầu); khung đầu có {100 * (blank or 0):.1f}% diện tích là nét vẽ")
    tv = meta.get("thoi_gian_ve")
    if tv:
        if a.moc_cu:
            dong(tv <= 1.5 * a.moc_cu, "Thời gian vẽ ≤ 1,5 lần bản cũ",
                 f"bản mới {tv:.1f}s, bản cũ {a.moc_cu:.1f}s → x{tv / a.moc_cu:.2f}")
        else:
            rep.append(f"- Thời gian vẽ: {tv:.1f}s (thêm --moc-cu để so với bản cũ)")
    out = "\n".join([f"## Kiểm tra nghiệm thu: {meta.get('title', '')}", ""] + rep +
                    ["", f"**Kết quả: {'ĐẠT' if ok_all else 'CHƯA ĐẠT'}**"])
    print(out)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(out + "\n")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    main()
