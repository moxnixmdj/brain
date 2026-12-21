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

/* ============================================================================
 * Phase AT1 + AT3 C99 Kernels (0 neural weights, 0 -lm dependency):
 *   1. dwn_lut6_score_batch_u64    — Differentiable Weightless Network (LUT-6, 0 FLOPs)
 *   2. lz78_prefix_score_u32       — LZ78 universal sequential probability assignment
 *   3. superposition_partition_u64 — HVM3/HVM4 superposition-shared prefix deduplication
 *   4. estitch_arena_compress_c99  — Full L2-resident flat-arena E-Stitch + Spine + TreeRePair
 * ============================================================================ */

static double _zw_fast_log2(double x) {
    if (x <= 0.0) return -1e9;
    union { double d; uint64_t u; } v;
    v.d = x;
    int32_t e = (int32_t)((v.u >> 52) & 0x7FFULL) - 1023;
    v.u = (v.u & 0x000FFFFFFFFFFFFFULL) | (1023ULL << 52);
    double m = v.d; /* in [1.0, 2.0) */
    double y = (m - 1.0) / (m + 1.0);
    double y2 = y * y;
    double ln_m = 2.0 * y * (1.0 + y2 * (1.0 / 3.0 + y2 * (1.0 / 5.0 + y2 * (1.0 / 7.0 + y2 * (1.0 / 9.0 + y2 * (1.0 / 11.0))))));
    return (double)e + ln_m * 1.44269504088896340736;
}

/* Phase AT3a (arXiv:2410.11112): Differentiable Weightless Network (LUT-6) — ZERO FLOPs!
 * Each uint64_t entry in `lut_bits[n_luts]` holds a complete 2^6 = 64-bit truth table.
 * Inputs are packed binary features `x_bits[n_rows * n_words]`.
 * LUTs are divided evenly across `n_classes` discriminators (luts_per_class = n_luts / n_classes).
 * Returns integer popcount score per (row, class) in `out_scores[n_rows * n_classes]`. */
int32_t dwn_lut6_score_batch_u64(
    const uint64_t *x_bits,
    int32_t n_rows,
    int32_t n_words,
    const uint64_t *lut_bits,
    const int32_t *wire_map,
    int32_t n_luts,
    int32_t n_classes,
    int32_t *out_scores
) {
    if (!x_bits || !lut_bits || !wire_map || !out_scores) return 0;
    if (n_rows <= 0 || n_words <= 0 || n_luts <= 0 || n_classes <= 0) return 0;
    int32_t lpc = n_luts / n_classes;
    if (lpc <= 0) return 0;
    int32_t max_bit = n_words * 64;
    for (int32_t r = 0; r < n_rows; ++r) {
        const uint64_t *xr = x_bits + (size_t)r * (size_t)n_words;
        int32_t *sr = out_scores + (size_t)r * (size_t)n_classes;
        for (int32_t c = 0; c < n_classes; ++c) {
            int32_t acc = 0;
            int32_t base = c * lpc;
            for (int32_t l = 0; l < lpc; ++l) {
                const int32_t *wm = wire_map + (size_t)(base + l) * 6;
                uint32_t addr = 0;
                for (int32_t k = 0; k < 6; ++k) {
                    int32_t b = wm[k];
                    if (b >= 0 && b < max_bit) {
                        uint32_t bit = (uint32_t)((xr[b >> 6] >> (b & 63)) & 1ULL);
                        addr |= (bit << k);
                    }
                }
                acc += (int32_t)((lut_bits[base + l] >> addr) & 1ULL);
            }
            sr[c] = acc;
        }
    }
    return n_rows;
}

/* Phase AT3b (arXiv:2410.06589v2): Incremental LZ78 Universal Sequential Probability Assignment.
 * Builds an open-addressed LZ78 prefix-tree over `train[n_train]` (alphabet size `vocab_size`),
 * then scores total codelength (bits) of `query[n_query]` with Dirichlet smoothing `gamma`. */
double lz78_prefix_score_u32(
    const uint32_t *train,
    int32_t n_train,
    const uint32_t *query,
    int32_t n_query,
    int32_t vocab_size,
    double gamma
) {
    if (vocab_size <= 1) vocab_size = 2;
    if (gamma <= 0.0) gamma = 0.5;
    if (!query || n_query <= 0) return 0.0;
    int32_t cap = 64;
    int32_t need = (n_train > 0 ? n_train : 1) * 2 + 64;
    while (cap < need && cap < (1 << 21)) cap <<= 1;
    uint32_t mask = (uint32_t)(cap - 1);
    uint64_t *keys = (uint64_t *)calloc((size_t)cap, sizeof(uint64_t));
    int32_t *child_id = (int32_t *)malloc((size_t)cap * sizeof(int32_t));
    int32_t *edge_cnt = (int32_t *)calloc((size_t)cap, sizeof(int32_t));
    int32_t max_nodes = (n_train > 0 ? n_train : 0) + 4;
    int32_t *node_tot = (int32_t *)calloc((size_t)max_nodes, sizeof(int32_t));
    if (!keys || !child_id || !edge_cnt || !node_tot) {
        free(keys); free(child_id); free(edge_cnt); free(node_tot);
        return (double)n_query * _zw_fast_log2((double)vocab_size);
    }
    for (int32_t i = 0; i < cap; ++i) child_id[i] = -1;
    int32_t next_node = 1;
    int32_t cur = 0;
    for (int32_t i = 0; i < n_train; ++i) {
        uint32_t sym = train[i];
        uint64_t k = (((uint64_t)(uint32_t)cur) << 32) | (uint64_t)sym | (1ULL << 63);
        uint32_t h = (uint32_t)((k * 0x9E3779B97F4A7C15ULL) >> 32) & mask;
        node_tot[cur] += 1;
        int32_t found = 0;
        for (int32_t p = 0; p < cap; ++p) {
            uint32_t slot = (h + (uint32_t)p) & mask;
            if (keys[slot] == 0ULL) {
                keys[slot] = k;
                edge_cnt[slot] = 1;
                if (next_node < max_nodes) child_id[slot] = next_node++;
                cur = 0;
                found = 1;
                break;
            }
            if (keys[slot] == k) {
                edge_cnt[slot] += 1;
                cur = (child_id[slot] >= 0) ? child_id[slot] : 0;
                found = 1;
                break;
            }
        }
        if (!found) cur = 0;
    }
    double total_bits = 0.0;
    double g_denom = gamma * (double)vocab_size;
    cur = 0;
    for (int32_t i = 0; i < n_query; ++i) {
        uint32_t sym = query[i];
        uint64_t k = (((uint64_t)(uint32_t)cur) << 32) | (uint64_t)sym | (1ULL << 63);
        uint32_t h = (uint32_t)((k * 0x9E3779B97F4A7C15ULL) >> 32) & mask;
        int32_t ec = 0;
        int32_t nxt = 0;
        for (int32_t p = 0; p < cap; ++p) {
            uint32_t slot = (h + (uint32_t)p) & mask;
            if (keys[slot] == 0ULL) break;
            if (keys[slot] == k) {
                ec = edge_cnt[slot];
                nxt = (child_id[slot] >= 0) ? child_id[slot] : 0;
                break;
            }
        }
        int32_t nt = node_tot[cur];
        double prob = ((double)ec + gamma) / ((double)nt + g_denom);
        total_bits -= _zw_fast_log2(prob);
        cur = (ec > 0) ? nxt : 0;
    }
    free(keys); free(child_id); free(edge_cnt); free(node_tot);
    return total_bits;
}

/* Phase AT1b (HVM3/HVM4 superposition-sharing): Partition `n_items` context hashes into
 * unique equivalence group IDs `out_group[n_items]` so shared prefixes evaluate ONCE.
 * Returns number of unique groups `K` (`1 - K/N` = eliminated duplicate work). */
int32_t superposition_partition_u64(
    const uint64_t *hashes,
    int32_t n_items,
    int32_t *out_group
) {
    if (!hashes || !out_group || n_items <= 0) return 0;
    int32_t cap = 16;
    while (cap < n_items * 2) cap <<= 1;
    uint32_t mask = (uint32_t)(cap - 1);
    uint64_t *tk = (uint64_t *)calloc((size_t)cap, sizeof(uint64_t));
    int32_t *tv = (int32_t *)malloc((size_t)cap * sizeof(int32_t));
    uint8_t *used = (uint8_t *)calloc((size_t)cap, sizeof(uint8_t));
    if (!tk || !tv || !used) {
        free(tk); free(tv); free(used);
        for (int32_t i = 0; i < n_items; ++i) out_group[i] = i;
        return n_items;
    }
    int32_t ng = 0;
    for (int32_t i = 0; i < n_items; ++i) {
        uint64_t hv = hashes[i];
        uint32_t slot = (uint32_t)((hv ^ (hv >> 30)) * 0xBF58476D1CE4E5B9ULL >> 32) & mask;
        while (used[slot] && tk[slot] != hv) slot = (slot + 1U) & mask;
        if (!used[slot]) {
            used[slot] = 1;
            tk[slot] = hv;
            tv[slot] = ng++;
        }
        out_group[i] = tv[slot];
    }
    free(tk); free(tv); free(used);
    return ng;
}

/* ============================================================================
 * Phase AT1a: Full L2-cache-resident flat-arena E-Stitch + Vertical-Spine
 * Anti-Unification + TreeRePair compressor (`100%` exact parity with Python
 * `estitch_compress_corpus`, hash-consed O(1) subtree equality `nid_a == nid_b`).
 *
 * Node encoding in the flat arena:
 *   arity == -1 : scalar atom (sym = atom_id >= 0, type_id = atom_type_id < 0, size=1, depth=1)
 *   arity == -2 : empty tuple () (sym = -1, type_id = tuple_type_id, size=1, depth=1)
 *   arity == -3 : pattern variable $k (sym = k >= 0, size=1, depth=1)
 *   arity >=  0 : tuple (head, c_0, ..., c_{arity-1}), where sym = head atom_id >= 0,
 *                 children live at ch[first_child .. first_child + arity - 1].
 * ============================================================================ */

static inline uint64_t _ea_mix64(uint64_t x) {
    x += 0x9E3779B97F4A7C15ULL;
    x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9ULL;
    x = (x ^ (x >> 27)) * 0x94D049BB133111EBULL;
    return x ^ (x >> 31);
}

typedef struct {
    int32_t *sym;
    int32_t *arity;
    int32_t *first_ch;
    int32_t *size;
    int32_t *depth;
    int32_t *ctag;    /* for tuple: sym; for atom: atom_type_id (<0); for (): tuple_type_id */
    uint64_t *hash;
    int32_t n_nodes, cap_nodes;

    int32_t *ch;
    int32_t n_ch, cap_ch;

    /* Hash-cons table: maps (sym, arity, ch[0..arity-1]) -> nid */
    int32_t *hc_tab;
    int32_t hc_cap;

    const uint8_t *sym_is_str;
    int32_t n_init_syms;
    int32_t next_sym;
    int32_t tuple_type_id;
    int32_t oom;
} EArena;

static int _ea_grow_nodes(EArena *A, int32_t need) {
    if (need <= A->cap_nodes) return 1;
    int32_t nc = A->cap_nodes ? A->cap_nodes * 2 : 16384;
    while (nc < need) nc *= 2;
    int32_t *s = (int32_t *)realloc(A->sym, (size_t)nc * sizeof(int32_t));
    int32_t *a = (int32_t *)realloc(A->arity, (size_t)nc * sizeof(int32_t));
    int32_t *f = (int32_t *)realloc(A->first_ch, (size_t)nc * sizeof(int32_t));
    int32_t *z = (int32_t *)realloc(A->size, (size_t)nc * sizeof(int32_t));
    int32_t *d = (int32_t *)realloc(A->depth, (size_t)nc * sizeof(int32_t));
    int32_t *ct = (int32_t *)realloc(A->ctag, (size_t)nc * sizeof(int32_t));
    uint64_t *h = (uint64_t *)realloc(A->hash, (size_t)nc * sizeof(uint64_t));
    if (!s || !a || !f || !z || !d || !ct || !h) { A->oom = 1; return 0; }
    A->sym = s; A->arity = a; A->first_ch = f; A->size = z; A->depth = d; A->ctag = ct; A->hash = h;
    A->cap_nodes = nc;
    return 1;
}

static int _ea_grow_ch(EArena *A, int32_t need) {
    if (need <= A->cap_ch) return 1;
    int32_t nc = A->cap_ch ? A->cap_ch * 2 : 32768;
    while (nc < need) nc *= 2;
    int32_t *c = (int32_t *)realloc(A->ch, (size_t)nc * sizeof(int32_t));
    if (!c) { A->oom = 1; return 0; }
    A->ch = c; A->cap_ch = nc;
    return 1;
}

static int _ea_rehash_hc(EArena *A, int32_t nc) {
    int32_t *nt = (int32_t *)malloc((size_t)nc * sizeof(int32_t));
    if (!nt) { A->oom = 1; return 0; }
    for (int32_t i = 0; i < nc; ++i) nt[i] = -1;
    uint32_t mask = (uint32_t)(nc - 1);
    for (int32_t id = 0; id < A->n_nodes; ++id) {
        uint32_t sl = (uint32_t)(A->hash[id] >> 32) & mask;
        while (nt[sl] >= 0) sl = (sl + 1U) & mask;
        nt[sl] = id;
    }
    free(A->hc_tab);
    A->hc_tab = nt;
    A->hc_cap = nc;
    return 1;
}

static int32_t _ea_intern(EArena *A, int32_t sym, int32_t arity, int32_t ctag_atom, const int32_t *kids) {
    if (A->oom) return -1;
    uint64_t h = _ea_mix64(((uint64_t)(uint32_t)sym << 32) | (uint32_t)(arity + 8));
    if (arity == -1) h = _ea_mix64(h ^ (uint64_t)(uint32_t)ctag_atom);
    for (int32_t i = 0; i < arity; ++i) h = _ea_mix64(h ^ ((uint64_t)(uint32_t)kids[i] + (uint64_t)i * 0x9E3779B9ULL));
    if (A->n_nodes * 2 >= A->hc_cap) {
        if (!_ea_rehash_hc(A, A->hc_cap ? A->hc_cap * 2 : 32768)) return -1;
    }
    uint32_t mask = (uint32_t)(A->hc_cap - 1);
    uint32_t sl = (uint32_t)(h >> 32) & mask;
    while (A->hc_tab[sl] >= 0) {
        int32_t ex = A->hc_tab[sl];
        if (A->hash[ex] == h && A->sym[ex] == sym && A->arity[ex] == arity) {
            if (arity <= 0) {
                if (arity != -1 || A->ctag[ex] == ctag_atom) return ex;
            } else {
                const int32_t *ek = A->ch + A->first_ch[ex];
                int eq = 1;
                for (int32_t i = 0; i < arity; ++i) {
                    if (ek[i] != kids[i]) { eq = 0; break; }
                }
                if (eq) return ex;
            }
        }
        sl = (sl + 1U) & mask;
    }
    if (!_ea_grow_nodes(A, A->n_nodes + 1)) return -1;
    int32_t fc = A->n_ch;
    if (arity > 0) {
        if (!_ea_grow_ch(A, A->n_ch + arity)) return -1;
        for (int32_t i = 0; i < arity; ++i) A->ch[A->n_ch + i] = kids[i];
        A->n_ch += arity;
    }
    int32_t id = A->n_nodes++;
    A->sym[id] = sym;
    A->arity[id] = arity;
    A->first_ch[id] = fc;
    A->hash[id] = h;
    if (arity < 0) {
        A->size[id] = 1;
        A->depth[id] = 1;
        A->ctag[id] = (arity == -1) ? ctag_atom : A->tuple_type_id;
    } else {
        int32_t sz = 1, md = 0;
        for (int32_t i = 0; i < arity; ++i) {
            int32_t k = A->ch[fc + i];
            sz += A->size[k];
            if (A->depth[k] > md) md = A->depth[k];
        }
        A->size[id] = sz;
        A->depth[id] = 1 + md;
        A->ctag[id] = sym;
    }
    A->hc_tab[sl] = id;
    return id;
}

/* Skeleton key: (head, arity, c0, c1, c2, c3) */
typedef struct {
    int32_t k[6];
} ESkel;

static inline uint64_t _ea_skel_hash(const ESkel *s) {
    uint64_t h = _ea_mix64(((uint64_t)(uint32_t)s->k[0] << 32) | (uint32_t)s->k[1]);
    h = _ea_mix64(h ^ (((uint64_t)(uint32_t)s->k[2] << 32) | (uint32_t)s->k[3]));
    h = _ea_mix64(h ^ (((uint64_t)(uint32_t)s->k[4] << 32) | (uint32_t)s->k[5]));
    return h;
}

static inline int _ea_skel_eq(const ESkel *a, const ESkel *b) {
    return a->k[0]==b->k[0] && a->k[1]==b->k[1] && a->k[2]==b->k[2] &&
           a->k[3]==b->k[3] && a->k[4]==b->k[4] && a->k[5]==b->k[5];
}

static inline ESkel _ea_make_skel(const EArena *A, int32_t nid, int max_ct) {
    ESkel s;
    int32_t ar = A->arity[nid];
    s.k[0] = A->sym[nid];
    s.k[1] = ar;
    s.k[2] = s.k[3] = s.k[4] = s.k[5] = 0x7FFFFFFF;
    int lim = ar < max_ct ? ar : max_ct;
    int32_t fc = A->first_ch[nid];
    for (int i = 0; i < lim; ++i) s.k[2 + i] = A->ctag[A->ch[fc + i]];
    return s;
}

/* Anti-unify (exact match to Python anti_unify) */
typedef struct {
    uint64_t pairs[256];
    int32_t vars[256];
    int32_t n_vars;
} EAUCtx;

static int32_t _ea_lgg(EArena *A, int32_t a, int32_t b, EAUCtx *ctx) {
    if (a == b) return a;
    int32_t aa = A->arity[a], ba = A->arity[b];
    if (aa >= 0 && ba == aa && A->sym[a] == A->sym[b]) {
        if (aa == 0) return a;
        int32_t stack_kids[32];
        int32_t *kids = (aa <= 32) ? stack_kids : (int32_t *)malloc((size_t)aa * sizeof(int32_t));
        if (!kids) { A->oom = 1; return -1; }
        int32_t fa = A->first_ch[a], fb = A->first_ch[b];
        for (int32_t i = 0; i < aa; ++i) {
            /* Reload base indices after potential realloc inside recursion */
            int32_t ka = A->ch[A->first_ch[a] + i];
            int32_t kb = A->ch[A->first_ch[b] + i];
            kids[i] = _ea_lgg(A, ka, kb, ctx);
            (void)fa; (void)fb;
        }
        int32_t res = _ea_intern(A, A->sym[a], aa, 0, kids);
        if (aa > 32) free(kids);
        return res;
    }
    uint64_t pk = ((uint64_t)(uint32_t)a << 32) | (uint32_t)b;
    for (int32_t i = 0; i < ctx->n_vars; ++i) {
        if (ctx->pairs[i] == pk) return ctx->vars[i];
    }
    int32_t vid = ctx->n_vars;
    int32_t vn = _ea_intern(A, vid, -3, 0, NULL);
    if (ctx->n_vars < 256) {
        ctx->pairs[ctx->n_vars] = pk;
        ctx->vars[ctx->n_vars] = vn;
        ctx->n_vars++;
    } else {
        ctx->n_vars++;
    }
    return vn;
}

static int _ea_match(const EArena *A, int32_t pat, int32_t node, int32_t *env, int32_t max_env) {
    int32_t pa = A->arity[pat];
    if (pa == -3) {
        int32_t vk = A->sym[pat];
        if (vk < 0 || vk >= max_env) return 0;
        if (env[vk] >= 0) return env[vk] == node;
        env[vk] = node;
        return 1;
    }
    if (pat == node) return 1;
    if (pa != A->arity[node] || A->sym[pat] != A->sym[node]) return 0;
    if (pa <= 0) return (pa != -1) || (A->ctag[pat] == A->ctag[node]);
    int32_t fp = A->first_ch[pat], fn = A->first_ch[node];
    for (int32_t i = 0; i < pa; ++i) {
        if (!_ea_match(A, A->ch[fp + i], A->ch[fn + i], env, max_env)) return 0;
    }
    return 1;
}

static int32_t _ea_rewrite(EArena *A, int32_t node, int32_t pat, int32_t macro_sym, int32_t arity, int32_t *hits) {
    int32_t na = A->arity[node];
    if (na < 0) return node;
    int32_t cur = node;
    if (na > 0) {
        int32_t stack_kids[32];
        int32_t *kids = (na <= 32) ? stack_kids : (int32_t *)malloc((size_t)na * sizeof(int32_t));
        if (!kids) { A->oom = 1; return node; }
        int changed = 0;
        for (int32_t i = 0; i < na; ++i) {
            int32_t c = A->ch[A->first_ch[node] + i];
            int32_t rc = (A->arity[c] >= 0) ? _ea_rewrite(A, c, pat, macro_sym, arity, hits) : c;
            kids[i] = rc;
            if (rc != c) changed = 1;
        }
        if (changed) cur = _ea_intern(A, A->sym[node], na, 0, kids);
        if (na > 32) free(kids);
    }
    if (arity == 0) {
        if (cur == pat) {
            (*hits)++;
            return _ea_intern(A, macro_sym, 0, 0, NULL);
        }
        return cur;
    }
    if (A->arity[cur] == A->arity[pat] && A->sym[cur] == A->sym[pat]) {
        int32_t env[256];
        int32_t lim = arity < 256 ? arity : 256;
        for (int32_t i = 0; i < lim; ++i) env[i] = -1;
        if (_ea_match(A, pat, cur, env, lim)) {
            int32_t args[256];
            int32_t n_args = 0;
            for (int32_t i = 0; i < lim; ++i) {
                if (env[i] >= 0) args[n_args++] = env[i];
            }
            (*hits)++;
            return _ea_intern(A, macro_sym, n_args, 0, args);
        }
    }
    return cur;
}

static int32_t _ea_rewrite_dg(EArena *A, int32_t node, int32_t ph, int32_t pa, int32_t ci, int32_t ch, int32_t ca, int32_t m_sym, int32_t *hits) {
    int32_t na = A->arity[node];
    if (na <= 0) return node;
    int32_t cur = node;
    int32_t stack_kids[32];
    int32_t *kids = (na <= 32) ? stack_kids : (int32_t *)malloc((size_t)na * sizeof(int32_t));
    if (!kids) { A->oom = 1; return node; }
    int changed = 0;
    for (int32_t i = 0; i < na; ++i) {
        int32_t c = A->ch[A->first_ch[node] + i];
        int32_t rc = (A->arity[c] > 0) ? _ea_rewrite_dg(A, c, ph, pa, ci, ch, ca, m_sym, hits) : c;
        kids[i] = rc;
        if (rc != c) changed = 1;
    }
    if (changed) cur = _ea_intern(A, A->sym[node], na, 0, kids);
    if (na > 32) free(kids);
    if (A->sym[cur] == ph && A->arity[cur] == pa) {
        int32_t target = A->ch[A->first_ch[cur] + ci];
        if (A->arity[target] == ca && A->sym[target] == ch) {
            int32_t fl[64];
            int32_t nf = 0;
            int32_t fcur = A->first_ch[cur], ft = A->first_ch[target];
            for (int32_t i = 0; i < pa; ++i) {
                if (i == ci) {
                    for (int32_t j = 0; j < ca; ++j) fl[nf++] = A->ch[ft + j];
                } else {
                    fl[nf++] = A->ch[fcur + i];
                }
            }
            (*hits)++;
            return _ea_intern(A, m_sym, nf, 0, fl);
        }
    }
    return cur;
}

/* Generic insertion-ordered counter for int32 nid keys */
typedef struct {
    int32_t *keys;
    int32_t *vals;
    int32_t *tab;
    int32_t n, cap, tcap;
} EIntMap;

static void _eim_init(EIntMap *M, int32_t init_cap) {
    M->n = 0; M->cap = init_cap; M->tcap = init_cap * 2;
    M->keys = (int32_t *)malloc((size_t)M->cap * sizeof(int32_t));
    M->vals = (int32_t *)malloc((size_t)M->cap * sizeof(int32_t));
    M->tab = (int32_t *)malloc((size_t)M->tcap * sizeof(int32_t));
    for (int32_t i = 0; i < M->tcap; ++i) M->tab[i] = -1;
}

static void _eim_free(EIntMap *M) {
    free(M->keys); free(M->vals); free(M->tab);
    M->keys = M->vals = M->tab = NULL; M->n = M->cap = M->tcap = 0;
}

static void _eim_add(EIntMap *M, int32_t k, int32_t delta) {
    if (M->n >= M->cap) {
        M->cap *= 2;
        M->keys = (int32_t *)realloc(M->keys, (size_t)M->cap * sizeof(int32_t));
        M->vals = (int32_t *)realloc(M->vals, (size_t)M->cap * sizeof(int32_t));
    }
    if (M->n * 2 >= M->tcap) {
        M->tcap *= 2;
        free(M->tab);
        M->tab = (int32_t *)malloc((size_t)M->tcap * sizeof(int32_t));
        for (int32_t i = 0; i < M->tcap; ++i) M->tab[i] = -1;
        uint32_t mm = (uint32_t)(M->tcap - 1);
        for (int32_t i = 0; i < M->n; ++i) {
            if (M->vals[i] <= 0) continue;
            uint32_t sl = (uint32_t)(_ea_mix64((uint32_t)M->keys[i]) >> 32) & mm;
            while (M->tab[sl] >= 0) sl = (sl + 1U) & mm;
            M->tab[sl] = i;
        }
    }
    uint32_t mask = (uint32_t)(M->tcap - 1);
    uint32_t sl = (uint32_t)(_ea_mix64((uint32_t)k) >> 32) & mask;
    int32_t dead_sl = -1;
    while (M->tab[sl] >= 0) {
        int32_t idx = M->tab[sl];
        if (M->keys[idx] == k) {
            if (M->vals[idx] > 0) {
                M->vals[idx] += delta;
                if (M->vals[idx] <= 0) M->vals[idx] = 0;
                return;
            }
            if (dead_sl < 0) dead_sl = (int32_t)sl;
        } else if (M->vals[idx] <= 0 && dead_sl < 0) {
            dead_sl = (int32_t)sl;
        }
        sl = (sl + 1U) & mask;
    }
    if (delta <= 0) return;
    int32_t idx = M->n++;
    M->keys[idx] = k;
    M->vals[idx] = delta;
    M->tab[(dead_sl >= 0) ? (uint32_t)dead_sl : sl] = idx;
}

/* Insertion-ordered skeleton bucket map (holds up to 20 items per tree or 28 global) */
typedef struct {
    ESkel sk;
    int32_t total_cnt;
    int32_t depth_sum;
    int32_t n_items;
    int32_t items[28];
    int32_t item_d[28];
} ESkelEntry;

typedef struct {
    ESkelEntry *ent;
    int32_t *tab;
    int32_t n, cap, tcap;
} ESkelMap;

static void _esm_init(ESkelMap *M, int32_t init_cap) {
    M->n = 0; M->cap = init_cap; M->tcap = init_cap * 2;
    M->ent = (ESkelEntry *)malloc((size_t)M->cap * sizeof(ESkelEntry));
    M->tab = (int32_t *)malloc((size_t)M->tcap * sizeof(int32_t));
    for (int32_t i = 0; i < M->tcap; ++i) M->tab[i] = -1;
}

static void _esm_free(ESkelMap *M) {
    free(M->ent); free(M->tab);
    M->ent = NULL; M->tab = NULL; M->n = M->cap = M->tcap = 0;
}

static int32_t _esm_get_or_add(ESkelMap *M, const ESkel *sk) {
    if (M->n >= M->cap) {
        M->cap *= 2;
        M->ent = (ESkelEntry *)realloc(M->ent, (size_t)M->cap * sizeof(ESkelEntry));
    }
    if (M->n * 2 >= M->tcap) {
        M->tcap *= 2;
        free(M->tab);
        M->tab = (int32_t *)malloc((size_t)M->tcap * sizeof(int32_t));
        for (int32_t i = 0; i < M->tcap; ++i) M->tab[i] = -1;
        uint32_t mm = (uint32_t)(M->tcap - 1);
        for (int32_t i = 0; i < M->n; ++i) {
            if (M->ent[i].total_cnt < 0) continue;
            uint32_t sl = (uint32_t)(_ea_skel_hash(&M->ent[i].sk) >> 32) & mm;
            while (M->tab[sl] >= 0) sl = (sl + 1U) & mm;
            M->tab[sl] = i;
        }
    }
    uint32_t mask = (uint32_t)(M->tcap - 1);
    uint32_t sl = (uint32_t)(_ea_skel_hash(sk) >> 32) & mask;
    int32_t dead_sl = -1;
    while (M->tab[sl] >= 0) {
        int32_t idx = M->tab[sl];
        if (M->ent[idx].total_cnt >= 0 && _ea_skel_eq(&M->ent[idx].sk, sk)) return idx;
        if (M->ent[idx].total_cnt < 0 && dead_sl < 0) dead_sl = (int32_t)sl;
        sl = (sl + 1U) & mask;
    }
    int32_t idx = M->n++;
    M->ent[idx].sk = *sk;
    M->ent[idx].total_cnt = 0;
    M->ent[idx].depth_sum = 0;
    M->ent[idx].n_items = 0;
    M->tab[(dead_sl >= 0) ? (uint32_t)dead_sl : sl] = idx;
    return idx;
}

static int32_t _esm_find(const ESkelMap *M, const ESkel *sk) {
    uint32_t mask = (uint32_t)(M->tcap - 1);
    uint32_t sl = (uint32_t)(_ea_skel_hash(sk) >> 32) & mask;
    while (M->tab[sl] >= 0) {
        int32_t idx = M->tab[sl];
        if (M->ent[idx].total_cnt >= 0 && _ea_skel_eq(&M->ent[idx].sk, sk)) return idx;
        sl = (sl + 1U) & mask;
    }
    return -1;
}

/* Exact CPython 3.11 set[int] open-addressing iteration order for bit-exact tie parity */
typedef struct {
    int32_t *tab;
    int32_t mask, fill, used;
    int32_t inline_tab[8];
} ECpySet;

static void _ecset_init(ECpySet *S) {
    S->tab = S->inline_tab;
    S->mask = 7; S->fill = 0; S->used = 0;
    for (int i = 0; i < 8; ++i) S->inline_tab[i] = -1;
}
static void _ecset_free(ECpySet *S) {
    if (S->tab && S->tab != S->inline_tab) free(S->tab);
    S->tab = NULL;
}
static void _ecset_insert_clean(int32_t *tab, size_t mask, int32_t key) {
    size_t h = (size_t)(uint32_t)key;
    size_t i = h & mask;
    size_t perturb = h;
    for (;;) {
        if (tab[i] == -1) { tab[i] = key; return; }
        if (i + 9 <= mask) {
            for (size_t j = 1; j <= 9; ++j) {
                if (tab[i + j] == -1) { tab[i + j] = key; return; }
            }
        }
        perturb >>= 5;
        i = (i * 5 + 1 + perturb) & mask;
    }
}
static void _ecset_add(ECpySet *S, int32_t key) {
    size_t mask = (size_t)S->mask;
    size_t h = (size_t)(uint32_t)key;
    size_t i = h & mask;
    size_t perturb = h;
    int32_t *freeslot = NULL;
    for (;;) {
        int32_t v = S->tab[i];
        if (v == -1) {
            if (freeslot) { *freeslot = key; S->used++; return; }
            S->tab[i] = key; S->fill++; S->used++;
            break;
        }
        if (v == key) return;
        if (v == -2 && !freeslot) freeslot = &S->tab[i];
        if (i + 9 <= mask) {
            for (size_t j = 1; j <= 9; ++j) {
                int32_t vj = S->tab[i + j];
                if (vj == -1) {
                    if (freeslot) { *freeslot = key; S->used++; return; }
                    S->tab[i + j] = key; S->fill++; S->used++;
                    goto check_grow;
                }
                if (vj == key) return;
                if (vj == -2 && !freeslot) freeslot = &S->tab[i + j];
            }
        }
        perturb >>= 5;
        i = (i * 5 + 1 + perturb) & mask;
    }
check_grow:
    if (S->fill * 5 >= S->mask * 3) {
        size_t minused = (size_t)S->used * 4;
        size_t ns = 8;
        while (ns <= minused) ns <<= 1;
        int32_t *nt = (int32_t *)malloc(ns * sizeof(int32_t));
        for (size_t k = 0; k < ns; ++k) nt[k] = -1;
        for (size_t k = 0; k <= (size_t)S->mask; ++k) {
            if (S->tab[k] >= 0) _ecset_insert_clean(nt, ns - 1, S->tab[k]);
        }
        if (S->tab != S->inline_tab) free(S->tab);
        S->tab = nt; S->mask = (int32_t)(ns - 1); S->fill = S->used;
    }
}
static void _ecset_discard(ECpySet *S, int32_t key) {
    size_t mask = (size_t)S->mask;
    size_t h = (size_t)(uint32_t)key;
    size_t i = h & mask;
    size_t perturb = h;
    for (;;) {
        int32_t v = S->tab[i];
        if (v == -1) return;
        if (v == key) { S->tab[i] = -2; S->used--; return; }
        if (i + 9 <= mask) {
            for (size_t j = 1; j <= 9; ++j) {
                int32_t vj = S->tab[i + j];
                if (vj == -1) return;
                if (vj == key) { S->tab[i + j] = -2; S->used--; return; }
            }
        }
        perturb >>= 5;
        i = (i * 5 + 1 + perturb) & mask;
    }
}

typedef struct {
    int32_t ver, c_ver, c_sc, c_pat, c_ar;
} ESpCache;

static void _ea_collect_m1(const EArena *A, int32_t nid, int32_t min_sz, EIntMap *ec, ESkelMap *tb) {
    int32_t ar = A->arity[nid];
    if (ar < 0) return;
    int32_t fc = A->first_ch[nid];
    for (int32_t i = 0; i < ar; ++i) {
        int32_t c = A->ch[fc + i];
        if (A->arity[c] >= 0) _ea_collect_m1(A, c, min_sz, ec, tb);
    }
    if (A->size[nid] >= min_sz) {
        _eim_add(ec, nid, 1);
        ESkel sk = _ea_make_skel(A, nid, 4);
        int32_t si = _esm_get_or_add(tb, &sk);
        ESkelEntry *e = &tb->ent[si];
        if (e->n_items < 20) {
            e->items[e->n_items++] = nid;
            e->total_cnt++;
        }
    }
}

static void _ea_collect_sp(const EArena *A, int32_t nid, int32_t min_d, ESkelMap *tb) {
    int32_t ar = A->arity[nid];
    if (ar <= 0) return;
    int32_t fc = A->first_ch[nid];
    for (int32_t i = 0; i < ar; ++i) {
        int32_t c = A->ch[fc + i];
        if (A->arity[c] > 0) _ea_collect_sp(A, c, min_d, tb);
    }
    int32_t d = A->depth[nid];
    if (d >= min_d) {
        ESkel sk = _ea_make_skel(A, nid, 3);
        int32_t si = _esm_get_or_add(tb, &sk);
        ESkelEntry *e = &tb->ent[si];
        if (e->n_items < 16) {
            e->items[e->n_items] = nid;
            e->item_d[e->n_items] = d;
            e->n_items++;
            e->total_cnt++;
            e->depth_sum += d;
        } else if (d > e->item_d[15]) {
            e->depth_sum += (d - e->item_d[15]);
            e->items[15] = nid;
            e->item_d[15] = d;
        }
    }
}

static void _ea_collect_dg(const EArena *A, int32_t nid, ESkelMap *dm) {
    int32_t pa = A->arity[nid];
    if (pa <= 0) return;
    int32_t ph = A->sym[nid];
    int32_t fc = A->first_ch[nid];
    for (int32_t i = 0; i < pa; ++i) {
        int32_t c = A->ch[fc + i];
        int32_t ca = A->arity[c];
        if (ca >= 0) {
            if (pa <= 24 && ca <= 24) {
                ESkel dk;
                dk.k[0] = ph; dk.k[1] = pa; dk.k[2] = i + 1; dk.k[3] = A->sym[c]; dk.k[4] = ca; dk.k[5] = 0;
                int32_t di = _esm_get_or_add(dm, &dk);
                dm->ent[di].total_cnt++;
            }
            if (ca > 0) _ea_collect_dg(A, c, dm);
        }
    }
}

/* Output serialized arena format:
 *   Returns macro count (>=0) or -1 on error.
 *   `out_roots[n_trees]` holds compressed root nids in the returned arena.
 *   `out_macro_meta` has 4 ints per macro: [kind(0=M,1=V), sym_id, pat_nid, arity, occ, net_saved] (6 ints!).
 *   Caller allocates generous buffers (e.g. out_node_cap >= 262144, out_ch_cap >= 524288). */
int32_t estitch_arena_compress_c99(
    const int32_t *in_sym,
    const int32_t *in_arity,
    const int32_t *in_first_ch,
    const int32_t *in_ctag,
    int32_t in_n_nodes,
    const int32_t *in_ch,
    int32_t in_n_ch,
    const int32_t *in_roots,
    int32_t n_trees,
    int32_t n_init_syms,
    int32_t tuple_type_id,
    int32_t max_macros,
    int32_t min_pattern_nodes,
    int32_t min_occurrences,
    int32_t max_spine_rounds,
    int32_t *out_roots,
    int32_t *out_macro_meta,   /* stride 6: kind, sym, pat_nid, arity, occ, net_saved */
    int32_t max_out_macros,
    int32_t *out_sym,
    int32_t *out_arity,
    int32_t *out_first_ch,
    int32_t *out_ctag,
    int32_t out_node_cap,
    int32_t *out_ch,
    int32_t out_ch_cap,
    int32_t *out_counts        /* [0]=n_nodes, [1]=n_ch, [2]=n_macros */
) {
    if (!in_sym || !in_arity || !in_roots || n_trees <= 0 || in_n_nodes <= 0) return -1;
    EArena A;
    memset(&A, 0, sizeof(A));
    A.n_init_syms = n_init_syms;
    A.next_sym = n_init_syms;
    A.tuple_type_id = tuple_type_id;
    _ea_grow_nodes(&A, in_n_nodes * 2 + 1024);
    _ea_grow_ch(&A, in_n_ch * 2 + 2048);

    int32_t *id_map = (int32_t *)malloc((size_t)in_n_nodes * sizeof(int32_t));
    int32_t *roots = (int32_t *)malloc((size_t)n_trees * sizeof(int32_t));
    if (!id_map || !roots || A.oom) {
        free(id_map); free(roots);
        free(A.sym); free(A.arity); free(A.first_ch); free(A.size); free(A.depth); free(A.ctag); free(A.hash); free(A.ch); free(A.hc_tab);
        return -1;
    }
    /* Input nodes MUST be post-order (children appear before parent) */
    for (int32_t i = 0; i < in_n_nodes; ++i) {
        int32_t ar = in_arity[i];
        if (ar <= 0) {
            id_map[i] = _ea_intern(&A, in_sym[i], ar, in_ctag[i], NULL);
        } else {
            int32_t sk[64];
            int32_t *kp = (ar <= 64) ? sk : (int32_t *)malloc((size_t)ar * sizeof(int32_t));
            int32_t fc = in_first_ch[i];
            for (int32_t j = 0; j < ar; ++j) kp[j] = id_map[in_ch[fc + j]];
            id_map[i] = _ea_intern(&A, in_sym[i], ar, 0, kp);
            if (ar > 64) free(kp);
        }
    }
    for (int32_t ti = 0; ti < n_trees; ++ti) roots[ti] = id_map[in_roots[ti]];
    free(id_map);

    int32_t n_macros_out = 0;

    /* ---- Stage 1: max_macros (persistent incremental maps for exact Python dict order!) ---- */
    if (max_macros > 0) {
        ESkelMap *tree_tb = (ESkelMap *)calloc((size_t)n_trees, sizeof(ESkelMap));
        EIntMap *tree_ec = (EIntMap *)calloc((size_t)n_trees, sizeof(EIntMap));
        EIntMap g_ec; _eim_init(&g_ec, 4096);
        EIntMap g_mc; _eim_init(&g_mc, 1024); /* exact multi_counts insertion order! */
        ESkelMap g_sk; _esm_init(&g_sk, 1024);
        for (int32_t ti = 0; ti < n_trees; ++ti) {
            _eim_init(&tree_ec[ti], 64);
            _esm_init(&tree_tb[ti], 32);
            _ea_collect_m1(&A, roots[ti], min_pattern_nodes, &tree_ec[ti], &tree_tb[ti]);
            for (int32_t i = 0; i < tree_ec[ti].n; ++i) _eim_add(&g_ec, tree_ec[ti].keys[i], tree_ec[ti].vals[i]);
            for (int32_t i = 0; i < tree_tb[ti].n; ++i) {
                int32_t gi = _esm_get_or_add(&g_sk, &tree_tb[ti].ent[i].sk);
                g_sk.ent[gi].total_cnt += tree_tb[ti].ent[i].n_items;
            }
        }
        for (int32_t i = 0; i < g_ec.n; ++i) {
            if (g_ec.vals[i] >= min_occurrences) _eim_add(&g_mc, g_ec.keys[i], g_ec.vals[i]);
        }
        for (int32_t step = 0; step < max_macros && n_macros_out < max_out_macros; ++step) {
            /* Top-32 exact subterms from multi_counts (stable descending) */
            int32_t top_e_idx[32]; int32_t top_e_val[32]; int32_t n_te = 0;
            for (int32_t i = 0; i < g_mc.n; ++i) {
                int32_t fr = g_mc.vals[i];
                if (fr < min_occurrences) continue;
                int32_t pos = n_te;
                while (pos > 0 && fr > top_e_val[pos - 1]) {
                    if (pos < 32) { top_e_idx[pos] = top_e_idx[pos - 1]; top_e_val[pos] = top_e_val[pos - 1]; }
                    pos--;
                }
                if (pos < 32) { top_e_idx[pos] = i; top_e_val[pos] = fr; if (n_te < 32) n_te++; }
            }
            int32_t best_gain = 0, best_pat = -1, best_ar = 0;
            int32_t seen_p[512]; int32_t n_sp = 0;
            for (int32_t i = 0; i < n_te; ++i) {
                int32_t sub = g_mc.keys[top_e_idx[i]];
                int32_t fr = top_e_val[i];
                int32_t pn = A.size[sub];
                int32_t g = (pn - 1) * fr - pn;
                if (g > 0) {
                    int dup = 0;
                    for (int32_t z = 0; z < n_sp; ++z) if (seen_p[z] == sub) { dup = 1; break; }
                    if (!dup) {
                        if (n_sp < 512) seen_p[n_sp++] = sub;
                        if (g > best_gain) { best_gain = g; best_pat = sub; best_ar = 0; }
                    }
                }
            }
            /* Top-22 skeletons descending (stable) */
            int32_t top_s_idx[22]; int32_t top_s_val[22]; int32_t n_ts = 0;
            for (int32_t i = 0; i < g_sk.n; ++i) {
                int32_t sc = g_sk.ent[i].total_cnt;
                if (sc < min_occurrences) continue;
                int32_t pos = n_ts;
                while (pos > 0 && sc > top_s_val[pos - 1]) {
                    if (pos < 22) { top_s_idx[pos] = top_s_idx[pos - 1]; top_s_val[pos] = top_s_val[pos - 1]; }
                    pos--;
                }
                if (pos < 22) { top_s_idx[pos] = i; top_s_val[pos] = sc; if (n_ts < 22) n_ts++; }
            }
            for (int32_t si = 0; si < n_ts; ++si) {
                ESkel target_sk = g_sk.ent[top_s_idx[si]].sk;
                int32_t b_items[20]; int32_t nb = 0;
                for (int32_t ti = 0; ti < n_trees && nb < 20; ++ti) {
                    int32_t fi = _esm_find(&tree_tb[ti], &target_sk);
                    if (fi >= 0) {
                        ESkelEntry *te = &tree_tb[ti].ent[fi];
                        for (int32_t q = 0; q < te->n_items && nb < 20; ++q) b_items[nb++] = te->items[q];
                    }
                }
                if (nb < min_occurrences) continue;
                int32_t rlim = nb < 3 ? nb : 3;
                int32_t sk_seen[64]; int32_t n_ss = 0;
                for (int32_t i = 0; i < rlim; ++i) {
                    int32_t jend = (i + 5 < nb) ? (i + 5) : nb;
                    for (int32_t j = i + 1; j < jend; ++j) {
                        if (b_items[i] == b_items[j]) continue;
                        EAUCtx ctx; ctx.n_vars = 0;
                        int32_t pat = _ea_lgg(&A, b_items[i], b_items[j], &ctx);
                        if (pat < 0 || A.arity[pat] < 0) continue;
                        int dup = 0;
                        for (int32_t z = 0; z < n_ss; ++z) if (sk_seen[z] == pat) { dup = 1; break; }
                        if (dup) continue;
                        int32_t ar = ctx.n_vars;
                        int32_t pn = A.size[pat];
                        int32_t max_ar = (pn - 2 > 8) ? (pn - 2) : 8;
                        if (pn < min_pattern_nodes || ar > max_ar || ar > 255) continue;
                        int32_t non_hole = pn - ar;
                        int32_t hits = 0;
                        int32_t env[256];
                        for (int32_t q = 0; q < nb; ++q) {
                            if (q == i || q == j) { hits++; continue; }
                            for (int32_t e = 0; e < ar; ++e) env[e] = -1;
                            if (_ea_match(&A, pat, b_items[q], env, ar)) hits++;
                        }
                        if (hits < min_occurrences) continue;
                        int32_t pd = A.depth[pat];
                        int32_t dm = (pd - 1 > 1) ? (pd - 1) : 1;
                        int32_t g = ((non_hole - 1) * hits - pn) * dm;
                        if (g > 0) {
                            if (n_ss < 64) sk_seen[n_ss++] = pat;
                            int gdup = 0;
                            for (int32_t z = 0; z < n_sp; ++z) if (seen_p[z] == pat) { gdup = 1; break; }
                            if (!gdup) {
                                if (n_sp < 512) seen_p[n_sp++] = pat;
                                if (g > best_gain) { best_gain = g; best_pat = pat; best_ar = ar; }
                            }
                        }
                    }
                }
            }
            if (best_pat < 0) break;

            int32_t m_sym = A.next_sym++;
            int32_t total_hits = 0, delta_sz = 0;
            int32_t *new_r = (int32_t *)malloc((size_t)n_trees * sizeof(int32_t));
            uint8_t *chg = (uint8_t *)calloc((size_t)n_trees, sizeof(uint8_t));
            for (int32_t ti = 0; ti < n_trees; ++ti) {
                int32_t h = 0;
                int32_t rw = _ea_rewrite(&A, roots[ti], best_pat, m_sym, best_ar, &h);
                new_r[ti] = rw;
                if (h > 0) {
                    chg[ti] = 1;
                    total_hits += h;
                    delta_sz += (A.size[rw] - A.size[roots[ti]]);
                }
            }
            if (total_hits < min_occurrences || (-delta_sz) <= 0) {
                A.next_sym--;
                free(new_r); free(chg);
                break;
            }
            for (int32_t ti = 0; ti < n_trees; ++ti) {
                if (!chg[ti]) continue;
                /* Remove old tree contributions incrementally */
                for (int32_t i = 0; i < tree_ec[ti].n; ++i) {
                    int32_t kk = tree_ec[ti].keys[i], vv = tree_ec[ti].vals[i];
                    _eim_add(&g_ec, kk, -vv);
                    /* Look up updated count in g_ec */
                    uint32_t mm = (uint32_t)(g_ec.tcap - 1);
                    uint32_t sl = (uint32_t)(_ea_mix64((uint32_t)kk) >> 32) & mm;
                    int32_t nv = 0;
                    while (g_ec.tab[sl] >= 0) {
                        int32_t ix = g_ec.tab[sl];
                        if (g_ec.keys[ix] == kk && g_ec.vals[ix] > 0) { nv = g_ec.vals[ix]; break; }
                        sl = (sl + 1U) & mm;
                    }
                    uint32_t m2 = (uint32_t)(g_mc.tcap - 1);
                    uint32_t s2 = (uint32_t)(_ea_mix64((uint32_t)kk) >> 32) & m2;
                    while (g_mc.tab[s2] >= 0) {
                        int32_t ix = g_mc.tab[s2];
                        if (g_mc.keys[ix] == kk && g_mc.vals[ix] > 0) {
                            g_mc.vals[ix] = (nv >= min_occurrences) ? nv : 0;
                            break;
                        }
                        s2 = (s2 + 1U) & m2;
                    }
                }
                for (int32_t i = 0; i < tree_tb[ti].n; ++i) {
                    int32_t gi = _esm_find(&g_sk, &tree_tb[ti].ent[i].sk);
                    if (gi >= 0) {
                        g_sk.ent[gi].total_cnt -= tree_tb[ti].ent[i].n_items;
                        if (g_sk.ent[gi].total_cnt <= 0) g_sk.ent[gi].total_cnt = -1;
                    }
                }
                roots[ti] = new_r[ti];
                _eim_free(&tree_ec[ti]); _esm_free(&tree_tb[ti]);
                _eim_init(&tree_ec[ti], 64); _esm_init(&tree_tb[ti], 32);
                _ea_collect_m1(&A, roots[ti], min_pattern_nodes, &tree_ec[ti], &tree_tb[ti]);
                for (int32_t i = 0; i < tree_ec[ti].n; ++i) {
                    int32_t kk = tree_ec[ti].keys[i], vv = tree_ec[ti].vals[i];
                    _eim_add(&g_ec, kk, vv);
                    uint32_t mm = (uint32_t)(g_ec.tcap - 1);
                    uint32_t sl = (uint32_t)(_ea_mix64((uint32_t)kk) >> 32) & mm;
                    int32_t nv = 0;
                    while (g_ec.tab[sl] >= 0) {
                        int32_t ix = g_ec.tab[sl];
                        if (g_ec.keys[ix] == kk && g_ec.vals[ix] > 0) { nv = g_ec.vals[ix]; break; }
                        sl = (sl + 1U) & mm;
                    }
                    if (nv >= min_occurrences) {
                        /* Update in-place if present, else append */
                        uint32_t m2 = (uint32_t)(g_mc.tcap - 1);
                        uint32_t s2 = (uint32_t)(_ea_mix64((uint32_t)kk) >> 32) & m2;
                        int upd = 0;
                        while (g_mc.tab[s2] >= 0) {
                            int32_t ix = g_mc.tab[s2];
                            if (g_mc.keys[ix] == kk && g_mc.vals[ix] > 0) { g_mc.vals[ix] = nv; upd = 1; break; }
                            s2 = (s2 + 1U) & m2;
                        }
                        if (!upd) _eim_add(&g_mc, kk, nv);
                    }
                }
                for (int32_t i = 0; i < tree_tb[ti].n; ++i) {
                    int32_t gi = _esm_get_or_add(&g_sk, &tree_tb[ti].ent[i].sk);
                    g_sk.ent[gi].total_cnt += tree_tb[ti].ent[i].n_items;
                }
            }
            free(new_r); free(chg);
            int32_t *mm = out_macro_meta + (size_t)n_macros_out * 6;
            mm[0] = 0; mm[1] = m_sym; mm[2] = best_pat; mm[3] = best_ar; mm[4] = total_hits; mm[5] = -delta_sz;
            n_macros_out++;
        }
        _eim_free(&g_ec); _eim_free(&g_mc); _esm_free(&g_sk);
        for (int32_t ti = 0; ti < n_trees; ++ti) { _eim_free(&tree_ec[ti]); _esm_free(&tree_tb[ti]); }
        free(tree_ec); free(tree_tb);
    }

    /* ---- Stage 2: Vertical-spine anti-unification (`min_depth=3`, persistent map + skel_best cache!) ---- */
    if (max_spine_rounds > 0) {
        ESkelMap *sp_tb = (ESkelMap *)calloc((size_t)n_trees, sizeof(ESkelMap));
        ESkelMap g_sp; _esm_init(&g_sp, 1024);
        int32_t sp_cap = 1024;
        ECpySet *sp_sets = (ECpySet *)malloc((size_t)sp_cap * sizeof(ECpySet));
        ESpCache *sp_cache = (ESpCache *)calloc((size_t)sp_cap, sizeof(ESpCache));
        int32_t sp_inited = 0;
        #define ENSURE_SP_META(gi) do { \
            if ((gi) >= sp_cap) { \
                int32_t oldc = sp_cap; \
                while (sp_cap <= (gi)) sp_cap *= 2; \
                sp_sets = (ECpySet *)realloc(sp_sets, (size_t)sp_cap * sizeof(ECpySet)); \
                sp_cache = (ESpCache *)realloc(sp_cache, (size_t)sp_cap * sizeof(ESpCache)); \
                for (int32_t _k = 0; _k < sp_inited; ++_k) { \
                    if (sp_sets[_k].mask == 7) sp_sets[_k].tab = sp_sets[_k].inline_tab; \
                } \
                memset(sp_cache + oldc, 0, (size_t)(sp_cap - oldc) * sizeof(ESpCache)); \
            } \
            while (sp_inited <= (gi)) { \
                _ecset_init(&sp_sets[sp_inited]); \
                sp_cache[sp_inited].ver = 0; sp_cache[sp_inited].c_ver = -1; sp_cache[sp_inited].c_pat = -1; \
                sp_inited++; \
            } \
        } while (0)
        for (int32_t ti = 0; ti < n_trees; ++ti) {
            _esm_init(&sp_tb[ti], 32);
            _ea_collect_sp(&A, roots[ti], 3, &sp_tb[ti]);
            for (int32_t i = 0; i < sp_tb[ti].n; ++i) {
                int32_t gi = _esm_get_or_add(&g_sp, &sp_tb[ti].ent[i].sk);
                ENSURE_SP_META(gi);
                _ecset_add(&sp_sets[gi], ti);
                g_sp.ent[gi].total_cnt += sp_tb[ti].ent[i].n_items;
                g_sp.ent[gi].depth_sum += sp_tb[ti].ent[i].depth_sum;
            }
        }
        for (int32_t rnd = 0; rnd < max_spine_rounds && n_macros_out < max_out_macros; ++rnd) {
            int32_t top_idx[24]; int64_t top_key[24]; int32_t n_top = 0;
            for (int32_t i = 0; i < g_sp.n; ++i) {
                int32_t cnt = g_sp.ent[i].total_cnt;
                if (cnt < 2) continue;
                int32_t mc = cnt < 28 ? cnt : 28;
                int64_t kv = (int64_t)g_sp.ent[i].depth_sum * (int64_t)mc;
                int32_t pos = n_top;
                while (pos > 0 && kv > top_key[pos - 1]) {
                    if (pos < 24) { top_idx[pos] = top_idx[pos - 1]; top_key[pos] = top_key[pos - 1]; }
                    pos--;
                }
                if (pos < 24) { top_idx[pos] = i; top_key[pos] = kv; if (n_top < 24) n_top++; }
            }
            int32_t best_sc = 0, best_pat = -1, best_ar = 0;
            for (int32_t si = 0; si < n_top; ++si) {
                int32_t gi = top_idx[si];
                ESpCache *cc = &sp_cache[gi];
                if (cc->c_ver == cc->ver) {
                    if (cc->c_pat >= 0 && cc->c_sc > best_sc) {
                        best_sc = cc->c_sc; best_pat = cc->c_pat; best_ar = cc->c_ar;
                    }
                    continue;
                }
                ESkel target_sk = g_sp.ent[gi].sk;
                int32_t b_id[28]; int32_t b_d[28]; int32_t nb = 0;
                ECpySet *cs = &sp_sets[gi];
                for (int32_t slot = 0; slot <= cs->mask; ++slot) {
                    int32_t ti = cs->tab[slot];
                    if (ti < 0) continue;
                    int32_t found = _esm_find(&sp_tb[ti], &target_sk);
                    if (found < 0) continue;
                    ESkelEntry *te = &sp_tb[ti].ent[found];
                    for (int32_t q = 0; q < te->n_items; ++q) {
                        int32_t dd = te->item_d[q], nd = te->items[q];
                        int32_t pos = nb;
                        while (pos > 0 && dd > b_d[pos - 1]) {
                            if (pos < 28) { b_id[pos] = b_id[pos - 1]; b_d[pos] = b_d[pos - 1]; }
                            pos--;
                        }
                        if (pos < 28) { b_id[pos] = nd; b_d[pos] = dd; if (nb < 28) nb++; }
                    }
                }
                int32_t rlim = nb > 4 ? 4 : nb;
                int32_t sk_best_sc = 0, sk_pat = -1, sk_ar = 0;
                int32_t seen_v[64]; int32_t n_sv = 0;
                for (int32_t i = 0; i < rlim; ++i) {
                    int32_t jend = (i + 6 < nb) ? (i + 6) : nb;
                    for (int32_t j = i + 1; j < jend; ++j) {
                        if (b_id[i] == b_id[j]) continue;
                        EAUCtx ctx; ctx.n_vars = 0;
                        int32_t pat = _ea_lgg(&A, b_id[i], b_id[j], &ctx);
                        if (pat < 0 || A.arity[pat] < 0) continue;
                        int dup = 0;
                        for (int32_t z = 0; z < n_sv; ++z) if (seen_v[z] == pat) { dup = 1; break; }
                        if (dup) continue;
                        if (n_sv < 64) seen_v[n_sv++] = pat;
                        int32_t pd = A.depth[pat];
                        int32_t ar = ctx.n_vars;
                        int32_t pn = A.size[pat];
                        int32_t non_hole = pn - ar;
                        if (pd < 2 || (pd == 2 && non_hole < 3) || non_hole < 2 || ar > 255) continue;
                        if ((non_hole - 1) * nb - pn <= 0) continue;
                        int32_t w_pd = (pd * pd) * non_hole;
                        if (w_pd * nb <= sk_best_sc) continue;
                        int32_t mh1 = pn / (non_hole - 1) + 1;
                        int32_t mh2 = sk_best_sc / w_pd + 1;
                        int32_t min_h = 2;
                        if (mh1 > min_h) min_h = mh1;
                        if (mh2 > min_h) min_h = mh2;
                        int32_t hits = 2, rem = nb - 2;
                        int32_t env[256];
                        for (int32_t q = 0; q < nb; ++q) {
                            if (q == i || q == j) continue;
                            if (hits + rem < min_h) break;
                            rem--;
                            for (int32_t e = 0; e < ar; ++e) env[e] = -1;
                            if (_ea_match(&A, pat, b_id[q], env, ar)) hits++;
                        }
                        if (hits < min_h) continue;
                        int32_t sc = w_pd * hits;
                        if (sc > sk_best_sc) { sk_best_sc = sc; sk_pat = pat; sk_ar = ar; }
                    }
                }
                cc->c_ver = cc->ver; cc->c_sc = sk_best_sc; cc->c_pat = sk_pat; cc->c_ar = sk_ar;
                if (sk_pat >= 0 && sk_best_sc > best_sc) {
                    best_sc = sk_best_sc; best_pat = sk_pat; best_ar = sk_ar;
                }
            }
            if (best_pat < 0) break;
            int32_t m_sym = A.next_sym++;
            int32_t total_hits = 0, delta_sz = 0;
            int32_t *new_r = (int32_t *)malloc((size_t)n_trees * sizeof(int32_t));
            uint8_t *chg = (uint8_t *)calloc((size_t)n_trees, sizeof(uint8_t));
            for (int32_t ti = 0; ti < n_trees; ++ti) {
                int32_t h = 0;
                int32_t rw = _ea_rewrite(&A, roots[ti], best_pat, m_sym, best_ar, &h);
                new_r[ti] = rw;
                if (h > 0) { chg[ti] = 1; total_hits += h; delta_sz += (A.size[rw] - A.size[roots[ti]]); }
            }
            if (total_hits < 2) {
                A.next_sym--; free(new_r); free(chg); break;
            }
            for (int32_t ti = 0; ti < n_trees; ++ti) {
                if (!chg[ti]) continue;
                for (int32_t i = 0; i < sp_tb[ti].n; ++i) {
                    int32_t gi = _esm_find(&g_sp, &sp_tb[ti].ent[i].sk);
                    if (gi >= 0) {
                        _ecset_discard(&sp_sets[gi], ti);
                        sp_cache[gi].ver++;
                        g_sp.ent[gi].total_cnt -= sp_tb[ti].ent[i].n_items;
                        g_sp.ent[gi].depth_sum -= sp_tb[ti].ent[i].depth_sum;
                        if (sp_sets[gi].used == 0) g_sp.ent[gi].total_cnt = -1;
                    }
                }
                roots[ti] = new_r[ti];
                _esm_free(&sp_tb[ti]);
                _esm_init(&sp_tb[ti], 32);
                _ea_collect_sp(&A, roots[ti], 3, &sp_tb[ti]);
                for (int32_t i = 0; i < sp_tb[ti].n; ++i) {
                    int32_t gi = _esm_get_or_add(&g_sp, &sp_tb[ti].ent[i].sk);
                    ENSURE_SP_META(gi);
                    _ecset_add(&sp_sets[gi], ti);
                    sp_cache[gi].ver++;
                    g_sp.ent[gi].total_cnt += sp_tb[ti].ent[i].n_items;
                    g_sp.ent[gi].depth_sum += sp_tb[ti].ent[i].depth_sum;
                }
            }
            free(new_r); free(chg);
            int32_t *mm = out_macro_meta + (size_t)n_macros_out * 6;
            mm[0] = 1; mm[1] = m_sym; mm[2] = best_pat; mm[3] = best_ar; mm[4] = total_hits; mm[5] = -delta_sz;
            n_macros_out++;
        }
        #undef ENSURE_SP_META
        for (int32_t k = 0; k < sp_inited; ++k) _ecset_free(&sp_sets[k]);
        free(sp_sets); free(sp_cache);
        _esm_free(&g_sp);
        for (int32_t ti = 0; ti < n_trees; ++ti) _esm_free(&sp_tb[ti]);
        free(sp_tb);

        /* ---- Stage 3: TreeRePair vertical digram folding (persistent map!) ---- */
        int32_t tr_rounds = max_spine_rounds < 64 ? max_spine_rounds : 64;
        ESkelMap *dg_tb = (ESkelMap *)calloc((size_t)n_trees, sizeof(ESkelMap));
        ESkelMap g_dg; _esm_init(&g_dg, 1024);
        for (int32_t ti = 0; ti < n_trees; ++ti) {
            _esm_init(&dg_tb[ti], 32);
            _ea_collect_dg(&A, roots[ti], &dg_tb[ti]);
            for (int32_t i = 0; i < dg_tb[ti].n; ++i) {
                int32_t gi = _esm_get_or_add(&g_dg, &dg_tb[ti].ent[i].sk);
                g_dg.ent[gi].total_cnt += dg_tb[ti].ent[i].total_cnt;
            }
        }
        for (int32_t r = 0; r < tr_rounds && n_macros_out < max_out_macros; ++r) {
            int32_t best_gain = 0, best_gi = -1;
            for (int32_t i = 0; i < g_dg.n; ++i) {
                int32_t fr = g_dg.ent[i].total_cnt;
                if (fr < 5) continue;
                ESkel *dk = &g_dg.ent[i].sk;
                int32_t pn = dk->k[1] + dk->k[4] + 1;
                int32_t thr = (pn + 2 > 5) ? (pn + 2) : 5;
                int32_t g = fr - pn;
                if (fr >= thr && g > best_gain) { best_gain = g; best_gi = i; }
            }
            if (best_gi < 0) break;
            ESkel bdk = g_dg.ent[best_gi].sk;
            int32_t ph = bdk.k[0], pa = bdk.k[1], ci = bdk.k[2] - 1, ch = bdk.k[3], ca = bdk.k[4];
            int32_t m_sym = A.next_sym++;
            int32_t dhits = 0, delta_sz = 0;
            int32_t *new_r = (int32_t *)malloc((size_t)n_trees * sizeof(int32_t));
            uint8_t *chg = (uint8_t *)calloc((size_t)n_trees, sizeof(uint8_t));
            for (int32_t ti = 0; ti < n_trees; ++ti) {
                int32_t h = 0;
                int32_t rw = _ea_rewrite_dg(&A, roots[ti], ph, pa, ci, ch, ca, m_sym, &h);
                new_r[ti] = rw;
                if (h > 0) { chg[ti] = 1; dhits += h; delta_sz += (A.size[rw] - A.size[roots[ti]]); }
            }
            if (dhits <= pa + ca + 2) {
                A.next_sym--; free(new_r); free(chg); break;
            }
            int32_t p_args[32], c_args[32];
            int32_t hi = 0;
            for (int32_t i = 0; i < pa; ++i) {
                if (i == ci) {
                    for (int32_t j = 0; j < ca; ++j) c_args[j] = _ea_intern(&A, hi + j, -3, 0, NULL);
                    p_args[i] = _ea_intern(&A, ch, ca, 0, c_args);
                    hi += ca;
                } else {
                    p_args[i] = _ea_intern(&A, hi, -3, 0, NULL);
                    hi += 1;
                }
            }
            int32_t pat_dg = _ea_intern(&A, ph, pa, 0, p_args);
            for (int32_t ti = 0; ti < n_trees; ++ti) {
                if (!chg[ti]) continue;
                for (int32_t i = 0; i < dg_tb[ti].n; ++i) {
                    int32_t gi = _esm_find(&g_dg, &dg_tb[ti].ent[i].sk);
                    if (gi >= 0) {
                        g_dg.ent[gi].total_cnt -= dg_tb[ti].ent[i].total_cnt;
                        if (g_dg.ent[gi].total_cnt <= 0) g_dg.ent[gi].total_cnt = -1;
                    }
                }
                roots[ti] = new_r[ti];
                _esm_free(&dg_tb[ti]);
                _esm_init(&dg_tb[ti], 32);
                _ea_collect_dg(&A, roots[ti], &dg_tb[ti]);
                for (int32_t i = 0; i < dg_tb[ti].n; ++i) {
                    int32_t gi = _esm_get_or_add(&g_dg, &dg_tb[ti].ent[i].sk);
                    g_dg.ent[gi].total_cnt += dg_tb[ti].ent[i].total_cnt;
                }
            }
            free(new_r); free(chg);
            int32_t *mm = out_macro_meta + (size_t)n_macros_out * 6;
            mm[0] = 1; mm[1] = m_sym; mm[2] = pat_dg; mm[3] = hi; mm[4] = dhits; mm[5] = -delta_sz;
            n_macros_out++;
        }
        _esm_free(&g_dg);
        for (int32_t ti = 0; ti < n_trees; ++ti) _esm_free(&dg_tb[ti]);
        free(dg_tb);
    }

    int32_t rc = -1;
    if (!A.oom && A.n_nodes <= out_node_cap && A.n_ch <= out_ch_cap) {
        memcpy(out_roots, roots, (size_t)n_trees * sizeof(int32_t));
        memcpy(out_sym, A.sym, (size_t)A.n_nodes * sizeof(int32_t));
        memcpy(out_arity, A.arity, (size_t)A.n_nodes * sizeof(int32_t));
        memcpy(out_first_ch, A.first_ch, (size_t)A.n_nodes * sizeof(int32_t));
        memcpy(out_ctag, A.ctag, (size_t)A.n_nodes * sizeof(int32_t));
        if (A.n_ch > 0) memcpy(out_ch, A.ch, (size_t)A.n_ch * sizeof(int32_t));
        out_counts[0] = A.n_nodes;
        out_counts[1] = A.n_ch;
        out_counts[2] = n_macros_out;
        rc = n_macros_out;
    }
    free(roots);
    free(A.sym); free(A.arity); free(A.first_ch); free(A.size); free(A.depth); free(A.ctag); free(A.hash); free(A.ch); free(A.hc_tab);
    return rc;
}


/* ============================================================================
 * Phase AU C99 Kernels (0 neural weights, 0 FLOPs, deterministic):
 *   1. hdc_binary_topk_u64             : Binary HV Hamming top-k scan (ImageHD / Episodic Bridge)
 *   2. tsetlin_wisard_step_u8          : Online TsetlinWiSARD LUT RAM step (DAC 2026)
 *   3. ecosearch_min_cost_partition_u64: Linear O(N) min-cost OE quotient (EcoSearch)
 * ============================================================================ */

int32_t hdc_binary_topk_u64(
    const uint64_t *query,
    const uint64_t *db,
    int32_t n_rows,
    int32_t n_words,
    int32_t top_k,
    int32_t max_dist,
    int32_t *out_idx,
    int32_t *out_dist
) {
    if (!query || !db || !out_idx || !out_dist || n_rows <= 0 || n_words <= 0 || top_k <= 0) {
        return 0;
    }
    int32_t k = top_k < n_rows ? top_k : n_rows;
    int32_t found = 0;
    for (int32_t r = 0; r < n_rows; ++r) {
        const uint64_t *row = db + (size_t)r * (size_t)n_words;
        int32_t dist = 0;
        for (int32_t w = 0; w < n_words; ++w) {
            dist += __builtin_popcountll(query[w] ^ row[w]);
        }
        if (max_dist >= 0 && dist > max_dist) {
            continue;
        }
        if (found < k) {
            int32_t pos = found++;
            while (pos > 0 && (dist < out_dist[pos - 1] || (dist == out_dist[pos - 1] && r < out_idx[pos - 1]))) {
                out_dist[pos] = out_dist[pos - 1];
                out_idx[pos] = out_idx[pos - 1];
                --pos;
            }
            out_dist[pos] = dist;
            out_idx[pos] = r;
        } else if (dist < out_dist[k - 1] || (dist == out_dist[k - 1] && r < out_idx[k - 1])) {
            int32_t pos = k - 1;
            while (pos > 0 && (dist < out_dist[pos - 1] || (dist == out_dist[pos - 1] && r < out_idx[pos - 1]))) {
                out_dist[pos] = out_dist[pos - 1];
                out_idx[pos] = out_idx[pos - 1];
                --pos;
            }
            out_dist[pos] = dist;
            out_idx[pos] = r;
        }
    }
    return found;
}

int32_t tsetlin_wisard_step_u8(
    uint8_t *rams,
    const int32_t *addr_rows,
    const int32_t *labels,
    int32_t n_rows,
    int32_t n_classes,
    int32_t n_rams,
    int32_t ram_size,
    int32_t n_states,
    int32_t train_flag,
    int32_t *out_scores
) {
    if (!rams || !addr_rows || !out_scores || n_rows <= 0 || n_classes <= 0 || n_rams <= 0 || ram_size <= 0) {
        return -1;
    }
    int32_t max_st = n_states > 1 ? (n_states * 2 - 1) : 1;
    if (max_st > 255) max_st = 255;
    int32_t mid = n_states > 0 ? n_states : 1;
    size_t class_stride = (size_t)n_rams * (size_t)ram_size;
    for (int32_t r = 0; r < n_rows; ++r) {
        const int32_t *arow = addr_rows + (size_t)r * (size_t)n_rams;
        int32_t *srow = out_scores + (size_t)r * (size_t)n_classes;
        int32_t best_c = 0;
        int32_t best_s = -1;
        for (int32_t c = 0; c < n_classes; ++c) {
            const uint8_t *cram = rams + (size_t)c * class_stride;
            int32_t acc = 0;
            for (int32_t m = 0; m < n_rams; ++m) {
                int32_t a = arow[m];
                if (a >= 0 && a < ram_size) {
                    if ((int32_t)cram[(size_t)m * (size_t)ram_size + (size_t)a] >= mid) {
                        acc++;
                    }
                }
            }
            srow[c] = acc;
            if (acc > best_s) {
                best_s = acc;
                best_c = c;
            }
        }
        if (train_flag && labels) {
            int32_t y = labels[r];
            if (y >= 0 && y < n_classes) {
                uint8_t *yram = rams + (size_t)y * class_stride;
                /* Type-I reinforcement for true class RAM cells */
                for (int32_t m = 0; m < n_rams; ++m) {
                    int32_t a = arow[m];
                    if (a >= 0 && a < ram_size) {
                        size_t off = (size_t)m * (size_t)ram_size + (size_t)a;
                        if ((int32_t)yram[off] < max_st) yram[off]++;
                    }
                }
                /* Type-II penalty on highest-scoring wrong class on margin violation */
                int32_t neg_c = (best_c != y) ? best_c : -1;
                if (neg_c < 0 && n_classes > 1) {
                    int32_t sec_s = -1;
                    for (int32_t c = 0; c < n_classes; ++c) {
                        if (c != y && srow[c] > sec_s) {
                            sec_s = srow[c];
                            neg_c = c;
                        }
                    }
                    if (neg_c >= 0 && srow[y] > sec_s + (n_rams >> 2) + 1) {
                        neg_c = -1;
                    }
                }
                if (neg_c >= 0) {
                    uint8_t *nram = rams + (size_t)neg_c * class_stride;
                    for (int32_t m = 0; m < n_rams; ++m) {
                        int32_t a = arow[m];
                        if (a >= 0 && a < ram_size) {
                            size_t off = (size_t)m * (size_t)ram_size + (size_t)a;
                            if (nram[off] > 0) nram[off]--;
                        }
                    }
                }
            }
        }
    }
    return n_rows;
}

int32_t ecosearch_min_cost_partition_u64(
    const uint64_t *sig_hashes,
    const int32_t *costs,
    int32_t n_items,
    int32_t *out_keep_idx
) {
    if (!sig_hashes || !costs || !out_keep_idx || n_items <= 0) {
        return 0;
    }
    size_t cap = 16;
    while (cap < (size_t)n_items * 2) cap <<= 1;
    uint64_t *keys = (uint64_t *)calloc(cap, sizeof(uint64_t));
    int32_t *best = (int32_t *)malloc(cap * sizeof(int32_t));
    uint8_t *used = (uint8_t *)calloc(cap, sizeof(uint8_t));
    if (!keys || !best || !used) {
        free(keys); free(best); free(used);
        return -1;
    }
    size_t mask = cap - 1;
    int32_t n_unique = 0;
    for (int32_t i = 0; i < n_items; ++i) {
        uint64_t h = sig_hashes[i];
        uint64_t mix = h ^ (h >> 33);
        mix *= 0xff51afd7ed558ccdULL;
        mix ^= mix >> 33;
        size_t slot = (size_t)mix & mask;
        for (;;) {
            if (!used[slot]) {
                used[slot] = 1;
                keys[slot] = h;
                best[slot] = i;
                out_keep_idx[n_unique++] = (int32_t)slot;
                break;
            }
            if (keys[slot] == h) {
                int32_t prev = best[slot];
                if (costs[i] < costs[prev]) {
                    best[slot] = i;
                }
                break;
            }
            slot = (slot + 1) & mask;
        }
    }
    for (int32_t j = 0; j < n_unique; ++j) {
        out_keep_idx[j] = best[(size_t)out_keep_idx[j]];
    }
    free(keys); free(best); free(used);
    return n_unique;
}

/* =========================================================================
 * Phase AV5a: Infini-gram mini style raw UTF-8 FM-Index (0 neural weights)
 *   - fm_build_sa_bwt_u8: O(N log N) counting-sort prefix doubling SA + BWT
 *   - fm_build_checkpoints_u8: C[256] + Occ[n_chk * 256] (stride >= 16)
 *   - fm_backward_search_u8: O(|pat| * stride) exact range [lo, hi)
 *   - fm_range_hist_u8: O(min(hi-lo, 256+stride)) exact byte histogram in bwt[lo..hi)
 * ========================================================================= */

int32_t fm_build_sa_bwt_u8(
    const uint8_t *text,
    int32_t n,
    int32_t *out_sa,
    uint8_t *out_bwt,
    int32_t *out_primary
) {
    /* Constructs cyclic suffix array & BWT of text[0..n-1] appended with virtual
     * sentinel '$' (strictly smaller than 0x00) at index n; length m = n + 1.
     * out_sa must hold n + 1 int32s; out_bwt holds n + 1 uint8s (0 stored at sentinel
     * row `*out_primary` so caller skips `primary` cleanly during Occ lookups). */
    if (!text || !out_sa || !out_bwt || !out_primary || n < 0) return -1;
    int32_t m = n + 1;
    if (n == 0) {
        out_sa[0] = 0;
        out_bwt[0] = 0;
        *out_primary = 0;
        return 1;
    }
    int32_t alpha = (m > 257) ? m : 257;
    int32_t *rk = (int32_t *)malloc((size_t)m * sizeof(int32_t));
    int32_t *tmp = (int32_t *)malloc((size_t)m * sizeof(int32_t));
    int32_t *sa2 = (int32_t *)malloc((size_t)m * sizeof(int32_t));
    int32_t *cnt = (int32_t *)calloc((size_t)alpha, sizeof(int32_t));
    if (!rk || !tmp || !sa2 || !cnt) {
        free(rk); free(tmp); free(sa2); free(cnt);
        return -1;
    }
    for (int32_t i = 0; i < n; ++i) rk[i] = (int32_t)text[i] + 1;
    rk[n] = 0;
    for (int32_t i = 0; i < m; ++i) cnt[rk[i]]++;
    for (int32_t c = 1; c < 257; ++c) cnt[c] += cnt[c - 1];
    for (int32_t i = m - 1; i >= 0; --i) out_sa[--cnt[rk[i]]] = i;

    int32_t classes = 1;
    tmp[out_sa[0]] = 0;
    for (int32_t i = 1; i < m; ++i) {
        if (rk[out_sa[i]] != rk[out_sa[i - 1]]) classes++;
        tmp[out_sa[i]] = classes - 1;
    }
    memcpy(rk, tmp, (size_t)m * sizeof(int32_t));

    for (int32_t step = 1; step < m && classes < m; step <<= 1) {
        for (int32_t i = 0; i < m; ++i) {
            int32_t p = out_sa[i] - step;
            if (p < 0) p += m;
            sa2[i] = p;
        }
        memset(cnt, 0, (size_t)classes * sizeof(int32_t));
        for (int32_t i = 0; i < m; ++i) cnt[rk[sa2[i]]]++;
        for (int32_t c = 1; c < classes; ++c) cnt[c] += cnt[c - 1];
        for (int32_t i = m - 1; i >= 0; --i) {
            int32_t p = sa2[i];
            out_sa[--cnt[rk[p]]] = p;
        }
        tmp[out_sa[0]] = 0;
        int32_t ncls = 1;
        for (int32_t i = 1; i < m; ++i) {
            int32_t cur = out_sa[i];
            int32_t prv = out_sa[i - 1];
            int32_t c2 = cur + step; if (c2 >= m) c2 -= m;
            int32_t p2 = prv + step; if (p2 >= m) p2 -= m;
            if (rk[cur] != rk[prv] || rk[c2] != rk[p2]) ncls++;
            tmp[cur] = ncls - 1;
        }
        memcpy(rk, tmp, (size_t)m * sizeof(int32_t));
        classes = ncls;
    }
    int32_t prim = 0;
    for (int32_t i = 0; i < m; ++i) {
        int32_t pos = out_sa[i];
        if (pos == 0) {
            out_bwt[i] = 0;
            prim = i;
        } else {
            out_bwt[i] = text[pos - 1];
        }
    }
    *out_primary = prim;
    free(rk); free(tmp); free(sa2); free(cnt);
    return m;
}

int32_t fm_build_checkpoints_u8(
    const uint8_t *bwt,
    int32_t m,
    int32_t primary,
    int32_t stride,
    int32_t *out_c256,
    int32_t *out_occ
) {
    if (!bwt || !out_c256 || !out_occ || m <= 0 || stride <= 0) return -1;
    int32_t counts[256];
    memset(counts, 0, sizeof(counts));
    int32_t chk = 0;
    for (int32_t i = 0; i < m; ++i) {
        if ((i % stride) == 0) {
            memcpy(out_occ + (size_t)chk * 256, counts, sizeof(counts));
            chk++;
        }
        if (i != primary) {
            counts[bwt[i]]++;
        }
    }
    if ((m % stride) == 0) {
        memcpy(out_occ + (size_t)chk * 256, counts, sizeof(counts));
        chk++;
    }
    /* Row 0 in F-column is the virtual sentinel '$' */
    int32_t acc = 1;
    for (int32_t c = 0; c < 256; ++c) {
        out_c256[c] = acc;
        acc += counts[c];
    }
    return chk;
}

static inline int32_t _fm_occ(
    const uint8_t *bwt,
    int32_t primary,
    const int32_t *occ,
    int32_t stride,
    int32_t pos,
    uint8_t sym
) {
    int32_t blk = pos / stride;
    int32_t base = blk * stride;
    int32_t c = occ[(size_t)blk * 256 + (size_t)sym];
    for (int32_t i = base; i < pos; ++i) {
        if (i != primary && bwt[i] == sym) c++;
    }
    return c;
}

int32_t fm_backward_search_u8(
    const uint8_t *bwt,
    int32_t m,
    int32_t primary,
    const int32_t *c256,
    const int32_t *occ,
    int32_t stride,
    const uint8_t *pat,
    int32_t pat_len,
    int32_t *out_lo,
    int32_t *out_hi
) {
    if (!bwt || !c256 || !occ || m <= 0 || stride <= 0) return -1;
    int32_t lo = 0;
    int32_t hi = m;
    for (int32_t k = pat_len - 1; k >= 0; --k) {
        uint8_t sym = pat[k];
        lo = c256[sym] + _fm_occ(bwt, primary, occ, stride, lo, sym);
        hi = c256[sym] + _fm_occ(bwt, primary, occ, stride, hi, sym);
        if (lo >= hi) {
            if (out_lo) *out_lo = lo;
            if (out_hi) *out_hi = lo;
            return 0;
        }
    }
    if (out_lo) *out_lo = lo;
    if (out_hi) *out_hi = hi;
    return hi - lo;
}

int32_t fm_range_hist_u8(
    const uint8_t *bwt,
    int32_t m,
    int32_t primary,
    const int32_t *occ,
    int32_t stride,
    int32_t lo,
    int32_t hi,
    int32_t *out_hist256
) {
    if (!bwt || !occ || !out_hist256 || lo < 0 || hi > m || lo >= hi) {
        if (out_hist256) memset(out_hist256, 0, 256 * sizeof(int32_t));
        return 0;
    }
    int32_t span = hi - lo;
    int32_t total = 0;
    if (span <= 512) {
        memset(out_hist256, 0, 256 * sizeof(int32_t));
        for (int32_t i = lo; i < hi; ++i) {
            if (i != primary) {
                out_hist256[bwt[i]]++;
                total++;
            }
        }
        return total;
    }
    int32_t b_lo = lo / stride;
    int32_t b_hi = hi / stride;
    const int32_t *o_lo = occ + (size_t)b_lo * 256;
    const int32_t *o_hi = occ + (size_t)b_hi * 256;
    for (int32_t c = 0; c < 256; ++c) out_hist256[c] = o_hi[c] - o_lo[c];
    for (int32_t i = b_lo * stride; i < lo; ++i) {
        if (i != primary) out_hist256[bwt[i]]--;
    }
    for (int32_t i = b_hi * stride; i < hi; ++i) {
        if (i != primary) out_hist256[bwt[i]]++;
    }
    for (int32_t c = 0; c < 256; ++c) total += out_hist256[c];
    return total;
}

/* =========================================================================
 * Phase AV5b: Pure 0-weight non-neural online adaptive byte mixer
 *   (`cmix-obias` / Fixed-Share Bayesian mixture over orders 0..K + Match model)
 *   No -lm linkage required: uses accurate IEEE-754 log2 polynomial (<1e-7 err).
 * ========================================================================= */

static inline double _av_fast_log2(double x) {
    if (x <= 1e-300) return -996.5784284662087;
    uint64_t bits = 0;
    memcpy(&bits, &x, sizeof(bits));
    int32_t exp2 = (int32_t)((bits >> 52) & 0x7FFULL) - 1023;
    uint64_t mbits = (bits & 0x000FFFFFFFFFFFFFULL) | (1023ULL << 52);
    double m = 1.0;
    memcpy(&m, &mbits, sizeof(m));
    /* Center around sqrt(2) via z = (m - 1) / (m + 1) => ln(m) = 2*(z + z^3/3 + z^5/5 + z^7/7) */
    double z = (m - 1.0) / (m + 1.0);
    double z2 = z * z;
    double lnm = 2.0 * z * (1.0 + z2 * (0.3333333333333333 + z2 * (0.2 + z2 * (0.14285714285714285 + z2 * 0.1111111111111111))));
    return (double)exp2 + lnm * 1.4426950408889634;
}

typedef struct {
    uint8_t sym[4];
    uint8_t cnt[4];
    uint16_t total;
    uint16_t tag;
} _CmixSlot;

int32_t cmix_adaptive_mix_u8(
    const uint8_t *data,
    int32_t n,
    int32_t eval_start,
    int32_t max_order,
    int32_t table_bits,
    double *out_total_bits,
    double *out_order_weights,
    double *out_next_probs256
) {
    if (!data || n <= 0 || !out_total_bits) return -1;
    if (max_order < 1) max_order = 1;
    if (max_order > 8) max_order = 8;
    if (table_bits < 10) table_bits = 10;
    if (table_bits > 18) table_bits = 18;
    if (eval_start < 0) eval_start = 0;
    if (eval_start > n) eval_start = n;

    size_t n_slots = (size_t)1U << (unsigned)table_bits;
    size_t mask = n_slots - 1;
    _CmixSlot *tables = (_CmixSlot *)calloc((size_t)max_order * n_slots, sizeof(_CmixSlot));
    int32_t *match_tab = (int32_t *)malloc(n_slots * sizeof(int32_t));
    if (!tables || !match_tab) {
        free(tables); free(match_tab);
        return -1;
    }
    for (size_t i = 0; i < n_slots; ++i) match_tab[i] = -1;

    int32_t n_models = max_order + 2; /* order 0, orders 1..max_order, + exact match model */
    double w[12];
    for (int32_t m = 0; m < n_models; ++m) w[m] = 1.0 / (double)n_models;

    uint32_t ord0[256];
    memset(ord0, 0, sizeof(ord0));
    uint32_t ord0_tot = 0;

    int32_t active_match_pos = -1;
    int32_t active_match_len = 0;
    double total_bits = 0.0;
    const double unif = 1.0 / 256.0;
    const double share_eps = 0.004;

    for (int32_t i = 0; i < n; ++i) {
        uint8_t y = data[i];
        double pm[12];
        /* Model 0: Dirichlet-smoothed order-0 histogram */
        pm[0] = ((double)ord0[y] + 0.5) / ((double)ord0_tot + 128.0);

        /* Models 1..max_order: hashed 4-way top-k byte sketch with tag check */
        uint64_t h = 1469598103934665603ULL;
        size_t s_idx[9];
        uint16_t s_tag[9];
        for (int32_t k = 1; k <= max_order; ++k) {
            if (i >= k) {
                h ^= (uint64_t)data[i - k];
                h *= 1099511628211ULL;
                size_t idx = (size_t)(h ^ (h >> table_bits)) & mask;
                uint16_t tag = (uint16_t)((h >> 32) ^ (h >> 48));
                s_idx[k] = idx;
                s_tag[k] = tag;
                _CmixSlot *sl = tables + (size_t)(k - 1) * n_slots + idx;
                if (sl->total > 0 && sl->tag == tag) {
                    int32_t hit_c = 0;
                    int32_t distinct = 0;
                    for (int32_t j = 0; j < 4; ++j) {
                        if (sl->cnt[j] > 0) {
                            distinct++;
                            if (sl->sym[j] == y) hit_c = sl->cnt[j];
                        }
                    }
                    double tot = (double)sl->total;
                    double esc = (double)(distinct + 1) / (tot + (double)(distinct + 1));
                    pm[k] = (1.0 - esc) * ((double)hit_c / tot) + esc * pm[k - 1];
                } else {
                    pm[k] = pm[k - 1];
                }
            } else {
                s_idx[k] = 0;
                s_tag[k] = 0;
                pm[k] = pm[k - 1];
            }
        }

        /* Model max_order+1: longest recent exact-match byte predictor (`cmix` match model) */
        int32_t m_pred = -1;
        double m_conf = 0.0;
        size_t mh_idx = 0;
        if (active_match_pos >= 0 && active_match_pos < i) {
            m_pred = (int32_t)data[active_match_pos];
            m_conf = (double)active_match_len / ((double)active_match_len + 2.5);
            if (m_conf > 0.96) m_conf = 0.96;
        }
        if (i >= 5) {
            uint64_t mh = 1469598103934665603ULL;
            for (int32_t k = 1; k <= 5; ++k) {
                mh ^= (uint64_t)data[i - k];
                mh *= 1099511628211ULL;
            }
            mh_idx = (size_t)(mh ^ (mh >> table_bits)) & mask;
            if (m_pred < 0) {
                int32_t prev = match_tab[mh_idx];
                if (prev >= 5 && prev < i &&
                    data[prev - 1] == data[i - 1] &&
                    data[prev - 2] == data[i - 2] &&
                    data[prev - 3] == data[i - 3] &&
                    data[prev - 4] == data[i - 4] &&
                    data[prev - 5] == data[i - 5]) {
                    int32_t ml = 5;
                    while (ml < 64 && prev - ml - 1 >= 0 && data[prev - ml - 1] == data[i - ml - 1]) ml++;
                    active_match_pos = prev;
                    active_match_len = ml;
                    m_pred = (int32_t)data[prev];
                    m_conf = (double)ml / ((double)ml + 2.5);
                    if (m_conf > 0.96) m_conf = 0.96;
                }
            }
        }
        if (m_pred >= 0) {
            double fallback = pm[max_order];
            pm[max_order + 1] = ((int32_t)y == m_pred)
                ? (m_conf + (1.0 - m_conf) * fallback)
                : ((1.0 - m_conf) * fallback);
        } else {
            pm[max_order + 1] = pm[max_order];
        }

        /* Linear pool mixture across all models */
        double p_mix = 0.0;
        for (int32_t m = 0; m < n_models; ++m) p_mix += w[m] * pm[m];
        if (p_mix < 1e-12) p_mix = unif * 1e-6;
        if (i >= eval_start) {
            total_bits += -_av_fast_log2(p_mix);
        }

        /* Herbster-Warmuth Fixed-Share online Bayesian weight update */
        double wsum = 0.0;
        for (int32_t m = 0; m < n_models; ++m) {
            double post = w[m] * (pm[m] / p_mix);
            w[m] = (1.0 - share_eps) * post + (share_eps / (double)n_models);
            wsum += w[m];
        }
        if (wsum > 0.0) {
            double inv = 1.0 / wsum;
            for (int32_t m = 0; m < n_models; ++m) w[m] *= inv;
        }

        /* Online model updates */
        ord0[y]++;
        ord0_tot++;
        if (ord0_tot >= 65536) {
            ord0_tot = 0;
            for (int32_t c = 0; c < 256; ++c) {
                ord0[c] >>= 1;
                ord0_tot += ord0[c];
            }
        }
        for (int32_t k = 1; k <= max_order; ++k) {
            if (i < k) break;
            _CmixSlot *sl = tables + (size_t)(k - 1) * n_slots + s_idx[k];
            if (sl->tag != s_tag[k] || sl->total == 0) {
                memset(sl, 0, sizeof(*sl));
                sl->tag = s_tag[k];
                sl->sym[0] = y;
                sl->cnt[0] = 1;
                sl->total = 1;
            } else {
                int32_t found = -1;
                int32_t min_j = 0;
                for (int32_t j = 0; j < 4; ++j) {
                    if (sl->sym[j] == y && sl->cnt[j] > 0) { found = j; break; }
                    if (sl->cnt[j] < sl->cnt[min_j]) min_j = j;
                }
                if (found >= 0) {
                    if (sl->cnt[found] < 250) {
                        sl->cnt[found]++;
                        sl->total++;
                    } else {
                        uint16_t nt = 0;
                        for (int32_t j = 0; j < 4; ++j) {
                            sl->cnt[j] = (uint8_t)((sl->cnt[j] + 1) >> 1);
                            nt += sl->cnt[j];
                        }
                        sl->total = nt;
                    }
                } else {
                    if (sl->cnt[min_j] == 0) {
                        sl->sym[min_j] = y;
                        sl->cnt[min_j] = 1;
                        sl->total++;
                    } else {
                        sl->total = (uint16_t)(sl->total - sl->cnt[min_j] + 1);
                        sl->sym[min_j] = y;
                        sl->cnt[min_j] = 1;
                    }
                }
            }
        }
        if (active_match_pos >= 0 && active_match_pos < i && data[active_match_pos] == y) {
            active_match_pos++;
            if (active_match_len < 128) active_match_len++;
        } else {
            active_match_pos = -1;
            active_match_len = 0;
        }
        if (i >= 5) {
            match_tab[mh_idx] = i;
        }
    }

    *out_total_bits = total_bits;
    if (out_order_weights) {
        for (int32_t m = 0; m < n_models; ++m) out_order_weights[m] = w[m];
    }
    if (out_next_probs256) {
        double prev_p[256];
        double mix_p[256];
        for (int32_t c = 0; c < 256; ++c) {
            prev_p[c] = ((double)ord0[c] + 0.5) / ((double)ord0_tot + 128.0);
            mix_p[c] = w[0] * prev_p[c];
        }
        uint64_t h = 1469598103934665603ULL;
        for (int32_t k = 1; k <= max_order; ++k) {
            if (n >= k) {
                h ^= (uint64_t)data[n - k];
                h *= 1099511628211ULL;
                size_t idx = (size_t)(h ^ (h >> table_bits)) & mask;
                uint16_t tag = (uint16_t)((h >> 32) ^ (h >> 48));
                _CmixSlot *sl = tables + (size_t)(k - 1) * n_slots + idx;
                if (sl->total > 0 && sl->tag == tag) {
                    int32_t distinct = 0;
                    for (int32_t j = 0; j < 4; ++j) if (sl->cnt[j] > 0) distinct++;
                    double tot = (double)sl->total;
                    double esc = (double)(distinct + 1) / (tot + (double)(distinct + 1));
                    for (int32_t c = 0; c < 256; ++c) prev_p[c] *= esc;
                    for (int32_t j = 0; j < 4; ++j) {
                        if (sl->cnt[j] > 0) prev_p[sl->sym[j]] += (1.0 - esc) * ((double)sl->cnt[j] / tot);
                    }
                }
            }
            for (int32_t c = 0; c < 256; ++c) mix_p[c] += w[k] * prev_p[c];
        }
        int32_t mp = (active_match_pos >= 0 && active_match_pos < n) ? (int32_t)data[active_match_pos] : -1;
        double mc = (mp >= 0) ? ((double)active_match_len / ((double)active_match_len + 2.5)) : 0.0;
        if (mc > 0.96) mc = 0.96;
        double psum = 0.0;
        for (int32_t c = 0; c < 256; ++c) {
            double pm = (mp >= 0) ? ((c == mp ? mc : 0.0) + (1.0 - mc) * prev_p[c]) : prev_p[c];
            mix_p[c] += w[max_order + 1] * pm;
            psum += mix_p[c];
        }
        double inv = (psum > 0.0) ? (1.0 / psum) : unif;
        for (int32_t c = 0; c < 256; ++c) out_next_probs256[c] = mix_p[c] * inv;
    }

    free(tables);
    free(match_tab);
    return n_models;
}

/* =========================================================================
 * Phase AW3a: Move-r style O(r) Run-Length BWT encode/decode (0 weights)
 * ========================================================================= */

int32_t rlbwt_encode_runs_u8(
    const uint8_t *bwt,
    int32_t m,
    uint8_t *out_sym,
    int32_t *out_len,
    int32_t max_runs
) {
    if (!bwt || !out_sym || !out_len || m < 0 || max_runs < 0) return -1;
    if (m == 0) return 0;
    int32_t r = 0;
    int32_t i = 0;
    while (i < m) {
        uint8_t s = bwt[i];
        int32_t j = i + 1;
        while (j < m && bwt[j] == s) j++;
        if (r >= max_runs) return -2;
        out_sym[r] = s;
        out_len[r] = j - i;
        r++;
        i = j;
    }
    return r;
}

int32_t rlbwt_decode_u8(
    const uint8_t *run_sym,
    const int32_t *run_len,
    int32_t n_runs,
    uint8_t *out_bwt,
    int32_t max_m
) {
    if (!run_sym || !run_len || !out_bwt || n_runs < 0 || max_m < 0) return -1;
    int32_t pos = 0;
    for (int32_t r = 0; r < n_runs; ++r) {
        int32_t ln = run_len[r];
        if (ln < 0 || pos + ln > max_m) return -2;
        memset(out_bwt + pos, run_sym[r], (size_t)ln);
        pos += ln;
    }
    return pos;
}

/* =========================================================================
 * Phase AW3b: Binary VSA Resonator Network (arXiv:2412.00354, 0 weights)
 *   Disentangles composite XOR-bound hypervector s = c_0 ^ c_1 ^ ... ^ c_{F-1}
 *   across F codebooks using iterative unbinding + nearest-codeword projection
 *   + deterministic xorshift64 restart/noise escape to break limit cycles.
 * ========================================================================= */

static inline int32_t _aw_popcnt64(uint64_t x) {
    x = x - ((x >> 1) & 0x5555555555555555ULL);
    x = (x & 0x3333333333333333ULL) + ((x >> 2) & 0x3333333333333333ULL);
    x = (x + (x >> 4)) & 0x0F0F0F0F0F0F0F0FULL;
    return (int32_t)((x * 0x0101010101010101ULL) >> 56);
}

static inline uint64_t _aw_xs64(uint64_t *st) {
    uint64_t x = *st;
    x ^= x << 13;
    x ^= x >> 7;
    x ^= x << 17;
    *st = x;
    return x;
}

int32_t hdc_resonator_factorize_u64(
    const uint64_t *target,
    const uint64_t *codebooks_flat,
    const int32_t *cb_offsets,
    const int32_t *cb_sizes,
    int32_t n_factors,
    int32_t n_words,
    int32_t max_iters,
    int32_t n_restarts,
    uint64_t seed,
    int32_t *out_best_idx,
    double *out_best_sim
) {
    if (!target || !codebooks_flat || !cb_offsets || !cb_sizes || !out_best_idx || !out_best_sim) return -1;
    if (n_factors <= 0 || n_factors > 16 || n_words <= 0 || n_words > 128) return -1;
    if (max_iters < 1) max_iters = 1;
    if (n_restarts < 1) n_restarts = 1;
    for (int32_t f = 0; f < n_factors; ++f) {
        if (cb_sizes[f] <= 0) return -1;
    }

    int32_t total_bits = n_words * 64;
    int32_t cur_idx[16];
    int32_t best_idx[16];
    int32_t best_ham = total_bits + 1;
    /* Bipolar superposition resonator states: est[f] holds packed uint64_t sign(sum_j w_j c_{f,j}) */
    uint64_t est[16][128];
    uint64_t query[128];
    int32_t bit_acc[8192]; /* max 128 * 64 = 8192 bits */
    uint64_t rng = seed ? seed : 0x9e3779b97f4a7c15ULL;
    int32_t total_steps = 0;

    /* Find max codebook size once for stack/heap weight buffer */
    int32_t max_cb = 1;
    for (int32_t f = 0; f < n_factors; ++f) {
        if (cb_sizes[f] > max_cb) max_cb = cb_sizes[f];
    }
    int32_t *weights = (int32_t *)malloc((size_t)max_cb * sizeof(int32_t));
    if (!weights) return -1;

    for (int32_t rs = 0; rs < n_restarts; ++rs) {
        /* Initialize each factor as signed superposition of ALL codewords (Frady/Kent resonator!)
         * Restart 0 uses uniform weights; later restarts use slight random +/- subset/noise weights
         * (`arXiv:2412.00354` noise-assisted basin escape). */
        for (int32_t f = 0; f < n_factors; ++f) {
            int32_t sz = cb_sizes[f];
            int32_t base = cb_offsets[f];
            memset(bit_acc, 0, (size_t)total_bits * sizeof(int32_t));
            for (int32_t j = 0; j < sz; ++j) {
                int32_t wj = (rs == 0) ? 1 : ((_aw_xs64(&rng) & 3ULL) ? 1 : 2);
                const uint64_t *cv = codebooks_flat + (size_t)(base + j) * (size_t)n_words;
                for (int32_t w = 0; w < n_words; ++w) {
                    uint64_t bits = cv[w];
                    int32_t bo = w << 6;
                    for (int32_t b = 0; b < 64; ++b) {
                        bit_acc[bo + b] += ((bits >> b) & 1ULL) ? wj : -wj;
                    }
                }
            }
            for (int32_t w = 0; w < n_words; ++w) {
                uint64_t outw = 0ULL;
                int32_t bo = w << 6;
                for (int32_t b = 0; b < 64; ++b) {
                    int32_t v = bit_acc[bo + b];
                    if (v > 0 || (v == 0 && (_aw_xs64(&rng) & 1ULL))) {
                        outw |= (1ULL << b);
                    }
                }
                est[f][w] = outw;
            }
            cur_idx[f] = 0;
        }

        for (int32_t it = 0; it < max_iters; ++it) {
            int32_t changed_bits = 0;
            total_steps++;
            for (int32_t f = 0; f < n_factors; ++f) {
                /* Unbind all other factors' superposition states: query = target ^ XOR_{k != f} est[k] */
                for (int32_t w = 0; w < n_words; ++w) {
                    uint64_t q = target[w];
                    for (int32_t k = 0; k < n_factors; ++k) {
                        if (k != f) q ^= est[k][w];
                    }
                    query[w] = q;
                }
                int32_t sz = cb_sizes[f];
                int32_t base = cb_offsets[f];
                int32_t bf = 0;
                int32_t best_dot = -total_bits - 1;
                for (int32_t j = 0; j < sz; ++j) {
                    const uint64_t *cand = codebooks_flat + (size_t)(base + j) * (size_t)n_words;
                    int32_t hd = 0;
                    for (int32_t w = 0; w < n_words; ++w) hd += _aw_popcnt64(query[w] ^ cand[w]);
                    int32_t dot = total_bits - 2 * hd; /* bipolar inner product in [-D, +D] */
                    weights[j] = dot;
                    if (dot > best_dot) {
                        best_dot = dot;
                        bf = j;
                    }
                }
                cur_idx[f] = bf;
                /* Project back into signed span of codebook f: est[f] = sign(sum_j w_j * c_{f,j})
                 * Use thresholded positive-amplified weights on sharp peaks to accelerate convergence. */
                if (best_dot >= (total_bits / 2)) {
                    const uint64_t *win = codebooks_flat + (size_t)(base + bf) * (size_t)n_words;
                    for (int32_t w = 0; w < n_words; ++w) {
                        if (est[f][w] != win[w]) changed_bits = 1;
                        est[f][w] = win[w];
                    }
                } else {
                    memset(bit_acc, 0, (size_t)total_bits * sizeof(int32_t));
                    for (int32_t j = 0; j < sz; ++j) {
                        int32_t wj = weights[j];
                        if (wj == 0) continue;
                        const uint64_t *cv = codebooks_flat + (size_t)(base + j) * (size_t)n_words;
                        for (int32_t w = 0; w < n_words; ++w) {
                            uint64_t bits = cv[w];
                            int32_t bo = w << 6;
                            for (int32_t b = 0; b < 64; ++b) {
                                bit_acc[bo + b] += ((bits >> b) & 1ULL) ? wj : -wj;
                            }
                        }
                    }
                    for (int32_t w = 0; w < n_words; ++w) {
                        uint64_t outw = 0ULL;
                        int32_t bo = w << 6;
                        for (int32_t b = 0; b < 64; ++b) {
                            int32_t v = bit_acc[bo + b];
                            if (v > 0 || (v == 0 && (_aw_xs64(&rng) & 1ULL))) {
                                outw |= (1ULL << b);
                            }
                        }
                        if (est[f][w] != outw) changed_bits = 1;
                        est[f][w] = outw;
                    }
                }
            }
            /* Score current discrete top-1 tuple directly against target */
            int32_t th = 0;
            for (int32_t w = 0; w < n_words; ++w) {
                uint64_t prod = 0ULL;
                for (int32_t k = 0; k < n_factors; ++k) {
                    prod ^= codebooks_flat[(size_t)(cb_offsets[k] + cur_idx[k]) * (size_t)n_words + (size_t)w];
                }
                th += _aw_popcnt64(target[w] ^ prod);
            }
            if (th < best_ham) {
                best_ham = th;
                for (int32_t k = 0; k < n_factors; ++k) best_idx[k] = cur_idx[k];
                if (best_ham == 0) {
                    free(weights);
                    for (int32_t k = 0; k < n_factors; ++k) out_best_idx[k] = best_idx[k];
                    *out_best_sim = 1.0;
                    return total_steps;
                }
            }
            /* Early exit on strong noisy consensus (similarity >= 0.55) */
            if (!changed_bits) break;
        }
        if (best_ham * 5 <= total_bits) break; /* similarity >= 0.60, exact noisy factor locked! */
    }
    free(weights);
    for (int32_t k = 0; k < n_factors; ++k) out_best_idx[k] = best_idx[k];
    *out_best_sim = 1.0 - (2.0 * (double)best_ham / (double)total_bits);
    return total_steps;
}





/* C99 #25: Batch hash-consing for flattened e-graph / AST nodes (op_id + children). */
void egraph_hash_cons_batch_u64(
    const uint64_t *node_ops,
    const int32_t *offsets,
    const uint64_t *children,
    int32_t n_nodes,
    uint64_t *out_hashes
) {
    for (int32_t i = 0; i < n_nodes; i++) {
        uint64_t h = node_ops[i] ^ 0x9e3779b97f4a7c15ULL;
        int32_t lo = offsets[i];
        int32_t hi = offsets[i + 1];
        for (int32_t j = lo; j < hi; j++) {
            uint64_t x = children[j] + 0x9e3779b97f4a7c15ULL;
            x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
            x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
            h ^= (x ^ (x >> 31)) + 0x9e3779b97f4a7c15ULL + (h << 6) + (h >> 2);
        }
        out_hashes[i] = h;
    }
}



/* =========================================================================
 * C99 Binary HDC Byte-Majority Packer (0 weights)
 * ========================================================================= */
void hdc_majority_from_bytes_u64(
    const uint8_t *feat_bytes,
    int32_t n_feats,
    int32_t n_words,
    uint64_t *out_words
) {
    if (!out_words || n_words <= 0) return;
    if (!feat_bytes || n_feats <= 0) {
        memset(out_words, 0, (size_t)n_words * sizeof(uint64_t));
        return;
    }
    int32_t n_bits = n_words * 64;
    int32_t n_bytes = n_words * 8;
    int32_t *ones = (int32_t *)calloc((size_t)n_bits, sizeof(int32_t));
    if (!ones) return;
    for (int32_t f = 0; f < n_feats; ++f) {
        const uint8_t *row = feat_bytes + (size_t)f * (size_t)n_bytes;
        for (int32_t by = 0; by < n_bytes; ++by) {
            uint8_t v = row[by];
            int32_t base = by * 8;
            if (v) {
                for (int32_t b = 0; b < 8; ++b) {
                    ones[base + b] += (v >> b) & 1;
                }
            }
        }
    }
    for (int32_t w = 0; w < n_words; ++w) {
        uint64_t word = 0ULL;
        int32_t base = w * 64;
        for (int32_t b = 0; b < 64; ++b) {
            if (ones[base + b] * 2 >= n_feats) {
                word |= (1ULL << b);
            }
        }
        out_words[w] = word;
    }
    free(ones);
}

/* =========================================================================
 * C99 GUI Widget Layout Parser & Multi-Scale 8-24px Proportional OCR
 * ========================================================================= */
#define GUI_ATLAS_N 73
static const char GUI_ATLAS_CHARS[73] = {'A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O', 'P', 'Q', 'R', 'S', 'T', 'U', 'V', 'W', 'X', 'Y', 'Z', 'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm', 'n', 'o', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x', 'y', 'z', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', '.', '-', '_', '/', ':', '?', '!', '+', '@', '(', ')'};
static const int16_t GUI_ATLAS_META[73][3] = {
  {0, 205, 235},
  {0, 205, 192},
  {0, 205, 235},
  {0, 205, 235},
  {0, 205, 192},
  {0, 205, 171},
  {0, 205, 256},
  {0, 205, 213},
  {0, 205, 64},
  {0, 256, 85},
  {0, 205, 213},
  {0, 205, 171},
  {0, 205, 256},
  {0, 205, 213},
  {0, 205, 256},
  {0, 205, 192},
  {0, 239, 219},
  {0, 205, 213},
  {0, 205, 192},
  {0, 205, 235},
  {0, 205, 213},
  {0, 205, 235},
  {0, 205, 341},
  {0, 205, 235},
  {0, 205, 235},
  {0, 205, 235},
  {51, 205, 256},
  {0, 205, 192},
  {51, 205, 228},
  {0, 205, 192},
  {51, 205, 256},
  {0, 205, 128},
  {51, 256, 192},
  {0, 205, 171},
  {0, 205, 43},
  {0, 256, 68},
  {0, 205, 192},
  {0, 205, 43},
  {51, 205, 398},
  {51, 205, 228},
  {51, 205, 256},
  {51, 256, 192},
  {51, 256, 192},
  {51, 205, 171},
  {51, 205, 228},
  {17, 205, 140},
  {51, 205, 228},
  {51, 205, 256},
  {51, 205, 370},
  {51, 205, 256},
  {51, 256, 192},
  {51, 205, 228},
  {0, 205, 192},
  {0, 205, 171},
  {0, 205, 171},
  {0, 205, 171},
  {0, 205, 213},
  {0, 205, 171},
  {0, 205, 192},
  {0, 205, 171},
  {0, 205, 192},
  {0, 205, 192},
  {171, 205, 384},
  {119, 137, 512},
  {255, 273, 512},
  {0, 222, 118},
  {68, 205, 96},
  {0, 205, 149},
  {0, 205, 43},
  {51, 205, 313},
  {17, 256, 256},
  {0, 239, 73},
  {0, 239, 73}
};
static const uint8_t GUI_ATLAS_8X12[73][96] = {
  {0,0,14,192,183,13,0,0,0,0,28,243,238,24,0,0,0,0,89,204,204,78,0,0,0,0,154,139,148,145,0,0,0,14,201,83,93,197,9,0,0,65,211,28,38,210,57,0,0,116,194,0,1,200,108,0,14,163,139,0,0,148,156,10,40,206,255,255,255,255,199,36,69,202,32,0,0,33,202,62,129,161,15,0,0,17,166,117,194,114,1,0,0,2,118,183},
  {124,255,255,254,239,187,65,4,124,207,27,2,27,152,221,37,124,207,27,0,0,52,216,91,124,207,27,0,0,52,216,92,124,207,27,1,25,149,214,31,124,255,255,255,255,233,85,5,124,207,27,0,17,117,221,65,124,207,27,0,0,5,191,175,124,207,27,0,0,0,169,208,124,207,27,0,0,5,191,191,124,207,27,0,17,117,233,95,124,255,255,255,242,201,90,7},
  {0,0,55,191,242,221,142,28,0,59,217,108,19,45,179,126,16,164,141,0,0,0,25,63,48,210,49,0,0,0,0,0,66,207,33,0,0,0,0,0,80,198,27,0,0,0,0,0,80,198,27,0,0,0,0,0,66,207,33,0,0,0,0,0,48,210,49,0,0,0,0,0,16,164,138,0,0,0,25,63,0,59,217,107,18,44,179,126,0,0,56,192,243,222,143,28},
  {148,255,254,237,192,77,1,0,148,138,8,19,90,221,105,2,148,138,7,0,0,87,203,40,148,138,7,0,0,31,206,75,148,138,7,0,0,19,173,115,148,138,7,0,0,14,159,133,148,138,7,0,0,15,160,132,148,138,7,0,0,19,174,114,148,138,7,0,0,31,206,75,148,138,7,0,0,86,203,40,148,138,8,18,89,221,105,2,148,255,254,238,192,77,1,0},
  {124,255,255,255,255,255,246,27,124,207,27,0,0,0,0,0,124,207,27,0,0,0,0,0,124,207,27,0,0,0,0,0,124,207,27,0,0,0,0,0,124,255,255,255,255,255,197,20,124,207,27,0,0,0,0,0,124,207,27,0,0,0,0,0,124,207,27,0,0,0,0,0,124,207,27,0,0,0,0,0,124,207,27,0,0,0,0,0,124,255,255,255,255,255,255,50},
  {108,255,255,255,255,255,255,72,108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0,108,255,255,255,255,255,200,0,108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0},
  {0,0,90,206,243,212,96,10,0,72,218,81,12,65,211,67,19,188,85,0,0,0,47,41,59,217,5,0,0,0,0,0,81,199,0,0,0,0,0,0,95,186,0,0,0,0,0,0,96,185,0,0,93,255,255,101,81,199,0,0,0,0,165,101,59,217,5,0,0,0,165,101,19,188,83,0,0,0,165,101,0,72,217,79,10,45,213,100,0,0,91,207,244,217,119,18},
  {137,169,16,0,0,11,164,147,137,169,16,0,0,11,164,147,137,169,16,0,0,11,164,147,137,169,16,0,0,11,164,147,137,169,16,0,0,11,164,147,137,255,255,255,255,255,255,147,137,169,16,0,0,11,164,147,137,169,16,0,0,11,164,147,137,169,16,0,0,11,164,147,137,169,16,0,0,11,164,147,137,169,16,0,0,11,164,147,137,169,16,0,0,11,164,147},
  {108,108,157,255,255,112,40,40,108,108,157,255,255,112,40,40,108,108,157,255,255,112,40,40,108,108,157,255,255,112,40,40,108,108,157,255,255,112,40,40,108,108,157,255,255,112,40,40,108,108,157,255,255,112,40,40,108,108,157,255,255,112,40,40,108,108,157,255,255,112,40,40,108,108,157,255,255,112,40,40,108,108,157,255,255,112,40,40,108,108,157,255,255,112,40,40},
  {0,0,0,86,137,255,126,40,0,0,0,86,137,255,126,40,0,0,0,86,137,255,126,40,0,0,0,86,137,255,126,40,0,0,0,86,137,255,126,40,0,0,0,86,137,255,126,40,0,0,0,86,137,255,126,40,0,0,0,86,137,255,126,40,0,0,0,87,138,255,125,39,0,0,0,100,151,254,117,25,1,13,31,163,199,210,87,4,169,179,193,178,150,52,21,0},
  {137,169,16,0,10,125,220,59,137,169,16,0,92,225,92,4,137,169,16,49,233,124,6,0,137,169,56,208,155,7,0,0,137,198,193,197,7,0,0,0,137,255,234,50,0,0,0,0,137,225,225,153,0,0,0,0,137,169,109,235,96,0,0,0,137,169,17,129,226,67,0,0,137,169,16,2,185,195,42,0,137,169,16,0,38,207,160,19,137,169,16,0,1,76,224,123},
  {108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0,108,255,40,0,0,0,0,0,108,255,255,255,255,255,255,212},
  {157,254,18,0,0,49,255,128,157,248,77,0,0,109,248,128,157,196,137,0,3,166,196,128,157,136,184,14,30,193,143,128,157,104,186,44,60,170,136,128,157,104,156,74,97,133,136,128,157,104,108,123,149,82,136,128,157,104,66,165,181,50,136,128,157,104,36,196,189,20,136,128,157,104,7,174,150,0,136,128,157,104,0,0,0,0,136,128,157,104,0,0,0,0,136,128},
  {137,246,100,2,0,13,166,134,137,255,175,24,0,13,166,134,137,227,217,60,0,13,166,134,137,177,173,153,0,13,166,134,137,164,101,224,15,13,166,134,137,164,27,203,110,13,166,134,137,164,11,114,201,27,166,134,137,164,11,17,224,100,166,134,137,164,11,0,157,173,177,134,137,164,11,0,62,218,227,134,137,164,11,0,25,178,255,134,137,164,11,0,3,102,247,134},
  {0,0,103,217,240,170,15,0,0,76,213,64,23,151,166,13,19,188,85,0,0,7,219,71,58,218,6,0,0,0,157,135,81,200,0,0,0,0,110,179,95,186,0,0,0,0,90,198,96,185,0,0,0,0,90,198,81,201,0,0,0,0,110,179,59,219,5,0,0,0,157,135,20,189,85,0,0,7,219,71,0,79,213,63,23,150,168,14,0,0,105,218,240,171,16,0},
  {124,255,255,250,224,144,28,0,124,207,27,7,71,208,161,15,124,207,27,0,0,127,229,27,124,207,27,0,0,102,232,43,124,207,27,0,0,127,230,27,124,207,27,7,69,207,162,15,124,255,255,250,226,147,29,1,124,207,27,0,0,0,0,0,124,207,27,0,0,0,0,0,124,207,27,0,0,0,0,0,124,207,27,0,0,0,0,0,124,207,27,0,0,0,0,0},
  {0,11,118,195,209,167,36,2,6,108,177,46,17,110,181,29,36,201,51,0,0,4,192,97,71,208,3,0,0,0,130,159,91,190,0,0,0,0,96,192,96,185,0,0,0,0,90,196,78,203,1,0,0,0,117,171,48,210,28,0,0,2,175,115,11,142,140,27,10,69,199,47,0,33,151,152,156,192,82,6,0,0,30,62,110,220,39,0,0,0,0,0,8,138,160,14},
  {137,255,255,250,200,78,2,0,137,169,16,12,134,206,54,0,137,169,16,0,37,208,96,0,137,169,16,0,30,193,113,4,137,169,16,0,38,211,100,1,137,169,16,12,136,208,55,0,137,255,255,255,234,91,1,0,137,169,16,18,170,176,26,0,137,169,16,0,41,211,93,1,137,169,16,0,14,143,167,22,137,169,16,0,0,79,215,50,137,169,16,0,0,28,181,134},
  {8,99,205,237,219,145,39,2,115,229,102,20,51,180,163,16,211,157,0,0,0,15,84,11,222,138,0,0,0,0,0,0,180,204,41,0,0,0,0,0,47,210,242,191,125,45,4,0,0,11,72,140,210,240,114,9,0,0,0,0,12,146,233,38,0,0,0,0,0,73,223,77,120,4,0,0,0,91,229,64,226,178,54,15,63,196,199,21,50,155,221,245,227,156,36,1},
  {78,255,255,255,255,255,255,224,0,0,0,84,196,16,0,0,0,0,0,84,196,16,0,0,0,0,0,84,196,16,0,0,0,0,0,84,196,16,0,0,0,0,0,84,196,16,0,0,0,0,0,84,196,16,0,0,0,0,0,84,196,16,0,0,0,0,0,84,196,16,0,0,0,0,0,84,196,16,0,0,0,0,0,84,196,16,0,0,0,0,0,84,196,16,0,0},
  {175,151,0,0,0,27,180,118,175,151,0,0,0,27,180,118,175,151,0,0,0,27,180,118,175,151,0,0,0,27,180,118,175,151,0,0,0,27,180,118,175,151,0,0,0,27,180,118,175,151,0,0,0,27,180,118,174,152,0,0,0,28,181,116,159,160,7,0,0,36,189,101,111,186,33,0,0,63,209,58,40,207,137,27,44,171,173,24,2,59,184,243,235,157,37,0},
  {194,112,1,0,0,2,118,183,129,161,15,0,0,18,169,117,69,204,32,0,0,35,206,62,40,204,60,0,0,68,199,36,14,163,124,0,0,135,156,10,0,116,185,0,0,192,108,0,0,65,211,24,34,209,57,0,0,15,201,84,94,197,9,0,0,0,155,145,152,145,0,0,0,0,89,214,214,78,0,0,0,0,28,246,241,24,0,0,0,0,14,192,184,13,0,0},
  {172,31,0,139,116,0,54,150,140,62,0,165,148,0,84,118,110,93,0,163,161,0,115,88,79,124,0,164,162,0,146,56,48,154,8,155,162,0,177,26,17,186,38,126,146,16,201,2,0,202,70,96,116,47,202,0,0,202,101,65,86,92,188,0,0,179,154,34,56,154,156,0,0,148,214,6,26,216,125,0,0,116,228,0,2,248,94,0,0,86,198,0,0,220,64,0},
  {46,208,63,0,0,39,209,66,6,139,170,0,0,133,164,16,0,51,210,54,27,209,76,0,0,0,155,156,137,177,4,0,0,0,45,237,243,64,0,0,0,0,11,172,190,14,0,0,0,0,22,224,235,28,0,0,0,0,116,195,192,127,0,0,0,27,203,86,78,205,31,0,1,116,194,4,3,190,118,2,36,197,84,0,0,83,195,35,105,187,24,0,0,25,189,99},
  {49,209,57,0,0,10,144,158,7,143,165,0,0,43,209,59,0,55,211,50,0,139,159,13,0,0,157,152,34,210,71,0,0,0,45,213,188,174,3,0,0,0,10,161,253,62,0,0,0,0,0,87,202,17,0,0,0,0,0,84,196,16,0,0,0,0,0,84,196,16,0,0,0,0,0,84,196,16,0,0,0,0,0,84,196,16,0,0,0,0,0,84,196,16,0,0},
  {87,255,255,255,255,255,255,81,0,0,0,0,0,100,237,63,0,0,0,0,19,220,155,12,0,0,0,2,129,221,53,0,0,0,0,52,215,138,0,0,0,0,7,145,226,26,0,0,0,0,47,241,113,4,0,0,0,4,174,194,32,0,0,0,0,83,227,95,0,0,0,0,25,180,195,4,0,0,0,0,91,241,67,0,0,0,0,0,122,255,255,255,255,255,255,116},
  {11,134,255,254,237,183,59,3,4,45,85,86,96,154,156,19,0,0,0,1,17,101,205,43,0,0,0,0,0,25,207,75,1,32,152,226,250,255,255,106,11,122,172,107,88,97,221,109,20,182,150,32,5,25,207,110,26,211,86,0,0,38,211,110,28,218,81,0,0,97,231,110,22,196,138,23,44,132,234,110,14,141,175,102,107,122,226,110,2,54,192,238,189,68,204,110},
  {150,180,0,0,0,0,0,0,150,180,0,0,0,0,0,0,150,180,0,0,0,0,0,0,150,186,78,211,234,150,25,0,150,220,135,40,63,201,134,11,153,216,53,0,0,104,213,29,153,199,4,0,0,54,216,60,151,186,0,0,0,39,211,84,153,199,4,0,0,54,216,60,153,216,52,0,0,103,213,29,150,220,134,39,62,200,136,11,150,187,80,212,235,152,26,0},
  {0,0,45,174,236,242,186,51,0,33,178,174,106,89,107,121,0,96,236,117,27,9,45,104,0,189,218,4,0,0,0,0,7,251,136,0,0,0,0,0,18,254,120,0,0,0,0,0,18,254,120,0,0,0,0,0,7,251,136,0,0,0,0,0,0,189,218,4,0,0,0,0,0,96,236,117,27,9,45,103,0,33,179,175,107,89,106,120,0,0,47,178,240,240,184,50},
  {0,0,0,0,0,0,146,181,0,0,0,0,0,0,146,181,0,0,0,0,0,0,146,181,0,19,128,229,221,99,157,181,7,105,213,82,33,134,198,183,21,193,131,0,0,25,206,188,28,220,83,0,0,0,169,184,45,221,68,0,0,0,152,182,28,220,82,0,0,0,169,184,21,193,130,0,0,25,205,188,7,107,212,81,32,132,197,183,0,19,129,230,223,102,158,181},
  {0,10,89,205,243,214,92,7,3,64,175,140,98,131,179,51,10,124,193,72,17,60,198,108,21,191,144,2,0,0,150,178,33,225,92,0,0,0,101,224,44,245,201,170,170,170,204,244,44,245,198,170,170,170,170,169,35,224,84,0,0,0,0,0,21,192,138,2,0,0,0,0,10,124,191,75,15,19,64,92,3,63,173,140,96,95,116,105,0,9,83,197,241,226,157,39},
  {0,0,32,95,218,239,247,240,0,15,99,251,113,40,3,0,0,40,125,255,49,16,0,0,160,223,255,255,255,255,218,144,0,43,128,255,48,16,0,0,0,43,128,255,48,16,0,0,0,43,128,255,48,16,0,0,0,43,128,255,48,16,0,0,0,43,128,255,48,16,0,0,0,43,128,255,48,16,0,0,0,43,128,255,48,16,0,0,0,43,128,255,48,16,0,0},
  {0,19,129,229,221,99,157,181,7,107,212,80,32,131,197,183,21,193,130,0,0,23,204,188,28,220,82,0,0,0,167,184,45,221,68,0,0,0,152,182,28,220,82,0,0,0,167,184,21,193,129,0,0,22,204,188,7,107,211,78,31,129,197,183,0,19,130,230,222,100,164,175,0,0,0,0,0,7,188,146,2,47,121,30,27,131,230,58,0,21,131,222,242,203,84,6},
  {140,232,0,0,0,0,0,0,140,232,0,0,0,0,0,0,140,232,0,0,0,0,0,0,140,232,20,175,244,228,110,0,140,233,164,61,15,118,255,57,140,255,73,0,0,0,222,153,140,252,4,0,0,0,181,185,140,233,0,0,0,0,168,200,140,232,0,0,0,0,168,200,140,232,0,0,0,0,168,200,140,232,0,0,0,0,168,200,140,232,0,0,0,0,168,200},
  {124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,0,0,0,0,0,0,0,0,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244},
  {0,0,0,0,124,124,244,244,0,0,0,0,74,74,146,146,0,0,0,0,74,74,146,146,0,0,0,0,124,124,244,244,0,0,0,0,124,124,244,244,0,0,0,0,124,124,244,244,0,0,0,0,124,124,244,244,0,0,0,0,124,124,244,244,0,0,0,0,124,124,244,244,0,0,0,0,128,128,238,238,0,0,10,10,172,172,198,198,61,61,200,200,195,195,65,65},
  {150,180,0,0,0,0,0,0,150,180,0,0,0,0,0,0,150,180,0,0,0,0,0,0,150,180,0,0,52,198,152,14,150,180,0,52,192,150,22,0,150,181,48,189,153,26,0,0,151,220,191,159,27,0,0,0,152,246,223,103,2,0,0,0,150,194,122,211,79,1,0,0,150,180,20,141,204,61,1,0,150,180,0,26,160,197,43,1,150,180,0,0,31,179,190,25},
  {124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244,124,124,124,124,244,244,244,244},
  {179,98,221,126,32,202,183,12,180,127,105,176,81,100,168,54,183,120,32,186,113,32,139,89,189,75,3,154,128,1,97,117,188,38,0,135,96,0,75,135,183,35,0,130,87,0,71,141,180,33,0,128,83,0,68,144,179,33,0,128,82,0,68,144,179,33,0,128,82,0,68,144,179,33,0,128,82,0,68,144,179,33,0,128,82,0,68,144,179,33,0,128,82,0,68,144},
  {140,232,20,175,244,228,110,0,140,233,116,99,91,155,207,38,140,240,134,41,10,79,244,89,140,255,73,0,0,0,222,153,140,252,4,0,0,0,181,185,140,239,1,0,0,0,172,195,140,233,0,0,0,0,168,200,140,232,0,0,0,0,168,200,140,232,0,0,0,0,168,200,140,232,0,0,0,0,168,200,140,232,0,0,0,0,168,200,140,232,0,0,0,0,168,200},
  {0,15,110,218,243,199,71,4,5,77,181,134,102,157,174,37,12,139,191,61,20,95,216,88,22,201,139,0,0,13,195,159,35,226,89,0,0,0,145,209,45,224,79,0,0,0,133,219,45,224,79,0,0,0,132,219,35,226,88,0,0,0,144,209,22,201,138,0,0,12,194,160,12,140,190,60,19,94,216,89,5,78,181,133,101,156,175,38,0,15,112,219,244,200,72,5},
  {150,186,78,211,234,150,25,0,150,220,135,40,63,201,134,11,153,216,53,0,0,104,213,29,153,199,4,0,0,54,216,60,151,186,0,0,0,39,211,84,153,199,4,0,0,54,216,60,153,216,52,0,0,103,213,29,150,220,134,39,62,200,136,11,150,187,80,212,235,152,26,0,150,180,0,0,0,0,0,0,150,180,0,0,0,0,0,0,150,180,0,0,0,0,0,0},
  {0,19,128,229,221,99,157,181,7,105,213,82,33,134,198,183,21,193,131,0,0,25,206,188,28,220,83,0,0,0,169,184,45,221,68,0,0,0,152,182,28,220,82,0,0,0,169,184,21,193,130,0,0,25,205,188,7,107,212,81,32,132,197,183,0,19,129,230,223,102,158,181,0,0,0,0,0,0,146,181,0,0,0,0,0,0,146,181,0,0,0,0,0,0,146,181},
  {140,201,163,24,177,221,211,148,140,202,196,122,100,89,73,49,140,207,207,140,41,16,2,0,140,217,196,79,0,0,0,0,140,216,172,7,0,0,0,0,140,208,163,2,0,0,0,0,140,204,157,0,0,0,0,0,140,201,155,0,0,0,0,0,140,201,155,0,0,0,0,0,140,201,155,0,0,0,0,0,140,201,155,0,0,0,0,0,140,201,155,0,0,0,0,0},
  {0,29,166,231,243,202,87,0,0,142,181,100,87,101,140,15,2,217,158,23,6,33,111,15,5,254,97,0,0,0,0,0,0,215,218,87,16,0,0,0,0,98,193,195,174,133,59,0,0,26,120,169,192,190,144,25,0,0,0,10,70,172,255,75,0,0,0,0,0,2,248,130,20,119,45,13,9,70,252,87,20,144,107,91,89,136,197,43,0,75,184,236,241,199,82,0},
  {0,88,168,240,0,0,0,0,0,88,168,240,0,0,0,0,118,194,239,252,209,209,201,187,39,123,192,244,70,70,67,62,0,88,168,240,0,0,0,0,0,88,168,240,0,0,0,0,0,88,168,240,0,0,0,0,0,88,168,240,0,0,0,0,0,86,167,242,0,0,0,0,0,76,159,248,12,4,0,0,0,49,131,246,81,44,24,21,0,1,54,157,238,249,246,228},
  {164,204,0,0,0,0,192,176,164,204,0,0,0,0,192,176,164,204,0,0,0,0,192,176,164,204,0,0,0,0,192,176,164,204,0,0,0,0,192,176,164,204,0,0,0,0,193,176,159,208,0,0,0,0,201,176,150,216,0,0,0,0,218,176,117,246,11,0,0,36,252,176,58,249,101,11,30,127,220,176,19,194,170,93,95,128,200,176,0,83,219,248,194,39,192,176},
  {105,209,31,0,0,0,142,205,57,214,72,0,0,10,181,155,28,202,112,0,0,35,207,103,17,171,153,1,0,75,221,50,7,105,193,38,0,137,189,20,2,69,199,72,15,168,148,14,0,43,191,106,41,191,106,7,0,29,168,139,79,207,62,1,0,8,110,183,166,182,36,0,0,3,81,202,217,147,22,0,0,0,56,199,242,112,10,0,0,0,36,173,240,77,0,0},
  {130,96,0,146,160,0,82,144,105,120,0,171,185,0,108,118,85,141,0,186,198,2,131,96,68,158,1,190,199,6,150,77,43,180,31,167,163,39,174,52,26,178,72,147,137,76,178,35,12,174,114,124,112,116,177,19,0,165,158,101,88,160,172,4,0,137,223,65,51,224,149,0,0,115,243,40,30,239,129,0,0,91,244,24,18,235,105,0,0,64,225,15,14,213,79,0},
  {34,213,136,3,0,47,213,123,15,133,186,51,8,124,198,54,4,71,194,107,52,179,149,14,0,25,160,171,132,214,66,2,0,0,61,211,251,129,15,0,0,0,40,179,236,89,5,0,0,2,51,182,230,99,8,0,0,5,94,221,232,159,25,0,0,42,199,134,87,213,91,5,9,111,193,68,31,164,171,23,32,171,156,23,2,102,207,75,71,223,88,0,0,26,199,161},
  {100,209,33,0,0,0,145,202,29,212,99,0,0,21,204,120,15,156,162,4,0,86,218,39,3,80,199,51,1,151,171,17,0,41,185,106,39,194,99,6,0,18,138,157,111,196,46,0,0,1,79,195,206,154,24,0,0,0,44,186,249,92,3,0,0,0,11,131,202,53,0,0,0,0,22,149,144,19,0,0,0,4,79,196,86,0,0,0,21,202,233,125,15,0,0,0},
  {28,255,255,255,255,255,255,184,9,85,85,85,85,139,254,157,0,0,0,0,15,135,235,97,0,0,0,0,45,243,198,6,0,0,0,19,222,227,24,0,0,0,3,133,238,110,8,0,0,0,52,212,194,34,0,0,0,0,148,255,90,0,0,0,0,100,255,136,0,0,0,0,30,199,206,47,0,0,0,0,57,251,206,86,85,85,85,61,80,255,255,255,255,255,255,184},
  {2,53,188,241,211,90,10,0,28,206,143,26,101,212,72,3,113,207,27,0,7,165,164,16,178,171,0,0,0,117,211,25,212,142,0,0,0,91,228,36,227,130,0,0,0,80,225,51,227,130,0,0,0,81,225,51,213,142,0,0,0,91,228,36,179,171,0,0,0,117,211,25,114,207,27,0,7,165,165,16,28,208,143,26,101,213,73,3,3,54,189,242,212,91,10,0},
  {2,67,159,242,255,32,0,0,57,189,98,126,255,32,0,0,0,0,0,112,255,32,0,0,0,0,0,112,255,32,0,0,0,0,0,112,255,32,0,0,0,0,0,112,255,32,0,0,0,0,0,112,255,32,0,0,0,0,0,112,255,32,0,0,0,0,0,112,255,32,0,0,0,0,0,112,255,32,0,0,0,0,0,112,255,32,0,0,4,255,255,255,255,255,255,180},
  {30,134,211,245,220,146,19,0,192,214,71,11,53,212,217,10,123,11,0,0,0,60,255,94,0,0,0,0,0,26,255,125,0,0,0,0,0,98,255,91,0,0,0,0,20,229,226,9,0,0,0,5,189,250,64,0,0,0,1,166,254,90,0,0,0,0,143,255,107,0,0,0,0,121,255,123,0,0,0,0,97,255,140,0,0,0,0,0,212,255,255,255,255,255,255,148},
  {10,105,200,243,231,179,56,0,96,138,51,11,35,172,250,53,0,0,0,0,0,13,253,145,0,0,0,0,0,10,252,135,0,0,0,1,30,163,231,31,0,0,196,255,255,231,58,0,0,0,0,3,36,165,246,63,0,0,0,0,0,4,222,192,0,0,0,0,0,0,183,224,0,0,0,0,0,7,227,186,158,90,30,9,46,176,248,59,36,152,221,247,220,163,41,0},
  {0,0,0,0,191,217,64,0,0,0,0,69,240,213,64,0,0,0,11,190,132,210,64,0,0,0,98,194,50,210,64,0,0,29,181,92,49,210,64,0,3,98,180,30,49,210,64,0,30,184,103,3,49,210,64,0,82,190,37,0,49,210,64,0,96,255,255,255,255,255,255,109,0,0,0,0,49,210,64,0,0,0,0,0,49,210,64,0,0,0,0,0,49,210,64,0},
  {68,255,255,255,255,255,236,0,68,255,44,0,0,0,0,0,68,255,44,0,0,0,0,0,68,255,44,0,0,0,0,0,68,255,235,251,231,159,27,0,61,131,39,13,69,219,227,21,0,0,0,0,0,45,254,133,0,0,0,0,0,0,225,188,0,0,0,0,0,0,225,188,0,0,0,0,0,44,254,134,156,92,31,12,67,217,228,22,36,153,222,250,227,155,26,0},
  {0,16,114,215,234,168,41,1,11,134,192,58,16,82,98,10,56,212,61,0,0,0,0,0,142,188,3,0,0,0,0,0,191,180,156,235,231,143,24,0,220,244,163,37,69,207,147,13,222,214,47,0,0,119,224,28,205,201,8,0,0,80,225,58,167,201,8,0,0,81,225,58,95,214,47,0,0,119,222,28,22,196,162,35,67,206,138,12,2,44,176,240,228,133,21,0},
  {176,255,255,255,255,255,255,203,0,0,0,0,0,67,255,130,0,0,0,0,0,159,255,35,0,0,0,0,9,242,194,0,0,0,0,0,89,255,98,0,0,0,0,0,181,245,13,0,0,0,0,22,251,162,0,0,0,0,0,111,255,67,0,0,0,0,0,204,225,1,0,0,0,0,40,255,131,0,0,0,0,0,133,255,36,0,0,0,0,1,224,195,0,0,0,0},
  {7,94,205,239,220,129,20,0,77,230,113,20,74,211,130,10,154,199,7,0,0,143,192,21,151,198,7,0,0,144,189,20,55,216,113,19,74,204,104,7,6,94,238,255,249,140,19,0,78,222,109,22,71,206,130,11,191,172,1,0,0,118,222,26,220,141,0,0,0,89,228,43,199,172,1,0,0,118,227,29,104,231,106,21,71,208,159,15,8,99,207,238,221,134,24,0},
  {7,93,212,243,200,76,6,0,82,229,108,27,121,211,60,2,192,174,3,0,16,177,151,14,233,131,0,0,0,147,207,23,234,130,0,0,0,147,240,27,197,173,2,0,15,176,254,36,93,231,106,26,119,230,254,35,9,107,220,243,182,151,220,26,0,0,0,0,0,133,183,20,0,0,0,0,26,185,113,8,64,115,26,36,155,176,34,0,16,135,227,231,152,36,0,0},
  {72,72,133,255,255,146,92,92,72,72,133,255,255,146,92,92,72,72,133,255,255,146,92,92,72,72,133,255,255,146,92,92,72,72,133,255,255,146,92,92,72,72,133,255,255,146,92,92,72,72,133,255,255,146,92,92,72,72,133,255,255,146,92,92,72,72,133,255,255,146,92,92,72,72,133,255,255,146,92,92,72,72,133,255,255,146,92,92,72,72,133,255,255,146,92,92},
  {56,136,255,255,255,255,255,255,56,136,255,255,255,255,255,255,56,136,255,255,255,255,255,255,56,136,255,255,255,255,255,255,56,136,255,255,255,255,255,255,56,136,255,255,255,255,255,255,56,136,255,255,255,255,255,255,56,136,255,255,255,255,255,255,56,136,255,255,255,255,255,255,56,136,255,255,255,255,255,255,56,136,255,255,255,255,255,255,56,136,255,255,255,255,255,255},
  {83,255,255,255,255,255,255,83,83,255,255,255,255,255,255,83,83,255,255,255,255,255,255,83,83,255,255,255,255,255,255,83,83,255,255,255,255,255,255,83,83,255,255,255,255,255,255,83,83,255,255,255,255,255,255,83,83,255,255,255,255,255,255,83,83,255,255,255,255,255,255,83,83,255,255,255,255,255,255,83,83,255,255,255,255,255,255,83,83,255,255,255,255,255,255,83},
  {0,0,0,0,31,179,186,55,0,0,0,0,117,186,148,2,0,0,1,3,200,158,91,0,0,0,12,37,247,118,36,0,0,0,40,120,215,75,3,0,0,2,69,202,134,45,0,0,0,28,110,246,51,17,0,0,0,81,152,211,6,2,0,0,1,138,181,132,0,0,0,0,44,181,182,46,0,0,0,0,125,182,142,4,0,0,0,0,210,156,86,0,0,0,0,0},
  {32,32,106,255,255,176,136,136,32,32,106,255,255,176,136,136,32,32,106,255,255,176,136,136,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,32,32,106,255,255,176,136,136,32,32,106,255,255,176,136,136,32,32,106,255,255,176,136,136},
  {45,150,209,236,222,154,47,0,170,98,34,20,92,198,209,23,0,0,0,0,29,121,230,81,0,0,0,0,56,166,226,52,0,0,0,48,156,222,125,0,0,0,38,164,212,117,1,0,0,0,131,202,126,4,0,0,0,0,159,184,89,0,0,0,0,0,163,185,87,0,0,0,0,0,0,0,0,0,0,0,0,0,171,197,94,0,0,0,0,0,171,197,94,0,0,0},
  {148,148,148,148,255,255,255,255,148,148,148,148,255,255,255,255,148,148,148,148,255,255,255,255,148,148,148,148,255,255,255,255,148,148,148,148,255,255,255,255,143,143,143,143,251,251,251,251,130,130,130,130,237,237,237,237,115,115,115,115,223,223,223,223,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,148,148,148,148,255,255,255,255,148,148,148,148,255,255,255,255},
  {0,0,0,89,147,8,0,0,0,0,0,89,147,8,0,0,0,0,0,89,147,8,0,0,0,0,0,89,147,8,0,0,0,0,0,89,147,8,0,0,83,170,170,200,219,173,170,136,83,170,170,200,219,173,170,136,0,0,0,89,147,8,0,0,0,0,0,89,147,8,0,0,0,0,0,89,147,8,0,0,0,0,0,89,147,8,0,0,0,0,0,89,147,8,0,0},
  {0,19,110,195,204,132,31,0,9,124,126,26,16,107,143,15,64,128,26,92,80,73,122,86,130,48,84,153,138,181,62,144,149,21,148,47,42,182,40,157,153,24,161,5,3,166,34,156,152,24,162,5,3,166,39,151,149,21,148,46,40,183,76,129,133,46,84,151,134,198,137,52,69,124,24,92,79,82,57,1,10,128,120,23,18,91,68,0,0,21,118,199,204,158,45,0},
  {0,0,6,6,161,161,161,161,0,0,74,74,236,236,35,35,5,5,195,195,159,159,0,0,47,47,251,251,74,74,0,0,111,111,255,255,17,17,0,0,146,146,243,243,1,1,0,0,147,147,242,242,1,1,0,0,111,111,255,255,18,18,0,0,48,48,251,251,76,76,0,0,6,6,195,195,162,162,0,0,0,0,74,74,236,236,36,36,0,0,6,6,161,161,162,162},
  {103,103,210,210,16,16,0,0,7,7,205,205,131,131,0,0,0,0,99,99,232,232,27,27,0,0,22,22,247,247,103,103,0,0,1,1,210,210,173,173,0,0,0,0,180,180,209,209,0,0,0,0,181,181,209,209,0,0,0,0,209,209,173,173,0,0,21,21,246,246,104,104,0,0,98,98,233,233,28,28,6,6,204,204,133,133,0,0,102,102,210,210,16,16,0,0}
};

static const uint8_t GUI_FONT_5X7[36][7] = {
    {0x0E,0x11,0x11,0x1F,0x11,0x11,0x11}, /* A */
    {0x1E,0x11,0x11,0x1E,0x11,0x11,0x1E}, /* B */
    {0x0E,0x11,0x10,0x10,0x10,0x11,0x0E}, /* C */
    {0x1C,0x12,0x11,0x11,0x11,0x12,0x1C}, /* D */
    {0x1F,0x10,0x10,0x1E,0x10,0x10,0x1F}, /* E */
    {0x1F,0x10,0x10,0x1E,0x10,0x10,0x10}, /* F */
    {0x0E,0x11,0x10,0x17,0x11,0x11,0x0F}, /* G */
    {0x11,0x11,0x11,0x1F,0x11,0x11,0x11}, /* H */
    {0x0E,0x04,0x04,0x04,0x04,0x04,0x0E}, /* I */
    {0x07,0x02,0x02,0x02,0x02,0x12,0x0C}, /* J */
    {0x11,0x12,0x14,0x18,0x14,0x12,0x11}, /* K */
    {0x10,0x10,0x10,0x10,0x10,0x10,0x1F}, /* L */
    {0x11,0x1B,0x15,0x15,0x11,0x11,0x11}, /* M */
    {0x11,0x19,0x15,0x13,0x11,0x11,0x11}, /* N */
    {0x0E,0x11,0x11,0x11,0x11,0x11,0x0E}, /* O */
    {0x1E,0x11,0x11,0x1E,0x10,0x10,0x10}, /* P */
    {0x0E,0x11,0x11,0x11,0x15,0x12,0x0D}, /* Q */
    {0x1E,0x11,0x11,0x1E,0x14,0x12,0x11}, /* R */
    {0x0F,0x10,0x10,0x0E,0x01,0x01,0x1E}, /* S */
    {0x1F,0x04,0x04,0x04,0x04,0x04,0x04}, /* T */
    {0x11,0x11,0x11,0x11,0x11,0x11,0x0E}, /* U */
    {0x11,0x11,0x11,0x11,0x11,0x0A,0x04}, /* V */
    {0x11,0x11,0x11,0x15,0x15,0x1B,0x11}, /* W */
    {0x11,0x11,0x0A,0x04,0x0A,0x11,0x11}, /* X */
    {0x11,0x11,0x0A,0x04,0x04,0x04,0x04}, /* Y */
    {0x1F,0x01,0x02,0x04,0x08,0x10,0x1F}, /* Z */
    {0x0E,0x11,0x13,0x15,0x19,0x11,0x0E}, /* 0 */
    {0x04,0x0C,0x04,0x04,0x04,0x04,0x0E}, /* 1 */
    {0x0E,0x11,0x01,0x02,0x04,0x08,0x1F}, /* 2 */
    {0x1F,0x02,0x04,0x02,0x01,0x11,0x0E}, /* 3 */
    {0x02,0x06,0x0A,0x12,0x1F,0x02,0x02}, /* 4 */
    {0x1F,0x10,0x1E,0x01,0x01,0x11,0x0E}, /* 5 */
    {0x06,0x08,0x10,0x1E,0x11,0x11,0x0E}, /* 6 */
    {0x1F,0x01,0x02,0x04,0x08,0x08,0x08}, /* 7 */
    {0x0E,0x11,0x11,0x0E,0x11,0x11,0x0E}, /* 8 */
    {0x0E,0x11,0x11,0x0F,0x01,0x02,0x0C}, /* 9 */
};
static const char GUI_FONT_5X7_CHARS[36] = {
    'A','B','C','D','E','F','G','H','I','J','K','L','M','N','O','P','Q','R',
    'S','T','U','V','W','X','Y','Z','0','1','2','3','4','5','6','7','8','9'
};

static inline int32_t _gui_l1_rgb(const uint8_t *p, int32_t r, int32_t g, int32_t b) {
    int32_t dr = (int32_t)p[0] - r; if (dr < 0) dr = -dr;
    int32_t dg = (int32_t)p[1] - g; if (dg < 0) dg = -dg;
    int32_t db = (int32_t)p[2] - b; if (db < 0) db = -db;
    return dr + dg + db;
}

int32_t gui_extract_widgets_rgb(
    const uint8_t *rgb,
    int32_t H,
    int32_t W,
    int32_t bg_tol,
    int32_t region_tol,
    int32_t *out_widgets, /* 8 int32s per widget: x0, y0, x1, y1, area, avg_r, avg_g, avg_b */
    int32_t max_widgets
) {
    if (!rgb || H <= 0 || W <= 0 || !out_widgets || max_widgets <= 0) return 0;
    /* Sample border pixels into small open-addressed color frequency table */
    uint32_t bkeys[1024];
    int32_t bcnts[1024];
    uint8_t bused[1024];
    memset(bused, 0, sizeof(bused));
    int32_t best_cnt = -1;
    int32_t bg_r = rgb[0], bg_g = rgb[1], bg_b = rgb[2];
    for (int32_t pass = 0; pass < 2; ++pass) {
        int32_t step = 1;
        if (pass == 0) {
            for (int32_t c = 0; c < W; c += step) {
                int32_t rows[2] = {0, H - 1};
                for (int32_t k = 0; k < (H > 1 ? 2 : 1); ++k) {
                    const uint8_t *p = rgb + ((size_t)rows[k] * (size_t)W + (size_t)c) * 3;
                    uint32_t key = ((uint32_t)p[0] << 16) | ((uint32_t)p[1] << 8) | (uint32_t)p[2];
                    uint32_t slot = (key * 2654435761U) & 1023U;
                    for (int32_t pr = 0; pr < 1024; ++pr) {
                        if (!bused[slot]) { bused[slot] = 1; bkeys[slot] = key; bcnts[slot] = 1; break; }
                        if (bkeys[slot] == key) { bcnts[slot]++; break; }
                        slot = (slot + 1U) & 1023U;
                    }
                    if (bcnts[slot] > best_cnt) { best_cnt = bcnts[slot]; bg_r = p[0]; bg_g = p[1]; bg_b = p[2]; }
                }
            }
        } else {
            for (int32_t r = 0; r < H; r += step) {
                int32_t cols[2] = {0, W - 1};
                for (int32_t k = 0; k < (W > 1 ? 2 : 1); ++k) {
                    const uint8_t *p = rgb + ((size_t)r * (size_t)W + (size_t)cols[k]) * 3;
                    uint32_t key = ((uint32_t)p[0] << 16) | ((uint32_t)p[1] << 8) | (uint32_t)p[2];
                    uint32_t slot = (key * 2654435761U) & 1023U;
                    for (int32_t pr = 0; pr < 1024; ++pr) {
                        if (!bused[slot]) { bused[slot] = 1; bkeys[slot] = key; bcnts[slot] = 1; break; }
                        if (bkeys[slot] == key) { bcnts[slot]++; break; }
                        slot = (slot + 1U) & 1023U;
                    }
                    if (bcnts[slot] > best_cnt) { best_cnt = bcnts[slot]; bg_r = p[0]; bg_g = p[1]; bg_b = p[2]; }
                }
            }
        }
    }

    size_t N = (size_t)H * (size_t)W;
    uint8_t *vis = (uint8_t *)calloc(N, 1);
    int32_t *stk = (int32_t *)malloc(N * sizeof(int32_t));
    int32_t *raw = (int32_t *)malloc((size_t)max_widgets * 8 * sizeof(int32_t));
    if (!vis || !stk || !raw) {
        free(vis); free(stk); free(raw);
        return -1;
    }

    int32_t nw = 0;
    for (int32_t r = 0; r < H; ++r) {
        for (int32_t c = 0; c < W; ++c) {
            int32_t idx0 = r * W + c;
            if (vis[idx0]) continue;
            const uint8_t *sp = rgb + (size_t)idx0 * 3;
            if (_gui_l1_rgb(sp, bg_r, bg_g, bg_b) <= bg_tol) {
                vis[idx0] = 1;
                continue;
            }
            int32_t sr = sp[0], sg = sp[1], sb = sp[2];
            int32_t sp_top = 0;
            stk[sp_top++] = idx0;
            vis[idx0] = 1;
            int32_t x0 = c, x1 = c, y0 = r, y1 = r, area = 0;
            int64_t sum_r = 0, sum_g = 0, sum_b = 0;
            while (sp_top > 0) {
                int32_t cur = stk[--sp_top];
                int32_t cr = cur / W, cc = cur - cr * W;
                const uint8_t *cp = rgb + (size_t)cur * 3;
                area++;
                sum_r += cp[0]; sum_g += cp[1]; sum_b += cp[2];
                if (cc < x0) x0 = cc;
                if (cc > x1) x1 = cc;
                if (cr < y0) y0 = cr;
                if (cr > y1) y1 = cr;
                if (cr + 1 < H && !vis[cur + W]) {
                    const uint8_t *np = rgb + (size_t)(cur + W) * 3;
                    if (_gui_l1_rgb(np, bg_r, bg_g, bg_b) > bg_tol && _gui_l1_rgb(np, sr, sg, sb) <= region_tol) {
                        vis[cur + W] = 1; stk[sp_top++] = cur + W;
                    }
                }
                if (cr - 1 >= 0 && !vis[cur - W]) {
                    const uint8_t *np = rgb + (size_t)(cur - W) * 3;
                    if (_gui_l1_rgb(np, bg_r, bg_g, bg_b) > bg_tol && _gui_l1_rgb(np, sr, sg, sb) <= region_tol) {
                        vis[cur - W] = 1; stk[sp_top++] = cur - W;
                    }
                }
                if (cc + 1 < W && !vis[cur + 1]) {
                    const uint8_t *np = rgb + (size_t)(cur + 1) * 3;
                    if (_gui_l1_rgb(np, bg_r, bg_g, bg_b) > bg_tol && _gui_l1_rgb(np, sr, sg, sb) <= region_tol) {
                        vis[cur + 1] = 1; stk[sp_top++] = cur + 1;
                    }
                }
                if (cc - 1 >= 0 && !vis[cur - 1]) {
                    const uint8_t *np = rgb + (size_t)(cur - 1) * 3;
                    if (_gui_l1_rgb(np, bg_r, bg_g, bg_b) > bg_tol && _gui_l1_rgb(np, sr, sg, sb) <= region_tol) {
                        vis[cur - 1] = 1; stk[sp_top++] = cur - 1;
                    }
                }
            }
            if (area >= 4 && nw < max_widgets) {
                int32_t *dst = raw + nw * 8;
                dst[0] = x0; dst[1] = y0; dst[2] = x1 + 1; dst[3] = y1 + 1;
                dst[4] = area;
                dst[5] = (int32_t)(sum_r / area);
                dst[6] = (int32_t)(sum_g / area);
                dst[7] = (int32_t)(sum_b / area);
                nw++;
            }
        }
    }

    /* Filter out tiny interior ink components strictly nested inside a larger widget bbox */
    int32_t out_n = 0;
    for (int32_t i = 0; i < nw; ++i) {
        const int32_t *w = raw + i * 8;
        int nested = 0;
        for (int32_t j = 0; j < nw; ++j) {
            if (i == j) continue;
            const int32_t *o = raw + j * 8;
            if (o[4] > w[4] * 2 && o[0] <= w[0] && w[2] <= o[2] && o[1] <= w[1] && w[3] <= o[3]) {
                nested = 1;
                break;
            }
        }
        if (!nested) {
            memcpy(out_widgets + out_n * 8, w, 8 * sizeof(int32_t));
            out_n++;
        }
    }

    /* Tight text-crop fallback when all found widgets are tiny individual glyph blobs */
    int all_tiny = (out_n > 0);
    for (int32_t i = 0; i < out_n; ++i) {
        const int32_t *w = out_widgets + i * 8;
        if (!(w[4] <= 28 && (w[3] - w[1]) <= 9)) { all_tiny = 0; break; }
    }
    if ((out_n == 0 || all_tiny) && H >= 7 && W >= 10) {
        int32_t rmin = H, rmax = -1, cmin = W, cmax = -1;
        int32_t p0r = rgb[0], p0g = rgb[1], p0b = rgb[2];
        for (int32_t r = 0; r < H; ++r) {
            for (int32_t c = 0; c < W; ++c) {
                if (_gui_l1_rgb(rgb + ((size_t)r * (size_t)W + (size_t)c) * 3, p0r, p0g, p0b) > 55) {
                    if (r < rmin) rmin = r;
                    if (r > rmax) rmax = r;
                    if (c < cmin) cmin = c;
                    if (c > cmax) cmax = c;
                }
            }
        }
        if (rmax >= rmin && cmax >= cmin) {
            int32_t ry0 = (rmin > 1) ? rmin - 1 : 0;
            int32_t ry1 = (rmax + 2 < H) ? rmax + 2 : H;
            int32_t cx0 = (cmin > 2) ? cmin - 2 : 0;
            int32_t cx1 = (cmax + 3 < W) ? cmax + 3 : W;
            out_widgets[0] = cx0; out_widgets[1] = ry0; out_widgets[2] = cx1; out_widgets[3] = ry1;
            out_widgets[4] = (cx1 - cx0) * (ry1 - ry0);
            out_widgets[5] = p0r; out_widgets[6] = p0g; out_widgets[7] = p0b;
            out_n = 1;
        }
    }
    free(vis); free(stk); free(raw);
    return out_n;
}

typedef struct {
    int32_t x0, y0, x1, y1, area;
} _GuiGlyphBox;

static int _cmp_glyph_box(const void *pa, const void *pb) {
    const _GuiGlyphBox *a = (const _GuiGlyphBox *)pa;
    const _GuiGlyphBox *b = (const _GuiGlyphBox *)pb;
    if (a->x0 != b->x0) return (a->x0 < b->x0) ? -1 : 1;
    return (a->y0 < b->y0) ? -1 : (a->y0 > b->y0 ? 1 : 0);
}

static char _gui_match_glyph(
    const uint8_t *soft, int32_t bw, int32_t bh,
    int32_t x0, int32_t y0, int32_t x1, int32_t y1,
    int32_t line_top, int32_t line_span, int32_t thresh_soft
) {
    int32_t gw = x1 - x0;
    int32_t gh = y1 - y0;
    if (gw <= 0 || gh <= 0) return 0;

    /* 1. Exact crisp 5x7 pixel-font fast path for small bitmaps (height <= 8) */
    if (gh <= 8 && line_span <= 9) {
        if (gw == 1 && gh >= 5) return 'I';
        if (gw >= 2) {
            uint8_t pat[7];
            for (int32_t gr = 0; gr < 7; ++gr) {
                int32_t rr = y0 + ((gr * gh) / 7);
                if (rr >= y1) rr = y1 - 1;
                uint8_t rm = 0;
                if (gw <= 3) {
                    int32_t off_c = (5 - gw) / 2;
                    for (int32_t gc = 0; gc < gw; ++gc) {
                        if (soft[rr * bw + (x0 + gc)] >= thresh_soft) rm |= (uint8_t)(1U << (4 - (off_c + gc)));
                    }
                } else {
                    for (int32_t gc = 0; gc < 5; ++gc) {
                        int32_t cc = x0 + ((gc * gw) / 5);
                        if (cc >= x1) cc = x1 - 1;
                        if (soft[rr * bw + cc] >= thresh_soft) rm |= (uint8_t)(1U << (4 - gc));
                    }
                }
                pat[gr] = rm;
            }
            int32_t best_d = 99;
            char best_c = 0;
            for (int32_t i = 0; i < 36; ++i) {
                int32_t d = 0;
                for (int32_t r = 0; r < 7; ++r) {
                    uint8_t x = pat[r] ^ GUI_FONT_5X7[i][r];
                    while (x) { d += (x & 1); x >>= 1; }
                }
                if (d < best_d) { best_d = d; best_c = GUI_FONT_5X7_CHARS[i]; }
            }
            if (best_d <= (gw >= 4 ? 2 : 1)) return best_c;
        }
    }

    /* 2. Multi-scale 8x12 area-weighted soft-raster + proportional band matcher (8-24px+) */
    double g8x12[96];
    double max_v = 0.0;
    for (int32_t gr = 0; gr < 12; ++gr) {
        double fy0 = (double)gr * gh / 12.0;
        double fy1 = (double)(gr + 1) * gh / 12.0;
        for (int32_t gc = 0; gc < 8; ++gc) {
            double fx0 = (double)gc * gw / 8.0;
            double fx1 = (double)(gc + 1) * gw / 8.0;
            double s = 0.0, a = 0.0;
            int32_t r0 = (int32_t)fy0, r1 = (int32_t)fy1 + 1;
            int32_t c0 = (int32_t)fx0, c1 = (int32_t)fx1 + 1;
            if (r1 > gh) r1 = gh;
            if (c1 > gw) c1 = gw;
            for (int32_t r = r0; r < r1; ++r) {
                double wy = ((r + 1.0 < fy1 ? r + 1.0 : fy1) - ((double)r > fy0 ? (double)r : fy0));
                if (wy <= 0.0) continue;
                for (int32_t c = c0; c < c1; ++c) {
                    double wx = ((c + 1.0 < fx1 ? c + 1.0 : fx1) - ((double)c > fx0 ? (double)c : fx0));
                    if (wx <= 0.0) continue;
                    s += wx * wy * (double)soft[(y0 + r) * bw + (x0 + c)];
                    a += wx * wy;
                }
            }
            double val = (a > 0.0) ? (s / a) : 0.0;
            g8x12[gr * 8 + gc] = val;
            if (val > max_v) max_v = val;
        }
    }
    if (max_v <= 1.0) return 0;
    double norm_g = 0.0;
    for (int32_t k = 0; k < 96; ++k) {
        g8x12[k] = (g8x12[k] * 255.0) / max_v;
        norm_g += g8x12[k] * g8x12[k];
    }

    int32_t top_q8 = ((y0 - line_top) * 256) / line_span;
    int32_t bot_q8 = ((y1 - line_top) * 256) / line_span;
    int32_t asp_q8 = (gw * 256) / gh;

    double best_sc = -1e9;
    char best_ch = 0;
    for (int32_t i = 0; i < GUI_ATLAS_N; ++i) {
        const uint8_t *tpl = GUI_ATLAS_8X12[i];
        double l1 = 0.0, dot = 0.0, norm_t = 0.0;
        for (int32_t k = 0; k < 96; ++k) {
            double tv = (double)tpl[k];
            double gv = g8x12[k];
            double d = gv - tv; if (d < 0.0) d = -d;
            l1 += d;
            dot += gv * tv;
            norm_t += tv * tv;
        }
        double sim_l1 = 1.0 - (l1 / (96.0 * 255.0));
        double denom = norm_g * norm_t;
        double cos_sim = (denom > 0.0) ? (dot * dot / denom) : 0.0; /* cosine^2 in [0,1], zero sqrt/-lm! */
        double dt = (double)(top_q8 - GUI_ATLAS_META[i][0]) / 256.0; if (dt < 0.0) dt = -dt;
        double db = (double)(bot_q8 - GUI_ATLAS_META[i][1]) / 256.0; if (db < 0.0) db = -db;
        double da = (double)(asp_q8 - GUI_ATLAS_META[i][2]) / 256.0; if (da < 0.0) da = -da;
        double sc = 0.55 * sim_l1 + 0.35 * cos_sim - 0.45 * (dt + db) - 0.16 * (da > 1.0 ? 1.0 : da);
        if (sc > best_sc) {
            best_sc = sc;
            best_ch = GUI_ATLAS_CHARS[i];
        }
    }
    return (best_sc >= 0.36) ? best_ch : 0;
}

int32_t gui_ocr_widget_rgb(
    const uint8_t *rgb,
    int32_t H,
    int32_t W,
    int32_t bx0,
    int32_t by0,
    int32_t bx1,
    int32_t by1,
    int32_t bg_r,
    int32_t bg_g,
    int32_t bg_b,
    char *out_text,
    int32_t out_cap
) {
    if (!rgb || !out_text || out_cap <= 1) return 0;
    out_text[0] = 0;
    if (bx0 < 0) bx0 = 0; if (by0 < 0) by0 = 0;
    if (bx1 > W) bx1 = W; if (by1 > H) by1 = H;
    int32_t bw = bx1 - bx0, bh = by1 - by0;
    if (bw < 2 || bh < 4) return 0;

    size_t N = (size_t)bw * (size_t)bh;
    int32_t *dists = (int32_t *)malloc(N * sizeof(int32_t));
    uint8_t *soft = (uint8_t *)calloc(N, 1);
    uint8_t *bin = (uint8_t *)calloc(N, 1);
    uint8_t *vis = (uint8_t *)calloc(N, 1);
    int32_t *stk = (int32_t *)malloc(N * sizeof(int32_t));
    if (!dists || !soft || !bin || !vis || !stk) {
        free(dists); free(soft); free(bin); free(vis); free(stk);
        return 0;
    }

    int32_t max_ink = 0;
    for (int32_t r = 0; r < bh; ++r) {
        for (int32_t c = 0; c < bw; ++c) {
            int32_t d = _gui_l1_rgb(rgb + ((size_t)(by0 + r) * (size_t)W + (size_t)(bx0 + c)) * 3, bg_r, bg_g, bg_b);
            dists[r * bw + c] = d;
            if (d > max_ink) max_ink = d;
        }
    }
    if (max_ink < 40) {
        free(dists); free(soft); free(bin); free(vis); free(stk);
        return 0;
    }
    int32_t thresh = (max_ink * 40) / 100;
    if (thresh < 48) thresh = 48;
    if (thresh > 135) thresh = 135;
    int32_t soft_floor = thresh / 2;
    for (size_t i = 0; i < N; ++i) {
        int32_t d = dists[i];
        if (d >= soft_floor) {
            int32_t sv = (d * 255) / max_ink;
            soft[i] = (uint8_t)(sv > 255 ? 255 : sv);
        }
        if (d >= thresh) bin[i] = 1;
    }
    int32_t thresh_soft = (thresh * 255) / max_ink;
    if (thresh_soft < 64) thresh_soft = 64;

    /* Horizontal projection: split into text lines */
    int32_t out_len = 0;
    int32_t r = 0;
    while (r < bh) {
        int has = 0;
        for (int32_t c = 0; c < bw; ++c) { if (bin[r * bw + c]) { has = 1; break; } }
        if (!has) { r++; continue; }
        int32_t ly0 = r;
        while (r < bh) {
            int rh = 0;
            for (int32_t c = 0; c < bw; ++c) { if (bin[r * bw + c]) { rh = 1; break; } }
            if (!rh) break;
            r++;
        }
        int32_t ly1 = r;
        int32_t line_h = ly1 - ly0;
        if (line_h < 4) continue;

        /* 8-connected components inside [ly0..ly1, 0..bw) */
        _GuiGlyphBox boxes[256];
        int32_t nb = 0;
        for (int32_t lr = ly0; lr < ly1; ++lr) {
            for (int32_t lc = 0; lc < bw; ++lc) {
                int32_t idx0 = lr * bw + lc;
                if (!bin[idx0] || vis[idx0]) continue;
                int32_t top = 0;
                stk[top++] = idx0;
                vis[idx0] = 1;
                int32_t gx0 = lc, gx1 = lc, gy0 = lr, gy1 = lr, garea = 0;
                while (top > 0) {
                    int32_t cur = stk[--top];
                    int32_t cr = cur / bw, cc = cur - cr * bw;
                    garea++;
                    if (cc < gx0) gx0 = cc; if (cc > gx1) gx1 = cc;
                    if (cr < gy0) gy0 = cr; if (cr > gy1) gy1 = cr;
                    for (int32_t dr = -1; dr <= 1; ++dr) {
                        int32_t nr = cr + dr;
                        if (nr < ly0 || nr >= ly1) continue;
                        for (int32_t dc = -1; dc <= 1; ++dc) {
                            if (dr == 0 && dc == 0) continue;
                            int32_t nc = cc + dc;
                            if (nc < 0 || nc >= bw) continue;
                            int32_t ni = nr * bw + nc;
                            if (bin[ni] && !vis[ni]) { vis[ni] = 1; stk[top++] = ni; }
                        }
                    }
                }
                int32_t gw = gx1 - gx0 + 1, gh = gy1 - gy0 + 1;
                if (garea < 2) continue;
                if (gw > (bw * 85) / 100 && gh > (bh * 85) / 100 && garea < (gw * gh) / 3) continue;
                if (nb < 256) {
                    boxes[nb++] = (_GuiGlyphBox){gx0, gy0, gx1 + 1, gy1 + 1, garea};
                }
            }
        }
        if (nb == 0) continue;

        /* Merge small diacritic dots (i, j, !, ?, :, ;) into aligned vertical stem */
        for (int32_t i = 0; i < nb; ++i) {
            int32_t ih = boxes[i].y1 - boxes[i].y0;
            int32_t iw = boxes[i].x1 - boxes[i].x0;
            if (ih > (line_h / 3 > 3 ? line_h / 3 : 3) || iw > (line_h / 2 > 4 ? line_h / 2 : 4)) continue;
            int32_t icx = (boxes[i].x0 + boxes[i].x1) / 2;
            int32_t best_j = -1, best_dx = 9999;
            for (int32_t j = 0; j < nb; ++j) {
                if (i == j || boxes[j].area <= 0) continue;
                int32_t jw = boxes[j].x1 - boxes[j].x0;
                int32_t jh = boxes[j].y1 - boxes[j].y0;
                if (jh <= ih) continue;
                int32_t jcx = (boxes[j].x0 + boxes[j].x1) / 2;
                int32_t dx = icx - jcx; if (dx < 0) dx = -dx;
                int32_t tol_x = (jw / 2 + 2 > 3) ? (jw / 2 + 2) : 3;
                if (dx <= tol_x && dx < best_dx) { best_dx = dx; best_j = j; }
            }
            if (best_j >= 0) {
                if (boxes[i].x0 < boxes[best_j].x0) boxes[best_j].x0 = boxes[i].x0;
                if (boxes[i].y0 < boxes[best_j].y0) boxes[best_j].y0 = boxes[i].y0;
                if (boxes[i].x1 > boxes[best_j].x1) boxes[best_j].x1 = boxes[i].x1;
                if (boxes[i].y1 > boxes[best_j].y1) boxes[best_j].y1 = boxes[i].y1;
                boxes[best_j].area += boxes[i].area;
                boxes[i].area = 0;
            }
        }
        int32_t nb2 = 0;
        for (int32_t i = 0; i < nb; ++i) {
            if (boxes[i].area > 0) boxes[nb2++] = boxes[i];
        }
        nb = nb2;
        if (nb == 0) continue;

        /* Split touching wide components at minimum vertical ink valley */
        for (int32_t i = 0; i < nb && nb < 250; ++i) {
            int32_t gw = boxes[i].x1 - boxes[i].x0;
            int32_t gh = boxes[i].y1 - boxes[i].y0;
            if (gw >= 8 && gw * 100 > line_h * 112 && gh >= 5) {
                int32_t s_lo = boxes[i].x0 + (gw / 4 > 2 ? gw / 4 : 2);
                int32_t s_hi = boxes[i].x1 - (gw / 4 > 2 ? gw / 4 : 2);
                int32_t min_col = 1 << 30, max_col = 0, split_x = -1;
                for (int32_t cc = s_lo; cc < s_hi; ++cc) {
                    int32_t csum = 0;
                    for (int32_t rr = boxes[i].y0; rr < boxes[i].y1; ++rr) csum += soft[rr * bw + cc];
                    if (csum > max_col) max_col = csum;
                    if (csum < min_col) { min_col = csum; split_x = cc; }
                }
                if (split_x > boxes[i].x0 + 1 && split_x + 1 < boxes[i].x1 && ((gw * 100 > line_h * 132 && min_col * 100 <= max_col * 26) || min_col * 100 <= max_col * 12)) {
                    boxes[nb++] = (_GuiGlyphBox){split_x + 1, boxes[i].y0, boxes[i].x1, boxes[i].y1, boxes[i].area / 2};
                    boxes[i].x1 = split_x;
                    boxes[i].area /= 2;
                }
            }
        }
        qsort(boxes, (size_t)nb, sizeof(_GuiGlyphBox), _cmp_glyph_box);

        int32_t line_top = boxes[0].y0, line_bot = boxes[0].y1;
        for (int32_t i = 1; i < nb; ++i) {
            if (boxes[i].y0 < line_top) line_top = boxes[i].y0;
            if (boxes[i].y1 > line_bot) line_bot = boxes[i].y1;
        }
        int32_t line_span = line_bot - line_top;
        if (line_span < 4) line_span = 4;

        if (out_len > 0 && out_len < out_cap - 1) out_text[out_len++] = ' ';
        int32_t prev_x1 = -1;
        int32_t space_gap = (line_span <= 8) ? 5 : ((line_span * 42) / 100 > 4 ? (line_span * 42) / 100 : 4);
        for (int32_t i = 0; i < nb; ++i) {
            if ((boxes[i].y1 - boxes[i].y0) < 2 || (line_span <= 8 && (boxes[i].y1 - boxes[i].y0) < 4)) continue;
            char ch = _gui_match_glyph(soft, bw, bh, boxes[i].x0, boxes[i].y0, boxes[i].x1, boxes[i].y1,
                                       line_top, line_span, thresh_soft);
            if (!ch) continue;
            if (prev_x1 >= 0 && (boxes[i].x0 - prev_x1) >= space_gap && out_len < out_cap - 1) {
                out_text[out_len++] = ' ';
            }
            if (out_len < out_cap - 1) {
                out_text[out_len++] = ch;
                prev_x1 = boxes[i].x1;
            }
        }
    }
    while (out_len > 0 && out_text[out_len - 1] == ' ') out_len--;
    out_text[out_len] = 0;
    free(dists); free(soft); free(bin); free(vis); free(stk);
    return out_len;
}

/* =========================================================================
 * Pure C99 ARC-AGI-2 Grid Relational Primitives & Island Batch Scorer
 * ========================================================================= */
int32_t arc_grid_score_pair_u8(
    const uint8_t *pred, const uint8_t *tgt,
    int32_t ph, int32_t pw, int32_t th, int32_t tw, uint8_t bg_t,
    int32_t *out_hamming, int32_t *out_fg_collapse, int32_t *out_col_hist_diff
) {
    if (!pred || !tgt || ph <= 0 || pw <= 0 || th <= 0 || tw <= 0) return -1;
    int32_t max_h = ph > th ? ph : th;
    int32_t max_w = pw > tw ? pw : tw;
    int32_t hamming = 0;
    int32_t cp[16] = {0}, ct[16] = {0};
    int32_t fg_p = 0, fg_t = 0;
    for (int32_t r = 0; r < ph; ++r) {
        for (int32_t c = 0; c < pw; ++c) {
            uint8_t v = pred[r * pw + c];
            if (v < 16) cp[v]++;
            if (v != bg_t) fg_p++;
        }
    }
    for (int32_t r = 0; r < th; ++r) {
        for (int32_t c = 0; c < tw; ++c) {
            uint8_t v = tgt[r * tw + c];
            if (v < 16) ct[v]++;
            if (v != bg_t) fg_t++;
        }
    }
    for (int32_t r = 0; r < max_h; ++r) {
        for (int32_t c = 0; c < max_w; ++c) {
            int32_t pv = (r < ph && c < pw) ? (int32_t)pred[r * pw + c] : -1;
            int32_t tv = (r < th && c < tw) ? (int32_t)tgt[r * tw + c] : -2;
            if (pv != tv) hamming++;
        }
    }
    int32_t hist_diff = 0;
    for (int32_t k = 0; k < 16; ++k) {
        int32_t d = cp[k] - ct[k];
        hist_diff += (d < 0) ? -d : d;
    }
    int32_t fg_col = 0;
    if (fg_t > 0 && fg_p == 0) {
        fg_col = 1000;
    } else {
        int32_t fd = fg_p - fg_t;
        fg_col = ((fd < 0) ? -fd : fd) * 2;
    }
    if (out_hamming) *out_hamming = hamming;
    if (out_fg_collapse) *out_fg_collapse = fg_col;
    if (out_col_hist_diff) *out_col_hist_diff = hist_diff;
    return 0;
}

int32_t arc_grid_raycast_hv_u8(
    const uint8_t *in_g, uint8_t *out_g, int32_t h, int32_t w, uint8_t bg
) {
    if (!in_g || !out_g || h <= 0 || w <= 0) return -1;
    int32_t n = h * w;
    for (int32_t i = 0; i < n; ++i) out_g[i] = in_g[i];
    /* Connect aligned same-color foreground cells horizontally & vertically */
    for (int32_t r = 0; r < h; ++r) {
        for (uint8_t col = 0; col < 10; ++col) {
            if (col == bg) continue;
            int32_t first = -1, last = -1;
            for (int32_t c = 0; c < w; ++c) {
                if (in_g[r * w + c] == col) {
                    if (first < 0) first = c;
                    last = c;
                }
            }
            if (first >= 0 && last > first) {
                for (int32_t c = first; c <= last; ++c) {
                    if (out_g[r * w + c] == bg) out_g[r * w + c] = col;
                }
            }
        }
    }
    for (int32_t c = 0; c < w; ++c) {
        for (uint8_t col = 0; col < 10; ++col) {
            if (col == bg) continue;
            int32_t first = -1, last = -1;
            for (int32_t r = 0; r < h; ++r) {
                if (in_g[r * w + c] == col) {
                    if (first < 0) first = r;
                    last = r;
                }
            }
            if (first >= 0 && last > first) {
                for (int32_t r = first; r <= last; ++r) {
                    if (out_g[r * w + c] == bg) out_g[r * w + c] = col;
                }
            }
        }
    }
    return 0;
}

int32_t arc_grid_flood_fill_enclosed_u8(
    const uint8_t *in_g, uint8_t *out_g, int32_t h, int32_t w, uint8_t bg
) {
    if (!in_g || !out_g || h <= 0 || w <= 0 || h > 128 || w > 128) return -1;
    int32_t n = h * w;
    uint8_t *open_bg = (uint8_t *)calloc((size_t)n, 1);
    int32_t *q = (int32_t *)malloc((size_t)n * sizeof(int32_t));
    if (!open_bg || !q) { free(open_bg); free(q); return -1; }
    int32_t qh = 0, qt = 0;
    for (int32_t r = 0; r < h; ++r) {
        for (int32_t c = 0; c < w; ++c) {
            out_g[r * w + c] = in_g[r * w + c];
            if ((r == 0 || r == h - 1 || c == 0 || c == w - 1) && in_g[r * w + c] == bg) {
                int32_t idx = r * w + c;
                open_bg[idx] = 1;
                q[qt++] = idx;
            }
        }
    }
    while (qh < qt) {
        int32_t cur = q[qh++];
        int32_t r = cur / w, c = cur - r * w;
        const int32_t dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
        for (int32_t k = 0; k < 4; ++k) {
            int32_t nr = r + dr[k], nc = c + dc[k];
            if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                int32_t ni = nr * w + nc;
                if (!open_bg[ni] && in_g[ni] == bg) {
                    open_bg[ni] = 1;
                    q[qt++] = ni;
                }
            }
        }
    }
    for (int32_t pass = 0; pass < 4; ++pass) {
        int32_t chg = 0;
        for (int32_t r = 0; r < h; ++r) {
            for (int32_t c = 0; c < w; ++c) {
                int32_t idx = r * w + c;
                if (out_g[idx] == bg && !open_bg[idx]) {
                    const int32_t dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
                    for (int32_t k = 0; k < 4; ++k) {
                        int32_t nr = r + dr[k], nc = c + dc[k];
                        if (nr >= 0 && nr < h && nc >= 0 && nc < w && out_g[nr * w + nc] != bg) {
                            out_g[idx] = out_g[nr * w + nc];
                            chg = 1;
                            break;
                        }
                    }
                }
            }
        }
        if (!chg) break;
    }
    free(open_bg); free(q);
    return 0;
}

int32_t arc_grid_tile_2x2_u8(const uint8_t *in_g, uint8_t *out_g, int32_t h, int32_t w) {
    if (!in_g || !out_g || h <= 0 || w <= 0) return -1;
    int32_t oh = h * 2, ow = w * 2;
    for (int32_t r = 0; r < oh; ++r) {
        int32_t sr = r % h;
        for (int32_t c = 0; c < ow; ++c) {
            out_g[r * ow + c] = in_g[sr * w + (c % w)];
        }
    }
    return 0;
}

int32_t arc_grid_connect_diag_hv_u8(const uint8_t *in_g, uint8_t *out_g, int32_t h, int32_t w, uint8_t bg) {
    if (!in_g || !out_g || h <= 0 || w <= 0) return -1;
    for (int32_t i = 0; i < h * w; ++i) out_g[i] = in_g[i];
    const int32_t dirs[4][2] = {{0, 1}, {1, 0}, {1, 1}, {1, -1}};
    for (int32_t r = 0; r < h; ++r) {
        for (int32_t c = 0; c < w; ++c) {
            uint8_t col = in_g[r * w + c];
            if (col == bg) continue;
            for (int32_t d = 0; d < 4; ++d) {
                int32_t dr = dirs[d][0], dc = dirs[d][1];
                int32_t nr = r + dr, nc = c + dc;
                while (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                    uint8_t v = in_g[nr * w + nc];
                    if (v == col) {
                        for (int32_t cr = r + dr, cc = c + dc; cr != nr || cc != nc; cr += dr, cc += dc) {
                            if (out_g[cr * w + cc] == bg) out_g[cr * w + cc] = col;
                        }
                        break;
                    }
                    if (v != bg) break;
                    nr += dr; nc += dc;
                }
            }
        }
    }
    return 0;
}

int32_t arc_grid_gravity_down_u8(const uint8_t *in_g, uint8_t *out_g, int32_t h, int32_t w, uint8_t bg) {
    if (!in_g || !out_g || h <= 0 || w <= 0) return -1;
    for (int32_t i = 0; i < h * w; ++i) out_g[i] = bg;
    for (int32_t c = 0; c < w; ++c) {
        int32_t dst = h - 1;
        for (int32_t r = h - 1; r >= 0; --r) {
            uint8_t v = in_g[r * w + c];
            if (v != bg) out_g[(dst--) * w + c] = v;
        }
    }
    return 0;
}

int32_t arc_grid_mirror_complete_u8(const uint8_t *in_g, uint8_t *out_g, int32_t h, int32_t w, uint8_t bg) {
    if (!in_g || !out_g || h <= 0 || w <= 0) return -1;
    for (int32_t r = 0; r < h; ++r) {
        for (int32_t c = 0; c < w; ++c) {
            uint8_t v = in_g[r * w + c];
            if (v == bg) {
                uint8_t mh = in_g[r * w + (w - 1 - c)];
                uint8_t mv = in_g[(h - 1 - r) * w + c];
                uint8_t mb = in_g[(h - 1 - r) * w + (w - 1 - c)];
                v = (mh != bg) ? mh : ((mv != bg) ? mv : mb);
            }
            out_g[r * w + c] = v;
        }
    }
    return 0;
}



