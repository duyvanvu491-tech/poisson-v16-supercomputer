import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

here = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(here, "stage4_speedup.png")

# Full-run times on Polus, 2048x2048 (Table 4).
Tseq = 1056.264558
names = ["MPI\n20 проц.", "OpenMP*\n8 нитей", "CUDA\n1 GPU", "CUDA\n2 GPU"]
S = np.array([1056.264558 / 56.911535, 1056.264558 / 194.185736,
              1056.264558 / 29.021736, 1056.264558 / 15.609387])
colors = ["#1f4e79", "#6f9fc8", "#2e7d32", "#c0392b"]

fig, axes = plt.subplots(1, 3, figsize=(10.0, 3.8))

# (a) Speedup relative to the original sequential program.
x = np.arange(len(names))
bars = axes[0].bar(x, S, color=colors, width=0.62)
axes[0].set_xticks(x, names)
axes[0].tick_params(axis="x", labelsize=8.5)
axes[0].set_ylabel("Ускорение $S=T_{seq}/T_{total}$")
axes[0].set_title("(a) Ускорение", fontsize=10)
axes[0].set_ylim(0, 80)
for b, v in zip(bars, S):
    axes[0].text(b.get_x() + b.get_width() / 2, v + 1.2, f"{v:.1f}", ha="center", va="bottom", fontsize=8)

# (b) CPU efficiency relative to the number of workers/threads.
cpu_names = ["MPI\n20 проц.", "OpenMP*\n8 нитей"]
cpu_E = np.array([S[0] / 20.0, S[1] / 8.0])
x2 = np.arange(len(cpu_names))
bars2 = axes[1].bar(x2, cpu_E, color=["#1f4e79", "#6f9fc8"], width=0.55)
axes[1].set_xticks(x2, cpu_names)
axes[1].tick_params(axis="x", labelsize=8.5)
axes[1].set_ylim(0, 1.05)
axes[1].set_ylabel("Эффективность $E=S/N$")
axes[1].set_title("(b) Эффективность CPU-версий", fontsize=10)
for b, v in zip(bars2, cpu_E):
    axes[1].text(b.get_x() + b.get_width() / 2, v + 0.02, f"{v:.2f}", ha="center", va="bottom", fontsize=9)

# (c) GPU scaling: 1 GPU to 2 GPUs, ideal linear scaling.
gpu_n = np.array([1, 2])
gpu_S = np.array([S[2], S[3]])
ideal = gpu_S[0] * gpu_n / gpu_n[0]
axes[2].plot(gpu_n, gpu_S, marker="o", ms=7, lw=2.0, color="#c0392b", label="фактически")
axes[2].plot(gpu_n, ideal, ls="--", lw=1.5, color="0.35", label="линейное масштабирование")
axes[2].set_xticks(gpu_n, ["1 GPU", "2 GPU"])
axes[2].set_xlim(0.7, 2.3)
axes[2].set_ylim(0, 80)
axes[2].set_ylabel("Ускорение $S$")
axes[2].set_title("(c) Масштабирование GPU", fontsize=10)
axes[2].legend(fontsize=7, loc="upper left", frameon=False)
axes[2].text(0.82, 16, "S(2)/S(1) = 1.86\n$E_{GPU}$ = 0.93", ha="left", va="bottom", fontsize=8)

for ax in axes:
    ax.grid(True, axis="y", alpha=0.25, ls="--")
    ax.set_axisbelow(True)

fig.suptitle("Этап 4, сетка 2048×2048, Polus: ускорение и эффективность по полному времени", fontsize=12)
fig.tight_layout(rect=[0, 0, 1, 0.93])
fig.savefig(out, dpi=180, bbox_inches="tight")
print(out)
