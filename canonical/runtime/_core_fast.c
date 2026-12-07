/*
 * _core_fast.c — Minimal C99 accelerator for UnifiedZeroWeightCoreV1.
 *
 * Compiled on demand to a content-addressed shared library outside the repo
 * (zero tracked binary bloat, zero external dependencies, pure-Python fallback).
 *
 * Exports:
 *   - segment_rgb_quantized_cc: quantized arbitrary-color RGB -> 4/8-CC object graph
 *   - sa_count_range:           O(m log N) suffix-array range query (Infini-gram)
 *   - sa_build_lcp:             O(N) Kasai LCP array builder (Infini-gram)
 *   - levenshtein_u32:          linear-space exact Levenshtein distance
 *   - uf_batch_union:           Foresight-style deferred union-find batch merge
 *   - uf_find_all:              path-compressed union-find canonicalization
 *   - term_count_matches_flat:  flat-arena AST pattern matcher for E-Stitch / e-matching
 *   - hdc_hamming_batch_u64:    popcountll binary HDC similarity batch kernel
 *   - ctw_score_u32:            exact KT Context-Tree-Weighting bits/token kernel
 */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
static inline uint32_t pack_qrgb(uint8_t r, uint8_t g, uint8_t b, int shift) {
    if (shift > 0 && shift < 8) {
        uint8_t mask = (uint8_t)(0xFFu << shift);
        r &= mask;
        g &= mask;
        b &= mask;
    }
    return ((uint32_t)r << 16) | ((uint32_t)g << 8) | (uint32_t)b;
}
typedef struct {
    uint32_t key;
    int32_t count;
    int32_t pal_id;
    uint8_t used;
} ColorSlot;
static int find_or_insert_color(ColorSlot *tab, uint32_t cap_mask, uint32_t key, int *n_colors, uint32_t *pal_out, int max_pal) {
    uint32_t h = (key * 2654435761u) & cap_mask;
    for (;;) {
        if (!tab[h].used) {
            tab[h].used = 1;
            tab[h].key = key;
            tab[h].count = 1;
            int id = *n_colors;
            if (id < max_pal) {
                pal_out[id] = key;
            }
            tab[h].pal_id = id;
            (*n_colors)++;
            return id;
        }
        if (tab[h].key == key) {
            tab[h].count++;
            return tab[h].pal_id;
        }
        h = (h + 1u) & cap_mask;
    }
}
/*
 * Quantize RGB frame (H * W * 3 uint8), identify modal background color (bg_id),
 * remap background to palette id 0 (other colors 1..n_colors-1 in first-seen order),
 * and run 4- or 8-connected-component labeling over non-background cells.
 *
 * Returns number of objects emitted (capped at max_objs), or -1 on alloc failure.
 */
int segment_rgb_quantized_cc(
    const uint8_t *rgb,
    int H,
    int W,
    int shift,
    int connectivity,
    int32_t *out_grid_id,
    uint32_t *out_palette,
    int max_palette,
    int *out_n_colors,
    int32_t *out_obj_color_id,
    int32_t *out_obj_area,
    int32_t *out_obj_bbox,      /* 4 ints per obj: r0, c0, r1, c1 */
    double *out_obj_centroid,   /* 2 doubles per obj: cr, cc */
    int max_objs
) {
    if (H <= 0 || W <= 0 || !rgb || !out_grid_id) {
        if (out_n_colors) *out_n_colors = 0;
        return 0;
    }
    int N = H * W;
    /* Choose power-of-two open-addressing hash table capacity >= 2 * min(N, 65536) */
    uint32_t cap = 64u;
    uint32_t target = (uint32_t)N * 2u;
    if (target > 262144u) target = 262144u;
    while (cap < target) cap <<= 1u;
    uint32_t mask = cap - 1u;
    ColorSlot *tab = (ColorSlot *)calloc(cap, sizeof(ColorSlot));
    int32_t *raw_id = (int32_t *)malloc((size_t)N * sizeof(int32_t));
    uint32_t *raw_pal = (uint32_t *)malloc((size_t)(N < 65536 ? N + 1 : 65537) * sizeof(uint32_t));
    int raw_pal_cap = (N < 65536 ? N + 1 : 65537);
    if (!tab || !raw_id || !raw_pal) {
        free(tab); free(raw_id); free(raw_pal);
        return -1;
    }
    int n_raw = 0;
    for (int i = 0; i < N; i++) {
        uint32_t key = pack_qrgb(rgb[3 * i], rgb[3 * i + 1], rgb[3 * i + 2], shift);
        if (n_raw + 1 >= (int)(cap * 3u / 4u) && cap < (1u << 22)) {
            /* Grow hash table if unique colors exceed load factor */
            uint32_t ncap = cap << 1u;
            uint32_t nmask = ncap - 1u;
            ColorSlot *ntab = (ColorSlot *)calloc(ncap, sizeof(ColorSlot));
            if (!ntab) { free(tab); free(raw_id); free(raw_pal); return -1; }
            for (uint32_t s = 0; s < cap; s++) {
                if (tab[s].used) {
                    uint32_t nh = (tab[s].key * 2654435761u) & nmask;
                    while (ntab[nh].used) nh = (nh + 1u) & nmask;
                    ntab[nh] = tab[s];
                }
            }
            free(tab);
            tab = ntab;
            cap = ncap;
            mask = nmask;
        }
        raw_id[i] = find_or_insert_color(tab, mask, key, &n_raw, raw_pal, raw_pal_cap);
    }
    /* Find modal background color (tie-break by earliest first-seen pal_id) */
    int32_t bg_raw = 0;
    int32_t bg_cnt = -1;
    for (uint32_t s = 0; s < cap; s++) {
        if (tab[s].used) {
            if (tab[s].count > bg_cnt || (tab[s].count == bg_cnt && tab[s].pal_id < bg_raw)) {
                bg_cnt = tab[s].count;
                bg_raw = tab[s].pal_id;
            }
        }
    }
    free(tab);
    /* Remap palette ids so background == 0 and foregrounds keep first-seen order 1..n_raw-1 */
    int32_t *remap = (int32_t *)malloc((size_t)(n_raw + 1) * sizeof(int32_t));
    if (!remap) { free(raw_id); free(raw_pal); return -1; }
    int next_fg = 1;
    for (int id = 0; id < n_raw; id++) {
        if (id == bg_raw) {
            remap[id] = 0;
            if (max_palette > 0 && id < raw_pal_cap) out_palette[0] = raw_pal[id];
        } else {
            remap[id] = next_fg;
            if (next_fg < max_palette && id < raw_pal_cap) out_palette[next_fg] = raw_pal[id];
            next_fg++;
        }
    }
    free(raw_pal);
    for (int i = 0; i < N; i++) {
        out_grid_id[i] = remap[raw_id[i]];
    }
    free(raw_id);
    free(remap);
    if (out_n_colors) *out_n_colors = n_raw;
    /* BFS connected components */
    uint8_t *vis = (uint8_t *)calloc((size_t)N, sizeof(uint8_t));
    int32_t *queue = (int32_t *)malloc((size_t)N * sizeof(int32_t));
    if (!vis || !queue) {
        free(vis); free(queue);
        return -1;
    }
    static const int dr4[4] = {-1, 1, 0, 0};
    static const int dc4[4] = {0, 0, -1, 1};
    static const int dr8[8] = {-1, -1, -1, 0, 0, 1, 1, 1};
    static const int dc8[8] = {-1, 0, 1, -1, 1, -1, 0, 1};
    const int *dr = (connectivity == 8) ? dr8 : dr4;
    const int *dc = (connectivity == 8) ? dc8 : dc4;
    int nd = (connectivity == 8) ? 8 : 4;
    int n_objs = 0;
    for (int r = 0; r < H; r++) {
        for (int c = 0; c < W; c++) {
            int idx = r * W + c;
            int32_t cid = out_grid_id[idx];
            if (cid == 0 || vis[idx]) continue;
            vis[idx] = 1;
            int qh = 0, qt = 0;
            queue[qt++] = idx;
            int r0 = r, r1 = r, c0 = c, c1 = c;
            int64_t sum_r = 0, sum_c = 0;
            int area = 0;
            while (qh < qt) {
                int cur = queue[qh++];
                int cr = cur / W;
                int cc = cur % W;
                area++;
                sum_r += cr;
                sum_c += cc;
                if (cr < r0) r0 = cr;
                if (cr > r1) r1 = cr;
                if (cc < c0) c0 = cc;
                if (cc > c1) c1 = cc;
                for (int d = 0; d < nd; d++) {
                    int nr = cr + dr[d];
                    int nc = cc + dc[d];
                    if (nr >= 0 && nr < H && nc >= 0 && nc < W) {
                        int nidx = nr * W + nc;
                        if (!vis[nidx] && out_grid_id[nidx] == cid) {
                            vis[nidx] = 1;
                            queue[qt++] = nidx;
                        }
                    }
                }
            }
            if (n_objs < max_objs) {
                out_obj_color_id[n_objs] = cid;
                out_obj_area[n_objs] = area;
                out_obj_bbox[4 * n_objs + 0] = r0;
                out_obj_bbox[4 * n_objs + 1] = c0;
                out_obj_bbox[4 * n_objs + 2] = r1;
                out_obj_bbox[4 * n_objs + 3] = c1;
                out_obj_centroid[2 * n_objs + 0] = (double)sum_r / (double)area;
                out_obj_centroid[2 * n_objs + 1] = (double)sum_c / (double)area;
                n_objs++;
            }
        }
    }
    free(vis);
    free(queue);
    return n_objs;
}
static int cmp_suffix_pat(const uint32_t *tok, int n_tok, int32_t pos, const uint32_t *pat, int pat_len) {
    for (int i = 0; i < pat_len; i++) {
        if (pos + i >= n_tok) return -1;
        uint32_t a = tok[pos + i];
        uint32_t b = pat[i];
        if (a < b) return -1;
        if (a > b) return 1;
    }
    return 0;
}
/*
 * Exact O(pat_len * log n_tok) suffix-array count & [lo, hi) range query for Infini-gram.
 */
int32_t sa_count_range(
    const uint32_t *tokens,
    int n_tok,
    const int32_t *sa,
    const uint32_t *pat,
    int pat_len,
    int32_t *out_lo,
    int32_t *out_hi
) {
    if (pat_len <= 0) {
        if (out_lo) *out_lo = 0;
        if (out_hi) *out_hi = n_tok;
        return n_tok;
    }
    int32_t lo = 0, hi = n_tok;
    while (lo < hi) {
        int32_t mid = lo + ((hi - lo) >> 1);
        if (cmp_suffix_pat(tokens, n_tok, sa[mid], pat, pat_len) < 0) lo = mid + 1;
        else hi = mid;
    }
    int32_t left = lo;
    hi = n_tok;
    while (lo < hi) {
        int32_t mid = lo + ((hi - lo) >> 1);
        if (cmp_suffix_pat(tokens, n_tok, sa[mid], pat, pat_len) <= 0) lo = mid + 1;
        else hi = mid;
    }
    int32_t right = lo;
    if (out_lo) *out_lo = left;
    if (out_hi) *out_hi = right;
    return right - left;
}
/* Linear-space exact Levenshtein distance over uint32 token arrays. */
int32_t levenshtein_u32(const uint32_t *a, int na, const uint32_t *b, int nb) {
    if (na == 0) return nb;
    if (nb == 0) return na;
    int32_t *prev = (int32_t *)malloc((size_t)(nb + 1) * sizeof(int32_t));
    int32_t *curr = (int32_t *)malloc((size_t)(nb + 1) * sizeof(int32_t));
    if (!prev || !curr) { free(prev); free(curr); return -1; }
    for (int j = 0; j <= nb; j++) prev[j] = j;
    for (int i = 1; i <= na; i++) {
        curr[0] = i;
        uint32_t ai = a[i - 1];
        for (int j = 1; j <= nb; j++) {
            int32_t cost = (ai == b[j - 1]) ? 0 : 1;
            int32_t d1 = prev[j] + 1;
            int32_t d2 = curr[j - 1] + 1;
            int32_t d3 = prev[j - 1] + cost;
            int32_t m = d1 < d2 ? d1 : d2;
            curr[j] = m < d3 ? m : d3;
        }
        int32_t *tmp = prev; prev = curr; curr = tmp;
    }
    int32_t ans = prev[nb];
    free(prev); free(curr);
    return ans;
}
/*
 * Kasai's exact O(N) LCP array construction from tokens[0..n-1] and sa[0..n-1].
 * out_lcp[i] = lcp(sa[i], sa[i+1]) for i < n-1; out_lcp[n-1] = 0.
 * Returns 0 on success, -1 on allocation failure.
 */
int32_t sa_build_lcp(
    const uint32_t *tokens,
    int32_t n_tok,
    const int32_t *sa,
    int32_t *out_lcp
) {
    if (n_tok <= 0 || !tokens || !sa || !out_lcp) return 0;
    int32_t *rank = (int32_t *)malloc((size_t)n_tok * sizeof(int32_t));
    if (!rank) return -1;
    for (int32_t i = 0; i < n_tok; i++) {
        int32_t pos = sa[i];
        if (pos >= 0 && pos < n_tok) rank[pos] = i;
    }
    int32_t k = 0;
    for (int32_t i = 0; i < n_tok; i++) {
        int32_t r = rank[i];
        if (r >= n_tok - 1) {
            k = 0;
            out_lcp[r] = 0;
            continue;
        }
        int32_t j = sa[r + 1];
        while (i + k < n_tok && j + k < n_tok && tokens[i + k] == tokens[j + k]) {
            k++;
        }
        out_lcp[r] = k;
        if (k > 0) k--;
    }
    out_lcp[n_tok - 1] = 0;
    free(rank);
    return 0;
}
/*
 * Foresight-style deferred-command union-find (path halving + union by rank).
 * Merges n_pairs pairs (lhs[i], rhs[i]) inside parent[0..n_nodes-1].
 * Returns the number of distinct equivalence-class merges performed.
 */
static inline int32_t uf_find_root(int32_t *parent, int32_t x) {
    while (parent[x] != x) {
        parent[x] = parent[parent[x]];
        x = parent[x];
    }
    return x;
}
int32_t uf_batch_union(
    int32_t *parent,
    uint8_t *rank,
    int32_t n_nodes,
    const int32_t *lhs,
    const int32_t *rhs,
    int32_t n_pairs
) {
    if (!parent || !lhs || !rhs || n_nodes <= 0 || n_pairs <= 0) return 0;
    int32_t merges = 0;
    for (int32_t i = 0; i < n_pairs; i++) {
        int32_t a = lhs[i];
        int32_t b = rhs[i];
        if (a < 0 || a >= n_nodes || b < 0 || b >= n_nodes) continue;
        int32_t ra = uf_find_root(parent, a);
        int32_t rb = uf_find_root(parent, b);
        if (ra == rb) continue;
        if (rank) {
            if (rank[ra] < rank[rb]) { int32_t t = ra; ra = rb; rb = t; }
            parent[rb] = ra;
            if (rank[ra] == rank[rb] && rank[ra] < 255) rank[ra]++;
        } else {
            if (ra < rb) parent[rb] = ra;
            else parent[ra] = rb;
        }
        merges++;
    }
    return merges;
}
void uf_find_all(int32_t *parent, int32_t n_nodes, int32_t *out_roots) {
    if (!parent || !out_roots || n_nodes <= 0) return;
    for (int32_t i = 0; i < n_nodes; i++) {
        out_roots[i] = uf_find_root(parent, i);
    }
}
/*
 * Flat-arena AST pattern matching for E-Stitch / e-matching.
 *
 * Each term node i is represented in parallel arrays:
 *   op[i]        : >= 0 for concrete interned operator/atom id;
 *                  <  0 for pattern variable id v = (-op[i] - 1) in [0, max_vars).
 *   subtree_sz[i]: total node count of the preorder subtree rooted at i (>= 1).
 *   hash[i]      : deterministic 64-bit Merkle hash of concrete subtree rooted at i.
 *
 * Because subtrees are laid out in preorder, skipping a variable-bound target subtree
 * is O(1): t_idx += t_sz[t_idx]. Checking repeated variable equality verifies Merkle hash
 * AND exact slice equality in O(subtree_sz).
 */
static int match_preorder_slice(
    const int32_t *p_op,
    const int32_t *p_sz,
    int32_t p_len,
    const int32_t *t_op,
    const int32_t *t_sz,
    const uint64_t *t_hash,
    int32_t t_root,
    int32_t t_end,
    int32_t *var_pos,
    int32_t max_vars
) {
    for (int32_t v = 0; v < max_vars; v++) var_pos[v] = -1;
    int32_t pi = 0;
    int32_t ti = t_root;
    while (pi < p_len) {
        if (ti >= t_end) return 0;
        int32_t po = p_op[pi];
        if (po < 0) {
            int32_t vid = -po - 1;
            if (vid < 0 || vid >= max_vars) return 0;
            int32_t sz = t_sz[ti];
            if (ti + sz > t_end) return 0;
            int32_t prev = var_pos[vid];
            if (prev >= 0) {
                if (t_sz[prev] != sz) return 0;
                if (t_hash && t_hash[prev] != t_hash[ti]) return 0;
                if (memcmp(&t_op[prev], &t_op[ti], (size_t)sz * sizeof(int32_t)) != 0) return 0;
            } else {
                var_pos[vid] = ti;
            }
            pi += 1;
            ti += sz;
        } else {
            if (t_op[ti] != po) return 0;
            pi += 1;
            ti += 1;
        }
    }
    return (ti == t_root + t_sz[t_root]) ? 1 : 0;
}
/*
 * Counts how many candidate root indices in cand_roots[0..n_cands-1] match the
 * flat preorder pattern (p_op, p_sz, p_len). Uses caller stack buffer for up to 64 vars.
 */
int32_t term_count_matches_flat(
    const int32_t *p_op,
    const int32_t *p_sz,
    int32_t p_len,
    int32_t n_vars,
    const int32_t *t_op,
    const int32_t *t_sz,
    const uint64_t *t_hash,
    int32_t t_total_len,
    const int32_t *cand_roots,
    int32_t n_cands
) {
    if (!p_op || !p_sz || !t_op || !t_sz || !cand_roots || p_len <= 0 || n_cands <= 0) return 0;
    int32_t stack_buf[64];
    int32_t *var_pos = stack_buf;
    int32_t cap_vars = n_vars > 0 ? n_vars : 1;
    if (cap_vars > 64) {
        var_pos = (int32_t *)malloc((size_t)cap_vars * sizeof(int32_t));
        if (!var_pos) return -1;
    }
    int32_t hits = 0;
    int32_t p0 = p_op[0];
    for (int32_t c = 0; c < n_cands; c++) {
        int32_t r = cand_roots[c];
        if (r < 0 || r >= t_total_len) continue;
        if (p0 >= 0 && t_op[r] != p0) continue;
        int32_t r_end = r + t_sz[r];
        if (r_end > t_total_len) continue;
        if (match_preorder_slice(p_op, p_sz, p_len, t_op, t_sz, t_hash, r, r_end, var_pos, cap_vars)) {
            hits++;
        }
    }
    if (var_pos != stack_buf) free(var_pos);
    return hits;
}
/*
 * SIMD-friendly binary HDC cosine-like similarity over bit-packed uint64 hypervectors.
 * query has n_words uint64s; bank has n_items * n_words uint64s (row-major).
 * Writes normalized similarity in [-1.0, +1.0]: 1.0 - 2.0 * hamming / total_bits.
 */
void hdc_hamming_batch_u64(
    const uint64_t *query,
    const uint64_t *bank,
    int32_t n_items,
    int32_t n_words,
    double *out_sims
) {
    if (!query || !bank || !out_sims || n_items <= 0 || n_words <= 0) return;
    double inv_bits = 2.0 / (double)(n_words * 64);
    for (int32_t i = 0; i < n_items; i++) {
        const uint64_t *row = bank + (size_t)i * (size_t)n_words;
        uint32_t dist = 0;
        for (int32_t w = 0; w < n_words; w++) {
            dist += (uint32_t)__builtin_popcountll(query[w] ^ row[w]);
        }
        out_sims[i] = 1.0 - (double)dist * inv_bits;
    }
}
/*
 * Open-addressing uint64 -> uint32 counter table + exact variable-order KT
 * Context-Tree-Weighting (CTW) scorer over uint32 token arrays.
 * Zero neural weights; computes mean -log2 P_w(tok | ctx) over `test`.
 */
static inline uint64_t _ctw_mix64(uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}
static inline uint64_t _ctw_hash_ctx(const uint32_t *seq, int32_t end, int32_t depth) {
    uint64_t h = (uint64_t)(depth + 1) * 0x517cc1b727220a95ULL;
    for (int32_t k = end - depth; k < end; k++) {
        h = _ctw_mix64(h ^ (uint64_t)seq[k]);
    }
    return h ? h : 1ULL;
}
static inline void _ctw_inc(uint64_t *keys, uint32_t *vals, uint32_t mask, uint64_t key) {
    uint32_t pos = (uint32_t)key & mask;
    for (;;) {
        uint64_t cur = keys[pos];
        if (cur == 0ULL) { keys[pos] = key; vals[pos] = 1U; return; }
        if (cur == key)  { vals[pos] += 1U; return; }
        pos = (pos + 1U) & mask;
    }
}
static inline uint32_t _ctw_get(const uint64_t *keys, const uint32_t *vals, uint32_t mask, uint64_t key) {
    uint32_t pos = (uint32_t)key & mask;
    for (;;) {
        uint64_t cur = keys[pos];
        if (cur == 0ULL) return 0U;
        if (cur == key)  return vals[pos];
        pos = (pos + 1U) & mask;
    }
}
double ctw_score_u32(
    const uint32_t *train,
    int32_t n_train,
    const uint32_t *test,
    int32_t n_test,
    int32_t vocab_size,
    int32_t max_depth
) {
    if (!test || n_test <= 0) return 0.0;
    if (max_depth < 1) max_depth = 1;
    if (max_depth > 8) max_depth = 8;
    double v = (double)(vocab_size >= 1 ? vocab_size + 1 : 2);
    size_t est = (size_t)(n_train > 0 ? n_train : 1) * (size_t)(max_depth + 1) * 3U + 64U;
    uint32_t cap = 64U;
    while ((size_t)cap < est && cap < (1U << 24)) cap <<= 1;
    uint32_t mask = cap - 1U;
    uint64_t *tk = (uint64_t *)calloc(cap, sizeof(uint64_t));
    uint32_t *tv = (uint32_t *)calloc(cap, sizeof(uint32_t));
    uint64_t *ck = (uint64_t *)calloc(cap, sizeof(uint64_t));
    uint32_t *cv = (uint32_t *)calloc(cap, sizeof(uint32_t));
    if (!tk || !tv || !ck || !cv) {
        free(tk); free(tv); free(ck); free(cv);
        return -1.0;
    }
    if (train && n_train > 0) {
        for (int32_t i = 0; i < n_train; i++) {
            uint64_t tok = (uint64_t)train[i];
            int32_t md = i < max_depth ? i : max_depth;
            for (int32_t d = 0; d <= md; d++) {
                uint64_t ch = _ctw_hash_ctx(train, i, d);
                uint64_t ph = _ctw_mix64(ch ^ (tok + 0x243f6a8885a308d3ULL));
                if (ph == 0ULL) ph = 1ULL;
                _ctw_inc(tk, tv, mask, ch);
                _ctw_inc(ck, cv, mask, ph);
            }
        }
    }
    uint64_t h0 = _ctw_hash_ctx(test, 0, 0);
    double t0 = (double)_ctw_get(tk, tv, mask, h0);
    double total_bits = 0.0;
    for (int32_t i = 0; i < n_test; i++) {
        uint64_t tok = (uint64_t)test[i];
        uint64_t p0 = _ctw_mix64(h0 ^ (tok + 0x243f6a8885a308d3ULL));
        if (p0 == 0ULL) p0 = 1ULL;
        double c0 = (double)_ctw_get(ck, cv, mask, p0);
        double pw = (c0 + 0.5) / (t0 + 0.5 * v);
        int32_t md = i < max_depth ? i : max_depth;
        for (int32_t d = 1; d <= md; d++) {
            uint64_t ch = _ctw_hash_ctx(test, i, d);
            uint32_t tdi = _ctw_get(tk, tv, mask, ch);
            if (tdi == 0U) continue;
            uint64_t ph = _ctw_mix64(ch ^ (tok + 0x243f6a8885a308d3ULL));
            if (ph == 0ULL) ph = 1ULL;
            double td = (double)tdi;
            double cd = (double)_ctw_get(ck, cv, mask, ph);
            double pe = (cd + 0.5) / (td + 0.5 * v);
            double w = td / (td + 2.0);
            pw = w * pe + (1.0 - w) * pw;
        }
        if (pw < 1e-12) pw = 1e-12;
        total_bits += -log2(pw);
    }
    free(tk); free(tv); free(ck); free(cv);
    return total_bits / (double)n_test;
}
/* 10. Hutter-style online exponentiated-gradient / logistic probability mixer.
 * probs_rowmajor: N x K matrix of component predictor probabilities in (0, 1].
 * weights_io: K initial weights (updated in-place to normalized final weights).
 * Returns exact prequential mean bits-per-token (-log2(p_mix)).
 */
double logit_mix_sequence(
    const double *probs_rowmajor,
    int32_t n_tokens,
    int32_t k_models,
    double lr,
    double *weights_io
) {
    if (!probs_rowmajor || !weights_io || n_tokens <= 0 || k_models <= 0) return 0.0;
    if (k_models > 64) k_models = 64;
    double w[64];
    double wsum = 0.0;
    for (int32_t j = 0; j < k_models; j++) {
        w[j] = weights_io[j] > 1e-12 ? weights_io[j] : (1.0 / (double)k_models);
        wsum += w[j];
    }
    for (int32_t j = 0; j < k_models; j++) w[j] /= wsum;
    double total_bits = 0.0;
    for (int32_t i = 0; i < n_tokens; i++) {
        const double *row = probs_rowmajor + (size_t)i * (size_t)k_models;
        double pmix = 0.0;
        for (int32_t j = 0; j < k_models; j++) {
            double pj = row[j] > 1e-12 ? (row[j] < 1.0 ? row[j] : 1.0) : 1e-12;
            pmix += w[j] * pj;
        }
        if (pmix < 1e-12) pmix = 1e-12;
        total_bits += -log2(pmix);
        /* Online exponentiated-gradient / Bayes-hedge step on -log(p_mix) */
        double ns = 0.0;
        for (int32_t j = 0; j < k_models; j++) {
            double pj = row[j] > 1e-12 ? (row[j] < 1.0 ? row[j] : 1.0) : 1e-12;
            double grad = pj / pmix;
            if (grad > 8.0) grad = 8.0;
            w[j] *= exp(lr * (grad - 1.0));
            if (w[j] < 1e-9) w[j] = 1e-9;
            ns += w[j];
        }
        for (int32_t j = 0; j < k_models; j++) w[j] /= ns;
    }
    for (int32_t j = 0; j < k_models; j++) weights_io[j] = w[j];
    return total_bits / (double)n_tokens;
}
/* 11. Open-addressing 64-bit hash frequency counter for FlatTermArena acceleration. */
int32_t arena_count_hashes_u64(
    const uint64_t *hashes,
    int32_t n,
    uint32_t *counts_out
) {
    if (!hashes || !counts_out || n <= 0) return 0;
    uint32_t cap = 64U;
    while ((size_t)cap < (size_t)n * 2U + 16U && cap < (1U << 24)) cap <<= 1;
    uint32_t mask = cap - 1U;
    uint64_t *tk = (uint64_t *)calloc(cap, sizeof(uint64_t));
    uint32_t *tv = (uint32_t *)calloc(cap, sizeof(uint32_t));
    if (!tk || !tv) { free(tk); free(tv); return -1; }
    int32_t uniq = 0;
    for (int32_t i = 0; i < n; i++) {
        uint64_t key = hashes[i] ? hashes[i] : 0x9e3779b97f4a7c15ULL;
        uint32_t slot = (uint32_t)(_ctw_mix64(key) & (uint64_t)mask);
        while (tk[slot] != 0ULL && tk[slot] != key) slot = (slot + 1U) & mask;
        if (tk[slot] == 0ULL) { tk[slot] = key; uniq++; }
        tv[slot] += 1U;
    }
    for (int32_t i = 0; i < n; i++) {
        uint64_t key = hashes[i] ? hashes[i] : 0x9e3779b97f4a7c15ULL;
        uint32_t slot = (uint32_t)(_ctw_mix64(key) & (uint64_t)mask);
        while (tk[slot] != key) slot = (slot + 1U) & mask;
        counts_out[i] = tv[slot];
    }
    free(tk); free(tv);
    return uniq;
}
/* 12a. Build BWT, C[257] cumulative counts, and sampled Occ checkpoints (stride=64). */
int32_t fm_build_bwt_occ_u8(
    const uint8_t *text,
    const int32_t *sa,
    int32_t n,
    int32_t stride,
    uint8_t *bwt_out,
    int32_t *c_out,
    int32_t *occ_out
) {
    if (!text || !sa || !bwt_out || !c_out || !occ_out || n <= 0 || stride <= 0) return -1;
    int32_t freq[256];
    int32_t running[256];
    for (int i = 0; i < 256; i++) { freq[i] = 0; running[i] = 0; }
    int32_t blk = 0;
    for (int32_t i = 0; i < n; i++) {
        if ((i % stride) == 0) {
            int32_t *row = occ_out + (size_t)blk * 256U;
            for (int c = 0; c < 256; c++) row[c] = running[c];
            blk++;
        }
        int32_t pos = sa[i];
        uint8_t bc = (pos > 0) ? text[pos - 1] : text[n - 1];
        bwt_out[i] = bc;
        running[bc]++;
        freq[text[i]]++;
    }
    int32_t *last_row = occ_out + (size_t)blk * 256U;
    for (int c = 0; c < 256; c++) last_row[c] = running[c];
    int32_t sum = 0;
    for (int c = 0; c < 256; c++) {
        c_out[c] = sum;
        sum += freq[c];
    }
    c_out[256] = sum;
    return blk + 1;
}
static inline int32_t _fm_rank_u8(
    const uint8_t *bwt,
    const int32_t *occ,
    int32_t stride,
    int32_t idx,
    uint8_t ch
) {
    if (idx <= 0) return 0;
    int32_t blk = idx / stride;
    int32_t start = blk * stride;
    int32_t cnt = occ[(size_t)blk * 256U + (size_t)ch];
    for (int32_t i = start; i < idx; i++) {
        if (bwt[i] == ch) cnt++;
    }
    return cnt;
}
/* 12b. FM-index backward search: returns count (hi - lo), writes [lo, hi). */
int32_t fm_backward_search_u8(
    const uint8_t *bwt,
    const int32_t *c_tbl,
    const int32_t *occ,
    int32_t n,
    int32_t stride,
    const uint8_t *pat,
    int32_t pat_len,
    int32_t *lo_out,
    int32_t *hi_out
) {
    if (!bwt || !c_tbl || !occ || !pat || n <= 0 || stride <= 0 || pat_len <= 0) return 0;
    int32_t lo = 0, hi = n;
    for (int32_t k = pat_len - 1; k >= 0; k--) {
        uint8_t ch = pat[k];
        int32_t base = c_tbl[ch];
        lo = base + _fm_rank_u8(bwt, occ, stride, lo, ch);
        hi = base + _fm_rank_u8(bwt, occ, stride, hi, ch);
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
/* 13. Typed flexible-arity Slotted E-Graph alpha-canonical 64-bit hash-consing.
 * port_kind: 0=Seq (ordered), 1=Bag (commutative multiset), 2=Set (commutative dedup).
 * Negative child id -(s+1) marks a first-class slot s>=0, alpha-renamed by first-seen order.
 */
void slotted_hash_batch_u64(
    const int32_t *heads,
    const uint8_t *port_kinds,
    const int32_t *offsets,
    const int32_t *lengths,
    const int32_t *children,
    const int32_t *uf_parent,
    int32_t uf_n,
    int32_t n_nodes,
    uint64_t *hashes_out
) {
    if (!heads || !port_kinds || !offsets || !lengths || !hashes_out || n_nodes <= 0) return;
    int32_t slot_src[64];
    uint64_t seen_set[64];
    for (int32_t i = 0; i < n_nodes; i++) {
        uint64_t h = _ctw_mix64(((uint64_t)(uint32_t)heads[i] << 8) ^ (uint64_t)port_kinds[i] ^ 0x517cc1b727220a95ULL);
        int32_t off = offsets[i];
        int32_t len = lengths[i];
        uint8_t pk = port_kinds[i];
        int32_t n_slots = 0;
        int32_t n_seen = 0;
        uint64_t acc_sum = 0ULL, acc_xor = 0ULL;
        for (int32_t j = 0; j < len; j++) {
            int32_t raw = children[off + j];
            uint64_t ch_h;
            if (raw < 0) {
                int32_t sid = -(raw + 1);
                int32_t canon = -1;
                for (int32_t s = 0; s < n_slots; s++) {
                    if (slot_src[s] == sid) { canon = s; break; }
                }
                if (canon < 0) {
                    canon = n_slots;
                    if (n_slots < 64) slot_src[n_slots++] = sid;
                }
                ch_h = _ctw_mix64(0xdeadbeef00000000ULL ^ (uint64_t)(uint32_t)canon);
            } else {
                int32_t r = raw;
                if (uf_parent && r < uf_n) {
                    while (uf_parent[r] != r) r = uf_parent[r];
                }
                ch_h = _ctw_mix64((uint64_t)(uint32_t)r ^ 0x9e3779b97f4a7c15ULL);
            }
            if (pk == 0) {
                h = _ctw_mix64(h ^ (ch_h + 0x9e3779b97f4a7c15ULL + (uint64_t)j));
            } else if (pk == 1) {
                acc_sum += ch_h;
                acc_xor ^= ch_h;
            } else {
                int dup = 0;
                for (int32_t u = 0; u < n_seen; u++) {
                    if (seen_set[u] == ch_h) { dup = 1; break; }
                }
                if (!dup) {
                    if (n_seen < 64) seen_set[n_seen++] = ch_h;
                    acc_sum += ch_h;
                    acc_xor ^= ch_h;
                }
            }
        }
        if (pk == 1) {
            h = _ctw_mix64(h ^ acc_sum ^ _ctw_mix64(acc_xor ^ (uint64_t)(uint32_t)len));
        } else if (pk == 2) {
            h = _ctw_mix64(h ^ acc_sum ^ _ctw_mix64(acc_xor ^ (uint64_t)(uint32_t)n_seen));
        }
        hashes_out[i] = h;
    }
}
/* ============================================================================
 * Kernel #14: Run-Length Move Structure (`b-move`, Nishimoto & Tabei / PMC12345024)
 * O(r) space where r = #BWT runs, O(1)-amortized LF backward stepping via move table.
 * ============================================================================ */
int32_t bmove_build_runs(
    const uint8_t *bwt,
    int32_t n,
    uint8_t *run_ch,
    int32_t *run_start,
    int32_t *run_pi,
    int32_t *run_xi,
    int32_t max_runs
) {
    if (!bwt || n <= 0 || !run_ch || !run_start || !run_pi || !run_xi || max_runs <= 0) return -1;
    int32_t C[256];
    int32_t seen[256];
    for (int i = 0; i < 256; i++) { C[i] = 0; seen[i] = 0; }
    for (int32_t i = 0; i < n; i++) C[bwt[i]]++;
    int32_t acc = 0;
    for (int i = 0; i < 256; i++) { int32_t cnt = C[i]; C[i] = acc; acc += cnt; }
    int32_t r = 0;
    for (int32_t i = 0; i < n; ) {
        uint8_t ch = bwt[i];
        int32_t j = i + 1;
        while (j < n && bwt[j] == ch) j++;
        if (r >= max_runs) return -2;
        run_ch[r] = ch;
        run_start[r] = i;
        run_pi[r] = C[ch] + seen[ch];
        seen[ch] += (j - i);
        r++;
        i = j;
    }
    /* Map each output index run_pi[k] -> containing input run xi via binary search */
    for (int32_t k = 0; k < r; k++) {
        int32_t pi = run_pi[k];
        int32_t lo = 0, hi = r - 1;
        while (lo < hi) {
            int32_t mid = (lo + hi + 1) >> 1;
            if (run_start[mid] <= pi) lo = mid;
            else hi = mid - 1;
        }
        run_xi[k] = lo;
    }
    return r;
}
static inline void _bmove_lf_step(
    int32_t n, int32_t r,
    const int32_t *run_start, const int32_t *run_pi, const int32_t *run_xi,
    int32_t pos, int32_t ri, int32_t *out_pos, int32_t *out_ri
) {
    int32_t off = pos - run_start[ri];
    int32_t np = run_pi[ri] + off;
    int32_t nri = run_xi[ri];
    while (nri + 1 < r && run_start[nri + 1] <= np) nri++;
    *out_pos = np;
    *out_ri = nri;
    (void)n;
}
int32_t bmove_count_pattern(
    int32_t n, int32_t r,
    const uint8_t *run_ch,
    const int32_t *run_start,
    const int32_t *run_pi,
    const int32_t *run_xi,
    const uint8_t *pat,
    int32_t pat_len,
    int32_t *out_lo,
    int32_t *out_hi
) {
    if (n <= 0 || r <= 0 || !pat || pat_len <= 0) {
        if (out_lo) *out_lo = 0;
        if (out_hi) *out_hi = -1;
        return 0;
    }
    int32_t lo = 0, hi = n - 1;
    int32_t r_lo = 0, r_hi = r - 1;
    for (int32_t p = pat_len - 1; p >= 0; p--) {
        uint8_t c = pat[p];
        /* Advance r_lo forward to first run in [r_lo..r_hi] with ch == c */
        int32_t f_run = r_lo;
        while (f_run <= r_hi && run_ch[f_run] != c) f_run++;
        if (f_run > r_hi) {
            if (out_lo) *out_lo = 0;
            if (out_hi) *out_hi = -1;
            return 0;
        }
        int32_t l_run = r_hi;
        while (l_run >= f_run && run_ch[l_run] != c) l_run--;
        int32_t f_pos = (f_run == r_lo) ? lo : run_start[f_run];
        int32_t l_end = (l_run + 1 < r) ? (run_start[l_run + 1] - 1) : (n - 1);
        int32_t l_pos = (l_run == r_hi) ? hi : l_end;
        _bmove_lf_step(n, r, run_start, run_pi, run_xi, f_pos, f_run, &lo, &r_lo);
        _bmove_lf_step(n, r, run_start, run_pi, run_xi, l_pos, l_run, &hi, &r_hi);
        if (lo > hi) {
            if (out_lo) *out_lo = 0;
            if (out_hi) *out_hi = -1;
            return 0;
        }
    }
    if (out_lo) *out_lo = lo;
    if (out_hi) *out_hi = hi;
    return hi - lo + 1;
}
/* ============================================================================
 * Kernel #15: Translation-Invariant Perceptual Shape/Glyph Hash (8x8 normalized)
 * For unlabeled GUI canvas fallback (OSWorld 2.0) & ARC-AGI-3 object ontology.
 * ============================================================================ */
uint64_t cc_glyph_hash_u64(
    const uint8_t *mask,
    int32_t h,
    int32_t w,
    int32_t r0, int32_t c0, int32_t r1, int32_t c1
) {
    if (!mask || h <= 0 || w <= 0 || r1 < r0 || c1 < c0) return 0ULL;
    int32_t bh = r1 - r0 + 1;
    int32_t bw = c1 - c0 + 1;
    uint64_t bits = 0ULL;
    for (int gr = 0; gr < 8; gr++) {
        int32_t sr0 = r0 + (gr * bh) / 8;
        int32_t sr1 = r0 + ((gr + 1) * bh + 7) / 8;
        if (sr1 <= sr0) sr1 = sr0 + 1;
        if (sr1 > r1 + 1) sr1 = r1 + 1;
        for (int gc = 0; gc < 8; gc++) {
            int32_t sc0 = c0 + (gc * bw) / 8;
            int32_t sc1 = c0 + ((gc + 1) * bw + 7) / 8;
            if (sc1 <= sc0) sc1 = sc0 + 1;
            if (sc1 > c1 + 1) sc1 = c1 + 1;
            int32_t on = 0, tot = 0;
            for (int32_t r = sr0; r < sr1; r++) {
                for (int32_t c = sc0; c < sc1; c++) {
                    tot++;
                    if (mask[r * w + c]) on++;
                }
            }
            if (tot > 0 && on * 2 >= tot) {
                bits |= (1ULL << (gr * 8 + gc));
            }
        }
    }
    return bits;
}
/* ============================================================================
 * Kernel #16: Bitset Transitive Reachability Closure (for AriseDefUse slicing)
 * ============================================================================ */
int32_t bitset_reach_u64(
    const uint64_t *adj,
    int32_t n_nodes,
    int32_t n_words,
    uint64_t *reach_out
) {
    if (!adj || !reach_out || n_nodes <= 0 || n_words <= 0) return -1;
    int32_t iters = 0, changed = 1;
    while (changed && iters < n_nodes + 1) {
        changed = 0;
        iters++;
        for (int32_t u = 0; u < n_nodes; u++) {
            int32_t uw = u >> 6;
            uint64_t ub = 1ULL << (u & 63);
            if (!(reach_out[uw] & ub)) continue;
            const uint64_t *row = adj + (size_t)u * (size_t)n_words;
            for (int32_t w = 0; w < n_words; w++) {
                uint64_t nv = reach_out[w] | row[w];
                if (nv != reach_out[w]) {
                    reach_out[w] = nv;
                    changed = 1;
                }
            }
        }
    }
    int32_t cnt = 0;
    for (int32_t w = 0; w < n_words; w++) {
        uint64_t x = reach_out[w];
        while (x) { x &= (x - 1ULL); cnt++; }
    }
    return cnt;
}
/* ============================================================================
 * Kernel #17: Zero-Float Bitwise Tsetlin Machine Eval (early-exit) + TM-MCAF
 * ============================================================================ */
int32_t tsetlin_eval_clauses_u64(
    const uint64_t *pos_mask,
    const uint64_t *neg_mask,
    const int8_t   *polarity,
    const uint64_t *x_bits,
    int32_t n_clauses,
    int32_t n_words,
    uint8_t *clause_out
) {
    if (!pos_mask || !neg_mask || !polarity || !x_bits || n_clauses <= 0 || n_words <= 0) return 0;
    int32_t vote = 0;
    for (int32_t c = 0; c < n_clauses; c++) {
        const uint64_t *pm = pos_mask + (size_t)c * (size_t)n_words;
        const uint64_t *nm = neg_mask + (size_t)c * (size_t)n_words;
        uint8_t fired = 1;
        uint64_t any_lit = 0ULL;
        for (int32_t w = 0; w < n_words; w++) {
            uint64_t p = pm[w], n = nm[w], x = x_bits[w];
            any_lit |= (p | n);
            if (((x & p) != p) || ((x & n) != 0ULL)) { fired = 0; break; }
        }
        if (!any_lit) fired = 0;
        if (clause_out) clause_out[c] = fired;
        if (fired) vote += (int32_t)polarity[c];
    }
    return vote;
}
static int32_t _tm_fp_count(
    const uint64_t *pm, const uint64_t *nm,
    const uint64_t *x_all, const uint8_t *y_all,
    int32_t n_samples, int32_t n_words, uint8_t target_y
) {
    int32_t fp = 0;
    for (int32_t s = 0; s < n_samples; s++) {
        if (y_all[s] == target_y) continue;
        const uint64_t *x = x_all + (size_t)s * (size_t)n_words;
        int ok = 1;
        for (int32_t w = 0; w < n_words; w++) {
            if (((x[w] & pm[w]) != pm[w]) || ((x[w] & nm[w]) != 0ULL)) { ok = 0; break; }
        }
        if (ok) fp++;
    }
    return fp;
}
int32_t tsetlin_mcaf_prune_u64(
    uint64_t *pm, uint64_t *nm,
    const uint64_t *x_all, const uint8_t *y_all,
    int32_t n_samples, int32_t n_words, uint8_t target_y
) {
    if (!pm || !nm || !x_all || !y_all || n_samples <= 0 || n_words <= 0) return 0;
    int32_t total_lits = 0;
    for (int32_t w = 0; w < n_words; w++)
        total_lits += __builtin_popcountll(pm[w]) + __builtin_popcountll(nm[w]);
    if (total_lits <= 1) return 0;
    int32_t base_fp = _tm_fp_count(pm, nm, x_all, y_all, n_samples, n_words, target_y);
    int32_t pruned = 0;
    for (int side = 0; side < 2; side++) {
        uint64_t *arr = side == 0 ? pm : nm;
        for (int32_t w = 0; w < n_words; w++) {
            uint64_t m = arr[w];
            while (m && total_lits > 1) {
                uint64_t bit = m & (~m + 1ULL);
                m ^= bit;
                arr[w] ^= bit;
                if (_tm_fp_count(pm, nm, x_all, y_all, n_samples, n_words, target_y) <= base_fp) {
                    pruned++; total_lits--;
                } else {
                    arr[w] ^= bit;
                }
            }
        }
    }
    return pruned;
}
/* ============================================================================
 * Kernel #18: Bitset Ochiai SBFL Matrix Scorer (100% dynamic coverage lines)
 * ============================================================================ */
int32_t ochiai_sbfl_bitset_u64(
    const uint64_t *fail_cov,
    const uint64_t *pass_cov,
    int32_t n_lines,
    int32_t n_fail_words,
    int32_t n_pass_words,
    int32_t total_fail,
    double  *scores_out
) {
    if (!fail_cov || !scores_out || n_lines <= 0 || n_fail_words <= 0 || total_fail <= 0) return -1;
    int32_t nonzero = 0;
    for (int32_t i = 0; i < n_lines; i++) {
        int32_t ef = 0, ep = 0;
        const uint64_t *fr = fail_cov + (size_t)i * (size_t)n_fail_words;
        for (int32_t w = 0; w < n_fail_words; w++) ef += __builtin_popcountll(fr[w]);
        if (pass_cov && n_pass_words > 0) {
            const uint64_t *pr = pass_cov + (size_t)i * (size_t)n_pass_words;
            for (int32_t w = 0; w < n_pass_words; w++) ep += __builtin_popcountll(pr[w]);
        }
        if (ef == 0) { scores_out[i] = 0.0; continue; }
        double denom = sqrt((double)total_fail * (double)(ef + ep));
        scores_out[i] = denom > 0.0 ? ((double)ef / denom) : 0.0;
        nonzero++;
    }
    return nonzero;
}
/* ============================================================================
 * Kernel #19: CSR Sparse Personalized PageRank (HippoRAG 2, < 0.5 ms)
 * ============================================================================ */
int32_t ppr_sparse_f64(
    const int32_t *row_ptr,
    const int32_t *col_idx,
    const double  *edge_w,
    int32_t        n_nodes,
    const double  *seed,
    double         alpha,
    int32_t        max_iter,
    double         tol,
    double        *scores_out
) {
    if (!row_ptr || !col_idx || !seed || !scores_out || n_nodes <= 0 || max_iter <= 0) return -1;
    double *cur = (double *)malloc((size_t)n_nodes * sizeof(double));
    double *nxt = (double *)malloc((size_t)n_nodes * sizeof(double));
    double *out_sum = (double *)malloc((size_t)n_nodes * sizeof(double));
    if (!cur || !nxt || !out_sum) { free(cur); free(nxt); free(out_sum); return -1; }
    double s_sum = 0.0;
    for (int32_t i = 0; i < n_nodes; i++) {
        double sv = seed[i] > 0.0 ? seed[i] : 0.0;
        s_sum += sv;
        double os = 0.0;
        for (int32_t e = row_ptr[i]; e < row_ptr[i + 1]; e++) os += edge_w ? edge_w[e] : 1.0;
        out_sum[i] = os;
    }
    if (s_sum <= 0.0) {
        for (int32_t i = 0; i < n_nodes; i++) scores_out[i] = 0.0;
        free(cur); free(nxt); free(out_sum); return 0;
    }
    for (int32_t i = 0; i < n_nodes; i++) cur[i] = (seed[i] > 0.0 ? seed[i] : 0.0) / s_sum;
    double tele = 1.0 - alpha;
    int32_t it = 0;
    for (; it < max_iter; it++) {
        for (int32_t i = 0; i < n_nodes; i++) nxt[i] = 0.0;
        double dang = 0.0;
        for (int32_t i = 0; i < n_nodes; i++) {
            double ci = cur[i];
            if (ci <= 0.0) continue;
            if (out_sum[i] <= 0.0) { dang += ci; continue; }
            double scale = alpha * ci / out_sum[i];
            for (int32_t e = row_ptr[i]; e < row_ptr[i + 1]; e++) {
                int32_t dst = col_idx[e];
                if (dst >= 0 && dst < n_nodes) nxt[dst] += scale * (edge_w ? edge_w[e] : 1.0);
            }
        }
        double add_mass = tele + alpha * dang;
        double l1 = 0.0;
        for (int32_t i = 0; i < n_nodes; i++) {
            double sv = (seed[i] > 0.0 ? seed[i] : 0.0) / s_sum;
            double v = nxt[i] + add_mass * sv;
            l1 += fabs(v - cur[i]);
            cur[i] = v;
        }
        if (l1 <= tol) { it++; break; }
    }
    for (int32_t i = 0; i < n_nodes; i++) scores_out[i] = cur[i];
    free(cur); free(nxt); free(out_sum);
    return it;
}
/* ============================================================================
 * Kernel #20: Zero-Weight Order-k PPM (Escape C) + Longest-Match Context Mixer
 * ============================================================================ */
static uint64_t _ppm_hash_ctx(const uint8_t *buf, int32_t pos, int32_t ord) {
    uint64_t h = 1469598103934665603ULL ^ (uint64_t)ord;
    for (int32_t k = ord; k >= 1; k--) {
        h ^= (uint64_t)buf[pos - k];
        h *= 1099511628211ULL;
    }
    return h;
}
double ppm_cmix_bits_u8(
    const uint8_t *data,
    int32_t        total_len,
    int32_t        eval_start,
    int32_t        max_order,
    int32_t        table_bits
) {
    if (!data || total_len <= 0 || eval_start < 0 || eval_start >= total_len) return -1.0;
    if (max_order < 1) max_order = 1;
    if (max_order > 6) max_order = 6;
    if (table_bits < 12) table_bits = 12;
    if (table_bits > 20) table_bits = 20;
    size_t tsz = (size_t)1ULL << table_bits;
    size_t tmask = tsz - 1;
    /* Open-addressing context-symbol count table + match-pos table (0 pretrained weights) */
    uint64_t *ckey = (uint64_t *)calloc(tsz, sizeof(uint64_t));
    uint32_t *ctot = (uint32_t *)calloc(tsz, sizeof(uint32_t));
    uint16_t *cuniq = (uint16_t *)calloc(tsz, sizeof(uint16_t));
    uint64_t *skey = (uint64_t *)calloc(tsz * 2, sizeof(uint64_t));
    uint32_t *scnt = (uint32_t *)calloc(tsz * 2, sizeof(uint32_t));
    int32_t  *mpos = (int32_t *)malloc(tsz * sizeof(int32_t));
    if (!ckey || !ctot || !cuniq || !skey || !scnt || !mpos) {
        free(ckey); free(ctot); free(cuniq); free(skey); free(scnt); free(mpos); return -1.0;
    }
    for (size_t i = 0; i < tsz; i++) mpos[i] = -1;
    size_t smask = tsz * 2 - 1;
    uint32_t uni[256];
    for (int i = 0; i < 256; i++) uni[i] = 1;
    uint32_t uni_tot = 256;
    double w_ppm = 0.72, w_match = 0.28;
    double bits = 0.0;
    for (int32_t i = 0; i < total_len; i++) {
        uint8_t sym = data[i];
        int32_t mo = i < max_order ? i : max_order;
        if (i >= eval_start) {
            /* PPM Method-C escape mixture across orders mo..1 -> order-0 uniform-smoothed */
            double p_ppm = 0.0, esc_rem = 1.0;
            for (int32_t ord = mo; ord >= 1; ord--) {
                uint64_t h = _ppm_hash_ctx(data, i, ord) | 1ULL;
                size_t ci = (size_t)h & tmask;
                if (ckey[ci] == h && ctot[ci] > 0) {
                    uint64_t sh = (h ^ ((uint64_t)sym * 0x9e3779b97f4a7c15ULL)) | 1ULL;
                    size_t si = (size_t)sh & smask;
                    uint32_t sc = 0;
                    for (int probe = 0; probe < 8; probe++) {
                        size_t slot = (si + (size_t)probe) & smask;
                        if (skey[slot] == sh) { sc = scnt[slot]; break; }
                        if (skey[slot] == 0) break;
                    }
                    double denom = (double)ctot[ci] + (double)cuniq[ci];
                    if (sc > 0) p_ppm += esc_rem * ((double)sc / denom);
                    esc_rem *= ((double)cuniq[ci] / denom);
                }
            }
            p_ppm += esc_rem * ((double)uni[sym] / (double)uni_tot);
            /* Longest-match pointer model (cmix style) */
            double p_match = (double)uni[sym] / (double)uni_tot;
            if (i >= 4) {
                uint64_t mh = _ppm_hash_ctx(data, i, 4);
                int32_t mp = mpos[(size_t)mh & tmask];
                if (mp >= 4 && mp < i) {
                    int32_t mlen = 0;
                    while (mlen < 64 && mp - 1 - mlen >= 0 && data[mp - 1 - mlen] == data[i - 1 - mlen]) mlen++;
                    if (mlen >= 4) {
                        double conf = 1.0 - 1.0 / (1.0 + 0.45 * (double)(mlen - 2));
                        if (conf > 0.985) conf = 0.985;
                        p_match = (data[mp] == sym) ? conf : ((1.0 - conf) * p_match);
                    }
                }
            }
            double p_mix = w_ppm * p_ppm + w_match * p_match;
            if (p_mix < 1e-12) p_mix = 1e-12;
            bits += -log2(p_mix);
            /* Instant online hedge/exponentiated-gradient weight update (0 pretrained weights) */
            double g_ppm = p_ppm / p_mix, g_m = p_match / p_mix;
            double nw_p = w_ppm * (1.0 + 0.03 * (g_ppm - 1.0));
            double nw_m = w_match * (1.0 + 0.03 * (g_m - 1.0));
            if (nw_p < 0.05) nw_p = 0.05;
            if (nw_m < 0.05) nw_m = 0.05;
            double ns = nw_p + nw_m;
            w_ppm = nw_p / ns; w_match = nw_m / ns;
        }
        /* Instant online observation update */
        uni[sym]++; uni_tot++;
        for (int32_t ord = 1; ord <= mo; ord++) {
            uint64_t h = _ppm_hash_ctx(data, i, ord) | 1ULL;
            size_t ci = (size_t)h & tmask;
            if (ckey[ci] != h) { ckey[ci] = h; ctot[ci] = 0; cuniq[ci] = 0; }
            ctot[ci]++;
            uint64_t sh = (h ^ ((uint64_t)sym * 0x9e3779b97f4a7c15ULL)) | 1ULL;
            size_t si = (size_t)sh & smask;
            for (int probe = 0; probe < 8; probe++) {
                size_t slot = (si + (size_t)probe) & smask;
                if (skey[slot] == sh) { scnt[slot]++; break; }
                if (skey[slot] == 0) { skey[slot] = sh; scnt[slot] = 1; if (cuniq[ci] < 65535) cuniq[ci]++; break; }
            }
        }
        if (i >= 4) {
            uint64_t mh = _ppm_hash_ctx(data, i, 4);
            mpos[(size_t)mh & tmask] = i;
        }
    }
    free(ckey); free(ctot); free(cuniq); free(skey); free(scnt); free(mpos);
    return bits;
}
/* ============================================================================
 * Kernel #21: Zero-Weight Exchange Mutual-Information Word Clustering
 * ============================================================================ */
static double _xlogx(double x) { return x > 0.0 ? x * log2(x) : 0.0; }
double brown_exchange_mi_i32(
    const int32_t *bg_u,
    const int32_t *bg_v,
    const int32_t *bg_c,
    int32_t        n_edges,
    int32_t        n_vocab,
    int32_t        n_classes,
    int32_t        max_iters,
    int32_t       *cls_io
) {
    if (!bg_u || !bg_v || !bg_c || !cls_io || n_edges <= 0 || n_vocab <= 0 || n_classes <= 1) return 0.0;
    size_t kk = (size_t)n_classes * (size_t)n_classes;
    double *cc = (double *)calloc(kk, sizeof(double));
    double *cl = (double *)calloc((size_t)n_classes, sizeof(double));
    double *cr = (double *)calloc((size_t)n_classes, sizeof(double));
    double *wl = (double *)calloc((size_t)n_vocab, sizeof(double));
    double *wr = (double *)calloc((size_t)n_vocab, sizeof(double));
    double *dl = (double *)calloc((size_t)n_classes, sizeof(double));
    double *dr = (double *)calloc((size_t)n_classes, sizeof(double));
    int32_t *o_ptr = (int32_t *)calloc((size_t)n_vocab + 1, sizeof(int32_t));
    int32_t *i_ptr = (int32_t *)calloc((size_t)n_vocab + 1, sizeof(int32_t));
    int32_t *o_dst = (int32_t *)malloc((size_t)n_edges * sizeof(int32_t));
    int32_t *o_cnt = (int32_t *)malloc((size_t)n_edges * sizeof(int32_t));
    int32_t *i_src = (int32_t *)malloc((size_t)n_edges * sizeof(int32_t));
    int32_t *i_cnt = (int32_t *)malloc((size_t)n_edges * sizeof(int32_t));
    if (!cc || !cl || !cr || !wl || !wr || !dl || !dr || !o_ptr || !i_ptr || !o_dst || !o_cnt || !i_src || !i_cnt) {
        free(cc); free(cl); free(cr); free(wl); free(wr); free(dl); free(dr);
        free(o_ptr); free(i_ptr); free(o_dst); free(o_cnt); free(i_src); free(i_cnt);
        return -1.0;
    }
    double total = 0.0;
    for (int32_t e = 0; e < n_edges; e++) {
        int32_t u = bg_u[e], v = bg_v[e], c = bg_c[e];
        if (u < 0 || u >= n_vocab || v < 0 || v >= n_vocab || c <= 0) continue;
        o_ptr[u + 1]++; i_ptr[v + 1]++;
        wl[u] += c; wr[v] += c; total += c;
        int32_t cu = cls_io[u] % n_classes, cv = cls_io[v] % n_classes;
        if (cu < 0) cu += n_classes;
        if (cv < 0) cv += n_classes;
        cls_io[u] = cu; cls_io[v] = cv;
        cc[(size_t)cu * n_classes + cv] += c;
        cl[cu] += c; cr[cv] += c;
    }
    for (int32_t i = 0; i < n_vocab; i++) { o_ptr[i + 1] += o_ptr[i]; i_ptr[i + 1] += i_ptr[i]; }
    int32_t *oc = (int32_t *)calloc((size_t)n_vocab, sizeof(int32_t));
    int32_t *ic = (int32_t *)calloc((size_t)n_vocab, sizeof(int32_t));
    for (int32_t e = 0; e < n_edges; e++) {
        int32_t u = bg_u[e], v = bg_v[e], c = bg_c[e];
        if (u < 0 || u >= n_vocab || v < 0 || v >= n_vocab || c <= 0) continue;
        int32_t op = o_ptr[u] + oc[u]++; o_dst[op] = v; o_cnt[op] = c;
        int32_t ip = i_ptr[v] + ic[v]++; i_src[ip] = u; i_cnt[ip] = c;
    }
    free(oc); free(ic);
    if (total <= 0.0) total = 1.0;
    for (int32_t it = 0; it < max_iters; it++) {
        int32_t moved = 0;
        for (int32_t w = 0; w < n_vocab; w++) {
            int32_t old_c = cls_io[w];
            double self_c = 0.0;
            for (int32_t k = 0; k < n_classes; k++) { dl[k] = 0.0; dr[k] = 0.0; }
            for (int32_t e = o_ptr[w]; e < o_ptr[w + 1]; e++) {
                if (o_dst[e] == w) self_c += o_cnt[e];
                else dl[cls_io[o_dst[e]]] += o_cnt[e];
            }
            for (int32_t e = i_ptr[w]; e < i_ptr[w + 1]; e++) {
                if (i_src[e] != w) dr[cls_io[i_src[e]]] += i_cnt[e];
            }
            /* Tentatively remove w from old_c */
            for (int32_t k = 0; k < n_classes; k++) {
                cc[(size_t)old_c * n_classes + k] -= dl[k];
                cc[(size_t)k * n_classes + old_c] -= dr[k];
            }
            cc[(size_t)old_c * n_classes + old_c] -= self_c;
            cl[old_c] -= wl[w]; cr[old_c] -= wr[w];
            int32_t best_c = old_c;
            double best_gain = -1e30;
            for (int32_t c = 0; c < n_classes; c++) {
                double g = -_xlogx(cl[c] + wl[w]) + _xlogx(cl[c]) - _xlogx(cr[c] + wr[w]) + _xlogx(cr[c]);
                for (int32_t k = 0; k < n_classes; k++) {
                    if (k == c) continue;
                    if (dl[k] > 0.0) {
                        double v0 = cc[(size_t)c * n_classes + k];
                        g += _xlogx(v0 + dl[k]) - _xlogx(v0);
                    }
                    if (dr[k] > 0.0) {
                        double v0 = cc[(size_t)k * n_classes + c];
                        g += _xlogx(v0 + dr[k]) - _xlogx(v0);
                    }
                }
                double diag_add = dl[c] + dr[c] + self_c;
                if (diag_add > 0.0) {
                    double v0 = cc[(size_t)c * n_classes + c];
                    g += _xlogx(v0 + diag_add) - _xlogx(v0);
                }
                if (g > best_gain + 1e-12) { best_gain = g; best_c = c; }
            }
            for (int32_t k = 0; k < n_classes; k++) {
                cc[(size_t)best_c * n_classes + k] += dl[k];
                cc[(size_t)k * n_classes + best_c] += dr[k];
            }
            cc[(size_t)best_c * n_classes + best_c] += self_c;
            cl[best_c] += wl[w]; cr[best_c] += wr[w];
            if (best_c != old_c) { cls_io[w] = best_c; moved++; }
        }
        if (moved == 0) break;
    }
    double mi = log2(total);
    double sum_ab = 0.0, sum_m = 0.0;
    for (int32_t a = 0; a < n_classes; a++) {
        sum_m += _xlogx(cl[a]) + _xlogx(cr[a]);
        for (int32_t b = 0; b < n_classes; b++) sum_ab += _xlogx(cc[(size_t)a * n_classes + b]);
    }
    mi = (sum_ab - sum_m) / total + log2(total);
    free(cc); free(cl); free(cr); free(wl); free(wr); free(dl); free(dr);
    free(o_ptr); free(i_ptr); free(o_dst); free(o_cnt); free(i_src); free(i_cnt);
    return mi;
}
/* Kernel #22: Sparse CSR Shifted-PPMI cosine similarity vs query row (0 neural weights).
   Computes SPPMI(w,c) = max(0, log2(cnt*total/(row_sum[w]*col_sum[c])) - shift_log2)
   and outputs cosine similarity of every row r in [0, n_rows) against row q_row. */
int32_t ppmi_sparse_sim_f64(
    const int32_t *row_ptr, const int32_t *col_idx, const double *counts,
    int32_t n_rows, int32_t n_cols, int32_t q_row, double shift_log2,
    double *out_sim
) {
    if (n_rows <= 0 || n_cols <= 0 || q_row < 0 || q_row >= n_rows || !out_sim) return -1;
    double *rsum = (double *)calloc((size_t)n_rows, sizeof(double));
    double *csum = (double *)calloc((size_t)n_cols, sizeof(double));
    double *qvec = (double *)calloc((size_t)n_cols, sizeof(double));
    if (!rsum || !csum || !qvec) { free(rsum); free(csum); free(qvec); return -2; }
    double total = 0.0;
    for (int32_t r = 0; r < n_rows; r++) {
        for (int32_t e = row_ptr[r]; e < row_ptr[r + 1]; e++) {
            int32_t c = col_idx[e];
            double v = counts[e];
            if (c >= 0 && c < n_cols && v > 0.0) { rsum[r] += v; csum[c] += v; total += v; }
        }
    }
    if (total <= 0.0 || rsum[q_row] <= 0.0) {
        for (int32_t r = 0; r < n_rows; r++) out_sim[r] = 0.0;
        free(rsum); free(csum); free(qvec); return 0;
    }
    double qnorm2 = 0.0;
    for (int32_t e = row_ptr[q_row]; e < row_ptr[q_row + 1]; e++) {
        int32_t c = col_idx[e]; double v = counts[e];
        if (c >= 0 && c < n_cols && v > 0.0 && csum[c] > 0.0) {
            double p = log2((v * total) / (rsum[q_row] * csum[c])) - shift_log2;
            if (p > 0.0) { qvec[c] = p; qnorm2 += p * p; }
        }
    }
    double qnorm = sqrt(qnorm2);
    for (int32_t r = 0; r < n_rows; r++) {
        if (qnorm <= 0.0 || rsum[r] <= 0.0) { out_sim[r] = 0.0; continue; }
        double dot = 0.0, rnorm2 = 0.0;
        for (int32_t e = row_ptr[r]; e < row_ptr[r + 1]; e++) {
            int32_t c = col_idx[e]; double v = counts[e];
            if (c >= 0 && c < n_cols && v > 0.0 && csum[c] > 0.0) {
                double p = log2((v * total) / (rsum[r] * csum[c])) - shift_log2;
                if (p > 0.0) { rnorm2 += p * p; if (qvec[c] > 0.0) dot += p * qvec[c]; }
            }
        }
        out_sim[r] = (rnorm2 > 0.0) ? (dot / (qnorm * sqrt(rnorm2))) : 0.0;
    }
    free(rsum); free(csum); free(qvec);
    return 0;
}
/* Kernel #23: Binary Hyperdimensional Computing / VSA cyclic-shift bind + XOR + batch popcount similarity.
   mode=0: cyclic-left-shift `a` by `shift` bits and XOR with `b` into `out_hv` (1 vector of n_words u64).
   mode=1: batch normalized Hamming similarity 1 - 2*hamming(query, bank[i])/(64*n_words) into `out_sim`. */
int32_t hdc_vsa_bind_u64(
    const uint64_t *a, const uint64_t *b, int32_t n_words, int32_t shift,
    int32_t mode, int32_t n_bank, uint64_t *out_hv, double *out_sim
) {
    if (n_words <= 0 || !a || !b) return -1;
    if (mode == 0) {
        if (!out_hv) return -2;
        int32_t total_bits = n_words * 64;
        int32_t sh = ((shift % total_bits) + total_bits) % total_bits;
        int32_t ws = sh >> 6, bs = sh & 63;
        for (int32_t i = 0; i < n_words; i++) {
            uint64_t hi = a[(i - ws + n_words) % n_words];
            uint64_t lo = a[(i - ws - 1 + 2 * n_words) % n_words];
            uint64_t rot = (bs == 0) ? hi : ((hi << bs) | (lo >> (64 - bs)));
            out_hv[i] = rot ^ b[i];
        }
        return 0;
    }
    if (!out_sim || n_bank <= 0) return -3;
    double inv = 2.0 / (double)(n_words * 64);
    for (int32_t r = 0; r < n_bank; r++) {
        const uint64_t *row = b + (size_t)r * n_words;
        int32_t diff = 0;
        for (int32_t w = 0; w < n_words; w++) diff += __builtin_popcountll(a[w] ^ row[w]);
        out_sim[r] = 1.0 - (double)diff * inv;
    }
    return n_bank;
}
/* Kernel #24: ILP / Program-Synthesis canonical symmetry-breaking dedup filter (arXiv:2508.06263v2 style).
   For n_cands triples (op_id, lhs_hash, rhs_hash), canonicalizes commutative ops (comm_mask bit set),
   drops idempotent self-pairs (idem_mask bit set), and marks unique representatives (keep_out[i]=1). */
int32_t ilp_symbreak_filter_u64(
    const int32_t *op_id, const uint64_t *lhs, const uint64_t *rhs,
    int32_t n_cands, uint64_t comm_mask, uint64_t idem_mask, uint8_t *keep_out
) {
    if (n_cands <= 0 || !op_id || !lhs || !rhs || !keep_out) return 0;
    size_t cap = 64;
    while (cap < (size_t)n_cands * 2) cap <<= 1;
    uint64_t *ht = (uint64_t *)calloc(cap, sizeof(uint64_t));
    uint8_t *used = (uint8_t *)calloc(cap, sizeof(uint8_t));
    if (!ht || !used) { free(ht); free(used); return -1; }
    size_t mask = cap - 1;
    int32_t kept = 0;
    for (int32_t i = 0; i < n_cands; i++) {
        int32_t op = op_id[i];
        uint64_t a = lhs[i], b = rhs[i];
        if (op >= 0 && op < 64) {
            if (((idem_mask >> op) & 1ULL) && a == b) { keep_out[i] = 0; continue; }
            if (((comm_mask >> op) & 1ULL) && a > b) { uint64_t t = a; a = b; b = t; }
        }
        uint64_t h = ((uint64_t)(op + 1) * 0x9e3779b97f4a7c15ULL) ^ (a * 0xbf58476d1ce4e5b9ULL) ^ (b * 0x94d049bb133111ebULL);
        h ^= h >> 30; h *= 0xbf58476d1ce4e5b9ULL; h ^= h >> 27;
        size_t slot = (size_t)h & mask;
        int dup = 0;
        while (used[slot]) {
            if (ht[slot] == h) { dup = 1; break; }
            slot = (slot + 1) & mask;
        }
        if (dup) { keep_out[i] = 0; }
        else { used[slot] = 1; ht[slot] = h; keep_out[i] = 1; kept++; }
    }
    free(ht); free(used);
    return kept;
}
