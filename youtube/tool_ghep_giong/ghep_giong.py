#!/usr/bin/env python3
"""
GHÉP GIỌNG ĐỌC VÀO VIDEO VẼ TAY
================================
Đầu vào: thư mục gói video (do Claude tạo) gồm
    video_khong_tieng.mp4   video vẽ tay, chưa có tiếng
    kich_ban.json           mốc thời gian từng cảnh/câu
    kich_ban.txt            (tùy chọn) lời đọc, sửa chữ trực tiếp được

Tool sẽ:
    1. Tạo giọng đọc cho từng câu (Edge-TTS miễn phí, hoặc file bạn tự thu).
    2. Co giãn hình của từng câu cho khớp với giọng.
    3. Tạo phụ đề tô sáng từng chữ.
    4. Xuất video_hoan_chinh.mp4 ngay trong thư mục gói.

Cách dùng:
    python ghep_giong.py <thu_muc_goi>
    python ghep_giong.py <thu_muc_goi> --voice vi-VN-HoaiMyNeural --rate +10%
    python ghep_giong.py <thu_muc_goi> --engine files        (file tự thu trong thư mục "giong")
    python ghep_giong.py <thu_muc_goi> --music nhac.mp3 --no-subs

Cần: Python 3.9+, FFmpeg trong PATH, `pip install edge-tts`.
"""
import argparse, array, asyncio, hashlib, json, os, re, shutil, subprocess, sys, time, wave
from concurrent.futures import ThreadPoolExecutor

SR = 44100            # tần số mẫu audio trung gian
GAP_SENT = 0.25       # nghỉ giữa các câu (giây)
LEAD = 0.35           # giọng bắt đầu sau khi cảnh hiện ra bao lâu
TAIL = 0.45           # giữ hình sau khi đọc xong câu cuối của cảnh
MAX_SPEEDUP = 2.0     # tua nhanh hình tối đa bao nhiêu lần
MAX_SLOWDOWN = 1.5    # cho nét vẽ chậm lại tối đa bao nhiêu lần (gói khớp từng câu)
TTS_WORKERS = 4       # số câu tạo giọng cùng lúc
ENC_WORKERS = max(1, min(4, (os.cpu_count() or 2) // 2))   # số đoạn hình xử lý cùng lúc
DEFAULT_VOICE, DEFAULT_RATE = "vi-VN-NamMinhNeural", "+30%"   # tốc độ chung của dự án (tiếng Việt)
# mặc định theo ngôn ngữ (kich_ban.json "language"). Giọng Anh vốn nhanh: +30% ≈ 260 từ/phút, quá nhanh.
LANGS = {
    "vi": {"voice": "vi-VN-NamMinhNeural", "rate": "+30%", "and": " và "},
    "en": {"voice": "en-US-AndrewNeural", "rate": "+5%", "and": " and "},
}
CUR_LANG = "vi"

# ---- giọng truyền cảm. Edge-TTS miễn phí chặn SSML (không nhấn từ trong lúc đọc được), nên:
#  - cả câu vẫn đọc một lần (giữ ngữ điệu tự nhiên), sắc thái câu = tốc độ/cao độ/âm lượng của lần đọc đó
#  - *cụm từ* = nhấn mạnh: dựa vào mốc từng từ, ngắt nhẹ trước cụm, rồi đọc cụm chậm lại, cao và to hơn
NHAN = {"truoc": 0.13,     # ngắt trước cụm nhấn (giây)
        "cham": 0.90,      # tốc độ cụm nhấn so với bình thường
        "cao": 1.05,       # cao giọng hơn (1.05 ≈ gần nửa cung, tai nghe "sáng" lên mà không méo)
        "to": 2.5}         # to hơn (dB)
# sắc thái cả câu: "giong" của câu trong ve.json (rate = điểm % cộng vào tốc độ chung, pitch = Hz)
GIONG = {
    "manh": {"rate": 0, "pitch": 6, "volume": 15},     # hook, khẳng định, câu có "!": sáng, chắc, to
    "lang": {"rate": -6, "pitch": -4, "volume": 0},    # câu cảm xúc, câu kết: chậm lại, trầm xuống
    "thuong": {"rate": 0, "pitch": 0, "volume": 0},
}
GAP_HOI = 0.5   # nghỉ sau câu hỏi, cho người xem kịp nghĩ
SFX_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sfx")   # hiệu ứng âm thanh (gói bản 3)


# ---------------------------------------------------------------- tiện ích
class Loi(Exception):
    """Lỗi người dùng sửa được: in gọn, không in traceback."""


def run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise Loi(f"FFmpeg báo lỗi khi chạy: {' '.join(cmd[:8])} ...\n{r.stderr[-1500:]}")
    return r.stdout


def need_ffmpeg():
    for b in ("ffmpeg", "ffprobe"):
        if not shutil.which(b):
            raise Loi(f"Không tìm thấy {b}. Cài FFmpeg, thêm vào PATH rồi chạy lại.")


def duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]))


def to_pcm(src):
    """Giải mã file audio bất kỳ thành PCM 16-bit mono SR."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                       capture_output=True)
    if r.returncode != 0 or not r.stdout:
        raise Loi(f"Không đọc được file audio {src}\n{r.stderr.decode(errors='replace')[-800:]}")
    return r.stdout


def silence(sec):
    return b"\x00\x00" * int(round(max(0.0, sec) * SR))


def secs(pcm):
    return len(pcm) / 2 / SR


def trim_silence(pcm, thr=350):
    """Cắt khoảng lặng đầu/cuối (dùng cho file tự thu, không có mốc từng từ)."""
    a = array.array("h"); a.frombytes(pcm)
    n = len(a); step = int(SR * 0.01)
    s = 0
    while s < n and max(map(abs, a[s:s + step]), default=0) < thr:
        s += step
    e = n
    while e > s and max(map(abs, a[max(s, e - step):e]), default=0) < thr:
        e -= step
    if e <= s:
        return pcm
    s = max(0, s - int(SR * 0.03)); e = min(n, e + int(SR * 0.05))
    return a[s:e].tobytes()


def trim_tail(pcm, keep_until=0.0, thr=350, pad=0.08):
    """Cắt khoảng lặng cuối (Edge-TTS luôn kèm ~0,8 giây im lặng), giữ phần đầu để mốc từ không lệch."""
    a = array.array("h"); a.frombytes(pcm)
    n = len(a); step = int(SR * 0.01); e = n
    while e > 0 and max(map(abs, a[max(0, e - step):e]), default=0) < thr:
        e -= step
    e = max(e + int(SR * pad), int(SR * keep_until))
    return a[:min(n, e)].tobytes()


def ass_time(t):
    t = max(0.0, t); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def short_hash(*parts):
    return hashlib.md5("|".join(map(str, parts)).encode("utf-8")).hexdigest()[:10]


def progress(label, done, total):
    w = 28; k = int(w * done / max(1, total))
    print(f"\r  {label:<11} [{'#' * k}{'.' * (w - k)}] {done}/{total}", end="", flush=True)
    if done >= total:
        print()


# ---------------------------------------------------------------- kịch bản
def find_pkg(path):
    """Tìm thư mục chứa kich_ban.json (kể cả khi giải nén bị lồng thư mục)."""
    path = os.path.abspath(path.strip().strip('"'))
    if path.lower().endswith(".zip"):
        raise Loi("Đây là file .zip. Giải nén ra rồi kéo thả THƯ MỤC vào tool.")
    if not os.path.isdir(path):
        raise Loi(f"Không thấy thư mục: {path}")
    base = path.rstrip(os.sep).count(os.sep)
    for root, dirs, files in os.walk(path):
        dirs[:] = sorted(d for d in dirs if not d.startswith((".", "_")))
        if "kich_ban.json" in files:
            return root
        if root.count(os.sep) - base >= 3:
            dirs[:] = []
    raise Loi(f"Thư mục {path} không có file kich_ban.json.\n"
              "Hãy chọn đúng thư mục gói video (có video_khong_tieng.mp4 và kich_ban.json).")


def load_script(pkg):
    try:
        meta = json.load(open(os.path.join(pkg, "kich_ban.json"), encoding="utf-8-sig"))
        scenes = meta["scenes"]
        ids = [se["id"] for sc in scenes for se in sc["sentences"]]
    except (ValueError, KeyError, TypeError) as ex:
        raise Loi(f"File kich_ban.json bị hỏng hoặc sai cấu trúc ({ex}).")
    if not ids:
        raise Loi("kich_ban.json không có câu nào.")
    txt = os.path.join(pkg, "kich_ban.txt")
    if os.path.exists(txt):  # cho phép sửa lời đọc trong file txt
        edits = {}
        for line in open(txt, encoding="utf-8-sig"):
            m = re.match(r"\s*\[(s\d+_\d+)\]\s*(.*)", line)
            if m:
                edits[m.group(1)] = m.group(2).strip()
        unknown = [k for k in edits if k not in ids]
        if unknown:
            print(f"  (Bỏ qua mã câu không có trong kich_ban.json: {', '.join(unknown)})")
        for sc in scenes:
            for se in sc["sentences"]:
                se["text"] = edits.get(se["id"]) or se["text"]
    for sc in scenes:
        for se in sc["sentences"]:
            if not speak_text(se["text"]):
                raise Loi(f"Câu {se['id']} không có chữ để đọc.")
    return meta


def speak_text(t):
    """Chuẩn hóa chữ để máy đọc: bỏ ngoặc kép, ký tự trang trí."""
    t = re.sub(r"[\"“”«»*•#_<>]", "", t)
    t = t.replace("&", LANGS.get(CUR_LANG, LANGS["vi"])["and"]).replace("→", ", ").replace("–", ", ").replace("—", ", ").replace(" - ", ", ")
    return re.sub(r"\s+", " ", t).strip()


def hien_thi(t):
    """Chữ hiển thị (phụ đề): bỏ dấu * đánh dấu nhấn mạnh."""
    return re.sub(r"\s+", " ", t.replace("*", "")).strip()


def tu_dong_giong(sents):
    """Sắc thái mặc định khi câu không ghi "giong": câu đầu (hook) và câu có "!" -> manh, câu cuối -> lang."""
    for i, se in enumerate(sents):
        if se.get("giong"):
            continue
        t = hien_thi(se["text"])
        if i == 0 or t.endswith("!"):
            se["giong"] = "manh"
        elif i == len(sents) - 1:
            se["giong"] = "lang"


def prosody_of(se, base_rate, cam_xuc=True):
    """(rate, pitch, volume) cho lần đọc cả câu theo sắc thái "giong"."""
    g = GIONG.get(se.get("giong") or "thuong", GIONG["thuong"]) if cam_xuc else GIONG["thuong"]
    # gói truyện (bản 4): mỗi câu có thể cộng thêm tốc độ / cao độ riêng theo nhân vật đang nói
    ra, pa = int(se.get("rate_add", 0) or 0), int(se.get("pitch_add", 0) or 0)
    return f"{int(base_rate[:-1]) + g['rate'] + ra:+d}%", f"{g['pitch'] + pa:+d}Hz", f"{g['volume']:+d}%"


def norm_rate(raw):
    r = str(raw).strip().replace(" ", "")
    if not r.endswith("%"):
        r += "%"
    if r[0] not in "+-":
        r = "+" + r
    if not re.fullmatch(r"[+-]\d{1,3}%", r):
        raise Loi(f"Tốc độ đọc '{raw}' không hợp lệ. Ví dụ đúng: +0%  +10%  -5%")
    return r


# ---------------------------------------------------------------- giọng Edge-TTS
# Máy chủ Edge-TTS miễn phí hay từ chối ngẫu nhiên ("No audio was received").
# Mỗi câu được thử nhiều lần, đổi nhẹ tốc độ (±1%, tai không nghe ra) và kiểu mốc thời gian
# vì máy chủ hay lỗi lặp lại với đúng một yêu cầu.
ATTEMPTS = ([(0, "WordBoundary")] * 3 + [(+1, "WordBoundary"), (-1, "WordBoundary")] * 2 +
            [(0, "SentenceBoundary"), (+1, "SentenceBoundary"), (-1, "SentenceBoundary")])


def edge_cache(work, sid, text, voice, rate, pitch="+0Hz", volume="+0%"):
    # cụm không đổi cao độ/âm lượng giữ đúng tên cache cũ (không phải tạo lại giọng đã có)
    h = short_hash(text, voice, rate) if (pitch, volume) == ("+0Hz", "+0%") else \
        short_hash(text, voice, rate, pitch, volume)
    mp3 = os.path.join(work, f"{sid}_{h}.mp3")
    return mp3, mp3 + ".json"


def edge_job(se, work, voice, rate, cam_xuc):
    """(mã câu, chữ đọc, mp3, json, rate, pitch, volume) của một câu."""
    text = speak_text(se["text"]); r, pi, vo = prosody_of(se, rate, cam_xuc)
    voice = se.get("voice") or voice   # gói truyện: giọng riêng từng nhân vật
    mp3, wj = edge_cache(work, se["id"], text, voice, r, pi, vo)
    return se["id"], text, mp3, wj, r, pi, vo


async def edge_once(text, voice, rate, boundary, mp3, pitch="+0Hz", volume="+0%"):
    import edge_tts
    try:
        com = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, volume=volume, boundary=boundary)
    except TypeError:  # edge-tts đời cũ không có tham số boundary
        com = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, volume=volume)
    words, tmp = [], mp3 + ".part"
    with open(tmp, "wb") as f:
        async for ch in com.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append({"w": ch["text"], "s": ch["offset"] / 1e7,
                              "e": (ch["offset"] + ch["duration"]) / 1e7})
    if os.path.getsize(tmp) < 1000:
        raise RuntimeError("No audio was received")
    os.replace(tmp, mp3)
    return words


async def edge_sentence(job, voice, sem):
    sid, text, mp3, wj, rate, pitch, volume = job[:7]
    voice = job[7] if len(job) > 7 else voice
    last = None
    for i, (d, boundary) in enumerate(ATTEMPTS):
        r = f"{int(rate[:-1]) + d:+d}%"
        async with sem:
            try:
                words = await asyncio.wait_for(edge_once(text, voice, r, boundary, mp3, pitch, volume), 60)
                with open(wj, "w", encoding="utf-8") as f:
                    json.dump(words, f, ensure_ascii=False)
                return sid, None
            except Exception as ex:  # mạng/máy chủ lỗi -> thử lại
                last = ex
                if os.path.exists(mp3 + ".part"):
                    os.remove(mp3 + ".part")
        await asyncio.sleep(min(1.0 + i, 6.0))
    return sid, f"{type(last).__name__}: {last}"


def check_voice(voice):
    """Kiểm tra tên giọng (bỏ qua nếu không lấy được danh sách)."""
    import edge_tts
    try:
        names = [v["ShortName"] for v in asyncio.run(asyncio.wait_for(edge_tts.list_voices(), 20))]
    except Exception:
        return
    if names and voice not in names:
        lang = voice[:5]
        same = [n for n in names if n.startswith(lang)] or [n for n in names if n.startswith("vi-VN")]
        raise Loi(f"Không có giọng '{voice}'. Các giọng gần đúng: {', '.join(same[:8])}")


def edge_all(sents, work, voice, rate, cam_xuc=True):
    try:
        import edge_tts  # noqa: F401
    except ImportError:
        raise Loi("Chưa cài edge-tts. Mở cmd và chạy:  python -m pip install edge-tts")
    alls = [edge_job(se, work, voice, rate, cam_xuc) + (se.get("voice") or voice,) for se in sents]
    jobs = [j for j in alls if not (os.path.exists(j[2]) and os.path.exists(j[3]))]
    total, done = len(alls), len(alls) - len(jobs)
    if not jobs:
        progress("Tạo giọng", total, total)
        return
    for vv in sorted({j[7] for j in jobs}):
        check_voice(vv)

    async def go(batch):
        nonlocal done
        sem = asyncio.Semaphore(TTS_WORKERS); fails = {}
        progress("Tạo giọng", done, total)
        for fut in asyncio.as_completed([edge_sentence(j, voice, sem) for j in batch]):
            sid, err = await fut
            if err:
                fails[sid] = err
            else:
                done += 1
                progress("Tạo giọng", done, total)
        return fails

    fails = asyncio.run(go(jobs))
    for rnd in (1, 2):  # vòng cứu: chờ máy chủ "nguôi" rồi làm lại các câu lỗi
        if not fails:
            break
        wait = 10 * rnd
        print(f"\n  Còn {len(fails)} câu bị máy chủ từ chối, chờ {wait} giây rồi thử lại...")
        time.sleep(wait)
        fails = asyncio.run(go([j for j in jobs if j[0] in fails]))
    if fails:
        sid, err = next(iter(fails.items()))
        raise Loi(f"Chưa tạo được giọng cho {len(fails)} câu: {', '.join(fails)}\n  ({err})\n"
                  "Máy chủ Edge-TTS đang quá tải hoặc mất mạng. Các câu đã xong được giữ lại,\n"
                  "chạy lại tool sau ít phút để làm tiếp phần còn thiếu.")


# ---------------------------------------------------------------- giọng từng câu
def even_words(text, dur, start=0.0):
    """Không có mốc từng từ -> chia thời gian theo độ dài chữ."""
    ws = text.split(); tot = sum(len(w) + 1 for w in ws) or 1; t = start; out = []
    for w in ws:
        d = dur * (len(w) + 1) / tot; out.append({"w": w, "s": t, "e": t + d}); t += d
    return out


def find_recorded(sid, audio_dir):
    for ext in (".wav", ".mp3", ".m4a", ".ogg", ".flac", ".aac", ".opus"):
        p = os.path.join(audio_dir, sid + ext)
        if os.path.exists(p):
            return p
    return None


def make_dummy(text, work, sid):
    """Âm thử (không phải giọng thật), chỉ để kiểm tra tool khi không có mạng."""
    dur = max(1.0, len(text) * 0.065)
    p = os.path.join(work, f"{sid}_dummy_{dur:.2f}.wav")
    if not os.path.exists(p):
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=220:duration={dur}",
             "-af", "volume=0.3", p])
    return p


def fade(pcm, ms=6):
    """Vuốt nhẹ đầu/cuối đoạn để chỗ nối không bị tách tiếng."""
    a = array.array("h"); a.frombytes(pcm); n = min(len(a) // 2, int(SR * ms / 1000))
    for i in range(n):
        k = i / n; a[i] = int(a[i] * k); a[-1 - i] = int(a[-1 - i] * k)
    return a.tobytes()


def tu_hien_thi(raw):
    """Các từ hiển thị của câu kèm cờ nhấn (từ nằm trong *...*)."""
    chars, flags, on = [], [], False
    for ch in raw:
        if ch == "*":
            on = not on; continue
        chars.append(ch); flags.append(on)
    return [(m.group(0), any(flags[m.start():m.end()]) and bool(re.search(r"\w", m.group(0))))
            for m in re.finditer(r"\S+", "".join(chars))]


def _chuan(w):
    return re.sub(r"[^\w]", "", w.lower())


def gan_chu(words, raw):
    """Gắn chữ hiển thị gốc (có dấu câu) và cờ nhấn "n" vào các từ Edge-TTS trả về.
    Khớp theo nội dung (difflib) nên số từ lệch (vd số đọc thành nhiều từ) vẫn gắn được phần khớp."""
    import difflib
    disp = tu_hien_thi(raw)
    for w in words:
        w["n"] = False
    if len(disp) == len(words):
        for w, (d, n) in zip(words, disp):
            w["w"], w["n"] = d, n
        return words
    sm = difflib.SequenceMatcher(None, [_chuan(w["w"]) for w in words], [_chuan(d) for d, _ in disp], autojunk=False)
    for i, j, k in sm.get_matching_blocks():
        for t in range(k):
            words[i + t]["w"], words[i + t]["n"] = disp[j + t]
    return words


def bien_doi(pcm, cham, cao, to_db):
    """Đọc chậm lại (cham<1), nâng cao độ (cao>1), tăng âm lượng: một lệnh ffmpeg trên PCM."""
    af = (f"asetrate={SR * cao:.0f},aresample={SR},atempo={cham / cao:.4f},"
          f"volume={to_db}dB,alimiter=limit=0.97:level=false")
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                        "-af", af, "-f", "s16le", "-ar", str(SR), "-ac", "1", "-"], input=pcm, capture_output=True)
    if r.returncode != 0 or not r.stdout:
        return None
    return r.stdout


def nhan_manh(pcm, words):
    """Áp nhấn mạnh cho các cụm từ có cờ "n": ngắt trước cụm, cụm chậm/cao/to hơn. Dời mốc từ theo."""
    i, out, t_shift, cur = 0, bytearray(), 0.0, 0
    nw = len(words); res = [dict(w) for w in words]
    while i < nw:
        if not words[i]["n"]:
            i += 1; continue
        j = i
        while j + 1 < nw and words[j + 1]["n"]:
            j += 1
        a = max(0.0, words[i]["s"] - 0.015)
        b = words[j + 1]["s"] - 0.015 if j + 1 < nw else secs(pcm)
        ia, ib = int(a * SR) * 2, int(b * SR) * 2
        seg = bien_doi(pcm[ia:ib], NHAN["cham"], NHAN["cao"], NHAN["to"]) if ib > ia + 200 else None
        if seg is None:
            i = j + 1; continue
        out += pcm[cur:ia]
        pause = NHAN["truoc"] if i > 0 else 0.0
        out += silence(pause) + fade(seg)
        k = secs(seg) / max(1e-6, b - a)
        for t in range(i, j + 1):  # từ trong cụm: dời + giãn
            res[t]["s"] = a + t_shift + pause + (words[t]["s"] - a) * k
            res[t]["e"] = a + t_shift + pause + (words[t]["e"] - a) * k
        t_shift += pause + secs(seg) - (b - a)
        for t in range(j + 1, nw):  # các từ sau: dời
            res[t]["s"] = words[t]["s"] + t_shift; res[t]["e"] = words[t]["e"] + t_shift
        cur = ib; i = j + 1
    out += pcm[cur:]
    return bytes(out), res


def load_voice(se, a, work, audio_dir):
    """Trả về (pcm, words) cho một câu; words tính từ đầu pcm, mỗi từ có cờ "n" (nhấn mạnh)."""
    text = speak_text(se["text"])
    if a.engine == "edge":
        _, _, f, wj, _, _, _ = edge_job(se, work, a.voice, a.rate, a.cam_xuc)
        words = json.load(open(wj, encoding="utf-8")); pcm = to_pcm(f)
        if words:
            pcm = trim_tail(pcm, keep_until=words[-1]["e"])
            words = gan_chu(words, se["text"])
            if a.cam_xuc and any(w["n"] for w in words):
                pcm, words = nhan_manh(pcm, words)
            if not a.cam_xuc:
                for w in words:
                    w["n"] = False
            return pcm, words
    else:
        f = find_recorded(se["id"], audio_dir) if a.engine == "files" else make_dummy(text, work, se["id"])
        pcm = trim_silence(to_pcm(f))
    return pcm, even_words(hien_thi(se["text"]), secs(pcm))


# ---------------------------------------------------------------- phụ đề
def chunk_words(words, max_words=6, max_chars=26):
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        n = sum(len(x["w"]) + 1 for x in cur)
        if len(cur) >= max_words or n >= max_chars or (re.search(r"[.,!?:;]$", w["w"]) and len(cur) >= 3):
            chunks.append(cur); cur = []
    if cur:
        if chunks and len(cur) <= 2:
            chunks[-1] += cur
        else:
            chunks.append(cur)
    return chunks


def make_ass(events, path, font, size, margin_v, w, h):
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{font},{size},&H00FFFFFF,&H00FFFFFF,&H001B1B1B,&H64000000,-1,0,0,0,100,100,0,0,1,6,2,2,80,80,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    events = sorted(events, key=lambda c: c[0]["s"])
    for ci, ch in enumerate(events):
        nxt = events[ci + 1][0]["s"] if ci + 1 < len(events) else None
        for i, w in enumerate(ch):
            s = w["s"]; e = ch[i + 1]["s"] if i + 1 < len(ch) else w["e"] + 0.15
            if nxt is not None:
                e = min(e, nxt)  # câu sau bắt đầu thì dòng trước tắt ngay, không chồng dòng
            if e - s < 0.02:
                continue
            parts = []
            for j, x in enumerate(ch):
                t = x["w"].replace("{", "(").replace("}", ")").replace("\\", "/")
                if x.get("n"):  # từ nhấn mạnh: chữ to hơn
                    t = "{\\fscx114\\fscy114}" + t + "{\\fscx100\\fscy100}"
                parts.append("{\\c&H3FD2FF&}" + t + "{\\c&HFFFFFF&}" if j == i else t)
            lines.append(f"Dialogue: 0,{ass_time(s)},{ass_time(e)},Cap,,0,0,0,,{' '.join(parts)}")
    with open(path, "w", encoding="utf-8-sig") as f:
        f.write(head + "\n".join(lines) + "\n")


# ---------------------------------------------------------------- hiệu ứng âm thanh (gói bản 3)
def read_wav(path):
    """Đọc file wav thành mẫu 16-bit mono SR (không cần numpy)."""
    try:
        with wave.open(path, "rb") as w:
            if (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, SR):
                a = array.array("h"); a.frombytes(w.readframes(w.getnframes())); return a
    except (wave.Error, EOFError):
        pass
    a = array.array("h"); a.frombytes(to_pcm(path)); return a


def map_time(t, segs):
    """Thời điểm trên video nháp -> thời điểm trên video sau khi khớp giọng."""
    for a, D, m, start in reversed(segs):
        if t >= a - 1e-6:
            return start + min(t - a, D) * m
    return t


def build_sfx(events, segs, total, path, drawing_sfx=False):
    """Trộn các mốc SFX (kich_ban.json "sfx") thành một rãnh âm thanh. Trả về False nếu không có gì để trộn."""
    n = int(total * SR) + 1; acc = array.array("i", bytes(4 * n)); cache = {}; missing = set(); used = 0
    for ev in events:
        name = str(ev.get("loai", ""))
        # Mặc định tắt tiếng bút vẽ, kể cả khi ghép lại gói cũ (04/11/2026).
        if name == "but_ve" and not drawing_sfx:
            continue
        f = os.path.join(SFX_DIR, name + ".wav")
        if name not in cache:
            cache[name] = read_wav(f) if os.path.exists(f) else None
        s = cache[name]
        if s is None or not len(s):
            missing.add(name); continue
        i0 = int(map_time(float(ev["t"]), segs) * SR); g = float(ev.get("vol", 0.5))
        L = int(float(ev["dur"]) * SR) if ev.get("dur") else len(s)
        L = min(L, n - i0); ls = len(s); fd = int(0.03 * SR) if ev.get("dur") else 0
        if L <= 0 or i0 < 0:
            continue
        used += 1
        for i in range(L):
            k = g
            if fd:
                if i < fd:
                    k = g * i / fd
                elif i > L - fd:
                    k = g * (L - i) / fd
            acc[i0 + i] += int(s[i % ls] * k)
    if missing:
        print(f"  (Thiếu file SFX: {', '.join(sorted(missing))} trong {SFX_DIR}, bỏ qua)")
    if not used:
        return False
    out = array.array("h", (max(-32767, min(32767, v)) for v in acc))
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(out.tobytes())
    return True


# ---------------------------------------------------------------- hình
def make_clip(src, src_sig, work, ui, u, fps):
    """Cắt + co giãn đoạn hình [a, c] cho dài đúng T giây. Có cache theo tham số."""
    D = max(0.2, u["c"] - u["a"]); T = u["T"]
    m = min(T / D, u["slow_max"]) if T >= D else max(T / D, 1 / MAX_SPEEDUP)
    hold = max(0.0, T - D * m); clip_len = D * m + hold
    clip = os.path.join(work, f"d{ui:03d}_{short_hash(src_sig, u['a'], D, round(m, 4), round(hold, 3), fps)}.mp4")
    if not os.path.exists(clip):
        vf = (f"setpts=(PTS-STARTPTS)*{m:.4f},fps={fps},"
              f"tpad=stop_mode=clone:stop_duration={hold + 0.2:.3f},trim=duration={clip_len:.3f},setpts=PTS-STARTPTS")
        tmp = clip[:-4] + ".part.mp4"
        # đoạn trung gian (còn nén lại lần cuối): ultrafast + crf thấp = nhanh hơn ~20%, ít mất nét hơn
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{u['a']:.3f}", "-t", f"{D:.3f}", "-i", src, "-vf", vf, "-an",
             "-c:v", "libx264", "-preset", "ultrafast", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(fps), tmp])
        os.replace(tmp, clip)
    return clip, duration(clip), D


def open_result(out):
    if sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", os.path.normpath(out)])


# ---------------------------------------------------------------- chính
def main():
    ap = argparse.ArgumentParser(description="Ghép giọng đọc vào video vẽ tay")
    ap.add_argument("pkg", nargs="?", help="thư mục gói video (có kich_ban.json)")
    ap.add_argument("--engine", choices=["edge", "files", "dummy"], default="edge",
                    help="edge = giọng Edge-TTS (mặc định), files = file tự thu, dummy = âm thử")
    ap.add_argument("--voice", help="vd vi-VN-HoaiMyNeural (nữ), vi-VN-NamMinhNeural (nam), en-US-AndrewNeural (Anh)")
    ap.add_argument("--rate", help="tốc độ đọc, vd +0%%, +15%%, -5%%")
    ap.add_argument("--audio-dir", help="thư mục file tự thu (mặc định: thư mục 'giong' trong gói)")
    ap.add_argument("--no-subs", action="store_true", help="không chèn phụ đề")
    # 05/11/2026: mặc định TẮT hết hiệu ứng âm thanh (ting/bụp/lật giấy...), chỉ còn giọng đọc.
    ap.add_argument("--sfx", action="store_true", help="bật lại hiệu ứng âm thanh (mặc định tắt)")
    ap.add_argument("--no-sfx", action="store_true", help="(giữ cho tương thích, giờ đã tắt sẵn)")
    ap.add_argument("--sfx-vol", type=float, default=1.0, help="(gói bản 3) âm lượng hiệu ứng, vd 0.5")
    ap.add_argument("--font", default="Arial")
    ap.add_argument("--font-size", type=int, default=64)
    ap.add_argument("--music", help="file nhạc nền (tùy chọn)")
    ap.add_argument("--music-vol", type=float, default=0.10)
    ap.add_argument("--no-music", action="store_true", help="bỏ nhạc nền đi kèm gói")
    ap.add_argument("-o", "--out", default="video_hoan_chinh.mp4")
    ap.add_argument("--no-open", action="store_true", help="không tự mở thư mục khi xong")
    ap.add_argument("--cam-xuc", action="store_true",
                    help="(thử nghiệm, mặc định tắt) nhấn mạnh *từ* và sắc thái câu (giong)")
    ap.add_argument("--khong-cam-xuc", action="store_true", help="đọc đều (mặc định)")
    a = ap.parse_args()
    if not a.pkg:
        a.pkg = input("Kéo thả thư mục gói video vào đây rồi bấm Enter: ")

    t_start = time.time()
    need_ffmpeg()
    pkg = find_pkg(a.pkg)
    meta = load_script(pkg)
    src = os.path.join(pkg, meta.get("video", "video_khong_tieng.mp4"))
    if not os.path.exists(src):
        raise Loi(f"Không thấy video {src}")
    src_sig = f"{os.path.getsize(src)}-{int(os.path.getmtime(src))}"
    music = os.path.abspath(a.music.strip('"')) if a.music else None
    if not music and meta.get("music") and not a.no_music:   # gói truyện: nhạc nền đi kèm gói
        mp = meta["music"] if os.path.isabs(meta["music"]) else os.path.join(pkg, meta["music"])
        music = mp if os.path.exists(mp) else None
        if music and a.music_vol == 0.10 and meta.get("music_vol"):
            a.music_vol = float(meta["music_vol"])
    if music and not os.path.exists(music):
        raise Loi(f"Không thấy file nhạc {music}")
    work = os.path.join(pkg, "_tam"); os.makedirs(work, exist_ok=True)
    fps = meta.get("fps", 30)
    W, H = meta.get("width", 1080), meta.get("height", 1920)
    global CUR_LANG
    CUR_LANG = meta.get("language", "vi") if meta.get("language") in LANGS else "vi"
    a.voice = a.voice or meta.get("voice") or LANGS[CUR_LANG]["voice"]
    a.rate = norm_rate(a.rate or meta.get("rate") or LANGS[CUR_LANG]["rate"])
    # mặc định đọc đều như cũ (người dùng không thích bản nhấn nhá, 01/11/2026); bật bằng --cam-xuc hoặc "cam_xuc": true
    a.cam_xuc = (a.cam_xuc or meta.get("cam_xuc", False)) and not a.khong_cam_xuc and a.engine == "edge"
    sents = [se for sc in meta["scenes"] for se in sc["sentences"]]
    sentence_sync = all("v_start" in se and "v_end" in se for se in sents)

    print(f"Gói:   {pkg}")
    if a.engine == "edge":
        print(f"Giọng: {a.voice}  tốc độ {a.rate}  {'truyền cảm (nhấn *từ*, sắc thái câu)' if a.cam_xuc else 'đọc đều'}")
    else:
        print(f"Giọng: {'file tự thu' if a.engine == 'files' else 'âm thử (dummy)'}")
    ver = meta.get("version", 1)
    print(f"Khớp:  {'từng câu' if sentence_sync else 'từng cảnh'}, {len(meta['scenes'])} cảnh, {len(sents)} câu"
          f"  (gói bản {ver}{', hình đã vẽ theo giọng thật' if meta.get('timing') == 'exact' else ''})\n")

    # 1) giọng
    audio_dir = a.audio_dir or os.path.join(pkg, "giong")
    if a.engine == "edge":
        if a.cam_xuc:
            tu_dong_giong(sents)
        edge_all(sents, work, a.voice, a.rate, a.cam_xuc)
    elif a.engine == "files":
        missing = [se["id"] for se in sents if not find_recorded(se["id"], audio_dir)]
        if missing:
            raise Loi(f"Thiếu file giọng trong {audio_dir} cho {len(missing)} câu: {', '.join(missing[:10])}{' ...' if len(missing) > 10 else ''}\n"
                      f"(đặt tên theo mã câu, vd {missing[0]}.wav)")

    # 2) chia đoạn khớp: theo từng câu (gói mới) hoặc theo từng cảnh (gói cũ), ráp giọng mỗi đoạn
    units = []
    for sc in meta["scenes"]:
        ss = sc["sentences"]
        if sentence_sync:
            for k, se in enumerate(ss):
                units.append({"scene": sc["id"], "a": se["v_start"], "c": se["v_end"], "sents": [se],
                              "lead": LEAD if k == 0 else 0.0, "tail": (TAIL if k == len(ss) - 1 else (
                                  GAP_HOI if a.cam_xuc and hien_thi(se["text"]).endswith("?") else GAP_SENT))
                              + float(se.get("nghi", 0) or 0),   # gói truyện: nghỉ thêm sau câu
                              "slow_max": MAX_SLOWDOWN})
        else:
            units.append({"scene": sc["id"], "a": sc["start"], "c": max(sc.get("draw_end", sc["end"]), sc["start"] + 0.5),
                          "sents": ss, "lead": LEAD, "tail": TAIL, "slow_max": 1.0})
    for u in units:
        pcm_u = bytearray(silence(u["lead"])); u["words"] = []
        for k, se in enumerate(u["sents"]):
            pcm, words = load_voice(se, a, work, audio_dir)
            base = secs(pcm_u)
            u["words"].append([{**w, "s": base + w["s"], "e": base + w["e"]} for w in words])
            pcm_u += pcm
            if k < len(u["sents"]) - 1:
                pcm_u += silence(GAP_SENT)
        pcm_u += silence(u["tail"])
        u["pcm"], u["T"] = pcm_u, secs(pcm_u)

    # 3) hình: co giãn từng đoạn song song
    done = 0
    progress("Khớp hình", 0, len(units))
    with ThreadPoolExecutor(ENC_WORKERS) as ex:
        futs = [ex.submit(make_clip, src, src_sig, work, ui, u, fps) for ui, u in enumerate(units)]
        results = []
        for f in futs:
            results.append(f.result())
            done += 1
            progress("Khớp hình", done, len(units))
    keep = {os.path.basename(r[0]) for r in results}
    for fn in os.listdir(work):  # dọn đoạn hình cũ không còn dùng
        if re.fullmatch(r"d\d{3}(_\w+)?(\.part)?\.mp4", fn) and fn not in keep:
            os.remove(os.path.join(work, fn))

    audio = bytearray(); cap_events = []; t_out = 0.0; report = {}; segs = []
    for u, (clip, real, D) in zip(units, results):
        T_ = u["T"]; m_ = min(T_ / D, u["slow_max"]) if T_ >= D else max(T_ / D, 1 / MAX_SPEEDUP)
        segs.append((u["a"], D, m_, t_out))
        pcm_u = u["pcm"] + silence(real - u["T"])
        audio += pcm_u[: int(round(real * SR)) * 2]
        for sent in u["words"]:
            for ch in chunk_words(sent):
                cap_events.append([{**w, "s": w["s"] + t_out, "e": w["e"] + t_out} for w in ch])
        r = report.setdefault(u["scene"], [0.0, 0.0, 0]); r[0] += D; r[1] += real; r[2] += len(u["sents"])
        t_out += real

    # 4) ghép
    print("  Xuất video... (có thể mất 1-2 phút)")
    with wave.open(os.path.join(work, "giong.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(bytes(audio))
    with open(os.path.join(work, "ds.txt"), "w", encoding="utf-8") as f:
        f.write("".join(f"file '{os.path.basename(r[0])}'\n" for r in results))
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", "ds.txt", "-c", "copy", "hinh.mp4"], cwd=work)

    cmd = ["ffmpeg", "-y", "-v", "error", "-i", "hinh.mp4", "-i", "giong.wav"]
    mix, pre, nin = ["[1:a]"], "", 2
    if meta.get("sfx") and a.sfx and not a.no_sfx and build_sfx(meta["sfx"], segs, t_out, os.path.join(work, "sfx.wav"),
                                                   drawing_sfx=meta.get("drawing_sfx", False)):
        cmd += ["-i", "sfx.wav"]; pre += f"[{nin}:a]volume={a.sfx_vol}[s];"; mix.append("[s]"); nin += 1
    if music:
        cmd += ["-stream_loop", "-1", "-i", music]
        pre += f"[{nin}:a]volume={a.music_vol},afade=t=out:st={max(0, t_out - 1.5):.2f}:d=1.5[m];"; mix.append("[m]")
    if len(mix) == 1:
        afilt = "[1:a]loudnorm=I=-14:TP=-1.5:LRA=11[a]"
    else:
        afilt = pre + "".join(mix) + f"amix=inputs={len(mix)}:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]"
    if not a.no_subs:
        margin = int(meta.get("sub_margin") or H * 0.19)  # bản 3: phụ đề nằm trên vùng 380px TikTok che
        fsize = a.font_size if a.font_size != 64 else int(meta.get("sub_size") or 64)
        make_ass(cap_events, os.path.join(work, "phude.ass"), a.font, fsize, margin, W, H)
        afilt = "[0:v]subtitles=phude.ass[v];" + afilt
        vmap = "[v]"
    else:
        vmap = "0:v"
    out = a.out if os.path.isabs(a.out) else os.path.join(pkg, a.out)
    tmp_out = os.path.join(work, "xuat_tam.mp4")
    cmd += ["-filter_complex", afilt, "-map", vmap, "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
            "-movflags", "+faststart", "-t", f"{t_out:.3f}", tmp_out]
    run(cmd, cwd=work)
    try:
        os.replace(tmp_out, out)
    except PermissionError:
        raise Loi(f"Không ghi đè được {out}. Hãy tắt trình phát video đang mở file này rồi chạy lại.\n"
                  f"(Bản vừa xuất vẫn nằm ở {tmp_out})")

    print("\n  Cảnh | câu | hình nháp -> sau khớp giọng")
    for sid, (d0, d1, n) in report.items():
        print(f"  {sid:>5} | {n:>3} | {d0:6.1f}s -> {d1:6.1f}s")
    print(f"\nXONG: {out}\nĐộ dài {t_out:.1f} giây, làm trong {time.time() - t_start:.0f} giây.")
    if not a.no_open:
        open_result(out)


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    try:
        main()
    except Loi as e:
        print(f"\n[LỖI] {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nĐã dừng. Phần đã làm được giữ trong _tam, chạy lại sẽ làm tiếp.")
        sys.exit(130)
