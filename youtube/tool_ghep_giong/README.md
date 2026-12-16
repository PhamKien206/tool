# Vẽ tay kể chuyện: bản 3

Bản 3 làm video **sinh động hơn** (tay cầm bút, nét có lực, hình vẽ xong vẫn chuyển động, nhân vật có biểu cảm,
máy quay, 5 kiểu chuyển cảnh, 4 loại giấy) và **khớp giọng chính xác** (vẽ theo giọng thật nên hiệu ứng nhấn mạnh
rơi đúng từ khóa). Không dùng dịch vụ trả phí, chạy offline được (trừ Edge-TTS miễn phí như trước).

`ve.json` có `"version": 3` thì `ve_video.py` tự chuyển sang `ve3.py`. Không có thì vẽ kiểu bản 2 như cũ.
Gói bản 1, 2 cũ vẫn ghép giọng bằng `ghep_giong.py` y như trước.

## Chạy

```
.venv/bin/python tool_ghep_giong/ve_video.py <ve.json> --xem-truoc xt.png   ảnh cuối mỗi khung + cảnh báo (vài giây)
.venv/bin/python tool_ghep_giong/ve_video.py <ve.json> --xem-thu            xem nhanh từng cảnh trên trình duyệt
.venv/bin/python tool_ghep_giong/ve_video.py <ve.json> --xem-thu --canh s02,s03   chỉ vẽ vài cảnh
.venv/bin/python tool_ghep_giong/lam_video.py <ve.json>                     làm trọn: vẽ, ghép giọng, chuyển sang file_thanh_qua
.venv/bin/python tool_ghep_giong/kiem_tra_video.py <thu_muc_goi> --moc-cu 13  báo cáo nghiệm thu
```

- `--xem-thu`: vẽ nửa độ phân giải, có giọng đọc, ra `xem_thu.html` trong thư mục gói. Bấm vào câu để tua tới câu đó.
  Tự xóa khi gói chuyển sang `file_thanh_qua`.
- `--khong-giong`: không tạo giọng trước (mất mạng). Khi đó vẽ theo thời lượng ước tính, lúc ghép giọng hình sẽ bị co giãn như bản 2.
- `ghep_giong.py` thêm: `--sfx` (bật lại hiệu ứng âm thanh, mặc định tắt), `--sfx-vol 0.5` (nhỏ bớt).

## Cách bản 3 làm việc

1. **Giọng trước, hình sau.** Tạo giọng Edge-TTS cho từng câu (lưu cache trong `_tam` của gói, `ghep_giong.py` dùng lại,
   không tạo lần hai), lấy độ dài thật và mốc từng từ.
2. **Chia khung.** Mỗi "khung" là đoạn từ đầu cảnh hoặc từ một lần `clear` tới lần xóa sau. Khung được chia nhỏ thành đoạn
   2–3 giây, vẽ song song (số tiến trình = số nhân CPU thật), rồi nối lại.
3. `kich_ban.json` bản 3 có `"timing": "exact"`: `ghep_giong.py` không phải co giãn hình (hình nháp = hình sau khớp).

Thời gian vẽ đo trên máy này (i7-10750H, 6 nhân): video mật ong 46 giây vẽ mất ~14 giây; bản 2 mất 13 giây cho video 47 giây.

## Trường mới trong ve.json bản 3

Mọi trường của bản 2 vẫn dùng được (xem skill `lam-video`). Trường nào không ghi thì dùng mặc định.

### Cấp video

| trường | ý nghĩa | mặc định |
|---|---|---|
| `"version": 3` | bật bản 3 | (bắt buộc) |
| `tay` | `but` (chỉ cây bút chì, không có tay), `tay` (bàn tay cầm bút), `tat` (không hiện) | `but` |
| `drawing_sfx` | tiếng bút vẽ; mặc định tắt cho mọi video mới và khi ghép lại gói cũ (yêu cầu 04/11/2026); chỉ đặt `true` khi muốn bật lại | `false` |
| `paper` | giấy mặc định cho mọi cảnh | `giay_trang` |
| `characters` | khai báo ngoại hình nhân vật theo id, xem mục *Nhân vật* | tự chọn theo id |
| `sources` | danh sách nguồn số liệu, được ghi vào `kich_ban.txt` để kiểm tra | |
| `hook_variants` | 3 phương án hook (chỉ để tham khảo, tool không đọc) | |

### Cấp cảnh

| trường | ý nghĩa |
|---|---|
| `paper` | `giay_trang` (kem trơn), `giay_ke` (kẻ ô), `giay_cu` (ngả vàng, hồi tưởng), `giay_toi` (bảng tối, phấn trắng; màu đen/mực tự đổi thành màu phấn) |
| `transition_after` | kiểu chuyển sang cảnh sau |

### Cấp câu

Có thể ghi thẳng trong câu, hoặc gom trong `"visual": {...}` đúng như prompt biên tập kịch bản trả về.

| trường | ý nghĩa |
|---|---|
| `emotion` | cảm xúc tự do (`"kinh ngạc"`, `"tò mò"`, `"sợ"`...). Tự đổi mặt nhân vật đang có trên khung và bật ký hiệu truyện tranh (!, ?, tim, gân giận, mồ hôi, u ám, tốc độ, lấp lánh) |
| `character` | `{"id": "ban", "expression": "soc", "pose": "chi_tay", "c": [x, y], "size": 300, "flip": false}`. Nhân vật đã có trên khung thì chỉ vẽ lại mặt; đổi `pose` thì vẽ lại cả người. Không ghi `c` thì tự đặt vào góc trống |
| `emphasis` | `[{"word": "sắt", "type": "khoanh_tron", "target": 2}]`: lúc giọng đọc tới `word` thì vẽ hiệu ứng quanh phần tử thứ `target` trong `draw` của câu (hoặc `id` của phần tử). Bỏ `target` thì tự tìm nhãn chữ có từ đó, không có thì lấy hình lớn nhất |
| `camera` | `tu_dong` (mặc định: câu vẽ chi tiết nhỏ thì zoom vào), `zoom_in`, `zoom_out`, `pan`, `tinh` |
| `transition` | kiểu chuyển cảnh khi câu này `clear` (hoặc mở đầu cảnh) |
| `transition_after` | kiểu chuyển cảnh ở lần xóa ngay sau câu này |
| `paper` | đổi giấy khi câu này `clear` |
| `sfx` | thêm hiệu ứng âm thanh lúc bắt đầu câu, vd `["ting"]` |

Kiểu nhấn mạnh: `khoanh_tron`, `gach_chan`, `mui_ten`, `highlight` (bút dạ quang vàng, chữ bên dưới vẫn đậm), `cham_than` (dấu ! rung),
`tia_sang` (tia sáng quanh hình). Viết có dấu hay tiếng Anh cũng được (`"khoanh tròn"`, `"circle"`).
Cảnh nào không có nhấn mạnh thì tool tự gắn một cái vào nhãn chữ trùng lời đọc.

### Cấp phần tử (trong `draw`)

| trường | ý nghĩa |
|---|---|
| `but` | kiểu bút: `da` (bút dạ, mặc định), `bi` (nét mảnh), `chi` (bút chì), `highlight` (bán trong suốt, nhân màu) |
| `to` | kiểu tô sau khi vẽ viền (hình có `fill`): `mau_nuoc` (loang, mặc định), `gach` (gạch chéo), `quet` (quét ngang), `mo` (mờ dần) |
| `nay` | `false` = không bật nảy 105% khi vẽ xong (tấm nền lớn tự tắt) |
| `anim` | thêm `tho` (phồng xẹp 1,5%, như đang thở) bên cạnh float/pulse/spin/sway/shake/blink |
| `dem` | chữ có số, vd `{"type": "text", "text": "4,6 tỷ năm", "dem": true}`: số đếm từ 0 lên |
| `id` | tên để `emphasis.target` trỏ tới |
| `type: "nhan_vat"` | vẽ nhân vật ngay trong danh sách (cùng trường như `character`) |

Màu chữ và nét không ghi màu dùng `muc` (mực xanh đậm `#1d3a8a`). Bảng màu bản 3: `orange` = `#f08c2b`, `red` = `#e03b3b`,
`vang`/`highlight` = `#ffe066`, giấy `#fbf7ee`. Mỗi khung nên tối đa 3 màu nhấn (tool cảnh báo nếu hơn).

### Tự động có sẵn (không phải ghi)

- Khung hình đầu tiên đã có hình chính của câu hook (vẽ sẵn, máy quay lùi ra từ cận cảnh): không mở bằng giấy trắng.
- Mỗi phần tử vẽ xong bật nảy 105% → 100% trong 0,2 giây; nhân vật thở và chớp mắt; khung nào chưa có hình chuyển động thì hình chính tự được gắn `anim`.
- Chuyển cảnh tự chọn khi không ghi: câu mở bằng "Nhưng / Sai / Thật ra" → `vo_giay`; sang `giay_cu` → `lat_trang`;
  sang `giay_toi` → `zoom_xuyen`; còn lại xoay vòng kiểu ít dùng nhất, không bao giờ trùng kiểu liền trước.
- Bàn tay đi theo đầu nét, nghiêng theo hướng vẽ, lướt sang nét sau, rời ra ngoài khi nghỉ.
- SFX: bụp khi hình bật ra, ting khi nhấn mạnh, tiếng lật giấy / xóa bảng / vo giấy / vút khi chuyển cảnh. **Tiếng bút vẽ mặc định tắt**; hình bút vẫn chuyển động bình thường.

### Vùng an toàn TikTok (9:16)

220px trên, 380px dưới, 140px phải. Theo đơn vị (ngang = 1000): vùng vẽ **x 40 → 870, y 330 → 1270**; tiêu đề ở y 262, căn giữa x 455.
Phụ đề nằm cách đáy 400px (trên vùng bị giao diện TikTok che). Tool cảnh báo phần tử lấn vùng nút bấm bên phải (x > 870).

## Nhân vật (`nhan_vat.py`)

- **Biểu cảm** (9): `binh_thuong`, `vui`, `buon`, `soc`, `gian`, `suy_nghi`, `khinh_bi`, `so`, `dac_thang`.
- **Tư thế** (8): `dung`, `chi_tay`, `om_dau`, `chay`, `ngoi`, `gio_tay`, `chong_nanh`, `tay_cam`.
- **Ngoại hình** cố định theo id suốt video: `toc` (`ngan`, `dai`, `xu`, `buoc`), `mau_toc`, `ao` (màu áo), `da`, `kinh` (true/false).
  Không khai báo thì tool chọn theo id, nên cùng id luôn ra cùng một người.

```json
"characters": {"ban": {"toc": "ngan", "ao": "orange"}, "nha_khoa_hoc": {"toc": "xu", "ao": "teal", "kinh": true}}
```

Thêm biểu cảm: viết thêm một nhánh `if expr == "ten_moi"` trong `face_parts()` (tọa độ mặt quanh tâm đầu `(0, -30)`, bán kính 21)
và thêm tên vào `BIEU_CAM`. Thêm tư thế: thêm nhánh trong `_tay_chan()` và tên vào `TU_THE`. Thêm kiểu tóc: nhánh trong `_toc()` và `KIEU_TOC`.
Thêm cách hiểu cảm xúc tự do: thêm dòng vào `_CAM_XUC`. Xem thử: `--xem-truoc`.

## Chuyển cảnh

`lat_trang` (lật trang, có bóng và mép cong), `xoa_bang` (tay cầm giẻ xóa theo đường zig-zag), `giay_moi` (tờ giấy mới trượt lên đè),
`zoom_xuyen` (zoom xuyên vào mắt nhân vật hoặc hình lớn nhất), `vo_giay` (vo tròn tờ giấy rồi ném đi), `cat` (cắt thẳng).
Thêm kiểu mới: viết hàm `tr_<ten>(old, new, p, ctx)` trong `ve3.py` (p chạy 0 → 1), thêm vào `transition()`, `TRANS`, `TRANS_ORDER`, `TRANS_SFX`.

## Font

Chữ trong hình dùng **Itim** (`fonts/Itim-Regular.ttf`, Google Fonts, giấy phép SIL OFL: `fonts/OFL-Itim.txt`), đủ dấu tiếng Việt
(đã kiểm bằng câu "Ở đời, người Việt thường ưỡn ngực, giữ phẩm giá"). Chữ hiện từng chữ cái theo đầu bút; ký tự font không có
thì tool tự đổi sang font dự phòng và in cảnh báo. Đổi font: chép file .ttf vào `fonts/` và sửa biến `ITIM` trong `ve3.py`.

## Hiệu ứng âm thanh (`sfx/`)

Toàn bộ do `am_thanh.py` **tự tổng hợp bằng toán học** (numpy, hạt giống cố định), không lấy từ nguồn nào, không vướng bản quyền.
Tạo lại: `.venv/bin/python tool_ghep_giong/am_thanh.py`. Các loại: `but_ve`, `bup`, `vut`, `lat_giay`, `ting`, `xoa`, `vo_giay`.
Thay bằng âm khác: chép file `.wav` cùng tên (mono hoặc stereo đều được) vào `sfx/`.
`ghep_giong.py` trộn SFX bằng Python thuần (không cần numpy trên Windows).

## kich_ban.json bản 3 (đầu ra của bước vẽ)

Giống bản 2 (`scenes[].sentences[]` có `id`, `text`, `v_start`, `v_end`) và thêm:

| trường | ý nghĩa |
|---|---|
| `version: 3`, `timing` | `exact` = hình vẽ theo giọng thật; `uoc_tinh` = theo ước tính |
| `sub_margin` | lề dưới phụ đề (px) |
| `sfx` | `[{"t": giây, "loai": "ting", "vol": 0.45, "dur": giây (chỉ với but_ve)}]` theo thời gian video nháp; `ghep_giong.py` tự đổi sang thời gian sau khớp |
| `nhan_manh` | nhật ký nhấn mạnh: câu, từ, kiểu, `t_word` (giọng đọc tới từ), `t_ve` (khung hình đầu tiên vẽ hiệu ứng), `lech` |
| `chuyen_canh` | `[{"t", "kieu"}]` |
| `nhan_vat`, `bieu_cam` | ngoại hình từng nhân vật, danh sách biểu cảm đã dùng |
| `chuyen_dong_phu` | số hình chuyển động mỗi cảnh |
| `thoi_gian_ve` | số giây vẽ hình |
| `sources` | nguồn số liệu |

## Kiểm tra kịch bản (in ra khi vẽ, chỉ cảnh báo)

Câu dài ngoài 6–18 từ (tiếng Anh 6–22), hook đọc quá 3 giây, câu cuối chưa phải câu hỏi mời bình luận,
quãng hơn 8 giây không có điểm bất ngờ (chuyển cảnh, nhấn mạnh, cảm xúc), có số liệu mà thiếu `sources`, độ dài ngoài 45–75 giây.
Viết kịch bản theo `mau_bien_tap_kich_ban.md`.
