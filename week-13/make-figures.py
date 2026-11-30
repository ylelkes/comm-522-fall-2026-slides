"""Generate Week 13 figures: simulated file drawer, funnel plots, p-hacking,
p-curves, and the winner's curse. Every figure is a simulation with a fixed
seed, so the numbers quoted in the notes are reproducible.

Run from anywhere: python3 week-13/make-figures.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from math import exp, lgamma, sqrt, pi

# --- numpy-only stand-ins for scipy.stats (no scipy in this environment) ---
_SF_CACHE = {}


def t_sf(t, df):
    """Upper-tail probability of Student's t, via a cached numerical table."""
    if df not in _SF_CACHE:
        x = np.linspace(0, 40, 400001)
        c = exp(lgamma((df + 1) / 2) - lgamma(df / 2)) / sqrt(df * pi)
        pdf = c * (1 + x**2 / df) ** (-(df + 1) / 2)
        cdf_tail = np.cumsum(pdf[::-1])[::-1] * (x[1] - x[0])
        _SF_CACHE[df] = (x, cdf_tail)
    x, tail = _SF_CACHE[df]
    return np.interp(np.abs(t), x, tail, right=0.0)


def norm_sf(z):
    return t_sf(z, 10**6)


def ttest_p(a, b, axis=-1):
    """Two-sided pooled-variance two-sample t-test p-value."""
    na, nb = a.shape[axis], b.shape[axis]
    va, vb = a.var(axis, ddof=1), b.var(axis, ddof=1)
    sp2 = ((na - 1) * va + (nb - 1) * vb) / (na + nb - 2)
    t = (a.mean(axis) - b.mean(axis)) / np.sqrt(sp2 * (1 / na + 1 / nb))
    return 2 * t_sf(t, na + nb - 2)

OUT = Path(__file__).resolve().parent / "assets"
OUT.mkdir(exist_ok=True)
PREVIEW = Path("/tmp/w13")
PREVIEW.mkdir(exist_ok=True)

NAVY, RUST, GOLD = "#18324a", "#b24a3c", "#d5aa55"
DATA_BLUE = "#1f6aa5"  # validated against RUST on the paper surface (CVD dE 16)
INK, PAPER, MUTED, LINE = "#18232d", "#f7f4ee", "#62717d", "#c8c2b7"
HIDDEN = "#b9b3a8"

plt.rcParams.update({
    "font.family": ["Aptos", "Helvetica Neue", "Arial", "DejaVu Sans"],
    "font.size": 15,
    "svg.fonttype": "none",
    "axes.edgecolor": MUTED,
    "axes.labelcolor": INK,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
})

STATS = {}  # numbers echoed for the speaker notes


def save(fig, name):
    fig.savefig(OUT / name, format="svg", transparent=True, bbox_inches="tight")
    fig.savefig(PREVIEW / name.replace(".svg", ".png"), dpi=70, bbox_inches="tight", facecolor=PAPER)
    plt.close(fig)


def style(ax):
    ax.set_facecolor("none")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.grid(axis="y", color=LINE, lw=0.6, alpha=0.6)
    ax.set_axisbelow(True)


rng = np.random.default_rng(522)

# ===================================================================== 1. The file drawer
# 2,000 two-group studies, n = 20 per group, true effect d = 0.2.
TRUE_D, N_PER, K = 0.2, 20, 2000
a = rng.normal(TRUE_D, 1, (K, N_PER))
b = rng.normal(0, 1, (K, N_PER))
sp = np.sqrt((a.var(1, ddof=1) + b.var(1, ddof=1)) / 2)
d_hat = (a.mean(1) - b.mean(1)) / sp
p = ttest_p(a, b, axis=1)
published = (p < 0.05) & (d_hat > 0)
STATS["drawer_power"] = published.mean()
STATS["drawer_mean_all"] = d_hat.mean()
STATS["drawer_mean_pub"] = d_hat[published].mean()

fig, ax = plt.subplots(figsize=(11, 4.6)); style(ax)
bins = np.linspace(-1.2, 1.6, 57)
ax.hist(d_hat[~published], bins=bins, color=HIDDEN, edgecolor=PAPER, lw=1.2)
ax.hist(d_hat[published], bins=bins, color=RUST, edgecolor=PAPER, lw=1.2)
ax.axvline(TRUE_D, color=NAVY, lw=2.2)
ax.axvline(STATS["drawer_mean_pub"], color=RUST, lw=2.2, ls="--")
top = ax.get_ylim()[1]
ax.text(TRUE_D - 0.06, top * 0.97, f"True effect\nd = {TRUE_D:.1f}", ha="right", va="top", fontsize=14, color=INK)
ax.text(STATS["drawer_mean_pub"] + 0.04, top * 0.97,
        f"Average published\nd = {STATS['drawer_mean_pub']:.2f}", ha="left", va="top", fontsize=14, color=INK)
ax.text(-1.15, top * 0.55, f"File drawer\n{(~published).mean():.0%} of studies\n(p ≥ .05)", fontsize=14, color=MUTED)
ax.text(1.05, top * 0.35, f"Published\n{published.mean():.0%} of studies\n(p < .05)", fontsize=14, color=RUST, fontweight="bold")
ax.set_xlabel("Estimated effect size (Cohen's d) in each study")
ax.set_ylabel("Number of studies")
save(fig, "file-drawer.svg")

# ===================================================================== 2. Funnel plots
# 80 studies, mostly small; same true effect d = 0.2.
k = 80
n_grp = np.round(np.exp(rng.uniform(np.log(10), np.log(160), k))).astype(int)
se = np.sqrt(2 / n_grp + TRUE_D**2 / (4 * n_grp))
est = rng.normal(TRUE_D, se)
z = est / se
# small studies survive only if significant; large studies get published regardless
pub_rule = (z > 1.96) | (n_grp > 110)
STATS["funnel_k"] = k
STATS["funnel_pub_k"] = int(pub_rule.sum())


def meta_mean(e, s):
    w = 1 / s**2
    return (w * e).sum() / w.sum()


STATS["funnel_mean_all"] = meta_mean(est, se)
STATS["funnel_mean_pub"] = meta_mean(est[pub_rule], se[pub_rule])
SE_MAX = se.max() * 1.05


def funnel(ax, show_hidden, title):
    style(ax); ax.grid(False)
    yy = np.linspace(0, SE_MAX, 50)
    ax.fill_betweenx(yy, TRUE_D - 1.96 * yy, TRUE_D + 1.96 * yy, color=LINE, alpha=0.35, lw=0)
    ax.plot(1.96 * yy, yy, color=MUTED, lw=1.2, ls=":")
    ax.axvline(TRUE_D, color=NAVY, lw=1.8)
    if show_hidden:
        ax.scatter(est, se, s=70, color=DATA_BLUE, edgecolor=PAPER, lw=1.5, zorder=3)
    else:
        ax.scatter(est[~pub_rule], se[~pub_rule], s=70, facecolor="none", edgecolor=HIDDEN, lw=1.5, zorder=2)
        ax.scatter(est[pub_rule], se[pub_rule], s=70, color=RUST, edgecolor=PAPER, lw=1.5, zorder=3)
        ax.axvline(STATS["funnel_mean_pub"], color=RUST, lw=1.8, ls="--")
    ax.set_ylim(SE_MAX, 0)  # small standard errors (big studies) at the top
    ax.set_xlim(-1.0, 1.6)
    ax.set_xlabel("Estimated effect (d)")
    ax.set_ylabel("Standard error  (big studies at top)")
    ax.set_title(title, fontsize=16, color=NAVY, loc="left")


fig, axes = plt.subplots(1, 2, figsize=(14, 5.6))
funnel(axes[0], True, f"All {k} studies: a symmetric funnel")
axes[0].text(TRUE_D + 0.03, 0.01, "true effect", color=NAVY, fontsize=13, va="top")
axes[0].text(1.96 * SE_MAX * 0.8 + 0.04, SE_MAX * 0.8, "p = .05", color=MUTED, fontsize=12)
funnel(axes[1], False, f"Only the {pub_rule.sum()} published: a lopsided funnel")
axes[1].text(-0.95, SE_MAX * 0.97, "missing: small studies\nwith small or negative\neffects (hollow)", color=MUTED,
             fontsize=13, va="bottom")
axes[1].text(STATS["funnel_mean_pub"] + 0.04, 0.01,
             f"meta-analytic average\nof published: {STATS['funnel_mean_pub']:.2f}", color=RUST, fontsize=13, va="top")
fig.tight_layout(w_pad=3)
save(fig, "funnel-pair.svg")

# ===================================================================== 3. p-hacking: published false-positive rates
# Simmons, Nelson & Simonsohn (2011), Psychological Science, Table 1 (15,000 simulations each).
sns = [
    ("A. Two correlated outcome measures", 0.095),
    ("B. Add 10 per cell if not yet significant", 0.077),
    ("C. Control for gender (or its interaction)", 0.117),
    ("D. Drop one of three conditions", 0.126),
    ("A + B", 0.144),
    ("A + B + C", 0.309),
    ("A + B + C + D", 0.607),
]
fig, ax = plt.subplots(figsize=(12, 5.2)); style(ax); ax.grid(False)
ypos = np.arange(len(sns))[::-1]
cols = [DATA_BLUE] * 4 + [RUST] * 3
ax.barh(ypos, [r for _, r in sns], color=cols, height=0.62)
for y, (_, r) in zip(ypos, sns):
    ax.text(r + 0.008, y, f"{r:.1%}", va="center", fontsize=15, color=INK, fontweight="bold")
ax.axvline(0.05, color=NAVY, lw=1.6, ls="--")
ax.text(0.054, ypos[0] + 0.42, "the promised 5%", fontsize=13, color=NAVY, va="bottom")
ax.set_yticks(ypos); ax.set_yticklabels([s for s, _ in sns], fontsize=14)
ax.set_xlim(0, 0.7)
ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
ax.set_xlabel("Chance of finding p < .05 when there is NO true effect")
save(fig, "p-hacking.svg")

# ===================================================================== 4. p-curves
n = 20


def pvals(delta, R):
    a = rng.normal(delta, 1, (R, n)); b = rng.normal(0, 1, (R, n))
    return ttest_p(a, b, axis=1)


p_true = pvals(0.6, 20000); p_true = p_true[p_true < 0.05]
p_null = pvals(0.0, 80000); p_null = p_null[p_null < 0.05]
# hacked: null is true; start with 10 per group, add 5 at a time up to 60,
# stop as soon as p < .05 (optional stopping)
R3 = 20000
A = rng.normal(0, 1, (R3, 60)); B = rng.normal(0, 1, (R3, 60))
p_h = np.full(R3, np.nan)
for m in range(10, 61, 5):
    pm = ttest_p(A[:, :m], B[:, :m], axis=1)
    hit = np.isnan(p_h) & (pm < 0.05)
    p_h[hit] = pm[hit]
p_h = p_h[~np.isnan(p_h)]
STATS["optional_stopping_fp"] = len(p_h) / R3

edges = np.arange(0, 0.051, 0.01)
centers = edges[:-1] + 0.005
fig, axes = plt.subplots(1, 3, figsize=(15, 4.4), sharey=True)
for ax, (title, pv, col) in zip(axes, [
    ("A real effect", p_true, DATA_BLUE),
    ("No effect, honest", p_null, MUTED),
    ("No effect, p-hacked", p_h, RUST),
]):
    style(ax)
    share = np.histogram(pv, edges)[0] / len(pv)
    ax.plot(centers, share, "-o", color=col, lw=2.5, ms=9)
    ax.axhline(0.2, color=LINE, lw=1.2, ls=":")
    ax.set_xticks(centers); ax.set_xticklabels(["<.01", ".01–.02", ".02–.03", ".03–.04", ".04–.05"], fontsize=11)
    ax.set_title(title, fontsize=16, color=NAVY, loc="left")
    ax.set_xlabel("Significant p-value")
    ax.set_ylim(0, 0.6)
axes[0].set_ylabel("Share of significant results")
axes[0].yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
axes[0].text(0.014, 0.45, "piles up near 0:\nright-skewed", color=DATA_BLUE, fontsize=13)
axes[1].text(0.012, 0.3, "flat: about 20% per bin", color=MUTED, fontsize=13)
axes[2].text(0.006, 0.42, "piles up just\nunder .05:\nleft-skewed", color=RUST, fontsize=13)
fig.tight_layout(w_pad=2)
save(fig, "p-curve.svg")

# ===================================================================== 5. Winner's curse
d = 0.2
ns = np.array([10, 20, 30, 50, 75, 100, 150, 200, 300, 400, 600])
power, exagg = [], []
for nn in ns:
    se_d = np.sqrt(2 / nn)
    draws = rng.normal(d, se_d, 200000)
    sig = np.abs(draws / se_d) > 1.96
    power.append(sig.mean())
    exagg.append(np.abs(draws[sig & (draws > 0)]).mean() / d)
STATS["curse"] = dict(zip(ns.tolist(), zip(np.round(power, 2).tolist(), np.round(exagg, 2).tolist())))

fig, ax = plt.subplots(figsize=(11, 4.8)); style(ax)
ax.plot(ns, exagg, "-o", color=RUST, lw=2.5, ms=9)
ax.axhline(1, color=NAVY, lw=1.6, ls="--")
ax.text(10, 0.55, "estimate = truth", ha="left", color=NAVY, fontsize=13)
offsets = {20: (16, 6), 100: (8, 18), 400: (-20, 34)}
for nn, pw, ex in zip(ns, power, exagg):
    if nn in offsets:
        ax.annotate(f"n = {nn} per group: power {pw:.0%},\nestimate {ex:.1f}× too big", (nn, ex),
                    textcoords="offset points", xytext=offsets[nn], fontsize=12, color=INK)
ax.set_xscale("log"); ax.set_xticks(ns[[0, 1, 3, 5, 7, 9]]); ax.set_xticklabels(ns[[0, 1, 3, 5, 7, 9]])
ax.set_ylim(0, max(exagg) * 1.15)
ax.set_xlabel("Sample size per group (true effect d = 0.2)")
ax.set_ylabel("Average significant estimate\n÷ true effect")
save(fig, "winners-curse.svg")

# ===================================================================== 6. Standard errors and significance
# 300 simulated studies at each sample size, true d = 0.2. Each dot is one study's estimate.
SIZES = [20, 100, 400]
fig, ax = plt.subplots(figsize=(13, 5.4)); style(ax); ax.grid(False)
for row, nn in enumerate(SIZES[::-1]):
    se_d = np.sqrt(2 / nn)
    cut = 1.96 * se_d
    est_n = rng.normal(0.2, se_d, 300)
    est_n = est_n - est_n.mean() + 0.2  # re-center: illustration shows spread, not sampling noise in the mean
    sig_n = np.abs(est_n) > cut
    y = row + rng.uniform(-0.22, 0.22, est_n.size)
    ax.scatter(est_n[~sig_n], y[~sig_n], s=22, color=HIDDEN, edgecolor="none", alpha=0.9)
    ax.scatter(est_n[sig_n], y[sig_n], s=22, color=RUST, edgecolor="none")
    # average of this row's estimates
    ax.plot([est_n.mean()] * 2, [row - 0.3, row + 0.3], color=NAVY, lw=3, solid_capstyle="butt")
    # significance cutoff: a hurdle, not a distribution
    for c in (cut, -cut):
        ax.plot([c, c], [row - 0.34, row + 0.34], color=RUST, lw=2, ls="--")
    ax.text(cut + 0.02, row + 0.36, f"significant only beyond ±{cut:.2f}", color=RUST, fontsize=11.5, va="bottom")
    ax.text(1.32, row, f"SE ≈ {se_d:.2f}\naverage ≈ {est_n.mean():.2f}\n{sig_n.mean():.0%} significant", va="center", fontsize=12.5, color=INK)
    STATS[f"se_n{nn}"] = (round(se_d, 3), round(cut, 2), round(sig_n.mean(), 2), round(est_n.mean(), 3))
ax.axvline(0, color=MUTED, lw=1.2, ls=":")
ax.text(0, -0.47, "zero", color=MUTED, fontsize=12, ha="center", va="bottom")
ax.text(0.2, 2.47, "true effect 0.2", color=NAVY, fontsize=12, ha="center")
ax.set_yticks(range(3)); ax.set_yticklabels([f"{n} per group" for n in SIZES[::-1]], fontsize=14)
ax.set_ylim(-0.5, 2.62); ax.set_xlim(-1.0, 1.95)
ax.set_xticks([-1, -0.5, 0, 0.5, 1, 1.5])
ax.set_xlabel("Estimated effect (d) in each of 300 simulated studies per row")
save(fig, "standard-errors.svg")

for key, val in STATS.items():
    print(key, val)
