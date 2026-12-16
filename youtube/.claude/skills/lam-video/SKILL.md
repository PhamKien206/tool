---
name: lam-video
description: Làm video khoa học kiểu vẽ tay từ đầu đến cuối, từ một file .md ý tưởng/kịch bản HOẶC tự nghĩ ý tưởng mới. Dùng khi người dùng nói "tạo video", "tạo 1/2/N video", "tạo video tiếng Anh/tiếng Việt", "làm video" (không kèm file → tự nghĩ ý), "làm video từ file md (trong thư mục X)", "làm video ý số N", hoặc đưa đường dẫn một file .md và muốn ra video. Tự viết kịch bản vẽ (ve.json), vẽ hình, ghép giọng Edge-TTS, chuyển sang file_thanh_qua và ghi danh_sach.csv.
---

# Làm video vẽ tay từ file .md

Gốc dự án: `/mnt/d/GenAi/Video`. Mọi lệnh chạy từ gốc, bằng `.venv/bin/python` (đã có pillow, numpy, edge-tts).

Quy trình người dùng muốn: **tự động từ đầu đến cuối**, không hỏi lại giữa chừng trừ khi thật sự bị chặn.

```
file .md  ->  ve.json (mình viết)  ->  file_yeu_cau/<ten>/  ->  ghép giọng  ->  file_thanh_qua/<STT>_<ten>/<STT>_<ten>.mp4  + danh_sach.csv
```

Thư mục thành quả có **số thứ tự 3 chữ số trùng cột STT** của `danh_sach.csv` (vd `008_lightning_hotter_than_sun_short/`), tool tự đặt — `ten` trong ve.json vẫn viết không có số.

## Bản 3: mặc định cho mọi video mới (từ 04/11/2026)

Mọi ve.json mới ghi `"version": 3`. Tài liệu đầy đủ: `tool_ghep_giong/README.md`. Tóm tắt:
- **Biên tập kịch bản trước khi chia cảnh** theo `tool_ghep_giong/mau_bien_tap_kich_ban.md` (hook < 3 s, vòng lặp mở,
  5–8 s một điểm bất ngờ, câu 6–18 từ nói với "bạn", câu cuối là câu hỏi mời bình luận, `sources` cho mọi số liệu).
- Tool tạo giọng TRƯỚC rồi vẽ đúng theo giọng (cần mạng như khi ghép giọng), nên nhấn mạnh rơi đúng từ khóa.
- Mỗi câu có thể thêm (thẳng trong câu hoặc trong `"visual"`): `emotion` (tự đổi mặt nhân vật + ký hiệu !, ?, tim...),
  `character` `{"id","expression","pose","c","size","flip"}`, `emphasis` `[{"word": từ có trong lời đọc, "type", "target": chỉ số phần tử trong draw}]`,
  `camera`, `transition`/`transition_after`, `paper`, `sfx`. Cảnh có `paper`: `giay_trang|giay_ke|giay_cu|giay_toi`.
- Khai báo `"characters": {"ban": {"toc": "ngan", "ao": "orange"}}` để nhân vật giữ ngoại hình suốt video; dùng
  nhân vật chibi (9 biểu cảm, 8 tư thế) thay cho icon `person_*` khi cần biểu cảm.
- **Vùng vẽ bản 3 (an toàn TikTok): x 40 → 870, y 330 → 1270**; tiêu đề tự đặt ở y 262, giữa x 455. Đừng đặt gì quá x 870.
- Phần tử: `but` (da/bi/chi/highlight), `to` (mau_nuoc/gach/quet/mo), `nay: false`, `anim: "tho"`, text `"dem": true` (số đếm lên).
- Xem trước như cũ bằng `--xem-truoc` (vài giây); xem có chuyển động + giọng: `--xem-thu` (mở `xem_thu.html`).
  Sửa mọi dòng `[!]` và `[kịch bản]`. Câu hook nhiều hình thì cho chi tiết phụ `pop: true` để khỏi bị "vẽ quá nhiều".
- Sau khi làm xong: `.venv/bin/python tool_ghep_giong/kiem_tra_video.py <gói>` để tự kiểm nghiệm thu (gói trong `file_yeu_cau` trước khi ghép, hoặc dùng `--chi-ve`).
- Mẫu đầy đủ: `demo_truoc_sau/mat_ong_ban3/ve.json`.

## Chế độ "tạo video" (tự nghĩ ý, mặc định khi không có file md)

Người dùng gõ kiểu **"tạo video"**, "tạo 2 video", "tạo video tiếng Anh", "làm 1 video tiếng Việt" mà **không chỉ file md** → tự nghĩ ý mới rồi làm luôn đến hết, không hỏi lại.
- **Ngôn ngữ = người dùng nói** ("tiếng Anh" → video Anh, "tiếng Việt" → video Việt). Không nói → **tiếng Việt**. "Cả hai/song ngữ" → mỗi ý 1 bản Việt + 1 bản Anh (bản Anh tên `_en`).
- **Số video**: theo số người dùng nói, mặc định 1. Nhiều video → mỗi video một ý khác mảng.
- **Chọn ý:**
  1. Đọc `file_thanh_qua/danh_sach.csv` và `ls "file y tuong/" "file y tuong/da_lam/"`: **không lặp chủ đề/sự thật đã làm** (kể cả đổi cách nói).
  2. Xoay vòng mảng cho đa dạng: vũ trụ · cơ thể người · não bộ/tâm lý · động vật · thực vật · Trái Đất/thời tiết/địa chất · đại dương · vật lý đời thường · hóa học đời thường · phát minh/lịch sử khoa học · vi sinh vật. Tránh mảng của 3 video gần nhất trong danh_sach.csv.
  3. Ý tốt: sự thật gây bất ngờ nói được trong một câu, có con số/hình ảnh mạnh, vẽ tay minh họa được. Tránh lời khuyên y tế/điều trị, chính trị, tôn giáo, tin đồn, sự kiện có ngày đã qua.
  4. **Kiểm chứng bằng WebSearch** mọi con số/sự thật chính, nguồn uy tín (NASA, NOAA, NIH, Britannica, National Geographic, Smithsonian, đại học, tạp chí khoa học). Không chắc → bỏ chi tiết hoặc nói "khoảng", "các nhà khoa học cho rằng"; không kiểm chứng được → đổi ý.
  5. Ghi file `file y tuong/<YYYYMMDD>_<ten>.md` (cùng ngôn ngữ video): tiêu đề, mảng, hook, 3–4 ý chính, câu kết, **bảng nguồn có link**. `"nguon"` trong ve.json trỏ tới file này.
- Sau đó làm tiếp từ bước 3 bên dưới.

## Các bước (khi có file md)

1. **Tìm file md.** Người dùng nói thư mục → `ls` thư mục đó, lấy file `.md` (nhiều file: lấy file mới sửa gần nhất, hoặc file khớp tên người dùng nói; nếu không rõ thì liệt kê và hỏi một câu). Đọc hết file.
2. **Chọn nội dung.**
   - File có sẵn kịch bản/lời đọc đầy đủ → dùng đúng lời đó (chỉ sửa câu quá dài, xem luật câu bên dưới).
   - File chỉ có danh sách ý tưởng → làm ý người dùng nói; không nói thì làm ý được đánh dấu "chọn"/ý số 1. Tự viết lời đọc bằng ngôn ngữ của file md.
   - Không làm lại video đã có: xem `file_thanh_qua/danh_sach.csv`, nếu tiêu đề trùng thì chọn ý tiếp theo chưa làm và nói rõ trong báo cáo.
   - **Mặc định làm VIDEO SHORT** (từ 01/11/2026): `9:16`, 45–60 giây, theo mục *Video short* bên dưới. Bỏ qua độ dài/khung 16:9 ghi trong file md; kịch bản md dài 3–5 phút thì chọn một đoạn hay nhất làm short (nói rõ đoạn nào trong báo cáo). Chỉ làm video dài 3–5 phút khi người dùng nói rõ "video dài".
   - Giọng: theo file md nếu có; mặc định `vi-VN-NamMinhNeural`.
   - **Tốc độ đọc:** tiếng Việt luôn `+30%` (người dùng thấy +5% chậm); tiếng Anh `+5%` (giọng Anh vốn nhanh, +30% ≈ 260 từ/phút). Bỏ qua tốc độ ghi trong file md; chỉ đổi khi người dùng yêu cầu trực tiếp. Không ghi `rate`/`voice` trong ve.json thì tool tự lấy mặc định theo ngôn ngữ.
   - **Ngôn ngữ = ngôn ngữ của file md** (người dùng yêu cầu 01/11/2026): md viết tiếng Anh → video tiếng Anh (xem mục *Video tiếng Anh*); md tiếng Việt → video tiếng Việt. Chỉ đổi khi người dùng nói rõ tiếng khác.
3. **Đặt tên gói** `ten`: không dấu, chữ thường, gạch dưới, ngắn (vd `sao_kim_ngay_dai`). Kiểm tra chưa có trong `file_yeu_cau/` và `file_thanh_qua/` (ở đó thư mục có dạng `NNN_<ten>`).
4. **Viết `file_yeu_cau/<ten>/ve.json`** theo định dạng ở dưới. Ghi `"nguon"` = đường dẫn file md (tương đối với gốc).
   **Bắt buộc có mục `"post"`** (nội dung đăng bài, cùng ngôn ngữ với video, xem mục *Nội dung đăng bài*). Tool tự viết ra `<ten>_dang_bai.txt` (tiếng Việt) hoặc `<ten>_post.txt` (tiếng Anh) khi video xong.
5. **Xem trước và sửa** (bắt buộc, lặp đến khi sạch):
   ```
   .venv/bin/python tool_ghep_giong/ve_video.py file_yeu_cau/<ten>/ve.json --xem-truoc <scratchpad>/xt.png
   ```
   - Sửa **mọi** dòng `[!]` (ra ngoài khung, đè tiêu đề/phụ đề, chữ chồng hình, vẽ quá nhiều cho câu ngắn).
   - Mở ảnh `xt.png` bằng Read và nhìn từng cảnh: bố cục cân, không rỗng, không chồng, chữ đọc được, hình đúng nghĩa câu. Sửa rồi xem lại.
6. **Chạy trọn gói** (mất ~2–5 phút cho video 4 phút; dùng `run_in_background` hoặc timeout 600000):
   ```
   .venv/bin/python tool_ghep_giong/lam_video.py file_yeu_cau/<ten>/ve.json
   ```
   Người dùng chỉ muốn vẽ để tự kiểm tra trước → thêm `--chi-ve`. Tùy chọn giọng/nhạc chuyển thẳng: `--voice ...`, `--rate ...`, `--music file.mp3`.
   Lỗi Edge-TTS ("máy chủ từ chối") → chờ 1–2 phút chạy lại đúng lệnh đó (giọng đã tạo được giữ lại).
7. **Kiểm tra kết quả**: rút 2–3 khung hình từ `file_thanh_qua/<STT>_<ten>/<STT>_<ten>.mp4` (đường dẫn in ra ở cuối lệnh) (`ffmpeg -ss T -i ... -frames:v 1`) và xem: phụ đề không đè hình, hình đúng lúc. Xem `thumbnail.png`. Kiểm tra file đăng bài đã có. Tạo lại riêng file đăng bài nếu cần: `.venv/bin/python tool_ghep_giong/dang_bai.py file_thanh_qua/<STT>_<ten>`.
8. **Dọn file md ý tưởng** (người dùng yêu cầu 02/11/2026, cho thư mục `file y tuong/` đỡ loạn): khi video **đã có trong `file_thanh_qua/`**, chuyển file md vào `file y tuong/da_lam/` (**chuyển, không xóa**, để giữ bảng nguồn) rồi sửa `"nguon"` trong `file_thanh_qua/<STT>_<ten>/ve.json` sang đường dẫn mới:
   ```
   mkdir -p "file y tuong/da_lam" && mv "file y tuong/<file>.md" "file y tuong/da_lam/"
   ```
   - File md chứa **nhiều ý** → chỉ chuyển khi mọi ý trong file đã làm xong (đối chiếu `danh_sach.csv`); chưa hết thì giữ nguyên.
   - Làm song ngữ (bản Việt + bản Anh từ một md) → chuyển sau khi cả hai bản xong.
   - Chỉ vẽ (`--chi-ve`) hoặc gói còn chờ trong `file_yeu_cau/` → chưa chuyển.
   - Không động vào các file md đã làm trước ngày 02/11/2026 nằm sẵn ở `file y tuong/` (người dùng chọn chỉ áp dụng từ giờ).
9. **Báo cáo ngắn**: đường dẫn video, độ dài, số cảnh, ý tưởng nào, file md nguồn (đã chuyển vào `da_lam/` hay chưa), những gì đã tự quyết định (ý chọn, tên gói), cảnh báo còn lại nếu có.

## Định dạng ve.json

```json
{
  "ten": "sao_kim_ngay_dai",
  "title": "Một ngày trên Sao Kim dài hơn một năm",
  "nguon": "file y tuong/Kịch bản video khoa học 3–5 phút.md",
  "format": "9:16",
  "voice": "vi-VN-NamMinhNeural",
  "rate": "+30%",
  "thumbnail": {"text": "Sinh nhật đến trước bình minh", "scene": "s02"},
  "scenes": [
    {"title": "SAO KIM QUAY CHẬM",
     "sentences": [
       {"text": "Ở Sao Kim, sinh nhật bạn đến sớm hơn bình minh.",
        "draw": [
          {"type": "icon", "name": "planet", "c": [500, 640], "size": 360},
          {"type": "text", "text": "Sao Kim", "x": 500, "y": 900, "size": 56, "font": "hand", "color": "orange"}
        ]},
       {"text": "Câu tiếp theo...", "clear": true, "draw": [ ... ]}
     ]}
  ]
}
```

- `"note"` (tùy chọn): dòng chữ nhỏ màu xám **cố định suốt video** ở trên tiêu đề, không bị `clear` xóa — dùng cho lời miễn trừ (video sức khỏe/thuốc: bắt buộc, vd "Educational only, not medical advice..."). Dạng chuỗi hoặc `{"text": ..., "size": 21, "maxw": 970}` (giữ 1 dòng).
- `id` cảnh/câu tự sinh (`s01`, `s01_01`). Mỗi cảnh xóa trắng và tự viết `title` ở trên. Câu có `"clear": true` xóa hình (giữ tiêu đề) trước khi vẽ.
- Phần tử trong `draw` của một câu được vẽ **lần lượt** trong lúc đọc câu đó, tích lũy đến hết cảnh.

### Tọa độ và vùng an toàn
Chiều ngang luôn = **1000 đơn vị**. Gốc (0,0) ở góc trên trái, y hướng xuống.

| format | cao | tiêu đề (y) | vùng vẽ y | vùng vẽ x |
|---|---|---|---|---|
| `9:16` (1080×1920) | 1778 | 250 (bản 3: 262) | **330 → 1280** (bản 3: 1270) | 60 → 940 (bản 3: **40 → 870**) |
| `16:9` (1920×1080) | 562 | 58 | **100 → 405** | 40 → 960 |

Dưới vùng vẽ là phụ đề (tool ghép tự thêm), tuyệt đối không vẽ xuống đó.

### Các loại phần tử
Thuộc tính chung: `color` (tên màu hoặc `#rrggbb`), `w` độ dày nét (mặc định 6), `fill` màu tô cho hình kín, `dur` ép thời gian vẽ (giây), `overlap: true` cho phép chồng chữ có chủ đích, `wobble: false` tắt rung nét.

**Làm hình sinh động (thuộc tính chung, dùng thường xuyên):**
- `anim`: chuyển động liên tục sau khi vẽ xong — `float` (nhún lên xuống: hành tinh, mây, vật bay), `pulse` (phập phồng: Mặt Trời, tim, con số/nhãn quan trọng), `spin` (xoay: bánh răng, bông tuyết, thiên hà), `sway` (đung đưa quanh chân: cây, người, tháp), `shake` (rung: tia sét, cảnh báo, nổ), `blink` (nhấp nháy: sao, sparkle, đèn). Tùy chọn `anim_amp` (độ mạnh, mặc định 1), `anim_speed` (tốc độ; âm = xoay ngược).
- `pop: true`: hình bật ra có độ nảy trong 0,35 s thay vì vẽ từng nét — dùng cho chi tiết phụ (sparkle, bông tuyết, nhân vật phụ, icon nhỏ, dấu "=") để cảnh nhiều chi tiết mà không bị "vẽ quá nhiều".
- `shade: true` (hình kín có `fill`): tô bóng khối + gạch chéo phía dưới-phải. Icon đã tự có bóng (tắt bằng `shade: false`). `hatch: true`: gạch chéo nhạt cả hình.
- Phần tử có `anim`/`pop` nằm trên lớp riêng, luôn hiện **trên** các nét vẽ thường → đừng gắn cho tấm nền (`rect` lớn) hay thứ có hình khác đè lên.

| type | thuộc tính |
|---|---|
| `icon` | `name`, `c` [x,y] tâm, `size` (bề rộng, mặc định 160), `rot` độ, `flip`, `color` (một số icon dùng làm màu chính), `fill_all` |
| `text` | `text` (có thể `\n`), `x`, `y` (tâm dọc), `size` (mặc định 48), `align` center/left/right, `font` bold(mặc định)/regular/hand, `bold`, `bg` màu nền highlight, `maxw` (tự xuống dòng, mặc định 900) |
| `line` | `from`, `to` |
| `arrow` | `from`, `to`, `bend` (độ cong ±), `both`, `head` |
| `path` / `polygon` | `points` [[x,y],...], `smooth`, `closed` |
| `circle` | `c`, `r` |
| `ellipse` | `c`, `rx`, `ry`, `rot` |
| `arc` | `c`, `r`, `start`, `end` (độ, 0 = bên phải, chiều kim đồng hồ) |
| `rect` | `x`, `y` (góc trên trái), `width`, `height`, `radius` |
| `star` | `c`, `r`, `points`, `inner` |
| `dots` | `box` [x,y,w,h] + `n` + `seed`, hoặc `points`; `r` bán kính |
| `image` | `src` (đường dẫn tương đối với ve.json), `x`, `y`, `width` (hiện mờ dần) |

**Icon có sẵn** (chi tiết, có bóng; định nghĩa trong `tool_ghep_giong/hinh_ve.py`):
- Vũ trụ: sun (`color: "face"` = có mặt cười), moon, star, planet, earth, galaxy, blackhole, comet, meteor, satellite, aurora (`color: "red"` = cực quang đỏ), rocket, telescope
- Khoa học: atom, dna, flask, microscope, magnet, molecule, gear, chart, bulb, thermometer, magnifier
- Cơ thể, sự sống: heart, cell, virus, bacteria, bloodcell, brain, eye, bone, skull, tree, palm
- Nhân vật (`color` = màu nét): person, person_wow (giơ tay, há miệng), person_sad, person_think, person_point, scientist (áo blouse, kính), crowd
- Thiên nhiên: cloud, lightning, fire, drop, mountain, wave, volcano, snowflake (`color` đổi màu)
- Thuốc, đồ ăn: pill (viên con nhộng, `color` = màu nửa thuốc, xoay bằng `rot`), juice (ly nước ép, `color` pink/orange/yellow/green/red), grapefruit (bưởi bổ đôi), enzyme (hình pac-man có mắt)
- Đồ vật: house, city, factory, pylon (cột điện), tower (ăng-ten phát sóng), plane, car (`color` = màu xe), phone, laptop, wifi, book, clock, calendar, battery, coin, money, shield
- Ký hiệu, trang trí: question, warning, check, cross, sparkle, speedlines, boom (vụ nổ), sound
Thiếu hình thì tự vẽ bằng `path`/`circle`/`ellipse`/`rect`/`arrow` (vd đồ thị, con vật đơn giản, sơ đồ); nhớ `fill` + `shade: true` cho có khối. Cần icon dùng lại nhiều lần thì thêm vào `hinh_ve.py` (ô -50..50) và vẽ thử bảng xem trước.

**Màu:** black, gray, lightgray, white, blue, lightblue, navy, red, lightred, pink, orange, lightorange, yellow, lightyellow, green, lightgreen, teal, purple, lightpurple, brown, lightbrown. Tô (`fill`) nên dùng màu `light...`, nét dùng màu đậm.

## Giọng đọc: đọc đều (mặc định)

Người dùng đã thử giọng "truyền cảm" (nhấn `*từ*`, sắc thái `giong`) và **không thích** (01/11/2026). Không dùng `*...*`, `"giong"` hay `"cam_xuc"` trong ve.json, và không đề xuất lại, trừ khi người dùng tự yêu cầu (khi đó: `"cam_xuc": true` hoặc `--cam-xuc`).

## Nội dung đăng bài (mục `post` trong ve.json)

```json
"post": {
  "titles": ["tiêu đề đề xuất", "phương án 2", "phương án 3"],
  "description": "mô tả YouTube, nhiều dòng (\n)",
  "caption": "caption ngắn TikTok / Reels / Facebook",
  "hashtags": ["#khoahoc", "#vutru"],
  "pinned_comment": "câu hỏi ghim bình luận"
}
```
- **Cùng ngôn ngữ với video**, kể cả hashtag (video Anh: `#science #space #astronomy`...).
- `titles`: 3 phương án, ≤ 70 ký tự, gây tò mò nhưng đúng nội dung (không câu view sai sự thật); số 1 là đề xuất.
- `description`: 1–2 câu hook, gạch đầu dòng `•` các ý chính theo cảnh, kết bằng câu hỏi mời bình luận. Không đưa số liệu chưa có trong video.
- `caption`: ≤ 150 ký tự, có thể 1 emoji. Tool tự nối hashtag vào caption và mô tả.
- `hashtags`: 5–8 cái, có cả tag rộng (khoa học) và tag riêng của chủ đề.

## Câu mở đầu (hook): bắt buộc hấp dẫn ngay giây đầu

Người dùng yêu cầu (02/11/2026): mở đầu phải **khiến người xem tò mò ngay**, không mở bằng thông tin khô.
- Câu 1 **≤ 14 từ**, đọc trong ~2–3 s, nói thẳng điều gây sốc/lạ. Không chào, không "hôm nay chúng ta", không giới thiệu kênh.
- Dùng một trong các mẫu (đổi xoay vòng, đừng video nào cũng giống nhau):
  - **"Bạn có biết…"** + sự thật khó tin: "Bạn có biết bạch tuộc có tới ba trái tim không?"
  - **"Bạn biết gì chưa?"** + tin bất ngờ: "Bạn biết gì chưa? Có loài cây mọc gần một mét mỗi ngày."
  - **Câu hỏi "Nếu…"**: "Nếu gọi điện cho con tàu này, bạn phải chờ hai ngày mới nghe trả lời."
  - **Con số sốc**: "Hai mươi sáu tỷ ki-lô-mét. Đó là khoảng cách…"
  - **Đảo ngược điều ai cũng tin**: "Máu của bạn không phải lúc nào cũng màu đỏ."
  - **Thách thức người xem**: "Chín mươi phần trăm người đoán sai câu này."
  - Tiếng Anh tương ứng: "Did you know…", "Here's something wild…", "What if I told you…", "Most people get this wrong…", "This sounds fake, but…".
- Câu 2 tăng tò mò (hé một nửa, hứa giải thích): "Và lý do còn kỳ lạ hơn." / "And the reason is even stranger."
- **Hình của câu 1** cũng phải gây chú ý: hình chính to + nhân vật `person_wow` + dấu `question`/`boom`/`sparkle`, chữ nhãn ngắn kiểu "3 TIM?!", có `anim`.
- Kết video nối lại hook (để xem lặp) hoặc câu hỏi mời bình luận.

## Video short (mặc định)

- `"format": "9:16"`, mục tiêu **45–60 giây** (tối đa ~75 s): **4–6 cảnh, mỗi cảnh 2–4 câu, tổng 12–18 câu** (~110–150 từ tiếng Anh, ~150–200 từ tiếng Việt).
- **Câu ngắn**: 6–16 từ. Câu đầu tiên là hook ngay trong 2–3 giây đầu (chuyện lạ, con số sốc, câu hỏi), không chào, không giới thiệu.
- **Đổi hình liên tục**: câu nào cũng vẽ thứ mới, dùng `"clear": true` thường xuyên (2–3 câu một lần). Hình chính size 300–450, chữ ≥ 48, tối đa ~5 từ.
- **Cảnh sinh động, chi tiết** (người dùng yêu cầu 01/11/2026), xem mục *Cảnh sinh động* bên dưới.
- Mạch: hook → 2–3 cảnh chuyện/giải thích → cú bất ngờ/kết luận → câu hỏi bình luận hoặc "follow for more" (1 câu). Có thể kết bằng câu nối lại hook để xem lặp.
- Tên gói thêm hậu tố `_short` nếu cùng ý đã có bản dài (vd `solar_storm_1859_short`).
- `post`: tiêu đề ≤ 60 ký tự, mô tả 2–4 dòng, hashtag có `#shorts` (tiếng Việt thêm `#xuhuong` nếu hợp).
- Kiểm tra độ dài sau khi chạy; quá 75 s thì cắt câu và chạy lại.
- Thumbnail tự ra dọc 1080×1920, xem mục *Thumbnail* bên dưới.

## Video tiếng Anh

- Ghi `"language": "en"` trong ve.json (giọng mặc định `en-US-AndrewNeural`, nam, kể chuyện; khác: `en-US-GuyNeural`, `en-US-BrianNeural`, nữ `en-US-AvaNeural`, `en-US-EmmaNeural`, Anh-Anh `en-GB-RyanNeural`).
- **Mọi chữ đều tiếng Anh**: lời đọc, tiêu đề cảnh, nhãn trong hình, `thumbnail.text`. File md tiếng Anh có sẵn lời đọc thì dùng đúng lời đó. Người dùng yêu cầu tiếng Anh cho file md tiếng Việt thì tự dịch/viết lại cho tự nhiên với người nói tiếng Anh (không dịch từng chữ), đổi ví dụ địa phương cho hợp.
- Tên gói tiếng Anh, thêm hậu tố `_en` nếu đã có bản tiếng Việt cùng ý (vd `anh_nang_da_cu_en`).
- Câu 8–22 từ. Số trong lời đọc viết bằng chữ khi dễ đọc sai ("eight minutes twenty seconds", "150 million kilometers" chứ không "150M km"); trong hình dùng chữ số và đơn vị ngắn ("8 min 20 s").
- Tiêu đề cảnh tiếng Anh thường dài hơn: giữ ≤ 4–5 từ.
- Danh sách đã làm trong `danh_sach.csv` tính cả bản tiếng Anh: bản tiếng Anh của một ý đã làm bằng tiếng Việt **không** tính là trùng.

## Cảnh sinh động (bắt buộc cho mọi video mới)

Mỗi khung là **một bức tranh nhỏ có bối cảnh**, không phải một icon đơn lẻ giữa nền trống.
- **Lấp đầy vùng vẽ** 330→1280 (9:16): hình chính ở nửa trên, nhân vật/chi tiết/nhãn ở nửa dưới; không để trống cả phần ba dưới.
- **Mỗi khung có 3–6 thứ**: 1 hình chính to (size 350–480) + 2–4 chi tiết phụ: nhân vật phản ứng (`person_wow` khi bất ngờ, `person_think` khi đặt câu hỏi, `scientist` khi giải thích), trang trí (`sparkle`, `speedlines`, `boom`), icon nhỏ minh họa, mũi tên cong, nhãn chữ.
- **Luôn có thứ đang chuyển động**: hình chính gắn `anim` hợp nghĩa (Mặt Trời `pulse`, Trái Đất `float`, sét `shake`, cây/người `sway`, bánh răng `spin`); nhãn con số quan trọng có thể `pulse` với `anim_amp: 0.6`. Tối đa ~4 phần tử `anim` mỗi khung để không rối.
- **Chi tiết phụ dùng `pop: true`**, hình chính vẽ nét (nhìn bút vẽ là chất của kênh). Câu tiếng Việt +30% chỉ ~2,5–4 s: mỗi câu vẽ nét tối đa ~2 hình lớn, còn lại `pop`.
- **Bối cảnh**: cảnh đêm/vũ trụ/bầu trời → tấm `rect` bo góc (`radius` 30) `color`+`fill` `navy`, rồi đặt hình sáng màu lên (sao `blink`, trăng `float`, bông tuyết trắng `spin`, cực quang); chữ đặt ngoài tấm hoặc dùng màu trắng/vàng. Cảnh ngoài trời có thể thêm đường chân trời (`path` mềm màu `green`/`brown`).
- Hình tự vẽ dạng khối luôn có `fill` màu `light...` + `shade: true`.
- Khi xem trước, kiểm tra thêm: khung nào chỉ có 1–2 thứ hoặc nửa dưới trống → thêm chi tiết.

## Luật nội dung và bố cục

- **Câu** (tiếng Việt): một câu ≈ một ý, 8–25 từ (dài nhất ~30). Viết số bằng chữ trong `text` lời đọc khi máy dễ đọc sai ("hai trăm bốn mươi ba ngày"); số dạng chữ số đặt trong hình (`"243 ngày"`).
- **Cấu trúc video dài 3–5 phút** (chỉ khi được yêu cầu; short xem mục riêng): 8–11 cảnh, mỗi cảnh 3–7 câu, tổng ~40–60 câu. Cảnh 1 là hook mạnh, cảnh cuối kết lại + câu chạm cảm xúc / kêu gọi theo dõi.
- **Mỗi câu vẽ 2–4 phần tử** (chi tiết phụ dùng `pop`), vẽ thứ câu đang nói tới. Câu ngắn (<10 từ): 1 hình vẽ nét + 1–2 thứ `pop`. Không câu nào "trống".
- Hình chính của cảnh to (size 250–420 với 9:16), đặt ở nửa trên vùng vẽ; nhãn chữ và mũi tên giải thích ở dưới. Chữ trên hình ≥ 40, tối đa ~6 từ.
- Mỗi khung (giữa hai lần xóa) tối đa ~8–10 phần tử; nhiều hơn thì dùng `"clear": true`.
- Dùng màu có chủ đích: 1 màu nhấn chính mỗi cảnh, đỏ cho cảnh báo/sai, xanh lá cho đúng.
- `thumbnail.text`: 3–7 từ, gây tò mò; `thumbnail.scene`: khung có hình đẹp nhất. `"s03"` = cuối cảnh 3; `"s03.1"` = cảnh 3 ngay trước lần `clear` thứ nhất (tên khung in trên ảnh xem trước). Chọn khung nhiều hình, ít chữ. Tạo lại riêng thumbnail: `ve_video.py <goi>/ve.json --chi-thumbnail`.

## Thumbnail (ảnh đại diện) sinh động

Tool tự làm thumbnail kiểu nổi bật: nền tia sáng màu tương phản với hình, hình chính cắt kiểu sticker (viền trắng, bóng đổ, nghiêng nhẹ), chữ to viền đen (dòng cuối vàng), dải nhãn "BẠN CÓ BIẾT?"/"DID YOU KNOW?", nhân vật `person_wow` phản ứng, mũi tên đỏ chỉ vào hình, tia lấp lánh.
```json
"thumbnail": {"text": "3 trái tim, máu màu xanh", "scene": "s01", "badge": "BẠN CÓ BIẾT?", "react": "person_wow", "color": "orange"}
```
- `text`: 3–7 từ, gây tò mò, có con số/điều lạ; có dấu phẩy/chấm thì tool ngắt dòng tại đó, vế sau tô vàng → đặt vế "đắt" nhất ở cuối.
- `scene`: khung có **một hình chính to, nhiều màu, ít chữ**. Khung đã có người que thì đặt `"react": ""` (tránh hai người) hoặc đổi `react` sang `person_think`/`scientist`.
- `badge` (mặc định theo ngôn ngữ; `""` = tắt; có thể đổi: "SỰ THẬT SỐC", "KHÓ TIN!"), `color` (red/orange/green/teal/blue/purple; bỏ trống = tự chọn màu đối), `arrow: false` tắt mũi tên, `tilt` độ nghiêng hình.
- Luôn mở `thumbnail.png` xem lại; tạo lại riêng: `ve_video.py <goi>/ve.json --chi-thumbnail`.

## Thư mục và file liên quan

- `tool_ghep_giong/ve_video.py`: vẽ (đọc docstring nếu cần chi tiết; danh sách icon ở hàm `_icons`)
- `tool_ghep_giong/lam_video.py`: vẽ + ghép + chuyển
- `tool_ghep_giong/xu_ly_hang_loat.py`, `CHAY_TOOL.bat`: người dùng tự chạy các gói trong `file_yeu_cau`
- `tool_ghep_giong/ghep_giong.py`: ghép giọng một gói
- Gói xong: `file_thanh_qua/<STT>_<ten>/` gồm `<STT>_<ten>.mp4`, file đăng bài, `thumbnail.png`, `ve.json` (sửa rồi chạy lại `lam_video.py` trên ve.json này nếu cần làm lại — bản làm lại nhận STT mới), `kich_ban.txt`/`kich_ban.json`. File trung gian (`_tam/`, `video_khong_tieng.mp4`, `_xem_truoc.png`) tool tự xóa khi xong.
