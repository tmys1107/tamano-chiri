import json, math, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Polygon

FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FONTB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
fm.fontManager.addfont(FONT); fm.fontManager.addfont(FONTB)
plt.rcParams["font.family"] = "Noto Sans CJK JP"

A = json.load(open(sys.argv[1]))
OUT = sys.argv[2]
KIND = sys.argv[3] if len(sys.argv) > 3 else "qa"
ONLY = None
K = math.cos(math.radians(34.5))
def xy(lat, lon): return (lon * K, lat)

ST = {"本署": (34.5202778, 133.9284391), "西分署": (34.4735895, 133.9099998), "東分署": (34.54819, 133.98287)}
ORDER = ["本署", "東分署", "西分署"]
RED = "#e5322d"
CIRC = "①②③④⑤⑥⑦⑧⑨⑩"

def number(areas):
    # 北から南へ帯状に、帯の中は西から東へ（名前順にならないように）
    band = 0.012
    s = sorted(areas, key=lambda a: (-math.floor(a["c"][0] / band), a["c"][1]))
    return {a["id"]: i + 1 for i, a in enumerate(s)}

from matplotlib.path import Path
from matplotlib.patches import Rectangle

def main_ring(a): return max(a["p"], key=len)

def small(a):
    r = main_ring(a); la = [p[0] for p in r]; lo = [p[1] for p in r]
    return math.hypot((max(la)-min(la))*111, (max(lo)-min(lo))*91) < 1.05

INSETS = {
    "本署": [["宇野1丁目","宇野2丁目","宇野3丁目","宇野4丁目","宇野5丁目","宇野7丁目","宇野8丁目","築港1丁目","築港2丁目"],
             ["東紅陽台1丁目","東紅陽台2丁目"]],
    "西分署": [["日比1丁目","日比3丁目","日比4丁目","日比5丁目","明神町","羽根崎町","御崎1丁目","御崎2丁目","向日比1丁目"],
              ["玉2丁目","玉4丁目","奥玉1丁目","玉1丁目"],
              ["和田4丁目","和田5丁目","和田6丁目"]],
    "東分署": [],
}
def clusters(targets, sta):
    by = {a["n"]: a for a in targets}
    return [[by[n] for n in g] for g in INSETS.get(sta, [])]  # noqa

def bbox_of(areas, pad=0.0):
    xs, ys = [], []
    for a in areas:
        for lat, lon in main_ring(a):
            x, y = xy(lat, lon); xs.append(x); ys.append(y)
    return [min(xs)-pad, max(xs)+pad, min(ys)-pad, max(ys)+pad]

def fit(ax, b):
    x0, x1, y0, y1 = b
    bb = ax.get_position(); fw, fh = ax.figure.get_size_inches()
    asp = (bb.height * fh) / (bb.width * fw)
    w, h = x1 - x0, y1 - y0
    if h / w < asp:
        d = w * asp - h; y0 -= d / 2; y1 += d / 2
    else:
        d = h / asp - w; x0 -= d / 2; x1 += d / 2
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    return x0, x1, y0, y1

def draw_polys(ax, ids, lw=0.9):
    for a in A:
        mine = a["id"] in ids
        for r in a["p"]:
            pts = [xy(lat, lon) for lat, lon in r]
            ax.add_patch(Polygon(pts, closed=True,
                                 facecolor="#ffffff" if mine else "#e6e6e6",
                                 edgecolor="#222" if mine else "#b0b0b0",
                                 linewidth=lw if mine else 0.4, zorder=2 if mine else 1))

def label(ax, a, n, answer, fs):
    x, y = xy(*a["c"])
    if answer:
        ax.text(x, y, f"{n}\n{a['n']}", ha="center", va="center", fontsize=fs*0.85,
                color="#111", zorder=5, linespacing=1.0,
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.8))
    else:
        ax.text(x, y, str(n), ha="center", va="center", fontsize=fs, fontweight="bold",
                color="#111", zorder=5,
                bbox=dict(boxstyle="circle,pad=0.18", fc="white", ec="#111", lw=0.6))

def station(ax, sta, fs=8):
    sx, sy = xy(*ST[sta])
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
    if not (x0 < sx < x1 and y0 < sy < y1): return
    ax.plot(sx, sy, marker="*", ms=13, color=RED, mec="white", mew=0.8, zorder=6)
    ax.annotate(sta, (sx, sy), xytext=(7, 4), textcoords="offset points", fontsize=fs,
                color=RED, fontweight="bold", zorder=6,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))

def draw_map(ax, sta, targets, num, answer):
    ids = {a["id"] for a in targets}
    b = bbox_of(targets)
    mx, my = (b[1]-b[0])*0.04, (b[3]-b[2])*0.04
    x0, x1, y0, y1 = fit(ax, [b[0]-mx, b[1]+mx, b[2]-my, b[3]+my])
    for s_ in ax.spines.values(): s_.set_linewidth(0.8)
    draw_polys(ax, ids)
    W, H = x1 - x0, y1 - y0
    # 地図上の対象区域の占有マスク（拡大図の置き場所探し用）
    import numpy as np
    gx, gy = np.meshgrid(np.linspace(x0, x1, 80), np.linspace(y0, y1, 110))
    pts = np.c_[gx.ravel(), gy.ravel()]
    occ = np.zeros(len(pts), bool)
    for a in targets:
        for r in a["p"]:
            occ |= Path([xy(lat, lon) for lat, lon in r]).contains_points(pts)
    occ = occ.reshape(gx.shape)
    in_inset = {}
    used = []
    letters = "ABC"
    for gi, g in enumerate(clusters(targets, sta)):
        gb = bbox_of(g, pad=0.0)
        gb = bbox_of(g, pad=0.0012)
        members = [a for a in targets if a["id"] not in in_inset and
                   gb[0] < xy(*a["c"])[0] < gb[1] and gb[2] < xy(*a["c"])[1] < gb[3]]
        gb = [max(gb[0], x0), min(gb[1], x1), max(gb[2], y0), min(gb[3], y1)]
        for a in members: in_inset[a["id"]] = letters[gi]
        gw, gh = gb[1]-gb[0], gb[3]-gb[2]
        # 拡大率：最大で地図幅の46%・高さの40%
        z = min(0.42*W/gw, 0.36*H/gh, 4.5)
        iw, ih = gw*z/W, gh*z/H   # 軸に対する割合
        best = None
        for fx in np.linspace(0.01, 0.99-iw, 15):
            for fy in np.linspace(0.01, 0.99-ih, 15):
                r_ = (fx, fy, fx+iw, fy+ih)
                if any(not (r_[2] < u[0] or r_[0] > u[2] or r_[3] < u[1] or r_[1] > u[3]) for u in used): continue
                # 自分の元領域と重ならない
                ox0, ox1 = (gb[0]-x0)/W, (gb[1]-x0)/W
                oy0, oy1 = (gb[2]-y0)/H, (gb[3]-y0)/H
                if not (r_[2] < ox0 or r_[0] > ox1 or r_[3] < oy0 or r_[1] > oy1): continue
                i0, i1 = int(fx*79), int((fx+iw)*79)
                j0, j1 = int(fy*109), int((fy+ih)*109)
                cost = occ[j0:j1+1, i0:i1+1].mean()
                for a in targets:
                    if a in members: continue
                    lx, ly = xy(*a["c"]); lx = (lx-x0)/W; ly = (ly-y0)/H
                    if r_[0]-0.02 < lx < r_[2]+0.02 and r_[1]-0.02 < ly < r_[3]+0.02: cost += 1
                sx_, sy_ = xy(*ST[sta]); sx_ = (sx_-x0)/W; sy_ = (sy_-y0)/H
                if r_[0]-0.03 < sx_ < r_[2]+0.03 and r_[1]-0.03 < sy_ < r_[3]+0.03: cost += 1
                if fx < 0.25 and fy < 0.08: cost += 0.3   # 縮尺の位置
                if fx+iw > 0.9 and fy+ih > 0.88: cost += 0.3  # 方位
                if best is None or cost < best[0]: best = (cost, r_)
        r_ = best[1]; used.append(r_)
        # 元の場所に破線枠
        ax.add_patch(Rectangle((gb[0], gb[2]), gw, gh, fill=False, ls="--", lw=1.0, ec=RED, zorder=7))
        ax.text(gb[1], gb[2], f"拡大図{letters[gi]} ", fontsize=8, color=RED, fontweight="bold",
                va="top", ha="right", zorder=7,
                bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none", alpha=0.85))
        bb = ax.get_position()
        iax = ax.figure.add_axes([bb.x0 + r_[0]*bb.width, bb.y0 + r_[1]*bb.height, iw*bb.width, ih*bb.height])
        fit(iax, gb)
        for s_ in iax.spines.values(): s_.set_edgecolor(RED); s_.set_linewidth(1.4)
        draw_polys(iax, ids, lw=1.0)
        for a in members: label(iax, a, num[a["id"]], answer, 8 if not answer else 8.2)
        station(iax, sta)
        iax.text(0.02, 0.98, f"拡大図{letters[gi]}", transform=iax.transAxes, fontsize=9,
                 fontweight="bold", color=RED, va="top", zorder=8,
                 bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none"))
    for a in targets:
        if a["id"] in in_inset: continue
        label(ax, a, num[a["id"]], answer, 7)
    station(ax, sta)
    ax.annotate("N", xy=(0.955, 0.965), xytext=(0.955, 0.895), xycoords="axes fraction",
                ha="center", va="center", fontsize=9, fontweight="bold",
                arrowprops=dict(arrowstyle="-|>", color="#111", lw=1.2))
    km = 1.0
    bx, by = x0 + W * 0.03, y0 + H * 0.025
    L = km / 111.0  # x座標は lon*K なので東西1km ≒ 1/111
    ax.plot([bx, bx + L], [by, by], color="#111", lw=2.5, solid_capstyle="butt", zorder=6)
    ax.text(bx + L / 2, by + H * 0.012, f"{km:g} km", ha="center", va="bottom", fontsize=7)

def page(pdf, sta, answer):
    targets = [a for a in A if a["a"] == sta]
    num = number(targets)
    fig = plt.figure(figsize=(8.27, 11.69))
    title = f"行政区分パズル　{sta}管内" + ("　【解答】" if answer else "")
    fig.text(0.06, 0.957, title, fontsize=17, fontweight="bold", color=RED if answer else "#111")
    fig.text(0.06, 0.937, f"地図の番号の町名（町丁目）を答えなさい。全{len(targets)}区域　灰色は他の管内　★は署所" + ("　赤い破線の範囲は拡大図に番号あり" if INSETS.get(sta) else ""),
             fontsize=9, color="#444")
    if not answer:
        fy = 0.912
        fig.text(0.06, fy, "実施日　　　月　　　日", fontsize=10)
        fig.text(0.36, fy, "氏名", fontsize=10)
        fig.add_artist(plt.Line2D([0.41, 0.70], [fy-0.004, fy-0.004], lw=0.6, color="#111"))
        fig.text(0.74, fy, "得点", fontsize=10)
        fig.text(0.94, fy, f"／ {len(targets)}", fontsize=10, ha="right")
        fig.add_artist(plt.Line2D([0.79, 0.88], [fy-0.004, fy-0.004], lw=0.6, color="#111"))
    n = len(targets)
    cols = 3 if n <= 33 else 4
    rows = math.ceil(n / cols)
    row_h = 0.0215
    table_h = rows * row_h + 0.015
    map_top, map_bot = 0.895, 0.045 + table_h + 0.01
    ax = fig.add_axes([0.06, map_bot, 0.88, map_top - map_bot])
    draw_map(ax, sta, targets, num, answer)
    order = sorted(targets, key=lambda a: num[a["id"]])
    cw = 0.88 / cols
    for i, a in enumerate(order):
        c, r = divmod(i, rows)
        x = 0.06 + c * cw
        y = map_bot - 0.025 - r * row_h
        k = num[a["id"]]
        fig.text(x, y, f"{k:>2}", fontsize=9.5, fontweight="bold", ha="left", va="baseline")
        if answer:
            fig.text(x + 0.032, y, a["n"], fontsize=9.5, va="baseline")
        fig.add_artist(plt.Line2D([x + 0.03, x + cw - 0.015], [y - 0.004, y - 0.004],
                                  lw=0.5, color="#888"))
    fig.text(0.94, 0.018, "出典：e-Stat 国勢調査2020 小地域境界を加工　玉野市消防 地理トレーニング",
             fontsize=6.5, color="#888", ha="right")
    pdf.savefig(fig); plt.close(fig)

with PdfPages(OUT) as pdf:
    for sta in ORDER:
        if ONLY and sta != ONLY: continue
        if "q" in KIND: page(pdf, sta, False)
        if "a" in KIND: page(pdf, sta, True)
