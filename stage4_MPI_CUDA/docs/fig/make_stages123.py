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

fig, axes = plt.subplots(1, 3, figsize=(11.2, 3.6))
colors = ["#1f4e79", "#6f9fc8"]

for k, (x, T, label) in enumerate(omp_series):
    axes[0].plot(x, Tseq / T, marker="o", ms=5, lw=1.8, color=colors[k], label=label)
axes[0].set_title("OpenMP", fontsize=11)
axes[0].set_ylabel("Ускорение $S$")
axes[0].set_xlabel("нитей")
axes[0].set_xticks([4, 8, 16, 32])
axes[0].legend(fontsize=7, loc="upper left", frameon=False)

mpi_S = Tseq / mpi_t
axes[1].plot(mpi_x, mpi_S, marker="o", color="#1f4e79", lw=1.8, ms=5)
axes[1].set_title("MPI", fontsize=11)
axes[1].set_xlabel("процессов")
axes[1].set_xticks(mpi_x)

hyb_S = Tseq / hyb_t
axes[2].plot(hyb_x, hyb_S, marker="o", color="#1f4e79", lw=1.8, ms=5)
axes[2].set_title("MPI+OpenMP (p=4)", fontsize=11)
axes[2].set_xlabel("p·t")
axes[2].set_xticks(hyb_x)

for j in range(3):
    axes[j].grid(True, alpha=0.25, ls="--")
    axes[j].set_ylim(0, 16)

fig.suptitle("Этапы 1–3, сетка 800×1200: ускорение относительно последовательной программы", fontsize=12)
fig.tight_layout(rect=[0, 0, 1, 0.93])
fig.savefig(out, dpi=180, bbox_inches="tight")
print(out)
