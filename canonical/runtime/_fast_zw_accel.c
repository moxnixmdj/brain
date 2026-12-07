/*
 * Fast zero-dependency C99 accelerator for UnifiedZeroWeightCoreV1.
 *
 * Accelerates three domain-agnostic hot loops (0 neural weights, 0 external deps):
 *   1. Suffix-array construction & O(L log N) binary-search range queries (infini-gram).
 *   2. Perceptual L1/Manhattan-quantized RGB connected-component object segmentation
 *      + automatic uniform tile-size periodicity detection (no 26-color chr() ceiling).
 *   3. Linear-space int32 Longest Common Subsequence (LCS) length for fast anti-unification.
 */

#include <stdlib.h>
#include <stdint.h>
#include <string.h>

/* -------------------------------------------------------------------------
 * 1. Suffix Array (prefix-doubling O(N log^2 N) in pure C99, clean & fast)
 * ------------------------------------------------------------------------- */

typedef struct {
    int32_t idx;
    int32_t r0;
    int32_t r1;
} SAEntry;

static int cmp_sa_entry(const void *pa, const void *pb) {
    const SAEntry *a = (const SAEntry *)pa;
    const SAEntry *b = (const SAEntry *)pb;
    if (a->r0 != b->r0) return (a->r0 < b->r0) ? -1 : 1;
    if (a->r1 != b->r1) return (a->r1 < b->r1) ? -1 : 1;
    return (a->idx < b->idx) ? -1 : (a->idx > b->idx ? 1 : 0);
}

int sa_build_i32(const int32_t *tokens, int32_t n, int32_t *sa_out) {
    if (n <= 0 || !tokens || !sa_out) return 0;
    if (n == 1) {
        sa_out[0] = 0;
        return 1;
    }
    SAEntry *arr = (SAEntry *)malloc((size_t)n * sizeof(SAEntry));
    int32_t *rank = (int32_t *)malloc((size_t)n * sizeof(int32_t));
    if (!arr || !rank) {
        free(arr);
        free(rank);
        return -1;
    }
    for (int32_t i = 0; i < n; ++i) {
        rank[i] = tokens[i];
    }
    for (int32_t k = 1; k < n; k <<= 1) {
        for (int32_t i = 0; i < n; ++i) {
            arr[i].idx = i;
            arr[i].r0 = rank[i];
            arr[i].r1 = (i + k < n) ? rank[i + k] : INT32_MIN;
        }
        qsort(arr, (size_t)n, sizeof(SAEntry), cmp_sa_entry);
        int32_t r = 0;
        rank[arr[0].idx] = 0;
        for (int32_t i = 1; i < n; ++i) {
            if (arr[i].r0 != arr[i - 1].r0 || arr[i].r1 != arr[i - 1].r1) {
                ++r;
            }
            rank[arr[i].idx] = r;
        }
        if (r == n - 1) break;
    }
    for (int32_t i = 0; i < n; ++i) {
        sa_out[rank[i]] = i;
    }
    free(arr);
    free(rank);
    return n;
}

static int cmp_prefix(const int32_t *tokens, int32_t n, int32_t pos,
                      const int32_t *pat, int32_t m) {
    for (int32_t i = 0; i < m; ++i) {
        if (pos + i >= n) return -1;
        int32_t tv = tokens[pos + i];
        int32_t pv = pat[i];
        if (tv != pv) return (tv < pv) ? -1 : 1;
    }
    return 0;
}

/* Writes [lo, hi) half-open range in sa matching pat[0..m-1]. Returns count. */
int32_t sa_find_range_i32(const int32_t *tokens, int32_t n, const int32_t *sa,
                          const int32_t *pat, int32_t m,
                          int32_t *lo_out, int32_t *hi_out) {
    if (n <= 0 || m <= 0 || !tokens || !sa || !pat) {
        if (lo_out) *lo_out = 0;
        if (hi_out) *hi_out = 0;
        return 0;
    }
    int32_t l = 0, r = n;
    while (l < r) {
        int32_t mid = l + ((r - l) >> 1);
        if (cmp_prefix(tokens, n, sa[mid], pat, m) < 0) l = mid + 1;
        else r = mid;
    }
    int32_t lo = l;
    r = n;
    while (l < r) {
        int32_t mid = l + ((r - l) >> 1);
        if (cmp_prefix(tokens, n, sa[mid], pat, m) <= 0) l = mid + 1;
        else r = mid;
    }
    int32_t hi = l;
    if (lo_out) *lo_out = lo;
    if (hi_out) *hi_out = hi;
    return hi - lo;
}

/* -------------------------------------------------------------------------
 * 2. Quantized RGB -> integer palette IDs + connected components + tile size
 * ------------------------------------------------------------------------- */

int32_t rgb_quantize_and_label(
    const uint8_t *rgb,       /* length H * W * 3 */
    int32_t H,
    int32_t W,
    int32_t tol,              /* Manhattan distance threshold (0 = exact) */
    int32_t connectivity,     /* 4 or 8 */
    int32_t max_palette,
    int32_t *grid_pid_out,    /* length H * W, 0 = background */
    uint8_t *palette_rgb_out, /* length max_palette * 3 */
    int32_t *num_palette_out,
    int32_t *cc_out,          /* up to max_cc * 8: pid, area, r0, c0, r1, c1, sum_r, sum_c */
    int32_t max_cc
) {
    if (!rgb || H <= 0 || W <= 0 || !grid_pid_out || !palette_rgb_out || !cc_out) return 0;
    int32_t N = H * W;
    int32_t *raw_pid = (int32_t *)malloc((size_t)N * sizeof(int32_t));
    int32_t *pal_cnt = (int32_t *)calloc((size_t)max_palette, sizeof(int32_t));
    uint8_t *pal_tmp = (uint8_t *)malloc((size_t)max_palette * 3);
    if (!raw_pid || !pal_cnt || !pal_tmp) {
        free(raw_pid); free(pal_cnt); free(pal_tmp);
        return -1;
    }
    int32_t npal = 0;
    for (int32_t i = 0; i < N; ++i) {
        int32_t r = rgb[3 * i];
        int32_t g = rgb[3 * i + 1];
        int32_t b = rgb[3 * i + 2];
        int32_t found = -1;
        if (tol <= 0) {
            for (int32_t p = 0; p < npal; ++p) {
                if (pal_tmp[3 * p] == r && pal_tmp[3 * p + 1] == g && pal_tmp[3 * p + 2] == b) {
                    found = p;
                    break;
                }
            }
        } else {
            int32_t best_d = tol + 1;
            for (int32_t p = 0; p < npal; ++p) {
                int32_t dr = r - (int32_t)pal_tmp[3 * p]; if (dr < 0) dr = -dr;
                int32_t dg = g - (int32_t)pal_tmp[3 * p + 1]; if (dg < 0) dg = -dg;
                int32_t db = b - (int32_t)pal_tmp[3 * p + 2]; if (db < 0) db = -db;
                int32_t d = dr + dg + db;
                if (d < best_d) {
                    best_d = d;
                    found = p;
                    if (d == 0) break;
                }
            }
        }
        if (found < 0) {
            if (npal < max_palette) {
                found = npal++;
                pal_tmp[3 * found] = (uint8_t)r;
                pal_tmp[3 * found + 1] = (uint8_t)g;
                pal_tmp[3 * found + 2] = (uint8_t)b;
            } else {
                /* Clamp to nearest palette color if full */
                int32_t best_d = 1000000;
                found = 0;
                for (int32_t p = 0; p < npal; ++p) {
                    int32_t dr = r - (int32_t)pal_tmp[3 * p]; if (dr < 0) dr = -dr;
                    int32_t dg = g - (int32_t)pal_tmp[3 * p + 1]; if (dg < 0) dg = -dg;
                    int32_t db = b - (int32_t)pal_tmp[3 * p + 2]; if (db < 0) db = -db;
                    int32_t d = dr + dg + db;
                    if (d < best_d) { best_d = d; found = p; }
                }
            }
        }
        raw_pid[i] = found;
        pal_cnt[found]++;
    }

    /* Most frequent color becomes palette_id 0 (background), preserving scan order for others */
    int32_t bg = 0;
    for (int32_t p = 1; p < npal; ++p) {
        if (pal_cnt[p] > pal_cnt[bg]) bg = p;
    }
    int32_t *remap = (int32_t *)malloc((size_t)npal * sizeof(int32_t));
    if (!remap) {
        free(raw_pid); free(pal_cnt); free(pal_tmp);
        return -1;
    }
    remap[bg] = 0;
    palette_rgb_out[0] = pal_tmp[3 * bg];
    palette_rgb_out[1] = pal_tmp[3 * bg + 1];
    palette_rgb_out[2] = pal_tmp[3 * bg + 2];
    int32_t next_id = 1;
    for (int32_t p = 0; p < npal; ++p) {
        if (p == bg) continue;
        remap[p] = next_id;
        palette_rgb_out[3 * next_id] = pal_tmp[3 * p];
        palette_rgb_out[3 * next_id + 1] = pal_tmp[3 * p + 1];
        palette_rgb_out[3 * next_id + 2] = pal_tmp[3 * p + 2];
        next_id++;
    }
    for (int32_t i = 0; i < N; ++i) {
        grid_pid_out[i] = remap[raw_pid[i]];
    }
    if (num_palette_out) *num_palette_out = npal;

    free(raw_pid);
    free(pal_cnt);
    free(pal_tmp);
    free(remap);

    /* Connected components BFS over foreground (pid > 0) */
    uint8_t *vis = (uint8_t *)calloc((size_t)N, 1);
    int32_t *queue = (int32_t *)malloc((size_t)N * sizeof(int32_t));
    if (!vis || !queue) {
        free(vis); free(queue);
        return -1;
    }
    static const int32_t dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
    static const int32_t dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};
    int32_t ndirs = (connectivity == 8) ? 8 : 4;
    int32_t ncc = 0;

    for (int32_t r = 0; r < H; ++r) {
        for (int32_t c = 0; c < W; ++c) {
            int32_t idx = r * W + c;
            int32_t pid = grid_pid_out[idx];
            if (vis[idx] || pid == 0) continue;
            vis[idx] = 1;
            int32_t qh = 0, qt = 0;
            queue[qt++] = idx;
            int32_t area = 0, r0 = r, r1 = r, c0 = c, c1 = c;
            int64_t sr = 0, sc = 0;
            while (qh < qt) {
                int32_t cur = queue[qh++];
                int32_t cr = cur / W;
                int32_t cc = cur % W;
                area++;
                if (cr < r0) r0 = cr;
                if (cr > r1) r1 = cr;
                if (cc < c0) c0 = cc;
                if (cc > c1) c1 = cc;
                sr += cr;
                sc += cc;
                for (int32_t d = 0; d < ndirs; ++d) {
                    int32_t nr = cr + dr8[d];
                    int32_t nc = cc + dc8[d];
                    if (nr >= 0 && nr < H && nc >= 0 && nc < W) {
                        int32_t ni = nr * W + nc;
                        if (!vis[ni] && grid_pid_out[ni] == pid) {
                            vis[ni] = 1;
                            queue[qt++] = ni;
                        }
                    }
                }
            }
            if (ncc < max_cc) {
                int32_t base = ncc * 8;
                cc_out[base + 0] = pid;
                cc_out[base + 1] = area;
                cc_out[base + 2] = r0;
                cc_out[base + 3] = c0;
                cc_out[base + 4] = r1;
                cc_out[base + 5] = c1;
                cc_out[base + 6] = (int32_t)sr;
                cc_out[base + 7] = (int32_t)sc;
                ncc++;
            }
        }
    }
    free(vis);
    free(queue);
    return ncc;
}

/* Greatest common divisor helper for exact tile-size detection */
static int32_t gcd_i32(int32_t a, int32_t b) {
    if (a < 0) a = -a;
    if (b < 0) b = -b;
    while (b != 0) {
        int32_t t = a % b;
        a = b;
        b = t;
    }
    return a;
}

/* Detect uniform pixel tile size (tile_h, tile_w) from row/col color transition GCDs. */
void rgb_detect_tile_size(const int32_t *grid_pid, int32_t H, int32_t W,
                          int32_t *tile_h_out, int32_t *tile_w_out) {
    int32_t gh = H;
    for (int32_t r = 1; r < H; ++r) {
        int changed = 0;
        const int32_t *prev = grid_pid + (r - 1) * W;
        const int32_t *cur = grid_pid + r * W;
        for (int32_t c = 0; c < W; ++c) {
            if (prev[c] != cur[c]) { changed = 1; break; }
        }
        if (changed) gh = gcd_i32(gh, r);
    }
    int32_t gw = W;
    for (int32_t c = 1; c < W; ++c) {
        int changed = 0;
        for (int32_t r = 0; r < H; ++r) {
            if (grid_pid[r * W + c - 1] != grid_pid[r * W + c]) { changed = 1; break; }
        }
        if (changed) gw = gcd_i32(gw, c);
    }
    if (gh <= 0 || gh == H) gh = 1;
    if (gw <= 0 || gw == W) gw = 1;
    *tile_h_out = gh;
    *tile_w_out = gw;
}

/* -------------------------------------------------------------------------
 * 3. Linear-space LCS length on int32 token arrays
 * ------------------------------------------------------------------------- */

int32_t lcs_len_i32(const int32_t *a, int32_t m, const int32_t *b, int32_t n) {
    if (m <= 0 || n <= 0 || !a || !b) return 0;
    int32_t *dp = (int32_t *)calloc((size_t)(n + 1), sizeof(int32_t));
    if (!dp) return -1;
    for (int32_t i = 0; i < m; ++i) {
        int32_t prev = 0;
        int32_t ai = a[i];
        for (int32_t j = 1; j <= n; ++j) {
            int32_t cur = dp[j];
            if (ai == b[j - 1]) {
                dp[j] = prev + 1;
            } else if (dp[j - 1] > dp[j]) {
                dp[j] = dp[j - 1];
            }
            prev = cur;
        }
    }
    int32_t res = dp[n];
    free(dp);
    return res;
}

/* -------------------------------------------------------------------------
 * 4. Compact BWT + Checkpointed FM-Index over raw uint8 byte streams
 *    Inspired by `infini-gram mini` (EMNLP 2025, arXiv:2506.12229):
 *      - O(|Q|) exact backward-search counting independent of corpus size N
 *      - Subsampled suffix array (stride SA_STRIDE) + rank checkpoints (CKPT=64)
 * ------------------------------------------------------------------------- */

#define FM_SIGMA 256
#define FM_CKPT  64

typedef struct {
    int32_t n;
    int32_t sa_stride;
    int32_t n_ckpts;
    int32_t n_sa_samp;
    int32_t C[FM_SIGMA + 1];
    uint8_t *bwt;
    int32_t *occ;       /* flattened [n_ckpts * FM_SIGMA] cumulative byte counts */
    int32_t *sa_samp;   /* SA[i] for i % sa_stride == 0 */
} FMIndexHandle;

int32_t fm_build_bwt_bytes(
    const uint8_t *text,
    int32_t n,
    int32_t sa_stride,
    uint8_t *bwt_out,
    int32_t *c_out,
    int32_t *occ_out,
    int32_t *sa_samp_out
) {
    if (n <= 0 || !text || !bwt_out || !c_out || !occ_out || !sa_samp_out) return -1;
    if (sa_stride <= 0) sa_stride = 16;

    /* Promote bytes to int32 with sentinel 0 shifted by +1 so we reuse O(N log^2 N) doubling SA */
    int32_t m = n + 1;
    int32_t *toks = (int32_t *)malloc((size_t)m * sizeof(int32_t));
    int32_t *sa = (int32_t *)malloc((size_t)m * sizeof(int32_t));
    if (!toks || !sa) {
        free(toks); free(sa);
        return -1;
    }
    for (int32_t i = 0; i < n; ++i) toks[i] = (int32_t)text[i] + 1;
    toks[n] = 0; /* unique smallest sentinel */

    int32_t rc = sa_build_i32(toks, m, sa);
    free(toks);
    if (rc < 0) {
        free(sa);
        return -1;
    }

    int32_t counts[FM_SIGMA];
    memset(counts, 0, sizeof(counts));
    int32_t running[FM_SIGMA];
    memset(running, 0, sizeof(running));

    int32_t n_ckpts = (m / FM_CKPT) + 1;
    memset(occ_out, 0, (size_t)n_ckpts * FM_SIGMA * sizeof(int32_t));

    int32_t samp_i = 0;
    for (int32_t i = 0; i < m; ++i) {
        if ((i % FM_CKPT) == 0) {
            memcpy(occ_out + (size_t)(i / FM_CKPT) * FM_SIGMA, running, sizeof(running));
        }
        int32_t pos = sa[i];
        if ((i % sa_stride) == 0) {
            sa_samp_out[samp_i++] = pos;
        }
        /* Store 0 for sentinel position (sa[i]==0); caller tracks primary_row for exact LF! */
        uint8_t ch = (pos == 0) ? 0 : text[pos - 1];
        bwt_out[i] = ch;
        if (pos != 0) {
            counts[ch]++;
            running[ch]++;
        }
    }
    /* C[b] = 1 (for sentinel row 0) + sum_{c < b} counts[c] */
    int32_t acc = 1;
    for (int32_t b = 0; b < FM_SIGMA; ++b) {
        c_out[b] = acc;
        acc += counts[b];
    }
    c_out[FM_SIGMA] = acc;

    /* Find primary row where sa[i] == 0 (returned >= 0) */
    int32_t primary_row = 0;
    for (int32_t i = 0; i < m; ++i) {
        if (sa[i] == 0) { primary_row = i; break; }
    }
    free(sa);
    return primary_row;
}

static inline int32_t fm_rank_byte(
    const uint8_t *bwt,
    const int32_t *occ,
    int32_t primary_row,
    uint8_t ch,
    int32_t idx /* exclusive [0..m] */
) {
    int32_t blk = idx / FM_CKPT;
    int32_t base = blk * FM_CKPT;
    int32_t r = occ[(size_t)blk * FM_SIGMA + ch];
    for (int32_t i = base; i < idx; ++i) {
        if (i != primary_row && bwt[i] == ch) r++;
    }
    return r;
}

int32_t fm_search_range_bytes(
    const uint8_t *bwt,
    const int32_t *c_arr,
    const int32_t *occ,
    int32_t m,
    int32_t primary_row,
    const uint8_t *pat,
    int32_t pat_len,
    int32_t *lo_out,
    int32_t *hi_out
) {
    if (!bwt || !c_arr || !occ || !pat || pat_len <= 0 || m <= 1) {
        if (lo_out) *lo_out = 0;
        if (hi_out) *hi_out = 0;
        return 0;
    }
    int32_t lo = 0, hi = m;
    for (int32_t k = pat_len - 1; k >= 0; --k) {
        uint8_t ch = pat[k];
        lo = c_arr[ch] + fm_rank_byte(bwt, occ, primary_row, ch, lo);
        hi = c_arr[ch] + fm_rank_byte(bwt, occ, primary_row, ch, hi);
        if (lo >= hi) {
            if (lo_out) *lo_out = 0;
            if (hi_out) *hi_out = 0;
            return 0;
        }
    }
    if (lo_out) *lo_out = lo;
    if (hi_out) *hi_out = hi;
    return hi - lo;
}

int32_t fm_locate_rows(
    const uint8_t *bwt,
    const int32_t *c_arr,
    const int32_t *occ,
    const int32_t *sa_samp,
    int32_t sa_stride,
    int32_t primary_row,
    int32_t lo,
    int32_t hi,
    int32_t *pos_out,
    int32_t max_out
) {
    if (!bwt || !c_arr || !occ || !sa_samp || !pos_out || max_out <= 0 || lo >= hi) return 0;
    int32_t written = 0;
    for (int32_t row = lo; row < hi && written < max_out; ++row) {
        int32_t r = row;
        int32_t steps = 0;
        while ((r % sa_stride) != 0) {
            if (r == primary_row) {
                pos_out[written++] = steps;
                r = -1;
                break;
            }
            uint8_t ch = bwt[r];
            r = c_arr[ch] + fm_rank_byte(bwt, occ, primary_row, ch, r);
            steps++;
        }
        if (r >= 0) {
            pos_out[written++] = sa_samp[r / sa_stride] + steps;
        }
    }
    return written;
}

/* SoftMatcha 2-style 2-stage sparse bigram prefix directory (65,536 buckets).
 * Precomputes exact FM-index ranges [lo, hi) for every 2-byte pattern (b0, b1)
 * so backward search skips the final 2 rank iterations with a single O(1) lookup! */
void fm_build_bigram_dir(
    const uint8_t *bwt,
    const int32_t *c_arr,
    const int32_t *occ,
    int32_t primary_row,
    int32_t *dir_lo,
    int32_t *dir_hi
) {
    if (!bwt || !c_arr || !occ || !dir_lo || !dir_hi) return;
    for (int32_t b1 = 0; b1 < FM_SIGMA; ++b1) {
        int32_t lo1 = c_arr[b1];
        int32_t hi1 = c_arr[b1 + 1];
        if (lo1 >= hi1) {
            for (int32_t b0 = 0; b0 < FM_SIGMA; ++b0) {
                int32_t key = (b0 << 8) | b1;
                dir_lo[key] = 0;
                dir_hi[key] = 0;
            }
            continue;
        }
        /* Fast bulk rank difference over [lo1, hi1) using checkpoint delta when large */
        for (int32_t b0 = 0; b0 < FM_SIGMA; ++b0) {
            int32_t r_lo = fm_rank_byte(bwt, occ, primary_row, (uint8_t)b0, lo1);
            int32_t r_hi = fm_rank_byte(bwt, occ, primary_row, (uint8_t)b0, hi1);
            int32_t key = (b0 << 8) | b1;
            if (r_lo < r_hi) {
                dir_lo[key] = c_arr[b0] + r_lo;
                dir_hi[key] = c_arr[b0] + r_hi;
            } else {
                dir_lo[key] = 0;
                dir_hi[key] = 0;
            }
        }
    }
}

int32_t fm_search_range_staged(
    const uint8_t *bwt,
    const int32_t *c_arr,
    const int32_t *occ,
    const int32_t *dir_lo,
    const int32_t *dir_hi,
    int32_t m,
    int32_t primary_row,
    const uint8_t *pat,
    int32_t pat_len,
    int32_t *lo_out,
    int32_t *hi_out
) {
    if (!bwt || !c_arr || !occ || !pat || pat_len <= 0 || m <= 1) {
        if (lo_out) *lo_out = 0;
        if (hi_out) *hi_out = 0;
        return 0;
    }
    int32_t lo, hi, start_k;
    if (pat_len == 1) {
        uint8_t c0 = pat[0];
        lo = c_arr[c0];
        hi = c_arr[c0 + 1];
        start_k = -1;
    } else if (dir_lo && dir_hi) {
        int32_t key = ((int32_t)pat[pat_len - 2] << 8) | (int32_t)pat[pat_len - 1];
        lo = dir_lo[key];
        hi = dir_hi[key];
        if (lo >= hi) {
            if (lo_out) *lo_out = 0;
            if (hi_out) *hi_out = 0;
            return 0;
        }
        start_k = pat_len - 3;
    } else {
        return fm_search_range_bytes(bwt, c_arr, occ, m, primary_row, pat, pat_len, lo_out, hi_out);
    }
    for (int32_t k = start_k; k >= 0; --k) {
        uint8_t ch = pat[k];
        lo = c_arr[ch] + fm_rank_byte(bwt, occ, primary_row, ch, lo);
        hi = c_arr[ch] + fm_rank_byte(bwt, occ, primary_row, ch, hi);
        if (lo >= hi) {
            if (lo_out) *lo_out = 0;
            if (hi_out) *hi_out = 0;
            return 0;
        }
    }
    if (lo_out) *lo_out = lo;
    if (hi_out) *hi_out = hi;
    return hi - lo;
}

/* -------------------------------------------------------------------------
 * Phase J3: C99 Observational-Equivalence 64-bit Hashing (SyMetric/OE-SyGuS)
 *           + PRO-LONG / SEMCACHE Append-Only 64-bit SimHash Episode Ring
 * ------------------------------------------------------------------------- */

static inline uint64_t _splitmix64(uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

void oe_hash64_batch(
    const int64_t *vals,
    int32_t m_rows,
    int32_t k_cols,
    uint64_t *out_hashes
) {
    if (!vals || !out_hashes || m_rows <= 0 || k_cols <= 0) return;
    for (int32_t r = 0; r < m_rows; ++r) {
        uint64_t h = 0xcbf29ce484222325ULL;
        const int64_t *row = vals + (size_t)r * (size_t)k_cols;
        for (int32_t c = 0; c < k_cols; ++c) {
            uint64_t v = _splitmix64((uint64_t)row[c] ^ ((uint64_t)c * 0x517cc1b727220a95ULL));
            h ^= v;
            h *= 0x100000001b3ULL;
        }
        out_hashes[r] = _splitmix64(h);
    }
}

int32_t symetric_l1_nearest(
    const double *cand_rows,
    const double *target,
    int32_t m_rows,
    int32_t k_cols,
    double *best_dist_out
) {
    if (!cand_rows || !target || m_rows <= 0 || k_cols <= 0) {
        if (best_dist_out) *best_dist_out = 1e300;
        return -1;
    }
    int32_t best_i = -1;
    double best_d = 1e300;
    for (int32_t r = 0; r < m_rows; ++r) {
        const double *row = cand_rows + (size_t)r * (size_t)k_cols;
        double d = 0.0;
        for (int32_t c = 0; c < k_cols; ++c) {
            double diff = row[c] - target[c];
            d += diff < 0.0 ? -diff : diff;
            if (d >= best_d) break;
        }
        if (d < best_d) {
            best_d = d;
            best_i = r;
        }
    }
    if (best_dist_out) *best_dist_out = best_d;
    return best_i;
}

int32_t semcache_ring_topk(
    const uint64_t *ring_keys,
    int32_t n_entries,
    uint64_t query_key,
    int32_t max_hamming,
    int32_t top_k,
    int32_t *out_idx,
    int32_t *out_dist
) {
    if (!ring_keys || !out_idx || !out_dist || n_entries <= 0 || top_k <= 0) return 0;
    int32_t found = 0;
    for (int32_t i = 0; i < n_entries; ++i) {
        int32_t d = __builtin_popcountll(ring_keys[i] ^ query_key);
        if (d > max_hamming) continue;
        if (found < top_k) {
            int32_t pos = found++;
            while (pos > 0 && out_dist[pos - 1] > d) {
                out_dist[pos] = out_dist[pos - 1];
                out_idx[pos] = out_idx[pos - 1];
                --pos;
            }
            out_dist[pos] = d;
            out_idx[pos] = i;
        } else if (d < out_dist[top_k - 1]) {
            int32_t pos = top_k - 1;
            while (pos > 0 && out_dist[pos - 1] > d) {
                out_dist[pos] = out_dist[pos - 1];
                out_idx[pos] = out_idx[pos - 1];
                --pos;
            }
            out_dist[pos] = d;
            out_idx[pos] = i;
        }
    }
    return found;
}

/* Phase K2: COGS / ObsEGraph (FMCAD 2026) coarse-to-fine counterexample e-class splitting.
 * Mixes each term's current 64-bit observational class signature with its newly observed
 * integer output on counterexample `cex_step` in a single O(n_terms) cache-line pass. */
void cogs_split_eclasses_u64(
    uint64_t *class_sigs,
    const int64_t *obs_vals,
    int32_t n_terms,
    uint64_t cex_salt
) {
    if (!class_sigs || !obs_vals || n_terms <= 0) return;
    uint64_t s = _splitmix64(cex_salt ^ 0x9e3779b97f4a7c15ULL);
    for (int32_t i = 0; i < n_terms; ++i) {
        uint64_t v = _splitmix64((uint64_t)obs_vals[i] ^ s);
        class_sigs[i] = _splitmix64(class_sigs[i] ^ (v * 0x100000001b3ULL));
    }
}

/* Phase K3: Contracting Sparse Tsetlin Machine bitwise clause evaluation (0 floats).
 * Each clause c has `n_words` uint64 positive literals and `n_words` uint64 negated literals.
 * Clause c fires iff (feat & pos) == pos AND (feat & neg) == 0. Returns signed vote sum. */
int32_t sparse_tm_vote_u64(
    const uint64_t *feat_words,
    const uint64_t *pos_masks,
    const uint64_t *neg_masks,
    const int8_t *polarity,
    int32_t n_clauses,
    int32_t n_words
) {
    if (!feat_words || !pos_masks || !neg_masks || !polarity || n_clauses <= 0 || n_words <= 0) {
        return 0;
    }
    int32_t total = 0;
    for (int32_t c = 0; c < n_clauses; ++c) {
        const uint64_t *pm = pos_masks + (size_t)c * (size_t)n_words;
        const uint64_t *nm = neg_masks + (size_t)c * (size_t)n_words;
        int ok = 1;
        uint64_t active = 0ULL;
        for (int32_t w = 0; w < n_words; ++w) {
            uint64_t fw = feat_words[w];
            uint64_t p = pm[w];
            uint64_t n = nm[w];
            active |= (p | n);
            if (((fw & p) != p) || ((fw & n) != 0ULL)) {
                ok = 0;
                break;
            }
        }
        if (ok && active != 0ULL) {
            total += (int32_t)polarity[c];
        }
    }
    return total;
}

/* Phase K2: SoftMatcha 2 (ICML 2026) staged 2-byte directory exact suffix-array range lookup. */
int32_t staged_sa_find_range(
    const uint8_t *text,
    int32_t text_len,
    const int32_t *sa,
    int32_t lo_init,
    int32_t hi_init,
    const uint8_t *pat,
    int32_t pat_len,
    int32_t *out_lo,
    int32_t *out_hi
) {
    if (!text || !sa || !pat || pat_len <= 0 || lo_init >= hi_init) {
        if (out_lo) *out_lo = 0;
        if (out_hi) *out_hi = 0;
        return 0;
    }
    int32_t l = lo_init, r = hi_init;
    while (l < r) {
        int32_t mid = l + ((r - l) >> 1);
        int32_t pos = sa[mid];
        int32_t avail = text_len - pos;
        int32_t cmp_len = pat_len < avail ? pat_len : avail;
        int cmp = 0;
        for (int32_t k = 0; k < cmp_len; ++k) {
            if (text[pos + k] != pat[k]) {
                cmp = (int)text[pos + k] - (int)pat[k];
                break;
            }
        }
        if (cmp == 0 && avail < pat_len) cmp = -1;
        if (cmp < 0) l = mid + 1;
        else r = mid;
    }
    int32_t first = l;
    r = hi_init;
    while (l < r) {
        int32_t mid = l + ((r - l) >> 1);
        int32_t pos = sa[mid];
        int32_t avail = text_len - pos;
        int32_t cmp_len = pat_len < avail ? pat_len : avail;
        int cmp = 0;
        for (int32_t k = 0; k < cmp_len; ++k) {
            if (text[pos + k] != pat[k]) {
                cmp = (int)text[pos + k] - (int)pat[k];
                break;
            }
        }
        if (cmp == 0 && avail < pat_len) cmp = -1;
        if (cmp <= 0) l = mid + 1;
        else r = mid;
    }
    if (out_lo) *out_lo = first;
    if (out_hi) *out_hi = l;
    return l - first;
}

/* Phase L2: L# Apartness Automata fast pairwise witness detector (Vaandrager et al. 2022).
 * Given `n_rows` observation rows of `n_cols` uint64 outputs, finds the first input column `k`
 * where row_a[k] != row_b[k] (ignoring sentinel `unknown_val`), returning `k` or `-1` if compatible.
 */
int32_t apartness_find_witness_u64(
    const uint64_t *row_a,
    const uint64_t *row_b,
    int32_t n_cols,
    uint64_t unknown_val
) {
    if (!row_a || !row_b || n_cols <= 0) return -1;
    for (int32_t k = 0; k < n_cols; ++k) {
        uint64_t a = row_a[k];
        uint64_t b = row_b[k];
        if (a != unknown_val && b != unknown_val && a != b) {
            return k;
        }
    }
    return -1;
}

/* Phase L3: Graph Tsetlin Machine (Granmo et al., arXiv:2507.14874 rev May 2026) — 0 floats!
 * Performs 1-hop CSR bitwise OR message passing from neighbor nodes into each node's augmented
 * bitset `[own_words | nbr_words]` (width = 2 * n_words uint64s) and evaluates `n_clauses`
 * positive/negative Tsetlin literal masks in parallel per node, summing signed polarity votes.
 */
void graph_tm_propagate_vote_u64(
    int32_t n_nodes,
    int32_t n_words,
    const uint64_t *node_feats,
    const int32_t *csr_offsets,
    const int32_t *csr_neighbors,
    int32_t n_clauses,
    const uint64_t *pos_masks,
    const uint64_t *neg_masks,
    const int8_t *polarity,
    int32_t *out_votes
) {
    if (!node_feats || !csr_offsets || !pos_masks || !neg_masks || !polarity || !out_votes) return;
    if (n_nodes <= 0 || n_words <= 0 || n_clauses <= 0) return;
    int32_t stride = n_words * 2;
    /* Stack buffer for common <= 256-bit (4 word) feature graphs; cap safely at 32 words. */
    uint64_t nbr_buf[32];
    int32_t w_cap = n_words < 32 ? n_words : 32;
    for (int32_t u = 0; u < n_nodes; ++u) {
        const uint64_t *own = node_feats + (size_t)u * (size_t)n_words;
        for (int32_t w = 0; w < w_cap; ++w) nbr_buf[w] = 0ULL;
        int32_t e0 = csr_offsets[u];
        int32_t e1 = csr_offsets[u + 1];
        for (int32_t e = e0; e < e1; ++e) {
            int32_t v = csr_neighbors[e];
            if (v >= 0 && v < n_nodes) {
                const uint64_t *vf = node_feats + (size_t)v * (size_t)n_words;
                for (int32_t w = 0; w < w_cap; ++w) nbr_buf[w] |= vf[w];
            }
        }
        int32_t vote = 0;
        for (int32_t c = 0; c < n_clauses; ++c) {
            const uint64_t *pm = pos_masks + (size_t)c * (size_t)stride;
            const uint64_t *nm = neg_masks + (size_t)c * (size_t)stride;
            int ok = 1;
            uint64_t active = 0ULL;
            for (int32_t w = 0; w < w_cap; ++w) {
                uint64_t fw = own[w];
                uint64_t p = pm[w];
                uint64_t n = nm[w];
                active |= (p | n);
                if (((fw & p) != p) || ((fw & n) != 0ULL)) {
                    ok = 0;
                    break;
                }
            }
            if (ok) {
                for (int32_t w = 0; w < w_cap; ++w) {
                    uint64_t fw = nbr_buf[w];
                    uint64_t p = pm[n_words + w];
                    uint64_t n = nm[n_words + w];
                    active |= (p | n);
                    if (((fw & p) != p) || ((fw & n) != 0ULL)) {
                        ok = 0;
                        break;
                    }
                }
            }
            if (ok && active != 0ULL) vote += (int32_t)polarity[c];
        }
        out_votes[u] = vote;
    }
}

/* Phase L3: SoftMatcha 2 (ICML 2026) dynamic corpus-aware bigram pruning filter.
 * Given a candidate byte pattern, verifies in O(|pat|) table lookups (0 disk/SA scans) that
 * every 2-byte bigram has non-empty suffix-array directory support (`dir_lo[bg] < dir_hi[bg]`).
 */
int32_t softmatcha2_all_bigrams_present(
    const uint8_t *pat,
    int32_t pat_len,
    const int32_t *dir_lo,
    const int32_t *dir_hi
) {
    if (!pat || !dir_lo || !dir_hi || pat_len < 2) return 1;
    int32_t min_span = 0x7fffffff;
    for (int32_t i = 0; i + 1 < pat_len; ++i) {
        uint32_t bg = ((uint32_t)pat[i] << 8) | (uint32_t)pat[i + 1];
        int32_t span = dir_hi[bg] - dir_lo[bg];
        if (span <= 0) return 0;
        if (span < min_span) min_span = span;
    }
    return min_span;
}

/* Phase M2/M3: Differentiable Weightless Network (DWN / BitLogic 2026) LUT-6 batch forward pass.
 * Strictly zero floats, zero multiply-adds: each node is a single uint64_t 64-bit Boolean truth
 * table indexed by 6 routed input feature bits. Returns class vote counts per sample.
 */
void dwn_lut6_eval_batch_u64(
    const uint64_t *feat_bits,   /* [n_samples * n_words] */
    int32_t n_samples,
    int32_t n_words,
    const uint64_t *lut_tables,  /* [n_luts] */
    const int32_t *lut_wiring,   /* [n_luts * 6] bit indices into sample feature vector */
    const int32_t *lut_class,    /* [n_luts] target class index [0..n_classes-1] */
    int32_t n_luts,
    int32_t n_classes,
    int32_t *out_votes           /* [n_samples * n_classes], zeroed & filled */
) {
    if (!feat_bits || !lut_tables || !lut_wiring || !lut_class || !out_votes) return;
    if (n_samples <= 0 || n_words <= 0 || n_luts <= 0 || n_classes <= 0) return;
    int32_t max_bit = n_words * 64;
    for (int32_t s = 0; s < n_samples; ++s) {
        const uint64_t *sf = feat_bits + (size_t)s * (size_t)n_words;
        int32_t *sv = out_votes + (size_t)s * (size_t)n_classes;
        for (int32_t c = 0; c < n_classes; ++c) sv[c] = 0;
        for (int32_t l = 0; l < n_luts; ++l) {
            const int32_t *w = lut_wiring + (size_t)l * 6u;
            uint32_t addr = 0u;
            for (int32_t k = 0; k < 6; ++k) {
                int32_t bi = w[k];
                if (bi >= 0 && bi < max_bit) {
                    uint32_t bit = (uint32_t)((sf[bi >> 6] >> (bi & 63)) & 1ULL);
                    addr |= (bit << (uint32_t)k);
                }
            }
            if ((lut_tables[l] >> addr) & 1ULL) {
                int32_t cls = lut_class[l];
                if (cls >= 0 && cls < n_classes) sv[cls] += 1;
            }
        }
    }
}

/* Phase M2/M3: Fixed-point byte-context novelty / order-k match surprise scorer (0 floats).
 * Uses a fast 2^15-slot direct-mapped FNV-1a context table over orders 1..4 (CTW/CTS-style).
 * Returns scaled surprise in Q8 bits (divide by 256.0 in Python for exact bits).
 */
uint64_t cts_context_surprise_q8(
    const uint8_t *train,
    int32_t train_len,
    const uint8_t *query,
    int32_t query_len
) {
    enum { SLOTS = 32768, MASK = SLOTS - 1 };
    static uint32_t stamp = 0;
    static uint32_t slot_stamp[SLOTS];
    static uint32_t slot_sig[SLOTS];
    static uint16_t slot_cnt[SLOTS];
    if (!query || query_len <= 0) return 0ULL;
    stamp += 1u;
    if (stamp == 0u) {
        for (int i = 0; i < SLOTS; ++i) slot_stamp[i] = 0u;
        stamp = 1u;
    }
    if (train && train_len > 0) {
        for (int32_t i = 0; i < train_len; ++i) {
            uint32_t h = 2166136261u ^ (uint32_t)train[i];
            h *= 16777619u;
            for (int32_t ord = 1; ord <= 4 && i - ord >= 0; ++ord) {
                h ^= (uint32_t)train[i - ord];
                h *= 16777619u;
                uint32_t idx = (h ^ (h >> 15)) & (uint32_t)MASK;
                uint32_t sig = h ^ ((uint32_t)ord << 28);
                if (slot_stamp[idx] != stamp || slot_sig[idx] != sig) {
                    slot_stamp[idx] = stamp;
                    slot_sig[idx] = sig;
                    slot_cnt[idx] = 1u;
                } else if (slot_cnt[idx] < 65535u) {
                    slot_cnt[idx] += 1u;
                }
            }
        }
    }
    /* Longer matched context = exponentially lower bits per byte (KT-like Q8 table). */
    static const uint32_t ord_bits_q8[5] = { 2048u, 1152u, 640u, 320u, 144u };
    uint64_t total_q8 = 0ULL;
    for (int32_t i = 0; i < query_len; ++i) {
        int32_t best_ord = 0;
        uint32_t best_cnt = 0u;
        uint32_t h = 2166136261u ^ (uint32_t)query[i];
        h *= 16777619u;
        for (int32_t ord = 1; ord <= 4 && i - ord >= 0; ++ord) {
            h ^= (uint32_t)query[i - ord];
            h *= 16777619u;
            uint32_t idx = (h ^ (h >> 15)) & (uint32_t)MASK;
            uint32_t sig = h ^ ((uint32_t)ord << 28);
            if (slot_stamp[idx] == stamp && slot_sig[idx] == sig) {
                best_ord = ord;
                best_cnt = slot_cnt[idx];
            }
        }
        uint32_t bq = ord_bits_q8[best_ord];
        if (best_cnt >= 8u && bq > 64u) bq -= 48u;
        else if (best_cnt >= 3u && bq > 32u) bq -= 24u;
        total_q8 += (uint64_t)bq;
    }
    return total_q8;
}

/* --------------------------------------------------------------------------
 * Phase N0: RLBWT Move Structure (Nishimoto-Tabei / arXiv:2603.22147)
 * Single flat table of r BWT runs: O(r) space, O(1) LF step + fast-forward.
 * -------------------------------------------------------------------------- */
int32_t move_bwt_lf_step(
    int32_t i,
    int32_t j,
    int32_t n_runs,
    const int32_t *run_p,
    const int32_t *run_pi,
    const int32_t *run_xi,
    int32_t *out_j
) {
    if (j < 0 || j >= n_runs) { *out_j = -1; return -1; }
    int32_t i_next = run_pi[j] + (i - run_p[j]);
    int32_t jj = run_xi[j];
    while (jj + 1 < n_runs && run_p[jj + 1] <= i_next) {
        jj++;
    }
    while (jj > 0 && run_p[jj] > i_next) {
        jj--;
    }
    *out_j = jj;
    return i_next;
}

int32_t move_bwt_count_u8(
    const uint8_t *run_c,
    const int32_t *run_p,
    const int32_t *run_pi,
    const int32_t *run_xi,
    int32_t n_runs,
    int32_t text_len,
    const uint8_t *pat,
    int32_t pat_len
) {
    if (pat_len <= 0 || n_runs <= 0 || text_len <= 0) return 0;
    int32_t s = 0, e = text_len;
    int32_t rs = 0, re = n_runs - 1;
    for (int32_t k = pat_len - 1; k >= 0; --k) {
        uint8_t c = pat[k];
        /* First run in [rs..re] with character c */
        int32_t fs = rs;
        while (fs <= re && run_c[fs] != c) fs++;
        if (fs > re) return 0;
        int32_t sc = (fs == rs) ? s : run_p[fs];
        /* Last run in [fs..re] with character c */
        int32_t fe = re;
        while (fe >= fs && run_c[fe] != c) fe--;
        if (fe < fs) return 0;
        int32_t run_end = (fe + 1 < n_runs) ? run_p[fe + 1] : text_len;
        int32_t ec_incl = ((fe == re) ? e : run_end) - 1;
        if (sc > ec_incl) return 0;
        int32_t nrs = 0, nre = 0;
        s = move_bwt_lf_step(sc, fs, n_runs, run_p, run_pi, run_xi, &nrs);
        int32_t e_incl = move_bwt_lf_step(ec_incl, fe, n_runs, run_p, run_pi, run_xi, &nre);
        e = e_incl + 1;
        rs = nrs;
        re = nre;
        if (s >= e) return 0;
    }
    return e - s;
}

/* --------------------------------------------------------------------------
 * Phase N4: Pure-C99 Zero-Numpy 64x64 16-Color ARC-AGI-3 Objectizer
 * Outputs 8 int32 fields per object:
 *   [color, area, min_r, min_c, max_r, max_c, sum_r, sum_c]
 * Plus exact horizontal/vertical symmetry mask packed into color's upper bits?
 * No, keep fields clean: 10 int32s/obj: [color, area, r0, c0, r1, c1, sr, sc, sym_mask, perim]
 * -------------------------------------------------------------------------- */
int32_t arc3_segment_64x64_u8(
    const uint8_t *grid,
    int32_t height,
    int32_t width,
    int32_t bg_color,
    int32_t max_objs,
    int32_t *out_objs
) {
    if (!grid || !out_objs || height <= 0 || width <= 0 || height * width > 4096 || max_objs <= 0) {
        return 0;
    }
    const int32_t n = height * width;
    uint8_t visited[4096];
    int16_t queue[4096];
    uint16_t obj_cells[4096];
    memset(visited, 0, (size_t)n);
    int32_t n_objs = 0;
    static const int32_t dr[4] = { -1, 1, 0, 0 };
    static const int32_t dc[4] = { 0, 0, -1, 1 };

    for (int32_t idx = 0; idx < n && n_objs < max_objs; ++idx) {
        if (visited[idx]) continue;
        uint8_t col = grid[idx];
        if ((int32_t)col == bg_color) { visited[idx] = 1; continue; }
        int32_t qh = 0, qt = 0, nc = 0;
        queue[qt++] = (int16_t)idx;
        visited[idx] = 1;
        int32_t r0 = height, c0 = width, r1 = -1, c1 = -1;
        int32_t sr = 0, sc = 0, perim = 0;
        while (qh < qt) {
            int32_t cur = queue[qh++];
            obj_cells[nc++] = (uint16_t)cur;
            int32_t r = cur / width;
            int32_t c = cur % width;
            if (r < r0) r0 = r;
            if (r > r1) r1 = r;
            if (c < c0) c0 = c;
            if (c > c1) c1 = c;
            sr += r; sc += c;
            for (int32_t d = 0; d < 4; ++d) {
                int32_t nr = r + dr[d], nc_ = c + dc[d];
                if (nr < 0 || nr >= height || nc_ < 0 || nc_ >= width) {
                    perim++;
                } else {
                    int32_t ni = nr * width + nc_;
                    if (grid[ni] != col) {
                        perim++;
                    } else if (!visited[ni]) {
                        visited[ni] = 1;
                        queue[qt++] = (int16_t)ni;
                    }
                }
            }
        }
        /* Compute exact reflection symmetry flags inside bounding box: bit0=H, bit1=V */
        int32_t sym_h = 1, sym_v = 1;
        for (int32_t ci = 0; ci < nc && (sym_h || sym_v); ++ci) {
            int32_t p = obj_cells[ci];
            int32_t r = p / width, c = p % width;
            if (sym_h && grid[r * width + (c0 + c1 - c)] != col) sym_h = 0;
            if (sym_v && grid[(r0 + r1 - r) * width + c] != col) sym_v = 0;
        }
        int32_t *dst = out_objs + (n_objs * 10);
        dst[0] = (int32_t)col;
        dst[1] = nc;
        dst[2] = r0;
        dst[3] = c0;
        dst[4] = r1;
        dst[5] = c1;
        dst[6] = sr;
        dst[7] = sc;
        dst[8] = sym_h | (sym_v << 1);
        dst[9] = perim;
        n_objs++;
    }
    return n_objs;
}

/* =========================================================================
 * Phase O3-A: PtrHash-style 8-bit pilot Minimal Perfect Hash lookup
 * (`arXiv:2502.15539`, SEA 2025): O(1) single pilot read + optional remap.
 * ========================================================================= */
static inline uint64_t _mix64(uint64_t x) {
    x ^= x >> 30;
    x *= 0xbf58476d1ce4e5b9ULL;
    x ^= x >> 27;
    x *= 0x94d049bb133111ebULL;
    x ^= x >> 31;
    return x;
}

int32_t ptrhash_query_u64(
    uint64_t key_hash,
    const uint8_t *pilots,
    int32_t n_buckets,
    int32_t n_slots,
    int32_t n_keys,
    const int32_t *remap_vals,
    int32_t n_remap
) {
    if (n_buckets <= 0 || n_slots <= 0 || n_keys <= 0) return -1;
    int32_t b = (int32_t)(key_hash % (uint64_t)n_buckets);
    uint8_t pilot = pilots[b];
    uint64_t hp = _mix64(key_hash ^ ((uint64_t)pilot * 0x9e3779b97f4a7c15ULL));
    int32_t slot = (int32_t)(hp % (uint64_t)n_slots);
    if (slot < n_keys) return slot;
    int32_t ridx = slot - n_keys;
    if (remap_vals != NULL && ridx >= 0 && ridx < n_remap) return remap_vals[ridx];
    return -1;
}

/* =========================================================================
 * Phase O3-B: Compact Triple Ring filter/join scan over uint32 columns
 * (`arXiv:2608.03840`, Aug 2026 — wildcard = -1).
 * ========================================================================= */
int32_t ring_triple_match_u32(
    const uint32_t *col_s,
    const uint32_t *col_p,
    const uint32_t *col_o,
    int32_t n,
    int64_t q_s,
    int64_t q_p,
    int64_t q_o,
    int32_t *out_idx,
    int32_t max_out
) {
    int32_t cnt = 0;
    for (int32_t i = 0; i < n; ++i) {
        if (q_s >= 0 && (int64_t)col_s[i] != q_s) continue;
        if (q_p >= 0 && (int64_t)col_p[i] != q_p) continue;
        if (q_o >= 0 && (int64_t)col_o[i] != q_o) continue;
        if (out_idx != NULL && cnt < max_out) out_idx[cnt] = i;
        cnt++;
    }
    return cnt;
}

/* =========================================================================
 * Phase P3: Sorted uint64 shingle Jaccard top-K ranker (CSR row layout).
 *   - Deterministic tie-breaking by smaller row index.
 *   - Used by SameFileStatementTemplateSynthesizer & cross-file retrieval.
 * ========================================================================= */
int32_t ast_shingle_jaccard_topk_u64(
    const uint64_t *query,
    int32_t q_len,
    const uint64_t *data,
    const int32_t *offsets,
    int32_t n_rows,
    int32_t top_k,
    int32_t *out_idx,
    double *out_score
) {
    if (!offsets || n_rows <= 0 || top_k <= 0 || !out_idx || !out_score) return 0;
    if (top_k > n_rows) top_k = n_rows;
    int32_t k_found = 0;
    for (int32_t r = 0; r < n_rows; ++r) {
        int32_t lo = offsets[r];
        int32_t hi = offsets[r + 1];
        int32_t r_len = hi - lo;
        double score = 0.0;
        if (q_len > 0 && r_len > 0 && query && data) {
            int32_t i = 0, j = lo, inter = 0;
            while (i < q_len && j < hi) {
                uint64_t a = query[i];
                uint64_t b = data[j];
                if (a == b) {
                    inter++;
                    i++;
                    j++;
                } else if (a < b) {
                    i++;
                } else {
                    j++;
                }
            }
            int32_t uni = q_len + r_len - inter;
            score = (uni > 0) ? ((double)inter / (double)uni) : 0.0;
        }
        /* Insert into small sorted top-K buffer (descending score, ascending r) */
        if (k_found < top_k || score > out_score[k_found - 1]) {
            int32_t pos = (k_found < top_k) ? k_found++ : (k_found - 1);
            while (pos > 0 && score > out_score[pos - 1]) {
                out_score[pos] = out_score[pos - 1];
                out_idx[pos] = out_idx[pos - 1];
                pos--;
            }
            out_score[pos] = score;
            out_idx[pos] = r;
        }
    }
    return k_found;
}

/* =========================================================================
 * Phase AP3: Single-pass C99 Post-Order Tree Stats + Heavy Child + Merkle
 * Hash-Consing (Bille/Lohrey-Reh-Sieber Top-DAG & E-Stitch accelerator).
 * ========================================================================= */
static inline uint64_t _ap_splitmix64(uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

int32_t top_dag_count_dups_u64(
    const uint64_t *hashes,
    int32_t n,
    int32_t *out_unique_ids
) {
    if (!hashes || n <= 0) return 0;
    size_t cap = 16;
    size_t need = (size_t)n * 2;
    while (cap < need) cap <<= 1;
    uint64_t *keys = (uint64_t *)calloc(cap, sizeof(uint64_t));
    int32_t *vals = (int32_t *)malloc(cap * sizeof(int32_t));
    if (!keys || !vals) {
        free(keys);
        free(vals);
        return -1;
    }
    for (size_t i = 0; i < cap; i++) vals[i] = -1;
    size_t mask = cap - 1;
    int32_t next_id = 0;
    for (int32_t i = 0; i < n; i++) {
        uint64_t h = hashes[i];
        if (h == 0) h = 0x517cc1b727220a95ULL;
        size_t slot = (size_t)_ap_splitmix64(h) & mask;
        while (vals[slot] != -1 && keys[slot] != h) {
            slot = (slot + 1) & mask;
        }
        if (vals[slot] == -1) {
            keys[slot] = h;
            vals[slot] = next_id++;
        }
        if (out_unique_ids) out_unique_ids[i] = vals[slot];
    }
    free(keys);
    free(vals);
    return next_id;
}

int32_t tree_stats_merkle_i32(
    const uint64_t *labels,
    const int32_t *ch_off,
    const int32_t *children,
    int32_t n_nodes,
    int32_t *out_size,
    int32_t *out_height,
    int32_t *out_heavy,
    uint64_t *out_hash,
    int32_t *out_unique_ids
) {
    if (!labels || !ch_off || n_nodes <= 0 || !out_size || !out_height || !out_heavy || !out_hash) {
        return 0;
    }
    for (int32_t i = 0; i < n_nodes; i++) {
        int32_t lo = ch_off[i];
        int32_t hi = ch_off[i + 1];
        int32_t arity = hi - lo;
        int32_t sz = 1;
        int32_t max_h = 0;
        int32_t best_sz = -1;
        int32_t best_k = -1;
        uint64_t h = _ap_splitmix64(labels[i] ^ ((uint64_t)(uint32_t)arity * 0x9e3779b97f4a7c15ULL));
        for (int32_t k = 0; k < arity; k++) {
            int32_t cid = children[lo + k];
            if (cid < 0 || cid >= i) continue;
            int32_t csz = out_size[cid];
            int32_t ch = out_height[cid];
            sz += csz;
            if (ch > max_h) max_h = ch;
            if (csz > best_sz) {
                best_sz = csz;
                best_k = k;
            }
            h = _ap_splitmix64(h ^ (out_hash[cid] + 0x9e3779b97f4a7c15ULL + (uint64_t)(uint32_t)k));
        }
        out_size[i] = sz;
        out_height[i] = max_h + 1;
        out_heavy[i] = best_k;
        out_hash[i] = h;
    }
    return top_dag_count_dups_u64(out_hash, n_nodes, out_unique_ids);
}

/* Phase AR1: C99 BART-style batch syntactic constraint propagator over flat integer AST tuples.
 * Each candidate i has `stride` ints in `cands[i*stride .. (i+1)*stride - 1]`.
 * Each forbid rule r has `stride` ints in `forbids[r*stride ..]`, where `-1` is a wildcard hole.
 * If `req_tok >= 0`, candidate must contain `req_tok` at least once (Contains constraint).
 * If `comm_op_mask != 0` and candidate[0] matches a commutative op id in `comm_ops[0..n_comm-1]`,
 * enforces Ordered symmetry breaking: `cands[i*stride + 1] <= cands[i*stride + 2]` (when stride >= 3).
 * Writes 1 (kept) or 0 (pruned) to `out_keep[i]` and returns total kept count.
 */
int32_t bart_filter_candidates_i32(
    const int32_t *cands,
    int32_t n_cands,
    int32_t stride,
    const int32_t *forbids,
    int32_t n_forbids,
    const int32_t *comm_ops,
    int32_t n_comm,
    int32_t req_tok,
    int32_t *out_keep
) {
    if (!cands || !out_keep || n_cands <= 0 || stride <= 0) return 0;
    int32_t kept = 0;
    for (int32_t i = 0; i < n_cands; i++) {
        const int32_t *c = cands + ((int64_t)i * stride);
        int32_t ok = 1;
        if (stride >= 3 && comm_ops && n_comm > 0 && c[1] > c[2]) {
            int32_t head = c[0];
            for (int32_t k = 0; k < n_comm; k++) {
                if (comm_ops[k] == head) {
                    ok = 0;
                    break;
                }
            }
        }
        if (ok && req_tok >= 0) {
            int32_t found = 0;
            for (int32_t j = 0; j < stride; j++) {
                if (c[j] == req_tok) {
                    found = 1;
                    break;
                }
            }
            if (!found) ok = 0;
        }
        if (ok && forbids && n_forbids > 0) {
            for (int32_t r = 0; r < n_forbids; r++) {
                const int32_t *f = forbids + ((int64_t)r * stride);
                int32_t match = 1;
                for (int32_t j = 0; j < stride; j++) {
                    int32_t fv = f[j];
                    if (fv >= 0 && c[j] != fv) {
                        match = 0;
                        break;
                    }
                    if (fv == -2 && j >= 2 && c[j] != c[j - 1]) {
                        /* -2 = equality variable constraint: c[j] == c[j-1] (e.g. X == X, X - X) */
                        match = 0;
                        break;
                    }
                }
                if (match) {
                    ok = 0;
                    break;
                }
            }
        }
        out_keep[i] = ok;
        kept += ok;
    }
    return kept;
}

/* Phase AS2 (Study 26 — non-neural-program-search, Dec 2026):
 * Flat-array C99 evaluator for ensembles of shallow decision trees (e.g. 64 depth-<=4 trees,
 * 0 neural weights). Each tree `t` starts at node `tree_offsets[t]`.
 * A node with `feat[u] < 0` is a leaf contributing `leaf[u]`; otherwise branches to
 * `left[u]` if `X[row * n_feats + feat[u]] <= thresh[u]` else `right[u]`. */
int32_t gbdt_score_batch_f64(
    const double *X,
    int32_t n_rows,
    int32_t n_feats,
    const int32_t *tree_offsets,
    int32_t n_trees,
    const int32_t *feat,
    const double *thresh,
    const int32_t *left,
    const int32_t *right,
    const double *leaf,
    double base_score,
    double learning_rate,
    double *out_scores
) {
    if (!X || !out_scores || n_rows <= 0 || n_feats <= 0) return 0;
    for (int32_t r = 0; r < n_rows; ++r) {
        const double *xr = X + (size_t)r * (size_t)n_feats;
        double acc = base_score;
        for (int32_t t = 0; t < n_trees; ++t) {
            int32_t u = tree_offsets[t];
            int32_t guard = 0;
            while (u >= 0 && guard < 32) {
                int32_t f = feat[u];
                if (f < 0) {
                    acc += learning_rate * leaf[u];
                    break;
                }
                double v = (f < n_feats) ? xr[f] : 0.0;
                u = (v <= thresh[u]) ? left[u] : right[u];
                ++guard;
            }
        }
        out_scores[r] = acc;
    }
    return n_rows;
}

static double _zw_fast_sqrt(double x) {
    if (x <= 0.0) return 0.0;
    double g = (x >= 1.0) ? x : 1.0;
    for (int k = 0; k < 24; ++k) {
        double ng = 0.5 * (g + x / g);
        if (ng == g) break;
        g = ng;
    }
    return g;
}

/* Phase AS2 (Study 8): C99 batch cosine agreement between a target transformation residual
 * vector `res[dim]` and `n_ops` auto-probed operator effect descriptors `ops[n_ops * dim]`. */
int32_t residual_cosine_batch_f64(
    const double *res,
    const double *ops,
    int32_t n_ops,
    int32_t dim,
    double *out_sim
) {
    if (!res || !ops || !out_sim || n_ops <= 0 || dim <= 0) return 0;
    double rnorm = 0.0;
    for (int32_t d = 0; d < dim; ++d) rnorm += res[d] * res[d];
    rnorm = _zw_fast_sqrt(rnorm);
    if (rnorm <= 1e-12) {
        for (int32_t i = 0; i < n_ops; ++i) out_sim[i] = 0.0;
        return n_ops;
    }
    for (int32_t i = 0; i < n_ops; ++i) {
        const double *oi = ops + (size_t)i * (size_t)dim;
        double dot = 0.0, onorm = 0.0;
        for (int32_t d = 0; d < dim; ++d) {
            dot += res[d] * oi[d];
            onorm += oi[d] * oi[d];
        }
        onorm = _zw_fast_sqrt(onorm);
        out_sim[i] = (onorm > 1e-12) ? (dot / (rnorm * onorm)) : 0.0;
    }
    return n_ops;
}


