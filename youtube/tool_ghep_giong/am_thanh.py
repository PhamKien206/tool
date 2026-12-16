#!/usr/bin/env python3
"""
TẠO HIỆU ỨNG ÂM THANH (SFX) TỰ TỔNG HỢP, KHÔNG BẢN QUYỀN
=======================================================
Mọi âm thanh trong thư mục sfx/ được tạo bằng toán học (numpy, hạt giống cố định), không lấy từ nguồn nào,
nên dùng thương mại thoải mái. Chạy lại để tạo lại:
    python am_thanh.py            (ghi tool_ghep_giong/sfx/*.wav, 44100 Hz mono 16-bit)

ghep_giong.py chỉ đọc file .wav (không cần numpy), nên trên Windows không phải cài thêm gì.
"""
import os
import sys
import wave

import numpy as np

SR = 44100
SFX_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sfx")
LOAI = {
    "but_ve": "tiếng bút sột soạt (lặp theo thời gian tay đang vẽ)",
    "bup": "bụp nhẹ khi hình bật ra",
    "vut": "vút khi chuyển cảnh",
    "lat_giay": "tiếng lật trang giấy",
    "ting": "ting khi nhấn mạnh từ khóa",
    "xoa": "tiếng giẻ xóa bảng",
    "vo_giay": "tiếng vo tròn tờ giấy",
}


def _t(d):
    return np.arange(int(SR * d)) / SR


def _bandpass(x, lo, hi):
    """Lọc dải tần bằng FFT (đủ dùng cho âm ngắn)."""
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    m = np.clip((f - lo * 0.7) / (lo * 0.3 + 1e-9), 0, 1) * np.clip((hi * 1.3 - f) / (hi * 0.3), 0, 1)
    return np.fft.irfft(X * m, len(x))


def _env(n, a=0.005, r=0.1):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / max(r, 1e-4))


def _norm(x, peak=0.8):
    return x / (np.abs(x).max() + 1e-9) * peak


def but_ve(g):
    d = 1.6; n = int(SR * d); x = _bandpass(g.normal(0, 1, n), 1800, 7000)
    # nét bút: các nhịp ma sát 7–11 lần/giây, lúc mạnh lúc nhẹ
    t = _t(d); am = 0.55 + 0.45 * np.abs(np.sin(2 * np.pi * (4.5 * t + 0.6 * np.sin(2 * np.pi * 0.7 * t))))
    grain = np.repeat(g.uniform(0.6, 1.0, n // 400 + 1), 400)[:n]
    return _norm(x * am * grain, 0.5)


def bup(g):
    d = 0.16; t = _t(d); f = 420 * np.exp(-t * 18) + 110
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(t), 0.002, 0.045)
    x += _bandpass(g.normal(0, 1, len(t)), 800, 3000) * _env(len(t), 0.001, 0.008) * 0.3
    return _norm(x, 0.8)


def vut(g):
    d = 0.5; n = int(SR * d); t = _t(d); out = np.zeros(n); x = g.normal(0, 1, n)
    for k in range(10):  # quét dải tần từ thấp lên cao rồi xuống
        a, b = int(n * k / 10), int(n * (k + 1) / 10); c = 500 + 2600 * np.sin(np.pi * (k + 0.5) / 10)
        out[a:b] = _bandpass(x, c * 0.6, c * 1.6)[a:b]
    env = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 1.6
    return _norm(out * env, 0.6)


def lat_giay(g):
    d = 0.55; n = int(SR * d); x = _bandpass(g.normal(0, 1, n), 1200, 9000); t = _t(d)
    env = np.exp(-((t - 0.16) / 0.09) ** 2) + 0.6 * np.exp(-((t - 0.36) / 0.05) ** 2)
    crack = (g.random(n) > 0.9965) * g.uniform(-1, 1, n)
    crack = np.convolve(crack, np.exp(-np.arange(80) / 12), "same")
    return _norm(x * env * 0.8 + crack * env * 2.5, 0.65)


def ting(g):
    d = 1.0; t = _t(d); x = np.zeros_like(t)
    for f, a, r in ((1760, 1.0, 0.35), (2637, 0.5, 0.22), (3520, 0.3, 0.15), (5274, 0.15, 0.08)):
        x += a * np.sin(2 * np.pi * f * t) * np.exp(-t / r)
    return _norm(x * np.minimum(1, t / 0.002), 0.6)


def xoa(g):
    d = 0.7; n = int(SR * d); t = _t(d); x = _bandpass(g.normal(0, 1, n), 300, 2500)
    am = 0.35 + 0.65 * np.abs(np.sin(2 * np.pi * 4.2 * t)); env = np.sin(np.pi * t / d) ** 0.8
    return _norm(x * am * env, 0.55)


def vo_giay(g):
    d = 0.75; n = int(SR * d); t = _t(d)
    imp = (g.random(n) > 0.993 - 0.004 * np.sin(np.pi * t / d)) * g.uniform(-1, 1, n)
    x = np.convolve(imp, np.exp(-np.arange(300) / 40), "same")
    x = _bandpass(x + 0.08 * g.normal(0, 1, n), 700, 8000) * np.sin(np.pi * t / d) ** 0.5
    return _norm(x, 0.65)


GEN = {"but_ve": but_ve, "bup": bup, "vut": vut, "lat_giay": lat_giay, "ting": ting, "xoa": xoa, "vo_giay": vo_giay}


def write_wav(path, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm)


def tao_tat_ca(force=False):
    os.makedirs(SFX_DIR, exist_ok=True)
    for i, (name, fn) in enumerate(GEN.items()):
        p = os.path.join(SFX_DIR, name + ".wav")
        if force or not os.path.exists(p):
            x = fn(np.random.default_rng(100 + i))
            fade = min(len(x) // 4, int(SR * 0.004))
            x[-fade:] *= np.linspace(1, 0, fade)
            write_wav(p, x)
    return SFX_DIR


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    d = tao_tat_ca(force="--giu" not in sys.argv)
    for k, v in LOAI.items():
        print(f"  {k + '.wav':<14} {v}")
    print(f"Đã tạo SFX trong {d}")
