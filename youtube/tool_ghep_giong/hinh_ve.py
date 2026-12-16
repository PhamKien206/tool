"""
THƯ VIỆN HÌNH VẼ SẴN (icon) cho ve_video.py
===========================================
Mỗi icon là một hàm m -> list phần tử (cùng định dạng ve.json), tọa độ trong ô -50..50 (y hướng xuống).
m = màu người dùng ghi trong "color" của icon (một số icon dùng làm màu chính), có thể None.
Thuộc tính riêng của phần tử trong icon:
    "shade": True  -> tô bóng khối (lưỡi liềm tối + gạch chéo ở phía dưới-phải), ánh sáng từ trên-trái
Phần tử được vẽ theo thứ tự (vẽ sau đè lên vẽ trước).
"""
import math

import numpy as np


def make_icons(ellipse_pts):
    def E(c, rx, ry, **k):
        return {"type": "ellipse", "c": c, "rx": rx, "ry": ry, **k}

    def C(c, r, **k):
        return {"type": "circle", "c": c, "r": r, **k}

    def L(a, b, **k):
        return {"type": "line", "from": a, "to": b, **k}

    def P(pts, **k):
        return {"type": "path", "points": [list(map(float, p)) for p in pts], **k}

    def R(x, y, wd, ht, **k):
        return {"type": "rect", "x": x, "y": y, "width": wd, "height": ht, **k}

    def A(c, r, a0, a1, **k):
        return {"type": "arc", "c": c, "r": r, "start": a0, "end": a1, **k}

    def D(pts, r=2.5, **k):
        return {"type": "dots", "points": pts, "r": r, **k}

    def shine(c, r, a0=200, a1=245, w=5):
        """vệt sáng trắng phía trên-trái"""
        return A(c, r, a0, a1, color="white", w=w)

    def polar(r, a_deg, c=(0, 0)):
        a = math.radians(a_deg)
        return [c[0] + r * math.cos(a), c[1] + r * math.sin(a)]

    # ------------------------------------------------ vũ trụ
    def sun(m):
        out = []
        for i, a in enumerate(range(0, 360, 30)):
            if i % 2 == 0:
                out.append(L(polar(31, a), polar(48, a), color="orange", w=7))
            else:
                out.append(L(polar(31, a), polar(40, a), color="yellow", w=5))
        out += [C([0, 0], 25, color="orange", fill="lightyellow", shade=True),
                C([0, 0], 17, color="yellow", w=3),
                shine([0, 0], 19, 195, 250)]
        if m == "face":
            out += [D([[-8, -4], [8, -4]], 2.6, color="black"), A([0, 2], 9, 25, 155, color="black", w=3)]
        return out

    def moon(m):
        o = ellipse_pts(0, 0, 40, 40, 0, -110, 110); i = ellipse_pts(-22, 0, 33, 36, 0, 70, -70)
        return [P(np.vstack([o, i]).tolist(), closed=True, color="navy", fill="lightyellow", shade=True),
                C([26, -14], 5, color="orange", w=3), C([30, 10], 4, color="orange", w=3),
                C([18, 26], 3, color="orange", w=3)]

    def star(m):
        return [{"type": "star", "c": [0, 0], "r": 46, "color": "orange", "fill": "lightyellow", "shade": True},
                {"type": "star", "c": [0, 0], "r": 28, "color": "yellow", "w": 3},
                L([-34, -40], [-26, -32], color="yellow", w=4), L([36, -38], [28, -30], color="yellow", w=4)]

    def planet(m):
        return [A([0, 0], 50, 180, 360, ry=14, rot=-15, color="brown", w=6),
                C([0, 0], 29, color=m or "orange", fill="lightorange", shade=True),
                P([[-27, -10], [-10, -13], [10, -9], [27, -12]], smooth=True, color="brown", w=3),
                P([[-28, 6], [-8, 3], [12, 7], [28, 4]], smooth=True, color="brown", w=3),
                shine([0, 0], 22, 200, 240),
                A([0, 0], 50, 0, 180, ry=14, rot=-15, color="brown", w=6)]

    def venus(m):
        return [C([0, 0], 46, color=m or "orange", fill="lightyellow", shade=True),
                P([[-40, -20], [-15, -26], [10, -18], [38, -24]], smooth=True, color="orange", w=4),
                P([[-45, 0], [-18, -6], [8, 2], [45, -4]], smooth=True, color="lightorange", w=6),
                P([[-38, 20], [-12, 14], [14, 22], [38, 16]], smooth=True, color="orange", w=4),
                P([[-22, 36], [0, 31], [22, 36]], smooth=True, color="lightorange", w=4),
                shine([0, 0], 36, 200, 240)]

    def earth(m):
        land = dict(smooth=True, closed=True, color="green", fill="lightgreen", w=4)
        return [C([0, 0], 48, color="lightblue", w=4),
                C([0, 0], 42, color="blue", fill="lightblue", shade=True),
                P([[-34, -18], [-22, -30], [-6, -30], [0, -20], [-8, -10], [-18, -4], [-22, 8], [-32, 4]], **land),
                P([[6, -6], [20, -14], [34, -8], [36, 8], [26, 24], [14, 30], [8, 18]], **land),
                P([[-14, 22], [-4, 18], [0, 28], [-10, 34]], **land),
                P(np.vstack([ellipse_pts(0, 0, 41, 41, 0, -116, -64), [[10, -35], [0, -33], [-10, -35]]]).tolist(),
                  closed=True, color="lightblue", fill="white", w=3),
                P([[-30, 14], [-19, 11], [-8, 15]], smooth=True, color="white", w=5),
                P([[14, -26], [26, -28]], color="white", w=5),
                shine([0, 0], 35, 200, 238)]

    def galaxy(m):
        out = [E([0, 0], 46, 30, color="lightpurple", w=3)]
        for ph, cc in ((0, "purple"), (math.pi, "purple"), (0.6, "pink"), (math.pi + 0.6, "pink")):
            t = np.linspace(0.3, 3.4, 40)
            out.append(P(np.stack([np.cos(t + ph) * t * 13, np.sin(t + ph) * t * 9], 1).tolist(), color=cc,
                          w=6 if cc == "purple" else 3))
        out += [C([0, 0], 8, color="orange", fill="lightyellow"),
                D([[-30, -14], [22, -20], [34, 8], [-18, 18], [8, 22], [-38, 6], [14, -6], [-8, -22], [40, -10],
                   [-26, 24]], 1.8, color="purple")]
        return out

    def blackhole(m):
        return [A([0, 0], 30, 195, 345, ry=27, color="orange", w=4),
                E([0, 0], 50, 15, rot=-10, color="orange", fill="lightorange"),
                E([0, 0], 38, 10, rot=-10, color="yellow", w=3),
                C([0, 0], 23, color="orange", w=4),
                C([0, 0], 19, color="black", fill="black"),
                A([0, 0], 50, 5, 175, ry=15, rot=-10, color="orange", w=7)]

    def comet(m):
        return [P([[10, -12], [-30, -42], [-46, -48]], smooth=True, color="lightblue", w=5),
                P([[14, -4], [-24, -24], [-48, -26]], smooth=True, color="blue", w=6),
                P([[12, 6], [-26, -4], [-46, 0]], smooth=True, color="lightblue", w=4),
                C([22, 4], 14, color="blue", fill="lightblue", shade=True),
                shine([22, 4], 9, 200, 250, 4),
                D([[-36, -36], [-20, -12], [-40, -12]], 2.2, color="blue")]

    def meteor(m):
        return [P([[18, -16], [-14, -40], [-44, -48]], smooth=True, color="orange", w=7),
                P([[10, 0], [-24, -16], [-48, -18]], smooth=True, color="red", w=6),
                P([[22, 12], [-6, 10], [-34, 16]], smooth=True, color="yellow", w=5),
                P([[10, 2], [22, -12], [38, -8], [44, 8], [36, 24], [18, 26], [8, 16]], smooth=True, closed=True,
                  color="brown", fill="lightbrown", shade=True),
                C([26, 2], 5, color="brown", w=3), C([34, 16], 3, color="brown", w=3), C([18, 14], 3, color="brown", w=3)]

    def satellite(m):
        out = [R(-48, -12, 30, 24, color="navy", fill="lightblue", shade=True),
               R(18, -12, 30, 24, color="navy", fill="lightblue", shade=True)]
        for x0 in (-48, 18):
            out += [L([x0 + 10, -12], [x0 + 10, 12], color="navy", w=2.5), L([x0 + 20, -12], [x0 + 20, 12], color="navy", w=2.5),
                    L([x0, 0], [x0 + 30, 0], color="navy", w=2.5)]
        out += [L([-18, 0], [-12, 0], color="gray", w=4), L([12, 0], [18, 0], color="gray", w=4),
                R(-12, -16, 24, 32, radius=3, color="black", fill="lightyellow", shade=True),
                L([0, -16], [0, -30], color="black", w=4),
                A([0, -36], 11, 20, 160, color="black", w=4),
                C([0, 0], 5, color="black", fill="red")]
        return out

    def aurora(m):
        out = []
        pal = ["red", "pink", "orange"] if m == "red" else ["green", "teal", "purple"]
        glow = ["#f6b8b0", "#f7c3dc", "#f9d2a8"] if m == "red" else ["#b9e8c8", "#b5e3e3", "#d6c8f5"]
        for i, x in enumerate((-40, -26, -12, 2, 16, 30, 42)):
            j = [0, 1, 0, 2, 0, 1, 2][i]
            top = -38 + 10 * math.sin(i * 1.3)
            pts = [[x, top], [x + 4, (top + 30) / 2], [x - 2, 30]]
            out += [P(pts, smooth=True, color=glow[j], w=14, wobble=False), P(pts, smooth=True, color=pal[j], w=6)]
        out += [P([[-48, -30], [-24, -40], [0, -28], [24, -42], [48, -30]], smooth=True, color=pal[0], w=4),
                P([[-50, 36], [-20, 32], [10, 37], [50, 33]], smooth=True, color="navy", w=5),
                D([[-36, -44], [-6, -46], [20, -47], [44, -44]], 1.8, color="yellow")]
        return out

    def voyager(m):
        return [L([-6, 14], [-50, 44], color="gray", w=3),
                L([6, 16], [36, 32], color="gray", w=4),
                R(30, 27, 16, 9, radius=3, color="black", fill="gray", w=3),
                P([[-12, 6], [12, 6], [16, 14], [12, 22], [-12, 22], [-16, 14]], closed=True, color="black",
                  fill="lightgray", shade=True, w=4),
                C([-6, 15], 4, color="orange", fill="yellow", w=2),
                E([0, -16], 36, 26, color="gray", fill="white", shade=True),
                E([0, -16], 27, 19, color="lightgray", w=3),
                L([-32, -6], [0, -16], color="gray", w=2.5), L([32, -6], [0, -16], color="gray", w=2.5),
                L([0, -42], [0, -16], color="gray", w=2.5),
                C([0, -16], 4, color="black", fill="gray", w=2)]

    def golden_record(m):
        return [C([0, 0], 46, color="orange", fill="yellow", shade=True),
                C([0, 0], 38, color="orange", w=2), C([0, 0], 31, color="orange", w=2),
                C([0, 0], 24, color="orange", w=2),
                C([0, 0], 14, color="orange", fill="lightyellow", w=3), C([0, 0], 3, color="orange", fill="orange", w=1),
                A([0, 0], 41, 200, 245, color="white", w=5)]

    # ------------------------------------------------ khoa học, phòng thí nghiệm
    def atom(m):
        out = []
        for r in (0, 60, 120):
            out.append(E([0, 0], 46, 15, rot=r, color="blue", w=4))
        for r, a in ((0, 30), (60, 200), (120, 110)):
            x, y = 46 * math.cos(math.radians(a)), 15 * math.sin(math.radians(a))
            rr = math.radians(r)
            out.append(C([x * math.cos(rr) - y * math.sin(rr), x * math.sin(rr) + y * math.cos(rr)], 4.5,
                         color="blue", fill="blue"))
        for (x, y, cc) in ((-5, -4, "red"), (5, -4, "lightblue"), (0, 5, "red"), (-6, 6, "lightblue"),
                           (6, 6, "red")):
            out.append(C([x, y], 6, color="red" if cc == "red" else "blue", fill="lightred" if cc == "red" else cc, w=3))
        return out

    def dna(m):
        y = np.linspace(-48, 48, 25)
        a = np.stack([np.sin(y / 15) * 22, y], 1); b = np.stack([-np.sin(y / 15) * 22, y], 1)
        cols = ["orange", "green", "purple", "teal"]
        out = []
        for j, i in enumerate(range(1, 25, 3)):
            mid = ((a[i] + b[i]) / 2).tolist()
            out += [L(a[i].tolist(), mid, color=cols[j % 4], w=5), L(mid, b[i].tolist(), color=cols[(j + 2) % 4], w=5)]
        return out + [P(a.tolist(), color="blue", w=7), P(b.tolist(), color="red", w=7)]

    def flask(m):
        return [P([[-10, -46], [-10, -12], [-36, 40], [36, 40], [10, -12], [10, -46]], closed=True, color="black",
                  fill="white", shade=True),
                P([[-23, 14], [-12, 10], [0, 14], [12, 10], [23, 14], [36, 40], [-36, 40]], smooth=False,
                  closed=True, color="green", fill="lightgreen", w=4),
                C([-8, 28], 4, color="green", w=3), C([10, 22], 3, color="green", w=3), C([2, 0], 3, color="green", w=3),
                C([-3, -14], 2.5, color="green", w=3),
                L([-16, -46], [16, -46], color="black", w=7),
                L([-4, -36], [-4, -16], color="white", w=4)]

    def microscope(m):
        return [R(-34, 36, 60, 10, radius=3, color="black", fill="lightgray", shade=True),
                P([[10, 36], [22, 10], [16, -8]], smooth=True, color="black", w=8),
                R(-22, 18, 30, 6, color="black", fill="lightgray"),
                P([[-14, -40], [-2, -44], [10, -4], [-2, 0]], closed=True, color="navy", fill="lightblue", shade=True),
                P([[-4, 0], [6, -2], [8, 10], [-2, 12]], closed=True, color="black", fill="gray"),
                R(-18, -50, 14, 9, radius=2, color="black", fill="lightgray"),
                C([18, -6], 6, color="black", fill="lightgray")]

    def magnet(m):
        return [P(np.vstack([[[-30, -40]], ellipse_pts(0, 0, 30, 30, 0, 180, 0), [[30, -40], [14, -40]],
                             ellipse_pts(0, 0, 14, 14, 0, 0, 180), [[-14, -40]]]).tolist(),
                  closed=True, color="red", fill="lightred", shade=True),
                R(-30, -48, 16, 10, color="black", fill="lightgray"), R(14, -48, 16, 10, color="black", fill="lightgray")]

    def molecule(m):
        pts = [[0, 0], [-30, -20], [30, -22], [-26, 28], [32, 24]]
        out = [L(pts[0], p, color="gray", w=6) for p in pts[1:]]
        out += [C(pts[0], 15, color="red", fill="lightred", shade=True), shine(pts[0], 10, 200, 250, 4)]
        for p, (cc, ff) in zip(pts[1:], [("blue", "lightblue"), ("blue", "lightblue"), ("gray", "white"),
                                         ("gray", "white")]):
            out += [C(p, 10, color=cc, fill=ff, shade=True)]
        return out

    def gear(m):
        n = 10; pts = []
        for i in range(n * 4):
            a = i / (n * 4) * 360
            r = 44 if (i % 4) in (1, 2) else 34
            pts.append(polar(r, a))
        return [P(pts, closed=True, color=m or "gray", fill="lightgray", shade=True),
                C([0, 0], 14, color=m or "gray", fill="white"), C([0, 0], 24, color=m or "gray", w=3)]

    def chart(m):
        return [L([-44, -44], [-44, 40], color="black", w=5), L([-44, 40], [46, 40], color="black", w=5),
                R(-34, 18, 14, 22, color="blue", fill="lightblue", shade=True),
                R(-14, 2, 14, 38, color="green", fill="lightgreen", shade=True),
                R(6, -14, 14, 54, color="orange", fill="lightorange", shade=True),
                R(26, -30, 14, 70, color="red", fill="lightred", shade=True),
                {"type": "arrow", "from": [-36, 4], "to": [38, -46], "bend": 8, "color": "red", "w": 5, "head": 12}]

    def bulb(m):
        out = [L(polar(38, a, (0, -12)), polar(48, a, (0, -12)), color="orange", w=4) for a in (-150, -120, -90, -60, -30)]
        out += [P(ellipse_pts(0, -12, 30, 30, 0, 130, 410).tolist(), closed=True, color="orange", fill="lightyellow", shade=True),
                P([[-8, 14], [-6, -8], [-3, -14], [0, -8], [3, -14], [6, -8], [8, 14]], color="orange", w=3),
                R(-15, 18, 30, 22, radius=4, color="gray", fill="lightgray"),
                L([-15, 25], [15, 25], color="gray", w=3), L([-15, 32], [15, 32], color="gray", w=3),
                P([[-7, 40], [0, 46], [7, 40]], color="gray", w=5),
                shine([0, -12], 22, 195, 240)]
        return out

    def thermometer(m):
        out = [R(-11, -48, 22, 72, radius=11, color="black", fill="white", shade=True),
               L([0, 22], [0, -26], w=9, color="red"),
               C([0, 32], 16, color="black", fill="red", shade=True),
               shine([0, 32], 10, 200, 250, 4)]
        out += [L([11, y], [18 if i % 2 == 0 else 15, y], color="black", w=3) for i, y in enumerate(range(-36, 20, 8))]
        return out

    def magnifier(m):
        return [L([12, 12], [44, 44], w=14, color="brown"), L([20, 20], [26, 26], w=16, color="black"),
                C([-10, -10], 30, color="black", fill="lightblue", shade=True),
                C([-10, -10], 24, color="gray", w=3),
                shine([-10, -10], 18, 195, 250)]

    def telescope(m):
        return [L([-6, 8], [-26, 46], color="brown", w=5), L([-6, 8], [14, 46], color="brown", w=5),
                L([-6, 8], [-6, 46], color="brown", w=5),
                P([[-44, 10], [30, -34], [38, -20], [-38, 22]], closed=True, color="navy", fill="lightblue", shade=True),
                P([[28, -38], [42, -46], [48, -28], [36, -20]], closed=True, color="navy", fill="navy"),
                C([-6, 8], 5, color="black", fill="gray")]

    # ------------------------------------------------ cơ thể, sự sống
    def heart(m):
        return [P([[0, 40], [-38, 4], [-40, -22], [-20, -38], [0, -22], [20, -38], [40, -22], [38, 4]],
                  smooth=True, closed=True, color="red", fill="lightred", shade=True),
                A([-20, -18], 12, 190, 260, color="white", w=6)]

    def cell(m):
        out = [P(ellipse_pts(0, 0, 47, 39).tolist(), color="green", fill="lightgreen", shade=True),
               P(ellipse_pts(0, 0, 42, 34).tolist(), color="green", w=2.5),
               C([6, -4], 15, color="purple", fill="lightpurple", shade=True),
               C([9, -6], 5, color="purple", fill="purple"),
               E([-24, 14], 9, 5, rot=20, color="orange", fill="lightorange"),
               P([[-30, 14], [-27, 11], [-24, 16], [-21, 11], [-18, 15]], color="orange", w=2.5),
               E([24, 18], 8, 4.5, rot=-30, color="orange", fill="lightorange"),
               P([[-30, -10], [-22, -18], [-12, -22]], smooth=True, color="blue", w=3),
               P([[-26, -4], [-18, -12], [-8, -16]], smooth=True, color="blue", w=3),
               D([[-6, 22], [4, 26], [30, -4], [26, -18], [-34, 2], [14, 30], [-14, -26]], 2.2, color="green")]
        return out

    def virus(m):
        out = []
        for a in range(0, 360, 40):
            out += [L(polar(24, a), polar(38, a), color="red", w=5)]
        for a in range(0, 360, 40):
            out += [C(polar(42, a), 5, color="red", fill="lightred", w=3)]
        out += [C([0, 0], 25, color="red", fill="lightred", shade=True),
                C([-8, -6], 4, color="red", w=3), C([8, 4], 5, color="red", w=3), C([-4, 12], 3, color="red", w=3),
                C([10, -12], 3, color="red", w=3)]
        return out

    def bacteria(m):
        return [P([[34, 0], [42, -8], [46, 4], [50, -4]], smooth=True, color="green", w=3),
                P([[30, 12], [38, 18], [42, 28], [48, 26]], smooth=True, color="green", w=3),
                P([[-34, -8], [-42, -18], [-48, -10]], smooth=True, color="green", w=3),
                R(-38, -18, 74, 34, radius=17, color="green", fill="lightgreen", shade=True),
                P([[-20, -2], [-8, -6], [6, 2], [20, -4]], smooth=True, color="teal", w=3),
                D([[-24, 8], [-6, 6], [12, 8], [24, 4]], 2.2, color="teal")]

    def bloodcell(m):
        out = []
        for (cx, cy, rot) in ((-14, -10, -15), (16, 14, 25)):
            out += [E([cx, cy], 30, 22, rot=rot, color="red", fill="lightred", shade=True),
                    E([cx, cy], 14, 9, rot=rot, color="red", w=3, fill="#f2b3ad")]
        return out

    def brain(m):
        return [P([[0, -36], [-18, -40], [-34, -30], [-42, -12], [-40, 8], [-30, 24], [-12, 30], [0, 26], [12, 30],
                   [30, 24], [40, 8], [42, -12], [34, -30], [18, -40]], smooth=True, closed=True, color="pink",
                  fill="#fbd9e8", shade=True),
                L([0, -36], [0, 26], color="pink", w=4),
                P([[-30, -22], [-20, -16], [-28, -6], [-16, 0]], smooth=True, color="pink", w=3),
                P([[-34, 6], [-22, 10], [-14, 20]], smooth=True, color="pink", w=3),
                P([[-12, -32], [-8, -20], [-16, -12]], smooth=True, color="pink", w=3),
                P([[30, -22], [20, -16], [28, -6], [16, 0]], smooth=True, color="pink", w=3),
                P([[34, 6], [22, 10], [14, 20]], smooth=True, color="pink", w=3),
                P([[12, -32], [8, -20], [16, -12]], smooth=True, color="pink", w=3),
                P([[4, 24], [6, 38], [2, 46]], smooth=True, color="pink", w=6)]

    def eye(m):
        out = [P(np.vstack([ellipse_pts(0, 30, 58, 50, 0, -145, -35),
                            ellipse_pts(0, -30, 58, 50, 0, 35, 145)]).tolist(), closed=True, color="black", fill="white"),
               C([0, 0], 16, color="blue", fill="lightblue", shade=True)]
        out += [L(polar(7, a), polar(14, a), color="blue", w=2) for a in range(0, 360, 30)]
        out += [C([0, 0], 6, color="black", fill="black"), C([5, -6], 3, color="white", fill="white", w=1)]
        out += [L(p, q, color="black", w=4) for p, q in (([-30, -14], [-36, -24]), ([-15, -20], [-18, -31]),
                                                          ([0, -21], [0, -33]), ([15, -20], [18, -31]),
                                                          ([30, -14], [36, -24]))]
        return out

    def bone(m):
        return [P([[-30, -8], [30, -8], [36, -22], [48, -12], [40, 0], [48, 12], [36, 22], [30, 8],
                   [-30, 8], [-36, 22], [-48, 12], [-40, 0], [-48, -12], [-36, -22]], closed=True,
                  smooth=True, color="black", fill="white", shade=True),
                L([-20, -3], [16, -3], color="lightgray", w=3)]

    def skull(m):
        return [P([[-34, 6], [-36, -18], [-20, -40], [20, -40], [36, -18], [34, 6], [20, 16], [18, 34],
                   [-18, 34], [-20, 16]], smooth=True, closed=True, color="black", fill="white", shade=True),
                C([-14, -8], 9, color="black", fill="black"), C([14, -8], 9, color="black", fill="black"),
                P([[0, 4], [-5, 13], [5, 13]], closed=True, color="black", fill="black", w=3),
                L([-12, 22], [-12, 32], w=3), L([-4, 23], [-4, 33], w=3), L([4, 23], [4, 33], w=3),
                L([12, 22], [12, 32], w=3)]

    def person_parts(m, mood="happy", arms="out", coat=False):
        c = m or "black"
        out = []
        if coat:
            out.append(P([[-14, -16], [14, -16], [18, 24], [-18, 24]], closed=True, color="gray", fill="white", w=4))
        out += [L([0, -21], [0, 14], color=c)]
        if arms == "up":
            out += [P([[-24, -34], [-12, -16], [0, -14]], color=c), P([[24, -34], [12, -16], [0, -14]], color=c)]
        elif arms == "think":
            out += [P([[-22, 6], [-10, -6], [0, -12]], color=c), P([[0, -12], [14, -4], [8, -22]], color=c)]
        elif arms == "point":
            out += [P([[-18, 8], [-8, -4], [0, -12]], color=c), P([[0, -12], [16, -18], [32, -28]], color=c)]
        else:
            out += [P([[-22, 6], [-10, -8], [0, -12]], color=c), P([[22, 6], [10, -8], [0, -12]], color=c)]
        out += [P([[-16, 46], [-6, 28], [0, 14]], color=c), P([[16, 46], [6, 28], [0, 14]], color=c),
                C([0, -34], 13, color=c, fill="lightorange", shade=True)]
        if coat:
            out += [P([[-11, -37], [-3, -37]], color="black", w=3), P([[3, -37], [11, -37]], color="black", w=3),
                    C([-6, -35], 4.5, color="black", w=2.5), C([6, -35], 4.5, color="black", w=2.5)]
        else:
            out += [D([[-4.5, -36], [4.5, -36]], 2.0, color="black")]
        if mood == "wow":
            out += [C([0, -28], 3.5, color="black", w=2.5, fill="white"),
                    L([-8, -43], [-2, -42], color="black", w=2.5), L([2, -42], [8, -43], color="black", w=2.5)]
        elif mood == "sad":
            out += [A([0, -24], 5, 200, 340, color="black", w=2.5)]
        elif mood == "think":
            out += [L([-3, -29], [4, -29], color="black", w=2.5)]
        else:
            out += [A([0, -33], 6, 25, 155, color="black", w=2.5)]
        return out

    def crowd(m):
        out = []
        for (x, y, cc, ff) in ((-30, -4, "blue", "lightblue"), (30, -4, "green", "lightgreen"),
                               (-14, 4, "red", "lightred"), (14, 4, "orange", "lightorange"),
                               (0, -10, "purple", "lightpurple")):
            out += [P(ellipse_pts(x, y + 34, 15, 22, 0, 180, 360).tolist(), closed=True, color=cc, fill=ff, w=4),
                    C([x, y], 10, color="black", fill="lightorange", w=4)]
        return out

    def tree(m):
        return [R(-7, 4, 14, 42, color="brown", fill="lightbrown", shade=True),
                L([-2, 14], [-2, 26], color="brown", w=2.5), L([3, 30], [3, 40], color="brown", w=2.5),
                P([[-7, 46], [-14, 48]], color="brown", w=4), P([[7, 46], [14, 48]], color="brown", w=4),
                P([[-36, 12], [-46, -6], [-36, -26], [-18, -44], [6, -48], [30, -38], [44, -16], [40, 6], [24, 16],
                   [0, 14]], smooth=True, closed=True, color="green", fill="lightgreen", shade=True),
                A([-22, -10], 10, 190, 300, color="green", w=3), A([10, -26], 10, 190, 300, color="green", w=3),
                A([22, 0], 9, 190, 300, color="green", w=3),
                D([[-14, -2], [16, -12], [-4, -30]], 3.2, color="red")]

    # ------------------------------------------------ thiên nhiên
    def cloud(m):
        return [P([[-46, 18], [-50, 4], [-40, -8], [-30, -10], [-26, -26], [-10, -34], [6, -30], [14, -20], [26, -26],
                   [40, -18], [44, -4], [50, 8], [44, 20]], smooth=True, closed=True, color="gray", fill="white",
                  shade=True),
                A([-14, -6], 12, 200, 290, color="gray", w=3), A([22, -2], 10, 200, 290, color="gray", w=3)]

    def lightning(m):
        return [L([30, -44], [40, -50], color="yellow", w=4), L([-30, 40], [-40, 36], color="yellow", w=4),
                L([-22, 30], [-30, 50], color="yellow", w=4),
                P([[8, -48], [-22, 6], [-2, 6], [-10, 48], [22, -10], [2, -10], [8, -48]],
                  closed=True, color="orange", fill="yellow", shade=True),
                P([[2, -30], [-10, 0]], color="white", w=4)]

    def fire(m):
        return [P([[0, -48], [26, -10], [30, 20], [14, 44], [-14, 44], [-30, 20], [-20, -4], [-8, 6]],
                  smooth=True, closed=True, color="red", fill="orange", shade=True),
                P([[0, -12], [16, 10], [16, 30], [6, 40], [-6, 40], [-16, 28], [-12, 12], [-4, 18]],
                  smooth=True, closed=True, color="orange", fill="yellow"),
                P([[0, 14], [8, 28], [4, 38], [-4, 38], [-8, 28]], smooth=True, closed=True, color="yellow",
                  fill="lightyellow", w=3),
                D([[20, -30], [-18, -24], [28, -44]], 2.6, color="orange")]

    def drop(m):
        return [P([[0, -46], [24, -6], [28, 16], [14, 38], [-14, 38], [-28, 16], [-24, -6]],
                  smooth=True, closed=True, color="blue", fill="lightblue", shade=True),
                A([0, 14], 18, 190, 240, color="white", w=6)]

    def mountain(m):
        return [P([[-10, 40], [18, -14], [32, 6], [50, 40]], closed=True, color="gray", fill="lightgray", shade=True),
                P([[-50, 40], [-16, -38], [6, 0], [16, 40]], closed=True, color="brown", fill="lightbrown", shade=True),
                P([[-26, -16], [-16, -38], [-6, -16], [-12, -20], [-18, -14], [-22, -20]], closed=True, color="gray",
                  fill="white", w=4),
                P([[10, -2], [18, -14], [24, -4], [18, -6]], closed=True, color="gray", fill="white", w=3)]

    def wave(m):
        xs = np.linspace(-48, 48, 40)
        top = np.stack([xs, np.sin(np.linspace(0, 3 * math.pi, 40)) * 10 - 4], 1)
        body = np.vstack([top, [[48, 36], [-48, 36]]])
        return [P(body.tolist(), closed=True, color="blue", fill="lightblue", shade=True),
                P(np.stack([xs[4:-4], np.sin(np.linspace(0, 3 * math.pi, 40))[4:-4] * 8 + 14], 1).tolist(),
                  color="blue", w=3),
                D([[-38, -14], [-30, -18], [2, -14], [32, -18], [40, -14]], 2.4, color="blue")]

    def volcano(m):
        return [P([[-26, -40], [-34, -46], [-24, -50], [-12, -48], [-6, -40], [-16, -36]], smooth=True, closed=True,
                  color="gray", fill="lightgray"),
                P([[-48, 42], [-14, -22], [14, -22], [48, 42]], closed=True, color="brown", fill="lightbrown", shade=True),
                P([[-14, -22], [-6, -14], [2, -20], [8, -12], [14, -22]], closed=True, color="red", fill="orange", w=4),
                P([[-4, -16], [-8, 2], [-2, 10], [-10, 26]], smooth=True, color="red", w=6),
                P([[6, -14], [10, 4], [16, 14]], smooth=True, color="red", w=5),
                D([[-6, -34], [6, -30], [0, -40]], 3, color="orange")]

    def snowflake(m):
        c = m or "blue"; out = []
        for a in range(0, 360, 60):
            out.append(L([0, 0], polar(46, a), color=c, w=5))
            for r in (18, 32):
                out += [L(polar(r, a), [polar(r, a)[0] + 11 * math.cos(math.radians(a - 45)),
                                        polar(r, a)[1] + 11 * math.sin(math.radians(a - 45))], color=c, w=4),
                        L(polar(r, a), [polar(r, a)[0] + 11 * math.cos(math.radians(a + 45)),
                                        polar(r, a)[1] + 11 * math.sin(math.radians(a + 45))], color=c, w=4)]
        return out + [C([0, 0], 6, color=c, fill="lightblue")]

    def palm(m):
        top = np.array([4.0, -30.0]); out = [P([[4, -28], [2, -4], [-4, 22], [-12, 48]], smooth=True, color="brown", w=10)]
        out += [L([x - 5, y], [x + 5, y + 2], color="lightbrown", w=3) for x, y in ((2, -14), (0, 2), (-3, 18), (-8, 34))]
        for e in ((-46, -4), (-34, -42), (6, -50), (40, -38), (48, -2)):
            e = np.array(e, float); d = e - top; n = np.array([-d[1], d[0]]) / np.hypot(*d)
            mid = (top + e) / 2 - [0, 10]
            out += [P([top, mid + n * 8, e, mid - n * 8], smooth=True, closed=True, color="green", fill="lightgreen",
                      shade=True, w=4),
                    P([top, mid, e], smooth=True, color="green", w=2.5)]
        return out + [C([0, -26], 5, color="brown", fill="brown"), C([9, -24], 5, color="brown", fill="brown")]

    # ------------------------------------------------ động vật, đo lường
    def elephant(m):
        """voi nhìn sang phải; m = màu nét (mặc định gray)"""
        c = m or "gray"
        f = {"gray": "lightgray", "blue": "lightblue", "purple": "lightpurple", "brown": "lightbrown"}.get(c, "lightgray")
        return [R(-36, 8, 13, 34, radius=4, color=c, fill=f), R(10, 8, 13, 34, radius=4, color=c, fill=f),
                P([[-44, -2], [-50, 14], [-47, 16]], smooth=True, color=c, w=4),
                E([-8, -2], 38, 26, color=c, fill=f, shade=True),
                R(-24, 10, 13, 34, radius=4, color=c, fill=f, shade=True),
                R(22, 10, 13, 34, radius=4, color=c, fill=f, shade=True),
                C([30, -18], 18, color=c, fill=f, shade=True),
                P([[42, -10], [48, 6], [46, 24], [40, 32], [36, 28], [40, 20], [40, 6], [34, -4]], smooth=True,
                  closed=True, color=c, fill=f),
                E([20, -14], 13, 17, color=c, fill="lightred"),
                C([36, -24], 2.6, color="black", fill="black", w=1),
                P([[40, -6], [48, -2]], color="white", w=4)]

    def scale(m):
        """cân hai đĩa"""
        c = m or "brown"
        return [P([[-20, 46], [20, 46], [6, 36], [-6, 36]], closed=True, color=c, fill="lightbrown", shade=True),
                L([0, 38], [0, -34], color=c, w=6), L([-40, -30], [40, -30], color=c, w=6),
                C([0, -36], 5, color=c, fill="yellow"),
                L([-40, -30], [-50, 2], color="gray", w=2.5), L([-40, -30], [-30, 2], color="gray", w=2.5),
                L([40, -30], [30, 2], color="gray", w=2.5), L([40, -30], [50, 2], color="gray", w=2.5),
                A([-40, 0], 12, 0, 180, color=c, w=5), A([40, 0], 12, 0, 180, color=c, w=5),
                L([-52, 0], [-28, 0], color=c, w=5), L([28, 0], [52, 0], color=c, w=5)]

    def mosquito(m):
        """muỗi nhìn sang phải, vòi chĩa xuống phải"""
        c = m or "black"
        out = [E([-10, -22], 22, 9, rot=-35, color="gray", fill="lightblue", w=3),
               E([2, -24], 20, 8, rot=-70, color="gray", fill="lightblue", w=3)]
        for x0, (x1, y1), (x2, y2) in ((-14, (-26, 18), (-34, 44)), (-4, (-8, 20), (-14, 46)), (6, (12, 18), (10, 44)),
                                       (-20, (-38, 10), (-50, 30)), (12, (26, 14), (30, 40))):
            out.append(P([[x0, 2], [x1, y1], [x2, y2]], color=c, w=3))
        return out + [E([-28, 0], 22, 8, rot=-12, color=c, fill="gray", shade=True),
                      P([[-48, 2], [-40, -1]], color="white", w=3),
                      E([4, -2], 11, 9, color=c, fill="gray"),
                      C([22, -4], 8, color=c, fill="gray"),
                      L([28, 0], [48, 22], color=c, w=3),
                      P([[24, -10], [34, -24], [40, -22]], color=c, w=2.5),
                      C([24, -6], 2.5, color="red", fill="red", w=1)]

    def snake(m):
        """rắn cuộn, đầu bên phải"""
        c = m or "green"
        f = {"green": "lightgreen", "brown": "lightbrown", "orange": "lightorange", "red": "lightred"}.get(c, "lightgreen")
        body = [[-46, 30], [-30, 40], [-6, 36], [6, 22], [-6, 8], [-26, 4], [-30, -12], [-12, -22], [10, -18], [26, -26]]
        return [P(body, smooth=True, color=c, w=16),
                P(body, smooth=True, color=f, w=9),
                E([36, -30], 14, 10, rot=-15, color=c, fill=f, shade=True),
                C([39, -34], 2.6, color="black", fill="black", w=1),
                P([[48, -30], [56, -28], [60, -32]], color="red", w=2.5), P([[56, -28], [60, -24]], color="red", w=2.5),
                D([[-36, 36], [-14, 38], [0, 28], [-18, 6], [-24, -14], [2, -20]], 2.2, color=c)]

    # ------------------------------------------------ đồ vật, công nghệ
    # ------------------------------------------------ biển
    def shark(m):
        """cá mập nhìn sang phải (flip để quay trái); m = màu nét (mặc định gray)"""
        c = m or "gray"
        f = {"gray": "lightgray", "blue": "lightblue", "navy": "lightblue", "brown": "lightbrown"}.get(c, "lightgray")
        return [P([[-38, -3], [-50, -22], [-44, -1], [-50, 16], [-37, 4]], closed=True, color=c, fill=f),
                P([[-4, -14], [-13, -25], [-18, -12]], closed=True, color=c, fill=f),
                P([[-26, -9], [-31, -16], [-34, -7]], closed=True, color=c, fill=f),
                P([[48, 1], [40, -9], [22, -15], [0, -16], [-22, -11], [-38, -3], [-38, 3], [-22, 9],
                   [0, 13], [24, 12], [40, 8]], smooth=True, closed=True, color=c, fill=f, shade=True),
                P([[0, 12], [24, 11], [40, 7], [46, 3]], smooth=True, color="white", w=3),
                P([[14, 7], [2, 22], [-2, 9]], closed=True, color=c, fill=f),
                L([24, -5], [22, 4], color=c, w=2.5), L([28, -5], [26, 4], color=c, w=2.5),
                L([32, -5], [30, 3], color=c, w=2.5),
                C([38, -4], 2.6, color="black", fill="black", w=1),
                P([[36, 5], [41, 6], [45, 4]], color="black", w=2.5)]

    def fish(m):
        c = m or "orange"
        f = {"orange": "lightorange", "blue": "lightblue", "red": "lightred", "green": "lightgreen",
             "purple": "lightpurple", "yellow": "lightyellow", "teal": "lightblue"}.get(c, "white")
        return [P([[-26, 0], [-46, -18], [-40, 0], [-46, 18]], closed=True, color=c, fill=f),
                P([[-4, -18], [8, -30], [16, -18]], closed=True, color=c, fill=f),
                E([6, 0], 36, 20, color=c, fill=f, shade=True),
                A([-6, 0], 14, -60, 60, color=c, w=3),
                C([26, -5], 4.5, color="black", fill="white", w=2), C([27, -5], 2, color="black", fill="black", w=1)]

    def iceberg(m):
        return [P([[-46, 4], [-30, -30], [-14, -22], [0, -46], [18, -24], [32, -32], [46, 4]], closed=True,
                  color="blue", fill="white", shade=True),
                P([[-34, 4], [-20, 40], [10, 48], [36, 30], [40, 4]], closed=True, color="lightblue",
                  fill="lightblue", w=3),
                L([-50, 4], [50, 4], color="blue", w=4)]

    def house(m):
        return [R(18, -38, 10, 20, color="black", fill="lightgray"),
                P([[23, -41], [28, -46], [24, -50]], smooth=True, color="gray", w=3),
                R(-32, -10, 64, 54, color="black", fill="lightorange", shade=True),
                P([[-42, -6], [0, -46], [42, -6]], closed=True, color="red", fill="lightred", shade=True),
                R(-10, 16, 20, 28, color="black", fill="lightbrown"), C([6, 30], 1.8, fill="black", color="black"),
                R(14, 4, 14, 14, color="black", fill="lightblue", w=4), L([21, 4], [21, 18], w=3), L([14, 11], [28, 11], w=3),
                R(-28, 4, 14, 14, color="black", fill="lightblue", w=4), L([-21, 4], [-21, 18], w=3),
                L([-28, 11], [-14, 11], w=3)]

    def city(m):
        out = []
        for (x, w, h, cc, ff) in ((-48, 22, 56, "navy", "lightblue"), (-24, 20, 80, "gray", "lightgray"),
                                  (-2, 24, 64, "navy", "lightpurple"), (24, 22, 88, "gray", "lightblue")):
            y = 40 - h
            out.append(R(x, y, w, h, color=cc, fill=ff, shade=True, w=4))
            for wy in range(int(y) + 8, 34, 12):
                for wx in (x + 5, x + w - 9):
                    out.append(R(wx, wy, 4, 6, color="orange", fill="yellow", w=1.5, wobble=False))
        out.append(L([-50, 40], [50, 40], color="black", w=5))
        return out

    def pylon(m):
        c = m or "gray"
        out = [P([[-22, 46], [-6, -36], [0, -48], [6, -36], [22, 46]], color=c, w=5)]
        for (y0, y1, x0, x1) in ((40, 20, -21, 17), (40, 20, 21, -17), (20, 0, -17, 12), (20, 0, 17, -12),
                                 (0, -20, -12, 8), (0, -20, 12, -8)):
            out.append(L([x0, y0], [x1, y1], color=c, w=2.5))
        out += [L([-36, -28], [36, -28], color=c, w=5), L([-26, -12], [26, -12], color=c, w=5)]
        for x, y in ((-36, -28), (36, -28), (-26, -12), (26, -12)):
            out.append(L([x, y], [x, y + 7], color="black", w=4))
        out += [P([[-50, -14], [-43, -18], [-36, -21]], smooth=True, color="black", w=2.5),
                P([[36, -21], [43, -18], [50, -14]], smooth=True, color="black", w=2.5),
                P([[-50, 2], [-38, -2], [-26, -5]], smooth=True, color="black", w=2.5),
                P([[26, -5], [38, -2], [50, 2]], smooth=True, color="black", w=2.5)]
        return out

    def tower(m):
        out = [P([[-18, 46], [0, -30], [18, 46]], color="gray", w=5), L([-12, 20], [12, 20], color="gray", w=3),
               L([-7, 0], [7, 0], color="gray", w=3), L([-12, 20], [7, 0], color="gray", w=2.5),
               L([12, 20], [-7, 0], color="gray", w=2.5), C([0, -34], 5, color="red", fill="red")]
        for r in (14, 24):
            out += [A([0, -34], r, -50, 50, color="blue", w=4), A([0, -34], r, 130, 230, color="blue", w=4)]
        return out

    def plane(m):
        return [P([[-20, 2], [-6, 30], [2, 30], [-2, 2]], closed=True, color="navy", fill="lightblue"),
                P([[-48, -4], [30, -10], [44, -6], [48, 0], [44, 6], [-44, 8]], smooth=True, closed=True,
                  color="navy", fill="white", shade=True),
                P([[-40, -4], [-48, -24], [-38, -24], [-28, -6]], closed=True, color="navy", fill="lightblue"),
                P([[-20, -2], [-6, -30], [2, -30], [-2, -4]], closed=True, color="navy", fill="lightblue"),
                D([[-16, 0], [-6, -1], [4, -2], [14, -3], [24, -4]], 2.2, color="navy"),
                P([[36, -6], [42, -4], [44, 0]], color="navy", w=3)]

    def car(m):
        body = m or "red"
        return [P([[-48, 18], [-46, 0], [-30, -4], [-16, -22], [16, -22], [30, -4], [46, 0], [48, 18]],
                  closed=True, color=body, fill="light" + body if ("light" + body) in
                  ("lightred", "lightblue", "lightgreen", "lightorange", "lightpurple", "lightyellow") else "white",
                  shade=True),
                P([[-24, -4], [-12, -18], [-2, -18], [-2, -4]], closed=True, color="navy", fill="lightblue", w=4),
                P([[4, -4], [4, -18], [12, -18], [24, -4]], closed=True, color="navy", fill="lightblue", w=4),
                C([-28, 18], 11, color="black", fill="gray"), C([-28, 18], 4, color="black", fill="white", w=3),
                C([28, 18], 11, color="black", fill="gray"), C([28, 18], 4, color="black", fill="white", w=3),
                C([44, 4], 3, color="orange", fill="yellow", w=2.5)]

    def rocket(m):
        return [P([[-10, 26], [0, 52], [10, 26]], closed=True, color="orange", fill="yellow"),
                P([[-5, 26], [0, 40], [5, 26]], closed=True, color="red", fill="orange", w=3),
                P([[-16, 4], [-30, 28], [-16, 22]], closed=True, color="red", fill="lightred", shade=True),
                P([[16, 4], [30, 28], [16, 22]], closed=True, color="red", fill="lightred", shade=True),
                P([[0, -48], [16, -24], [16, 22], [-16, 22], [-16, -24]], smooth=True, closed=True,
                  color="black", fill="white", shade=True),
                P([[-12, -30], [0, -46], [12, -30]], smooth=True, closed=True, color="red", fill="red", w=4),
                C([0, -12], 9, color="navy", fill="lightblue"), C([0, -12], 12, color="gray", w=3),
                shine([0, -12], 6, 200, 260, 3),
                L([-15, 12], [15, 12], color="red", w=4),
                L([-24, 34], [-24, 46], color="gray", w=3), L([24, 34], [24, 46], color="gray", w=3)]

    def phone(m):
        return [R(-24, -46, 48, 92, radius=8, color="black", fill="white", shade=True),
                R(-18, -36, 36, 66, radius=3, color="navy", fill="lightblue", w=4),
                L([-6, -41], [6, -41], color="black", w=3), C([0, 38], 3.5, color="black", w=3),
                R(-12, -26, 24, 8, radius=2, color="blue", fill="blue", w=2),
                L([-12, -10], [12, -10], color="blue", w=3), L([-12, -2], [6, -2], color="blue", w=3)]

    def laptop(m):
        return [R(-38, -38, 76, 52, radius=4, color="black", fill="white", shade=True),
                R(-32, -32, 64, 40, radius=2, color="navy", fill="lightblue", w=4),
                P([[-48, 22], [-38, 14], [38, 14], [48, 22], [48, 26], [-48, 26]], closed=True, color="black",
                  fill="lightgray"),
                L([-10, 20], [10, 20], color="gray", w=3),
                P([[-24, 0], [-12, -10], [0, -4], [14, -20], [24, -16]], color="red", w=3)]

    def wifi(m):
        c = m or "blue"
        return [A([0, 30], 16, 225, 315, color=c, w=8), A([0, 30], 34, 225, 315, color=c, w=8),
                A([0, 30], 52, 225, 315, color=c, w=8), C([0, 30], 5, color=c, fill=c)]

    def book(m):
        return [P([[0, -30], [-44, -38], [-44, 34], [0, 42]], closed=True, color="blue", fill="lightblue", shade=True),
                P([[0, -30], [44, -38], [44, 34], [0, 42]], closed=True, color="blue", fill="lightblue", shade=True),
                L([0, -30], [0, 42], color="blue", w=4),
                L([-34, -20], [-10, -16], w=3, color="gray"), L([-34, -8], [-10, -4], w=3, color="gray"),
                L([-34, 4], [-10, 8], w=3, color="gray"), L([-34, 16], [-18, 19], w=3, color="gray"),
                L([10, -16], [34, -20], w=3, color="gray"), L([10, -4], [34, -8], w=3, color="gray"),
                L([10, 8], [34, 4], w=3, color="gray"),
                P([[26, -36], [26, -16], [31, -21], [36, -16], [36, -37]], color="red", fill="red", closed=True, w=3)]

    def clock(m):
        out = [C([0, 0], 44, color="black", fill="white", shade=True), C([0, 0], 38, color="gray", w=3)]
        out += [L(polar(30 if i % 3 == 0 else 33, a), polar(38, a), w=5 if i % 3 == 0 else 3)
                for i, a in enumerate(range(-90, 270, 30))]
        out += [L([0, 0], [0, -26], w=7), L([0, 0], [18, 9], w=7), L([0, 6], [-10, -26], color="red", w=3),
                C([0, 0], 4, color="black", fill="red")]
        return out

    def calendar(m):
        out = [R(-40, -34, 80, 76, radius=6, color="black", fill="white", shade=True),
               R(-40, -34, 80, 20, radius=6, color="red", fill="red"),
               R(-28, -42, 6, 14, radius=3, color="black", fill="lightgray", w=3),
               R(22, -42, 6, 14, radius=3, color="black", fill="lightgray", w=3)]
        for y in (-2, 14, 30):
            for x in (-26, -9, 8, 25):
                out.append(R(x - 5, y - 5, 10, 9, radius=1, color="gray", w=2, wobble=False))
        out.append(C([8, 14], 9, color="red", w=4))
        return out

    def battery(m):
        return [R(-42, -20, 76, 40, radius=6, color="black", fill="white", shade=True),
                R(34, -8, 8, 16, radius=2, color="black", fill="black"),
                R(-36, -14, 44, 28, radius=3, color="green", fill="lightgreen", w=4),
                P([[-8, -12], [-18, 2], [-10, 2], [-14, 13], [-2, -2], [-10, -2]], closed=True, color="green",
                  fill="green", w=2.5)]

    def coin(m):
        return [C([0, 0], 40, color="orange", fill="yellow", shade=True), C([0, 0], 30, color="orange", w=4),
                P([[10, -12], [4, -17], [-6, -16], [-10, -9], [-4, -2], [6, 2], [10, 9], [6, 16], [-4, 17], [-11, 12]],
                  smooth=True, color="orange", w=5),
                L([0, -24], [0, 24], color="orange", w=4), shine([0, 0], 34, 200, 245)]

    def money(m):
        out = []
        for i, dy in enumerate((16, 6, -4)):
            out.append(R(-46, dy - 14, 88, 34, radius=3, color="green", fill="lightgreen", shade=(i == 2), w=4))
        out += [C([-2, 3], 9, color="green", w=3), R(-40, -12, 76, 26, color="green", w=2),
                L([-2, -3], [-2, 9], color="green", w=3),
                D([[-32, 3], [28, 3]], 2.6, color="green")]
        return out

    def factory(m):
        return [P([[20, -38], [26, -44], [21, -50]], smooth=True, color="gray", w=4),
                R(14, -34, 12, 44, color="black", fill="lightgray"),
                P([[-46, 40], [-46, -6], [-30, -20], [-30, -6], [-14, -20], [-14, -6], [2, -20], [2, -6], [14, -6],
                   [46, -6], [46, 40]], closed=True, color="black", fill="lightorange", shade=True),
                R(-38, 6, 12, 10, color="black", fill="lightblue", w=3), R(-20, 6, 12, 10, color="black",
                                                                          fill="lightblue", w=3),
                R(-2, 6, 12, 10, color="black", fill="lightblue", w=3), R(24, 14, 14, 26, color="black",
                                                                          fill="lightbrown", w=4)]

    def shield(m):
        c = m or "blue"
        return [P([[0, -46], [36, -32], [32, 8], [0, 46], [-32, 8], [-36, -32]], smooth=False, closed=True,
                  color=c, fill="light" + c if c in ("blue", "green", "red", "orange", "purple") else "lightblue",
                  shade=True),
                P([[0, -36], [26, -26], [23, 4], [0, 34], [-23, 4], [-26, -26]], closed=True, color=c, w=3)]

    # ------------------------------------------------ thuốc, đồ ăn
    def pill(m):
        c = m or "red"
        half = np.vstack([ellipse_pts(-30, 0, 16, 16, 0, 90, 270), [[0, -16], [0, 16]]])
        return [R(-46, -16, 92, 32, radius=16, color="gray", fill="white", shade=True),
                P(half.tolist(), closed=True, color=c, fill="light" + c if c in ("red", "blue", "green", "orange",
                                                                                 "purple") else "lightred", shade=True),
                L([0, -16], [0, 16], color="gray", w=3), P([[-34, -8], [-16, -10]], color="white", w=4)]

    def juice(m):
        c = m or "pink"
        f = {"pink": "#f7b6c8", "orange": "lightorange", "yellow": "lightyellow", "green": "lightgreen",
             "red": "lightred"}.get(c, "#f7b6c8")
        return [P([[-30, -44], [30, -44], [24, 46], [-24, 46]], closed=True, color="gray", fill="white", w=3),
                P([[-28.4, -20], [-14, -23], [0, -20], [14, -23], [28.4, -20], [24, 46], [-24, 46]], closed=True,
                  color=c, fill=f, shade=True, w=3),
                L([10, -20], [22, -58], color="red", w=5),
                D([[-12, 0], [8, 14], [-4, 30], [14, -6]], 2.6, color="white"),
                P([[-30, -44], [30, -44], [24, 46], [-24, 46]], closed=True, color="gray"),
                L([-22, -36], [-18, 34], color="white", w=4)]

    def grapefruit(m):
        out = [C([0, 0], 45, color="#d9653a", fill="#f6b48f", shade=True),
               C([0, 0], 38, color="#e2667f", fill="#f7a1b5")]
        out += [L(polar(5, a), polar(36, a), color="white", w=3) for a in range(0, 360, 36)]
        out += [C([0, 0], 5, color="white", fill="white", w=2), D([[14, -20], [-22, 10], [8, 24]], 2, color="white")]
        return out

    def enzyme(m):
        c = m or "green"
        body = np.vstack([[[4, 0]], ellipse_pts(0, 0, 44, 40, 0, 35, 325)])
        return [P(body.tolist(), closed=True, color=c, fill="light" + c if c in ("green", "blue", "purple", "orange",
                                                                                "red") else "lightgreen", shade=True),
                C([4, -20], 6, color="black", fill="white", w=3), C([6, -20], 2.5, color="black", fill="black", w=1),
                P([[-30, -30], [-20, -44], [-8, -40]], smooth=True, color=c, w=4)]

    # ------------------------------------------------ ký hiệu, trang trí
    def question(m):
        return [P([[-18, -18], [-14, -34], [0, -40], [16, -34], [20, -18], [10, -6], [0, 2], [0, 14]],
                  smooth=True, w=10, color=m or "orange"),
                C([0, 32], 5, w=8, color=m or "orange", fill=m or "orange")]

    def warning(m):
        return [P([[0, -44], [46, 38], [-46, 38]], closed=True, color="orange", fill="lightyellow", shade=True),
                L([0, -14], [0, 14], w=9), C([0, 26], 3, w=8, fill="black")]

    def sparkle(m):
        c = m or "orange"
        return [P([[0, -40], [7, -7], [40, 0], [7, 7], [0, 40], [-7, 7], [-40, 0], [-7, -7]], closed=True,
                  color=c, fill="lightyellow"),
                P([[30, -36], [33, -30], [39, -28], [33, -26], [30, -20], [27, -26], [21, -28], [27, -30]],
                  closed=True, color=c, w=3),
                C([-30, 30], 3, color=c, fill=c)]

    def speedlines(m):
        c = m or "gray"
        return [L([-44, -22], [36, -22], color=c, w=5), L([-30, 0], [44, 0], color=c, w=5),
                L([-44, 22], [30, 22], color=c, w=5)]

    def boom(m):
        pts = [polar(46 if i % 2 == 0 else 26, i * 360 / 22 - 90) for i in range(22)]
        pts2 = [polar(30 if i % 2 == 0 else 16, i * 360 / 16 - 80) for i in range(16)]
        return [P(pts, closed=True, color="red", fill="yellow", shade=True),
                P(pts2, closed=True, color="orange", fill="lightyellow", w=4)]

    def sound(m):
        c = m or "black"
        return [P([[-40, -12], [-24, -12], [-6, -30], [-6, 30], [-24, 12], [-40, 12]], closed=True, color=c,
                  fill="lightgray", shade=True),
                A([-6, 0], 18, -45, 45, color="blue", w=6), A([-6, 0], 32, -45, 45, color="blue", w=6),
                A([-6, 0], 46, -42, 42, color="blue", w=6)]

    def check(m):
        return [P([[-34, 0], [-10, 26], [36, -28]], w=12, color="green")]

    def cross(m):
        return [L([-30, -30], [30, 30], w=12, color="red"), L([30, -30], [-30, 30], w=12, color="red")]

    # ------------------------------------------------ thêm 03/11
    def banana(m):
        """quả chuối cong, cuống bên phải"""
        outer = [[-46, -14], [-40, 6], [-26, 22], [-4, 30], [20, 26], [38, 12], [46, -6]]
        inner = [[44, -2], [30, 4], [12, 10], [-6, 10], [-24, 4], [-38, -8], [-46, -14]]
        return [P(outer + inner, smooth=True, closed=True, color="orange", fill="yellow", shade=True),
                P([[-38, -4], [-20, 12], [4, 18], [26, 14]], smooth=True, color="orange", w=3),
                P([[44, -2], [48, -14], [52, -16]], color="brown", w=7),
                C([-46, -14], 3, color="brown", fill="brown", w=1),
                P([[-20, 20], [2, 26], [20, 22]], smooth=True, color="white", w=3)]

    def radiation(m):
        """biển báo phóng xạ vàng đen"""
        out = [C([0, 0], 46, color="black", fill="yellow", shade=True)]
        for a0 in (-90, 30, 150):
            pts = [polar(12, a0 - 30)] + [polar(38, a) for a in range(a0 - 30, a0 + 31, 10)] + \
                  [polar(12, a) for a in range(a0 + 30, a0 - 31, -10)]
            out.append(P(pts, closed=True, color="black", fill="black", w=2))
        out.append(C([0, 0], 7, color="black", fill="black", w=2))
        return out

    def xray(m):
        """phim X-quang ngực"""
        out = [R(-40, -46, 80, 92, radius=6, color="black", fill="navy", shade=True),
               L([0, -36], [0, 36], color="white", w=4)]
        for i, y in enumerate(range(-26, 30, 11)):
            out += [P([[-3, y], [-24 - i, y + 4], [-32, y + 10]], smooth=True, color="white", w=3),
                    P([[3, y], [24 + i, y + 4], [32, y + 10]], smooth=True, color="white", w=3)]
        out += [E([-14, 8], 10, 26, color="lightblue", w=2), E([14, 8], 10, 26, color="lightblue", w=2)]
        return out

    def moss(m):
        """đám rêu, cây nhỏ sát đất"""
        out = [E([0, 30], 48, 14, color="green", fill="lightgreen", shade=True)]
        for x, h in ((-34, 18), (-20, 28), (-6, 20), (8, 32), (22, 22), (36, 16)):
            out += [L([x, 26], [x, 26 - h], color="green", w=3),
                    C([x, 26 - h], 4, color="green", fill="lightgreen", w=2)]
        return out

    def dinosaur(m):
        """khủng long cổ dài nhìn sang phải"""
        c = m or "green"
        f = {"green": "lightgreen", "brown": "lightbrown", "orange": "lightorange", "purple": "lightpurple"}.get(c, "lightgreen")
        return [R(-24, 12, 10, 30, radius=3, color=c, fill=f), R(10, 12, 10, 30, radius=3, color=c, fill=f),
                P([[-26, 0], [-40, 8], [-50, 20]], smooth=True, color=c, w=8),
                E([-4, 4], 28, 18, color=c, fill=f, shade=True),
                R(-16, 14, 10, 30, radius=3, color=c, fill=f, shade=True),
                R(18, 14, 10, 30, radius=3, color=c, fill=f, shade=True),
                P([[10, -8], [20, -26], [28, -42], [38, -40], [32, -24], [24, -4]], smooth=True, closed=True,
                  color=c, fill=f, shade=True),
                E([38, -42], 13, 9, color=c, fill=f),
                C([41, -42], 2.2, color="black", fill="black", w=1),
                D([[-14, -4], [-2, -10], [8, -2]], 2.4, color=c)]

    def like(m):
        """ngón cái giơ lên (like)"""
        c = m or "blue"
        return [R(-42, -6, 18, 46, radius=4, color=c, fill="lightblue", shade=True),
                P([[-20, -4], [-6, -22], [-2, -44], [10, -42], [12, -20], [8, -8], [36, -8], [42, 0], [38, 10],
                   [40, 20], [34, 30], [34, 38], [26, 42], [-20, 40]], smooth=False, closed=True, color=c,
                  fill="lightblue", shade=True),
                L([16, 10], [38, 10], color=c, w=3), L([16, 22], [36, 22], color=c, w=3)]

    def eiffel(m):
        """Eiffel Tower silhouette with lattice, observation decks and base arch."""
        c = m or "brown"
        outline = [[-44, 48], [-31, 26], [-21, 1], [-13, -30], [-6, -40], [-5, -45],
                   [5, -45], [6, -40], [13, -30], [21, 1], [31, 26], [44, 48],
                   [24, 48], [18, 30], [10, 23], [0, 20], [-10, 23], [-18, 30], [-24, 48]]
        out = [P(outline, closed=True, color=c, fill="lightbrown", shade=True, w=2.5),
               L([0, -45], [0, -60], color=c, w=2),
               R(-8, -43, 16, 4, color=c, fill="lightbrown", w=1.4),
               R(-17, -20, 34, 4, color=c, fill="lightbrown", w=1.4),
               R(-29, 12, 58, 5, color=c, fill="lightbrown", w=1.4),
               L([-46, 49], [-24, 49], color=c, w=3), L([24, 49], [46, 49], color=c, w=3)]
        for y1, y2, w1, w2 in [(-38, -23, 7, 11), (-15, -3, 13, 16), (-3, 10, 16, 20)]:
            out += [L([-w1, y1], [w2, y2], color=c, w=1.2),
                    L([w1, y1], [-w2, y2], color=c, w=1.2)]
        for sign in [-1, 1]:
            out += [L([sign*24, 20], [sign*26, 43], color=c, w=1.3),
                    L([sign*17, 26], [sign*35, 36], color=c, w=1.3),
                    L([sign*35, 36], [sign*25, 44], color=c, w=1.3)]
        return out

    def ant(m):
        """Top view: three body regions, six thoracic legs and elbowed antennae."""
        c = m or "brown"
        out = []
        for side in [-1, 1]:
            for start, knee, foot in [([-3, 5], [-17, 19], [-23, 34]),
                                      ([3, 6], [4, 22], [-2, 38]),
                                      ([9, 5], [23, 20], [28, 33])]:
                out.append(P([[start[0], side*start[1]], [knee[0], side*knee[1]],
                              [foot[0], side*foot[1]]], color=c, w=2.2))
        out += [E([-28, 0], 18, 14, color=c, fill="lightbrown", shade=True, w=2.5),
                C([-9, 0], 3.2, color=c, fill="lightbrown", w=2),
                E([4, 0], 11, 8, color=c, fill="lightbrown", shade=True, w=2.5),
                E([27, 0], 11, 10, color=c, fill="lightbrown", shade=True, w=2.5),
                P([[31, -7], [44, -14], [40, -26]], color=c, w=2),
                P([[31, 7], [44, 14], [40, 26]], color=c, w=2),
                C([31, -4], 1.7, color="black", fill="black", w=1),
                C([31, 4], 1.7, color="black", fill="black", w=1),
                P([[37, -3], [42, -2], [40, 0]], color=c, w=1.5),
                P([[37, 3], [42, 2], [40, 0]], color=c, w=1.5)]
        return out

    def ants_swarm(m):
        return [{"type":"icon", "name":"ant", "c":[x,y], "size":17,
                 "color":m or "brown", "rot":(-8 if row % 2 else 8), "shade":False}
                for row,y in enumerate([-30,-10,10,30]) for x in [-40,-20,0,20,40]]

    def bird(m):
        c = m or "blue"
        return [P([[-26, 10], [-47, -8], [-42, 22], [-24, 22]],closed=True,color=c,fill="lightblue",w=2.5),
                E([-4, 10],29,21,color=c,fill="lightblue",shade=True,w=2.5),
                C([23,-11],16,color=c,fill="lightblue",shade=True,w=2.5),
                P([[37,-14],[49,-8],[36,-4]],closed=True,color="orange",fill="yellow",w=2),
                P([[-21,4],[-8,25],[15,7]],smooth=True,color=c,w=2.5),
                C([27,-15],2.8,color="black",fill="black",w=1),
                P([[-9,29],[-11,42],[-20,43]],color="brown",w=2.5),
                P([[10,29],[12,42],[22,43]],color="brown",w=2.5)]

    def ant_nest(m):
        out = [R(-48,-32,96,76,radius=4,color="brown",fill="lightbrown",shade=True,w=2),
               P([[-49,-33],[-20,-35],[12,-32],[49,-34]],smooth=True,color="green",w=3),
               P([[-19,-34],[-17,-19],[1,-3],[-8,15],[7,31]],smooth=True,color="white",w=9),
               P([[-14,-17],[-32,-9],[-34,17]],smooth=True,color="white",w=8),
               P([[0,-3],[29,-5],[34,18]],smooth=True,color="white",w=8),
               E([-33,18],10,6,color="white",fill="white",w=1),
               E([31,19],10,6,color="white",fill="white",w=1)]
        out += [{"type":"icon","name":"ant","c":[x,y],"size":13,"rot":r,"shade":False}
                for x,y,r in [(-19,-22,70),(-32,16,0),(30,18,0),(-4,5,65),(1,28,25)]]
        return out

    def wombat(m):
        """Stocky wombat: short legs, rounded ears and broad bare nose."""
        c = m or "brown"
        return [
            E([-23, 29], 10, 14, color=c, fill="lightbrown", w=2.5),
            E([17, 29], 10, 14, color=c, fill="lightbrown", w=2.5),
            E([-10, 5], 37, 29, color=c, fill="lightbrown", shade=True, w=2.5),
            E([13, -25], 8, 14, rot=-12, color=c, fill="lightbrown", w=2.5),
            E([34, -25], 8, 13, rot=12, color=c, fill="lightbrown", w=2.5),
            E([13, -26], 3, 7, color="brown", fill="brown", w=1),
            E([34, -26], 3, 6, color="brown", fill="brown", w=1),
            E([23, -3], 24, 24, color=c, fill="lightbrown", shade=True, w=2.5),
            E([32, 7], 14, 11, color=c, fill="lightorange", w=2),
            E([37, 3], 9, 6, color="black", fill="black", w=1),
            C([23, -9], 2.6, color="black", fill="black", w=1),
            C([23.5, -9.5], 0.8, color="white", fill="white", w=0.5),
            P([[31, 12], [35, 15], [40, 12]], smooth=True, color=c, w=1.6),
            E([-28, 30], 10, 10, color=c, fill="lightbrown", w=2.5),
            E([7, 30], 10, 10, color=c, fill="lightbrown", w=2.5),
            D([[-31, 36], [-25, 36], [4, 36], [10, 36]], 1.1, color=c),
        ]

    def poop_cube(m):
        """Three visible faces of a slightly softened brown cube."""
        c = m or "brown"
        return [
            P([[-35, -21], [0, -42], [36, -22], [1, 0]], closed=True,
              color=c, fill="lightbrown", shade=True, w=2.5),
            P([[-35, -21], [1, 0], [1, 42], [-35, 19]], closed=True,
              color=c, fill="lightorange", shade=True, w=2.5),
            P([[1, 0], [36, -22], [36, 20], [1, 42]], closed=True,
              color=c, fill="lightbrown", shade=True, w=2.5),
            D([[-21, 4], [-12, 17], [14, 10], [25, -3], [2, -24]], 1.2, color=c),
        ]

    def wombat_gut(m):
        """Simplified large-intestine diagram, with formed cubes near its end."""
        route = [[-33,-43],[-33,-27],[27,-27],[36,-13],[26,0],[-27,0],
                 [-35,15],[-26,30],[20,30],[33,40]]
        return [P(route, smooth=True, color="brown", w=17),
                P(route, smooth=True, color="lightorange", w=12),
                {"type":"icon","name":"poop_cube","c":[10,30],"size":17},
                {"type":"icon","name":"poop_cube","c":[31,39],"size":17}]

    def diamond(m):
        """Cut brilliant diamond: table on top, zig-zag crown facets, pointed pavilion."""
        c = m or "blue"
        return [
            P([[-24, -28], [24, -28], [44, -8], [0, 40], [-44, -8]], closed=True,
              color=c, fill="lightblue", shade=True, w=2.5),
            L([-44, -8], [44, -8], color=c, w=2),
            P([[-24, -28], [-13, -8], [0, -28], [13, -8], [24, -28]], color=c, w=1.8),
            L([-13, -8], [0, 40], color=c, w=1.8),
            L([13, -8], [0, 40], color=c, w=1.8),
            L([-31, -14], [-22, -23], color="white", w=3),
        ]

    def pencil(m):
        """Horizontal wooden pencil pointing right (graphite tip)."""
        c = m or "yellow"
        return [
            R(-50, -9, 7, 18, color="red", fill="pink", w=2),
            R(-43, -9, 5, 18, color="gray", fill="lightgray", w=2),
            R(-38, -9, 50, 18, color="orange", fill=c, shade=True, w=2.2),
            L([-38, -3], [12, -3], color="orange", w=1.2),
            L([-38, 3], [12, 3], color="orange", w=1.2),
            P([[12, -9], [37, 0], [12, 9]], closed=True, color="brown", fill="lightbrown", w=2.2),
            P([[29, -3], [37, 0], [29, 3]], closed=True, color="black", fill="black", w=1.5),
        ]

    def tardigrade(m):
        """Water bear, side view facing right: plump segmented body, 4 stubby legs with claws."""
        c = m or "brown"
        out = []
        for x in (-30, -10, 10, 28):
            out += [E([x, 21], 7, 11, color=c, fill="lightbrown", w=2.2),
                    L([x - 3, 31], [x - 7, 37], color=c, w=1.5),
                    L([x + 3, 31], [x + 7, 37], color=c, w=1.5)]
        out.append(E([0, 0], 44, 24, color=c, fill="lightbrown", shade=True, w=2.5))
        for x in (-24, -8, 8, 24):
            h = 24 * math.sqrt(max(0.0, 1 - (x / 44) ** 2)) - 2
            out.append(P([[x, -h], [x + 3, 0], [x, h]], smooth=True, color=c, w=1.2))
        out += [E([44, 3], 8, 7, color=c, fill="lightbrown", w=2.2),
                C([50, 4], 2.4, color="brown", fill="brown", w=1),
                C([34, -9], 2.8, color="black", fill="black", w=1),
                C([34.6, -9.8], 0.9, color="white", fill="white", w=0.5)]
        return out

    def tardigrade_tun(m):
        """Dried-out tardigrade 'tun': legs pulled in, wrinkled barrel shape."""
        c = m or "brown"
        out = [E([0, 0], 36, 25, color=c, fill="lightbrown", shade=True, w=2.5)]
        for x in (-20, -7, 7, 20):
            h = 25 * math.sqrt(max(0.0, 1 - (x / 36) ** 2)) - 2
            out.append(P([[x, -h], [x + 3, 0], [x, h]], smooth=True, color=c, w=1.3))
        out.append(P([[-26, 10], [-18, 14], [-10, 10]], smooth=True, color=c, w=1.2))
        out.append(P([[10, -14], [18, -10], [26, -14]], smooth=True, color=c, w=1.2))
        return out

    def bristlecone(m):
        """Gnarled bristlecone pine: twisted trunk, a bare silver dead limb, small tufts of needles."""
        c = m or "brown"
        return [
            P([[-40, 46], [-10, 43], [20, 46], [44, 44]], smooth=True, color="brown", w=2),
            P([[-14, -18], [-30, -30], [-42, -27]], smooth=True, color="gray", w=4),
            P([[-30, -30], [-35, -43]], color="gray", w=2.6),
            P([[2, -10], [20, -22], [36, -24]], smooth=True, color=c, w=4.5),
            P([[-12, 45], [-17, 22], [-8, 2], [-18, -18], [-6, -32], [5, -14], [11, 4], [6, 26], [15, 45]],
              closed=True, smooth=True, color=c, fill="lightbrown", shade=True, w=2.5),
            P([[-5, 40], [-10, 20], [-2, 2], [-10, -16]], smooth=True, color=c, w=1.2),
            P([[6, 40], [1, 22], [4, 4]], smooth=True, color=c, w=1.2),
            E([31, -31], 15, 9, color="green", fill="lightgreen", shade=True, w=2),
            E([43, -20], 11, 8, color="green", fill="lightgreen", shade=True, w=2),
            E([-4, -39], 14, 9, color="green", fill="lightgreen", shade=True, w=2),
        ]

    def tree_rings(m):
        """Cross-section of a trunk showing growth rings."""
        c = m or "brown"
        out = [E([0, 0], 47, 39, color=c, fill="lightbrown", shade=True, w=3)]
        for i, rx in enumerate((40, 34, 28, 22, 16, 10, 5)):
            out.append(E([-1.2 * (7 - i) * 0.3, 0.6 * (7 - i) * 0.3], rx, rx * 0.82, color=c, w=1.2))
        out.append(P([[2, -2], [18, -10], [38, -15]], color=c, w=1.6))
        return out

    def mars(m):
        return [C([0, 0], 46, color=m or "red", fill="lightorange", shade=True),
                P([[-30, -38], [-12, -44], [8, -44], [26, -38], [10, -34], [-14, -34]], smooth=True, closed=True,
                  color="lightgray", fill="white", w=3),
                P([[-40, -6], [-18, -12], [4, -4], [30, -10], [42, -4]], smooth=True, color="red", w=4),
                P([[-34, 18], [-10, 12], [12, 20], [36, 14]], smooth=True, color="brown", w=3),
                C([-16, 4], 6, color="brown", w=3), C([18, 28], 5, color="brown", w=3), C([22, 2], 3.5, color="brown", w=3),
                shine([0, 0], 36, 200, 240)]

    def ship(m):
        hull = m or "red"
        return [P([[-46, 4], [46, 4], [36, 26], [-38, 26]], closed=True, color="navy",
                  fill="light" + hull if hull in ("red", "blue", "orange", "green") else "white", shade=True),
                L([-40, 15], [40, 15], color="navy", w=3),
                R(-26, -18, 34, 22, color="navy", fill="white", shade=True),
                R(-20, -12, 7, 7, color="navy", fill="lightblue", w=2.5), R(-8, -12, 7, 7, color="navy", fill="lightblue", w=2.5),
                R(-14, -34, 16, 16, color="navy", fill="lightyellow", w=4),
                L([-6, -34], [-6, -46], color="navy", w=3), L([-12, -42], [0, -42], color="navy", w=3),
                L([20, 4], [30, -24], color="navy", w=4), L([30, -24], [38, 4], color="gray", w=2)]

    def submarine(m):
        c = m or "orange"
        return [E([0, 6], 44, 18, color="navy", fill="light" + c if c in ("orange", "yellow", "red", "blue") else "white",
                  shade=True),
                R(-12, -24, 22, 16, radius=5, color="navy", fill="lightyellow", shade=True),
                C([-18, 6], 6, color="navy", fill="lightblue", w=3), C([2, 6], 6, color="navy", fill="lightblue", w=3),
                C([22, 6], 6, color="navy", fill="lightblue", w=3),
                P([[-44, 6], [-52, -6], [-52, 18]], closed=True, color="navy", fill="gray", w=3),
                L([4, -24], [4, -34], color="navy", w=3), L([4, -34], [12, -34], color="navy", w=3)]

    def reflector(m):
        out = [P([[-46, 18], [-30, -26], [44, -26], [28, 18]], closed=True, color="gray", fill="lightgray", shade=True)]
        for i in range(4):
            for j in range(2):
                x = -30 + i * 17 + j * -7; y = -16 + j * 18
                out.append(C([x + 6, y], 6.5, color="navy", fill="lightblue", w=2.5))
        out += [L([-20, 18], [-24, 40], color="gray", w=4), L([20, 18], [24, 40], color="gray", w=4),
                L([-34, 40], [34, 40], color="gray", w=4)]
        return out

    def finger(m):
        return [P([[-16, 48], [-18, -20], [-14, -38], [0, -46], [14, -38], [18, -20], [16, 48]], smooth=True, closed=True,
                  color="brown", fill="#f6d2b4", shade=True),
                P([[-10, -16], [-11, -34], [0, -40], [11, -34], [10, -16], [0, -12]], smooth=True, closed=True,
                  color="pink", fill="white", w=3),
                P([[-8, -30], [0, -35], [8, -30]], smooth=True, color="pink", w=2.5),
                P([[-10, 14], [0, 18], [10, 14]], smooth=True, color="brown", w=2.5),
                P([[-10, 24], [0, 28], [10, 24]], smooth=True, color="brown", w=2.5)]

    def mantis_shrimp(m):
        """Tôm tít (mantis shrimp) nhìn ngang, quay phải: thân đốt xanh, mắt cuống, chân càng búa gập dưới đầu."""
        c = m or "green"
        fl = "light" + c if c in ("green", "blue", "orange", "red", "purple") else "lightgreen"
        out = [P([[-34, 4], [-50, -10], [-45, 5], [-50, 20]], closed=True, color="orange", fill="lightorange", w=2.5)]
        for x in (-22, -8, 6):
            out += [L([x, 18], [x - 3, 30], color="orange", w=2.5), L([x - 3, 30], [x - 7, 32], color="orange", w=2)]
        out.append(P([[-36, 4], [-28, -12], [-6, -17], [16, -14], [28, -6], [30, 12], [10, 19], [-14, 19], [-32, 14]],
                     closed=True, smooth=True, color=c, fill=fl, shade=True, w=2.8))
        for x in (-24, -12, 0, 12):
            out.append(P([[x, -15], [x + 3, 2], [x, 18]], smooth=True, color=c, w=1.4))
        out += [E([34, 0], 13, 11, color=c, fill=fl, shade=True, w=2.5),
                L([36, -10], [36, -24], color=c, w=2.5), L([42, -8], [46, -21], color=c, w=2.5),
                E([36, -28], 6, 5, color="navy", fill="teal", w=2), E([47, -25], 6, 5, color="navy", fill="teal", w=2),
                C([37, -29], 1.6, color="white", fill="white", w=0.5), C([48, -26], 1.6, color="white", fill="white", w=0.5),
                P([[44, -4], [50, -14], [49, -34]], smooth=True, color="orange", w=1.6),
                P([[32, 10], [42, 22], [30, 30], [20, 28]], smooth=True, color="red", w=4),
                C([20, 28], 7, color="red", fill="lightred", shade=True, w=2.5)]
        return out

    def snail(m):
        """Ốc sên: vỏ xoắn, thân bò, hai râu."""
        c = m or "brown"
        out = [P([[-44, 30], [36, 30], [46, 18], [40, 4], [30, 14], [-30, 22]], closed=True, smooth=True,
                 color="orange", fill="lightyellow", shade=True, w=2.5),
               L([36, 8], [40, -14], color="orange", w=2.2), L([42, 10], [50, -8], color="orange", w=2.2),
               C([40, -16], 3, color="black", fill="black", w=1), C([50, -10], 3, color="black", fill="black", w=1),
               C([-6, -4], 30, color=c, fill="lightbrown", shade=True, w=2.8),
               A([-6, -4], 21, 0, 300, color=c, w=2), A([-4, -2], 13, 300, 600, color=c, w=2),
               C([-3, -2], 5, color=c, fill=c, w=1.5)]
        return out

    def microwave(m):
        """Lò vi sóng để bàn: cửa kính, núm vặn bên phải. icon "microwave_on" = trong lò sáng vàng."""
        on = m == "on"
        return [R(-48, -32, 96, 64, radius=7, color="navy", fill="white", shade=True, w=3),
                R(-40, -24, 58, 48, radius=5, color="navy", fill="lightyellow" if on else "lightblue", w=2.5),
                L([-34, -18], [-22, -6], color="white", w=3), L([-30, -2], [-24, 4], color="white", w=3),
                L([24, -26], [24, 26], color="navy", w=2),
                C([36, -14], 5, color="navy", fill="lightgray", w=2), C([36, 2], 5, color="navy", fill="lightgray", w=2),
                R(30, 12, 12, 8, radius=2, color="navy", fill="lightred", w=1.8),
                L([-38, 32], [-38, 38], color="navy", w=3), L([38, 32], [38, 38], color="navy", w=3)]

    def chocolate(m):
        """Thanh sô-cô-la bóc nửa giấy đỏ (nhìn nghiêng nhẹ); icon "chocolate_melt" = đang chảy."""
        out = [R(-46, -24, 92, 48, radius=5, color="brown", fill="#8a5a33", shade=True, w=3)]
        for x in (-2, 22):
            out.append(L([x, -22], [x, 22], color="#5c3a1e", w=2.5))
        out.append(L([-12, 0], [44, 0], color="#5c3a1e", w=2.5))
        out += [P([[-48, -27], [-10, -27], [-4, -14], [-12, 0], [-4, 14], [-10, 27], [-48, 27]], closed=True,
                  color="red", fill="lightred", shade=True, w=2.8),
                L([-40, -12], [-18, -12], color="white", w=3), L([-40, 0], [-22, 0], color="white", w=3)]
        if m == "melt":
            for x, h in ((4, 16), (18, 26), (34, 12)):
                out.append(P([[x - 5, 22], [x - 4, 22 + h], [x, 26 + h], [x + 4, 22 + h], [x + 5, 22]], smooth=True,
                             closed=True, color="brown", fill="#8a5a33", w=2))
        return out

    def popcorn(m):
        """Hộp bỏng ngô sọc đỏ trắng."""
        out = []
        for x, y, r in ((-22, -16, 11), (-6, -24, 12), (12, -20, 12), (26, -12, 10), (2, -8, 11), (-16, -4, 9),
                        (18, -2, 9)):
            out.append(C([x, y], r, color="orange", fill="lightyellow", w=2.2))
        out.append(P([[-32, 0], [32, 0], [24, 46], [-24, 46]], closed=True, color="red", fill="white", shade=True, w=2.8))
        for x0, x1 in ((-16, -12), (0, 0), (16, 12)):
            out.append(L([x0, 2], [x1, 44], color="red", w=5))
        return out

    def egg(m):
        """Quả trứng; icon "egg_crack" = có vết nứt."""
        out = [E([0, 4], 32, 42, color="brown", fill="#fff4e0", shade=True, w=2.8)]
        if m == "crack":
            out.append(P([[-30, -2], [-16, 6], [-8, -6], [4, 6], [14, -6], [24, 4], [31, -2]], color="brown", w=2.5))
        return out


    # ------------------------------------------------ truyện ma (màu DK không bị đổi thành phấn trên giấy tối)
    DK = "#101012"

    def ghost(m):
        eye = "red" if m == "red" else DK
        return [P([[-30, 44], [-35, 8], [-29, -24], [-15, -42], [0, -47], [15, -42], [29, -24], [35, 8], [30, 44],
                   [20, 33], [10, 46], [0, 33], [-10, 46], [-20, 33]], smooth=True, closed=True, color="gray",
                  fill="white", shade=True),
                E([-12, -16], 6, 9, color=eye, fill=eye), E([12, -16], 6, 9, color=eye, fill=eye),
                E([0, 8], 7, 11, color=DK, fill=DK)]

    def ghost_woman(m):
        """Bóng trắng tóc dài che mặt; m="red" = lộ một con mắt đỏ."""
        out = [P([[-15, -20], [-27, 46], [-13, 40], [0, 48], [13, 40], [27, 46], [15, -20]], closed=True,
                 color="gray", fill="white", shade=True),
               P([[-15, -12], [-29, 16], [-26, 24]], color="gray", w=5),
               P([[15, -12], [29, 16], [26, 24]], color="gray", w=5),
               P([[-15, -36], [-12, -46], [0, -50], [12, -46], [15, -36], [18, 0], [13, 24], [8, 4], [4, 28],
                  [0, 6], [-4, 28], [-8, 4], [-13, 24], [-18, 0]], smooth=True, closed=True, color="gray",
                 fill=DK, w=3)]
        if m == "red":
            out.append(C([5, -27], 3.4, color="red", fill="red"))
        return out

    def old_woman(m):
        """Bà cụ đứng quay lưng, tóc xõa ướt; m="turn" = đầu đã xoay lại (mặt trắng, hốc mắt đen)."""
        out = [P([[-17, -14], [-25, 40], [25, 40], [17, -14], [8, -21], [-8, -21]], closed=True, color="brown",
                 fill="#8a6a4e", shade=True),
               L([-12, 40], [-12, 48], color="gray", w=5), L([12, 40], [12, 48], color="gray", w=5),
               C([0, -32], 14, color="gray", fill="lightgray")]
        if m == "turn":
            out += [E([3, -31], 10, 12, color="gray", fill="white", w=3),
                    E([-1, -34], 2.6, 3.6, color=DK, fill=DK), E([8, -34], 2.6, 3.6, color=DK, fill=DK),
                    A([3.5, -29], 6, 20, 160, color="red", w=2.5),
                    P([[-13, -38], [-16, -12], [-12, 8]], smooth=True, color="lightgray", w=5)]
        else:
            out += [P([[-14, -36], [-16, -10], [-11, 8], [-7, -6], [-3, 12], [1, -6], [5, 10], [9, -6], [13, 6],
                       [16, -12], [14, -36]], smooth=True, closed=True, color="gray", fill="lightgray", w=3),
                    L([-6, -30], [-6, -4], color="gray", w=2), L([2, -32], [2, -2], color="gray", w=2),
                    L([9, -30], [9, -6], color="gray", w=2)]
        out.append(D([[-9, 18], [3, 24], [11, 15], [-2, 34]], 2.2, color="lightblue"))
        return out

    def candle(m):
        return [C([0, -26], 21, color="yellow", w=2),
                R(-9, -8, 18, 50, color="gray", fill="lightyellow", shade=True),
                P([[-9, 0], [-5, 10], [-2, 0]], color="gray", w=2.5),
                L([0, -8], [0, -15], color="brown", w=3),
                P([[0, -41], [8, -25], [4, -14], [-4, -14], [-8, -25]], smooth=True, closed=True, color="orange",
                  fill="yellow"),
                E([0, 43], 17, 4, color="gray", fill="lightgray", w=3)]

    def dead_tree(m):
        c = "brown"
        return [P([[-8, 48], [-5, 10], [-9, -12], [-3, -14], [0, 4], [4, -18], [9, -16], [6, 12], [9, 48]],
                  closed=True, color=c, fill="#6e5440", shade=True),
                P([[-7, -10], [-22, -26], [-34, -28]], color=c, w=5), P([[-22, -26], [-26, -42]], color=c, w=4),
                P([[-30, -27], [-42, -18]], color=c, w=3),
                P([[6, -16], [18, -34], [34, -40]], color=c, w=5), P([[18, -34], [16, -48]], color=c, w=4),
                P([[28, -38], [42, -30]], color=c, w=3),
                P([[0, -12], [-2, -36], [-10, -46]], color=c, w=4), P([[-2, -36], [6, -46]], color=c, w=3),
                P([[-8, 48], [-18, 50]], color=c, w=4), P([[9, 48], [20, 50]], color=c, w=4)]

    def bamboo(m):
        out = []
        for x, top, lean in ((-24, -42, -8), (0, -50, 3), (24, -38, 10)):
            out.append(P([[x, 48], [x + lean * 0.35, 0], [x + lean, top]], smooth=True, color="green", w=6))
            for t in (0.3, 0.55, 0.8):
                yy = 48 + (top - 48) * t
                xx = x + lean * t * t
                out.append(L([xx - 4, yy], [xx + 4, yy], color="lightgreen", w=3))
            out += [P([[x + lean, top], [x + lean + 14, top + 5]], color="green", w=3),
                    P([[x + lean, top + 4], [x + lean - 13, top + 10]], color="green", w=3),
                    P([[x + lean * 0.6, top + 26], [x + lean * 0.6 + 13, top + 22]], color="green", w=3)]
        return out

    def old_house(m):
        """Nhà cổ ba gian mái ngói; m="lit" = cửa sổ sáng đèn."""
        win = "yellow" if m == "lit" else DK
        out = [R(-40, -6, 80, 46, color="black", fill="#8f7a60", shade=True),
               P([[-50, -4], [-36, -34], [36, -34], [50, -4]], closed=True, color="brown", fill="#6b3f33"),
               L([-40, -14], [40, -14], color="brown", w=2.5), L([-38, -24], [38, -24], color="brown", w=2.5),
               R(-9, 8, 18, 32, color="black", fill=DK, w=4),
               R(-32, 8, 15, 16, color="black", fill=win, w=4), L([-24.5, 8], [-24.5, 24], w=2.5),
               L([-32, 16], [-17, 16], w=2.5),
               R(17, 8, 15, 16, color="black", fill=win, w=4), L([24.5, 8], [24.5, 24], w=2.5),
               L([17, 16], [32, 16], w=2.5),
               L([-48, 41], [48, 41], color="black", w=4)]
        return out

    def door(m):
        """Cửa gỗ; m="open" = hé mở, "eyes" = hé mở có mắt đỏ."""
        out = [R(-28, -50, 56, 98, color="brown", fill=DK, w=6)]
        if m in ("open", "eyes"):
            out += [P([[-24, -46], [-2, -38], [-2, 40], [-24, 47]], closed=True, color="brown", fill="#7a5236"),
                    C([-7, 2], 2.4, color="yellow", fill="yellow")]
            if m == "eyes":
                out += [C([9, -18], 3, color="red", fill="red"), C([19, -18], 3, color="red", fill="red")]
        else:
            out += [R(-24, -46, 48, 93, color="brown", fill="#7a5236", shade=True),
                    R(-17, -38, 34, 32, color="brown", w=3), R(-17, 2, 34, 36, color="brown", w=3),
                    C([17, 0], 2.8, color="yellow", fill="yellow")]
        return out

    def window(m):
        """Cửa sổ; m: None tối, "lit" sáng đèn, "hand" in bàn tay ướt, "face" có mặt trắng nhìn vào."""
        glass = "lightyellow" if m == "lit" else "#1a2a3c"
        out = [R(-36, -40, 72, 80, color="brown", fill=glass, w=6)]
        if m == "hand":
            out += [E([10, 14], 9, 10, color="lightblue", fill="lightblue", w=2)]
            out += [L([10 + dx, 6], [10 + ex, ey], color="lightblue", w=4.5)
                    for dx, ex, ey in ((-7, -11, -8), (-3, -4, -13), (2, 3, -14), (6, 10, -11))]
            out += [L([19, 16], [26, 10], color="lightblue", w=4.5),
                    L([8, 24], [7, 36], color="lightblue", w=2.5), L([13, 24], [14, 32], color="lightblue", w=2.5)]
        if m == "face":
            out += [E([14, -10], 13, 17, color="gray", fill="white", w=3),
                    E([9, -14], 3, 4.5, color=DK, fill=DK), E([19, -14], 3, 4.5, color=DK, fill=DK),
                    E([14, 0], 3.5, 5, color=DK, fill=DK)]
        out += [L([0, -40], [0, 40], color="brown", w=5), L([-36, 0], [36, 0], color="brown", w=5),
                R(-42, 40, 84, 7, color="brown", fill="#7a5236", w=4)]
        return out

    def well(m):
        """Giếng cổ; m: "hand" có bàn tay trắng bám miệng giếng, "eyes" có mắt đỏ trong lòng giếng."""
        out = [L([-30, -12], [-30, -46], color="brown", w=6), L([30, -12], [30, -46], color="brown", w=6),
               L([-36, -46], [36, -46], color="brown", w=6), L([0, -46], [0, -18], color="lightbrown", w=3),
               P([[-34, -10], [-34, 36], [-18, 45], [0, 47], [18, 45], [34, 36], [34, -10]], closed=True,
                 color="gray", fill="#8d8f8a", shade=True),
               L([-34, 6], [34, 6], color="gray", w=2.5), L([-33, 22], [33, 22], color="gray", w=2.5),
               L([-16, 6], [-16, 22], color="gray", w=2.5), L([12, 6], [12, 22], color="gray", w=2.5),
               L([-2, 22], [-2, 44], color="gray", w=2.5), L([22, 22], [22, 40], color="gray", w=2.5),
               L([-24, 22], [-24, 40], color="gray", w=2.5),
               E([0, -10], 34, 12, color="gray", fill="lightgray", w=5),
               E([0, -10], 25, 8, color="gray", fill=DK, w=3),
               D([[-30, -4], [-22, 2], [26, -2], [31, -7], [-8, 3], [14, 3], [-33, 14], [30, 30]], 2.8, color="green")]
        if m == "eyes":
            out += [C([-6, -10], 2.6, color="red", fill="red"), C([6, -10], 2.6, color="red", fill="red")]
        if m == "hand":
            out += [P([[-12, -8], [-14, -20], [-10, -21], [-8, -12], [-7, -24], [-3, -24], [-3, -12], [0, -23],
                       [4, -22], [2, -11], [6, -18], [9, -16], [5, -5], [-6, -2]], closed=True, color="gray",
                      fill="white", w=3)]
        return out

    def hand(m):
        """Bàn tay trắng bệch vươn lên."""
        return [P([[-10, 48], [-12, 14], [-24, -2], [-31, -16], [-25, -20], [-16, -8], [-17, -38], [-10, -40],
                   [-7, -12], [-4, -46], [4, -46], [5, -12], [10, -42], [17, -40], [15, -8], [21, -30], [28, -27],
                   [22, 4], [12, 18], [10, 48]], closed=True, color="gray", fill="white", shade=True),
                L([-4, 26], [-2, 40], color="lightblue", w=3), L([5, 22], [5, 30], color="lightblue", w=3)]

    def footprint(m):
        c = m or "lightblue"
        out = []
        for dx, dy, s in ((-18, 12, 1), (18, -14, -1)):
            out += [E([dx, dy + 6], 9, 16, color=c, fill=c, w=2),
                    D([[dx - 8, dy - 13], [dx - 3, dy - 16], [dx + 3, dy - 16], [dx + 8, dy - 13]], 3, color=c)]
        return out

    def bed(m):
        return [R(-48, -24, 8, 54, color="brown", fill="#7a5236", shade=True),
                R(40, -2, 8, 32, color="brown", fill="#7a5236"),
                R(-40, 6, 80, 16, color="gray", fill="white", shade=True),
                E([-28, 0], 11, 6, color="gray", fill="white", w=3),
                P([[-14, 6], [-12, -8], [10, -12], [36, -6], [40, 6]], closed=True, smooth=True, color="blue",
                  fill=m or "lightblue", shade=True),
                L([-44, 30], [-44, 40], color="brown", w=5), L([44, 30], [44, 40], color="brown", w=5)]

    def incense(m):
        return [P([[-22, 10], [-18, 34], [18, 34], [22, 10]], closed=True, color="brown", fill="#b08a4a", shade=True),
                E([0, 10], 22, 6, color="brown", fill="lightbrown", w=3),
                L([-8, 8], [-12, -24], color="red", w=3), L([0, 8], [0, -28], color="red", w=3),
                L([8, 8], [12, -24], color="red", w=3),
                D([[-12, -25], [0, -29], [12, -25]], 2.6, color="orange"),
                P([[-12, -29], [-16, -36], [-10, -42], [-14, -49]], smooth=True, color="lightgray", w=2.5),
                P([[0, -33], [4, -39], [-2, -44], [2, -50]], smooth=True, color="lightgray", w=2.5),
                P([[12, -29], [16, -36], [11, -42], [15, -48]], smooth=True, color="lightgray", w=2.5)]

    def portrait(m):
        """Di ảnh bà cụ trong khung."""
        return [R(-30, -40, 60, 80, color="brown", fill="#d8d2c4", w=7),
                P([[-20, 34], [-16, 12], [0, 6], [16, 12], [20, 34]], closed=True, color="gray", fill="#8a6a4e", w=3),
                C([0, -8], 14, color="gray", fill="white", w=3),
                P([[-14, -10], [-12, -22], [0, -26], [12, -22], [14, -10]], smooth=True, color="gray", w=5),
                C([0, -27], 5, color="gray", fill="lightgray", w=3),
                D([[-5, -9], [5, -9]], 1.8, color=DK), A([0, -5], 6, 30, 150, color=DK, w=2),
                P([[30, -40], [14, -40], [30, -24]], closed=True, color=DK, fill=DK, w=2)]

    def bat(m):
        return [P([[-6, -4], [-22, -18], [-46, -10], [-40, 2], [-30, -2], [-24, 8], [-14, 2], [-6, 10]],
                  closed=True, color="gray", fill=DK, w=3),
                P([[6, -4], [22, -18], [46, -10], [40, 2], [30, -2], [24, 8], [14, 2], [6, 10]],
                  closed=True, color="gray", fill=DK, w=3),
                E([0, 2], 8, 12, color="gray", fill=DK, w=3),
                P([[-6, -8], [-7, -17], [-2, -11]], color="gray", w=3), P([[6, -8], [7, -17], [2, -11]], color="gray", w=3),
                D([[-3, -2], [3, -2]], 1.8, color="red")]

    def bucket(m):
        return [L([0, -50], [0, -22], color="lightbrown", w=3), A([0, -8], 16, 180, 360, color="gray", w=4),
                P([[-18, -8], [-13, 30], [13, 30], [18, -8]], closed=True, color="gray", fill="lightgray", shade=True),
                E([0, -8], 18, 5, color="gray", fill="lightblue", w=3),
                D([[-6, 38], [4, 44], [9, 36]], 2.4, color="lightblue")]

    def red_eyes(m):
        out = []
        for dx in (-22, 22):
            out += [P([[dx - 17, 0], [dx, -10], [dx + 17, 0], [dx, 9]], smooth=True, closed=True, color="red",
                      fill="red", w=3),
                    E([dx, 0], 3, 8, color=DK, fill=DK)]
        return out

    def pale_face(m):
        """Khuôn mặt trắng bệch tóc dài, hốc mắt đen; m="smile" = miệng cười rộng."""
        out = [P([[-22, -30], [-16, -44], [0, -49], [16, -44], [22, -30], [27, 20], [22, 46], [16, 20], [16, -12],
                  [-16, -12], [-16, 20], [-22, 46], [-27, 20]], smooth=True, closed=True, color="gray", fill=DK, w=3),
               E([0, -6], 17, 24, color="gray", fill="white", shade=True, w=3),
               E([-7, -12], 4, 6, color=DK, fill=DK), E([7, -12], 4, 6, color=DK, fill=DK)]
        if m == "smile":
            out += [P([[-10, 4], [-5, 11], [0, 12], [5, 11], [10, 4]], smooth=True, color="red", w=3.5)]
        else:
            out += [E([0, 8], 3.5, 5.5, color=DK, fill=DK)]
        return out

    icons = {
        # truyện ma
        "ghost": ghost, "ghost_red": lambda m: ghost("red"), "ghost_woman": ghost_woman, "old_woman": old_woman,
        "old_woman_turn": lambda m: old_woman("turn"), "candle": candle, "dead_tree": dead_tree, "bamboo": bamboo,
        "old_house": old_house, "door": door, "door_open": lambda m: door("open"), "door_eyes": lambda m: door("eyes"),
        "window": window, "window_hand": lambda m: window("hand"), "window_face": lambda m: window("face"),
        "window_lit": lambda m: window("lit"), "well": well, "well_hand": lambda m: well("hand"),
        "well_eyes": lambda m: well("eyes"), "hand": hand, "footprint": footprint, "bed": bed, "incense": incense,
        "portrait": portrait, "bat": bat, "bucket": bucket, "red_eyes": red_eyes, "pale_face": pale_face,
        "pale_face_smile": lambda m: pale_face("smile"),
        "mantis_shrimp": mantis_shrimp, "snail": snail, "microwave": microwave, "chocolate": chocolate,
        "popcorn": popcorn, "egg": egg, "microwave_on": lambda m: microwave("on"),
        "chocolate_melt": lambda m: chocolate("melt"), "egg_crack": lambda m: egg("crack"),
        "bristlecone": bristlecone, "tree_rings": tree_rings,
        "diamond": diamond, "pencil": pencil, "tardigrade": tardigrade, "tardigrade_tun": tardigrade_tun,
        # vũ trụ
        "sun": sun, "moon": moon, "star": star, "planet": planet, "venus": venus, "earth": earth, "galaxy": galaxy,
        "blackhole": blackhole, "comet": comet, "meteor": meteor, "satellite": satellite, "aurora": aurora,
        "rocket": rocket, "telescope": telescope, "voyager": voyager, "golden_record": golden_record,
        # khoa học
        "atom": atom, "dna": dna, "flask": flask, "microscope": microscope, "magnet": magnet, "molecule": molecule,
        "gear": gear, "chart": chart, "bulb": bulb, "thermometer": thermometer, "magnifier": magnifier,
        # cơ thể, sự sống
        "heart": heart, "cell": cell, "virus": virus, "palm": palm, "bacteria": bacteria, "bloodcell": bloodcell, "brain": brain,
        "eye": eye, "bone": bone, "skull": skull, "tree": tree,
        "person": lambda m: person_parts(m), "person_wow": lambda m: person_parts(m, "wow", "up"),
        "person_sad": lambda m: person_parts(m, "sad", "out"),
        "person_think": lambda m: person_parts(m, "think", "think"),
        "person_point": lambda m: person_parts(m, "happy", "point"),
        "scientist": lambda m: person_parts(m, "happy", "point", coat=True), "crowd": crowd,
        # thiên nhiên
        "cloud": cloud, "lightning": lightning, "fire": fire, "drop": drop, "mountain": mountain, "wave": wave,
        "volcano": volcano, "snowflake": snowflake,
        # biển
        "shark": shark, "fish": fish, "iceberg": iceberg,
        # động vật, đo lường
        "elephant": elephant, "scale": scale, "mosquito": mosquito, "snake": snake,
        "ant": ant, "ants_swarm": ants_swarm, "bird": bird, "ant_nest": ant_nest,
        "wombat": wombat, "poop_cube": poop_cube, "wombat_gut": wombat_gut,
        # đồ vật
        "house": house, "city": city, "factory": factory, "pylon": pylon, "tower": tower, "eiffel": eiffel, "plane": plane, "car": car,
        "phone": phone, "laptop": laptop, "wifi": wifi, "book": book, "clock": clock, "calendar": calendar,
        "battery": battery, "coin": coin, "money": money, "shield": shield,
        # thuốc, đồ ăn
        "pill": pill, "juice": juice, "grapefruit": grapefruit, "enzyme": enzyme,
        # ký hiệu, trang trí
        "question": question, "warning": warning, "check": check, "cross": cross, "sparkle": sparkle,
        "speedlines": speedlines, "boom": boom, "sound": sound,
        "mars": mars, "ship": ship, "submarine": submarine, "reflector": reflector, "finger": finger,
        "banana": banana, "radiation": radiation, "xray": xray, "moss": moss, "dinosaur": dinosaur, "like": like,
    }
    return icons
