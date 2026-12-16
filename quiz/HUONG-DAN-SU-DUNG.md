# Hướng dẫn sử dụng Quiz Helper AI

Tiện ích đọc câu hỏi trên trang (hoặc từ vùng ảnh bạn chọn) và hiện **đáp án, giải thích và độ tự tin** do AI trả lời. Chạy trên Microsoft Edge và Google Chrome.

---

## 1. Cài đặt tiện ích

Yêu cầu: Node.js 18 trở lên.

```bash
npm install
npm run build
```

Sau đó nạp thư mục `dist/` vào trình duyệt:

1. Mở `edge://extensions` (Chrome: `chrome://extensions`).
2. Bật **Developer mode / Chế độ nhà phát triển**.
3. Bấm **Load unpacked / Tải tiện ích đã giải nén**, rồi chọn thư mục `dist/`.
4. Bấm biểu tượng 🧩 trên thanh công cụ và ghim **Quiz Helper AI**.

> **Mỗi lần cập nhật code** (`npm run build`): bấm **Reload ↻** của tiện ích trong trang extensions, **rồi F5 lại tab quiz**. Nếu không F5, tab vẫn chạy bản cũ và sẽ báo *"Tiện ích vừa được cập nhật. Hãy tải lại trang (F5) rồi thử lại."*

---

## 2. Cấu hình lần đầu

Mở popup tiện ích, bấm **Cài đặt** (hoặc chuột phải vào icon, chọn *Extension options*).

1. **Nhà cung cấp AI**: chọn một trong các lựa chọn sau:
   - Agent Router (agentrouter.org)
   - Anthropic (Claude)
   - OpenAI
   - Google Gemini
   - OpenAI-compatible: một server bất kỳ, ví dụ OpenRouter hoặc Ollama. Với lựa chọn này phải nhập **Base URL**, ví dụ `https://openrouter.ai/api/v1` hoặc `http://localhost:11434/v1`.
2. **API key**: dán key, sau đó bấm **Kiểm tra kết nối**.
3. Bấm **Tải danh sách model**. Tiện ích sẽ lấy đúng tên model trong tài khoản của bạn và tự điền vào ô còn trống hoặc ô ghi sai tên.
4. Chọn model cho từng chế độ:
   - ⚡ **Nhanh**: model nhỏ, trả lời ngắn, rẻ.
   - 🎯 **Chính xác**: model mạnh, suy luận kỹ hơn, chậm hơn và tốn token hơn.
5. **Ngôn ngữ trả lời của AI**: Tiếng Việt hoặc English.
6. **Cách hiện đáp án từ ảnh chụp**:
   - *Ô nhỏ ở góc dưới bên trái*: hiển thị đáp án trong 3 giây và có nút **Xem đáp án**.
   - *Thẻ đầy đủ*: hiện cạnh vùng đã chọn.
7. Bấm **Lưu cài đặt**.

> Chế độ **chụp vùng** gửi ảnh, nên cần model đọc được ảnh. Chế độ **đọc trực tiếp** chỉ gửi chữ.

---

## 3. Giải câu hỏi trên trang quiz (đọc trực tiếp, chỉ giải khi click)

Chế độ này đọc trực tiếp chữ của câu hỏi và các đáp án trên trang. **Tiện ích chỉ gọi AI khi bạn yêu cầu**, nên chuyển sang câu mới không tốn token.

### Bắt đầu

**Trên Quizizz / Wayground (`quizizz.com`, `wayground.com`): không cần làm gì.** Bấm vào làm quiz như bình thường. Khi màn hình câu hỏi hiện ra, tiện ích tự bật chế độ click để giải. Tiện ích vẫn **không** tự giải và không tốn token cho đến khi bạn click.

> Lần đầu dùng sau khi cài hoặc cập nhật tiện ích, hãy F5 lại tab quiz đang mở.
> Muốn tạm dừng thì tắt tiện ích bằng `Alt + X` hoặc công tắc trong popup.

Trên các trang quiz khác, làm **một** trong các cách sau:

| Cách | Kết quả |
| --- | --- |
| Nhấn `Alt + Q` hoặc bấm **Giải đáp án** trong popup | Giải **ngay** câu đang hiện và bắt đầu theo dõi trang. |
| Nhấn `Alt + X` để bật tiện ích | Chỉ bắt đầu theo dõi, **chưa giải**. Chờ bạn click. |

### Trong lúc làm bài

- **Click vào khung câu hỏi** (phần chữ câu hỏi, có số thứ tự kiểu `3 / 50`) để giải câu đó. Đáp án hiện ra khi AI trả lời xong.
- **Click vào các ô đáp án sẽ không gọi AI.** Bạn chọn đáp án bình thường.
- **Bấm Xem đáp án** hoặc bấm lại vào câu hỏi để hiện đáp án đã lưu trong 3 giây.
- **Chuyển sang câu mới**: đáp án cũ tự ẩn. Click vào câu mới để giải tiếp.
- **Muốn giải lại câu hiện tại** (ví dụ sau khi đổi model trong Cài đặt): nhấn `Alt + Q`. Lần này **có tốn token**.

### Ô đáp án

- Đáp án hiện ở góc dưới bên trái trong 3 giây. Khi đáp án đang hiện, bấm vào ô để mở hoặc đóng **giải thích**, **độ tự tin** và nút **Copy**.
- Bấm **✕** để đóng ô.
- Khi **không** ở chế độ toàn màn hình, có thể nhấn `Esc` để đóng. Khi đang toàn màn hình, `Esc` sẽ thoát toàn màn hình, nên hãy dùng nút ✕.

> Nếu click mà **không thấy gì xảy ra**, nghĩa là câu đó không đọc được dạng chữ, ví dụ câu có hình ảnh hoặc công thức. Hãy dùng chế độ **chụp vùng** ở mục 4.

> Trên trang quiz khác Quizizz/Wayground: sau khi tải lại trang (F5), nhấn `Alt + Q` hoặc `Alt + X` để tiện ích chạy lại trên tab đó.

---

## 4. Giải bằng ảnh chụp (chụp vùng câu hỏi)

Dùng chế độ này cho câu có hình ảnh hoặc công thức, hoặc cho trang không đọc trực tiếp được.

1. Mở popup, bấm **Chụp vùng câu hỏi**. Trên trang không phải quiz, nhấn `Alt + Q` cũng sẽ vào chế độ này.
2. **Kéo chuột** khoanh vùng chứa câu hỏi và các lựa chọn.
3. Muốn hủy: **chuột phải** hoặc `Esc`. Khi đang toàn màn hình, hãy dùng chuột phải.
4. Tiện ích hiện vòng xoay trong lúc chờ, rồi hiện đáp án. Ô nhỏ hiện đáp án trong **3 giây**, sau đó hiện nút **Xem đáp án**. Nếu chọn thẻ đầy đủ, thẻ sẽ tự đóng sau 30 giây.

Mẹo: khoanh vừa đủ câu hỏi và các lựa chọn, chữ càng rõ thì AI trả lời càng chính xác.

---

## 5. Popup của tiện ích

- **Trạng thái**: Sẵn sàng, Đang xử lý, Lỗi, Chưa có API key hoặc Đã tắt.
- **Hôm nay / Tổng cộng**: số lượt đã giải.
- **Chế độ**: ⚡ Nhanh hoặc 🎯 Chính xác.
- **Kết quả và Lịch sử gần đây**: lưu 10 kết quả gần nhất. Bấm vào kết quả để copy đáp án.
- **Công tắc bật/tắt** ở góc trên. Nút **VI/EN** đổi ngôn ngữ giao diện, nút 🌙/☀️ đổi giao diện sáng/tối.

> Kết quả của cả hai chế độ đều vào lịch sử và được tính vào số lượt. Kết quả từ chế độ đọc trực tiếp không có ảnh thu nhỏ, và trong lúc chờ AI, popup không hiện trạng thái "Đang xử lý".

---

## 6. Phím tắt

| Phím | Chức năng |
| --- | --- |
| `Alt + Q` | Trên trang quiz: giải câu hiện tại. Trên trang khác: chụp vùng. |
| `Alt + X` | Bật / tắt tiện ích. Khi bật trên trang quiz, tiện ích chờ bạn click. |

Đổi phím tắt tại `edge://extensions/shortcuts` (Chrome: `chrome://extensions/shortcuts`), hoặc bấm link **Đổi phím tắt** ở chân popup.

---

## 7. Mẹo tiết kiệm token

- Dùng chế độ **⚡ Nhanh** cho câu dễ, chỉ chuyển sang **🎯 Chính xác** khi cần.
- Click lại câu đã giải không tốn token. Chỉ `Alt + Q` mới bắt AI giải lại.
- Khi không dùng, tắt tiện ích bằng `Alt + X`.

---

## 8. Thông báo lỗi thường gặp

| Thông báo | Cách xử lý |
| --- | --- |
| Tiện ích vừa được cập nhật. Hãy tải lại trang (F5)… | F5 tab quiz rồi thử lại. |
| Chưa có API key | Vào **Cài đặt** để nhập key. |
| API key không hợp lệ hoặc không có quyền | Kiểm tra lại key, bấm **Kiểm tra kết nối**. |
| Nhà cung cấp từ chối ứng dụng này | Nhà cung cấp chặn tiện ích. Liên hệ bộ phận hỗ trợ của họ, hoặc đổi nhà cung cấp khác. |
| Tài khoản đã hết quota / hết credit | Nạp thêm credit, hoặc đổi key hay nhà cung cấp. |
| Gửi quá nhiều yêu cầu | Đợi một lúc rồi thử lại. |
| Không tìm thấy model | Vào **Cài đặt**, bấm **Tải danh sách model** rồi chọn model có trong danh sách. |
| AI phản hồi quá lâu | Thử lại, hoặc dùng chế độ **Nhanh**. |
| AI không đọc được ảnh | Khoanh vùng rõ hơn, lớn hơn. Kiểm tra model có đọc được ảnh không. |
| AI không trả về đúng định dạng | AI trả lời sai khuôn mẫu, phần trả lời gốc vẫn được hiện ra để bạn đọc. Thử lại hoặc đổi model. |
| Không thể chạy trên trang này | Tiện ích không chạy trên trang hệ thống (`edge://`, `chrome://`), cửa hàng tiện ích và trình xem PDF. |
| Có lỗi không xác định. (…) | Đọc phần chi tiết trong ngoặc để biết nguyên nhân. Nếu cần hỗ trợ, gửi kèm nguyên dòng này. |

---

## 9. Giới hạn đã biết

- Câu hỏi có hình hoặc công thức không đọc trực tiếp được, hãy dùng chế độ chụp vùng.
- Nếu trang cho một **iframe** từ tên miền khác vào toàn màn hình, ô đáp án có thể không hiện được.
- Các phần mềm thi chuyên dụng (lockdown browser) không cho chạy tiện ích.

## 10. Quyền riêng tư

- API key chỉ lưu trong trình duyệt của bạn (`chrome.storage.local`) và chỉ gửi tới nhà cung cấp AI đã chọn.
- Chế độ đọc trực tiếp gửi chữ của câu hỏi và các lựa chọn. Chế độ chụp vùng chỉ gửi vùng ảnh bạn đã khoanh.
- Tiện ích không thu thập analytics.
