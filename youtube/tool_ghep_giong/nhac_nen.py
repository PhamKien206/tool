#!/usr/bin/env python3
"""
NHẠC NỀN TỰ TỔNG HỢP cho video truyện (không lấy từ nguồn nào, không vướng bản quyền)
====================================================================================
Piano + pad + bass dựng bằng toán học (numpy), vang (reverb) cuộn vòng nên vòng lặp nối liền không giật.

    python nhac_nen.py                 tạo lại tất cả vào tool_ghep_giong/nhac/
    python nhac_nen.py buon            tạo một loại

Loại (trường "music" trong truyen.json): lang_man, buon, vui, hoi_hop, binh_yen, bi_an.
Muốn dùng nhạc riêng: ghi đường dẫn file .mp3/.wav vào "music" (nhớ dùng nhạc bạn có quyền dùng).
"""
import os, sys, wave

import numpy as np

SR = 32000
DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "nhac")
NOTE = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8,
        "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def chord(name, octave=4):
    """'Am' -> các nốt midi (gốc, ba, năm, [bảy])."""
    root = name[:2] if len(name) > 1 and name[1] in "#b" else name[:1]
    q = name[len(root):]
    r = 12 * (octave + 1) + NOTE[root]
    if q.startswith("m") and not q.startswith("maj"):
        iv = [0, 3, 7]
    else:
        iv = [0, 4, 7]
    if "7" in q:
        iv.append(11 if "maj" in q else 10)
    if "sus" in q:
        iv = [0, 5, 7]
    return [r + i for i in iv]


MOODS = {
    #           nhịp/phút, vòng hợp âm (mỗi hợp âm 1 ô nhịp), kiểu rải, độ sáng
    "lang_man": (70, ["C", "G", "Am", "F", "C", "G", "F", "Gsus"], "rai", 1.0),
    "buon": (62, ["Am", "F", "C", "G", "Am", "F", "Dm", "E"], "thua", 0.8),
    "vui": (100, ["G", "D", "Em", "C", "G", "D", "C", "D"], "nay", 1.2),
    "hoi_hop": (84, ["Dm", "Dm", "Bb", "A", "Dm", "Gm", "Bb", "A"], "dap", 0.7),
    "binh_yen": (58, ["Fmaj7", "C", "Dm7", "Bb", "Fmaj7", "C", "Bb", "C"], "thua", 0.9),
    "bi_an": (66, ["Em", "C", "Em", "B", "Em", "Am", "C", "B"], "thua", 0.6),
}
ALIAS = {"romantic": "lang_man", "love": "lang_man", "tinh_cam": "lang_man", "sad": "buon", "happy": "vui",
         "tense": "hoi_hop", "kich_tinh": "hoi_hop", "calm": "binh_yen", "nhe_nhang": "binh_yen",
         "mystery": "bi_an", "kinh_di": "bi_an", "ma": "bi_an"}


def piano(f, dur, vel=0.5, bright=1.0):
    n = int(dur * SR); t = np.arange(n) / SR
    tau = 0.9 + 1.8 * (220 / max(f, 60)) ** 0.5
    out = np.zeros(n)
    for k, a in enumerate([1.0, 0.45, 0.22, 0.12, 0.07, 0.04], 1):
        fk = f * k * (1 + 0.0004 * k * k)
        if fk > SR / 2.2:
            break
        out += a * (bright ** (k - 1)) * np.sin(2 * np.pi * fk * t) * np.exp(-t * k * 0.6 / tau)
    env = np.minimum(1, t / 0.006) * np.exp(-t / tau)
    rel = np.clip((dur - t) / 0.25, 0, 1)
    return out * env * rel * vel


def pad(freqs, dur, vol=0.1):
    n = int(dur * SR); t = np.arange(n) / SR
    out = np.zeros(n)
    for f in freqs:
        for det in (-0.12, 0, 0.12):
            ff = f * 2 ** (det / 12)
            out += np.sin(2 * np.pi * ff * t) + 0.25 * np.sin(2 * np.pi * 2 * ff * t)
    env = np.minimum(1, t / (dur * 0.35)) * np.minimum(1, (dur - t) / (dur * 0.35))
    return out * env * vol / (3 * len(freqs))


def tao(mood, bars=16, seed=5):
    bpm, prog, style, bright = MOODS[mood]
    beat = 60 / bpm; bar = 4 * beat
    total = bars * bar; N = int(round(total * SR))
    mix = np.zeros(N); rng = np.random.default_rng(seed)

    def add(sig, t0):
        i = int(round(t0 * SR)) % N
        j = i + len(sig)
        if j <= N:
            mix[i:j] += sig
        else:   # cuộn vòng: phần thừa đè lên đầu (vòng lặp liền)
            mix[i:] += sig[:N - i]; mix[:j - N] += sig[N - i:]

    for b in range(bars):
        ch = prog[b % len(prog)]
        notes = chord(ch, 4); t0 = b * bar
        add(pad([hz(m) for m in chord(ch, 3)], bar * 1.15, 0.09), t0 - bar * 0.05)
        add(piano(hz(notes[0] - 24), bar * 1.1, 0.32, 0.6), t0)       # bass
        second = b % 2 == 1
        if style == "rai":
            pat = [0, 1, 2, 1, 3 if len(notes) > 3 else 2, 1, 2, 1]
            ext = notes + [notes[0] + 12]
            for i, k in enumerate(pat):
                m = ext[min(k + (1 if second and i in (4,) else 0), len(ext) - 1)]
                add(piano(hz(m), beat * 1.6, 0.26 + 0.05 * (i == 0), bright), t0 + i * beat / 2)
            if b % 4 == 3:
                add(piano(hz(notes[-1] + 12), beat * 2.5, 0.18, bright), t0 + 3 * beat)
        elif style == "thua":
            for i in (0, 1.5, 2.5):
                m = notes[int(rng.integers(0, len(notes)))] + (12 if rng.random() < 0.4 else 0)
                add(piano(hz(m), beat * 2.2, 0.22, bright), t0 + i * beat)
        elif style == "nay":
            for i in range(8):
                m = notes[(i * 2) % len(notes)] + (12 if i % 4 == 3 else 0)
                add(piano(hz(m), beat * 0.7, 0.24 if i % 2 == 0 else 0.17, bright), t0 + i * beat / 2)
        elif style == "dap":
            for i in range(8):
                add(piano(hz(notes[0] - 12), beat * 0.5, 0.25 if i % 2 == 0 else 0.15, 0.5), t0 + i * beat / 2)
            add(piano(hz(notes[2] + 12), beat * 1.5, 0.15, bright), t0 + 2 * beat)
    # vang cuộn vòng (FFT tròn): vòng lặp không bị đứt đuôi vang
    L = int(2.4 * SR); tt = np.arange(L) / SR
    ir = rng.standard_normal(L) * np.exp(-tt / 0.75)
    ir = np.convolve(ir, np.ones(6) / 6, "same"); ir[0] = 0
    irp = np.zeros(N); irp[:min(L, N)] = ir[:min(L, N)]
    wet = np.real(np.fft.ifft(np.fft.fft(mix) * np.fft.fft(irp)))
    wet *= np.std(mix) / (np.std(wet) + 1e-9)
    out = mix * 0.75 + wet * 0.45
    out = np.tanh(out / (np.max(np.abs(out)) + 1e-9) * 1.2) * 0.7
    return out


def ghi(path, x):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def lay_nhac(mood):
    """Trả về đường dẫn file nhạc cho tâm trạng (tạo lần đầu, lần sau dùng lại)."""
    mood = ALIAS.get(mood, mood)
    if mood not in MOODS:
        print(f"  [!] Không có nhạc '{mood}', dùng lang_man. Có: {', '.join(MOODS)}")
        mood = "lang_man"
    p = os.path.join(DIR, f"{mood}.wav")
    if not os.path.exists(p):
        ghi(p, tao(mood, bars=32 if MOODS[mood][0] >= 80 else 16))
    return p


if __name__ == "__main__":
    for m in (sys.argv[1:] or list(MOODS)):
        p = os.path.join(DIR, f"{m}.wav")
        if os.path.exists(p):
            os.remove(p)
        print(lay_nhac(m))
