import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

here = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(here, "stages123_speedup.png")
Tseq = 81.0989

# OpenMP: series A (-p 1 -t N) for 4/8; series C (-p 4 -t N) for 16/32.
omp_series = [
    (np.array([4, 8]), np.array([54.3551, 37.9923]), "A: p=1, t=4/8"),
    (np.array([16, 32]), np.array([12.9200, 10.1159]), "C: p=4, t=16/32"),
]
mpi_x = np.array([4, 8, 16, 32])
mpi_t = np.array([19.0292, 9.4291, 11.6487, 5.6585])
hyb_x = np.array([4, 8, 16, 32])
hyb_t = np.array([22.2048, 17.3204, 22.0457, 24.2984])

fig, axes = plt.subplots(2, 3, figsize=(11.2, 6.4), sharex=False)
colors = ["#1f4e79", "#6f9fc8"]
# OpenMP panel: two series
for k, (x, T, label) in enumerate(omp_series):
    S = Tseq / T
    E = S / x
    axes[0, 0].plot(x, S, marker="o", ms=5, lw=1.8, color=colors[k], label=label)
    axes[1, 0].plot(x, E, marker="s", ms=5, lw=1.8, color=colors[k], label=label)
axes[0, 0].set_title("OpenMP", fontsize=11)
axes[0, 0].set_ylabel("Ускорение $S$")
axes[0, 0].set_xlabel("нитей")
axes[0, 0].set_xticks([4, 8, 16, 32])
axes[0, 0].legend(fontsize=7, loc="upper left", frameon=False)
axes[1, 0].set_ylabel("Эффективность $E=S/N$")
axes[1, 0].set_xlabel("нитей")
axes[1, 0].set_xticks([4, 8, 16, 32])
axes[1, 0].legend(fontsize=7, loc="upper left", frameon=False)

# MPI panel
mpi_S = Tseq / mpi_t
mpi_E = mpi_S / mpi_x
axes[0, 1].plot(mpi_x, mpi_S, marker="o", color="#1f4e79", lw=1.8, ms=5)
axes[0, 1].set_title("MPI", fontsize=11)
axes[0, 1].set_xlabel("процессов")
axes[0, 1].set_xticks(mpi_x)
axes[1, 1].plot(mpi_x, mpi_E, marker="s", color="#b04a2f", lw=1.8, ms=5)
axes[1, 1].set_xlabel("процессов")
axes[1, 1].set_xticks(mpi_x)

# MPI+OpenMP panel (p=4, t=1/2/4/8; p*t = 4/8/16/32)
hyb_S = Tseq / hyb_t
hyb_E = hyb_S / hyb_x
axes[0, 2].plot(hyb_x, hyb_S, marker="o", color="#1f4e79", lw=1.8, ms=5)
axes[0, 2].set_title("MPI+OpenMP (p=4)", fontsize=11)
axes[0, 2].set_xlabel("p·t")
axes[0, 2].set_xticks(hyb_x)
axes[1, 2].plot(hyb_x, hyb_E, marker="s", color="#b04a2f", lw=1.8, ms=5)
axes[1, 2].set_xlabel("p·t")
axes[1, 2].set_xticks(hyb_x)

for j in range(3):
    axes[0, j].grid(True, alpha=0.25, ls="--")
    axes[0, j].set_ylim(0, 16)
    axes[1, j].grid(True, alpha=0.25, ls="--")
    axes[1, j].set_ylim(0, 1.2)

fig.suptitle("Этапы 1–3, сетка 800×1200: ускорение и эффективность относительно последовательной программы", fontsize=12)
fig.tight_layout(rect=[0, 0, 1, 0.94])
fig.savefig(out, dpi=180, bbox_inches="tight")
print(out)
