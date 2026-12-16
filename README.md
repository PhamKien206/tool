# tool

Các tool cá nhân, mỗi thư mục là một tool độc lập:

| Thư mục | Tool | Mô tả |
|---|---|---|
| [`threads/`](threads/) | Video Threads | Web app dựng video dọc 9:16 đọc bài Threads trên nền gameplay, kèm meme phản ứng, giọng đọc tiếng Việt và AI. |
| [`youtube/`](youtube/) | Video YouTube (vẽ tay khoa học) | Pipeline làm video short/long kiểu vẽ tay kể chuyện: vẽ cảnh, ghép giọng Edge-TTS, nhạc nền tự tổng hợp, SFX, thumbnail. |
| [`quiz/`](quiz/) | Quiz Helper AI | Extension Edge/Chrome (Manifest V3) đọc câu hỏi trên trang quiz hoặc vùng ảnh đã chọn, hiện đáp án + giải thích bằng AI. |

## Tool Threads

```bash
cd threads
./run.sh        # Linux/macOS
run.bat         # Windows
```

Chi tiết: [`threads/README.md`](threads/README.md). Tạo `threads/config.json` chứa API key (file này không được commit).

## Tool YouTube

```bash
cd youtube
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python tool_ghep_giong/nhac_nen.py        # tạo nhạc nền (lần đầu)
.venv/bin/python tool_ghep_giong/lam_video.py <ve.json>
```

Trên Windows: chạy `youtube/CHAY_TOOL.bat` để xử lý các gói trong `file_yeu_cau/` → `file_thanh_qua/`.
Cần FFmpeg. Chi tiết: [`youtube/tool_ghep_giong/README.md`](youtube/tool_ghep_giong/README.md) và [`HUONG_DAN.md`](youtube/tool_ghep_giong/HUONG_DAN.md).

## Quiz Helper AI

```bash
cd quiz
npm install
npm run build      # ra thư mục dist/
```

Mở `edge://extensions` (hoặc `chrome://extensions`), bật Developer mode, chọn **Load unpacked** → thư mục `quiz/dist`.
Chi tiết: [`quiz/README.md`](quiz/README.md) và [`HUONG-DAN-SU-DUNG.md`](quiz/HUONG-DAN-SU-DUNG.md).
