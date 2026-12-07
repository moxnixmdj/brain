/*
 * _fast_core.c — Minimal zero-dependency C11 acceleration kernel for
 * UnifiedZeroWeightCoreV1 (compiled lazily via gcc -O3 -shared -fPIC).
 *
 * Provides:
 *   1. batch_cvec_hash64: bit-parallel 64-bit SplitMix/FNV-1a hashing of
 *      observational-equivalence characteristic vectors (ObsEGraph / COGS).
 *   2. segment_rgb_cc: perceptually quantized 4-connected-component flood-fill
 *      on flat uint8 RGB frames returning int32 labels + object stats.
 *   3. frame_motion_delta: exact / thresholded pixel diff between consecutive
 *      RGB frames returning changed-pixel count and tight bounding box.
 */

#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>

static inline uint64_t mix64(uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

void batch_cvec_hash64(
    const int64_t *values,
    int32_t n_rows,
    int32_t row_len,
    uint64_t *out_hashes
) {
    if (!values || !out_hashes || n_rows <= 0 || row_len <= 0) return;
    for (int32_t r = 0; r < n_rows; ++r) {
        const int64_t *row = values + (size_t)r * (size_t)row_len;
        uint64_t h = 0xcbf29ce484222325ULL ^ (uint64_t)row_len;
        for (int32_t c = 0; c < row_len; ++c) {
            h ^= mix64((uint64_t)row[c] + (uint64_t)c * 0x9e3779b97f4a7c15ULL);
            h *= 0x100000001b3ULL;
        }
        out_hashes[r] = h;
    }
}

/*
 * Quantize flat RGB (H*W*3 bytes) by quant_step (>=1), identify background
 * color (passed in or most frequent quantized bin), run 4-connected BFS, and
 * write int32 labels (-1 = background, 0..K-1 = object id).
 *
 * out_stats has stride 10 per object (up to max_objs):
 *   [0]=area, [1]=min_r, [2]=min_c, [3]=max_r, [4]=max_c,
 *   [5]=sum_r, [6]=sum_c, [7]=perimeter, [8]=rep_r, [9]=rep_c
 * Returns total number of foreground components (capped at max_objs for stats).
 */
int32_t segment_rgb_cc(
    const uint8_t *rgb,
    int32_t H,
    int32_t W,
    int32_t quant_step,
    int32_t bg_r,
    int32_t bg_g,
    int32_t bg_b,
    int32_t *labels,
    int32_t *out_stats,
    int32_t max_objs
) {
    if (!rgb || !labels || H <= 0 || W <= 0) return 0;
    if (quant_step < 1) quant_step = 1;
    const int32_t N = H * W;

    uint32_t *qkeys = (uint32_t *)malloc((size_t)N * sizeof(uint32_t));
    int32_t *queue = (int32_t *)malloc((size_t)N * sizeof(int32_t));
    if (!qkeys || !queue) {
        free(qkeys);
        free(queue);
        return -1;
    }

    for (int32_t i = 0; i < N; ++i) {
        uint32_t qr = (uint32_t)(rgb[3 * i] / quant_step);
        uint32_t qg = (uint32_t)(rgb[3 * i + 1] / quant_step);
        uint32_t qb = (uint32_t)(rgb[3 * i + 2] / quant_step);
        qkeys[i] = (qr << 16) | (qg << 8) | qb;
        labels[i] = -2; /* unvisited */
    }

    uint32_t bg_key =
        (((uint32_t)(bg_r / quant_step)) << 16) |
        (((uint32_t)(bg_g / quant_step)) << 8) |
        ((uint32_t)(bg_b / quant_step));

    for (int32_t i = 0; i < N; ++i) {
        if (qkeys[i] == bg_key) labels[i] = -1;
    }

    static const int32_t DR[4] = {-1, 1, 0, 0};
    static const int32_t DC[4] = {0, 0, -1, 1};
    int32_t n_objs = 0;

    for (int32_t i = 0; i < N; ++i) {
        if (labels[i] != -2) continue;
        uint32_t target = qkeys[i];
        int32_t obj_id = n_objs++;
        int32_t head = 0, tail = 0;
        queue[tail++] = i;
        labels[i] = obj_id;

        int32_t r0 = i / W, c0 = i % W;
        int32_t area = 0, min_r = r0, max_r = r0, min_c = c0, max_c = c0;
        int32_t sum_r = 0, sum_c = 0, perim = 0;

        while (head < tail) {
            int32_t cur = queue[head++];
            int32_t cr = cur / W, cc = cur % W;
            area++;
            if (cr < min_r) min_r = cr;
            if (cr > max_r) max_r = cr;
            if (cc < min_c) min_c = cc;
            if (cc > max_c) max_c = cc;
            sum_r += cr;
            sum_c += cc;

            for (int d = 0; d < 4; ++d) {
                int32_t nr = cr + DR[d];
                int32_t nc = cc + DC[d];
                if (nr < 0 || nr >= H || nc < 0 || nc >= W) {
                    perim++;
                    continue;
                }
                int32_t ni = nr * W + nc;
                if (qkeys[ni] != target) {
                    perim++;
                } else if (labels[ni] == -2) {
                    labels[ni] = obj_id;
                    queue[tail++] = ni;
                }
            }
        }

        if (out_stats && obj_id < max_objs) {
            int32_t *st = out_stats + (size_t)obj_id * 10;
            st[0] = area;
            st[1] = min_r;
            st[2] = min_c;
            st[3] = max_r;
            st[4] = max_c;
            st[5] = sum_r;
            st[6] = sum_c;
            st[7] = perim;
            st[8] = r0;
            st[9] = c0;
        }
    }

    free(qkeys);
    free(queue);
    return n_objs;
}

int32_t frame_motion_delta(
    const uint8_t *before_rgb,
    const uint8_t *after_rgb,
    int32_t H,
    int32_t W,
    int32_t tol,
    uint8_t *out_mask,
    int32_t *out_bbox
) {
    if (!before_rgb || !after_rgb || H <= 0 || W <= 0) return 0;
    int32_t count = 0;
    int32_t min_r = H, min_c = W, max_r = -1, max_c = -1;
    for (int32_t r = 0; r < H; ++r) {
        for (int32_t c = 0; c < W; ++c) {
            int32_t idx = r * W + c;
            int32_t dr = (int32_t)before_rgb[3 * idx] - (int32_t)after_rgb[3 * idx];
            int32_t dg = (int32_t)before_rgb[3 * idx + 1] - (int32_t)after_rgb[3 * idx + 1];
            int32_t db = (int32_t)before_rgb[3 * idx + 2] - (int32_t)after_rgb[3 * idx + 2];
            if (dr < 0) dr = -dr;
            if (dg < 0) dg = -dg;
            if (db < 0) db = -db;
            uint8_t chg = (dr > tol || dg > tol || db > tol) ? 1 : 0;
            if (out_mask) out_mask[idx] = chg;
            if (chg) {
                count++;
                if (r < min_r) min_r = r;
                if (r > max_r) max_r = r;
                if (c < min_c) min_c = c;
                if (c > max_c) max_c = c;
            }
        }
    }
    if (out_bbox) {
        if (count > 0) {
            out_bbox[0] = min_r;
            out_bbox[1] = min_c;
            out_bbox[2] = max_r;
            out_bbox[3] = max_c;
        } else {
            out_bbox[0] = out_bbox[1] = out_bbox[2] = out_bbox[3] = -1;
        }
    }
    return count;
}
