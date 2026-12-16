#!/usr/bin/env python3
"""
TẠO FILE NỘI DUNG ĐĂNG BÀI cho một gói video
============================================
Đọc mục "post" trong ve.json của gói, viết file theo đúng ngôn ngữ của video:
    tiếng Việt -> <ten>_dang_bai.txt      tiếng Anh -> <ten>_post.txt

Tự chạy sau khi xu_ly_hang_loat.py / lam_video.py làm xong. Chạy tay để tạo lại:
    python dang_bai.py <thu_muc_goi>

Mục "post" trong ve.json:
    "post": {
      "titles": ["tiêu đề 1 (đề xuất)", "tiêu đề 2", "tiêu đề 3"],
      "description": "mô tả YouTube, nhiều dòng",
      "caption": "caption ngắn cho TikTok / Reels / Facebook",
      "hashtags": ["#khoahoc", "#vutru"],
      "pinned_comment": "câu hỏi ghim ở bình luận (tùy chọn)"
    }
"""
import json, os, subprocess, sys

LABELS = {
    "vi": {"file": "_dang_bai.txt", "titles": "TIÊU ĐỀ (chọn 1, số 1 là đề xuất)",
           "desc": "MÔ TẢ (YouTube)", "caption": "CAPTION (TikTok / Reels / Facebook)", "tags": "HASHTAG",
           "pin": "BÌNH LUẬN GHIM", "info": "THÔNG TIN VIDEO", "file_l": "File", "dur": "Độ dài",
           "fmt": "Khung hình", "voice": "Giọng đọc", "thumb": "Thumbnail"},
    "en": {"file": "_post.txt", "titles": "TITLE (pick one, #1 recommended)",
           "desc": "DESCRIPTION (YouTube)", "caption": "CAPTION (TikTok / Reels / Facebook)", "tags": "HASHTAGS",
           "pin": "PINNED COMMENT", "info": "VIDEO INFO", "file_l": "File", "dur": "Length",
           "fmt": "Format", "voice": "Voice", "thumb": "Thumbnail"},
}


def _dur(path):
    try:
        s = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                  path], capture_output=True, text=True).stdout)
        return f"{int(s // 60)}:{int(s % 60):02d}"
    except (ValueError, OSError):
        return "?"


def viet_dang_bai(pkg, video=None):
    """Viết file đăng bài trong thư mục gói. Trả về đường dẫn file, hoặc None nếu ve.json không có mục post."""
    ve = os.path.join(pkg, "ve.json")
    if not os.path.exists(ve):
        return None
    spec = json.load(open(ve, encoding="utf-8-sig"))
    post = spec.get("post")
    if not post:
        return None
    lang = spec.get("language", "vi"); L = LABELS.get(lang, LABELS["vi"])
    ten = os.path.basename(os.path.normpath(pkg))
    if video is None:
        cands = [f for f in os.listdir(pkg) if f.endswith(".mp4") and f not in ("video_khong_tieng.mp4",)]
        video = os.path.join(pkg, f"{ten}.mp4") if f"{ten}.mp4" in cands else (
            os.path.join(pkg, cands[0]) if cands else None)
    meta = {}
    if os.path.exists(os.path.join(pkg, "kich_ban.json")):
        meta = json.load(open(os.path.join(pkg, "kich_ban.json"), encoding="utf-8-sig"))

    tags = " ".join(post.get("hashtags", []))
    out = [L["titles"]]
    out += [f"{i}. {t}" for i, t in enumerate(post.get("titles", []), 1)]
    if post.get("description"):
        out += ["", L["desc"], post["description"].strip()]
        if tags:
            out += ["", tags]
    if post.get("caption"):
        out += ["", L["caption"], (post["caption"].strip() + (" " + tags if tags else ""))]
    if tags:
        out += ["", L["tags"], tags]
    if post.get("pinned_comment"):
        out += ["", L["pin"], post["pinned_comment"].strip()]
    out += ["", L["info"]]
    if video:
        out.append(f"{L['file_l']}: {os.path.basename(video)}  |  {L['dur']}: {_dur(video)}")
    out.append(f"{L['fmt']}: {spec.get('format', '9:16')}  |  {L['voice']}: {meta.get('voice', spec.get('voice', ''))} "
               f"{meta.get('rate', spec.get('rate', ''))}")
    if os.path.exists(os.path.join(pkg, "thumbnail.png")):
        out.append(f"{L['thumb']}: thumbnail.png")

    path = os.path.join(pkg, ten + L["file"])
    with open(path, "w", encoding="utf-8-sig") as f:  # có BOM để Notepad cũ mở đúng dấu
        f.write("\n".join(out) + "\n")
    return path


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    if len(sys.argv) < 2:
        print("Cách dùng: python dang_bai.py <thu_muc_goi>"); sys.exit(1)
    p = viet_dang_bai(os.path.abspath(sys.argv[1]))
    print(f"Đã tạo: {p}" if p else "ve.json của gói không có mục \"post\" (hoặc không có ve.json).")
