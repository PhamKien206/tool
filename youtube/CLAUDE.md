# Dự án video khoa học vẽ tay

- Người dùng nói tiếng Việt; trả lời tiếng Việt. Ngôn ngữ video = ngôn ngữ của file ý tưởng .md (md tiếng Anh → video tiếng Anh, md tiếng Việt → video tiếng Việt), trừ khi người dùng nói rõ tiếng khác.
- "Làm video từ file md (trong thư mục X)" → dùng skill `lam-video` (`.claude/skills/lam-video/SKILL.md`), làm tự động từ đầu đến cuối.
- **"Tạo video" / "tạo N video" / "tạo video tiếng Anh"** (không kèm file md) → dùng skill `lam-video` chế độ tự nghĩ ý: tự lên ý tưởng khoa học mới (không trùng `danh_sach.csv`, kiểm chứng bằng WebSearch), rồi làm luôn đến video xong, không hỏi lại. Ngôn ngữ theo lời người dùng (không nói → tiếng Việt).
- Mọi video: câu mở đầu phải gây tò mò ngay ("Bạn có biết…", "Bạn biết gì chưa?", con số sốc…); thumbnail kiểu sinh động (tool tự làm). Chi tiết trong skill.
- Mặc định làm video short 9:16, 45–60 giây (từ 01/11/2026); video dài 3–5 phút chỉ khi người dùng nói rõ.
- Từ 04/11/2026 mọi ve.json mới là **bản 3** (`"version": 3`: tay cầm bút, nhân vật, nhấn mạnh theo từ khóa, chuyển cảnh, SFX). Tài liệu `tool_ghep_giong/README.md`.
- Python: `.venv/bin/python` (có pillow, numpy, edge-tts). FFmpeg có sẵn.
- Thư mục: `file y tuong/` (ý tưởng .md chưa làm; làm xong chuyển vào `file y tuong/da_lam/`), `file_yeu_cau/` (gói chờ ghép giọng), `file_thanh_qua/` (video xong + `danh_sach.csv`), `tool_ghep_giong/` (các tool).
- Người dùng chạy trên Windows bằng `CHAY_TOOL.bat` (chạy các gói trong file_yeu_cau).
