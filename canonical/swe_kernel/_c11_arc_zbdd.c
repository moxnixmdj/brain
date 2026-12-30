/*
 * Pure C11 Zero-Weight Bitboard + Minato-ZBDD-Style Canonical DAG ARC Compiler.
 * Zero neural weights, zero task names, zero external dependencies (no `-lm`).
 *
 * Represents up to 30x30 grids as 10 color bitboards (15 x uint64_t = 960 bits/plane)
 * for fast bitwise dilation, hole-flooding, ray connection, D4 template matching,
 * symmetry completion, periodic repair, cellular fixpoints, subgrid/panel selection,
 * and OE-deduplicated compositional search.
 */
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define MAX_DIM 30
#define MAX_CELLS 900
#define BB_WORDS 15 /* 15 * 64 = 960 >= 900 bits */
#define MAX_PAIRS 12
#define MAX_TEST 8
#define MAX_SOLS 2
#define NAME_STRIDE 128

typedef struct {
    int h, w;
    uint8_t c[MAX_CELLS];
} Grid;

typedef struct {
    int h, w;
    uint64_t plane[10][BB_WORDS];
    uint64_t valid_mask[BB_WORDS];
} BitGrid;

typedef struct {
    int n_tr, n_te;
    Grid tr_in[MAX_PAIRS];
    Grid tr_out[MAX_PAIRS];
    Grid te_in[MAX_TEST];
    double deadline_ms;
    int n_sols;
    int sol_cost[MAX_SOLS];
    char sol_name[MAX_SOLS][NAME_STRIDE];
    Grid sol_te[MAX_SOLS][MAX_TEST];
} ZTask;

static double now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1000.0 + (double)ts.tv_nsec * 1e-6;
}

static inline int g_eq(const Grid *a, const Grid *b) {
    if (a->h != b->h || a->w != b->w) return 0;
    return memcmp(a->c, b->c, (size_t)(a->h * a->w)) == 0;
}

static inline int g_valid(const Grid *g) {
    return g->h >= 1 && g->h <= MAX_DIM && g->w >= 1 && g->w <= MAX_DIM;
}

static uint8_t g_bg(const Grid *g) {
    int cnt[10] = {0};
    int n = g->h * g->w;
    for (int i = 0; i < n; i++) {
        uint8_t v = g->c[i];
        if (v < 10) cnt[v]++;
    }
    if (cnt[0] * 5 >= n) return 0;
    int best = 0;
    for (int col = 1; col < 10; col++) {
        if (cnt[col] > cnt[best]) best = col;
    }
    return (uint8_t)best;
}

static inline void grid_to_bitgrid(const Grid *g, BitGrid *bg) {
    memset(bg, 0, sizeof(*bg));
    bg->h = g->h;
    bg->w = g->w;
    int n = g->h * g->w;
    for (int i = 0; i < n; i++) {
        int w = i >> 6;
        uint64_t b = 1ULL << (i & 63);
        bg->valid_mask[w] |= b;
        uint8_t v = g->c[i];
        if (v < 10) bg->plane[v][w] |= b;
    }
}

static inline void bitgrid_to_grid(const BitGrid *bg, Grid *g, uint8_t default_col) {
    g->h = bg->h;
    g->w = bg->w;
    int n = bg->h * bg->w;
    memset(g->c, default_col, (size_t)n);
    for (int i = 0; i < n; i++) {
        int w = i >> 6;
        uint64_t b = 1ULL << (i & 63);
        for (int col = 0; col < 10; col++) {
            if (bg->plane[col][w] & b) {
                g->c[i] = (uint8_t)col;
                break;
            }
        }
    }
}

static inline void bb_or(uint64_t *dst, const uint64_t *a, const uint64_t *b) {
    for (int i = 0; i < BB_WORDS; i++) dst[i] = a[i] | b[i];
}

static inline void bb_and(uint64_t *dst, const uint64_t *a, const uint64_t *b) {
    for (int i = 0; i < BB_WORDS; i++) dst[i] = a[i] & b[i];
}

static inline void bb_andnot(uint64_t *dst, const uint64_t *a, const uint64_t *b) {
    for (int i = 0; i < BB_WORDS; i++) dst[i] = a[i] & ~b[i];
}

static inline int bb_popcnt(const uint64_t *a) {
    int s = 0;
    for (int i = 0; i < BB_WORDS; i++) s += __builtin_popcountll(a[i]);
    return s;
}

static inline int bb_get(const uint64_t *a, int idx) {
    return (int)((a[idx >> 6] >> (idx & 63)) & 1ULL);
}

static inline void bb_set(uint64_t *a, int idx) {
    a[idx >> 6] |= (1ULL << (idx & 63));
}

static void bb_dilate4(const uint64_t *src, uint64_t *dst, int h, int w) {
    memcpy(dst, src, sizeof(uint64_t) * BB_WORDS);
    for (int r = 0; r < h; r++) {
        int row = r * w;
        for (int c = 0; c < w; c++) {
            int idx = row + c;
            if (!bb_get(src, idx)) continue;
            if (r > 0) bb_set(dst, idx - w);
            if (r + 1 < h) bb_set(dst, idx + w);
            if (c > 0) bb_set(dst, idx - 1);
            if (c + 1 < w) bb_set(dst, idx + 1);
        }
    }
}

static uint64_t hash_gridset(const Grid *gs, int n) {
    uint64_t h = 14695981039346656037ULL;
    for (int k = 0; k < n; k++) {
        h ^= (uint64_t)gs[k].h * 0x9e3779b97f4a7c15ULL;
        h *= 1099511628211ULL;
        h ^= (uint64_t)gs[k].w * 0xbf58476d1ce4e5b9ULL;
        h *= 1099511628211ULL;
        int sz = gs[k].h * gs[k].w;
        for (int i = 0; i < sz; i++) {
            h ^= (uint64_t)gs[k].c[i];
            h *= 1099511628211ULL;
        }
    }
    return h;
}

static void record_sol(ZTask *t, const char *name, int cost, const Grid te_pred[MAX_TEST]) {
    for (int s = 0; s < t->n_sols; s++) {
        int same = 1;
        for (int i = 0; i < t->n_te; i++) {
            if (!g_eq(&t->sol_te[s][i], &te_pred[i])) { same = 0; break; }
        }
        if (same) {
            if (cost < t->sol_cost[s]) {
                t->sol_cost[s] = cost;
                snprintf(t->sol_name[s], NAME_STRIDE, "%s", name);
                /* Keep solutions sorted by ascending MDL cost */
                while (s > 0 && t->sol_cost[s] < t->sol_cost[s - 1]) {
                    int tc = t->sol_cost[s - 1];
                    char tn[NAME_STRIDE];
                    memcpy(tn, t->sol_name[s - 1], NAME_STRIDE);
                    t->sol_cost[s - 1] = t->sol_cost[s];
                    memcpy(t->sol_name[s - 1], t->sol_name[s], NAME_STRIDE);
                    t->sol_cost[s] = tc;
                    memcpy(t->sol_name[s], tn, NAME_STRIDE);
                    for (int i = 0; i < t->n_te; i++) {
                        Grid tg = t->sol_te[s - 1][i];
                        t->sol_te[s - 1][i] = t->sol_te[s][i];
                        t->sol_te[s][i] = tg;
                    }
                    s--;
                }
            }
            return;
        }
    }
    int inserted_at = -1;
    if (t->n_sols < MAX_SOLS) {
        int idx = t->n_sols++;
        t->sol_cost[idx] = cost;
        snprintf(t->sol_name[idx], NAME_STRIDE, "%s", name);
        for (int i = 0; i < t->n_te; i++) t->sol_te[idx][i] = te_pred[i];
        inserted_at = idx;
    } else {
        int worst = 0;
        for (int s = 1; s < MAX_SOLS; s++) {
            if (t->sol_cost[s] > t->sol_cost[worst]) worst = s;
        }
        if (cost < t->sol_cost[worst]) {
            t->sol_cost[worst] = cost;
            snprintf(t->sol_name[worst], NAME_STRIDE, "%s", name);
            for (int i = 0; i < t->n_te; i++) t->sol_te[worst][i] = te_pred[i];
            inserted_at = worst;
        }
    }
    if (inserted_at > 0) {
        int s = inserted_at;
        while (s > 0 && t->sol_cost[s] < t->sol_cost[s - 1]) {
            int tc = t->sol_cost[s - 1];
            char tn[NAME_STRIDE];
            memcpy(tn, t->sol_name[s - 1], NAME_STRIDE);
            t->sol_cost[s - 1] = t->sol_cost[s];
            memcpy(t->sol_name[s - 1], t->sol_name[s], NAME_STRIDE);
            t->sol_cost[s] = tc;
            memcpy(t->sol_name[s], tn, NAME_STRIDE);
            for (int i = 0; i < t->n_te; i++) {
                Grid tg = t->sol_te[s - 1][i];
                t->sol_te[s - 1][i] = t->sol_te[s][i];
                t->sol_te[s][i] = tg;
            }
            s--;
        }
    }
}

/* Check functional color bijection from predicted train grids to target train grids */
static int check_with_color_map(
    const Grid *preds, const Grid *targets, int n_tr,
    int out_map[10], int *used_map
) {
    for (int i = 0; i < 10; i++) out_map[i] = -1;
    int used_t[10] = {0};
    int exact = 1;
    for (int k = 0; k < n_tr; k++) {
        if (preds[k].h != targets[k].h || preds[k].w != targets[k].w) return 0;
        int sz = preds[k].h * preds[k].w;
        for (int i = 0; i < sz; i++) {
            uint8_t p = preds[k].c[i], y = targets[k].c[i];
            if (p >= 10 || y >= 10) return 0;
            if (p != y) exact = 0;
            if (out_map[p] == -1) {
                if (used_t[y]) return 0;
                out_map[p] = y;
                used_t[y] = 1;
            } else if (out_map[p] != y) {
                return 0;
            }
        }
    }
    *used_map = !exact;
    for (int i = 0; i < 10; i++) if (out_map[i] == -1) out_map[i] = i;
    return 1;
}

static void apply_cmap(Grid *g, const int cmap[10]) {
    int sz = g->h * g->w;
    for (int i = 0; i < sz; i++) {
        if (g->c[i] < 10) g->c[i] = (uint8_t)cmap[g->c[i]];
    }
}

typedef int (*SingleGridOp)(const Grid *in, Grid *out, int param);

static int cmap_valid_for_test(const Grid tr_p[], int n_tr, const Grid te_p[], int n_te, int used_map) {
    if (!used_map) return 1;
    uint8_t seen[10] = {0};
    int n_seen = 0;
    int all_1x1 = 1;
    for (int k = 0; k < n_tr; k++) {
        if (tr_p[k].h != 1 || tr_p[k].w != 1) all_1x1 = 0;
        int sz = tr_p[k].h * tr_p[k].w;
        for (int i = 0; i < sz; i++) {
            uint8_t v = tr_p[k].c[i];
            if (v < 10 && !seen[v]) { seen[v] = 1; n_seen++; }
        }
    }
    /* Reject underdetermined global color remaps on 1x1 outputs or single-color grids */
    if (all_1x1 || n_seen < 2) return 0;
    for (int k = 0; k < n_te; k++) {
        int sz = te_p[k].h * te_p[k].w;
        for (int i = 0; i < sz; i++) {
            uint8_t v = te_p[k].c[i];
            if (v < 10 && !seen[v]) return 0;
        }
    }
    return 1;
}

static int verify_op(ZTask *t, const char *name, int cost, SingleGridOp op, int param) {
    Grid tr_p[MAX_PAIRS];
    for (int k = 0; k < t->n_tr; k++) {
        if (!op(&t->tr_in[k], &tr_p[k], param) || !g_valid(&tr_p[k])) return 0;
    }
    int cmap[10], used_map = 0;
    if (!check_with_color_map(tr_p, t->tr_out, t->n_tr, cmap, &used_map)) return 0;
    /* Fixed-color ops (fill_holes_1..9) already enumerate colors 1..9: disallow double-remap +cmap */
    if (used_map && strncmp(name, "fill_holes_", 11) == 0 && strcmp(name, "fill_holes_enc") != 0) return 0;
    Grid te_p[MAX_TEST];
    for (int k = 0; k < t->n_te; k++) {
        if (!op(&t->te_in[k], &te_p[k], param) || !g_valid(&te_p[k])) return 0;
    }
    if (!cmap_valid_for_test(tr_p, t->n_tr, te_p, t->n_te, used_map)) return 0;
    if (used_map) {
        for (int k = 0; k < t->n_te; k++) apply_cmap(&te_p[k], cmap);
    }
    char nm[NAME_STRIDE];
    if (used_map) snprintf(nm, NAME_STRIDE, "%s+cmap", name);
    else snprintf(nm, NAME_STRIDE, "%s", name);
    record_sol(t, nm, cost + (used_map ? 2 : 0), te_p);
    return 1;
}

/* ---------- Bitboard Family 1: Flood-Enclosed Holes & Interior Fill ---------- */
/* param: 0=fill with enclosing color, 1..9=fill with fixed color param, 10=keep only holes */
static int op_fill_enclosed_holes(const Grid *in, Grid *out, int param) {
    int h = in->h, w = in->w;
    if (h < 3 || w < 3) return 0;
    uint8_t bg = g_bg(in);
    uint64_t bg_mask[BB_WORDS] = {0};
    uint64_t ext_reach[BB_WORDS] = {0};
    int n = h * w;
    for (int r = 0; r < h; r++) {
        for (int c = 0; c < w; c++) {
            int idx = r * w + c;
            if (in->c[idx] == bg) {
                bb_set(bg_mask, idx);
                if (r == 0 || r == h - 1 || c == 0 || c == w - 1) bb_set(ext_reach, idx);
            }
        }
    }
    uint64_t next[BB_WORDS];
    for (int step = 0; step < h * w; step++) {
        bb_dilate4(ext_reach, next, h, w);
        bb_and(next, next, bg_mask);
        if (memcmp(next, ext_reach, sizeof(next)) == 0) break;
        memcpy(ext_reach, next, sizeof(next));
    }
    uint64_t holes[BB_WORDS];
    bb_andnot(holes, bg_mask, ext_reach);
    if (bb_popcnt(holes) == 0) return 0;

    *out = *in;
    if (param == 10) {
        memset(out->c, bg, (size_t)n);
        for (int i = 0; i < n; i++) if (bb_get(holes, i)) out->c[i] = 1;
        return 1;
    }
    if (param >= 1 && param <= 9) {
        for (int i = 0; i < n; i++) if (bb_get(holes, i)) out->c[i] = (uint8_t)param;
        return 1;
    }
    /* param == 0: fill each hole cell via nearest enclosing non-bg color */
    uint8_t hole_col[MAX_CELLS];
    memset(hole_col, 255, (size_t)n);
    int changed = 1;
    while (changed) {
        changed = 0;
        for (int r = 0; r < h; r++) {
            for (int c = 0; c < w; c++) {
                int idx = r * w + c;
                if (!bb_get(holes, idx) || hole_col[idx] != 255) continue;
                int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
                for (int d = 0; d < 4; d++) {
                    int nr = r + dr[d], nc = c + dc[d];
                    if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                    int nidx = nr * w + nc;
                    if (in->c[nidx] != bg) { hole_col[idx] = in->c[nidx]; changed = 1; break; }
                    if (hole_col[nidx] != 255) { hole_col[idx] = hole_col[nidx]; changed = 1; break; }
                }
            }
        }
    }
    for (int i = 0; i < n; i++) {
        if (bb_get(holes, i) && hole_col[i] != 255) out->c[i] = hole_col[i];
    }
    return 1;
}

/* ---------- Bitboard Family 2: Symmetry Completion (H, V, Rot180, Diag, AntiDiag) ---------- */
/* param: bitmask bit0=H, bit1=V, bit2=Rot180, bit3=Diag(T), bit4=AntiDiag; +32 = fg-bbox centered */
static void sym_apply_cell(int r, int c, int h, int w, int mode, int *or_, int *oc) {
    if (mode == 0) { *or_ = r; *oc = w - 1 - c; }
    else if (mode == 1) { *or_ = h - 1 - r; *oc = c; }
    else if (mode == 2) { *or_ = h - 1 - r; *oc = w - 1 - c; }
    else if (mode == 3) { *or_ = c; *oc = r; }
    else { *or_ = w - 1 - c; *oc = h - 1 - r; }
}

static int op_symmetry_complete(const Grid *in, Grid *out, int param) {
    int h = in->h, w = in->w;
    uint8_t bg = g_bg(in);
    int bbox_mode = (param & 32) != 0;
    int mask = param & 31;
    int r0 = 0, r1 = h - 1, c0 = 0, c1 = w - 1;
    if (bbox_mode) {
        r0 = h; r1 = -1; c0 = w; c1 = -1;
        for (int r = 0; r < h; r++) {
            for (int c = 0; c < w; c++) {
                if (in->c[r * w + c] != bg) {
                    if (r < r0) r0 = r;
                    if (r > r1) r1 = r;
                    if (c < c0) c0 = c;
                    if (c > c1) c1 = c;
                }
            }
        }
        if (r1 < r0 || c1 < c0) return 0;
    }
    int bh = r1 - r0 + 1, bw = c1 - c0 + 1;
    *out = *in;
    int changed = 0;
    int n_passes = (mask & 4) ? 3 : 1;
    for (int pass = 0; pass < n_passes; pass++) {
        Grid cur = *out;
        for (int m = 0; m < 5; m++) {
            if (!(mask & (1 << m))) continue;
            if ((m == 3 || m == 4) && bh != bw) continue;
            for (int r = r0; r <= r1; r++) {
                for (int c = c0; c <= c1; c++) {
                    uint8_t v = cur.c[r * w + c];
                    if (v == bg) continue;
                    int tr = 0, tc = 0;
                    sym_apply_cell(r - r0, c - c0, bh, bw, m, &tr, &tc);
                    tr += r0; tc += c0;
                    if (tr >= 0 && tr < h && tc >= 0 && tc < w && out->c[tr * w + tc] == bg) {
                        out->c[tr * w + tc] = v;
                        changed = 1;
                    }
                }
            }
        }
    }
    return changed;
}

/* ---------- Bitboard Family 3: Occlusion / Noise Repair via 2D Periodicity or Mirror Majority ---------- */
/* Automatically repairs a corrupted/occluded color `occ` (e.g. a mask square) using inferred 2D period or H/V/D4 symmetry! */
static int op_repair_occluded_by_period_or_sym(const Grid *in, Grid *out, int param) {
    /* param: 0 = infer occluded color from modal border/compact block; 1..9 = explicit occluded color; -1 = repair bg holes inside fg */
    int h = in->h, w = in->w;
    uint8_t bg = g_bg(in);
    int n = h * w;
    uint8_t occ = 255;
    if (param >= 0 && param <= 9) {
        occ = (uint8_t)param;
    } else {
        /* Pick a non-bg color that forms a solid rectangle or minor color */
        int cnt[10] = {0};
        for (int i = 0; i < n; i++) if (in->c[i] < 10) cnt[in->c[i]]++;
        int best_c = -1, best_rect_score = -1;
        for (int col = 0; col < 10; col++) {
            if (col == bg || cnt[col] < 4) continue;
            int r0 = h, r1 = -1, c0 = w, c1 = -1;
            for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                if (in->c[r * w + c] == col) {
                    if (r < r0) r0 = r; if (r > r1) r1 = r;
                    if (c < c0) c0 = c; if (c > c1) c1 = c;
                }
            }
            int area = (r1 - r0 + 1) * (c1 - c0 + 1);
            if (area == cnt[col] && area > best_rect_score) {
                best_rect_score = area;
                best_c = col;
            }
        }
        if (best_c < 0) return 0;
        occ = (uint8_t)best_c;
    }

    /* Try exact 2D period (pr, pc) on all cells != occ */
    for (int pr = 1; pr <= (h / 2 < 15 ? h / 2 : 15); pr++) {
        for (int pc = 1; pc <= (w / 2 < 15 ? w / 2 : 15); pc++) {
            if (pr == 1 && pc == 1) continue;
            int ok = 1;
            uint8_t tile[15][15];
            memset(tile, 255, sizeof(tile));
            for (int r = 0; r < h && ok; r++) {
                for (int c = 0; c < w; c++) {
                    uint8_t v = in->c[r * w + c];
                    if (v == occ) continue;
                    uint8_t *slot = &tile[r % pr][c % pc];
                    if (*slot == 255) *slot = v;
                    else if (*slot != v) { ok = 0; break; }
                }
            }
            if (!ok) continue;
            int filled_all = 1;
            *out = *in;
            for (int r = 0; r < h; r++) {
                for (int c = 0; c < w; c++) {
                    if (in->c[r * w + c] == occ) {
                        uint8_t tv = tile[r % pr][c % pc];
                        if (tv == 255) { filled_all = 0; break; }
                        out->c[r * w + c] = tv;
                    }
                }
                if (!filled_all) break;
            }
            if (filled_all) return 1;
        }
    }

    /* Fallback: infer by D4 symmetry consistency on non-occ cells */
    for (int mode = 0; mode < 5; mode++) {
        if ((mode == 3 || mode == 4) && h != w) continue;
        int ok = 1, any_fix = 0;
        *out = *in;
        for (int r = 0; r < h && ok; r++) {
            for (int c = 0; c < w; c++) {
                uint8_t v = in->c[r * w + c];
                int tr = 0, tc = 0;
                sym_apply_cell(r, c, h, w, mode, &tr, &tc);
                uint8_t tv = in->c[tr * w + tc];
                if (v != occ && tv != occ && v != tv) { ok = 0; break; }
                if (v == occ && tv != occ) { out->c[r * w + c] = tv; any_fix = 1; }
            }
        }
        if (ok && any_fix) return 1;
    }
    return 0;
}

/* ---------- Bitboard Family 4: Same-Color Line-of-Sight Ray Connection ---------- */
/* param: bit0=horiz, bit1=vert, bit2=diag; mode=(param>>3): 0=paint with endpoint col over bg, 1=paint over any except endpoint */
static int op_connect_same_color(const Grid *in, Grid *out, int param) {
    int h = in->h, w = in->w;
    uint8_t bg = g_bg(in);
    int dirs_mask = param & 7;
    int over_any = (param >> 3) & 1;
    *out = *in;
    int changed = 0;

    if (dirs_mask & 1) { /* horizontal */
        for (int r = 0; r < h; r++) {
            int last_c[10];
            for (int k = 0; k < 10; k++) last_c[k] = -1;
            for (int c = 0; c < w; c++) {
                uint8_t v = in->c[r * w + c];
                if (v != bg && v < 10) {
                    if (last_c[v] >= 0 && last_c[v] + 1 < c) {
                        int clear = 1;
                        if (!over_any) {
                            for (int cc = last_c[v] + 1; cc < c; cc++) {
                                if (in->c[r * w + cc] != bg) { clear = 0; break; }
                            }
                        }
                        if (clear) {
                            for (int cc = last_c[v] + 1; cc < c; cc++) {
                                if (out->c[r * w + cc] == bg) { out->c[r * w + cc] = v; changed = 1; }
                            }
                        }
                    }
                    last_c[v] = c;
                }
            }
        }
    }
    if (dirs_mask & 2) { /* vertical */
        for (int c = 0; c < w; c++) {
            int last_r[10];
            for (int k = 0; k < 10; k++) last_r[k] = -1;
            for (int r = 0; r < h; r++) {
                uint8_t v = in->c[r * w + c];
                if (v != bg && v < 10) {
                    if (last_r[v] >= 0 && last_r[v] + 1 < r) {
                        int clear = 1;
                        if (!over_any) {
                            for (int rr = last_r[v] + 1; rr < r; rr++) {
                                if (in->c[rr * w + c] != bg) { clear = 0; break; }
                            }
                        }
                        if (clear) {
                            for (int rr = last_r[v] + 1; rr < r; rr++) {
                                if (out->c[rr * w + c] == bg) { out->c[rr * w + c] = v; changed = 1; }
                            }
                        }
                    }
                    last_r[v] = r;
                }
            }
        }
    }
    if (dirs_mask & 4) { /* diagonals */
        int drs[2] = {1, 1}, dcs[2] = {1, -1};
        for (int d = 0; d < 2; d++) {
            for (int r = 0; r < h; r++) {
                for (int c = 0; c < w; c++) {
                    uint8_t v = in->c[r * w + c];
                    if (v == bg || v >= 10) continue;
                    int nr = r + drs[d], nc = c + dcs[d];
                    while (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                        uint8_t nv = in->c[nr * w + nc];
                        if (nv == v) {
                            int sr = r + drs[d], sc = c + dcs[d];
                            while (sr != nr || sc != nc) {
                                if (out->c[sr * w + sc] == bg) { out->c[sr * w + sc] = v; changed = 1; }
                                sr += drs[d]; sc += dcs[d];
                            }
                            break;
                        }
                        if (!over_any && nv != bg) break;
                        nr += drs[d]; nc += dcs[d];
                    }
                }
            }
        }
    }
    return changed;
}

/* ---------- Bitboard Family 5: Row/Col Span & Bounding-Box Fill ---------- */
/* param: 0=per-color bbox fill over bg, 1=global fg bbox fill over bg, 2=per-color bbox border */
static int op_bbox_fill(const Grid *in, Grid *out, int param) {
    int h = in->h, w = in->w;
    uint8_t bg = g_bg(in);
    *out = *in;
    int changed = 0;
    if (param == 1) {
        int r0 = h, r1 = -1, c0 = w, c1 = -1;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
            if (in->c[r * w + c] != bg) {
                if (r < r0) r0 = r; if (r > r1) r1 = r;
                if (c < c0) c0 = c; if (c > c1) c1 = c;
            }
        }
        if (r1 < r0) return 0;
        int cnt[10] = {0}, best = 1;
        for (int i = 0; i < h * w; i++) if (in->c[i] != bg && in->c[i] < 10) cnt[in->c[i]]++;
        for (int k = 0; k < 10; k++) if (cnt[k] > cnt[best]) best = k;
        for (int r = r0; r <= r1; r++) for (int c = c0; c <= c1; c++) {
            if (out->c[r * w + c] == bg) { out->c[r * w + c] = (uint8_t)best; changed = 1; }
        }
        return changed;
    }
    for (int col = 0; col < 10; col++) {
        if (col == bg) continue;
        int r0 = h, r1 = -1, c0 = w, c1 = -1, cnt = 0;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
            if (in->c[r * w + c] == col) {
                cnt++;
                if (r < r0) r0 = r; if (r > r1) r1 = r;
                if (c < c0) c0 = c; if (c > c1) c1 = c;
            }
        }
        if (cnt < 2) continue;
        for (int r = r0; r <= r1; r++) for (int c = c0; c <= c1; c++) {
            if (param == 2 && !(r == r0 || r == r1 || c == c0 || c == c1)) continue;
            if (out->c[r * w + c] == bg) { out->c[r * w + c] = (uint8_t)col; changed = 1; }
        }
    }
    return changed;
}

/* ---------- Bitboard Family 6: Bitwise Gravity & Border-Erosion / Hollow ---------- */
/* param: 0=down, 1=up, 2=left, 3=right, 4=hollow interior, 5=crop fg bbox */
static int op_geom_and_gravity(const Grid *in, Grid *out, int param) {
    int h = in->h, w = in->w;
    uint8_t bg = g_bg(in);
    if (param >= 0 && param <= 3) {
        *out = *in;
        memset(out->c, bg, (size_t)(h * w));
        int changed = 0;
        if (param == 0 || param == 1) { /* down or up */
            for (int c = 0; c < w; c++) {
                int wr = (param == 0) ? (h - 1) : 0;
                int step = (param == 0) ? -1 : 1;
                int r_start = (param == 0) ? (h - 1) : 0;
                for (int k = 0; k < h; k++) {
                    int r = r_start + k * step;
                    uint8_t v = in->c[r * w + c];
                    if (v != bg) {
                        out->c[wr * w + c] = v;
                        if (wr != r) changed = 1;
                        wr += step;
                    }
                }
            }
        } else { /* left or right */
            for (int r = 0; r < h; r++) {
                int wc = (param == 3) ? (w - 1) : 0;
                int step = (param == 3) ? -1 : 1;
                int c_start = (param == 3) ? (w - 1) : 0;
                for (int k = 0; k < w; k++) {
                    int c = c_start + k * step;
                    uint8_t v = in->c[r * w + c];
                    if (v != bg) {
                        out->c[r * w + wc] = v;
                        if (wc != c) changed = 1;
                        wc += step;
                    }
                }
            }
        }
        return changed;
    }
    if (param == 4) { /* hollow interior of same-color 4-conn */
        *out = *in;
        int changed = 0;
        for (int r = 1; r < h - 1; r++) {
            for (int c = 1; c < w - 1; c++) {
                uint8_t v = in->c[r * w + c];
                if (v == bg) continue;
                if (in->c[(r - 1) * w + c] == v && in->c[(r + 1) * w + c] == v &&
                    in->c[r * w + c - 1] == v && in->c[r * w + c + 1] == v) {
                    out->c[r * w + c] = bg;
                    changed = 1;
                }
            }
        }
        return changed;
    }
    if (param == 5) { /* crop fg bbox */
        int r0 = h, r1 = -1, c0 = w, c1 = -1;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
            if (in->c[r * w + c] != bg) {
                if (r < r0) r0 = r; if (r > r1) r1 = r;
                if (c < c0) c0 = c; if (c > c1) c1 = c;
            }
        }
        if (r1 < r0 || (r0 == 0 && r1 == h - 1 && c0 == 0 && c1 == w - 1)) return 0;
        out->h = r1 - r0 + 1;
        out->w = c1 - c0 + 1;
        for (int r = r0; r <= r1; r++) {
            for (int c = c0; c <= c1; c++) {
                out->c[(r - r0) * out->w + (c - c0)] = in->c[r * w + c];
            }
        }
        return 1;
    }
    return 0;
}

/* ---------- Bitboard Family 7: 4-Conn Object Extraction & Selection / Crop ---------- */
typedef struct {
    int n_cells;
    int r0, c0, r1, c1;
    uint8_t color;
    uint16_t cells[MAX_CELLS];
    int holes;
    int color_count;
} ObjInfo;

static int extract_objs_conn(const Grid *g, int same_color, int conn8, ObjInfo objs[128]) {
    int h = g->h, w = g->w, n = h * w;
    uint8_t bg = g_bg(g);
    uint8_t seen[MAX_CELLS] = {0};
    uint16_t queue[MAX_CELLS];
    int n_objs = 0;
    for (int i = 0; i < n && n_objs < 128; i++) {
        if (seen[i] || g->c[i] == bg) continue;
        uint8_t col0 = g->c[i];
        int qh = 0, qt = 0;
        queue[qt++] = (uint16_t)i;
        seen[i] = 1;
        ObjInfo *o = &objs[n_objs++];
        o->n_cells = 0;
        o->r0 = h; o->r1 = -1; o->c0 = w; o->c1 = -1;
        o->color = col0;
        int col_mask = 0;
        while (qh < qt) {
            int cur = queue[qh++];
            int r = cur / w, c = cur % w;
            o->cells[o->n_cells++] = (uint16_t)cur;
            if (g->c[cur] < 10) col_mask |= (1 << g->c[cur]);
            if (r < o->r0) o->r0 = r; if (r > o->r1) o->r1 = r;
            if (c < o->c0) o->c0 = c; if (c > o->c1) o->c1 = c;
            static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
            static const int dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};
            int n_dirs = conn8 ? 8 : 4;
            for (int d = 0; d < n_dirs; d++) {
                int nr = r + dr8[d], nc = c + dc8[d];
                if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                int ni = nr * w + nc;
                if (seen[ni] || g->c[ni] == bg) continue;
                if (same_color && g->c[ni] != col0) continue;
                seen[ni] = 1;
                queue[qt++] = (uint16_t)ni;
            }
        }
        o->color_count = __builtin_popcount((unsigned)col_mask);
        /* Count enclosed bg cells inside bbox as proxy for holes */
        int bh = o->r1 - o->r0 + 1, bw = o->c1 - o->c0 + 1;
        o->holes = bh * bw - o->n_cells;
    }
    return n_objs;
}

static int extract_objs(const Grid *g, int same_color, ObjInfo objs[128]) {
    return extract_objs_conn(g, same_color, 0, objs);
}

/* Crop or isolate object by selector:
 * sel = 0: largest, 1: smallest, 2: most_colors, 3: fewest_colors, 4: most_holes, 5: unique_area, 6: unique_color
 * mode = (param >> 4): 0=crop bbox, 1=keep in-place on bg
 */
static int op_select_object(const Grid *in, Grid *out, int param) {
    int same_color = (param & 8) != 0;
    int sel = param & 7;
    int inplace = (param >> 4) & 1;
    ObjInfo objs[128];
    int n_objs = extract_objs(in, same_color, objs);
    if (n_objs < 2) return 0;

    int chosen = -1;
    if (sel == 0) {
        chosen = 0;
        for (int i = 1; i < n_objs; i++) if (objs[i].n_cells > objs[chosen].n_cells) chosen = i;
        int ties = 0;
        for (int i = 0; i < n_objs; i++) if (objs[i].n_cells == objs[chosen].n_cells) ties++;
        if (ties > 1) chosen = -1;
    } else if (sel == 1) {
        chosen = 0;
        for (int i = 1; i < n_objs; i++) if (objs[i].n_cells < objs[chosen].n_cells) chosen = i;
        int ties = 0;
        for (int i = 0; i < n_objs; i++) if (objs[i].n_cells == objs[chosen].n_cells) ties++;
        if (ties > 1) chosen = -1;
    } else if (sel == 2) {
        chosen = 0;
        for (int i = 1; i < n_objs; i++) if (objs[i].color_count > objs[chosen].color_count) chosen = i;
        int ties = 0;
        for (int i = 0; i < n_objs; i++) if (objs[i].color_count == objs[chosen].color_count) ties++;
        if (ties > 1) chosen = -1;
    } else if (sel == 3) {
        chosen = 0;
        for (int i = 1; i < n_objs; i++) if (objs[i].color_count < objs[chosen].color_count) chosen = i;
        int ties = 0;
        for (int i = 0; i < n_objs; i++) if (objs[i].color_count == objs[chosen].color_count) ties++;
        if (ties > 1) chosen = -1;
    } else if (sel == 4) {
        chosen = 0;
        for (int i = 1; i < n_objs; i++) if (objs[i].holes > objs[chosen].holes) chosen = i;
        int ties = 0;
        for (int i = 0; i < n_objs; i++) if (objs[i].holes == objs[chosen].holes) ties++;
        if (ties > 1) chosen = -1;
    } else if (sel == 5) {
        for (int i = 0; i < n_objs; i++) {
            int cnt = 0;
            for (int j = 0; j < n_objs; j++) if (objs[j].n_cells == objs[i].n_cells) cnt++;
            if (cnt == 1) { chosen = i; break; }
        }
    } else if (sel == 6) {
        for (int i = 0; i < n_objs; i++) {
            int cnt = 0;
            for (int j = 0; j < n_objs; j++) if (objs[j].color == objs[i].color) cnt++;
            if (cnt == 1) { chosen = i; break; }
        }
    }
    if (chosen < 0) return 0;
    ObjInfo *o = &objs[chosen];
    int w = in->w;
    uint8_t bg = g_bg(in);
    if (inplace) {
        out->h = in->h; out->w = in->w;
        memset(out->c, bg, (size_t)(out->h * out->w));
        for (int k = 0; k < o->n_cells; k++) {
            int idx = o->cells[k];
            out->c[idx] = in->c[idx];
        }
        return 1;
    }
    int oh = o->r1 - o->r0 + 1, ow = o->c1 - o->c0 + 1;
    out->h = oh; out->w = ow;
    memset(out->c, bg, (size_t)(oh * ow));
    for (int k = 0; k < o->n_cells; k++) {
        int idx = o->cells[k];
        int r = idx / w, c = idx % w;
        out->c[(r - o->r0) * ow + (c - o->c0)] = in->c[idx];
    }
    return 1;
}

/* ---------- Bitboard Family 8: Divider-Lattice Split & Subgrid Tile Algebra ---------- */
/* Splits grid into r_bands x c_bands along uniform divider rows/cols, then selects or combines tiles */
static int split_divider_tiles(
    const Grid *in, Grid tiles[36], int *out_rows, int *out_cols, uint8_t *div_col_out
) {
    int h = in->h, w = in->w;
    uint8_t bg = g_bg(in);
    int r_sep[MAX_DIM], c_sep[MAX_DIM], n_rs = 0, n_cs = 0;
    uint8_t dcol = 255;
    for (int r = 0; r < h; r++) {
        uint8_t c0 = in->c[r * w];
        if (c0 == bg) continue;
        int same = 1;
        for (int c = 1; c < w; c++) if (in->c[r * w + c] != c0) { same = 0; break; }
        if (same) { r_sep[n_rs++] = r; dcol = c0; }
    }
    for (int c = 0; c < w; c++) {
        uint8_t r0 = in->c[c];
        if (r0 == bg) continue;
        int same = 1;
        for (int r = 1; r < h; r++) if (in->c[r * w + c] != r0) { same = 0; break; }
        if (same) { c_sep[n_cs++] = c; dcol = r0; }
    }
    if (n_rs == 0 && n_cs == 0) return 0;

    int rs[16], re[16], cs[16], ce[16], nr = 0, nc = 0;
    int prev = 0;
    for (int i = 0; i < n_rs && nr < 15; i++) {
        if (r_sep[i] > prev) { rs[nr] = prev; re[nr] = r_sep[i]; nr++; }
        prev = r_sep[i] + 1;
    }
    if (prev < h && nr < 15) { rs[nr] = prev; re[nr] = h; nr++; }
    prev = 0;
    for (int i = 0; i < n_cs && nc < 15; i++) {
        if (c_sep[i] > prev) { cs[nc] = prev; ce[nc] = c_sep[i]; nc++; }
        prev = c_sep[i] + 1;
    }
    if (prev < w && nc < 15) { cs[nc] = prev; ce[nc] = w; nc++; }
    if (nr * nc < 2 || nr * nc > 36) return 0;

    int th = re[0] - rs[0], tw = ce[0] - cs[0];
    for (int rr = 0; rr < nr; rr++) if (re[rr] - rs[rr] != th) return 0;
    for (int cc = 0; cc < nc; cc++) if (ce[cc] - cs[cc] != tw) return 0;

    for (int rr = 0; rr < nr; rr++) {
        for (int cc = 0; cc < nc; cc++) {
            Grid *tg = &tiles[rr * nc + cc];
            tg->h = th; tg->w = tw;
            for (int r = 0; r < th; r++) {
                for (int c = 0; c < tw; c++) {
                    tg->c[r * tw + c] = in->c[(rs[rr] + r) * w + (cs[cc] + c)];
                }
            }
        }
    }
    *out_rows = nr; *out_cols = nc; *div_col_out = dcol;
    return nr * nc;
}

/* param: 0=unique_tile, 1=majority_tile, 2=most_nz, 3=fewest_nz, 4=OR_tiles, 5=AND_tiles, 6=XOR_tiles */
static int op_divider_tile_reduce(const Grid *in, Grid *out, int param) {
    Grid tiles[36];
    int nr = 0, nc = 0;
    uint8_t dcol = 0;
    int nt = split_divider_tiles(in, tiles, &nr, &nc, &dcol);
    if (nt < 2) return 0;
    int th = tiles[0].h, tw = tiles[0].w, sz = th * tw;
    uint8_t bg = g_bg(in);

    if (param == 0 || param == 1) {
        int counts[36] = {0};
        for (int i = 0; i < nt; i++) {
            for (int j = 0; j < nt; j++) if (g_eq(&tiles[i], &tiles[j])) counts[i]++;
        }
        int pick = -1;
        if (param == 0) {
            for (int i = 0; i < nt; i++) if (counts[i] == 1) { pick = i; break; }
        } else {
            pick = 0;
            for (int i = 1; i < nt; i++) if (counts[i] > counts[pick]) pick = i;
        }
        if (pick < 0) return 0;
        *out = tiles[pick];
        return 1;
    }
    if (param == 2 || param == 3) {
        int nz[36] = {0};
        for (int i = 0; i < nt; i++) {
            for (int p = 0; p < sz; p++) if (tiles[i].c[p] != bg) nz[i]++;
        }
        int pick = 0;
        for (int i = 1; i < nt; i++) {
            if ((param == 2 && nz[i] > nz[pick]) || (param == 3 && nz[i] < nz[pick])) pick = i;
        }
        *out = tiles[pick];
        return 1;
    }
    out->h = th; out->w = tw;
    for (int p = 0; p < sz; p++) {
        int nz_cnt = 0;
        uint8_t first_nz = bg;
        for (int i = 0; i < nt; i++) {
            if (tiles[i].c[p] != bg) {
                if (first_nz == bg) first_nz = tiles[i].c[p];
                nz_cnt++;
            }
        }
        if (param == 4) out->c[p] = (nz_cnt >= 1) ? first_nz : bg;
        else if (param == 5) out->c[p] = (nz_cnt == nt) ? first_nz : bg;
        else out->c[p] = (nz_cnt == 1) ? first_nz : bg;
    }
    return 1;
}

/* ---------- Bitboard Family 9: Fast C11 4-Depth ZBDD-Hashed OE Beam Search + ARC-Forge Refiner ---------- */
#define OE_HASH_SIZE 8192
#define OE_MAX_STATES 640

typedef struct {
    Grid tr[MAX_PAIRS];
    Grid te[MAX_TEST];
    uint64_t hash;
    int depth;
    int parent;
    char name[NAME_STRIDE];
} OEState;

/* General D4 geometry: 0=rot90, 1=rot180, 2=rot270, 3=flip_h, 4=flip_v, 5=transpose */
static int op_d4_geom(const Grid *in, Grid *out, int param) {
    int h = in->h, w = in->w;
    if (param == 0) { /* rot90 cw */
        out->h = w; out->w = h;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) out->c[c * h + (h - 1 - r)] = in->c[r * w + c];
    } else if (param == 1) { /* rot180 */
        out->h = h; out->w = w;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) out->c[(h - 1 - r) * w + (w - 1 - c)] = in->c[r * w + c];
    } else if (param == 2) { /* rot270 cw */
        out->h = w; out->w = h;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) out->c[(w - 1 - c) * h + r] = in->c[r * w + c];
    } else if (param == 3) { /* flip_h */
        out->h = h; out->w = w;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) out->c[r * w + (w - 1 - c)] = in->c[r * w + c];
    } else if (param == 4) { /* flip_v */
        out->h = h; out->w = w;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) out->c[(h - 1 - r) * w + c] = in->c[r * w + c];
    } else if (param == 5) { /* transpose */
        out->h = w; out->w = h;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) out->c[c * h + r] = in->c[r * w + c];
    } else return 0;
    return !g_eq(in, out);
}

/* General scaling, block downscale, and Kronecker self-tiling */
/* param: 0=up2, 1=up3, 2=down2_mode, 3=down3_mode, 4=kronecker_fg, 5=tile2x2, 6=tile2x2_mirror */
static int op_scale_and_tile(const Grid *in, Grid *out, int param) {
    int h = in->h, w = in->w;
    uint8_t bg = g_bg(in);
    if (param == 0 || param == 1) {
        int s = (param == 0) ? 2 : 3;
        if (h * s > MAX_DIM || w * s > MAX_DIM) return 0;
        out->h = h * s; out->w = w * s;
        for (int r = 0; r < out->h; r++) for (int c = 0; c < out->w; c++) {
            out->c[r * out->w + c] = in->c[(r / s) * w + (c / s)];
        }
        return 1;
    }
    if (param == 2 || param == 3) {
        int s = (param == 2) ? 2 : 3;
        if (h < s || w < s || (h % s) != 0 || (w % s) != 0) return 0;
        out->h = h / s; out->w = w / s;
        for (int br = 0; br < out->h; br++) for (int bc = 0; bc < out->w; bc++) {
            int cnt[10] = {0}, best = 0;
            for (int dr = 0; dr < s; dr++) for (int dc = 0; dc < s; dc++) {
                uint8_t v = in->c[(br * s + dr) * w + (bc * s + dc)];
                if (v < 10) cnt[v]++;
            }
            for (int k = 1; k < 10; k++) if (cnt[k] > cnt[best]) best = k;
            out->c[br * out->w + bc] = (uint8_t)best;
        }
        return 1;
    }
    if (param == 4) { /* self kronecker where fg -> in, bg -> bg */
        if (h * h > MAX_DIM || w * w > MAX_DIM) return 0;
        out->h = h * h; out->w = w * w;
        memset(out->c, bg, (size_t)(out->h * out->w));
        for (int br = 0; br < h; br++) for (int bc = 0; bc < w; bc++) {
            if (in->c[br * w + bc] == bg) continue;
            for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                out->c[(br * h + r) * out->w + (bc * w + c)] = in->c[r * w + c];
            }
        }
        return 1;
    }
    if (param == 5 || param == 6) {
        if (h * 2 > MAX_DIM || w * 2 > MAX_DIM) return 0;
        out->h = h * 2; out->w = w * 2;
        for (int tr = 0; tr < 2; tr++) for (int tc = 0; tc < 2; tc++) {
            for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                int sr = (param == 6 && tr == 1) ? (h - 1 - r) : r;
                int sc = (param == 6 && tc == 1) ? (w - 1 - c) : c;
                out->c[(tr * h + r) * out->w + (tc * w + c)] = in->c[sr * w + sc];
            }
        }
        return 1;
    }
    return 0;
}

/* General cleanup, binary fg/bg, border-keep, and 4-way ray extension */
/* param: 0=denoise4, 1=denoise8, 2=keep_maj_fg, 3=keep_min_fg, 4=invert_bin, 5=rays_4way_fg */
static int op_denoise_and_rays(const Grid *in, Grid *out, int param) {
    int h = in->h, w = in->w, n = h * w;
    uint8_t bg = g_bg(in);
    *out = *in;
    int changed = 0;
    if (param == 0 || param == 1) {
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
            uint8_t v = in->c[r * w + c];
            if (v == bg) continue;
            int nb = 0;
            for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                if (dr == 0 && dc == 0) continue;
                if (param == 0 && dr != 0 && dc != 0) continue;
                int nr = r + dr, nc = c + dc;
                if (nr >= 0 && nr < h && nc >= 0 && nc < w && in->c[nr * w + nc] != bg) nb++;
            }
            if (nb == 0) { out->c[r * w + c] = bg; changed = 1; }
        }
        return changed;
    }
    if (param == 2 || param == 3) {
        int cnt[10] = {0};
        for (int i = 0; i < n; i++) if (in->c[i] != bg && in->c[i] < 10) cnt[in->c[i]]++;
        int pick = -1;
        for (int k = 0; k < 10; k++) {
            if (cnt[k] == 0) continue;
            if (pick < 0 || (param == 2 ? cnt[k] > cnt[pick] : cnt[k] < cnt[pick])) pick = k;
        }
        if (pick < 0) return 0;
        for (int i = 0; i < n; i++) {
            if (in->c[i] != bg && in->c[i] != pick) { out->c[i] = bg; changed = 1; }
        }
        return changed;
    }
    if (param == 4) {
        int fg = -1;
        for (int i = 0; i < n; i++) if (in->c[i] != bg) { fg = in->c[i]; break; }
        if (fg < 0) return 0;
        for (int i = 0; i < n; i++) {
            out->c[i] = (in->c[i] == bg) ? (uint8_t)fg : bg;
            if (out->c[i] != in->c[i]) changed = 1;
        }
        return changed;
    }
    if (param == 5) { /* Extend isolated colored markers horizontally & vertically across bg */
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
            uint8_t v = in->c[r * w + c];
            if (v == bg) continue;
            int n4 = 0;
            int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
            for (int d = 0; d < 4; d++) {
                int nr = r + dr[d], nc = c + dc[d];
                if (nr >= 0 && nr < h && nc >= 0 && nc < w && in->c[nr * w + nc] != bg) n4++;
            }
            if (n4 == 0) {
                for (int d = 0; d < 4; d++) {
                    int nr = r + dr[d], nc = c + dc[d];
                    while (nr >= 0 && nr < h && nc >= 0 && nc < w && in->c[nr * w + nc] == bg) {
                        if (out->c[nr * w + nc] == bg) { out->c[nr * w + nc] = v; changed = 1; }
                        nr += dr[d]; nc += dc[d];
                    }
                }
            }
        }
        return changed;
    }
    return 0;
}

/* ARC-Forge Counterexample-Guided Sparse Residual Refiner on a near-miss candidate */
static void try_arc_forge_refiner(ZTask *t, const OEState *cand) {
    for (int k = 0; k < t->n_tr; k++) {
        if (cand->tr[k].h != t->tr_out[k].h || cand->tr[k].w != t->tr_out[k].w) return;
    }
    /* Rule A: If every residual diff cell (cand != target) satisfies (cand_col -> target_col)
     * uniquely gated by having 4-neighbor (or 8-neighbor) of some trigger color `trig` */
    for (int mode8 = 0; mode8 <= 1 && t->n_sols < MAX_SOLS; mode8++) {
        for (int trig = 0; trig < 10 && t->n_sols < MAX_SOLS; trig++) {
            int rule_to[10];
            for (int c = 0; c < 10; c++) rule_to[c] = -2; /* -2 unset, -1 keep */
            int ok = 1, any_diff = 0;
            for (int k = 0; k < t->n_tr && ok; k++) {
                const Grid *x = &cand->tr[k], *y = &t->tr_out[k];
                int h = x->h, w = x->w;
                for (int r = 0; r < h && ok; r++) for (int c = 0; c < w; c++) {
                    uint8_t xv = x->c[r * w + c], yv = y->c[r * w + c];
                    if (xv >= 10 || yv >= 10) { ok = 0; break; }
                    int has_t = 0;
                    for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                        if (dr == 0 && dc == 0) continue;
                        if (!mode8 && dr != 0 && dc != 0) continue;
                        int nr = r + dr, nc = c + dc;
                        if (nr >= 0 && nr < h && nc >= 0 && nc < w && x->c[nr * w + nc] == trig) {
                            has_t = 1; break;
                        }
                    }
                    if (!has_t) {
                        if (xv != yv) { ok = 0; break; }
                    } else {
                        if (xv != yv) any_diff = 1;
                        if (rule_to[xv] == -2) rule_to[xv] = yv;
                        else if (rule_to[xv] != yv) { ok = 0; break; }
                    }
                }
            }
            if (!ok || !any_diff) continue;
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) {
                const Grid *x = &cand->te[k];
                te_p[k] = *x;
                int h = x->h, w = x->w;
                for (int r = 0; r < h && te_ok; r++) for (int c = 0; c < w; c++) {
                    uint8_t xv = x->c[r * w + c];
                    if (xv >= 10) { te_ok = 0; break; }
                    int has_t = 0;
                    for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                        if (dr == 0 && dc == 0) continue;
                        if (!mode8 && dr != 0 && dc != 0) continue;
                        int nr = r + dr, nc = c + dc;
                        if (nr >= 0 && nr < h && nc >= 0 && nc < w && x->c[nr * w + nc] == trig) {
                            has_t = 1; break;
                        }
                    }
                    if (has_t) {
                        if (rule_to[xv] == -2) { te_ok = 0; break; }
                        if (rule_to[xv] >= 0 && rule_to[xv] != xv) te_p[k].c[r * w + c] = (uint8_t)rule_to[xv];
                    }
                }
            }
            if (!te_ok) continue;
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "%.110s+refine_nb%d_%d", cand->name, mode8 ? 8 : 4, trig);
            record_sol(t, nm, cand->depth * 3 + 3, te_p);
            return;
        }
    }
    /* Rule B: Residual diff uniquely determined by (cand_col, n4_nonbg_count) */
    {
        int rule_nc[10][5];
        int rule_nc_cnt[10][5];
        int rule_nc_pairs[10][5];
        for (int c = 0; c < 10; c++) for (int n = 0; n < 5; n++) { rule_nc[c][n] = -2; rule_nc_cnt[c][n] = 0; rule_nc_pairs[c][n] = 0; }
        int ok = 1, any_diff = 0;
        for (int k = 0; k < t->n_tr && ok; k++) {
            const Grid *x = &cand->tr[k], *y = &t->tr_out[k];
            int h = x->h, w = x->w;
            uint8_t bg = g_bg(x);
            for (int r = 0; r < h && ok; r++) for (int c = 0; c < w; c++) {
                uint8_t xv = x->c[r * w + c], yv = y->c[r * w + c];
                if (xv >= 10 || yv >= 10) { ok = 0; break; }
                int n4 = 0;
                if (r > 0 && x->c[(r - 1) * w + c] != bg) n4++;
                if (r + 1 < h && x->c[(r + 1) * w + c] != bg) n4++;
                if (c > 0 && x->c[r * w + c - 1] != bg) n4++;
                if (c + 1 < w && x->c[r * w + c + 1] != bg) n4++;
                if (xv != yv) any_diff = 1;
                if (rule_nc[xv][n4] == -2) rule_nc[xv][n4] = yv;
                else if (rule_nc[xv][n4] != yv) { ok = 0; break; }
                rule_nc_cnt[xv][n4]++;
                if (k < 16) rule_nc_pairs[xv][n4] |= (1 << k);
            }
        }
        if (ok && any_diff) {
            int n_chg_b = 0;
            for (int c = 0; c < 10 && ok; c++) for (int n = 0; n < 5; n++) {
                if (rule_nc[c][n] >= 0 && rule_nc[c][n] != c) {
                    n_chg_b++;
                    if (rule_nc_cnt[c][n] < 2) ok = 0;
                    if (t->n_tr >= 2 && __builtin_popcount((unsigned)rule_nc_pairs[c][n]) < 2 && n_chg_b > 1) ok = 0;
                }
            }
            if (n_chg_b > 4) ok = 0;
        }
        if (ok && any_diff) {
            Grid te_p[MAX_TEST];
            for (int k = 0; k < t->n_te; k++) {
                const Grid *x = &cand->te[k];
                te_p[k] = *x;
                int h = x->h, w = x->w;
                uint8_t bg = g_bg(x);
                for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                    uint8_t xv = x->c[r * w + c];
                    if (xv >= 10) continue;
                    int n4 = 0;
                    if (r > 0 && x->c[(r - 1) * w + c] != bg) n4++;
                    if (r + 1 < h && x->c[(r + 1) * w + c] != bg) n4++;
                    if (c > 0 && x->c[r * w + c - 1] != bg) n4++;
                    if (c + 1 < w && x->c[r * w + c + 1] != bg) n4++;
                    if (rule_nc[xv][n4] >= 0) te_p[k].c[r * w + c] = (uint8_t)rule_nc[xv][n4];
                }
            }
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "%.115s+refine_n4", cand->name);
            record_sol(t, nm, cand->depth * 3 + 3, te_p);
            return;
        }
    }
    /* Rule C: Row/Col Marker Broadcast (mode=0: row has trig, mode=1: col has trig, mode=2: both row & col have trig) */
    for (int mode = 0; mode < 3 && t->n_sols < MAX_SOLS; mode++) {
        for (int trig = 0; trig < 10 && t->n_sols < MAX_SOLS; trig++) {
            int rule_to[10];
            int rule_cnt_c[10] = {0};
            for (int c = 0; c < 10; c++) rule_to[c] = -2;
            int ok = 1, any_diff = 0;
            for (int k = 0; k < t->n_tr && ok; k++) {
                const Grid *x = &cand->tr[k], *y = &t->tr_out[k];
                int h = x->h, w = x->w;
                uint8_t rhas[MAX_DIM] = {0}, chas[MAX_DIM] = {0};
                for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                    if (x->c[r * w + c] == trig) { rhas[r] = 1; chas[c] = 1; }
                }
                for (int r = 0; r < h && ok; r++) for (int c = 0; c < w; c++) {
                    uint8_t xv = x->c[r * w + c], yv = y->c[r * w + c];
                    if (xv >= 10 || yv >= 10) { ok = 0; break; }
                    int hit = (mode == 0) ? rhas[r] : ((mode == 1) ? chas[c] : (rhas[r] && chas[c]));
                    if (!hit) {
                        if (xv != yv) { ok = 0; break; }
                    } else {
                        if (xv != yv) any_diff = 1;
                        if (rule_to[xv] == -2) rule_to[xv] = yv;
                        else if (rule_to[xv] != yv) { ok = 0; break; }
                        rule_cnt_c[xv]++;
                    }
                }
            }
            if (ok && any_diff) {
                int n_chg_rc = 0;
                for (int c = 0; c < 10 && ok; c++) {
                    if (rule_to[c] >= 0 && rule_to[c] != c) {
                        n_chg_rc++;
                        if (cand->depth == 0 && rule_cnt_c[c] < 2) ok = 0;
                    }
                }
                if (cand->depth == 0 && n_chg_rc > 2) ok = 0;
            }
            if (!ok || !any_diff) continue;
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) {
                const Grid *x = &cand->te[k];
                te_p[k] = *x;
                int h = x->h, w = x->w;
                uint8_t rhas[MAX_DIM] = {0}, chas[MAX_DIM] = {0};
                for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                    if (x->c[r * w + c] == trig) { rhas[r] = 1; chas[c] = 1; }
                }
                for (int r = 0; r < h && te_ok; r++) for (int c = 0; c < w; c++) {
                    uint8_t xv = x->c[r * w + c];
                    if (xv >= 10) { te_ok = 0; break; }
                    int hit = (mode == 0) ? rhas[r] : ((mode == 1) ? chas[c] : (rhas[r] && chas[c]));
                    if (hit) {
                        if (rule_to[xv] == -2) { te_ok = 0; break; }
                        if (rule_to[xv] >= 0 && rule_to[xv] != xv) te_p[k].c[r * w + c] = (uint8_t)rule_to[xv];
                    }
                }
            }
            if (!te_ok) continue;
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "%.110s+refine_rc%d_%d", cand->name, mode, trig);
            record_sol(t, nm, cand->depth * 3 + 3, te_p);
            return;
        }
    }
    /* Rule D: Coordinate Parity (r%2, c%2) Residual Refiner */
    {
        int rule_p[10][4];
        int rule_cnt[10][4];
        int rule_pairs[10][4];
        int col_changed[10] = {0};
        for (int c = 0; c < 10; c++) for (int q = 0; q < 4; q++) { rule_p[c][q] = -2; rule_cnt[c][q] = 0; rule_pairs[c][q] = 0; }
        int ok = 1, any_diff = 0;
        for (int k = 0; k < t->n_tr && ok; k++) {
            const Grid *x = &cand->tr[k], *y = &t->tr_out[k];
            int h = x->h, w = x->w;
            for (int r = 0; r < h && ok; r++) for (int c = 0; c < w; c++) {
                uint8_t xv = x->c[r * w + c], yv = y->c[r * w + c];
                if (xv >= 10 || yv >= 10) { ok = 0; break; }
                int q = ((r & 1) << 1) | (c & 1);
                if (xv != yv) { any_diff = 1; col_changed[xv] = 1; }
                if (rule_p[xv][q] == -2) { rule_p[xv][q] = yv; rule_cnt[xv][q] = 1; }
                else if (rule_p[xv][q] != yv) { ok = 0; break; }
                else rule_cnt[xv][q]++;
                if (k < 16) rule_pairs[xv][q] |= (1 << k);
            }
        }
        /* Require at least 2 observations per changed (color, parity) bucket + low MDL rule count */
        if (ok && any_diff) {
            int n_par_chg = 0;
            for (int c = 0; c < 10 && ok; c++) {
                if (!col_changed[c]) continue;
                for (int q = 0; q < 4; q++) {
                    if (rule_p[c][q] >= 0 && rule_p[c][q] != c) {
                        n_par_chg++;
                        if (rule_cnt[c][q] < 2) { ok = 0; break; }
                        if (t->n_tr >= 2 && __builtin_popcount((unsigned)rule_pairs[c][q]) < 2) { ok = 0; break; }
                    }
                }
            }
            if (n_par_chg > 3) ok = 0;
        }
        if (ok && any_diff) {
            Grid te_p[MAX_TEST];
            for (int k = 0; k < t->n_te && ok; k++) {
                const Grid *x = &cand->te[k];
                te_p[k] = *x;
                int h = x->h, w = x->w;
                for (int r = 0; r < h && ok; r++) for (int c = 0; c < w; c++) {
                    uint8_t xv = x->c[r * w + c];
                    if (xv >= 10) continue;
                    int q = ((r & 1) << 1) | (c & 1);
                    if (rule_p[xv][q] == -2 && col_changed[xv]) { ok = 0; break; }
                    if (rule_p[xv][q] >= 0) te_p[k].c[r * w + c] = (uint8_t)rule_p[xv][q];
                }
            }
            if (ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "%.112s+refine_par", cand->name);
                record_sol(t, nm, cand->depth * 3 + 3, te_p);
                return;
            }
        }
    }
    /* Rule E: Connected-Component Object-Level Partial-Fitness Residual Refiner */
    for (int sc = 0; sc <= 1 && t->n_sols < MAX_SOLS; sc++) {
        for (int pid = 0; pid < 6 && t->n_sols < MAX_SOLS; pid++) {
            int act_t = -2, act_f = -2, ok = 1, any_diff = 0;
            for (int k = 0; k < t->n_tr && ok; k++) {
                const Grid *x = &cand->tr[k], *y = &t->tr_out[k];
                int h = x->h, w = x->w;
                uint8_t bg = g_bg(x);
                for (int i = 0; i < h * w; i++) {
                    if (x->c[i] == bg && y->c[i] != bg) { ok = 0; break; }
                }
                if (!ok) break;
                ObjInfo objs[128];
                int n_objs = extract_objs(x, sc, objs);
                if (n_objs < 2) { ok = 0; break; }
                int max_a = objs[0].n_cells, min_a = objs[0].n_cells;
                for (int i = 1; i < n_objs; i++) {
                    if (objs[i].n_cells > max_a) max_a = objs[i].n_cells;
                    if (objs[i].n_cells < min_a) min_a = objs[i].n_cells;
                }
                for (int i = 0; i < n_objs && ok; i++) {
                    int keep_all = 1, unif = 1;
                    uint8_t yc0 = y->c[objs[i].cells[0]];
                    for (int m = 0; m < objs[i].n_cells; m++) {
                        uint8_t xv = x->c[objs[i].cells[m]], yv = y->c[objs[i].cells[m]];
                        if (xv != yv) { keep_all = 0; any_diff = 1; }
                        if (yv != yc0) unif = 0;
                    }
                    int cur_act = keep_all ? -1 : (unif ? (int)yc0 : -3);
                    if (cur_act == -3) { ok = 0; break; }
                    int pv = 0;
                    if (pid == 0) pv = (objs[i].holes > 0);
                    else if (pid == 1) pv = (objs[i].n_cells == 1);
                    else if (pid == 2) pv = (objs[i].r0 == 0 || objs[i].c0 == 0 || objs[i].r1 == h - 1 || objs[i].c1 == w - 1);
                    else if (pid == 3) pv = (objs[i].n_cells == max_a && max_a > min_a);
                    else if (pid == 4) pv = (objs[i].n_cells == min_a && max_a > min_a);
                    else pv = (objs[i].color_count > 1);
                    int *slot = pv ? &act_t : &act_f;
                    if (*slot == -2) *slot = cur_act;
                    else if (*slot != cur_act) { ok = 0; break; }
                }
            }
            if (!ok || !any_diff || act_t == act_f || act_t == -2 || act_f == -2) continue;
            Grid te_p[MAX_TEST];
            for (int k = 0; k < t->n_te; k++) {
                const Grid *x = &cand->te[k];
                te_p[k] = *x;
                int h = x->h, w = x->w;
                ObjInfo objs[128];
                int n_objs = extract_objs(x, sc, objs);
                if (n_objs == 0) continue;
                int max_a = objs[0].n_cells, min_a = objs[0].n_cells;
                for (int i = 1; i < n_objs; i++) {
                    if (objs[i].n_cells > max_a) max_a = objs[i].n_cells;
                    if (objs[i].n_cells < min_a) min_a = objs[i].n_cells;
                }
                for (int i = 0; i < n_objs; i++) {
                    int pv = 0;
                    if (pid == 0) pv = (objs[i].holes > 0);
                    else if (pid == 1) pv = (objs[i].n_cells == 1);
                    else if (pid == 2) pv = (objs[i].r0 == 0 || objs[i].c0 == 0 || objs[i].r1 == h - 1 || objs[i].c1 == w - 1);
                    else if (pid == 3) pv = (objs[i].n_cells == max_a && max_a > min_a);
                    else if (pid == 4) pv = (objs[i].n_cells == min_a && max_a > min_a);
                    else pv = (objs[i].color_count > 1);
                    int act = pv ? act_t : act_f;
                    if (act >= 0) {
                        for (int m = 0; m < objs[i].n_cells; m++) te_p[k].c[objs[i].cells[m]] = (uint8_t)act;
                    }
                }
            }
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "%.105s+ref_obj%d_%d", cand->name, sc, pid);
            record_sol(t, nm, cand->depth * 3 + 3, te_p);
            return;
        }
    }
}

/* Bitboard Family 12: 2D Framed Divider-Grid Unique Tile Reduction (row-strip or col-strip) */
static int op_framed_tile_uniq(const Grid *in, Grid *out, int param) {
    int h = in->h, w = in->w;
    if (h < 5 || w < 5) return 0;
    int frows[MAX_DIM], nf_r = 0, fcols[MAX_DIM], nf_c = 0;
    int dcol = -1;
    for (int r = 0; r < h; r++) {
        uint8_t c0 = in->c[r * w];
        int same = 1;
        for (int c = 1; c < w; c++) if (in->c[r * w + c] != c0) { same = 0; break; }
        if (same) {
            if (dcol == -1) dcol = c0;
            if (c0 == dcol) frows[nf_r++] = r;
        }
    }
    if (nf_r < 3 || dcol < 0) return 0;
    for (int c = 0; c < w; c++) {
        int same = 1;
        for (int r = 0; r < h; r++) if (in->c[r * w + c] != dcol) { same = 0; break; }
        if (same) fcols[nf_c++] = c;
    }
    if (nf_c < 3) return 0;
    int rs0[16], rs1[16], nrs = 0, cs0[16], cs1[16], ncs = 0;
    for (int i = 0; i + 1 < nf_r && nrs < 16; i++) {
        if (frows[i + 1] - frows[i] > 1) { rs0[nrs] = frows[i] + 1; rs1[nrs] = frows[i + 1]; nrs++; }
    }
    for (int i = 0; i + 1 < nf_c && ncs < 16; i++) {
        if (fcols[i + 1] - fcols[i] > 1) { cs0[ncs] = fcols[i] + 1; cs1[ncs] = fcols[i + 1]; ncs++; }
    }
    if (nrs < 1 || ncs < 2) return 0;
    if (param == 0) {
        int tw = cs1[0] - cs0[0];
        for (int j = 1; j < ncs; j++) if (cs1[j] - cs0[j] != tw) return 0;
        int oh = 1;
        for (int i = 0; i < nrs; i++) oh += (rs1[i] - rs0[i]) + 1;
        int ow = tw + 2;
        if (oh > MAX_DIM || ow > MAX_DIM) return 0;
        out->h = oh; out->w = ow;
        memset(out->c, (uint8_t)dcol, (size_t)(oh * ow));
        int orow = 1;
        for (int i = 0; i < nrs; i++) {
            int th = rs1[i] - rs0[i];
            int uniq_j = -1, ucnt = 0;
            for (int j = 0; j < ncs; j++) {
                int matches = 0;
                for (int j2 = 0; j2 < ncs; j2++) {
                    int eq = 1;
                    for (int dr = 0; dr < th && eq; dr++)
                        for (int dc = 0; dc < tw; dc++)
                            if (in->c[(rs0[i] + dr) * w + cs0[j] + dc] != in->c[(rs0[i] + dr) * w + cs0[j2] + dc]) { eq = 0; break; }
                    if (eq) matches++;
                }
                if (matches == 1) { uniq_j = j; ucnt++; }
            }
            if (ucnt != 1 || uniq_j < 0) return 0;
            for (int dr = 0; dr < th; dr++) {
                for (int dc = 0; dc < tw; dc++) {
                    out->c[(orow + dr) * ow + 1 + dc] = in->c[(rs0[i] + dr) * w + cs0[uniq_j] + dc];
                }
            }
            orow += th + 1;
        }
        return 1;
    } else if (param == 1) {
        if (nrs < 2) return 0;
        int th = rs1[0] - rs0[0];
        for (int i = 1; i < nrs; i++) if (rs1[i] - rs0[i] != th) return 0;
        int ow = 1;
        for (int j = 0; j < ncs; j++) ow += (cs1[j] - cs0[j]) + 1;
        int oh = th + 2;
        if (oh > MAX_DIM || ow > MAX_DIM) return 0;
        out->h = oh; out->w = ow;
        memset(out->c, (uint8_t)dcol, (size_t)(oh * ow));
        int ocol = 1;
        for (int j = 0; j < ncs; j++) {
            int tw = cs1[j] - cs0[j];
            int uniq_i = -1, ucnt = 0;
            for (int i = 0; i < nrs; i++) {
                int matches = 0;
                for (int i2 = 0; i2 < nrs; i2++) {
                    int eq = 1;
                    for (int dr = 0; dr < th && eq; dr++)
                        for (int dc = 0; dc < tw; dc++)
                            if (in->c[(rs0[i] + dr) * w + cs0[j] + dc] != in->c[(rs0[i2] + dr) * w + cs0[j] + dc]) { eq = 0; break; }
                    if (eq) matches++;
                }
                if (matches == 1) { uniq_i = i; ucnt++; }
            }
            if (ucnt != 1 || uniq_i < 0) return 0;
            for (int dr = 0; dr < th; dr++) {
                for (int dc = 0; dc < tw; dc++) {
                    out->c[(1 + dr) * ow + ocol + dc] = in->c[(rs0[uniq_i] + dr) * w + cs0[j] + dc];
                }
            }
            ocol += tw + 1;
        }
        return 1;
    }
    return 0;
}

/* Bitboard Family 13: Doubly-Capped 1D Run Recolor (param: 0=both, 1=vert, 2=horiz) */
static int op_capped_segment_fill(const Grid *in, Grid *out, int param) {
    int h = in->h, w = in->w;
    uint8_t bg = g_bg(in);
    *out = *in;
    int changed = 0;
    if (param == 0 || param == 1) {
        for (int c = 0; c < w; c++) {
            int r = 0;
            while (r < h) {
                uint8_t col = in->c[r * w + c];
                int r2 = r + 1;
                while (r2 < h && in->c[r2 * w + c] == col) r2++;
                if (col != bg && r > 0 && r2 < h) {
                    uint8_t top = in->c[(r - 1) * w + c], bot = in->c[r2 * w + c];
                    if (top != bg && top == bot && top != col) {
                        for (int k = r; k < r2; k++) { out->c[k * w + c] = top; changed = 1; }
                    }
                }
                r = r2;
            }
        }
    }
    if (param == 0 || param == 2) {
        for (int r = 0; r < h; r++) {
            int c = 0;
            while (c < w) {
                uint8_t col = in->c[r * w + c];
                int c2 = c + 1;
                while (c2 < w && in->c[r * w + c2] == col) c2++;
                if (col != bg && c > 0 && c2 < w) {
                    uint8_t lft = in->c[r * w + c - 1], rgt = in->c[r * w + c2];
                    if (lft != bg && lft == rgt && lft != col) {
                        for (int k = c; k < c2; k++) { out->c[r * w + k] = lft; changed = 1; }
                    }
                }
                c = c2;
            }
        }
    }
    return changed;
}

/* Bitboard Family 14: Extended Kronecker & Self-Tiling (0=kron0_most, 1=kron0_least, 2=kron0_nz, 3=tile_self, 10..18=kron0_c1..c9) */
static int op_kron_ext(const Grid *in, Grid *out, int param) {
    int h = in->h, w = in->w;
    if (h < 2 || w < 2 || h * h > MAX_DIM || w * w > MAX_DIM) return 0;
    int tc = -1;
    if (param >= 10 && param <= 18) {
        tc = param - 9;
    } else if (param == 0 || param == 1) {
        int cnt[10] = {0};
        for (int i = 0; i < h * w; i++) if (in->c[i] < 10) cnt[in->c[i]]++;
        int best = (param == 0) ? -1 : (h * w + 1);
        for (int c = 1; c < 10; c++) {
            if (cnt[c] == 0) continue;
            if ((param == 0 && cnt[c] > best) || (param == 1 && cnt[c] < best)) {
                best = cnt[c]; tc = c;
            }
        }
        if (tc < 0) return 0;
    }
    int oh = h * h, ow = w * w;
    out->h = oh; out->w = ow;
    for (int br = 0; br < h; br++) {
        for (int bc = 0; bc < w; bc++) {
            uint8_t tv = in->c[br * w + bc];
            int on = (param == 3) || (param == 2 && tv != 0) || (tc >= 0 && tv == tc);
            for (int r = 0; r < h; r++) {
                for (int c = 0; c < w; c++) {
                    out->c[(br * h + r) * ow + (bc * w + c)] = on ? in->c[r * w + c] : 0;
                }
            }
        }
    }
    return 1;
}

/* Bitboard Family 15: 2x2 D4 Quilt & 2x1/1x2 Mirror Expansions */
/* param: 0=quilt_tl, 1=quilt_br, 2=quilt_tr, 3=quilt_bl, 4=mir_r, 5=mir_l, 6=mir_d, 7=mir_u */
static int op_quilt_mirror(const Grid *in, Grid *out, int param) {
    int h = in->h, w = in->w;
    int oh = (param < 4 || param >= 6) ? (2 * h) : h;
    int ow = (param < 6) ? (2 * w) : w;
    if (oh > MAX_DIM || ow > MAX_DIM) return 0;
    out->h = oh; out->w = ow;
    for (int r = 0; r < oh; r++) {
        for (int c = 0; c < ow; c++) {
            int br = (r >= h), bc = (c >= w);
            int rr = br ? (r - h) : r, cc = bc ? (c - w) : c;
            int flip_v = 0, flip_h = 0;
            if (param == 0) { flip_v = br; flip_h = bc; }
            else if (param == 1) { flip_v = !br; flip_h = !bc; }
            else if (param == 2) { flip_v = br; flip_h = !bc; }
            else if (param == 3) { flip_v = !br; flip_h = bc; }
            else if (param == 4) { flip_h = bc; }
            else if (param == 5) { flip_h = !bc; }
            else if (param == 6) { flip_v = br; }
            else if (param == 7) { flip_v = !br; }
            int sr = flip_v ? (h - 1 - rr) : rr;
            int sc = flip_h ? (w - 1 - cc) : cc;
            out->c[r * ow + c] = in->c[sr * w + sc];
        }
    }
    return 1;
}

static int op_frame_crop(const Grid *in, Grid *out, int param);
static int op_compress_grid(const Grid *in, Grid *out, int param);
static int op_extract_minimal_period(const Grid *in, Grid *out, int param);
static int op_mirror_across_marker_line(const Grid *in, Grid *out, int param);

/* Bitboard Family 9a: Half-Split Boolean Algebra (XOR/OR/AND across even or 1-px split halves) */
/* param: 0=h_xor, 1=h_or, 2=h_and, 3=v_xor, 4=v_or, 5=v_and */
static int op_half_algebra(const Grid *in, Grid *out, int param) {
    int h = in->h, w = in->w;
    uint8_t bg = g_bg(in);
    int horiz = (param < 3);
    int mode = param % 3;
    int split_dim = horiz ? h : w;
    if (split_dim < 2) return 0;
    int step = 0, sub = 0;
    if (split_dim % 2 == 0) {
        sub = split_dim / 2;
        step = sub;
    } else if (split_dim >= 3 && (split_dim % 2 == 1)) {
        sub = (split_dim - 1) / 2;
        step = sub + 1;
    } else {
        return 0;
    }
    if (sub <= 0) return 0;
    int oh = horiz ? sub : h;
    int ow = horiz ? w : sub;
    out->h = oh; out->w = ow;
    int fg = -1;
    for (int i = 0; i < h * w; i++) if (in->c[i] != bg) { fg = in->c[i]; break; }
    if (fg < 0) fg = 1;
    for (int r = 0; r < oh; r++) {
        for (int c = 0; c < ow; c++) {
            uint8_t a = in->c[r * w + c];
            uint8_t b = horiz ? in->c[(r + step) * w + c] : in->c[r * w + (c + step)];
            int na = (a != bg), nb = (b != bg);
            uint8_t res = bg;
            if (mode == 0) { /* XOR */
                if (na ^ nb) res = na ? a : b;
            } else if (mode == 1) { /* OR */
                if (na || nb) res = na ? a : b;
            } else { /* AND */
                if (na && nb) res = (a == b) ? a : (uint8_t)fg;
            }
            out->c[r * ow + c] = res;
        }
    }
    return 1;
}

/* Bitboard Family 9b: D4 Self-Overlay / Self-XOR (same dimensions, algebraically invariant) */
/* param: 0=overlay_fh, 1=overlay_fv, 2=overlay_r180, 3=xor_fh, 4=xor_fv, 5=overlay_tr */
static int op_d4_self_combine(const Grid *in, Grid *out, int param) {
    int h = in->h, w = in->w;
    if (param == 5 && h != w) return 0;
    uint8_t bg = g_bg(in);
    out->h = h; out->w = w;
    int changed = 0;
    for (int r = 0; r < h; r++) {
        for (int c = 0; c < w; c++) {
            uint8_t a = in->c[r * w + c];
            int sr = r, sc = c;
            if (param == 0 || param == 3) sc = w - 1 - c;
            else if (param == 1 || param == 4) sr = h - 1 - r;
            else if (param == 2) { sr = h - 1 - r; sc = w - 1 - c; }
            else if (param == 5) { sr = c; sc = r; }
            uint8_t b = in->c[sr * w + sc];
            uint8_t res = a;
            if (param <= 2 || param == 5) {
                if (a == bg && b != bg) res = b;
            } else {
                int na = (a != bg), nb = (b != bg);
                res = (na ^ nb) ? (na ? a : b) : bg;
            }
            if (res != a) changed = 1;
            out->c[r * w + c] = res;
        }
    }
    return changed;
}

/* Bitboard Family 11: Object-Local Group Symmetry Outlier Pruning (8-conn same-color components) */
/* For each 8-connected component, finds best local reflection/180-rotation axis near bbox center;
 * if >=65% of cells have a symmetric partner and some outlier cells lack one, prunes outliers to bg. */
static int op_obj_sym_prune(const Grid *in, Grid *out, int param) {
    int h = in->h, w = in->w, n = h * w;
    uint8_t bg = g_bg(in);
    uint8_t seen[MAX_CELLS] = {0};
    uint16_t queue[MAX_CELLS];
    uint16_t comp[MAX_CELLS];
    *out = *in;
    int total_pruned = 0;

    for (int i = 0; i < n; i++) {
        if (seen[i] || in->c[i] == bg) continue;
        uint8_t col = in->c[i];
        int qh = 0, qt = 0, nc = 0;
        queue[qt++] = (uint16_t)i;
        seen[i] = 1;
        int r0 = h, r1 = -1, c0 = w, c1 = -1;
        while (qh < qt) {
            int idx = queue[qh++];
            comp[nc++] = (uint16_t)idx;
            int r = idx / w, c = idx % w;
            if (r < r0) r0 = r; if (r > r1) r1 = r;
            if (c < c0) c0 = c; if (c > c1) c1 = c;
            for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                if (dr == 0 && dc == 0) continue;
                int nr = r + dr, nc_x = c + dc;
                if (nr >= 0 && nr < h && nc_x >= 0 && nc_x < w) {
                    int nidx = nr * w + nc_x;
                    if (!seen[nidx] && in->c[nidx] == col) {
                        seen[nidx] = 1;
                        queue[qt++] = (uint16_t)nidx;
                    }
                }
            }
        }
        if (nc < 4) continue;
        int best_sym_hits = -1, best_mode = -1, best_2cx = 0, best_2cy = 0;
        /* mode 0: flip_h around 2*cx; mode 1: flip_v around 2*cy; mode 2: rot180 around (2*cy, 2*cx) */
        for (int m = 0; m < 3; m++) {
            if (param == 1 && m != 0) continue;
            if (param == 2 && m != 1) continue;
            int d_cx_lo = (m == 1) ? 0 : -1, d_cx_hi = (m == 1) ? 0 : 1;
            int d_cy_lo = (m == 0) ? 0 : -1, d_cy_hi = (m == 0) ? 0 : 1;
            for (int dcy = d_cy_lo; dcy <= d_cy_hi; dcy++) {
                for (int dcx = d_cx_lo; dcx <= d_cx_hi; dcx++) {
                    int tcx = c0 + c1 + dcx;
                    int tcy = r0 + r1 + dcy;
                    int hits = 0;
                    for (int k = 0; k < nc; k++) {
                        int r = comp[k] / w, c = comp[k] % w;
                        int mr = (m == 0) ? r : (tcy - r);
                        int mc = (m == 1) ? c : (tcx - c);
                        if (mr >= 0 && mr < h && mc >= 0 && mc < w && in->c[mr * w + mc] == col) {
                            hits++;
                        }
                    }
                    if (hits > best_sym_hits) {
                        best_sym_hits = hits;
                        best_mode = m;
                        best_2cx = tcx;
                        best_2cy = tcy;
                    }
                }
            }
        }
        if (best_mode >= 0 && best_sym_hits < nc && best_sym_hits * 100 >= nc * 62) {
            for (int k = 0; k < nc; k++) {
                int idx = comp[k];
                int r = idx / w, c = idx % w;
                int mr = (best_mode == 0) ? r : (best_2cy - r);
                int mc = (best_mode == 1) ? c : (best_2cx - c);
                if (mr < 0 || mr >= h || mc < 0 || mc >= w || in->c[mr * w + mc] != col) {
                    out->c[idx] = bg;
                    total_pruned++;
                }
            }
        }
    }
    return total_pruned > 0;
}

static void run_zbdd_oe_beam(ZTask *t) {
    static const struct { SingleGridOp fn; int param; int cost; const char *name; } ops[] = {
        {op_geom_and_gravity, 5, 2, "crop_fg"},
        {op_geom_and_gravity, 4, 2, "hollow"},
        {op_geom_and_gravity, 0, 2, "grav_d"},
        {op_geom_and_gravity, 1, 2, "grav_u"},
        {op_geom_and_gravity, 2, 2, "grav_l"},
        {op_geom_and_gravity, 3, 2, "grav_r"},
        {op_d4_geom, 0, 2, "rot90"},
        {op_d4_geom, 1, 2, "rot180"},
        {op_d4_geom, 2, 2, "rot270"},
        {op_d4_geom, 3, 2, "flip_h"},
        {op_d4_geom, 4, 2, "flip_v"},
        {op_d4_geom, 5, 2, "transpose"},
        {op_fill_enclosed_holes, 0, 2, "fill_holes_enc"},
        {op_bbox_fill, 0, 2, "bbox_col"},
        {op_bbox_fill, 1, 2, "bbox_fg"},
        {op_bbox_fill, 2, 2, "bbox_border"},
        {op_connect_same_color, 1, 2, "conn_h"},
        {op_connect_same_color, 2, 2, "conn_v"},
        {op_connect_same_color, 3, 2, "conn_hv"},
        {op_connect_same_color, 7, 3, "conn_hvd"},
        {op_connect_same_color, 11, 3, "conn_hv_over"},
        {op_symmetry_complete, 1, 2, "sym_h"},
        {op_symmetry_complete, 2, 2, "sym_v"},
        {op_symmetry_complete, 3, 2, "sym_hv"},
        {op_symmetry_complete, 4, 2, "sym_r180"},
        {op_symmetry_complete, 35, 3, "sym_bbox_hv"},
        {op_symmetry_complete, 36, 3, "sym_bbox_r180"},
        {op_select_object, 0, 2, "obj_largest_crop"},
        {op_select_object, 1, 2, "obj_smallest_crop"},
        {op_select_object, 8, 2, "scobj_largest_crop"},
        {op_select_object, 9, 2, "scobj_smallest_crop"},
        {op_select_object, 16, 2, "obj_largest_keep"},
        {op_select_object, 24, 2, "scobj_largest_keep"},
        {op_divider_tile_reduce, 0, 2, "div_uniq"},
        {op_divider_tile_reduce, 1, 2, "div_maj"},
        {op_divider_tile_reduce, 4, 2, "div_or"},
        {op_divider_tile_reduce, 5, 2, "div_and"},
        {op_divider_tile_reduce, 6, 2, "div_xor"},
        {op_scale_and_tile, 0, 2, "up2"},
        {op_scale_and_tile, 1, 2, "up3"},
        {op_scale_and_tile, 2, 2, "down2"},
        {op_scale_and_tile, 3, 2, "down3"},
        {op_scale_and_tile, 4, 3, "kron"},
        {op_scale_and_tile, 5, 2, "tile2x2"},
        {op_scale_and_tile, 6, 3, "tile2x2_mir"},
        {op_denoise_and_rays, 0, 2, "denoise4"},
        {op_denoise_and_rays, 1, 2, "denoise8"},
        {op_denoise_and_rays, 2, 2, "maj_fg"},
        {op_denoise_and_rays, 3, 2, "min_fg"},
        {op_denoise_and_rays, 4, 2, "inv_bin"},
        {op_denoise_and_rays, 5, 3, "rays_4way"},
        {op_frame_crop, 0, 2, "frame_in"},
        {op_frame_crop, 1, 2, "frame_out"},
        {op_compress_grid, 0, 2, "drop_bg_rc"},
        {op_compress_grid, 1, 2, "dedup_rc"},
        {op_extract_minimal_period, 0, 2, "period_tile"},
        {op_mirror_across_marker_line, 0, 3, "mirror_axis"},
    };
    int n_ops = (int)(sizeof(ops) / sizeof(ops[0]));

    /* Fast O(1) depth-1 algebraic pre-pass for half-splits & D4 self-overlays without inflating depth-2..4 branching */
    {
        static const struct { SingleGridOp fn; int param; const char *name; } fast1[] = {
            {op_half_algebra, 0, "half_h_xor"}, {op_half_algebra, 1, "half_h_or"}, {op_half_algebra, 2, "half_h_and"},
            {op_half_algebra, 3, "half_v_xor"}, {op_half_algebra, 4, "half_v_or"}, {op_half_algebra, 5, "half_v_and"},
            {op_d4_self_combine, 0, "self_ov_fh"}, {op_d4_self_combine, 1, "self_ov_fv"},
            {op_d4_self_combine, 2, "self_ov_r180"}, {op_d4_self_combine, 3, "self_xor_fh"},
            {op_d4_self_combine, 4, "self_xor_fv"}, {op_d4_self_combine, 5, "self_ov_tr"},
            {op_obj_sym_prune, 0, "obj_sym_prune_any"}, {op_obj_sym_prune, 1, "obj_sym_prune_h"},
            {op_obj_sym_prune, 2, "obj_sym_prune_v"},
            {op_framed_tile_uniq, 0, "framed_tile_uniq_r"}, {op_framed_tile_uniq, 1, "framed_tile_uniq_c"},
            {op_capped_segment_fill, 0, "capped_seg_hv"}, {op_capped_segment_fill, 1, "capped_seg_v"},
            {op_capped_segment_fill, 2, "capped_seg_h"},
            {op_kron_ext, 10, "kron0_c1"}, {op_kron_ext, 11, "kron0_c2"}, {op_kron_ext, 12, "kron0_c3"},
            {op_kron_ext, 13, "kron0_c4"}, {op_kron_ext, 14, "kron0_c5"}, {op_kron_ext, 15, "kron0_c6"},
            {op_kron_ext, 16, "kron0_c7"}, {op_kron_ext, 17, "kron0_c8"}, {op_kron_ext, 18, "kron0_c9"},
            {op_kron_ext, 0, "kron0_most"}, {op_kron_ext, 1, "kron0_least"},
            {op_kron_ext, 2, "kron0_nz"}, {op_kron_ext, 3, "tile_self"},
            {op_quilt_mirror, 0, "quilt_tl"}, {op_quilt_mirror, 1, "quilt_br"},
            {op_quilt_mirror, 2, "quilt_tr"}, {op_quilt_mirror, 3, "quilt_bl"},
            {op_quilt_mirror, 4, "mir_r"}, {op_quilt_mirror, 5, "mir_l"},
            {op_quilt_mirror, 6, "mir_d"}, {op_quilt_mirror, 7, "mir_u"},
        };
        int n_f1 = (int)(sizeof(fast1) / sizeof(fast1[0]));
        for (int fi = 0; fi < n_f1 && t->n_sols < MAX_SOLS; fi++) {
            if (fast1[fi].fn == op_kron_ext &&
                (t->tr_out[0].h != t->tr_in[0].h * t->tr_in[0].h || t->tr_out[0].w != t->tr_in[0].w * t->tr_in[0].w)) {
                continue;
            }
            if (fast1[fi].fn == op_quilt_mirror) {
                int p = fast1[fi].param;
                int exp_h = (p < 4 || p >= 6) ? (2 * t->tr_in[0].h) : t->tr_in[0].h;
                int exp_w = (p < 6) ? (2 * t->tr_in[0].w) : t->tr_in[0].w;
                if (t->tr_out[0].h != exp_h || t->tr_out[0].w != exp_w) continue;
            }
            Grid ftr[MAX_PAIRS], fte[MAX_TEST];
            int okf = 1;
            for (int k = 0; k < t->n_tr; k++) {
                if (!fast1[fi].fn(&t->tr_in[k], &ftr[k], fast1[fi].param) || !g_valid(&ftr[k]) ||
                    ftr[k].h != t->tr_out[k].h || ftr[k].w != t->tr_out[k].w) { okf = 0; break; }
            }
            if (!okf) continue;
            for (int k = 0; k < t->n_te; k++) {
                if (!fast1[fi].fn(&t->te_in[k], &fte[k], fast1[fi].param) || !g_valid(&fte[k])) { okf = 0; break; }
            }
            if (!okf) continue;
            int cmap[10], used_map = 0;
            if (check_with_color_map(ftr, t->tr_out, t->n_tr, cmap, &used_map) &&
                cmap_valid_for_test(ftr, t->n_tr, fte, t->n_te, used_map)) {
                if (used_map) for (int k = 0; k < t->n_te; k++) apply_cmap(&fte[k], cmap);
                char wnm[NAME_STRIDE];
                snprintf(wnm, NAME_STRIDE, "%.120s%s", fast1[fi].name, used_map ? "+cmap" : "");
                record_sol(t, wnm, used_map ? 4 : 2, fte);
                if (t->n_sols >= MAX_SOLS) return;
            }
        }
    }

    OEState *pool = (OEState *)calloc((size_t)OE_MAX_STATES, sizeof(OEState));
    uint64_t *ht = (uint64_t *)calloc((size_t)OE_HASH_SIZE, sizeof(uint64_t));
    if (!pool || !ht) { free(pool); free(ht); return; }

    int n_pool = 1;
    for (int k = 0; k < t->n_tr; k++) pool[0].tr[k] = t->tr_in[k];
    for (int k = 0; k < t->n_te; k++) pool[0].te[k] = t->te_in[k];
    pool[0].hash = hash_gridset(pool[0].tr, t->n_tr);
    pool[0].depth = 0;
    pool[0].parent = -1;
    snprintf(pool[0].name, NAME_STRIDE, "id");
    ht[pool[0].hash & (OE_HASH_SIZE - 1)] = pool[0].hash;

    int n_near = 0;
    OEState near_states[4];
    double near_accs[4] = {0.0, 0.0, 0.0, 0.0};
    {
        int dim_ok = 1, matched_cells = 0, total_cells = 0;
        for (int k = 0; k < t->n_tr; k++) {
            if (pool[0].tr[k].h != t->tr_out[k].h || pool[0].tr[k].w != t->tr_out[k].w) { dim_ok = 0; break; }
            int sz = pool[0].tr[k].h * pool[0].tr[k].w;
            total_cells += sz;
            for (int i = 0; i < sz; i++) if (pool[0].tr[k].c[i] == t->tr_out[k].c[i]) matched_cells++;
        }
        if (dim_ok && total_cells > 0) {
            double acc0 = (double)matched_cells / (double)total_cells;
            if (acc0 > 0.55) {
                near_states[0] = pool[0];
                near_accs[0] = acc0;
                n_near = 1;
            }
        }
    }

    int cur_start = 0, cur_end = 1;
    for (int depth = 1; depth <= 4 && n_pool < OE_MAX_STATES; depth++) {
        int next_start = n_pool;
        for (int p_idx = cur_start; p_idx < cur_end && n_pool < OE_MAX_STATES; p_idx++) {
            if (now_ms() > t->deadline_ms) break;
            for (int oi = 0; oi < n_ops && n_pool < OE_MAX_STATES; oi++) {
                OEState cand;
                int ok = 1;
                for (int k = 0; k < t->n_tr; k++) {
                    if (!ops[oi].fn(&pool[p_idx].tr[k], &cand.tr[k], ops[oi].param) || !g_valid(&cand.tr[k])) {
                        ok = 0; break;
                    }
                }
                if (!ok) continue;
                uint64_t h = hash_gridset(cand.tr, t->n_tr);
                /* Check ZBDD/OE hash table */
                uint32_t slot = (uint32_t)(h & (OE_HASH_SIZE - 1));
                int dup = 0;
                for (int probe = 0; probe < 16; probe++) {
                    uint64_t hv = ht[(slot + probe) & (OE_HASH_SIZE - 1)];
                    if (hv == 0) { ht[(slot + probe) & (OE_HASH_SIZE - 1)] = h ? h : 1ULL; break; }
                    if (hv == (h ? h : 1ULL)) { dup = 1; break; }
                }
                if (dup) continue;

                for (int k = 0; k < t->n_te; k++) {
                    if (!ops[oi].fn(&pool[p_idx].te[k], &cand.te[k], ops[oi].param) || !g_valid(&cand.te[k])) {
                        ok = 0; break;
                    }
                }
                if (!ok) continue;

                cand.hash = h;
                cand.depth = depth;
                cand.parent = p_idx;
                if (p_idx == 0) snprintf(cand.name, NAME_STRIDE, "%.120s", ops[oi].name);
                else snprintf(cand.name, NAME_STRIDE, "%.90s->%.32s", pool[p_idx].name, ops[oi].name);

                int cmap[10], used_map = 0;
                if (check_with_color_map(cand.tr, t->tr_out, t->n_tr, cmap, &used_map) &&
                    cmap_valid_for_test(cand.tr, t->n_tr, cand.te, t->n_te, used_map)) {
                    Grid te_p[MAX_TEST];
                    for (int k = 0; k < t->n_te; k++) {
                        te_p[k] = cand.te[k];
                        if (used_map) apply_cmap(&te_p[k], cmap);
                    }
                    char win_name[NAME_STRIDE];
                    snprintf(win_name, NAME_STRIDE, "%.120s%s", cand.name, used_map ? "+cmap" : "");
                    record_sol(t, win_name, depth * 3 + (used_map ? 2 : 0), te_p);
                    if (t->n_sols >= MAX_SOLS) { free(pool); free(ht); return; }
                } else {
                    int dim_ok = 1, matched_cells = 0, total_cells = 0;
                    for (int k = 0; k < t->n_tr; k++) {
                        if (cand.tr[k].h != t->tr_out[k].h || cand.tr[k].w != t->tr_out[k].w) { dim_ok = 0; break; }
                        int sz = cand.tr[k].h * cand.tr[k].w;
                        total_cells += sz;
                        for (int i = 0; i < sz; i++) if (cand.tr[k].c[i] == t->tr_out[k].c[i]) matched_cells++;
                    }
                    if (dim_ok && total_cells > 0) {
                        double acc = (double)matched_cells / (double)total_cells;
                        if (acc > 0.55) {
                            int dup_n = 0;
                            for (int ni = 0; ni < n_near; ni++) if (near_states[ni].hash == cand.hash) { dup_n = 1; break; }
                            if (!dup_n) {
                                int ins = n_near < 4 ? n_near++ : 3;
                                if (ins == 3 && acc <= near_accs[3]) {
                                    /* worse than top-4 */
                                } else {
                                    near_states[ins] = cand;
                                    near_accs[ins] = acc;
                                    for (int j = ins; j > 0 && near_accs[j] > near_accs[j - 1]; j--) {
                                        OEState tmp_s = near_states[j - 1]; double tmp_a = near_accs[j - 1];
                                        near_states[j - 1] = near_states[j]; near_accs[j - 1] = near_accs[j];
                                        near_states[j] = tmp_s; near_accs[j] = tmp_a;
                                    }
                                }
                            }
                        }
                    }
                }
                if (depth < 4 && n_pool < OE_MAX_STATES) {
                    pool[n_pool++] = cand;
                }
            }
        }
        cur_start = next_start;
        cur_end = n_pool;
        if (cur_start == cur_end) break;
    }
    for (int ni = 0; ni < n_near && t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms; ni++) {
        try_arc_forge_refiner(t, &near_states[ni]);
    }
    free(pool);
    free(ht);
}

/* ---------- Bitboard Family 10: D4-Modulo Template/Object Stamping ---------- */
/* Finds an object or small template that appears multiple times modulo D4 in input (partially or with marker),
 * or finds one complete prototype object and completes partial copies across the grid! */
static int op_template_d4_complete(const Grid *in, Grid *out, int param) {
    (void)param;
    int h = in->h, w = in->w;
    uint8_t bg = g_bg(in);
    ObjInfo objs[128];
    int n_objs = extract_objs(in, 0, objs);
    if (n_objs < 2) return 0;

    /* Find largest multi-color or highest-cell-count template object */
    int proto_idx = 0;
    for (int i = 1; i < n_objs; i++) {
        if (objs[i].n_cells > objs[proto_idx].n_cells) proto_idx = i;
    }
    ObjInfo *p = &objs[proto_idx];
    int ph = p->r1 - p->r0 + 1, pw = p->c1 - p->c0 + 1;
    if (ph > 12 || pw > 12 || ph * pw < 4) return 0;

    uint8_t tmpl[12][12];
    for (int r = 0; r < ph; r++) for (int c = 0; c < pw; c++) tmpl[r][c] = bg;
    for (int k = 0; k < p->n_cells; k++) {
        int idx = p->cells[k];
        int r = idx / w, c = idx % w;
        tmpl[r - p->r0][c - p->c0] = in->c[idx];
    }

    *out = *in;
    int changed = 0;
    /* Match all other objects against 8 D4 orientations of `tmpl` anchored at min/max bbox corners */
    for (int i = 0; i < n_objs; i++) {
        if (i == proto_idx) continue;
        ObjInfo *o = &objs[i];
        int oh = o->r1 - o->r0 + 1, ow = o->c1 - o->c0 + 1;
        if (oh > ph && ow > pw) continue;
        if (oh > pw && ow > ph) continue;

        for (int d4 = 0; d4 < 8; d4++) {
            int th = (d4 & 1) ? pw : ph;
            int tw = (d4 & 1) ? ph : pw;
            if (oh > th || ow > tw) continue;
            /* Try aligning o's cells onto rotated tmpl with shift (sr, sc) */
            for (int dr0 = -(th - oh); dr0 <= 0; dr0++) {
                for (int dc0 = -(tw - ow); dc0 <= 0; dc0++) {
                    int br = o->r0 + dr0, bc = o->c0 + dc0;
                    if (br < 0 || bc < 0 || br + th > h || bc + tw > w) continue;
                    int match_ok = 1, matched_cells = 0;
                    for (int tr = 0; tr < th && match_ok; tr++) {
                        for (int tc = 0; tc < tw; tc++) {
                            int sr = 0, sc = 0;
                            if (d4 == 0) { sr = tr; sc = tc; }
                            else if (d4 == 1) { sr = ph - 1 - tc; sc = tr; }
                            else if (d4 == 2) { sr = tr; sc = pw - 1 - tc; }
                            else if (d4 == 3) { sr = tc; sc = tr; }
                            else if (d4 == 4) { sr = ph - 1 - tr; sc = pw - 1 - tc; }
                            else if (d4 == 5) { sr = tc; sc = pw - 1 - tr; }
                            else if (d4 == 6) { sr = ph - 1 - tr; sc = tc; }
                            else { sr = ph - 1 - tc; sc = pw - 1 - tr; }
                            uint8_t tv = tmpl[sr][sc];
                            uint8_t gv = in->c[(br + tr) * w + (bc + tc)];
                            if (gv != bg && tv != bg && gv == tv) matched_cells++;
                            else if (gv != bg && tv != bg && gv != tv) { match_ok = 0; break; }
                        }
                    }
                    if (match_ok && matched_cells >= o->n_cells && matched_cells >= 2) {
                        for (int tr = 0; tr < th; tr++) {
                            for (int tc = 0; tc < tw; tc++) {
                                int sr = 0, sc = 0;
                                if (d4 == 0) { sr = tr; sc = tc; }
                                else if (d4 == 1) { sr = ph - 1 - tc; sc = tr; }
                                else if (d4 == 2) { sr = tr; sc = pw - 1 - tc; }
                                else if (d4 == 3) { sr = tc; sc = tr; }
                                else if (d4 == 4) { sr = ph - 1 - tr; sc = pw - 1 - tc; }
                                else if (d4 == 5) { sr = tc; sc = pw - 1 - tr; }
                                else if (d4 == 6) { sr = ph - 1 - tr; sc = tc; }
                                else { sr = ph - 1 - tc; sc = pw - 1 - tr; }
                                uint8_t tv = tmpl[sr][sc];
                                if (tv != bg && out->c[(br + tr) * w + (bc + tc)] == bg) {
                                    out->c[(br + tr) * w + (bc + tc)] = tv;
                                    changed = 1;
                                }
                            }
                        }
                        goto next_obj;
                    }
                }
            }
        }
        next_obj:;
    }
    return changed;
}

/* ---------- Bitboard Family 11: Exact 3x3 Moore & 4-Neighbor Fixpoint Cellular Rules ---------- */
static void run_ca_rules(ZTask *t) {
    /* Induce exact cell transition rule on (center_is_bg, center_col, n_fg_4, same_col_4) -> new_col */
    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }
    if (!same_dim) return;

    /* Rule signature: (is_bg ? 0 : 1, n_fg_4 in 0..4, n_fg_8 in 0..8) -> output color or KEEP(255) */
    uint8_t tbl[2][5][9];
    int tbl_cnt[2][5][9];
    int tbl_pairs[2][5][9];
    memset(tbl, 254, sizeof(tbl)); /* 254 = unset, 255 = keep */
    memset(tbl_cnt, 0, sizeof(tbl_cnt));
    memset(tbl_pairs, 0, sizeof(tbl_pairs));
    int conflict = 0;
    for (int k = 0; k < t->n_tr && !conflict; k++) {
        const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
        int h = x->h, w = x->w;
        uint8_t bg = g_bg(x);
        for (int r = 0; r < h && !conflict; r++) {
            for (int c = 0; c < w; c++) {
                uint8_t xv = x->c[r * w + c], yv = y->c[r * w + c];
                int is_fg = (xv != bg) ? 1 : 0;
                int n4 = 0, n8 = 0;
                for (int dr = -1; dr <= 1; dr++) {
                    for (int dc = -1; dc <= 1; dc++) {
                        if (dr == 0 && dc == 0) continue;
                        int nr = r + dr, nc = c + dc;
                        if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                        if (x->c[nr * w + nc] != bg) {
                            n8++;
                            if (dr == 0 || dc == 0) n4++;
                        }
                    }
                }
                uint8_t target = (yv == xv) ? 255 : yv;
                uint8_t *slot = &tbl[is_fg][n4][n8];
                if (*slot == 254) *slot = target;
                else if (*slot != target) { conflict = 1; break; }
                tbl_cnt[is_fg][n4][n8]++;
                if (k < 16) tbl_pairs[is_fg][n4][n8] |= (1 << k);
            }
        }
    }
    if (conflict) return;
    {
        int n_chg_ca = 0;
        for (int fg = 0; fg < 2; fg++) for (int n4 = 0; n4 < 5; n4++) for (int n8 = 0; n8 < 9; n8++) {
            if (tbl[fg][n4][n8] < 10) {
                n_chg_ca++;
                if (tbl_cnt[fg][n4][n8] < 2) return;
                if (t->n_tr >= 2 && __builtin_popcount((unsigned)tbl_pairs[fg][n4][n8]) < 2) return;
            }
        }
        if (n_chg_ca == 0 || n_chg_ca > 5) return;
    }

    Grid tr_p[MAX_PAIRS], te_p[MAX_TEST];
    int all_ok = 1;
    for (int k = 0; k < t->n_tr; k++) {
        const Grid *x = &t->tr_in[k];
        Grid *p = &tr_p[k];
        int h = x->h, w = x->w;
        uint8_t bg = g_bg(x);
        *p = *x;
        for (int r = 0; r < h; r++) {
            for (int c = 0; c < w; c++) {
                uint8_t xv = x->c[r * w + c];
                int is_fg = (xv != bg) ? 1 : 0;
                int n4 = 0, n8 = 0;
                for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                    if (dr == 0 && dc == 0) continue;
                    int nr = r + dr, nc = c + dc;
                    if (nr >= 0 && nr < h && nc >= 0 && nc < w && x->c[nr * w + nc] != bg) {
                        n8++; if (dr == 0 || dc == 0) n4++;
                    }
                }
                uint8_t rule = tbl[is_fg][n4][n8];
                if (rule < 10) p->c[r * w + c] = rule;
            }
        }
        if (!g_eq(p, &t->tr_out[k])) { all_ok = 0; break; }
    }
    if (!all_ok) return;

    for (int k = 0; k < t->n_te; k++) {
        const Grid *x = &t->te_in[k];
        Grid *p = &te_p[k];
        int h = x->h, w = x->w;
        uint8_t bg = g_bg(x);
        *p = *x;
        for (int r = 0; r < h; r++) {
            for (int c = 0; c < w; c++) {
                uint8_t xv = x->c[r * w + c];
                int is_fg = (xv != bg) ? 1 : 0;
                int n4 = 0, n8 = 0;
                for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                    if (dr == 0 && dc == 0) continue;
                    int nr = r + dr, nc = c + dc;
                    if (nr >= 0 && nr < h && nc >= 0 && nc < w && x->c[nr * w + nc] != bg) {
                        n8++; if (dr == 0 || dc == 0) n4++;
                    }
                }
                uint8_t rule = tbl[is_fg][n4][n8];
                if (rule < 10) p->c[r * w + c] = rule;
            }
        }
    }
    record_sol(t, "c11_moore_n4_n8_ca", 4, te_p);
}

/* ---------- Bitboard Family 12: Extract Under Solid-Rectangle Mask via Symmetry or Period ---------- */
static int find_largest_solid_rect_of_color(const Grid *in, int col, int *out_r0, int *out_r1, int *out_c0, int *out_c1) {
    int h = in->h, w = in->w;
    int heights[32] = {0};
    int best_area = 0, br0 = 0, br1 = -1, bc0 = 0, bc1 = -1;
    for (int r = 0; r < h; r++) {
        for (int c = 0; c < w; c++) {
            heights[c] = (in->c[r * w + c] == col) ? (heights[c] + 1) : 0;
        }
        for (int c = 0; c < w; c++) {
            if (heights[c] < 2) continue;
            int min_h = heights[c];
            for (int c2 = c; c2 < w && heights[c2] >= 2; c2++) {
                if (heights[c2] < min_h) min_h = heights[c2];
                int rw = c2 - c + 1;
                if (rw >= 2 && min_h * rw > best_area && !(min_h == h && rw == w)) {
                    best_area = min_h * rw;
                    br0 = r - min_h + 1; br1 = r;
                    bc0 = c; bc1 = c2;
                }
            }
        }
    }
    if (best_area < 4) return 0;
    *out_r0 = br0; *out_r1 = br1; *out_c0 = bc0; *out_c1 = bc1;
    return 1;
}

static int op_extract_masked_by_sym_or_period(const Grid *in, Grid *out, int param) {
    /* param: 0=any solid rect >=2x2 of uniform color (even if color recurs elsewhere), 1..9=specific mask color */
    int h = in->h, w = in->w;
    if (h < 4 || w < 4) return 0;
    for (int col = 0; col < 10; col++) {
        if (param >= 1 && col != param) continue;
        int r0 = h, r1 = -1, c0 = w, c1 = -1, cnt = 0;
        for (int r = 0; r < h; r++) {
            for (int c = 0; c < w; c++) {
                if (in->c[r * w + c] == col) {
                    cnt++;
                    if (r < r0) r0 = r; if (r > r1) r1 = r;
                    if (c < c0) c0 = c; if (c > c1) c1 = c;
                }
            }
        }
        int use_rect = 0;
        if (cnt >= 4) {
            int mh0 = r1 - r0 + 1, mw0 = c1 - c0 + 1;
            if (mh0 >= 2 && mw0 >= 2 && mh0 * mw0 == cnt && !(mh0 == h && mw0 == w)) {
                use_rect = 1;
            } else if (find_largest_solid_rect_of_color(in, col, &r0, &r1, &c0, &c1)) {
                use_rect = 1;
            }
        }
        if (!use_rect) continue;
        int mh = r1 - r0 + 1, mw = c1 - c0 + 1;
        if (mh < 2 || mw < 2 || (mh == h && mw == w)) continue;

        /* Try 7 global D4 symmetries (0=H, 1=V, 2=Rot180, 3=Diag, 4=AntiDiag, 5=Rot90, 6=Rot270) */
        for (int mode = 0; mode < 7; mode++) {
            if (mode >= 3 && h != w) continue;
            int ok = 1, valid_fill = 1;
            for (int r = 0; r < h && ok; r++) {
                for (int c = 0; c < w; c++) {
                    int in_mask = (r >= r0 && r <= r1 && c >= c0 && c <= c1);
                    if (in_mask) continue;
                    int tr = 0, tc = 0;
                    if (mode < 5) sym_apply_cell(r, c, h, w, mode, &tr, &tc);
                    else if (mode == 5) { tr = c; tc = h - 1 - r; }
                    else { tr = w - 1 - c; tc = r; }
                    int t_in_mask = (tr >= r0 && tr <= r1 && tc >= c0 && tc <= c1);
                    if (!t_in_mask && in->c[r * w + c] != in->c[tr * w + tc]) {
                        ok = 0; break;
                    }
                }
            }
            if (!ok) continue;
            out->h = mh; out->w = mw;
            for (int r = r0; r <= r1 && valid_fill; r++) {
                for (int c = c0; c <= c1; c++) {
                    int tr = 0, tc = 0;
                    if (mode < 5) sym_apply_cell(r, c, h, w, mode, &tr, &tc);
                    else if (mode == 5) { tr = c; tc = h - 1 - r; }
                    else { tr = w - 1 - c; tc = r; }
                    if (tr >= r0 && tr <= r1 && tc >= c0 && tc <= c1) { valid_fill = 0; break; }
                    out->c[(r - r0) * mw + (c - c0)] = in->c[tr * w + tc];
                }
            }
            if (valid_fill) return 1;
        }

        /* Collect consensus across ALL valid shifted-axis H, V, Rot180 symmetries */
        {
            uint8_t votes[MAX_CELLS][10];
            int has_vote[MAX_CELLS];
            memset(votes, 0, (size_t)(mh * mw) * 10);
            memset(has_vote, 0, (size_t)(mh * mw) * sizeof(int));
            int n_syms = 0;
            for (int smode = 0; smode < 3; smode++) {
                int sr_lo = (smode == 0) ? 0 : (h - 4), sr_hi = (smode == 0) ? 0 : (h + 4);
                int sc_lo = (smode == 1) ? 0 : (w - 4), sc_hi = (smode == 1) ? 0 : (w + 4);
                for (int sr = sr_lo; sr <= sr_hi; sr++) {
                    if (sr < 0) continue;
                    for (int sc = sc_lo; sc <= sc_hi; sc++) {
                        if (sc < 0) continue;
                        int ok = 1, overlap = 0;
                        for (int r = 0; r < h && ok; r++) {
                            for (int c = 0; c < w; c++) {
                                if (r >= r0 && r <= r1 && c >= c0 && c <= c1) continue;
                                int tr = (smode == 0) ? r : (sr - r);
                                int tc = (smode == 1) ? c : (sc - c);
                                if (tr < 0 || tr >= h || tc < 0 || tc >= w) continue;
                                if (tr >= r0 && tr <= r1 && tc >= c0 && tc <= c1) continue;
                                overlap++;
                                if (in->c[r * w + c] != in->c[tr * w + tc]) { ok = 0; break; }
                            }
                        }
                        if (!ok || overlap < (h * w) / 4) continue;
                        n_syms++;
                        for (int r = r0; r <= r1; r++) {
                            for (int c = c0; c <= c1; c++) {
                                int tr = (smode == 0) ? r : (sr - r);
                                int tc = (smode == 1) ? c : (sc - c);
                                if (tr >= 0 && tr < h && tc >= 0 && tc < w &&
                                    !(tr >= r0 && tr <= r1 && tc >= c0 && tc <= c1)) {
                                    uint8_t val = in->c[tr * w + tc];
                                    int idx = (r - r0) * mw + (c - c0);
                                    if (val < 10 && votes[idx][val] < 250) votes[idx][val]++;
                                    has_vote[idx] = 1;
                                }
                            }
                        }
                    }
                }
            }
            if (n_syms > 0) {
                int all_filled = 1;
                out->h = mh; out->w = mw;
                for (int idx = 0; idx < mh * mw; idx++) {
                    if (!has_vote[idx]) { all_filled = 0; break; }
                    int bc = 0, bn = -1;
                    for (int c = 0; c < 10; c++) {
                        if (votes[idx][c] > bn) { bn = votes[idx][c]; bc = c; }
                    }
                    out->c[idx] = (uint8_t)bc;
                }
                if (all_filled) return 1;
            }
        }

        /* Try 2D periodic lattice outside the mask */
        for (int pr = 1; pr <= (h / 2 < 15 ? h / 2 : 15); pr++) {
            for (int pc = 1; pc <= (w / 2 < 15 ? w / 2 : 15); pc++) {
                if (pr == 1 && pc == 1) continue;
                uint8_t tile[15][15];
                memset(tile, 255, sizeof(tile));
                int ok = 1;
                for (int r = 0; r < h && ok; r++) {
                    for (int c = 0; c < w; c++) {
                        if (r >= r0 && r <= r1 && c >= c0 && c <= c1) continue;
                        uint8_t v = in->c[r * w + c];
                        uint8_t *slot = &tile[r % pr][c % pc];
                        if (*slot == 255) *slot = v;
                        else if (*slot != v) { ok = 0; break; }
                    }
                }
                if (!ok) continue;
                int full = 1;
                out->h = mh; out->w = mw;
                for (int r = r0; r <= r1 && full; r++) {
                    for (int c = c0; c <= c1; c++) {
                        uint8_t tv = tile[r % pr][c % pc];
                        if (tv == 255) { full = 0; break; }
                        out->c[(r - r0) * mw + (c - c0)] = tv;
                    }
                }
                if (full) return 1;
            }
        }
    }
    return 0;
}

/* ---------- Bitboard Family 13: Enclosed-Room Seed Flood (Voronoi / Partition Flood) ---------- */
static int op_room_seed_flood(const Grid *in, Grid *out, int param) {
    /* param: 0=auto dominant room color + 2nd-most-freq or barrier color, 1..9=explicit barrier col */
    int h = in->h, w = in->w, n = h * w;
    int cnt[10] = {0};
    for (int i = 0; i < n; i++) if (in->c[i] < 10) cnt[in->c[i]]++;
    int room_col = 0;
    for (int k = 1; k < 10; k++) if (cnt[k] > cnt[room_col]) room_col = k;

    int barrier = -1;
    if (param >= 1 && param <= 9) {
        barrier = param;
    } else {
        int best_c = -1, best_n = 0;
        for (int k = 0; k < 10; k++) {
            if (k != room_col && cnt[k] > best_n) { best_n = cnt[k]; best_c = k; }
        }
        barrier = best_c;
    }
    if (barrier < 0 || barrier == room_col || cnt[barrier] < 4) return 0;

    /* BFS over non-barrier cells seeded simultaneously from all seed colors (not room_col, not barrier) */
    uint8_t dist[MAX_CELLS];
    uint8_t owner[MAX_CELLS];
    uint16_t queue[MAX_CELLS];
    memset(dist, 255, (size_t)n);
    memset(owner, 255, (size_t)n);
    int qh = 0, qt = 0;
    for (int i = 0; i < n; i++) {
        uint8_t v = in->c[i];
        if (v != room_col && v != barrier) {
            dist[i] = 0;
            owner[i] = v;
            queue[qt++] = (uint16_t)i;
        }
    }
    if (qt == 0) return 0;

    int changed = 0;
    while (qh < qt) {
        int cur = queue[qh++];
        int r = cur / w, c = cur % w;
        int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
        for (int d = 0; d < 4; d++) {
            int nr = r + dr[d], nc = c + dc[d];
            if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
            int ni = nr * w + nc;
            if (in->c[ni] == barrier) continue;
            if (dist[ni] == 255) {
                dist[ni] = (uint8_t)(dist[cur] + 1);
                owner[ni] = owner[cur];
                queue[qt++] = (uint16_t)ni;
                changed = 1;
            }
        }
    }
    if (!changed) return 0;
    *out = *in;
    for (int i = 0; i < n; i++) {
        if (in->c[i] == room_col && owner[i] < 10) out->c[i] = owner[i];
    }
    return 1;
}

/* ---------- Bitboard Family 14: 2-Hop Morphological Center + 4-Neighbor Propagation ---------- */
static void run_2pass_morph_ca(ZTask *t) {
    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }
    if (!same_dim) return;

    /* For each train pair, check if changed cells have uniform target color `tcol` and original color `scol`,
     * and whether they equal (seed centers where n4_same == req_n4 [or n8_same == req_n8]) OR their 4-neighbors of `scol`! */
    for (int req_mode = 0; req_mode < 3 && t->n_sols < MAX_SOLS; req_mode++) {
        /* req_mode: 0 -> n4_same == 4 (plus center), 1 -> n8_same == 8 (3x3 center), 2 -> n4_same == 3 (T-junction) */
        for (int prop = 0; prop <= 1 && t->n_sols < MAX_SOLS; prop++) {
            int scol = -1, tcol = -1, ok = 1;
            for (int k = 0; k < t->n_tr && ok; k++) {
                const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
                int h = x->h, w = x->w;
                uint8_t seed[MAX_CELLS] = {0};
                for (int r = 0; r < h; r++) {
                    for (int c = 0; c < w; c++) {
                        uint8_t xv = x->c[r * w + c];
                        int n4s = 0, n8s = 0;
                        for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                            if (dr == 0 && dc == 0) continue;
                            int nr = r + dr, nc = c + dc;
                            if (nr >= 0 && nr < h && nc >= 0 && nc < w && x->c[nr * w + nc] == xv) {
                                n8s++; if (dr == 0 || dc == 0) n4s++;
                            }
                        }
                        if ((req_mode == 0 && n4s == 4) || (req_mode == 1 && n8s == 8) || (req_mode == 2 && n4s == 3)) {
                            seed[r * w + c] = 1;
                        }
                    }
                }
                uint8_t mark[MAX_CELLS] = {0};
                for (int r = 0; r < h; r++) {
                    for (int c = 0; c < w; c++) {
                        int idx = r * w + c;
                        if (seed[idx]) mark[idx] = 1;
                        else if (prop == 1) {
                            uint8_t xv = x->c[idx];
                            int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
                            for (int d = 0; d < 4; d++) {
                                int nr = r + dr[d], nc = c + dc[d];
                                if (nr >= 0 && nr < h && nc >= 0 && nc < w && seed[nr * w + nc] && x->c[nr * w + nc] == xv) {
                                    mark[idx] = 1; break;
                                }
                            }
                        }
                    }
                }
                for (int i = 0; i < h * w; i++) {
                    uint8_t xv = x->c[i], yv = y->c[i];
                    if (xv != yv) {
                        if (!mark[i]) { ok = 0; break; }
                        if (scol == -1) scol = xv; else if (scol != xv) { ok = 0; break; }
                        if (tcol == -1) tcol = yv; else if (tcol != yv) { ok = 0; break; }
                    } else if (mark[i] && scol != -1 && xv == scol) {
                        ok = 0; break;
                    }
                }
            }
            if (!ok || scol < 0 || tcol < 0) continue;
            if (req_mode == 1 && scol == (int)g_bg(&t->tr_in[0])) continue;
            /* Double-check exact fit on train and apply to test */
            int exact = 1;
            Grid tr_p[MAX_PAIRS], te_p[MAX_TEST];
            for (int k = 0; k < t->n_tr + t->n_te; k++) {
                const Grid *x = (k < t->n_tr) ? &t->tr_in[k] : &t->te_in[k - t->n_tr];
                Grid *out = (k < t->n_tr) ? &tr_p[k] : &te_p[k - t->n_tr];
                int h = x->h, w = x->w;
                *out = *x;
                uint8_t seed[MAX_CELLS] = {0};
                for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                    if (x->c[r * w + c] != scol) continue;
                    int n4s = 0, n8s = 0;
                    for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                        if (dr == 0 && dc == 0) continue;
                        int nr = r + dr, nc = c + dc;
                        if (nr >= 0 && nr < h && nc >= 0 && nc < w && x->c[nr * w + nc] == scol) {
                            n8s++; if (dr == 0 || dc == 0) n4s++;
                        }
                    }
                    if ((req_mode == 0 && n4s == 4) || (req_mode == 1 && n8s == 8) || (req_mode == 2 && n4s == 3)) seed[r * w + c] = 1;
                }
                for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                    int idx = r * w + c;
                    if (x->c[idx] != scol) continue;
                    int hit = seed[idx];
                    if (!hit && prop == 1) {
                        int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
                        for (int d = 0; d < 4; d++) {
                            int nr = r + dr[d], nc = c + dc[d];
                            if (nr >= 0 && nr < h && nc >= 0 && nc < w && seed[nr * w + nc]) { hit = 1; break; }
                        }
                    }
                    if (hit) out->c[idx] = (uint8_t)tcol;
                }
                if (k < t->n_tr && !g_eq(out, &t->tr_out[k])) { exact = 0; break; }
            }
            if (exact) {
                char nm[64];
                snprintf(nm, sizeof(nm), "c11_2pass_morph_%d_p%d", req_mode, prop);
                record_sol(t, nm, 4, te_p);
            }
        }
    }
}

/* ---------- Bitboard Family 15: Directional 4-Neighbor CA & Contact Recolor ---------- */
static void run_directional_ca_rules(ZTask *t) {
    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }
    if (!same_dim) return;

    /* A. Directional mask (is_fg, has_N_fg, has_S_fg, has_E_fg, has_W_fg) -> target color or KEEP */
    uint8_t dtbl[2][16];
    int dcnt[2][16];
    int dpairs[2][16];
    memset(dtbl, 254, sizeof(dtbl)); /* 254 unset, 255 keep */
    memset(dcnt, 0, sizeof(dcnt));
    memset(dpairs, 0, sizeof(dpairs));
    int d_ok = 1;
    for (int k = 0; k < t->n_tr && d_ok; k++) {
        const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
        int h = x->h, w = x->w;
        uint8_t bg = g_bg(x);
        for (int r = 0; r < h && d_ok; r++) for (int c = 0; c < w; c++) {
            uint8_t xv = x->c[r * w + c], yv = y->c[r * w + c];
            if (xv >= 10 || yv >= 10) { d_ok = 0; break; }
            int fg = (xv != bg) ? 1 : 0;
            int mask = 0;
            if (r > 0 && x->c[(r - 1) * w + c] != bg) mask |= 1;
            if (r + 1 < h && x->c[(r + 1) * w + c] != bg) mask |= 2;
            if (c + 1 < w && x->c[r * w + c + 1] != bg) mask |= 4;
            if (c > 0 && x->c[r * w + c - 1] != bg) mask |= 8;
            uint8_t rule = (xv == yv) ? 255 : yv;
            if (dtbl[fg][mask] == 254) dtbl[fg][mask] = rule;
            else if (dtbl[fg][mask] != rule) { d_ok = 0; break; }
            dcnt[fg][mask]++;
            if (k < 16) dpairs[fg][mask] |= (1 << k);
        }
    }
    if (d_ok) {
        int any_change = 0;
        for (int fg = 0; fg < 2 && d_ok; fg++) for (int m = 0; m < 16; m++) {
            if (dtbl[fg][m] < 10) {
                any_change++;
                if (dcnt[fg][m] < 2) { d_ok = 0; break; }
                if (t->n_tr >= 2 && __builtin_popcount((unsigned)dpairs[fg][m]) < 2) { d_ok = 0; break; }
            }
        }
        if (d_ok && any_change > 0 && any_change <= 5) {
            Grid te_p[MAX_TEST];
            for (int k = 0; k < t->n_te; k++) {
                const Grid *x = &t->te_in[k];
                Grid *p = &te_p[k];
                *p = *x;
                int h = x->h, w = x->w;
                uint8_t bg = g_bg(x);
                for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                    uint8_t xv = x->c[r * w + c];
                    int fg = (xv != bg) ? 1 : 0;
                    int mask = 0;
                    if (r > 0 && x->c[(r - 1) * w + c] != bg) mask |= 1;
                    if (r + 1 < h && x->c[(r + 1) * w + c] != bg) mask |= 2;
                    if (c + 1 < w && x->c[r * w + c + 1] != bg) mask |= 4;
                    if (c > 0 && x->c[r * w + c - 1] != bg) mask |= 8;
                    if (dtbl[fg][mask] < 10) p->c[r * w + c] = dtbl[fg][mask];
                }
            }
            record_sol(t, "c11_dir4_ca", 4, te_p);
            if (t->n_sols >= MAX_SOLS) return;
        }
    }

    /* B. Color-pair contact recolor: cell of color `src_col` with >=1 (4 or 8) neighbor of `trig_col` -> `dst_col` */
    for (int mode8 = 0; mode8 <= 1 && t->n_sols < MAX_SOLS; mode8++) {
        for (int trig = 0; trig < 10 && t->n_sols < MAX_SOLS; trig++) {
            int map_to[10];
            for (int i = 0; i < 10; i++) map_to[i] = -2;
            int ok = 1, any_chg = 0;
            for (int k = 0; k < t->n_tr && ok; k++) {
                const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
                int h = x->h, w = x->w;
                for (int r = 0; r < h && ok; r++) for (int c = 0; c < w; c++) {
                    uint8_t xv = x->c[r * w + c], yv = y->c[r * w + c];
                    if (xv >= 10 || yv >= 10) { ok = 0; break; }
                    int has_t = 0;
                    for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                        if (dr == 0 && dc == 0) continue;
                        if (!mode8 && dr != 0 && dc != 0) continue;
                        int nr = r + dr, nc = c + dc;
                        if (nr >= 0 && nr < h && nc >= 0 && nc < w && x->c[nr * w + nc] == trig) {
                            has_t = 1; break;
                        }
                    }
                    if (!has_t) {
                        if (xv != yv) { ok = 0; break; }
                    } else {
                        if (xv != yv) any_chg = 1;
                        if (map_to[xv] == -2) map_to[xv] = yv;
                        else if (map_to[xv] != yv) { ok = 0; break; }
                    }
                }
            }
            if (!ok || !any_chg) continue;
            Grid te_p[MAX_TEST];
            for (int k = 0; k < t->n_te; k++) {
                const Grid *x = &t->te_in[k];
                te_p[k] = *x;
                int h = x->h, w = x->w;
                for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                    uint8_t xv = x->c[r * w + c];
                    if (xv >= 10 || map_to[xv] < 0 || map_to[xv] == xv) continue;
                    int has_t = 0;
                    for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                        if (dr == 0 && dc == 0) continue;
                        if (!mode8 && dr != 0 && dc != 0) continue;
                        int nr = r + dr, nc = c + dc;
                        if (nr >= 0 && nr < h && nc >= 0 && nc < w && x->c[nr * w + nc] == trig) {
                            has_t = 1; break;
                        }
                    }
                    if (has_t) te_p[k].c[r * w + c] = (uint8_t)map_to[xv];
                }
            }
            char nm[48];
            snprintf(nm, sizeof(nm), "c11_contact_%d_%d", mode8 ? 8 : 4, trig);
            record_sol(t, nm, 3, te_p);
        }
    }
}

/* ---------- Bitboard Family 16: Generalized Divider-Lattice Pair Logic ---------- */
static void run_divider_pair_rules(ZTask *t) {
    /* Induce exact rule on binary (t0 != bg, t1 != bg) -> fixed out color for 2-tile splits! */
    Grid tr_tiles[MAX_PAIRS][36];
    int tr_nt[MAX_PAIRS];
    int th = -1, tw = -1;
    for (int k = 0; k < t->n_tr; k++) {
        int nr = 0, nc = 0;
        uint8_t dcol = 0;
        tr_nt[k] = split_divider_tiles(&t->tr_in[k], tr_tiles[k], &nr, &nc, &dcol);
        if (tr_nt[k] < 2) return;
        if (tr_tiles[k][0].h != t->tr_out[k].h || tr_tiles[k][0].w != t->tr_out[k].w) return;
        if (k == 0) { th = t->tr_out[0].h; tw = t->tr_out[0].w; }
    }
    if (th <= 0 || tw <= 0) return;

    /* 2-tile logic: (b0 in {0,1}, b1 in {0,1}) -> out color */
    if (tr_nt[0] == 2) {
        int all_two = 1;
        for (int k = 1; k < t->n_tr; k++) if (tr_nt[k] != 2) { all_two = 0; break; }
        if (all_two) {
            int tbl[2][2];
            for (int a = 0; a < 2; a++) for (int b = 0; b < 2; b++) tbl[a][b] = -1;
            int ok = 1;
            for (int k = 0; k < t->n_tr && ok; k++) {
                uint8_t bg = g_bg(&t->tr_in[k]);
                int sz = t->tr_out[k].h * t->tr_out[k].w;
                for (int p = 0; p < sz; p++) {
                    int b0 = (tr_tiles[k][0].c[p] != bg) ? 1 : 0;
                    int b1 = (tr_tiles[k][1].c[p] != bg) ? 1 : 0;
                    uint8_t yv = t->tr_out[k].c[p];
                    if (tbl[b0][b1] == -1) tbl[b0][b1] = yv;
                    else if (tbl[b0][b1] != yv) { ok = 0; break; }
                }
            }
            if (ok) {
                Grid te_p[MAX_TEST];
                int te_ok = 1;
                for (int k = 0; k < t->n_te; k++) {
                    Grid tiles[36];
                    int nr = 0, nc = 0;
                    uint8_t dcol = 0;
                    int nt = split_divider_tiles(&t->te_in[k], tiles, &nr, &nc, &dcol);
                    if (nt != 2) { te_ok = 0; break; }
                    uint8_t bg = g_bg(&t->te_in[k]);
                    te_p[k].h = tiles[0].h; te_p[k].w = tiles[0].w;
                    int sz = te_p[k].h * te_p[k].w;
                    for (int p = 0; p < sz; p++) {
                        int b0 = (tiles[0].c[p] != bg) ? 1 : 0;
                        int b1 = (tiles[1].c[p] != bg) ? 1 : 0;
                        int ov = tbl[b0][b1];
                        te_p[k].c[p] = (uint8_t)(ov >= 0 ? ov : bg);
                    }
                }
                if (te_ok) {
                    record_sol(t, "c11_div_2tile_logic", 3, te_p);
                    if (t->n_sols >= MAX_SOLS) return;
                }
            }
        }
    }

    /* N-tile count logic: number of fg tiles at cell p -> exact out color */
    int cnt_tbl[37];
    for (int i = 0; i <= 36; i++) cnt_tbl[i] = -1;
    int cnt_ok = 1;
    for (int k = 0; k < t->n_tr && cnt_ok; k++) {
        uint8_t bg = g_bg(&t->tr_in[k]);
        int sz = t->tr_out[k].h * t->tr_out[k].w;
        for (int p = 0; p < sz; p++) {
            int fgc = 0;
            for (int ti = 0; ti < tr_nt[k]; ti++) if (tr_tiles[k][ti].c[p] != bg) fgc++;
            uint8_t yv = t->tr_out[k].c[p];
            if (cnt_tbl[fgc] == -1) cnt_tbl[fgc] = yv;
            else if (cnt_tbl[fgc] != yv) { cnt_ok = 0; break; }
        }
    }
    if (cnt_ok) {
        Grid te_p[MAX_TEST];
        int te_ok = 1;
        for (int k = 0; k < t->n_te; k++) {
            Grid tiles[36];
            int nr = 0, nc = 0;
            uint8_t dcol = 0;
            int nt = split_divider_tiles(&t->te_in[k], tiles, &nr, &nc, &dcol);
            if (nt < 2) { te_ok = 0; break; }
            uint8_t bg = g_bg(&t->te_in[k]);
            te_p[k].h = tiles[0].h; te_p[k].w = tiles[0].w;
            int sz = te_p[k].h * te_p[k].w;
            for (int p = 0; p < sz; p++) {
                int fgc = 0;
                for (int ti = 0; ti < nt; ti++) if (tiles[ti].c[p] != bg) fgc++;
                int ov = (fgc <= 36 && cnt_tbl[fgc] >= 0) ? cnt_tbl[fgc] : bg;
                te_p[k].c[p] = (uint8_t)ov;
            }
        }
        if (te_ok) record_sol(t, "c11_div_ntile_cnt", 3, te_p);
    }
}

/* ---------- Bitboard Family 17: Per-Object Relational Physics & Area-Rank Recolor ---------- */
static void run_object_relational_ops(ZTask *t) {
    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }
    if (!same_dim) return;

    /* Mode 0: Recolor each object (8-conn first, then 4-conn) by (is_largest / is_smallest / has_holes) */
    for (int sc = 1; sc >= 0 && t->n_sols < MAX_SOLS; sc--) {
        /* Induce mapping (rank_tag: 0=middle, 1=max_area, 2=min_area, 3=has_holes) -> target color */
        for (int prop = 0; prop < 2 && t->n_sols < MAX_SOLS; prop++) {
            /* prop=0: max vs min area; prop=1: has_holes (holes>0) vs no_holes */
            int tag_col[4] = {-1, -1, -1, -1};
            int ok = 1, any_chg = 0;
            for (int k = 0; k < t->n_tr && ok; k++) {
                const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
                ObjInfo objs[128];
                int n_objs = extract_objs(x, sc, objs);
                if (n_objs < 2) { ok = 0; break; }
                int max_a = objs[0].n_cells, min_a = objs[0].n_cells;
                for (int i = 1; i < n_objs; i++) {
                    if (objs[i].n_cells > max_a) max_a = objs[i].n_cells;
                    if (objs[i].n_cells < min_a) min_a = objs[i].n_cells;
                }
                /* Check bg stayed untouched */
                uint8_t bg = g_bg(x);
                for (int i = 0; i < x->h * x->w; i++) {
                    if (x->c[i] == bg && y->c[i] != bg) { ok = 0; break; }
                }
                if (!ok) break;
                for (int i = 0; i < n_objs && ok; i++) {
                    int tag = 0;
                    if (prop == 0) {
                        if (objs[i].n_cells == max_a) tag = 1;
                        else if (objs[i].n_cells == min_a) tag = 2;
                    } else {
                        tag = (objs[i].holes > 0) ? 3 : 0;
                    }
                    uint8_t yc0 = y->c[objs[i].cells[0]];
                    for (int m = 1; m < objs[i].n_cells; m++) {
                        if (y->c[objs[i].cells[m]] != yc0) { ok = 0; break; }
                    }
                    if (!ok) break;
                    for (int m = 0; m < objs[i].n_cells; m++) {
                        if (y->c[objs[i].cells[m]] != x->c[objs[i].cells[m]]) any_chg = 1;
                    }
                    if (tag_col[tag] == -1) tag_col[tag] = yc0;
                    else if (tag_col[tag] != yc0) { ok = 0; break; }
                }
            }
            if (!ok || !any_chg) continue;
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te; k++) {
                const Grid *x = &t->te_in[k];
                te_p[k] = *x;
                ObjInfo objs[128];
                int n_objs = extract_objs(x, sc, objs);
                if (n_objs == 0) continue;
                int max_a = objs[0].n_cells, min_a = objs[0].n_cells;
                for (int i = 1; i < n_objs; i++) {
                    if (objs[i].n_cells > max_a) max_a = objs[i].n_cells;
                    if (objs[i].n_cells < min_a) min_a = objs[i].n_cells;
                }
                for (int i = 0; i < n_objs; i++) {
                    int tag = 0;
                    if (prop == 0) {
                        if (objs[i].n_cells == max_a) tag = 1;
                        else if (objs[i].n_cells == min_a) tag = 2;
                    } else {
                        tag = (objs[i].holes > 0) ? 3 : 0;
                    }
                    if (tag_col[tag] >= 0) {
                        for (int m = 0; m < objs[i].n_cells; m++) {
                            te_p[k].c[objs[i].cells[m]] = (uint8_t)tag_col[tag];
                        }
                    } else {
                        te_ok = 0;
                        break;
                    }
                }
                if (!te_ok) break;
            }
            if (te_ok) {
                char nm[48];
                snprintf(nm, sizeof(nm), "c11_obj_tag_%d_%d", sc, prop);
                record_sol(t, nm, 3, te_p);
            }
        }
    }
}

/* ---------- Bitboard Family 18: Divider-Lattice Per-Tile In-Place Transform & Broadcast ---------- */
static int split_divider_coords(
    const Grid *in, int rs[16], int re[16], int cs[16], int ce[16], int *out_nr, int *out_nc
) {
    int h = in->h, w = in->w;
    uint8_t bg = g_bg(in);
    int r_sep[MAX_DIM], c_sep[MAX_DIM], n_rs = 0, n_cs = 0;
    for (int r = 0; r < h; r++) {
        uint8_t c0 = in->c[r * w];
        if (c0 == bg) continue;
        int same = 1;
        for (int c = 1; c < w; c++) if (in->c[r * w + c] != c0) { same = 0; break; }
        if (same) r_sep[n_rs++] = r;
    }
    for (int c = 0; c < w; c++) {
        uint8_t r0 = in->c[c];
        if (r0 == bg) continue;
        int same = 1;
        for (int r = 1; r < h; r++) if (in->c[r * w + c] != r0) { same = 0; break; }
        if (same) c_sep[n_cs++] = c;
    }
    if (n_rs == 0 && n_cs == 0) return 0;
    int nr = 0, nc = 0, prev = 0;
    for (int i = 0; i < n_rs && nr < 15; i++) {
        if (r_sep[i] > prev) { rs[nr] = prev; re[nr] = r_sep[i]; nr++; }
        prev = r_sep[i] + 1;
    }
    if (prev < h && nr < 15) { rs[nr] = prev; re[nr] = h; nr++; }
    prev = 0;
    for (int i = 0; i < n_cs && nc < 15; i++) {
        if (c_sep[i] > prev) { cs[nc] = prev; ce[nc] = c_sep[i]; nc++; }
        prev = c_sep[i] + 1;
    }
    if (prev < w && nc < 15) { cs[nc] = prev; ce[nc] = w; nc++; }
    if (nr * nc < 2 || nr * nc > 36) return 0;
    *out_nr = nr; *out_nc = nc;
    return nr * nc;
}

/* Apply any SingleGridOp independently inside each divider panel and reassemble! */
static int op_per_tile_apply(const Grid *in, Grid *out, SingleGridOp tile_op, int param) {
    int rs[16], re[16], cs[16], ce[16], nr = 0, nc = 0;
    if (split_divider_coords(in, rs, re, cs, ce, &nr, &nc) < 2) return 0;
    int w = in->w;
    *out = *in;
    int any_chg = 0;
    for (int rr = 0; rr < nr; rr++) {
        for (int cc = 0; cc < nc; cc++) {
            int th = re[rr] - rs[rr], tw = ce[cc] - cs[cc];
            if (th < 1 || tw < 1 || th > MAX_DIM || tw > MAX_DIM) continue;
            Grid sub, sub_out;
            sub.h = th; sub.w = tw;
            for (int r = 0; r < th; r++) for (int c = 0; c < tw; c++) {
                sub.c[r * tw + c] = in->c[(rs[rr] + r) * w + (cs[cc] + c)];
            }
            if (tile_op(&sub, &sub_out, param) && sub_out.h == th && sub_out.w == tw) {
                for (int r = 0; r < th; r++) for (int c = 0; c < tw; c++) {
                    out->c[(rs[rr] + r) * w + (cs[cc] + c)] = sub_out.c[r * tw + c];
                }
                if (!g_eq(&sub, &sub_out)) any_chg = 1;
            }
        }
    }
    return any_chg;
}

static void run_divider_per_tile_inplace(ZTask *t) {
    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }
    if (!same_dim) return;
    static const struct { SingleGridOp fn; int param; const char *name; } tile_ops[] = {
        {op_fill_enclosed_holes, 0, "tile_fill_holes"},
        {op_symmetry_complete, 1, "tile_sym_h"},
        {op_symmetry_complete, 2, "tile_sym_v"},
        {op_symmetry_complete, 3, "tile_sym_hv"},
        {op_symmetry_complete, 4, "tile_sym_r180"},
        {op_geom_and_gravity, 0, "tile_grav_d"},
        {op_geom_and_gravity, 1, "tile_grav_u"},
        {op_geom_and_gravity, 2, "tile_grav_l"},
        {op_geom_and_gravity, 3, "tile_grav_r"},
        {op_geom_and_gravity, 4, "tile_hollow"},
        {op_bbox_fill, 0, "tile_bbox_col"},
        {op_bbox_fill, 1, "tile_bbox_fg"},
        {op_denoise_and_rays, 0, "tile_denoise4"},
        {op_denoise_and_rays, 4, "tile_inv_bin"},
    };
    int n_to = (int)(sizeof(tile_ops) / sizeof(tile_ops[0]));
    for (int oi = 0; oi < n_to && t->n_sols < MAX_SOLS; oi++) {
        if (now_ms() > t->deadline_ms) break;
        Grid tr_p[MAX_PAIRS];
        int ok = 1;
        for (int k = 0; k < t->n_tr; k++) {
            if (!op_per_tile_apply(&t->tr_in[k], &tr_p[k], tile_ops[oi].fn, tile_ops[oi].param)) {
                ok = 0; break;
            }
        }
        if (!ok) continue;
        int cmap[10], used_map = 0;
        if (!check_with_color_map(tr_p, t->tr_out, t->n_tr, cmap, &used_map)) continue;
        Grid te_p[MAX_TEST];
        for (int k = 0; k < t->n_te; k++) {
            if (!op_per_tile_apply(&t->te_in[k], &te_p[k], tile_ops[oi].fn, tile_ops[oi].param)) { ok = 0; break; }
            if (used_map) apply_cmap(&te_p[k], cmap);
        }
        if (ok) {
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "%s%s", tile_ops[oi].name, used_map ? "+cmap" : "");
            record_sol(t, nm, 3 + (used_map ? 2 : 0), te_p);
        }
    }

    /* Also check exact 2-tile full color-pair lookup `(c0, c1) -> out_col` */
    Grid tr_tiles[MAX_PAIRS][36];
    int tr_nt[MAX_PAIRS];
    for (int k = 0; k < t->n_tr; k++) {
        int nr = 0, nc = 0; uint8_t dcol = 0;
        tr_nt[k] = split_divider_tiles(&t->tr_in[k], tr_tiles[k], &nr, &nc, &dcol);
    }
    if (t->n_tr > 0 && tr_nt[0] == 2) {
        int all_two = 1;
        for (int k = 0; k < t->n_tr; k++) {
            if (tr_nt[k] != 2 || tr_tiles[k][0].h != t->tr_out[k].h || tr_tiles[k][0].w != t->tr_out[k].w) {
                all_two = 0; break;
            }
        }
        if (all_two) {
            int ctbl[10][10];
            for (int a = 0; a < 10; a++) for (int b = 0; b < 10; b++) ctbl[a][b] = -1;
            int cok = 1;
            for (int k = 0; k < t->n_tr && cok; k++) {
                int sz = t->tr_out[k].h * t->tr_out[k].w;
                for (int p = 0; p < sz; p++) {
                    uint8_t c0 = tr_tiles[k][0].c[p], c1 = tr_tiles[k][1].c[p], yv = t->tr_out[k].c[p];
                    if (c0 >= 10 || c1 >= 10 || yv >= 10) { cok = 0; break; }
                    if (ctbl[c0][c1] == -1) ctbl[c0][c1] = yv;
                    else if (ctbl[c0][c1] != yv) { cok = 0; break; }
                }
            }
            if (cok) {
                Grid te_p[MAX_TEST];
                int te_ok = 1;
                for (int k = 0; k < t->n_te; k++) {
                    Grid tiles[36]; int nr = 0, nc = 0; uint8_t dcol = 0;
                    if (split_divider_tiles(&t->te_in[k], tiles, &nr, &nc, &dcol) != 2) { te_ok = 0; break; }
                    te_p[k].h = tiles[0].h; te_p[k].w = tiles[0].w;
                    int sz = te_p[k].h * te_p[k].w;
                    for (int p = 0; p < sz; p++) {
                        uint8_t c0 = tiles[0].c[p], c1 = tiles[1].c[p];
                        int ov = (c0 < 10 && c1 < 10 && ctbl[c0][c1] >= 0) ? ctbl[c0][c1] : g_bg(&t->te_in[k]);
                        te_p[k].c[p] = (uint8_t)ov;
                    }
                }
                if (te_ok) record_sol(t, "c11_div_colorpair_logic", 4, te_p);
            }
        }
    }
}

/* ---------- Bitboard Family 19: Frame Crop, Divider Consensus Broadcast, Obstacle Sliding & Ray Cast ---------- */
/* param: 0=strict interior of largest hollow frame, 1=full frame bbox, 2=interior of >=80%-border frame */
static int op_frame_crop(const Grid *in, Grid *out, int param) {
    int h = in->h, w = in->w;
    if (h < 3 || w < 3) return 0;
    int best_area = -1;
    int br0 = 0, br1 = -1, bc0 = 0, bc1 = -1;
    for (int col = 1; col < 10; col++) {
        int r0 = h, r1 = -1, c0 = w, c1 = -1, cnt = 0;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
            if (in->c[r * w + c] == col) {
                cnt++;
                if (r < r0) r0 = r; if (r > r1) r1 = r;
                if (c < c0) c0 = c; if (c > c1) c1 = c;
            }
        }
        int bh = r1 - r0 + 1, bw = c1 - c0 + 1;
        if (cnt < 8 || bh < 3 || bw < 3) continue;
        if (bh == h && bw == w && param == 1) continue;
        int perim = 2 * (bh + bw) - 4;
        int border_hits = 0;
        for (int c = c0; c <= c1; c++) {
            if (in->c[r0 * w + c] == col) border_hits++;
            if (in->c[r1 * w + c] == col) border_hits++;
        }
        for (int r = r0 + 1; r < r1; r++) {
            if (in->c[r * w + c0] == col) border_hits++;
            if (in->c[r * w + c1] == col) border_hits++;
        }
        int req = (param == 2) ? (perim * 4) / 5 : perim;
        if (border_hits < req) continue;
        int area = bh * bw;
        if (area > best_area) {
            best_area = area; br0 = r0; br1 = r1; bc0 = c0; bc1 = c1;
        }
    }
    if (best_area < 0) return 0;
    if (param == 1) {
        out->h = br1 - br0 + 1; out->w = bc1 - bc0 + 1;
        for (int r = br0; r <= br1; r++) for (int c = bc0; c <= bc1; c++) {
            out->c[(r - br0) * out->w + (c - bc0)] = in->c[r * w + c];
        }
        return 1;
    }
    int ih = br1 - br0 - 1, iw = bc1 - bc0 - 1;
    if (ih < 1 || iw < 1) return 0;
    out->h = ih; out->w = iw;
    for (int r = br0 + 1; r < br1; r++) for (int c = bc0 + 1; c < bc1; c++) {
        out->c[(r - br0 - 1) * iw + (c - bc0 - 1)] = in->c[r * w + c];
    }
    return 1;
}

/* Divider-lattice panel fill & cross-tile consensus pattern broadcast */
/* param: 0=solid fill each non-empty panel with its modal fg, 1=union-mask broadcast into non-empty panels, 2=max-nz template stamp */
static int op_div_consensus_stamp(const Grid *in, Grid *out, int param) {
    int rs[16], re[16], cs[16], ce[16], nr = 0, nc = 0;
    int nt = split_divider_coords(in, rs, re, cs, ce, &nr, &nc);
    if (nt < 2) return 0;
    int w = in->w;
    uint8_t bg = g_bg(in);
    *out = *in;

    if (param == 0) {
        int chg = 0;
        for (int rr = 0; rr < nr; rr++) for (int cc = 0; cc < nc; cc++) {
            int cnt[10] = {0}, best_c = -1, best_n = 0;
            for (int r = rs[rr]; r < re[rr]; r++) for (int c = cs[cc]; c < ce[cc]; c++) {
                uint8_t v = in->c[r * w + c];
                if (v != bg && v < 10) { cnt[v]++; if (cnt[v] > best_n) { best_n = cnt[v]; best_c = v; } }
            }
            if (best_c >= 0) {
                for (int r = rs[rr]; r < re[rr]; r++) for (int c = cs[cc]; c < ce[cc]; c++) {
                    if (out->c[r * w + c] != (uint8_t)best_c) { out->c[r * w + c] = (uint8_t)best_c; chg = 1; }
                }
            }
        }
        return chg;
    }

    int th = re[0] - rs[0], tw = ce[0] - cs[0];
    if (th < 1 || tw < 1 || th > MAX_DIM || tw > MAX_DIM) return 0;
    for (int rr = 0; rr < nr; rr++) if (re[rr] - rs[rr] != th) return 0;
    for (int cc = 0; cc < nc; cc++) if (ce[cc] - cs[cc] != tw) return 0;

    uint8_t mask[MAX_CELLS] = {0};
    int best_tile_r = 0, best_tile_c = 0, best_tile_nz = -1;
    for (int rr = 0; rr < nr; rr++) for (int cc = 0; cc < nc; cc++) {
        int nz = 0;
        for (int r = 0; r < th; r++) for (int c = 0; c < tw; c++) {
            uint8_t v = in->c[(rs[rr] + r) * w + (cs[cc] + c)];
            if (v != bg) { mask[r * tw + c] = 1; nz++; }
        }
        if (nz > best_tile_nz) { best_tile_nz = nz; best_tile_r = rr; best_tile_c = cc; }
    }
    int chg = 0;
    for (int rr = 0; rr < nr; rr++) for (int cc = 0; cc < nc; cc++) {
        int cnt[10] = {0}, dom = -1, dom_n = 0;
        for (int r = 0; r < th; r++) for (int c = 0; c < tw; c++) {
            uint8_t v = in->c[(rs[rr] + r) * w + (cs[cc] + c)];
            if (v != bg && v < 10) { cnt[v]++; if (cnt[v] > dom_n) { dom_n = cnt[v]; dom = v; } }
        }
        if (dom < 0) continue;
        for (int r = 0; r < th; r++) for (int c = 0; c < tw; c++) {
            if (param == 1 && mask[r * tw + c] && out->c[(rs[rr] + r) * w + (cs[cc] + c)] == bg) {
                out->c[(rs[rr] + r) * w + (cs[cc] + c)] = (uint8_t)dom;
                chg = 1;
            } else if (param == 2) {
                uint8_t tv = in->c[(rs[best_tile_r] + r) * w + (cs[best_tile_c] + c)];
                if (tv != bg && out->c[(rs[rr] + r) * w + (cs[cc] + c)] == bg) {
                    out->c[(rs[rr] + r) * w + (cs[cc] + c)] = tv;
                    chg = 1;
                }
            }
        }
    }
    return chg;
}

static void run_slide_to_obstacle(ZTask *t) {
    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }
    if (!same_dim) return;

    /* Detect colors that are stationary on train[0] vs moving */
    const Grid *x0 = &t->tr_in[0], *y0 = &t->tr_out[0];
    uint8_t bg0 = g_bg(x0);
    int fixed_col[10] = {0};
    int any_move_col = 0;
    for (int col = 0; col < 10; col++) {
        if (col == bg0) continue;
        int present = 0, same = 1;
        for (int i = 0; i < x0->h * x0->w; i++) {
            if (x0->c[i] == col || y0->c[i] == col) present = 1;
            if ((x0->c[i] == col) != (y0->c[i] == col)) { same = 0; }
        }
        if (present && same) fixed_col[col] = 1;
        else if (present) any_move_col = 1;
    }
    if (!any_move_col) return;

    for (int dir = 0; dir < 4 && t->n_sols < MAX_SOLS; dir++) {
        /* dir: 0=down, 1=up, 2=left, 3=right */
        Grid tr_p[MAX_PAIRS];
        int any_chg = 0;
        for (int k = 0; k < t->n_tr; k++) {
            const Grid *x = &t->tr_in[k];
            Grid *p = &tr_p[k];
            *p = *x;
            int h = x->h, w = x->w;
            uint8_t bg = g_bg(x);
            for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                uint8_t v = p->c[r * w + c];
                if (v != bg && v < 10 && !fixed_col[v]) p->c[r * w + c] = bg;
            }
            if (dir == 0 || dir == 1) {
                int r_start = (dir == 0) ? h - 1 : 0, step = (dir == 0) ? -1 : 1;
                for (int c = 0; c < w; c++) {
                    for (int idx_r = 0; idx_r < h; idx_r++) {
                        int r = r_start + idx_r * step;
                        uint8_t v = x->c[r * w + c];
                        if (v == bg || v >= 10 || fixed_col[v]) continue;
                        int nr = r;
                        while (nr - step >= 0 && nr - step < h && p->c[(nr - step) * w + c] == bg) nr -= step;
                        p->c[nr * w + c] = v;
                        if (nr != r) any_chg = 1;
                    }
                }
            } else {
                int c_start = (dir == 3) ? w - 1 : 0, step = (dir == 3) ? -1 : 1;
                for (int r = 0; r < h; r++) {
                    for (int idx_c = 0; idx_c < w; idx_c++) {
                        int c = c_start + idx_c * step;
                        uint8_t v = x->c[r * w + c];
                        if (v == bg || v >= 10 || fixed_col[v]) continue;
                        int nc = c;
                        while (nc - step >= 0 && nc - step < w && p->c[r * w + (nc - step)] == bg) nc -= step;
                        p->c[r * w + nc] = v;
                        if (nc != c) any_chg = 1;
                    }
                }
            }
        }
        if (!any_chg) continue;
        int cmap[10], used_map = 0;
        if (!check_with_color_map(tr_p, t->tr_out, t->n_tr, cmap, &used_map)) continue;
        Grid te_p[MAX_TEST];
        for (int k = 0; k < t->n_te; k++) {
            const Grid *x = &t->te_in[k];
            Grid *p = &te_p[k];
            *p = *x;
            int h = x->h, w = x->w;
            uint8_t bg = g_bg(x);
            for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                uint8_t v = p->c[r * w + c];
                if (v != bg && v < 10 && !fixed_col[v]) p->c[r * w + c] = bg;
            }
            if (dir == 0 || dir == 1) {
                int r_start = (dir == 0) ? h - 1 : 0, step = (dir == 0) ? -1 : 1;
                for (int c = 0; c < w; c++) {
                    for (int idx_r = 0; idx_r < h; idx_r++) {
                        int r = r_start + idx_r * step;
                        uint8_t v = x->c[r * w + c];
                        if (v == bg || v >= 10 || fixed_col[v]) continue;
                        int nr = r;
                        while (nr - step >= 0 && nr - step < h && p->c[(nr - step) * w + c] == bg) nr -= step;
                        p->c[nr * w + c] = v;
                    }
                }
            } else {
                int c_start = (dir == 3) ? w - 1 : 0, step = (dir == 3) ? -1 : 1;
                for (int r = 0; r < h; r++) {
                    for (int idx_c = 0; idx_c < w; idx_c++) {
                        int c = c_start + idx_c * step;
                        uint8_t v = x->c[r * w + c];
                        if (v == bg || v >= 10 || fixed_col[v]) continue;
                        int nc = c;
                        while (nc - step >= 0 && nc - step < w && p->c[r * w + (nc - step)] == bg) nc -= step;
                        p->c[r * w + nc] = v;
                    }
                }
            }
            if (used_map) apply_cmap(p, cmap);
        }
        char nm[48];
        snprintf(nm, sizeof(nm), "c11_slide_obs_d%d%s", dir, used_map ? "+cmap" : "");
        record_sol(t, nm, 3 + (used_map ? 2 : 0), te_p);
    }
}

static void run_ray_cast_until_barrier(ZTask *t) {
    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }
    if (!same_dim) return;

    static const int drs[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
    static const int dcs[8] = {0, 0, -1, 1, -1, 1, -1, 1};
    static const int dmasks[4] = {15, 240, 255, 3}; /* 4-ortho, 4-diag, 8-way, N+S */
    for (int scol = 1; scol < 10 && t->n_sols < MAX_SOLS; scol++) {
        for (int dm_i = 0; dm_i < 4 && t->n_sols < MAX_SOLS; dm_i++) {
            int dm = dmasks[dm_i];
            int ray_col = -1, ok = 1, any_chg = 0;
            for (int k = 0; k < t->n_tr && ok; k++) {
                const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
                int h = x->h, w = x->w;
                uint8_t bg = g_bg(x);
                uint8_t hit[MAX_CELLS] = {0};
                for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                    if (x->c[r * w + c] != scol) continue;
                    for (int d = 0; d < 8; d++) {
                        if (!(dm & (1 << d))) continue;
                        int nr = r + drs[d], nc = c + dcs[d];
                        while (nr >= 0 && nr < h && nc >= 0 && nc < w && x->c[nr * w + nc] == bg) {
                            hit[nr * w + nc] = 1;
                            nr += drs[d]; nc += dcs[d];
                        }
                    }
                }
                for (int i = 0; i < h * w; i++) {
                    if (hit[i]) {
                        if (y->c[i] == bg) { ok = 0; break; }
                        if (ray_col == -1) ray_col = y->c[i];
                        else if (ray_col != y->c[i]) { ok = 0; break; }
                        if (y->c[i] != x->c[i]) any_chg = 1;
                    } else if (x->c[i] != y->c[i]) {
                        ok = 0; break;
                    }
                }
            }
            if (!ok || !any_chg || ray_col < 0) continue;
            Grid te_p[MAX_TEST];
            for (int k = 0; k < t->n_te; k++) {
                const Grid *x = &t->te_in[k];
                te_p[k] = *x;
                int h = x->h, w = x->w;
                uint8_t bg = g_bg(x);
                for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                    if (x->c[r * w + c] != scol) continue;
                    for (int d = 0; d < 8; d++) {
                        if (!(dm & (1 << d))) continue;
                        int nr = r + drs[d], nc = c + dcs[d];
                        while (nr >= 0 && nr < h && nc >= 0 && nc < w && x->c[nr * w + nc] == bg) {
                            te_p[k].c[nr * w + nc] = (uint8_t)ray_col;
                            nr += drs[d]; nc += dcs[d];
                        }
                    }
                }
            }
            char nm[48];
            snprintf(nm, sizeof(nm), "c11_ray_%d_m%d", scol, dm_i);
            record_sol(t, nm, 3, te_p);
        }
    }
}

/* ---------- Bitboard Family 20: Grid Compression, Minimal Period, Axis Reflection, Halo & Area/Shape Recolor ---------- */
/* param: 0=drop all-bg rows/cols, 1=deduplicate consecutive identical rows/cols */
static int op_compress_grid(const Grid *in, Grid *out, int param) {
    int h = in->h, w = in->w;
    if (h < 2 && w < 2) return 0;
    uint8_t bg = g_bg(in);
    int keep_r[MAX_DIM], keep_c[MAX_DIM];
    int nr = 0, nc = 0;
    if (param == 0) {
        for (int r = 0; r < h; r++) {
            int nz = 0;
            for (int c = 0; c < w; c++) if (in->c[r * w + c] != bg) { nz = 1; break; }
            if (nz) keep_r[nr++] = r;
        }
        for (int c = 0; c < w; c++) {
            int nz = 0;
            for (int r = 0; r < h; r++) if (in->c[r * w + c] != bg) { nz = 1; break; }
            if (nz) keep_c[nc++] = c;
        }
    } else {
        for (int r = 0; r < h; r++) {
            if (r == 0 || memcmp(&in->c[r * w], &in->c[(r - 1) * w], (size_t)w) != 0) keep_r[nr++] = r;
        }
        for (int c = 0; c < w; c++) {
            int same = (c > 0);
            if (same) {
                for (int r = 0; r < h; r++) if (in->c[r * w + c] != in->c[r * w + c - 1]) { same = 0; break; }
            }
            if (!same) keep_c[nc++] = c;
        }
    }
    if (nr < 1 || nc < 1 || (nr == h && nc == w)) return 0;
    out->h = nr; out->w = nc;
    for (int r = 0; r < nr; r++) for (int c = 0; c < nc; c++) {
        out->c[r * nc + c] = in->c[keep_r[r] * w + keep_c[c]];
    }
    return 1;
}

/* Extract minimal repeating 2D period tile `(pr, pc)` */
static int op_extract_minimal_period(const Grid *in, Grid *out, int param) {
    (void)param;
    int h = in->h, w = in->w;
    if (h < 2 && w < 2) return 0;
    for (int pr = 1; pr <= h; pr++) {
        for (int pc = 1; pc <= w; pc++) {
            if (pr == h && pc == w) continue;
            if (pr > h / 2 && pr != h) continue;
            if (pc > w / 2 && pc != w) continue;
            int ok = 1;
            for (int r = 0; r < h && ok; r++) for (int c = 0; c < w; c++) {
                if (in->c[r * w + c] != in->c[(r % pr) * w + (c % pc)]) { ok = 0; break; }
            }
            if (ok) {
                out->h = pr; out->w = pc;
                for (int r = 0; r < pr; r++) for (int c = 0; c < pc; c++) {
                    out->c[r * pc + c] = in->c[r * w + c];
                }
                return 1;
            }
        }
    }
    return 0;
}

/* Reflect non-bg pixels across a full uniform horizontal or vertical divider axis line */
static int op_mirror_across_marker_line(const Grid *in, Grid *out, int param) {
    (void)param;
    int h = in->h, w = in->w;
    uint8_t bg = g_bg(in);
    *out = *in;
    int chg = 0;
    for (int r = 1; r < h - 1; r++) {
        uint8_t c0 = in->c[r * w];
        if (c0 == bg) continue;
        int same = 1;
        for (int c = 1; c < w; c++) if (in->c[r * w + c] != c0) { same = 0; break; }
        if (same) {
            for (int rr = 0; rr < h; rr++) {
                if (rr == r) continue;
                int mr = 2 * r - rr;
                if (mr < 0 || mr >= h) continue;
                for (int c = 0; c < w; c++) {
                    uint8_t v = in->c[rr * w + c];
                    if (v != bg && out->c[mr * w + c] == bg) { out->c[mr * w + c] = v; chg = 1; }
                }
            }
            if (chg) return 1;
        }
    }
    for (int c = 1; c < w - 1; c++) {
        uint8_t r0 = in->c[c];
        if (r0 == bg) continue;
        int same = 1;
        for (int r = 1; r < h; r++) if (in->c[r * w + c] != r0) { same = 0; break; }
        if (same) {
            for (int cc = 0; cc < w; cc++) {
                if (cc == c) continue;
                int mc = 2 * c - cc;
                if (mc < 0 || mc >= w) continue;
                for (int r = 0; r < h; r++) {
                    uint8_t v = in->c[r * w + cc];
                    if (v != bg && out->c[r * w + mc] == bg) { out->c[r * w + mc] = v; chg = 1; }
                }
            }
            if (chg) return 1;
        }
    }
    return 0;
}

/* Draw 1-pixel 4-neighbor or 8-neighbor halo/outline around fg (or specific src_col) with induced halo_col */
static void run_object_halo_outline(ZTask *t) {
    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }
    if (!same_dim) return;
    for (int mode8 = 0; mode8 <= 1 && t->n_sols < MAX_SOLS; mode8++) {
        for (int scol = -1; scol < 10 && t->n_sols < MAX_SOLS; scol++) {
            int halo_col = -1, ok = 1, any_chg = 0;
            for (int k = 0; k < t->n_tr && ok; k++) {
                const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
                int h = x->h, w = x->w;
                uint8_t bg = g_bg(x);
                if (scol == (int)bg) { ok = 0; break; }
                for (int r = 0; r < h && ok; r++) for (int c = 0; c < w; c++) {
                    uint8_t xv = x->c[r * w + c], yv = y->c[r * w + c];
                    if (xv != bg) {
                        if (xv != yv) { ok = 0; break; }
                        continue;
                    }
                    int has_nb = 0;
                    for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                        if (dr == 0 && dc == 0) continue;
                        if (!mode8 && dr != 0 && dc != 0) continue;
                        int nr = r + dr, nc = c + dc;
                        if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                        uint8_t nv = x->c[nr * w + nc];
                        if (scol < 0 ? (nv != bg) : (nv == (uint8_t)scol)) { has_nb = 1; break; }
                    }
                    if (has_nb) {
                        if (yv == bg) { ok = 0; break; }
                        if (halo_col == -1) halo_col = yv;
                        else if (halo_col != yv) { ok = 0; break; }
                        any_chg = 1;
                    } else if (xv != yv) {
                        ok = 0; break;
                    }
                }
            }
            if (!ok || !any_chg || halo_col < 0) continue;
            Grid te_p[MAX_TEST];
            for (int k = 0; k < t->n_te; k++) {
                const Grid *x = &t->te_in[k];
                te_p[k] = *x;
                int h = x->h, w = x->w;
                uint8_t bg = g_bg(x);
                for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                    if (x->c[r * w + c] != bg) continue;
                    int has_nb = 0;
                    for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                        if (dr == 0 && dc == 0) continue;
                        if (!mode8 && dr != 0 && dc != 0) continue;
                        int nr = r + dr, nc = c + dc;
                        if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                        uint8_t nv = x->c[nr * w + nc];
                        if (scol < 0 ? (nv != bg) : (nv == (uint8_t)scol)) { has_nb = 1; break; }
                    }
                    if (has_nb) te_p[k].c[r * w + c] = (uint8_t)halo_col;
                }
            }
            char nm[48];
            snprintf(nm, sizeof(nm), "c11_halo%d_%d", mode8 ? 8 : 4, scol);
            record_sol(t, nm, 3, te_p);
        }
    }
}

/* Recolor 4-conn objects by exact component cell-count `area -> out_col` */
static void run_object_area_and_shape_recolor(ZTask *t) {
    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }
    if (!same_dim) return;
    for (int sc = 0; sc <= 1 && t->n_sols < MAX_SOLS; sc++) {
        int area_col[MAX_CELLS + 1];
        for (int i = 0; i <= MAX_CELLS; i++) area_col[i] = -1;
        int ok = 1, any_chg = 0, distinct_areas = 0;
        for (int k = 0; k < t->n_tr && ok; k++) {
            const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
            uint8_t bg = g_bg(x);
            for (int i = 0; i < x->h * x->w; i++) if (x->c[i] == bg && y->c[i] != bg) { ok = 0; break; }
            if (!ok) break;
            ObjInfo objs[128];
            int n_objs = extract_objs(x, sc, objs);
            if (n_objs < 2) { ok = 0; break; }
            for (int i = 0; i < n_objs && ok; i++) {
                int a = objs[i].n_cells;
                uint8_t yc0 = y->c[objs[i].cells[0]];
                for (int m = 1; m < a; m++) if (y->c[objs[i].cells[m]] != yc0) { ok = 0; break; }
                if (!ok) break;
                for (int m = 0; m < a; m++) if (y->c[objs[i].cells[m]] != x->c[objs[i].cells[m]]) any_chg = 1;
                if (area_col[a] == -1) { area_col[a] = yc0; distinct_areas++; }
                else if (area_col[a] != yc0) { ok = 0; break; }
            }
        }
        if (!ok || !any_chg || distinct_areas < 2) continue;
        Grid te_p[MAX_TEST];
        int te_ok = 1;
        for (int k = 0; k < t->n_te; k++) {
            const Grid *x = &t->te_in[k];
            te_p[k] = *x;
            ObjInfo objs[128];
            int n_objs = extract_objs(x, sc, objs);
            for (int i = 0; i < n_objs; i++) {
                int a = objs[i].n_cells;
                if (a > MAX_CELLS || area_col[a] < 0) { te_ok = 0; break; }
                for (int m = 0; m < a; m++) te_p[k].c[objs[i].cells[m]] = (uint8_t)area_col[a];
            }
            if (!te_ok) break;
        }
        if (te_ok) {
            char nm[48];
            snprintf(nm, sizeof(nm), "c11_area_recolor_%d", sc);
            record_sol(t, nm, 3, te_p);
        }
    }
}

/* ---------- Bitboard Family 21: AlexNot Bongard Object Separator, Subgrid Partition Algebra & Strong Symmetry ---------- */
/* Bongard separator: test universal single-feature object predicates -> {KEEP, DELETE_BG, RECOLOR_C} */
static int eval_bongard_pred(const ObjInfo *all_objs, const ObjInfo *o, int n_objs, int max_a, int min_a, int pid) {
    int bh = o->r1 - o->r0 + 1, bw = o->c1 - o->c0 + 1;
    switch (pid) {
        case 0: return o->holes > 0;
        case 1: return o->holes == 0;
        case 2: return o->n_cells == max_a && max_a > min_a;
        case 3: return o->n_cells == min_a && max_a > min_a;
        case 4: return o->n_cells == bh * bw;
        case 5: return o->n_cells < bh * bw;
        case 6: return bh == bw;
        case 7: return o->color_count > 1;
        case 8: return o->n_cells == 1;
        case 9: return o->n_cells > 1;
        default: {
            int cnt = 0;
            for (int j = 0; j < n_objs; j++) {
                if (all_objs[j].n_cells == o->n_cells) cnt++;
            }
            return cnt == 1;
        }
    }
}

static void run_bongard_object_rules(ZTask *t) {
    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }
    if (!same_dim) return;
    /* Check unique_area (pid=10) before generic extrema (pid=2,3) and 8-conn before 4-conn */
    static const int pid_order[11] = {0, 1, 10, 4, 5, 6, 7, 8, 9, 2, 3};
    for (int conn8 = 1; conn8 >= 0 && t->n_sols < MAX_SOLS; conn8--) {
        for (int sc = 1; sc >= 0 && t->n_sols < MAX_SOLS; sc--) {
            for (int pi = 0; pi < 11 && t->n_sols < MAX_SOLS; pi++) {
                int pid = pid_order[pi];
                /* Action when pred==1 (act_t) and pred==0 (act_f): -2=unset, -1=KEEP, 0..9=fill_color */
                int act_t = -2, act_f = -2, ok = 1, any_chg = 0;
                for (int k = 0; k < t->n_tr && ok; k++) {
                    const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
                    uint8_t bg = g_bg(x);
                    for (int i = 0; i < x->h * x->w; i++) if (x->c[i] == bg && y->c[i] != bg) { ok = 0; break; }
                    if (!ok) break;
                    ObjInfo objs[128];
                    int n_objs = extract_objs_conn(x, sc, conn8, objs);
                    if (n_objs < 2) { ok = 0; break; }
                    int max_a = objs[0].n_cells, min_a = objs[0].n_cells;
                    for (int i = 1; i < n_objs; i++) {
                        if (objs[i].n_cells > max_a) max_a = objs[i].n_cells;
                        if (objs[i].n_cells < min_a) min_a = objs[i].n_cells;
                    }
                    for (int i = 0; i < n_objs && ok; i++) {
                        int keep_all = 1, unif = 1;
                        uint8_t yc0 = y->c[objs[i].cells[0]];
                        for (int m = 0; m < objs[i].n_cells; m++) {
                            uint8_t xv = x->c[objs[i].cells[m]], yv = y->c[objs[i].cells[m]];
                            if (xv != yv) { keep_all = 0; any_chg = 1; }
                            if (yv != yc0) unif = 0;
                        }
                        int cur_act = keep_all ? -1 : (unif ? (int)yc0 : -3);
                        if (cur_act == -3) { ok = 0; break; }
                        int pval = eval_bongard_pred(objs, &objs[i], n_objs, max_a, min_a, pid);
                        int *slot = pval ? &act_t : &act_f;
                        if (*slot == -2) *slot = cur_act;
                        else if (*slot != cur_act) { ok = 0; break; }
                    }
                }
                if (!ok || !any_chg || act_t == act_f || act_t == -2 || act_f == -2) continue;
                Grid te_p[MAX_TEST];
                for (int k = 0; k < t->n_te; k++) {
                    const Grid *x = &t->te_in[k];
                    te_p[k] = *x;
                    ObjInfo objs[128];
                    int n_objs = extract_objs_conn(x, sc, conn8, objs);
                    if (n_objs == 0) continue;
                    int max_a = objs[0].n_cells, min_a = objs[0].n_cells;
                    for (int i = 1; i < n_objs; i++) {
                        if (objs[i].n_cells > max_a) max_a = objs[i].n_cells;
                        if (objs[i].n_cells < min_a) min_a = objs[i].n_cells;
                    }
                    for (int i = 0; i < n_objs; i++) {
                        int pval = eval_bongard_pred(objs, &objs[i], n_objs, max_a, min_a, pid);
                        int act = pval ? act_t : act_f;
                        if (act >= 0) {
                            for (int m = 0; m < objs[i].n_cells; m++) te_p[k].c[objs[i].cells[m]] = (uint8_t)act;
                        }
                    }
                }
                char nm[48];
                snprintf(nm, sizeof(nm), "c11_bongard_%d_%d_p%d", conn8, sc, pid);
                record_sol(t, nm, 3, te_p);
            }
        }
    }
}

/* Uniform subgrid partition selector/combinator for `smaller` outputs (h_in = kr * h_out, w_in = kc * w_out) */
static void run_subgrid_partition_select(ZTask *t) {
    if (t->n_tr <= 0) return;
    int h0 = t->tr_out[0].h, w0 = t->tr_out[0].w;
    for (int k = 0; k < t->n_tr; k++) {
        int hi = t->tr_in[k].h, wi = t->tr_in[k].w;
        int ho = t->tr_out[k].h, wo = t->tr_out[k].w;
        if (ho <= 0 || wo <= 0 || hi % ho != 0 || wi % wo != 0) return;
        if ((hi / ho) * (wi / wo) < 2) return;
        if (ho != h0 || wo != w0) { /* allow variable dims if ratio constant */ }
    }
    /* mode 0: unique tile; 1: max_nz tile; 2: min_nz(>0) tile; 3: OR; 4: AND; 5: XOR; 6: MAJORITY */
    for (int mode = 0; mode <= 6 && t->n_sols < MAX_SOLS; mode++) {
        int ok = 1;
        for (int k = 0; k < t->n_tr && ok; k++) {
            const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
            int ho = y->h, wo = y->w, kr = x->h / ho, kc = x->w / wo;
            int nt = kr * kc;
            if (nt > 36) { ok = 0; break; }
            uint8_t bg = g_bg(x);
            Grid tiles[36];
            int nz[36];
            for (int tr = 0; tr < kr; tr++) for (int tc = 0; tc < kc; tc++) {
                int ti = tr * kc + tc;
                tiles[ti].h = ho; tiles[ti].w = wo; nz[ti] = 0;
                for (int r = 0; r < ho; r++) for (int c = 0; c < wo; c++) {
                    uint8_t v = x->c[(tr * ho + r) * x->w + (tc * wo + c)];
                    tiles[ti].c[r * wo + c] = v;
                    if (v != bg) nz[ti]++;
                }
            }
            Grid pred = *y;
            if (mode == 0) {
                int uniq = -1;
                for (int i = 0; i < nt; i++) {
                    int eq = 0;
                    for (int j = 0; j < nt; j++) if (i != j && g_eq(&tiles[i], &tiles[j])) { eq = 1; break; }
                    if (!eq) { uniq = i; break; }
                }
                if (uniq < 0) { ok = 0; break; }
                pred = tiles[uniq];
            } else if (mode == 1 || mode == 2) {
                int best = -1;
                for (int i = 0; i < nt; i++) {
                    if (mode == 2 && nz[i] == 0) continue;
                    if (best < 0 || (mode == 1 ? nz[i] > nz[best] : nz[i] < nz[best])) best = i;
                }
                if (best < 0) { ok = 0; break; }
                pred = tiles[best];
            } else {
                for (int p = 0; p < ho * wo; p++) {
                    int cnt_nz = 0, cnt[10] = {0}; uint8_t last_nz = bg;
                    for (int i = 0; i < nt; i++) {
                        uint8_t v = tiles[i].c[p];
                        if (v != bg) { cnt_nz++; last_nz = v; if (v < 10) cnt[v]++; }
                    }
                    if (mode == 3) pred.c[p] = (cnt_nz > 0) ? last_nz : bg;
                    else if (mode == 4) pred.c[p] = (cnt_nz == nt) ? last_nz : bg;
                    else if (mode == 5) pred.c[p] = (cnt_nz == 1) ? last_nz : bg;
                    else {
                        int bc = bg, bn = nt - cnt_nz;
                        for (int c = 0; c < 10; c++) if (cnt[c] > bn) { bn = cnt[c]; bc = c; }
                        pred.c[p] = (uint8_t)bc;
                    }
                }
            }
            if (!g_eq(&pred, y)) ok = 0;
        }
        if (!ok) continue;
        int kr0 = t->tr_in[0].h / t->tr_out[0].h, kc0 = t->tr_in[0].w / t->tr_out[0].w;
        Grid te_p[MAX_TEST];
        int te_ok = 1;
        for (int k = 0; k < t->n_te; k++) {
            const Grid *x = &t->te_in[k];
            if (x->h % kr0 != 0 || x->w % kc0 != 0) { te_ok = 0; break; }
            int ho = x->h / kr0, wo = x->w / kc0, nt = kr0 * kc0;
            if (nt > 36) { te_ok = 0; break; }
            uint8_t bg = g_bg(x);
            Grid tiles[36]; int nz[36];
            for (int tr = 0; tr < kr0; tr++) for (int tc = 0; tc < kc0; tc++) {
                int ti = tr * kc0 + tc;
                tiles[ti].h = ho; tiles[ti].w = wo; nz[ti] = 0;
                for (int r = 0; r < ho; r++) for (int c = 0; c < wo; c++) {
                    uint8_t v = x->c[(tr * ho + r) * x->w + (tc * wo + c)];
                    tiles[ti].c[r * wo + c] = v;
                    if (v != bg) nz[ti]++;
                }
            }
            te_p[k].h = ho; te_p[k].w = wo;
            if (mode == 0) {
                int uniq = -1;
                for (int i = 0; i < nt; i++) {
                    int eq = 0;
                    for (int j = 0; j < nt; j++) if (i != j && g_eq(&tiles[i], &tiles[j])) { eq = 1; break; }
                    if (!eq) { uniq = i; break; }
                }
                if (uniq < 0) { te_ok = 0; break; }
                te_p[k] = tiles[uniq];
            } else if (mode == 1 || mode == 2) {
                int best = -1;
                for (int i = 0; i < nt; i++) {
                    if (mode == 2 && nz[i] == 0) continue;
                    if (best < 0 || (mode == 1 ? nz[i] > nz[best] : nz[i] < nz[best])) best = i;
                }
                if (best < 0) { te_ok = 0; break; }
                te_p[k] = tiles[best];
            } else {
                for (int p = 0; p < ho * wo; p++) {
                    int cnt_nz = 0, cnt[10] = {0}; uint8_t last_nz = bg;
                    for (int i = 0; i < nt; i++) {
                        uint8_t v = tiles[i].c[p];
                        if (v != bg) { cnt_nz++; last_nz = v; if (v < 10) cnt[v]++; }
                    }
                    if (mode == 3) te_p[k].c[p] = (cnt_nz > 0) ? last_nz : bg;
                    else if (mode == 4) te_p[k].c[p] = (cnt_nz == nt) ? last_nz : bg;
                    else if (mode == 5) te_p[k].c[p] = (cnt_nz == 1) ? last_nz : bg;
                    else {
                        int bc = bg, bn = nt - cnt_nz;
                        for (int c = 0; c < 10; c++) if (cnt[c] > bn) { bn = cnt[c]; bc = c; }
                        te_p[k].c[p] = (uint8_t)bc;
                    }
                }
            }
        }
        if (te_ok) {
            char nm[48];
            snprintf(nm, sizeof(nm), "c11_subgrid_part_m%d", mode);
            record_sol(t, nm, 3, te_p);
        }
    }
}

/* ---------- Family 22: Cross-Divider Quadrant Tight-Crop + Block-Cluster Downsample ---------- */
static int apply_cross_quadrant_crop(const Grid *in, Grid *out, int tight_mode) {
    int h = in->h, w = in->w;
    if (h < 3 || w < 3) return 0;
    uint8_t bg = g_bg(in);
    int r_div = -1, c_div = -1;
    for (int r = 1; r < h - 1; r++) {
        uint8_t v0 = in->c[r * w];
        if (v0 == bg) continue;
        int ok = 1;
        for (int c = 1; c < w; c++) if (in->c[r * w + c] != v0) { ok = 0; break; }
        if (ok) { r_div = r; break; }
    }
    for (int c = 1; c < w - 1; c++) {
        uint8_t v0 = in->c[c];
        if (v0 == bg) continue;
        int ok = 1;
        for (int r = 1; r < h; r++) if (in->c[r * w + c] != v0) { ok = 0; break; }
        if (ok) { c_div = c; break; }
    }
    if (r_div < 0 || c_div < 0) return 0;
    int qr0[4] = {0, 0, r_div + 1, r_div + 1}, qr1[4] = {r_div - 1, r_div - 1, h - 1, h - 1};
    int qc0[4] = {0, c_div + 1, 0, c_div + 1}, qc1[4] = {c_div - 1, w - 1, c_div - 1, w - 1};
    Grid q[4];
    for (int i = 0; i < 4; i++) {
        int b_r0 = qr1[i] + 1, b_r1 = -1, b_c0 = qc1[i] + 1, b_c1 = -1;
        if (tight_mode) {
            for (int r = qr0[i]; r <= qr1[i]; r++) for (int c = qc0[i]; c <= qc1[i]; c++) {
                if (in->c[r * w + c] != bg) {
                    if (r < b_r0) b_r0 = r; if (r > b_r1) b_r1 = r;
                    if (c < b_c0) b_c0 = c; if (c > b_c1) b_c1 = c;
                }
            }
        }
        if (b_r1 < b_r0 || b_c1 < b_c0) {
            b_r0 = qr0[i]; b_r1 = qr1[i]; b_c0 = qc0[i]; b_c1 = qc1[i];
        }
        q[i].h = b_r1 - b_r0 + 1; q[i].w = b_c1 - b_c0 + 1;
        if (q[i].h <= 0 || q[i].w <= 0 || q[i].h > 15 || q[i].w > 15) return 0;
        for (int r = 0; r < q[i].h; r++) for (int c = 0; c < q[i].w; c++) {
            q[i].c[r * q[i].w + c] = in->c[(b_r0 + r) * w + (b_c0 + c)];
        }
    }
    int top_w = q[0].w + q[1].w, bot_w = q[2].w + q[3].w;
    int left_h = q[0].h + q[2].h, right_h = q[1].h + q[3].h;
    if (top_w != bot_w || left_h != right_h || top_w > MAX_DIM || left_h > MAX_DIM) return 0;
    out->h = left_h; out->w = top_w;
    for (int r = 0; r < q[0].h; r++) {
        for (int c = 0; c < q[0].w; c++) out->c[r * top_w + c] = q[0].c[r * q[0].w + c];
        for (int c = 0; c < q[1].w; c++) out->c[r * top_w + (q[0].w + c)] = q[1].c[r * q[1].w + c];
    }
    for (int r = 0; r < q[2].h; r++) {
        for (int c = 0; c < q[2].w; c++) out->c[(q[0].h + r) * top_w + c] = q[2].c[r * q[2].w + c];
        for (int c = 0; c < q[3].w; c++) out->c[(q[0].h + r) * top_w + (q[2].w + c)] = q[3].c[r * q[3].w + c];
    }
    return 1;
}

static int apply_block_cluster_downsample(const Grid *in, Grid *out, int mode) {
    /* Partition rows & cols by empty bg bands -> sample each (rb, cb) rectangle's dominant/unique non-bg color */
    int h = in->h, w = in->w;
    uint8_t bg = g_bg(in);
    int r_has[32] = {0}, c_has[32] = {0};
    for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
        if (in->c[r * w + c] != bg) { r_has[r] = 1; c_has[c] = 1; }
    }
    int rs[32], re[32], cs[32], ce[32], nr = 0, nc = 0;
    for (int r = 0; r < h; ) {
        if (!r_has[r]) { r++; continue; }
        int s = r; while (r < h && r_has[r]) r++;
        if (nr >= 15) return 0;
        rs[nr] = s; re[nr] = r - 1; nr++;
    }
    for (int c = 0; c < w; ) {
        if (!c_has[c]) { c++; continue; }
        int s = c; while (c < w && c_has[c]) c++;
        if (nc >= 15) return 0;
        cs[nc] = s; ce[nc] = c - 1; nc++;
    }
    if (nr < 1 || nc < 1 || (nr == h && nc == w)) return 0;
    out->h = nr; out->w = nc;
    for (int rb = 0; rb < nr; rb++) {
        for (int cb = 0; cb < nc; cb++) {
            int cnt[10] = {0};
            for (int r = rs[rb]; r <= re[rb]; r++) {
                for (int c = cs[cb]; c <= ce[cb]; c++) {
                    uint8_t v = in->c[r * w + c];
                    if (v != bg && v < 10) cnt[v]++;
                }
            }
            int best = bg, bn = 0;
            for (int k = 0; k < 10; k++) {
                if (cnt[k] > bn) { bn = cnt[k]; best = k; }
            }
            if (mode == 1 && bn == 0) best = bg;
            out->c[rb * nc + cb] = (uint8_t)best;
        }
    }
    return 1;
}

static int d4_canon_3x3_mask(int mask) {
    /* Canonicalize a 3x3 9-bit mask (bit = r*3 + c, r,c in 0..2) over all 8 D4 dihedral symmetries */
    static const int perm[8][9] = {
        {0,1,2, 3,4,5, 6,7,8},
        {6,3,0, 7,4,1, 8,5,2},
        {8,7,6, 5,4,3, 2,1,0},
        {2,5,8, 1,4,7, 0,3,6},
        {2,1,0, 5,4,3, 8,7,6},
        {6,7,8, 3,4,5, 0,1,2},
        {0,3,6, 1,4,7, 2,5,8},
        {8,5,2, 7,4,1, 6,3,0}
    };
    int best = mask;
    for (int k = 1; k < 8; k++) {
        int m = 0;
        for (int i = 0; i < 9; i++) {
            if ((mask >> perm[k][i]) & 1) m |= (1 << i);
        }
        if (m < best) best = m;
    }
    return best;
}

static void run_d4_3x3_ca_rules(ZTask *t) {
    /* Pure D4-invariant 3x3 morphological CA over (is_fg, d4_canon_3x3(is_fg)) and (is_fg, d4_canon_3x3(same_col)) */
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    }
    for (int mode = 0; mode < 2 && t->n_sols < MAX_SOLS; mode++) {
        /* mode 0: mask bit = neighbor != bg; mode 1: mask bit = neighbor == self */
        uint8_t tbl[2][512];
        int tbl_cnt[2][512];
        int tbl_pairs[2][512];
        memset(tbl, 254, sizeof(tbl)); /* 254=unset, 255=keep */
        memset(tbl_cnt, 0, sizeof(tbl_cnt));
        memset(tbl_pairs, 0, sizeof(tbl_pairs));
        int conflict = 0;
        for (int k = 0; k < t->n_tr && !conflict; k++) {
            const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
            int h = x->h, w = x->w;
            uint8_t bg = g_bg(x);
            for (int r = 0; r < h && !conflict; r++) {
                for (int c = 0; c < w; c++) {
                    uint8_t xv = x->c[r * w + c], yv = y->c[r * w + c];
                    int is_fg = (xv != bg) ? 1 : 0;
                    int mask = 0;
                    for (int dr = -1; dr <= 1; dr++) {
                        for (int dc = -1; dc <= 1; dc++) {
                            int nr = r + dr, nc = c + dc;
                            int bit = 0;
                            if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                                uint8_t nv = x->c[nr * w + nc];
                                bit = (mode == 0) ? (nv != bg) : (nv == xv);
                            }
                            if (bit) mask |= (1 << ((dr + 1) * 3 + (dc + 1)));
                        }
                    }
                    int cm = d4_canon_3x3_mask(mask);
                    uint8_t target = (yv == xv) ? 255 : yv;
                    uint8_t *slot = &tbl[is_fg][cm];
                    if (*slot == 254) *slot = target;
                    else if (*slot != target) { conflict = 1; break; }
                    tbl_cnt[is_fg][cm]++;
                    if (k < 16) tbl_pairs[is_fg][cm] |= (1 << k);
                }
            }
        }
        if (!conflict) {
            int n_d4_chg = 0;
            for (int fg = 0; fg < 2 && !conflict; fg++) for (int cm = 0; cm < 512; cm++) {
                if (tbl[fg][cm] < 10) {
                    n_d4_chg++;
                    if (tbl_cnt[fg][cm] < 2) { conflict = 1; break; }
                    if (t->n_tr >= 2 && __builtin_popcount((unsigned)tbl_pairs[fg][cm]) < 2) { conflict = 1; break; }
                }
            }
            if (n_d4_chg == 0 || n_d4_chg > 6) conflict = 1;
        }
        if (conflict) continue;
        Grid te_p[MAX_TEST];
        int all_ok = 1;
        for (int k = 0; k < t->n_tr; k++) {
            const Grid *x = &t->tr_in[k];
            Grid p = *x;
            int h = x->h, w = x->w;
            uint8_t bg = g_bg(x);
            for (int r = 0; r < h; r++) {
                for (int c = 0; c < w; c++) {
                    uint8_t xv = x->c[r * w + c];
                    int is_fg = (xv != bg) ? 1 : 0;
                    int mask = 0;
                    for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                        int nr = r + dr, nc = c + dc;
                        int bit = 0;
                        if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                            uint8_t nv = x->c[nr * w + nc];
                            bit = (mode == 0) ? (nv != bg) : (nv == xv);
                        }
                        if (bit) mask |= (1 << ((dr + 1) * 3 + (dc + 1)));
                    }
                    uint8_t rule = tbl[is_fg][d4_canon_3x3_mask(mask)];
                    if (rule < 10) p.c[r * w + c] = rule;
                }
            }
            if (!g_eq(&p, &t->tr_out[k])) { all_ok = 0; break; }
        }
        if (!all_ok) continue;
        for (int k = 0; k < t->n_te; k++) {
            const Grid *x = &t->te_in[k];
            Grid *p = &te_p[k];
            *p = *x;
            int h = x->h, w = x->w;
            uint8_t bg = g_bg(x);
            for (int r = 0; r < h; r++) {
                for (int c = 0; c < w; c++) {
                    uint8_t xv = x->c[r * w + c];
                    int is_fg = (xv != bg) ? 1 : 0;
                    int mask = 0;
                    for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                        int nr = r + dr, nc = c + dc;
                        int bit = 0;
                        if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                            uint8_t nv = x->c[nr * w + nc];
                            bit = (mode == 0) ? (nv != bg) : (nv == xv);
                        }
                        if (bit) mask |= (1 << ((dr + 1) * 3 + (dc + 1)));
                    }
                    uint8_t rule = tbl[is_fg][d4_canon_3x3_mask(mask)];
                    if (rule >= 10) { all_ok = 0; break; }
                    p->c[r * w + c] = rule;
                }
            }
        }
        if (!all_ok) continue;
        char nm[48];
        snprintf(nm, sizeof(nm), "c11_d4_3x3_ca_m%d", mode);
        record_sol(t, nm, 6, te_p);
    }
}

static void run_empty_band_lattice_fill(ZTask *t) {
    /* Empty separator rows/cols between fg blocks -> recolor inside vs outside fg bbox */
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    }
    int c_in = -1, c_out = -1, conflict = 0;
    for (int k = 0; k < t->n_tr && !conflict; k++) {
        const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
        int h = x->h, w = x->w;
        uint8_t bg = g_bg(x);
        int r_has[32] = {0}, c_has[32] = {0};
        int r0 = h, r1 = -1, c0 = w, c1 = -1;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
            if (x->c[r * w + c] != bg) {
                r_has[r] = 1; c_has[c] = 1;
                if (r < r0) r0 = r; if (r > r1) r1 = r;
                if (c < c0) c0 = c; if (c > c1) c1 = c;
            }
        }
        if (r1 < r0 || c1 < c0) { conflict = 1; break; }
        for (int r = 0; r < h && !conflict; r++) {
            for (int c = 0; c < w; c++) {
                uint8_t xv = x->c[r * w + c], yv = y->c[r * w + c];
                if (xv != bg) {
                    if (yv != xv) { conflict = 1; break; }
                    continue;
                }
                int on_sep = (!r_has[r] && r > r0 && r < r1) || (!c_has[c] && c > c0 && c < c1);
                if (!on_sep) {
                    if (yv != xv) { conflict = 1; break; }
                } else {
                    int inside = (r >= r0 && r <= r1 && c >= c0 && c <= c1);
                    if (inside) {
                        if (c_in < 0) c_in = yv; else if (c_in != yv) { conflict = 1; break; }
                    } else {
                        if (c_out < 0) c_out = yv; else if (c_out != yv) { conflict = 1; break; }
                    }
                }
            }
        }
    }
    if (conflict || (c_in < 0 && c_out < 0)) return;
    if (c_in < 0) c_in = 0;
    if (c_out < 0) c_out = 0;
    int all_ok = 1;
    for (int k = 0; k < t->n_tr; k++) {
        const Grid *x = &t->tr_in[k];
        Grid p = *x;
        int h = x->h, w = x->w; uint8_t bg = g_bg(x);
        int r_has[32] = {0}, c_has[32] = {0}, r0 = h, r1 = -1, c0 = w, c1 = -1;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) if (x->c[r * w + c] != bg) {
            r_has[r] = 1; c_has[c] = 1;
            if (r < r0) r0 = r; if (r > r1) r1 = r;
            if (c < c0) c0 = c; if (c > c1) c1 = c;
        }
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) if (x->c[r * w + c] == bg) {
            int on_sep = (!r_has[r] && r > r0 && r < r1) || (!c_has[c] && c > c0 && c < c1);
            if (on_sep) {
                int inside = (r >= r0 && r <= r1 && c >= c0 && c <= c1);
                p.c[r * w + c] = (uint8_t)(inside ? c_in : c_out);
            }
        }
        if (!g_eq(&p, &t->tr_out[k])) { all_ok = 0; break; }
    }
    if (!all_ok) return;
    Grid te_p[MAX_TEST];
    for (int k = 0; k < t->n_te; k++) {
        const Grid *x = &t->te_in[k];
        Grid *p = &te_p[k]; *p = *x;
        int h = x->h, w = x->w; uint8_t bg = g_bg(x);
        int r_has[32] = {0}, c_has[32] = {0}, r0 = h, r1 = -1, c0 = w, c1 = -1;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) if (x->c[r * w + c] != bg) {
            r_has[r] = 1; c_has[c] = 1;
            if (r < r0) r0 = r; if (r > r1) r1 = r;
            if (c < c0) c0 = c; if (c > c1) c1 = c;
        }
        if (r1 >= r0 && c1 >= c0) {
            for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) if (x->c[r * w + c] == bg) {
                int on_sep = (!r_has[r] && r > r0 && r < r1) || (!c_has[c] && c > c0 && c < c1);
                if (on_sep) {
                    int inside = (r >= r0 && r <= r1 && c >= c0 && c <= c1);
                    p->c[r * w + c] = (uint8_t)(inside ? c_in : c_out);
                }
            }
        }
    }
    record_sol(t, "c11_empty_band_lattice", 2, te_p);
}

static void run_enclosed_box_periodic_denoise(ZTask *t) {
    /* Pure 1D/2D periodic signal repair inside 4-sided rectangular hollow frames (allows frame color inside interior + optional 1-cell border peel) */
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    }
    int all_ok = 1;
    int any_chg = 0;
    Grid te_p[MAX_TEST];
    for (int pass = 0; pass < 2 && all_ok; pass++) {
        int n_items = (pass == 0) ? t->n_tr : t->n_te;
        for (int k = 0; k < n_items; k++) {
            const Grid *x = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
            Grid p = *x;
            int h = x->h, w = x->w;
            uint8_t vis[MAX_DIM * MAX_DIM] = {0};
            for (int r = 1; r < h - 1; r++) {
                for (int c = 1; c < w - 1; c++) {
                    int idx = r * w + c;
                    if (vis[idx]) continue;
                    uint8_t fc = x->c[(r - 1) * w + c];
                    if (x->c[idx] == fc || x->c[r * w + (c - 1)] != fc) continue;
                    int r0 = r, c0 = c;
                    /* Find right wall (col c1+1 where whole height is fc) and bottom wall (row r1+1 where whole width is fc) */
                    int c1 = -1;
                    for (int cc = c0 + 1; cc < w; cc++) {
                        if (x->c[(r0 - 1) * w + cc] != fc) break;
                        if (x->c[r0 * w + cc] == fc && (r0 + 1 < h && x->c[(r0 + 1) * w + cc] == fc)) {
                            c1 = cc - 1;
                            break;
                        }
                    }
                    if (c1 < c0) continue;
                    int r1 = -1;
                    for (int rr = r0; rr < h; rr++) {
                        int row_fc = 1;
                        for (int cc = c0 - 1; cc <= c1 + 1; cc++) {
                            if (x->c[rr * w + cc] != fc) { row_fc = 0; break; }
                        }
                        if (row_fc) { r1 = rr - 1; break; }
                    }
                    if (r1 < r0) continue;
                    int bw = c1 - c0 + 1, bh = r1 - r0 + 1;
                    if (bw < 1 || bh < 1) continue;
                    int frame_ok = 1;
                    for (int cc = c0 - 1; cc <= c1 + 1 && frame_ok; cc++) {
                        if (x->c[(r0 - 1) * w + cc] != fc || x->c[(r1 + 1) * w + cc] != fc) frame_ok = 0;
                    }
                    for (int rr = r0; rr <= r1 && frame_ok; rr++) {
                        if (x->c[rr * w + (c0 - 1)] != fc || x->c[rr * w + (c1 + 1)] != fc) frame_ok = 0;
                    }
                    if (!frame_ok) continue;
                    for (int rr = r0; rr <= r1; rr++) {
                        for (int cc = c0; cc <= c1; cc++) vis[rr * w + cc] = 1;
                    }
                    /* Peel optional uniform 1-cell inner margin (e.g. 2-border around periodic strip) */
                    int ir0 = r0, ir1 = r1, ic0 = c0, ic1 = c1;
                    if (bh >= 3 && bw >= 5) {
                        uint8_t mc = x->c[r0 * w + c0];
                        int margin_ok = 1;
                        for (int cc = c0; cc <= c1 && margin_ok; cc++) {
                            if (x->c[r0 * w + cc] != mc || x->c[r1 * w + cc] != mc) margin_ok = 0;
                        }
                        for (int rr = r0; rr <= r1 && margin_ok; rr++) {
                            if (x->c[rr * w + c0] != mc || x->c[rr * w + c1] != mc) margin_ok = 0;
                        }
                        if (margin_ok) { ir0++; ir1--; ic0++; ic1--; }
                    }
                    int ibh = ir1 - ir0 + 1, ibw = ic1 - ic0 + 1;
                    if (ibh < 1 || ibw < 3) continue;
                    /* Split on internal uniform divider columns/rows ONLY when no whole-box period applies */
                    int s_rs[16], s_re[16], s_cs[16], s_ce[16], n_sr = 0, n_sc = 0;
                    int whole_periodic = 0;
                    if (ibh >= 2 && ibw >= 4) {
                        int tot_w = ibh * ibw;
                        for (int pr = 1; pr <= 4 && pr <= ibh && !whole_periodic; pr++) {
                            for (int pc = 1; pc <= 6 && pc <= ibw; pc++) {
                                if (pr * pc > 36 || (pr == ibh && pc == ibw) || (2 * pr > ibh && 2 * pc > ibw)) continue;
                                int ag = 0;
                                for (int or_ = 0; or_ < pr; or_++) {
                                    for (int oc = 0; oc < pc; oc++) {
                                        int cnt[10] = {0};
                                        for (int rr = or_; rr < ibh; rr += pr) {
                                            for (int cc = oc; cc < ibw; cc += pc) {
                                                uint8_t v = x->c[(ir0 + rr) * w + (ic0 + cc)];
                                                if (v < 10) cnt[v]++;
                                            }
                                        }
                                        int bc = 0;
                                        for (int col = 0; col < 10; col++) if (cnt[col] > bc) bc = cnt[col];
                                        ag += bc;
                                    }
                                }
                                if (ag * 100 >= tot_w * 85) { whole_periodic = 1; break; }
                            }
                        }
                    }
                    if (whole_periodic) {
                        s_rs[0] = ir0; s_re[0] = ir1; n_sr = 1;
                        s_cs[0] = ic0; s_ce[0] = ic1; n_sc = 1;
                    } else {
                        int prev_r = ir0;
                        for (int rr = ir0; rr <= ir1 && n_sr < 15; rr++) {
                            uint8_t v0 = x->c[rr * w + ic0];
                            int unif = 1;
                            for (int cc = ic0 + 1; cc <= ic1; cc++) if (x->c[rr * w + cc] != v0) { unif = 0; break; }
                            if (unif && ibh >= 4 && v0 == fc) {
                                if (rr > prev_r) { s_rs[n_sr] = prev_r; s_re[n_sr++] = rr - 1; }
                                prev_r = rr + 1;
                            }
                        }
                        if (prev_r <= ir1 && n_sr < 15) { s_rs[n_sr] = prev_r; s_re[n_sr++] = ir1; }
                        int prev_c = ic0;
                        for (int cc = ic0; cc <= ic1 && n_sc < 15; cc++) {
                            uint8_t v0 = x->c[ir0 * w + cc];
                            int unif = 1;
                            for (int rr = ir0 + 1; rr <= ir1; rr++) if (x->c[rr * w + cc] != v0) { unif = 0; break; }
                            if (unif && ibh >= 2 && ibw >= 4 && v0 == fc) {
                                if (cc > prev_c) { s_cs[n_sc] = prev_c; s_ce[n_sc++] = cc - 1; }
                                prev_c = cc + 1;
                            }
                        }
                        if (prev_c <= ic1 && n_sc < 15) { s_cs[n_sc] = prev_c; s_ce[n_sc++] = ic1; }
                    }
                    for (int sr = 0; sr < n_sr; sr++) {
                        for (int sc_i = 0; sc_i < n_sc; sc_i++) {
                            int pr0 = s_rs[sr], pr1 = s_re[sr], pc0 = s_cs[sc_i], pc1 = s_ce[sc_i];
                            int pbh = pr1 - pr0 + 1, pbw = pc1 - pc0 + 1;
                            if (pbh < 1 || pbw < 1) continue;
                            int fixed_2d = 0;
                            if (pbh >= 2 && pbw >= 2) {
                                int best_pr = -1, best_pc = -1, best_ag = -1;
                                uint8_t best_2d[36] = {0};
                                int tot = pbh * pbw;
                                for (int pr = 1; pr <= 4 && pr <= pbh; pr++) {
                                    for (int pc = 1; pc <= 6 && pc <= pbw; pc++) {
                                        if (pr * pc > 36 || (pr == pbh && pc == pbw)) continue;
                                        if (2 * pr > pbh && 2 * pc > pbw) continue;
                                        uint8_t pat2[36] = {0};
                                        int ag = 0;
                                        for (int or_ = 0; or_ < pr; or_++) {
                                            for (int oc = 0; oc < pc; oc++) {
                                                int cnt[10] = {0};
                                                for (int rr = or_; rr < pbh; rr += pr) {
                                                    for (int cc = oc; cc < pbw; cc += pc) {
                                                        uint8_t v = x->c[(pr0 + rr) * w + (pc0 + cc)];
                                                        if (v < 10) cnt[v]++;
                                                    }
                                                }
                                                int bc = 0, bv = 0;
                                                for (int col = 0; col < 10; col++) if (cnt[col] > bc) { bc = cnt[col]; bv = col; }
                                                pat2[or_ * pc + oc] = (uint8_t)bv;
                                                ag += bc;
                                            }
                                        }
                                        if (ag > best_ag && ag * 100 >= tot * 85) {
                                            best_ag = ag;
                                            best_pr = pr;
                                            best_pc = pc;
                                            memcpy(best_2d, pat2, (size_t)(pr * pc));
                                        }
                                    }
                                }
                                if (best_pr > 0 && best_ag < tot) {
                                    fixed_2d = 1;
                                    for (int rr = 0; rr < pbh; rr++) {
                                        for (int cc = 0; cc < pbw; cc++) {
                                            uint8_t nv = best_2d[(rr % best_pr) * best_pc + (cc % best_pc)];
                                            if (p.c[(pr0 + rr) * w + (pc0 + cc)] != nv) {
                                                any_chg = 1;
                                                p.c[(pr0 + rr) * w + (pc0 + cc)] = nv;
                                            }
                                        }
                                    }
                                } else if (best_pr > 0 && best_ag == tot) {
                                    fixed_2d = 1;
                                }
                            }
                            if (!fixed_2d) {
                                int use_rows = (pbw >= pbh);
                                int n_lines = use_rows ? pbh : pbw;
                                int seg_len = use_rows ? pbw : pbh;
                                if (seg_len < 4) continue;
                                for (int li = 0; li < n_lines; li++) {
                                    uint8_t line[MAX_DIM];
                                    for (int i = 0; i < seg_len; i++) {
                                        line[i] = use_rows ? x->c[(pr0 + li) * w + (pc0 + i)] : x->c[(pr0 + i) * w + (pc0 + li)];
                                    }
                                    int best_pd = -1, best_agrees = -1;
                                    uint8_t best_pat[6] = {0};
                                    for (int pd = 1; pd <= 6 && 2 * pd <= seg_len; pd++) {
                                        uint8_t pat[6] = {0};
                                        int agrees = 0;
                                        for (int off = 0; off < pd; off++) {
                                            int cnt[10] = {0};
                                            for (int i = off; i < seg_len; i += pd) {
                                                if (line[i] < 10) cnt[line[i]]++;
                                            }
                                            int bc = 0, bv = -1;
                                            for (int col = 0; col < 10; col++) {
                                                if (cnt[col] > bc) { bc = cnt[col]; bv = col; }
                                            }
                                            if (bv < 0) { agrees = -1; break; }
                                            pat[off] = (uint8_t)bv;
                                            agrees += bc;
                                        }
                                        if (agrees > best_agrees && agrees * 100 >= seg_len * (seg_len >= 6 ? 72 : 80)) {
                                            best_agrees = agrees;
                                            best_pd = pd;
                                            memcpy(best_pat, pat, 6);
                                        }
                                    }
                                    if (best_pd > 0 && best_agrees < seg_len) {
                                        for (int i = 0; i < seg_len; i++) {
                                            uint8_t nv = best_pat[i % best_pd];
                                            if (line[i] != nv) {
                                                any_chg = 1;
                                                if (use_rows) p.c[(pr0 + li) * w + (pc0 + i)] = nv;
                                                else p.c[(pr0 + i) * w + (pc0 + li)] = nv;
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
            if (pass == 0) {
                if (!g_eq(&p, &t->tr_out[k])) { all_ok = 0; break; }
            } else {
                te_p[k] = p;
            }
        }
    }
    if (all_ok && any_chg && t->n_sols < MAX_SOLS) {
        record_sol(t, "c11_enclosed_box_periodic", 2, te_p);
    }
}

static void run_arithmetic_dot_extrapolation(ZTask *t) {
    /* 1D arithmetic-progression dot extrapolation along rows or cols, with optional lattice stopper recolor */
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    }
    for (int axis_mode = 0; axis_mode < 4 && t->n_sols < MAX_SOLS; axis_mode++) {
        int all_ok = 1;
        int any_chg = 0;
        Grid te_p[MAX_TEST];
        for (int pass = 0; pass < 2 && all_ok; pass++) {
            int n_items = (pass == 0) ? t->n_tr : t->n_te;
            for (int k = 0; k < n_items; k++) {
                const Grid *x = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                Grid p = *x;
                int h = x->h, w = x->w;
                uint8_t bg = 0;
                {
                    int bcnt[10] = {0}, best_b = -1;
                    for (int ii = 0; ii < h * w; ii++) if (x->c[ii] < 10) bcnt[x->c[ii]]++;
                    for (int c = 0; c < 10; c++) if (bcnt[c] > best_b) { best_b = bcnt[c]; bg = (uint8_t)c; }
                }
                int dom_axis = -1;
                if (axis_mode == 3) {
                    int cnt_ax[2] = {0, 0};
                    for (int ax = 0; ax < 2; ax++) {
                        int on = (ax == 0) ? h : w, in_n = (ax == 0) ? w : h;
                        for (int o = 0; o < on; o++) {
                            int seen[10] = {0};
                            for (int i = 0; i < in_n; i++) {
                                uint8_t v = (ax == 0) ? x->c[o * w + i] : x->c[i * w + o];
                                if (v != bg && v < 10) {
                                    if (seen[v]) { cnt_ax[ax]++; break; }
                                    seen[v] = 1;
                                }
                            }
                        }
                    }
                    dom_axis = (cnt_ax[0] >= cnt_ax[1]) ? 0 : 1;
                }
                for (int axis = 0; axis < 2; axis++) {
                    if (axis_mode < 2 && axis != axis_mode) continue;
                    if (axis_mode == 3 && axis != dom_axis) continue;
                    int outer_n = (axis == 0) ? h : w;
                    int inner_n = (axis == 0) ? w : h;
                    for (int o = 0; o < outer_n; o++) {
                        uint8_t line[MAX_DIM];
                        for (int i = 0; i < inner_n; i++) {
                            line[i] = (axis == 0) ? x->c[o * w + i] : x->c[i * w + o];
                        }
                        /* Find repeated color c (>=2 occurrences) with minimal step d */
                        int best_p1 = -1, best_d = 999;
                        uint8_t best_c = 0;
                        for (int i = 0; i < inner_n; i++) {
                            if (line[i] == bg) continue;
                            for (int j = i + 1; j < inner_n; j++) {
                                if (line[j] == line[i] && (j - i) < best_d) {
                                    best_d = j - i;
                                    best_p1 = i;
                                    best_c = line[i];
                                    break;
                                }
                            }
                        }
                        if (best_p1 < 0) continue;
                        int mod = best_p1 % best_d;
                        /* Collect all same-color lattice positions and optional stopper on lattice */
                        int min_c = inner_n, max_c = -1;
                        int stop_pos = -1;
                        uint8_t stop_col = 0;
                        int stop_ok = 1;
                        for (int i = mod; i < inner_n; i += best_d) {
                            if (line[i] == best_c) {
                                if (i < min_c) min_c = i;
                                if (i > max_c) max_c = i;
                            } else if (line[i] != bg) {
                                if (stop_pos < 0) { stop_pos = i; stop_col = line[i]; }
                                else { stop_ok = 0; }
                            }
                        }
                        if (!stop_ok || max_c < 0) continue;
                        int lo = 0, hi = inner_n - 1;
                        uint8_t fill_c = best_c;
                        if (stop_pos >= 0) {
                            fill_c = stop_col;
                            if (stop_pos > max_c) { lo = min_c; hi = stop_pos; }
                            else if (stop_pos < min_c) { lo = stop_pos; hi = max_c; }
                            else { lo = min_c; hi = max_c; }
                        }
                        for (int i = mod; i <= hi; i += best_d) {
                            if (i < lo) continue;
                            if (line[i] == bg || (stop_pos >= 0 && line[i] == best_c)) {
                                any_chg = 1;
                                if (axis == 0) p.c[o * w + i] = fill_c;
                                else p.c[i * w + o] = fill_c;
                            }
                        }
                    }
                }
                if (pass == 0) {
                    if (!g_eq(&p, &t->tr_out[k])) { all_ok = 0; break; }
                } else {
                    te_p[k] = p;
                }
            }
        }
        if (all_ok && any_chg) {
            char nm[48];
            snprintf(nm, sizeof(nm), "c11_arith_dot_ax%d", axis_mode);
            record_sol(t, nm, 2, te_p);
        }
    }
}

static void run_bar_run_length_periodic_emit(ZTask *t) {
    /* Solid full-line wall divider: each run (color, L) on the source side emits `color` at d % L == 0 on target side (farther->closer overwrite) */
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    }
    /* dir: try auto-orient (4=col, 5=row) first, then fixed 0=L->R, 1=R->L, 2=T->B, 3=B->T */
    const int dir_order[6] = {4, 5, 0, 1, 2, 3};
    for (int di = 0; di < 6 && t->n_sols < MAX_SOLS; di++) {
        int dir = dir_order[di];
        int all_ok = 1;
        int any_chg = 0;
        Grid te_p[MAX_TEST];
        for (int pass = 0; pass < 2 && all_ok; pass++) {
            int n_items = (pass == 0) ? t->n_tr : t->n_te;
            for (int k = 0; k < n_items; k++) {
                const Grid *x = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                Grid p = *x;
                int h = x->h, w = x->w;
                uint8_t bg = 0;
                {
                    int bcnt[10] = {0}, best_b = -1;
                    for (int ii = 0; ii < h * w; ii++) if (x->c[ii] < 10) bcnt[x->c[ii]]++;
                    for (int c = 0; c < 10; c++) if (bcnt[c] > best_b) { best_b = bcnt[c]; bg = (uint8_t)c; }
                }
                int is_col = (dir == 0 || dir == 1 || dir == 4);
                int n_lines = is_col ? h : w;
                int line_len = is_col ? w : h;
                /* Find majority-solid divider line w_idx with wall color wall_c != bg (>= 70% of lines) */
                int w_idx = -1;
                uint8_t wall_c = bg;
                int best_wc = -1;
                for (int idx = 1; idx < line_len - 1; idx++) {
                    int cnt[10] = {0};
                    for (int li = 0; li < n_lines; li++) {
                        uint8_t v = is_col ? x->c[li * w + idx] : x->c[idx * w + li];
                        if (v < 10) cnt[v]++;
                    }
                    for (int c = 0; c < 10; c++) {
                        if ((uint8_t)c != bg && cnt[c] > best_wc && cnt[c] * 100 >= n_lines * 70 && cnt[c] >= 3) {
                            best_wc = cnt[c];
                            w_idx = idx;
                            wall_c = (uint8_t)c;
                        }
                    }
                }
                if (w_idx < 0) {
                    if (pass == 0 && !g_eq(&p, &t->tr_out[k])) { all_ok = 0; break; }
                    if (pass == 1) te_p[k] = p;
                    continue;
                }
                int rev = (dir == 1 || dir == 3);
                if (dir >= 4) {
                    int nz_a = 0, nz_b = 0;
                    for (int li = 0; li < n_lines; li++) {
                        for (int pos = 0; pos < w_idx; pos++) {
                            uint8_t v = is_col ? x->c[li * w + pos] : x->c[pos * w + li];
                            if (v != bg) nz_a++;
                        }
                        for (int pos = w_idx + 1; pos < line_len; pos++) {
                            uint8_t v = is_col ? x->c[li * w + pos] : x->c[pos * w + li];
                            if (v != bg) nz_b++;
                        }
                    }
                    rev = (nz_b > nz_a) ? 1 : 0;
                }
                for (int li = 0; li < n_lines; li++) {
                    uint8_t wv = is_col ? x->c[li * w + w_idx] : x->c[w_idx * w + li];
                    if (wv != wall_c) continue;
                    /* Scan source side from farthest-from-wall to closest-to-wall */
                    int src_start = rev ? (line_len - 1) : 0;
                    int src_end = rev ? (w_idx + 1) : (w_idx - 1);
                    int step = rev ? -1 : 1;
                    int pos = src_start;
                    while ((step > 0 && pos <= src_end) || (step < 0 && pos >= src_end)) {
                        uint8_t col = is_col ? x->c[li * w + pos] : x->c[pos * w + li];
                        if (col == bg) { pos += step; continue; }
                        int run_len = 0;
                        while (((step > 0 && pos <= src_end) || (step < 0 && pos >= src_end)) &&
                               ((is_col ? x->c[li * w + pos] : x->c[pos * w + li]) == col)) {
                            run_len++;
                            pos += step;
                        }
                        /* Emit on target side at d = 0, run_len, 2*run_len, ... */
                        int tgt_start = rev ? (w_idx - 1) : (w_idx + 1);
                        int tgt_step = rev ? -1 : 1;
                        int max_d = rev ? w_idx : (line_len - 1 - w_idx);
                        for (int d = 0; d < max_d; d += run_len) {
                            int tp = tgt_start + d * tgt_step;
                            if (is_col) {
                                if (p.c[li * w + tp] != col) { any_chg = 1; p.c[li * w + tp] = col; }
                            } else {
                                if (p.c[tp * w + li] != col) { any_chg = 1; p.c[tp * w + li] = col; }
                            }
                        }
                    }
                }
                if (pass == 0) {
                    if (!g_eq(&p, &t->tr_out[k])) { all_ok = 0; break; }
                } else {
                    te_p[k] = p;
                }
            }
        }
        if (all_ok && any_chg) {
            char nm[48];
            snprintf(nm, sizeof(nm), "c11_bar_runlen_emit_d%d", dir);
            record_sol(t, nm, 2, te_p);
        }
    }
}

static void run_edge_seed_wave_beam(ZTask *t) {
    /* Edge seed bar (color seed_c appearing only on one outer edge) projects inward every 2 steps,
       clearing fg inside the beam on odd steps and painting alt_c on beam + all fg cells at d % 6 == 4 */
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    }
    for (uint8_t alt_c = 0; alt_c < 10 && t->n_sols < MAX_SOLS; alt_c++) {
        int all_ok = 1;
        int any_chg = 0;
        Grid te_p[MAX_TEST];
        for (int pass = 0; pass < 2 && all_ok; pass++) {
            int n_items = (pass == 0) ? t->n_tr : t->n_te;
            for (int k = 0; k < n_items; k++) {
                const Grid *x = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                Grid p = *x;
                int h = x->h, w = x->w;
                /* Identify bg (1st freq) and fg (2nd freq) */
                int cnt[10] = {0};
                for (int ii = 0; ii < h * w; ii++) if (x->c[ii] < 10) cnt[x->c[ii]]++;
                uint8_t bg = 0, fg = 0;
                int b1 = -1, b2 = -1;
                for (int c = 0; c < 10; c++) {
                    if (cnt[c] > b1) { b2 = b1; fg = bg; b1 = cnt[c]; bg = (uint8_t)c; }
                    else if (cnt[c] > b2) { b2 = cnt[c]; fg = (uint8_t)c; }
                }
                /* Find minority color seed_c != bg, != fg, != alt_c on one outer edge (edge 0=top,1=bot,2=left,3=right) */
                int found_edge = -1, p0 = -1, p1 = -1;
                uint8_t seed_c = 0;
                for (int edge = 0; edge < 4 && found_edge < 0; edge++) {
                    int span = (edge < 2) ? w : h;
                    for (uint8_t sc = 0; sc < 10 && found_edge < 0; sc++) {
                        if (sc == bg || sc == fg || sc == alt_c || cnt[sc] == 0 || cnt[sc] > span) continue;
                        int on_edge = 0, lo = span, hi = -1;
                        for (int i = 0; i < span; i++) {
                            int rr = (edge == 0) ? 0 : (edge == 1) ? (h - 1) : i;
                            int cc = (edge == 2) ? 0 : (edge == 3) ? (w - 1) : i;
                            if (x->c[rr * w + cc] == sc) {
                                on_edge++;
                                if (i < lo) lo = i;
                                if (i > hi) hi = i;
                            }
                        }
                        if (on_edge > 0 && on_edge == cnt[sc] && (hi - lo + 1) == on_edge) {
                            found_edge = edge;
                            p0 = lo;
                            p1 = hi;
                            seed_c = sc;
                        }
                    }
                }
                if (found_edge >= 0) {
                    int max_d = (found_edge < 2) ? h : w;
                    int ortho_n = (found_edge < 2) ? w : h;
                    for (int d = 0; d < max_d; d++) {
                        int line_idx = (found_edge == 0) ? d : (found_edge == 1) ? (h - 1 - d) : (found_edge == 2) ? d : (w - 1 - d);
                        if (d % 2 == 1) {
                            for (int q = p0; q <= p1; q++) {
                                int rr = (found_edge < 2) ? line_idx : q;
                                int cc = (found_edge < 2) ? q : line_idx;
                                if (p.c[rr * w + cc] == fg) { any_chg = 1; p.c[rr * w + cc] = bg; }
                            }
                        } else if (d % 6 == 4) {
                            for (int q = p0; q <= p1; q++) {
                                int rr = (found_edge < 2) ? line_idx : q;
                                int cc = (found_edge < 2) ? q : line_idx;
                                if (p.c[rr * w + cc] != alt_c) { any_chg = 1; p.c[rr * w + cc] = alt_c; }
                            }
                            for (int q = 0; q < ortho_n; q++) {
                                int rr = (found_edge < 2) ? line_idx : q;
                                int cc = (found_edge < 2) ? q : line_idx;
                                if (x->c[rr * w + cc] == fg && p.c[rr * w + cc] != alt_c) {
                                    any_chg = 1;
                                    p.c[rr * w + cc] = alt_c;
                                }
                            }
                        } else {
                            for (int q = p0; q <= p1; q++) {
                                int rr = (found_edge < 2) ? line_idx : q;
                                int cc = (found_edge < 2) ? q : line_idx;
                                if (p.c[rr * w + cc] != seed_c) { any_chg = 1; p.c[rr * w + cc] = seed_c; }
                            }
                        }
                    }
                }
                if (pass == 0) {
                    if (!g_eq(&p, &t->tr_out[k])) { all_ok = 0; break; }
                } else {
                    te_p[k] = p;
                }
            }
        }
        if (all_ok && any_chg) {
            char nm[48];
            snprintf(nm, sizeof(nm), "c11_edge_seed_wave_a%d", (int)alt_c);
            record_sol(t, nm, 2, te_p);
        }
    }
}

static void run_liquid_basin_conservation(ZTask *t) {
    /* Pure conserved liquid-pouring / basin-leveling: unconfined top liquid cells drain 1-for-1 into lowest confined basin pockets */
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    }
    for (uint8_t liq = 1; liq < 10 && t->n_sols < MAX_SOLS; liq++) {
        /* Verify liquid count is conserved across all train pairs and actually moves */
        int conserved = 1, any_diff = 0;
        for (int k = 0; k < t->n_tr; k++) {
            int ci = 0, co = 0;
            int n = t->tr_in[k].h * t->tr_in[k].w;
            for (int i = 0; i < n; i++) {
                if (t->tr_in[k].c[i] == liq) ci++;
                if (t->tr_out[k].c[i] == liq) co++;
                if (t->tr_in[k].c[i] != t->tr_out[k].c[i]) {
                    any_diff = 1;
                    if (t->tr_in[k].c[i] != liq && t->tr_out[k].c[i] != liq) { conserved = 0; break; }
                }
            }
            if (!conserved || ci == 0 || ci != co) { conserved = 0; break; }
        }
        if (!conserved || !any_diff) continue;

        int all_ok = 1;
        Grid te_p[MAX_TEST];
        for (int pass = 0; pass < 2 && all_ok; pass++) {
            int n_items = (pass == 0) ? t->n_tr : t->n_te;
            for (int k = 0; k < n_items; k++) {
                const Grid *x = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                Grid p = *x;
                int h = x->h, w = x->w;
                /* Identify bg as most frequent color */
                int bcnt[10] = {0}, best_b = -1;
                uint8_t bg = 0;
                for (int ii = 0; ii < h * w; ii++) if (x->c[ii] < 10) bcnt[x->c[ii]]++;
                for (int c = 0; c < 10; c++) if (bcnt[c] > best_b) { best_b = bcnt[c]; bg = (uint8_t)c; }
                if (liq == bg) { all_ok = 0; break; }

                /* Collect unconfined liq cells (top-down): not walled on both left & right by non-bg/non-liq or inside cup */
                int src_idx[MAX_DIM * MAX_DIM], n_src = 0;
                for (int r = 0; r < h; r++) {
                    for (int c = 0; c < w; c++) {
                        if (x->c[r * w + c] != liq) continue;
                        /* Check if walled on both sides on row r OR supported directly inside a solid wall basin */
                        int lw = 0, rw = 0;
                        for (int cc = c - 1; cc >= 0; cc--) {
                            uint8_t v = x->c[r * w + cc];
                            if (v == bg) break;
                            if (v != liq) { lw = 1; break; }
                        }
                        for (int cc = c + 1; cc < w; cc++) {
                            uint8_t v = x->c[r * w + cc];
                            if (v == bg) break;
                            if (v != liq) { rw = 1; break; }
                        }
                        if (!(lw && rw)) src_idx[n_src++] = r * w + c;
                    }
                }
                /* Fill lowest confined bg runs bottom-up (including r = h-1 supported by floor), draining from top-most unconfined src_idx */
                int src_ptr = 0;
                for (int r = h - 1; r >= 0 && src_ptr < n_src; r--) {
                    for (int c0 = 1; c0 < w - 1 && src_ptr < n_src; ) {
                        if (p.c[r * w + c0] != bg) { c0++; continue; }
                        int c1 = c0;
                        while (c1 + 1 < w - 1 && p.c[r * w + (c1 + 1)] == bg) c1++;
                        int run_len = c1 - c0 + 1;
                        int supp = 1;
                        if (r < h - 1) {
                            for (int cc = c0; cc <= c1; cc++) {
                                if (p.c[(r + 1) * w + cc] == bg) { supp = 0; break; }
                            }
                        }
                        if (supp) {
                            int lw = 0, rw = 0;
                            for (int cc = c0 - 1; cc >= 0; cc--) {
                                uint8_t v = p.c[r * w + cc];
                                if (v == bg) break;
                                if (v != liq) { lw = 1; break; }
                            }
                            for (int cc = c1 + 1; cc < w; cc++) {
                                uint8_t v = p.c[r * w + cc];
                                if (v == bg) break;
                                if (v != liq) { rw = 1; break; }
                                if (cc == w - 1 && p.c[(r + 1) * w + cc] != bg) { rw = 1; break; }
                            }
                            if (lw && rw) {
                                /* Count available src cells strictly above row r */
                                int avail = 0;
                                for (int sp = src_ptr; sp < n_src; sp++) {
                                    if ((src_idx[sp] / w) < r && p.c[src_idx[sp]] == liq) avail++;
                                }
                                if (avail >= run_len) {
                                    for (int cc = c0; cc <= c1; cc++) {
                                        while (src_ptr < n_src && ((src_idx[src_ptr] / w) >= r || p.c[src_idx[src_ptr]] != liq)) src_ptr++;
                                        if (src_ptr < n_src) {
                                            p.c[src_idx[src_ptr++]] = bg;
                                            p.c[r * w + cc] = liq;
                                        }
                                    }
                                }
                            }
                        }
                        c0 = c1 + 1;
                    }
                }
                if (pass == 0) {
                    if (!g_eq(&p, &t->tr_out[k])) { all_ok = 0; break; }
                } else {
                    te_p[k] = p;
                }
            }
        }
        if (all_ok) {
            char nm[48];
            snprintf(nm, sizeof(nm), "c11_liquid_basin_l%d", (int)liq);
            record_sol(t, nm, 2, te_p);
        }
    }
}

static void run_cross_divider_and_cluster(ZTask *t) {
    for (int tm = 0; tm <= 1 && t->n_sols < MAX_SOLS; tm++) {
        int ok = 1;
        for (int k = 0; k < t->n_tr; k++) {
            Grid pred; memset(&pred, 0, sizeof(pred));
            if (!apply_cross_quadrant_crop(&t->tr_in[k], &pred, tm) || !g_eq(&pred, &t->tr_out[k])) {
                ok = 0; break;
            }
        }
        if (ok) {
            Grid te_p[MAX_TEST]; int te_ok = 1;
            for (int k = 0; k < t->n_te; k++) {
                if (!apply_cross_quadrant_crop(&t->te_in[k], &te_p[k], tm)) { te_ok = 0; break; }
            }
            if (te_ok) {
                char nm[48]; snprintf(nm, sizeof(nm), "c11_cross_quad_crop_%d", tm);
                record_sol(t, nm, 3, te_p);
            }
        }
    }
    if (t->n_sols < MAX_SOLS) {
        int ok = 1;
        for (int k = 0; k < t->n_tr; k++) {
            Grid pred; memset(&pred, 0, sizeof(pred));
            if (!apply_block_cluster_downsample(&t->tr_in[k], &pred, 0) || !g_eq(&pred, &t->tr_out[k])) {
                ok = 0; break;
            }
        }
        if (ok) {
            Grid te_p[MAX_TEST]; int te_ok = 1;
            for (int k = 0; k < t->n_te; k++) {
                if (!apply_block_cluster_downsample(&t->te_in[k], &te_p[k], 0)) { te_ok = 0; break; }
            }
            if (te_ok) record_sol(t, "c11_block_cluster_down", 3, te_p);
        }
    }
}

/* ---------- Bitboard Family 27: Object-Graph Align-to-Singleton-Marker ---------- */
static void run_object_align_to_singleton_marker(ZTask *t) {
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    }
    /* mc == -1 means auto-detect unique singleton marker color per grid; mc == 1..9 uses fixed marker color */
    for (int axis = 0; axis < 2 && t->n_sols < MAX_SOLS; axis++) { /* 0=align col (dx), 1=align row (dy) */
        for (int mc = -1; mc <= 9 && t->n_sols < MAX_SOLS; mc++) {
            if (mc == 0) continue;
            int ok = 1, any_chg = 0;
            Grid te_p[MAX_TEST];
            for (int pass = 0; pass < 2 && ok; pass++) {
                int n_it = (pass == 0) ? t->n_tr : t->n_te;
                for (int k = 0; k < n_it && ok; k++) {
                    const Grid *x = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                    int h = x->h, w = x->w;
                    uint8_t bg = g_bg(x);
                    if (mc == (int)bg) { ok = 0; break; }
                    ObjInfo objs[128];
                    int n_objs = extract_objs(x, 0, objs);
                    if (n_objs < 2) { ok = 0; break; }
                    int use_mc = mc;
                    if (use_mc < 0) {
                        /* Auto-detect a non-bg color that has exactly 1 singleton object AND appears inside >=1 multi-cell object */
                        int cand_mc = -1, n_cands = 0;
                        for (int col = 0; col < 10; col++) {
                            if (col == (int)bg) continue;
                            int n_s = 0, n_multi = 0;
                            for (int i = 0; i < n_objs; i++) {
                                int has_c = 0;
                                for (int m = 0; m < objs[i].n_cells; m++) {
                                    if (x->c[objs[i].cells[m]] == (uint8_t)col) { has_c = 1; break; }
                                }
                                if (!has_c) continue;
                                if (objs[i].n_cells == 1) n_s++;
                                else n_multi++;
                            }
                            if (n_s == 1 && n_multi >= 1) { cand_mc = col; n_cands++; }
                        }
                        if (n_cands != 1) { ok = 0; break; }
                        use_mc = cand_mc;
                    }
                    int ref_idx = -1, ref_r = -1, ref_c = -1, n_single = 0;
                    for (int i = 0; i < n_objs; i++) {
                        if (objs[i].n_cells == 1 && x->c[objs[i].cells[0]] == (uint8_t)use_mc) {
                            ref_idx = i;
                            ref_r = objs[i].cells[0] / w;
                            ref_c = objs[i].cells[0] % w;
                            n_single++;
                        }
                    }
                    if (n_single != 1) { ok = 0; break; }
                    Grid out;
                    out.h = h; out.w = w;
                    memset(out.c, bg, (size_t)(h * w));
                    for (int i = 0; i < n_objs; i++) {
                        int mr = -1, mc_pos = -1, cnt_m = 0;
                        if (i != ref_idx) {
                            for (int m = 0; m < objs[i].n_cells; m++) {
                                int ci = objs[i].cells[m];
                                if (x->c[ci] == (uint8_t)use_mc) {
                                    mr = ci / w; mc_pos = ci % w; cnt_m++;
                                }
                            }
                        }
                        int dr = 0, dc = 0;
                        if (cnt_m == 1) {
                            if (axis == 0) dc = ref_c - mc_pos;
                            else dr = ref_r - mr;
                        } else if (i != ref_idx && cnt_m > 1) {
                            long sr = 0, sc_sum = 0;
                            for (int m = 0; m < objs[i].n_cells; m++) {
                                int ci = objs[i].cells[m];
                                if (x->c[ci] == (uint8_t)use_mc) { sr += ci / w; sc_sum += ci % w; }
                            }
                            if (axis == 0) dc = ref_c - (int)(sc_sum / cnt_m);
                            else dr = ref_r - (int)(sr / cnt_m);
                        }
                        if (dr != 0 || dc != 0) any_chg = 1;
                        for (int m = 0; m < objs[i].n_cells; m++) {
                            int ci = objs[i].cells[m];
                            int nr = (ci / w) + dr, nc = (ci % w) + dc;
                            if (nr < 0 || nr >= h || nc < 0 || nc >= w) { ok = 0; break; }
                            out.c[nr * w + nc] = x->c[ci];
                        }
                        if (!ok) break;
                    }
                    if (!ok) break;
                    if (pass == 0) {
                        if (!g_eq(&out, &t->tr_out[k])) { ok = 0; break; }
                    } else {
                        te_p[k] = out;
                    }
                }
            }
            if (ok && any_chg) {
                char nm[48];
                snprintf(nm, sizeof(nm), "c11_obj_align_m%d_%d", axis, mc);
                record_sol(t, nm, 3, te_p);
            }
        }
    }
}

/* ---------- Bitboard Family 28: Color-Conserving Object Partition Wall Slide ---------- */
static void run_object_partition_edge_slide(ZTask *t) {
    for (int k = 0; k < t->n_tr; k++) {
        const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
        if (x->h != y->h || x->w != y->w) return;
        int cntx[10] = {0}, cnty[10] = {0};
        for (int i = 0; i < x->h * x->w; i++) {
            if (x->c[i] < 10) cntx[x->c[i]]++;
            if (y->c[i] < 10) cnty[y->c[i]]++;
        }
        if (memcmp(cntx, cnty, sizeof(cntx)) != 0) return;
    }
    /* axis_pair: 0=(TOP vs BOTTOM), 1=(LEFT vs RIGHT) */
    /* prop: 0=color-induced, 1=(holes>0), 2=(sym_h), 3=(bbox_h > bbox_w), 4=(upper/left half) */
    for (int sc = 0; sc <= 1 && t->n_sols < MAX_SOLS; sc++) {
        for (int axis = 0; axis < 2 && t->n_sols < MAX_SOLS; axis++) {
            for (int prop = 0; prop < 5 && t->n_sols < MAX_SOLS; prop++) {
                int col_side[10];
                for (int c = 0; c < 10; c++) col_side[c] = -1;
                int ok = 1, any_chg = 0;
                Grid te_p[MAX_TEST];
                for (int pass = 0; pass < 2 && ok; pass++) {
                    int n_it = (pass == 0) ? t->n_tr : t->n_te;
                    for (int k = 0; k < n_it && ok; k++) {
                        const Grid *x = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                        const Grid *y = (pass == 0) ? &t->tr_out[k] : NULL;
                        int h = x->h, w = x->w;
                        uint8_t bg = g_bg(x);
                        ObjInfo objs[128];
                        int n_objs = extract_objs(x, sc, objs);
                        if (n_objs < 2) { ok = 0; break; }
                        Grid out;
                        out.h = h; out.w = w;
                        memset(out.c, bg, (size_t)(h * w));
                        for (int i = 0; i < n_objs && ok; i++) {
                            int bh = objs[i].r1 - objs[i].r0 + 1;
                            int bw = objs[i].c1 - objs[i].c0 + 1;
                            int side = -1; /* 0=start wall (top/left), 1=end wall (bottom/right) */
                            if (prop == 0) {
                                uint8_t oc = objs[i].color;
                                if (pass == 0) {
                                    /* Check if matching object shape sits at start wall vs end wall in y */
                                    int at_start = 1, at_end = 1;
                                    int dr_s = (axis == 0) ? -objs[i].r0 : 0;
                                    int dc_s = (axis == 1) ? -objs[i].c0 : 0;
                                    int dr_e = (axis == 0) ? ((h - bh) - objs[i].r0) : 0;
                                    int dc_e = (axis == 1) ? ((w - bw) - objs[i].c0) : 0;
                                    for (int m = 0; m < objs[i].n_cells; m++) {
                                        int ci = objs[i].cells[m], r = ci / w, c = ci % w;
                                        if (y->c[(r + dr_s) * w + (c + dc_s)] != x->c[ci]) at_start = 0;
                                        if (y->c[(r + dr_e) * w + (c + dc_e)] != x->c[ci]) at_end = 0;
                                    }
                                    if (at_start == at_end) { ok = 0; break; }
                                    side = at_start ? 0 : 1;
                                    if (col_side[oc] == -1) col_side[oc] = side;
                                    else if (col_side[oc] != side) { ok = 0; break; }
                                } else {
                                    side = col_side[oc];
                                    if (side < 0) { ok = 0; break; }
                                }
                            } else if (prop == 1) {
                                side = (objs[i].holes > 0) ? 0 : 1;
                            } else if (prop == 2) {
                                /* sym_h inside bbox */
                                int symh = 1;
                                for (int m = 0; m < objs[i].n_cells && symh; m++) {
                                    int ci = objs[i].cells[m], r = ci / w, c = ci % w;
                                    int mc = objs[i].c0 + objs[i].c1 - c;
                                    if (x->c[r * w + mc] != x->c[ci]) symh = 0;
                                }
                                side = symh ? 0 : 1;
                            } else if (prop == 3) {
                                side = (bh > bw) ? 0 : 1;
                            } else {
                                side = (axis == 0) ? (((objs[i].r0 + objs[i].r1) < h) ? 1 : 0)
                                                   : (((objs[i].c0 + objs[i].c1) < w) ? 1 : 0);
                            }
                            int dr = 0, dc = 0;
                            if (axis == 0) dr = (side == 0) ? -objs[i].r0 : ((h - bh) - objs[i].r0);
                            else dc = (side == 0) ? -objs[i].c0 : ((w - bw) - objs[i].c0);
                            if (dr != 0 || dc != 0) any_chg = 1;
                            for (int m = 0; m < objs[i].n_cells; m++) {
                                int ci = objs[i].cells[m], nr = (ci / w) + dr, nc = (ci % w) + dc;
                                if (out.c[nr * w + nc] != bg) { ok = 0; break; }
                                out.c[nr * w + nc] = x->c[ci];
                            }
                        }
                        if (!ok) break;
                        if (pass == 0) {
                            if (!g_eq(&out, y)) { ok = 0; break; }
                        } else {
                            te_p[k] = out;
                        }
                    }
                }
                if (ok && any_chg) {
                    char nm[48];
                    snprintf(nm, sizeof(nm), "c11_obj_slide_%d_%d_%d", sc, axis, prop);
                    record_sol(t, nm, 3, te_p);
                }
            }
        }
    }
}

/* ---------- Bitboard Family 29: Corner Topology Recolor & Fixed-Stride Block Signatures ---------- */
static void run_corner_topology_and_block_sig(ZTask *t) {
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    }
    /* Sub-family A: Convex vs Concave/Reflex Polygon Corner Recolor */
    if (t->n_sols < MAX_SOLS) {
        /* cls: 0=other/straight, 1=convex_outer_corner, 2=concave_reflex_corner, 3=endpoint */
        int rule_cc[10][4];
        for (int c = 0; c < 10; c++) for (int cls = 0; cls < 4; cls++) rule_cc[c][cls] = -2;
        int ok = 1, any_chg = 0;
        for (int k = 0; k < t->n_tr && ok; k++) {
            const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
            int h = x->h, w = x->w;
            uint8_t bg = g_bg(x);
            for (int r = 0; r < h && ok; r++) for (int c = 0; c < w; c++) {
                uint8_t xv = x->c[r * w + c], yv = y->c[r * w + c];
                if (xv >= 10 || yv >= 10) { ok = 0; break; }
                if (xv == bg) { if (yv != bg) { ok = 0; break; } continue; }
                int u = (r > 0 && x->c[(r - 1) * w + c] == xv);
                int d = (r + 1 < h && x->c[(r + 1) * w + c] == xv);
                int l = (c > 0 && x->c[r * w + (c - 1)] == xv);
                int ri = (c + 1 < w && x->c[r * w + (c + 1)] == xv);
                int deg = u + d + l + ri;
                int cls = 0;
                if (deg <= 1) {
                    cls = 3;
                } else if (deg == 2 && ((u && l) || (u && ri) || (d && l) || (d && ri))) {
                    int dr = u ? -1 : 1;
                    int dc = l ? -1 : 1;
                    int nr = r + dr, nc = c + dc;
                    int diag_same = (nr >= 0 && nr < h && nc >= 0 && nc < w && x->c[nr * w + nc] == xv);
                    cls = diag_same ? 1 : 2;
                } else if (deg == 3 || deg == 4) {
                    /* Reflex notch if any adjacent pair of present ortho neighbors has empty diagonal */
                    int has_notch = 0;
                    if (u && l && (x->c[(r - 1) * w + (c - 1)] != xv)) has_notch = 1;
                    if (u && ri && (x->c[(r - 1) * w + (c + 1)] != xv)) has_notch = 1;
                    if (d && l && (x->c[(r + 1) * w + (c - 1)] != xv)) has_notch = 1;
                    if (d && ri && (x->c[(r + 1) * w + (c + 1)] != xv)) has_notch = 1;
                    if (has_notch) cls = 2;
                }
                if (xv != yv) any_chg = 1;
                if (rule_cc[xv][cls] == -2) rule_cc[xv][cls] = yv;
                else if (rule_cc[xv][cls] != yv) { ok = 0; break; }
            }
        }
        if (ok && any_chg) {
            Grid te_p[MAX_TEST];
            for (int k = 0; k < t->n_te; k++) {
                const Grid *x = &t->te_in[k];
                te_p[k] = *x;
                int h = x->h, w = x->w;
                uint8_t bg = g_bg(x);
                for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                    uint8_t xv = x->c[r * w + c];
                    if (xv >= 10 || xv == bg) continue;
                    int u = (r > 0 && x->c[(r - 1) * w + c] == xv);
                    int d = (r + 1 < h && x->c[(r + 1) * w + c] == xv);
                    int l = (c > 0 && x->c[r * w + (c - 1)] == xv);
                    int ri = (c + 1 < w && x->c[r * w + (c + 1)] == xv);
                    int deg = u + d + l + ri;
                    int cls = 0;
                    if (deg <= 1) cls = 3;
                    else if (deg == 2 && ((u && l) || (u && ri) || (d && l) || (d && ri))) {
                        int dr = u ? -1 : 1, dc = l ? -1 : 1;
                        int diag_same = (r + dr >= 0 && r + dr < h && c + dc >= 0 && c + dc < w && x->c[(r + dr) * w + (c + dc)] == xv);
                        cls = diag_same ? 1 : 2;
                    } else if (deg == 3 || deg == 4) {
                        int has_notch = 0;
                        if (u && l && (x->c[(r - 1) * w + (c - 1)] != xv)) has_notch = 1;
                        if (u && ri && (x->c[(r - 1) * w + (c + 1)] != xv)) has_notch = 1;
                        if (d && l && (x->c[(r + 1) * w + (c - 1)] != xv)) has_notch = 1;
                        if (d && ri && (x->c[(r + 1) * w + (c + 1)] != xv)) has_notch = 1;
                        if (has_notch) cls = 2;
                    }
                    if (rule_cc[xv][cls] >= 0) te_p[k].c[r * w + c] = (uint8_t)rule_cc[xv][cls];
                }
            }
            record_sol(t, "c11_corner_topology", 3, te_p);
        }
    }

    /* Sub-family B: Fixed-Stride Square Block (bh x bw, 2..5) Binary Signature -> Solid Fill */
    if (t->n_sols < MAX_SOLS) {
        int bsz_cand[4] = {2, 3, 4, 5};
        for (int bi = 0; bi < 4 && t->n_sols < MAX_SOLS; bi++) {
            int bs = bsz_cand[bi];
            int dims_ok = 1;
            for (int k = 0; k < t->n_tr; k++) {
                if (t->tr_in[k].h % bs != 0 || t->tr_in[k].w % bs != 0) { dims_ok = 0; break; }
            }
            for (int k = 0; k < t->n_te && dims_ok; k++) {
                if (t->te_in[k].h % bs != 0 || t->te_in[k].w % bs != 0) { dims_ok = 0; break; }
            }
            if (!dims_ok) continue;
            uint32_t sigs[256];
            uint8_t sig_col[256];
            int n_sigs = 0, ok = 1, any_chg = 0;
            for (int k = 0; k < t->n_tr && ok; k++) {
                const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
                uint8_t bg = g_bg(x);
                int nh = x->h / bs, nw = x->w / bs;
                for (int br = 0; br < nh && ok; br++) {
                    for (int bc = 0; bc < nw && ok; bc++) {
                        uint8_t y0 = y->c[(br * bs) * y->w + (bc * bs)];
                        uint32_t mask = 0;
                        int bit = 0;
                        for (int dr = 0; dr < bs && ok; dr++) {
                            for (int dc = 0; dc < bs; dc++) {
                                if (y->c[(br * bs + dr) * y->w + (bc * bs + dc)] != y0) { ok = 0; break; }
                                if (x->c[(br * bs + dr) * x->w + (bc * bs + dc)] != bg) mask |= (1U << bit);
                                if (x->c[(br * bs + dr) * x->w + (bc * bs + dc)] != y0) any_chg = 1;
                                bit++;
                            }
                        }
                        if (!ok) break;
                        int found = -1;
                        for (int s = 0; s < n_sigs; s++) if (sigs[s] == mask) { found = s; break; }
                        if (found >= 0) {
                            if (sig_col[found] != y0) { ok = 0; break; }
                        } else if (n_sigs < 256) {
                            sigs[n_sigs] = mask;
                            sig_col[n_sigs++] = y0;
                        } else { ok = 0; break; }
                    }
                }
            }
            if (!ok || !any_chg || n_sigs == 0) continue;
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) {
                const Grid *x = &t->te_in[k];
                te_p[k] = *x;
                uint8_t bg = g_bg(x);
                int nh = x->h / bs, nw = x->w / bs;
                for (int br = 0; br < nh && te_ok; br++) {
                    for (int bc = 0; bc < nw && te_ok; bc++) {
                        uint32_t mask = 0;
                        int bit = 0;
                        for (int dr = 0; dr < bs; dr++) for (int dc = 0; dc < bs; dc++) {
                            if (x->c[(br * bs + dr) * x->w + (bc * bs + dc)] != bg) mask |= (1U << bit);
                            bit++;
                        }
                        int found = -1;
                        for (int s = 0; s < n_sigs; s++) if (sigs[s] == mask) { found = s; break; }
                        if (found < 0) { te_ok = 0; break; }
                        for (int dr = 0; dr < bs; dr++) for (int dc = 0; dc < bs; dc++) {
                            te_p[k].c[(br * bs + dr) * x->w + (bc * bs + dc)] = sig_col[found];
                        }
                    }
                }
            }
            if (te_ok) {
                char nm[48];
                snprintf(nm, sizeof(nm), "c11_block_sig_%d", bs);
                record_sol(t, nm, 3, te_p);
            }
        }
    }
}

/* ---------- Bitboard Family 30: Object-Graph Relational ZBDD (Anchor Contact-Snap & Frame-Interior Crop) ---------- */
static void run_object_graph_relational_zbdd(ZTask *t) {
    /* Sub-family A: Static Largest-Anchor Contact Snap (translate all satellite objects along 1 cardinal axis until 4-adj to anchor) */
    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }
    if (same_dim && t->n_sols < MAX_SOLS) {
        for (int sc = 0; sc <= 1 && t->n_sols < MAX_SOLS; sc++) {
            for (int snap_mode = 0; snap_mode < 2 && t->n_sols < MAX_SOLS; snap_mode++) {
                /* snap_mode 0: toward anchor centroid along dominant axis; 1: directly until 4-adjacent to anchor cells */
                int ok = 1, any_chg = 0;
                Grid te_p[MAX_TEST];
                for (int pass = 0; pass < 2 && ok; pass++) {
                    int n_it = (pass == 0) ? t->n_tr : t->n_te;
                    for (int k = 0; k < n_it && ok; k++) {
                        const Grid *x = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                        int h = x->h, w = x->w;
                        uint8_t bg = g_bg(x);
                        ObjInfo objs[128];
                        int n_objs = extract_objs(x, sc, objs);
                        if (n_objs < 2) { ok = 0; break; }
                        int anc = 0, max_a = objs[0].n_cells, ties = 1;
                        for (int i = 1; i < n_objs; i++) {
                            if (objs[i].n_cells > max_a) { max_a = objs[i].n_cells; anc = i; ties = 1; }
                            else if (objs[i].n_cells == max_a) ties++;
                        }
                        if (ties != 1) { ok = 0; break; }
                        uint8_t anc_mask[MAX_CELLS] = {0};
                        for (int m = 0; m < objs[anc].n_cells; m++) anc_mask[objs[anc].cells[m]] = 1;
                        Grid out;
                        out.h = h; out.w = w;
                        memset(out.c, bg, (size_t)(h * w));
                        for (int m = 0; m < objs[anc].n_cells; m++) {
                            int ci = objs[anc].cells[m];
                            out.c[ci] = x->c[ci];
                        }
                        int acr = (objs[anc].r0 + objs[anc].r1), acc = (objs[anc].c0 + objs[anc].c1);
                        for (int i = 0; i < n_objs && ok; i++) {
                            if (i == anc) continue;
                            int cr = (objs[i].r0 + objs[i].r1), cc = (objs[i].c0 + objs[i].c1);
                            int dr = 0, dc = 0;
                            if (abs(acr - cr) >= abs(acc - cc)) dr = (acr > cr) ? 1 : ((acr < cr) ? -1 : 0);
                            else dc = (acc > cc) ? 1 : ((acc < cc) ? -1 : 0);
                            if (dr == 0 && dc == 0) { ok = 0; break; }
                            int step = 0;
                            while (step < 32) {
                                int adj = 0, next_bad = 0;
                                for (int m = 0; m < objs[i].n_cells; m++) {
                                    int r = (objs[i].cells[m] / w) + step * dr;
                                    int c = (objs[i].cells[m] % w) + step * dc;
                                    if (snap_mode == 1) {
                                        if ((r > 0 && anc_mask[(r - 1) * w + c]) ||
                                            (r + 1 < h && anc_mask[(r + 1) * w + c]) ||
                                            (c > 0 && anc_mask[r * w + (c - 1)]) ||
                                            (c + 1 < w && anc_mask[r * w + (c + 1)])) { adj = 1; break; }
                                    }
                                    int nr = r + dr, nc = c + dc;
                                    if (nr < 0 || nr >= h || nc < 0 || nc >= w || anc_mask[nr * w + nc]) {
                                        next_bad = 1; break;
                                    }
                                }
                                if (adj || next_bad) break;
                                step++;
                            }
                            if (step > 0) any_chg = 1;
                            for (int m = 0; m < objs[i].n_cells; m++) {
                                int r = (objs[i].cells[m] / w) + step * dr;
                                int c = (objs[i].cells[m] % w) + step * dc;
                                if (r < 0 || r >= h || c < 0 || c >= w || out.c[r * w + c] != bg) { ok = 0; break; }
                                out.c[r * w + c] = x->c[objs[i].cells[m]];
                            }
                        }
                        if (!ok) break;
                        if (pass == 0) {
                            if (!g_eq(&out, &t->tr_out[k])) { ok = 0; break; }
                        } else {
                            te_p[k] = out;
                        }
                    }
                }
                if (ok && any_chg) {
                    char nm[48]; snprintf(nm, sizeof(nm), "c11_obj_snap_%d_%d", sc, snap_mode);
                    record_sol(t, nm, 3, te_p);
                }
            }
        }
    }

    /* Sub-family B: Hollow-Frame Interior Crop (for shrink tasks where output is the interior of a rectangular frame) */
    int all_smaller = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_out[k].h > t->tr_in[k].h - 2 || t->tr_out[k].w > t->tr_in[k].w - 2) { all_smaller = 0; break; }
    }
    if (all_smaller && t->n_sols < MAX_SOLS) {
        int ok = 1;
        Grid te_p[MAX_TEST];
        for (int pass = 0; pass < 2 && ok; pass++) {
            int n_it = (pass == 0) ? t->n_tr : t->n_te;
            for (int k = 0; k < n_it && ok; k++) {
                const Grid *x = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                int h = x->h, w = x->w;
                ObjInfo objs[128];
                int n_objs = extract_objs(x, 1, objs);
                int best_i = -1, best_area = 0;
                for (int i = 0; i < n_objs; i++) {
                    int bh = objs[i].r1 - objs[i].r0 + 1, bw = objs[i].c1 - objs[i].c0 + 1;
                    if (bh < 3 || bw < 3) continue;
                    /* Check solid 1-px rectangular border of objs[i].color */
                    uint8_t fc = objs[i].color;
                    int is_rect_frame = 1;
                    for (int c = objs[i].c0; c <= objs[i].c1 && is_rect_frame; c++) {
                        if (x->c[objs[i].r0 * w + c] != fc || x->c[objs[i].r1 * w + c] != fc) is_rect_frame = 0;
                    }
                    for (int r = objs[i].r0; r <= objs[i].r1 && is_rect_frame; r++) {
                        if (x->c[r * w + objs[i].c0] != fc || x->c[r * w + objs[i].c1] != fc) is_rect_frame = 0;
                    }
                    if (is_rect_frame && (bh - 2) * (bw - 2) > best_area) {
                        best_area = (bh - 2) * (bw - 2);
                        best_i = i;
                    }
                }
                if (best_i < 0) { ok = 0; break; }
                Grid out;
                out.h = (objs[best_i].r1 - objs[best_i].r0 - 1);
                out.w = (objs[best_i].c1 - objs[best_i].c0 - 1);
                for (int r = 0; r < out.h; r++) for (int c = 0; c < out.w; c++) {
                    out.c[r * out.w + c] = x->c[(objs[best_i].r0 + 1 + r) * w + (objs[best_i].c0 + 1 + c)];
                }
                if (pass == 0) {
                    if (!g_eq(&out, &t->tr_out[k])) { ok = 0; break; }
                } else {
                    te_p[k] = out;
                }
            }
        }
        if (ok) record_sol(t, "c11_hollow_frame_crop", 2, te_p);
    }
}

/* ---------- Bitboard Family 31: Per-Object In-Place, D4 Shape-Class, & Partner-Conditioned Rules ---------- */
static int extract_objs_cfg(const Grid *g, int diag, int same_color, ObjInfo objs[128]) {
    int h = g->h, w = g->w, n = h * w;
    uint8_t bg = g_bg(g);
    uint8_t seen[MAX_CELLS] = {0};
    uint16_t queue[MAX_CELLS];
    int n_objs = 0;
    static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
    static const int dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};
    int nd = diag ? 8 : 4;
    for (int i = 0; i < n && n_objs < 128; i++) {
        if (seen[i] || g->c[i] == bg) continue;
        uint8_t col0 = g->c[i];
        int qh = 0, qt = 0;
        queue[qt++] = (uint16_t)i;
        seen[i] = 1;
        ObjInfo *o = &objs[n_objs++];
        o->n_cells = 0;
        o->r0 = h; o->r1 = -1; o->c0 = w; o->c1 = -1;
        o->color = col0;
        int col_mask = 0;
        while (qh < qt) {
            int cur = queue[qh++];
            int r = cur / w, c = cur % w;
            o->cells[o->n_cells++] = (uint16_t)cur;
            if (g->c[cur] < 10) col_mask |= (1 << g->c[cur]);
            if (r < o->r0) { o->r0 = r; }
            if (r > o->r1) { o->r1 = r; }
            if (c < o->c0) { o->c0 = c; }
            if (c > o->c1) { o->c1 = c; }
            for (int d = 0; d < nd; d++) {
                int nr = r + dr8[d], nc = c + dc8[d];
                if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                int ni = nr * w + nc;
                if (seen[ni] || g->c[ni] == bg) continue;
                if (same_color && g->c[ni] != col0) continue;
                seen[ni] = 1;
                queue[qt++] = (uint16_t)ni;
            }
        }
        o->color_count = __builtin_popcount((unsigned)col_mask);
        int bh = o->r1 - o->r0 + 1, bw = o->c1 - o->c0 + 1;
        o->holes = bh * bw - o->n_cells;
    }
    return n_objs;
}

typedef struct {
    int h, w;
    uint64_t words[3]; /* up to 144 bits (12x12) */
} ShapeSig;

static int compute_d4_shape_sig(const Grid *g, const ObjInfo *o, ShapeSig *out_sig) {
    int bh = o->r1 - o->r0 + 1, bw = o->c1 - o->c0 + 1;
    if (bh < 1 || bw < 1 || bh > 12 || bw > 12) return 0;
    uint8_t mask[144] = {0};
    int w = g->w;
    for (int m = 0; m < o->n_cells; m++) {
        int r = o->cells[m] / w - o->r0;
        int c = o->cells[m] % w - o->c0;
        mask[r * bw + c] = 1;
    }
    int best_set = 0;
    ShapeSig best;
    memset(&best, 0, sizeof(best));
    for (int d4 = 0; d4 < 8; d4++) {
        int th = (d4 & 1) ? bw : bh;
        int tw = (d4 & 1) ? bh : bw;
        ShapeSig cur;
        cur.h = th; cur.w = tw;
        cur.words[0] = cur.words[1] = cur.words[2] = 0ULL;
        int bit = 0;
        for (int tr = 0; tr < th; tr++) {
            for (int tc = 0; tc < tw; tc++) {
                int sr = 0, sc = 0;
                if (d4 == 0) { sr = tr; sc = tc; }
                else if (d4 == 1) { sr = bh - 1 - tc; sc = tr; }
                else if (d4 == 2) { sr = tr; sc = bw - 1 - tc; }
                else if (d4 == 3) { sr = tc; sc = tr; }
                else if (d4 == 4) { sr = bh - 1 - tr; sc = bw - 1 - tc; }
                else if (d4 == 5) { sr = tc; sc = bw - 1 - tr; }
                else if (d4 == 6) { sr = bh - 1 - tr; sc = tc; }
                else { sr = bh - 1 - tc; sc = bw - 1 - tr; }
                if (mask[sr * bw + sc]) {
                    cur.words[bit >> 6] |= (1ULL << (bit & 63));
                }
                bit++;
            }
        }
        if (!best_set || cur.h < best.h || (cur.h == best.h && cur.w < best.w) ||
            (cur.h == best.h && cur.w == best.w && memcmp(cur.words, best.words, sizeof(cur.words)) < 0)) {
            best = cur;
            best_set = 1;
        }
    }
    *out_sig = best;
    return 1;
}

static int shapesig_eq(const ShapeSig *a, const ShapeSig *b) {
    return a->h == b->h && a->w == b->w &&
           a->words[0] == b->words[0] && a->words[1] == b->words[1] && a->words[2] == b->words[2];
}

static int apply_per_obj_subop(const Grid *in, Grid *out, int diag, int sc, SingleGridOp fn, int param) {
    int h = in->h, w = in->w;
    uint8_t bg = g_bg(in);
    ObjInfo objs[128];
    int n_objs = extract_objs_cfg(in, diag, sc, objs);
    if (n_objs == 0) return 0;
    out->h = h; out->w = w;
    memset(out->c, bg, (size_t)(h * w));
    int any_chg = 0;
    for (int i = 0; i < n_objs; i++) {
        int sh = objs[i].r1 - objs[i].r0 + 1;
        int sw = objs[i].c1 - objs[i].c0 + 1;
        Grid sub, sub_out;
        sub.h = sh; sub.w = sw;
        memset(sub.c, bg, (size_t)(sh * sw));
        for (int m = 0; m < objs[i].n_cells; m++) {
            int ci = objs[i].cells[m];
            sub.c[(ci / w - objs[i].r0) * sw + (ci % w - objs[i].c0)] = in->c[ci];
        }
        if (fn(&sub, &sub_out, param)) {
            if (sub_out.h != sh || sub_out.w != sw) return 0;
            for (int r = 0; r < sh; r++) for (int c = 0; c < sw; c++) {
                uint8_t v = sub_out.c[r * sw + c];
                if (v != bg) out->c[(objs[i].r0 + r) * w + (objs[i].c0 + c)] = v;
            }
            if (!g_eq(&sub, &sub_out)) any_chg = 1;
        } else {
            for (int m = 0; m < objs[i].n_cells; m++) {
                int ci = objs[i].cells[m];
                out->c[ci] = in->c[ci];
            }
        }
    }
    return any_chg;
}

static void run_per_object_inplace_and_shape_zbdd(ZTask *t) {
    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }
    if (!same_dim) return;

    static const struct { SingleGridOp fn; int param; const char *name; } sub_ops[] = {
        {op_fill_enclosed_holes, 0, "fill_holes"},
        {op_geom_and_gravity, 4, "hollow"},
        {op_d4_geom, 3, "flip_h"},
        {op_d4_geom, 4, "flip_v"},
        {op_d4_geom, 0, "rot90"},
        {op_d4_geom, 1, "rot180"},
        {op_d4_geom, 2, "rot270"},
        {op_d4_geom, 5, "transpose"},
        {op_denoise_and_rays, 4, "inv_bin"},
        {op_geom_and_gravity, 0, "grav_d"},
        {op_geom_and_gravity, 1, "grav_u"},
        {op_geom_and_gravity, 2, "grav_l"},
        {op_geom_and_gravity, 3, "grav_r"},
        {op_bbox_fill, 0, "bbox_col"},
    };
    int n_sub = (int)(sizeof(sub_ops) / sizeof(sub_ops[0]));
    static const int cfgs[3][2] = {{0, 1}, {1, 1}, {1, 0}};

    /* Sub-family A: Per-Object In-Place BBox Subgrid Transform */
    for (int ci = 0; ci < 3 && t->n_sols < MAX_SOLS; ci++) {
        int diag = cfgs[ci][0], sc = cfgs[ci][1];
        for (int oi = 0; oi < n_sub && t->n_sols < MAX_SOLS; oi++) {
            if (now_ms() > t->deadline_ms) return;
            Grid tr_p[MAX_PAIRS];
            int ok = 1;
            for (int k = 0; k < t->n_tr; k++) {
                if (!apply_per_obj_subop(&t->tr_in[k], &tr_p[k], diag, sc, sub_ops[oi].fn, sub_ops[oi].param)) {
                    ok = 0; break;
                }
            }
            if (!ok) continue;
            int cmap[10], used_map = 0;
            if (!check_with_color_map(tr_p, t->tr_out, t->n_tr, cmap, &used_map)) continue;
            Grid te_p[MAX_TEST];
            for (int k = 0; k < t->n_te; k++) {
                if (!apply_per_obj_subop(&t->te_in[k], &te_p[k], diag, sc, sub_ops[oi].fn, sub_ops[oi].param)) {
                    ok = 0; break;
                }
                if (used_map) apply_cmap(&te_p[k], cmap);
            }
            if (ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_perobj_%d_%d_%s%s", diag, sc, sub_ops[oi].name, used_map ? "+cmap" : "");
                record_sol(t, nm, 3 + (used_map ? 2 : 0), te_p);
            }
        }
    }

    /* Sub-family B: D4-Invariant Polyomino Shape-Class Recolor */
    for (int ci = 0; ci < 3 && t->n_sols < MAX_SOLS; ci++) {
        int diag = cfgs[ci][0], sc = cfgs[ci][1];
        ShapeSig sigs[64];
        uint8_t sig_col[64];
        int n_sigs = 0, ok = 1, any_chg = 0;
        for (int k = 0; k < t->n_tr && ok; k++) {
            const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
            uint8_t bg = g_bg(x);
            for (int p = 0; p < x->h * x->w; p++) {
                if (x->c[p] == bg && y->c[p] != bg) { ok = 0; break; }
            }
            if (!ok) break;
            ObjInfo objs[128];
            int n_objs = extract_objs_cfg(x, diag, sc, objs);
            for (int i = 0; i < n_objs && ok; i++) {
                ShapeSig sg;
                if (!compute_d4_shape_sig(x, &objs[i], &sg)) { ok = 0; break; }
                uint8_t yc0 = y->c[objs[i].cells[0]];
                for (int m = 1; m < objs[i].n_cells; m++) {
                    if (y->c[objs[i].cells[m]] != yc0) { ok = 0; break; }
                }
                if (!ok) break;
                for (int m = 0; m < objs[i].n_cells; m++) {
                    if (y->c[objs[i].cells[m]] != x->c[objs[i].cells[m]]) any_chg = 1;
                }
                int found = -1;
                for (int s = 0; s < n_sigs; s++) {
                    if (shapesig_eq(&sigs[s], &sg)) { found = s; break; }
                }
                if (found >= 0) {
                    if (sig_col[found] != yc0) { ok = 0; break; }
                } else if (n_sigs < 64) {
                    sigs[n_sigs] = sg;
                    sig_col[n_sigs++] = yc0;
                } else { ok = 0; break; }
            }
        }
        if (ok && any_chg && n_sigs > 0 && n_sigs <= 6) {
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) {
                const Grid *x = &t->te_in[k];
                te_p[k] = *x;
                ObjInfo objs[128];
                int n_objs = extract_objs_cfg(x, diag, sc, objs);
                for (int i = 0; i < n_objs; i++) {
                    ShapeSig sg;
                    if (!compute_d4_shape_sig(x, &objs[i], &sg)) { te_ok = 0; break; }
                    int matched = 0;
                    for (int s = 0; s < n_sigs; s++) {
                        if (shapesig_eq(&sigs[s], &sg)) {
                            for (int m = 0; m < objs[i].n_cells; m++) te_p[k].c[objs[i].cells[m]] = sig_col[s];
                            matched = 1;
                            break;
                        }
                    }
                    if (!matched) { te_ok = 0; break; }
                }
            }
            if (te_ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_d4_shape_recol_%d_%d", diag, sc);
                record_sol(t, nm, 5, te_p);
            }
        }
    }

    /* Sub-family C: Partner-Conditioned Adjacent / Nearest Singleton Marker Recolor */
    for (int diag = 0; diag <= 1 && t->n_sols < MAX_SOLS; diag++) {
        for (int rm_marker = 0; rm_marker <= 1 && t->n_sols < MAX_SOLS; rm_marker++) {
            for (int mode = 0; mode <= 1 && t->n_sols < MAX_SOLS; mode++) {
                /* mode 0: touching neighbor singleton; mode 1: unique nearest singleton by Manhattan dist */
                int ok = 1, any_chg = 0;
                Grid te_p[MAX_TEST];
                for (int pass = 0; pass < 2 && ok; pass++) {
                    int n_it = (pass == 0) ? t->n_tr : t->n_te;
                    for (int k = 0; k < n_it && ok; k++) {
                        const Grid *x = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                        int h = x->h, w = x->w;
                        uint8_t bg = g_bg(x);
                        ObjInfo objs[128];
                        int n_objs = extract_objs_cfg(x, diag, 1, objs);
                        int n_sing = 0, n_multi = 0;
                        int sing_idx[128], multi_idx[128];
                        for (int i = 0; i < n_objs; i++) {
                            if (objs[i].n_cells == 1) sing_idx[n_sing++] = i;
                            else multi_idx[n_multi++] = i;
                        }
                        if (n_sing == 0 || n_multi == 0) { ok = 0; break; }
                        Grid out;
                        out.h = h; out.w = w;
                        memset(out.c, bg, (size_t)(h * w));
                        if (!rm_marker) {
                            for (int si = 0; si < n_sing; si++) {
                                int ci = objs[sing_idx[si]].cells[0];
                                out.c[ci] = x->c[ci];
                            }
                        }
                        for (int mi = 0; mi < n_multi; mi++) {
                            const ObjInfo *mo = &objs[multi_idx[mi]];
                            int new_col = mo->color;
                            if (mode == 0) {
                                int found_c = -1, ambig = 0;
                                for (int si = 0; si < n_sing && !ambig; si++) {
                                    int sci = objs[sing_idx[si]].cells[0];
                                    int sr = sci / w, sc = sci % w;
                                    int touch = 0;
                                    for (int m = 0; m < mo->n_cells; m++) {
                                        int mr = mo->cells[m] / w, mc = mo->cells[m] % w;
                                        int dr = abs(mr - sr), dc = abs(mc - sc);
                                        if ((diag ? (dr <= 1 && dc <= 1) : (dr + dc == 1))) { touch = 1; break; }
                                    }
                                    if (touch) {
                                        uint8_t scol = x->c[sci];
                                        if (found_c == -1) found_c = scol;
                                        else if (found_c != scol) ambig = 1;
                                    }
                                }
                                if (!ambig && found_c >= 0) new_col = found_c;
                            } else {
                                int best_d = 999999, best_c = -1, ties = 0;
                                for (int si = 0; si < n_sing; si++) {
                                    int sci = objs[sing_idx[si]].cells[0];
                                    int sr = sci / w, sc = sci % w;
                                    int dmin = 999999;
                                    for (int m = 0; m < mo->n_cells; m++) {
                                        int mr = mo->cells[m] / w, mc = mo->cells[m] % w;
                                        int d = abs(mr - sr) + abs(mc - sc);
                                        if (d < dmin) dmin = d;
                                    }
                                    if (dmin < best_d) { best_d = dmin; best_c = x->c[sci]; ties = 1; }
                                    else if (dmin == best_d && best_c != x->c[sci]) ties++;
                                }
                                if (ties == 1 && best_c >= 0) new_col = best_c;
                            }
                            for (int m = 0; m < mo->n_cells; m++) {
                                out.c[mo->cells[m]] = (uint8_t)new_col;
                            }
                        }
                        if (!g_eq(x, &out)) any_chg = 1;
                        if (pass == 0) {
                            if (!g_eq(&out, &t->tr_out[k])) { ok = 0; break; }
                        } else {
                            te_p[k] = out;
                        }
                    }
                }
                if (ok && any_chg) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "c11_partner_marker_%d_%d_%d", diag, rm_marker, mode);
                    record_sol(t, nm, 3, te_p);
                }
            }
        }
    }

    /* Sub-family D: Object Intrinsic Structural Feature Tuple -> Target Color (rect, holes, border, unique_shape) */
    for (int ci = 0; ci < 3 && t->n_sols < MAX_SOLS; ci++) {
        int diag = cfgs[ci][0], sc = cfgs[ci][1];
        for (int fkind = 0; fkind < 2 && t->n_sols < MAX_SOLS; fkind++) {
            int fcol[8];
            for (int f = 0; f < 8; f++) fcol[f] = -1;
            int ok = 1, any_chg = 0;
            for (int k = 0; k < t->n_tr && ok; k++) {
                const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
                int h = x->h, w = x->w;
                uint8_t bg = g_bg(x);
                for (int p = 0; p < h * w; p++) {
                    if (x->c[p] == bg && y->c[p] != bg) { ok = 0; break; }
                }
                if (!ok) break;
                ObjInfo objs[128];
                int n_objs = extract_objs_cfg(x, diag, sc, objs);
                if (n_objs < 2) { ok = 0; break; }
                ShapeSig sigs[128];
                int svalid[128] = {0}, scnt[128] = {0};
                if (fkind == 1) {
                    for (int i = 0; i < n_objs; i++) svalid[i] = compute_d4_shape_sig(x, &objs[i], &sigs[i]);
                    for (int i = 0; i < n_objs; i++) {
                        if (!svalid[i]) continue;
                        for (int j = 0; j < n_objs; j++) if (svalid[j] && shapesig_eq(&sigs[i], &sigs[j])) scnt[i]++;
                    }
                }
                for (int i = 0; i < n_objs && ok; i++) {
                    int bh = objs[i].r1 - objs[i].r0 + 1, bw = objs[i].c1 - objs[i].c0 + 1;
                    int is_rect = (objs[i].n_cells == bh * bw && objs[i].n_cells >= 2) ? 1 : 0;
                    int has_hole = (bh >= 3 && bw >= 3 && objs[i].holes > 0) ? 1 : 0;
                    int tb = (objs[i].r0 == 0 || objs[i].c0 == 0 || objs[i].r1 == h - 1 || objs[i].c1 == w - 1) ? 1 : 0;
                    int feat = (fkind == 0)
                        ? ((is_rect << 2) | (has_hole << 1) | tb)
                        : (((svalid[i] && scnt[i] == 1) ? 4 : 0) | (has_hole << 1) | is_rect);
                    uint8_t yc0 = y->c[objs[i].cells[0]];
                    for (int m = 1; m < objs[i].n_cells; m++) {
                        if (y->c[objs[i].cells[m]] != yc0) { ok = 0; break; }
                    }
                    if (!ok) break;
                    for (int m = 0; m < objs[i].n_cells; m++) {
                        if (y->c[objs[i].cells[m]] != x->c[objs[i].cells[m]]) any_chg = 1;
                    }
                    if (fcol[feat] == -1) fcol[feat] = yc0;
                    else if (fcol[feat] != yc0) { ok = 0; break; }
                }
            }
            if (!ok || !any_chg) continue;
            Grid te_p[MAX_TEST];
            for (int k = 0; k < t->n_te; k++) {
                const Grid *x = &t->te_in[k];
                te_p[k] = *x;
                int h = x->h, w = x->w;
                ObjInfo objs[128];
                int n_objs = extract_objs_cfg(x, diag, sc, objs);
                ShapeSig sigs[128];
                int svalid[128] = {0}, scnt[128] = {0};
                if (fkind == 1) {
                    for (int i = 0; i < n_objs; i++) svalid[i] = compute_d4_shape_sig(x, &objs[i], &sigs[i]);
                    for (int i = 0; i < n_objs; i++) {
                        if (!svalid[i]) continue;
                        for (int j = 0; j < n_objs; j++) if (svalid[j] && shapesig_eq(&sigs[i], &sigs[j])) scnt[i]++;
                    }
                }
                for (int i = 0; i < n_objs; i++) {
                    int bh = objs[i].r1 - objs[i].r0 + 1, bw = objs[i].c1 - objs[i].c0 + 1;
                    int is_rect = (objs[i].n_cells == bh * bw && objs[i].n_cells >= 2) ? 1 : 0;
                    int has_hole = (bh >= 3 && bw >= 3 && objs[i].holes > 0) ? 1 : 0;
                    int tb = (objs[i].r0 == 0 || objs[i].c0 == 0 || objs[i].r1 == h - 1 || objs[i].c1 == w - 1) ? 1 : 0;
                    int feat = (fkind == 0)
                        ? ((is_rect << 2) | (has_hole << 1) | tb)
                        : (((svalid[i] && scnt[i] == 1) ? 4 : 0) | (has_hole << 1) | is_rect);
                    if (fcol[feat] >= 0) {
                        for (int m = 0; m < objs[i].n_cells; m++) te_p[k].c[objs[i].cells[m]] = (uint8_t)fcol[feat];
                    }
                }
            }
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "c11_obj_feat_%d_%d_%d", diag, sc, fkind);
            record_sol(t, nm, 3, te_p);
        }
    }
}

/* ---------- Bitboard Family 32: MDL-Guarded Local Ray-Enclosed, Orth-Diag, & 3x3 Rules ---------- */
static void run_local_neighborhood_and_3x3_rule_zbdd(ZTask *t) {
    if (t->n_tr < 2 || t->n_sols >= MAX_SOLS) return;
    int total_changed = 0;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
        int sz = t->tr_in[k].h * t->tr_in[k].w;
        for (int i = 0; i < sz; i++) {
            if (t->tr_in[k].c[i] != t->tr_out[k].c[i]) total_changed++;
        }
    }
    if (total_changed < 4) return;
    int mdl_limit = total_changed / 2;
    if (mdl_limit < 2) mdl_limit = 2;
    if (mdl_limit > 14) mdl_limit = 14;

    /* Mode 0: ray_enclosed (v==bg, in_h_span, in_v_span, n_orth) [2*2*2*5 = 40 keys] */
    /* Mode 1: orth_diag (v, n_orth, n_diag, same_orth) [10*5*5*5 = 1250 keys] */
    /* Mode 2: moore_3x3_bin (v, 9-bit fg mask) [10*512 = 5120 keys] */
    int *rule = (int *)malloc(sizeof(int) * 5120);
    int *rule_cnt = (int *)malloc(sizeof(int) * 5120);
    int *rule_pairs = (int *)malloc(sizeof(int) * 5120);
    if (!rule || !rule_cnt || !rule_pairs) { free(rule); free(rule_cnt); free(rule_pairs); return; }

    for (int mode = 0; mode < 3 && t->n_sols < MAX_SOLS; mode++) {
        int n_keys = (mode == 0) ? 40 : ((mode == 1) ? 1250 : 5120);
        for (int i = 0; i < n_keys; i++) { rule[i] = -1; rule_cnt[i] = 0; rule_pairs[i] = 0; }
        int changed_keys = 0, conflict = 0;

        for (int k = 0; k < t->n_tr && !conflict; k++) {
            const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
            int h = x->h, w = x->w;
            uint8_t bg = g_bg(x);
            int row_min[MAX_DIM], row_max[MAX_DIM], col_min[MAX_DIM], col_max[MAX_DIM];
            if (mode == 0) {
                for (int r = 0; r < h; r++) {
                    row_min[r] = w; row_max[r] = -1;
                    for (int c = 0; c < w; c++) if (x->c[r * w + c] != bg) {
                        if (c < row_min[r]) row_min[r] = c;
                        if (c > row_max[r]) row_max[r] = c;
                    }
                }
                for (int c = 0; c < w; c++) {
                    col_min[c] = h; col_max[c] = -1;
                    for (int r = 0; r < h; r++) if (x->c[r * w + c] != bg) {
                        if (r < col_min[c]) col_min[c] = r;
                        if (r > col_max[c]) col_max[c] = r;
                    }
                }
            }
            for (int r = 0; r < h && !conflict; r++) {
                for (int c = 0; c < w; c++) {
                    uint8_t xv = x->c[r * w + c], yv = y->c[r * w + c];
                    if (xv >= 10 || yv >= 10) { conflict = 1; break; }
                    int key = 0;
                    if (mode == 0) {
                        int n_orth = (r > 0 && x->c[(r - 1) * w + c] != bg) +
                                     (r + 1 < h && x->c[(r + 1) * w + c] != bg) +
                                     (c > 0 && x->c[r * w + c - 1] != bg) +
                                     (c + 1 < w && x->c[r * w + c + 1] != bg);
                        int is_bg = (xv == bg) ? 1 : 0;
                        int in_h = (c > row_min[r] && c < row_max[r]) ? 1 : 0;
                        int in_v = (r > col_min[c] && r < col_max[c]) ? 1 : 0;
                        key = (((is_bg * 2 + in_h) * 2 + in_v) * 5) + n_orth;
                    } else if (mode == 1) {
                        int n_orth = 0, n_diag = 0, same_orth = 0;
                        for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                            if (dr == 0 && dc == 0) continue;
                            int nr = r + dr, nc = c + dc;
                            if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                            uint8_t nv = x->c[nr * w + nc];
                            if (dr == 0 || dc == 0) {
                                if (nv != bg) n_orth++;
                                if (nv == xv) same_orth++;
                            } else {
                                if (nv != bg) n_diag++;
                            }
                        }
                        key = (((xv * 5 + n_orth) * 5 + n_diag) * 5) + same_orth;
                    } else {
                        int mask = 0, bit = 0;
                        for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                            int nr = r + dr, nc = c + dc;
                            if (nr >= 0 && nr < h && nc >= 0 && nc < w && x->c[nr * w + nc] != bg) {
                                mask |= (1 << bit);
                            }
                            bit++;
                        }
                        key = xv * 512 + mask;
                    }
                    if (rule[key] == -1) {
                        rule[key] = yv;
                        if (yv != xv) {
                            changed_keys++;
                            if (changed_keys > mdl_limit) { conflict = 1; break; }
                        }
                    } else if (rule[key] != yv) {
                        conflict = 1; break;
                    }
                    rule_cnt[key]++;
                    if (k < 16) rule_pairs[key] |= (1 << k);
                }
            }
        }
        if (!conflict && changed_keys > 0) {
            for (int i = 0; i < n_keys; i++) {
                if (rule[i] >= 0) {
                    /* Require multi-cell & multi-pair support for non-identity CA table entries */
                    uint8_t exp_orig = (mode == 0) ? 255 : (uint8_t)(mode == 1 ? (i / 125) : (i / 512));
                    if (mode == 0 || rule[i] != exp_orig) {
                        if (rule_cnt[i] < 2) { conflict = 1; break; }
                        if (t->n_tr >= 2 && changed_keys >= 3 && __builtin_popcount((unsigned)rule_pairs[i]) < 2) {
                            conflict = 1; break;
                        }
                    }
                }
            }
            if (changed_keys > 6) conflict = 1;
        }
        if (conflict || changed_keys == 0) continue;

        Grid te_p[MAX_TEST];
        int te_ok = 1;
        for (int k = 0; k < t->n_te && te_ok; k++) {
            const Grid *x = &t->te_in[k];
            te_p[k] = *x;
            int h = x->h, w = x->w;
            uint8_t bg = g_bg(x);
            int row_min[MAX_DIM], row_max[MAX_DIM], col_min[MAX_DIM], col_max[MAX_DIM];
            if (mode == 0) {
                for (int r = 0; r < h; r++) {
                    row_min[r] = w; row_max[r] = -1;
                    for (int c = 0; c < w; c++) if (x->c[r * w + c] != bg) {
                        if (c < row_min[r]) row_min[r] = c;
                        if (c > row_max[r]) row_max[r] = c;
                    }
                }
                for (int c = 0; c < w; c++) {
                    col_min[c] = h; col_max[c] = -1;
                    for (int r = 0; r < h; r++) if (x->c[r * w + c] != bg) {
                        if (r < col_min[c]) col_min[c] = r;
                        if (r > col_max[c]) col_max[c] = r;
                    }
                }
            }
            for (int r = 0; r < h && te_ok; r++) for (int c = 0; c < w; c++) {
                uint8_t xv = x->c[r * w + c];
                if (xv >= 10) continue;
                int key = 0;
                if (mode == 0) {
                    int n_orth = (r > 0 && x->c[(r - 1) * w + c] != bg) +
                                 (r + 1 < h && x->c[(r + 1) * w + c] != bg) +
                                 (c > 0 && x->c[r * w + c - 1] != bg) +
                                 (c + 1 < w && x->c[r * w + c + 1] != bg);
                    int is_bg = (xv == bg) ? 1 : 0;
                    int in_h = (c > row_min[r] && c < row_max[r]) ? 1 : 0;
                    int in_v = (r > col_min[c] && r < col_max[c]) ? 1 : 0;
                    key = (((is_bg * 2 + in_h) * 2 + in_v) * 5) + n_orth;
                } else if (mode == 1) {
                    int n_orth = 0, n_diag = 0, same_orth = 0;
                    for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                        if (dr == 0 && dc == 0) continue;
                        int nr = r + dr, nc = c + dc;
                        if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                        uint8_t nv = x->c[nr * w + nc];
                        if (dr == 0 || dc == 0) {
                            if (nv != bg) n_orth++;
                            if (nv == xv) same_orth++;
                        } else {
                            if (nv != bg) n_diag++;
                        }
                    }
                    key = (((xv * 5 + n_orth) * 5 + n_diag) * 5) + same_orth;
                } else {
                    int mask = 0, bit = 0;
                    for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                        int nr = r + dr, nc = c + dc;
                        if (nr >= 0 && nr < h && nc >= 0 && nc < w && x->c[nr * w + nc] != bg) {
                            mask |= (1 << bit);
                        }
                        bit++;
                    }
                    key = xv * 512 + mask;
                }
                if (rule[key] < 0) { te_ok = 0; break; }
                te_p[k].c[r * w + c] = (uint8_t)rule[key];
            }
        }
        if (!te_ok) continue;
        char nm[NAME_STRIDE];
        snprintf(nm, NAME_STRIDE, "c11_local_%d_k%d", mode, changed_keys);
        record_sol(t, nm, 6, te_p);
    }
    free(rule);
    free(rule_cnt);
    free(rule_pairs);
}

/* ---------- Bitboard Family 33: FairlySymbolic Partial-Fitness Object Co-Evolution (C11) ---------- */
static void evo_filter_objs(
    const Grid *g, const ObjInfo objs[128], int n_objs, int fmode,
    uint8_t keep[128]
) {
    int h = g->h, w = g->w;
    memset(keep, 0, (size_t)n_objs);
    if (n_objs == 0) return;
    if (fmode == 0) { /* all */
        for (int i = 0; i < n_objs; i++) keep[i] = 1;
        return;
    }
    if (fmode == 1 || fmode == 2) { /* rect vs nonrect */
        for (int i = 0; i < n_objs; i++) {
            int bh = objs[i].r1 - objs[i].r0 + 1, bw = objs[i].c1 - objs[i].c0 + 1;
            int is_rect = (objs[i].n_cells == bh * bw && objs[i].n_cells >= 2);
            keep[i] = (fmode == 1) ? (uint8_t)is_rect : (uint8_t)(objs[i].n_cells != bh * bw);
        }
        return;
    }
    if (fmode == 3) { /* hollow interior (holes > 0 and bh>=3 && bw>=3) */
        for (int i = 0; i < n_objs; i++) {
            int bh = objs[i].r1 - objs[i].r0 + 1, bw = objs[i].c1 - objs[i].c0 + 1;
            if (bh >= 3 && bw >= 3 && objs[i].holes > 0) keep[i] = 1;
        }
        return;
    }
    if (fmode == 4 || fmode == 5) { /* unique_shape vs common_shape */
        ShapeSig sigs[128];
        int valid[128] = {0}, cnt[128] = {0}, best_cnt = 0;
        for (int i = 0; i < n_objs; i++) valid[i] = compute_d4_shape_sig(g, &objs[i], &sigs[i]);
        for (int i = 0; i < n_objs; i++) {
            if (!valid[i]) continue;
            for (int j = 0; j < n_objs; j++) if (valid[j] && shapesig_eq(&sigs[i], &sigs[j])) cnt[i]++;
            if (cnt[i] > best_cnt) best_cnt = cnt[i];
        }
        for (int i = 0; i < n_objs; i++) {
            if (!valid[i]) continue;
            if (fmode == 4 && cnt[i] == 1) keep[i] = 1;
            if (fmode == 5 && best_cnt > 1 && cnt[i] == best_cnt) keep[i] = 1;
        }
        return;
    }
    if (fmode == 6 || fmode == 7) { /* touches_border vs interior */
        for (int i = 0; i < n_objs; i++) {
            int tb = (objs[i].r0 == 0 || objs[i].c0 == 0 || objs[i].r1 == h - 1 || objs[i].c1 == w - 1);
            keep[i] = (fmode == 6) ? (uint8_t)tb : (uint8_t)(!tb);
        }
        return;
    }
    if (fmode == 8 || fmode == 9) { /* largest vs smallest area */
        int ext = objs[0].n_cells;
        for (int i = 1; i < n_objs; i++) {
            if (fmode == 8 && objs[i].n_cells > ext) ext = objs[i].n_cells;
            if (fmode == 9 && objs[i].n_cells < ext) ext = objs[i].n_cells;
        }
        for (int i = 0; i < n_objs; i++) if (objs[i].n_cells == ext) keep[i] = 1;
        return;
    }
    if (fmode == 10) { /* unique color */
        int cc[10] = {0};
        for (int i = 0; i < n_objs; i++) if (objs[i].color < 10) cc[objs[i].color]++;
        for (int i = 0; i < n_objs; i++) if (objs[i].color < 10 && cc[objs[i].color] == 1) keep[i] = 1;
    }
}

static int evo_eval_prog(
    const Grid *in, Grid *out, int diag, int sc, int fmode, int xmode, int proj_tight
) {
    int h = in->h, w = in->w;
    uint8_t bg = g_bg(in);
    ObjInfo objs[128];
    int n_objs = extract_objs_cfg(in, diag, sc, objs);
    if (n_objs == 0) return 0;
    uint8_t keep[128];
    evo_filter_objs(in, objs, n_objs, fmode, keep);

    ObjInfo kept[128];
    int nk = 0;
    for (int i = 0; i < n_objs; i++) if (keep[i]) kept[nk++] = objs[i];
    if (nk == 0) return 0;

    Grid work;
    work.h = h; work.w = w;
    memset(work.c, bg, (size_t)(h * w));

    if (xmode == 0) { /* identity */
        for (int i = 0; i < nk; i++) {
            for (int m = 0; m < kept[i].n_cells; m++) work.c[kept[i].cells[m]] = in->c[kept[i].cells[m]];
        }
    } else if (xmode >= 1 && xmode <= 4) { /* rigid gravity d/u/l/r */
        int dr = (xmode == 1) ? 1 : ((xmode == 2) ? -1 : 0);
        int dc = (xmode == 3) ? -1 : ((xmode == 4) ? 1 : 0);
        int order[128];
        for (int i = 0; i < nk; i++) order[i] = i;
        for (int i = 0; i < nk; i++) for (int j = i + 1; j < nk; j++) {
            int ki = (dr == 1) ? -kept[order[i]].r1 : ((dr == -1) ? kept[order[i]].r0 : ((dc == 1) ? -kept[order[i]].c1 : kept[order[i]].c0));
            int kj = (dr == 1) ? -kept[order[j]].r1 : ((dr == -1) ? kept[order[j]].r0 : ((dc == 1) ? -kept[order[j]].c1 : kept[order[j]].c0));
            if (kj < ki) { int tmp = order[i]; order[i] = order[j]; order[j] = tmp; }
        }
        uint8_t occ[MAX_CELLS] = {0};
        for (int oi = 0; oi < nk; oi++) {
            const ObjInfo *o = &kept[order[oi]];
            int step = 0;
            while (step < MAX_DIM) {
                int ok_s = 1;
                for (int m = 0; m < o->n_cells; m++) {
                    int nr = (o->cells[m] / w) + dr * (step + 1);
                    int nc = (o->cells[m] % w) + dc * (step + 1);
                    if (nr < 0 || nr >= h || nc < 0 || nc >= w || occ[nr * w + nc]) { ok_s = 0; break; }
                }
                if (!ok_s) break;
                step++;
            }
            for (int m = 0; m < o->n_cells; m++) {
                int nr = (o->cells[m] / w) + dr * step;
                int nc = (o->cells[m] % w) + dc * step;
                occ[nr * w + nc] = 1;
                work.c[nr * w + nc] = in->c[o->cells[m]];
            }
        }
    } else if (xmode == 5 || xmode == 6) { /* recolor_to_largest / smallest */
        int best = 0;
        for (int i = 1; i < nk; i++) {
            if (xmode == 5 && kept[i].n_cells > kept[best].n_cells) best = i;
            if (xmode == 6 && kept[i].n_cells < kept[best].n_cells) best = i;
        }
        uint8_t tc = kept[best].color;
        for (int i = 0; i < nk; i++) {
            for (int m = 0; m < kept[i].n_cells; m++) work.c[kept[i].cells[m]] = tc;
        }
    } else if (xmode >= 7 && xmode <= 9) { /* per-object hollow_fill / mirror_h / rot180 */
        for (int i = 0; i < nk; i++) {
            int sh = kept[i].r1 - kept[i].r0 + 1, sw = kept[i].c1 - kept[i].c0 + 1;
            Grid sub, sub_out;
            sub.h = sh; sub.w = sw;
            memset(sub.c, bg, (size_t)(sh * sw));
            for (int m = 0; m < kept[i].n_cells; m++) {
                int ci = kept[i].cells[m];
                sub.c[(ci / w - kept[i].r0) * sw + (ci % w - kept[i].c0)] = in->c[ci];
            }
            int ok_s = 0;
            if (xmode == 7) ok_s = op_fill_enclosed_holes(&sub, &sub_out, 0);
            else if (xmode == 8) ok_s = op_d4_geom(&sub, &sub_out, 3);
            else ok_s = op_d4_geom(&sub, &sub_out, 1);
            if (ok_s && sub_out.h == sh && sub_out.w == sw) {
                for (int r = 0; r < sh; r++) for (int c = 0; c < sw; c++) {
                    if (sub_out.c[r * sw + c] != bg) work.c[(kept[i].r0 + r) * w + (kept[i].c0 + c)] = sub_out.c[r * sw + c];
                }
            } else {
                for (int m = 0; m < kept[i].n_cells; m++) work.c[kept[i].cells[m]] = in->c[kept[i].cells[m]];
            }
        }
    }

    if (!proj_tight) {
        *out = work;
        return 1;
    }
    int r0 = h, r1 = -1, c0 = w, c1 = -1;
    for (int r = 0; r < h; r++) {
        for (int c = 0; c < w; c++) {
            if (work.c[r * w + c] != bg) {
                if (r < r0) r0 = r;
                if (r > r1) r1 = r;
                if (c < c0) c0 = c;
                if (c > c1) c1 = c;
            }
        }
    }
    if (r1 < r0) return 0;
    out->h = r1 - r0 + 1; out->w = c1 - c0 + 1;
    for (int r = r0; r <= r1; r++) for (int c = c0; c <= c1; c++) {
        out->c[(r - r0) * out->w + (c - c0)] = work.c[r * w + c];
    }
    return 1;
}

static void run_evolutionary_partial_fitness_obj_search(ZTask *t) {
    if (t->n_sols >= MAX_SOLS) return;
    static const int cfgs[3][2] = {{0, 1}, {1, 1}, {1, 0}};
    /* 11 filters x 10 xforms x 2 projectors across 3 parsers, with partial-fitness beam for 2-step */
    typedef struct {
        Grid tr[MAX_PAIRS];
        Grid te[MAX_TEST];
        double fitness;
        int diag, sc;
        char name[NAME_STRIDE];
    } EvoSeed;
    EvoSeed top_seeds[6];
    int n_seeds = 0;

    double base_fit = 0.0;
    {
        int dim_ok = 1, m = 0, tot = 0;
        for (int k = 0; k < t->n_tr; k++) {
            if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { dim_ok = 0; break; }
            int sz = t->tr_in[k].h * t->tr_in[k].w;
            tot += sz;
            for (int i = 0; i < sz; i++) if (t->tr_in[k].c[i] == t->tr_out[k].c[i]) m++;
        }
        if (dim_ok && tot > 0) base_fit = (double)m / (double)tot;
    }

    for (int ci = 0; ci < 3 && t->n_sols < MAX_SOLS; ci++) {
        int diag = cfgs[ci][0], sc = cfgs[ci][1];
        for (int fmode = 0; fmode <= 10 && t->n_sols < MAX_SOLS; fmode++) {
            for (int xmode = 0; xmode <= 9 && t->n_sols < MAX_SOLS; xmode++) {
                if (now_ms() > t->deadline_ms) return;
                for (int proj = 0; proj <= 1 && t->n_sols < MAX_SOLS; proj++) {
                    if (proj == 0 && (t->tr_in[0].h != t->tr_out[0].h || t->tr_in[0].w != t->tr_out[0].w)) continue;
                    Grid tr_p[MAX_PAIRS];
                    int ok = 1;
                    for (int k = 0; k < t->n_tr; k++) {
                        if (!evo_eval_prog(&t->tr_in[k], &tr_p[k], diag, sc, fmode, xmode, proj) ||
                            tr_p[k].h != t->tr_out[k].h || tr_p[k].w != t->tr_out[k].w) {
                            ok = 0; break;
                        }
                    }
                    if (!ok) continue;
                    int cmap[10], used_map = 0;
                    if (check_with_color_map(tr_p, t->tr_out, t->n_tr, cmap, &used_map)) {
                        Grid te_p[MAX_TEST];
                        int te_ok = 1;
                        for (int k = 0; k < t->n_te; k++) {
                            if (!evo_eval_prog(&t->te_in[k], &te_p[k], diag, sc, fmode, xmode, proj) || !g_valid(&te_p[k])) {
                                te_ok = 0; break;
                            }
                            if (used_map) apply_cmap(&te_p[k], cmap);
                        }
                        if (te_ok) {
                            char nm[NAME_STRIDE];
                            snprintf(nm, NAME_STRIDE, "c11_evo_%d%d_f%d_x%d_p%d%s", diag, sc, fmode, xmode, proj, used_map ? "+cmap" : "");
                            record_sol(t, nm, 3 + (used_map ? 2 : 0), te_p);
                            if (t->n_sols >= MAX_SOLS) return;
                        }
                    } else if (proj == 0) {
                        /* Partial-fitness seed retention for step-2 co-evolution */
                        int mc = 0, tc = 0;
                        for (int k = 0; k < t->n_tr; k++) {
                            int sz = tr_p[k].h * tr_p[k].w;
                            tc += sz;
                            for (int i = 0; i < sz; i++) if (tr_p[k].c[i] == t->tr_out[k].c[i]) mc++;
                        }
                        double fit = tc > 0 ? ((double)mc / (double)tc) : 0.0;
                        if (fit > base_fit + 0.03 && fit >= 0.45) {
                            Grid te_s[MAX_TEST];
                            int te_ok = 1;
                            for (int k = 0; k < t->n_te; k++) {
                                if (!evo_eval_prog(&t->te_in[k], &te_s[k], diag, sc, fmode, xmode, proj)) { te_ok = 0; break; }
                            }
                            if (te_ok) {
                                int ins = (n_seeds < 6) ? n_seeds++ : 5;
                                if (ins == 5 && fit <= top_seeds[5].fitness) { /* skip */ }
                                else {
                                    for (int k = 0; k < t->n_tr; k++) top_seeds[ins].tr[k] = tr_p[k];
                                    for (int k = 0; k < t->n_te; k++) top_seeds[ins].te[k] = te_s[k];
                                    top_seeds[ins].fitness = fit;
                                    top_seeds[ins].diag = diag;
                                    top_seeds[ins].sc = sc;
                                    snprintf(top_seeds[ins].name, NAME_STRIDE, "evo_%d%d_f%d_x%d", diag, sc, fmode, xmode);
                                    for (int j = ins; j > 0 && top_seeds[j].fitness > top_seeds[j - 1].fitness; j--) {
                                        EvoSeed tmp = top_seeds[j - 1]; top_seeds[j - 1] = top_seeds[j]; top_seeds[j] = tmp;
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    /* Step-2 partial-fitness refinement on top improving object states */
    for (int si = 0; si < n_seeds && t->n_sols < MAX_SOLS; si++) {
        for (int x2 = 1; x2 <= 9 && t->n_sols < MAX_SOLS; x2++) {
            for (int proj2 = 0; proj2 <= 1 && t->n_sols < MAX_SOLS; proj2++) {
                if (now_ms() > t->deadline_ms) return;
                Grid tr2[MAX_PAIRS];
                int ok = 1;
                for (int k = 0; k < t->n_tr; k++) {
                    if (!evo_eval_prog(&top_seeds[si].tr[k], &tr2[k], top_seeds[si].diag, top_seeds[si].sc, 0, x2, proj2) ||
                        tr2[k].h != t->tr_out[k].h || tr2[k].w != t->tr_out[k].w) {
                        ok = 0; break;
                    }
                }
                if (!ok) continue;
                int cmap[10], used_map = 0;
                if (check_with_color_map(tr2, t->tr_out, t->n_tr, cmap, &used_map)) {
                    Grid te2[MAX_TEST];
                    int te_ok = 1;
                    for (int k = 0; k < t->n_te; k++) {
                        if (!evo_eval_prog(&top_seeds[si].te[k], &te2[k], top_seeds[si].diag, top_seeds[si].sc, 0, x2, proj2)) {
                            te_ok = 0; break;
                        }
                        if (used_map) apply_cmap(&te2[k], cmap);
                    }
                    if (te_ok) {
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "c11_%.80s->x%d_p%d%s", top_seeds[si].name, x2, proj2, used_map ? "+cmap" : "");
                        record_sol(t, nm, 5 + (used_map ? 2 : 0), te2);
                    }
                }
            }
        }
    }
}

/* ---------- Bitboard Family 34: Universal Relational & Periodic Physics V2 ---------- */
static void run_universal_relational_physics_v2(ZTask *t) {
    if (t->n_tr <= 0 || t->n_sols >= MAX_SOLS) return;

    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }

    /* Sub-family A: Diagonal Periodicity (r+c)%P or (r-c)%P (P = 2..6) induced from bg/fg or training outputs */
    if (same_dim && t->n_sols < MAX_SOLS) {
        for (int sign = 0; sign < 2 && t->n_sols < MAX_SOLS; sign++) {
            for (int P = 2; P <= 6 && t->n_sols < MAX_SOLS; P++) {
                int ok = 1, any_chg = 0;
                Grid te_p[MAX_TEST];
                for (int pass = 0; pass < 2 && ok; pass++) {
                    int n_it = (pass == 0) ? t->n_tr : t->n_te;
                    for (int k = 0; k < n_it && ok; k++) {
                        const Grid *x = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                        int h = x->h, w = x->w;
                        uint8_t bg = g_bg(x);
                        int pat[6];
                        for (int p = 0; p < P; p++) pat[p] = -1;
                        for (int r = 0; r < h && ok; r++) {
                            for (int c = 0; c < w; c++) {
                                uint8_t v = x->c[r * w + c];
                                if (v == bg) continue;
                                int idx = sign ? ((r - c + 64 * P) % P) : ((r + c) % P);
                                if (pat[idx] == -1) pat[idx] = v;
                                else if (pat[idx] != v) { ok = 0; break; }
                            }
                        }
                        if (!ok) break;
                        for (int p = 0; p < P; p++) if (pat[p] == -1) { ok = 0; break; }
                        if (!ok) break;
                        Grid out;
                        out.h = h; out.w = w;
                        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                            int idx = sign ? ((r - c + 64 * P) % P) : ((r + c) % P);
                            out.c[r * w + c] = (uint8_t)pat[idx];
                        }
                        if (!g_eq(x, &out)) any_chg = 1;
                        if (pass == 0) {
                            if (!g_eq(&out, &t->tr_out[k])) { ok = 0; break; }
                        } else {
                            te_p[k] = out;
                        }
                    }
                }
                if (ok && any_chg) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "c11_diag_period_%d_%d", sign, P);
                    record_sol(t, nm, 3, te_p);
                }
            }
        }
    }

    /* Sub-family B: Sorted Object Area-Rank -> Target Color (up to 16 objects) */
    if (same_dim && t->n_sols < MAX_SOLS) {
        static const int cfgs[2][2] = {{0, 1}, {1, 1}};
        for (int ci = 0; ci < 2 && t->n_sols < MAX_SOLS; ci++) {
            int diag = cfgs[ci][0], sc = cfgs[ci][1];
            for (int desc = 0; desc <= 1 && t->n_sols < MAX_SOLS; desc++) {
                int rank_col[16];
                for (int r = 0; r < 16; r++) rank_col[r] = -1;
                int ok = 1, any_chg = 0;
                for (int k = 0; k < t->n_tr && ok; k++) {
                    const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
                    uint8_t bg = g_bg(x);
                    for (int p = 0; p < x->h * x->w; p++) {
                        if (x->c[p] == bg && y->c[p] != bg) { ok = 0; break; }
                    }
                    if (!ok) break;
                    ObjInfo objs[128];
                    int n_objs = extract_objs_cfg(x, diag, sc, objs);
                    if (n_objs < 2 || n_objs > 16) { ok = 0; break; }
                    int order[16];
                    for (int i = 0; i < n_objs; i++) order[i] = i;
                    for (int i = 0; i < n_objs; i++) {
                        for (int j = i + 1; j < n_objs; j++) {
                            int ai = objs[order[i]].n_cells, aj = objs[order[j]].n_cells;
                            int swap = desc ? (aj > ai) : (aj < ai);
                            if (swap) { int tmp = order[i]; order[i] = order[j]; order[j] = tmp; }
                        }
                    }
                    for (int rk = 0; rk < n_objs && ok; rk++) {
                        if (rk > 0 && objs[order[rk]].n_cells == objs[order[rk - 1]].n_cells) { ok = 0; break; }
                        const ObjInfo *o = &objs[order[rk]];
                        uint8_t yc0 = y->c[o->cells[0]];
                        for (int m = 1; m < o->n_cells; m++) {
                            if (y->c[o->cells[m]] != yc0) { ok = 0; break; }
                        }
                        if (!ok) break;
                        for (int m = 0; m < o->n_cells; m++) if (y->c[o->cells[m]] != x->c[o->cells[m]]) any_chg = 1;
                        if (rank_col[rk] == -1) rank_col[rk] = yc0;
                        else if (rank_col[rk] != yc0) { ok = 0; break; }
                    }
                }
                if (!ok || !any_chg) continue;
                Grid te_p[MAX_TEST];
                int te_ok = 1;
                for (int k = 0; k < t->n_te && te_ok; k++) {
                    const Grid *x = &t->te_in[k];
                    te_p[k] = *x;
                    ObjInfo objs[128];
                    int n_objs = extract_objs_cfg(x, diag, sc, objs);
                    if (n_objs > 16) { te_ok = 0; break; }
                    int order[16];
                    for (int i = 0; i < n_objs; i++) order[i] = i;
                    for (int i = 0; i < n_objs; i++) {
                        for (int j = i + 1; j < n_objs; j++) {
                            int ai = objs[order[i]].n_cells, aj = objs[order[j]].n_cells;
                            int swap = desc ? (aj > ai) : (aj < ai);
                            if (swap) { int tmp = order[i]; order[i] = order[j]; order[j] = tmp; }
                        }
                    }
                    for (int rk = 0; rk < n_objs; rk++) {
                        if (rank_col[rk] >= 0) {
                            const ObjInfo *o = &objs[order[rk]];
                            for (int m = 0; m < o->n_cells; m++) te_p[k].c[o->cells[m]] = (uint8_t)rank_col[rk];
                        }
                    }
                }
                if (te_ok) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "c11_area_rank_%d_%d", diag, desc);
                    record_sol(t, nm, 3, te_p);
                }
            }
        }
    }

    /* Sub-family C: Enclosed Interior Hole Area -> Fill Color */
    if (same_dim && t->n_sols < MAX_SOLS) {
        int areas[32];
        uint8_t acol[32];
        int n_map = 0, ok = 1, any_chg = 0;
        for (int k = 0; k < t->n_tr && ok; k++) {
            const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
            int h = x->h, w = x->w, n = h * w;
            uint8_t bg = g_bg(x);
            for (int p = 0; p < n; p++) {
                if (x->c[p] != bg && y->c[p] != x->c[p]) { ok = 0; break; }
            }
            if (!ok) break;
            uint8_t ext[MAX_CELLS] = {0};
            uint16_t q[MAX_CELLS];
            int qh = 0, qt = 0;
            for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                int idx = r * w + c;
                if ((r == 0 || r == h - 1 || c == 0 || c == w - 1) && x->c[idx] == bg && !ext[idx]) {
                    ext[idx] = 1; q[qt++] = (uint16_t)idx;
                }
            }
            while (qh < qt) {
                int cur = q[qh++], cr = cur / w, cc = cur % w;
                int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
                for (int d = 0; d < 4; d++) {
                    int nr = cr + dr[d], nc = cc + dc[d];
                    if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                    int ni = nr * w + nc;
                    if (!ext[ni] && x->c[ni] == bg) { ext[ni] = 1; q[qt++] = (uint16_t)ni; }
                }
            }
            uint8_t seen[MAX_CELLS] = {0};
            for (int i = 0; i < n && ok; i++) {
                if (x->c[i] != bg || ext[i]) {
                    if (y->c[i] != x->c[i]) { ok = 0; break; }
                    continue;
                }
                if (seen[i]) continue;
                int hq = 0, ht = 0;
                uint16_t hcells[MAX_CELLS];
                seen[i] = 1; hcells[ht++] = (uint16_t)i;
                while (hq < ht) {
                    int cur = hcells[hq++], cr = cur / w, cc = cur % w;
                    int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
                    for (int d = 0; d < 4; d++) {
                        int nr = cr + dr[d], nc = cc + dc[d];
                        if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                        int ni = nr * w + nc;
                        if (!seen[ni] && !ext[ni] && x->c[ni] == bg) { seen[ni] = 1; hcells[ht++] = (uint16_t)ni; }
                    }
                }
                uint8_t tc = y->c[hcells[0]];
                for (int m = 1; m < ht; m++) if (y->c[hcells[m]] != tc) { ok = 0; break; }
                if (!ok) break;
                if (tc != bg) any_chg = 1;
                int found = -1;
                for (int a = 0; a < n_map; a++) if (areas[a] == ht) { found = a; break; }
                if (found >= 0) { if (acol[found] != tc) { ok = 0; break; } }
                else if (n_map < 32) { areas[n_map] = ht; acol[n_map++] = tc; }
                else { ok = 0; break; }
            }
        }
        if (ok && any_chg && n_map > 0 && n_map <= 6) {
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) {
                const Grid *x = &t->te_in[k];
                te_p[k] = *x;
                int h = x->h, w = x->w, n = h * w;
                uint8_t bg = g_bg(x);
                uint8_t ext[MAX_CELLS] = {0};
                uint16_t q[MAX_CELLS];
                int qh = 0, qt = 0;
                for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                    int idx = r * w + c;
                    if ((r == 0 || r == h - 1 || c == 0 || c == w - 1) && x->c[idx] == bg && !ext[idx]) {
                        ext[idx] = 1; q[qt++] = (uint16_t)idx;
                    }
                }
                while (qh < qt) {
                    int cur = q[qh++], cr = cur / w, cc = cur % w;
                    int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
                    for (int d = 0; d < 4; d++) {
                        int nr = cr + dr[d], nc = cc + dc[d];
                        if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                        int ni = nr * w + nc;
                        if (!ext[ni] && x->c[ni] == bg) { ext[ni] = 1; q[qt++] = (uint16_t)ni; }
                    }
                }
                uint8_t seen[MAX_CELLS] = {0};
                for (int i = 0; i < n && te_ok; i++) {
                    if (x->c[i] != bg || ext[i] || seen[i]) continue;
                    int hq = 0, ht = 0;
                    uint16_t hcells[MAX_CELLS];
                    seen[i] = 1; hcells[ht++] = (uint16_t)i;
                    while (hq < ht) {
                        int cur = hcells[hq++], cr = cur / w, cc = cur % w;
                        int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
                        for (int d = 0; d < 4; d++) {
                            int nr = cr + dr[d], nc = cc + dc[d];
                            if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                            int ni = nr * w + nc;
                            if (!seen[ni] && !ext[ni] && x->c[ni] == bg) { seen[ni] = 1; hcells[ht++] = (uint16_t)ni; }
                        }
                    }
                    int matched_a = 0;
                    for (int a = 0; a < n_map; a++) {
                        if (areas[a] == ht) {
                            for (int m = 0; m < ht; m++) te_p[k].c[hcells[m]] = acol[a];
                            matched_a = 1;
                            break;
                        }
                    }
                    if (!matched_a) { te_ok = 0; break; }
                }
            }
            if (te_ok) record_sol(t, "c11_hole_area_fill", 3, te_p);
        }
    }

    /* Sub-family D: Color-Anchored Contact Snap (any unique static anchor color) */
    if (same_dim && t->n_sols < MAX_SOLS) {
        const Grid *x0 = &t->tr_in[0];
        uint8_t bg0 = g_bg(x0);
        for (int acol = 0; acol < 10 && t->n_sols < MAX_SOLS; acol++) {
            if (acol == bg0) continue;
            int has_a = 0, static_a = 1;
            for (int i = 0; i < x0->h * x0->w; i++) {
                if (x0->c[i] == acol) {
                    has_a = 1;
                    if (t->tr_out[0].c[i] != acol) { static_a = 0; break; }
                }
            }
            if (!has_a || !static_a) continue;
            int ok = 1, any_chg = 0;
            Grid te_p[MAX_TEST];
            for (int pass = 0; pass < 2 && ok; pass++) {
                int n_it = (pass == 0) ? t->n_tr : t->n_te;
                for (int k = 0; k < n_it && ok; k++) {
                    const Grid *x = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                    int h = x->h, w = x->w;
                    uint8_t bg = g_bg(x);
                    int ar0 = h, ar1 = -1, ac0 = w, ac1 = -1;
                    uint8_t anc_mask[MAX_CELLS] = {0};
                    for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                        if (x->c[r * w + c] == acol) {
                            anc_mask[r * w + c] = 1;
                            if (r < ar0) ar0 = r;
                            if (r > ar1) ar1 = r;
                            if (c < ac0) ac0 = c;
                            if (c > ac1) ac1 = c;
                        }
                    }
                    if (ar1 < ar0) { ok = 0; break; }
                    Grid out;
                    out.h = h; out.w = w;
                    memset(out.c, bg, (size_t)(h * w));
                    for (int i = 0; i < h * w; i++) if (anc_mask[i]) out.c[i] = (uint8_t)acol;
                    ObjInfo objs[128];
                    int n_objs = extract_objs_cfg(x, 0, 1, objs);
                    int acr = ar0 + ar1, acc = ac0 + ac1;
                    for (int i = 0; i < n_objs && ok; i++) {
                        if (objs[i].color == acol) continue;
                        int cr = objs[i].r0 + objs[i].r1, cc = objs[i].c0 + objs[i].c1;
                        int dr = 0, dc = 0;
                        if (abs(acr - cr) >= abs(acc - cc)) dr = (acr > cr) ? 1 : ((acr < cr) ? -1 : 0);
                        else dc = (acc > cc) ? 1 : ((acc < cc) ? -1 : 0);
                        if (dr == 0 && dc == 0) { ok = 0; break; }
                        int step = 0;
                        while (step < 32) {
                            int adj = 0, next_bad = 0;
                            for (int m = 0; m < objs[i].n_cells; m++) {
                                int r = (objs[i].cells[m] / w) + step * dr;
                                int c = (objs[i].cells[m] % w) + step * dc;
                                if ((r > 0 && anc_mask[(r - 1) * w + c]) ||
                                    (r + 1 < h && anc_mask[(r + 1) * w + c]) ||
                                    (c > 0 && anc_mask[r * w + (c - 1)]) ||
                                    (c + 1 < w && anc_mask[r * w + (c + 1)])) { adj = 1; break; }
                                int nr = r + dr, nc = c + dc;
                                if (nr < 0 || nr >= h || nc < 0 || nc >= w || anc_mask[nr * w + nc]) { next_bad = 1; break; }
                            }
                            if (adj || next_bad) break;
                            step++;
                        }
                        if (step > 0) any_chg = 1;
                        for (int m = 0; m < objs[i].n_cells; m++) {
                            int r = (objs[i].cells[m] / w) + step * dr;
                            int c = (objs[i].cells[m] % w) + step * dc;
                            if (r < 0 || r >= h || c < 0 || c >= w || out.c[r * w + c] != bg) { ok = 0; break; }
                            out.c[r * w + c] = x->c[objs[i].cells[m]];
                        }
                    }
                    if (!ok) break;
                    if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) { ok = 0; break; } }
                    else te_p[k] = out;
                }
            }
            if (ok && any_chg) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_color_snap_%d", acol);
                record_sol(t, nm, 3, te_p);
            }
        }
    }

    /* Sub-family E: Minimal 2D Periodic Extension to Output Shape (even non-integer multiples like 6x3->9x3) */
    if (!same_dim && t->n_sols < MAX_SOLS) {
        int ratio_ok = 1;
        int dr_add = t->tr_out[0].h - t->tr_in[0].h;
        int dc_add = t->tr_out[0].w - t->tr_in[0].w;
        int fixed_out = 1;
        for (int k = 0; k < t->n_tr; k++) {
            if (t->tr_out[k].h != t->tr_out[0].h || t->tr_out[k].w != t->tr_out[0].w) fixed_out = 0;
            if (t->tr_out[k].h - t->tr_in[k].h != dr_add || t->tr_out[k].w - t->tr_in[k].w != dc_add) ratio_ok = 0;
        }
        if ((fixed_out || ratio_ok) && t->n_tr > 0 && t->n_tr <= MAX_PAIRS) {
            Grid tr_p[MAX_PAIRS];
            memset(tr_p, 0, sizeof(tr_p));
            int ok = 1;
            for (int k = 0; k < t->n_tr && ok; k++) {
                const Grid *x = &t->tr_in[k];
                int hi = x->h, wi = x->w;
                int ho = t->tr_out[k].h, wo = t->tr_out[k].w;
                if (ho < hi && wo < wi) { ok = 0; break; }
                int pr = hi, pc = wi;
                for (int rper = 1; rper <= hi; rper++) {
                    int tok = 1;
                    for (int r = rper; r < hi && tok; r++) for (int c = 0; c < wi; c++) {
                        if (x->c[r * wi + c] != x->c[(r % rper) * wi + c]) { tok = 0; break; }
                    }
                    if (tok) { pr = rper; break; }
                }
                for (int cper = 1; cper <= wi; cper++) {
                    int tok = 1;
                    for (int r = 0; r < hi && tok; r++) for (int c = cper; c < wi; c++) {
                        if (x->c[r * wi + c] != x->c[r * wi + (c % cper)]) { tok = 0; break; }
                    }
                    if (tok) { pc = cper; break; }
                }
                if (pr == hi && pc == wi && ho > hi && wo > wi) {
                    /* Still allow whole-grid wraparound if ho or wo extends */
                }
                tr_p[k].h = ho; tr_p[k].w = wo;
                for (int r = 0; r < ho; r++) for (int c = 0; c < wo; c++) {
                    tr_p[k].c[r * wo + c] = x->c[(r % pr) * wi + (c % pc)];
                }
            }
            int cmap[10], used_map = 0;
            if (ok && check_with_color_map(tr_p, t->tr_out, t->n_tr, cmap, &used_map)) {
                Grid te_p[MAX_TEST];
                for (int k = 0; k < t->n_te; k++) {
                    const Grid *x = &t->te_in[k];
                    int hi = x->h, wi = x->w;
                    int ho = fixed_out ? t->tr_out[0].h : (hi + dr_add);
                    int wo = fixed_out ? t->tr_out[0].w : (wi + dc_add);
                    if (ho < 1 || ho > MAX_DIM || wo < 1 || wo > MAX_DIM) { ok = 0; break; }
                    int pr = hi, pc = wi;
                    for (int rper = 1; rper <= hi; rper++) {
                        int tok = 1;
                        for (int r = rper; r < hi && tok; r++) for (int c = 0; c < wi; c++) {
                            if (x->c[r * wi + c] != x->c[(r % rper) * wi + c]) { tok = 0; break; }
                        }
                        if (tok) { pr = rper; break; }
                    }
                    for (int cper = 1; cper <= wi; cper++) {
                        int tok = 1;
                        for (int r = 0; r < hi && tok; r++) for (int c = cper; c < wi; c++) {
                            if (x->c[r * wi + c] != x->c[r * wi + (c % cper)]) { tok = 0; break; }
                        }
                        if (tok) { pc = cper; break; }
                    }
                    te_p[k].h = ho; te_p[k].w = wo;
                    for (int r = 0; r < ho; r++) for (int c = 0; c < wo; c++) {
                        te_p[k].c[r * wo + c] = x->c[(r % pr) * wi + (c % pc)];
                    }
                    if (used_map) apply_cmap(&te_p[k], cmap);
                }
                if (ok) record_sol(t, used_map ? "c11_period_extend+cmap" : "c11_period_extend", 3 + (used_map ? 2 : 0), te_p);
            }
        }
    }

    /* Sub-family F: Alternating Mirror Tiling (2x2 or 3x3 with odd-row H-flip / odd-col V-flip / checkerboard) */
    if (!same_dim && t->n_sols < MAX_SOLS) {
        int kh = t->tr_out[0].h / (t->tr_in[0].h > 0 ? t->tr_in[0].h : 1);
        int kw = t->tr_out[0].w / (t->tr_in[0].w > 0 ? t->tr_in[0].w : 1);
        int mul_ok = (kh >= 2 && kh <= 4 && kw >= 2 && kw <= 4);
        for (int k = 0; k < t->n_tr && mul_ok; k++) {
            if (t->tr_out[k].h != t->tr_in[k].h * kh || t->tr_out[k].w != t->tr_in[k].w * kw) mul_ok = 0;
        }
        if (mul_ok) {
            for (int tmode = 0; tmode < 4 && t->n_sols < MAX_SOLS; tmode++) {
                /* 0: odd tile row flip_h; 1: odd tile col flip_v; 2: odd row flip_v; 3: checkerboard flip_hv */
                int ok = 1;
                Grid te_p[MAX_TEST];
                for (int pass = 0; pass < 2 && ok; pass++) {
                    int n_it = (pass == 0) ? t->n_tr : t->n_te;
                    for (int k = 0; k < n_it && ok; k++) {
                        const Grid *x = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                        int hi = x->h, wi = x->w;
                        if (hi * kh > MAX_DIM || wi * kw > MAX_DIM) { ok = 0; break; }
                        Grid out;
                        out.h = hi * kh; out.w = wi * kw;
                        for (int tr = 0; tr < kh; tr++) for (int tc = 0; tc < kw; tc++) {
                            int fh = (tmode == 0 && (tr & 1)) || (tmode == 3 && ((tr + tc) & 1));
                            int fv = (tmode == 1 && (tc & 1)) || (tmode == 2 && (tr & 1)) || (tmode == 3 && ((tr + tc) & 1));
                            for (int r = 0; r < hi; r++) for (int c = 0; c < wi; c++) {
                                int sr = fv ? (hi - 1 - r) : r;
                                int sc = fh ? (wi - 1 - c) : c;
                                out.c[(tr * hi + r) * out.w + (tc * wi + c)] = x->c[sr * wi + sc];
                            }
                        }
                        if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) { ok = 0; break; } }
                        else te_p[k] = out;
                    }
                }
                if (ok) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "c11_alt_mirror_tile_%dx%d_%d", kh, kw, tmode);
                    record_sol(t, nm, 3, te_p);
                }
            }
        }
    }
}

/* ---------- Bitboard Family 35: Residual-Guided Partial-Program Refiner & Contextual Object Branching ---------- */
static int op_identity_copy(const Grid *in, Grid *out, int param) {
    (void)param;
    *out = *in;
    return 1;
}

static void run_residual_guided_refiner_v1(ZTask *t) {
    if (t->n_tr <= 0 || t->n_sols >= MAX_SOLS || now_ms() >= t->deadline_ms) return;
    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }
    if (!same_dim) return;

    /* Part A: Partial-Credit Base Sweep + Residual Refiner (2D `(in_c, pred_c)->out_c` table or 2nd-stage op) */
    typedef struct {
        const char *name;
        SingleGridOp fn;
        int arg;
    } BaseCand;
    static const BaseCand bases[] = {
        {"id", op_identity_copy, 0},
        {"rot90", op_d4_geom, 0},
        {"rot180", op_d4_geom, 1},
        {"rot270", op_d4_geom, 2},
        {"flip_h", op_d4_geom, 3},
        {"flip_v", op_d4_geom, 4},
        {"transpose", op_d4_geom, 5},
        {"grav_d", op_geom_and_gravity, 4},
        {"grav_u", op_geom_and_gravity, 5},
        {"grav_r", op_geom_and_gravity, 6},
        {"grav_l", op_geom_and_gravity, 7},
        {"bbox_bg", op_bbox_fill, 0},
        {"bbox_same", op_bbox_fill, 1},
        {"holes_enc", op_fill_enclosed_holes, 0},
        {"conn_h", op_connect_same_color, 0},
        {"conn_v", op_connect_same_color, 1},
        {"conn_hv", op_connect_same_color, 2},
        {"denoise0", op_denoise_and_rays, 0},
        {"ray1", op_denoise_and_rays, 1},
        {"sym_h", op_symmetry_complete, 1},
        {"sym_v", op_symmetry_complete, 2},
        {"sym_hv", op_symmetry_complete, 3},
    };
    enum { N_BASES = (int)(sizeof(bases) / sizeof(bases[0])), TOP_K = 6 };
    int top_idx[TOP_K];
    double top_score[TOP_K];
    int n_top = 0;

    for (int bi = 0; bi < N_BASES && now_ms() < t->deadline_ms; bi++) {
        int tot = 0, match = 0;
        for (int k = 0; k < t->n_tr; k++) {
            Grid p;
            if (!bases[bi].fn(&t->tr_in[k], &p, bases[bi].arg)) { tot = 0; break; }
            if (p.h != t->tr_out[k].h || p.w != t->tr_out[k].w) { tot = 0; break; }
            int sz = p.h * p.w;
            tot += sz;
            for (int i = 0; i < sz; i++) if (p.c[i] == t->tr_out[k].c[i]) match++;
        }
        if (tot == 0 || match == tot) continue;
        double acc = (double)match / (double)tot;
        if (acc < 0.55) continue;
        int pos = n_top;
        if (n_top < TOP_K) n_top++;
        else if (acc <= top_score[TOP_K - 1]) continue;
        else pos = TOP_K - 1;
        while (pos > 0 && acc > top_score[pos - 1]) {
            top_score[pos] = top_score[pos - 1];
            top_idx[pos] = top_idx[pos - 1];
            pos--;
        }
        top_score[pos] = acc;
        top_idx[pos] = bi;
    }

    for (int ti = 0; ti < n_top && t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms; ti++) {
        const BaseCand *bc = &bases[top_idx[ti]];
        Grid tr_p[MAX_PAIRS];
        int p_ok = 1;
        for (int k = 0; k < t->n_tr; k++) {
            if (!bc->fn(&t->tr_in[k], &tr_p[k], bc->arg)) { p_ok = 0; break; }
        }
        if (!p_ok) continue;

        /* Refiner 1: Joint `(in_c, pred_c) -> out_c` 10x10 residual rule (strict MDL: acc>=0.70, <=4 changed rules, >=2 cells support each) */
        int tbl[100];
        int tbl_cnt[100];
        for (int j = 0; j < 100; j++) { tbl[j] = -1; tbl_cnt[j] = 0; }
        int tok = (top_score[ti] >= 0.70) ? 1 : 0;
        for (int k = 0; k < t->n_tr && tok; k++) {
            int sz = tr_p[k].h * tr_p[k].w;
            for (int i = 0; i < sz; i++) {
                uint8_t ic = t->tr_in[k].c[i], pc = tr_p[k].c[i], oc = t->tr_out[k].c[i];
                if (ic >= 10 || pc >= 10 || oc >= 10) { tok = 0; break; }
                int key = (int)ic * 10 + (int)pc;
                if (tbl[key] == -1) { tbl[key] = oc; tbl_cnt[key] = 1; }
                else if (tbl[key] != oc) { tok = 0; break; }
                else { tbl_cnt[key]++; }
            }
        }
        if (tok) {
            int n_changed_rules = 0;
            for (int j = 0; j < 100; j++) {
                if (tbl[j] >= 0 && tbl[j] != (j % 10)) {
                    n_changed_rules++;
                    if (tbl_cnt[j] < 2) { tok = 0; break; }
                }
            }
            if (n_changed_rules > 4) tok = 0;
        }
        if (tok) {
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) {
                Grid gp;
                if (!bc->fn(&t->te_in[k], &gp, bc->arg) || gp.h != t->te_in[k].h || gp.w != t->te_in[k].w) { te_ok = 0; break; }
                te_p[k] = gp;
                int sz = gp.h * gp.w;
                for (int i = 0; i < sz; i++) {
                    uint8_t ic = t->te_in[k].c[i], pc = gp.c[i];
                    if (ic >= 10 || pc >= 10) { te_ok = 0; break; }
                    int v = tbl[(int)ic * 10 + (int)pc];
                    te_p[k].c[i] = (v >= 0) ? (uint8_t)v : pc;
                }
            }
            if (te_ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_res_tbl_%s", bc->name);
                record_sol(t, nm, 4, te_p);
            }
        }

        /* Refiner 2: Second-stage structural repair on partial prediction */
        if (t->n_sols < MAX_SOLS) {
            static const BaseCand stage2[] = {
                {"holes_enc", op_fill_enclosed_holes, 0},
                {"bbox_bg", op_bbox_fill, 0},
                {"bbox_same", op_bbox_fill, 1},
                {"conn_h", op_connect_same_color, 0},
                {"conn_v", op_connect_same_color, 1},
                {"grav_d", op_geom_and_gravity, 4},
                {"sym_h", op_symmetry_complete, 1},
                {"sym_v", op_symmetry_complete, 2},
                {"sym_hv", op_symmetry_complete, 3},
                {"denoise0", op_denoise_and_rays, 0},
                {"flip_h", op_d4_geom, 3},
                {"flip_v", op_d4_geom, 4},
            };
            for (int s2 = 0; s2 < (int)(sizeof(stage2) / sizeof(stage2[0])) && t->n_sols < MAX_SOLS; s2++) {
                if (strcmp(bc->name, stage2[s2].name) == 0) continue;
                int s2_ok = 1;
                for (int k = 0; k < t->n_tr && s2_ok; k++) {
                    Grid g2;
                    if (!stage2[s2].fn(&tr_p[k], &g2, stage2[s2].arg) || !g_eq(&g2, &t->tr_out[k])) s2_ok = 0;
                }
                if (s2_ok) {
                    Grid te_p[MAX_TEST];
                    int te_ok = 1;
                    for (int k = 0; k < t->n_te && te_ok; k++) {
                        Grid g1;
                        if (!bc->fn(&t->te_in[k], &g1, bc->arg) || !stage2[s2].fn(&g1, &te_p[k], stage2[s2].arg)) te_ok = 0;
                    }
                    if (te_ok) {
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "c11_res2_%s+%s", bc->name, stage2[s2].name);
                        record_sol(t, nm, 4, te_p);
                    }
                }
            }
        }
    }

    /* Part B: Contextual Object-Predicate Conditional Transform (op_true vs op_false) */
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        static const int cfgs[2][2] = {{0, 1}, {1, 1}};
        for (int ci = 0; ci < 2 && t->n_sols < MAX_SOLS; ci++) {
            int diag = cfgs[ci][0], sc = cfgs[ci][1];
            for (int pred = 0; pred < 6 && t->n_sols < MAX_SOLS; pred++) {
                /* Action per branch b in {0,1}: -1=unassigned, 0=keep, 1=erase, 2..11=recolor(c-2), 12=fill_bbox_own, 13=outline_only */
                int branch_act[2] = {-1, -1};
                int ok = 1, any_chg = 0;
                for (int k = 0; k < t->n_tr && ok; k++) {
                    const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
                    int h = x->h, w = x->w;
                    uint8_t bg = g_bg(x);
                    ObjInfo objs[128];
                    int n_objs = extract_objs_cfg(x, diag, sc, objs);
                    if (n_objs < 2) { ok = 0; break; }
                    int min_a = 1000, max_a = -1, col_cnt[10] = {0}, min_col = -1, min_cc = 10000;
                    for (int i = 0; i < n_objs; i++) {
                        if (objs[i].n_cells < min_a) min_a = objs[i].n_cells;
                        if (objs[i].n_cells > max_a) max_a = objs[i].n_cells;
                        if (objs[i].color < 10) col_cnt[objs[i].color] += objs[i].n_cells;
                    }
                    for (int c = 0; c < 10; c++) {
                        if (c != bg && col_cnt[c] > 0 && col_cnt[c] < min_cc) { min_cc = col_cnt[c]; min_col = c; }
                    }
                    Grid sim;
                    sim.h = h; sim.w = w;
                    memset(sim.c, bg, (size_t)(h * w));
                    for (int i = 0; i < n_objs && ok; i++) {
                        const ObjInfo *o = &objs[i];
                        int bv = 0;
                        if (pred == 0) bv = (o->n_cells == 1);
                        else if (pred == 1) bv = (o->n_cells == min_a);
                        else if (pred == 2) bv = (o->n_cells == max_a);
                        else if (pred == 3) bv = (o->r0 == 0 || o->r1 == h - 1 || o->c0 == 0 || o->c1 == w - 1);
                        else if (pred == 4) bv = (o->color == min_col);
                        else bv = (o->n_cells == (o->r1 - o->r0 + 1) * (o->c1 - o->c0 + 1));

                        /* Detect which action transforms object o into y */
                        int act = -1;
                        int all_bg = 1, all_keep = 1, uni_col = y->c[o->cells[0]];
                        for (int m = 0; m < o->n_cells; m++) {
                            int idx = o->cells[m];
                            if (y->c[idx] != bg) all_bg = 0;
                            if (y->c[idx] != x->c[idx]) all_keep = 0;
                            if (y->c[idx] != uni_col) uni_col = -1;
                        }
                        if (all_keep) act = 0;
                        else if (all_bg) act = 1;
                        else if (uni_col >= 0 && uni_col < 10) act = 2 + uni_col;
                        else {
                            /* Check outline_only (13) or fill_bbox_own (12) */
                            int out_ok = 1;
                            for (int m = 0; m < o->n_cells; m++) {
                                int idx = o->cells[m], r = idx / w, c = idx % w;
                                int border = (r == o->r0 || r == o->r1 || c == o->c0 || c == o->c1);
                                uint8_t exp_c = border ? o->color : bg;
                                if (y->c[idx] != exp_c) { out_ok = 0; break; }
                            }
                            if (out_ok) act = 13;
                        }
                        if (act == -1) {
                            /* Check fill_bbox_own (12) */
                            int fb_ok = 1;
                            for (int r = o->r0; r <= o->r1 && fb_ok; r++) for (int c = o->c0; c <= o->c1; c++) {
                                if (y->c[r * w + c] != o->color) { fb_ok = 0; break; }
                            }
                            if (fb_ok) act = 12;
                        }
                        if (act == -1) { ok = 0; break; }
                        if (branch_act[bv] == -1) branch_act[bv] = act;
                        else if (branch_act[bv] != act) { ok = 0; break; }

                        /* Paint simulated object into sim */
                        if (act == 0) {
                            for (int m = 0; m < o->n_cells; m++) sim.c[o->cells[m]] = x->c[o->cells[m]];
                        } else if (act >= 2 && act <= 11) {
                            for (int m = 0; m < o->n_cells; m++) sim.c[o->cells[m]] = (uint8_t)(act - 2);
                        } else if (act == 12) {
                            for (int r = o->r0; r <= o->r1; r++) for (int c = o->c0; c <= o->c1; c++) sim.c[r * w + c] = o->color;
                        } else if (act == 13) {
                            for (int m = 0; m < o->n_cells; m++) {
                                int idx = o->cells[m], r = idx / w, c = idx % w;
                                if (r == o->r0 || r == o->r1 || c == o->c0 || c == o->c1) sim.c[idx] = o->color;
                            }
                        }
                    }
                    if (!ok || !g_eq(&sim, y)) { ok = 0; break; }
                    if (!g_eq(x, &sim)) any_chg = 1;
                }
                if (ok && any_chg && branch_act[0] >= 0 && branch_act[1] >= 0 && branch_act[0] != branch_act[1]) {
                    Grid te_p[MAX_TEST];
                    int te_ok = 1;
                    for (int k = 0; k < t->n_te && te_ok; k++) {
                        const Grid *x = &t->te_in[k];
                        int h = x->h, w = x->w;
                        uint8_t bg = g_bg(x);
                        ObjInfo objs[128];
                        int n_objs = extract_objs_cfg(x, diag, sc, objs);
                        int min_a = 1000, max_a = -1, col_cnt[10] = {0}, min_col = -1, min_cc = 10000;
                        for (int i = 0; i < n_objs; i++) {
                            if (objs[i].n_cells < min_a) min_a = objs[i].n_cells;
                            if (objs[i].n_cells > max_a) max_a = objs[i].n_cells;
                            if (objs[i].color < 10) col_cnt[objs[i].color] += objs[i].n_cells;
                        }
                        for (int c = 0; c < 10; c++) {
                            if (c != bg && col_cnt[c] > 0 && col_cnt[c] < min_cc) { min_cc = col_cnt[c]; min_col = c; }
                        }
                        te_p[k].h = h; te_p[k].w = w;
                        memset(te_p[k].c, bg, (size_t)(h * w));
                        for (int i = 0; i < n_objs; i++) {
                            const ObjInfo *o = &objs[i];
                            int bv = 0;
                            if (pred == 0) bv = (o->n_cells == 1);
                            else if (pred == 1) bv = (o->n_cells == min_a);
                            else if (pred == 2) bv = (o->n_cells == max_a);
                            else if (pred == 3) bv = (o->r0 == 0 || o->r1 == h - 1 || o->c0 == 0 || o->c1 == w - 1);
                            else if (pred == 4) bv = (o->color == min_col);
                            else bv = (o->n_cells == (o->r1 - o->r0 + 1) * (o->c1 - o->c0 + 1));
                            int act = branch_act[bv];
                            if (act == 0) {
                                for (int m = 0; m < o->n_cells; m++) te_p[k].c[o->cells[m]] = x->c[o->cells[m]];
                            } else if (act >= 2 && act <= 11) {
                                for (int m = 0; m < o->n_cells; m++) te_p[k].c[o->cells[m]] = (uint8_t)(act - 2);
                            } else if (act == 12) {
                                for (int r = o->r0; r <= o->r1; r++) for (int c = o->c0; c <= o->c1; c++) te_p[k].c[r * w + c] = o->color;
                            } else if (act == 13) {
                                for (int m = 0; m < o->n_cells; m++) {
                                    int idx = o->cells[m], r = idx / w, c = idx % w;
                                    if (r == o->r0 || r == o->r1 || c == o->c0 || c == o->c1) te_p[k].c[idx] = o->color;
                                }
                            }
                        }
                    }
                    if (te_ok) {
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "c11_ctx_obj_%d_%d_%d_%d", diag, pred, branch_act[0], branch_act[1]);
                        record_sol(t, nm, 4, te_p);
                    }
                }
            }
        }
    }
}

/* ---------- Bitboard Family 36: TRM Recursive Residual Loop + 2-Stage Diff-Dim Extract-Refine + Divider Matrix ---------- */
static int op_bbox_crop_fg(const Grid *in, Grid *out, int param) {
    (void)param;
    int h = in->h, w = in->w;
    uint8_t bg = g_bg(in);
    int r0 = h, r1 = -1, c0 = w, c1 = -1;
    for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
        if (in->c[r * w + c] != bg) {
            if (r < r0) r0 = r;
            if (r > r1) r1 = r;
            if (c < c0) c0 = c;
            if (c > c1) c1 = c;
        }
    }
    if (r1 < r0 || c1 < c0) return 0;
    int oh = r1 - r0 + 1, ow = c1 - c0 + 1;
    if (oh == h && ow == w) return 0;
    out->h = oh; out->w = ow;
    for (int r = r0; r <= r1; r++) for (int c = c0; c <= c1; c++) {
        out->c[(r - r0) * ow + (c - c0)] = in->c[r * w + c];
    }
    return 1;
}

static void run_trm_recursive_residual_v1(ZTask *t) {
    if (t->n_tr <= 0 || t->n_sols >= MAX_SOLS || now_ms() >= t->deadline_ms) return;

    /* Sub-family A: 2-Stage Diff-Dim Extract -> Refine (D4 / Holes / Gravity / BBox + CMap) */
    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }
    if (!same_dim && t->n_sols < MAX_SOLS) {
        typedef struct { const char *name; SingleGridOp fn; int arg; } ExtOp;
        static const ExtOp exts[] = {
            {"bbox_fg", op_bbox_crop_fg, 0},
            {"frame_in", op_frame_crop, 0},
            {"frame_out", op_frame_crop, 1},
            {"frame_fuzzy", op_frame_crop, 2},
            {"half_top", op_half_algebra, 0},
            {"half_bot", op_half_algebra, 1},
            {"half_left", op_half_algebra, 2},
            {"half_right", op_half_algebra, 3},
            {"compress_hv", op_compress_grid, 0},
            {"min_per", op_extract_minimal_period, 0},
            {"sel_max_cc", op_select_object, 0},
            {"sel_min_cc", op_select_object, 1},
            {"sel_max_sc", op_select_object, 8},
            {"sel_min_sc", op_select_object, 9},
            {"sel_uniq_sz", op_select_object, 5},
            {"sel_uniq_col", op_select_object, 6},
            {"sel_uniq_col_sc", op_select_object, 14},
        };
        static const ExtOp refs[] = {
            {"id", op_identity_copy, 0},
            {"rot90", op_d4_geom, 0},
            {"rot180", op_d4_geom, 1},
            {"rot270", op_d4_geom, 2},
            {"flip_h", op_d4_geom, 3},
            {"flip_v", op_d4_geom, 4},
            {"transpose", op_d4_geom, 5},
            {"holes_enc", op_fill_enclosed_holes, 0},
            {"grav_d", op_geom_and_gravity, 4},
            {"bbox_bg", op_bbox_fill, 0},
            {"sym_hv", op_symmetry_complete, 3},
        };
        int64_t ext_dl = now_ms() + 5;
        if (ext_dl > t->deadline_ms) ext_dl = t->deadline_ms;
        for (int ei = 0; ei < (int)(sizeof(exts) / sizeof(exts[0])) && t->n_sols < MAX_SOLS && now_ms() < ext_dl; ei++) {
            Grid ext_tr[MAX_PAIRS];
            int ok_e = 1;
            for (int k = 0; k < t->n_tr; k++) {
                if (!exts[ei].fn(&t->tr_in[k], &ext_tr[k], exts[ei].arg)) { ok_e = 0; break; }
            }
            if (!ok_e) continue;
            for (int ri = 0; ri < (int)(sizeof(refs) / sizeof(refs[0])) && t->n_sols < MAX_SOLS; ri++) {
                int rot_dim = (ri >= 1 && ri <= 2) || (ri == 6); /* rot90, rot270, transpose swap h/w */
                int eh0 = ext_tr[0].h, ew0 = ext_tr[0].w;
                if (rot_dim) {
                    if (ew0 != t->tr_out[0].h || eh0 != t->tr_out[0].w) continue;
                } else {
                    if (eh0 != t->tr_out[0].h || ew0 != t->tr_out[0].w) continue;
                }
                Grid tr_p[MAX_PAIRS];
                memset(tr_p, 0, sizeof(tr_p));
                int ok_r = 1;
                for (int k = 0; k < t->n_tr; k++) {
                    if (!refs[ri].fn(&ext_tr[k], &tr_p[k], refs[ri].arg) ||
                        tr_p[k].h != t->tr_out[k].h || tr_p[k].w != t->tr_out[k].w) { ok_r = 0; break; }
                }
                if (!ok_r) continue;
                int cmap[10], used_map = 0;
                if (check_with_color_map(tr_p, t->tr_out, t->n_tr, cmap, &used_map)) {
                    if (ri == 0 && !used_map) continue; /* already covered by single-stage */
                    Grid te_p[MAX_TEST];
                    int te_ok = 1;
                    for (int k = 0; k < t->n_te; k++) {
                        Grid g1;
                        if (!exts[ei].fn(&t->te_in[k], &g1, exts[ei].arg) ||
                            !refs[ri].fn(&g1, &te_p[k], refs[ri].arg)) { te_ok = 0; break; }
                        if (used_map) apply_cmap(&te_p[k], cmap);
                    }
                    if (te_ok) {
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, used_map ? "c11_ext2_%s+%s+cmap" : "c11_ext2_%s+%s", exts[ei].name, refs[ri].name);
                        record_sol(t, nm, 4 + (used_map ? 2 : 0), te_p);
                    }
                }
            }
        }
    }

    /* Sub-family B: Divider-Lattice Reduced Occupancy / Modal Matrix (nr x nc) */
    if (!same_dim && t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        for (int mode = 0; mode < 2 && t->n_sols < MAX_SOLS; mode++) {
            /* mode 0: modal non-bg color in panel (else bg); mode 1: minority non-bg color in panel (else bg) */
            int ok = 1;
            Grid te_p[MAX_TEST];
            for (int pass = 0; pass < 2 && ok; pass++) {
                int n_it = (pass == 0) ? t->n_tr : t->n_te;
                for (int k = 0; k < n_it && ok; k++) {
                    const Grid *x = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                    int rs[16], re[16], cs[16], ce[16], nr = 0, nc = 0;
                    int nt = split_divider_coords(x, rs, re, cs, ce, &nr, &nc);
                    if (nt < 2 || nr < 1 || nc < 1 || nr > MAX_DIM || nc > MAX_DIM) { ok = 0; break; }
                    if (pass == 0 && (t->tr_out[k].h != nr || t->tr_out[k].w != nc)) { ok = 0; break; }
                    int w = x->w;
                    uint8_t bg = g_bg(x);
                    Grid out;
                    out.h = nr; out.w = nc;
                    for (int rr = 0; rr < nr; rr++) for (int cc = 0; cc < nc; cc++) {
                        int cnt[10] = {0};
                        for (int r = rs[rr]; r < re[rr]; r++) for (int c = cs[cc]; c < ce[cc]; c++) {
                            uint8_t v = x->c[r * w + c];
                            if (v != bg && v < 10) cnt[v]++;
                        }
                        int pick = bg;
                        if (mode == 0) {
                            int bn = 0;
                            for (int c = 0; c < 10; c++) if (cnt[c] > bn) { bn = cnt[c]; pick = c; }
                        } else {
                            int mn = 10000;
                            for (int c = 0; c < 10; c++) if (cnt[c] > 0 && cnt[c] < mn) { mn = cnt[c]; pick = c; }
                        }
                        out.c[rr * nc + cc] = (uint8_t)pick;
                    }
                    if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) ok = 0; }
                    else te_p[k] = out;
                }
            }
            if (ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_div_matrix_%d", mode);
                record_sol(t, nm, 3, te_p);
            }
        }
    }

    /* Sub-family C: 3-Step TRM Recursive Residual Loop (z1 -> z2 -> y_table / cleanup) on Same-Dim */
    int64_t trm_dl = now_ms() + 5;
    if (trm_dl > t->deadline_ms) trm_dl = t->deadline_ms;
    if (same_dim && t->n_sols < MAX_SOLS && now_ms() < trm_dl) {
        typedef struct { const char *name; SingleGridOp fn; int arg; } StepOp;
        static const StepOp ops1[] = {
            {"per_sym0", op_repair_occluded_by_period_or_sym, 0},
            {"per_sym1", op_repair_occluded_by_period_or_sym, 1},
            {"per_sym2", op_repair_occluded_by_period_or_sym, 2},
            {"per_sym3", op_repair_occluded_by_period_or_sym, 3},
            {"grav_d", op_geom_and_gravity, 4},
            {"grav_u", op_geom_and_gravity, 5},
            {"grav_r", op_geom_and_gravity, 6},
            {"grav_l", op_geom_and_gravity, 7},
            {"conn_hv", op_connect_same_color, 2},
            {"bbox_bg", op_bbox_fill, 0},
            {"bbox_same", op_bbox_fill, 1},
            {"sym_hv", op_symmetry_complete, 3},
        };
        static const StepOp ops2[] = {
            {"holes_enc", op_fill_enclosed_holes, 0},
            {"bbox_bg", op_bbox_fill, 0},
            {"conn_hv", op_connect_same_color, 2},
            {"grav_d", op_geom_and_gravity, 4},
            {"sym_hv", op_symmetry_complete, 3},
            {"denoise0", op_denoise_and_rays, 0},
        };
        enum { N1 = (int)(sizeof(ops1) / sizeof(ops1[0])), N2 = (int)(sizeof(ops2) / sizeof(ops2[0])) };
        for (int i1 = 0; i1 < N1 && t->n_sols < MAX_SOLS && now_ms() < trm_dl; i1++) {
            Grid z1[MAX_PAIRS];
            int ok1 = 1, tot1 = 0, m1 = 0;
            for (int k = 0; k < t->n_tr; k++) {
                if (!ops1[i1].fn(&t->tr_in[k], &z1[k], ops1[i1].arg) ||
                    z1[k].h != t->tr_out[k].h || z1[k].w != t->tr_out[k].w) { ok1 = 0; break; }
                int sz = z1[k].h * z1[k].w;
                tot1 += sz;
                for (int p = 0; p < sz; p++) if (z1[k].c[p] == t->tr_out[k].c[p]) m1++;
            }
            if (!ok1 || tot1 == 0 || m1 * 2 < tot1) continue; /* require >= 50% pixel accuracy */
            for (int i2 = 0; i2 < N2 && t->n_sols < MAX_SOLS && now_ms() < trm_dl; i2++) {
                if (strcmp(ops1[i1].name, ops2[i2].name) == 0) continue;
                Grid z2[MAX_PAIRS];
                int ok2 = 1, tot2 = 0, m2 = 0;
                for (int k = 0; k < t->n_tr; k++) {
                    if (!ops2[i2].fn(&z1[k], &z2[k], ops2[i2].arg)) { ok2 = 0; break; }
                    int sz = z2[k].h * z2[k].w;
                    tot2 += sz;
                    for (int p = 0; p < sz; p++) if (z2[k].c[p] == t->tr_out[k].c[p]) m2++;
                }
                if (!ok2 || m2 <= m1) continue; /* strictly improving residual step */
                if (m2 == tot2) {
                    Grid te_p[MAX_TEST];
                    int te_ok = 1;
                    for (int k = 0; k < t->n_te; k++) {
                        Grid t1;
                        if (!ops1[i1].fn(&t->te_in[k], &t1, ops1[i1].arg) ||
                            !ops2[i2].fn(&t1, &te_p[k], ops2[i2].arg)) { te_ok = 0; break; }
                    }
                    if (te_ok) {
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "c11_trm2_%s+%s", ops1[i1].name, ops2[i2].name);
                        record_sol(t, nm, 4, te_p);
                    }
                } else if (m2 * 10 >= tot2 * 7) {
                    /* 3rd-cycle residual `(in_c, z2_c) -> out_c` pixel-transition table */
                    int tbl[100];
                    for (int j = 0; j < 100; j++) tbl[j] = -1;
                    int tok = 1;
                    for (int k = 0; k < t->n_tr && tok; k++) {
                        int sz = z2[k].h * z2[k].w;
                        for (int p = 0; p < sz; p++) {
                            uint8_t ic = t->tr_in[k].c[p], zc = z2[k].c[p], oc = t->tr_out[k].c[p];
                            if (ic >= 10 || zc >= 10 || oc >= 10) { tok = 0; break; }
                            int key = (int)ic * 10 + (int)zc;
                            if (tbl[key] == -1) tbl[key] = oc;
                            else if (tbl[key] != oc) { tok = 0; break; }
                        }
                    }
                    if (tok) {
                        Grid te_p[MAX_TEST];
                        int te_ok = 1;
                        for (int k = 0; k < t->n_te && te_ok; k++) {
                            Grid t1;
                            if (!ops1[i1].fn(&t->te_in[k], &t1, ops1[i1].arg) ||
                                !ops2[i2].fn(&t1, &te_p[k], ops2[i2].arg)) { te_ok = 0; break; }
                            int sz = te_p[k].h * te_p[k].w;
                            for (int p = 0; p < sz; p++) {
                                uint8_t ic = t->te_in[k].c[p], zc = te_p[k].c[p];
                                if (ic >= 10 || zc >= 10) { te_ok = 0; break; }
                                int v = tbl[(int)ic * 10 + (int)zc];
                                if (v >= 0) te_p[k].c[p] = (uint8_t)v;
                            }
                        }
                        if (te_ok) {
                            char nm[NAME_STRIDE];
                            snprintf(nm, NAME_STRIDE, "c11_trm3_%s+%s+tbl", ops1[i1].name, ops2[i2].name);
                            record_sol(t, nm, 5, te_p);
                        }
                    }
                }
            }
        }
    }
}

/* ---------- Bitboard Family 37: C11 Object Property Recolor + D4 Occlusion Halo Inpaint ---------- */
static void run_obj_prop_and_halo_v1(ZTask *t) {
    if (t->n_tr <= 0 || t->n_sols >= MAX_SOLS || now_ms() >= t->deadline_ms) return;
    int same_dim = 1;
    int tiny_grid = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
        if (t->tr_in[k].h > 3 || t->tr_in[k].w > 3) tiny_grid = 0;
    }
    if (!same_dim) return;

    /* Sub-family A: 4-connected foreground object property -> color map (skip tiny <=3x3 grids) */
    for (int mode = 0; mode < 3 && !tiny_grid && t->n_sols < MAX_SOLS; mode++) {
        int keys[256];
        uint8_t vals[256];
        int n_map = 0;
        int ok = 1;
        Grid te_p[MAX_TEST];
        for (int pass = 0; pass < 2 && ok; pass++) {
            int n_it = (pass == 0) ? t->n_tr : t->n_te;
            for (int k = 0; k < n_it && ok; k++) {
                const Grid *in = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                int h = in->h, w = in->w;
                uint8_t bg = g_bg(in);
                int vis[MAX_CELLS];
                memset(vis, 0, (size_t)(h * w) * sizeof(int));
                Grid out = *in;
                int q[MAX_CELLS];
                int comp_r[MAX_CELLS], comp_c[MAX_CELLS];
                for (int r0 = 0; r0 < h && ok; r0++) for (int c0 = 0; c0 < w && ok; c0++) {
                    int p0 = r0 * w + c0;
                    if (vis[p0] || in->c[p0] == bg) continue;
                    int head = 0, tail = 0, area = 0;
                    int mr0 = r0, mr1 = r0, mc0 = c0, mc1 = c0;
                    uint8_t in_c = in->c[p0];
                    vis[p0] = 1; q[tail++] = p0;
                    while (head < tail) {
                        int p = q[head++];
                        int rr = p / w, cc = p % w;
                        comp_r[area] = rr; comp_c[area] = cc; area++;
                        if (rr < mr0) mr0 = rr;
                        if (rr > mr1) mr1 = rr;
                        if (cc < mc0) mc0 = cc;
                        if (cc > mc1) mc1 = cc;
                        static const int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
                        for (int d = 0; d < 4; d++) {
                            int nr = rr + dr[d], nc = cc + dc[d];
                            if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                                int np = nr * w + nc;
                                if (!vis[np] && in->c[np] != bg) {
                                    vis[np] = 1; q[tail++] = np;
                                }
                            }
                        }
                    }
                    int bh = mr1 - mr0 + 1, bw = mc1 - mc0 + 1;
                    int is_sq = (bh == bw && area == bh * bw) ? 1 : 0;
                    int border = (mr0 == 0 || mr1 == h - 1 || mc0 == 0 || mc1 == w - 1) ? 1 : 0;
                    int key = 0;
                    if (mode == 0) key = (area << 4) | (is_sq << 1) | border;
                    else if (mode == 1) key = (area << 8) | (bh << 4) | bw;
                    else key = ((int)in_c << 10) | (area << 2) | (is_sq << 1) | border;

                    if (pass == 0) {
                        const Grid *yo = &t->tr_out[k];
                        uint8_t oc = yo->c[comp_r[0] * w + comp_c[0]];
                        for (int j = 1; j < area; j++) {
                            if (yo->c[comp_r[j] * w + comp_c[j]] != oc) { ok = 0; break; }
                        }
                        if (!ok) break;
                        int found = -1;
                        for (int m = 0; m < n_map; m++) if (keys[m] == key) { found = m; break; }
                        if (found >= 0) {
                            if (vals[found] != oc) { ok = 0; break; }
                        } else if (n_map < 256) {
                            keys[n_map] = key; vals[n_map] = oc; n_map++;
                        } else { ok = 0; break; }
                    } else {
                        int found = -1;
                        for (int m = 0; m < n_map; m++) if (keys[m] == key) { found = m; break; }
                        if (found < 0) { ok = 0; break; }
                        for (int j = 0; j < area; j++) out.c[comp_r[j] * w + comp_c[j]] = vals[found];
                    }
                }
                if (pass == 0) {
                    /* Verify bg cells match yo */
                    const Grid *yo = &t->tr_out[k];
                    for (int p = 0; p < h * w && ok; p++) {
                        if (in->c[p] == bg && yo->c[p] != bg) ok = 0;
                    }
                } else {
                    te_p[k] = out;
                }
            }
        }
        if (ok && n_map >= 1) {
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "c11_obj_prop_%d", mode);
            record_sol(t, nm, 3, te_p);
        }
    }

    /* Sub-family B: D4 Occlusion / Mask Halo Inpaint (mask color mc filled by D4(in)) */
    for (int mc = 0; mc < 10 && t->n_sols < MAX_SOLS; mc++) {
        int has_mc = 1;
        for (int k = 0; k < t->n_tr; k++) {
            int cnt = 0, sz = t->tr_in[k].h * t->tr_in[k].w;
            for (int p = 0; p < sz; p++) if (t->tr_in[k].c[p] == (uint8_t)mc) cnt++;
            if (cnt == 0 || cnt == sz) { has_mc = 0; break; }
        }
        if (!has_mc) continue;
        for (int d4 = 0; d4 < 6 && t->n_sols < MAX_SOLS; d4++) {
            int ok = 1;
            Grid te_p[MAX_TEST];
            for (int pass = 0; pass < 2 && ok; pass++) {
                int n_it = (pass == 0) ? t->n_tr : t->n_te;
                for (int k = 0; k < n_it && ok; k++) {
                    const Grid *in = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                    Grid dg;
                    if (!op_d4_geom(in, &dg, d4) || dg.h != in->h || dg.w != in->w) { ok = 0; break; }
                    Grid out = *in;
                    int sz = in->h * in->w;
                    for (int p = 0; p < sz; p++) {
                        if (in->c[p] == (uint8_t)mc && dg.c[p] != (uint8_t)mc) out.c[p] = dg.c[p];
                    }
                    if (pass == 0) {
                        if (!g_eq(&out, &t->tr_out[k])) ok = 0;
                    } else {
                        te_p[k] = out;
                    }
                }
            }
            if (ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_halo_d4_m%d_d%d", mc, d4);
                record_sol(t, nm, 3, te_p);
            }
        }
    }
}

/* ---------- Bitboard Family 38: Kronecker FG/BG + Direct/Divider Panel Boolean Algebra + Interior Marker Flood + Hole Recolor + Block Unscale + Tile Checker ---------- */
static void run_general_arc_dsl_v1(ZTask *t) {
    if (t->n_tr <= 0 || t->n_sols >= MAX_SOLS || now_ms() >= t->deadline_ms) return;

    /* 1. Kronecker self-upscale (h*h x w*w), 8 modes:
     * 0:fg->in, 1:fg->fh, 2:fg->fv, 3:fg->rot90, 4:bg->in, 5:bg->fh, 6:bg->fv, 7:fg->inv(in) & bg->in */
    int kron_ok = 1;
    for (int k = 0; k < t->n_tr; k++) {
        int ih = t->tr_in[k].h, iw = t->tr_in[k].w;
        int oh = t->tr_out[k].h, ow = t->tr_out[k].w;
        if (ih <= 0 || iw <= 0 || ih * ih != oh || iw * iw != ow || oh > MAX_DIM || ow > MAX_DIM) {
            kron_ok = 0; break;
        }
    }
    if (kron_ok) {
        for (int mode = 0; mode < 8 && t->n_sols < MAX_SOLS; mode++) {
            int ok = 1;
            Grid te_p[MAX_TEST];
            for (int pass = 0; pass < 2 && ok; pass++) {
                int n_it = (pass == 0) ? t->n_tr : t->n_te;
                for (int k = 0; k < n_it && ok; k++) {
                    const Grid *in = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                    int ih = in->h, iw = in->w;
                    int oh = ih * ih, ow = iw * iw;
                    if (oh > MAX_DIM || ow > MAX_DIM) { ok = 0; break; }
                    uint8_t bg = g_bg(in);
                    uint8_t fg_col = bg;
                    for (int p = 0; p < ih * iw; p++) if (in->c[p] != bg) { fg_col = in->c[p]; break; }
                    Grid sub = *in;
                    if (mode == 1 || mode == 5) op_d4_geom(in, &sub, 3);
                    else if (mode == 2 || mode == 6) op_d4_geom(in, &sub, 4);
                    else if (mode == 3) op_d4_geom(in, &sub, 1);
                    Grid out; out.h = oh; out.w = ow;
                    for (int br = 0; br < ih; br++) for (int bc = 0; bc < iw; bc++) {
                        uint8_t bv = in->c[br * iw + bc];
                        int is_fg = (bv != bg);
                        for (int sr = 0; sr < ih; sr++) for (int sc = 0; sc < iw; sc++) {
                            uint8_t sv = sub.c[sr * iw + sc];
                            uint8_t vo = bg;
                            if (mode <= 3) vo = is_fg ? sv : bg;
                            else if (mode <= 6) vo = (!is_fg) ? sv : bg;
                            else vo = is_fg ? ((sv == bg) ? fg_col : bg) : bg;
                            out.c[(br * ih + sr) * ow + (bc * iw + sc)] = vo;
                        }
                    }
                    if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) ok = 0; }
                    else te_p[k] = out;
                }
            }
            if (ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_kron_self_%d", mode);
                record_sol(t, nm, 3, te_p);
            }
        }
    }

    /* 2. Panel Boolean Algebra (supports divider split OR direct half-split 2*h / 2*h+1 / 2*w / 2*w+1) */
    int pbool_axis = 0; /* 0:none, 1:V_div(2*h+1), 2:V_even(2*h), 3:H_div(2*w+1), 4:H_even(2*w), 5:split_div */
    int axis_cands[5] = {5, 1, 2, 3, 4};
    for (int ai = 0; ai < 5 && t->n_sols < MAX_SOLS; ai++) {
        int ax = axis_cands[ai];
        int ax_ok = 1;
        for (int k = 0; k < t->n_tr; k++) {
            int ih = t->tr_in[k].h, iw = t->tr_in[k].w;
            int oh = t->tr_out[k].h, ow = t->tr_out[k].w;
            if (ax == 1) { if (!(ih == 2 * oh + 1 && iw == ow)) { ax_ok = 0; break; } }
            else if (ax == 2) { if (!(ih == 2 * oh && iw == ow)) { ax_ok = 0; break; } }
            else if (ax == 3) { if (!(ih == oh && iw == 2 * ow + 1)) { ax_ok = 0; break; } }
            else if (ax == 4) { if (!(ih == oh && iw == 2 * ow)) { ax_ok = 0; break; } }
            else {
                int rs[16], re[16], cs[16], ce[16], nr = 0, nc = 0;
                int nt = split_divider_coords(&t->tr_in[k], rs, re, cs, ce, &nr, &nc);
                if (nt != 2 || (re[0] - rs[0]) != oh || (ce[0] - cs[0]) != ow) { ax_ok = 0; break; }
                int r1 = (nr == 2) ? 1 : 0, c1 = (nc == 2) ? 1 : 0;
                if ((re[r1] - rs[r1]) != oh || (ce[c1] - cs[c1]) != ow) { ax_ok = 0; break; }
            }
        }
        if (!ax_ok) continue;
        pbool_axis = ax;
        uint8_t obg = g_bg(&t->tr_out[0]);
        int fc_cand[10], n_fc = 0;
        for (int p = 0; p < t->tr_out[0].h * t->tr_out[0].w; p++) {
            uint8_t v = t->tr_out[0].c[p];
            if (v != obg) {
                int seen = 0;
                for (int j = 0; j < n_fc; j++) if (fc_cand[j] == v) { seen = 1; break; }
                if (!seen && n_fc < 10) fc_cand[n_fc++] = v;
            }
        }
        if (n_fc == 0) fc_cand[n_fc++] = 1;
        /* ops: 0:AND, 1:OR, 2:XOR, 3:NOR, 4:A-B, 5:B-A, 6:A_over_B, 7:B_over_A, 8:A_over_B_no_collide, 9:B_over_A_no_collide */
        for (int op = 0; op < 10 && t->n_sols < MAX_SOLS; op++) {
            int max_f = (op <= 5) ? n_fc : 1;
            for (int fi = 0; fi < max_f && t->n_sols < MAX_SOLS; fi++) {
                uint8_t fc = (uint8_t)fc_cand[fi];
                int ok = 1;
                Grid te_p[MAX_TEST];
                for (int pass = 0; pass < 2 && ok; pass++) {
                    int n_it = (pass == 0) ? t->n_tr : t->n_te;
                    for (int k = 0; k < n_it && ok; k++) {
                        const Grid *x = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                        int ph = 0, pw = 0, r0 = 0, c0 = 0, r1 = 0, c1 = 0;
                        if (pbool_axis == 1) { if (x->h < 3 || (x->h - 1) % 2 != 0) { ok = 0; break; } ph = (x->h - 1) / 2; pw = x->w; r1 = ph + 1; }
                        else if (pbool_axis == 2) { if (x->h % 2 != 0) { ok = 0; break; } ph = x->h / 2; pw = x->w; r1 = ph; }
                        else if (pbool_axis == 3) { if (x->w < 3 || (x->w - 1) % 2 != 0) { ok = 0; break; } ph = x->h; pw = (x->w - 1) / 2; c1 = pw + 1; }
                        else if (pbool_axis == 4) { if (x->w % 2 != 0) { ok = 0; break; } ph = x->h; pw = x->w / 2; c1 = pw; }
                        else {
                            int rs[16], re[16], cs[16], ce[16], nr = 0, nc = 0;
                            if (split_divider_coords(x, rs, re, cs, ce, &nr, &nc) != 2) { ok = 0; break; }
                            ph = re[0] - rs[0]; pw = ce[0] - cs[0];
                            int ir1 = (nr == 2) ? 1 : 0, ic1 = (nc == 2) ? 1 : 0;
                            if (re[ir1] - rs[ir1] != ph || ce[ic1] - cs[ic1] != pw) { ok = 0; break; }
                            r0 = rs[0]; c0 = cs[0]; r1 = rs[ir1]; c1 = cs[ic1];
                        }
                        uint8_t bg = g_bg(x);
                        /* Check collision if op is 8 or 9 */
                        int collide = 0;
                        if (op == 8 || op == 9) {
                            for (int r = 0; r < ph && !collide; r++) for (int c = 0; c < pw; c++) {
                                uint8_t a = x->c[(r0 + r) * x->w + (c0 + c)];
                                uint8_t b = x->c[(r1 + r) * x->w + (c1 + c)];
                                if (a != bg && b != bg) { collide = 1; break; }
                            }
                        }
                        Grid out; out.h = ph; out.w = pw;
                        for (int r = 0; r < ph; r++) for (int c = 0; c < pw; c++) {
                            uint8_t a = x->c[(r0 + r) * x->w + (c0 + c)];
                            uint8_t b = x->c[(r1 + r) * x->w + (c1 + c)];
                            int ha = (a != bg), hb = (b != bg);
                            uint8_t vo = obg;
                            if (op == 0) vo = (ha && hb) ? fc : obg;
                            else if (op == 1) vo = (ha || hb) ? fc : obg;
                            else if (op == 2) vo = (ha != hb) ? fc : obg;
                            else if (op == 3) vo = (!ha && !hb) ? fc : obg;
                            else if (op == 4) vo = (ha && !hb) ? fc : obg;
                            else if (op == 5) vo = (!ha && hb) ? fc : obg;
                            else if (op == 6) vo = ha ? a : (hb ? b : obg);
                            else if (op == 7) vo = hb ? b : (ha ? a : obg);
                            else if (op == 8) vo = collide ? a : (ha ? a : (hb ? b : obg));
                            else vo = collide ? b : (hb ? b : (ha ? a : obg));
                            out.c[r * pw + c] = vo;
                        }
                        if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) ok = 0; }
                        else te_p[k] = out;
                    }
                }
                if (ok) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "c11_panel_bool_ax%d_op%d_c%d", pbool_axis, op, (int)fc);
                    record_sol(t, nm, 3, te_p);
                }
            }
        }
    }

    /* 3. Block Unscale / Downsample (ih % oh == 0 && iw % ow == 0, bh >= 2 || bw >= 2) */
    int unscale_ok = 1;
    for (int k = 0; k < t->n_tr; k++) {
        int ih = t->tr_in[k].h, iw = t->tr_in[k].w;
        int oh = t->tr_out[k].h, ow = t->tr_out[k].w;
        if (oh <= 0 || ow <= 0 || ih <= oh || iw <= ow || ih % oh != 0 || iw % ow != 0) {
            unscale_ok = 0; break;
        }
    }
    if (unscale_ok && t->n_sols < MAX_SOLS) {
        for (int umode = 0; umode < 2 && t->n_sols < MAX_SOLS; umode++) {
            int ok = 1;
            Grid te_p[MAX_TEST];
            for (int pass = 0; pass < 2 && ok; pass++) {
                int n_it = (pass == 0) ? t->n_tr : t->n_te;
                for (int k = 0; k < n_it && ok; k++) {
                    const Grid *in = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                    int oh = t->tr_out[0].h, ow = t->tr_out[0].w;
                    if (pass == 0) { oh = t->tr_out[k].h; ow = t->tr_out[k].w; }
                    else {
                        int bh0 = t->tr_in[0].h / t->tr_out[0].h, bw0 = t->tr_in[0].w / t->tr_out[0].w;
                        if (in->h % bh0 != 0 || in->w % bw0 != 0) { ok = 0; break; }
                        oh = in->h / bh0; ow = in->w / bw0;
                    }
                    int bh = in->h / oh, bw = in->w / ow;
                    uint8_t bg = g_bg(in);
                    Grid out; out.h = oh; out.w = ow;
                    for (int br = 0; br < oh; br++) for (int bc = 0; bc < ow; bc++) {
                        int cnt[10] = {0};
                        for (int sr = 0; sr < bh; sr++) for (int sc = 0; sc < bw; sc++) {
                            uint8_t v = in->c[(br * bh + sr) * in->w + (bc * bw + sc)];
                            if (v < 10) cnt[v]++;
                        }
                        int best_c = bg, best_n = -1;
                        for (int c = 0; c < 10; c++) {
                            if (umode == 0 && c == bg) continue;
                            if (cnt[c] > best_n) { best_n = cnt[c]; best_c = c; }
                        }
                        out.c[br * ow + bc] = (best_n > 0) ? (uint8_t)best_c : bg;
                    }
                    if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) ok = 0; }
                    else te_p[k] = out;
                }
            }
            if (ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_block_unscale_%d", umode);
                record_sol(t, nm, 3, te_p);
            }
        }
    }

    /* 4. Tile Checker Flip (oh % ih == 0 && ow % iw == 0) */
    int tile_ok = 1;
    for (int k = 0; k < t->n_tr; k++) {
        int ih = t->tr_in[k].h, iw = t->tr_in[k].w;
        int oh = t->tr_out[k].h, ow = t->tr_out[k].w;
        if (ih <= 0 || iw <= 0 || oh % ih != 0 || ow % iw != 0 || (oh == ih && ow == iw) || oh > MAX_DIM || ow > MAX_DIM) {
            tile_ok = 0; break;
        }
    }
    if (tile_ok && t->n_sols < MAX_SOLS) {
        for (int tmode = 0; tmode < 4 && t->n_sols < MAX_SOLS; tmode++) {
            int ok = 1;
            Grid te_p[MAX_TEST];
            for (int pass = 0; pass < 2 && ok; pass++) {
                int n_it = (pass == 0) ? t->n_tr : t->n_te;
                for (int k = 0; k < n_it && ok; k++) {
                    const Grid *in = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                    int ky = t->tr_out[0].h / t->tr_in[0].h;
                    int kx = t->tr_out[0].w / t->tr_in[0].w;
                    int oh = in->h * ky, ow = in->w * kx;
                    if (oh > MAX_DIM || ow > MAX_DIM) { ok = 0; break; }
                    Grid out; out.h = oh; out.w = ow;
                    for (int ty = 0; ty < ky; ty++) for (int tx = 0; tx < kx; tx++) {
                        int fh = (tmode == 1 && (tx & 1)) || (tmode == 3 && ((tx ^ ty) & 1));
                        int fv = (tmode == 2 && (ty & 1)) || (tmode == 3 && ((tx ^ ty) & 1));
                        for (int r = 0; r < in->h; r++) for (int c = 0; c < in->w; c++) {
                            int sr = fv ? (in->h - 1 - r) : r;
                            int sc = fh ? (in->w - 1 - c) : c;
                            out.c[(ty * in->h + r) * ow + (tx * in->w + c)] = in->c[sr * in->w + sc];
                        }
                    }
                    if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) ok = 0; }
                    else te_p[k] = out;
                }
            }
            if (ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_tile_checker_%d", tmode);
                record_sol(t, nm, 3, te_p);
            }
        }
    }

    /* 5. Same-dim: Enclosed BG flood + Eroded-Interior Marker Flood + Hole-Count Recolor */
    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }
    if (same_dim && t->n_sols < MAX_SOLS) {
        /* 5a: Enclosed BG flood with fixed color fc */
        uint8_t bg0 = g_bg(&t->tr_in[0]);
        int cand_fc = -1;
        int sz0 = t->tr_in[0].h * t->tr_in[0].w;
        for (int p = 0; p < sz0; p++) {
            if (t->tr_in[0].c[p] == bg0 && t->tr_out[0].c[p] != bg0) {
                cand_fc = t->tr_out[0].c[p]; break;
            }
        }
        if (cand_fc >= 0) {
            int ok = 1;
            Grid te_p[MAX_TEST];
            for (int pass = 0; pass < 2 && ok; pass++) {
                int n_it = (pass == 0) ? t->n_tr : t->n_te;
                for (int k = 0; k < n_it && ok; k++) {
                    const Grid *in = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                    int h = in->h, w = in->w;
                    uint8_t bg = g_bg(in);
                    uint8_t vis[MAX_CELLS];
                    memset(vis, 0, (size_t)(h * w));
                    int q[MAX_CELLS], head = 0, tail = 0;
                    for (int r = 0; r < h; r++) {
                        int pL = r * w, pR = r * w + (w - 1);
                        if (in->c[pL] == bg && !vis[pL]) { vis[pL] = 1; q[tail++] = pL; }
                        if (in->c[pR] == bg && !vis[pR]) { vis[pR] = 1; q[tail++] = pR; }
                    }
                    for (int c = 0; c < w; c++) {
                        int pT = c, pB = (h - 1) * w + c;
                        if (in->c[pT] == bg && !vis[pT]) { vis[pT] = 1; q[tail++] = pT; }
                        if (in->c[pB] == bg && !vis[pB]) { vis[pB] = 1; q[tail++] = pB; }
                    }
                    static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
                    while (head < tail) {
                        int p = q[head++], rr = p / w, cc = p % w;
                        for (int d = 0; d < 4; d++) {
                            int nr = rr + dr4[d], nc = cc + dc4[d];
                            if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                                int np = nr * w + nc;
                                if (!vis[np] && in->c[np] == bg) { vis[np] = 1; q[tail++] = np; }
                            }
                        }
                    }
                    Grid out = *in;
                    for (int p = 0; p < h * w; p++) if (in->c[p] == bg && !vis[p]) out.c[p] = (uint8_t)cand_fc;
                    if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) ok = 0; }
                    else te_p[k] = out;
                }
            }
            if (ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_fill_enclosed_%d", cand_fc);
                record_sol(t, nm, 3, te_p);
            }
        }

        /* 5b: Eroded-Interior Marker Flood inside multi-color 4-conn objects (COMPDSL_INTERIOR_FLOOD) */
        for (int nmode = 0; nmode < 2 && t->n_sols < MAX_SOLS; nmode++) {
            int ok = 1;
            Grid te_p[MAX_TEST];
            static const int dr8[8] = {-1, -1, -1, 0, 0, 1, 1, 1};
            static const int dc8[8] = {-1, 0, 1, -1, 1, -1, 0, 1};
            static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
            int n_nbr = (nmode == 0) ? 4 : 8;
            for (int pass = 0; pass < 2 && ok; pass++) {
                int n_it = (pass == 0) ? t->n_tr : t->n_te;
                for (int k = 0; k < n_it && ok; k++) {
                    const Grid *in = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                    int h = in->h, w = in->w;
                    uint8_t bg = g_bg(in);
                    int cnt[10] = {0}, wall = -1, maxc = -1, n_cols = 0;
                    for (int p = 0; p < h * w; p++) {
                        uint8_t v = in->c[p];
                        if (v != bg && v < 10) { if (cnt[v] == 0) n_cols++; cnt[v]++; }
                    }
                    if (n_cols < 2) { ok = 0; break; }
                    for (int c = 0; c < 10; c++) if (cnt[c] > maxc) { maxc = cnt[c]; wall = c; }
                    Grid out = *in;
                    int comp_id[MAX_CELLS];
                    memset(comp_id, -1, sizeof(int) * (size_t)(h * w));
                    int cid = 0;
                    int q[MAX_CELLS];
                    for (int p = 0; p < h * w; p++) {
                        if (in->c[p] == bg || comp_id[p] >= 0) continue;
                        int head = 0, tail = 0;
                        comp_id[p] = cid; q[tail++] = p;
                        int mc = -1, mc_unique = 1;
                        while (head < tail) {
                            int cp = q[head++], cr = cp / w, cc = cp % w;
                            uint8_t cv = in->c[cp];
                            if ((int)cv != wall) {
                                if (mc < 0) mc = cv;
                                else if (mc != (int)cv) mc_unique = 0;
                            }
                            for (int d = 0; d < 4; d++) {
                                int nr = cr + dr4[d], nc = cc + dc4[d];
                                if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                                    int np = nr * w + nc;
                                    if (in->c[np] != bg && comp_id[np] < 0) {
                                        comp_id[np] = cid; q[tail++] = np;
                                    }
                                }
                            }
                        }
                        if (mc >= 0 && mc_unique) {
                            for (int qi = 0; qi < tail; qi++) {
                                int cp = q[qi], cr = cp / w, cc = cp % w;
                                if (cr == 0 || cr == h - 1 || cc == 0 || cc == w - 1) continue;
                                int all_in = 1;
                                for (int d = 0; d < n_nbr; d++) {
                                    int nr = cr + (n_nbr == 4 ? dr4[d] : dr8[d]);
                                    int nc = cc + (n_nbr == 4 ? dc4[d] : dc8[d]);
                                    if (comp_id[nr * w + nc] != cid) { all_in = 0; break; }
                                }
                                if (all_in) out.c[cp] = (uint8_t)mc;
                            }
                        }
                        cid++;
                    }
                    if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) ok = 0; }
                    else te_p[k] = out;
                }
            }
            if (ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_interior_flood_%d", n_nbr);
                record_sol(t, nm, 3, te_p);
            }
        }

        /* 5c: Hole-count -> Color Bijection across same-color components (COMPDSL_HOLE_RECOLOR) */
        for (int diag = 0; diag < 2 && t->n_sols < MAX_SOLS; diag++) {
            int hole_map[16];
            for (int i = 0; i < 16; i++) hole_map[i] = -1;
            int n_mapped = 0, ok_h = 1;
            static const int dr8[8] = {-1, -1, -1, 0, 0, 1, 1, 1};
            static const int dc8[8] = {-1, 0, 1, -1, 1, -1, 0, 1};
            for (int k = 0; k < t->n_tr && ok_h; k++) {
                const Grid *in = &t->tr_in[k], *yo = &t->tr_out[k];
                int h = in->h, w = in->w;
                uint8_t bg = g_bg(in);
                uint8_t vis[MAX_CELLS]; memset(vis, 0, (size_t)(h * w));
                int q[MAX_CELLS];
                int any_obj = 0;
                for (int p = 0; p < h * w && ok_h; p++) {
                    if (in->c[p] == bg || vis[p]) continue;
                    any_obj = 1;
                    uint8_t col = in->c[p];
                    int head = 0, tail = 0;
                    vis[p] = 1; q[tail++] = p;
                    int r0 = h, r1 = -1, c0 = w, c1 = -1, ycol = -1;
                    while (head < tail) {
                        int cp = q[head++], cr = cp / w, cc = cp % w;
                        if (cr < r0) r0 = cr; if (cr > r1) r1 = cr;
                        if (cc < c0) c0 = cc; if (cc > c1) c1 = cc;
                        if (ycol < 0) ycol = yo->c[cp];
                        else if ((int)yo->c[cp] != ycol) { ok_h = 0; break; }
                        int nd = diag ? 8 : 4;
                        for (int d = 0; d < nd; d++) {
                            int nr = cr + (diag ? dr8[d] : ((d == 0) ? -1 : (d == 1 ? 1 : 0)));
                            int nc = cc + (diag ? dc8[d] : ((d == 2) ? -1 : (d == 3 ? 1 : 0)));
                            if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                                int np = nr * w + nc;
                                if (!vis[np] && in->c[np] == col) { vis[np] = 1; q[tail++] = np; }
                            }
                        }
                    }
                    if (!ok_h) break;
                    /* Count 4-connected holes inside padded bbox [r0-1..r1+1] x [c0-1..c1+1] */
                    int ph = (r1 - r0 + 3), pw = (c1 - c0 + 3);
                    if (ph * pw > MAX_CELLS) { ok_h = 0; break; }
                    uint8_t mask[MAX_CELLS]; memset(mask, 0, (size_t)(ph * pw));
                    for (int qi = 0; qi < tail; qi++) {
                        int cr = q[qi] / w, cc = q[qi] % w;
                        mask[(cr - r0 + 1) * pw + (cc - c0 + 1)] = 1;
                    }
                    int bq[MAX_CELLS], bh2 = 0, bt = 0;
                    mask[0] = 2; bq[bt++] = 0;
                    static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
                    while (bh2 < bt) {
                        int bp = bq[bh2++], br = bp / pw, bc = bp % pw;
                        for (int d = 0; d < 4; d++) {
                            int nr = br + dr4[d], nc = bc + dc4[d];
                            if (nr >= 0 && nr < ph && nc >= 0 && nc < pw) {
                                int np = nr * pw + nc;
                                if (mask[np] == 0) { mask[np] = 2; bq[bt++] = np; }
                            }
                        }
                    }
                    int holes = 0;
                    for (int bp = 0; bp < ph * pw; bp++) {
                        if (mask[bp] != 0) continue;
                        holes++;
                        bh2 = 0; bt = 0; mask[bp] = 2; bq[bt++] = bp;
                        while (bh2 < bt) {
                            int cp2 = bq[bh2++], br = cp2 / pw, bc = cp2 % pw;
                            for (int d = 0; d < 4; d++) {
                                int nr = br + dr4[d], nc = bc + dc4[d];
                                if (nr >= 0 && nr < ph && nc >= 0 && nc < pw) {
                                    int np = nr * pw + nc;
                                    if (mask[np] == 0) { mask[np] = 2; bq[bt++] = np; }
                                }
                            }
                        }
                    }
                    if (holes >= 16) { ok_h = 0; break; }
                    if (hole_map[holes] < 0) { hole_map[holes] = ycol; n_mapped++; }
                    else if (hole_map[holes] != ycol) { ok_h = 0; break; }
                }
                if (!any_obj) ok_h = 0;
            }
            if (ok_h && n_mapped >= 2) {
                int ok = 1;
                Grid te_p[MAX_TEST];
                for (int pass = 0; pass < 2 && ok; pass++) {
                    int n_it = (pass == 0) ? t->n_tr : t->n_te;
                    for (int k = 0; k < n_it && ok; k++) {
                        const Grid *in = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                        int h = in->h, w = in->w;
                        uint8_t bg = g_bg(in);
                        Grid out = *in;
                        uint8_t vis[MAX_CELLS]; memset(vis, 0, (size_t)(h * w));
                        int q[MAX_CELLS];
                        for (int p = 0; p < h * w; p++) {
                            if (in->c[p] == bg || vis[p]) continue;
                            uint8_t col = in->c[p];
                            int head = 0, tail = 0;
                            vis[p] = 1; q[tail++] = p;
                            int r0 = h, r1 = -1, c0 = w, c1 = -1;
                            while (head < tail) {
                                int cp = q[head++], cr = cp / w, cc = cp % w;
                                if (cr < r0) r0 = cr; if (cr > r1) r1 = cr;
                                if (cc < c0) c0 = cc; if (cc > c1) c1 = cc;
                                int nd = diag ? 8 : 4;
                                for (int d = 0; d < nd; d++) {
                                    int nr = cr + (diag ? dr8[d] : ((d == 0) ? -1 : (d == 1 ? 1 : 0)));
                                    int nc = cc + (diag ? dc8[d] : ((d == 2) ? -1 : (d == 3 ? 1 : 0)));
                                    if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                                        int np = nr * w + nc;
                                        if (!vis[np] && in->c[np] == col) { vis[np] = 1; q[tail++] = np; }
                                    }
                                }
                            }
                            int ph = (r1 - r0 + 3), pw = (c1 - c0 + 3);
                            if (ph * pw > MAX_CELLS) { ok = 0; break; }
                            uint8_t mask[MAX_CELLS]; memset(mask, 0, (size_t)(ph * pw));
                            for (int qi = 0; qi < tail; qi++) {
                                int cr = q[qi] / w, cc = q[qi] % w;
                                mask[(cr - r0 + 1) * pw + (cc - c0 + 1)] = 1;
                            }
                            int bq[MAX_CELLS], bh2 = 0, bt = 0;
                            mask[0] = 2; bq[bt++] = 0;
                            static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
                            while (bh2 < bt) {
                                int bp = bq[bh2++], br = bp / pw, bc = bp % pw;
                                for (int d = 0; d < 4; d++) {
                                    int nr = br + dr4[d], nc = bc + dc4[d];
                                    if (nr >= 0 && nr < ph && nc >= 0 && nc < pw) {
                                        int np = nr * pw + nc;
                                        if (mask[np] == 0) { mask[np] = 2; bq[bt++] = np; }
                                    }
                                }
                            }
                            int holes = 0;
                            for (int bp = 0; bp < ph * pw; bp++) {
                                if (mask[bp] != 0) continue;
                                holes++;
                                bh2 = 0; bt = 0; mask[bp] = 2; bq[bt++] = bp;
                                while (bh2 < bt) {
                                    int cp2 = bq[bh2++], br = cp2 / pw, bc = cp2 % pw;
                                    for (int d = 0; d < 4; d++) {
                                        int nr = br + dr4[d], nc = bc + dc4[d];
                                        if (nr >= 0 && nr < ph && nc >= 0 && nc < pw) {
                                            int np = nr * pw + nc;
                                            if (mask[np] == 0) { mask[np] = 2; bq[bt++] = np; }
                                        }
                                    }
                                }
                            }
                            if (holes < 16 && hole_map[holes] >= 0) {
                                uint8_t tc = (uint8_t)hole_map[holes];
                                for (int qi = 0; qi < tail; qi++) out.c[q[qi]] = tc;
                            }
                        }
                        if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) ok = 0; }
                        else te_p[k] = out;
                    }
                }
                if (ok) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "c11_hole_recolor_d%d", diag);
                    record_sol(t, nm, 2, te_p);
                }
            }
        }
    }
}

/* ---------- Bitboard Family 39: Periodic Tile Denoise + Cross-Diag Ray + Symmetry Occlusion Restore + HV Bridge + Border Double ---------- */
static void run_tile_sym_ray_v1(ZTask *t) {
    if (t->n_tr <= 0 || t->n_sols >= MAX_SOLS || now_ms() >= t->deadline_ms) return;

    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }

    if (same_dim) {
        /* 1. Periodic Noisy Tile Lattice Consensus Denoise (COMPDSL_PERIODIC_TILE_DENOISE) */
        if (t->n_sols < MAX_SOLS) {
            int ok = 1;
            Grid te_p[MAX_TEST];
            for (int pass = 0; pass < 2 && ok; pass++) {
                int n_it = (pass == 0) ? t->n_tr : t->n_te;
                for (int k = 0; k < n_it && ok; k++) {
                    const Grid *in = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                    int h = in->h, w = in->w;
                    uint8_t bg = g_bg(in);
                    int r_hi[MAX_DIM], nr_hi = 0, c_hi[MAX_DIM], nc_hi = 0;
                    int r_thr = (w / 4 > 3) ? (w / 4) : 3;
                    int c_thr = (h / 4 > 3) ? (h / 4) : 3;
                    for (int r = 0; r < h; r++) {
                        int cnt = 0;
                        for (int c = 0; c < w; c++) if (in->c[r * w + c] != bg) cnt++;
                        if (cnt >= r_thr) r_hi[nr_hi++] = r;
                    }
                    for (int c = 0; c < w; c++) {
                        int cnt = 0;
                        for (int r = 0; r < h; r++) if (in->c[r * w + c] != bg) cnt++;
                        if (cnt >= c_thr) c_hi[nc_hi++] = c;
                    }
                    if (nr_hi < 3 || nc_hi < 3) { ok = 0; break; }
                    int rs[MAX_DIM], re[MAX_DIM], nrr = 0;
                    int cs[MAX_DIM], ce[MAX_DIM], ncr = 0;
                    int s = r_hi[0], p = r_hi[0];
                    for (int i = 1; i < nr_hi; i++) {
                        if (r_hi[i] == p + 1) p = r_hi[i];
                        else { if (p - s + 1 >= 3) { rs[nrr] = s; re[nrr] = p; nrr++; } s = p = r_hi[i]; }
                    }
                    if (p - s + 1 >= 3) { rs[nrr] = s; re[nrr] = p; nrr++; }
                    s = p = c_hi[0];
                    for (int i = 1; i < nc_hi; i++) {
                        if (c_hi[i] == p + 1) p = c_hi[i];
                        else { if (p - s + 1 >= 3) { cs[ncr] = s; ce[ncr] = p; ncr++; } s = p = c_hi[i]; }
                    }
                    if (p - s + 1 >= 3) { cs[ncr] = s; ce[ncr] = p; ncr++; }
                    if (nrr == 0 || ncr == 0) { ok = 0; break; }
                    int rlen_cnt[MAX_DIM + 1] = {0}, clen_cnt[MAX_DIM + 1] = {0};
                    for (int i = 0; i < nrr; i++) { int l = re[i] - rs[i] + 1; if (l <= MAX_DIM) rlen_cnt[l]++; }
                    for (int i = 0; i < ncr; i++) { int l = ce[i] - cs[i] + 1; if (l <= MAX_DIM) clen_cnt[l]++; }
                    int rh = 0, rh_b = -1, cw = 0, cw_b = -1;
                    for (int l = 3; l <= MAX_DIM; l++) { if (rlen_cnt[l] > rh_b) { rh_b = rlen_cnt[l]; rh = l; } }
                    for (int l = 3; l <= MAX_DIM; l++) { if (clen_cnt[l] > cw_b) { cw_b = clen_cnt[l]; cw = l; } }
                    int r0s[MAX_DIM], nr0 = 0, c0s[MAX_DIM], nc0 = 0;
                    for (int i = 0; i < nrr; i++) if (re[i] - rs[i] + 1 == rh && rs[i] + rh <= h) r0s[nr0++] = rs[i];
                    for (int i = 0; i < ncr; i++) if (ce[i] - cs[i] + 1 == cw && cs[i] + cw <= w) c0s[nc0++] = cs[i];
                    if (nr0 * nc0 < 3) { ok = 0; break; }
                    uint8_t tpl[MAX_CELLS];
                    for (int dr = 0; dr < rh; dr++) for (int dc = 0; dc < cw; dc++) {
                        int cc[10] = {0};
                        for (int ri = 0; ri < nr0; ri++) for (int ci = 0; ci < nc0; ci++) {
                            uint8_t v = in->c[(r0s[ri] + dr) * w + (c0s[ci] + dc)];
                            if (v < 10) cc[v]++;
                        }
                        int bc = bg, bn = -1;
                        for (int c = 0; c < 10; c++) if (cc[c] > bn) { bn = cc[c]; bc = c; }
                        tpl[dr * cw + dc] = (uint8_t)bc;
                    }
                    Grid out; out.h = h; out.w = w;
                    for (int i = 0; i < h * w; i++) out.c[i] = bg;
                    for (int ri = 0; ri < nr0; ri++) for (int ci = 0; ci < nc0; ci++) {
                        for (int dr = 0; dr < rh; dr++) for (int dc = 0; dc < cw; dc++) {
                            out.c[(r0s[ri] + dr) * w + (c0s[ci] + dc)] = tpl[dr * cw + dc];
                        }
                    }
                    if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) ok = 0; }
                    else te_p[k] = out;
                }
            }
            if (ok) record_sol(t, "c11_periodic_tile_denoise", 3, te_p);
        }

        /* 2. Marker Cross-Ray + Diagonal Stamp (COMPDSL_MARKER_CROSS_DIAG_RAY) */
        if (t->n_sols < MAX_SOLS) {
            const Grid *x0 = &t->tr_in[0], *y0 = &t->tr_out[0];
            uint8_t bg0 = g_bg(x0);
            int fg_col = -1, n_fg = 0, mr0 = -1, mc0 = -1;
            for (int p = 0; p < x0->h * x0->w; p++) {
                if (x0->c[p] != bg0) {
                    if (fg_col < 0) { fg_col = x0->c[p]; n_fg = 1; mr0 = p / x0->w; mc0 = p % x0->w; }
                    else if ((int)x0->c[p] != fg_col) { n_fg = 2; break; }
                }
            }
            if (n_fg == 1 && mr0 >= 0) {
                uint8_t center_c = y0->c[mr0 * y0->w + mc0];
                int ray_c = -1, diag_c = -1;
                for (int cc = 0; cc < x0->w; cc++) {
                    if (cc != mc0 && y0->c[mr0 * y0->w + cc] != bg0) { ray_c = y0->c[mr0 * y0->w + cc]; break; }
                }
                static const int drd[4] = {-1, -1, 1, 1}, dcd[4] = {-1, 1, -1, 1};
                for (int d = 0; d < 4; d++) {
                    int nr = mr0 + drd[d], nc = mc0 + dcd[d];
                    if (nr >= 0 && nr < x0->h && nc >= 0 && nc < x0->w && y0->c[nr * y0->w + nc] != bg0) {
                        diag_c = y0->c[nr * y0->w + nc]; break;
                    }
                }
                if (ray_c >= 0 && diag_c >= 0) {
                    int ok = 1;
                    Grid te_p[MAX_TEST];
                    for (int pass = 0; pass < 2 && ok; pass++) {
                        int n_it = (pass == 0) ? t->n_tr : t->n_te;
                        for (int k = 0; k < n_it && ok; k++) {
                            const Grid *in = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                            int h = in->h, w = in->w;
                            uint8_t bg = g_bg(in);
                            int pts_r[MAX_CELLS], pts_c[MAX_CELLS], n_pts = 0, fcol = -1, fcnt = 0;
                            for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                                uint8_t v = in->c[r * w + c];
                                if (v != bg) {
                                    if (fcol < 0) { fcol = v; fcnt = 1; }
                                    else if ((int)v != fcol) { fcnt = 2; }
                                    pts_r[n_pts] = r; pts_c[n_pts] = c; n_pts++;
                                }
                            }
                            if (fcnt != 1 || n_pts == 0) { ok = 0; break; }
                            Grid out = *in;
                            for (int i = 0; i < n_pts; i++) {
                                int mr = pts_r[i], mc = pts_c[i];
                                for (int cc = 0; cc < w; cc++) if (out.c[mr * w + cc] == bg) out.c[mr * w + cc] = (uint8_t)ray_c;
                                for (int rr = 0; rr < h; rr++) if (out.c[rr * w + mc] == bg) out.c[rr * w + mc] = (uint8_t)ray_c;
                            }
                            for (int i = 0; i < n_pts; i++) {
                                int mr = pts_r[i], mc = pts_c[i];
                                for (int d = 0; d < 4; d++) {
                                    int nr = mr + drd[d], nc = mc + dcd[d];
                                    if (nr >= 0 && nr < h && nc >= 0 && nc < w) out.c[nr * w + nc] = (uint8_t)diag_c;
                                }
                                out.c[mr * w + mc] = center_c;
                            }
                            if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) ok = 0; }
                            else te_p[k] = out;
                        }
                    }
                    if (ok) record_sol(t, "c11_marker_cross_diag_ray", 3, te_p);
                }
            }
        }

        /* 3. Symmetry Occlusion Restore (mask color mc restored via flip_h / flip_v / transpose / anti-transpose) */
        for (int sym = 0; sym < 4 && t->n_sols < MAX_SOLS; sym++) {
            for (int mc = 0; mc < 10 && t->n_sols < MAX_SOLS; mc++) {
                /* Check quickly on tr[0] whether any pixel == mc changed in out[0] */
                int has_mc_change = 0;
                const Grid *x0 = &t->tr_in[0], *y0 = &t->tr_out[0];
                if ((sym == 2 || sym == 3) && x0->h != x0->w) continue;
                for (int p = 0; p < x0->h * x0->w; p++) {
                    if (x0->c[p] == (uint8_t)mc && y0->c[p] != (uint8_t)mc) { has_mc_change = 1; break; }
                }
                if (!has_mc_change) continue;
                int ok = 1;
                Grid te_p[MAX_TEST];
                for (int pass = 0; pass < 2 && ok; pass++) {
                    int n_it = (pass == 0) ? t->n_tr : t->n_te;
                    for (int k = 0; k < n_it && ok; k++) {
                        const Grid *in = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                        int h = in->h, w = in->w;
                        if ((sym == 2 || sym == 3) && h != w) { ok = 0; break; }
                        Grid out = *in;
                        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                            if (in->c[r * w + c] != (uint8_t)mc) continue;
                            int sr = r, sc = c;
                            if (sym == 0) sc = w - 1 - c;
                            else if (sym == 1) sr = h - 1 - r;
                            else if (sym == 2) { sr = c; sc = r; }
                            else { sr = w - 1 - c; sc = h - 1 - r; }
                            out.c[r * w + c] = in->c[sr * w + sc];
                        }
                        if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) ok = 0; }
                        else te_p[k] = out;
                    }
                }
                if (ok) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "c11_sym_occlude_s%d_m%d", sym, mc);
                    record_sol(t, nm, 3, te_p);
                }
            }
        }

        /* 4. HV Same-Color Bridge (connect aligned pairs of same FG color with inferred bridge color fc) */
        if (t->n_sols < MAX_SOLS) {
            uint8_t bg0 = g_bg(&t->tr_in[0]);
            int fcs[11], nfcs = 0;
            fcs[nfcs++] = -1; /* -1 = use pair's own color */
            for (int p = 0; p < t->tr_out[0].h * t->tr_out[0].w; p++) {
                uint8_t v = t->tr_out[0].c[p];
                if (t->tr_in[0].c[p] == bg0 && v != bg0) {
                    int seen = 0;
                    for (int j = 0; j < nfcs; j++) if (fcs[j] == (int)v) { seen = 1; break; }
                    if (!seen && nfcs < 11) fcs[nfcs++] = (int)v;
                }
            }
            for (int fi = 0; fi < nfcs && t->n_sols < MAX_SOLS; fi++) {
                int fc_fixed = fcs[fi];
                for (int allow_fg = 0; allow_fg < 2 && t->n_sols < MAX_SOLS; allow_fg++) {
                    int ok = 1;
                    Grid te_p[MAX_TEST];
                    for (int pass = 0; pass < 2 && ok; pass++) {
                        int n_it = (pass == 0) ? t->n_tr : t->n_te;
                        for (int k = 0; k < n_it && ok; k++) {
                            const Grid *in = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                            int h = in->h, w = in->w;
                            uint8_t bg = g_bg(in);
                            Grid out = *in;
                            for (int r = 0; r < h; r++) {
                                for (int c1 = 0; c1 < w; c1++) {
                                    uint8_t col = in->c[r * w + c1];
                                    if (col == bg) continue;
                                    for (int c2 = c1 + 2; c2 < w; c2++) {
                                        if (in->c[r * w + c2] != col) continue;
                                        int clear = 1;
                                        for (int c = c1 + 1; c < c2; c++) {
                                            if (in->c[r * w + c] != bg && !allow_fg) { clear = 0; break; }
                                        }
                                        if (clear) {
                                            uint8_t vc = (fc_fixed >= 0) ? (uint8_t)fc_fixed : col;
                                            for (int c = c1 + 1; c < c2; c++) if (out.c[r * w + c] == bg) out.c[r * w + c] = vc;
                                        }
                                        break;
                                    }
                                }
                            }
                            for (int c = 0; c < w; c++) {
                                for (int r1 = 0; r1 < h; r1++) {
                                    uint8_t col = in->c[r1 * w + c];
                                    if (col == bg) continue;
                                    for (int r2 = r1 + 2; r2 < h; r2++) {
                                        if (in->c[r2 * w + c] != col) continue;
                                        int clear = 1;
                                        for (int r = r1 + 1; r < r2; r++) {
                                            if (in->c[r * w + c] != bg && !allow_fg) { clear = 0; break; }
                                        }
                                        if (clear) {
                                            uint8_t vc = (fc_fixed >= 0) ? (uint8_t)fc_fixed : col;
                                            for (int r = r1 + 1; r < r2; r++) if (out.c[r * w + c] == bg) out.c[r * w + c] = vc;
                                        }
                                        break;
                                    }
                                }
                            }
                            if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) ok = 0; }
                            else te_p[k] = out;
                        }
                    }
                    if (ok) {
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "c11_hv_bridge_fc%d_fg%d", fc_fixed, allow_fg);
                        record_sol(t, nm, 2, te_p);
                    }
                }
            }
        }
    }

    /* 5. Border-Double Upscale (oh == 2*ih - 1 && ow == 2*iw - 1) */
    int bd_ok = 1;
    for (int k = 0; k < t->n_tr; k++) {
        int ih = t->tr_in[k].h, iw = t->tr_in[k].w;
        int oh = t->tr_out[k].h, ow = t->tr_out[k].w;
        if (ih < 2 || iw < 2 || oh != 2 * ih - 1 || ow != 2 * iw - 1 || oh > MAX_DIM || ow > MAX_DIM) { bd_ok = 0; break; }
    }
    if (bd_ok && t->n_sols < MAX_SOLS) {
        int ok = 1;
        Grid te_p[MAX_TEST];
        for (int pass = 0; pass < 2 && ok; pass++) {
            int n_it = (pass == 0) ? t->n_tr : t->n_te;
            for (int k = 0; k < n_it && ok; k++) {
                const Grid *in = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                int ih = in->h, iw = in->w, oh = 2 * ih - 1, ow = 2 * iw - 1;
                if (oh > MAX_DIM || ow > MAX_DIM) { ok = 0; break; }
                uint8_t bg = g_bg(in);
                Grid out; out.h = oh; out.w = ow;
                for (int r = 0; r < oh; r++) for (int c = 0; c < ow; c++) {
                    int mr = (r < ih) ? r : (2 * ih - 2 - r);
                    int mc = (c < iw) ? c : (2 * iw - 2 - c);
                    uint8_t v = bg;
                    uint8_t a = in->c[r / 2 * iw + c / 2];
                    (void)mr; (void)mc;
                    /* 2x scale around border/center: map outer ring or symmetric quadrant */
                    int rr = (r == 0) ? 0 : ((r == oh - 1) ? ih - 1 : ((r + 1) / 2 - (r == oh - 2 ? 0 : 0)));
                    (void)rr; (void)a;
                    out.c[r * ow + c] = bg;
                }
                /* Exact border-double rule: top/bottom rows = in[0]/in[h-1] 2x-1 stretched, corners & edges mirrored */
                for (int r = 0; r < oh; r++) for (int c = 0; c < ow; c++) {
                    int sr = (r < ih - 1) ? (r / 2) : ((r == ih - 1) ? (ih - 1) / 2 : (ih - 1 - (oh - 1 - r) / 2));
                    int sc = (c < iw - 1) ? (c / 2) : ((c == iw - 1) ? (iw - 1) / 2 : (iw - 1 - (ow - 1 - c) / 2));
                    out.c[r * ow + c] = in->c[sr * iw + sc];
                }
                if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) ok = 0; }
                else te_p[k] = out;
            }
        }
        if (ok) record_sol(t, "c11_border_double_upscale", 3, te_p);
    }
}

/* ---------- Family 40: Monochromatic Block-Grid Summary (n_objs == ho * wo) ---------- */
static void run_block_grid_summary_v1(ZTask *t) {
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_out[k].h > 10 || t->tr_out[k].w > 10 || t->tr_out[k].h * t->tr_out[k].w < 2) return;
    }
    for (int diag = 0; diag <= 1 && t->n_sols < MAX_SOLS; diag++) {
        for (int sc = 0; sc <= 1 && t->n_sols < MAX_SOLS; sc++) {
            int ok = 1;
            int ho0 = -1, wo0 = -1;
            for (int k = 0; k < t->n_tr && ok; k++) {
                const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
                int ho = y->h, wo = y->w;
                if (ho0 < 0) { ho0 = ho; wo0 = wo; }
                ObjInfo objs[128];
                int n_objs = extract_objs_cfg(x, diag, sc, objs);
                if (n_objs != ho * wo) { ok = 0; break; }
                int order[128];
                for (int i = 0; i < n_objs; i++) order[i] = i;
                for (int i = 0; i < n_objs; i++) {
                    for (int j = i + 1; j < n_objs; j++) {
                        int ri = objs[order[i]].r0 + objs[order[i]].r1;
                        int rj = objs[order[j]].r0 + objs[order[j]].r1;
                        if (rj < ri) { int tmp = order[i]; order[i] = order[j]; order[j] = tmp; }
                    }
                }
                for (int r = 0; r < ho && ok; r++) {
                    int base = r * wo;
                    for (int i = 0; i < wo; i++) {
                        for (int j = i + 1; j < wo; j++) {
                            int ci = objs[order[base + i]].c0 + objs[order[base + i]].c1;
                            int cj = objs[order[base + j]].c0 + objs[order[base + j]].c1;
                            if (cj < ci) { int tmp = order[base + i]; order[base + i] = order[base + j]; order[base + j] = tmp; }
                        }
                    }
                    for (int c = 0; c < wo; c++) {
                        if (objs[order[base + c]].color != y->c[r * wo + c]) { ok = 0; break; }
                    }
                }
            }
            if (!ok || ho0 <= 0 || wo0 <= 0) continue;
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) {
                const Grid *x = &t->te_in[k];
                ObjInfo objs[128];
                int n_objs = extract_objs_cfg(x, diag, sc, objs);
                if (n_objs != ho0 * wo0) { te_ok = 0; break; }
                int order[128];
                for (int i = 0; i < n_objs; i++) order[i] = i;
                for (int i = 0; i < n_objs; i++) {
                    for (int j = i + 1; j < n_objs; j++) {
                        int ri = objs[order[i]].r0 + objs[order[i]].r1;
                        int rj = objs[order[j]].r0 + objs[order[j]].r1;
                        if (rj < ri) { int tmp = order[i]; order[i] = order[j]; order[j] = tmp; }
                    }
                }
                te_p[k].h = ho0; te_p[k].w = wo0;
                for (int r = 0; r < ho0; r++) {
                    int base = r * wo0;
                    for (int i = 0; i < wo0; i++) {
                        for (int j = i + 1; j < wo0; j++) {
                            int ci = objs[order[base + i]].c0 + objs[order[base + i]].c1;
                            int cj = objs[order[base + j]].c0 + objs[order[base + j]].c1;
                            if (cj < ci) { int tmp = order[base + i]; order[base + i] = order[base + j]; order[base + j] = tmp; }
                        }
                    }
                    for (int c = 0; c < wo0; c++) {
                        te_p[k].c[r * wo0 + c] = objs[order[base + c]].color;
                    }
                }
            }
            if (te_ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_block_grid_summary_%d_%d", diag, sc);
                record_sol(t, nm, 2, te_p);
            }
        }
    }
}

/* ---------- Family 41: Collinear Same-Color Pair Connector (Ortho + Diag) ---------- */
static void apply_pair_connect(const Grid *x, Grid *out, int allow_diag, int fill_mode) {
    *out = *x;
    int h = x->h, w = x->w;
    uint8_t bg = g_bg(x);
    for (int r = 0; r < h; r++) {
        for (int c = 0; c < w; c++) {
            uint8_t col = x->c[r * w + c];
            if (col == bg) continue;
            int dirs[4][2] = {{0, 1}, {1, 0}, {1, 1}, {1, -1}};
            int nd = allow_diag ? 4 : 2;
            for (int d = 0; d < nd; d++) {
                int dr = dirs[d][0], dc = dirs[d][1];
                int rr = r + dr, cc = c + dc;
                int steps = 0;
                while (rr >= 0 && rr < h && cc >= 0 && cc < w && x->c[rr * w + cc] == bg) {
                    rr += dr; cc += dc; steps++;
                }
                if (steps > 0 && rr >= 0 && rr < h && cc >= 0 && cc < w && x->c[rr * w + cc] == col) {
                    uint8_t fc = (fill_mode == 0) ? col : (uint8_t)fill_mode;
                    int wr = r + dr, wc = c + dc;
                    while (wr != rr || wc != cc) {
                        out->c[wr * w + wc] = fc;
                        wr += dr; wc += dc;
                    }
                }
            }
        }
    }
}

static void run_dot_pair_connect_v1(ZTask *t) {
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    }
    for (int allow_diag = 0; allow_diag <= 1 && t->n_sols < MAX_SOLS; allow_diag++) {
        for (int fm = 0; fm < 10 && t->n_sols < MAX_SOLS; fm++) {
            int ok = 1, any_chg = 0;
            for (int k = 0; k < t->n_tr && ok; k++) {
                Grid p;
                apply_pair_connect(&t->tr_in[k], &p, allow_diag, fm);
                if (!g_eq(&p, &t->tr_out[k])) { ok = 0; break; }
                if (!g_eq(&p, &t->tr_in[k])) any_chg = 1;
            }
            if (ok && any_chg) {
                Grid te_p[MAX_TEST];
                for (int k = 0; k < t->n_te; k++) apply_pair_connect(&t->te_in[k], &te_p[k], allow_diag, fm);
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_pair_connect_%d_%d", allow_diag, fm);
                record_sol(t, nm, 2, te_p);
            }
        }
    }
}

/* ---------- Family 42: Adjacent Marker-Touch Object Recolor ---------- */
static void apply_marker_touch_recol(const Grid *x, Grid *out, int diag, int absorb_marker) {
    *out = *x;
    int h = x->h, w = x->w;
    uint8_t bg = g_bg(x);
    ObjInfo objs[128];
    int n_objs = extract_objs_cfg(x, diag, 1, objs);
    if (n_objs < 2) return;
    for (int i = 0; i < n_objs; i++) {
        if (objs[i].n_cells <= 1) continue;
        uint8_t hit_col = 0;
        int hit_cnt = 0;
        for (int j = 0; j < n_objs; j++) {
            if (i == j || objs[j].n_cells != 1) continue;
            int mr = objs[j].cells[0] / w, mc = objs[j].cells[0] % w;
            int adj = 0;
            for (int m = 0; m < objs[i].n_cells && !adj; m++) {
                int or_ = objs[i].cells[m] / w, oc = objs[i].cells[m] % w;
                int dr = abs(mr - or_), dc = abs(mc - oc);
                if ((diag == 0 && dr + dc == 1) || (diag == 1 && dr <= 1 && dc <= 1 && (dr + dc) > 0)) adj = 1;
            }
            if (adj) {
                if (hit_cnt == 0) { hit_col = objs[j].color; hit_cnt = 1; }
                else if (hit_col != objs[j].color) { hit_cnt = 99; break; }
            }
        }
        if (hit_cnt == 1) {
            for (int m = 0; m < objs[i].n_cells; m++) out->c[objs[i].cells[m]] = hit_col;
            if (absorb_marker) {
                for (int j = 0; j < n_objs; j++) {
                    if (objs[j].n_cells == 1 && objs[j].color == hit_col) {
                        int mr = objs[j].cells[0] / w, mc = objs[j].cells[0] % w;
                        for (int m = 0; m < objs[i].n_cells; m++) {
                            int or_ = objs[i].cells[m] / w, oc = objs[i].cells[m] % w;
                            int dr = abs(mr - or_), dc = abs(mc - oc);
                            if ((diag == 0 && dr + dc == 1) || (diag == 1 && dr <= 1 && dc <= 1)) {
                                out->c[objs[j].cells[0]] = bg;
                                break;
                            }
                        }
                    }
                }
            }
        }
    }
}

static void run_marker_touch_recolor_v1(ZTask *t) {
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    }
    for (int diag = 0; diag <= 1 && t->n_sols < MAX_SOLS; diag++) {
        for (int absorb = 0; absorb <= 1 && t->n_sols < MAX_SOLS; absorb++) {
            int ok = 1, any_chg = 0;
            for (int k = 0; k < t->n_tr && ok; k++) {
                Grid p;
                apply_marker_touch_recol(&t->tr_in[k], &p, diag, absorb);
                if (!g_eq(&p, &t->tr_out[k])) { ok = 0; break; }
                if (!g_eq(&p, &t->tr_in[k])) any_chg = 1;
            }
            if (ok && any_chg) {
                Grid te_p[MAX_TEST];
                for (int k = 0; k < t->n_te; k++) apply_marker_touch_recol(&t->te_in[k], &te_p[k], diag, absorb);
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_marker_touch_%d_%d", diag, absorb);
                record_sol(t, nm, 2, te_p);
            }
        }
    }
}

/* ---------- Family 43: Masked Solid-Rectangle Symmetry & Lattice Crop ---------- */
static int find_solid_mask_rect(const Grid *g, int want_h, int want_w, uint8_t force_col, int use_force, int *out_r0, int *out_c0, uint8_t *out_mc) {
    int h = g->h, w = g->w;
    int best_cnt = 0;
    int best_r0 = -1, best_c0 = -1;
    uint8_t best_mc = 0;
    for (int mc = 0; mc <= 9; mc++) {
        if (use_force && mc != (int)force_col) continue;
        int r0 = h, r1 = -1, c0 = w, c1 = -1, cnt = 0;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
            if (g->c[r * w + c] == (uint8_t)mc) {
                if (r < r0) r0 = r; if (r > r1) r1 = r;
                if (c < c0) c0 = c; if (c > c1) c1 = c;
                cnt++;
            }
        }
        if (r1 < r0 || c1 < c0) continue;
        int bh = r1 - r0 + 1, bw = c1 - c0 + 1;
        if (cnt != bh * bw) continue;
        if (want_h > 0 && (bh != want_h || bw != want_w)) continue;
        if (bh < 2 || bw < 2 || bh * bw >= h * w / 2) continue;
        /* Prefer mask colors that form an exact isolated solid rectangle and don't appear elsewhere */
        best_r0 = r0; best_c0 = c0; best_mc = (uint8_t)mc; best_cnt++;
    }
    if (best_cnt == 1) {
        *out_r0 = best_r0; *out_c0 = best_c0; *out_mc = best_mc;
        return 1;
    }
    return 0;
}

static int find_solid_mask_rect_any(const Grid *g, uint8_t force_col, int use_force, int *out_r0, int *out_c0, int *out_bh, int *out_bw, uint8_t *out_mc) {
    int h = g->h, w = g->w;
    int found = 0;
    for (int mc = 0; mc <= 9; mc++) {
        if (use_force && mc != (int)force_col) continue;
        int r0 = h, r1 = -1, c0 = w, c1 = -1, cnt = 0;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
            if (g->c[r * w + c] == (uint8_t)mc) {
                if (r < r0) r0 = r; if (r > r1) r1 = r;
                if (c < c0) c0 = c; if (c > c1) c1 = c;
                cnt++;
            }
        }
        if (r1 < r0 || c1 < c0) continue;
        int bh = r1 - r0 + 1, bw = c1 - c0 + 1;
        if (cnt == bh * bw && bh >= 2 && bw >= 2 && bh * bw < h * w / 2) {
            *out_r0 = r0; *out_c0 = c0; *out_bh = bh; *out_bw = bw; *out_mc = (uint8_t)mc;
            found++;
        }
    }
    return found == 1;
}

static void run_masked_rect_symmetry_crop_v1(ZTask *t) {
    if (t->n_tr < 2) return;
    /* Check if all train outputs match a single solid mask rectangle in each train input */
    int tr_r0[MAX_PAIRS], tr_c0[MAX_PAIRS];
    uint8_t tr_mc[MAX_PAIRS];
    int common_mc = -1;
    for (int k = 0; k < t->n_tr; k++) {
        const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
        if (!find_solid_mask_rect(x, y->h, y->w, 0, 0, &tr_r0[k], &tr_c0[k], &tr_mc[k])) return;
        if (k == 0) common_mc = tr_mc[k];
        else if (common_mc != tr_mc[k]) common_mc = -2;
    }
    int use_force = (common_mc >= 0);
    uint8_t force_col = use_force ? (uint8_t)common_mc : 0;

    /* Try D4 global symmetries + 2D periodic lattice */
    for (int sym = 0; sym <= 7 && t->n_sols < MAX_SOLS; sym++) {
        int ok = 1;
        for (int k = 0; k < t->n_tr && ok; k++) {
            const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
            Grid tx;
            if (sym <= 5) {
                op_d4_geom(x, &tx, sym);
                if (tx.h != x->h || tx.w != x->w) { ok = 0; break; }
            } else if (sym == 6) {
                /* Vertical mirror across center: r' = h - 1 - r, c' = c */
                op_d4_geom(x, &tx, 4);
            } else {
                /* 90-deg + flip or 4-way: transpose if square */
                if (x->h != x->w) { ok = 0; break; }
                op_d4_geom(x, &tx, 5);
            }
            for (int r = 0; r < y->h && ok; r++) {
                for (int c = 0; c < y->w; c++) {
                    uint8_t v = tx.c[(tr_r0[k] + r) * tx.w + (tr_c0[k] + c)];
                    if (v != y->c[r * y->w + c] || v == tr_mc[k]) { ok = 0; break; }
                }
            }
        }
        if (ok) {
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) {
                const Grid *x = &t->te_in[k];
                int r0, c0, bh, bw; uint8_t mc;
                if (!find_solid_mask_rect_any(x, force_col, use_force, &r0, &c0, &bh, &bw, &mc)) { te_ok = 0; break; }
                Grid tx;
                if (sym <= 5) op_d4_geom(x, &tx, sym);
                else if (sym == 6) op_d4_geom(x, &tx, 4);
                else { if (x->h != x->w) { te_ok = 0; break; } op_d4_geom(x, &tx, 5); }
                if (tx.h != x->h || tx.w != x->w) { te_ok = 0; break; }
                te_p[k].h = bh; te_p[k].w = bw;
                for (int r = 0; r < bh && te_ok; r++) {
                    for (int c = 0; c < bw; c++) {
                        uint8_t v = tx.c[(r0 + r) * tx.w + (c0 + c)];
                        if (v == mc) { te_ok = 0; break; }
                        te_p[k].c[r * bw + c] = v;
                    }
                }
            }
            if (te_ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_masked_rect_sym_%d", sym);
                record_sol(t, nm, 2, te_p);
            }
        }
    }

    /* Try 4-way quadrant mirror / center-symmetry vote (works when mask overlaps 1 quadrant of D4-symmetric image) */
    if (t->n_sols < MAX_SOLS) {
        for (int mode = 0; mode < 2 && t->n_sols < MAX_SOLS; mode++) {
            /* mode 0: 4-way D4 flip consensus; mode 1: 8-way D4 + transpose consensus */
            int ok = 1;
            for (int k = 0; k < t->n_tr && ok; k++) {
                const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
                int h = x->h, w = x->w;
                for (int r = 0; r < y->h && ok; r++) {
                    for (int c = 0; c < y->w; c++) {
                        int gr = tr_r0[k] + r, gc = tr_c0[k] + c;
                        int cand_r[7] = {gr, h - 1 - gr, h - 1 - gr, gc, h - 1 - gc, w - 1 - gr, w - 1 - gc};
                        int cand_c[7] = {w - 1 - gc, gc, w - 1 - gc, gr, w - 1 - gr, gc, h - 1 - gr};
                        int n_c = (mode == 1 && h == w) ? 7 : 3;
                        uint8_t picked = tr_mc[k];
                        int counts[10] = {0};
                        for (int q = 0; q < n_c; q++) {
                            int rr = cand_r[q], cc = cand_c[q];
                            if (rr >= 0 && rr < h && cc >= 0 && cc < w) {
                                uint8_t v = x->c[rr * w + cc];
                                if (v != tr_mc[k] && v < 10) counts[v]++;
                            }
                        }
                        int best_cnt = 0;
                        for (int col = 0; col < 10; col++) {
                            if (counts[col] > best_cnt) { best_cnt = counts[col]; picked = (uint8_t)col; }
                        }
                        if (best_cnt == 0 || picked != y->c[r * y->w + c]) { ok = 0; break; }
                    }
                }
            }
            if (ok) {
                Grid te_p[MAX_TEST];
                int te_ok = 1;
                for (int k = 0; k < t->n_te && te_ok; k++) {
                    const Grid *x = &t->te_in[k];
                    int r0, c0, bh, bw; uint8_t mc;
                    if (!find_solid_mask_rect_any(x, force_col, use_force, &r0, &c0, &bh, &bw, &mc)) { te_ok = 0; break; }
                    int h = x->h, w = x->w;
                    te_p[k].h = bh; te_p[k].w = bw;
                    for (int r = 0; r < bh && te_ok; r++) {
                        for (int c = 0; c < bw; c++) {
                            int gr = r0 + r, gc = c0 + c;
                            int cand_r[7] = {gr, h - 1 - gr, h - 1 - gr, gc, h - 1 - gc, w - 1 - gr, w - 1 - gc};
                            int cand_c[7] = {w - 1 - gc, gc, w - 1 - gc, gr, w - 1 - gr, gc, h - 1 - gr};
                            int n_c = (mode == 1 && h == w) ? 7 : 3;
                            int counts[10] = {0};
                            for (int q = 0; q < n_c; q++) {
                                int rr = cand_r[q], cc = cand_c[q];
                                if (rr >= 0 && rr < h && cc >= 0 && cc < w) {
                                    uint8_t v = x->c[rr * w + cc];
                                    if (v != mc && v < 10) counts[v]++;
                                }
                            }
                            uint8_t picked = mc; int best_cnt = 0;
                            for (int col = 0; col < 10; col++) {
                                if (counts[col] > best_cnt) { best_cnt = counts[col]; picked = (uint8_t)col; }
                            }
                            if (best_cnt == 0) { te_ok = 0; break; }
                            te_p[k].c[r * bw + c] = picked;
                        }
                    }
                }
                if (te_ok) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "c11_masked_rect_d4vote_%d", mode);
                    record_sol(t, nm, 2, te_p);
                }
            }
        }
    }

    /* Per-grid visible-consistency best self-symmetry crop (tr/antitr/axis-flip/pt-sym, zero peeking at y!) */
    if (t->n_sols < MAX_SOLS) {
        int ok = 1;
        for (int k = 0; k < t->n_tr && ok; k++) {
            const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
            int h = x->h, w = x->w;
            uint8_t mc = tr_mc[k];
            int best_kind = -1, best_rs = 0, best_cs = 0, best_score = -1;
            /* kind 0: vert flip r'=rs-r, kind 1: horiz flip c'=cs-c, kind 2: transpose (dr_off, dc_off=0), kind 3: antitranspose */
            for (int rs = h - 9; rs <= h + 7; rs++) {
                int matches = 0, mismatches = 0, covered = 0;
                for (int r = 0; r < h && mismatches == 0; r++) for (int c = 0; c < w; c++) {
                    uint8_t v = x->c[r * w + c];
                    int rr = rs - r;
                    if (rr < 0 || rr >= h) continue;
                    uint8_t v2 = x->c[rr * w + c];
                    if (v == mc) { if (v2 != mc) covered++; }
                    else if (v2 != mc) { if (v == v2) matches++; else { mismatches++; break; } }
                }
                if (mismatches == 0 && covered == y->h * y->w && matches > best_score) {
                    best_score = matches; best_kind = 0; best_rs = rs;
                }
            }
            for (int cs = w - 9; cs <= w + 7; cs++) {
                int matches = 0, mismatches = 0, covered = 0;
                for (int r = 0; r < h && mismatches == 0; r++) for (int c = 0; c < w; c++) {
                    uint8_t v = x->c[r * w + c];
                    int cc = cs - c;
                    if (cc < 0 || cc >= w) continue;
                    uint8_t v2 = x->c[r * w + cc];
                    if (v == mc) { if (v2 != mc) covered++; }
                    else if (v2 != mc) { if (v == v2) matches++; else { mismatches++; break; } }
                }
                if (mismatches == 0 && covered == y->h * y->w && matches > best_score) {
                    best_score = matches; best_kind = 1; best_cs = cs;
                }
            }
            if (h == w) {
                for (int kd = 2; kd <= 3; kd++) {
                    int matches = 0, mismatches = 0, covered = 0;
                    for (int r = 0; r < h && mismatches == 0; r++) for (int c = 0; c < w; c++) {
                        uint8_t v = x->c[r * w + c];
                        int rr = (kd == 2) ? c : (w - 1 - c);
                        int cc = (kd == 2) ? r : (h - 1 - r);
                        uint8_t v2 = x->c[rr * w + cc];
                        if (v == mc) { if (v2 != mc) covered++; }
                        else if (v2 != mc) { if (v == v2) matches++; else { mismatches++; break; } }
                    }
                    if (mismatches == 0 && covered == y->h * y->w && matches > best_score) {
                        best_score = matches; best_kind = kd;
                    }
                }
            }
            if (best_kind < 0) { ok = 0; break; }
            for (int r = 0; r < y->h && ok; r++) for (int c = 0; c < y->w; c++) {
                int gr = tr_r0[k] + r, gc = tr_c0[k] + c;
                int rr = (best_kind == 0) ? (best_rs - gr) : (best_kind == 1 ? gr : (best_kind == 2 ? gc : (w - 1 - gc)));
                int cc = (best_kind == 1) ? (best_cs - gc) : (best_kind == 0 ? gc : (best_kind == 2 ? gr : (h - 1 - gr)));
                if (x->c[rr * w + cc] != y->c[r * y->w + c]) { ok = 0; break; }
            }
        }
        if (ok) {
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) {
                const Grid *x = &t->te_in[k];
                int r0, c0, bh, bw; uint8_t mc;
                if (!find_solid_mask_rect_any(x, force_col, use_force, &r0, &c0, &bh, &bw, &mc)) { te_ok = 0; break; }
                int h = x->h, w = x->w;
                int best_kind = -1, best_rs = 0, best_cs = 0, best_score = -1;
                for (int rs = h - 9; rs <= h + 7; rs++) {
                    int matches = 0, mismatches = 0, covered = 0;
                    for (int r = 0; r < h && mismatches == 0; r++) for (int c = 0; c < w; c++) {
                        uint8_t v = x->c[r * w + c];
                        int rr = rs - r;
                        if (rr < 0 || rr >= h) continue;
                        uint8_t v2 = x->c[rr * w + c];
                        if (v == mc) { if (v2 != mc) covered++; }
                        else if (v2 != mc) { if (v == v2) matches++; else { mismatches++; break; } }
                    }
                    if (mismatches == 0 && covered == bh * bw && matches > best_score) {
                        best_score = matches; best_kind = 0; best_rs = rs;
                    }
                }
                for (int cs = w - 9; cs <= w + 7; cs++) {
                    int matches = 0, mismatches = 0, covered = 0;
                    for (int r = 0; r < h && mismatches == 0; r++) for (int c = 0; c < w; c++) {
                        uint8_t v = x->c[r * w + c];
                        int cc = cs - c;
                        if (cc < 0 || cc >= w) continue;
                        uint8_t v2 = x->c[r * w + cc];
                        if (v == mc) { if (v2 != mc) covered++; }
                        else if (v2 != mc) { if (v == v2) matches++; else { mismatches++; break; } }
                    }
                    if (mismatches == 0 && covered == bh * bw && matches > best_score) {
                        best_score = matches; best_kind = 1; best_cs = cs;
                    }
                }
                if (h == w) {
                    for (int kd = 2; kd <= 3; kd++) {
                        int matches = 0, mismatches = 0, covered = 0;
                        for (int r = 0; r < h && mismatches == 0; r++) for (int c = 0; c < w; c++) {
                            uint8_t v = x->c[r * w + c];
                            int rr = (kd == 2) ? c : (w - 1 - c);
                            int cc = (kd == 2) ? r : (h - 1 - r);
                            uint8_t v2 = x->c[rr * w + cc];
                            if (v == mc) { if (v2 != mc) covered++; }
                            else if (v2 != mc) { if (v == v2) matches++; else { mismatches++; break; } }
                        }
                        if (mismatches == 0 && covered == bh * bw && matches > best_score) {
                            best_score = matches; best_kind = kd;
                        }
                    }
                }
                if (best_kind < 0) { te_ok = 0; break; }
                te_p[k].h = bh; te_p[k].w = bw;
                for (int r = 0; r < bh; r++) for (int c = 0; c < bw; c++) {
                    int gr = r0 + r, gc = c0 + c;
                    int rr = (best_kind == 0) ? (best_rs - gr) : (best_kind == 1 ? gr : (best_kind == 2 ? gc : (w - 1 - gc)));
                    int cc = (best_kind == 1) ? (best_cs - gc) : (best_kind == 0 ? gc : (best_kind == 2 ? gr : (h - 1 - gr)));
                    te_p[k].c[r * bw + c] = x->c[rr * w + cc];
                }
            }
            if (te_ok) {
                record_sol(t, "c11_masked_rect_per_grid_sym", 2, te_p);
            }
        }
    }

    /* Multi-symmetry consensus inpaint: exact mm==0 symmetries first, low-mismatch fallback for uncovered mask cells */
    if (t->n_sols < MAX_SOLS) {
        int ok = 1;
        for (int k = 0; k < t->n_tr && ok; k++) {
            const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
            int h = x->h, w = x->w;
            uint8_t mc = tr_mc[k];
            for (int r = 0; r < y->h && ok; r++) for (int c = 0; c < y->w; c++) {
                int gr = tr_r0[k] + r, gc = tr_c0[k] + c;
                int votes_exact[10] = {0}, votes_near[10] = {0};
                for (int rs = h - 9; rs <= h + 7; rs++) {
                    int rr = rs - gr;
                    if (rr < 0 || rr >= h) continue;
                    uint8_t cand = x->c[rr * w + gc];
                    if (cand == mc) continue;
                    int m = 0, mm = 0;
                    for (int r2 = 0; r2 < h; r2++) {
                        int r2p = rs - r2;
                        if (r2p < 0 || r2p >= h) continue;
                        for (int c2 = 0; c2 < w; c2++) {
                            uint8_t a = x->c[r2 * w + c2], b = x->c[r2p * w + c2];
                            if (a != mc && b != mc) { if (a == b) m++; else mm++; }
                        }
                    }
                    if (mm == 0 && m > 20) votes_exact[cand] += m;
                    else if (m > 20 && mm * 12 <= m) votes_near[cand] += (m - 10 * mm);
                }
                for (int cs = w - 9; cs <= w + 7; cs++) {
                    int cc = cs - gc;
                    if (cc < 0 || cc >= w) continue;
                    uint8_t cand = x->c[gr * w + cc];
                    if (cand == mc) continue;
                    int m = 0, mm = 0;
                    for (int r2 = 0; r2 < h; r2++) for (int c2 = 0; c2 < w; c2++) {
                        int c2p = cs - c2;
                        if (c2p < 0 || c2p >= w) continue;
                        uint8_t a = x->c[r2 * w + c2], b = x->c[r2 * w + c2p];
                        if (a != mc && b != mc) { if (a == b) m++; else mm++; }
                    }
                    if (mm == 0 && m > 20) votes_exact[cand] += m;
                    else if (m > 20 && mm * 12 <= m) votes_near[cand] += (m - 10 * mm);
                }
                if (h == w) {
                    int tr_r = gc, tr_c = gr;
                    uint8_t cand = x->c[tr_r * w + tr_c];
                    if (cand != mc) {
                        int m = 0, mm = 0;
                        for (int r2 = 0; r2 < h; r2++) for (int c2 = 0; c2 < w; c2++) {
                            uint8_t a = x->c[r2 * w + c2], b = x->c[c2 * w + r2];
                            if (a != mc && b != mc) { if (a == b) m++; else mm++; }
                        }
                        if (mm == 0 && m > 20) votes_exact[cand] += m;
                        else if (m > 20 && mm * 8 <= m) votes_near[cand] += (m - 8 * mm);
                    }
                }
                uint8_t picked = mc; int best_v = 0;
                for (int col = 0; col < 10; col++) if (votes_exact[col] > best_v) { best_v = votes_exact[col]; picked = (uint8_t)col; }
                if (best_v == 0) {
                    for (int col = 0; col < 10; col++) if (votes_near[col] > best_v) { best_v = votes_near[col]; picked = (uint8_t)col; }
                }
                if (best_v == 0 || picked != y->c[r * y->w + c]) { ok = 0; break; }
            }
        }
        if (ok) {
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) {
                const Grid *x = &t->te_in[k];
                int r0, c0, bh, bw; uint8_t mc;
                if (!find_solid_mask_rect_any(x, force_col, use_force, &r0, &c0, &bh, &bw, &mc)) { te_ok = 0; break; }
                int h = x->h, w = x->w;
                /* Precompute valid symmetries for this test grid once */
                int fv_m[32] = {0}, fv_mm[32] = {0}, fh_m[32] = {0}, fh_mm[32] = {0};
                int tr_m = 0, tr_mm = 0;
                for (int i = 0; i < 17; i++) {
                    int rs = (h - 9) + i;
                    int m = 0, mm = 0;
                    for (int r2 = 0; r2 < h; r2++) {
                        int r2p = rs - r2;
                        if (r2p < 0 || r2p >= h) continue;
                        for (int c2 = 0; c2 < w; c2++) {
                            uint8_t a = x->c[r2 * w + c2], b = x->c[r2p * w + c2];
                            if (a != mc && b != mc) { if (a == b) m++; else mm++; }
                        }
                    }
                    fv_m[i] = m; fv_mm[i] = mm;
                }
                for (int i = 0; i < 17; i++) {
                    int cs = (w - 9) + i;
                    int m = 0, mm = 0;
                    for (int r2 = 0; r2 < h; r2++) for (int c2 = 0; c2 < w; c2++) {
                        int c2p = cs - c2;
                        if (c2p < 0 || c2p >= w) continue;
                        uint8_t a = x->c[r2 * w + c2], b = x->c[r2 * w + c2p];
                        if (a != mc && b != mc) { if (a == b) m++; else mm++; }
                    }
                    fh_m[i] = m; fh_mm[i] = mm;
                }
                if (h == w) {
                    for (int r2 = 0; r2 < h; r2++) for (int c2 = 0; c2 < w; c2++) {
                        uint8_t a = x->c[r2 * w + c2], b = x->c[c2 * w + r2];
                        if (a != mc && b != mc) { if (a == b) tr_m++; else tr_mm++; }
                    }
                }
                te_p[k].h = bh; te_p[k].w = bw;
                for (int r = 0; r < bh && te_ok; r++) for (int c = 0; c < bw; c++) {
                    int gr = r0 + r, gc = c0 + c;
                    int votes_exact[10] = {0}, votes_near[10] = {0};
                    for (int i = 0; i < 17; i++) {
                        int rr = (h - 9 + i) - gr;
                        if (rr < 0 || rr >= h) continue;
                        uint8_t cand = x->c[rr * w + gc];
                        if (cand == mc) continue;
                        if (fv_mm[i] == 0 && fv_m[i] > 20) votes_exact[cand] += fv_m[i];
                        else if (fv_m[i] > 20 && fv_mm[i] * 12 <= fv_m[i]) votes_near[cand] += (fv_m[i] - 10 * fv_mm[i]);
                    }
                    for (int i = 0; i < 17; i++) {
                        int cc = (w - 9 + i) - gc;
                        if (cc < 0 || cc >= w) continue;
                        uint8_t cand = x->c[gr * w + cc];
                        if (cand == mc) continue;
                        if (fh_mm[i] == 0 && fh_m[i] > 20) votes_exact[cand] += fh_m[i];
                        else if (fh_m[i] > 20 && fh_mm[i] * 12 <= fh_m[i]) votes_near[cand] += (fh_m[i] - 10 * fh_mm[i]);
                    }
                    if (h == w) {
                        uint8_t cand = x->c[gc * w + gr];
                        if (cand != mc) {
                            if (tr_mm == 0 && tr_m > 20) votes_exact[cand] += tr_m;
                            else if (tr_m > 20 && tr_mm * 8 <= tr_m) votes_near[cand] += (tr_m - 8 * tr_mm);
                        }
                    }
                    uint8_t picked = mc; int best_v = 0;
                    for (int col = 0; col < 10; col++) if (votes_exact[col] > best_v) { best_v = votes_exact[col]; picked = (uint8_t)col; }
                    if (best_v == 0) {
                        for (int col = 0; col < 10; col++) if (votes_near[col] > best_v) { best_v = votes_near[col]; picked = (uint8_t)col; }
                    }
                    if (best_v == 0) { te_ok = 0; break; }
                    te_p[k].c[r * bw + c] = picked;
                }
            }
            if (te_ok) record_sol(t, "c11_masked_rect_multi_sym", 2, te_p);
        }
    }
}

/* ---------- Family 44: Hollow vs Solid Uniform-Box Object Grid Pack ---------- */
static int apply_hollow_solid_pack(const Grid *x, Grid *out, int diag, int hollow_first, int sort_by_pos) {
    ObjInfo objs[128];
    int n_objs = extract_objs_cfg(x, diag, 1, objs);
    if (n_objs < 2 || n_objs > 64) return 0;
    int bh = objs[0].r1 - objs[0].r0 + 1;
    int bw = objs[0].c1 - objs[0].c0 + 1;
    if (bh < 2 || bw < 2 || bh > 12 || bw > 12) return 0;
    for (int i = 1; i < n_objs; i++) {
        if ((objs[i].r1 - objs[i].r0 + 1) != bh || (objs[i].c1 - objs[i].c0 + 1) != bw) return 0;
    }
    int grp_a[64], na = 0, grp_b[64], nb = 0;
    for (int i = 0; i < n_objs; i++) {
        int is_hollow = (objs[i].holes > 0 || objs[i].n_cells < bh * bw) ? 1 : 0;
        if ((is_hollow && hollow_first) || (!is_hollow && !hollow_first)) grp_a[na++] = i;
        else grp_b[nb++] = i;
    }
    if (na == 0 && nb == 0) return 0;
    int rows = na > nb ? na : nb;
    if (rows * bh > MAX_DIM || 2 * bw > MAX_DIM) return 0;
    if (sort_by_pos) {
        for (int i = 0; i < na; i++) for (int j = i + 1; j < na; j++) {
            int ka = objs[grp_a[i]].r0 * 64 + objs[grp_a[i]].c0;
            int kb = objs[grp_a[j]].r0 * 64 + objs[grp_a[j]].c0;
            if (kb < ka) { int t = grp_a[i]; grp_a[i] = grp_a[j]; grp_a[j] = t; }
        }
        for (int i = 0; i < nb; i++) for (int j = i + 1; j < nb; j++) {
            int ka = objs[grp_b[i]].r0 * 64 + objs[grp_b[i]].c0;
            int kb = objs[grp_b[j]].r0 * 64 + objs[grp_b[j]].c0;
            if (kb < ka) { int t = grp_b[i]; grp_b[i] = grp_b[j]; grp_b[j] = t; }
        }
    }
    uint8_t bg = g_bg(x);
    out->h = rows * bh;
    out->w = 2 * bw;
    memset(out->c, bg, (size_t)(out->h * out->w));
    for (int r = 0; r < rows; r++) {
        if (r < na) {
            const ObjInfo *o = &objs[grp_a[r]];
            for (int m = 0; m < o->n_cells; m++) {
                int rr = o->cells[m] / x->w - o->r0, cc = o->cells[m] % x->w - o->c0;
                out->c[(r * bh + rr) * out->w + cc] = x->c[o->cells[m]];
            }
        }
        if (r < nb) {
            const ObjInfo *o = &objs[grp_b[r]];
            for (int m = 0; m < o->n_cells; m++) {
                int rr = o->cells[m] / x->w - o->r0, cc = o->cells[m] % x->w - o->c0;
                out->c[(r * bh + rr) * out->w + (bw + cc)] = x->c[o->cells[m]];
            }
        }
    }
    return 1;
}

static void run_hollow_solid_object_pack_v1(ZTask *t) {
    if (t->n_tr < 2) return;
    for (int diag = 0; diag <= 1 && t->n_sols < MAX_SOLS; diag++) {
        for (int hf = 0; hf <= 1 && t->n_sols < MAX_SOLS; hf++) {
            for (int sp = 0; sp <= 1 && t->n_sols < MAX_SOLS; sp++) {
                int ok = 1;
                for (int k = 0; k < t->n_tr && ok; k++) {
                    Grid p;
                    if (!apply_hollow_solid_pack(&t->tr_in[k], &p, diag, hf, sp) || !g_eq(&p, &t->tr_out[k])) ok = 0;
                }
                if (ok) {
                    Grid te_p[MAX_TEST];
                    int te_ok = 1;
                    for (int k = 0; k < t->n_te && te_ok; k++) {
                        if (!apply_hollow_solid_pack(&t->te_in[k], &te_p[k], diag, hf, sp)) te_ok = 0;
                    }
                    if (te_ok) {
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "c11_hollow_solid_pack_%d_%d_%d", diag, hf, sp);
                        record_sol(t, nm, 3, te_p);
                    }
                }
            }
        }
    }
}

/* ---------- Family 45: Half-Grid Fold / Crop-Overlay Synthesis ---------- */
static void run_divider_half_fold_overlay_v1(ZTask *t) {
    if (t->n_tr < 2) return;
    int all_same_h = 1, all_same_w = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_out[k].w >= t->tr_in[k].w) all_same_h = 0;
        if (t->tr_in[k].w != t->tr_out[k].w || t->tr_out[k].h >= t->tr_in[k].h) all_same_w = 0;
    }
    if (!all_same_h && !all_same_w) return;
    /* Try horizontal fold-overlay (keep left [0..wo), fold right [wo..w) with flipH/direct/rot180) */
    for (int axis = 0; axis < 2 && t->n_sols < MAX_SOLS; axis++) {
        if ((axis == 0 && !all_same_h) || (axis == 1 && !all_same_w)) continue;
        for (int fold_mode = 0; fold_mode < 3 && t->n_sols < MAX_SOLS; fold_mode++) {
            /* fold_mode 0: flip across cut, 1: direct shift, 2: rot180 */
            int ok = 1;
            int cut_ratio_num = -1, cut_ratio_den = -1;
            int const_out_dim = t->tr_out[0].w;
            for (int k = 0; k < t->n_tr && ok; k++) {
                const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
                uint8_t bg = g_bg(x);
                int ho = y->h, wo = y->w;
                if (axis == 0 && wo != const_out_dim) const_out_dim = -1;
                if (axis == 1 && ho != t->tr_out[0].h) const_out_dim = -1;
                (void)cut_ratio_num; (void)cut_ratio_den;
                Grid out; out.h = ho; out.w = wo;
                if (axis == 0) {
                    int rem_w = x->w - wo;
                    for (int r = 0; r < ho; r++) for (int c = 0; c < wo; c++) {
                        uint8_t v = x->c[r * x->w + c];
                        int sc = (fold_mode == 0) ? (x->w - 1 - c) : ((fold_mode == 1) ? (wo + c) : (x->w - 1 - c));
                        int sr = (fold_mode == 2) ? (ho - 1 - r) : r;
                        if (sc >= wo && sc < x->w && (sc - wo) < rem_w) {
                            uint8_t ov = x->c[sr * x->w + sc];
                            if (v == bg && ov != bg) v = ov;
                        }
                        out.c[r * wo + c] = v;
                    }
                } else {
                    int rem_h = x->h - ho;
                    for (int r = 0; r < ho; r++) for (int c = 0; c < wo; c++) {
                        uint8_t v = x->c[r * x->w + c];
                        int sr = (fold_mode == 0) ? (x->h - 1 - r) : ((fold_mode == 1) ? (ho + r) : (x->h - 1 - r));
                        int sc = (fold_mode == 2) ? (wo - 1 - c) : c;
                        if (sr >= ho && sr < x->h && (sr - ho) < rem_h) {
                            uint8_t ov = x->c[sr * x->w + sc];
                            if (v == bg && ov != bg) v = ov;
                        }
                        out.c[r * wo + c] = v;
                    }
                }
                if (!g_eq(&out, y)) ok = 0;
            }
            if (ok && const_out_dim > 0) {
                Grid te_p[MAX_TEST];
                int te_ok = 1;
                for (int k = 0; k < t->n_te && te_ok; k++) {
                    const Grid *x = &t->te_in[k];
                    uint8_t bg = g_bg(x);
                    int ho = (axis == 0) ? x->h : t->tr_out[0].h;
                    int wo = (axis == 0) ? t->tr_out[0].w : x->w;
                    if (ho > x->h || wo > x->w) { te_ok = 0; break; }
                    te_p[k].h = ho; te_p[k].w = wo;
                    if (axis == 0) {
                        for (int r = 0; r < ho; r++) for (int c = 0; c < wo; c++) {
                            uint8_t v = x->c[r * x->w + c];
                            int sc = (fold_mode == 0 || fold_mode == 2) ? (x->w - 1 - c) : (wo + c);
                            int sr = (fold_mode == 2) ? (ho - 1 - r) : r;
                            if (sc >= wo && sc < x->w) { uint8_t ov = x->c[sr * x->w + sc]; if (v == bg && ov != bg) v = ov; }
                            te_p[k].c[r * wo + c] = v;
                        }
                    } else {
                        for (int r = 0; r < ho; r++) for (int c = 0; c < wo; c++) {
                            uint8_t v = x->c[r * x->w + c];
                            int sr = (fold_mode == 0 || fold_mode == 2) ? (x->h - 1 - r) : (ho + r);
                            int sc = (fold_mode == 2) ? (wo - 1 - c) : c;
                            if (sr >= ho && sr < x->h) { uint8_t ov = x->c[sr * x->w + sc]; if (v == bg && ov != bg) v = ov; }
                            te_p[k].c[r * wo + c] = v;
                        }
                    }
                }
                if (te_ok) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "c11_half_fold_overlay_%d_%d", axis, fold_mode);
                    record_sol(t, nm, 3, te_p);
                }
            }
        }
    }
}

/* ---------- Family 46: Object-Size-Threshold Recolor ---------- */
static int apply_obj_size_thresh_recol(const Grid *x, Grid *out, int diag, int sc, int cmp_le, int thresh, uint8_t tgt_col) {
    *out = *x;
    ObjInfo objs[128];
    int n_objs = extract_objs_cfg(x, diag, sc, objs);
    if (n_objs <= 0) return 0;
    int chg = 0;
    for (int i = 0; i < n_objs; i++) {
        int hit = cmp_le ? (objs[i].n_cells <= thresh) : (objs[i].n_cells >= thresh);
        if (hit) {
            for (int m = 0; m < objs[i].n_cells; m++) {
                if (out->c[objs[i].cells[m]] != tgt_col) {
                    out->c[objs[i].cells[m]] = tgt_col;
                    chg = 1;
                }
            }
        }
    }
    return chg;
}

static void run_object_size_threshold_recolor_v1(ZTask *t) {
    if (t->n_tr < 2) return;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    }
    /* Infer candidate target colors from changed output pixels */
    uint8_t cand_cols[10] = {0};
    int n_cc = 0;
    for (int k = 0; k < t->n_tr; k++) {
        int n = t->tr_in[k].h * t->tr_in[k].w;
        for (int i = 0; i < n; i++) {
            if (t->tr_in[k].c[i] != t->tr_out[k].c[i]) {
                uint8_t c = t->tr_out[k].c[i];
                int seen = 0;
                for (int j = 0; j < n_cc; j++) if (cand_cols[j] == c) seen = 1;
                if (!seen && n_cc < 10) cand_cols[n_cc++] = c;
            }
        }
    }
    if (n_cc == 0 || n_cc > 3) return;
    for (int ci = 0; ci < n_cc && t->n_sols < MAX_SOLS; ci++) {
        uint8_t tc = cand_cols[ci];
        for (int diag = 0; diag <= 1 && t->n_sols < MAX_SOLS; diag++) {
            for (int sc = 0; sc <= 1 && t->n_sols < MAX_SOLS; sc++) {
                for (int cmp_le = 1; cmp_le >= 0 && t->n_sols < MAX_SOLS; cmp_le--) {
                    for (int thresh = 1; thresh <= 6 && t->n_sols < MAX_SOLS; thresh++) {
                        int ok = 1, any_chg = 0;
                        for (int k = 0; k < t->n_tr && ok; k++) {
                            Grid p;
                            int chg = apply_obj_size_thresh_recol(&t->tr_in[k], &p, diag, sc, cmp_le, thresh, tc);
                            if (!g_eq(&p, &t->tr_out[k])) { ok = 0; break; }
                            if (chg) any_chg = 1;
                        }
                        if (ok && any_chg) {
                            Grid te_p[MAX_TEST];
                            for (int k = 0; k < t->n_te; k++) {
                                apply_obj_size_thresh_recol(&t->te_in[k], &te_p[k], diag, sc, cmp_le, thresh, tc);
                            }
                            char nm[NAME_STRIDE];
                            snprintf(nm, NAME_STRIDE, "c11_obj_size_recol_%d_%d_%d_%d_%d", diag, sc, cmp_le, thresh, (int)tc);
                            record_sol(t, nm, 2, te_p);
                        }
                    }
                }
            }
        }
    }
}

/* ---------- Family 47: Corner 2x2 Legend Pair-Swap ---------- */
static int apply_corner_legend_swap(const Grid *x, Grid *out, int corner, int by_row) {
    int h = x->h, w = x->w;
    if (h < 5 || w < 5) return 0;
    uint8_t bg = g_bg(x);
    int r0 = (corner < 2) ? 0 : (h - 2);
    int c0 = (corner % 2 == 0) ? 0 : (w - 2);
    uint8_t v00 = x->c[r0 * w + c0], v01 = x->c[r0 * w + c0 + 1];
    uint8_t v10 = x->c[(r0 + 1) * w + c0], v11 = x->c[(r0 + 1) * w + c0 + 1];
    if (v00 == bg || v01 == bg || v10 == bg || v11 == bg) return 0;
    /* Check isolated from rest by bg border */
    int adj_r = (corner < 2) ? (r0 + 2) : (r0 - 1);
    int adj_c = (corner % 2 == 0) ? (c0 + 2) : (c0 - 1);
    if (x->c[adj_r * w + c0] != bg || x->c[adj_r * w + c0 + 1] != bg) return 0;
    if (x->c[r0 * w + adj_c] != bg || x->c[(r0 + 1) * w + adj_c] != bg) return 0;
    uint8_t lut[10];
    for (int i = 0; i < 10; i++) lut[i] = (uint8_t)i;
    if (by_row) {
        if (v00 != v01 && v00 < 10 && v01 < 10) { lut[v00] = v01; lut[v01] = v00; }
        if (v10 != v11 && v10 < 10 && v11 < 10) { lut[v10] = v11; lut[v11] = v10; }
    } else {
        if (v00 != v10 && v00 < 10 && v10 < 10) { lut[v00] = v10; lut[v10] = v00; }
        if (v01 != v11 && v01 < 10 && v11 < 10) { lut[v01] = v11; lut[v11] = v01; }
    }
    *out = *x;
    int chg = 0;
    for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
        if (r >= r0 && r <= r0 + 1 && c >= c0 && c <= c0 + 1) continue;
        uint8_t v = x->c[r * w + c];
        if (v < 10 && lut[v] != v) { out->c[r * w + c] = lut[v]; chg = 1; }
    }
    return chg;
}

static void run_corner_legend_color_swap_v1(ZTask *t) {
    if (t->n_tr < 2) return;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    }
    for (int corner = 0; corner < 4 && t->n_sols < MAX_SOLS; corner++) {
        for (int by_row = 0; by_row <= 1 && t->n_sols < MAX_SOLS; by_row++) {
            int ok = 1, any_chg = 0;
            for (int k = 0; k < t->n_tr && ok; k++) {
                Grid p;
                int chg = apply_corner_legend_swap(&t->tr_in[k], &p, corner, by_row);
                if (!g_eq(&p, &t->tr_out[k])) { ok = 0; break; }
                if (chg) any_chg = 1;
            }
            if (ok && any_chg) {
                Grid te_p[MAX_TEST];
                for (int k = 0; k < t->n_te; k++) apply_corner_legend_swap(&t->te_in[k], &te_p[k], corner, by_row);
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_corner_legend_swap_%d_%d", corner, by_row);
                record_sol(t, nm, 2, te_p);
            }
        }
    }
}

/* ---------- Family 48: Unbroken Full-Span Line Color -> 1x1 ---------- */
static void run_unbroken_line_color_1x1_v1(ZTask *t) {
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_out[k].h != 1 || t->tr_out[k].w != 1) return;
    }
    int ok = 1;
    for (int k = 0; k < t->n_tr && ok; k++) {
        const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
        uint8_t bg = g_bg(x);
        int h = x->h, w = x->w;
        int n_solid = 0; uint8_t found_c = bg;
        for (int r = 0; r < h; r++) {
            uint8_t c0 = x->c[r * w];
            if (c0 == bg) continue;
            int all = 1;
            for (int c = 1; c < w; c++) if (x->c[r * w + c] != c0) { all = 0; break; }
            if (all) {
                if (n_solid == 0 || found_c == c0) { found_c = c0; n_solid = 1; }
                else n_solid = 99;
            }
        }
        for (int c = 0; c < w; c++) {
            uint8_t c0 = x->c[c];
            if (c0 == bg) continue;
            int all = 1;
            for (int r = 1; r < h; r++) if (x->c[r * w + c] != c0) { all = 0; break; }
            if (all) {
                if (n_solid == 0 || found_c == c0) { found_c = c0; n_solid = 1; }
                else n_solid = 99;
            }
        }
        if (n_solid != 1 || found_c != y->c[0]) ok = 0;
    }
    if (ok) {
        Grid te_p[MAX_TEST];
        int te_ok = 1;
        for (int k = 0; k < t->n_te && te_ok; k++) {
            const Grid *x = &t->te_in[k];
            uint8_t bg = g_bg(x);
            int h = x->h, w = x->w, n_solid = 0; uint8_t found_c = bg;
            for (int r = 0; r < h; r++) {
                uint8_t c0 = x->c[r * w]; if (c0 == bg) continue;
                int all = 1; for (int c = 1; c < w; c++) if (x->c[r * w + c] != c0) { all = 0; break; }
                if (all) { if (n_solid == 0 || found_c == c0) { found_c = c0; n_solid = 1; } else n_solid = 99; }
            }
            for (int c = 0; c < w; c++) {
                uint8_t c0 = x->c[c]; if (c0 == bg) continue;
                int all = 1; for (int r = 1; r < h; r++) if (x->c[r * w + c] != c0) { all = 0; break; }
                if (all) { if (n_solid == 0 || found_c == c0) { found_c = c0; n_solid = 1; } else n_solid = 99; }
            }
            if (n_solid != 1) { te_ok = 0; break; }
            te_p[k].h = 1; te_p[k].w = 1; te_p[k].c[0] = found_c;
        }
        if (te_ok) record_sol(t, "c11_unbroken_line_1x1", 2, te_p);
    }
}

/* ---------- Family 49: Kronecker Per-Color Motif Expansion & Uniform-Line Tile ---------- */
static void run_kronecker_motif_and_tile_v1(ZTask *t) {
    if (t->n_tr < 2) return;
    /* Mode A: Per-color k x k motif learned from train pairs */
    int k0 = t->tr_out[0].h / (t->tr_in[0].h > 0 ? t->tr_in[0].h : 1);
    if (k0 >= 2 && k0 <= 4 && t->tr_in[0].h * k0 == t->tr_out[0].h && t->tr_in[0].w * k0 == t->tr_out[0].w) {
        int all_k = 1;
        for (int k = 1; k < t->n_tr; k++) {
            if (t->tr_in[k].h * k0 != t->tr_out[k].h || t->tr_in[k].w * k0 != t->tr_out[k].w) { all_k = 0; break; }
        }
        if (all_k) {
            uint8_t motifs[10][16];
            int has_m[10] = {0};
            int ok = 1;
            for (int m = 0; m < t->n_tr && ok; m++) {
                const Grid *x = &t->tr_in[m], *y = &t->tr_out[m];
                for (int r = 0; r < x->h && ok; r++) for (int c = 0; c < x->w && ok; c++) {
                    uint8_t vc = x->c[r * x->w + c];
                    if (vc >= 10) { ok = 0; break; }
                    if (!has_m[vc]) {
                        has_m[vc] = 1;
                        for (int dr = 0; dr < k0; dr++) for (int dc = 0; dc < k0; dc++) {
                            motifs[vc][dr * k0 + dc] = y->c[(r * k0 + dr) * y->w + (c * k0 + dc)];
                        }
                    } else {
                        for (int dr = 0; dr < k0; dr++) for (int dc = 0; dc < k0; dc++) {
                            if (motifs[vc][dr * k0 + dc] != y->c[(r * k0 + dr) * y->w + (c * k0 + dc)]) { ok = 0; break; }
                        }
                    }
                }
            }
            if (ok) {
                Grid te_p[MAX_TEST];
                int te_ok = 1;
                for (int m = 0; m < t->n_te && te_ok; m++) {
                    const Grid *x = &t->te_in[m];
                    int ho = x->h * k0, wo = x->w * k0;
                    if (ho > MAX_DIM || wo > MAX_DIM) { te_ok = 0; break; }
                    te_p[m].h = ho; te_p[m].w = wo;
                    for (int r = 0; r < x->h && te_ok; r++) for (int c = 0; c < x->w && te_ok; c++) {
                        uint8_t vc = x->c[r * x->w + c];
                        if (vc >= 10 || !has_m[vc]) { te_ok = 0; break; }
                        for (int dr = 0; dr < k0; dr++) for (int dc = 0; dc < k0; dc++) {
                            te_p[m].c[(r * k0 + dr) * wo + (c * k0 + dc)] = motifs[vc][dr * k0 + dc];
                        }
                    }
                }
                if (te_ok) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "c11_kronecker_motif_%d", k0);
                    record_sol(t, nm, 2, te_p);
                }
            }
        }
    }
    /* Mode B: Self-Kronecker by uniform-row or uniform-col indicator (either/both axes) */
    int all_sq = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_out[k].h != t->tr_in[k].h * t->tr_in[k].h || t->tr_out[k].w != t->tr_in[k].w * t->tr_in[k].w) { all_sq = 0; break; }
    }
    if (all_sq && t->n_sols < MAX_SOLS) {
        for (int axis = 0; axis < 3 && t->n_sols < MAX_SOLS; axis++) {
            for (int bg_mode = 0; bg_mode < 2 && t->n_sols < MAX_SOLS; bg_mode++) {
                int ok = 1;
                for (int k = 0; k < t->n_tr && ok; k++) {
                    const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
                    int h = x->h, w = x->w;
                    uint8_t bg = (bg_mode == 0) ? 0 : g_bg(x);
                    Grid out; out.h = h * h; out.w = w * w;
                    memset(out.c, bg, (size_t)(out.h * out.w));
                    for (int br = 0; br < h; br++) {
                        int row_u = 1;
                        for (int c = 1; c < w; c++) if (x->c[br * w + c] != x->c[br * w]) { row_u = 0; break; }
                        for (int bc = 0; bc < w; bc++) {
                            int col_u = 1;
                            for (int r = 1; r < h; r++) if (x->c[r * w + bc] != x->c[bc]) { col_u = 0; break; }
                            int fire = (axis == 0) ? row_u : (axis == 1 ? col_u : (row_u || col_u));
                            if (fire) {
                                for (int dr = 0; dr < h; dr++) for (int dc = 0; dc < w; dc++) {
                                    out.c[(br * h + dr) * out.w + (bc * w + dc)] = x->c[dr * w + dc];
                                }
                            }
                        }
                    }
                    if (!g_eq(&out, y)) ok = 0;
                }
                if (ok) {
                    Grid te_p[MAX_TEST];
                    int te_ok = 1;
                    for (int k = 0; k < t->n_te && te_ok; k++) {
                        const Grid *x = &t->te_in[k];
                        int h = x->h, w = x->w;
                        if (h * h > MAX_DIM || w * w > MAX_DIM) { te_ok = 0; break; }
                        uint8_t bg = (bg_mode == 0) ? 0 : g_bg(x);
                        te_p[k].h = h * h; te_p[k].w = w * w;
                        memset(te_p[k].c, bg, (size_t)(h * h * w * w));
                        for (int br = 0; br < h; br++) {
                            int row_u = 1;
                            for (int c = 1; c < w; c++) if (x->c[br * w + c] != x->c[br * w]) { row_u = 0; break; }
                            for (int bc = 0; bc < w; bc++) {
                                int col_u = 1;
                                for (int r = 1; r < h; r++) if (x->c[r * w + bc] != x->c[bc]) { col_u = 0; break; }
                                int fire = (axis == 0) ? row_u : (axis == 1 ? col_u : (row_u || col_u));
                                if (fire) {
                                    for (int dr = 0; dr < h; dr++) for (int dc = 0; dc < w; dc++) {
                                        te_p[k].c[(br * h + dr) * te_p[k].w + (bc * w + dc)] = x->c[dr * w + dc];
                                    }
                                }
                            }
                        }
                    }
                    if (te_ok) {
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "c11_kronecker_uniform_%d_%d", axis, bg_mode);
                        record_sol(t, nm, 2, te_p);
                    }
                }
            }
        }
    }
}

/* ---------- Family 50: C11 Port of ARCGraph Optical 2x2 L-Triomino Bounce ---------- */
static int c11_apply_triomino_bounce(const Grid *g, Grid *out, int sign) {
    int h = g->h, w = g->w;
    uint8_t bg = g_bg(g);
    uint8_t vis[MAX_CELLS] = {0};
    uint8_t is_obs[MAX_CELLS] = {0};
    int em_sr[64], em_sc[64], em_dr[64], em_dc[64];
    uint8_t em_col[64];
    int n_em = 0;
    int qr[MAX_CELLS], qc[MAX_CELLS];
    const int d4r[4] = {-1, 1, 0, 0}, d4c[4] = {0, 0, -1, 1};
    for (int r = 0; r < h; r++) {
        for (int c = 0; c < w; c++) {
            uint8_t col = g->c[r * w + c];
            if (col == bg || vis[r * w + c]) continue;
            int qh = 0, qt = 0;
            qr[qt] = r; qc[qt] = c; qt++;
            vis[r * w + c] = 1;
            int r0 = r, r1 = r, c0 = c, c1 = c;
            while (qh < qt) {
                int cr = qr[qh], cc = qc[qh]; qh++;
                if (cr < r0) r0 = cr;
                if (cr > r1) r1 = cr;
                if (cc < c0) c0 = cc;
                if (cc > c1) c1 = cc;
                for (int d = 0; d < 4; d++) {
                    int nr = cr + d4r[d], nc = cc + d4c[d];
                    if (nr >= 0 && nr < h && nc >= 0 && nc < w && !vis[nr * w + nc] && g->c[nr * w + nc] == col) {
                        vis[nr * w + nc] = 1;
                        qr[qt] = nr; qc[qt] = nc; qt++;
                    }
                }
            }
            if (qt == 3 && (r1 - r0 + 1) == 2 && (c1 - c0 + 1) == 2 && n_em < 64) {
                uint8_t present[2][2] = {{0, 0}, {0, 0}};
                for (int i = 0; i < qt; i++) present[qr[i] - r0][qc[i] - c0] = 1;
                for (int mr = r0; mr <= r0 + 1; mr++) {
                    for (int mc = c0; mc <= c0 + 1; mc++) {
                        if (!present[mr - r0][mc - c0] && n_em < 64) {
                            int opp_r = 2 * r0 + 1 - mr, opp_c = 2 * c0 + 1 - mc;
                            int dr = sign * (opp_r > mr ? 1 : -1);
                            int dc = sign * (opp_c > mc ? 1 : -1);
                            int sr = (sign == 1) ? (opp_r + dr) : (mr + dr);
                            int sc = (sign == 1) ? (opp_c + dc) : (mc + dc);
                            em_sr[n_em] = sr; em_sc[n_em] = sc;
                            em_dr[n_em] = dr; em_dc[n_em] = dc;
                            em_col[n_em] = col; n_em++;
                        }
                    }
                }
            } else {
                for (int i = 0; i < qt; i++) is_obs[qr[i] * w + qc[i]] = 1;
            }
        }
    }
    if (n_em == 0) return 0;
    *out = *g;
    for (int e = 0; e < n_em; e++) {
        int rr = em_sr[e], cc = em_sc[e], dr = em_dr[e], dc = em_dc[e];
        uint8_t cur_col = em_col[e];
        for (int step = 0; step < h * w; step++) {
            if (rr < 0 || rr >= h || cc < 0 || cc >= w || g->c[rr * w + cc] != bg) break;
            int hit_v = (rr + dr >= 0 && rr + dr < h && is_obs[(rr + dr) * w + cc]);
            int hit_h = (cc + dc >= 0 && cc + dc < w && is_obs[rr * w + (cc + dc)]);
            if (hit_v && !hit_h) { cur_col = g->c[(rr + dr) * w + cc]; dr = -dr; }
            else if (hit_h && !hit_v) { cur_col = g->c[rr * w + (cc + dc)]; dc = -dc; }
            else if (hit_v && hit_h) { cur_col = g->c[(rr + dr) * w + cc]; dr = -dr; dc = -dc; }
            out->c[rr * w + cc] = cur_col;
            rr += dr; cc += dc;
        }
    }
    return 1;
}

static void run_arcgraph_triomino_bounce_v1(ZTask *t) {
    for (int sidx = 0; sidx < 2 && t->n_sols < MAX_SOLS; sidx++) {
        int sign = (sidx == 0) ? 1 : -1;
        int ok = 1;
        for (int k = 0; k < t->n_tr && ok; k++) {
            if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { ok = 0; break; }
            Grid out;
            if (!c11_apply_triomino_bounce(&t->tr_in[k], &out, sign) || !g_eq(&out, &t->tr_out[k])) ok = 0;
        }
        if (ok) {
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) {
                if (!c11_apply_triomino_bounce(&t->te_in[k], &te_p[k], sign)) te_ok = 0;
            }
            if (te_ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_arcgraph_triomino_bounce_%d", sign);
                record_sol(t, nm, 3, te_p);
            }
        }
    }
}

/* ---------- Family 51: C11 Port of ARCGraph Frame-Marker Intersection Stamp ---------- */
static int c11_apply_frame_marker_stamp(const Grid *g, Grid *out) {
    int h = g->h, w = g->w;
    if (h < 5 || w < 5) return 0;
    uint8_t bg = g_bg(g);
    int fc = -1;
    for (int c = w - 4; c >= 2; c--) {
        int b_ok = 1;
        for (int cc = c; cc < w && b_ok; cc++) {
            if (g->c[cc] == bg || g->c[(h - 1) * w + cc] == bg) b_ok = 0;
        }
        for (int r = 0; r < h && b_ok; r++) {
            if (g->c[r * w + c] == bg || g->c[r * w + (w - 1)] == bg) b_ok = 0;
        }
        if (!b_ok) continue;
        int int_nonbg = 0;
        for (int r = 1; r < h - 1; r++) for (int cc = c + 1; cc < w - 1; cc++) {
            if (g->c[r * w + cc] != bg) { int_nonbg = 1; break; }
        }
        if (!int_nonbg) { fc = c; break; }
    }
    if (fc < 2) return 0;
    int sep = 1;
    uint8_t sep_c = g->c[fc - 1];
    if (sep_c == bg) sep = 0;
    else {
        for (int r = 0; r < h; r++) if (g->c[r * w + (fc - 1)] != sep_c) { sep = 0; break; }
    }
    int shelf_end = sep ? (fc - 1) : fc;
    int bcnt[10] = {0};
    for (int cc = fc; cc < w; cc++) {
        if (g->c[cc] < 10) bcnt[g->c[cc]]++;
        if (g->c[(h - 1) * w + cc] < 10) bcnt[g->c[(h - 1) * w + cc]]++;
    }
    for (int r = 1; r < h - 1; r++) {
        if (g->c[r * w + fc] < 10) bcnt[g->c[r * w + fc]]++;
        if (g->c[r * w + (w - 1)] < 10) bcnt[g->c[r * w + (w - 1)]]++;
    }
    uint8_t frame_dom = 0;
    for (int c = 1; c < 10; c++) if (bcnt[c] > bcnt[frame_dom]) frame_dom = (uint8_t)c;

    int row_mr[10][MAX_DIM], n_rm[10] = {0};
    int col_mc[10][MAX_DIM], n_cm[10] = {0};
    int any_rm = 0, any_cm = 0;
    for (int r = 1; r < h - 1; r++) {
        uint8_t cl = g->c[r * w + fc];
        if (cl < 10 && cl != frame_dom && cl == g->c[r * w + (w - 1)]) {
            row_mr[cl][n_rm[cl]++] = r; any_rm = 1;
        }
    }
    for (int cc = fc + 1; cc < w - 1; cc++) {
        uint8_t ct = g->c[cc];
        if (ct < 10 && ct != frame_dom && ct == g->c[(h - 1) * w + cc]) {
            col_mc[ct][n_cm[ct]++] = cc; any_cm = 1;
        }
    }
    if (!any_rm || !any_cm) return 0;

    *out = *g;
    uint8_t vis[MAX_CELLS] = {0};
    int qr[MAX_CELLS], qc[MAX_CELLS];
    for (int r = 0; r < h; r++) {
        for (int c = 0; c < shelf_end; c++) {
            uint8_t col = g->c[r * w + c];
            if (col == bg || col >= 10 || vis[r * w + c]) continue;
            int qh = 0, qt = 0;
            qr[qt] = r; qc[qt] = c; qt++;
            vis[r * w + c] = 1;
            int r0 = r, r1 = r, c0 = c, c1 = c;
            while (qh < qt) {
                int cr = qr[qh], cc = qc[qh]; qh++;
                if (cr < r0) r0 = cr;
                if (cr > r1) r1 = cr;
                if (cc < c0) c0 = cc;
                if (cc > c1) c1 = cc;
                for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                    if (!dr && !dc) continue;
                    int nr = cr + dr, nc = cc + dc;
                    if (nr >= 0 && nr < h && nc >= 0 && nc < shelf_end && !vis[nr * w + nc] && g->c[nr * w + nc] == col) {
                        vis[nr * w + nc] = 1;
                        qr[qt] = nr; qc[qt] = nc; qt++;
                    }
                }
            }
            if (n_rm[col] > 0 && n_cm[col] > 0) {
                int cr = (r0 + r1) / 2, cc = (c0 + c1) / 2;
                for (int i = 0; i < qt; i++) out->c[qr[i] * w + qc[i]] = bg;
                for (int ri = 0; ri < n_rm[col]; ri++) {
                    for (int ci = 0; ci < n_cm[col]; ci++) {
                        int mr = row_mr[col][ri], mc = col_mc[col][ci];
                        for (int i = 0; i < qt; i++) {
                            int nr = mr + (qr[i] - cr), nc = mc + (qc[i] - cc);
                            if (nr >= 1 && nr < h - 1 && nc >= fc + 1 && nc < w - 1 && out->c[nr * w + nc] == bg) {
                                out->c[nr * w + nc] = col;
                            }
                        }
                    }
                }
            }
        }
    }
    return 1;
}

static void run_arcgraph_frame_marker_stamp_v1(ZTask *t) {
    int ok = 1;
    for (int k = 0; k < t->n_tr && ok; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { ok = 0; break; }
        Grid out;
        if (!c11_apply_frame_marker_stamp(&t->tr_in[k], &out) || !g_eq(&out, &t->tr_out[k])) ok = 0;
    }
    if (ok) {
        Grid te_p[MAX_TEST];
        int te_ok = 1;
        for (int k = 0; k < t->n_te && te_ok; k++) {
            if (!c11_apply_frame_marker_stamp(&t->te_in[k], &te_p[k])) te_ok = 0;
        }
        if (te_ok) record_sol(t, "c11_arcgraph_frame_marker_stamp", 3, te_p);
    }
}

/* ---------- Family 52: C11 Port of ARCGraph Room Ring-Distance Flood ---------- */
static int c11_apply_room_ring_flood(const Grid *g, Grid *out) {
    int h = g->h, w = g->w;
    if (h < 4 || w < 4) return 0;
    int cnt[10] = {0};
    for (int i = 0; i < h * w; i++) if (g->c[i] < 10) cnt[g->c[i]]++;
    int dom = 0;
    for (int c = 1; c < 10; c++) if (cnt[c] > cnt[dom]) dom = c;
    int min_hw = h < w ? h : w;
    int order[10];
    for (int i = 0; i < 10; i++) order[i] = i;
    for (int i = 0; i < 10; i++) for (int j = i + 1; j < 10; j++) {
        if (cnt[order[j]] > cnt[order[i]]) { int tmp = order[i]; order[i] = order[j]; order[j] = tmp; }
    }
    const int d4r[4] = {-1, 1, 0, 0}, d4c[4] = {0, 0, -1, 1};
    for (int oi = 0; oi < 10; oi++) {
        int wall = order[oi];
        if (wall == dom || cnt[wall] < min_hw) continue;
        uint8_t vis[MAX_CELLS] = {0};
        int room_id[MAX_CELLS];
        for (int i = 0; i < h * w; i++) room_id[i] = -1;
        int n_rooms = 0;
        int qr[MAX_CELLS], qc[MAX_CELLS];
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
            if (g->c[r * w + c] != wall && !vis[r * w + c]) {
                int rid = n_rooms++;
                int qh = 0, qt = 0;
                qr[qt] = r; qc[qt] = c; qt++;
                vis[r * w + c] = 1;
                while (qh < qt) {
                    int cr = qr[qh], cc = qc[qh]; qh++;
                    room_id[cr * w + cc] = rid;
                    for (int d = 0; d < 4; d++) {
                        int nr = cr + d4r[d], nc = cc + d4c[d];
                        if (nr >= 0 && nr < h && nc >= 0 && nc < w && !vis[nr * w + nc] && g->c[nr * w + nc] != wall) {
                            vis[nr * w + nc] = 1; qr[qt] = nr; qc[qt] = nc; qt++;
                        }
                    }
                }
            }
        }
        if (n_rooms < 2) continue;
        *out = *g;
        int changed = 0;
        for (int rid = 0; rid < n_rooms; rid++) {
            int rcnt[10] = {0};
            for (int i = 0; i < h * w; i++) if (room_id[i] == rid && g->c[i] < 10) rcnt[g->c[i]]++;
            int rdom = 0;
            for (int c = 1; c < 10; c++) if (rcnt[c] > rcnt[rdom]) rdom = c;
            int has_seed = 0;
            for (int i = 0; i < h * w; i++) if (room_id[i] == rid && g->c[i] != rdom) { has_seed = 1; break; }
            if (!has_seed) continue;
            int dist[MAX_CELLS];
            for (int i = 0; i < h * w; i++) dist[i] = -1;
            int qh = 0, qt = 0;
            for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                if (room_id[r * w + c] != rid) continue;
                int bnd = (r == 0 || r == h - 1 || c == 0 || c == w - 1);
                if (!bnd) {
                    for (int dr = -1; dr <= 1 && !bnd; dr++) for (int dc = -1; dc <= 1 && !bnd; dc++) {
                        if ((dr || dc) && g->c[(r + dr) * w + (c + dc)] == wall) bnd = 1;
                    }
                }
                if (bnd) { dist[r * w + c] = 0; qr[qt] = r; qc[qt] = c; qt++; }
            }
            while (qh < qt) {
                int cr = qr[qh], cc = qc[qh]; qh++;
                int nd = dist[cr * w + cc] + 1;
                for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                    if (!dr && !dc) continue;
                    int nr = cr + dr, nc = cc + dc;
                    if (nr >= 0 && nr < h && nc >= 0 && nc < w && room_id[nr * w + nc] == rid && dist[nr * w + nc] < 0) {
                        dist[nr * w + nc] = nd; qr[qt] = nr; qc[qt] = nc; qt++;
                    }
                }
            }
            uint8_t pal[MAX_CELLS];
            for (int i = 0; i < h * w; i++) pal[i] = (uint8_t)rdom;
            int max_d = 0, n_sd = 0;
            for (int i = 0; i < h * w; i++) {
                if (room_id[i] == rid && g->c[i] != rdom && dist[i] >= 0) {
                    pal[dist[i]] = g->c[i];
                    if (dist[i] > max_d) max_d = dist[i];
                    n_sd++;
                }
            }
            if (n_sd == 0) continue;
            int period = max_d + 1;
            for (int i = 0; i < h * w; i++) {
                if (room_id[i] == rid) {
                    int d = dist[i] >= 0 ? dist[i] : 0;
                    out->c[i] = pal[d % period];
                }
            }
            changed = 1;
        }
        if (changed) return 1;
    }
    return 0;
}

static void run_arcgraph_room_ring_flood_v1(ZTask *t) {
    int ok = 1;
    for (int k = 0; k < t->n_tr && ok; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { ok = 0; break; }
        Grid out;
        if (!c11_apply_room_ring_flood(&t->tr_in[k], &out) || !g_eq(&out, &t->tr_out[k])) ok = 0;
    }
    if (ok) {
        Grid te_p[MAX_TEST];
        int te_ok = 1;
        for (int k = 0; k < t->n_te && te_ok; k++) {
            if (!c11_apply_room_ring_flood(&t->te_in[k], &te_p[k])) te_ok = 0;
        }
        if (te_ok) record_sol(t, "c11_arcgraph_room_ring_flood", 3, te_p);
    }
}

/* ---------- Family 53: C11 Port of ARCGraph Cavity Apex Eject ---------- */
static int c11_apply_cavity_apex_eject(const Grid *g, Grid *out) {
    int h = g->h, w = g->w;
    if (h < 4 || w < 4) return 0;
    uint8_t bg = g_bg(g);
    uint8_t vis[MAX_CELLS] = {0};
    int qr[MAX_CELLS], qc[MAX_CELLS];
    *out = *g;
    int changed = 0;
    const int d4r[4] = {-1, 1, 0, 0}, d4c[4] = {0, 0, -1, 1};
    for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
        uint8_t hc = g->c[r * w + c];
        if (hc == bg || vis[r * w + c]) continue;
        int qh = 0, qt = 0;
        qr[qt] = r; qc[qt] = c; qt++;
        vis[r * w + c] = 1;
        int r0 = r, r1 = r, c0 = c, c1 = c;
        uint8_t hmask[MAX_CELLS] = {0};
        while (qh < qt) {
            int cr = qr[qh], cc = qc[qh]; qh++;
            hmask[cr * w + cc] = 1;
            if (cr < r0) r0 = cr;
            if (cr > r1) r1 = cr;
            if (cc < c0) c0 = cc;
            if (cc > c1) c1 = cc;
            for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                if (!dr && !dc) continue;
                int nr = cr + dr, nc = cc + dc;
                if (nr >= 0 && nr < h && nc >= 0 && nc < w && !vis[nr * w + nc] && g->c[nr * w + nc] == hc) {
                    vis[nr * w + nc] = 1; qr[qt] = nr; qc[qt] = nc; qt++;
                }
            }
        }
        if (qt < 4) continue;
        int trap_cnt[10] = {0}, any_trap = 0;
        for (int rr = r0; rr <= r1; rr++) for (int cc = c0; cc <= c1; cc++) {
            uint8_t v = g->c[rr * w + cc];
            if (v != bg && v != hc && v < 10) { trap_cnt[v]++; any_trap = 1; }
        }
        if (!any_trap) continue;
        int best_d = -1, best_sc = 0;
        for (int d = 0; d < 4; d++) {
            int dr = d4r[d], dc = d4c[d], sc = 0;
            for (int rr = r0; rr <= r1; rr++) for (int cc = c0; cc <= c1; cc++) {
                uint8_t v = g->c[rr * w + cc];
                if (v == bg || v == hc) continue;
                int blk = 0, r_ = rr + dr, c_ = cc + dc;
                while (r_ >= r0 && r_ <= r1 && c_ >= c0 && c_ <= c1) {
                    if (hmask[r_ * w + c_]) { blk = 1; break; }
                    r_ += dr; c_ += dc;
                }
                int opn = 1; r_ = rr - dr; c_ = cc - dc;
                while (r_ >= r0 && r_ <= r1 && c_ >= c0 && c_ <= c1) {
                    if (hmask[r_ * w + c_]) { opn = 0; break; }
                    r_ -= dr; c_ -= dc;
                }
                if (blk && opn) sc++;
            }
            if (sc > best_sc) { best_sc = sc; best_d = d; }
        }
        if (best_d < 0) continue;
        int dr = d4r[best_d], dc = d4c[best_d];
        int tip_r[MAX_CELLS], tip_c[MAX_CELLS], n_tips = 0;
        for (int rr = r0; rr <= r1; rr++) for (int cc = c0; cc <= c1; cc++) {
            if (!hmask[rr * w + cc]) continue;
            if ((dr == -1 && rr == r0) || (dr == 1 && rr == r1) || (dc == -1 && cc == c0) || (dc == 1 && cc == c1)) {
                tip_r[n_tips] = rr; tip_c[n_tips] = cc; n_tips++;
            }
        }
        if (n_tips == 0) continue;
        int tr_r = tip_r[n_tips / 2], tr_c = tip_c[n_tips / 2];
        for (int rr = r0; rr <= r1; rr++) for (int cc = c0; cc <= c1; cc++) {
            uint8_t v = g->c[rr * w + cc];
            if (v != bg && v != hc) out->c[rr * w + cc] = bg;
        }
        for (int scol = 0; scol < 10; scol++) {
            int n = trap_cnt[scol];
            if (n <= 0) continue;
            int r_ = tr_r + dr, c_ = tr_c + dc, k = 0;
            while (k < n && r_ >= 0 && r_ < h && c_ >= 0 && c_ < w) {
                out->c[r_ * w + c_] = (uint8_t)scol;
                r_ += dr; c_ += dc; k++;
            }
            changed = 1;
        }
    }
    return changed;
}

static void run_arcgraph_cavity_apex_eject_v1(ZTask *t) {
    int ok = 1;
    for (int k = 0; k < t->n_tr && ok; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { ok = 0; break; }
        Grid out;
        if (!c11_apply_cavity_apex_eject(&t->tr_in[k], &out) || !g_eq(&out, &t->tr_out[k])) ok = 0;
    }
    if (ok) {
        Grid te_p[MAX_TEST];
        int te_ok = 1;
        for (int k = 0; k < t->n_te && te_ok; k++) {
            if (!c11_apply_cavity_apex_eject(&t->te_in[k], &te_p[k])) te_ok = 0;
        }
        if (te_ok) record_sol(t, "c11_arcgraph_cavity_apex_eject", 3, te_p);
    }
}

/* ---------- Family 54: C11 Port of ARCGraph Concentric Fold, Legends & Crossbar ---------- */
static int c11_apply_concentric_fold(const Grid *g, Grid *out, int axis) {
    int h = g->h, w = g->w;
    if (axis == 0) {
        if (h < 3 || w < 2) return 0;
        int n = 2 * h - 2;
        if (n > MAX_DIM) return 0;
        for (int r = 0; r < h; r++) for (int c = 1; c < w; c++) if (g->c[r * w + c] != g->c[r * w]) return 0;
        out->h = n; out->w = n;
        for (int r = 0; r < n; r++) for (int c = 0; c < n; c++) {
            int d = r < c ? r : c;
            if (n - 1 - r < d) d = n - 1 - r;
            if (n - 1 - c < d) d = n - 1 - c;
            out->c[r * n + c] = g->c[d * w];
        }
        return 1;
    } else {
        if (w < 3 || h < 2) return 0;
        int n = 2 * w - 2;
        if (n > MAX_DIM) return 0;
        for (int c = 0; c < w; c++) for (int r = 1; r < h; r++) if (g->c[r * w + c] != g->c[c]) return 0;
        out->h = n; out->w = n;
        for (int r = 0; r < n; r++) for (int c = 0; c < n; c++) {
            int d = r < c ? r : c;
            if (n - 1 - r < d) d = n - 1 - r;
            if (n - 1 - c < d) d = n - 1 - c;
            out->c[r * n + c] = g->c[d];
        }
        return 1;
    }
}

static int c11_apply_legend_box_count(const Grid *g, Grid *out) {
    int h = g->h, w = g->w;
    if (h < 5 || w < 5) return 0;
    uint8_t bg = g_bg(g);
    uint8_t present[10] = {0};
    int cnt[10] = {0};
    for (int i = 0; i < h * w; i++) if (g->c[i] < 10) { present[g->c[i]] = 1; cnt[g->c[i]]++; }
    const int d4r[4] = {-1, 1, 0, 0}, d4c[4] = {0, 0, -1, 1};
    int qr[MAX_CELLS], qc[MAX_CELLS];
    for (int bc = 0; bc < 10; bc++) {
        if (bc == bg || !present[bc] || cnt[bc] < 6) continue;
        uint8_t vis[MAX_CELLS] = {0};
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
            if (g->c[r * w + c] != bc || vis[r * w + c]) continue;
            int qh = 0, qt = 0;
            qr[qt] = r; qc[qt] = c; qt++;
            vis[r * w + c] = 1;
            int r0 = r, r1 = r, c0 = c, c1 = c;
            while (qh < qt) {
                int cr = qr[qh], cc = qc[qh]; qh++;
                if (cr < r0) r0 = cr;
                if (cr > r1) r1 = cr;
                if (cc < c0) c0 = cc;
                if (cc > c1) c1 = cc;
                for (int d = 0; d < 4; d++) {
                    int nr = cr + d4r[d], nc = cc + d4c[d];
                    if (nr >= 0 && nr < h && nc >= 0 && nc < w && !vis[nr * w + nc] && g->c[nr * w + nc] == bc) {
                        vis[nr * w + nc] = 1; qr[qt] = nr; qc[qt] = nc; qt++;
                    }
                }
            }
            int bh = r1 - r0 + 1, bw = c1 - c0 + 1;
            if (bh < 3 || bw < 3 || qt * 4 < 3 * bh * bw) continue;
            int sr[MAX_DIM], sc[MAX_DIM]; uint8_t scol[MAX_DIM];
            int n_sd = 0, seed_ok = 1;
            uint8_t used_r[MAX_DIM] = {0};
            for (int rr = r0; rr <= r1 && seed_ok; rr++) for (int cc = c0; cc <= c1 && seed_ok; cc++) {
                uint8_t v = g->c[rr * w + cc];
                if (v != bc) {
                    if (v == bg || used_r[rr] || n_sd >= MAX_DIM) { seed_ok = 0; break; }
                    used_r[rr] = 1;
                    sr[n_sd] = rr; sc[n_sd] = cc; scol[n_sd] = v; n_sd++;
                }
            }
            if (!seed_ok || n_sd < 2) continue;
            uint8_t vis8[MAX_CELLS] = {0};
            int comp_cnt[10] = {0};
            for (int rr = 0; rr < h; rr++) for (int cc = 0; cc < w; cc++) {
                if (rr >= r0 && rr <= r1 && cc >= c0 && cc <= c1) continue;
                uint8_t col = g->c[rr * w + cc];
                if (col == bg || col == bc || col >= 10 || vis8[rr * w + cc]) continue;
                int qh2 = 0, qt2 = 0;
                qr[qt2] = rr; qc[qt2] = cc; qt2++;
                vis8[rr * w + cc] = 1;
                while (qh2 < qt2) {
                    int cr = qr[qh2], ccc = qc[qh2]; qh2++;
                    for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                        if (!dr && !dc) continue;
                        int nr = cr + dr, nc = ccc + dc;
                        if (nr >= 0 && nr < h && nc >= 0 && nc < w &&
                            !(nr >= r0 && nr <= r1 && nc >= c0 && nc <= c1) &&
                            !vis8[nr * w + nc] && g->c[nr * w + nc] == col) {
                            vis8[nr * w + nc] = 1; qr[qt2] = nr; qc[qt2] = nc; qt2++;
                        }
                    }
                }
                comp_cnt[col]++;
            }
            out->h = bh; out->w = bw;
            memset(out->c, (uint8_t)bc, (size_t)(bh * bw));
            for (int s = 0; s < n_sd; s++) {
                int n = comp_cnt[scol[s]];
                for (int k = 0; k < n; k++) {
                    int nc = (sc[s] - c0) + 2 * k;
                    if (nc >= 0 && nc < bw) out->c[(sr[s] - r0) * bw + nc] = scol[s];
                }
            }
            return 1;
        }
    }
    return 0;
}

static int c11_apply_legend_bbox_paint(const Grid *g, Grid *out) {
    int h = g->h, w = g->w;
    if (h < 4 || w < 4) return 0;
    uint8_t bg = g_bg(g);
    int best_len = 0, best_c0 = -1, best_r0 = -1, best_r1 = -1;
    uint8_t best_k[MAX_DIM], best_f[MAX_DIM];
    for (int c0 = 0; c0 < w - 1; c0++) {
        int r = 0;
        while (r < h) {
            int ok_r = (g->c[r * w + c0] != bg) && (c0 == 0 || g->c[r * w + (c0 - 1)] == bg) && (c0 + 2 == w || g->c[r * w + (c0 + 2)] == bg);
            if (!ok_r) { r++; continue; }
            int r0 = r;
            while (r + 1 < h && g->c[(r + 1) * w + c0] != bg &&
                   (c0 == 0 || g->c[(r + 1) * w + (c0 - 1)] == bg) &&
                   (c0 + 2 == w || g->c[(r + 1) * w + (c0 + 2)] == bg)) r++;
            int r1 = r, len = r1 - r0 + 1;
            r++;
            if (len < 2) continue;
            if (!(r0 == 0 || (g->c[(r0 - 1) * w + c0] == bg && g->c[(r0 - 1) * w + c0 + 1] == bg))) continue;
            if (!(r1 == h - 1 || (g->c[(r1 + 1) * w + c0] == bg && g->c[(r1 + 1) * w + c0 + 1] == bg))) continue;
            uint8_t seen_k[10] = {0};
            int uniq = 1;
            for (int rr = r0; rr <= r1; rr++) {
                uint8_t kv = g->c[rr * w + c0];
                if (kv >= 10 || seen_k[kv]) { uniq = 0; break; }
                seen_k[kv] = 1;
            }
            if (uniq && len > best_len) {
                best_len = len; best_c0 = c0; best_r0 = r0; best_r1 = r1;
                for (int i = 0; i < len; i++) {
                    best_k[i] = g->c[(r0 + i) * w + c0];
                    best_f[i] = g->c[(r0 + i) * w + c0 + 1];
                }
            }
        }
    }
    if (best_len < 2) return 0;
    uint8_t active[10] = {0};
    for (int i = 0; i < best_len; i++) if (!(best_f[i] == 0 && bg != 0)) active[best_k[i]] = 1;
    *out = *g;
    for (int i = best_len - 1; i >= 0; i--) {
        uint8_t src = best_k[i], fill = best_f[i];
        if (!active[src]) continue;
        int npts = 0, r0 = h, r1 = -1, c0 = w, c1 = -1;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
            if (r >= best_r0 && r <= best_r1 && (c == best_c0 || c == best_c0 + 1)) continue;
            if (g->c[r * w + c] == src) {
                npts++;
                if (r < r0) r0 = r;
                if (r > r1) r1 = r;
                if (c < c0) c0 = c;
                if (c > c1) c1 = c;
            }
        }
        if (npts == 0) continue;
        if (npts == 4 && (r1 - r0 + 1) == 2 && (c1 - c0 + 1) == 2) {
            for (int r = r0; r <= r1; r++) for (int c = c0; c <= c1; c++) {
                if (r >= best_r0 && r <= best_r1 && (c == best_c0 || c == best_c0 + 1)) continue;
                if (g->c[r * w + c] == src) out->c[r * w + c] = fill;
            }
            continue;
        }
        for (int r = r0; r <= r1; r++) for (int c = c0; c <= c1; c++) {
            if (r >= best_r0 && r <= best_r1 && (c == best_c0 || c == best_c0 + 1)) continue;
            if (g->c[r * w + c] == bg || !active[g->c[r * w + c]]) out->c[r * w + c] = fill;
        }
    }
    return 1;
}

static int c11_apply_crossbar_span_sort(const Grid *g, Grid *out) {
    int h = g->h, w = g->w;
    if (h < 3 || w < 3) return 0;
    uint8_t bg = g_bg(g);
    int mid_r = 0, best_nonbg = -1;
    for (int r = 0; r < h; r++) {
        int nb = 0;
        for (int c = 0; c < w; c++) if (g->c[r * w + c] != bg) nb++;
        if (nb > best_nonbg) { best_nonbg = nb; mid_r = r; }
    }
    if (best_nonbg < (w / 2 > 3 ? w / 2 : 3)) return 0;
    int mcnt[10] = {0};
    for (int c = 0; c < w; c++) {
        uint8_t v = g->c[mid_r * w + c];
        if (v != bg && v < 10) mcnt[v]++;
    }
    uint8_t axis_col = 0;
    for (int c = 1; c < 10; c++) if (mcnt[c] > mcnt[axis_col]) axis_col = (uint8_t)c;

    int b_c0[MAX_DIM], b_c1[MAX_DIM], b_lo[MAX_DIM], b_hi[MAX_DIM];
    uint8_t b_col[MAX_DIM];
    int nb = 0, c = 0;
    while (c < w && nb < MAX_DIM) {
        uint32_t rmask = 0;
        uint8_t first_col = 0;
        int r_lo = mid_r, r_hi = mid_r;
        for (int r = 0; r < h; r++) {
            if (r != mid_r && g->c[r * w + c] != bg) {
                if (!rmask) first_col = g->c[r * w + c];
                rmask |= (1U << r);
                if (r < r_lo) r_lo = r;
                if (r > r_hi) r_hi = r;
            }
        }
        if (!rmask) {
            uint8_t v = g->c[mid_r * w + c];
            if (v != bg && v != axis_col) {
                int ce = c;
                while (ce + 1 < w) {
                    int has_other = 0;
                    for (int r = 0; r < h; r++) if (r != mid_r && g->c[r * w + (ce + 1)] != bg) { has_other = 1; break; }
                    if (!has_other && g->c[mid_r * w + (ce + 1)] == v) ce++;
                    else break;
                }
                b_c0[nb] = c; b_c1[nb] = ce; b_col[nb] = v; b_lo[nb] = mid_r; b_hi[nb] = mid_r; nb++;
                c = ce + 1; continue;
            }
            c++; continue;
        }
        int ce = c;
        while (ce + 1 < w) {
            uint32_t rm2 = 0;
            uint8_t fc2 = 0;
            for (int r = 0; r < h; r++) {
                if (r != mid_r && g->c[r * w + (ce + 1)] != bg) {
                    if (!rm2) fc2 = g->c[r * w + (ce + 1)];
                    rm2 |= (1U << r);
                }
            }
            if (rm2 == rmask && fc2 == first_col) ce++;
            else break;
        }
        b_c0[nb] = c; b_c1[nb] = ce; b_col[nb] = first_col; b_lo[nb] = r_lo; b_hi[nb] = r_hi; nb++;
        c = ce + 1;
    }
    if (nb < 2) return 0;
    int s_lo[MAX_DIM], s_hi[MAX_DIM];
    for (int i = 0; i < nb; i++) { s_lo[i] = b_lo[i]; s_hi[i] = b_hi[i]; }
    for (int i = 0; i < nb; i++) for (int j = i + 1; j < nb; j++) {
        int si = s_hi[i] - s_lo[i], sj = s_hi[j] - s_lo[j];
        if (sj < si || (sj == si && s_lo[j] < s_lo[i])) {
            int tl = s_lo[i], th = s_hi[i];
            s_lo[i] = s_lo[j]; s_hi[i] = s_hi[j];
            s_lo[j] = tl; s_hi[j] = th;
        }
    }
    *out = *g;
    for (int i = 0; i < nb; i++) {
        for (int cc = b_c0[i]; cc <= b_c1[i]; cc++) {
            for (int r = 0; r < h; r++) {
                if (r == mid_r) continue;
                out->c[r * w + cc] = (r >= s_lo[i] && r <= s_hi[i]) ? b_col[i] : bg;
            }
        }
    }
    return 1;
}

static void run_arcgraph_legend_and_crossbar_v1(ZTask *t) {
    /* 1. Concentric stripe fold */
    for (int axis = 0; axis < 2 && t->n_sols < MAX_SOLS; axis++) {
        int ok = 1;
        for (int k = 0; k < t->n_tr && ok; k++) {
            Grid out;
            if (!c11_apply_concentric_fold(&t->tr_in[k], &out, axis) || !g_eq(&out, &t->tr_out[k])) ok = 0;
        }
        if (ok) {
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) if (!c11_apply_concentric_fold(&t->te_in[k], &te_p[k], axis)) te_ok = 0;
            if (te_ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "c11_arcgraph_concentric_fold_%d", axis);
                record_sol(t, nm, 2, te_p);
            }
        }
    }
    /* 2. Legend box object count */
    if (t->n_sols < MAX_SOLS) {
        int ok = 1;
        for (int k = 0; k < t->n_tr && ok; k++) {
            Grid out;
            if (!c11_apply_legend_box_count(&t->tr_in[k], &out) || !g_eq(&out, &t->tr_out[k])) ok = 0;
        }
        if (ok) {
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) if (!c11_apply_legend_box_count(&t->te_in[k], &te_p[k])) te_ok = 0;
            if (te_ok) record_sol(t, "c11_arcgraph_legend_box_count", 3, te_p);
        }
    }
    /* 3. Legend bbox paint */
    if (t->n_sols < MAX_SOLS) {
        int ok = 1;
        for (int k = 0; k < t->n_tr && ok; k++) {
            if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { ok = 0; break; }
            Grid out;
            if (!c11_apply_legend_bbox_paint(&t->tr_in[k], &out) || !g_eq(&out, &t->tr_out[k])) ok = 0;
        }
        if (ok) {
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) if (!c11_apply_legend_bbox_paint(&t->te_in[k], &te_p[k])) te_ok = 0;
            if (te_ok) record_sol(t, "c11_arcgraph_legend_bbox_paint", 3, te_p);
        }
    }
    /* 4. Crossbar span sort */
    if (t->n_sols < MAX_SOLS) {
        int ok = 1;
        for (int k = 0; k < t->n_tr && ok; k++) {
            if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { ok = 0; break; }
            Grid out;
            if (!c11_apply_crossbar_span_sort(&t->tr_in[k], &out) || !g_eq(&out, &t->tr_out[k])) ok = 0;
        }
        if (ok) {
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) if (!c11_apply_crossbar_span_sort(&t->te_in[k], &te_p[k])) te_ok = 0;
            if (te_ok) record_sol(t, "c11_arcgraph_crossbar_span_sort", 3, te_p);
        }
    }
}

/* ---------- Family 55: C11 Port of ARCGraph Stencil Pocket Fill & Marker Dock Merge ---------- */
static int c11_apply_stencil_pocket_fill(const Grid *g, Grid *out) {
    int h = g->h, w = g->w;
    if (h < 6 || w < 6) return 0;
    int cnt[10] = {0}, n_cols = 0;
    for (int i = 0; i < h * w; i++) if (g->c[i] < 10) { if (cnt[g->c[i]] == 0) n_cols++; cnt[g->c[i]]++; }
    if (n_cols < 3) return 0;
    uint8_t bg = 0, fc = 0;
    int c1 = -1, c2 = -1;
    for (int c = 0; c < 10; c++) {
        if (c1 < 0 || cnt[c] > cnt[c1]) { c2 = c1; c1 = c; }
        else if (c2 < 0 || cnt[c] > cnt[c2]) { c2 = c; }
    }
    bg = (uint8_t)c1; fc = (uint8_t)c2;

    uint8_t vis[MAX_CELLS] = {0};
    int qr[MAX_CELLS], qc[MAX_CELLS];
    Grid sub[3];
    int n_other[3] = {0};
    int n_comps = 0;
    for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
        if (g->c[r * w + c] != bg && !vis[r * w + c]) {
            if (n_comps >= 2) return 0;
            int qh = 0, qt = 0;
            qr[qt] = r; qc[qt] = c; qt++;
            vis[r * w + c] = 1;
            int r0 = r, r1 = r, c0 = c, c1b = c, no = 0;
            while (qh < qt) {
                int cr = qr[qh], cc = qc[qh]; qh++;
                if (g->c[cr * w + cc] != fc) no++;
                if (cr < r0) r0 = cr;
                if (cr > r1) r1 = cr;
                if (cc < c0) c0 = cc;
                if (cc > c1b) c1b = cc;
                for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                    if (!dr && !dc) continue;
                    int nr = cr + dr, nc = cc + dc;
                    if (nr >= 0 && nr < h && nc >= 0 && nc < w && !vis[nr * w + nc] && g->c[nr * w + nc] != bg) {
                        vis[nr * w + nc] = 1; qr[qt] = nr; qc[qt] = nc; qt++;
                    }
                }
            }
            int sh = r1 - r0 + 1, sw = c1b - c0 + 1;
            sub[n_comps].h = sh; sub[n_comps].w = sw;
            memset(sub[n_comps].c, bg, (size_t)(sh * sw));
            for (int i = 0; i < qt; i++) sub[n_comps].c[(qr[i] - r0) * sw + (qc[i] - c0)] = g->c[qr[i] * w + qc[i]];
            n_other[n_comps] = no;
            n_comps++;
        }
    }
    if (n_comps != 2) return 0;
    int s_idx = (n_other[0] <= n_other[1]) ? 0 : 1;
    int d_idx = 1 - s_idx;
    const Grid *don = &sub[d_idx];
    int h1 = sub[s_idx].h, w1 = sub[s_idx].w, h2 = don->h, w2 = don->w;
    Grid st; st.h = h1; st.w = w1;
    for (int i = 0; i < h1 * w1; i++) st.c[i] = (sub[s_idx].c[i] == fc) ? fc : bg;

    int pid_map[MAX_CELLS];
    for (int i = 0; i < h1 * w1; i++) pid_map[i] = -1;
    uint8_t vis_p[MAX_CELLS] = {0};
    int n_pockets = 0;
    const int d4r[4] = {-1, 1, 0, 0}, d4c[4] = {0, 0, -1, 1};
    for (int r = 0; r < h1; r++) for (int c = 0; c < w1; c++) {
        if (st.c[r * w1 + c] == bg && !vis_p[r * w1 + c]) {
            int qh = 0, qt = 0, touch = 0;
            qr[qt] = r; qc[qt] = c; qt++;
            vis_p[r * w1 + c] = 1;
            while (qh < qt) {
                int cr = qr[qh], cc = qc[qh]; qh++;
                if (cr == 0 || cr == h1 - 1 || cc == 0 || cc == w1 - 1) touch = 1;
                for (int d = 0; d < 4; d++) {
                    int nr = cr + d4r[d], nc = cc + d4c[d];
                    if (nr >= 0 && nr < h1 && nc >= 0 && nc < w1 && !vis_p[nr * w1 + nc] && st.c[nr * w1 + nc] == bg) {
                        vis_p[nr * w1 + nc] = 1; qr[qt] = nr; qc[qt] = nc; qt++;
                    }
                }
            }
            if (!touch && n_pockets < 64) {
                int pid = n_pockets++;
                for (int i = 0; i < qt; i++) pid_map[qr[i] * w1 + qc[i]] = pid;
            }
        }
    }
    if (n_pockets == 0) return 0;

    int dp_r[MAX_CELLS], dp_c[MAX_CELLS]; uint8_t dp_v[MAX_CELLS]; int n_dp = 0;
    int df_r[MAX_CELLS], df_c[MAX_CELLS]; int n_df = 0;
    for (int r = 0; r < h2; r++) for (int c = 0; c < w2; c++) {
        uint8_t v = don->c[r * w2 + c];
        if (v == fc) { df_r[n_df] = r; df_c[n_df] = c; n_df++; }
        else if (v != bg && v < 10) { dp_r[n_dp] = r; dp_c[n_dp] = c; dp_v[n_dp] = v; n_dp++; }
    }
    if (n_dp == 0) return 0;

    int best_sc0 = -1, best_sc1 = -1, best_sc2 = -1;
    int best_pcol[64];
    for (int i = 0; i < 64; i++) best_pcol[i] = -1;
    int best_ur[MAX_CELLS], best_uc[MAX_CELLS]; uint8_t best_uv[MAX_CELLS]; int best_nu = 0;

    for (int dr = -h2 + 1; dr < h1; dr++) for (int dc = -w2 + 1; dc < w1; dc++) {
        int in_p = 0, out_bg = 0, conflict = 0, n_filled = 0;
        int pcol[64];
        for (int i = 0; i < n_pockets; i++) pcol[i] = -1;
        int ur[MAX_CELLS], uc[MAX_CELLS]; uint8_t uv[MAX_CELLS]; int nu = 0;
        for (int i = 0; i < n_dp; i++) {
            int nr = dp_r[i] + dr, nc = dp_c[i] + dc;
            if (nr >= 0 && nr < h1 && nc >= 0 && nc < w1) {
                int pid = pid_map[nr * w1 + nc];
                if (pid >= 0) {
                    in_p++;
                    if (pcol[pid] < 0) { pcol[pid] = dp_v[i]; n_filled++; }
                    else if (pcol[pid] != dp_v[i]) { conflict = 1; break; }
                } else if (st.c[nr * w1 + nc] == fc) {
                    ur[nu] = nr; uc[nu] = nc; uv[nu] = dp_v[i]; nu++;
                } else { out_bg = 1; break; }
            } else { out_bg = 1; break; }
        }
        if (conflict || out_bg || in_p == 0) continue;
        int fh = 0;
        for (int i = 0; i < n_df; i++) {
            int nr = df_r[i] + dr, nc = df_c[i] + dc;
            if (nr >= 0 && nr < h1 && nc >= 0 && nc < w1 && st.c[nr * w1 + nc] == fc) fh++;
        }
        if (n_filled > best_sc0 || (n_filled == best_sc0 && (fh > best_sc1 || (fh == best_sc1 && in_p > best_sc2)))) {
            best_sc0 = n_filled; best_sc1 = fh; best_sc2 = in_p;
            memcpy(best_pcol, pcol, sizeof(int) * (size_t)n_pockets);
            best_nu = nu;
            for (int i = 0; i < nu; i++) { best_ur[i] = ur[i]; best_uc[i] = uc[i]; best_uv[i] = uv[i]; }
        }
    }
    if (best_sc0 < 0) return 0;
    if (best_sc0 < n_pockets && best_nu > 0) {
        for (int v = 0; v < 10; v++) {
            int has_v = 0;
            for (int i = 0; i < best_nu; i++) if (best_uv[i] == v) { has_v = 1; break; }
            if (!has_v) continue;
            int bhits = 0, bpid = -1;
            for (int pid = 0; pid < n_pockets; pid++) {
                if (best_pcol[pid] >= 0) continue;
                for (int ddr = -2; ddr <= 2; ddr++) for (int ddc = -2; ddc <= 2; ddc++) {
                    int hits = 0;
                    for (int i = 0; i < best_nu; i++) if (best_uv[i] == v) {
                        int nr = best_ur[i] + ddr, nc = best_uc[i] + ddc;
                        if (nr >= 0 && nr < h1 && nc >= 0 && nc < w1 && pid_map[nr * w1 + nc] == pid) hits++;
                    }
                    if (hits > bhits) { bhits = hits; bpid = pid; }
                }
            }
            if (bpid >= 0) best_pcol[bpid] = v;
        }
    }
    *out = st;
    for (int i = 0; i < h1 * w1; i++) {
        int pid = pid_map[i];
        if (pid >= 0 && best_pcol[pid] >= 0) out->c[i] = (uint8_t)best_pcol[pid];
    }
    return 1;
}

static int c11_get_2_comps(const Grid *g, uint8_t target, int diag,
                           uint8_t m0[MAX_CELLS], int *n0,
                           uint8_t m1[MAX_CELLS], int *n1) {
    int h = g->h, w = g->w;
    uint8_t vis[MAX_CELLS] = {0};
    int qr[MAX_CELLS], qc[MAX_CELLS];
    int nc = 0;
    for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
        if (g->c[r * w + c] == target && !vis[r * w + c]) {
            if (nc >= 2) return 0;
            uint8_t *dst = (nc == 0) ? m0 : m1;
            memset(dst, 0, (size_t)(h * w));
            int qh = 0, qt = 0;
            qr[qt] = r; qc[qt] = c; qt++;
            vis[r * w + c] = 1;
            while (qh < qt) {
                int cr = qr[qh], cc = qc[qh]; qh++;
                dst[cr * w + cc] = 1;
                for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                    if (!dr && !dc) continue;
                    if (!diag && dr != 0 && dc != 0) continue;
                    int nr = cr + dr, nc2 = cc + dc;
                    if (nr >= 0 && nr < h && nc2 >= 0 && nc2 < w && !vis[nr * w + nc2] && g->c[nr * w + nc2] == target) {
                        vis[nr * w + nc2] = 1; qr[qt] = nr; qc[qt] = nc2; qt++;
                    }
                }
            }
            if (nc == 0) *n0 = qt; else *n1 = qt;
            nc++;
        }
    }
    return nc == 2;
}

static int c11_min_dist_masks(int h, int w, const uint8_t a[MAX_CELLS], const uint8_t b[MAX_CELLS]) {
    int md = 9999;
    for (int r1 = 0; r1 < h; r1++) for (int c1 = 0; c1 < w; c1++) if (a[r1 * w + c1]) {
        for (int r2 = 0; r2 < h; r2++) for (int c2 = 0; c2 < w; c2++) if (b[r2 * w + c2]) {
            int d = (r1 > r2 ? r1 - r2 : r2 - r1) + (c1 > c2 ? c1 - c2 : c2 - c1);
            if (d < md) md = d;
        }
    }
    return md;
}

static int c11_apply_marker_dock_merge(const Grid *g, Grid *out) {
    int h = g->h, w = g->w;
    if (h < 3 || w < 3) return 0;
    int cnt[10] = {0}, ncols = 0, cols[3];
    for (int i = 0; i < h * w; i++) {
        uint8_t v = g->c[i];
        if (v >= 10) return 0;
        if (cnt[v] == 0) { if (ncols >= 3) return 0; cols[ncols++] = v; }
        cnt[v]++;
    }
    if (ncols != 3) return 0;
    for (int i = 0; i < 3; i++) for (int j = i + 1; j < 3; j++) {
        if (cnt[cols[j]] > cnt[cols[i]]) { int tmp = cols[i]; cols[i] = cols[j]; cols[j] = tmp; }
    }
    const int d4r[4] = {-1, 1, 0, 0}, d4c[4] = {0, 0, -1, 1};
    uint8_t mk0[MAX_CELLS], mk1[MAX_CELLS], fg0[MAX_CELLS], fg1[MAX_CELLS];
    int nmk0 = 0, nmk1 = 0, nfg0 = 0, nfg1 = 0;
    for (int mi = 2; mi >= 0; mi--) {
        int marker = cols[mi];
        if (!c11_get_2_comps(g, (uint8_t)marker, 0, mk0, &nmk0, mk1, &nmk1) || nmk0 > 6 || nmk1 > 6) continue;
        int rem0 = cols[(mi == 0) ? 1 : 0], rem1 = cols[(mi == 2) ? 1 : 2];
        int pairs[2][2] = {{rem0, rem1}, {rem1, rem0}};
        for (int pi = 0; pi < 2; pi++) {
            uint8_t bg = (uint8_t)pairs[pi][0], fg = (uint8_t)pairs[pi][1];
            if (!c11_get_2_comps(g, fg, 0, fg0, &nfg0, fg1, &nfg1)) {
                if (!c11_get_2_comps(g, fg, 1, fg0, &nfg0, fg1, &nfg1)) continue;
            }
            if (nfg0 < nmk0 || nfg1 < nmk1) continue;
            int d00 = c11_min_dist_masks(h, w, fg0, mk0), d11 = c11_min_dist_masks(h, w, fg1, mk1);
            int d01 = c11_min_dist_masks(h, w, fg0, mk1), d10 = c11_min_dist_masks(h, w, fg1, mk0);
            const uint8_t *a_fg = fg0, *b_fg = fg1, *a_mk, *b_mk;
            if (d00 + d11 <= d01 + d10) { a_mk = mk0; b_mk = mk1; }
            else { a_mk = mk1; b_mk = mk0; }
            if (c11_min_dist_masks(h, w, a_fg, a_mk) != 1 || c11_min_dist_masks(h, w, b_fg, b_mk) != 1) continue;
            int ar0 = h, ac0 = w, br0 = h, bc0 = w;
            for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                if (a_mk[r * w + c]) { if (r < ar0) ar0 = r; if (c < ac0) ac0 = c; }
                if (b_mk[r * w + c]) { if (r < br0) br0 = r; if (c < bc0) bc0 = c; }
            }
            int dcnt[4] = {0};
            for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) if (a_mk[r * w + c]) {
                for (int d = 0; d < 4; d++) {
                    int nr = r + d4r[d], nc = c + d4c[d];
                    if (nr >= 0 && nr < h && nc >= 0 && nc < w && a_fg[nr * w + nc]) dcnt[d]++;
                }
            }
            int best_d = -1;
            for (int d = 0; d < 4; d++) if (dcnt[d] > 0 && (best_d < 0 || dcnt[d] > dcnt[best_d])) best_d = d;
            if (best_d < 0) continue;
            int dr = (ar0 + d4r[best_d]) - br0, dc = (ac0 + d4c[best_d]) - bc0;
            int pr[MAX_CELLS], pc[MAX_CELLS], np = 0;
            int r0 = h, r1 = -1, c0 = w, c1 = -1;
            for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) {
                if (a_fg[r * w + c]) {
                    pr[np] = r; pc[np] = c; np++;
                    if (r < r0) r0 = r; if (r > r1) r1 = r; if (c < c0) c0 = c; if (c > c1) c1 = c;
                }
                if (b_fg[r * w + c]) {
                    int nr = r + dr, nc = c + dc;
                    pr[np] = nr; pc[np] = nc; np++;
                    if (nr < r0) r0 = nr; if (nr > r1) r1 = nr; if (nc < c0) c0 = nc; if (nc > c1) c1 = nc;
                }
            }
            int oh = r1 - r0 + 1, ow = c1 - c0 + 1;
            if (oh < 1 || ow < 1 || oh > MAX_DIM || ow > MAX_DIM) continue;
            out->h = oh; out->w = ow;
            memset(out->c, bg, (size_t)(oh * ow));
            for (int i = 0; i < np; i++) out->c[(pr[i] - r0) * ow + (pc[i] - c0)] = fg;
            return 1;
        }
    }
    return 0;
}

static void run_arcgraph_stencil_and_dock_v1(ZTask *t) {
    if (t->n_sols < MAX_SOLS) {
        int ok = 1;
        for (int k = 0; k < t->n_tr && ok; k++) {
            Grid out;
            if (!c11_apply_stencil_pocket_fill(&t->tr_in[k], &out) || !g_eq(&out, &t->tr_out[k])) ok = 0;
        }
        if (ok) {
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) if (!c11_apply_stencil_pocket_fill(&t->te_in[k], &te_p[k])) te_ok = 0;
            if (te_ok) record_sol(t, "c11_arcgraph_stencil_pocket_fill", 3, te_p);
        }
    }
    if (t->n_sols < MAX_SOLS) {
        int ok = 1;
        for (int k = 0; k < t->n_tr && ok; k++) {
            Grid out;
            if (!c11_apply_marker_dock_merge(&t->tr_in[k], &out) || !g_eq(&out, &t->tr_out[k])) ok = 0;
        }
        if (ok) {
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) if (!c11_apply_marker_dock_merge(&t->te_in[k], &te_p[k])) te_ok = 0;
            if (te_ok) record_sol(t, "c11_arcgraph_marker_dock_merge", 3, te_p);
        }
    }
}

/* ---------- Families 56-59: Local Ring Symmetry, D4 Quilt, Framed/Component Subgrid, Role Teleport ---------- */
static void c11_d4_transform_grid(const Grid *in, Grid *out, int mode) {
    int h = in->h, w = in->w;
    if (mode == 0) { *out = *in; return; }
    if (mode == 1) { /* flip_h */
        out->h = h; out->w = w;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) out->c[r * w + (w - 1 - c)] = in->c[r * w + c];
    } else if (mode == 2) { /* flip_v */
        out->h = h; out->w = w;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) out->c[(h - 1 - r) * w + c] = in->c[r * w + c];
    } else if (mode == 3) { /* rot180 */
        out->h = h; out->w = w;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) out->c[(h - 1 - r) * w + (w - 1 - c)] = in->c[r * w + c];
    } else if (mode == 4) { /* transpose */
        out->h = w; out->w = h;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) out->c[c * h + r] = in->c[r * w + c];
    } else if (mode == 5) { /* rot90 cw */
        out->h = w; out->w = h;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) out->c[c * h + (h - 1 - r)] = in->c[r * w + c];
    } else if (mode == 6) { /* rot270 cw */
        out->h = w; out->w = h;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) out->c[(w - 1 - c) * h + r] = in->c[r * w + c];
    } else { /* anti_transpose */
        out->h = w; out->w = h;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) out->c[(w - 1 - c) * h + (h - 1 - r)] = in->c[r * w + c];
    }
}

static int c11_apply_local_ring_sym_extract(const Grid *in, Grid *out, int force_col) {
    int H = in->h, W = in->w;
    if (H < 4 || W < 4) return 0;
    for (int col = 0; col < 10; col++) {
        if (force_col >= 0 && col != force_col) continue;
        int r0 = H, r1 = -1, c0 = W, c1 = -1, cnt = 0;
        for (int r = 0; r < H; r++) for (int c = 0; c < W; c++) {
            if (in->c[r * W + c] == col) {
                cnt++;
                if (r < r0) r0 = r; if (r > r1) r1 = r;
                if (c < c0) c0 = c; if (c > c1) c1 = c;
            }
        }
        int ok_rect = 0;
        if (cnt >= 4) {
            int mh0 = r1 - r0 + 1, mw0 = c1 - c0 + 1;
            if (mh0 >= 2 && mw0 >= 2 && mh0 * mw0 == cnt && !(mh0 == H && mw0 == W)) ok_rect = 1;
            else if (find_largest_solid_rect_of_color(in, col, &r0, &r1, &c0, &c1)) ok_rect = 1;
        }
        if (!ok_rect) continue;
        int mh = r1 - r0 + 1, mw = c1 - c0 + 1;
        if (mh < 2 || mw < 2 || (mh == H && mw == W)) continue;

        /* Collect 1-cell immediate boundary ring outside [r0..r1, c0..c1] */
        int r_dr[512], r_dc[512], n_ring = 0;
        uint8_t r_val[512];
        int ra = r0 - 1 < 0 ? 0 : r0 - 1, rb = r1 + 1 >= H ? H - 1 : r1 + 1;
        int ca = c0 - 1 < 0 ? 0 : c0 - 1, cb = c1 + 1 >= W ? W - 1 : c1 + 1;
        for (int r = ra; r <= rb && n_ring < 512; r++) {
            for (int c = ca; c <= cb && n_ring < 512; c++) {
                if (r >= r0 && r <= r1 && c >= c0 && c <= c1) continue;
                r_dr[n_ring] = r - r0;
                r_dc[n_ring] = c - c0;
                r_val[n_ring] = in->c[r * W + c];
                n_ring++;
            }
        }
        if (n_ring < 6) continue;

        int best_hits = -1, best_m = -1, best_ar = 0, best_ac = 0;
        for (int m = 0; m < 8; m++) {
            int bh = (m >= 4) ? mw : mh;
            int bw = (m >= 4) ? mh : mw;
            for (int ar = 0; ar <= H - bh; ar++) {
                for (int ac = 0; ac <= W - bw; ac++) {
                    if (!(ar + bh <= r0 || ar > r1 || ac + bw <= c0 || ac > c1)) continue;
                    int has_occl = 0;
                    for (int dr = 0; dr < bh && !has_occl; dr++) {
                        for (int dc = 0; dc < bw; dc++) {
                            if (in->c[(ar + dr) * W + (ac + dc)] == col) { has_occl = 1; break; }
                        }
                    }
                    if (has_occl) continue;
                    int ok = 1, hits = 0;
                    for (int i = 0; i < n_ring; i++) {
                        int dr = r_dr[i], dc = r_dc[i];
                        int qr, qc;
                        if (m < 4) {
                            qr = ar + ((m == 2 || m == 3) ? (mh - 1 - dr) : dr);
                            qc = ac + ((m == 1 || m == 3) ? (mw - 1 - dc) : dc);
                        } else if (m == 4) {
                            qr = ar + dc; qc = ac + dr;
                        } else if (m == 5) {
                            qr = ar + (mw - 1 - dc); qc = ac + dr;
                        } else if (m == 6) {
                            qr = ar + dc; qc = ac + (mh - 1 - dr);
                        } else {
                            qr = ar + (mw - 1 - dc); qc = ac + (mh - 1 - dr);
                        }
                        if (qr >= 0 && qr < H && qc >= 0 && qc < W) {
                            if (in->c[qr * W + qc] != r_val[i]) { ok = 0; break; }
                            hits++;
                        }
                    }
                    if (ok && hits >= 6 && hits > best_hits) {
                        best_hits = hits; best_m = m; best_ar = ar; best_ac = ac;
                    }
                }
            }
        }
        if (best_m >= 0) {
            out->h = mh; out->w = mw;
            for (int dr = 0; dr < mh; dr++) for (int dc = 0; dc < mw; dc++) {
                int qr, qc;
                if (best_m < 4) {
                    qr = best_ar + ((best_m == 2 || best_m == 3) ? (mh - 1 - dr) : dr);
                    qc = best_ac + ((best_m == 1 || best_m == 3) ? (mw - 1 - dc) : dc);
                } else if (best_m == 4) {
                    qr = best_ar + dc; qc = best_ac + dr;
                } else if (best_m == 5) {
                    qr = best_ar + (mw - 1 - dc); qc = best_ac + dr;
                } else if (best_m == 6) {
                    qr = best_ar + dc; qc = best_ac + (mh - 1 - dr);
                } else {
                    qr = best_ar + (mw - 1 - dc); qc = best_ac + (mh - 1 - dr);
                }
                out->c[dr * mw + dc] = in->c[qr * W + qc];
            }
            return 1;
        }
    }
    return 0;
}

static void run_local_ring_sym_extract_v1(ZTask *t) {
    if (t->n_tr < 2) return;
    for (int fc = -1; fc < 10 && t->n_sols < MAX_SOLS; fc++) {
        int ok = 1;
        for (int k = 0; k < t->n_tr && ok; k++) {
            Grid out;
            if (!c11_apply_local_ring_sym_extract(&t->tr_in[k], &out, fc) || !g_eq(&out, &t->tr_out[k])) ok = 0;
        }
        if (ok) {
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) if (!c11_apply_local_ring_sym_extract(&t->te_in[k], &te_p[k], fc)) te_ok = 0;
            if (te_ok) record_sol(t, "c11_local_ring_sym_extract", 2, te_p);
        }
    }
}

static void run_d4_quilt_tile_v1(ZTask *t) {
    if (t->n_tr < 2) return;
    int ih0 = t->tr_in[0].h, iw0 = t->tr_in[0].w;
    int oh0 = t->tr_out[0].h, ow0 = t->tr_out[0].w;
    if (ih0 <= 0 || iw0 <= 0 || oh0 % ih0 != 0 || ow0 % iw0 != 0) return;
    int nr = oh0 / ih0, nc = ow0 / iw0;
    if (nr * nc < 2 || nr * nc > 16) return;
    for (int k = 1; k < t->n_tr; k++) {
        if (t->tr_in[k].h * nr != t->tr_out[k].h || t->tr_in[k].w * nc != t->tr_out[k].w) return;
    }

    int ops_tbl[16];
    int n_modes = (ih0 == iw0) ? 8 : 4;
    for (int inv_opt = 0; inv_opt <= 1 && t->n_sols < MAX_SOLS; inv_opt++) {
        /* inv_opt=1 allows 2-color inversion on tiles if input is 2-color */
        int inv_tbl[16];
        Grid d4s[8];
        for (int m = 0; m < n_modes; m++) c11_d4_transform_grid(&t->tr_in[0], &d4s[m], m);
        int found_all = 1;
        for (int rr = 0; rr < nr && found_all; rr++) {
            for (int cc = 0; cc < nc && found_all; cc++) {
                int idx = rr * nc + cc;
                int matched = 0;
                for (int m = 0; m < n_modes && !matched; m++) {
                    int eq = 1;
                    for (int r = 0; r < ih0 && eq; r++) for (int c = 0; c < iw0; c++) {
                        if (t->tr_out[0].c[(rr * ih0 + r) * ow0 + (cc * iw0 + c)] != d4s[m].c[r * iw0 + c]) { eq = 0; break; }
                    }
                    if (eq) { ops_tbl[idx] = m; inv_tbl[idx] = 0; matched = 1; }
                }
                if (!matched && inv_opt == 1) {
                    /* Try swapping the 2 colors in tr[0].in */
                    uint8_t c_a = t->tr_in[0].c[0], c_b = 255;
                    int two_col = 1;
                    for (int p = 0; p < ih0 * iw0; p++) {
                        uint8_t v = t->tr_in[0].c[p];
                        if (v != c_a) {
                            if (c_b == 255) c_b = v;
                            else if (v != c_b) { two_col = 0; break; }
                        }
                    }
                    if (two_col && c_b != 255) {
                        for (int m = 0; m < n_modes && !matched; m++) {
                            int eq = 1;
                            for (int r = 0; r < ih0 && eq; r++) for (int c = 0; c < iw0; c++) {
                                uint8_t sv = d4s[m].c[r * iw0 + c];
                                uint8_t iv = (sv == c_a) ? c_b : c_a;
                                if (t->tr_out[0].c[(rr * ih0 + r) * ow0 + (cc * iw0 + c)] != iv) { eq = 0; break; }
                            }
                            if (eq) { ops_tbl[idx] = m; inv_tbl[idx] = 1; matched = 1; }
                        }
                    }
                }
                if (!matched) found_all = 0;
            }
        }
        if (!found_all) continue;
        /* Verify across all train pairs */
        int all_ok = 1;
        for (int k = 1; k < t->n_tr && all_ok; k++) {
            const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
            uint8_t c_a = x->c[0], c_b = 255;
            int two_col = 1;
            for (int p = 0; p < x->h * x->w; p++) {
                uint8_t v = x->c[p];
                if (v != c_a) { if (c_b == 255) c_b = v; else if (v != c_b) { two_col = 0; break; } }
            }
            Grid td4[8];
            int km = (x->h == x->w) ? 8 : 4;
            for (int m = 0; m < km; m++) c11_d4_transform_grid(x, &td4[m], m);
            for (int rr = 0; rr < nr && all_ok; rr++) for (int cc = 0; cc < nc && all_ok; cc++) {
                int idx = rr * nc + cc;
                int m = ops_tbl[idx];
                if (m >= km) { all_ok = 0; break; }
                int ivf = inv_tbl[idx];
                if (ivf && (!two_col || c_b == 255)) { all_ok = 0; break; }
                for (int r = 0; r < x->h && all_ok; r++) for (int c = 0; c < x->w; c++) {
                    uint8_t v = td4[m].c[r * x->w + c];
                    if (ivf) v = (v == c_a) ? c_b : c_a;
                    if (y->c[(rr * x->h + r) * y->w + (cc * x->w + c)] != v) { all_ok = 0; break; }
                }
            }
        }
        if (!all_ok) continue;
        Grid te_p[MAX_TEST];
        int te_ok = 1;
        for (int k = 0; k < t->n_te && te_ok; k++) {
            const Grid *x = &t->te_in[k];
            Grid *y = &te_p[k];
            int th = x->h, tw = x->w;
            if (th * nr > MAX_DIM || tw * nc > MAX_DIM) { te_ok = 0; break; }
            y->h = th * nr; y->w = tw * nc;
            uint8_t c_a = x->c[0], c_b = 255;
            int two_col = 1;
            for (int p = 0; p < th * tw; p++) {
                uint8_t v = x->c[p];
                if (v != c_a) { if (c_b == 255) c_b = v; else if (v != c_b) { two_col = 0; break; } }
            }
            Grid td4[8];
            int km = (th == tw) ? 8 : 4;
            for (int m = 0; m < km; m++) c11_d4_transform_grid(x, &td4[m], m);
            for (int rr = 0; rr < nr && te_ok; rr++) for (int cc = 0; cc < nc && te_ok; cc++) {
                int idx = rr * nc + cc;
                int m = ops_tbl[idx];
                if (m >= km) { te_ok = 0; break; }
                int ivf = inv_tbl[idx];
                if (ivf && (!two_col || c_b == 255)) { te_ok = 0; break; }
                for (int r = 0; r < th; r++) for (int c = 0; c < tw; c++) {
                    uint8_t v = td4[m].c[r * tw + c];
                    if (ivf) v = (v == c_a) ? c_b : c_a;
                    y->c[(rr * th + r) * y->w + (cc * tw + c)] = v;
                }
            }
        }
        if (te_ok) { record_sol(t, "c11_d4_quilt_tile", 2, te_p); return; }
    }
}

static int c11_apply_framed_or_solid_subgrid(const Grid *in, Grid *out, int mode) {
    /* mode 0: interior of largest uniform-border rect; mode 1: full rect of largest uniform-border rect;
       mode 2: largest solid monochrome square; mode 3: largest solid monochrome rect;
       mode 4: interior of uniform-border rect with max distinct colors */
    int H = in->h, W = in->w;
    uint8_t bg = g_bg(in);
    if (mode == 2) {
        /* Exact O(H*W) DP largest solid monochrome square of any non-bg color */
        int best_k = 0;
        uint8_t bcol = 0;
        for (int col = 0; col < 10; col++) {
            if (col == bg) continue;
            int dp[MAX_DIM * MAX_DIM] = {0};
            for (int r = 0; r < H; r++) for (int c = 0; c < W; c++) {
                if (in->c[r * W + c] == col) {
                    int v = 1;
                    if (r > 0 && c > 0) {
                        int a = dp[(r - 1) * W + c], b = dp[r * W + (c - 1)], d = dp[(r - 1) * W + (c - 1)];
                        int mn = a < b ? a : b;
                        if (d < mn) mn = d;
                        v = mn + 1;
                    }
                    dp[r * W + c] = v;
                    if (v > best_k && v < H && v < W) { best_k = v; bcol = (uint8_t)col; }
                }
            }
        }
        if (best_k < 2) return 0;
        out->h = best_k; out->w = best_k;
        memset(out->c, bcol, (size_t)(best_k * best_k));
        return 1;
    }
    if (mode == 3) {
        int best_area = 0, br0 = 0, br1 = -1, bc0 = 0, bc1 = -1;
        uint8_t bcol = 0;
        for (int col = 0; col < 10; col++) {
            if (col == bg) continue;
            int r0, r1, c0, c1;
            if (!find_largest_solid_rect_of_color(in, (uint8_t)col, &r0, &r1, &c0, &c1)) continue;
            int hh = r1 - r0 + 1, ww = c1 - c0 + 1;
            if (hh * ww > best_area && !(hh == H && ww == W)) {
                best_area = hh * ww; br0 = r0; br1 = r1; bc0 = c0; bc1 = c1; bcol = (uint8_t)col;
            }
        }
        if (best_area < 4) return 0;
        out->h = br1 - br0 + 1; out->w = bc1 - bc0 + 1;
        memset(out->c, bcol, (size_t)(out->h * out->w));
        return 1;
    }
    int best_score = -1, br0 = 0, br1 = -1, bc0 = 0, bc1 = -1;
    for (int r0 = 0; r0 < H - 2; r0++) {
        for (int c0 = 0; c0 < W - 2; c0++) {
            uint8_t bcol = in->c[r0 * W + c0];
            if (bcol == bg) continue;
            /* Extend top border right */
            int max_c1 = c0;
            while (max_c1 + 1 < W && in->c[r0 * W + max_c1 + 1] == bcol) max_c1++;
            if (max_c1 - c0 + 1 < 3) continue;
            int max_r1 = r0;
            while (max_r1 + 1 < H && in->c[(max_r1 + 1) * W + c0] == bcol) max_r1++;
            if (max_r1 - r0 + 1 < 3) continue;
            for (int r1 = r0 + 2; r1 <= max_r1; r1++) {
                for (int c1 = c0 + 2; c1 <= max_c1; c1++) {
                    if (in->c[r1 * W + c1] != bcol) continue;
                    int ok = 1;
                    for (int c = c0; c <= c1 && ok; c++) if (in->c[r1 * W + c] != bcol) ok = 0;
                    for (int r = r0; r <= r1 && ok; r++) if (in->c[r * W + c1] != bcol) ok = 0;
                    if (!ok) continue;
                    int area = (r1 - r0 + 1) * (c1 - c0 + 1);
                    int sc = area;
                    if (mode == 4) {
                        int seen_c[10] = {0}, ncols = 0, nz = 0;
                        for (int r = r0 + 1; r < r1; r++) for (int c = c0 + 1; c < c1; c++) {
                            uint8_t v = in->c[r * W + c];
                            if (v != bg) nz++;
                            if (!seen_c[v]) { seen_c[v] = 1; ncols++; }
                        }
                        if (nz == 0) continue;
                        sc = ncols * 1000 + area;
                    }
                    if (sc > best_score) { best_score = sc; br0 = r0; br1 = r1; bc0 = c0; bc1 = c1; }
                }
            }
        }
    }
    if (best_score < 0) return 0;
    int sr0 = (mode == 1) ? br0 : br0 + 1;
    int sr1 = (mode == 1) ? br1 : br1 - 1;
    int sc0 = (mode == 1) ? bc0 : bc0 + 1;
    int sc1 = (mode == 1) ? bc1 : bc1 - 1;
    out->h = sr1 - sr0 + 1; out->w = sc1 - sc0 + 1;
    for (int r = sr0; r <= sr1; r++) for (int c = sc0; c <= sc1; c++) {
        out->c[(r - sr0) * out->w + (c - sc0)] = in->c[r * W + c];
    }
    return 1;
}

static void run_framed_and_component_subgrid_v1(ZTask *t) {
    for (int m = 0; m <= 4 && t->n_sols < MAX_SOLS; m++) {
        int ok = 1;
        for (int k = 0; k < t->n_tr && ok; k++) {
            Grid out;
            if (!c11_apply_framed_or_solid_subgrid(&t->tr_in[k], &out, m) || !g_eq(&out, &t->tr_out[k])) ok = 0;
        }
        if (ok) {
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int k = 0; k < t->n_te && te_ok; k++) if (!c11_apply_framed_or_solid_subgrid(&t->te_in[k], &te_p[k], m)) te_ok = 0;
            if (te_ok) {
                char nm[48]; snprintf(nm, sizeof(nm), "c11_framed_solid_subgrid_%d", m);
                record_sol(t, nm, 2, te_p);
            }
        }
    }
}

static int c11_apply_component_teleport_backfill(const Grid *in, Grid *out, int mode) {
    /* mode 0..99: c_src = mode/10, c_dst = mode%10.
       If c_src and c_dst have equal counts and <= 15% of grid:
       swap/teleport c_src onto c_dst when c_src is surrounded by non-wall corridor color,
       backfilling c_src's old cells with its modal 4-neighbor color! */
    int H = in->h, W = in->w;
    uint8_t c_src = (uint8_t)(mode / 10), c_dst = (uint8_t)(mode % 10);
    if (c_src == c_dst) return 0;
    int cnt_s = 0, cnt_d = 0;
    for (int i = 0; i < H * W; i++) {
        if (in->c[i] == c_src) cnt_s++;
        else if (in->c[i] == c_dst) cnt_d++;
    }
    if (cnt_s == 0 || cnt_s != cnt_d || cnt_s * 5 > H * W) return 0;
    /* Find modal 4-neighbor outside c_src & c_dst */
    int nb_s[10] = {0}, nb_d[10] = {0};
    static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
    for (int r = 0; r < H; r++) for (int c = 0; c < W; c++) {
        uint8_t v = in->c[r * W + c];
        if (v != c_src && v != c_dst) continue;
        for (int d = 0; d < 4; d++) {
            int nr = r + dr4[d], nc = c + dc4[d];
            if (nr >= 0 && nr < H && nc >= 0 && nc < W) {
                uint8_t nv = in->c[nr * W + nc];
                if (nv != c_src && nv != c_dst) {
                    if (v == c_src) nb_s[nv]++; else nb_d[nv]++;
                }
            }
        }
    }
    int best_s_col = -1, best_s_cnt = 0, best_d_col = -1, best_d_cnt = 0;
    for (int c = 0; c < 10; c++) {
        if (nb_s[c] > best_s_cnt) { best_s_cnt = nb_s[c]; best_s_col = c; }
        if (nb_d[c] > best_d_cnt) { best_d_cnt = nb_d[c]; best_d_col = c; }
    }
    if (best_s_col < 0 || best_d_col < 0) return 0;
    *out = *in;
    /* Dominant 4-neighbor count determines whether c_src moves to c_dst or swaps with c_dst */
    if (best_s_col != best_d_col) {
        for (int i = 0; i < H * W; i++) {
            if (in->c[i] == c_src) out->c[i] = (uint8_t)best_s_col;
            else if (in->c[i] == c_dst) out->c[i] = c_src;
        }
    } else {
        for (int i = 0; i < H * W; i++) {
            if (in->c[i] == c_src) out->c[i] = c_dst;
            else if (in->c[i] == c_dst) out->c[i] = c_src;
        }
    }
    return !g_eq(in, out);
}

static void run_component_teleport_backfill_v1(ZTask *t) {
    if (t->n_tr < 2) return;
    for (int k = 0; k < t->n_tr; k++) if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    for (int cs = 0; cs < 10 && t->n_sols < MAX_SOLS; cs++) {
        for (int cd = 0; cd < 10 && t->n_sols < MAX_SOLS; cd++) {
            if (cs == cd) continue;
            int mode = cs * 10 + cd;
            int ok = 1;
            for (int k = 0; k < t->n_tr && ok; k++) {
                Grid out;
                if (!c11_apply_component_teleport_backfill(&t->tr_in[k], &out, mode) || !g_eq(&out, &t->tr_out[k])) ok = 0;
            }
            if (ok) {
                Grid te_p[MAX_TEST];
                int te_ok = 1;
                for (int k = 0; k < t->n_te && te_ok; k++) if (!c11_apply_component_teleport_backfill(&t->te_in[k], &te_p[k], mode)) te_ok = 0;
                if (te_ok) record_sol(t, "c11_component_teleport_backfill", 3, te_p);
            }
        }
    }
}

static void run_subgrid_zorder_stack_v1(ZTask *t) {
    /* General bg-transparent z-order overlay of kr x kc subgrid tiles:
       mode 0: top-to-bottom (tile 0 on top);
       mode 1: bottom-to-top (tile nt-1 on top);
       mode 2: sparse-on-top (ascending non-bg pixel count);
       mode 3: dense-on-top (descending non-bg pixel count);
       mode 4: inferred topological z-order from pairwise non-bg conflicts across train pairs! */
    if (t->n_tr < 2) return;
    int kr = t->tr_in[0].h / (t->tr_out[0].h > 0 ? t->tr_out[0].h : 1);
    int kc = t->tr_in[0].w / (t->tr_out[0].w > 0 ? t->tr_out[0].w : 1);
    if (kr <= 0 || kc <= 0 || kr * kc < 2 || kr * kc > 16) return;
    int nt = kr * kc;
    for (int k = 0; k < t->n_tr; k++) {
        int hi = t->tr_in[k].h, wi = t->tr_in[k].w;
        int ho = t->tr_out[k].h, wo = t->tr_out[k].w;
        if (ho <= 0 || wo <= 0 || hi != kr * ho || wi != kc * wo) return;
    }

    int fixed_order[16];
    for (int i = 0; i < nt; i++) fixed_order[i] = i;
    int has_topo = 0;
    if (nt <= 8) {
        int above[8][8] = {{0}};
        for (int k = 0; k < t->n_tr; k++) {
            const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
            int ho = y->h, wo = y->w;
            uint8_t bg = g_bg(x);
            for (int r = 0; r < ho; r++) for (int c = 0; c < wo; c++) {
                uint8_t ov = y->c[r * wo + c];
                if (ov == bg) continue;
                for (int a = 0; a < nt; a++) {
                    int ar = a / kc, ac = a % kc;
                    uint8_t va = x->c[(ar * ho + r) * x->w + (ac * wo + c)];
                    if (va != ov) continue;
                    for (int b = 0; b < nt; b++) {
                        if (a == b) continue;
                        int br = b / kc, bc = b % kc;
                        uint8_t vb = x->c[(br * ho + r) * x->w + (bc * wo + c)];
                        if (vb != bg && vb != ov) above[a][b] = 1;
                    }
                }
            }
        }
        /* Topological sort: repeatedly pick node with 0 incoming "someone else above me" edges */
        int used[8] = {0}, pos = 0;
        for (int step = 0; step < nt; step++) {
            int pick = -1;
            for (int u = 0; u < nt; u++) {
                if (used[u]) continue;
                int blocked = 0;
                for (int v = 0; v < nt; v++) if (!used[v] && v != u && above[v][u]) { blocked = 1; break; }
                if (!blocked) { pick = u; break; }
            }
            if (pick < 0) break;
            used[pick] = 1;
            fixed_order[pos++] = pick;
        }
        if (pos == nt) has_topo = 1;
    }

    for (int mode = 0; mode <= 4 && t->n_sols < MAX_SOLS; mode++) {
        if (mode == 4 && !has_topo) continue;
        int ok = 1;
        for (int k = 0; k < t->n_tr && ok; k++) {
            const Grid *x = &t->tr_in[k], *y = &t->tr_out[k];
            int ho = y->h, wo = y->w;
            uint8_t bg = g_bg(x);
            int ord[16], nz[16];
            for (int i = 0; i < nt; i++) {
                ord[i] = (mode == 1) ? (nt - 1 - i) : (mode == 4 ? fixed_order[i] : i);
                nz[i] = 0;
                int tr_i = i / kc, tc_i = i % kc;
                for (int r = 0; r < ho; r++) for (int c = 0; c < wo; c++) {
                    if (x->c[(tr_i * ho + r) * x->w + (tc_i * wo + c)] != bg) nz[i]++;
                }
            }
            if (mode == 2 || mode == 3) {
                for (int i = 0; i < nt; i++) for (int j = i + 1; j < nt; j++) {
                    int swap = (mode == 2) ? (nz[ord[j]] < nz[ord[i]]) : (nz[ord[j]] > nz[ord[i]]);
                    if (swap) { int tmp = ord[i]; ord[i] = ord[j]; ord[j] = tmp; }
                }
            }
            for (int r = 0; r < ho && ok; r++) for (int c = 0; c < wo; c++) {
                uint8_t pv = bg;
                for (int idx = 0; idx < nt; idx++) {
                    int ti = ord[idx];
                    uint8_t v = x->c[((ti / kc) * ho + r) * x->w + ((ti % kc) * wo + c)];
                    if (v != bg) { pv = v; break; }
                }
                if (pv != y->c[r * wo + c]) { ok = 0; break; }
            }
        }
        if (!ok) continue;
        Grid te_p[MAX_TEST];
        int te_ok = 1;
        for (int k = 0; k < t->n_te && te_ok; k++) {
            const Grid *x = &t->te_in[k];
            if (x->h % kr != 0 || x->w % kc != 0) { te_ok = 0; break; }
            int ho = x->h / kr, wo = x->w / kc;
            uint8_t bg = g_bg(x);
            int ord[16], nz[16];
            for (int i = 0; i < nt; i++) {
                ord[i] = (mode == 1) ? (nt - 1 - i) : (mode == 4 ? fixed_order[i] : i);
                nz[i] = 0;
                int tr_i = i / kc, tc_i = i % kc;
                for (int r = 0; r < ho; r++) for (int c = 0; c < wo; c++) {
                    if (x->c[(tr_i * ho + r) * x->w + (tc_i * wo + c)] != bg) nz[i]++;
                }
            }
            if (mode == 2 || mode == 3) {
                for (int i = 0; i < nt; i++) for (int j = i + 1; j < nt; j++) {
                    int swap = (mode == 2) ? (nz[ord[j]] < nz[ord[i]]) : (nz[ord[j]] > nz[ord[i]]);
                    if (swap) { int tmp = ord[i]; ord[i] = ord[j]; ord[j] = tmp; }
                }
            }
            te_p[k].h = ho; te_p[k].w = wo;
            for (int r = 0; r < ho; r++) for (int c = 0; c < wo; c++) {
                uint8_t pv = bg;
                for (int idx = 0; idx < nt; idx++) {
                    int ti = ord[idx];
                    uint8_t v = x->c[((ti / kc) * ho + r) * x->w + ((ti % kc) * wo + c)];
                    if (v != bg) { pv = v; break; }
                }
                te_p[k].c[r * wo + c] = pv;
            }
        }
        if (te_ok) {
            char nm[48]; snprintf(nm, sizeof(nm), "c11_subgrid_zorder_%d", mode);
            record_sol(t, nm, 2, te_p);
        }
    }
}

/* ---------- Family 61: All-BG Quadrant / Minority-Color Tight Crop ---------- */
static void run_bg_quadrant_or_minority_crop_v1(ZTask *t) {
    if (t->n_sols >= MAX_SOLS) return;
    /* Mode 0..1: tight bbox of unique/least-frequent non-BG color; Mode 2..3: all-BG divider band quadrant */
    for (int mode = 0; mode < 4 && t->n_sols < MAX_SOLS; mode++) {
        Grid tr_p[MAX_PAIRS], te_p[MAX_TEST];
        int ok = 1;
        for (int pass = 0; pass < 2 && ok; pass++) {
            int n = (pass == 0) ? t->n_tr : t->n_te;
            for (int k = 0; k < n && ok; k++) {
                const Grid *x = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                Grid *dst = (pass == 0) ? &tr_p[k] : &te_p[k];
                uint8_t bg = g_bg(x);
                if (mode < 2) {
                    int cnt[10] = {0};
                    for (int i = 0; i < x->h * x->w; i++) {
                        uint8_t v = x->c[i];
                        if (v < 10 && v != bg) cnt[v]++;
                    }
                    int best_c = -1, best_cnt = (mode == 0) ? 100000 : -1;
                    for (int c = 0; c < 10; c++) {
                        if (cnt[c] <= 0) continue;
                        if ((mode == 0 && cnt[c] < best_cnt) || (mode == 1 && cnt[c] > best_cnt)) {
                            best_cnt = cnt[c]; best_c = c;
                        }
                    }
                    if (best_c < 0) { ok = 0; break; }
                    int r0 = x->h, r1 = -1, c0 = x->w, c1 = -1;
                    for (int r = 0; r < x->h; r++) for (int c = 0; c < x->w; c++) {
                        if (x->c[r * x->w + c] == best_c) {
                            if (r < r0) r0 = r; if (r > r1) r1 = r;
                            if (c < c0) c0 = c; if (c > c1) c1 = c;
                        }
                    }
                    if (r1 < r0 || c1 < c0) { ok = 0; break; }
                    dst->h = r1 - r0 + 1; dst->w = c1 - c0 + 1;
                    for (int r = 0; r < dst->h; r++) for (int c = 0; c < dst->w; c++) {
                        dst->c[r * dst->w + c] = x->c[(r0 + r) * x->w + (c0 + c)];
                    }
                } else {
                    int row_bg[MAX_DIM], col_bg[MAX_DIM];
                    int mid_r0 = -1, mid_r1 = -1, mid_c0 = -1, mid_c1 = -1;
                    for (int r = 0; r < x->h; r++) {
                        row_bg[r] = 1;
                        for (int c = 0; c < x->w; c++) if (x->c[r * x->w + c] != bg) { row_bg[r] = 0; break; }
                        if (r > 0 && r + 1 < x->h && row_bg[r]) {
                            if (mid_r0 < 0) mid_r0 = r;
                            mid_r1 = r;
                        }
                    }
                    for (int c = 0; c < x->w; c++) {
                        col_bg[c] = 1;
                        for (int r = 0; r < x->h; r++) if (x->c[r * x->w + c] != bg) { col_bg[c] = 0; break; }
                        if (c > 0 && c + 1 < x->w && col_bg[c]) {
                            if (mid_c0 < 0) mid_c0 = c;
                            mid_c1 = c;
                        }
                    }
                    if (mid_r0 < 0 || mid_c0 < 0) { ok = 0; break; }
                    int qr[4] = {0, mid_r1 + 1, 0, mid_r1 + 1};
                    int qre[4] = {mid_r0 - 1, x->h - 1, mid_r0 - 1, x->h - 1};
                    int qc[4] = {0, 0, mid_c1 + 1, mid_c1 + 1};
                    int qce[4] = {mid_c0 - 1, mid_c0 - 1, x->w - 1, x->w - 1};
                    int best_q = -1, best_cols = (mode == 2) ? 99 : -1;
                    for (int q = 0; q < 4; q++) {
                        int cmask = 0, n_c = 0;
                        for (int r = qr[q]; r <= qre[q]; r++) for (int c = qc[q]; c <= qce[q]; c++) {
                            uint8_t v = x->c[r * x->w + c];
                            if (v != bg && v < 10 && !(cmask & (1 << v))) { cmask |= (1 << v); n_c++; }
                        }
                        if (n_c == 0) continue;
                        if ((mode == 2 && n_c < best_cols) || (mode == 3 && n_c > best_cols)) {
                            best_cols = n_c; best_q = q;
                        }
                    }
                    if (best_q < 0) { ok = 0; break; }
                    dst->h = qre[best_q] - qr[best_q] + 1;
                    dst->w = qce[best_q] - qc[best_q] + 1;
                    for (int r = 0; r < dst->h; r++) for (int c = 0; c < dst->w; c++) {
                        dst->c[r * dst->w + c] = x->c[(qr[best_q] + r) * x->w + (qc[best_q] + c)];
                    }
                }
                if (pass == 0 && !g_eq(dst, &t->tr_out[k])) { ok = 0; break; }
            }
        }
        if (ok) {
            char nm[48]; snprintf(nm, sizeof(nm), "c11_bg_quad_crop_%d", mode);
            record_sol(t, nm, 2, te_p);
        }
    }
}

/* ---------- Family 62: Induced Per-Color 5x5 Relative Stencil Stamp ---------- */
static void run_per_color_5x5_stencil_v1(ZTask *t) {
    if (t->n_sols >= MAX_SOLS) return;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    }
    /* Induce consistent (cin, dr+2, dc+2) -> cout in [-2..2]^2 over BG cells (require >= 2 witnesses per rule) */
    for (int bg_only = 1; bg_only >= 0 && t->n_sols < MAX_SOLS; bg_only--) {
        int8_t stamp[10][5][5];
        int seen_cnt[10][5][5];
        for (int c = 0; c < 10; c++) for (int r = 0; r < 5; r++) for (int cc = 0; cc < 5; cc++) {
            stamp[c][r][cc] = -1;
            seen_cnt[c][r][cc] = 0;
        }
        for (int k = 0; k < t->n_tr; k++) {
            const Grid *gi = &t->tr_in[k], *go = &t->tr_out[k];
            uint8_t bg = g_bg(gi);
            for (int r = 0; r < gi->h; r++) for (int c = 0; c < gi->w; c++) {
                uint8_t cin = gi->c[r * gi->w + c];
                if (cin >= 10 || cin == bg) continue;
                for (int dr = -2; dr <= 2; dr++) for (int dc = -2; dc <= 2; dc++) {
                    if (dr == 0 && dc == 0) continue;
                    int nr = r + dr, nc = c + dc;
                    if (nr < 0 || nr >= gi->h || nc < 0 || nc >= gi->w) continue;
                    uint8_t dst_in = gi->c[nr * gi->w + nc];
                    if (bg_only && dst_in != bg) continue;
                    uint8_t vout = go->c[nr * go->w + nc];
                    int8_t *slot = &stamp[cin][dr + 2][dc + 2];
                    if (*slot == -1) { *slot = (int8_t)vout; seen_cnt[cin][dr + 2][dc + 2] = 1; }
                    else if (*slot != (int8_t)vout) *slot = -2;
                    else seen_cnt[cin][dr + 2][dc + 2]++;
                }
            }
        }
        /* Prune identity/bg-only rules and 1-shot underdetermined rules so only generalizable stamps survive */
        int any_active = 0, active_rules = 0;
        for (int c = 0; c < 10; c++) for (int r = 0; r < 5; r++) for (int cc = 0; cc < 5; cc++) {
            if (stamp[c][r][cc] < 0 || seen_cnt[c][r][cc] < 2) stamp[c][r][cc] = -1;
            else if (stamp[c][r][cc] > 0) { any_active = 1; active_rules++; }
        }
        if (!any_active || active_rules > 20) continue;
        int ok = 1, any_chg = 0;
        Grid pred[MAX_TEST];
        for (int pass = 0; pass < 2 && ok; pass++) {
            int n = (pass == 0) ? t->n_tr : t->n_te;
            for (int k = 0; k < n && ok; k++) {
                const Grid *gi = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                Grid out = *gi;
                uint8_t bg = g_bg(gi);
                for (int r = 0; r < gi->h; r++) for (int c = 0; c < gi->w; c++) {
                    uint8_t cin = gi->c[r * gi->w + c];
                    if (cin >= 10 || cin == bg) continue;
                    for (int dr = -2; dr <= 2; dr++) for (int dc = -2; dc <= 2; dc++) {
                        int8_t v = stamp[cin][dr + 2][dc + 2];
                        if (v < 0 || (bg_only && v == (int8_t)bg)) continue;
                        int nr = r + dr, nc = c + dc;
                        if (nr < 0 || nr >= gi->h || nc < 0 || nc >= gi->w) continue;
                        if (bg_only && gi->c[nr * gi->w + nc] != bg) continue;
                        if (out.c[nr * out.w + nc] != (uint8_t)v) any_chg = 1;
                        out.c[nr * out.w + nc] = (uint8_t)v;
                    }
                }
                if (pass == 0) {
                    if (!g_eq(&out, &t->tr_out[k])) ok = 0;
                } else {
                    pred[k] = out;
                }
            }
        }
        if (ok && any_chg) {
            char nm[48]; snprintf(nm, sizeof(nm), "c11_5x5_stencil_%d", bg_only);
            record_sol(t, nm, 2, pred);
        }
    }
}

/* ---------- Family 63: Divider-Lattice Collinear Pair Cell Bridge ---------- */
static void run_divider_collinear_cell_bridge_v1(ZTask *t) {
    if (t->n_sols >= MAX_SOLS) return;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    }
    Grid pred[MAX_TEST];
    int ok = 1;
    for (int pass = 0; pass < 2 && ok; pass++) {
        int n = (pass == 0) ? t->n_tr : t->n_te;
        for (int k = 0; k < n && ok; k++) {
            const Grid *gi = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
            uint8_t bg = g_bg(gi);
            int div_r[MAX_DIM], div_c[MAX_DIM], nr_seg = 0, nc_seg = 0;
            int r0[MAX_DIM], r1[MAX_DIM], c0[MAX_DIM], c1[MAX_DIM];
            int div_col = -1;
            for (int r = 0; r < gi->h; r++) {
                uint8_t fc = gi->c[r * gi->w];
                int uni = (fc != bg);
                for (int c = 1; c < gi->w && uni; c++) if (gi->c[r * gi->w + c] != fc) uni = 0;
                div_r[r] = uni;
                if (uni && div_col < 0) div_col = fc;
            }
            for (int c = 0; c < gi->w; c++) {
                uint8_t fc = gi->c[c];
                int uni = (fc != bg);
                for (int r = 1; r < gi->h && uni; r++) if (gi->c[r * gi->w + c] != fc) uni = 0;
                div_c[c] = uni;
            }
            int cur = -1;
            for (int r = 0; r < gi->h; r++) {
                if (!div_r[r]) { if (cur < 0) cur = r; }
                else if (cur >= 0) { r0[nr_seg] = cur; r1[nr_seg++] = r - 1; cur = -1; }
            }
            if (cur >= 0) { r0[nr_seg] = cur; r1[nr_seg++] = gi->h - 1; }
            cur = -1;
            for (int c = 0; c < gi->w; c++) {
                if (!div_c[c]) { if (cur < 0) cur = c; }
                else if (cur >= 0) { c0[nc_seg] = cur; c1[nc_seg++] = c - 1; cur = -1; }
            }
            if (cur >= 0) { c0[nc_seg] = cur; c1[nc_seg++] = gi->w - 1; }
            if (nr_seg < 2 || nc_seg < 2 || div_col < 0) { ok = 0; break; }
            uint8_t cell_col[MAX_DIM][MAX_DIM];
            for (int rr = 0; rr < nr_seg; rr++) for (int cc = 0; cc < nc_seg; cc++) {
                uint8_t found = bg;
                for (int r = r0[rr]; r <= r1[rr]; r++) for (int c = c0[cc]; c <= c1[cc]; c++) {
                    uint8_t v = gi->c[r * gi->w + c];
                    if (v != bg && v != (uint8_t)div_col) found = v;
                }
                cell_col[rr][cc] = found;
            }
            Grid out = *gi;
            /* Bridge along lattice rows and columns between matching colored cells */
            for (int rr = 0; rr < nr_seg; rr++) {
                for (int ca = 0; ca < nc_seg; ca++) {
                    if (cell_col[rr][ca] == bg) continue;
                    for (int cb = ca + 1; cb < nc_seg; cb++) {
                        if (cell_col[rr][cb] == cell_col[rr][ca]) {
                            for (int cm = ca + 1; cm < cb; cm++) {
                                if (cell_col[rr][cm] != bg) continue;
                                for (int r = r0[rr]; r <= r1[rr]; r++) for (int c = c0[cm]; c <= c1[cm]; c++) {
                                    out.c[r * out.w + c] = cell_col[rr][ca];
                                }
                            }
                        }
                    }
                }
            }
            for (int cc = 0; cc < nc_seg; cc++) {
                for (int ra = 0; ra < nr_seg; ra++) {
                    if (cell_col[ra][cc] == bg) continue;
                    for (int rb = ra + 1; rb < nr_seg; rb++) {
                        if (cell_col[rb][cc] == cell_col[ra][cc]) {
                            for (int rm = ra + 1; rm < rb; rm++) {
                                if (cell_col[rm][cc] != bg) continue;
                                for (int r = r0[rm]; r <= r1[rm]; r++) for (int c = c0[cc]; c <= c1[cc]; c++) {
                                    out.c[r * out.w + c] = cell_col[ra][cc];
                                }
                            }
                        }
                    }
                }
            }
            if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) ok = 0; }
            else pred[k] = out;
        }
    }
    if (ok) record_sol(t, "c11_div_collinear_bridge", 2, pred);
}

/* ---------- Family 64: 2x2 Tiled Copy + Diag Halo Stamp ---------- */
static void run_2x2_tile_and_halo_v1(ZTask *t) {
    if (t->n_sols >= MAX_SOLS) return;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_out[k].h != 2 * t->tr_in[k].h || t->tr_out[k].w != 2 * t->tr_in[k].w) return;
    }
    for (int halo_col = 0; halo_col <= 9 && t->n_sols < MAX_SOLS; halo_col++) {
        Grid pred[MAX_TEST];
        int ok = 1;
        for (int pass = 0; pass < 2 && ok; pass++) {
            int n = (pass == 0) ? t->n_tr : t->n_te;
            for (int k = 0; k < n && ok; k++) {
                const Grid *gi = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                uint8_t bg = g_bg(gi);
                Grid out; out.h = 2 * gi->h; out.w = 2 * gi->w;
                for (int r = 0; r < out.h; r++) for (int c = 0; c < out.w; c++) {
                    out.c[r * out.w + c] = gi->c[(r % gi->h) * gi->w + (c % gi->w)];
                }
                if (halo_col > 0) {
                    Grid stamped = out;
                    for (int r = 0; r < out.h; r++) for (int c = 0; c < out.w; c++) {
                        if (out.c[r * out.w + c] == bg) continue;
                        static const int drs[4] = {-1, -1, 1, 1}, dcs[4] = {-1, 1, -1, 1};
                        for (int d = 0; d < 4; d++) {
                            int nr = r + drs[d], nc = c + dcs[d];
                            if (nr >= 0 && nr < out.h && nc >= 0 && nc < out.w && stamped.c[nr * out.w + nc] == bg) {
                                stamped.c[nr * out.w + nc] = (uint8_t)halo_col;
                            }
                        }
                    }
                    out = stamped;
                }
                if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) ok = 0; }
                else pred[k] = out;
            }
        }
        if (ok) {
            char nm[48]; snprintf(nm, sizeof(nm), "c11_2x2_tile_halo_%d", halo_col);
            record_sol(t, nm, 2, pred);
        }
    }
}

/* ---------- Family 65: Corner-Chain Sequential Object Packing + Row Shear ---------- */
static void run_corner_chain_pack_and_shear_v1(ZTask *t) {
    if (t->n_sols >= MAX_SOLS) return;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    }
    /* Mode 0..1: pack color components from (0,0) chaining bottom-right corner; Mode 2..3: row-shear right/left */
    for (int mode = 0; mode < 4 && t->n_sols < MAX_SOLS; mode++) {
        Grid pred[MAX_TEST];
        int ok = 1;
        for (int pass = 0; pass < 2 && ok; pass++) {
            int n = (pass == 0) ? t->n_tr : t->n_te;
            for (int k = 0; k < n && ok; k++) {
                const Grid *gi = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                uint8_t bg = g_bg(gi);
                Grid out; out.h = gi->h; out.w = gi->w;
                memset(out.c, bg, (size_t)(out.h * out.w));
                if (mode < 2) {
                    /* Extract 8-connected components ordered left-to-right by min_c */
                    int vis[MAX_CELLS] = {0};
                    int or0[32], or1[32], oc0[32], oc1[32], nobj = 0;
                    uint8_t ocol[32];
                    for (int c = 0; c < gi->w && nobj < 32; c++) for (int r = 0; r < gi->h && nobj < 32; r++) {
                        int idx = r * gi->w + c;
                        if (vis[idx] || gi->c[idx] == bg) continue;
                        uint8_t col = gi->c[idx];
                        int qr[MAX_CELLS], qc[MAX_CELLS], qh = 0, qt = 0;
                        qr[qt] = r; qc[qt++] = c; vis[idx] = 1;
                        int mr0 = r, mr1 = r, mc0 = c, mc1 = c;
                        while (qh < qt) {
                            int cr = qr[qh], cc = qc[qh++];
                            if (cr < mr0) mr0 = cr; if (cr > mr1) mr1 = cr;
                            if (cc < mc0) mc0 = cc; if (cc > mc1) mc1 = cc;
                            for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                                if (!dr && !dc) continue;
                                int nr = cr + dr, nc = cc + dc;
                                if (nr >= 0 && nr < gi->h && nc >= 0 && nc < gi->w) {
                                    int ni = nr * gi->w + nc;
                                    if (!vis[ni] && gi->c[ni] == col) {
                                        vis[ni] = 1; qr[qt] = nr; qc[qt++] = nc;
                                    }
                                }
                            }
                        }
                        or0[nobj] = mr0; or1[nobj] = mr1; oc0[nobj] = mc0; oc1[nobj] = mc1; ocol[nobj++] = col;
                    }
                    if (nobj == 0) { ok = 0; break; }
                    int cur_r = 0, cur_c = 0;
                    for (int m = 0; m < nobj; m++) {
                        int oh = or1[m] - or0[m] + 1, ow = oc1[m] - oc0[m] + 1;
                        for (int rr = 0; rr < oh; rr++) for (int cc = 0; cc < ow; cc++) {
                            if (gi->c[(or0[m] + rr) * gi->w + (oc0[m] + cc)] == ocol[m]) {
                                int tr_r = cur_r + rr, tr_c = cur_c + cc;
                                if (tr_r >= 0 && tr_r < out.h && tr_c >= 0 && tr_c < out.w) {
                                    out.c[tr_r * out.w + tr_c] = ocol[m];
                                }
                            }
                        }
                        cur_r = cur_r + oh - (mode == 0 ? 0 : 1);
                        cur_c = cur_c + ow - (mode == 0 ? 1 : 0);
                    }
                } else {
                    /* Row shear: align rightmost/leftmost non-BG pixel of each row to global max/min col */
                    int g_min_c = gi->w, g_max_c = -1;
                    for (int r = 0; r < gi->h; r++) for (int c = 0; c < gi->w; c++) {
                        if (gi->c[r * gi->w + c] != bg) {
                            if (c < g_min_c) g_min_c = c;
                            if (c > g_max_c) g_max_c = c;
                        }
                    }
                    if (g_max_c < g_min_c) { ok = 0; break; }
                    for (int r = 0; r < gi->h; r++) {
                        int r_min = gi->w, r_max = -1;
                        for (int c = 0; c < gi->w; c++) if (gi->c[r * gi->w + c] != bg) {
                            if (c < r_min) r_min = c; if (c > r_max) r_max = c;
                        }
                        if (r_max < r_min) continue;
                        int sh = (mode == 2) ? (g_max_c - r_max) : (g_min_c - r_min);
                        for (int c = r_min; c <= r_max; c++) {
                            if (gi->c[r * gi->w + c] != bg && c + sh >= 0 && c + sh < out.w) {
                                out.c[r * out.w + (c + sh)] = gi->c[r * gi->w + c];
                            }
                        }
                    }
                }
                if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) ok = 0; }
                else pred[k] = out;
            }
        }
        if (ok) {
            char nm[48]; snprintf(nm, sizeof(nm), "c11_pack_shear_%d", mode);
            record_sol(t, nm, 2, pred);
        }
    }
}

/* ---------- Family 66: Glyph-Legend Recolor & Ordered L-Wire Routing ---------- */
static void run_glyph_legend_recolor_and_wire_v1(ZTask *t) {
    if (t->n_sols >= MAX_SOLS) return;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) return;
    }
    /* Mode A: Small legend component shape hash -> target main recolor */
    typedef struct { uint64_t sig; uint8_t target_col; } GlyphEntry;
    GlyphEntry table[MAX_PAIRS];
    int n_tab = 0, glyph_ok = 1;
    uint8_t common_key_col = 255, common_main_col = 255;
    for (int k = 0; k < t->n_tr && glyph_ok; k++) {
        const Grid *gi = &t->tr_in[k], *go = &t->tr_out[k];
        uint8_t bg = g_bg(gi);
        int cnt[10] = {0}, out_cnt[10] = {0};
        for (int i = 0; i < gi->h * gi->w; i++) {
            if (gi->c[i] != bg && gi->c[i] < 10) cnt[gi->c[i]]++;
            if (go->c[i] != bg && go->c[i] < 10) out_cnt[go->c[i]]++;
        }
        int key_c = -1, main_c = -1;
        for (int c = 0; c < 10; c++) {
            if (cnt[c] > 0 && out_cnt[c] == 0) {
                if (key_c < 0 || cnt[c] < cnt[key_c]) key_c = c;
            }
        }
        for (int c = 0; c < 10; c++) {
            if (cnt[c] > 0 && c != key_c && (main_c < 0 || cnt[c] > cnt[main_c])) main_c = c;
        }
        if (key_c < 0 || main_c < 0) { glyph_ok = 0; break; }
        if (common_key_col == 255) common_key_col = (uint8_t)key_c;
        if (common_main_col == 255) common_main_col = (uint8_t)main_c;
        int new_c = -1;
        for (int c = 0; c < 10; c++) if (out_cnt[c] > 0 && c != main_c) { new_c = c; break; }
        if (new_c < 0) { glyph_ok = 0; break; }
        int r0 = gi->h, r1 = -1, c0 = gi->w, c1 = -1;
        for (int r = 0; r < gi->h; r++) for (int c = 0; c < gi->w; c++) {
            if (gi->c[r * gi->w + c] == key_c) {
                if (r < r0) r0 = r; if (r > r1) r1 = r;
                if (c < c0) c0 = c; if (c > c1) c1 = c;
            }
        }
        if (r1 - r0 >= 6 || c1 - c0 >= 6) { glyph_ok = 0; break; }
        uint64_t sig = (uint64_t)(r1 - r0 + 1) | ((uint64_t)(c1 - c0 + 1) << 4);
        int bit = 8;
        for (int r = r0; r <= r1; r++) for (int c = c0; c <= c1; c++) {
            if (gi->c[r * gi->w + c] == key_c && bit < 63) sig |= (1ULL << bit);
            bit++;
        }
        Grid chk = *gi;
        for (int i = 0; i < chk.h * chk.w; i++) {
            if (chk.c[i] == key_c) chk.c[i] = bg;
            else if (chk.c[i] == main_c) chk.c[i] = (uint8_t)new_c;
        }
        if (!g_eq(&chk, go)) { glyph_ok = 0; break; }
        table[n_tab].sig = sig; table[n_tab++].target_col = (uint8_t)new_c;
    }
    if (glyph_ok && n_tab == t->n_tr) {
        Grid pred[MAX_TEST];
        int all_ok = 1;
        for (int k = 0; k < t->n_te && all_ok; k++) {
            const Grid *gi = &t->te_in[k];
            uint8_t bg = g_bg(gi);
            int r0 = gi->h, r1 = -1, c0 = gi->w, c1 = -1;
            for (int r = 0; r < gi->h; r++) for (int c = 0; c < gi->w; c++) {
                if (gi->c[r * gi->w + c] == common_key_col) {
                    if (r < r0) r0 = r; if (r > r1) r1 = r;
                    if (c < c0) c0 = c; if (c > c1) c1 = c;
                }
            }
            if (r1 < r0 || r1 - r0 >= 6 || c1 - c0 >= 6) { all_ok = 0; break; }
            uint64_t sig = (uint64_t)(r1 - r0 + 1) | ((uint64_t)(c1 - c0 + 1) << 4);
            int bit = 8;
            for (int r = r0; r <= r1; r++) for (int c = c0; c <= c1; c++) {
                if (gi->c[r * gi->w + c] == common_key_col && bit < 63) sig |= (1ULL << bit);
                bit++;
            }
            int tgt = -1;
            for (int j = 0; j < n_tab; j++) if (table[j].sig == sig) { tgt = table[j].target_col; break; }
            if (tgt < 0) { all_ok = 0; break; }
            pred[k] = *gi;
            for (int i = 0; i < pred[k].h * pred[k].w; i++) {
                if (pred[k].c[i] == common_key_col) pred[k].c[i] = bg;
                else if (pred[k].c[i] == common_main_col) pred[k].c[i] = (uint8_t)tgt;
            }
        }
        if (all_ok) record_sol(t, "c11_glyph_legend_recolor", 2, pred);
    }
}

/* ---------- Family 67: MLA-v4 O(|V|^2) Relational Hypergraph Lifting + Semi-Persistent E-Graph Anti-Unification ---------- */
typedef struct {
    int r0, c0, r1, c1, bh, bw, area;
    uint8_t color;
    int n_holes, hole_area;
    int8_t hole_inner_color; /* -1: none/mixed, 0..9: uniform color inside cavities */
    int is_rect, is_inside, parent_idx;
    int touches_mask, touch_major_col;
    int is_largest, is_smallest, is_unique_area, area_rank;
    uint64_t d4_shape_hash;
    uint8_t mask[MAX_CELLS]; /* 1 for cells belonging to this object */
} HyperObj;

static uint64_t hyper_splitmix64(uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

static uint64_t hyper_d4_hash(const uint8_t *mask, int h, int w, int r0, int c0, int r1, int c1) {
    int bh = r1 - r0 + 1, bw = c1 - c0 + 1;
    uint64_t best = 0xFFFFFFFFFFFFFFFFULL;
    for (int op = 0; op < 8; op++) {
        int oh = (op & 4) ? bw : bh;
        int ow = (op & 4) ? bh : bw;
        uint64_t hv = hyper_splitmix64(((uint64_t)oh << 16) ^ (uint64_t)ow);
        for (int rr = 0; rr < oh; rr++) for (int cc = 0; cc < ow; cc++) {
            int sr = rr, sc = cc;
            int t_r = sr, t_c = sc;
            if (op & 4) { int tmp = t_r; t_r = t_c; t_c = tmp; }
            int rot = op & 3;
            int ar = t_r, ac = t_c;
            if (rot == 1) { ar = bh - 1 - t_c; ac = t_r; }
            else if (rot == 2) { ar = bh - 1 - t_r; ac = bw - 1 - t_c; }
            else if (rot == 3) { ar = t_c; ac = bw - 1 - t_r; }
            if (ar < 0 || ar >= bh || ac < 0 || ac >= bw) { hv = hyper_splitmix64(hv ^ 0ULL); continue; }
            uint8_t bit = mask[(r0 + ar) * w + (c0 + ac)] ? 1 : 0;
            hv = hyper_splitmix64(hv ^ ((uint64_t)bit << ((rr * ow + cc) & 63)) ^ (uint64_t)(rr * 37 + cc));
        }
        if (hv < best) best = hv;
    }
    return best;
}

static int extract_hyper_objs(const Grid *g, int conn8, int split_by_color, HyperObj *objs, int max_objs) {
    int h = g->h, w = g->w, n = h * w;
    uint8_t bg = g_bg(g);
    uint8_t vis[MAX_CELLS] = {0};
    int n_objs = 0;
    for (int r = 0; r < h && n_objs < max_objs; r++) {
        for (int c = 0; c < w && n_objs < max_objs; c++) {
            int start = r * w + c;
            if (vis[start] || g->c[start] == bg) continue;
            uint8_t target_col = g->c[start];
            HyperObj *o = &objs[n_objs];
            memset(o, 0, sizeof(*o));
            o->r0 = h; o->r1 = -1; o->c0 = w; o->c1 = -1;
            o->color = target_col;
            o->parent_idx = -1;
            o->hole_inner_color = -1;
            int qr[MAX_CELLS], qc[MAX_CELLS], qh = 0, qt = 0;
            qr[qt] = r; qc[qt++] = c; vis[start] = 1;
            int mixed = 0;
            while (qh < qt) {
                int cr = qr[qh], cc = qc[qh++];
                int idx = cr * w + cc;
                o->mask[idx] = 1;
                o->area++;
                if (g->c[idx] != target_col) mixed = 1;
                if (cr < o->r0) o->r0 = cr; if (cr > o->r1) o->r1 = cr;
                if (cc < o->c0) o->c0 = cc; if (cc > o->c1) o->c1 = cc;
                for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                    if (!dr && !dc) continue;
                    if (!conn8 && dr != 0 && dc != 0) continue;
                    int nr = cr + dr, nc = cc + dc;
                    if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                    int ni = nr * w + nc;
                    if (vis[ni] || g->c[ni] == bg) continue;
                    if (split_by_color && g->c[ni] != target_col) continue;
                    vis[ni] = 1;
                    qr[qt] = nr; qc[qt++] = nc;
                }
            }
            if (mixed) o->color = 255;
            o->bh = o->r1 - o->r0 + 1;
            o->bw = o->c1 - o->c0 + 1;
            o->is_rect = (o->area == o->bh * o->bw) ? 1 : 0;
            o->d4_shape_hash = hyper_d4_hash(o->mask, h, w, o->r0, o->c0, o->r1, o->c1);

            /* Topological Cavity/Hole Lifting via padded bbox exterior flood fill */
            int ph = o->bh + 2, pw = o->bw + 2;
            uint8_t ext[32 * 32] = {0};
            int pqr[32 * 32], pqc[32 * 32], pqh = 0, pqt = 0;
            pqr[pqt] = 0; pqc[pqt++] = 0; ext[0] = 1;
            while (pqh < pqt) {
                int cr = pqr[pqh], cc = pqc[pqh++];
                static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
                for (int d = 0; d < 4; d++) {
                    int nr = cr + dr4[d], nc = cc + dc4[d];
                    if (nr < 0 || nr >= ph || nc < 0 || nc >= pw) continue;
                    int pidx = nr * pw + nc;
                    if (ext[pidx]) continue;
                    int gr = o->r0 + nr - 1, gc = o->c0 + nc - 1;
                    if (gr >= 0 && gr < h && gc >= 0 && gc < w && o->mask[gr * w + gc]) continue;
                    ext[pidx] = 1;
                    pqr[pqt] = nr; pqc[pqt++] = nc;
                }
            }
            uint8_t hvis[MAX_CELLS] = {0};
            int inner_col = -2;
            for (int rr = o->r0; rr <= o->r1; rr++) for (int cc = o->c0; cc <= o->c1; cc++) {
                int gi_idx = rr * w + cc;
                int pidx = (rr - o->r0 + 1) * pw + (cc - o->c0 + 1);
                if (o->mask[gi_idx] || ext[pidx] || hvis[gi_idx]) continue;
                o->n_holes++;
                int hqr[MAX_CELLS], hqc[MAX_CELLS], hqh = 0, hqt = 0;
                hqr[hqt] = rr; hqc[hqt++] = cc; hvis[gi_idx] = 1;
                while (hqh < hqt) {
                    int cr = hqr[hqh], cc2 = hqc[hqh++];
                    int ci = cr * w + cc2;
                    o->hole_area++;
                    uint8_t cv = g->c[ci];
                    if (inner_col == -2) inner_col = (int)cv;
                    else if (inner_col != (int)cv) inner_col = -1;
                    static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
                    for (int d = 0; d < 4; d++) {
                        int nr = cr + dr4[d], nc = cc2 + dc4[d];
                        if (nr < o->r0 || nr > o->r1 || nc < o->c0 || nc > o->c1) continue;
                        int ni = nr * w + nc;
                        int np = (nr - o->r0 + 1) * pw + (nc - o->c0 + 1);
                        if (o->mask[ni] || ext[np] || hvis[ni]) continue;
                        hvis[ni] = 1; hqr[hqt] = nr; hqc[hqt++] = nc;
                    }
                }
            }
            o->hole_inner_color = (inner_col >= 0 && inner_col < 10) ? (int8_t)inner_col : -1;

            /* Touching neighbor colors */
            int tcnt[10] = {0};
            for (int rr = o->r0; rr <= o->r1; rr++) for (int cc = o->c0; cc <= o->c1; cc++) {
                if (!o->mask[rr * w + cc]) continue;
                static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
                for (int d = 0; d < 4; d++) {
                    int nr = rr + dr4[d], nc = cc + dc4[d];
                    if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                    int ni = nr * w + nc;
                    if (o->mask[ni]) continue;
                    uint8_t nv = g->c[ni];
                    if (nv != bg && nv < 10) {
                        o->touches_mask |= (1 << nv);
                        tcnt[nv]++;
                    }
                }
            }
            int best_tc = -1, best_tcnt = 0;
            for (int col = 0; col < 10; col++) if (tcnt[col] > best_tcnt) { best_tcnt = tcnt[col]; best_tc = col; }
            o->touch_major_col = best_tc;
            n_objs++;
        }
    }
    if (n_objs <= 0) return 0;

    /* O(|V|^2) Relational Hypergraph Edge Lifting: INSIDE(i, j), area ranks, uniqueness */
    int max_a = -1, min_a = MAX_CELLS + 1;
    for (int i = 0; i < n_objs; i++) {
        if (objs[i].area > max_a) max_a = objs[i].area;
        if (objs[i].area < min_a) min_a = objs[i].area;
    }
    for (int i = 0; i < n_objs; i++) {
        int cnt_same_a = 0, rank = 0;
        int best_parent_area = MAX_CELLS + 1;
        for (int j = 0; j < n_objs; j++) {
            if (i == j) continue;
            if (objs[j].area == objs[i].area) cnt_same_a++;
            if (objs[j].area > objs[i].area) rank++;
            if (objs[j].r0 <= objs[i].r0 && objs[i].r1 <= objs[j].r1 &&
                objs[j].c0 <= objs[i].c0 && objs[i].c1 <= objs[j].c1 &&
                objs[j].area > objs[i].area && objs[j].area < best_parent_area) {
                /* Check if at least one cell of i sits inside a non-object interior bbox cell of j */
                best_parent_area = objs[j].area;
                objs[i].is_inside = 1;
                objs[i].parent_idx = j;
            }
        }
        objs[i].is_largest = (objs[i].area == max_a) ? 1 : 0;
        objs[i].is_smallest = (objs[i].area == min_a) ? 1 : 0;
        objs[i].is_unique_area = (cnt_same_a == 0) ? 1 : 0;
        objs[i].area_rank = rank;
    }
    (void)n;
    return n_objs;
}

static void fill_object_holes_grid(const Grid *gi, Grid *go, int conn8, int target_fill_col, int only_if_bg) {
    *go = *gi;
    HyperObj objs[64];
    int n_objs = extract_hyper_objs(gi, conn8, 1, objs, 64);
    uint8_t bg = g_bg(gi);
    for (int oi = 0; oi < n_objs; oi++) {
        HyperObj *o = &objs[oi];
        if (o->n_holes <= 0) continue;
        int h = gi->h, w = gi->w;
        int ph = o->bh + 2, pw = o->bw + 2;
        uint8_t ext[32 * 32] = {0};
        int pqr[32 * 32], pqc[32 * 32], pqh = 0, pqt = 0;
        pqr[pqt] = 0; pqc[pqt++] = 0; ext[0] = 1;
        while (pqh < pqt) {
            int cr = pqr[pqh], cc = pqc[pqh++];
            static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
            for (int d = 0; d < 4; d++) {
                int nr = cr + dr4[d], nc = cc + dc4[d];
                if (nr < 0 || nr >= ph || nc < 0 || nc >= pw) continue;
                int pidx = nr * pw + nc;
                if (ext[pidx]) continue;
                int gr = o->r0 + nr - 1, gc = o->c0 + nc - 1;
                if (gr >= 0 && gr < h && gc >= 0 && gc < w && o->mask[gr * w + gc]) continue;
                ext[pidx] = 1;
                pqr[pqt] = nr; pqc[pqt++] = nc;
            }
        }
        uint8_t fcol = (target_fill_col < 0) ? o->color : (uint8_t)target_fill_col;
        if (fcol >= 10) continue;
        for (int rr = o->r0; rr <= o->r1; rr++) for (int cc = o->c0; cc <= o->c1; cc++) {
            int idx = rr * w + cc;
            int pidx = (rr - o->r0 + 1) * pw + (cc - o->c0 + 1);
            if (!o->mask[idx] && !ext[pidx]) {
                if (!only_if_bg || gi->c[idx] == bg) go->c[idx] = fcol;
            }
        }
    }
}

static uint64_t hyper_role_key(const HyperObj *o, int key_mode) {
    switch (key_mode) {
        case 0: return (uint64_t)o->n_holes;
        case 1: return ((uint64_t)(o->n_holes > 0) << 8) | (uint64_t)o->color;
        case 2: return ((uint64_t)o->is_inside << 8) | (uint64_t)o->color;
        case 3: return ((uint64_t)o->is_largest << 2) | ((uint64_t)o->is_smallest << 1) | (uint64_t)(o->n_holes > 0);
        case 4: return ((uint64_t)o->is_rect << 4) | ((uint64_t)(o->n_holes > 0) << 2) | (uint64_t)o->is_inside;
        case 5: return (uint64_t)o->touches_mask;
        case 6: return o->d4_shape_hash;
        case 7: return ((uint64_t)o->n_holes << 4) | (uint64_t)o->is_inside;
        case 8: return ((uint64_t)(o->bh == o->bw) << 4) | ((uint64_t)o->is_rect << 2) | (uint64_t)(o->n_holes > 0);
        case 9: return (uint64_t)(o->touch_major_col + 1);
        case 10: return ((uint64_t)o->area_rank << 4) | (uint64_t)(o->n_holes > 0);
        case 11: return ((uint64_t)(o->n_holes & 1) << 8) | (uint64_t)o->color;
        default: return (uint64_t)(o->area <= 16 ? o->area : 17);
    }
}

static void run_relational_hypergraph_and_egraph_v1(ZTask *t) {
    if (t->n_tr <= 0 || t->n_sols >= MAX_SOLS || now_ms() >= t->deadline_ms) return;

    /* Part 67A: Topological Hole/Cavity Filling & Inner-Color Shell Fill */
    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }
    if (same_dim) {
        for (int conn8 = 0; conn8 <= 1 && t->n_sols < MAX_SOLS; conn8++) {
            for (int fcol = -1; fcol <= 9 && t->n_sols < MAX_SOLS; fcol++) {
                Grid pred[MAX_TEST];
                int ok = 1, any_chg = 0;
                for (int pass = 0; pass < 2 && ok; pass++) {
                    int n = (pass == 0) ? t->n_tr : t->n_te;
                    for (int k = 0; k < n && ok; k++) {
                        const Grid *gi = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                        Grid out;
                        fill_object_holes_grid(gi, &out, conn8, fcol, 1);
                        if (pass == 0) {
                            if (!g_eq(&out, &t->tr_out[k])) ok = 0;
                            else if (!g_eq(&out, gi)) any_chg = 1;
                        } else pred[k] = out;
                    }
                }
                if (ok && any_chg) {
                    char nm[48]; snprintf(nm, sizeof(nm), "c11_hyper_fill_holes_%d_%d", conn8, fcol);
                    record_sol(t, nm, 2, pred);
                }
            }
        }
    }

    /* Part 67B: Lifted Relational Role Recolor (Zero-FP Unseen-Key Abstention) */
    if (same_dim && t->n_sols < MAX_SOLS) {
        for (int conn8 = 0; conn8 <= 1 && t->n_sols < MAX_SOLS; conn8++) {
            for (int km = 0; km <= 12 && t->n_sols < MAX_SOLS; km++) {
                uint64_t map_k[256];
                int map_v[256], map_cnt[256];
                int n_map = 0, ok = 1, any_chg = 0;
                for (int k = 0; k < t->n_tr && ok; k++) {
                    const Grid *gi = &t->tr_in[k], *go = &t->tr_out[k];
                    uint8_t bg = g_bg(gi);
                    HyperObj objs[64];
                    int n_objs = extract_hyper_objs(gi, conn8, 1, objs, 64);
                    if (n_objs == 0) { ok = 0; break; }
                    uint8_t covered[MAX_CELLS] = {0};
                    for (int oi = 0; oi < n_objs && ok; oi++) {
                        int tgt = -1;
                        for (int idx = 0; idx < gi->h * gi->w; idx++) {
                            if (!objs[oi].mask[idx]) continue;
                            covered[idx] = 1;
                            if (tgt < 0) tgt = (int)go->c[idx];
                            else if (tgt != (int)go->c[idx]) { ok = 0; break; }
                        }
                        if (!ok || tgt < 0) { ok = 0; break; }
                        uint64_t rk = hyper_role_key(&objs[oi], km);
                        int found = -1;
                        for (int m = 0; m < n_map; m++) if (map_k[m] == rk) { found = m; break; }
                        if (found < 0) {
                            if (n_map >= 256) { ok = 0; break; }
                            map_k[n_map] = rk; map_v[n_map] = tgt; map_cnt[n_map] = 1; n_map++;
                        } else {
                            if (map_v[found] != tgt) { ok = 0; break; }
                            map_cnt[found]++;
                        }
                        if (tgt != (int)objs[oi].color) any_chg = 1;
                    }
                    for (int idx = 0; idx < gi->h * gi->w && ok; idx++) {
                        if (!covered[idx] && gi->c[idx] != go->c[idx]) {
                            if (gi->c[idx] != bg || go->c[idx] != bg) ok = 0;
                        }
                    }
                }
                if (!ok || !any_chg || n_map == 0) continue;
                /* Zero-FP guard: for high-cardinality keys (d4_shape, area, touches), require every test key to be seen */
                Grid pred[MAX_TEST];
                for (int k = 0; k < t->n_te && ok; k++) {
                    const Grid *gi = &t->te_in[k];
                    pred[k] = *gi;
                    HyperObj objs[64];
                    int n_objs = extract_hyper_objs(gi, conn8, 1, objs, 64);
                    for (int oi = 0; oi < n_objs && ok; oi++) {
                        uint64_t rk = hyper_role_key(&objs[oi], km);
                        int found = -1;
                        for (int m = 0; m < n_map; m++) if (map_k[m] == rk) { found = m; break; }
                        if (found < 0) { ok = 0; break; }
                        if (km == 6 && map_cnt[found] < 2) { ok = 0; break; }
                        for (int idx = 0; idx < gi->h * gi->w; idx++) {
                            if (objs[oi].mask[idx]) pred[k].c[idx] = (uint8_t)map_v[found];
                        }
                    }
                }
                if (ok) {
                    char nm[48]; snprintf(nm, sizeof(nm), "c11_hyper_recolor_%d_%d", conn8, km);
                    record_sol(t, nm, 2, pred);
                }
            }
        }
    }

    /* Part 67C: Topological Object Extraction (Unique Hole / Most Holes / Inside / Unique D4 Shape) */
    if (t->n_sols < MAX_SOLS) {
        for (int role_sel = 0; role_sel < 5 && t->n_sols < MAX_SOLS; role_sel++) {
            for (int conn8 = 0; conn8 <= 1 && t->n_sols < MAX_SOLS; conn8++) {
                Grid pred[MAX_TEST];
                int ok = 1;
                for (int pass = 0; pass < 2 && ok; pass++) {
                    int n = (pass == 0) ? t->n_tr : t->n_te;
                    for (int k = 0; k < n && ok; k++) {
                        const Grid *gi = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                        uint8_t bg = g_bg(gi);
                        HyperObj objs[64];
                        int n_objs = extract_hyper_objs(gi, conn8, 0, objs, 64);
                        if (n_objs < 2) { ok = 0; break; }
                        int pick = -1, ties = 0;
                        if (role_sel == 0) { /* unique object with holes */
                            for (int i = 0; i < n_objs; i++) if (objs[i].n_holes > 0) { pick = i; ties++; }
                        } else if (role_sel == 1) { /* object with strictly maximum n_holes */
                            int mx = 0;
                            for (int i = 0; i < n_objs; i++) {
                                if (objs[i].n_holes > mx) { mx = objs[i].n_holes; pick = i; ties = 1; }
                                else if (objs[i].n_holes == mx && mx > 0) ties++;
                            }
                        } else if (role_sel == 2) { /* unique object INSIDE another */
                            for (int i = 0; i < n_objs; i++) if (objs[i].is_inside) { pick = i; ties++; }
                        } else if (role_sel == 3) { /* unique object with unique D4 shape */
                            for (int i = 0; i < n_objs; i++) {
                                int cnt = 0;
                                for (int j = 0; j < n_objs; j++) if (objs[j].d4_shape_hash == objs[i].d4_shape_hash) cnt++;
                                if (cnt == 1) { pick = i; ties++; }
                            }
                        } else { /* unique object with NO holes when others have holes */
                            int with_h = 0;
                            for (int i = 0; i < n_objs; i++) if (objs[i].n_holes > 0) with_h++;
                            if (with_h >= 1) {
                                for (int i = 0; i < n_objs; i++) if (objs[i].n_holes == 0) { pick = i; ties++; }
                            }
                        }
                        if (pick < 0 || ties != 1) { ok = 0; break; }
                        const HyperObj *po = &objs[pick];
                        Grid sub;
                        sub.h = po->bh; sub.w = po->bw;
                        for (int rr = 0; rr < sub.h; rr++) for (int cc = 0; cc < sub.w; cc++) {
                            int gi_idx = (po->r0 + rr) * gi->w + (po->c0 + cc);
                            sub.c[rr * sub.w + cc] = po->mask[gi_idx] ? gi->c[gi_idx] : bg;
                        }
                        if (pass == 0) { if (!g_eq(&sub, &t->tr_out[k])) ok = 0; }
                        else pred[k] = sub;
                    }
                }
                if (ok) {
                    char nm[48]; snprintf(nm, sizeof(nm), "c11_hyper_crop_role_%d_%d", role_sel, conn8);
                    record_sol(t, nm, 2, pred);
                }
            }
        }
    }

    /* Part 67D: Semi-Persistent Observational E-Graph Saturation (mark/restore + 64-bit observational digests) */
    if (same_dim && t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        enum { EG_CAP = 96, N_OPS = 11 };
        typedef struct {
            Grid tr[MAX_PAIRS];
            Grid te[MAX_TEST];
            uint64_t digest;
            int depth;
            int parent;
            int op_id;
        } EState;
        EState *pool = (EState *)malloc(sizeof(EState) * EG_CAP);
        if (!pool) return;
        uint64_t target_dig = hash_gridset(t->tr_out, t->n_tr);
        int n_states = 1;
        for (int k = 0; k < t->n_tr; k++) pool[0].tr[k] = t->tr_in[k];
        for (int k = 0; k < t->n_te; k++) pool[0].te[k] = t->te_in[k];
        pool[0].digest = hash_gridset(pool[0].tr, t->n_tr);
        pool[0].depth = 0; pool[0].parent = -1; pool[0].op_id = -1;

        for (int idx = 0; idx < n_states && t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms; idx++) {
            if (pool[idx].depth >= 2) continue;
            for (int op = 0; op < N_OPS && n_states < EG_CAP && t->n_sols < MAX_SOLS; op++) {
                /* mark(): stage next state in pool[n_states] and restore() by simply not incrementing n_states */
                EState *cand = &pool[n_states];
                int ok = 1;
                for (int pass = 0; pass < 2 && ok; pass++) {
                    int n = (pass == 0) ? t->n_tr : t->n_te;
                    for (int k = 0; k < n && ok; k++) {
                        const Grid *src = (pass == 0) ? &pool[idx].tr[k] : &pool[idx].te[k];
                        Grid *dst = (pass == 0) ? &cand->tr[k] : &cand->te[k];
                        if (op == 0) fill_object_holes_grid(src, dst, 0, -1, 1);
                        else if (op == 1) fill_object_holes_grid(src, dst, 1, -1, 1);
                        else if (op == 2) ok = op_fill_enclosed_holes(src, dst, 0);
                        else if (op == 3) ok = op_connect_same_color(src, dst, 2);
                        else if (op == 4) ok = op_symmetry_complete(src, dst, 1);
                        else if (op == 5) ok = op_symmetry_complete(src, dst, 2);
                        else if (op == 6) ok = op_geom_and_gravity(src, dst, 4);
                        else if (op == 7) ok = op_geom_and_gravity(src, dst, 5);
                        else if (op == 8) ok = op_geom_and_gravity(src, dst, 6);
                        else if (op == 9) ok = op_geom_and_gravity(src, dst, 7);
                        else ok = op_bbox_fill(src, dst, 1);
                    }
                }
                if (!ok) continue;
                uint64_t dig = hash_gridset(cand->tr, t->n_tr);
                int seen = 0;
                for (int s = 0; s < n_states; s++) {
                    if (pool[s].digest == dig) { seen = 1; break; }
                }
                if (seen) continue; /* restore(): discard observational duplicate */
                cand->digest = dig;
                cand->depth = pool[idx].depth + 1;
                cand->parent = idx;
                cand->op_id = op;
                if (dig == target_dig) {
                    int exact = 1;
                    for (int k = 0; k < t->n_tr; k++) if (!g_eq(&cand->tr[k], &t->tr_out[k])) { exact = 0; break; }
                    if (exact) {
                        char nm[48];
                        snprintf(nm, sizeof(nm), "c11_hyper_eg_d%d_op%d_%d", cand->depth, pool[idx].op_id, op);
                        record_sol(t, nm, cand->depth + 2, cand->te);
                        free(pool);
                        return;
                    }
                }
                n_states++;
            }
        }
        free(pool);
    }
}

/* ---------- Family 68: Inside-Container Cavity Symmetry + Topological Corner Degree + Divider-Panel Mask + Diagonal Pack ---------- */
static void run_hypergraph_cavity_symmetry_and_panel_v1(ZTask *t) {
    if (t->n_tr <= 0 || t->n_sols >= MAX_SOLS || now_ms() >= t->deadline_ms) return;
    int same_dim = 1;
    for (int k = 0; k < t->n_tr; k++) {
        if (t->tr_in[k].h != t->tr_out[k].h || t->tr_in[k].w != t->tr_out[k].w) { same_dim = 0; break; }
    }

    /* 68A: Inside-Container Cavity Symmetry Completion (H=1, V=2, HV=3, Rot180=4) */
    if (same_dim && t->n_sols < MAX_SOLS) {
        for (int sym_m = 1; sym_m <= 4 && t->n_sols < MAX_SOLS; sym_m++) {
            for (int conn8 = 0; conn8 <= 1 && t->n_sols < MAX_SOLS; conn8++) {
                Grid pred[MAX_TEST];
                int ok = 1, any_chg = 0;
                for (int pass = 0; pass < 2 && ok; pass++) {
                    int n = (pass == 0) ? t->n_tr : t->n_te;
                    for (int k = 0; k < n && ok; k++) {
                        const Grid *gi = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                        Grid out = *gi;
                        uint8_t bg = g_bg(gi);
                        HyperObj objs[48];
                        int n_objs = extract_hyper_objs(gi, conn8, 1, objs, 48);
                        for (int oi = 0; oi < n_objs; oi++) {
                            HyperObj *o = &objs[oi];
                            if (o->n_holes <= 0 || o->bh < 4 || o->bw < 4) continue;
                            /* Symmetrize cells inside o's bbox that are NOT part of o itself (interior cavity + enclosed objects!) */
                            int ir0 = o->r0 + 1, ir1 = o->r1 - 1, ic0 = o->c0 + 1, ic1 = o->c1 - 1;
                            int ih = ir1 - ir0 + 1, iw = ic1 - ic0 + 1;
                            if (ih <= 0 || iw <= 0) continue;
                            for (int rr = ir0; rr <= ir1; rr++) for (int cc = ic0; cc <= ic1; cc++) {
                                if (o->mask[rr * gi->w + cc]) continue;
                                uint8_t cur = gi->c[rr * gi->w + cc];
                                if (cur != bg) continue;
                                int mr = ir1 - (rr - ir0), mc = ic1 - (cc - ic0);
                                uint8_t fill = bg;
                                if ((sym_m == 1 || sym_m == 3) && !o->mask[rr * gi->w + mc] && gi->c[rr * gi->w + mc] != bg) fill = gi->c[rr * gi->w + mc];
                                if (fill == bg && (sym_m == 2 || sym_m == 3) && !o->mask[mr * gi->w + cc] && gi->c[mr * gi->w + cc] != bg) fill = gi->c[mr * gi->w + cc];
                                if (fill == bg && (sym_m == 3 || sym_m == 4) && !o->mask[mr * gi->w + mc] && gi->c[mr * gi->w + mc] != bg) fill = gi->c[mr * gi->w + mc];
                                if (fill != bg) out.c[rr * out.w + cc] = fill;
                            }
                        }
                        if (pass == 0) {
                            if (!g_eq(&out, &t->tr_out[k])) ok = 0;
                            else if (!g_eq(&out, gi)) any_chg = 1;
                        } else pred[k] = out;
                    }
                }
                if (ok && any_chg) {
                    char nm[48]; snprintf(nm, sizeof(nm), "c11_hyper_cavity_sym_%d_%d", sym_m, conn8);
                    record_sol(t, nm, 2, pred);
                }
            }
        }
    }

    /* 68B: Topological Degree & Cavity-Adjacency Cellular Rule (exact (is_fg, d4, d8, xv), >= 2 witness guard) */
    if (same_dim && t->n_sols < MAX_SOLS) {
        int *rule_out = (int *)malloc(sizeof(int) * 900);
        int *rule_cnt = (int *)malloc(sizeof(int) * 900);
        int *col_chg = (int *)malloc(sizeof(int) * 900);
        if (rule_out && rule_cnt && col_chg) {
            for (int i = 0; i < 900; i++) { rule_out[i] = -2; rule_cnt[i] = 0; col_chg[i] = 0; }
            int ok = 1, any_chg = 0;
            for (int k = 0; k < t->n_tr && ok; k++) {
                const Grid *gi = &t->tr_in[k], *go = &t->tr_out[k];
                uint8_t bg = g_bg(gi);
                int h = gi->h, w = gi->w;
                for (int r = 0; r < h && ok; r++) for (int c = 0; c < w; c++) {
                    uint8_t xv = gi->c[r * w + c], yv = go->c[r * w + c];
                    if (xv >= 10 || yv >= 10) { ok = 0; break; }
                    int d4 = (r > 0 && gi->c[(r - 1) * w + c] == xv) + (r + 1 < h && gi->c[(r + 1) * w + c] == xv) +
                             (c > 0 && gi->c[r * w + c - 1] == xv) + (c + 1 < w && gi->c[r * w + c + 1] == xv);
                    int d8 = d4 +
                             (r > 0 && c > 0 && gi->c[(r - 1) * w + c - 1] == xv) +
                             (r > 0 && c + 1 < w && gi->c[(r - 1) * w + c + 1] == xv) +
                             (r + 1 < h && c > 0 && gi->c[(r + 1) * w + c - 1] == xv) +
                             (r + 1 < h && c + 1 < w && gi->c[(r + 1) * w + c + 1] == xv);
                    int is_fg = (xv != bg) ? 1 : 0;
                    int key = (is_fg * 450) + (d4 * 90) + (d8 * 10) + xv;
                    if (key < 0 || key >= 900) { ok = 0; break; }
                    if (xv != yv) { any_chg = 1; col_chg[key] = 1; }
                    if (rule_out[key] == -2) { rule_out[key] = yv; rule_cnt[key] = 1; }
                    else if (rule_out[key] != yv) { ok = 0; break; }
                    else rule_cnt[key]++;
                }
            }
            if (ok && any_chg) {
                for (int i = 0; i < 900; i++) {
                    if (col_chg[i] && rule_cnt[i] < 2) { ok = 0; break; }
                }
            }
            if (ok && any_chg) {
                Grid pred[MAX_TEST];
                for (int k = 0; k < t->n_te && ok; k++) {
                    const Grid *gi = &t->te_in[k];
                    pred[k] = *gi;
                    int h = gi->h, w = gi->w;
                    uint8_t bg = g_bg(gi);
                    for (int r = 0; r < h && ok; r++) for (int c = 0; c < w; c++) {
                        uint8_t xv = gi->c[r * w + c];
                        if (xv >= 10) continue;
                        int d4 = (r > 0 && gi->c[(r - 1) * w + c] == xv) + (r + 1 < h && gi->c[(r + 1) * w + c] == xv) +
                                 (c > 0 && gi->c[r * w + c - 1] == xv) + (c + 1 < w && gi->c[r * w + c + 1] == xv);
                        int d8 = d4 +
                                 (r > 0 && c > 0 && gi->c[(r - 1) * w + c - 1] == xv) +
                                 (r > 0 && c + 1 < w && gi->c[(r - 1) * w + c + 1] == xv) +
                                 (r + 1 < h && c > 0 && gi->c[(r + 1) * w + c - 1] == xv) +
                                 (r + 1 < h && c + 1 < w && gi->c[(r + 1) * w + c + 1] == xv);
                        int is_fg = (xv != bg) ? 1 : 0;
                        int key = (is_fg * 450) + (d4 * 90) + (d8 * 10) + xv;
                        if (rule_out[key] < 0) { ok = 0; break; }
                        pred[k].c[r * w + c] = (uint8_t)rule_out[key];
                    }
                }
                if (ok) record_sol(t, "c11_hyper_deg_cell", 3, pred);
            }
        }
        free(rule_out); free(rule_cnt); free(col_chg);
    }

    /* 68C: Divider-Lattice Panel Template-to-Panel Recolor Transfer */
    if (same_dim && t->n_sols < MAX_SOLS) {
        Grid pred[MAX_TEST];
        int ok = 1, any_chg = 0;
        for (int pass = 0; pass < 2 && ok; pass++) {
            int n = (pass == 0) ? t->n_tr : t->n_te;
            for (int k = 0; k < n && ok; k++) {
                const Grid *gi = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                int h = gi->h, w = gi->w;
                uint8_t bg = g_bg(gi);
                int sep_c = -1;
                int r_seps[16], n_rsep = 0, c_seps[16], n_csep = 0;
                for (int r = 0; r < h; r++) {
                    uint8_t v = gi->c[r * w];
                    if (v == bg) continue;
                    int uni = 1;
                    for (int c = 1; c < w; c++) if (gi->c[r * w + c] != v) { uni = 0; break; }
                    if (uni) {
                        if (sep_c < 0) sep_c = v;
                        if (v == sep_c && n_rsep < 16) r_seps[n_rsep++] = r;
                    }
                }
                for (int c = 0; c < w; c++) {
                    uint8_t v = gi->c[c];
                    if (v == bg) continue;
                    int uni = 1;
                    for (int r = 1; r < h; r++) if (gi->c[r * w + c] != v) { uni = 0; break; }
                    if (uni && (sep_c < 0 || v == sep_c) && n_csep < 16) {
                        if (sep_c < 0) sep_c = v;
                        c_seps[n_csep++] = c;
                    }
                }
                if (sep_c < 0 || n_rsep == 0 || n_csep == 0) { ok = 0; break; }
                int rb0[16], rb1[16], nrp = 0, cb0[16], cb1[16], ncp = 0;
                int prev = 0;
                for (int i = 0; i < n_rsep; i++) {
                    if (r_seps[i] > prev && nrp < 16) { rb0[nrp] = prev; rb1[nrp] = r_seps[i] - 1; nrp++; }
                    prev = r_seps[i] + 1;
                }
                if (prev < h && nrp < 16) { rb0[nrp] = prev; rb1[nrp] = h - 1; nrp++; }
                prev = 0;
                for (int i = 0; i < n_csep; i++) {
                    if (c_seps[i] > prev && ncp < 16) { cb0[ncp] = prev; cb1[ncp] = c_seps[i] - 1; ncp++; }
                    prev = c_seps[i] + 1;
                }
                if (prev < w && ncp < 16) { cb0[ncp] = prev; cb1[ncp] = w - 1; ncp++; }
                if (nrp < 2 || ncp < 2) { ok = 0; break; }
                int ph = rb1[0] - rb0[0] + 1, pw = cb1[0] - cb0[0] + 1;
                for (int pr = 0; pr < nrp; pr++) if (rb1[pr] - rb0[pr] + 1 != ph) { ok = 0; break; }
                for (int pc = 0; pc < ncp; pc++) if (cb1[pc] - cb0[pc] + 1 != pw) { ok = 0; break; }
                if (!ok) break;
                /* Find multi-color (>1 fg color) template panel and apply its color pattern to matching single-color panels */
                int src_pr = -1, src_pc = -1;
                for (int pr = 0; pr < nrp && src_pr < 0; pr++) for (int pc = 0; pc < ncp; pc++) {
                    int cm = 0, nc = 0;
                    for (int rr = 0; rr < ph; rr++) for (int cc = 0; cc < pw; cc++) {
                        uint8_t v = gi->c[(rb0[pr] + rr) * w + (cb0[pc] + cc)];
                        if (v != bg && v < 10 && !(cm & (1 << v))) { cm |= (1 << v); nc++; }
                    }
                    if (nc >= 2) { src_pr = pr; src_pc = pc; break; }
                }
                if (src_pr < 0) { ok = 0; break; }
                Grid out = *gi;
                for (int pr = 0; pr < nrp; pr++) for (int pc = 0; pc < ncp; pc++) {
                    if (pr == src_pr && pc == src_pc) continue;
                    int same_mask = 1;
                    for (int rr = 0; rr < ph && same_mask; rr++) for (int cc = 0; cc < pw; cc++) {
                        uint8_t sv = gi->c[(rb0[src_pr] + rr) * w + (cb0[src_pc] + cc)];
                        uint8_t dv = gi->c[(rb0[pr] + rr) * w + (cb0[pc] + cc)];
                        if ((sv != bg) != (dv != bg)) same_mask = 0;
                    }
                    if (same_mask) {
                        for (int rr = 0; rr < ph; rr++) for (int cc = 0; cc < pw; cc++) {
                            out.c[(rb0[pr] + rr) * w + (cb0[pc] + cc)] = gi->c[(rb0[src_pr] + rr) * w + (cb0[src_pc] + cc)];
                        }
                    }
                }
                if (pass == 0) {
                    if (!g_eq(&out, &t->tr_out[k])) ok = 0;
                    else if (!g_eq(&out, gi)) any_chg = 1;
                } else pred[k] = out;
            }
        }
        if (ok && any_chg) record_sol(t, "c11_hyper_panel_tpl_copy", 2, pred);
    }

    /* 68D: Diagonal Corner Object Pack (4-conn/8-conn objects, overlap 0 or 1 at corner) */
    if (same_dim && t->n_sols < MAX_SOLS) {
        for (int overlap = 0; overlap <= 1 && t->n_sols < MAX_SOLS; overlap++) {
            for (int conn8 = 0; conn8 <= 1 && t->n_sols < MAX_SOLS; conn8++) {
                Grid pred[MAX_TEST];
                int ok = 1, any_chg = 0;
                for (int pass = 0; pass < 2 && ok; pass++) {
                    int n = (pass == 0) ? t->n_tr : t->n_te;
                    for (int k = 0; k < n && ok; k++) {
                        const Grid *gi = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                        uint8_t bg = g_bg(gi);
                        HyperObj objs[32];
                        int n_objs = extract_hyper_objs(gi, conn8, 1, objs, 32);
                        if (n_objs < 2) { ok = 0; break; }
                        int ord[32];
                        for (int i = 0; i < n_objs; i++) ord[i] = i;
                        for (int i = 0; i < n_objs; i++) for (int j = i + 1; j < n_objs; j++) {
                            if (objs[ord[j]].c0 < objs[ord[i]].c0 || (objs[ord[j]].c0 == objs[ord[i]].c0 && objs[ord[j]].r0 < objs[ord[i]].r0)) {
                                int tmp = ord[i]; ord[i] = ord[j]; ord[j] = tmp;
                            }
                        }
                        Grid out; out.h = gi->h; out.w = gi->w;
                        memset(out.c, bg, (size_t)(out.h * out.w));
                        int cur_r = 0, cur_c = 0;
                        for (int idx = 0; idx < n_objs; idx++) {
                            HyperObj *o = &objs[ord[idx]];
                            for (int rr = 0; rr < o->bh; rr++) for (int cc = 0; cc < o->bw; cc++) {
                                if (o->mask[(o->r0 + rr) * gi->w + (o->c0 + cc)]) {
                                    if (cur_r + rr < out.h && cur_c + cc < out.w) {
                                        out.c[(cur_r + rr) * out.w + (cur_c + cc)] = o->color;
                                    }
                                }
                            }
                            cur_r += (o->bh > overlap ? o->bh - overlap : o->bh);
                            cur_c += (o->bw > overlap ? o->bw - overlap : o->bw);
                        }
                        if (pass == 0) {
                            if (!g_eq(&out, &t->tr_out[k])) ok = 0;
                            else if (!g_eq(&out, gi)) any_chg = 1;
                        } else pred[k] = out;
                    }
                }
                if (ok && any_chg) {
                    char nm[48]; snprintf(nm, sizeof(nm), "c11_hyper_diag_pack_%d_%d", overlap, conn8);
                    record_sol(t, nm, 2, pred);
                }
            }
        }
    }

    /* 68E: 4-Quadrant Component Collage Pack (when 4 components assemble into 2*bh+gap x 2*bw+gap) */
    if (t->n_sols < MAX_SOLS) {
        for (int gap = 0; gap <= 1 && t->n_sols < MAX_SOLS; gap++) {
            for (int conn8 = 0; conn8 <= 1 && t->n_sols < MAX_SOLS; conn8++) {
                Grid pred[MAX_TEST];
                int ok = 1;
                for (int pass = 0; pass < 2 && ok; pass++) {
                    int n = (pass == 0) ? t->n_tr : t->n_te;
                    for (int k = 0; k < n && ok; k++) {
                        const Grid *gi = (pass == 0) ? &t->tr_in[k] : &t->te_in[k];
                        uint8_t bg = g_bg(gi);
                        HyperObj objs[16];
                        int n_objs = extract_hyper_objs(gi, conn8, 0, objs, 16);
                        if (n_objs != 4) { ok = 0; break; }
                        int bh = objs[0].bh, bw = objs[0].bw;
                        for (int i = 1; i < 4; i++) if (objs[i].bh != bh || objs[i].bw != bw) { ok = 0; break; }
                        if (!ok) break;
                        int out_h = 2 * bh + gap, out_w = 2 * bw + gap;
                        if (out_h > MAX_DIM || out_w > MAX_DIM) { ok = 0; break; }
                        /* Sort into top-2 vs bottom-2 by r0, then left vs right by c0 */
                        int ord[4] = {0, 1, 2, 3};
                        for (int i = 0; i < 4; i++) for (int j = i + 1; j < 4; j++) {
                            if (objs[ord[j]].r0 < objs[ord[i]].r0) { int t_i = ord[i]; ord[i] = ord[j]; ord[j] = t_i; }
                        }
                        if (objs[ord[1]].c0 < objs[ord[0]].c0) { int t_i = ord[0]; ord[0] = ord[1]; ord[1] = t_i; }
                        if (objs[ord[3]].c0 < objs[ord[2]].c0) { int t_i = ord[2]; ord[2] = ord[3]; ord[3] = t_i; }
                        Grid out; out.h = out_h; out.w = out_w;
                        memset(out.c, bg, (size_t)(out_h * out_w));
                        int qr_off[4] = {0, 0, bh + gap, bh + gap};
                        int qc_off[4] = {0, bw + gap, 0, bw + gap};
                        for (int q = 0; q < 4; q++) {
                            HyperObj *o = &objs[ord[q]];
                            for (int rr = 0; rr < bh; rr++) for (int cc = 0; cc < bw; cc++) {
                                int gi_idx = (o->r0 + rr) * gi->w + (o->c0 + cc);
                                if (o->mask[gi_idx]) out.c[(qr_off[q] + rr) * out_w + (qc_off[q] + cc)] = gi->c[gi_idx];
                            }
                        }
                        if (pass == 0) { if (!g_eq(&out, &t->tr_out[k])) ok = 0; }
                        else pred[k] = out;
                    }
                }
                if (ok) {
                    char nm[48]; snprintf(nm, sizeof(nm), "c11_hyper_quad4_pack_%d_%d", gap, conn8);
                    record_sol(t, nm, 2, pred);
                }
            }
        }
    }
}

/* ---------- Public Entrypoint Called via ctypes ---------- */
int zbdd_solve_task(
    int n_tr,
    const int *tr_in_dims, const uint8_t *tr_in_cells,
    const int *tr_out_dims, const uint8_t *tr_out_cells,
    int n_te,
    const int *te_in_dims, const uint8_t *te_in_cells,
    int budget_ms,
    int *out_n_sols,
    int *out_costs,
    char *out_names,
    int *out_te_dims,
    uint8_t *out_te_cells
) {
    if (n_tr <= 0 || n_tr > MAX_PAIRS || n_te <= 0 || n_te > MAX_TEST) return -1;
    ZTask *t = (ZTask *)calloc(1, sizeof(ZTask));
    if (!t) return -2;

    t->n_tr = n_tr;
    t->n_te = n_te;
    t->deadline_ms = now_ms() + (double)(budget_ms > 10 ? budget_ms : 10);

    for (int k = 0; k < n_tr; k++) {
        int h = tr_in_dims[2 * k], w = tr_in_dims[2 * k + 1];
        if (h < 1 || h > MAX_DIM || w < 1 || w > MAX_DIM) { free(t); return -3; }
        t->tr_in[k].h = h; t->tr_in[k].w = w;
        memcpy(t->tr_in[k].c, tr_in_cells + k * MAX_CELLS, (size_t)(h * w));

        h = tr_out_dims[2 * k]; w = tr_out_dims[2 * k + 1];
        if (h < 1 || h > MAX_DIM || w < 1 || w > MAX_DIM) { free(t); return -3; }
        t->tr_out[k].h = h; t->tr_out[k].w = w;
        memcpy(t->tr_out[k].c, tr_out_cells + k * MAX_CELLS, (size_t)(h * w));
    }
    for (int k = 0; k < n_te; k++) {
        int h = te_in_dims[2 * k], w = te_in_dims[2 * k + 1];
        if (h < 1 || h > MAX_DIM || w < 1 || w > MAX_DIM) { free(t); return -3; }
        t->te_in[k].h = h; t->te_in[k].w = w;
        memcpy(t->te_in[k].c, te_in_cells + k * MAX_CELLS, (size_t)(h * w));
    }

    /* Phase 1: Fast direct bitboard & relational families */
    verify_op(t, "fill_holes_enc", 2, op_fill_enclosed_holes, 0);
    for (int col = 1; col <= 9 && t->n_sols < MAX_SOLS; col++) {
        char nm[32]; snprintf(nm, sizeof(nm), "fill_holes_%d", col);
        verify_op(t, nm, 2, op_fill_enclosed_holes, col);
    }
    static const int sym_masks[] = {1, 2, 3, 4, 7, 8, 16, 24, 31, 33, 34, 35, 36, 63, 39};
    for (int i = 0; i < (int)(sizeof(sym_masks) / sizeof(sym_masks[0])) && t->n_sols < MAX_SOLS; i++) {
        char nm[32]; snprintf(nm, sizeof(nm), "sym_%d", sym_masks[i]);
        verify_op(t, nm, 2, op_symmetry_complete, sym_masks[i]);
    }
    for (int occ = -1; occ <= 9 && t->n_sols < MAX_SOLS; occ++) {
        if (now_ms() > t->deadline_ms) break;
        char nm[32]; snprintf(nm, sizeof(nm), "repair_occ_%d", occ);
        verify_op(t, nm, 3, op_repair_occluded_by_period_or_sym, occ);
    }
    for (int cm = 1; cm <= 15 && t->n_sols < MAX_SOLS; cm++) {
        char nm[32]; snprintf(nm, sizeof(nm), "conn_%d", cm);
        verify_op(t, nm, 2, op_connect_same_color, cm);
    }
    for (int bm = 0; bm <= 2 && t->n_sols < MAX_SOLS; bm++) {
        char nm[32]; snprintf(nm, sizeof(nm), "bbox_%d", bm);
        verify_op(t, nm, 2, op_bbox_fill, bm);
    }
    for (int gm = 0; gm <= 5 && t->n_sols < MAX_SOLS; gm++) {
        char nm[32]; snprintf(nm, sizeof(nm), "geom_%d", gm);
        verify_op(t, nm, 2, op_geom_and_gravity, gm);
    }
    for (int sc = 0; sc <= 1 && t->n_sols < MAX_SOLS; sc++) {
        for (int ip = 0; ip <= 1 && t->n_sols < MAX_SOLS; ip++) {
            for (int sel = 0; sel <= 6 && t->n_sols < MAX_SOLS; sel++) {
                char nm[32]; snprintf(nm, sizeof(nm), "sel_%d_%d_%d", sc, ip, sel);
                verify_op(t, nm, 2, op_select_object, sel | (sc << 3) | (ip << 4));
            }
        }
    }
    for (int dm = 0; dm <= 6 && t->n_sols < MAX_SOLS; dm++) {
        char nm[32]; snprintf(nm, sizeof(nm), "div_%d", dm);
        verify_op(t, nm, 2, op_divider_tile_reduce, dm);
    }
    for (int mc = 0; mc <= 9 && t->n_sols < MAX_SOLS; mc++) {
        if (now_ms() > t->deadline_ms) break;
        char nm[32]; snprintf(nm, sizeof(nm), "mask_extract_%d", mc);
        verify_op(t, nm, 3, op_extract_masked_by_sym_or_period, mc);
    }
    for (int bc = 0; bc <= 9 && t->n_sols < MAX_SOLS; bc++) {
        if (now_ms() > t->deadline_ms) break;
        char nm[32]; snprintf(nm, sizeof(nm), "room_flood_%d", bc);
        verify_op(t, nm, 3, op_room_seed_flood, bc);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        verify_op(t, "tmpl_d4_complete", 4, op_template_d4_complete, 0);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_ca_rules(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_2pass_morph_ca(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_directional_ca_rules(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_divider_pair_rules(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_object_relational_ops(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_divider_per_tile_inplace(t);
    }
    for (int fm = 0; fm <= 2 && t->n_sols < MAX_SOLS; fm++) {
        char nm[32]; snprintf(nm, sizeof(nm), "frame_crop_%d", fm);
        verify_op(t, nm, 2, op_frame_crop, fm);
    }
    for (int dc = 0; dc <= 2 && t->n_sols < MAX_SOLS; dc++) {
        char nm[32]; snprintf(nm, sizeof(nm), "div_cons_%d", dc);
        verify_op(t, nm, 3, op_div_consensus_stamp, dc);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_slide_to_obstacle(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_ray_cast_until_barrier(t);
    }
    for (int cm = 0; cm <= 1 && t->n_sols < MAX_SOLS; cm++) {
        char nm[32]; snprintf(nm, sizeof(nm), "comp_grid_%d", cm);
        verify_op(t, nm, 2, op_compress_grid, cm);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        verify_op(t, "min_period_tile", 2, op_extract_minimal_period, 0);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        verify_op(t, "mirror_axis", 3, op_mirror_across_marker_line, 0);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_object_halo_outline(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_object_area_and_shape_recolor(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_bongard_object_rules(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_subgrid_partition_select(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_cross_divider_and_cluster(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_d4_3x3_ca_rules(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_empty_band_lattice_fill(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_enclosed_box_periodic_denoise(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_arithmetic_dot_extrapolation(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_bar_run_length_periodic_emit(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_edge_seed_wave_beam(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_liquid_basin_conservation(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_object_align_to_singleton_marker(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_object_partition_edge_slide(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_corner_topology_and_block_sig(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_object_graph_relational_zbdd(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_per_object_inplace_and_shape_zbdd(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_local_neighborhood_and_3x3_rule_zbdd(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_evolutionary_partial_fitness_obj_search(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_universal_relational_physics_v2(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_residual_guided_refiner_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_trm_recursive_residual_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_obj_prop_and_halo_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_general_arc_dsl_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_tile_sym_ray_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_block_grid_summary_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_dot_pair_connect_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_marker_touch_recolor_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_masked_rect_symmetry_crop_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_hollow_solid_object_pack_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_divider_half_fold_overlay_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_object_size_threshold_recolor_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_corner_legend_color_swap_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_unbroken_line_color_1x1_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_kronecker_motif_and_tile_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_arcgraph_triomino_bounce_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_arcgraph_frame_marker_stamp_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_arcgraph_room_ring_flood_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_arcgraph_cavity_apex_eject_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_arcgraph_legend_and_crossbar_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_arcgraph_stencil_and_dock_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_local_ring_sym_extract_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_d4_quilt_tile_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_framed_and_component_subgrid_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_component_teleport_backfill_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_subgrid_zorder_stack_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_bg_quadrant_or_minority_crop_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_per_color_5x5_stencil_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_divider_collinear_cell_bridge_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_2x2_tile_and_halo_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_corner_chain_pack_and_shear_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_glyph_legend_recolor_and_wire_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_relational_hypergraph_and_egraph_v1(t);
    }
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_hypergraph_cavity_symmetry_and_panel_v1(t);
    }

    /* Phase 2: OE ZBDD-hashed 4-depth compositional beam search + ARC-Forge refiner */
    if (t->n_sols < MAX_SOLS && now_ms() < t->deadline_ms) {
        run_zbdd_oe_beam(t);
    }

    *out_n_sols = t->n_sols;
    for (int s = 0; s < t->n_sols; s++) {
        out_costs[s] = t->sol_cost[s];
        memcpy(out_names + s * NAME_STRIDE, t->sol_name[s], NAME_STRIDE);
        for (int k = 0; k < t->n_te; k++) {
            int idx = (s * MAX_TEST + k);
            int h = t->sol_te[s][k].h, w = t->sol_te[s][k].w;
            out_te_dims[2 * idx] = h;
            out_te_dims[2 * idx + 1] = w;
            memcpy(out_te_cells + idx * MAX_CELLS, t->sol_te[s][k].c, (size_t)(h * w));
        }
    }
    int solved = t->n_sols > 0 ? 1 : 0;
    free(t);
    return solved;
}
