#!/usr/bin/env python3
"""plot_demo.py - demo picture: heat map split into the part of each process, with the key facts.

Usage: plot_demo.py <file.bin> <N> <output.png> <ranks.txt> <run.txt> <identical: yes|no>
  ranks.txt  output of hello_mpi with the same placement ("rank 0 of 3 on heat-robin")
  run.txt    the summary line printed by heat
"""
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BACK, TEXT, MUTED = "#1e293b", "#f1f5f9", "#94a3b8"
plt.rcParams.update({"figure.facecolor": BACK, "savefig.facecolor": BACK, "axes.facecolor": BACK,
                     "text.color": TEXT, "axes.labelcolor": MUTED, "axes.edgecolor": "#334155",
                     "xtick.color": MUTED, "ytick.color": MUTED})

path, N, out, ranks_file, run_file, identical = sys.argv[1:7]
N = int(N)
u = np.fromfile(path, dtype="<f8").reshape(N + 1, N + 1)

hosts = {}  # rank -> VM name
for line in open(ranks_file):
    w = line.split()
    if len(w) == 6 and w[0] == "rank":
        hosts[int(w[1])] = w[5]

info = dict(item.split("=", 1) for item in open(run_file).read().split() if "=" in item)
P = int(info["P"])

# process grid: Py rows of processes (bottom to top) x Px columns, as in strips.cpp / blocks.cpp
Py, Px = (int(v) for v in info["grid"].split("x")) if "grid" in info else (P, 1)


def edges(parts):
    """Boundaries (in 0..1) between the parts when the N-1 interior lines are split evenly."""
    base, extra = divmod(N - 1, parts)
    first = [k * base + min(k, extra) for k in range(parts)]
    return [0.0] + [(f + 0.5) / N for f in first[1:]] + [1.0]


xe, ye = edges(Px), edges(Py)

fig, (ax, side) = plt.subplots(1, 2, figsize=(11, 6.2), gridspec_kw={"width_ratios": [1.5, 1]})
im = ax.imshow(u, origin="lower", extent=[0, 1, 0, 1], cmap="inferno", vmin=0.0, vmax=max(1.0, u.max()))
fig.colorbar(im, ax=ax, label="temperature u", fraction=0.046, pad=0.03)
for x in xe[1:-1]:
    ax.axvline(x, color="cyan", lw=2, ls="--")
for y in ye[1:-1]:
    ax.axhline(y, color="cyan", lw=2, ls="--")
for rank in range(P):
    cy, cx = divmod(rank, Px)
    ax.text((xe[cx] + xe[cx + 1]) / 2, (ye[cy] + ye[cy + 1]) / 2,
            f"rank {rank}\n{hosts.get(rank, '?')}", ha="center", va="center", color="white",
            fontsize=12 if P <= 4 else 8, bbox=dict(boxstyle="round", fc="black", alpha=0.65, ec="cyan"))
ax.set_xlabel("x")
ax.set_ylabel("y")
ax.set_title("Which process computed which part", fontsize=11)

case = {"1": "all four edges hot (u = 1)", "2": "top and bottom hot, left and right cold"}
share = 100 * float(info["t_comm"]) / float(info["t_total"])
seconds, vms = float(info["t_total"]), len(set(hosts.values()))
facts = [
    ("Case", f"{info['case']}: {case.get(info['case'], '')}"),
    ("Grid", f"N = {N}"),
    ("Processes", f"P = {P} on {vms} VM{'s' if vms > 1 else ''}"),
    ("Split", info["decomp"] + (f" ({info['grid']})" if "grid" in info else "")),
    ("Time steps", f"{info['steps']}  (final time t = {float(info['T']):g})"),
    ("Run time", f"{seconds:.1f} s" if seconds >= 1 else f"{1000 * seconds:.1f} ms"),
    ("Communication", f"{share:.0f}% of the run time"),
    ("Same as serial", "yes, bit for bit" if identical == "yes" else "NO"),
]
side.axis("off")
for k, (name, value) in enumerate(facts):
    y = 0.96 - k * 0.12
    side.text(0.0, y, name, fontsize=10, color=MUTED, transform=side.transAxes, va="top")
    side.text(0.0, y - 0.045, value, fontsize=13, transform=side.transAxes, va="top")

fig.tight_layout(rect=(0, 0.02, 1, 0.98))
fig.savefig(out, dpi=150)
print(f"-> {out}")
