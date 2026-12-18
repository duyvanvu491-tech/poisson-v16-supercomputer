#include <mpi.h>
#include <cuda_runtime.h>

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern "C" {
#include "hybrid_solver.h"
}
#include "cuda_solver.h"

#define CUDA_CHECK(call)                                                       \
    do {                                                                       \
        cudaError_t err_ = (call);                                             \
        if (err_ != cudaSuccess) {                                             \
            fprintf(stderr, "CUDA error at %s:%d: %s\n", __FILE__, __LINE__,   \
                    cudaGetErrorString(err_));                                 \
            MPI_Abort(MPI_COMM_WORLD, 1);                                      \
        }                                                                      \
    } while (0)

__global__ void k_apply_A(const double *u, double *Au, const double *Q,
                          int nx, int local_i, int local_j,
                          double inv_h1_2, double inv_h2_2) {
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    int n = local_i * local_j;
    int i, j, id;
    double lap;

    if (idx >= n) return;
    i = idx % local_i;
    j = idx / local_i;
    id = (i + 1) + nx * (j + 1);
    lap = (2.0 * u[id] - u[id - 1] - u[id + 1]) * inv_h1_2 +
          (2.0 * u[id] - u[id - nx] - u[id + nx]) * inv_h2_2;
    Au[id] = -lap + Q[id] * u[id];
}

__global__ void k_init_res(const double *F, const double *Q, const double *v0,
                           const double *Au, double *r,
                           int nx, int local_i, int local_j) {
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    int n = local_i * local_j;
    int i, j, id;

    if (idx >= n) return;
    i = idx % local_i;
    j = idx / local_i;
    id = (i + 1) + nx * (j + 1);
    r[id] = F[id] + Q[id] * v0[id] - Au[id];
}

__global__ void k_precond_zr_partial(const double *r, const double *diag,
                                     double *z, double *part,
                                     int nx, int local_i, int local_j,
                                     int nwarps_total) {
    int tid = blockIdx.x * blockDim.x + threadIdx.x;
    int stride = gridDim.x * blockDim.x;
    int n = local_i * local_j;
    int lane = threadIdx.x & 31;
    int warp = blockIdx.x * (blockDim.x >> 5) + (threadIdx.x >> 5);
    double s = 0.0;
    int idx;

    for (idx = tid; idx < n; idx += stride) {
        int i = idx % local_i;
        int j = idx / local_i;
        int id = (i + 1) + nx * (j + 1);
        double zi = r[id] / diag[id];
        z[id] = zi;
        s += zi * r[id];
    }
    for (int off = 16; off > 0; off >>= 1) {
        s += __shfl_down(s, off);
    }
    if (lane == 0) part[warp] = s;
    (void)nwarps_total;
}

__global__ void k_dot2_partial(const double *a, const double *b,
                               const double *c, const double *d,
                               double *part, int nx, int local_i, int local_j,
                               int nwarps_total) {
    int tid = blockIdx.x * blockDim.x + threadIdx.x;
    int stride = gridDim.x * blockDim.x;
    int n = local_i * local_j;
    int lane = threadIdx.x & 31;
    int warp = blockIdx.x * (blockDim.x >> 5) + (threadIdx.x >> 5);
    double s1 = 0.0, s2 = 0.0;
    int idx;

    for (idx = tid; idx < n; idx += stride) {
        int i = idx % local_i;
        int j = idx / local_i;
        int id = (i + 1) + nx * (j + 1);
        s1 += a[id] * b[id];
        s2 += c[id] * d[id];
    }
    for (int off = 16; off > 0; off >>= 1) {
        s1 += __shfl_down(s1, off);
        s2 += __shfl_down(s2, off);
    }
    if (lane == 0) {
        part[warp] = s1;
        part[nwarps_total + warp] = s2;
    }
}

__global__ void k_sum_final1(const double *part, double *res, int nwarps) {
    int tid = threadIdx.x;
    double s = 0.0;
    for (int i = tid; i < nwarps; i += 32) s += part[i];
    for (int off = 16; off > 0; off >>= 1) s += __shfl_down(s, off);
    if (tid == 0) res[0] = s;
}

__global__ void k_sum_final2(const double *part, double *res, int nwarps) {
    int tid = threadIdx.x;
    double s1 = 0.0, s2 = 0.0;
    for (int i = tid; i < nwarps; i += 32) {
        s1 += part[i];
        s2 += part[nwarps + i];
    }
    for (int off = 16; off > 0; off >>= 1) {
        s1 += __shfl_down(s1, off);
        s2 += __shfl_down(s2, off);
    }
    if (tid == 0) {
        res[0] = s1;
        res[1] = s2;
    }
}

__global__ void k_update_wr(double *w, double *r, const double *p,
                            const double *Au, double alpha,
                            int nx, int local_i, int local_j) {
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    int n = local_i * local_j;
    int i, j, id;
    if (idx >= n) return;
    i = idx % local_i;
    j = idx / local_i;
    id = (i + 1) + nx * (j + 1);
    w[id] += alpha * p[id];
    r[id] -= alpha * Au[id];
}

__global__ void k_update_p(double *p, const double *z, double beta,
                           int nx, int local_i, int local_j) {
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    int n = local_i * local_j;
    int i, j, id;
    if (idx >= n) return;
    i = idx % local_i;
    j = idx / local_i;
    id = (i + 1) + nx * (j + 1);
    p[id] = z[id] + beta * p[id];
}

__global__ void k_copy_interior(const double *src, double *dst,
                                int nx, int local_i, int local_j) {
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    int n = local_i * local_j;
    int i, j, id;
    if (idx >= n) return;
    i = idx % local_i;
    j = idx / local_i;
    id = (i + 1) + nx * (j + 1);
    dst[id] = src[id];
}

__global__ void k_restore_boundary(double *w, const double *v0,
                                   const int *gamma_idx, int n_gamma) {
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    if (idx < n_gamma) {
        int id = gamma_idx[idx];
        w[id] = v0[id];
    }
}

/*
 * Host-side halo exchange: only the four faces are moved.  The x-faces are
 * strided, so cudaMemcpy2D is used; the y-faces are contiguous rows.
 * No shared memory is involved.
 */
static void exchange_halo_device(MpiGrid *mg, double *du,
                                 double *h_send, double *h_recv) {
    int left, right, down, up;
    int j, i;
    size_t row_pitch = (size_t)mg->nx * sizeof(double);

    MPI_Cart_shift(mg->cart, 0, 1, &left, &right);
    MPI_Cart_shift(mg->cart, 1, 1, &down, &up);

    if (left != MPI_PROC_NULL) {
        CUDA_CHECK(cudaMemcpy2D(h_send, sizeof(double),
                                du + 1 + mg->nx, row_pitch, sizeof(double),
                                (size_t)mg->part.local_j,
                                cudaMemcpyDeviceToHost));
        MPI_Sendrecv(h_send, mg->part.local_j, MPI_DOUBLE, left, 10,
                     h_recv, mg->part.local_j, MPI_DOUBLE, left, 10,
                     mg->cart, MPI_STATUS_IGNORE);
        CUDA_CHECK(cudaMemcpy2D(du + 0 + mg->nx, row_pitch,
                                h_recv, sizeof(double), sizeof(double),
                                (size_t)mg->part.local_j,
                                cudaMemcpyHostToDevice));
    }
    if (right != MPI_PROC_NULL) {
        CUDA_CHECK(cudaMemcpy2D(h_send, sizeof(double),
                                du + mg->part.local_i + mg->nx, row_pitch,
                                sizeof(double), (size_t)mg->part.local_j,
                                cudaMemcpyDeviceToHost));
        MPI_Sendrecv(h_send, mg->part.local_j, MPI_DOUBLE, right, 10,
                     h_recv, mg->part.local_j, MPI_DOUBLE, right, 10,
                     mg->cart, MPI_STATUS_IGNORE);
        CUDA_CHECK(cudaMemcpy2D(du + (mg->nx - 1), row_pitch,
                                h_recv, sizeof(double), sizeof(double),
                                (size_t)mg->part.local_j,
                                cudaMemcpyHostToDevice));
    }
    if (down != MPI_PROC_NULL) {
        CUDA_CHECK(cudaMemcpy(h_send, du + 1 + mg->nx,
                              (size_t)mg->part.local_i * sizeof(double),
                              cudaMemcpyDeviceToHost));
        MPI_Sendrecv(h_send, mg->part.local_i, MPI_DOUBLE, down, 11,
                     h_recv, mg->part.local_i, MPI_DOUBLE, down, 11,
                     mg->cart, MPI_STATUS_IGNORE);
        CUDA_CHECK(cudaMemcpy(du + 1, h_recv,
                              (size_t)mg->part.local_i * sizeof(double),
                              cudaMemcpyHostToDevice));
    }
    if (up != MPI_PROC_NULL) {
        CUDA_CHECK(cudaMemcpy(h_send, du + 1 + mg->nx * mg->part.local_j,
                              (size_t)mg->part.local_i * sizeof(double),
                              cudaMemcpyDeviceToHost));
        MPI_Sendrecv(h_send, mg->part.local_i, MPI_DOUBLE, up, 11,
                     h_recv, mg->part.local_i, MPI_DOUBLE, up, 11,
                     mg->cart, MPI_STATUS_IGNORE);
        CUDA_CHECK(cudaMemcpy(du + 1 + mg->nx * (mg->ny - 1), h_recv,
                              (size_t)mg->part.local_i * sizeof(double),
                              cudaMemcpyHostToDevice));
    }
    (void)j; (void)i;
}

extern "C" int cuda_pcg_solve(MpiGrid *mg, double tol, int max_iter,
                              CgStats *stats, CudaTiming *timing,
                              int profile) {
    int n_local = mg->n_local;
    int local_i = mg->part.local_i;
    int local_j = mg->part.local_j;
    int nprocs = mg->part.nprocs;
    int n_owned = local_i * local_j;
    int threads = 256;
    int blocks = (n_owned + threads - 1) / threads;
    int nwarps_total = blocks * (threads / 32);
    int n_gamma = 0;
    int *gamma_idx_host = NULL;
    int *d_gamma_idx = NULL;
    double *d_Q = NULL, *d_F = NULL, *d_v0 = NULL, *d_diag = NULL;
    double *d_w = NULL, *d_r = NULL, *d_p = NULL, *d_z = NULL, *d_Au = NULL;
    double *d_part = NULL, *d_res = NULL;
    double *h_send = NULL, *h_recv = NULL;
    double t0, t1, t_entry, t_phase;
    double cell_area = mg->h1 * mg->h2;
    double rz_old;
    double alpha, beta;
    double global[2];
    int k;
    int j, i;

    if (!mg || !stats || !timing) return -1;
    memset(stats, 0, sizeof(*stats));
    memset(timing, 0, sizeof(*timing));
    t_entry = MPI_Wtime();

    for (j = 0; j < mg->ny; ++j) {
        for (i = 0; i < mg->nx; ++i) {
            int gi = mg->part.i_start + i - 1;
            int gj = mg->part.j_start + j - 1;
            if (gi == 0 || gi == mg->M || gj == 0 || gj == mg->N) {
                ++n_gamma;
            }
        }
    }
    if (n_gamma > 0) {
        int pos = 0;
        gamma_idx_host = (int *)malloc((size_t)n_gamma * sizeof(int));
        if (!gamma_idx_host) return -1;
        for (j = 0; j < mg->ny; ++j) {
            for (i = 0; i < mg->nx; ++i) {
                int gi = mg->part.i_start + i - 1;
                int gj = mg->part.j_start + j - 1;
                if (gi == 0 || gi == mg->M || gj == 0 || gj == mg->N) {
                    gamma_idx_host[pos++] = i + mg->nx * j;
                }
            }
        }
    }

    CUDA_CHECK(cudaMalloc((void **)&d_Q, (size_t)n_local * sizeof(double)));
    CUDA_CHECK(cudaMalloc((void **)&d_F, (size_t)n_local * sizeof(double)));
    CUDA_CHECK(cudaMalloc((void **)&d_v0, (size_t)n_local * sizeof(double)));
    CUDA_CHECK(cudaMalloc((void **)&d_diag, (size_t)n_local * sizeof(double)));
    CUDA_CHECK(cudaMalloc((void **)&d_w, (size_t)n_local * sizeof(double)));
    CUDA_CHECK(cudaMalloc((void **)&d_r, (size_t)n_local * sizeof(double)));
    CUDA_CHECK(cudaMalloc((void **)&d_p, (size_t)n_local * sizeof(double)));
    CUDA_CHECK(cudaMalloc((void **)&d_z, (size_t)n_local * sizeof(double)));
    CUDA_CHECK(cudaMalloc((void **)&d_Au, (size_t)n_local * sizeof(double)));
    CUDA_CHECK(cudaMalloc((void **)&d_part,
                          (size_t)2 * nwarps_total * sizeof(double)));
    CUDA_CHECK(cudaMalloc((void **)&d_res, 2 * sizeof(double)));
    t_phase = MPI_Wtime();
    CUDA_CHECK(cudaMemcpy(d_Q, mg->Q, (size_t)n_local * sizeof(double),
                          cudaMemcpyHostToDevice));
    CUDA_CHECK(cudaMemcpy(d_F, mg->F, (size_t)n_local * sizeof(double),
                          cudaMemcpyHostToDevice));
    CUDA_CHECK(cudaMemcpy(d_v0, mg->v0, (size_t)n_local * sizeof(double),
                          cudaMemcpyHostToDevice));
    CUDA_CHECK(cudaMemcpy(d_diag, mg->diag, (size_t)n_local * sizeof(double),
                          cudaMemcpyHostToDevice));
    timing->h2d_time += MPI_Wtime() - t_phase;
    CUDA_CHECK(cudaMemset(d_w, 0, (size_t)n_local * sizeof(double)));
    CUDA_CHECK(cudaMemset(d_r, 0, (size_t)n_local * sizeof(double)));
    CUDA_CHECK(cudaMemset(d_p, 0, (size_t)n_local * sizeof(double)));
    CUDA_CHECK(cudaMemset(d_z, 0, (size_t)n_local * sizeof(double)));
    CUDA_CHECK(cudaMemset(d_Au, 0, (size_t)n_local * sizeof(double)));

    if (n_gamma > 0) {
        CUDA_CHECK(cudaMalloc((void **)&d_gamma_idx,
                              (size_t)n_gamma * sizeof(int)));
        CUDA_CHECK(cudaMemcpy(d_gamma_idx, gamma_idx_host,
                              (size_t)n_gamma * sizeof(int),
                              cudaMemcpyHostToDevice));
    }
    if (nprocs > 1) {
        size_t cap = (size_t)((local_i > local_j) ? local_i : local_j);
        CUDA_CHECK(cudaMallocHost((void **)&h_send, cap * sizeof(double)));
        CUDA_CHECK(cudaMallocHost((void **)&h_recv, cap * sizeof(double)));
    }

    /* w(0) = 0 inside, Dirichlet values on Gamma. */
    if (n_gamma > 0) {
        k_restore_boundary<<<(n_gamma + threads - 1) / threads, threads>>>(
            d_w, d_v0, d_gamma_idx, n_gamma);
    }
    CUDA_CHECK(cudaGetLastError());

    k_apply_A<<<blocks, threads>>>(d_w, d_Au, d_Q, mg->nx, local_i, local_j,
                                   1.0 / (mg->h1 * mg->h1),
                                   1.0 / (mg->h2 * mg->h2));
    k_init_res<<<blocks, threads>>>(d_F, d_Q, d_v0, d_Au, d_r,
                                    mg->nx, local_i, local_j);
    CUDA_CHECK(cudaGetLastError());

    k_precond_zr_partial<<<blocks, threads>>>(d_r, d_diag, d_z, d_part,
                                              mg->nx, local_i, local_j,
                                              nwarps_total);
    k_sum_final1<<<1, 32>>>(d_part, d_res, nwarps_total);
    CUDA_CHECK(cudaGetLastError());
    CUDA_CHECK(cudaMemcpy(global, d_res, sizeof(double),
                          cudaMemcpyDeviceToHost));
    if (nprocs > 1) {
        MPI_Allreduce(MPI_IN_PLACE, global, 1, MPI_DOUBLE, MPI_SUM, mg->cart);
    }
    rz_old = cell_area * global[0];
    k_copy_interior<<<blocks, threads>>>(d_z, d_p, mg->nx, local_i, local_j);
    CUDA_CHECK(cudaGetLastError());

    CUDA_CHECK(cudaDeviceSynchronize());
    MPI_Barrier(mg->cart);
    t0 = MPI_Wtime();
    timing->init_time = t0 - t_entry;

    for (k = 0; k < max_iter; ++k) {
        double ap, pp, delta, zr;

        if (nprocs > 1) {
            if (profile) CUDA_CHECK(cudaDeviceSynchronize());
            t_phase = MPI_Wtime();
            exchange_halo_device(mg, d_p, h_send, h_recv);
            timing->halo_time += MPI_Wtime() - t_phase;
        }
        if (profile) CUDA_CHECK(cudaDeviceSynchronize());
        t_phase = MPI_Wtime();
        k_apply_A<<<blocks, threads>>>(d_p, d_Au, d_Q, mg->nx, local_i, local_j,
                                       1.0 / (mg->h1 * mg->h1),
                                       1.0 / (mg->h2 * mg->h2));
        if (profile) {
            CUDA_CHECK(cudaDeviceSynchronize());
            timing->apply_time += MPI_Wtime() - t_phase;
            timing->kernel_time += MPI_Wtime() - t_phase;
            t_phase = MPI_Wtime();
        }
        k_dot2_partial<<<blocks, threads>>>(d_Au, d_p, d_p, d_p, d_part,
                                            mg->nx, local_i, local_j,
                                            nwarps_total);
        k_sum_final2<<<1, 32>>>(d_part, d_res, nwarps_total);
        CUDA_CHECK(cudaGetLastError());
        if (profile) {
            CUDA_CHECK(cudaDeviceSynchronize());
            timing->dot_time += MPI_Wtime() - t_phase;
            timing->kernel_time += MPI_Wtime() - t_phase;
            t_phase = MPI_Wtime();
        }
        CUDA_CHECK(cudaMemcpy(global, d_res, 2 * sizeof(double),
                              cudaMemcpyDeviceToHost));
        if (profile) timing->d2h_time += MPI_Wtime() - t_phase;
        t_phase = MPI_Wtime();
        if (nprocs > 1) {
            MPI_Allreduce(MPI_IN_PLACE, global, 2, MPI_DOUBLE, MPI_SUM,
                          mg->cart);
        }
        timing->comm_time += MPI_Wtime() - t_phase;
        ap = global[0];
        pp = global[1];
        if (fabs(cell_area * ap) < 1e-30) {
            break;
        }
        alpha = rz_old / (cell_area * ap);
        delta = fabs(alpha) * sqrt(cell_area * pp);
        stats->last_delta = delta;
        stats->iterations = k + 1;

        if (profile) CUDA_CHECK(cudaDeviceSynchronize());
        t_phase = MPI_Wtime();
        k_update_wr<<<blocks, threads>>>(d_w, d_r, d_p, d_Au, alpha,
                                         mg->nx, local_i, local_j);
        if (n_gamma > 0) {
            k_restore_boundary<<<(n_gamma + threads - 1) / threads, threads>>>(
                d_w, d_v0, d_gamma_idx, n_gamma);
        }
        if (profile) {
            CUDA_CHECK(cudaDeviceSynchronize());
            timing->update_time += MPI_Wtime() - t_phase;
            timing->kernel_time += MPI_Wtime() - t_phase;
        }
        if (delta < tol) {
            break;
        }

        if (profile) CUDA_CHECK(cudaDeviceSynchronize());
        t_phase = MPI_Wtime();
        k_precond_zr_partial<<<blocks, threads>>>(d_r, d_diag, d_z, d_part,
                                                  mg->nx, local_i, local_j,
                                                  nwarps_total);
        k_sum_final1<<<1, 32>>>(d_part, d_res, nwarps_total);
        CUDA_CHECK(cudaGetLastError());
        if (profile) {
            CUDA_CHECK(cudaDeviceSynchronize());
            timing->precond_time += MPI_Wtime() - t_phase;
            timing->kernel_time += MPI_Wtime() - t_phase;
            t_phase = MPI_Wtime();
        }
        CUDA_CHECK(cudaMemcpy(global, d_res, sizeof(double),
                              cudaMemcpyDeviceToHost));
        if (profile) timing->d2h_time += MPI_Wtime() - t_phase;
        t_phase = MPI_Wtime();
        if (nprocs > 1) {
            MPI_Allreduce(MPI_IN_PLACE, global, 1, MPI_DOUBLE, MPI_SUM,
                          mg->cart);
        }
        timing->comm_time += MPI_Wtime() - t_phase;
        zr = cell_area * global[0];
        if (fabs(rz_old) < 1e-30) {
            break;
        }
        beta = zr / rz_old;
        rz_old = zr;
        if (profile) CUDA_CHECK(cudaDeviceSynchronize());
        t_phase = MPI_Wtime();
        k_update_p<<<blocks, threads>>>(d_p, d_z, beta,
                                        mg->nx, local_i, local_j);
        if (profile) {
            CUDA_CHECK(cudaDeviceSynchronize());
            timing->pupdate_time += MPI_Wtime() - t_phase;
            timing->kernel_time += MPI_Wtime() - t_phase;
        }
        CUDA_CHECK(cudaGetLastError());
    }

    CUDA_CHECK(cudaDeviceSynchronize());
    MPI_Barrier(mg->cart);
    t1 = MPI_Wtime();
    stats->solve_time = t1 - t0;
    timing->solve_time = stats->solve_time;

    /* Final residual norm for the reference output. */
    k_dot2_partial<<<blocks, threads>>>(d_r, d_r, d_r, d_r, d_part,
                                        mg->nx, local_i, local_j,
                                        nwarps_total);
    k_sum_final2<<<1, 32>>>(d_part, d_res, nwarps_total);
    CUDA_CHECK(cudaGetLastError());
    CUDA_CHECK(cudaMemcpy(global, d_res, 2 * sizeof(double),
                          cudaMemcpyDeviceToHost));
    if (nprocs > 1) {
        MPI_Allreduce(MPI_IN_PLACE, global, 2, MPI_DOUBLE, MPI_SUM, mg->cart);
    }
    stats->residual_norm = sqrt(cell_area * global[0]);

    t_phase = MPI_Wtime();
    CUDA_CHECK(cudaMemcpy(mg->w, d_w, (size_t)n_local * sizeof(double),
                          cudaMemcpyDeviceToHost));
    timing->d2h_time += MPI_Wtime() - t_phase;
    CUDA_CHECK(cudaDeviceSynchronize());

    if (h_send) cudaFreeHost(h_send);
    if (h_recv) cudaFreeHost(h_recv);
    if (d_gamma_idx) cudaFree(d_gamma_idx);
    free(gamma_idx_host);
    cudaFree(d_Q);
    cudaFree(d_F);
    cudaFree(d_v0);
    cudaFree(d_diag);
    cudaFree(d_w);
    cudaFree(d_r);
    cudaFree(d_p);
    cudaFree(d_z);
    cudaFree(d_Au);
    cudaFree(d_part);
    cudaFree(d_res);
    return 0;
}
