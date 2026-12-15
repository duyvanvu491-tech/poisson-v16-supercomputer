import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

here = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(here, "stages123_speedup.png")
Tseq = 81.0989
omp_x = np.array([4, 8, 16, 32])
omp_t = np.array([54.0491, 37.9923, 26.2428, 10.1086])
mpi_x = np.array([4, 8, 16, 32])
mpi_t = np.array([19.0292, 9.4291, 11.6487, 5.6585])
hyb_x = np.array([4, 8, 16, 32])
hyb_t = np.array([22.2048, 17.3204, 22.0457, 24.2984])
hyb_res = hyb_x
data = [
    (omp_x, Tseq / omp_t, (Tseq / omp_t) / omp_x, "OpenMP", "нитей"),
    (mpi_x, Tseq / mpi_t, (Tseq / mpi_t) / mpi_x, "MPI", "процессов"),
    (hyb_x, Tseq / hyb_t, (Tseq / hyb_t) / hyb_res, "MPI+OpenMP (p=4)", "p·t"),
]
fig, axes = plt.subplots(2, 3, figsize=(11.2, 6.4), sharex=False)
for j, (x, S, E, title, xl) in enumerate(data):
    ax = axes[0, j]
    ax.plot(x, S, marker="o", color="#1f4e79", lw=1.8, ms=5)
    ax.set_title(title, fontsize=11)
    ax.set_ylabel("Ускорение $S$" if j == 0 else "")
    ax.set_xlabel(xl)
    ax.set_xticks(x)
    ax.grid(True, alpha=0.25, ls="--")
    ax.set_ylim(0, max(7, S.max() * 1.15))
    ax2 = axes[1, j]
    ax2.plot(x, E, marker="s", color="#b04a2f", lw=1.8, ms=5)
    ax2.set_ylabel("Эффективность $E=S/N$" if j == 0 else "")
    ax2.set_xlabel(xl)
    ax2.set_xticks(x)
    ax2.grid(True, alpha=0.25, ls="--")
    ax2.set_ylim(0, max(1.1, E.max() * 1.15))
fig.suptitle("Этапы 1–3, сетка 800×1200: ускорение и эффективность относительно последовательной программы", fontsize=12)
fig.tight_layout(rect=[0, 0, 1, 0.94])
fig.savefig(out, dpi=180, bbox_inches="tight")
print(out)
