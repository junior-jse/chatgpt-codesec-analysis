"""Figure 1: the repair-loop pipeline diagram (matplotlib -> PDF/PNG)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

fig, ax = plt.subplots(figsize=(9.6, 4.2))
ax.set_xlim(0, 10)
ax.set_ylim(0.6, 5.1)
ax.axis("off")

def box(x0, x1, y0, y1, text, fc, ec):
    ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0,
                                boxstyle="round,pad=0.06,rounding_size=0.12",
                                fc=fc, ec=ec, lw=1.2))
    ax.text((x0 + x1) / 2, (y0 + y1) / 2, text, ha="center", va="center",
            fontsize=8.3, color="#222222", linespacing=1.35)

def arrow(x0, y0, x1, y1, label=None, lx=0, ly=0, style="-", ls="-"):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1),
                                 arrowstyle="-|>", mutation_scale=13,
                                 lw=1.1, color="#444444", linestyle=ls,
                                 shrinkA=2, shrinkB=2))
    if label:
        ax.text((x0 + x1) / 2 + lx, (y0 + y1) / 2 + ly, label, ha="center",
                va="center", fontsize=7.4, color="#444444", style="italic")

# boxes
box(0.30, 2.55, 3.60, 4.75,
    "LLM\ngenerate (round 0)\nrepair (rounds 1\u20135)", "#f7f1e1", "#a08a4f")
box(3.55, 6.55, 3.60, 4.75,
    "Compile + static analysis\nGCC \u00b7 Clang \u00b7 Cppcheck \u00b7 Flawfinder",
    "#e8eef7", "#4c72b0")
box(7.45, 9.80, 3.60, 4.75,
    "Dynamic analysis\n(if compilable)\ntests \u2192 sanitizer oracle\n\u2192 AFL++ (60 s)",
    "#e7f2e9", "#55a868")
box(3.55, 6.55, 1.30, 2.45,
    "Annotation\nmerge findings per line,\ninject source-located\ncomments",
    "#f5eaf4", "#91619c")
box(7.90, 9.80, 1.45, 2.30, "no findings \u2192\ndetection-free\n(stop)", "#f0f0f0", "#777777")

# arrows
arrow(2.55, 4.17, 3.55, 4.17, "program", ly=0.22)
arrow(6.55, 4.17, 7.45, 4.17, "compiles", ly=0.22)
arrow(4.55, 3.60, 4.55, 2.45, "uncompilable:\nstatic findings\nonly", lx=-0.95, ly=0.12, ls=(0, (4, 3)))
arrow(8.30, 3.60, 5.90, 2.45, "findings", lx=0.95, ly=0.40)
arrow(9.20, 3.60, 9.20, 2.30, "no findings", lx=0.72, ly=0.0, ls=(0, (4, 3)))
arrow(3.55, 1.88, 1.42, 3.60, "findings \u2192 repair round", lx=-0.15, ly=0.30)

fig.savefig("/Users/clodbrasilino/workspaces/zju/fse2027paper/figures/pipeline.pdf",
            bbox_inches="tight")
fig.savefig("/Users/clodbrasilino/workspaces/zju/fse2027paper/figures/pipeline.png",
            dpi=150, bbox_inches="tight")
print("saved pipeline.pdf/.png")
