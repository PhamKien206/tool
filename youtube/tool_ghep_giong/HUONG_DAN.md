# Tool ghép giọng vào video vẽ tay

> **Bản 3** (tay cầm bút, nhân vật biểu cảm, máy quay, chuyển cảnh, hiệu ứng âm thanh, khớp đúng từ khóa): xem `README.md`.
> Gói bản 1, 2 cũ vẫn ghép như dưới đây.

## Làm video tự động từ file .md (nhờ Claude Code)

Bỏ file ý tưởng/kịch bản `.md` vào một thư mục (vd `file y tuong`), rồi nói với Claude Code:
> làm video từ file md trong thư mục file y tuong

Claude tự viết kịch bản vẽ, vẽ hình, ghép giọng, chuyển video sang `file_thanh_qua` và ghi vào `danh_sach.csv`.
Muốn tự xem trước khi ghép giọng thì nói thêm "chỉ vẽ thôi": gói sẽ nằm trong `file_yeu_cau`, xem xong chạy `CHAY_TOOL.bat`.
Muốn làm lại một video: sửa `ve.json` trong thư mục của video đó rồi nhờ Claude chạy lại.

## Chạy hàng loạt: file_yeu_cau → file_thanh_qua

1. Video Claude tạo xong: bỏ gói (thư mục hoặc file `.zip`) vào thư mục **`file_yeu_cau`**.
   Đặt tên thư mục/zip theo tên bạn muốn cho video, ví dụ `bui_sao.zip`.
2. Kiểm tra gói, rồi nháy đúp **`CHAY_TOOL.bat`** (ở thư mục `Video`).
3. Tool liệt kê các gói đang chờ. Bấm **Enter** để chạy hết, hoặc gõ số (vd `1 3`) để chỉ chạy vài gói.
4. Mỗi gói xong được chuyển sang **`file_thanh_qua/<STT>_<tên gói>/`**, video tên `<STT>_<tên gói>.mp4` (vd `008_lightning_hotter_than_sun_short.mp4`). STT 3 chữ số trùng cột STT trong `danh_sach.csv`, nên thư mục tự xếp theo thứ tự làm.
5. Mỗi lần chạy được ghi một dòng vào **`file_thanh_qua/danh_sach.csv`** (mở bằng Excel):
   ngày giờ, tên gói, tiêu đề, file video, độ dài, giọng, trạng thái.
   Gói bị lỗi vẫn nằm lại trong `file_yeu_cau` và được ghi là `LỖI`, sửa xong chạy lại.

File `.zip` được tự giải nén rồi xóa. Làm lại cùng một gói thì bản mới nhận STT mới, không ghi đè bản cũ.
Các tùy chọn ở dưới cũng dùng được: `CHAY_TOOL.bat --voice vi-VN-HoaiMyNeural --rate +10%`,
thêm `--tat-ca` để chạy hết mà không hỏi.

## Dùng nhanh (một gói)

1. Giải nén gói video Claude gửi (thư mục có `video_khong_tieng.mp4`, `kich_ban.json`, `kich_ban.txt`).
2. **Kéo thả thư mục đó vào `ghep_giong.bat`**, hoặc nháy đúp file `.bat` rồi kéo thư mục vào cửa sổ và bấm Enter.
3. Chờ khoảng 1–2 phút. Khi xong, tool tự mở thư mục có file `video_hoan_chinh.mp4`.

Lần chạy đầu tiên, file `.bat` tự cài `edge-tts` nếu máy chưa có. Máy cần có sẵn Python 3.9+ và FFmpeg.

## Sửa lời đọc

Mở `kich_ban.txt`, sửa chữ sau mã câu (giữ nguyên mã `[s01_01]`) rồi chạy lại.
Tool chỉ tạo lại giọng cho những câu đã sửa, nên chạy lại rất nhanh.


## Tùy chọn (chạy bằng cmd)

```
python ghep_giong.py goi_abc --voice vi-VN-HoaiMyNeural      giọng nữ
python ghep_giong.py goi_abc --voice vi-VN-NamMinhNeural     giọng nam
python ghep_giong.py goi_abc --rate +15%                     đọc nhanh hơn (hoặc -5% chậm hơn)
python ghep_giong.py goi_abc --music nhac_nen.mp3            thêm nhạc nền nhỏ
python ghep_giong.py goi_abc --no-subs                       không phụ đề
python ghep_giong.py goi_abc --font "Be Vietnam Pro"         đổi font phụ đề
python ghep_giong.py goi_abc --engine files                  dùng giọng tự thu
python ghep_giong.py goi_abc --sfx                           bật lại hiệu ứng âm thanh (mặc định TẮT)
python ghep_giong.py goi_abc --sfx-vol 0.5                   (gói bản 3) hiệu ứng nhỏ bớt
```

Nếu không chỉ định, giọng và tốc độ đọc lấy theo `kich_ban.json` (video mới mặc định `+30%`).

**Tự thu giọng:** thu riêng từng câu, đặt tên file theo mã câu (`s01_01.wav`, `s01_02.mp3`...),
bỏ tất cả vào thư mục `giong` trong gói, rồi chạy với `--engine files`.

## Tool làm gì

- Tạo giọng cho từng câu (4 câu cùng lúc) và cắt bỏ khoảng lặng thừa ở cuối mỗi câu.
- Co giãn hình của từng câu cho vừa với giọng: cho nét vẽ chậm lại tối đa 1,5 lần
  rồi giữ khung hình cuối, hoặc tua nhanh tối đa 2 lần.
- Phụ đề tô vàng đúng chữ đang đọc, âm lượng chuẩn hóa về −14 LUFS (hợp với TikTok/Reels).
- Mọi thứ đã làm được lưu trong thư mục `_tam`, nên lần chạy sau chỉ làm phần thay đổi. Xóa `_tam` cũng không sao.
  Khi gói đã chuyển sang `file_thanh_qua`, tool tự xóa các file hình/âm tạm nặng trong `_tam`, chỉ giữ giọng từng câu.

## Khi gặp lỗi

| Báo lỗi | Cách sửa |
|---|---|
| Không tìm thấy ffmpeg / Python | Cài vào máy và tick "Add to PATH" |
| Chưa tạo được giọng cho N câu | Máy chủ Edge-TTS miễn phí đang quá tải hoặc mất mạng. Chạy lại sau ít phút, tool làm tiếp phần còn thiếu |
| Không có giọng '...' | Tên giọng gõ sai, tool sẽ gợi ý tên đúng |
| Không ghi đè được video_hoan_chinh.mp4 | Tắt trình phát video đang mở file đó rồi chạy lại |
| Thiếu file giọng cho câu ... | Kiểm tra tên file trong thư mục `giong` |
