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

/* 4. 10k-bit Hyperdimensional Computing (XOR bind + popcount Hamming top-k) */
static inline int32_t popcnt64(uint64_t x) {
#if defined(__GNUC__) || defined(__clang__)
    return (int32_t)__builtin_popcountll(x);
#else
    int32_t c = 0;
    while (x) { x &= (x - 1); c++; }
    return c;
#endif
}

void hdc_bind_words(const uint64_t *a, const uint64_t *b, int32_t n_words, uint64_t *out) {
    if (!a || !b || !out || n_words <= 0) return;
    for (int32_t i = 0; i < n_words; ++i) out[i] = a[i] ^ b[i];
}

int32_t hdc_batch_topk(
    const uint64_t *query,
    const uint64_t *corpus,
    int32_t n_items,
    int32_t n_words,
    int32_t k,
    int32_t *out_idx,
    int32_t *out_dist
) {
    if (!query || !corpus || !out_idx || !out_dist || n_items <= 0 || n_words <= 0 || k <= 0) return 0;
    if (k > n_items) k = n_items;
    for (int32_t j = 0; j < k; ++j) {
        out_idx[j] = -1;
        out_dist[j] = 0x7fffffff;
    }
    for (int32_t i = 0; i < n_items; ++i) {
        const uint64_t *row = corpus + (size_t)i * (size_t)n_words;
        int32_t d = 0;
        for (int32_t w = 0; w < n_words; ++w) {
            d += popcnt64(query[w] ^ row[w]);
        }
        if (d < out_dist[k - 1]) {
            int32_t pos = k - 1;
            while (pos > 0 && d < out_dist[pos - 1]) {
                out_dist[pos] = out_dist[pos - 1];
                out_idx[pos] = out_idx[pos - 1];
                pos--;
            }
            out_dist[pos] = d;
            out_idx[pos] = i;
        }
    }
    return k;
}

/* 5. Flat C11 Union-Find + E-Graph Congruence Closure */
static inline int32_t uf_find_raw(int32_t *parent, int32_t x) {
    while (parent[x] != x) {
        parent[x] = parent[parent[x]];
        x = parent[x];
    }
    return x;
}

static inline int32_t uf_union_raw(int32_t *parent, int32_t a, int32_t b) {
    int32_t ra = uf_find_raw(parent, a);
    int32_t rb = uf_find_raw(parent, b);
    if (ra == rb) return 0;
    if (ra < rb) parent[rb] = ra;
    else parent[ra] = rb;
    return 1;
}

int32_t egraph_uf_batch_union(int32_t *parent, int32_t n_nodes, const int32_t *pairs_ab, int32_t n_pairs) {
    if (!parent || !pairs_ab || n_nodes <= 0 || n_pairs <= 0) return 0;
    int32_t merges = 0;
    for (int32_t i = 0; i < n_pairs; ++i) {
        int32_t a = pairs_ab[2 * i];
        int32_t b = pairs_ab[2 * i + 1];
        if (a >= 0 && a < n_nodes && b >= 0 && b < n_nodes) {
            merges += uf_union_raw(parent, a, b);
        }
    }
    for (int32_t i = 0; i < n_nodes; ++i) parent[i] = uf_find_raw(parent, i);
    return merges;
}

int32_t egraph_congruence_closure(
    int32_t *parent,
    const int32_t *op,
    const int32_t *arg0,
    const int32_t *arg1,
    int32_t n_enodes
) {
    if (!parent || !op || !arg0 || !arg1 || n_enodes <= 1) return 0;
    /* Open-addressing hash table mapping (op, canon(arg0), canon(arg1)) -> rep_enode */
    int32_t cap = 16;
    while (cap < n_enodes * 2) cap <<= 1;
    uint32_t mask = (uint32_t)(cap - 1);
    uint64_t *keys = (uint64_t *)malloc((size_t)cap * sizeof(uint64_t));
    int32_t *vals = (int32_t *)malloc((size_t)cap * sizeof(int32_t));
    if (!keys || !vals) {
        free(keys);
        free(vals);
        return -1;
    }
    int32_t total_merges = 0;
    for (int32_t pass = 0; pass < 64; ++pass) {
        for (int32_t j = 0; j < cap; ++j) vals[j] = -1;
        int32_t pass_merges = 0;
        for (int32_t i = 0; i < n_enodes; ++i) {
            int32_t c0 = (arg0[i] >= 0 && arg0[i] < n_enodes) ? uf_find_raw(parent, arg0[i]) : arg0[i];
            int32_t c1 = (arg1[i] >= 0 && arg1[i] < n_enodes) ? uf_find_raw(parent, arg1[i]) : arg1[i];
            uint64_t k = mix64((uint64_t)(uint32_t)op[i]) ^
                         mix64(((uint64_t)(uint32_t)c0 << 32) | (uint64_t)(uint32_t)c1);
            if (k == 0) k = 1;
            uint32_t slot = (uint32_t)k & mask;
            while (vals[slot] != -1) {
                int32_t prev = vals[slot];
                if (keys[slot] == k) {
                    int32_t p0 = (arg0[prev] >= 0 && arg0[prev] < n_enodes) ? uf_find_raw(parent, arg0[prev]) : arg0[prev];
                    int32_t p1 = (arg1[prev] >= 0 && arg1[prev] < n_enodes) ? uf_find_raw(parent, arg1[prev]) : arg1[prev];
                    if (op[prev] == op[i] && p0 == c0 && p1 == c1) {
                        pass_merges += uf_union_raw(parent, prev, i);
                        break;
                    }
                }
                slot = (slot + 1) & mask;
            }
            if (vals[slot] == -1) {
                keys[slot] = k;
                vals[slot] = i;
            }
        }
        total_merges += pass_merges;
        if (pass_merges == 0) break;
    }
    for (int32_t i = 0; i < n_enodes; ++i) parent[i] = uf_find_raw(parent, i);
    free(keys);
    free(vals);
    return total_merges;
}

/* 6. Fast ObsEquiv 64-bit hash deduplication */
int32_t obsequiv_dedup_hashes(const uint64_t *hashes, int32_t n, int32_t *out_keep_idx) {
    if (!hashes || !out_keep_idx || n <= 0) return 0;
    int32_t cap = 16;
    while (cap < n * 2) cap <<= 1;
    uint32_t mask = (uint32_t)(cap - 1);
    uint64_t *table = (uint64_t *)calloc((size_t)cap, sizeof(uint64_t));
    uint8_t *used = (uint8_t *)calloc((size_t)cap, sizeof(uint8_t));
    if (!table || !used) {
        free(table);
        free(used);
        return -1;
    }
    int32_t kept = 0;
    for (int32_t i = 0; i < n; ++i) {
        uint64_t h = hashes[i];
        uint32_t slot = (uint32_t)mix64(h) & mask;
        int dup = 0;
        while (used[slot]) {
            if (table[slot] == h) {
                dup = 1;
                break;
            }
            slot = (slot + 1) & mask;
        }
        if (!dup) {
            used[slot] = 1;
            table[slot] = h;
            out_keep_idx[kept++] = i;
        }
    }
    free(table);
    free(used);
    return kept;
}

/* 7. OSWorld 2.1 Zero-Model Visual Patch SAD Top-K (luminance / glyph matching) */
int32_t osworld_patch_sad_topk(
    const uint8_t *img_gray,
    int32_t w,
    int32_t h,
    const uint8_t *tmpl,
    int32_t tw,
    int32_t th,
    int32_t stride,
    int32_t k,
    int32_t *out_xy,
    int32_t *out_sad
) {
    if (!img_gray || !tmpl || !out_xy || !out_sad) return 0;
    if (w <= 0 || h <= 0 || tw <= 0 || th <= 0 || tw > w || th > h || k <= 0) return 0;
    if (stride < 1) stride = 1;
    for (int32_t j = 0; j < k; ++j) {
        out_xy[2 * j] = -1;
        out_xy[2 * j + 1] = -1;
        out_sad[j] = 0x7fffffff;
    }
    int32_t found = 0;
    for (int32_t y = 0; y <= h - th; y += stride) {
        for (int32_t x = 0; x <= w - tw; x += stride) {
            int32_t sad = 0;
            int32_t worst = out_sad[k - 1];
            for (int32_t py = 0; py < th; ++py) {
                const uint8_t *irow = img_gray + (size_t)(y + py) * (size_t)w + (size_t)x;
                const uint8_t *trow = tmpl + (size_t)py * (size_t)tw;
                for (int32_t px = 0; px < tw; ++px) {
                    int32_t diff = (int32_t)irow[px] - (int32_t)trow[px];
                    sad += diff < 0 ? -diff : diff;
                }
                if (sad >= worst) break;
            }
            if (sad < out_sad[k - 1]) {
                int32_t pos = k - 1;
                while (pos > 0 && sad < out_sad[pos - 1]) {
                    out_sad[pos] = out_sad[pos - 1];
                    out_xy[2 * pos] = out_xy[2 * (pos - 1)];
                    out_xy[2 * pos + 1] = out_xy[2 * (pos - 1) + 1];
                    pos--;
                }
                out_sad[pos] = sad;
                out_xy[2 * pos] = x;
                out_xy[2 * pos + 1] = y;
                if (found < k) found++;
            }
        }
    }
    return found;
}

/* 8. Contrast-Normalized Anti-Aliased Patch Matching Top-K (works on arbitrary fg/bg contrast) */
int32_t osworld_patch_norm_topk(
    const uint8_t *img_gray,
    int32_t w,
    int32_t h,
    const uint8_t *tmpl,
    int32_t tw,
    int32_t th,
    int32_t stride,
    int32_t k,
    int32_t *out_xy,
    int32_t *out_sad
) {
    if (!img_gray || !tmpl || !out_xy || !out_sad) return 0;
    if (w <= 0 || h <= 0 || tw <= 0 || th <= 0 || tw > w || th > h || k <= 0) return 0;
    if (stride < 1) stride = 1;
    for (int32_t j = 0; j < k; ++j) {
        out_xy[2 * j] = -1;
        out_xy[2 * j + 1] = -1;
        out_sad[j] = 0x7fffffff;
    }
    int32_t found = 0;
    for (int32_t y = 0; y <= h - th; y += stride) {
        for (int32_t x = 0; x <= w - tw; x += stride) {
            uint8_t pmin = 255, pmax = 0;
            for (int32_t py = 0; py < th; ++py) {
                const uint8_t *irow = img_gray + (size_t)(y + py) * (size_t)w + (size_t)x;
                for (int32_t px = 0; px < tw; ++px) {
                    uint8_t v = irow[px];
                    if (v < pmin) pmin = v;
                    if (v > pmax) pmax = v;
                }
            }
            int32_t span = (int32_t)pmax - (int32_t)pmin;
            if (span < 20) continue; /* flat background / solid fill */
            int32_t sad = 0;
            int32_t worst = out_sad[k - 1];
            for (int32_t py = 0; py < th; ++py) {
                const uint8_t *irow = img_gray + (size_t)(y + py) * (size_t)w + (size_t)x;
                const uint8_t *trow = tmpl + (size_t)py * (size_t)tw;
                for (int32_t px = 0; px < tw; ++px) {
                    int32_t norm_v = ((int32_t)irow[px] - (int32_t)pmin) * 255 / span;
                    int32_t diff = norm_v - (int32_t)trow[px];
                    sad += diff < 0 ? -diff : diff;
                }
                if (sad >= worst) break;
            }
            if (sad < out_sad[k - 1]) {
                int32_t pos = k - 1;
                while (pos > 0 && sad < out_sad[pos - 1]) {
                    out_sad[pos] = out_sad[pos - 1];
                    out_xy[2 * pos] = out_xy[2 * (pos - 1)];
                    out_xy[2 * pos + 1] = out_xy[2 * (pos - 1) + 1];
                    pos--;
                }
                out_sad[pos] = sad;
                out_xy[2 * pos] = x;
                out_xy[2 * pos + 1] = y;
                if (found < k) found++;
            }
        }
    }
    return found;
}

/* 9. Sobel Edge-Magnitude Patch Matching Top-K (theme-invariant GUI icon grounder) */
int32_t osworld_patch_edge_topk(
    const uint8_t *img_gray,
    int32_t w,
    int32_t h,
    const uint8_t *tmpl_edge,
    int32_t tw,
    int32_t th,
    int32_t stride,
    int32_t k,
    int32_t *out_xy,
    int32_t *out_sad
) {
    if (!img_gray || !tmpl_edge || !out_xy || !out_sad) return 0;
    if (w < 3 || h < 3 || tw <= 0 || th <= 0 || tw > w || th > h || k <= 0) return 0;
    if (stride < 1) stride = 1;
    uint8_t *edge_map = (uint8_t *)calloc((size_t)w * (size_t)h, 1);
    if (!edge_map) return 0;
    for (int32_t y = 1; y < h - 1; ++y) {
        const uint8_t *r0 = img_gray + (size_t)(y - 1) * (size_t)w;
        const uint8_t *r1 = img_gray + (size_t)y * (size_t)w;
        const uint8_t *r2 = img_gray + (size_t)(y + 1) * (size_t)w;
        uint8_t *eo = edge_map + (size_t)y * (size_t)w;
        for (int32_t x = 1; x < w - 1; ++x) {
            int32_t gx = -(int32_t)r0[x - 1] + (int32_t)r0[x + 1]
                         - 2 * (int32_t)r1[x - 1] + 2 * (int32_t)r1[x + 1]
                         - (int32_t)r2[x - 1] + (int32_t)r2[x + 1];
            int32_t gy = -(int32_t)r0[x - 1] - 2 * (int32_t)r0[x] - (int32_t)r0[x + 1]
                         + (int32_t)r2[x - 1] + 2 * (int32_t)r2[x] + (int32_t)r2[x + 1];
            int32_t mag = (gx < 0 ? -gx : gx) + (gy < 0 ? -gy : gy);
            mag /= 4;
            if (mag > 255) mag = 255;
            eo[x] = (uint8_t)mag;
        }
    }
    for (int32_t j = 0; j < k; ++j) {
        out_xy[2 * j] = -1;
        out_xy[2 * j + 1] = -1;
        out_sad[j] = 0x7fffffff;
    }
    int32_t found = 0;
    for (int32_t y = 0; y <= h - th; y += stride) {
        for (int32_t x = 0; x <= w - tw; x += stride) {
            int32_t e_sum = 0;
            for (int32_t py = 0; py < th; ++py) {
                const uint8_t *erow = edge_map + (size_t)(y + py) * (size_t)w + (size_t)x;
                for (int32_t px = 0; px < tw; ++px) e_sum += erow[px];
            }
            if (e_sum < 120) continue;
            int32_t sad = 0;
            int32_t worst = out_sad[k - 1];
            for (int32_t py = 0; py < th; ++py) {
                const uint8_t *erow = edge_map + (size_t)(y + py) * (size_t)w + (size_t)x;
                const uint8_t *trow = tmpl_edge + (size_t)py * (size_t)tw;
                for (int32_t px = 0; px < tw; ++px) {
                    int32_t d = (int32_t)erow[px] - (int32_t)trow[px];
                    sad += d < 0 ? -d : d;
                }
                if (sad >= worst) break;
            }
            if (sad < out_sad[k - 1]) {
                int32_t pos = k - 1;
                while (pos > 0 && sad < out_sad[pos - 1]) {
                    out_sad[pos] = out_sad[pos - 1];
                    out_xy[2 * pos] = out_xy[2 * (pos - 1)];
                    out_xy[2 * pos + 1] = out_xy[2 * (pos - 1) + 1];
                    pos--;
                }
                out_sad[pos] = sad;
                out_xy[2 * pos] = x;
                out_xy[2 * pos + 1] = y;
                if (found < k) found++;
            }
        }
    }
    free(edge_map);
    return found;
}

/* 10. C11 Fast Python Lexical-Canonical Hash + Batch AST/Subtree Deduplication */
uint64_t canon_py_tokens_hash64(const char *src, int32_t len) {
    if (!src || len <= 0) return 0ULL;
    uint64_t h = 0xcbf29ce484222325ULL;
    int prev_alnum = 0;
    int32_t i = 0;
    while (i < len) {
        unsigned char c = (unsigned char)src[i];
        /* Skip whitespace */
        if (c == ' ' || c == '\t' || c == '\r' || c == '\n' || c == '\v' || c == '\f') {
            i++;
            continue;
        }
        /* Skip # line comment */
        if (c == '#') {
            while (i < len && src[i] != '\n') i++;
            continue;
        }
        /* Handle string literals (normalize ' vs " when simple single-line) */
        if (c == '\'' || c == '"') {
            unsigned char q = c;
            int is_triple = (i + 2 < len && (unsigned char)src[i + 1] == q && (unsigned char)src[i + 2] == q);
            if (is_triple) {
                if (prev_alnum) {
                    h = (h ^ (uint64_t)' ') * 0x100000001b3ULL;
                }
                for (int k = 0; k < 3; ++k) {
                    h = (h ^ (uint64_t)q) * 0x100000001b3ULL;
                    i++;
                }
                while (i < len) {
                    unsigned char sc = (unsigned char)src[i];
                    h = (h ^ (uint64_t)sc) * 0x100000001b3ULL;
                    if (sc == '\\' && i + 1 < len) {
                        i++;
                        h = (h ^ (uint64_t)(unsigned char)src[i]) * 0x100000001b3ULL;
                        i++;
                        continue;
                    }
                    if (sc == q && i + 2 < len && (unsigned char)src[i + 1] == q && (unsigned char)src[i + 2] == q) {
                        h = (h ^ (uint64_t)q) * 0x100000001b3ULL;
                        h = (h ^ (uint64_t)q) * 0x100000001b3ULL;
                        i += 3;
                        break;
                    }
                    i++;
                }
                prev_alnum = 0;
                continue;
            } else {
                if (prev_alnum) {
                    h = (h ^ (uint64_t)' ') * 0x100000001b3ULL;
                }
                h = (h ^ (uint64_t)'"') * 0x100000001b3ULL;
                i++;
                while (i < len) {
                    unsigned char sc = (unsigned char)src[i];
                    if (sc == '\n') break;
                    if (sc == '\\' && i + 1 < len) {
                        h = (h ^ (uint64_t)'\\') * 0x100000001b3ULL;
                        h = (h ^ (uint64_t)(unsigned char)src[i + 1]) * 0x100000001b3ULL;
                        i += 2;
                        continue;
                    }
                    if (sc == q) {
                        i++;
                        break;
                    }
                    h = (h ^ (uint64_t)sc) * 0x100000001b3ULL;
                    i++;
                }
                h = (h ^ (uint64_t)'"') * 0x100000001b3ULL;
                prev_alnum = 0;
                continue;
            }
        }
        /* Strip trailing comma before ), ], } */
        if (c == ',') {
            int32_t j = i + 1;
            while (j < len) {
                unsigned char nc = (unsigned char)src[j];
                if (nc == ' ' || nc == '\t' || nc == '\r' || nc == '\n') { j++; continue; }
                if (nc == '#') { while (j < len && src[j] != '\n') j++; continue; }
                break;
            }
            if (j < len && (src[j] == ')' || src[j] == ']' || src[j] == '}')) {
                i++;
                continue;
            }
        }
        int cur_alnum = ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_');
        if (cur_alnum && prev_alnum) {
            /* Check if we skipped whitespace between i-1 and i */
            if (i > 0) {
                unsigned char pc = (unsigned char)src[i - 1];
                int p_alnum = ((pc >= 'a' && pc <= 'z') || (pc >= 'A' && pc <= 'Z') || (pc >= '0' && pc <= '9') || pc == '_');
                if (!p_alnum) {
                    h = (h ^ (uint64_t)' ') * 0x100000001b3ULL;
                }
            }
        }
        h = (h ^ (uint64_t)c) * 0x100000001b3ULL;
        prev_alnum = cur_alnum;
        i++;
    }
    return mix64(h);
}

int32_t batch_canon_py_dedup(
    const char *concat_buf,
    const int32_t *offsets,
    const int32_t *lens,
    int32_t n_items,
    uint64_t *out_hashes,
    int32_t *out_keep_idx
) {
    if (!concat_buf || !offsets || !lens || !out_hashes || !out_keep_idx || n_items <= 0) return 0;
    for (int32_t i = 0; i < n_items; ++i) {
        out_hashes[i] = canon_py_tokens_hash64(concat_buf + offsets[i], lens[i]);
    }
    return obsequiv_dedup_hashes(out_hashes, n_items, out_keep_idx);
}

int32_t batch_ast_subtree_canon_dedup(
    const uint64_t *subtree_hashes,
    const int32_t *spans,
    int32_t n_items,
    int32_t *out_keep_idx
) {
    if (!subtree_hashes || !out_keep_idx || n_items <= 0) return 0;
    uint64_t *combined = (uint64_t *)malloc((size_t)n_items * sizeof(uint64_t));
    if (!combined) return 0;
    for (int32_t i = 0; i < n_items; ++i) {
        uint64_t h = subtree_hashes[i];
        if (spans) {
            uint64_t lo = (uint64_t)(uint32_t)spans[2 * i];
            uint64_t hi = (uint64_t)(uint32_t)spans[2 * i + 1];
            h ^= mix64((lo << 32) | hi);
        }
        combined[i] = mix64(h);
    }
    int32_t kept = obsequiv_dedup_hashes(combined, n_items, out_keep_idx);
    free(combined);
    return kept;
}


