# Quiz Helper AI

Extension Manifest V3 cho **Microsoft Edge** (và Chrome): đọc câu hỏi và lựa chọn trực tiếp trên trang quiz hoặc từ vùng ảnh đã chọn, rồi hiện **đáp án + giải thích + độ tự tin**.

- Khi đọc được câu hỏi trên trang quiz, tiện ích hiển thị **đáp án và tên mô hình ở góc dưới bên trái** trong 3 giây. Bấm **Xem đáp án** để hiện lại.
- **Không thoát chế độ toàn màn hình**: khi trang quiz đang fullscreen, overlay chọn vùng và ô đáp án được gắn vào bên trong phần tử fullscreen, extension không mở tab mới hay popup.
- Hỗ trợ **Agent Router** (agentrouter.org), Anthropic (Claude), OpenAI, Google Gemini và mọi server tương thích OpenAI.

---

## 1. Build

Yêu cầu: Node.js 18+.

```bash
npm install
npm run build
```

Kết quả nằm trong thư mục `dist/`.

## 2. Cài vào Microsoft Edge

1. Mở `edge://extensions`
2. Bật **Developer mode** (Chế độ nhà phát triển) ở góc trái dưới
3. Bấm **Load unpacked** (Tải tiện ích đã giải nén) → chọn thư mục `dist/`
4. Bấm biểu tượng 🧩 trên thanh công cụ → ghim **Quiz Helper AI**

> Chrome: làm tương tự ở `chrome://extensions`.
> Sau mỗi lần `npm run build`, bấm nút **Reload** ↻ của extension trong `edge://extensions`.

## 3. Cấu hình Agent Router

1. Vào https://agentrouter.org → **API Token** → tạo token, copy key (`sk-...`)
2. Mở extension → **Cài đặt** (hoặc chuột phải icon → *Extension options*)
3. **Nhà cung cấp AI**: chọn `Agent Router (agentrouter.org)` (đã điền sẵn base URL `https://agentrouter.org/v1`)
4. Dán key vào ô **API key** → bấm **Kiểm tra kết nối**
5. Bấm **Tải danh sách model** để lấy đúng tên model từ tài khoản của bạn, rồi chọn:
   - Chế độ **Nhanh**: ví dụ `gpt-5.6-sol`
   - Chế độ **Chính xác**: ví dụ `gpt-6-astra`
6. Bấm **Lưu cài đặt**

> Chế độ chụp vùng cần model hỗ trợ ảnh. Chế độ đọc trực tiếp gửi văn bản.
> Dùng mã mô hình chính xác theo [tài liệu Agent Router](https://agentrouter.org/docs/codex.html) hoặc danh sách mô hình trong tài khoản. Nếu API trả `unauthorized client`, hãy liên hệ [bộ phận hỗ trợ Agent Router](https://discord.gg/HgekCyHJqB) để hỏi về quyền truy cập cho tiện ích.

## 4. Sử dụng

| Phím      | Hành động                       |
| --------- | ------------------------------- |
| `Alt + Q` | Đọc quiz trực tiếp hoặc chọn vùng trên trang khác |
| `Alt + X` | Bật / tắt extension. Khi bật trên tab quiz, tiện ích bắt đầu đọc câu hỏi. |

- Trên trang quiz được hỗ trợ, nhấn `Alt + Q` hoặc bấm **Giải đáp án**. Tiện ích theo dõi các câu trắc nghiệm có văn bản trên tab đó và hiện đáp án khi AI trả lời. Để thử mô hình khác trên cùng một câu, lưu mô hình trong **Cài đặt** rồi nhấn `Alt + Q` lần nữa. Nút **Xem đáp án** ở lại đến khi chuyển câu hoặc bạn đóng ô. Sau khi tải lại trang, nhấn `Alt + Q` để bắt đầu lại.
- Với câu hỏi có hình hoặc trang khác, chọn **Chụp vùng câu hỏi** trong popup rồi kéo chuột. **Chuột phải** hoặc `Esc` để hủy. Khi trình duyệt đang ở chế độ toàn màn hình, hãy dùng chuột phải. Ô nhỏ từ ảnh cũng hiện đáp án trong 3 giây và có nút **Xem đáp án**.
- Khi đáp án đang hiện, bấm vào ô để xem giải thích và sao chép. Popup lưu 10 kết quả gần nhất.

Muốn hiện thẻ đầy đủ cạnh vùng đã chọn: **Cài đặt → Cách hiện đáp án từ ảnh chụp → Thẻ đầy đủ**. Khi chụp ảnh ở chế độ toàn màn hình, tiện ích dùng ô nhỏ ở góc.

Đổi phím tắt: `edge://extensions/shortcuts` (hoặc link **Đổi phím tắt** ở chân popup). Nếu `Alt+Q` trùng phím với trang web/ứng dụng khác thì đổi ở đây.

## 5. Giới hạn đã biết

- Không chạy được trên trang hệ thống (`edge://…`), Microsoft Edge Add-ons store, và trình xem PDF tích hợp.
- Nếu trang cho **một iframe** (từ tên miền khác) vào fullscreen, extension không vẽ được vào bên trong iframe đó → ô đáp án có thể không hiện; kết quả vẫn được lưu và xem được trong popup.
- Ứng dụng "lockdown browser" / phần mềm thi chuyên dụng không cho chạy extension.

## 6. Cấu trúc thư mục

```
quiz-helper-ai/
├─ manifest.json              # trỏ tới file đã build, được copy vào dist/
├─ vite.config.ts             # build popup, options, service worker
├─ vite.content.config.ts     # build content script dạng IIFE (dùng cho executeScript)
├─ scripts/gen-icons.mjs      # sinh icon PNG
├─ public/icons/
└─ src/
   ├─ background/service-worker.ts   # phím tắt, inject, chụp tab, gọi AI, lưu lịch sử
   ├─ content/region-selector.ts     # overlay chọn vùng + ô đáp án (shadow DOM, hỗ trợ fullscreen)
   ├─ content/region-selector.css
   ├─ popup/                         # React + Tailwind
   ├─ options/Options.tsx            # provider, API key, model, ngôn ngữ, cách hiển thị
   ├─ lib/ai-client.ts               # adapter: Agent Router, Anthropic, OpenAI, Gemini, OpenAI-compatible
   ├─ lib/prompts.ts                 # system prompt
   ├─ lib/image.ts                   # crop + nén ảnh (OffscreenCanvas, cạnh dài ≤ 1568px)
   ├─ lib/storage.ts                 # chrome.storage.local
   ├─ lib/i18n.ts                    # VI / EN
   └─ types.ts
```

## 7. Bảo mật & quyền riêng tư

- API key chỉ lưu trong `chrome.storage.local` của trình duyệt này, không log ra console, chỉ gửi tới nhà cung cấp đã chọn.
- Chế độ đọc trực tiếp gửi câu hỏi và lựa chọn đang hiển thị đến nhà cung cấp AI. Chế độ chụp vùng chỉ gửi vùng ảnh đã chọn sau khi cắt ảnh trong service worker.
- Quyền tối thiểu: `activeTab`, `scripting`, `storage`. Content script chỉ được inject khi bạn bấm nút / phím tắt, không dùng `<all_urls>`. Quyền truy cập Base URL tùy chỉnh chỉ được xin khi bạn dùng provider *OpenAI-compatible*.
- Không có analytics.

> ⚠️ **Nếu định phát hành công khai hoặc bán theo credit**: phải làm **backend proxy** (giữ API key ở server, có đăng nhập, giới hạn lượt dùng). **Không** nhúng API key cứng vào extension — ai cài extension cũng có thể lấy được key.
