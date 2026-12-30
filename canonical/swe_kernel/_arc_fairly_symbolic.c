/*
 * Pure C99 Zero-Weight Co-Evolved Multigraph ARC Solver (`_arc_fairly_symbolic.c`).
 * Zero neural weights, zero task names, zero external dependencies (no `-lm`).
 *
 * Families:
 *   1. Exact D4 symmetries + anti-overfit functional color bijection
 *   2. Multi-parser object & enclosed-cavity extraction (4/8-conn, mono/multi, cavities)
 *      with canonical D4 shape hashes & relational graph edges
 *   3. Crops / trims / object selectors (20+ universal geometric/topological selectors)
 *   4. Scaling / tiling / mirroring / Kronecker / lattice divider collapse
 *   5. Divider & equal-split panel algebra (AND/OR/XOR/NOR/DIFF/OVERLAY/UNIQUE/COMMON/MAJ/ODD)
 *   6. Reflection symmetry (including shifted axes) & 2D shifted periodic inpainting/extrapolation/crop
 *   7. Typed object & cavity multigraph recoloring, relational marker donation, filtering, in-place geometry
 *   8. Physics (pixel gravity, rigid object slide, magnetism, constant shift, marker-dir slide)
 *   9. Rays, aligned-pair connections, crosshairs, row/col fills, 2-px segment/arrow rays, 2-corner rects
 *  10. Template matching & stamping modulo D4 + counting / histogram / sorting
 *  11. Fast compact local stencil & fixpoint CA (von Neumann bin, Moore counts, D4 3x3 exact, cond flood)
 *  12. Observational-equivalence (FNV-1a) depth-2 & depth-3 beam search scored by Hamming+IoU+CC+MDL
 */
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define MAX_DIM 30
#define MAX_CELLS 900
#define MAX_PAIRS 12
#define MAX_TEST 8
#define MAX_SOLS 2
#define MAX_POOL 12
#define MAX_OBJS 128
#define NAME_STRIDE 128

typedef struct {
    int h, w;
    uint8_t c[MAX_CELLS];
} Grid;

typedef struct {
    int n_tr, n_te;
    Grid tr_in[MAX_PAIRS];
    Grid tr_out[MAX_PAIRS];
    Grid te_in[MAX_TEST];
    int all_same_dim;
    int all_out_same;
    int out_h0, out_w0;
    double deadline_ms;
    /* Bayesian MDL consensus pool of up to MAX_POOL distinct test predictions */
    int n_pool;
    int pool_min_cost[MAX_POOL];
    int pool_votes[MAX_POOL];
    double pool_mass[MAX_POOL];
    uint64_t pool_fam_mask[MAX_POOL];
    char pool_name[MAX_POOL][NAME_STRIDE];
    Grid pool_te[MAX_POOL][MAX_TEST];
    /* Up to 2 distinct solutions exported (top-2 by Bayesian MDL posterior) */
    int n_sols;
    int sol_cost[MAX_SOLS];
    char sol_name[MAX_SOLS][NAME_STRIDE];
    Grid sol_te[MAX_SOLS][MAX_TEST];
} Task;

typedef struct {
    Grid tr[MAX_PAIRS];
    Grid te[MAX_TEST];
    int valid;
} GridSet;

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

static inline void g_fill(Grid *g, int h, int w, uint8_t col) {
    g->h = h; g->w = w;
    memset(g->c, col, (size_t)(h * w));
}

static inline uint8_t g_at(const Grid *g, int r, int c) {
    return g->c[r * g->w + c];
}

static inline void g_set(Grid *g, int r, int c, uint8_t v) {
    g->c[r * g->w + c] = v;
}

static uint8_t g_bg(const Grid *g, int mode) {
    /* mode 0: 0 if count(0) > 0 and >= 20% else mode; 1: strict 0; 2: mode; 3: border mode */
    if (mode == 1) return 0;
    int cnt[10] = {0};
    int n = g->h * g->w;
    if (mode == 3) {
        for (int c = 0; c < g->w; c++) { cnt[g_at(g, 0, c)]++; cnt[g_at(g, g->h - 1, c)]++; }
        for (int r = 1; r < g->h - 1; r++) { cnt[g_at(g, r, 0)]++; cnt[g_at(g, r, g->w - 1)]++; }
    } else {
        for (int i = 0; i < n; i++) cnt[g->c[i]]++;
        if (mode == 0 && cnt[0] * 5 >= n) return 0;
    }
    int best = 0;
    for (int col = 1; col < 10; col++) if (cnt[col] > cnt[best]) best = col;
    return (uint8_t)best;
}

static void g_d4(const Grid *in, Grid *out, int op) {
    int h = in->h, w = in->w;
    if (op == 0) { *out = *in; return; }
    if (op < 4) {
        if (op == 1) { /* rot90 cw */
            out->h = w; out->w = h;
            for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) g_set(out, c, h - 1 - r, g_at(in, r, c));
        } else if (op == 2) { /* rot180 */
            out->h = h; out->w = w;
            for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) g_set(out, h - 1 - r, w - 1 - c, g_at(in, r, c));
        } else { /* rot270 cw */
            out->h = w; out->w = h;
            for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) g_set(out, w - 1 - c, r, g_at(in, r, c));
        }
    } else if (op == 4) { /* flip_h */
        out->h = h; out->w = w;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) g_set(out, r, w - 1 - c, g_at(in, r, c));
    } else if (op == 5) { /* flip_v */
        out->h = h; out->w = w;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) g_set(out, h - 1 - r, c, g_at(in, r, c));
    } else if (op == 6) { /* transpose */
        out->h = w; out->w = h;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) g_set(out, c, r, g_at(in, r, c));
    } else { /* anti-transpose */
        out->h = w; out->w = h;
        for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) g_set(out, w - 1 - c, h - 1 - r, g_at(in, r, c));
    }
}

static uint64_t gs_hash_train(const GridSet *gs, int n_tr) {
    uint64_t h = 1469598103934665603ULL;
    for (int i = 0; i < n_tr; i++) {
        h = (h ^ (uint64_t)gs->tr[i].h) * 1099511628211ULL;
        h = (h ^ (uint64_t)gs->tr[i].w) * 1099511628211ULL;
        int n = gs->tr[i].h * gs->tr[i].w;
        for (int k = 0; k < n; k++) h = (h ^ gs->tr[i].c[k]) * 1099511628211ULL;
    }
    return h;
}

static int task_same_te(const Task *T, const Grid te_a[MAX_TEST], const Grid te_b[MAX_TEST]) {
    for (int i = 0; i < T->n_te; i++) if (!g_eq(&te_a[i], &te_b[i])) return 0;
    return 1;
}

static uint64_t fam_bit_from_name(const char *name) {
    /* Hash first family token (up to ':' or '_' or '|') into 64 buckets to avoid intra-family double-counting */
    uint64_t h = 2166136261u;
    for (int i = 0; name[i] && i < 16 && name[i] != ':' && name[i] != '|' && name[i] != '='; i++) {
        h = (h ^ (uint8_t)name[i]) * 16777619u;
    }
    return 1ULL << (h & 63u);
}

static void task_sync_top2(Task *T) {
    /* Select top-2 distinct predictions from Bayesian MDL consensus pool.
     * Primary boost: sum of independent family weights `1000 / (cost + 4)^2`
     * combined with lowest MDL cost so a single ultra-simple exact rule (cost <= 8)
     * is never drowned out by many high-cost heuristic matches. */
    int best0 = -1, best1 = -1;
    double sc0 = -1.0, sc1 = -1.0;
    for (int p = 0; p < T->n_pool; p++) {
        double c = (double)(T->pool_min_cost[p] > 1 ? T->pool_min_cost[p] : 1);
        double prior = 1000.0 / ((c + 3.0) * (c + 3.0));
        double sc = prior + 0.35 * T->pool_mass[p];
        if (sc > sc0) {
            best1 = best0; sc1 = sc0;
            best0 = p; sc0 = sc;
        } else if (sc > sc1) {
            best1 = p; sc1 = sc;
        }
    }
    T->n_sols = 0;
    int pick[2] = {best0, best1};
    for (int k = 0; k < 2; k++) {
        int p = pick[k];
        if (p < 0) continue;
        int s = T->n_sols++;
        T->sol_cost[s] = T->pool_min_cost[p];
        memcpy(T->sol_name[s], T->pool_name[p], NAME_STRIDE);
        for (int i = 0; i < T->n_te; i++) T->sol_te[s][i] = T->pool_te[p][i];
    }
}

static void task_record(Task *T, const Grid te_pred[MAX_TEST], int cost, const char *name) {
    for (int i = 0; i < T->n_te; i++) if (!g_valid(&te_pred[i])) return;
    if (cost < 1) cost = 1;
    uint64_t fbit = fam_bit_from_name(name);
    double w = 1000.0 / ((double)(cost + 4) * (double)(cost + 4));
    for (int p = 0; p < T->n_pool; p++) {
        if (task_same_te(T, T->pool_te[p], te_pred)) {
            if (!(T->pool_fam_mask[p] & fbit)) {
                T->pool_fam_mask[p] |= fbit;
                T->pool_votes[p]++;
                T->pool_mass[p] += w;
            }
            if (cost < T->pool_min_cost[p]) {
                T->pool_min_cost[p] = cost;
                snprintf(T->pool_name[p], NAME_STRIDE, "%s", name);
            }
            task_sync_top2(T);
            return;
        }
    }
    int slot = -1;
    if (T->n_pool < MAX_POOL) {
        slot = T->n_pool++;
    } else {
        int worst = 0;
        for (int p = 1; p < T->n_pool; p++) {
            if (T->pool_min_cost[p] > T->pool_min_cost[worst]) worst = p;
        }
        if (cost < T->pool_min_cost[worst]) slot = worst;
    }
    if (slot >= 0) {
        T->pool_min_cost[slot] = cost;
        T->pool_votes[slot] = 1;
        T->pool_mass[slot] = w;
        T->pool_fam_mask[slot] = fbit;
        snprintf(T->pool_name[slot], NAME_STRIDE, "%s", name);
        for (int i = 0; i < T->n_te; i++) T->pool_te[slot][i] = te_pred[i];
        task_sync_top2(T);
    }
}

/* Check exact match, or exact match after functional color map (strict anti-overfit gate!) */
static int check_and_record(Task *T, const GridSet *gs, int base_cost, const char *name, int allow_cmap, int allow_d4) {
    if (!gs->valid) return 0;
    int max_d = allow_d4 ? 8 : 1;
    int hit = 0;
    for (int d = 0; d < max_d; d++) {
        int dims_ok = 1;
        for (int i = 0; i < T->n_tr; i++) {
            int ph = (d == 1 || d == 3 || d == 6 || d == 7) ? gs->tr[i].w : gs->tr[i].h;
            int pw = (d == 1 || d == 3 || d == 6 || d == 7) ? gs->tr[i].h : gs->tr[i].w;
            if (ph != T->tr_out[i].h || pw != T->tr_out[i].w) { dims_ok = 0; break; }
        }
        if (!dims_ok) continue;
        int exact = 1;
        int cmap[10];
        for (int c = 0; c < 10; c++) cmap[c] = -1;
        int cmap_ok = allow_cmap;
        int n_changed = 0;
        for (int i = 0; i < T->n_tr; i++) {
            Grid pg;
            g_d4(&gs->tr[i], &pg, d);
            int n = pg.h * pg.w;
            const uint8_t *pc = pg.c, *tc = T->tr_out[i].c;
            for (int k = 0; k < n; k++) {
                uint8_t a = pc[k], b = tc[k];
                if (a != b) exact = 0;
                if (cmap_ok) {
                    if (cmap[a] == -1) { cmap[a] = b; if (a != b) n_changed++; }
                    else if (cmap[a] != b) cmap_ok = 0;
                }
            }
            if (!exact && !cmap_ok) break;
        }
        if (exact) {
            Grid te_p[MAX_TEST];
            for (int i = 0; i < T->n_te; i++) g_d4(&gs->te[i], &te_p[i], d);
            char nm[NAME_STRIDE];
            if (d == 0) snprintf(nm, NAME_STRIDE, "%s", name);
            else snprintf(nm, NAME_STRIDE, "%s|d4_%d", name, d);
            task_record(T, te_p, base_cost + (d ? 4 : 0), nm);
            hit = 1;
        } else if (cmap_ok) {
            /* Anti-overfit: check all test colors either seen in cmap or identity if n_changed <= 2 */
            int unseen = 0;
            for (int i = 0; i < T->n_te; i++) {
                int n = gs->te[i].h * gs->te[i].w;
                for (int k = 0; k < n; k++) if (cmap[gs->te[i].c[k]] == -1) unseen++;
            }
            if (unseen == 0 || (n_changed == 1 && cmap[0] <= 0)) {
                Grid te_p[MAX_TEST];
                for (int i = 0; i < T->n_te; i++) {
                    g_d4(&gs->te[i], &te_p[i], d);
                    int n = te_p[i].h * te_p[i].w;
                    for (int k = 0; k < n; k++) {
                        int mv = cmap[te_p[i].c[k]];
                        if (mv >= 0) te_p[i].c[k] = (uint8_t)mv;
                    }
                }
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "%s|d%d|cm%d", name, d, n_changed);
                task_record(T, te_p, base_cost + (d ? 4 : 0) + 5 + n_changed * 2 + (unseen ? 12 : 0), nm);
                hit = 1;
            }
        }
    }
    return hit;
}

/* --------------------- Object & Cavity Multigraph --------------------- */
typedef struct {
    int id;
    int area, r0, c0, r1, c1, bh, bw, barea;
    uint8_t color;      /* dominant/only color */
    int n_colors;
    int col_mask;
    int n_holes;
    int touches_border;
    int sym_h, sym_v, is_rect, is_square, is_hollow_frame;
    int perimeter;
    uint64_t h_exact, h_d4;
    int shape_freq, shape_freq_d4;
    int n_adj4, n_adj8, contained_by, n_contains;
    int cell_off, cell_len;
} Obj;

typedef struct {
    int n;
    uint8_t bg;
    Obj o[MAX_OBJS];
    int16_t cells[MAX_CELLS]; /* packed r*w+c */
    int16_t owner[MAX_CELLS]; /* object index or -1 */
    uint8_t mask_cav[MAX_CELLS]; /* 1 if enclosed bg cavity */
} ObjList;

static void compute_cavity_mask(const Grid *g, uint8_t bg, uint8_t cav[MAX_CELLS]) {
    int h = g->h, w = g->w, n = h * w;
    uint8_t vis[MAX_CELLS];
    memset(vis, 0, (size_t)n);
    int16_t q[MAX_CELLS];
    int qh = 0, qt = 0;
    for (int r = 0; r < h; r++) {
        for (int c = 0; c < w; c++) {
            if (r == 0 || r == h - 1 || c == 0 || c == w - 1) {
                int idx = r * w + c;
                if (g->c[idx] == bg && !vis[idx]) { vis[idx] = 1; q[qt++] = (int16_t)idx; }
            }
        }
    }
    static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
    while (qh < qt) {
        int idx = q[qh++];
        int r = idx / w, c = idx % w;
        for (int d = 0; d < 4; d++) {
            int nr = r + dr4[d], nc = c + dc4[d];
            if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                int ni = nr * w + nc;
                if (g->c[ni] == bg && !vis[ni]) { vis[ni] = 1; q[qt++] = (int16_t)ni; }
            }
        }
    }
    for (int i = 0; i < n; i++) cav[i] = (g->c[i] == bg && !vis[i]) ? 1 : 0;
}

static uint64_t hash_bin_mask(const uint8_t *m, int h, int w) {
    uint64_t hv = 1469598103934665603ULL;
    hv = (hv ^ (uint64_t)h) * 1099511628211ULL;
    hv = (hv ^ (uint64_t)w) * 1099511628211ULL;
    int n = h * w;
    for (int i = 0; i < n; i++) hv = (hv ^ m[i]) * 1099511628211ULL;
    return hv;
}

/* parser_mode: 0=4-mono, 1=8-mono, 2=4-multi, 3=8-multi, 4=cavities-4conn */
static void extract_objects(const Grid *g, uint8_t bg, int pmode, ObjList *ol) {
    int h = g->h, w = g->w, n = h * w;
    ol->n = 0;
    ol->bg = bg;
    for (int i = 0; i < n; i++) ol->owner[i] = -1;
    compute_cavity_mask(g, bg, ol->mask_cav);

    int conn8 = (pmode == 1 || pmode == 3);
    int multi = (pmode == 2 || pmode == 3);
    int is_cav = (pmode == 4);
    static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
    static const int dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};
    int ndir = conn8 ? 8 : 4;
    int16_t q[MAX_CELLS];
    int cell_pos = 0;

    for (int i = 0; i < n; i++) {
        if (ol->owner[i] != -1) continue;
        if (is_cav) { if (!ol->mask_cav[i]) continue; }
        else { if (g->c[i] == bg) continue; }
        if (ol->n >= MAX_OBJS) break;
        int oid = ol->n++;
        Obj *ob = &ol->o[oid];
        memset(ob, 0, sizeof(*ob));
        ob->id = oid;
        ob->r0 = h; ob->c0 = w; ob->r1 = -1; ob->c1 = -1;
        ob->contained_by = -1;
        ob->cell_off = cell_pos;
        uint8_t base_col = g->c[i];
        int ccnt[10] = {0};
        int qh = 0, qt = 0;
        q[qt++] = (int16_t)i;
        ol->owner[i] = (int16_t)oid;
        while (qh < qt) {
            int idx = q[qh++];
            ol->cells[cell_pos++] = (int16_t)idx;
            int r = idx / w, c = idx % w;
            uint8_t cv = g->c[idx];
            ccnt[cv]++;
            ob->col_mask |= (1 << cv);
            if (r < ob->r0) ob->r0 = r;
            if (r > ob->r1) ob->r1 = r;
            if (c < ob->c0) ob->c0 = c;
            if (c > ob->c1) ob->c1 = c;
            if (r == 0 || r == h - 1 || c == 0 || c == w - 1) ob->touches_border = 1;
            for (int d = 0; d < ndir; d++) {
                int nr = r + dr8[d], nc = c + dc8[d];
                if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                int ni = nr * w + nc;
                if (ol->owner[ni] != -1) continue;
                if (is_cav) { if (!ol->mask_cav[ni]) continue; }
                else if (multi) { if (g->c[ni] == bg) continue; }
                else { if (g->c[ni] != base_col) continue; }
                ol->owner[ni] = (int16_t)oid;
                q[qt++] = (int16_t)ni;
            }
        }
        ob->area = qt;
        ob->cell_len = qt;
        ob->bh = ob->r1 - ob->r0 + 1;
        ob->bw = ob->c1 - ob->c0 + 1;
        ob->barea = ob->bh * ob->bw;
        ob->is_rect = (ob->area == ob->barea);
        ob->is_square = (ob->is_rect && ob->bh == ob->bw);
        int best_c = base_col, best_n = -1;
        for (int k = 0; k < 10; k++) {
            if (ccnt[k] > 0) {
                ob->n_colors++;
                if (ccnt[k] > best_n) { best_n = ccnt[k]; best_c = k; }
            }
        }
        ob->color = (uint8_t)best_c;
        /* Binary shape bbox mask, perimeter, holes, symmetry, D4 canonical hash */
        Grid bm, bm_t;
        g_fill(&bm, ob->bh, ob->bw, 0);
        int perim = 0;
        for (int t = 0; t < ob->cell_len; t++) {
            int idx = ol->cells[ob->cell_off + t];
            int r = idx / w, c = idx % w;
            g_set(&bm, r - ob->r0, c - ob->c0, 1);
            for (int d = 0; d < 4; d++) {
                int nr = r + dr8[d], nc = c + dc8[d];
                if (nr < 0 || nr >= h || nc < 0 || nc >= w || ol->owner[nr * w + nc] != oid) perim++;
            }
        }
        ob->perimeter = perim;
        ob->h_exact = hash_bin_mask(bm.c, bm.h, bm.w);
        ob->h_d4 = ob->h_exact;
        for (int d = 1; d < 8; d++) {
            g_d4(&bm, &bm_t, d);
            uint64_t hd = hash_bin_mask(bm_t.c, bm_t.h, bm_t.w);
            if (hd < ob->h_d4) ob->h_d4 = hd;
        }
        int sh = 1, sv = 1;
        for (int r = 0; r < ob->bh; r++) {
            for (int c = 0; c < ob->bw; c++) {
                if (g_at(&bm, r, c) != g_at(&bm, r, ob->bw - 1 - c)) sh = 0;
                if (g_at(&bm, r, c) != g_at(&bm, ob->bh - 1 - r, c)) sv = 0;
            }
        }
        ob->sym_h = sh; ob->sym_v = sv;
        /* Count 4-conn enclosed holes inside object's own bbox */
        if (ob->bh >= 3 && ob->bw >= 3 && !ob->is_rect) {
            uint8_t hcav[MAX_CELLS];
            compute_cavity_mask(&bm, 0, hcav);
            uint8_t hvis[MAX_CELLS];
            memset(hvis, 0, (size_t)ob->barea);
            int nh = 0;
            for (int k = 0; k < ob->barea; k++) {
                if (hcav[k] && !hvis[k]) {
                    nh++;
                    int hqh = 0, hqt = 0;
                    q[hqt++] = (int16_t)k; hvis[k] = 1;
                    while (hqh < hqt) {
                        int u = q[hqh++];
                        int ur = u / ob->bw, uc = u % ob->bw;
                        for (int d = 0; d < 4; d++) {
                            int nr = ur + dr8[d], nc = uc + dc8[d];
                            if (nr >= 0 && nr < ob->bh && nc >= 0 && nc < ob->bw) {
                                int ni = nr * ob->bw + nc;
                                if (hcav[ni] && !hvis[ni]) { hvis[ni] = 1; q[hqt++] = (int16_t)ni; }
                            }
                        }
                    }
                }
            }
            ob->n_holes = nh;
            int border_cells = 2 * ob->bh + 2 * ob->bw - 4;
            ob->is_hollow_frame = (nh == 1 && ob->area == border_cells);
        }
    }
    /* Shape frequencies & containment/adjacency counts */
    for (int i = 0; i < ol->n; i++) {
        int fe = 0, fd = 0;
        for (int j = 0; j < ol->n; j++) {
            if (ol->o[i].h_exact == ol->o[j].h_exact) fe++;
            if (ol->o[i].h_d4 == ol->o[j].h_d4) fd++;
            if (i != j) {
                if (ol->o[j].r0 < ol->o[i].r0 && ol->o[j].r1 > ol->o[i].r1 &&
                    ol->o[j].c0 < ol->o[i].c0 && ol->o[j].c1 > ol->o[i].c1) {
                    if (ol->o[i].contained_by < 0 || ol->o[j].barea < ol->o[ol->o[i].contained_by].barea)
                        ol->o[i].contained_by = j;
                    ol->o[j].n_contains++;
                }
            }
        }
        ol->o[i].shape_freq = fe;
        ol->o[i].shape_freq_d4 = fd;
    }
    if (ol->n <= 64) {
        uint64_t a4[64] = {0}, a8[64] = {0};
        for (int r = 0; r < h; r++) {
            for (int c = 0; c < w; c++) {
                int u = ol->owner[r * w + c];
                if (u < 0 || u >= 64) continue;
                for (int d = 0; d < 8; d++) {
                    int nr = r + dr8[d], nc = c + dc8[d];
                    if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                    int v = ol->owner[nr * w + nc];
                    if (v >= 0 && v < 64 && v != u) {
                        a8[u] |= (1ULL << v);
                        if (d < 4) a4[u] |= (1ULL << v);
                    }
                }
            }
        }
        for (int i = 0; i < ol->n; i++) {
            ol->o[i].n_adj4 = __builtin_popcountll(a4[i]);
            ol->o[i].n_adj8 = __builtin_popcountll(a8[i]);
        }
    }
}

/* --------------------- Crops, Scaling, Tiling, Panels --------------------- */
static int op_crop_bbox(const Grid *in, Grid *out, int r0, int c0, int r1, int c1) {
    if (r0 < 0 || c0 < 0 || r1 >= in->h || c1 >= in->w || r0 > r1 || c0 > c1) return 0;
    out->h = r1 - r0 + 1; out->w = c1 - c0 + 1;
    for (int r = 0; r < out->h; r++)
        memcpy(&out->c[r * out->w], &in->c[(r0 + r) * in->w + c0], (size_t)out->w);
    return 1;
}

static int op_crop_nonbg(const Grid *in, Grid *out, uint8_t bg) {
    int r0 = in->h, c0 = in->w, r1 = -1, c1 = -1;
    for (int r = 0; r < in->h; r++)
        for (int c = 0; c < in->w; c++)
            if (g_at(in, r, c) != bg) {
                if (r < r0) r0 = r; if (r > r1) r1 = r;
                if (c < c0) c0 = c; if (c > c1) c1 = c;
            }
    return op_crop_bbox(in, out, r0, c0, r1, c1);
}

static int op_dedup_rc(const Grid *in, Grid *out, int do_r, int do_c) {
    int keep_r[MAX_DIM], nr = 0;
    for (int r = 0; r < in->h; r++) {
        if (!do_r || r == 0 || memcmp(&in->c[r * in->w], &in->c[(r - 1) * in->w], (size_t)in->w) != 0)
            keep_r[nr++] = r;
    }
    int keep_c[MAX_DIM], nc = 0;
    for (int c = 0; c < in->w; c++) {
        int same = do_c && c > 0;
        for (int r = 0; r < in->h && same; r++)
            if (g_at(in, r, c) != g_at(in, r, c - 1)) same = 0;
        if (!same) keep_c[nc++] = c;
    }
    if (nr <= 0 || nc <= 0) return 0;
    out->h = nr; out->w = nc;
    for (int i = 0; i < nr; i++)
        for (int j = 0; j < nc; j++)
            g_set(out, i, j, g_at(in, keep_r[i], keep_c[j]));
    return 1;
}

static int op_drop_bg_rc(const Grid *in, Grid *out, uint8_t bg, int do_r, int do_c) {
    int kr[MAX_DIM], nr = 0, kc[MAX_DIM], nc = 0;
    for (int r = 0; r < in->h; r++) {
        int has = !do_r;
        for (int c = 0; c < in->w && !has; c++) if (g_at(in, r, c) != bg) has = 1;
        if (has) kr[nr++] = r;
    }
    for (int c = 0; c < in->w; c++) {
        int has = !do_c;
        for (int r = 0; r < in->h && !has; r++) if (g_at(in, r, c) != bg) has = 1;
        if (has) kc[nc++] = c;
    }
    if (nr <= 0 || nc <= 0) return 0;
    out->h = nr; out->w = nc;
    for (int i = 0; i < nr; i++)
        for (int j = 0; j < nc; j++)
            g_set(out, i, j, g_at(in, kr[i], kc[j]));
    return 1;
}

static int op_upscale(const Grid *in, Grid *out, int kr, int kc) {
    if (kr < 1 || kc < 1 || in->h * kr > MAX_DIM || in->w * kc > MAX_DIM) return 0;
    out->h = in->h * kr; out->w = in->w * kc;
    for (int r = 0; r < out->h; r++)
        for (int c = 0; c < out->w; c++)
            g_set(out, r, c, g_at(in, r / kr, c / kc));
    return 1;
}

/* dmode: 0=stride(0,0), 1=mode, 2=nonbg_mode, 3=max, 4=min, 5=has_nonbg */
static int op_downscale(const Grid *in, Grid *out, int kr, int kc, uint8_t bg, int dmode) {
    if (kr < 1 || kc < 1 || (in->h % kr) != 0 || (in->w % kc) != 0) return 0;
    int oh = in->h / kr, ow = in->w / kc;
    if (oh < 1 || ow < 1) return 0;
    out->h = oh; out->w = ow;
    for (int r = 0; r < oh; r++) {
        for (int c = 0; c < ow; c++) {
            if (dmode == 0) { g_set(out, r, c, g_at(in, r * kr, c * kc)); continue; }
            int cnt[10] = {0}, mx = 0, mn = 9, first_nb = -1;
            for (int dr = 0; dr < kr; dr++)
                for (int dc = 0; dc < kc; dc++) {
                    uint8_t v = g_at(in, r * kr + dr, c * kc + dc);
                    cnt[v]++;
                    if (v > mx) mx = v;
                    if (v < mn) mn = v;
                    if (v != bg && first_nb < 0) first_nb = v;
                }
            if (dmode == 1) {
                int b = 0; for (int k = 1; k < 10; k++) if (cnt[k] > cnt[b]) b = k;
                g_set(out, r, c, (uint8_t)b);
            } else if (dmode == 2) {
                int b = bg, bn = 0;
                for (int k = 0; k < 10; k++) if (k != bg && cnt[k] > bn) { bn = cnt[k]; b = k; }
                g_set(out, r, c, (uint8_t)b);
            } else if (dmode == 3) g_set(out, r, c, (uint8_t)mx);
            else if (dmode == 4) g_set(out, r, c, (uint8_t)mn);
            else g_set(out, r, c, first_nb >= 0 ? (uint8_t)first_nb : bg);
        }
    }
    return 1;
}

static int op_tile_alt(const Grid *in, Grid *out, int nr, int nc, int alt_mode) {
    if (nr < 1 || nc < 1 || in->h * nr > MAX_DIM || in->w * nc > MAX_DIM) return 0;
    out->h = in->h * nr; out->w = in->w * nc;
    for (int br = 0; br < nr; br++) {
        for (int bc = 0; bc < nc; bc++) {
            int fh = 0, fv = 0, rot = 0;
            if (alt_mode == 1) fh = (bc & 1);
            else if (alt_mode == 2) fv = (br & 1);
            else if (alt_mode == 3) { fv = (br & 1); fh = (bc & 1); }
            else if (alt_mode == 4) fh = ((br + bc) & 1);
            else if (alt_mode == 5) fv = ((br + bc) & 1);
            else if (alt_mode == 6 && in->h == in->w) rot = (br * 2 + bc) & 3;
            Grid tile;
            if (rot) g_d4(in, &tile, rot);
            else {
                tile = *in;
                if (fh) { Grid t2; g_d4(&tile, &t2, 4); tile = t2; }
                if (fv) { Grid t2; g_d4(&tile, &t2, 5); tile = t2; }
            }
            for (int r = 0; r < in->h; r++)
                for (int c = 0; c < in->w; c++)
                    g_set(out, br * in->h + r, bc * in->w + c, g_at(&tile, r, c));
        }
    }
    return 1;
}

/* Kronecker self-product: mode 0=normal, 1=inverted, 2=recolor by outer pixel, 3=tile d4 */
static int op_kronecker(const Grid *in, Grid *out, uint8_t bg, int mode, int d4_inner) {
    int h = in->h, w = in->w;
    if (h * h > MAX_DIM || w * w > MAX_DIM) return 0;
    Grid inner;
    g_d4(in, &inner, d4_inner);
    if (inner.h != h || inner.w != w) return 0;
    g_fill(out, h * h, w * w, bg);
    for (int br = 0; br < h; br++) {
        for (int bc = 0; bc < w; bc++) {
            uint8_t ov = g_at(in, br, bc);
            int active = (mode == 1) ? (ov == bg) : (ov != bg);
            if (!active) continue;
            for (int r = 0; r < h; r++) {
                for (int c = 0; c < w; c++) {
                    uint8_t iv = g_at(&inner, r, c);
                    if (mode == 2) g_set(out, br * h + r, bc * w + c, (iv != bg) ? ov : bg);
                    else if (mode == 1) g_set(out, br * h + r, bc * w + c, iv);
                    else g_set(out, br * h + r, bc * w + c, iv);
                }
            }
        }
    }
    return 1;
}

/* Extract regular lattice separated by full uniform rows/cols (or equal cells) */
static int extract_lattice_cells(const Grid *g, int *nr_out, int *nc_out,
                                 int r0s[MAX_DIM], int r1s[MAX_DIM],
                                 int c0s[MAX_DIM], int c1s[MAX_DIM], uint8_t *sep_col_out) {
    for (int sc = 0; sc < 10; sc++) {
        int is_sr[MAX_DIM] = {0}, is_sc[MAX_DIM] = {0};
        int nsr = 0, nsc = 0;
        for (int r = 0; r < g->h; r++) {
            int ok = 1;
            for (int c = 0; c < g->w; c++) if (g_at(g, r, c) != sc) { ok = 0; break; }
            if (ok) { is_sr[r] = 1; nsr++; }
        }
        for (int c = 0; c < g->w; c++) {
            int ok = 1;
            for (int r = 0; r < g->h; r++) if (g_at(g, r, c) != sc) { ok = 0; break; }
            if (ok) { is_sc[c] = 1; nsc++; }
        }
        if (nsr == 0 && nsc == 0) continue;
        int nr = 0, nc = 0, r = 0, c = 0;
        while (r < g->h) {
            while (r < g->h && is_sr[r]) r++;
            if (r >= g->h) break;
            int s = r;
            while (r < g->h && !is_sr[r]) r++;
            r0s[nr] = s; r1s[nr] = r - 1; nr++;
        }
        while (c < g->w) {
            while (c < g->w && is_sc[c]) c++;
            if (c >= g->w) break;
            int s = c;
            while (c < g->w && !is_sc[c]) c++;
            c0s[nc] = s; c1s[nc] = c - 1; nc++;
        }
        if (nr * nc >= 2 && (nr >= 2 || nc >= 2)) {
            *nr_out = nr; *nc_out = nc; *sep_col_out = (uint8_t)sc;
            return 1;
        }
    }
    return 0;
}
/* --------------------- Symmetry & Shifted Periodic Repair / Crop --------------------- */
/* sym_kind: 0=H, 1=V, 2=HV, 3=ROT180, 4=ROT90(sq), 5=D1(sq), 6=D2(sq), 7=D4_ALL(sq) */
static int op_sym_inpaint(const Grid *in, Grid *out, int mask_col, int sym_kind, int crop_mask) {
    int h = in->h, w = in->w;
    int sq = (h == w);
    if (sym_kind >= 4 && !sq) return 0;
    int r0 = h, c0 = w, r1 = -1, c1 = -1, n_mask = 0;
    for (int r = 0; r < h; r++)
        for (int c = 0; c < w; c++)
            if (g_at(in, r, c) == mask_col) {
                n_mask++;
                if (r < r0) r0 = r; if (r > r1) r1 = r;
                if (c < c0) c0 = c; if (c > c1) c1 = c;
            }
    if (n_mask == 0 || n_mask == h * w) return 0;
    if (crop_mask && (r1 - r0 + 1) * (c1 - c0 + 1) > MAX_CELLS) return 0;
    Grid rep = *in;
    for (int r = 0; r < h; r++) {
        for (int c = 0; c < w; c++) {
            if (g_at(in, r, c) != mask_col) continue;
            int cnt[10] = {0};
            int pts_r[8], pts_c[8], np = 0;
            if (sym_kind == 0) { pts_r[np] = r; pts_c[np++] = w - 1 - c; }
            else if (sym_kind == 1) { pts_r[np] = h - 1 - r; pts_c[np++] = c; }
            else if (sym_kind == 2) {
                pts_r[np] = r; pts_c[np++] = w - 1 - c;
                pts_r[np] = h - 1 - r; pts_c[np++] = c;
                pts_r[np] = h - 1 - r; pts_c[np++] = w - 1 - c;
            } else if (sym_kind == 3) { pts_r[np] = h - 1 - r; pts_c[np++] = w - 1 - c; }
            else if (sym_kind == 4) {
                pts_r[np] = c; pts_c[np++] = h - 1 - r;
                pts_r[np] = h - 1 - r; pts_c[np++] = w - 1 - c;
                pts_r[np] = w - 1 - c; pts_c[np++] = r;
            } else if (sym_kind == 5) { pts_r[np] = c; pts_c[np++] = r; }
            else if (sym_kind == 6) { pts_r[np] = w - 1 - c; pts_c[np++] = h - 1 - r; }
            else {
                pts_r[np] = r; pts_c[np++] = w - 1 - c;
                pts_r[np] = h - 1 - r; pts_c[np++] = c;
                pts_r[np] = h - 1 - r; pts_c[np++] = w - 1 - c;
                pts_r[np] = c; pts_c[np++] = r;
                pts_r[np] = w - 1 - c; pts_c[np++] = h - 1 - r;
                pts_r[np] = c; pts_c[np++] = h - 1 - r;
                pts_r[np] = w - 1 - c; pts_c[np++] = r;
            }
            for (int k = 0; k < np; k++) {
                uint8_t v = g_at(in, pts_r[k], pts_c[k]);
                if (v != mask_col) cnt[v]++;
            }
            int best = -1, bn = 0;
            for (int col = 0; col < 10; col++) if (cnt[col] > bn) { bn = cnt[col]; best = col; }
            if (best < 0) return 0;
            g_set(&rep, r, c, (uint8_t)best);
        }
    }
    if (crop_mask) return op_crop_bbox(&rep, out, r0, c0, r1, c1);
    *out = rep;
    return 1;
}

/* SIMD-friendly 10-color bitboard representation + ZBDD-style canonical row hash */
typedef struct {
    int h, w;
    uint32_t col_mask[10][MAX_DIM];
} BBGrid;

static inline void bb_pack(const Grid *g, BBGrid *bb) {
    bb->h = g->h;
    bb->w = g->w;
    memset(bb->col_mask, 0, sizeof(bb->col_mask));
    for (int r = 0; r < g->h; r++) {
        const uint8_t *row = g->c + r * g->w;
        for (int c = 0; c < g->w; c++) {
            uint8_t v = row[c];
            if (v < 10) bb->col_mask[v][r] |= (1u << c);
        }
    }
}

static inline uint64_t bb_zbdd_hash(const BBGrid *bb) {
    uint64_t h = 14695981039346656037ULL;
    h ^= (uint64_t)bb->h * 0x9E3779B97F4A7C15ULL;
    h ^= (uint64_t)bb->w * 0xBF58476D1CE4E5B9ULL;
    for (int col = 0; col < 10; col++) {
        uint64_t ch = 0;
        for (int r = 0; r < bb->h; r++) {
            uint32_t m = bb->col_mask[col][r];
            if (m) ch = (ch * 1315423911ULL) ^ (((uint64_t)r << 32) | (uint64_t)m);
        }
        h = (h ^ ch) * 1099511628211ULL;
    }
    return h;
}

/* Joint multi-axis shifted reflection & diagonal closure inpaint (handles off-center H+V+D4 quilts!) */
static int op_shifted_sym_inpaint(const Grid *in, Grid *out, int mask_col, int crop_mask) {
    int h = in->h, w = in->w;
    int r0 = h, c0 = w, r1 = -1, c1 = -1, n_mask = 0;
    for (int r = 0; r < h; r++)
        for (int c = 0; c < w; c++)
            if (g_at(in, r, c) == mask_col) {
                n_mask++;
                if (r < r0) r0 = r; if (r > r1) r1 = r;
                if (c < c0) c0 = c; if (c > c1) c1 = c;
            }
    if (n_mask == 0 || n_mask == h * w) return 0;
    if (crop_mask && (r1 - r0 + 1) * (c1 - c0 + 1) > MAX_CELLS) return 0;

    int best_sr_sc = -1, best_sr = -1;
    int best_sc_sc = -1, best_sc = -1;
    int best_sd_sc = -1, best_sd = 0;
    int best_sa_sc = -1, best_sa = 0;

    for (int s = 1; s < 2 * h - 1; s++) {
        int agree = 0, clash = 0;
        for (int r = 0; r < h && clash <= 2; r++) {
            int mr = s - r;
            if (mr < 0 || mr >= h || mr == r) continue;
            for (int c = 0; c < w; c++) {
                uint8_t a = g_at(in, r, c), b = g_at(in, mr, c);
                if (a == mask_col || b == mask_col) continue;
                if (a == b) agree++; else { clash++; if (clash > 2) break; }
            }
        }
        if (clash == 0 && agree >= 6 && agree > best_sr_sc) { best_sr_sc = agree; best_sr = s; }
    }
    for (int s = 1; s < 2 * w - 1; s++) {
        int agree = 0, clash = 0;
        for (int r = 0; r < h && clash <= 2; r++) {
            for (int c = 0; c < w; c++) {
                int mc = s - c;
                if (mc < 0 || mc >= w || mc == c) continue;
                uint8_t a = g_at(in, r, c), b = g_at(in, r, mc);
                if (a == mask_col || b == mask_col) continue;
                if (a == b) agree++; else { clash++; if (clash > 2) break; }
            }
        }
        if (clash == 0 && agree >= 6 && agree > best_sc_sc) { best_sc_sc = agree; best_sc = s; }
    }
    /* Diagonal r - c = sd  <=> (r, c) <-> (c + sd, r - sd) */
    for (int sd = -(w - 2); sd <= h - 2; sd++) {
        int agree = 0, clash = 0;
        for (int r = 0; r < h && !clash; r++) {
            for (int c = 0; c < w; c++) {
                int mr = c + sd, mc = r - sd;
                if (mr < 0 || mr >= h || mc < 0 || mc >= w || (mr == r && mc == c)) continue;
                uint8_t a = g_at(in, r, c), b = g_at(in, mr, mc);
                if (a == mask_col || b == mask_col) continue;
                if (a == b) agree++; else { clash = 1; break; }
            }
        }
        if (!clash && agree >= 8 && agree > best_sd_sc) { best_sd_sc = agree; best_sd = sd; }
    }
    /* Anti-diagonal r + c = sa <=> (r, c) <-> (sa - c, sa - r) */
    for (int sa = 1; sa <= h + w - 3; sa++) {
        int agree = 0, clash = 0;
        for (int r = 0; r < h && !clash; r++) {
            for (int c = 0; c < w; c++) {
                int mr = sa - c, mc = sa - r;
                if (mr < 0 || mr >= h || mc < 0 || mc >= w || (mr == r && mc == c)) continue;
                uint8_t a = g_at(in, r, c), b = g_at(in, mr, mc);
                if (a == mask_col || b == mask_col) continue;
                if (a == b) agree++; else { clash = 1; break; }
            }
        }
        if (!clash && agree >= 8 && agree > best_sa_sc) { best_sa_sc = agree; best_sa = sa; }
    }

    if (best_sr < 0 && best_sc < 0 && best_sd_sc < 0 && best_sa_sc < 0) return 0;

    Grid rep = *in;
    for (int pass = 0; pass < 4; pass++) {
        int changed = 0;
        for (int r = 0; r < h; r++) {
            for (int c = 0; c < w; c++) {
                if (g_at(&rep, r, c) != mask_col) continue;
                int cnt[10] = {0};
                if (best_sr >= 0) {
                    int mr = best_sr - r;
                    if (mr >= 0 && mr < h) { uint8_t v = g_at(&rep, mr, c); if (v != mask_col) cnt[v] += 2; }
                }
                if (best_sc >= 0) {
                    int mc = best_sc - c;
                    if (mc >= 0 && mc < w) { uint8_t v = g_at(&rep, r, mc); if (v != mask_col) cnt[v] += 2; }
                }
                if (best_sr >= 0 && best_sc >= 0) {
                    int mr = best_sr - r, mc = best_sc - c;
                    if (mr >= 0 && mr < h && mc >= 0 && mc < w) { uint8_t v = g_at(&rep, mr, mc); if (v != mask_col) cnt[v] += 1; }
                }
                if (best_sd_sc >= 0) {
                    int mr = c + best_sd, mc = r - best_sd;
                    if (mr >= 0 && mr < h && mc >= 0 && mc < w) { uint8_t v = g_at(&rep, mr, mc); if (v != mask_col) cnt[v] += 2; }
                }
                if (best_sa_sc >= 0) {
                    int mr = best_sa - c, mc = best_sa - r;
                    if (mr >= 0 && mr < h && mc >= 0 && mc < w) { uint8_t v = g_at(&rep, mr, mc); if (v != mask_col) cnt[v] += 2; }
                }
                int best = -1, bn = 0;
                for (int col = 0; col < 10; col++) if (cnt[col] > bn) { bn = cnt[col]; best = col; }
                if (best >= 0) {
                    g_set(&rep, r, c, (uint8_t)best);
                    changed = 1;
                }
            }
        }
        if (!changed) break;
    }
    for (int r = 0; r < h; r++)
        for (int c = 0; c < w; c++)
            if (g_at(&rep, r, c) == mask_col) return 0;
    if (crop_mask) return op_crop_bbox(&rep, out, r0, c0, r1, c1);
    *out = rep;
    return 1;
}

/* 2D periodic lattice (with optional diagonal row-shift sh) repair / patch-crop / extrapolate */
static int find_best_period(const Grid *in, int mask_col, int *pr_out, int *pc_out, int *sh_out) {
    int h = in->h, w = in->w;
    int max_pr = h < 12 ? h : 12;
    int max_pc = w < 12 ? w : 12;
    int best_area = 999999, best_agree = -1;
    int bpr = 0, bpc = 0, bsh = 0;
    uint8_t tab[144];
    for (int pr = 1; pr <= max_pr; pr++) {
        for (int pc = 1; pc <= max_pc; pc++) {
            if (pr == h && pc == w) continue;
            if (pr * pc > 120) continue;
            int max_sh = (pr == 1) ? pc : 1;
            for (int sh = 0; sh < max_sh; sh++) {
                memset(tab, 255, (size_t)(pr * pc));
                int clash = 0, filled = 0, agree = 0;
                for (int r = 0; r < h && !clash; r++) {
                    int tr = r % pr;
                    int rshift = (sh > 0) ? ((r * sh) % pc) : 0;
                    for (int c = 0; c < w; c++) {
                        uint8_t v = g_at(in, r, c);
                        if ((int)v == mask_col) continue;
                        int tc = (c - rshift + pc * 64) % pc;
                        int ti = tr * pc + tc;
                        if (tab[ti] == 255) { tab[ti] = v; filled++; }
                        else if (tab[ti] == v) agree++;
                        else { clash = 1; break; }
                    }
                }
                if (!clash && filled == pr * pc && agree >= 4) {
                    int area = pr * pc + (sh ? 2 : 0);
                    if (area < best_area || (area == best_area && agree > best_agree)) {
                        best_area = area; best_agree = agree;
                        bpr = pr; bpc = pc; bsh = sh;
                    }
                }
            }
        }
    }
    if (bpr == 0) return 0;
    *pr_out = bpr; *pc_out = bpc; *sh_out = bsh;
    return 1;
}

static int op_periodic_inpaint(const Grid *in, Grid *out, int mask_col, int crop_mask) {
    int h = in->h, w = in->w;
    int r0 = h, c0 = w, r1 = -1, c1 = -1, n_mask = 0;
    for (int r = 0; r < h; r++)
        for (int c = 0; c < w; c++)
            if (g_at(in, r, c) == mask_col) {
                n_mask++;
                if (r < r0) r0 = r; if (r > r1) r1 = r;
                if (c < c0) c0 = c; if (c > c1) c1 = c;
            }
    if (n_mask == 0 || n_mask == h * w) return 0;
    int pr, pc, sh;
    if (!find_best_period(in, mask_col, &pr, &pc, &sh)) return 0;
    uint8_t tab[144];
    memset(tab, 255, (size_t)(pr * pc));
    for (int r = 0; r < h; r++) {
        int tr = r % pr, rshift = sh ? ((r * sh) % pc) : 0;
        for (int c = 0; c < w; c++) {
            uint8_t v = g_at(in, r, c);
            if ((int)v != mask_col) tab[tr * pc + ((c - rshift + pc * 64) % pc)] = v;
        }
    }
    Grid rep = *in;
    for (int r = 0; r < h; r++) {
        int tr = r % pr, rshift = sh ? ((r * sh) % pc) : 0;
        for (int c = 0; c < w; c++) {
            if (g_at(in, r, c) == mask_col) {
                uint8_t v = tab[tr * pc + ((c - rshift + pc * 64) % pc)];
                if (v == 255) return 0;
                g_set(&rep, r, c, v);
            }
        }
    }
    if (crop_mask) return op_crop_bbox(&rep, out, r0, c0, r1, c1);
    *out = rep;
    return 1;
}

/* --------------------- Physics: Gravity, Slide, Magnetism, Shift --------------------- */
/* dir: 0=N, 1=S, 2=E, 3=W */
static void op_pixel_gravity(const Grid *in, Grid *out, uint8_t bg, int dir, int wall_col) {
    int h = in->h, w = in->w;
    *out = *in;
    if (dir == 0 || dir == 1) {
        for (int c = 0; c < w; c++) {
            int seg_start = 0;
            while (seg_start < h) {
                if (wall_col >= 0 && g_at(in, seg_start, c) == wall_col) { seg_start++; continue; }
                int seg_end = seg_start;
                while (seg_end < h && !(wall_col >= 0 && g_at(in, seg_end, c) == wall_col)) seg_end++;
                uint8_t vals[MAX_DIM]; int nv = 0;
                for (int r = seg_start; r < seg_end; r++) {
                    uint8_t v = g_at(in, r, c);
                    if (v != bg) vals[nv++] = v;
                    g_set(out, r, c, bg);
                }
                for (int k = 0; k < nv; k++) {
                    int tr = (dir == 0) ? (seg_start + k) : (seg_end - nv + k);
                    g_set(out, tr, c, vals[k]);
                }
                seg_start = seg_end;
            }
        }
    } else {
        for (int r = 0; r < h; r++) {
            int seg_start = 0;
            while (seg_start < w) {
                if (wall_col >= 0 && g_at(in, r, seg_start) == wall_col) { seg_start++; continue; }
                int seg_end = seg_start;
                while (seg_end < w && !(wall_col >= 0 && g_at(in, r, seg_end) == wall_col)) seg_end++;
                uint8_t vals[MAX_DIM]; int nv = 0;
                for (int c = seg_start; c < seg_end; c++) {
                    uint8_t v = g_at(in, r, c);
                    if (v != bg) vals[nv++] = v;
                    g_set(out, r, c, bg);
                }
                for (int k = 0; k < nv; k++) {
                    int tc = (dir == 3) ? (seg_start + k) : (seg_end - nv + k);
                    g_set(out, r, tc, vals[k]);
                }
                seg_start = seg_end;
            }
        }
    }
}

static void op_rigid_gravity(const Grid *in, Grid *out, uint8_t bg, int pmode, int dir, int leave_trail) {
    static const int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, 1, -1};
    int h = in->h, w = in->w;
    *out = *in;
    ObjList ol;
    extract_objects(in, bg, pmode, &ol);
    if (ol.n == 0 || ol.n > 64) return;
    int ord[64];
    for (int i = 0; i < ol.n; i++) ord[i] = i;
    /* Sort objects front-to-back along gravity direction */
    for (int i = 0; i < ol.n; i++) {
        for (int j = i + 1; j < ol.n; j++) {
            Obj *a = &ol.o[ord[i]], *b = &ol.o[ord[j]];
            int swap = 0;
            if (dir == 0 && b->r0 < a->r0) swap = 1;
            else if (dir == 1 && b->r1 > a->r1) swap = 1;
            else if (dir == 2 && b->c1 > a->c1) swap = 1;
            else if (dir == 3 && b->c0 < a->c0) swap = 1;
            if (swap) { int t = ord[i]; ord[i] = ord[j]; ord[j] = t; }
        }
    }
    int shift_r = dr[dir], shift_c = dc[dir];
    for (int oi = 0; oi < ol.n; oi++) {
        Obj *ob = &ol.o[ord[oi]];
        uint8_t saved[MAX_CELLS];
        for (int t = 0; t < ob->cell_len; t++) {
            int idx = ol.cells[ob->cell_off + t];
            saved[t] = out->c[idx];
            if (!leave_trail) out->c[idx] = bg;
        }
        int step = 0;
        while (step < 30) {
            int ok = 1;
            for (int t = 0; t < ob->cell_len; t++) {
                int idx = ol.cells[ob->cell_off + t];
                int nr = idx / w + shift_r * (step + 1);
                int nc = idx % w + shift_c * (step + 1);
                if (nr < 0 || nr >= h || nc < 0 || nc >= w) { ok = 0; break; }
                int nidx = nr * w + nc;
                if (out->c[nidx] != bg && (!leave_trail || ol.owner[nidx] != ob->id)) { ok = 0; break; }
            }
            if (!ok) break;
            step++;
            if (leave_trail) {
                for (int t = 0; t < ob->cell_len; t++) {
                    int idx = ol.cells[ob->cell_off + t];
                    g_set(out, idx / w + shift_r * step, idx % w + shift_c * step, saved[t]);
                }
            }
        }
        for (int t = 0; t < ob->cell_len; t++) {
            int idx = ol.cells[ob->cell_off + t];
            g_set(out, idx / w + shift_r * step, idx % w + shift_c * step, saved[t]);
        }
    }
}

/* --------------------- Rays, Lines, Crosshairs, Rects, Denoise, Outline --------------------- */
static void op_connect_same_color(const Grid *in, Grid *out, uint8_t bg, int mode, int draw_col) {
    /* mode: 0=HV, 1=H, 2=V, 3=DIAG, 4=HVD; draw_col=-1 => endpoint color */
    int h = in->h, w = in->w;
    *out = *in;
    if (mode == 0 || mode == 1 || mode == 4) {
        for (int r = 0; r < h; r++) {
            for (int c1 = 0; c1 < w; c1++) {
                uint8_t v = g_at(in, r, c1);
                if (v == bg) continue;
                for (int c2 = c1 + 1; c2 < w; c2++) {
                    uint8_t v2 = g_at(in, r, c2);
                    if (v2 == bg) continue;
                    if (v2 == v) {
                        uint8_t dc = (draw_col >= 0) ? (uint8_t)draw_col : v;
                        for (int c = c1 + 1; c < c2; c++) g_set(out, r, c, dc);
                    }
                    break;
                }
            }
        }
    }
    if (mode == 0 || mode == 2 || mode == 4) {
        for (int c = 0; c < w; c++) {
            for (int r1 = 0; r1 < h; r1++) {
                uint8_t v = g_at(in, r1, c);
                if (v == bg) continue;
                for (int r2 = r1 + 1; r2 < h; r2++) {
                    uint8_t v2 = g_at(in, r2, c);
                    if (v2 == bg) continue;
                    if (v2 == v) {
                        uint8_t dc = (draw_col >= 0) ? (uint8_t)draw_col : v;
                        for (int r = r1 + 1; r < r2; r++) g_set(out, r, c, dc);
                    }
                    break;
                }
            }
        }
    }
    if (mode == 3 || mode == 4) {
        static const int ddr[2] = {1, 1}, ddc[2] = {1, -1};
        for (int d = 0; d < 2; d++) {
            for (int r1 = 0; r1 < h; r1++) {
                for (int c1 = 0; c1 < w; c1++) {
                    uint8_t v = g_at(in, r1, c1);
                    if (v == bg) continue;
                    int r2 = r1 + ddr[d], c2 = c1 + ddc[d];
                    while (r2 >= 0 && r2 < h && c2 >= 0 && c2 < w) {
                        uint8_t v2 = g_at(in, r2, c2);
                        if (v2 != bg) {
                            if (v2 == v) {
                                uint8_t dc = (draw_col >= 0) ? (uint8_t)draw_col : v;
                                int rr = r1 + ddr[d], cc = c1 + ddc[d];
                                while (rr != r2 || cc != c2) {
                                    if (g_at(out, rr, cc) == bg) g_set(out, rr, cc, dc);
                                    rr += ddr[d]; cc += ddc[d];
                                }
                            }
                            break;
                        }
                        r2 += ddr[d]; c2 += ddc[d];
                    }
                }
            }
        }
    }
}

static void op_fill_cavities(const Grid *in, Grid *out, uint8_t bg, int fill_col) {
    /* fill_col >= 0: fixed color; -1: border majority color */
    int h = in->h, w = in->w;
    uint8_t cav[MAX_CELLS];
    compute_cavity_mask(in, bg, cav);
    *out = *in;
    if (fill_col >= 0) {
        for (int i = 0; i < h * w; i++) if (cav[i]) out->c[i] = (uint8_t)fill_col;
        return;
    }
    /* Per-cavity border color */
    uint8_t vis[MAX_CELLS];
    memset(vis, 0, (size_t)(h * w));
    int16_t q[MAX_CELLS];
    static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
    for (int i = 0; i < h * w; i++) {
        if (!cav[i] || vis[i]) continue;
        int qh = 0, qt = 0, bcnt[10] = {0};
        q[qt++] = (int16_t)i; vis[i] = 1;
        while (qh < qt) {
            int u = q[qh++];
            int r = u / w, c = u % w;
            for (int d = 0; d < 4; d++) {
                int nr = r + dr4[d], nc = c + dc4[d];
                if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                int ni = nr * w + nc;
                if (cav[ni] && !vis[ni]) { vis[ni] = 1; q[qt++] = (int16_t)ni; }
                else if (in->c[ni] != bg) bcnt[in->c[ni]]++;
            }
        }
        int best = bg, bn = 0;
        for (int col = 0; col < 10; col++) if (bcnt[col] > bn) { bn = bcnt[col]; best = col; }
        for (int t = 0; t < qt; t++) out->c[q[t]] = (uint8_t)best;
    }
}

/* morph_kind: 0=outline4, 1=outline8, 2=outline_diag, 3=hollow4, 4=hollow8, 5=denoise4, 6=denoise8, 7=fill_bbox */
static void op_morph(const Grid *in, Grid *out, uint8_t bg, int morph_kind, int col) {
    static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
    static const int dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};
    int h = in->h, w = in->w;
    *out = *in;
    if (morph_kind == 7) {
        ObjList ol;
        extract_objects(in, bg, 0, &ol);
        for (int i = 0; i < ol.n; i++) {
            uint8_t fc = (col >= 0) ? (uint8_t)col : ol.o[i].color;
            for (int r = ol.o[i].r0; r <= ol.o[i].r1; r++)
                for (int c = ol.o[i].c0; c <= ol.o[i].c1; c++)
                    if (g_at(out, r, c) == bg) g_set(out, r, c, fc);
        }
        return;
    }
    for (int r = 0; r < h; r++) {
        for (int c = 0; c < w; c++) {
            uint8_t v = g_at(in, r, c);
            if (morph_kind <= 2) {
                if (v != bg) continue;
                int s = (morph_kind == 2) ? 4 : 0;
                int e = (morph_kind == 0) ? 4 : 8;
                int cnt[10] = {0}, hit = 0;
                for (int d = s; d < e; d++) {
                    int nr = r + dr8[d], nc = c + dc8[d];
                    if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                        uint8_t nv = g_at(in, nr, nc);
                        if (nv != bg) { cnt[nv]++; hit = 1; }
                    }
                }
                if (hit) {
                    if (col >= 0) g_set(out, r, c, (uint8_t)col);
                    else {
                        int b = 0; for (int k = 1; k < 10; k++) if (cnt[k] > cnt[b]) b = k;
                        g_set(out, r, c, (uint8_t)b);
                    }
                }
            } else if (morph_kind == 3 || morph_kind == 4) {
                if (v == bg) continue;
                int e = (morph_kind == 3) ? 4 : 8;
                int interior = 1;
                for (int d = 0; d < e; d++) {
                    int nr = r + dr8[d], nc = c + dc8[d];
                    if (nr < 0 || nr >= h || nc < 0 || nc >= w || g_at(in, nr, nc) != v) { interior = 0; break; }
                }
                if (interior) g_set(out, r, c, (col >= 0) ? (uint8_t)col : bg);
            } else {
                if (v == bg) continue;
                int e = (morph_kind == 5) ? 4 : 8;
                int same = 0;
                for (int d = 0; d < e; d++) {
                    int nr = r + dr8[d], nc = c + dc8[d];
                    if (nr >= 0 && nr < h && nc >= 0 && nc < w && g_at(in, nr, nc) != bg) same++;
                }
                if (same == 0) g_set(out, r, c, bg);
            }
        }
    }
}

static void op_shoot_rays(const Grid *in, Grid *out, uint8_t bg, int dir_mask, int src_col, int draw_col, int stop_wall) {
    static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
    static const int dc8[8] = {0, 0, 1, -1, 1, -1, 1, -1};
    int h = in->h, w = in->w;
    *out = *in;
    for (int r = 0; r < h; r++) {
        for (int c = 0; c < w; c++) {
            uint8_t v = g_at(in, r, c);
            if (v == bg) continue;
            if (src_col >= 0 && v != src_col) continue;
            uint8_t dc = (draw_col >= 0) ? (uint8_t)draw_col : v;
            for (int d = 0; d < 8; d++) {
                if (!(dir_mask & (1 << d))) continue;
                int nr = r + dr8[d], nc = c + dc8[d];
                while (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                    if (g_at(in, nr, nc) != bg) {
                        if (stop_wall) break;
                    } else {
                        g_set(out, nr, nc, dc);
                    }
                    nr += dr8[d]; nc += dc8[d];
                }
            }
        }
    }
}

/* Fill row/col with unique non-bg color or shift non-bg by (dr,dc) */
static void op_fill_rc_unique(const Grid *in, Grid *out, uint8_t bg, int do_r, int do_c) {
    int h = in->h, w = in->w;
    *out = *in;
    if (do_r) {
        for (int r = 0; r < h; r++) {
            int u = -1, multi = 0;
            for (int c = 0; c < w; c++) {
                uint8_t v = g_at(in, r, c);
                if (v != bg) { if (u < 0) u = v; else if (u != v) multi = 1; }
            }
            if (u >= 0 && !multi) for (int c = 0; c < w; c++) g_set(out, r, c, (uint8_t)u);
        }
    }
    if (do_c) {
        for (int c = 0; c < w; c++) {
            int u = -1, multi = 0;
            for (int r = 0; r < h; r++) {
                uint8_t v = g_at(in, r, c);
                if (v != bg) { if (u < 0) u = v; else if (u != v) multi = 1; }
            }
            if (u >= 0 && !multi) for (int r = 0; r < h; r++) if (g_at(out, r, c) == bg) g_set(out, r, c, (uint8_t)u);
        }
    }
}

static void op_rect_from_corners(const Grid *in, Grid *out, uint8_t bg, int filled) {
    int h = in->h, w = in->w;
    *out = *in;
    for (int col = 0; col < 10; col++) {
        if (col == bg) continue;
        int r0 = h, c0 = w, r1 = -1, c1 = -1, cnt = 0;
        for (int r = 0; r < h; r++)
            for (int c = 0; c < w; c++)
                if (g_at(in, r, c) == col) {
                    cnt++;
                    if (r < r0) r0 = r; if (r > r1) r1 = r;
                    if (c < c0) c0 = c; if (c > c1) c1 = c;
                }
        if (cnt >= 2 && cnt <= 4 && (r1 > r0 || c1 > c0)) {
            for (int r = r0; r <= r1; r++)
                for (int c = c0; c <= c1; c++)
                    if (filled || r == r0 || r == r1 || c == c0 || c == c1)
                        if (g_at(out, r, c) == bg) g_set(out, r, c, (uint8_t)col);
        }
    }
}
/* --------------------- High-Level Learners & Beam Composition --------------------- */

static int64_t obj_feature(const ObjList *ol, int i, int fid) {
    const Obj *o = &ol->o[i];
    int max_a = 0, min_a = 999999, rank_asc = 0;
    if (fid >= 18 && fid <= 22) {
        for (int j = 0; j < ol->n; j++) {
            if (ol->o[j].area > max_a) max_a = ol->o[j].area;
            if (ol->o[j].area < min_a) min_a = ol->o[j].area;
            if (ol->o[j].area < o->area) rank_asc++;
        }
    }
    switch (fid) {
        case 0: return o->color;
        case 1: return o->area;
        case 2: return o->bh;
        case 3: return o->bw;
        case 4: return o->barea;
        case 5: return o->n_holes;
        case 6: return o->is_rect;
        case 7: return o->is_square;
        case 8: return (o->bh == 1 || o->bw == 1) ? 1 : 0;
        case 9: return (o->area == 1) ? 1 : 0;
        case 10: return o->touches_border;
        case 11: return o->sym_h * 2 + o->sym_v;
        case 12: return (int64_t)o->h_exact;
        case 13: return (int64_t)o->h_d4;
        case 14: return o->shape_freq;
        case 15: return (o->shape_freq == 1) ? 1 : 0;
        case 16: return (o->shape_freq_d4 == 1) ? 1 : 0;
        case 17: return o->perimeter;
        case 18: return (o->area == max_a) ? 1 : 0;
        case 19: return (o->area == min_a) ? 1 : 0;
        case 20: return rank_asc;
        case 21: return (o->bh == o->bw) ? 0 : ((o->bh > o->bw) ? 1 : 2);
        case 22: return o->area & 1;
        case 23: return o->n_adj4;
        case 24: return o->n_adj8;
        case 25: return (o->contained_by >= 0) ? 1 : 0;
        case 26: return o->n_contains;
        case 27: return o->is_hollow_frame;
        case 28: return o->n_colors;
        case 29: return (o->bh > o->bw) ? o->bh : o->bw;
        case 30: return (o->bh < o->bw) ? o->bh : o->bw;
        default: return o->area % 3;
    }
}

/* Learn exact 1-feature object recoloring across all train pairs (works for cavities too!) */
static void try_obj_recolor_and_rel(Task *T, const GridSet *src, int base_cost, const char *prefix) {
    for (int i = 0; i < T->n_tr; i++)
        if (src->tr[i].h != T->tr_out[i].h || src->tr[i].w != T->tr_out[i].w) return;

    int bg_modes[2] = {0, 2};
    for (int bm = 0; bm < 2; bm++) {
        for (int pmode = 0; pmode < 5; pmode++) {
            ObjList tr_ol[MAX_PAIRS];
            int tr_ok = 1;
            int total_objs = 0;
            uint8_t target_col[MAX_PAIRS][MAX_OBJS];
            for (int i = 0; i < T->n_tr; i++) {
                uint8_t bg = g_bg(&src->tr[i], bg_modes[bm]);
                extract_objects(&src->tr[i], bg, pmode, &tr_ol[i]);
                if (tr_ol[i].n == 0) { tr_ok = 0; break; }
                total_objs += tr_ol[i].n;
                /* Verify non-object cells already match output! */
                int n = src->tr[i].h * src->tr[i].w;
                for (int k = 0; k < n; k++) {
                    if (tr_ol[i].owner[k] < 0 && src->tr[i].c[k] != T->tr_out[i].c[k]) { tr_ok = 0; break; }
                }
                if (!tr_ok) break;
                /* Verify each object has uniform output color */
                for (int oi = 0; oi < tr_ol[i].n; oi++) {
                    Obj *ob = &tr_ol[i].o[oi];
                    uint8_t tc = T->tr_out[i].c[tr_ol[i].cells[ob->cell_off]];
                    for (int t = 1; t < ob->cell_len; t++) {
                        if (T->tr_out[i].c[tr_ol[i].cells[ob->cell_off + t]] != tc) { tr_ok = 0; break; }
                    }
                    if (!tr_ok) break;
                    target_col[i][oi] = tc;
                }
                if (!tr_ok) break;
            }
            if (!tr_ok || total_objs == 0) continue;

            ObjList te_ol[MAX_TEST];
            for (int i = 0; i < T->n_te; i++)
                extract_objects(&src->te[i], g_bg(&src->te[i], bg_modes[bm]), pmode, &te_ol[i]);

            /* A) 1-feature exact map: feat(o) -> target_col (or keep self color) */
            for (int keep_mode = 0; keep_mode < 2; keep_mode++) {
                for (int fid = 0; fid < 32; fid++) {
                    int64_t keys[64];
                    int vals[64]; /* 0..9 color, 10=keep_self, 11=bg */
                    int nk = 0, clash = 0, n_changed = 0;
                    for (int i = 0; i < T->n_tr && !clash; i++) {
                        uint8_t bg = tr_ol[i].bg;
                        for (int oi = 0; oi < tr_ol[i].n; oi++) {
                            int64_t fv = obj_feature(&tr_ol[i], oi, fid);
                            uint8_t tc = target_col[i][oi];
                            int v = (int)tc;
                            if (keep_mode == 1) {
                                if (tc == tr_ol[i].o[oi].color) v = 10;
                                else if (tc == bg) v = 11;
                            }
                            if (tc != tr_ol[i].o[oi].color) n_changed++;
                            int found = -1;
                            for (int m = 0; m < nk; m++) if (keys[m] == fv) { found = m; break; }
                            if (found < 0) {
                                if (nk >= 64) { clash = 1; break; }
                                keys[nk] = fv; vals[nk] = v; nk++;
                            } else if (vals[found] != v) { clash = 1; break; }
                        }
                    }
                    if (clash || n_changed == 0 || nk > 16) continue;
                    /* Check test coverage: require all test feature values seen (or keep_self default for shapes if nk<=4) */
                    int unseen = 0;
                    Grid te_p[MAX_TEST];
                    for (int i = 0; i < T->n_te; i++) {
                        te_p[i] = src->te[i];
                        uint8_t bg = te_ol[i].bg;
                        for (int oi = 0; oi < te_ol[i].n; oi++) {
                            int64_t fv = obj_feature(&te_ol[i], oi, fid);
                            int found = -1;
                            for (int m = 0; m < nk; m++) if (keys[m] == fv) { found = m; break; }
                            if (found < 0) { unseen++; continue; }
                            int v = vals[found];
                            if (v == 10) continue;
                            uint8_t out_c = (v == 11) ? bg : (uint8_t)v;
                            Obj *ob = &te_ol[i].o[oi];
                            for (int t = 0; t < ob->cell_len; t++) te_p[i].c[te_ol[i].cells[ob->cell_off + t]] = out_c;
                        }
                    }
                    if (unseen == 0) {
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "%sobj_rc(p%d,f%d,k%d,n%d)", prefix, pmode, fid, keep_mode, nk);
                        int cost = base_cost + 12 + nk * 3 + (fid == 12 || fid == 13 ? 4 : 0);
                        task_record(T, te_p, cost, nm);
                    }
                }
            }

            /* B) Relational donor recolor: enclosed/enclosing/adj4/adj8/nearest singleton */
            for (int rmode = 0; rmode < 5; rmode++) {
                /* 0=enclosing frame color, 1=inner object color, 2=adj4 nbr color, 3=adj8 nbr color, 4=nearest other obj */
                int ok_r = 1;
                for (int i = 0; i < T->n_tr && ok_r; i++) {
                    ObjList *ol = &tr_ol[i];
                    int w = src->tr[i].w, h = src->tr[i].h;
                    for (int oi = 0; oi < ol->n; oi++) {
                        uint8_t pred_c = ol->o[oi].color;
                        if (rmode == 0) {
                            int par = ol->o[oi].contained_by;
                            if (par >= 0) pred_c = ol->o[par].color;
                        } else if (rmode == 1) {
                            for (int j = 0; j < ol->n; j++) if (ol->o[j].contained_by == oi) { pred_c = ol->o[j].color; break; }
                        } else if (rmode == 2 || rmode == 3) {
                            static const int dr8[8] = {-1,1,0,0,-1,-1,1,1}, dc8[8] = {0,0,-1,1,-1,1,-1,1};
                            int nd = (rmode == 2) ? 4 : 8;
                            int best_a = 999999;
                            for (int t = 0; t < ol->o[oi].cell_len; t++) {
                                int idx = ol->cells[ol->o[oi].cell_off + t];
                                int r = idx / w, c = idx % w;
                                for (int d = 0; d < nd; d++) {
                                    int nr = r + dr8[d], nc = c + dc8[d];
                                    if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                                    int v = ol->owner[nr * w + nc];
                                    if (v >= 0 && v != oi && ol->o[v].area < ol->o[oi].area && ol->o[v].area < best_a) {
                                        best_a = ol->o[v].area; pred_c = ol->o[v].color;
                                    }
                                }
                            }
                        } else {
                            int best_d = 999999;
                            int cr = ol->o[oi].r0 + ol->o[oi].r1, cc = ol->o[oi].c0 + ol->o[oi].c1;
                            for (int j = 0; j < ol->n; j++) {
                                if (j == oi || ol->o[j].area != 1) continue;
                                int d = abs((ol->o[j].r0 + ol->o[j].r1) - cr) + abs((ol->o[j].c0 + ol->o[j].c1) - cc);
                                if (d < best_d) { best_d = d; pred_c = ol->o[j].color; }
                            }
                        }
                        if (pred_c != target_col[i][oi]) { ok_r = 0; break; }
                    }
                }
                if (ok_r) {
                    Grid te_p[MAX_TEST];
                    for (int i = 0; i < T->n_te; i++) {
                        te_p[i] = src->te[i];
                        ObjList *ol = &te_ol[i];
                        int w = src->te[i].w, h = src->te[i].h;
                        for (int oi = 0; oi < ol->n; oi++) {
                            uint8_t pred_c = ol->o[oi].color;
                            if (rmode == 0) { int par = ol->o[oi].contained_by; if (par >= 0) pred_c = ol->o[par].color; }
                            else if (rmode == 1) { for (int j = 0; j < ol->n; j++) if (ol->o[j].contained_by == oi) { pred_c = ol->o[j].color; break; } }
                            else if (rmode == 2 || rmode == 3) {
                                static const int dr8[8] = {-1,1,0,0,-1,-1,1,1}, dc8[8] = {0,0,-1,1,-1,1,-1,1};
                                int nd = (rmode == 2) ? 4 : 8, best_a = 999999;
                                for (int t = 0; t < ol->o[oi].cell_len; t++) {
                                    int idx = ol->cells[ol->o[oi].cell_off + t], r = idx / w, c = idx % w;
                                    for (int d = 0; d < nd; d++) {
                                        int nr = r + dr8[d], nc = c + dc8[d];
                                        if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                                        int v = ol->owner[nr * w + nc];
                                        if (v >= 0 && v != oi && ol->o[v].area < ol->o[oi].area && ol->o[v].area < best_a) {
                                            best_a = ol->o[v].area; pred_c = ol->o[v].color;
                                        }
                                    }
                                }
                            } else {
                                int best_d = 999999, cr = ol->o[oi].r0 + ol->o[oi].r1, cc = ol->o[oi].c0 + ol->o[oi].c1;
                                for (int j = 0; j < ol->n; j++) {
                                    if (j == oi || ol->o[j].area != 1) continue;
                                    int d = abs((ol->o[j].r0 + ol->o[j].r1) - cr) + abs((ol->o[j].c0 + ol->o[j].c1) - cc);
                                    if (d < best_d) { best_d = d; pred_c = ol->o[j].color; }
                                }
                            }
                            for (int t = 0; t < ol->o[oi].cell_len; t++) te_p[i].c[ol->cells[ol->o[oi].cell_off + t]] = pred_c;
                        }
                    }
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "%sobj_rel(p%d,r%d)", prefix, pmode, rmode);
                    task_record(T, te_p, base_cost + 14, nm);
                }
            }
        }
    }
}

/* --------------------- Object-Crop Selectors (Dim-Changing) --------------------- */
static int select_obj_crop(const Grid *in, Grid *out, uint8_t bg, int pmode, int sel, int masked) {
    ObjList ol;
    extract_objects(in, bg, pmode, &ol);
    if (ol.n == 0) return 0;
    int pick = -1;
    int best_v = -2000000000;
    int col_freq[10] = {0};
    for (int i = 0; i < ol.n; i++) col_freq[ol.o[i].color]++;
    for (int i = 0; i < ol.n; i++) {
        const Obj *o = &ol.o[i];
        int v = 0, elig = 1;
        switch (sel) {
            case 0: v = o->area; break;
            case 1: v = -o->area; break;
            case 2: v = o->barea; break;
            case 3: v = -o->barea; break;
            case 4: v = o->n_colors * 1000 + o->area; break;
            case 5: v = -o->n_colors * 1000 + o->area; break;
            case 6: v = o->n_holes * 1000 + o->area; break;
            case 7: elig = (col_freq[o->color] == 1); v = o->area; break;
            case 8: elig = (o->shape_freq == 1); v = o->area; break;
            case 9: elig = (o->shape_freq_d4 == 1); v = o->area; break;
            case 10: v = o->shape_freq * 1000 + o->area; break;
            case 11: elig = !o->touches_border; v = o->area; break;
            case 12: v = -o->r0 * 100 - o->c0; break;
            case 13: v = o->r1 * 100 + o->c1; break;
            case 14: v = -o->c0 * 100 - o->r0; break;
            case 15: v = o->c1 * 100 + o->r1; break;
            case 16: elig = (o->is_hollow_frame && o->bh >= 3 && o->bw >= 3); v = o->barea; break;
            case 17: v = o->n_contains * 1000 + o->barea; break;
            case 18: v = (o->sym_h + o->sym_v) * 1000 + o->area; break;
            case 19: v = -(o->sym_h + o->sym_v) * 1000 + o->area; break;
            case 20: v = o->perimeter; break;
            default: elig = (o->area > 1); v = -o->area; break;
        }
        if (elig && v > best_v) { best_v = v; pick = i; }
    }
    if (pick < 0) return 0;
    const Obj *o = &ol.o[pick];
    if (sel == 16) return op_crop_bbox(in, out, o->r0 + 1, o->c0 + 1, o->r1 - 1, o->c1 - 1);
    if (!masked) return op_crop_bbox(in, out, o->r0, o->c0, o->r1, o->c1);
    g_fill(out, o->bh, o->bw, bg);
    for (int t = 0; t < o->cell_len; t++) {
        int idx = ol.cells[o->cell_off + t];
        int r = idx / in->w, c = idx % in->w;
        g_set(out, r - o->r0, c - o->c0, in->c[idx]);
    }
    return 1;
}

/* --------------------- Panel Algebra (Divider & Equal Splits) --------------------- */
static int split_panels(const Grid *g, Grid panels[16], int *np_out, int smode) {
    /* smode 0: divider lattice; 1..8: equal splits (2x1,1x2,3x1,1x3,2x2,2x3,3x2,3x3) w/ sep 0 or 1 */
    if (smode == 0) {
        int nr, nc, r0s[MAX_DIM], r1s[MAX_DIM], c0s[MAX_DIM], c1s[MAX_DIM];
        uint8_t sc;
        if (!extract_lattice_cells(g, &nr, &nc, r0s, r1s, c0s, c1s, &sc)) return 0;
        if (nr * nc < 2 || nr * nc > 16) return 0;
        int ph = r1s[0] - r0s[0] + 1, pw = c1s[0] - c0s[0] + 1;
        int np = 0;
        for (int r = 0; r < nr; r++)
            for (int c = 0; c < nc; c++) {
                if (r1s[r] - r0s[r] + 1 != ph || c1s[c] - c0s[c] + 1 != pw) return 0;
                op_crop_bbox(g, &panels[np++], r0s[r], c0s[c], r1s[r], c1s[c]);
            }
        *np_out = np;
        return 1;
    }
    static const int s_nr[8] = {2, 1, 3, 1, 2, 2, 3, 3};
    static const int s_nc[8] = {1, 2, 1, 3, 2, 3, 2, 3};
    int idx = (smode - 1) & 7;
    int sep = (smode - 1) >= 8 ? 1 : 0;
    int nr = s_nr[idx], nc = s_nc[idx];
    int rem_h = g->h - sep * (nr - 1), rem_w = g->w - sep * (nc - 1);
    if (rem_h <= 0 || rem_w <= 0 || (rem_h % nr) != 0 || (rem_w % nc) != 0) return 0;
    int ph = rem_h / nr, pw = rem_w / nc;
    int np = 0;
    for (int r = 0; r < nr; r++)
        for (int c = 0; c < nc; c++)
            op_crop_bbox(g, &panels[np++], r * (ph + sep), c * (pw + sep), r * (ph + sep) + ph - 1, c * (pw + sep) + pw - 1);
    *np_out = np;
    return 1;
}

static int combine_panels(const Grid panels[16], int np, uint8_t bg, int p_op, Grid *out) {
    if (np < 2) return 0;
    int h = panels[0].h, w = panels[0].w, n = h * w;
    out->h = h; out->w = w;
    if (p_op == 0) { /* AND -> 1/bg */
        for (int k = 0; k < n; k++) {
            int all = 1; uint8_t fc = 1;
            for (int p = 0; p < np; p++) { if (panels[p].c[k] == bg) { all = 0; break; } fc = panels[p].c[k]; }
            out->c[k] = all ? fc : bg;
        }
        return 1;
    }
    if (p_op == 1) { /* OR -> binary 1/0 */
        for (int k = 0; k < n; k++) {
            int any = 0;
            for (int p = 0; p < np; p++) if (panels[p].c[k] != bg) { any = 1; break; }
            out->c[k] = any ? 1 : 0;
        }
        return 1;
    }
    if (p_op == 2) { /* XOR (odd count nonbg) */
        for (int k = 0; k < n; k++) {
            int cnt = 0; uint8_t last = 1;
            for (int p = 0; p < np; p++) if (panels[p].c[k] != bg) { cnt++; last = panels[p].c[k]; }
            out->c[k] = (cnt & 1) ? last : bg;
        }
        return 1;
    }
    if (p_op == 3) { /* NOR (all bg -> 1 else 0) */
        for (int k = 0; k < n; k++) {
            int any = 0;
            for (int p = 0; p < np; p++) if (panels[p].c[k] != bg) { any = 1; break; }
            out->c[k] = any ? 0 : 1;
        }
        return 1;
    }
    if (p_op == 4) { /* OVERLAY_FWD (later non-bg wins) */
        for (int k = 0; k < n; k++) {
            uint8_t v = bg;
            for (int p = 0; p < np; p++) if (panels[p].c[k] != bg) v = panels[p].c[k];
            out->c[k] = v;
        }
        return 1;
    }
    if (p_op == 5) { /* OVERLAY_REV (earlier non-bg wins) */
        for (int k = 0; k < n; k++) {
            uint8_t v = bg;
            for (int p = np - 1; p >= 0; p--) if (panels[p].c[k] != bg) v = panels[p].c[k];
            out->c[k] = v;
        }
        return 1;
    }
    if (p_op == 6) { /* MAJORITY cell */
        for (int k = 0; k < n; k++) {
            int cnt[10] = {0};
            for (int p = 0; p < np; p++) cnt[panels[p].c[k]]++;
            int b = 0; for (int c = 1; c < 10; c++) if (cnt[c] > cnt[b]) b = c;
            out->c[k] = (uint8_t)b;
        }
        return 1;
    }
    if (p_op == 7) { /* ODD_ONE_OUT cell (appears exactly once across panels) */
        for (int k = 0; k < n; k++) {
            int cnt[10] = {0};
            for (int p = 0; p < np; p++) cnt[panels[p].c[k]]++;
            int b = bg;
            for (int c = 0; c < 10; c++) if (cnt[c] == 1) { b = c; break; }
            out->c[k] = (uint8_t)b;
        }
        return 1;
    }
    if (p_op == 8) { /* UNIQUE_PANEL */
        for (int p = 0; p < np; p++) {
            int eq = 0;
            for (int q = 0; q < np; q++) if (g_eq(&panels[p], &panels[q])) eq++;
            if (eq == 1) { *out = panels[p]; return 1; }
        }
        return 0;
    }
    if (p_op == 9) { /* COMMON_PANEL */
        int best = 0, bc = 0;
        for (int p = 0; p < np; p++) {
            int eq = 0;
            for (int q = 0; q < np; q++) if (g_eq(&panels[p], &panels[q])) eq++;
            if (eq > bc) { bc = eq; best = p; }
        }
        *out = panels[best];
        return 1;
    }
    if (p_op == 10 || p_op == 11) { /* DIFF_01 / DIFF_10 (for 2 panels) */
        if (np != 2) return 0;
        int a = (p_op == 10) ? 0 : 1, b = 1 - a;
        for (int k = 0; k < n; k++) out->c[k] = (panels[a].c[k] != bg && panels[b].c[k] == bg) ? panels[a].c[k] : bg;
        return 1;
    }
    if (p_op == 12) { /* SAME_COLOR_KEEP */
        for (int k = 0; k < n; k++) {
            uint8_t v = panels[0].c[k]; int same = 1;
            for (int p = 1; p < np; p++) if (panels[p].c[k] != v) { same = 0; break; }
            out->c[k] = same ? v : bg;
        }
        return 1;
    }
    if (p_op == 13 || p_op == 14) { /* SELECT max/min nonbg count panel */
        int pick = 0, bv = (p_op == 13) ? -1 : 999999;
        for (int p = 0; p < np; p++) {
            int c = 0; for (int k = 0; k < n; k++) if (panels[p].c[k] != bg) c++;
            if ((p_op == 13 && c > bv) || (p_op == 14 && c < bv)) { bv = c; pick = p; }
        }
        *out = panels[pick];
        return 1;
    }
    if (p_op == 15) { /* NAND / binary XOR exact 1/0 */
        for (int k = 0; k < n; k++) {
            int cnt = 0;
            for (int p = 0; p < np; p++) if (panels[p].c[k] != bg) cnt++;
            out->c[k] = (cnt == 1) ? 1 : 0;
        }
        return 1;
    }
    if (p_op == 16) { /* AND binary 1/0 */
        for (int k = 0; k < n; k++) {
            int all = 1;
            for (int p = 0; p < np; p++) if (panels[p].c[k] == bg) { all = 0; break; }
            out->c[k] = all ? 1 : 0;
        }
        return 1;
    }
    return 0;
}

/* --------------------- Fast Local Stencil & Conditional Flood CA --------------------- */
static void try_compact_ca(Task *T, const GridSet *src, int base_cost, const char *prefix) {
    for (int i = 0; i < T->n_tr; i++)
        if (src->tr[i].h != T->tr_out[i].h || src->tr[i].w != T->tr_out[i].w) return;
    static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
    static const int dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};

    /* 1) Binary von Neumann (32 states) & binary diagonal (32 states) */
    for (int diag = 0; diag < 2; diag++) {
        int s = diag ? 4 : 0;
        int tab[32];
        for (int k = 0; k < 32; k++) tab[k] = -1; /* 0..9 const, 10=keep */
        int clash = 0, used = 0;
        for (int i = 0; i < T->n_tr && !clash; i++) {
            const Grid *in = &src->tr[i], *out = &T->tr_out[i];
            uint8_t bg = g_bg(in, 0);
            for (int r = 0; r < in->h && !clash; r++) {
                for (int c = 0; c < in->w; c++) {
                    uint8_t v = g_at(in, r, c), tv = g_at(out, r, c);
                    int key = (v != bg) ? 16 : 0;
                    for (int d = 0; d < 4; d++) {
                        int nr = r + dr8[s + d], nc = c + dc8[s + d];
                        if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w && g_at(in, nr, nc) != bg)
                            key |= (1 << d);
                    }
                    int act = (tv == v) ? 10 : (int)tv;
                    if (tab[key] == -1) { tab[key] = act; if (act != 10) used++; }
                    else if (tab[key] != act) { clash = 1; break; }
                }
            }
        }
        if (!clash && used > 0 && used <= 12) {
            int unseen = 0;
            Grid te_p[MAX_TEST];
            for (int i = 0; i < T->n_te; i++) {
                const Grid *in = &src->te[i]; te_p[i] = *in;
                uint8_t bg = g_bg(in, 0);
                for (int r = 0; r < in->h; r++) {
                    for (int c = 0; c < in->w; c++) {
                        int key = (g_at(in, r, c) != bg) ? 16 : 0;
                        for (int d = 0; d < 4; d++) {
                            int nr = r + dr8[s + d], nc = c + dc8[s + d];
                            if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w && g_at(in, nr, nc) != bg)
                                key |= (1 << d);
                        }
                        if (tab[key] == -1) unseen++;
                        else if (tab[key] < 10) g_set(&te_p[i], r, c, (uint8_t)tab[key]);
                    }
                }
            }
            if (unseen == 0) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "%sca_bin(d%d,u%d)", prefix, diag, used);
                task_record(T, te_p, base_cost + 18 + used * 2, nm);
            }
        }
    }

    /* 2) Moore neighbor-count CA: (center!=bg, c4, c8) -> 90 states */
    {
        int tab[90];
        for (int k = 0; k < 90; k++) tab[k] = -1;
        int clash = 0, used = 0;
        for (int i = 0; i < T->n_tr && !clash; i++) {
            const Grid *in = &src->tr[i], *out = &T->tr_out[i];
            uint8_t bg = g_bg(in, 0);
            for (int r = 0; r < in->h && !clash; r++) {
                for (int c = 0; c < in->w; c++) {
                    uint8_t v = g_at(in, r, c), tv = g_at(out, r, c);
                    int c4 = 0, c8 = 0;
                    for (int d = 0; d < 8; d++) {
                        int nr = r + dr8[d], nc = c + dc8[d];
                        if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w && g_at(in, nr, nc) != bg) {
                            c8++; if (d < 4) c4++;
                        }
                    }
                    int key = ((v != bg) ? 45 : 0) + c4 * 9 + c8;
                    int act = (tv == v) ? 10 : (int)tv;
                    if (tab[key] == -1) { tab[key] = act; if (act != 10) used++; }
                    else if (tab[key] != act) { clash = 1; break; }
                }
            }
        }
        if (!clash && used > 0 && used <= 10) {
            int unseen = 0;
            Grid te_p[MAX_TEST];
            for (int i = 0; i < T->n_te; i++) {
                const Grid *in = &src->te[i]; te_p[i] = *in;
                uint8_t bg = g_bg(in, 0);
                for (int r = 0; r < in->h; r++) {
                    for (int c = 0; c < in->w; c++) {
                        int c4 = 0, c8 = 0;
                        for (int d = 0; d < 8; d++) {
                            int nr = r + dr8[d], nc = c + dc8[d];
                            if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w && g_at(in, nr, nc) != bg) {
                                c8++; if (d < 4) c4++;
                            }
                        }
                        int key = ((g_at(in, r, c) != bg) ? 45 : 0) + c4 * 9 + c8;
                        if (tab[key] == -1) unseen++;
                        else if (tab[key] < 10) g_set(&te_p[i], r, c, (uint8_t)tab[key]);
                    }
                }
            }
            if (unseen == 0) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "%sca_cnt(u%d)", prefix, used);
                task_record(T, te_p, base_cost + 17 + used * 2, nm);
            }
        }
    }

    /* 3) Conditional 1-step & monotone fixpoint flood: if cell==a and nbr_d==trigger -> b */
    int changed_from[10] = {0}, changed_to[10] = {0};
    for (int i = 0; i < T->n_tr; i++) {
        int n = src->tr[i].h * src->tr[i].w;
        for (int k = 0; k < n; k++)
            if (src->tr[i].c[k] != T->tr_out[i].c[k]) {
                changed_from[src->tr[i].c[k]] = 1;
                changed_to[T->tr_out[i].c[k]] = 1;
            }
    }
    int nf = 0, nt = 0, fa = -1, tb = -1;
    for (int c = 0; c < 10; c++) {
        if (changed_from[c]) { nf++; fa = c; }
        if (changed_to[c]) { nt++; tb = c; }
    }
    if (nf == 1 && nt == 1 && fa >= 0 && tb >= 0) {
        for (int conn8 = 0; conn8 < 2; conn8++) {
            int nd = conn8 ? 8 : 4;
            for (int trig = 0; trig < 10; trig++) {
                if (trig == fa) continue;
                for (int fixp = 0; fixp < 2; fixp++) {
                    int ok = 1;
                    for (int i = 0; i < T->n_tr && ok; i++) {
                        Grid cur = src->tr[i], nxt;
                        int steps = fixp ? 40 : 1;
                        for (int st = 0; st < steps; st++) {
                            nxt = cur; int ch = 0;
                            for (int r = 0; r < cur.h; r++)
                                for (int c = 0; c < cur.w; c++) {
                                    if (g_at(&cur, r, c) != fa) continue;
                                    for (int d = 0; d < nd; d++) {
                                        int nr = r + dr8[d], nc = c + dc8[d];
                                        if (nr >= 0 && nr < cur.h && nc >= 0 && nc < cur.w &&
                                            (g_at(&cur, nr, nc) == trig || (fixp && g_at(&cur, nr, nc) == tb && st > 0))) {
                                            g_set(&nxt, r, c, (uint8_t)tb); ch = 1; break;
                                        }
                                    }
                                }
                            cur = nxt;
                            if (!ch) break;
                        }
                        if (!g_eq(&cur, &T->tr_out[i])) ok = 0;
                    }
                    if (ok) {
                        Grid te_p[MAX_TEST];
                        for (int i = 0; i < T->n_te; i++) {
                            Grid cur = src->te[i], nxt;
                            int steps = fixp ? 40 : 1;
                            for (int st = 0; st < steps; st++) {
                                nxt = cur; int ch = 0;
                                for (int r = 0; r < cur.h; r++)
                                    for (int c = 0; c < cur.w; c++) {
                                        if (g_at(&cur, r, c) != fa) continue;
                                        for (int d = 0; d < nd; d++) {
                                            int nr = r + dr8[d], nc = c + dc8[d];
                                            if (nr >= 0 && nr < cur.h && nc >= 0 && nc < cur.w &&
                                                (g_at(&cur, nr, nc) == trig || (fixp && g_at(&cur, nr, nc) == tb && st > 0))) {
                                                g_set(&nxt, r, c, (uint8_t)tb); ch = 1; break;
                                            }
                                        }
                                    }
                                cur = nxt;
                                if (!ch) break;
                            }
                            te_p[i] = cur;
                        }
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "%sflood(%d->%d,t%d,c%d,fp%d)", prefix, fa, tb, trig, conn8 ? 8 : 4, fixp);
                        task_record(T, te_p, base_cost + 11 + fixp * 2, nm);
                    }
                }
            }
        }
    }

    /* 4) Between-rays check: fill bg if non-bg lies on opposite sides (H, V, H|V, H&V) */
    if (nf == 1 && nt == 1 && tb >= 0) {
        for (int bmode = 0; bmode < 4; bmode++) {
            int ok = 1;
            for (int i = 0; i < T->n_tr && ok; i++) {
                const Grid *in = &src->tr[i];
                Grid cur = *in;
                uint8_t bg = g_bg(in, 0);
                if (fa != bg) { ok = 0; break; }
                for (int r = 0; r < in->h; r++)
                    for (int c = 0; c < in->w; c++) {
                        if (g_at(in, r, c) != bg) continue;
                        int l=0, rt=0, u=0, dn=0;
                        for (int cc = c - 1; cc >= 0; cc--) if (g_at(in, r, cc) != bg) { l = 1; break; }
                        for (int cc = c + 1; cc < in->w; cc++) if (g_at(in, r, cc) != bg) { rt = 1; break; }
                        for (int rr = r - 1; rr >= 0; rr--) if (g_at(in, rr, c) != bg) { u = 1; break; }
                        for (int rr = r + 1; rr < in->h; rr++) if (g_at(in, rr, c) != bg) { dn = 1; break; }
                        int hit = (bmode == 0) ? (l && rt) : (bmode == 1) ? (u && dn) : (bmode == 2) ? ((l && rt) || (u && dn)) : (l && rt && u && dn);
                        if (hit) g_set(&cur, r, c, (uint8_t)tb);
                    }
                if (!g_eq(&cur, &T->tr_out[i])) ok = 0;
            }
            if (ok) {
                Grid te_p[MAX_TEST];
                for (int i = 0; i < T->n_te; i++) {
                    const Grid *in = &src->te[i]; te_p[i] = *in;
                    uint8_t bg = g_bg(in, 0);
                    for (int r = 0; r < in->h; r++)
                        for (int c = 0; c < in->w; c++) {
                            if (g_at(in, r, c) != bg) continue;
                            int l=0, rt=0, u=0, dn=0;
                            for (int cc = c - 1; cc >= 0; cc--) if (g_at(in, r, cc) != bg) { l = 1; break; }
                            for (int cc = c + 1; cc < in->w; cc++) if (g_at(in, r, cc) != bg) { rt = 1; break; }
                            for (int rr = r - 1; rr >= 0; rr--) if (g_at(in, rr, c) != bg) { u = 1; break; }
                            for (int rr = r + 1; rr < in->h; rr++) if (g_at(in, rr, c) != bg) { dn = 1; break; }
                            int hit = (bmode == 0) ? (l && rt) : (bmode == 1) ? (u && dn) : (bmode == 2) ? ((l && rt) || (u && dn)) : (l && rt && u && dn);
                            if (hit) g_set(&te_p[i], r, c, (uint8_t)tb);
                        }
                }
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "%sbetween(m%d,c%d)", prefix, bmode, tb);
                task_record(T, te_p, base_cost + 12, nm);
            }
        }
    }
}

/* --------------------- Extra Universal Symbolic Families --------------------- */

/* A) Multi-color & mono object filtering + per-object in-place bbox/D4/outline/mirror */
static int obj_pred_match(const ObjList *ol, int i, int pid, int pval) {
    const Obj *o = &ol->o[i];
    int max_a = 0, min_a = 999999, max_nc = 0, min_nc = 99;
    if (pid >= 1 && pid <= 4) {
        for (int j = 0; j < ol->n; j++) {
            if (ol->o[j].area > max_a) max_a = ol->o[j].area;
            if (ol->o[j].area < min_a) min_a = ol->o[j].area;
            if (ol->o[j].n_colors > max_nc) max_nc = ol->o[j].n_colors;
            if (ol->o[j].n_colors < min_nc) min_nc = ol->o[j].n_colors;
        }
    }
    switch (pid) {
        case 0: return o->color == pval;
        case 1: return o->area == max_a;
        case 2: return o->area == min_a;
        case 3: return o->n_colors == max_nc;
        case 4: return o->n_colors == min_nc;
        case 5: return o->area == 1;
        case 6: return o->is_rect;
        case 7: return o->is_square;
        case 8: return o->n_holes > 0;
        case 9: return o->touches_border;
        case 10: return o->shape_freq == 1;
        case 11: return o->shape_freq_d4 == 1;
        case 12: return o->contained_by >= 0;
        case 13: return o->n_contains > 0;
        case 14: return o->n_adj4 > 0;
        case 15: return o->n_adj8 > 0;
        case 16: return o->is_hollow_frame;
        case 17: return (o->bh == 1 || o->bw == 1);
        case 18: return (o->sym_h && o->sym_v);
        case 19: return (o->sym_h || o->sym_v);
        case 20: return o->n_colors > 1;
        default: return o->area == pval;
    }
}

static void try_object_filter_and_inplace(Task *T, const GridSet *base) {
    if (!T->all_same_dim) return;
    int out_cols[10] = {0};
    for (int i = 0; i < T->n_tr; i++)
        for (int k = 0; k < T->tr_out[i].h * T->tr_out[i].w; k++) out_cols[T->tr_out[i].c[k]] = 1;

    for (int pmode = 0; pmode < 4; pmode++) {
        ObjList tr_ol[MAX_PAIRS], te_ol[MAX_TEST];
        int ok_e = 1;
        for (int i = 0; i < T->n_tr; i++) {
            extract_objects(&base->tr[i], g_bg(&base->tr[i], 0), pmode, &tr_ol[i]);
            if (tr_ol[i].n == 0) { ok_e = 0; break; }
        }
        if (!ok_e) continue;
        for (int i = 0; i < T->n_te; i++)
            extract_objects(&base->te[i], g_bg(&base->te[i], 0), pmode, &te_ol[i]);

        /* 1) Keep-only / delete objects matching unary predicate (handles multi-color objects!) */
        for (int pid = 0; pid <= 20; pid++) {
            int pv_hi = (pid == 0) ? 9 : 0;
            for (int pv = 0; pv <= pv_hi; pv++) {
                for (int inv = 0; inv < 2; inv++) {
                    int ok = 1, changed = 0;
                    for (int i = 0; i < T->n_tr && ok; i++) {
                        Grid g; g_fill(&g, base->tr[i].h, base->tr[i].w, tr_ol[i].bg);
                        for (int oi = 0; oi < tr_ol[i].n; oi++) {
                            int m = obj_pred_match(&tr_ol[i], oi, pid, pv) ^ inv;
                            if (!m) { changed = 1; continue; }
                            Obj *ob = &tr_ol[i].o[oi];
                            for (int t = 0; t < ob->cell_len; t++) {
                                int idx = tr_ol[i].cells[ob->cell_off + t];
                                g.c[idx] = base->tr[i].c[idx];
                            }
                        }
                        if (!g_eq(&g, &T->tr_out[i])) ok = 0;
                    }
                    if (ok && changed) {
                        Grid te_p[MAX_TEST];
                        for (int i = 0; i < T->n_te; i++) {
                            g_fill(&te_p[i], base->te[i].h, base->te[i].w, te_ol[i].bg);
                            for (int oi = 0; oi < te_ol[i].n; oi++) {
                                if (!(obj_pred_match(&te_ol[i], oi, pid, pv) ^ inv)) continue;
                                Obj *ob = &te_ol[i].o[oi];
                                for (int t = 0; t < ob->cell_len; t++) {
                                    int idx = te_ol[i].cells[ob->cell_off + t];
                                    te_p[i].c[idx] = base->te[i].c[idx];
                                }
                            }
                        }
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "obj_filt(p%d,pr%d,v%d,i%d)", pmode, pid, pv, inv);
                        task_record(T, te_p, 11 + (pid == 0), nm);
                    }
                }
            }
        }

        /* 2) Per-object hollow frame interior fill & bbox fill */
        for (int col = -1; col < 10; col++) {
            if (col >= 0 && !out_cols[col]) continue;
            for (int fmode = 0; fmode < 3; fmode++) {
                /* 0=fill bbox bg-only, 1=fill hollow frame interior, 2=draw bbox border */
                int ok = 1, changed = 0;
                for (int i = 0; i < T->n_tr && ok; i++) {
                    Grid g = base->tr[i];
                    uint8_t bg = tr_ol[i].bg;
                    for (int oi = 0; oi < tr_ol[i].n; oi++) {
                        Obj *ob = &tr_ol[i].o[oi];
                        if (ob->area <= 1) continue;
                        uint8_t fc = (col < 0) ? ob->color : (uint8_t)col;
                        if (fmode == 0) {
                            for (int r = ob->r0; r <= ob->r1; r++)
                                for (int c = ob->c0; c <= ob->c1; c++)
                                    if (g_at(&g, r, c) == bg) { g_set(&g, r, c, fc); changed = 1; }
                        } else if (fmode == 1) {
                            if (!ob->is_hollow_frame) continue;
                            for (int r = ob->r0 + 1; r < ob->r1; r++)
                                for (int c = ob->c0 + 1; c < ob->c1; c++)
                                    if (g_at(&g, r, c) == bg) { g_set(&g, r, c, fc); changed = 1; }
                        } else {
                            if (ob->bh < 2 || ob->bw < 2) continue;
                            for (int r = ob->r0; r <= ob->r1; r++) {
                                if (g_at(&g, r, ob->c0) == bg) { g_set(&g, r, ob->c0, fc); changed = 1; }
                                if (g_at(&g, r, ob->c1) == bg) { g_set(&g, r, ob->c1, fc); changed = 1; }
                            }
                            for (int c = ob->c0; c <= ob->c1; c++) {
                                if (g_at(&g, ob->r0, c) == bg) { g_set(&g, ob->r0, c, fc); changed = 1; }
                                if (g_at(&g, ob->r1, c) == bg) { g_set(&g, ob->r1, c, fc); changed = 1; }
                            }
                        }
                    }
                    if (!g_eq(&g, &T->tr_out[i])) ok = 0;
                }
                if (ok && changed) {
                    Grid te_p[MAX_TEST];
                    for (int i = 0; i < T->n_te; i++) {
                        te_p[i] = base->te[i];
                        uint8_t bg = te_ol[i].bg;
                        for (int oi = 0; oi < te_ol[i].n; oi++) {
                            Obj *ob = &te_ol[i].o[oi];
                            if (ob->area <= 1) continue;
                            uint8_t fc = (col < 0) ? ob->color : (uint8_t)col;
                            if (fmode == 0) {
                                for (int r = ob->r0; r <= ob->r1; r++)
                                    for (int c = ob->c0; c <= ob->c1; c++)
                                        if (g_at(&te_p[i], r, c) == bg) g_set(&te_p[i], r, c, fc);
                            } else if (fmode == 1) {
                                if (!ob->is_hollow_frame) continue;
                                for (int r = ob->r0 + 1; r < ob->r1; r++)
                                    for (int c = ob->c0 + 1; c < ob->c1; c++)
                                        if (g_at(&te_p[i], r, c) == bg) g_set(&te_p[i], r, c, fc);
                            } else {
                                if (ob->bh < 2 || ob->bw < 2) continue;
                                for (int r = ob->r0; r <= ob->r1; r++) {
                                    if (g_at(&te_p[i], r, ob->c0) == bg) g_set(&te_p[i], r, ob->c0, fc);
                                    if (g_at(&te_p[i], r, ob->c1) == bg) g_set(&te_p[i], r, ob->c1, fc);
                                }
                                for (int c = ob->c0; c <= ob->c1; c++) {
                                    if (g_at(&te_p[i], ob->r0, c) == bg) g_set(&te_p[i], ob->r0, c, fc);
                                    if (g_at(&te_p[i], ob->r1, c) == bg) g_set(&te_p[i], ob->r1, c, fc);
                                }
                            }
                        }
                    }
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "obj_box(p%d,m%d,c%d)", pmode, fmode, col);
                    task_record(T, te_p, 10, nm);
                }
            }
        }

        /* 3) Per-object D4 in-place transform inside its bbox (flipH/flipV/rot180 always, all 8 if square) */
        for (int di = 1; di < 8; di++) {
            int ok = 1, changed = 0;
            for (int i = 0; i < T->n_tr && ok; i++) {
                Grid g; g_fill(&g, base->tr[i].h, base->tr[i].w, tr_ol[i].bg);
                for (int oi = 0; oi < tr_ol[i].n; oi++) {
                    Obj *ob = &tr_ol[i].o[oi];
                    Grid patch, tp;
                    g_fill(&patch, ob->bh, ob->bw, tr_ol[i].bg);
                    for (int t = 0; t < ob->cell_len; t++) {
                        int idx = tr_ol[i].cells[ob->cell_off + t];
                        g_set(&patch, idx / base->tr[i].w - ob->r0, idx % base->tr[i].w - ob->c0, base->tr[i].c[idx]);
                    }
                    int use_d = (ob->bh == ob->bw || di == 2 || di == 4 || di == 5) ? di : 0;
                    g_d4(&patch, &tp, use_d);
                    if (!g_eq(&patch, &tp)) changed = 1;
                    for (int r = 0; r < tp.h; r++)
                        for (int c = 0; c < tp.w; c++) {
                            uint8_t v = g_at(&tp, r, c);
                            if (v != tr_ol[i].bg) g_set(&g, ob->r0 + r, ob->c0 + c, v);
                        }
                }
                if (!g_eq(&g, &T->tr_out[i])) ok = 0;
            }
            if (ok && changed) {
                Grid te_p[MAX_TEST];
                for (int i = 0; i < T->n_te; i++) {
                    g_fill(&te_p[i], base->te[i].h, base->te[i].w, te_ol[i].bg);
                    for (int oi = 0; oi < te_ol[i].n; oi++) {
                        Obj *ob = &te_ol[i].o[oi];
                        Grid patch, tp;
                        g_fill(&patch, ob->bh, ob->bw, te_ol[i].bg);
                        for (int t = 0; t < ob->cell_len; t++) {
                            int idx = te_ol[i].cells[ob->cell_off + t];
                            g_set(&patch, idx / base->te[i].w - ob->r0, idx % base->te[i].w - ob->c0, base->te[i].c[idx]);
                        }
                        int use_d = (ob->bh == ob->bw || di == 2 || di == 4 || di == 5) ? di : 0;
                        g_d4(&patch, &tp, use_d);
                        for (int r = 0; r < tp.h; r++)
                            for (int c = 0; c < tp.w; c++) {
                                uint8_t v = g_at(&tp, r, c);
                                if (v != te_ol[i].bg) g_set(&te_p[i], ob->r0 + r, ob->c0 + c, v);
                            }
                    }
                }
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "obj_d4(p%d,d%d)", pmode, di);
                task_record(T, te_p, 11, nm);
            }
        }
    }
}

/* B) Prototype D4 Shape Analogy & Anchor-Color Sprite Stamping */
static void try_template_analogy_and_stamp(Task *T, const GridSet *base) {
    if (!T->all_same_dim) return;
    /* 1) Within-grid multi-color prototype transfers internal colors onto monochrome matching D4 shapes */
    for (int conn8 = 0; conn8 < 2; conn8++) {
        int pmode = conn8 ? 3 : 2;
        for (int erase_proto = 0; erase_proto < 2; erase_proto++) {
            int ok = 1, any_xfer = 0;
            Grid te_p[MAX_TEST];
            for (int phase = 0; phase < 2 && ok; phase++) {
                int cnt = (phase == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt && ok; i++) {
                    const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                    uint8_t bg = g_bg(in, 0);
                    ObjList ol;
                    extract_objects(in, bg, pmode, &ol);
                    if (ol.n < 2) { ok = 0; break; }
                    Grid g = *in;
                    int xfer = 0;
                    for (int oi = 0; oi < ol.n; oi++) {
                        Obj *ob = &ol.o[oi];
                        if (ob->n_colors != 1 || ob->area < 2) continue;
                        /* Build binary mask of target ob */
                        Grid tmask; g_fill(&tmask, ob->bh, ob->bw, 0);
                        for (int t = 0; t < ob->cell_len; t++) {
                            int idx = ol.cells[ob->cell_off + t];
                            g_set(&tmask, idx / in->w - ob->r0, idx % in->w - ob->c0, 1);
                        }
                        /* Search multi-color (or unique-color) prototype with matching D4 binary mask */
                        int matched = 0;
                        for (int pi = 0; pi < ol.n && !matched; pi++) {
                            Obj *pr = &ol.o[pi];
                            if (pi == oi || pr->area != ob->area || pr->h_d4 != ob->h_d4 || pr->n_colors < 2) continue;
                            Grid ppatch, pmask, dp, dm;
                            g_fill(&ppatch, pr->bh, pr->bw, bg);
                            g_fill(&pmask, pr->bh, pr->bw, 0);
                            for (int t = 0; t < pr->cell_len; t++) {
                                int idx = ol.cells[pr->cell_off + t];
                                int rr = idx / in->w - pr->r0, cc = idx % in->w - pr->c0;
                                g_set(&ppatch, rr, cc, in->c[idx]);
                                g_set(&pmask, rr, cc, 1);
                            }
                            for (int di = 0; di < 8; di++) {
                                g_d4(&pmask, &dm, di);
                                if (g_eq(&dm, &tmask)) {
                                    g_d4(&ppatch, &dp, di);
                                    for (int r = 0; r < dp.h; r++)
                                        for (int c = 0; c < dp.w; c++)
                                            if (g_at(&dm, r, c)) g_set(&g, ob->r0 + r, ob->c0 + c, g_at(&dp, r, c));
                                    if (erase_proto) {
                                        for (int t = 0; t < pr->cell_len; t++) g.c[ol.cells[pr->cell_off + t]] = bg;
                                    }
                                    matched = 1; xfer = 1; break;
                                }
                            }
                        }
                    }
                    if (phase == 0) { if (!xfer || !g_eq(&g, &T->tr_out[i])) ok = 0; else any_xfer = 1; }
                    else te_p[i] = g;
                }
            }
            if (ok && any_xfer) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "shape_analogy(c%d,e%d)", conn8 ? 8 : 4, erase_proto);
                task_record(T, te_p, 11, nm);
            }
        }
    }

    /* 2) Single multi-color or largest sprite stamped onto singleton marker pixels of anchor/recolor */
    for (int pmode = 2; pmode <= 3; pmode++) {
        for (int erase_src = 0; erase_src < 2; erase_src++) {
            for (int recolor_stamp = 0; recolor_stamp < 2; recolor_stamp++) {
                for (int amode = 0; amode < 3; amode++) {
                    /* 0=anchor is unique shared color inside sprite; 1=center of sprite bbox; 2=top-left */
                    int ok = 1, any_st = 0;
                    Grid te_p[MAX_TEST];
                    for (int phase = 0; phase < 2 && ok; phase++) {
                        int cnt = (phase == 0) ? T->n_tr : T->n_te;
                        for (int i = 0; i < cnt && ok; i++) {
                            const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                            uint8_t bg = g_bg(in, 0);
                            ObjList ol;
                            extract_objects(in, bg, pmode, &ol);
                            if (ol.n < 2) { ok = 0; break; }
                            /* Pick unique largest object (area >= 2, all others area == 1) */
                            int best = -1, n_big = 0;
                            for (int oi = 0; oi < ol.n; oi++)
                                if (ol.o[oi].area >= 2) { best = oi; n_big++; }
                            if (n_big != 1 || best < 0) { ok = 0; break; }
                            Obj *sp = &ol.o[best];
                            int ar = sp->bh / 2, ac = sp->bw / 2;
                            if (amode == 2) { ar = 0; ac = 0; }
                            Grid g = *in;
                            if (erase_src) {
                                for (int t = 0; t < sp->cell_len; t++) g.c[ol.cells[sp->cell_off + t]] = bg;
                            }
                            int stamped = 0;
                            for (int oi = 0; oi < ol.n; oi++) {
                                if (oi == best) continue;
                                int mr = ol.o[oi].r0, mc = ol.o[oi].c0;
                                uint8_t mcol = ol.o[oi].color;
                                int use_ar = ar, use_ac = ac;
                                if (amode == 0) {
                                    int fcnt = 0;
                                    for (int t = 0; t < sp->cell_len; t++) {
                                        int idx = ol.cells[sp->cell_off + t];
                                        if (in->c[idx] == mcol) {
                                            use_ar = idx / in->w - sp->r0;
                                            use_ac = idx % in->w - sp->c0;
                                            fcnt++;
                                        }
                                    }
                                    if (fcnt != 1) continue;
                                }
                                for (int t = 0; t < sp->cell_len; t++) {
                                    int idx = ol.cells[sp->cell_off + t];
                                    int rr = mr + (idx / in->w - sp->r0) - use_ar;
                                    int cc = mc + (idx % in->w - sp->c0) - use_ac;
                                    if (rr >= 0 && rr < in->h && cc >= 0 && cc < in->w) {
                                        uint8_t vc = recolor_stamp ? mcol : in->c[idx];
                                        g_set(&g, rr, cc, vc);
                                    }
                                }
                                stamped = 1;
                            }
                            if (phase == 0) { if (!stamped || !g_eq(&g, &T->tr_out[i])) ok = 0; else any_st = 1; }
                            else te_p[i] = g;
                        }
                    }
                    if (ok && any_st) {
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "stamp(p%d,a%d,e%d,r%d)", pmode, amode, erase_src, recolor_stamp);
                        task_record(T, te_p, 11, nm);
                    }
                }
            }
        }
    }
}

/* C) Magnetism (slide objects toward anchor color/bar) + 2-color adjacent nose ray/slide */
static void try_magnet_and_marker_slide(Task *T, const GridSet *base) {
    if (!T->all_same_dim) return;
    static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
    static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1}, dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};

    /* 1) Rigid attract toward fixed anchor color `ac` along cardinal axis */
    int cols_in0[10] = {0};
    uint8_t bg0 = g_bg(&base->tr[0], 0);
    for (int k = 0; k < base->tr[0].h * base->tr[0].w; k++) cols_in0[base->tr[0].c[k]] = 1;
    for (int ac = 0; ac < 10; ac++) {
        if (!cols_in0[ac] || ac == bg0) continue;
        for (int trail = 0; trail < 2; trail++) {
            for (int pmode = 0; pmode <= 2; pmode += 2) {
                int ok = 1, moved_any = 0;
                Grid te_p[MAX_TEST];
                for (int phase = 0; phase < 2 && ok; phase++) {
                    int cnt = (phase == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt && ok; i++) {
                        const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                        uint8_t bg = g_bg(in, 0);
                        /* Compute anchor bbox */
                        int ar0 = in->h, ar1 = -1, ac0 = in->w, ac1 = -1;
                        for (int r = 0; r < in->h; r++)
                            for (int c = 0; c < in->w; c++)
                                if (g_at(in, r, c) == ac) {
                                    if (r < ar0) ar0 = r;
                                    if (r > ar1) ar1 = r;
                                    if (c < ac0) ac0 = c;
                                    if (c > ac1) ac1 = c;
                                }
                        if (ar1 < 0) { ok = 0; break; }
                        ObjList ol;
                        extract_objects(in, bg, pmode, &ol);
                        Grid g = *in;
                        for (int oi = 0; oi < ol.n; oi++) {
                            Obj *ob = &ol.o[oi];
                            if (ob->color == ac && ob->n_colors == 1) continue;
                            int has_ac = 0;
                            for (int t = 0; t < ob->cell_len; t++)
                                if (in->c[ol.cells[ob->cell_off + t]] == ac) { has_ac = 1; break; }
                            if (has_ac) continue;
                            int d = -1;
                            if (ob->r1 < ar0 && ob->c1 >= ac0 && ob->c0 <= ac1) d = 1;
                            else if (ob->r0 > ar1 && ob->c1 >= ac0 && ob->c0 <= ac1) d = 0;
                            else if (ob->c1 < ac0 && ob->r1 >= ar0 && ob->r0 <= ar1) d = 3;
                            else if (ob->c0 > ac1 && ob->r1 >= ar0 && ob->r0 <= ar1) d = 2;
                            if (d < 0) continue;
                            int shift = 0;
                            while (1) {
                                int ns = shift + 1, can = 1;
                                for (int t = 0; t < ob->cell_len; t++) {
                                    int idx = ol.cells[ob->cell_off + t];
                                    int nr = idx / in->w + dr4[d] * ns, nc = idx % in->w + dc4[d] * ns;
                                    if (nr < 0 || nr >= in->h || nc < 0 || nc >= in->w) { can = 0; break; }
                                    uint8_t cv = g_at(&g, nr, nc);
                                    if (cv != bg && ol.owner[nr * in->w + nc] != oi) { can = 0; break; }
                                }
                                if (!can) break;
                                shift = ns;
                            }
                            if (shift > 0) {
                                moved_any = 1;
                                if (!trail) {
                                    for (int t = 0; t < ob->cell_len; t++) g.c[ol.cells[ob->cell_off + t]] = bg;
                                    for (int t = 0; t < ob->cell_len; t++) {
                                        int idx = ol.cells[ob->cell_off + t];
                                        g_set(&g, idx / in->w + dr4[d] * shift, idx % in->w + dc4[d] * shift, in->c[idx]);
                                    }
                                } else {
                                    for (int s = 1; s <= shift; s++)
                                        for (int t = 0; t < ob->cell_len; t++) {
                                            int idx = ol.cells[ob->cell_off + t];
                                            g_set(&g, idx / in->w + dr4[d] * s, idx % in->w + dc4[d] * s, in->c[idx]);
                                        }
                                }
                            }
                        }
                        if (phase == 0) { if (!g_eq(&g, &T->tr_out[i])) ok = 0; }
                        else te_p[i] = g;
                    }
                }
                if (ok && moved_any) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "magnet(a%d,t%d,p%d)", ac, trail, pmode);
                    task_record(T, te_p, 11 + trail, nm);
                }
            }
        }
    }

    /* 2) Shoot ray from 2-px adjacent segment: tail color `tc` -> head color `hc` (8 dirs!) */
    for (int hc = 0; hc < 10; hc++) {
        if (!cols_in0[hc] || hc == bg0) continue;
        for (int paint_c = -1; paint_c <= 1; paint_c++) {
            /* -1=head color, 0=tail color, 1=stop_at_nonbg with head color */
            int ok = 1, drew_any = 0;
            Grid te_p[MAX_TEST];
            for (int phase = 0; phase < 2 && ok; phase++) {
                int cnt = (phase == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt && ok; i++) {
                    const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                    uint8_t bg = g_bg(in, 0);
                    Grid g = *in;
                    for (int r = 0; r < in->h; r++)
                        for (int c = 0; c < in->w; c++) {
                            if (g_at(in, r, c) != hc) continue;
                            for (int d = 0; d < 8; d++) {
                                int tr = r - dr8[d], tc = c - dc8[d];
                                if (tr < 0 || tr >= in->h || tc < 0 || tc >= in->w) continue;
                                uint8_t tv = g_at(in, tr, tc);
                                if (tv == bg || tv == hc) continue;
                                uint8_t pc = (paint_c == 0) ? tv : (uint8_t)hc;
                                int nr = r + dr8[d], nc = c + dc8[d];
                                while (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w) {
                                    if (paint_c == 1 && g_at(in, nr, nc) != bg) break;
                                    if (g_at(&g, nr, nc) == bg) { g_set(&g, nr, nc, pc); drew_any = 1; }
                                    nr += dr8[d]; nc += dc8[d];
                                }
                            }
                        }
                    if (phase == 0) { if (!g_eq(&g, &T->tr_out[i])) ok = 0; }
                    else te_p[i] = g;
                }
            }
            if (ok && drew_any) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "arrow_ray(h%d,m%d)", hc, paint_c);
                task_record(T, te_p, 11, nm);
            }
        }
    }
}

/* D) Row/Col sorting, frequency strip/histogram, and row/col projection intersections */
static void try_row_col_sort_hist_proj(Task *T, const GridSet *base) {
    /* 1) Same-dim: sort rows/cols by non-bg count (asc/desc) */
    if (T->all_same_dim) {
        for (int axis = 0; axis < 2; axis++) {
            for (int desc = 0; desc < 2; desc++) {
                int ok = 1, ch = 0;
                Grid te_p[MAX_TEST];
                for (int phase = 0; phase < 2 && ok; phase++) {
                    int cnt = (phase == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt && ok; i++) {
                        const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                        uint8_t bg = g_bg(in, 0);
                        int len = axis ? in->w : in->h;
                        int ord[MAX_DIM], key[MAX_DIM];
                        for (int k = 0; k < len; k++) {
                            ord[k] = k; key[k] = 0;
                            if (!axis) { for (int c = 0; c < in->w; c++) if (g_at(in, k, c) != bg) key[k]++; }
                            else { for (int r = 0; r < in->h; r++) if (g_at(in, r, k) != bg) key[k]++; }
                        }
                        for (int a = 0; a < len; a++)
                            for (int b = a + 1; b < len; b++) {
                                int swap = desc ? (key[ord[b]] > key[ord[a]]) : (key[ord[b]] < key[ord[a]]);
                                if (swap) { int t = ord[a]; ord[a] = ord[b]; ord[b] = t; }
                            }
                        Grid g; g.h = in->h; g.w = in->w;
                        for (int r = 0; r < in->h; r++)
                            for (int c = 0; c < in->w; c++)
                                g_set(&g, r, c, axis ? g_at(in, r, ord[c]) : g_at(in, ord[r], c));
                        if (phase == 0) { if (!g_eq(&g, in)) ch = 1; if (!g_eq(&g, &T->tr_out[i])) ok = 0; }
                        else te_p[i] = g;
                    }
                }
                if (ok && ch) {
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "sort_rc(a%d,d%d)", axis, desc);
                    task_record(T, te_p, 10, nm);
                }
            }
        }
        /* 2) Row/Col intersection: out[r,c] = color c if row r & col c both contain color c */
        for (int keep_in = 0; keep_in < 2; keep_in++) {
            int ok = 1, ch = 0;
            Grid te_p[MAX_TEST];
            for (int phase = 0; phase < 2 && ok; phase++) {
                int cnt = (phase == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt && ok; i++) {
                    const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                    uint8_t bg = g_bg(in, 0);
                    int rmask[MAX_DIM] = {0}, cmask[MAX_DIM] = {0};
                    for (int r = 0; r < in->h; r++)
                        for (int c = 0; c < in->w; c++) {
                            uint8_t v = g_at(in, r, c);
                            if (v != bg) { rmask[r] |= (1 << v); cmask[c] |= (1 << v); }
                        }
                    Grid g;
                    if (keep_in) g = *in; else g_fill(&g, in->h, in->w, bg);
                    for (int r = 0; r < in->h; r++)
                        for (int c = 0; c < in->w; c++) {
                            int inter = rmask[r] & cmask[c];
                            if (inter && (inter & (inter - 1)) == 0) {
                                int col = 0; while (((inter >> col) & 1) == 0) col++;
                                if (g_at(&g, r, c) == bg) g_set(&g, r, c, (uint8_t)col);
                            }
                        }
                    if (phase == 0) { if (!g_eq(&g, in)) ch = 1; if (!g_eq(&g, &T->tr_out[i])) ok = 0; }
                    else te_p[i] = g;
                }
            }
            if (ok && ch) {
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "rc_inter(k%d)", keep_in);
                task_record(T, te_p, 10, nm);
            }
        }
    }

    /* 3) Color frequency 1D strip & 2D histogram bar chart */
    for (int hmode = 0; hmode < 4; hmode++) {
        /* 0=1xK colors desc, 1=1xK colors asc, 2=bar chart K x max_cnt desc, 3=bar chart K x max_cnt asc */
        GridSet gs; gs.valid = 1;
        for (int phase = 0; phase < 2 && gs.valid; phase++) {
            int cnt = (phase == 0) ? T->n_tr : T->n_te;
            for (int i = 0; i < cnt; i++) {
                const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                Grid *out = (phase == 0) ? &gs.tr[i] : &gs.te[i];
                uint8_t bg = g_bg(in, 0);
                int cc[10] = {0}, cols[10], nc = 0, mx = 0;
                for (int k = 0; k < in->h * in->w; k++) cc[in->c[k]]++;
                for (int c = 0; c < 10; c++) if (c != bg && cc[c] > 0) { cols[nc++] = c; if (cc[c] > mx) mx = cc[c]; }
                if (nc == 0 || (hmode >= 2 && mx > MAX_DIM)) { gs.valid = 0; break; }
                int desc = (hmode == 0 || hmode == 2);
                for (int a = 0; a < nc; a++)
                    for (int b = a + 1; b < nc; b++) {
                        int sw = desc ? (cc[cols[b]] > cc[cols[a]]) : (cc[cols[b]] < cc[cols[a]]);
                        if (sw) { int t = cols[a]; cols[a] = cols[b]; cols[b] = t; }
                    }
                if (hmode < 2) {
                    out->h = 1; out->w = nc;
                    for (int k = 0; k < nc; k++) g_set(out, 0, k, (uint8_t)cols[k]);
                } else {
                    g_fill(out, nc, mx, bg);
                    for (int r = 0; r < nc; r++)
                        for (int c = 0; c < cc[cols[r]]; c++) g_set(out, r, c, (uint8_t)cols[r]);
                }
            }
        }
        if (gs.valid) {
            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "color_hist(%d)", hmode);
            check_and_record(T, &gs, 11, nm, 0, 1);
        }
    }
}

/* E) 2-Panel D4 fold overlay + Same-size in-place lattice cell fill & panel completion */
static void try_panel_fold_and_inplace(Task *T, const GridSet *base) {
    /* 1) 2-panel fold: apply d4 (1..7) to panel[1] then combine! */
    static const int s2[4] = {0, 1, 2, 9};
    static const int s2b[2] = {10, 0};
    for (int si = 0; si < 5; si++) {
        int sm = (si < 4) ? s2[si] : s2b[0];
        Grid tr_p[MAX_PAIRS][16], te_p[MAX_TEST][16];
        int tr_np[MAX_PAIRS], te_np[MAX_TEST], ok = 1;
        for (int i = 0; i < T->n_tr; i++) {
            if (!split_panels(&base->tr[i], tr_p[i], &tr_np[i], sm) || tr_np[i] != 2) { ok = 0; break; }
            int ph = tr_p[i][0].h, pw = tr_p[i][0].w;
            if (!((ph == T->tr_out[i].h && pw == T->tr_out[i].w) || (ph == T->tr_out[i].w && pw == T->tr_out[i].h))) { ok = 0; break; }
        }
        if (!ok) continue;
        for (int i = 0; i < T->n_te; i++)
            if (!split_panels(&base->te[i], te_p[i], &te_np[i], sm) || te_np[i] != 2) { ok = 0; break; }
        if (!ok) continue;
        for (int di = 1; di < 8; di++) {
            for (int pop = 0; pop <= 5; pop++) {
                GridSet gs; gs.valid = 1;
                for (int i = 0; i < T->n_tr; i++) {
                    Grid pair[16]; pair[0] = tr_p[i][0]; g_d4(&tr_p[i][1], &pair[1], di);
                    if (pair[1].h != pair[0].h || pair[1].w != pair[0].w ||
                        !combine_panels(pair, 2, g_bg(&base->tr[i], 0), pop, &gs.tr[i])) { gs.valid = 0; break; }
                }
                for (int i = 0; i < T->n_te && gs.valid; i++) {
                    Grid pair[16]; pair[0] = te_p[i][0]; g_d4(&te_p[i][1], &pair[1], di);
                    if (pair[1].h != pair[0].h || pair[1].w != pair[0].w ||
                        !combine_panels(pair, 2, g_bg(&base->te[i], 0), pop, &gs.te[i])) { gs.valid = 0; break; }
                }
                if (gs.valid) {
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "pfold(s%d,d%d,op%d)", sm, di, pop);
                    check_and_record(T, &gs, 12, nm, 1, 1);
                }
            }
        }
    }

    /* 2) Same-dim lattice cell fill: fill every cell with its unique non-bg color / D4 complete / majority panel */
    if (T->all_same_dim) {
        for (int mode = 0; mode < 4; mode++) {
            /* 0=fill cell w/ dominant non-bg, 1=sym_inpaint H, 2=sym_inpaint V, 3=copy consensus non-bg panel */
            int ok = 1, ch = 0;
            Grid te_p[MAX_TEST];
            for (int phase = 0; phase < 2 && ok; phase++) {
                int cnt = (phase == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt && ok; i++) {
                    const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                    int nr, nc, r0s[MAX_DIM], r1s[MAX_DIM], c0s[MAX_DIM], c1s[MAX_DIM];
                    uint8_t sc;
                    if (!extract_lattice_cells(in, &nr, &nc, r0s, r1s, c0s, c1s, &sc)) { ok = 0; break; }
                    uint8_t bg = g_bg(in, 0);
                    if (bg == sc) bg = 0;
                    Grid g = *in;
                    if (mode == 0) {
                        for (int r = 0; r < nr; r++)
                            for (int c = 0; c < nc; c++) {
                                int ccnt[10] = {0}, best = -1, bn = 0;
                                for (int rr = r0s[r]; rr <= r1s[r]; rr++)
                                    for (int cc = c0s[c]; cc <= c1s[c]; cc++) {
                                        uint8_t v = g_at(in, rr, cc);
                                        if (v != bg && v != sc) { ccnt[v]++; if (ccnt[v] > bn) { bn = ccnt[v]; best = v; } }
                                    }
                                if (best >= 0) {
                                    for (int rr = r0s[r]; rr <= r1s[r]; rr++)
                                        for (int cc = c0s[c]; cc <= c1s[c]; cc++)
                                            g_set(&g, rr, cc, (uint8_t)best);
                                }
                            }
                    } else if (mode == 1 || mode == 2) {
                        for (int r = 0; r < nr; r++)
                            for (int c = 0; c < nc; c++) {
                                Grid cell, outc;
                                op_crop_bbox(in, &cell, r0s[r], c0s[c], r1s[r], c1s[c]);
                                if (op_sym_inpaint(&cell, &outc, bg, mode - 1, 0)) {
                                    for (int rr = 0; rr < outc.h; rr++)
                                        for (int cc = 0; cc < outc.w; cc++)
                                            g_set(&g, r0s[r] + rr, c0s[c] + cc, g_at(&outc, rr, cc));
                                }
                            }
                    } else {
                        int ph = r1s[0] - r0s[0] + 1, pw = c1s[0] - c0s[0] + 1;
                        int eq_sz = 1;
                        for (int r = 0; r < nr; r++) for (int c = 0; c < nc; c++)
                            if (r1s[r] - r0s[r] + 1 != ph || c1s[c] - c0s[c] + 1 != pw) eq_sz = 0;
                        if (!eq_sz || nr * nc > 16) { ok = 0; break; }
                        Grid cons; g_fill(&cons, ph, pw, bg);
                        for (int rr = 0; rr < ph; rr++)
                            for (int cc = 0; cc < pw; cc++) {
                                int ccnt[10] = {0}, best = bg, bn = 0;
                                for (int r = 0; r < nr; r++) for (int c = 0; c < nc; c++) {
                                    uint8_t v = g_at(in, r0s[r] + rr, c0s[c] + cc);
                                    if (v != bg) { ccnt[v]++; if (ccnt[v] > bn) { bn = ccnt[v]; best = v; } }
                                }
                                g_set(&cons, rr, cc, (uint8_t)best);
                            }
                        for (int r = 0; r < nr; r++) for (int c = 0; c < nc; c++)
                            for (int rr = 0; rr < ph; rr++) for (int cc = 0; cc < pw; cc++)
                                if (g_at(&g, r0s[r] + rr, c0s[c] + cc) == bg)
                                    g_set(&g, r0s[r] + rr, c0s[c] + cc, g_at(&cons, rr, cc));
                    }
                    if (phase == 0) { if (!g_eq(&g, in)) ch = 1; if (!g_eq(&g, &T->tr_out[i])) ok = 0; }
                    else te_p[i] = g;
                }
            }
            if (ok && ch) {
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "lat_inpl(%d)", mode);
                task_record(T, te_p, 11, nm);
            }
        }
    }
}

/* F) Exact color-labeled D4-invariant 4-neighbor sparse stencil CA (zero unseen test keys!) */
static uint32_t d4_vn_key(uint8_t c, uint8_t u, uint8_t dn, uint8_t l, uint8_t r, int rot_only) {
    /* Values 0..10 (10 = out-of-bounds) packed into base-11 */
    uint8_t perms[8][4] = {
        {u, r, dn, l}, {l, u, r, dn}, {dn, l, u, r}, {r, dn, l, u},
        {u, l, dn, r}, {r, u, l, dn}, {dn, r, u, l}, {l, dn, r, u}
    };
    int lim = rot_only ? 1 : 8;
    uint32_t best = 0xFFFFFFFFu;
    for (int p = 0; p < lim; p++) {
        uint32_t k = (uint32_t)c;
        for (int j = 0; j < 4; j++) k = k * 11u + perms[p][j];
        if (k < best) best = k;
    }
    return best;
}

static void try_sparse_d4_stencil_ca(Task *T, const GridSet *base) {
    if (!T->all_same_dim) return;
    for (int exact_dir = 0; exact_dir < 2; exact_dir++) {
        uint32_t keys[128];
        int vals[128]; /* 0..9 const, 10=keep */
        int nk = 0, used = 0, clash = 0;
        for (int i = 0; i < T->n_tr && !clash; i++) {
            const Grid *in = &base->tr[i], *out = &T->tr_out[i];
            for (int r = 0; r < in->h && !clash; r++) {
                for (int c = 0; c < in->w; c++) {
                    uint8_t cv = g_at(in, r, c), tv = g_at(out, r, c);
                    uint8_t u = (r > 0) ? g_at(in, r - 1, c) : 10;
                    uint8_t dn = (r + 1 < in->h) ? g_at(in, r + 1, c) : 10;
                    uint8_t l = (c > 0) ? g_at(in, r, c - 1) : 10;
                    uint8_t rt = (c + 1 < in->w) ? g_at(in, r, c + 1) : 10;
                    uint32_t k = d4_vn_key(cv, u, dn, l, rt, exact_dir);
                    int act = (tv == cv) ? 10 : (int)tv;
                    int found = -1;
                    for (int m = 0; m < nk; m++) if (keys[m] == k) { found = m; break; }
                    if (found < 0) {
                        if (nk >= 128) { clash = 1; break; }
                        keys[nk] = k; vals[nk] = act; nk++;
                        if (act != 10) used++;
                    } else if (vals[found] != act) { clash = 1; break; }
                }
            }
        }
        if (clash || used == 0 || used > 8) continue;
        int unseen = 0;
        Grid te_p[MAX_TEST];
        for (int i = 0; i < T->n_te; i++) {
            const Grid *in = &base->te[i]; te_p[i] = *in;
            for (int r = 0; r < in->h; r++) {
                for (int c = 0; c < in->w; c++) {
                    uint8_t cv = g_at(in, r, c);
                    uint8_t u = (r > 0) ? g_at(in, r - 1, c) : 10;
                    uint8_t dn = (r + 1 < in->h) ? g_at(in, r + 1, c) : 10;
                    uint8_t l = (c > 0) ? g_at(in, r, c - 1) : 10;
                    uint8_t rt = (c + 1 < in->w) ? g_at(in, r, c + 1) : 10;
                    uint32_t k = d4_vn_key(cv, u, dn, l, rt, exact_dir);
                    int found = -1;
                    for (int m = 0; m < nk; m++) if (keys[m] == k) { found = m; break; }
                    if (found < 0) { unseen++; }
                    else if (vals[found] < 10) g_set(&te_p[i], r, c, (uint8_t)vals[found]);
                }
            }
        }
        if (unseen == 0) {
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "ca_d4(e%d,u%d)", exact_dir, used);
            task_record(T, te_p, 16 + used * 2, nm);
        }
    }
}

/* G) Wave-2 pure discrete-math families:
 *    1. Selective per-color outline/dilation (4-conn, 8-conn, diag-only) & per-color shift/gravity
 *    2. Voronoi nearest-color recoloring (Manhattan / Chebyshev / L2^2)
 *    3. Collinear arithmetic-progression continuation (extend equally-spaced pixels to border)
 *    4. Selective ray shoot (color sc -> paint pc in cardinal/diag/both, stop_at_nonbg 0/1)
 *    5. Conditional region recolor (change c1->c2 inside bbox/row/col/adj of c3)
 *    6. Per-color crop (bbox & interior of hollow frame of color c) + drop ANY constant row/col
 *    7. Minimal period unit-cell extraction (pr x pc) + D4 2-panel Kronecker & sprite-by-mask
 *    8. Per-color object feature recolor (keep other colors unchanged!)
 *    9. Translational lattice extrapolation of identical objects (step dr, dc from 2+ copies)
 *   10. Diagonal border-bounce laser ray (from single 2-px diagonal seed!)
 */
static void try_universal_wave2(Task *T, const GridSet *base) {
    static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
    static const int dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};

    int in_cols[10] = {0}, out_cols[10] = {0};
    for (int i = 0; i < T->n_tr; i++) {
        for (int k = 0; k < base->tr[i].h * base->tr[i].w; k++) in_cols[base->tr[i].c[k]] = 1;
        for (int k = 0; k < T->tr_out[i].h * T->tr_out[i].w; k++) out_cols[T->tr_out[i].c[k]] = 1;
    }

    if (T->all_same_dim) {
        /* 1) Selective per-color 4/8/diag outline on bg (sc -> paint pc) */
        int ch_to[10] = {0}, n_ch_to = 0, only_pc = -1;
        int ch_from[10] = {0}, n_ch_from = 0, only_fc = -1;
        for (int i = 0; i < T->n_tr; i++) {
            int n = base->tr[i].h * base->tr[i].w;
            for (int k = 0; k < n; k++)
                if (base->tr[i].c[k] != T->tr_out[i].c[k]) {
                    ch_from[base->tr[i].c[k]] = 1;
                    ch_to[T->tr_out[i].c[k]] = 1;
                }
        }
        for (int c = 0; c < 10; c++) {
            if (ch_to[c]) { n_ch_to++; only_pc = c; }
            if (ch_from[c]) { n_ch_from++; only_fc = c; }
        }

        if (n_ch_to >= 1 && n_ch_to <= 3) {
            /* Per-color dilation: map each source color sc -> optional paint color pc (4/8/diag) */
            for (int nmode = 0; nmode < 3; nmode++) {
                int d0 = (nmode == 2) ? 4 : 0, d1 = (nmode == 0) ? 4 : 8;
                /* 1a) Single target color pc around any sc (or specific sc) */
                if (n_ch_to == 1) {
                    for (int sc = -1; sc < 10; sc++) {
                        if (sc >= 0 && !in_cols[sc]) continue;
                        int ok = 1;
                        for (int i = 0; i < T->n_tr && ok; i++) {
                            const Grid *in = &base->tr[i];
                            uint8_t bg = g_bg(in, 0);
                            Grid g = *in;
                            for (int r = 0; r < in->h; r++)
                                for (int c = 0; c < in->w; c++) {
                                    if (g_at(in, r, c) != bg) continue;
                                    int hit = 0;
                                    for (int d = d0; d < d1; d++) {
                                        int nr = r + dr8[d], nc = c + dc8[d];
                                        if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w) {
                                            uint8_t nv = g_at(in, nr, nc);
                                            if (sc < 0 ? (nv != bg) : (nv == sc)) { hit = 1; break; }
                                        }
                                    }
                                    if (hit) g_set(&g, r, c, (uint8_t)only_pc);
                                }
                            if (!g_eq(&g, &T->tr_out[i])) ok = 0;
                        }
                        if (ok) {
                            Grid te_p[MAX_TEST];
                            for (int i = 0; i < T->n_te; i++) {
                                const Grid *in = &base->te[i]; uint8_t bg = g_bg(in, 0); te_p[i] = *in;
                                for (int r = 0; r < in->h; r++)
                                    for (int c = 0; c < in->w; c++) {
                                        if (g_at(in, r, c) != bg) continue;
                                        for (int d = d0; d < d1; d++) {
                                            int nr = r + dr8[d], nc = c + dc8[d];
                                            if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w) {
                                                uint8_t nv = g_at(in, nr, nc);
                                                if (sc < 0 ? (nv != bg) : (nv == sc)) { g_set(&te_p[i], r, c, (uint8_t)only_pc); break; }
                                            }
                                        }
                                    }
                            }
                            char nm[NAME_STRIDE];
                            snprintf(nm, NAME_STRIDE, "dil_c(n%d,s%d,p%d)", nmode, sc, only_pc);
                            task_record(T, te_p, 10, nm);
                        }
                    }
                }
            }
        }

        /* 2) Voronoi nearest-color recoloring of single color `only_fc` (L1, Linf, L2^2) */
        if (n_ch_from == 1 && only_fc >= 0) {
            for (int metric = 0; metric < 3; metric++) {
                int ok = 1, ch = 0;
                Grid te_p[MAX_TEST];
                for (int phase = 0; phase < 2 && ok; phase++) {
                    int cnt = (phase == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt && ok; i++) {
                        const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                        uint8_t bg = g_bg(in, 0);
                        Grid g = *in;
                        int step_ch = 0;
                        for (int r = 0; r < in->h; r++)
                            for (int c = 0; c < in->w; c++) {
                                if (g_at(in, r, c) != only_fc) continue;
                                int bd = 999999, bc = only_fc, tie = 0;
                                for (int rr = 0; rr < in->h; rr++)
                                    for (int cc = 0; cc < in->w; cc++) {
                                        uint8_t sv = g_at(in, rr, cc);
                                        if (sv == bg || sv == only_fc) continue;
                                        int dr = abs(r - rr), dc = abs(c - cc);
                                        int d = (metric == 0) ? (dr + dc) : (metric == 1) ? (dr > dc ? dr : dc) : (dr * dr + dc * dc);
                                        if (d < bd) { bd = d; bc = sv; tie = 0; }
                                        else if (d == bd && sv != bc) tie = 1;
                                    }
                                if (bd < 999999 && !tie) { g_set(&g, r, c, (uint8_t)bc); ch = 1; step_ch = 1; }
                            }
                        if (phase == 0) { if (!g_eq(&g, &T->tr_out[i])) ok = 0; }
                        else {
                            if (!step_ch) ok = 0;
                            te_p[i] = g;
                        }
                    }
                }
                if (ok && ch) {
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "voronoi(c%d,m%d)", only_fc, metric);
                    task_record(T, te_p, 12, nm);
                }
            }
        }

        /* 3) Selective per-color shift (only color `mc` moves by dr,dc) */
        for (int mc = 0; mc < 10; mc++) {
            if (!in_cols[mc]) continue;
            for (int keep = 0; keep < 2; keep++) {
                for (int dr = -4; dr <= 4; dr++) {
                    for (int dc = -4; dc <= 4; dc++) {
                        if (dr == 0 && dc == 0) continue;
                        int ok = 1, ch = 0;
                        for (int i = 0; i < T->n_tr && ok; i++) {
                            const Grid *in = &base->tr[i]; uint8_t bg = g_bg(in, 0);
                            if (mc == bg) { ok = 0; break; }
                            Grid g = *in;
                            if (!keep) {
                                for (int k = 0; k < in->h * in->w; k++) if (in->c[k] == mc) g.c[k] = bg;
                            }
                            for (int r = 0; r < in->h; r++)
                                for (int c = 0; c < in->w; c++)
                                    if (g_at(in, r, c) == mc) {
                                        int nr = r + dr, nc = c + dc;
                                        if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w) {
                                            g_set(&g, nr, nc, (uint8_t)mc); ch = 1;
                                        }
                                    }
                            if (!g_eq(&g, &T->tr_out[i])) ok = 0;
                        }
                        if (ok && ch) {
                            Grid te_p[MAX_TEST];
                            for (int i = 0; i < T->n_te; i++) {
                                const Grid *in = &base->te[i]; uint8_t bg = g_bg(in, 0); te_p[i] = *in;
                                if (!keep) for (int k = 0; k < in->h * in->w; k++) if (in->c[k] == mc) te_p[i].c[k] = bg;
                                for (int r = 0; r < in->h; r++)
                                    for (int c = 0; c < in->w; c++)
                                        if (g_at(in, r, c) == mc) {
                                            int nr = r + dr, nc = c + dc;
                                            if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w) g_set(&te_p[i], nr, nc, (uint8_t)mc);
                                        }
                            }
                            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "cshift(%d,%d,%d,k%d)", mc, dr, dc, keep);
                            task_record(T, te_p, 12, nm);
                        }
                    }
                }
            }
        }

        /* 4) Selective ray shoot: source color sc -> paint color pc (or own color), 8 direction masks */
        static const int rmasks[10] = {0x01, 0x02, 0x04, 0x08, 0x03, 0x0C, 0x0F, 0xF0, 0xFF, 0x50};
        for (int sc = 0; sc < 10; sc++) {
            if (!in_cols[sc]) continue;
            for (int pc = -1; pc < 10; pc++) {
                if (pc >= 0 && !out_cols[pc]) continue;
                if (pc >= 0 && n_ch_to == 1 && pc != only_pc) continue;
                if (pc >= 0 && n_ch_to > 1 && !ch_to[pc]) continue;
                for (int mi = 0; mi < 10; mi++) {
                    for (int stop = 0; stop < 2; stop++) {
                        int ok = 1, ch = 0;
                        for (int i = 0; i < T->n_tr && ok; i++) {
                            uint8_t bg = g_bg(&base->tr[i], 0);
                            if (sc == bg) { ok = 0; break; }
                            Grid g;
                            op_shoot_rays(&base->tr[i], &g, bg, rmasks[mi], sc, pc < 0 ? sc : pc, stop);
                            if (!g_eq(&g, &base->tr[i])) ch = 1;
                            if (!g_eq(&g, &T->tr_out[i])) ok = 0;
                        }
                        if (ok && ch) {
                            Grid te_p[MAX_TEST];
                            for (int i = 0; i < T->n_te; i++)
                                op_shoot_rays(&base->te[i], &te_p[i], g_bg(&base->te[i], 0), rmasks[mi], sc, pc < 0 ? sc : pc, stop);
                            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "sray(s%d,p%d,m%d,st%d)", sc, pc, mi, stop);
                            task_record(T, te_p, 10 + (pc >= 0), nm);
                        }
                    }
                }
            }
        }

        /* 5) Conditional region recolor: c1 -> c2 if inside bbox / same row / same col of color c3 */
        if (n_ch_from == 1 && n_ch_to == 1 && only_fc >= 0 && only_pc >= 0) {
            for (int c3 = 0; c3 < 10; c3++) {
                if (!in_cols[c3] || c3 == only_fc) continue;
                for (int rmode = 0; rmode < 5; rmode++) {
                    /* 0=inside bbox(c3), 1=outside bbox(c3), 2=same row as c3, 3=same col as c3, 4=same row OR col */
                    int ok = 1, ch = 0;
                    Grid te_p[MAX_TEST];
                    for (int phase = 0; phase < 2 && ok; phase++) {
                        int cnt = (phase == 0) ? T->n_tr : T->n_te;
                        for (int i = 0; i < cnt && ok; i++) {
                            const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                            int r0 = in->h, r1 = -1, c0 = in->w, c1 = -1;
                            int rhas[MAX_DIM] = {0}, chas[MAX_DIM] = {0};
                            for (int r = 0; r < in->h; r++)
                                for (int c = 0; c < in->w; c++)
                                    if (g_at(in, r, c) == c3) {
                                        if (r < r0) r0 = r;
                                        if (r > r1) r1 = r;
                                        if (c < c0) c0 = c;
                                        if (c > c1) c1 = c;
                                        rhas[r] = 1; chas[c] = 1;
                                    }
                            if (r1 < 0) { ok = 0; break; }
                            Grid g = *in;
                            for (int r = 0; r < in->h; r++)
                                for (int c = 0; c < in->w; c++) {
                                    if (g_at(in, r, c) != only_fc) continue;
                                    int inb = (r >= r0 && r <= r1 && c >= c0 && c <= c1);
                                    int hit = (rmode == 0) ? inb : (rmode == 1) ? !inb : (rmode == 2) ? rhas[r] : (rmode == 3) ? chas[c] : (rhas[r] || chas[c]);
                                    if (hit) { g_set(&g, r, c, (uint8_t)only_pc); ch = 1; }
                                }
                            if (phase == 0) { if (!g_eq(&g, &T->tr_out[i])) ok = 0; }
                            else te_p[i] = g;
                        }
                    }
                    if (ok && ch) {
                        char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "reg_rc(%d->%d,k%d,m%d)", only_fc, only_pc, c3, rmode);
                        task_record(T, te_p, 11, nm);
                    }
                }
            }
        }

        /* 6) Collinear arithmetic-progression extension (extend >=2 equally spaced pixels of same color to border) */
        for (int both_dirs = 0; both_dirs < 2; both_dirs++) {
            int ok = 1, ch = 0;
            Grid te_p[MAX_TEST];
            for (int phase = 0; phase < 2 && ok; phase++) {
                int cnt = (phase == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt && ok; i++) {
                    const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                    uint8_t bg = g_bg(in, 0);
                    Grid g = *in;
                    /* Rows */
                    for (int r = 0; r < in->h; r++) {
                        int pos[MAX_DIM], np = 0; uint8_t col = bg; int mono = 1;
                        for (int c = 0; c < in->w; c++) {
                            uint8_t v = g_at(in, r, c);
                            if (v != bg) { if (np == 0) col = v; else if (v != col) mono = 0; pos[np++] = c; }
                        }
                        if (mono && np >= 2) {
                            int step = pos[1] - pos[0], arith = (step >= 2);
                            for (int k = 2; k < np; k++) if (pos[k] - pos[k - 1] != step) arith = 0;
                            if (arith) {
                                for (int c = pos[np - 1] + step; c < in->w; c += step) { g_set(&g, r, c, col); ch = 1; }
                                if (both_dirs) for (int c = pos[0] - step; c >= 0; c -= step) { g_set(&g, r, c, col); ch = 1; }
                            }
                        }
                    }
                    /* Cols */
                    for (int c = 0; c < in->w; c++) {
                        int pos[MAX_DIM], np = 0; uint8_t col = bg; int mono = 1;
                        for (int r = 0; r < in->h; r++) {
                            uint8_t v = g_at(in, r, c);
                            if (v != bg) { if (np == 0) col = v; else if (v != col) mono = 0; pos[np++] = r; }
                        }
                        if (mono && np >= 2) {
                            int step = pos[1] - pos[0], arith = (step >= 2);
                            for (int k = 2; k < np; k++) if (pos[k] - pos[k - 1] != step) arith = 0;
                            if (arith) {
                                for (int r = pos[np - 1] + step; r < in->h; r += step) { g_set(&g, r, c, col); ch = 1; }
                                if (both_dirs) for (int r = pos[0] - step; r >= 0; r -= step) { g_set(&g, r, c, col); ch = 1; }
                            }
                        }
                    }
                    if (phase == 0) { if (!g_eq(&g, &T->tr_out[i])) ok = 0; }
                    else te_p[i] = g;
                }
            }
            if (ok && ch) {
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "arith_ext(%d)", both_dirs);
                task_record(T, te_p, 11, nm);
            }
        }

        /* 7) Complete H/V/rot180 symmetry individually inside each object's bounding box */
        for (int pmode = 2; pmode <= 3; pmode++) {
            for (int sk = 0; sk < 3; sk++) {
                int ok = 1, ch = 0;
                Grid te_p[MAX_TEST];
                for (int phase = 0; phase < 2 && ok; phase++) {
                    int cnt = (phase == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt && ok; i++) {
                        const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                        uint8_t bg = g_bg(in, 0);
                        ObjList ol; extract_objects(in, bg, pmode, &ol);
                        Grid g = *in;
                        for (int oi = 0; oi < ol.n; oi++) {
                            Obj *ob = &ol.o[oi];
                            if (ob->area < 2) continue;
                            Grid p, po; op_crop_bbox(in, &p, ob->r0, ob->c0, ob->r1, ob->c1);
                            if (op_sym_inpaint(&p, &po, bg, sk, 0) && !g_eq(&p, &po)) {
                                ch = 1;
                                for (int r = 0; r < po.h; r++)
                                    for (int c = 0; c < po.w; c++)
                                        if (g_at(&g, ob->r0 + r, ob->c0 + c) == bg) g_set(&g, ob->r0 + r, ob->c0 + c, g_at(&po, r, c));
                            }
                        }
                        if (phase == 0) { if (!g_eq(&g, &T->tr_out[i])) ok = 0; }
                        else te_p[i] = g;
                    }
                }
                if (ok && ch) {
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "obj_sym(p%d,s%d)", pmode, sk);
                    task_record(T, te_p, 11, nm);
                }
            }
        }

        /* 8) Diagonal step-1 ray continuation with border bounce (from any 2-px diagonal pair at same color) */
        for (int bounce = 0; bounce < 2; bounce++) {
            int ok = 1, ch = 0;
            Grid te_p[MAX_TEST];
            for (int phase = 0; phase < 2 && ok; phase++) {
                int cnt = (phase == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt && ok; i++) {
                    const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                    uint8_t bg = g_bg(in, 0);
                    Grid g = *in;
                    for (int r = 0; r < in->h; r++)
                        for (int c = 0; c < in->w; c++) {
                            uint8_t v = g_at(in, r, c);
                            if (v == bg) continue;
                            for (int d = 4; d < 8; d++) {
                                int pr = r - dr8[d], pc = c - dc8[d];
                                if (pr < 0 || pr >= in->h || pc < 0 || pc >= in->w || g_at(in, pr, pc) != v) continue;
                                int fr = r + dr8[d], fc = c + dc8[d];
                                if (fr >= 0 && fr < in->h && fc >= 0 && fc < in->w && g_at(in, fr, fc) == v) continue;
                                int dr = dr8[d], dc = dc8[d], cr = r, cc = c;
                                for (int st = 0; st < 120; st++) {
                                    int nr = cr + dr, nc = cc + dc;
                                    if (bounce) {
                                        if (nr < 0 || nr >= in->h) { dr = -dr; nr = cr + dr; }
                                        if (nc < 0 || nc >= in->w) { dc = -dc; nc = cc + dc; }
                                    }
                                    if (nr < 0 || nr >= in->h || nc < 0 || nc >= in->w) break;
                                    if (g_at(&g, nr, nc) == bg) { g_set(&g, nr, nc, v); ch = 1; }
                                    cr = nr; cc = nc;
                                }
                            }
                        }
                    if (phase == 0) { if (!g_eq(&g, &T->tr_out[i])) ok = 0; }
                    else te_p[i] = g;
                }
            }
            if (ok && ch) {
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "diag_ray(b%d)", bounce);
                task_record(T, te_p, 11 + bounce, nm);
            }
        }
    }

    /* 9) Dim-changing: crop bbox (or interior pad -1) of specific color `c` */
    for (int col = 0; col < 10; col++) {
        if (!in_cols[col]) continue;
        for (int inset = 0; inset <= 1; inset++) {
            for (int masked = 0; masked <= 1; masked++) {
                if (inset && masked) continue;
                GridSet gs; gs.valid = 1;
                for (int phase = 0; phase < 2 && gs.valid; phase++) {
                    int cnt = (phase == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt; i++) {
                        const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                        Grid *out = (phase == 0) ? &gs.tr[i] : &gs.te[i];
                        int r0 = in->h, r1 = -1, c0 = in->w, c1 = -1;
                        for (int r = 0; r < in->h; r++)
                            for (int c = 0; c < in->w; c++)
                                if (g_at(in, r, c) == col) {
                                    if (r < r0) r0 = r;
                                    if (r > r1) r1 = r;
                                    if (c < c0) c0 = c;
                                    if (c > c1) c1 = c;
                                }
                        if (r1 < 0) { gs.valid = 0; break; }
                        int rr0 = r0 + inset, rr1 = r1 - inset, cc0 = c0 + inset, cc1 = c1 - inset;
                        if (rr0 > rr1 || cc0 > cc1) { gs.valid = 0; break; }
                        if (!masked) {
                            op_crop_bbox(in, out, rr0, cc0, rr1, cc1);
                        } else {
                            uint8_t bg = g_bg(in, 0);
                            g_fill(out, rr1 - rr0 + 1, cc1 - cc0 + 1, bg);
                            for (int r = rr0; r <= rr1; r++)
                                for (int c = cc0; c <= cc1; c++)
                                    if (g_at(in, r, c) == col) g_set(out, r - rr0, c - cc0, (uint8_t)col);
                        }
                    }
                }
                if (gs.valid) {
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "crop_col(%d,i%d,m%d)", col, inset, masked);
                    check_and_record(T, &gs, 9 + inset + masked, nm, 1, 1);
                }
            }
        }
    }

    /* 10) Drop ANY uniform/constant full rows and/or columns (e.g., colored grid lines!) */
    for (int mode = 1; mode <= 3; mode++) {
        GridSet gs; gs.valid = 1;
        for (int phase = 0; phase < 2 && gs.valid; phase++) {
            int cnt = (phase == 0) ? T->n_tr : T->n_te;
            for (int i = 0; i < cnt; i++) {
                const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                Grid *out = (phase == 0) ? &gs.tr[i] : &gs.te[i];
                int kr[MAX_DIM], kc[MAX_DIM], nr = 0, nc = 0;
                for (int r = 0; r < in->h; r++) {
                    int same = 1; uint8_t v = g_at(in, r, 0);
                    for (int c = 1; c < in->w; c++) if (g_at(in, r, c) != v) { same = 0; break; }
                    if (!(mode & 1) || !same) kr[nr++] = r;
                }
                for (int c = 0; c < in->w; c++) {
                    int same = 1; uint8_t v = g_at(in, 0, c);
                    for (int r = 1; r < in->h; r++) if (g_at(in, r, c) != v) { same = 0; break; }
                    if (!(mode & 2) || !same) kc[nc++] = c;
                }
                if (nr == 0 || nc == 0) { gs.valid = 0; break; }
                out->h = nr; out->w = nc;
                for (int r = 0; r < nr; r++)
                    for (int c = 0; c < nc; c++) g_set(out, r, c, g_at(in, kr[r], kc[c]));
            }
        }
        if (gs.valid) {
            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "drop_const(%d)", mode);
            check_and_record(T, &gs, 9, nm, 1, 1);
        }
    }

    /* 11) Minimal period tile extraction (pr x pc unit cell!) */
    {
        GridSet gs; gs.valid = 1;
        for (int phase = 0; phase < 2 && gs.valid; phase++) {
            int cnt = (phase == 0) ? T->n_tr : T->n_te;
            for (int i = 0; i < cnt; i++) {
                const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                Grid *out = (phase == 0) ? &gs.tr[i] : &gs.te[i];
                int pr, pc, sh;
                if (!find_best_period(in, -1, &pr, &pc, &sh) || sh != 0) { gs.valid = 0; break; }
                op_crop_bbox(in, out, 0, 0, pr - 1, pc - 1);
            }
        }
        if (gs.valid) check_and_record(T, &gs, 10, "period_tile", 1, 1);
    }

    /* 12) Dynamic upscale by n_colors / n_nonbg / in->h / in->w */
    for (int sm = 0; sm < 4; sm++) {
        GridSet gs; gs.valid = 1;
        for (int phase = 0; phase < 2 && gs.valid; phase++) {
            int cnt = (phase == 0) ? T->n_tr : T->n_te;
            for (int i = 0; i < cnt; i++) {
                const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                Grid *out = (phase == 0) ? &gs.tr[i] : &gs.te[i];
                uint8_t bg = g_bg(in, 0);
                int cc[10] = {0}, nc = 0, nb = 0;
                for (int k = 0; k < in->h * in->w; k++) { cc[in->c[k]]++; if (in->c[k] != bg) nb++; }
                for (int c = 0; c < 10; c++) if (c != bg && cc[c] > 0) nc++;
                int kf = (sm == 0) ? nc : (sm == 1) ? nb : (sm == 2) ? in->h : in->w;
                if (kf < 1 || kf > 10 || !op_upscale(in, out, kf, kf)) { gs.valid = 0; break; }
            }
        }
        if (gs.valid) {
            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "dyn_scale(%d)", sm);
            check_and_record(T, &gs, 10, nm, 1, 1);
        }
    }

    /* 13) Border pad by 1 with fixed color `col` */
    for (int col = 0; col < 10; col++) {
        if (!out_cols[col]) continue;
        if (base->tr[0].h + 2 != T->tr_out[0].h || base->tr[0].w + 2 != T->tr_out[0].w) break;
        GridSet gs; gs.valid = 1;
        for (int phase = 0; phase < 2 && gs.valid; phase++) {
            int cnt = (phase == 0) ? T->n_tr : T->n_te;
            for (int i = 0; i < cnt; i++) {
                const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                Grid *out = (phase == 0) ? &gs.tr[i] : &gs.te[i];
                if (in->h + 2 > MAX_DIM || in->w + 2 > MAX_DIM) { gs.valid = 0; break; }
                g_fill(out, in->h + 2, in->w + 2, (uint8_t)col);
                for (int r = 0; r < in->h; r++)
                    for (int c = 0; c < in->w; c++) g_set(out, r + 1, c + 1, g_at(in, r, c));
            }
        }
        if (gs.valid) {
            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "pad1(%d)", col);
            check_and_record(T, &gs, 8, nm, 1, 1);
        }
    }

    /* 14) 2-panel Kronecker product (panel[a] mask x panel[b] tile) */
    for (int sm = 0; sm <= 10; sm++) {
        if (sm >= 3 && sm <= 8) continue;
        Grid tr_p[MAX_PAIRS][16], te_p[MAX_TEST][16];
        int tr_np[MAX_PAIRS], te_np[MAX_TEST], ok = 1;
        for (int i = 0; i < T->n_tr; i++)
            if (!split_panels(&base->tr[i], tr_p[i], &tr_np[i], sm) || tr_np[i] != 2) { ok = 0; break; }
        if (!ok) continue;
        for (int i = 0; i < T->n_te; i++)
            if (!split_panels(&base->te[i], te_p[i], &te_np[i], sm) || te_np[i] != 2) { ok = 0; break; }
        if (!ok) continue;
        for (int ord = 0; ord < 2; ord++) {
            GridSet gs; gs.valid = 1;
            for (int phase = 0; phase < 2 && gs.valid; phase++) {
                int cnt = (phase == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt; i++) {
                    const Grid *A = (phase == 0) ? &tr_p[i][ord] : &te_p[i][ord];
                    const Grid *B = (phase == 0) ? &tr_p[i][1 - ord] : &te_p[i][1 - ord];
                    Grid *out = (phase == 0) ? &gs.tr[i] : &gs.te[i];
                    if (A->h * B->h > MAX_DIM || A->w * B->w > MAX_DIM) { gs.valid = 0; break; }
                    uint8_t bg = g_bg((phase == 0) ? &base->tr[i] : &base->te[i], 0);
                    g_fill(out, A->h * B->h, A->w * B->w, bg);
                    for (int r = 0; r < A->h; r++)
                        for (int c = 0; c < A->w; c++)
                            if (g_at(A, r, c) != bg)
                                for (int rr = 0; rr < B->h; rr++)
                                    for (int cc = 0; cc < B->w; cc++)
                                        g_set(out, r * B->h + rr, c * B->w + cc, g_at(B, rr, cc));
                }
            }
            if (gs.valid) {
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "pkron(s%d,o%d)", sm, ord);
                check_and_record(T, &gs, 11, nm, 1, 1);
            }
        }
    }
}

/* H) Wave-3 universal families:
 *    1. Per-source-color object recoloring by 1 geometric/topological feature (leaving other colors untouched)
 *    2. Per-source-color relational donor recolor (adjacent 4/8/diag marker pixel -> recolor whole object, optionally erase marker!)
 *    3. Per-color pixel & rigid gravity (move ONLY color mc in dir d, optionally leaving trail)
 *    4. Object overlay at (0,0) (union/OR/XOR of all equal-bbox objects) & horizontal/vertical object concat
 *    5. Grid-line / ray intersection recolor (where row-bar and col-bar cross -> color ic)
 *    6. 2-color symmetric cross/box flood: fill each rectangular region bounded by frame color fc (even open border)
 */
static void try_universal_wave3(Task *T, const GridSet *base) {
    static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
    static const int dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};
    int in_cols[10] = {0};
    for (int i = 0; i < T->n_tr; i++)
        for (int k = 0; k < base->tr[i].h * base->tr[i].w; k++) in_cols[base->tr[i].c[k]] = 1;

    if (T->all_same_dim) {
        /* 1 & 2) Per-source-color object feature recolor & adjacent marker donor (with optional marker erase!) */
        for (int pmode = 0; pmode <= 1; pmode++) {
            ObjList tr_ol[MAX_PAIRS], te_ol[MAX_TEST];
            int ok_e = 1;
            for (int i = 0; i < T->n_tr; i++) {
                extract_objects(&base->tr[i], g_bg(&base->tr[i], 0), pmode, &tr_ol[i]);
                if (tr_ol[i].n == 0) { ok_e = 0; break; }
            }
            if (!ok_e) continue;
            for (int i = 0; i < T->n_te; i++)
                extract_objects(&base->te[i], g_bg(&base->te[i], 0), pmode, &te_ol[i]);

            for (int sc = 0; sc < 10; sc++) {
                if (!in_cols[sc]) continue;
                /* Check if all diffs occur inside objects of color `sc` (and optionally erased area-1 markers) */
                int ok_sc = 1, n_sc_objs = 0;
                uint8_t tcol[MAX_PAIRS][MAX_OBJS];
                for (int i = 0; i < T->n_tr && ok_sc; i++) {
                    if (sc == tr_ol[i].bg) { ok_sc = 0; break; }
                    int n = base->tr[i].h * base->tr[i].w;
                    for (int k = 0; k < n; k++) {
                        if (base->tr[i].c[k] != T->tr_out[i].c[k] && base->tr[i].c[k] != sc) {
                            int ow = tr_ol[i].owner[k];
                            if (!(ow >= 0 && tr_ol[i].o[ow].area == 1 && T->tr_out[i].c[k] == tr_ol[i].bg)) {
                                ok_sc = 0; break;
                            }
                        }
                    }
                    if (!ok_sc) break;
                    for (int oi = 0; oi < tr_ol[i].n; oi++) {
                        if (tr_ol[i].o[oi].color != sc) continue;
                        n_sc_objs++;
                        Obj *ob = &tr_ol[i].o[oi];
                        uint8_t tc = T->tr_out[i].c[tr_ol[i].cells[ob->cell_off]];
                        for (int t = 1; t < ob->cell_len; t++)
                            if (T->tr_out[i].c[tr_ol[i].cells[ob->cell_off + t]] != tc) { ok_sc = 0; break; }
                        tcol[i][oi] = tc;
                    }
                }
                if (!ok_sc || n_sc_objs == 0) continue;

                /* 2a) Adjacent 4/8 single-pixel marker donor recoloring (with or without erasing marker!) */
                for (int nd_i = 0; nd_i < 2; nd_i++) {
                    int nd = nd_i ? 8 : 4;
                    for (int erase_m = 0; erase_m < 2; erase_m++) {
                        int ok_m = 1, ch = 0;
                        Grid te_p[MAX_TEST];
                        for (int phase = 0; phase < 2 && ok_m; phase++) {
                            int cnt = (phase == 0) ? T->n_tr : T->n_te;
                            for (int i = 0; i < cnt && ok_m; i++) {
                                const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                                ObjList *ol = (phase == 0) ? &tr_ol[i] : &te_ol[i];
                                Grid g = *in;
                                for (int oi = 0; oi < ol->n; oi++) {
                                    if (ol->o[oi].color != sc) continue;
                                    int donor = -1, n_don = 0;
                                    for (int t = 0; t < ol->o[oi].cell_len; t++) {
                                        int idx = ol->cells[ol->o[oi].cell_off + t];
                                        int r = idx / in->w, c = idx % in->w;
                                        for (int d = 0; d < nd; d++) {
                                            int nr = r + dr8[d], nc = c + dc8[d];
                                            if (nr < 0 || nr >= in->h || nc < 0 || nc >= in->w) continue;
                                            int v = ol->owner[nr * in->w + nc];
                                            if (v >= 0 && v != oi && ol->o[v].color != sc && ol->o[v].area < ol->o[oi].area) {
                                                if (donor < 0) { donor = v; n_don = 1; }
                                                else if (ol->o[v].color != ol->o[donor].color) n_don++;
                                            }
                                        }
                                    }
                                    if (donor >= 0 && n_don == 1) {
                                        uint8_t dc = ol->o[donor].color;
                                        for (int t = 0; t < ol->o[oi].cell_len; t++) g.c[ol->cells[ol->o[oi].cell_off + t]] = dc;
                                        if (erase_m && ol->o[donor].area == 1) g.c[ol->cells[ol->o[donor].cell_off]] = ol->bg;
                                        ch = 1;
                                    }
                                }
                                if (phase == 0) { if (!g_eq(&g, &T->tr_out[i])) ok_m = 0; }
                                else te_p[i] = g;
                            }
                        }
                        if (ok_m && ch) {
                            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "sc_donor(p%d,s%d,d%d,e%d)", pmode, sc, nd, erase_m);
                            task_record(T, te_p, 11, nm);
                        }
                    }
                }

                /* 2b) Same-row / same-col / same-bbox unique marker donor recolor */
                for (int rmode = 0; rmode < 2; rmode++) {
                    for (int erase_m = 0; erase_m < 2; erase_m++) {
                        int ok_m = 1, ch = 0;
                        Grid te_p[MAX_TEST];
                        for (int phase = 0; phase < 2 && ok_m; phase++) {
                            int cnt = (phase == 0) ? T->n_tr : T->n_te;
                            for (int i = 0; i < cnt && ok_m; i++) {
                                const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                                ObjList *ol = (phase == 0) ? &tr_ol[i] : &te_ol[i];
                                Grid g = *in;
                                for (int oi = 0; oi < ol->n; oi++) {
                                    Obj *ob = &ol->o[oi];
                                    if (ob->color != sc) continue;
                                    int donor = -1, clash = 0;
                                    for (int j = 0; j < ol->n; j++) {
                                        if (j == oi || ol->o[j].color == sc) continue;
                                        Obj *mj = &ol->o[j];
                                        int hit = (rmode == 0) ? (mj->r0 >= ob->r0 && mj->r1 <= ob->r1) : (mj->c0 >= ob->c0 && mj->c1 <= ob->c1);
                                        if (hit && mj->area == 1) {
                                            if (donor < 0) donor = j;
                                            else if (ol->o[donor].color != mj->color) clash = 1;
                                        }
                                    }
                                    if (donor >= 0 && !clash) {
                                        uint8_t dc = ol->o[donor].color;
                                        for (int t = 0; t < ob->cell_len; t++) g.c[ol->cells[ob->cell_off + t]] = dc;
                                        if (erase_m) g.c[ol->cells[ol->o[donor].cell_off]] = ol->bg;
                                        ch = 1;
                                    }
                                }
                                if (phase == 0) { if (!g_eq(&g, &T->tr_out[i])) ok_m = 0; }
                                else te_p[i] = g;
                            }
                        }
                        if (ok_m && ch) {
                            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "sc_align_don(p%d,s%d,r%d,e%d)", pmode, sc, rmode, erase_m);
                            task_record(T, te_p, 12, nm);
                        }
                    }
                }

                /* 1) Selective single-color 1-feature recolor (only if no other pixels changed!) */
                int clean_sc = 1;
                for (int i = 0; i < T->n_tr && clean_sc; i++)
                    for (int k = 0; k < base->tr[i].h * base->tr[i].w; k++)
                        if (base->tr[i].c[k] != T->tr_out[i].c[k] && base->tr[i].c[k] != sc) { clean_sc = 0; break; }
                if (clean_sc) {
                    for (int fid = 1; fid < 32; fid++) {
                        int64_t keys[32]; int vals[32]; int nk = 0, clash = 0, ch = 0;
                        for (int i = 0; i < T->n_tr && !clash; i++)
                            for (int oi = 0; oi < tr_ol[i].n; oi++) {
                                if (tr_ol[i].o[oi].color != sc) continue;
                                int64_t fv = obj_feature(&tr_ol[i], oi, fid);
                                int tv = (int)tcol[i][oi];
                                if (tv != sc) ch++;
                                int f = -1;
                                for (int m = 0; m < nk; m++) if (keys[m] == fv) { f = m; break; }
                                if (f < 0) { if (nk >= 12) { clash = 1; break; } keys[nk] = fv; vals[nk] = tv; nk++; }
                                else if (vals[f] != tv) { clash = 1; break; }
                            }
                        if (clash || ch == 0 || nk > 8) continue;
                        int unseen = 0;
                        Grid te_p[MAX_TEST];
                        for (int i = 0; i < T->n_te; i++) {
                            te_p[i] = base->te[i];
                            for (int oi = 0; oi < te_ol[i].n; oi++) {
                                if (te_ol[i].o[oi].color != sc) continue;
                                int64_t fv = obj_feature(&te_ol[i], oi, fid);
                                int f = -1;
                                for (int m = 0; m < nk; m++) if (keys[m] == fv) { f = m; break; }
                                if (f < 0) { unseen++; continue; }
                                for (int t = 0; t < te_ol[i].o[oi].cell_len; t++)
                                    te_p[i].c[te_ol[i].cells[te_ol[i].o[oi].cell_off + t]] = (uint8_t)vals[f];
                            }
                        }
                        if (unseen == 0) {
                            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "sc_rc(p%d,s%d,f%d,n%d)", pmode, sc, fid, nk);
                            task_record(T, te_p, 13 + nk * 3, nm);
                        }
                    }
                }
            }
        }

        /* 3) Per-color pixel gravity (slide ONLY color `mc` in direction `dir`, stopping at any non-bg!) */
        for (int mc = 0; mc < 10; mc++) {
            if (!in_cols[mc]) continue;
            for (int dir = 0; dir < 4; dir++) {
                for (int trail = 0; trail < 2; trail++) {
                    int ok = 1, ch = 0;
                    Grid te_p[MAX_TEST];
                    static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
                    for (int phase = 0; phase < 2 && ok; phase++) {
                        int cnt = (phase == 0) ? T->n_tr : T->n_te;
                        for (int i = 0; i < cnt && ok; i++) {
                            const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                            uint8_t bg = g_bg(in, 0);
                            if (mc == bg) { ok = 0; break; }
                            Grid g = *in;
                            for (int st = 0; st < MAX_DIM; st++) {
                                int mv = 0;
                                int r0 = (dir == 1) ? in->h - 1 : 0, r1 = (dir == 1) ? -1 : in->h, rs = (dir == 1) ? -1 : 1;
                                int c0 = (dir == 3) ? in->w - 1 : 0, c1 = (dir == 3) ? -1 : in->w, cs = (dir == 3) ? -1 : 1;
                                for (int r = r0; r != r1; r += rs)
                                    for (int c = c0; c != c1; c += cs) {
                                        if (g_at(&g, r, c) != mc) continue;
                                        int nr = r + dr4[dir], nc = c + dc4[dir];
                                        if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w && g_at(&g, nr, nc) == bg) {
                                            g_set(&g, nr, nc, (uint8_t)mc);
                                            if (!trail) g_set(&g, r, c, bg);
                                            mv = 1; ch = 1;
                                        }
                                    }
                                if (!mv) break;
                            }
                            if (phase == 0) { if (!g_eq(&g, &T->tr_out[i])) ok = 0; }
                            else te_p[i] = g;
                        }
                    }
                    if (ok && ch) {
                        char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "cgrav(c%d,d%d,t%d)", mc, dir, trail);
                        task_record(T, te_p, 10 + trail, nm);
                    }
                }
            }
        }

        /* 4) Same-dim exact 2x2 or 3x3 cross-line intersection recolor (where color a horizontal & vertical lines cross) */
        for (int ic = 0; ic < 10; ic++) {
            int ok = 1, ch = 0;
            Grid te_p[MAX_TEST];
            for (int phase = 0; phase < 2 && ok; phase++) {
                int cnt = (phase == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt && ok; i++) {
                    const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                    uint8_t bg = g_bg(in, 0);
                    int rfull[MAX_DIM] = {0}, cfull[MAX_DIM] = {0};
                    for (int r = 0; r < in->h; r++) {
                        int nb = 1; for (int c = 0; c < in->w; c++) if (g_at(in, r, c) == bg) { nb = 0; break; }
                        rfull[r] = nb;
                    }
                    for (int c = 0; c < in->w; c++) {
                        int nb = 1; for (int r = 0; r < in->h; r++) if (g_at(in, r, c) == bg) { nb = 0; break; }
                        cfull[c] = nb;
                    }
                    Grid g = *in;
                    for (int r = 0; r < in->h; r++)
                        for (int c = 0; c < in->w; c++)
                            if (rfull[r] && cfull[c] && g_at(&g, r, c) != ic) { g_set(&g, r, c, (uint8_t)ic); ch = 1; }
                    if (phase == 0) { if (!g_eq(&g, &T->tr_out[i])) ok = 0; }
                    else te_p[i] = g;
                }
            }
            if (ok && ch) {
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "cross_ic(%d)", ic);
                task_record(T, te_p, 10, nm);
            }
        }
    }

    /* 5) Dim-changing: overlay all equal-sized objects (OR / XOR / AND / OVERLAY) anchored at (0,0) */
    for (int pmode = 0; pmode < 4; pmode++) {
        for (int pop = 0; pop <= 5; pop++) {
            GridSet gs; gs.valid = 1;
            for (int phase = 0; phase < 2 && gs.valid; phase++) {
                int cnt = (phase == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt; i++) {
                    const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                    Grid *out = (phase == 0) ? &gs.tr[i] : &gs.te[i];
                    uint8_t bg = g_bg(in, 0);
                    ObjList ol; extract_objects(in, bg, pmode, &ol);
                    if (ol.n < 2 || ol.n > 16) { gs.valid = 0; break; }
                    int ph = ol.o[0].bh, pw = ol.o[0].bw;
                    Grid pans[16];
                    for (int oi = 0; oi < ol.n; oi++) {
                        if (ol.o[oi].bh != ph || ol.o[oi].bw != pw) { gs.valid = 0; break; }
                        g_fill(&pans[oi], ph, pw, bg);
                        for (int t = 0; t < ol.o[oi].cell_len; t++) {
                            int idx = ol.cells[ol.o[oi].cell_off + t];
                            g_set(&pans[oi], idx / in->w - ol.o[oi].r0, idx % in->w - ol.o[oi].c0, in->c[idx]);
                        }
                    }
                    if (!gs.valid || !combine_panels(pans, ol.n, bg, pop, out)) { gs.valid = 0; break; }
                }
            }
            if (gs.valid) {
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "obj_ovl(p%d,op%d)", pmode, pop);
                check_and_record(T, &gs, 12, nm, 1, 1);
            }
        }
    }

    /* 6) Dim-changing: count strip 1 x N (or N x 1) filled with constant color for N = n_objs / n_nonbg / n_colors */
    for (int cm = 0; cm < 4; cm++) {
        GridSet gs; gs.valid = 1;
        for (int phase = 0; phase < 2 && gs.valid; phase++) {
            int cnt = (phase == 0) ? T->n_tr : T->n_te;
            for (int i = 0; i < cnt; i++) {
                const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                Grid *out = (phase == 0) ? &gs.tr[i] : &gs.te[i];
                uint8_t bg = g_bg(in, 0);
                int k = 0; uint8_t fc = 1;
                if (cm == 0 || cm == 1) {
                    ObjList ol; extract_objects(in, bg, cm ? 2 : 0, &ol);
                    k = ol.n; if (k > 0) fc = ol.o[0].color;
                } else if (cm == 2) {
                    for (int p = 0; p < in->h * in->w; p++) if (in->c[p] != bg) { k++; fc = in->c[p]; }
                } else {
                    int seen[10] = {0};
                    for (int p = 0; p < in->h * in->w; p++) if (in->c[p] != bg) { seen[in->c[p]] = 1; fc = in->c[p]; }
                    for (int c = 0; c < 10; c++) k += seen[c];
                }
                if (k < 1 || k > MAX_DIM) { gs.valid = 0; break; }
                g_fill(out, 1, k, fc);
            }
        }
        if (gs.valid) {
            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "cnt_bar(%d)", cm);
            check_and_record(T, &gs, 11, nm, 1, 1);
        }
    }
}

/* --------------------- Wave 4: Universal Cross-Panel Key/Legend, BFS/Path,
 *                       D4 Sub-Patch P->Q, Frame-Interior, Ray-Bounce &
 *                       Co-Evolved 2-Step Object Programs (FairlySymbolic v2) --------------------- */

static int split_unequal_divider(const Grid *g, Grid *p0, Grid *p1, uint8_t *div_col_out, int axis) {
    /* axis 0: full uniform horizontal row divider; axis 1: full uniform vertical col divider */
    uint8_t bg = g_bg(g, 0);
    if (axis == 0) {
        int div_r = -1; uint8_t dc = 0; int cnt = 0;
        for (int r = 1; r < g->h - 1; r++) {
            uint8_t v = g_at(g, r, 0);
            if (v == bg) continue;
            int same = 1;
            for (int c = 1; c < g->w; c++) if (g_at(g, r, c) != v) { same = 0; break; }
            if (same) { div_r = r; dc = v; cnt++; }
        }
        if (cnt != 1) return 0;
        if (!op_crop_bbox(g, p0, 0, 0, div_r - 1, g->w - 1)) return 0;
        if (!op_crop_bbox(g, p1, div_r + 1, 0, g->h - 1, g->w - 1)) return 0;
        *div_col_out = dc;
        return 1;
    } else {
        int div_c = -1; uint8_t dc = 0; int cnt = 0;
        for (int c = 1; c < g->w - 1; c++) {
            uint8_t v = g_at(g, 0, c);
            if (v == bg) continue;
            int same = 1;
            for (int r = 1; r < g->h; r++) if (g_at(g, r, c) != v) { same = 0; break; }
            if (same) { div_c = c; dc = v; cnt++; }
        }
        if (cnt != 1) return 0;
        if (!op_crop_bbox(g, p0, 0, 0, g->h - 1, div_c - 1)) return 0;
        if (!op_crop_bbox(g, p1, 0, div_c + 1, g->h - 1, g->w - 1)) return 0;
        *div_col_out = dc;
        return 1;
    }
}

static int extract_panel_key_color(const Grid *p, uint8_t bg, int kmode) {
    /* kmode 0: dominant non-bg; 1: rarest non-bg; 2: unique single non-bg; 3: center cell */
    if (kmode == 3) return (int)g_at(p, p->h / 2, p->w / 2);
    int cnt[10] = {0}, n = p->h * p->w, distinct = 0, only = -1;
    for (int i = 0; i < n; i++) {
        uint8_t v = p->c[i];
        if (v != bg) {
            if (cnt[v] == 0) { distinct++; only = v; }
            cnt[v]++;
        }
    }
    if (distinct == 0) return -1;
    if (kmode == 2) return distinct == 1 ? only : -1;
    if (kmode == 0) {
        int best = -1, bc = -1, tie = 0;
        for (int c = 0; c < 10; c++) {
            if (cnt[c] > bc) { bc = cnt[c]; best = c; tie = 0; }
            else if (cnt[c] == bc && bc > 0) tie = 1;
        }
        return tie ? -1 : best;
    }
    int best = -1, bc = 1000000, tie = 0;
    for (int c = 0; c < 10; c++) {
        if (cnt[c] > 0 && cnt[c] < bc) { bc = cnt[c]; best = c; tie = 0; }
        else if (cnt[c] == bc && bc < 1000000) tie = 1;
    }
    return tie ? -1 : best;
}

static void try_wave4_panel_key_legend(Task *T, const GridSet *base) {
    /* 4A.1: Scalar key-color panel x binary/fg mask panel (equal OR unequal divider splits!) */
    for (int mode = 0; mode < 19; mode++) {
        if (now_ms() >= T->deadline_ms) return;
        for (int swap_lr = 0; swap_lr < 2; swap_lr++) {
            /* Verify split yields >= 2 panels on all train & test and canvas matches output dim (or d4) */
            Grid keys_tr[MAX_PAIRS], masks_tr[MAX_PAIRS];
            Grid keys_te[MAX_TEST], masks_te[MAX_TEST];
            int ok_sp = 1, dim_ok = 1;
            for (int ph = 0; ph < 2 && ok_sp; ph++) {
                int cnt = (ph == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt && ok_sp; i++) {
                    const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                    Grid a, b;
                    if (mode < 2) {
                        uint8_t dc = 0;
                        if (!split_unequal_divider(in, &a, &b, &dc, mode)) { ok_sp = 0; break; }
                    } else {
                        Grid ps[16]; int np = 0;
                        if (!split_panels(in, ps, &np, mode - 2) || np != 2) { ok_sp = 0; break; }
                        a = ps[0]; b = ps[1];
                    }
                    Grid *kp = (ph == 0) ? &keys_tr[i] : &keys_te[i];
                    Grid *mp = (ph == 0) ? &masks_tr[i] : &masks_te[i];
                    if (swap_lr) { *kp = b; *mp = a; } else { *kp = a; *mp = b; }
                    if (ph == 0) {
                        const Grid *q = &T->tr_out[i];
                        if (!((mp->h == q->h && mp->w == q->w) || (mp->h == q->w && mp->w == q->h))) dim_ok = 0;
                    }
                }
            }
            if (!ok_sp || !dim_ok) continue;

            /* Scalar key color recoloring mask panel (fg, bg, or specific color) */
            for (int kmode = 0; kmode < 4; kmode++) {
                for (int amode = 0; amode < 3; amode++) {
                    GridSet gs; gs.valid = 1;
                    for (int ph = 0; ph < 2 && gs.valid; ph++) {
                        int cnt = (ph == 0) ? T->n_tr : T->n_te;
                        for (int i = 0; i < cnt; i++) {
                            const Grid *kp = (ph == 0) ? &keys_tr[i] : &keys_te[i];
                            const Grid *mp = (ph == 0) ? &masks_tr[i] : &masks_te[i];
                            const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                            Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                            uint8_t bg = g_bg(in, 0);
                            int kc = extract_panel_key_color(kp, bg, kmode);
                            if (kc < 0) kc = extract_panel_key_color(kp, 0, kmode);
                            if (kc < 0) { gs.valid = 0; break; }
                            *out = *mp;
                            int n = mp->h * mp->w;
                            for (int p = 0; p < n; p++) {
                                if (amode == 0) out->c[p] = (mp->c[p] != bg) ? (uint8_t)kc : bg;
                                else if (amode == 1) out->c[p] = (mp->c[p] == bg) ? (uint8_t)kc : bg;
                                else out->c[p] = (mp->c[p] == bg) ? (uint8_t)kc : mp->c[p];
                            }
                        }
                    }
                    if (gs.valid) {
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "key_mask(m%d,s%d,k%d,a%d)", mode, swap_lr, kmode, amode);
                        check_and_record(T, &gs, 9, nm, 1, 0);
                    }
                }
            }

            /* 4A.2: Pair-legend LUT inside key panel (2xK rows or Kx2 cols -> map a->b on canvas!) */
            for (int orient = 0; orient < 4; orient++) {
                GridSet gs; gs.valid = 1;
                int applied_any = 0;
                for (int ph = 0; ph < 2 && gs.valid; ph++) {
                    int cnt = (ph == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt && gs.valid; i++) {
                        const Grid *kp = (ph == 0) ? &keys_tr[i] : &keys_te[i];
                        const Grid *mp = (ph == 0) ? &masks_tr[i] : &masks_te[i];
                        Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                        uint8_t bg = g_bg(mp, 0);
                        int lut[10]; for (int c = 0; c < 10; c++) lut[c] = c;
                        int pairs = 0;
                        int rev = orient & 1;
                        if (orient < 2 && kp->h == 2 && kp->w >= 2) {
                            for (int c = 0; c < kp->w; c++) {
                                uint8_t a = g_at(kp, rev ? 1 : 0, c);
                                uint8_t b = g_at(kp, rev ? 0 : 1, c);
                                if (a != bg || b != bg) { lut[a] = b; pairs++; }
                            }
                        } else if (orient >= 2 && kp->w == 2 && kp->h >= 2) {
                            for (int r = 0; r < kp->h; r++) {
                                uint8_t a = g_at(kp, r, rev ? 1 : 0);
                                uint8_t b = g_at(kp, r, rev ? 0 : 1);
                                if (a != bg || b != bg) { lut[a] = b; pairs++; }
                            }
                        } else { gs.valid = 0; break; }
                        if (pairs < 2) { gs.valid = 0; break; }
                        *out = *mp;
                        for (int p = 0; p < mp->h * mp->w; p++) {
                            uint8_t nv = (uint8_t)lut[mp->c[p]];
                            if (nv != mp->c[p] && ph == 0) applied_any++;
                            out->c[p] = nv;
                        }
                    }
                }
                if (gs.valid && applied_any >= 2) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "key_lut(m%d,s%d,o%d)", mode, swap_lr, orient);
                    check_and_record(T, &gs, 10, nm, 0, 0);
                }
            }

            /* 4A.3: Ordered 1xK / Kx1 palette strip recoloring sorted canvas objects */
            for (int sort_k = 0; sort_k < 4; sort_k++) {
                GridSet gs; gs.valid = 1;
                for (int ph = 0; ph < 2 && gs.valid; ph++) {
                    int cnt = (ph == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt && gs.valid; i++) {
                        const Grid *kp = (ph == 0) ? &keys_tr[i] : &keys_te[i];
                        const Grid *mp = (ph == 0) ? &masks_tr[i] : &masks_te[i];
                        Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                        uint8_t pal[MAX_DIM]; int np = 0;
                        uint8_t bg = g_bg(mp, 0);
                        if (kp->h == 1 && kp->w >= 2) {
                            for (int c = 0; c < kp->w; c++) if (g_at(kp, 0, c) != bg) pal[np++] = g_at(kp, 0, c);
                        } else if (kp->w == 1 && kp->h >= 2) {
                            for (int r = 0; r < kp->h; r++) if (g_at(kp, r, 0) != bg) pal[np++] = g_at(kp, r, 0);
                        } else { gs.valid = 0; break; }
                        if (np < 2) { gs.valid = 0; break; }
                        ObjList ol; extract_objects(mp, bg, 0, &ol);
                        if (ol.n < 2 || ol.n > np) { gs.valid = 0; break; }
                        int ord[MAX_OBJS];
                        for (int j = 0; j < ol.n; j++) ord[j] = j;
                        for (int a = 0; a < ol.n; a++)
                            for (int b = a + 1; b < ol.n; b++) {
                                const Obj *oa = &ol.o[ord[a]], *ob = &ol.o[ord[b]];
                                int ka = (sort_k == 0) ? oa->area : (sort_k == 1) ? -oa->area : (sort_k == 2) ? oa->r0 * 64 + oa->c0 : oa->c0 * 64 + oa->r0;
                                int kb = (sort_k == 0) ? ob->area : (sort_k == 1) ? -ob->area : (sort_k == 2) ? ob->r0 * 64 + ob->c0 : ob->c0 * 64 + ob->r0;
                                if (kb < ka) { int tmp = ord[a]; ord[a] = ord[b]; ord[b] = tmp; }
                            }
                        *out = *mp;
                        for (int j = 0; j < ol.n; j++) {
                            const Obj *oj = &ol.o[ord[j]];
                            for (int q = 0; q < oj->cell_len; q++) out->c[ol.cells[oj->cell_off + q]] = pal[j];
                        }
                    }
                }
                if (gs.valid) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "key_pal_obj(m%d,s%d,sk%d)", mode, swap_lr, sort_k);
                    check_and_record(T, &gs, 11, nm, 0, 0);
                }
            }

            /* 4A.4: Key-shape selection/deletion/recolor inside canvas (matches D4 shape in key panel) */
            for (int kact = 0; kact < 3; kact++) {
                GridSet gs; gs.valid = 1;
                for (int ph = 0; ph < 2 && gs.valid; ph++) {
                    int cnt = (ph == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt && gs.valid; i++) {
                        const Grid *kp = (ph == 0) ? &keys_tr[i] : &keys_te[i];
                        const Grid *mp = (ph == 0) ? &masks_tr[i] : &masks_te[i];
                        Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                        uint8_t bg = g_bg(mp, 0);
                        ObjList kol, mol;
                        extract_objects(kp, bg, 2, &kol);
                        extract_objects(mp, bg, 2, &mol);
                        if (kol.n < 1 || kol.n > 6 || mol.n < 2) { gs.valid = 0; break; }
                        g_fill(out, mp->h, mp->w, bg);
                        for (int j = 0; j < mol.n; j++) {
                            const Obj *mo = &mol.o[j];
                            int hit_k = -1;
                            for (int u = 0; u < kol.n; u++) {
                                if (mo->h_d4 == kol.o[u].h_d4) { hit_k = u; break; }
                            }
                            if (kact == 0 && hit_k >= 0) {
                                for (int q = 0; q < mo->cell_len; q++) out->c[mol.cells[mo->cell_off + q]] = mp->c[mol.cells[mo->cell_off + q]];
                            } else if (kact == 1 && hit_k < 0) {
                                for (int q = 0; q < mo->cell_len; q++) out->c[mol.cells[mo->cell_off + q]] = mp->c[mol.cells[mo->cell_off + q]];
                            } else if (kact == 2) {
                                for (int q = 0; q < mo->cell_len; q++) {
                                    int idx = mol.cells[mo->cell_off + q];
                                    out->c[idx] = (hit_k >= 0) ? kol.o[hit_k].color : mp->c[idx];
                                }
                            }
                        }
                    }
                }
                if (gs.valid) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "key_shape(m%d,s%d,a%d)", mode, swap_lr, kact);
                    check_and_record(T, &gs, 11, nm, 0, 0);
                }
            }

            /* 4A.5: Small hxw stencil key -> hxw equal block lattice inside canvas */
            for (int sep = 0; sep < 2; sep++) {
                for (int recolor = 0; recolor < 2; recolor++) {
                    GridSet gs; gs.valid = 1;
                    for (int ph = 0; ph < 2 && gs.valid; ph++) {
                        int cnt = (ph == 0) ? T->n_tr : T->n_te;
                        for (int i = 0; i < cnt && gs.valid; i++) {
                            const Grid *kp = (ph == 0) ? &keys_tr[i] : &keys_te[i];
                            const Grid *mp = (ph == 0) ? &masks_tr[i] : &masks_te[i];
                            Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                            int nr = kp->h, nc = kp->w;
                            if (nr * nc < 2 || nr > 6 || nc > 6) { gs.valid = 0; break; }
                            int rh = mp->h - sep * (nr - 1), rw = mp->w - sep * (nc - 1);
                            if (rh <= 0 || rw <= 0 || (rh % nr) != 0 || (rw % nc) != 0) { gs.valid = 0; break; }
                            int bh = rh / nr, bw = rw / nc;
                            if (bh == 1 && bw == 1) { gs.valid = 0; break; }
                            uint8_t bg = g_bg(mp, 0);
                            *out = *mp;
                            for (int br = 0; br < nr; br++)
                                for (int bc = 0; bc < nc; bc++) {
                                    uint8_t kv = g_at(kp, br, bc);
                                    for (int r = 0; r < bh; r++)
                                        for (int c = 0; c < bw; c++) {
                                            int gr = br * (bh + sep) + r, gc = bc * (bw + sep) + c;
                                            if (kv == bg) g_set(out, gr, gc, bg);
                                            else if (recolor && g_at(mp, gr, gc) != bg) g_set(out, gr, gc, kv);
                                        }
                                }
                        }
                    }
                    if (gs.valid) {
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "key_stencil(m%d,s%d,p%d,r%d)", mode, swap_lr, sep, recolor);
                        check_and_record(T, &gs, 11, nm, 0, 0);
                    }
                }
            }
        }
    }
}

static void try_wave4_bfs_and_cavities(Task *T, const GridSet *base) {
    if (!T->all_same_dim) return;
    static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
    static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1}, dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};

    /* 4B.1: Flood-fill bg regions reachable from singleton/minority seed color (seeded cavity/region fill!) */
    for (int conn8 = 0; conn8 < 2; conn8++) {
        for (int cav_only = 0; cav_only < 2; cav_only++) {
            for (int fmode = 0; fmode < 2; fmode++) {
                /* fmode 0: fill with adjacent enclosed non-frame dot color (multi-color!); 1: fill bg touched by each fixed seed col */
                if (fmode == 0) {
                    GridSet gs; gs.valid = 1;
                    int changed = 0;
                    for (int ph = 0; ph < 2 && gs.valid; ph++) {
                        int cnt = (ph == 0) ? T->n_tr : T->n_te;
                        for (int i = 0; i < cnt; i++) {
                            const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                            Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                            uint8_t bg = g_bg(in, 0);
                            *out = *in;
                            uint8_t cav[MAX_CELLS];
                            if (cav_only) compute_cavity_mask(in, bg, cav);
                            else for (int k = 0; k < in->h * in->w; k++) cav[k] = (in->c[k] == bg) ? 1 : 0;
                            /* Find 1-px isolated non-bg dots strictly inside cavities or adjacent only to bg */
                            uint8_t is_dot[MAX_CELLS]; memset(is_dot, 0, (size_t)(in->h * in->w));
                            for (int r = 1; r < in->h - 1; r++)
                                for (int c = 1; c < in->w - 1; c++) {
                                    uint8_t v = g_at(in, r, c);
                                    if (v == bg) continue;
                                    int same_adj = 0, wall_adj = 0;
                                    for (int d = 0; d < 4; d++) {
                                        uint8_t nv = g_at(in, r + dr4[d], c + dc4[d]);
                                        if (nv == v) same_adj++;
                                        else if (nv != bg) wall_adj++;
                                    }
                                    if (same_adj == 0 && wall_adj == 0) is_dot[r * in->w + c] = 1;
                                }
                            int16_t q[MAX_CELLS];
                            uint8_t vis[MAX_CELLS]; memset(vis, 0, (size_t)(in->h * in->w));
                            int nd = conn8 ? 8 : 4;
                            const int *dr = conn8 ? dr8 : dr4, *dc = conn8 ? dc8 : dc4;
                            for (int k = 0; k < in->h * in->w; k++) {
                                if (!is_dot[k]) continue;
                                uint8_t col = in->c[k];
                                int qh = 0, qt = 0; q[qt++] = (int16_t)k; vis[k] = 1;
                                while (qh < qt) {
                                    int u = q[qh++], r = u / in->w, c = u % in->w;
                                    for (int d = 0; d < nd; d++) {
                                        int nr = r + dr[d], nc = c + dc[d];
                                        if (nr < 0 || nr >= in->h || nc < 0 || nc >= in->w) continue;
                                        int ni = nr * in->w + nc;
                                        if (!vis[ni] && cav[ni]) {
                                            vis[ni] = 1; out->c[ni] = col; q[qt++] = (int16_t)ni;
                                            if (ph == 0) changed++;
                                        }
                                    }
                                }
                            }
                        }
                    }
                    if (gs.valid && changed > 0) {
                        char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "seed_dot_flood(c%d,v%d)", conn8, cav_only);
                        check_and_record(T, &gs, 10, nm, 0, 0);
                    }
                } else {
                    for (int sc = 1; sc < 10; sc++) {
                        GridSet gs; gs.valid = 1; int changed = 0;
                        for (int ph = 0; ph < 2 && gs.valid; ph++) {
                            int cnt = (ph == 0) ? T->n_tr : T->n_te;
                            for (int i = 0; i < cnt; i++) {
                                const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                                Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                                uint8_t bg = g_bg(in, 0);
                                if (sc == bg) { gs.valid = 0; break; }
                                *out = *in;
                                uint8_t cav[MAX_CELLS];
                                if (cav_only) compute_cavity_mask(in, bg, cav);
                                else for (int k = 0; k < in->h * in->w; k++) cav[k] = (in->c[k] == bg) ? 1 : 0;
                                int16_t q[MAX_CELLS]; int qh = 0, qt = 0;
                                uint8_t vis[MAX_CELLS]; memset(vis, 0, sizeof(vis));
                                for (int k = 0; k < in->h * in->w; k++)
                                    if (in->c[k] == (uint8_t)sc) { q[qt++] = (int16_t)k; vis[k] = 1; }
                                int nd = conn8 ? 8 : 4;
                                const int *dr = conn8 ? dr8 : dr4, *dc = conn8 ? dc8 : dc4;
                                while (qh < qt) {
                                    int u = q[qh++], r = u / in->w, c = u % in->w;
                                    for (int d = 0; d < nd; d++) {
                                        int nr = r + dr[d], nc = c + dc[d];
                                        if (nr < 0 || nr >= in->h || nc < 0 || nc >= in->w) continue;
                                        int ni = nr * in->w + nc;
                                        if (!vis[ni] && cav[ni]) {
                                            vis[ni] = 1; out->c[ni] = (uint8_t)sc; q[qt++] = (int16_t)ni;
                                            if (ph == 0) changed++;
                                        }
                                    }
                                }
                            }
                        }
                        if (gs.valid && changed > 0) {
                            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "seed_col_flood(c%d,v%d,s%d)", conn8, cav_only, sc);
                            check_and_record(T, &gs, 10, nm, 0, 1);
                        }
                    }
                }
            }
        }
    }

    /* 4B.2: Exact 4-conn / 8-conn BFS shortest path between unique endpoint pair */
    int out_cols[10] = {0};
    for (int i = 0; i < T->n_tr; i++)
        for (int k = 0; k < T->tr_out[i].h * T->tr_out[i].w; k++) out_cols[T->tr_out[i].c[k]] = 1;
    for (int conn8 = 0; conn8 < 2; conn8++) {
        for (int c1 = 1; c1 < 10; c1++) {
            for (int c2 = c1; c2 < 10; c2++) {
                /* Verify unique pair (s, t) across all train & test */
                int s_tr[MAX_PAIRS], t_tr[MAX_PAIRS], s_te[MAX_TEST], t_te[MAX_TEST];
                int ok_ep = 1;
                for (int ph = 0; ph < 2 && ok_ep; ph++) {
                    int cnt = (ph == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt && ok_ep; i++) {
                        const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                        int n = in->h * in->w, p1 = -1, p2 = -1, k1 = 0, k2 = 0;
                        for (int k = 0; k < n; k++) {
                            if (c1 == c2) {
                                if (in->c[k] == (uint8_t)c1) { if (k1 == 0) p1 = k; else p2 = k; k1++; }
                            } else {
                                if (in->c[k] == (uint8_t)c1) { p1 = k; k1++; }
                                if (in->c[k] == (uint8_t)c2) { p2 = k; k2++; }
                            }
                        }
                        if (c1 == c2 ? (k1 != 2) : (k1 != 1 || k2 != 1)) { ok_ep = 0; break; }
                        if (ph == 0) { s_tr[i] = p1; t_tr[i] = p2; } else { s_te[i] = p1; t_te[i] = p2; }
                    }
                }
                if (!ok_ep) continue;
                int nd = conn8 ? 8 : 4;
                const int *dr = conn8 ? dr8 : dr4, *dc = conn8 ? dc8 : dc4;
                for (int draw = 0; draw < 10; draw++) {
                    if (!out_cols[draw]) continue;
                    GridSet gs; gs.valid = 1;
                    for (int ph = 0; ph < 2 && gs.valid; ph++) {
                        int cnt = (ph == 0) ? T->n_tr : T->n_te;
                        for (int i = 0; i < cnt && gs.valid; i++) {
                            const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                            Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                            uint8_t bg = g_bg(in, 0);
                            int st = (ph == 0) ? s_tr[i] : s_te[i];
                            int en = (ph == 0) ? t_tr[i] : t_te[i];
                            int16_t prev[MAX_CELLS], q[MAX_CELLS];
                            int n = in->h * in->w;
                            for (int k = 0; k < n; k++) prev[k] = -2;
                            prev[st] = -1;
                            int qh = 0, qt = 0; q[qt++] = (int16_t)st;
                            int reached = 0;
                            while (qh < qt) {
                                int u = q[qh++];
                                if (u == en) { reached = 1; break; }
                                int r = u / in->w, c = u % in->w;
                                for (int d = 0; d < nd; d++) {
                                    int nr = r + dr[d], nc = c + dc[d];
                                    if (nr < 0 || nr >= in->h || nc < 0 || nc >= in->w) continue;
                                    int ni = nr * in->w + nc;
                                    if (prev[ni] == -2 && (in->c[ni] == bg || ni == en)) {
                                        prev[ni] = (int16_t)u; q[qt++] = (int16_t)ni;
                                    }
                                }
                            }
                            if (!reached) { gs.valid = 0; break; }
                            *out = *in;
                            int cur = prev[en];
                            while (cur >= 0 && cur != st) { out->c[cur] = (uint8_t)draw; cur = prev[cur]; }
                        }
                    }
                    if (gs.valid) {
                        char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "bfs_path(c%d,%d-%d,d%d)", conn8, c1, c2, draw);
                        check_and_record(T, &gs, 11, nm, 0, 0);
                    }
                }
            }
        }
    }

    /* 4B.3: Diagonal billiard ray bounce from unique 1-px marker against non-bg walls & borders */
    static const int ddr[4] = {-1, -1, 1, 1}, ddc[4] = {-1, 1, -1, 1};
    for (int sc = 1; sc < 10; sc++) {
        int pos_tr[MAX_PAIRS], pos_te[MAX_TEST], ok_s = 1;
        for (int ph = 0; ph < 2 && ok_s; ph++) {
            int cnt = (ph == 0) ? T->n_tr : T->n_te;
            for (int i = 0; i < cnt && ok_s; i++) {
                const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                int p = -1, k = 0;
                for (int u = 0; u < in->h * in->w; u++) if (in->c[u] == (uint8_t)sc) { p = u; k++; }
                if (k != 1) { ok_s = 0; break; }
                if (ph == 0) pos_tr[i] = p; else pos_te[i] = p;
            }
        }
        if (!ok_s) continue;
        for (int di = 0; di < 4; di++) {
            GridSet gs; gs.valid = 1;
            for (int ph = 0; ph < 2; ph++) {
                int cnt = (ph == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt; i++) {
                    const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                    Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                    uint8_t bg = g_bg(in, 0);
                    *out = *in;
                    int p0 = (ph == 0) ? pos_tr[i] : pos_te[i];
                    int r = p0 / in->w, c = p0 % in->w;
                    int vr = ddr[di], vc = ddc[di];
                    for (int step = 0; step < in->h * in->w * 2; step++) {
                        int nr = r + vr, nc = c + vc;
                        if (nr < 0 || nr >= in->h) { vr = -vr; nr = r + vr; }
                        if (nc < 0 || nc >= in->w) { vc = -vc; nc = c + vc; }
                        if (nr < 0 || nr >= in->h || nc < 0 || nc >= in->w) break;
                        if (g_at(in, nr, nc) != bg && g_at(in, nr, nc) != (uint8_t)sc) {
                            int br = (r + vr >= 0 && r + vr < in->h && g_at(in, r + vr, c) != bg);
                            int bc = (c + vc >= 0 && c + vc < in->w && g_at(in, r, c + vc) != bg);
                            if (br) vr = -vr;
                            if (bc) vc = -vc;
                            if (!br && !bc) { vr = -vr; vc = -vc; }
                            nr = r + vr; nc = c + vc;
                            if (nr < 0 || nr >= in->h || nc < 0 || nc >= in->w) break;
                            if (g_at(in, nr, nc) != bg) break;
                        }
                        r = nr; c = nc;
                        g_set(out, r, c, (uint8_t)sc);
                    }
                }
            }
            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "diag_bounce(s%d,d%d)", sc, di);
            check_and_record(T, &gs, 11, nm, 0, 0);
        }
    }
}

/* 4C: Exact D4-closed single 3x3 or 2x2 sub-patch rewrite rule (P -> Q) induction */
static void try_wave4_subpatch_rewrite(Task *T, const GridSet *base) {
    if (!T->all_same_dim || T->n_tr < 2) return;
    for (int sz = 2; sz <= 3; sz++) {
        if (now_ms() >= T->deadline_ms) return;
        const Grid *in0 = &base->tr[0], *out0 = &T->tr_out[0];
        if (in0->h < sz || in0->w < sz) continue;
        /* Collect up to 6 distinct changed sz x sz windows from train[0] as candidate rules P->Q */
        Grid P_c[6], Q_c[6]; int n_cand = 0;
        for (int r = 0; r <= in0->h - sz && n_cand < 6; r++) {
            for (int c = 0; c <= in0->w - sz && n_cand < 6; c++) {
                int diff = 0;
                for (int dr = 0; dr < sz; dr++)
                    for (int dc = 0; dc < sz; dc++)
                        if (g_at(in0, r + dr, c + dc) != g_at(out0, r + dr, c + dc)) diff++;
                if (diff == 0) continue;
                Grid P, Q; P.h = P.w = Q.h = Q.w = sz;
                for (int dr = 0; dr < sz; dr++)
                    for (int dc = 0; dc < sz; dc++) {
                        g_set(&P, dr, dc, g_at(in0, r + dr, c + dc));
                        g_set(&Q, dr, dc, g_at(out0, r + dr, c + dc));
                    }
                int dup = 0;
                for (int u = 0; u < n_cand; u++) if (g_eq(&P_c[u], &P) && g_eq(&Q_c[u], &Q)) { dup = 1; break; }
                if (!dup) { P_c[n_cand] = P; Q_c[n_cand] = Q; n_cand++; }
            }
        }
        for (int ci = 0; ci < n_cand; ci++) {
            for (int use_d4 = 0; use_d4 < 2; use_d4++) {
                int n_or = use_d4 ? 8 : 1;
                Grid Po[8], Qo[8];
                for (int d = 0; d < n_or; d++) { g_d4(&P_c[ci], &Po[d], d); g_d4(&Q_c[ci], &Qo[d], d); }
                GridSet gs; gs.valid = 1;
                int fires_tr = 0;
                for (int ph = 0; ph < 2 && gs.valid; ph++) {
                    int cnt = (ph == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt; i++) {
                        const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                        Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                        *out = *in;
                        for (int r = 0; r <= in->h - sz; r++) {
                            for (int c = 0; c <= in->w - sz; c++) {
                                for (int d = 0; d < n_or; d++) {
                                    int m = 1;
                                    for (int dr = 0; dr < sz && m; dr++)
                                        for (int dc = 0; dc < sz && m; dc++)
                                            if (g_at(in, r + dr, c + dc) != g_at(&Po[d], dr, dc)) m = 0;
                                    if (m) {
                                        for (int dr = 0; dr < sz; dr++)
                                            for (int dc = 0; dc < sz; dc++)
                                                if (g_at(&Po[d], dr, dc) != g_at(&Qo[d], dr, dc))
                                                    g_set(out, r + dr, c + dc, g_at(&Qo[d], dr, dc));
                                        if (ph == 0) fires_tr++;
                                        break;
                                    }
                                }
                            }
                        }
                    }
                }
                if (gs.valid && fires_tr >= 2) {
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "patch_rw(%dx%d,d4=%d)", sz, sz, use_d4);
                    check_and_record(T, &gs, 11 + use_d4, nm, 0, 0);
                }
            }
        }
    }
}

/* 4D: Hollow rectangular frame interior transforms & border pad/strip */
static void try_wave4_frames_and_borders(Task *T, const GridSet *base) {
    /* Strip k=1..2 uniform border ring */
    for (int k = 1; k <= 2; k++) {
        GridSet gs; gs.valid = 1;
        for (int ph = 0; ph < 2 && gs.valid; ph++) {
            int cnt = (ph == 0) ? T->n_tr : T->n_te;
            for (int i = 0; i < cnt; i++) {
                const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                if (in->h <= 2 * k || in->w <= 2 * k) { gs.valid = 0; break; }
                op_crop_bbox(in, out, k, k, in->h - 1 - k, in->w - 1 - k);
            }
        }
        if (gs.valid) {
            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "strip_border(%d)", k);
            check_and_record(T, &gs, 7, nm, 1, 1);
        }
    }
    /* Pad by k=1..2 uniform color ring */
    for (int k = 1; k <= 2; k++) {
        int dim_ok = 1;
        for (int i = 0; i < T->n_tr; i++)
            if (base->tr[i].h + 2 * k != T->tr_out[i].h || base->tr[i].w + 2 * k != T->tr_out[i].w) dim_ok = 0;
        if (!dim_ok) continue;
        for (int col = 0; col < 10; col++) {
            GridSet gs; gs.valid = 1;
            for (int ph = 0; ph < 2 && gs.valid; ph++) {
                int cnt = (ph == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt; i++) {
                    const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                    Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                    if (in->h + 2 * k > MAX_DIM || in->w + 2 * k > MAX_DIM) { gs.valid = 0; break; }
                    g_fill(out, in->h + 2 * k, in->w + 2 * k, (uint8_t)col);
                    for (int r = 0; r < in->h; r++)
                        for (int c = 0; c < in->w; c++)
                            g_set(out, r + k, c + k, g_at(in, r, c));
                }
            }
            if (gs.valid) {
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "pad_border(%d,%d)", k, col);
                check_and_record(T, &gs, 8, nm, 0, 0);
            }
        }
    }
    /* Crop interior of largest hollow rectangular frame */
    for (int pmode = 0; pmode <= 2; pmode += 2) {
        GridSet gs; gs.valid = 1;
        for (int ph = 0; ph < 2 && gs.valid; ph++) {
            int cnt = (ph == 0) ? T->n_tr : T->n_te;
            for (int i = 0; i < cnt; i++) {
                const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                uint8_t bg = g_bg(in, 0);
                ObjList ol; extract_objects(in, bg, pmode, &ol);
                int best = -1, ba = -1;
                for (int j = 0; j < ol.n; j++) {
                    const Obj *o = &ol.o[j];
                    if (o->is_hollow_frame && o->bh >= 3 && o->bw >= 3 && o->barea > ba) { ba = o->barea; best = j; }
                }
                if (best < 0) { gs.valid = 0; break; }
                const Obj *o = &ol.o[best];
                op_crop_bbox(in, out, o->r0 + 1, o->c0 + 1, o->r1 - 1, o->c1 - 1);
            }
        }
        if (gs.valid) {
            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "crop_frame_inner(%d)", pmode);
            check_and_record(T, &gs, 9, nm, 1, 1);
        }
    }
}

/* 4E: Co-evolving (parser, 2-step sequential object action) FairlySymbolic-style beam */
static int apply_obj_step(const Grid *in, Grid *out, int bg_mode, int pmode, int sel, int act, uint8_t act_col) {
    uint8_t bg = g_bg(in, bg_mode);
    ObjList ol; extract_objects(in, bg, pmode, &ol);
    if (ol.n == 0) return 0;
    int max_a = -1, min_a = 1000000;
    for (int j = 0; j < ol.n; j++) {
        if (ol.o[j].area > max_a) max_a = ol.o[j].area;
        if (ol.o[j].area < min_a) min_a = ol.o[j].area;
    }
    *out = *in;
    int touched = 0;
    for (int j = 0; j < ol.n; j++) {
        const Obj *o = &ol.o[j];
        int match = 0;
        if (sel == 0) match = 1;
        else if (sel == 1) match = (o->area == max_a);
        else if (sel == 2) match = (o->area == min_a);
        else if (sel == 3) match = (o->area == 1);
        else if (sel == 4) match = (o->area > 1);
        else if (sel == 5) match = o->touches_border;
        else if (sel == 6) match = !o->touches_border;
        else if (sel == 7) match = o->is_rect;
        else if (sel == 8) match = !o->is_rect;
        else if (sel == 9) match = (o->n_holes > 0);
        else if (sel == 10) match = (o->shape_freq_d4 == 1);
        else if (sel == 11) match = (o->shape_freq_d4 > 1);
        else if (sel == 12) match = o->is_square;
        else if (sel == 13) match = o->is_hollow_frame;
        if (!match) continue;
        touched = 1;
        if (act == 0) { /* delete */
            for (int q = 0; q < o->cell_len; q++) out->c[ol.cells[o->cell_off + q]] = bg;
        } else if (act == 1) { /* recolor */
            for (int q = 0; q < o->cell_len; q++) out->c[ol.cells[o->cell_off + q]] = act_col;
        } else if (act == 2) { /* fill bbox */
            for (int r = o->r0; r <= o->r1; r++)
                for (int c = o->c0; c <= o->c1; c++) g_set(out, r, c, act_col);
        } else if (act == 3) { /* fill bbox bg cells only */
            for (int r = o->r0; r <= o->r1; r++)
                for (int c = o->c0; c <= o->c1; c++) if (g_at(in, r, c) == bg) g_set(out, r, c, act_col);
        } else if (act == 4) { /* hollow interior */
            for (int r = o->r0 + 1; r < o->r1; r++)
                for (int c = o->c0 + 1; c < o->c1; c++)
                    if (ol.owner[r * in->w + c] == j) g_set(out, r, c, bg);
        } else if (act == 5) { /* 4-conn outline around obj */
            static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
            for (int q = 0; q < o->cell_len; q++) {
                int idx = ol.cells[o->cell_off + q], r = idx / in->w, c = idx % in->w;
                for (int d = 0; d < 4; d++) {
                    int nr = r + dr4[d], nc = c + dc4[d];
                    if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w && g_at(in, nr, nc) == bg)
                        g_set(out, nr, nc, act_col);
                }
            }
        } else if (act == 6 || act == 7) { /* in-place bbox flip h / v */
            for (int r = o->r0; r <= o->r1; r++)
                for (int c = o->c0; c <= o->c1; c++) {
                    int sr = (act == 6) ? r : (o->r0 + o->r1 - r);
                    int sc = (act == 6) ? (o->c0 + o->c1 - c) : c;
                    g_set(out, r, c, g_at(in, sr, sc));
                }
        }
    }
    return touched;
}

static int score_obj_iou_fast(const Task *T, const GridSet *gs) {
    /* FairlySymbolic-inspired composite fitness: pixel Hamming + fg-IoU + color-hist L1 (lower=better) */
    int tot = 0;
    for (int i = 0; i < T->n_tr; i++) {
        const Grid *p = &gs->tr[i], *q = &T->tr_out[i];
        if (p->h != q->h || p->w != q->w) return 10000;
        int n = p->h * p->w, diff = 0, inter = 0, uni = 0;
        int hp[10] = {0}, hq[10] = {0};
        uint8_t bg = g_bg(q, 0);
        for (int k = 0; k < n; k++) {
            uint8_t vp = p->c[k], vq = q->c[k];
            hp[vp]++; hq[vq]++;
            if (vp != vq) diff++;
            int fp = (vp != bg), fq = (vq != bg);
            if (fp && fq) inter++;
            if (fp || fq) uni++;
        }
        int hl1 = 0;
        for (int c = 0; c < 10; c++) hl1 += abs(hp[c] - hq[c]);
        int px_term = (diff * 600) / (n > 0 ? n : 1);
        int iou_term = (uni > 0) ? (((uni - inter) * 250) / uni) : 0;
        int hist_term = (hl1 * 150) / (2 * (n > 0 ? n : 1));
        tot += px_term + iou_term + hist_term;
    }
    return tot / (T->n_tr > 0 ? T->n_tr : 1);
}

static void try_wave4_coevolve_obj_2step(Task *T, const GridSet *base) {
    if (!T->all_same_dim || T->n_sols > 0 || now_ms() >= T->deadline_ms) return;
    /* Collect top output colors occurring across train outputs (at most 4 to stay fast) */
    int cfreq[10] = {0};
    for (int i = 0; i < T->n_tr; i++) {
        uint8_t bg = g_bg(&T->tr_out[i], 0);
        for (int k = 0; k < T->tr_out[i].h * T->tr_out[i].w; k++)
            if (T->tr_out[i].c[k] != bg) cfreq[T->tr_out[i].c[k]]++;
    }
    uint8_t top_c[5]; int nc = 0;
    for (int t = 0; t < 4; t++) {
        int b = -1, bf = 0;
        for (int c = 0; c < 10; c++) if (cfreq[c] > bf) { bf = cfreq[c]; b = c; }
        if (b < 0) break;
        top_c[nc++] = (uint8_t)b;
        cfreq[b] = 0;
    }
    if (nc == 0) top_c[nc++] = 1;

    typedef struct { GridSet gs; uint64_t h; int sc; int bgm; int pm; int sel; int act; uint8_t col; } ObjNode;
    #define OBJ_BEAM 10
    ObjNode *top = (ObjNode *)calloc(OBJ_BEAM + 1, sizeof(ObjNode));
    if (!top) return;
    int nt = 0;
    int base_sc = score_obj_iou_fast(T, base);
    uint64_t h0 = gs_hash_train(base, T->n_tr);

    static const int bgms[2] = {0, 3};
    static const int pms[3] = {0, 1, 2};
    for (int bi = 0; bi < 2 && T->n_sols == 0; bi++) {
        for (int pi = 0; pi < 3 && T->n_sols == 0; pi++) {
            if (now_ms() >= T->deadline_ms) break;
            for (int sel = 0; sel < 14 && T->n_sols == 0; sel++) {
                for (int act = 0; act < 8; act++) {
                    int n_col = (act == 1 || act == 2 || act == 3 || act == 5) ? nc : 1;
                    for (int ci = 0; ci < n_col; ci++) {
                        uint8_t col = top_c[ci];
                        GridSet gs; gs.valid = 1;
                        int ok = 1;
                        for (int i = 0; i < T->n_tr && ok; i++)
                            ok = apply_obj_step(&base->tr[i], &gs.tr[i], bgms[bi], pms[pi], sel, act, col);
                        for (int i = 0; i < T->n_te && ok; i++)
                            apply_obj_step(&base->te[i], &gs.te[i], bgms[bi], pms[pi], sel, act, col);
                        if (!ok) continue;
                        uint64_t hv = gs_hash_train(&gs, T->n_tr);
                        if (hv == h0) continue;
                        int sc = score_obj_iou_fast(T, &gs);
                        if (sc == 0) {
                            char nm[NAME_STRIDE];
                            snprintf(nm, NAME_STRIDE, "coevo1(b%d,p%d,s%d,a%d,c%d)", bgms[bi], pms[pi], sel, act, col);
                            check_and_record(T, &gs, 10, nm, 0, 0);
                            continue;
                        }
                        /* Keep strictly improving diverse intermediate states for step-2 co-evolution */
                        if (sc >= base_sc) continue;
                        int dup = 0;
                        for (int u = 0; u < nt; u++) if (top[u].h == hv) { dup = 1; break; }
                        if (dup) continue;
                        if (nt < OBJ_BEAM || sc < top[nt - 1].sc) {
                            int pos = (nt < OBJ_BEAM) ? nt++ : (OBJ_BEAM - 1);
                            top[pos].gs = gs; top[pos].h = hv; top[pos].sc = sc;
                            top[pos].bgm = bgms[bi]; top[pos].pm = pms[pi];
                            top[pos].sel = sel; top[pos].act = act; top[pos].col = col;
                            while (pos > 0 && top[pos].sc < top[pos - 1].sc) {
                                ObjNode tmp = top[pos]; top[pos] = top[pos - 1]; top[pos - 1] = tmp;
                                pos--;
                            }
                        }
                    }
                }
            }
        }
    }

    /* Step-2 sequential object refinement + inductive object/CA completion */
    for (int ti = 0; ti < nt && T->n_sols == 0; ti++) {
        if (now_ms() >= T->deadline_ms) break;
        const ObjNode *on = &top[ti];
        char pfx[64];
        snprintf(pfx, 64, "co1(s%d,a%d)|", on->sel, on->act);
        try_obj_recolor_and_rel(T, &on->gs, 10, pfx);
        if (T->n_sols > 0) break;
        for (int sel2 = 0; sel2 < 14 && T->n_sols == 0; sel2++) {
            for (int act2 = 0; act2 < 8 && T->n_sols == 0; act2++) {
                int n_col = (act2 == 1 || act2 == 2 || act2 == 3 || act2 == 5) ? nc : 1;
                for (int ci = 0; ci < n_col; ci++) {
                    uint8_t col2 = top_c[ci];
                    GridSet gs2; gs2.valid = 1;
                    int ok = 1;
                    for (int i = 0; i < T->n_tr && ok; i++)
                        ok = apply_obj_step(&on->gs.tr[i], &gs2.tr[i], on->bgm, on->pm, sel2, act2, col2);
                    if (!ok) continue;
                    int eq = 1;
                    for (int i = 0; i < T->n_tr && eq; i++) if (!g_eq(&gs2.tr[i], &T->tr_out[i])) eq = 0;
                    if (eq) {
                        for (int i = 0; i < T->n_te; i++)
                            apply_obj_step(&on->gs.te[i], &gs2.te[i], on->bgm, on->pm, sel2, act2, col2);
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "coevo2(s%d,a%d,c%d|s%d,a%d,c%d)", on->sel, on->act, on->col, sel2, act2, col2);
                        task_record(T, gs2.te, 13, nm);
                        break;
                    }
                }
            }
        }
    }
    free(top);
    #undef OBJ_BEAM
}

/* 4F: Color-polymorphic & full-window D4 sub-patch / object-bbox rewrite induction */
static void try_wave4_poly_patch_and_obj_rewrite(Task *T, const GridSet *base) {
    if (!T->all_same_dim || T->n_tr < 2 || now_ms() >= T->deadline_ms) return;
    /* (a) Color-polymorphic 2x2 and 3x3 binary-mask rewrite (any single fg col c -> c or fixed out_col) */
    for (int sz = 2; sz <= 3; sz++) {
        const Grid *in0 = &base->tr[0], *out0 = &T->tr_out[0];
        if (in0->h < sz || in0->w < sz) continue;
        uint8_t bg0 = g_bg(in0, 0);
        uint8_t pmask_list[12][9], qmask_list[12][9];
        int n_cand = 0;
        for (int r = 0; r <= in0->h - sz && n_cand < 12; r++) {
            for (int c = 0; c <= in0->w - sz && n_cand < 12; c++) {
                int diff = 0, fg = -1, ok_mono = 1, new_c = -1;
                for (int dr = 0; dr < sz && ok_mono; dr++)
                    for (int dc = 0; dc < sz && ok_mono; dc++) {
                        uint8_t vi = g_at(in0, r + dr, c + dc), vo = g_at(out0, r + dr, c + dc);
                        if (vi != bg0) { if (fg < 0) fg = vi; else if (fg != vi) ok_mono = 0; }
                        if (vi != vo) { diff++; if (vo != bg0 && vo != fg) { if (new_c < 0) new_c = vo; else if (new_c != vo) ok_mono = 0; } }
                    }
                if (!ok_mono || diff == 0 || fg < 0) continue;
                uint8_t pm[9] = {0}, qm[9] = {0};
                for (int dr = 0; dr < sz; dr++)
                    for (int dc = 0; dc < sz; dc++) {
                        uint8_t vi = g_at(in0, r + dr, c + dc), vo = g_at(out0, r + dr, c + dc);
                        pm[dr * sz + dc] = (vi == bg0) ? 0 : 1;
                        qm[dr * sz + dc] = (vo == bg0) ? 0 : (vo == fg ? 1 : (uint8_t)(10 + vo));
                    }
                int dup = 0;
                for (int u = 0; u < n_cand; u++)
                    if (memcmp(pmask_list[u], pm, (size_t)(sz * sz)) == 0 && memcmp(qmask_list[u], qm, (size_t)(sz * sz)) == 0) { dup = 1; break; }
                if (!dup) { memcpy(pmask_list[n_cand], pm, 9); memcpy(qmask_list[n_cand], qm, 9); n_cand++; }
            }
        }
        for (int ci = 0; ci < n_cand; ci++) {
            GridSet gs; gs.valid = 1; int fires_tr = 0;
            Grid P0, Q0, Po[8], Qo[8]; P0.h = P0.w = Q0.h = Q0.w = sz;
            for (int k = 0; k < sz * sz; k++) { P0.c[k] = pmask_list[ci][k]; Q0.c[k] = qmask_list[ci][k]; }
            for (int d = 0; d < 8; d++) { g_d4(&P0, &Po[d], d); g_d4(&Q0, &Qo[d], d); }
            for (int ph = 0; ph < 2 && gs.valid; ph++) {
                int cnt = (ph == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt; i++) {
                    const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                    Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                    uint8_t bg = g_bg(in, 0);
                    *out = *in;
                    for (int r = 0; r <= in->h - sz; r++)
                        for (int c = 0; c <= in->w - sz; c++) {
                            int fg = -1, mono = 1;
                            for (int dr = 0; dr < sz && mono; dr++)
                                for (int dc = 0; dc < sz && mono; dc++) {
                                    uint8_t v = g_at(in, r + dr, c + dc);
                                    if (v != bg) { if (fg < 0) fg = v; else if (fg != v) mono = 0; }
                                }
                            if (!mono || fg < 0) continue;
                            for (int d = 0; d < 8; d++) {
                                int m = 1;
                                for (int dr = 0; dr < sz && m; dr++)
                                    for (int dc = 0; dc < sz && m; dc++)
                                        if (((g_at(in, r + dr, c + dc) != bg) ? 1 : 0) != g_at(&Po[d], dr, dc)) m = 0;
                                if (m) {
                                    for (int dr = 0; dr < sz; dr++)
                                        for (int dc = 0; dc < sz; dc++) {
                                            uint8_t qv = g_at(&Qo[d], dr, dc), pv = g_at(&Po[d], dr, dc);
                                            if (qv == pv) continue;
                                            uint8_t nv = (qv == 0) ? bg : (qv == 1 ? (uint8_t)fg : (uint8_t)(qv - 10));
                                            g_set(out, r + dr, c + dc, nv);
                                        }
                                    if (ph == 0) fires_tr++;
                                    break;
                                }
                            }
                        }
                }
            }
            if (gs.valid && fires_tr >= 2) {
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "poly_patch(%dx%d,d4)", sz, sz);
                check_and_record(T, &gs, 12, nm, 0, 0);
            }
        }
    }

    /* (b) Single-object centered P->Q replacement (pad 0 or 1, up to 5x5) e.g. dot->cross, box->plus */
    for (int pad = 0; pad <= 1; pad++) {
        for (int pmode = 0; pmode <= 2; pmode += 2) {
            const Grid *in0 = &base->tr[0], *out0 = &T->tr_out[0];
            uint8_t bg0 = g_bg(in0, 0);
            ObjList ol0; extract_objects(in0, bg0, pmode, &ol0);
            if (ol0.n < 2 || ol0.n > 40) continue;
            for (int j = 0; j < ol0.n && j < 8; j++) {
                const Obj *o = &ol0.o[j];
                int r0 = o->r0 - pad, c0 = o->c0 - pad, r1 = o->r1 + pad, c1 = o->c1 + pad;
                int bh = r1 - r0 + 1, bw = c1 - c0 + 1;
                if (bh < 2 || bw < 2 || bh > 5 || bw > 5) continue;
                if (r0 < 0 || c0 < 0 || r1 >= in0->h || c1 >= in0->w) continue;
                int diff = 0;
                for (int r = r0; r <= r1; r++)
                    for (int c = c0; c <= c1; c++)
                        if (g_at(in0, r, c) != g_at(out0, r, c)) diff++;
                if (diff == 0) continue;
                Grid stamp; stamp.h = bh; stamp.w = bw;
                for (int r = 0; r < bh; r++)
                    for (int c = 0; c < bw; c++)
                        g_set(&stamp, r, c, g_at(out0, r0 + r, c0 + c));
                uint64_t target_h = o->h_exact;
                uint8_t target_col = o->color;
                for (int any_col = 0; any_col < 2; any_col++) {
                    GridSet gs; gs.valid = 1; int fires = 0;
                    for (int ph = 0; ph < 2; ph++) {
                        int cnt = (ph == 0) ? T->n_tr : T->n_te;
                        for (int i = 0; i < cnt; i++) {
                            const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                            Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                            uint8_t bg = g_bg(in, 0);
                            *out = *in;
                            ObjList ol; extract_objects(in, bg, pmode, &ol);
                            for (int u = 0; u < ol.n; u++) {
                                const Obj *ou = &ol.o[u];
                                if (ou->h_exact != target_h) continue;
                                if (!any_col && ou->color != target_col) continue;
                                if (ph == 0) fires++;
                                for (int r = 0; r < bh; r++)
                                    for (int c = 0; c < bw; c++) {
                                        int gr = ou->r0 - pad + r, gc = ou->c0 - pad + c;
                                        if (gr < 0 || gr >= in->h || gc < 0 || gc >= in->w) continue;
                                        uint8_t sv = g_at(&stamp, r, c);
                                        if (any_col && sv == target_col) sv = ou->color;
                                        if (sv != bg || (r >= pad && r < bh - pad && c >= pad && c < bw - pad))
                                            g_set(out, gr, gc, sv);
                                    }
                            }
                        }
                    }
                    if (fires >= 2) {
                        char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "obj_stamp_rw(p%d,m%d,ac%d)", pad, pmode, any_col);
                        check_and_record(T, &gs, 11 + any_col, nm, 0, 0);
                    }
                }
            }
        }
    }
}

/* 4G: 45-deg diagonal connect, row/col convex hull fill, and 2-px segment extension */
static void try_wave4_lines_hull_and_sym(Task *T, const GridSet *base) {
    if (now_ms() >= T->deadline_ms) return;
    if (T->all_same_dim) {
        /* 4G.1: Per-color horizontal / vertical / both convex hull span fill */
        int out_cols[10] = {0};
        for (int i = 0; i < T->n_tr; i++)
            for (int k = 0; k < T->tr_out[i].h * T->tr_out[i].w; k++) out_cols[T->tr_out[i].c[k]] = 1;
        for (int axis = 0; axis < 3; axis++) { /* 0=row, 1=col, 2=both */
            for (int fcol = -1; fcol < 10; fcol++) { /* -1 = own endpoint color */
                if (fcol >= 0 && !out_cols[fcol]) continue;
                GridSet gs; gs.valid = 1; int chg = 0;
                for (int ph = 0; ph < 2; ph++) {
                    int cnt = (ph == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt; i++) {
                        const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                        Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                        uint8_t bg = g_bg(in, 0);
                        *out = *in;
                        for (int col = 0; col < 10; col++) {
                            if (col == bg) continue;
                            uint8_t paint = (fcol < 0) ? (uint8_t)col : (uint8_t)fcol;
                            if (axis == 0 || axis == 2) {
                                for (int r = 0; r < in->h; r++) {
                                    int c0 = -1, c1 = -1;
                                    for (int c = 0; c < in->w; c++)
                                        if (g_at(in, r, c) == col) { if (c0 < 0) c0 = c; c1 = c; }
                                    if (c0 >= 0 && c1 > c0 + 1)
                                        for (int c = c0 + 1; c < c1; c++)
                                            if (g_at(in, r, c) == bg) { g_set(out, r, c, paint); if (ph == 0) chg++; }
                                }
                            }
                            if (axis == 1 || axis == 2) {
                                for (int c = 0; c < in->w; c++) {
                                    int r0 = -1, r1 = -1;
                                    for (int r = 0; r < in->h; r++)
                                        if (g_at(in, r, c) == col) { if (r0 < 0) r0 = r; r1 = r; }
                                    if (r0 >= 0 && r1 > r0 + 1)
                                        for (int r = r0 + 1; r < r1; r++)
                                            if (g_at(in, r, c) == bg) { g_set(out, r, c, paint); if (ph == 0) chg++; }
                                }
                            }
                        }
                    }
                }
                if (chg > 0) {
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "rc_hull(a%d,c%d)", axis, fcol);
                    check_and_record(T, &gs, 8, nm, 0, 0);
                }
            }
        }

        /* 4G.2: Connect same-color pairs aligned on 45-degree diagonals (plus optional H/V) */
        for (int incl_hv = 0; incl_hv < 2; incl_hv++) {
            for (int fcol = -1; fcol < 10; fcol++) {
                if (fcol >= 0 && !out_cols[fcol]) continue;
                GridSet gs; gs.valid = 1; int chg = 0;
                for (int ph = 0; ph < 2; ph++) {
                    int cnt = (ph == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt; i++) {
                        const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                        Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                        uint8_t bg = g_bg(in, 0);
                        *out = *in;
                        for (int r = 0; r < in->h; r++)
                            for (int c = 0; c < in->w; c++) {
                                uint8_t v = g_at(in, r, c);
                                if (v == bg) continue;
                                uint8_t paint = (fcol < 0) ? v : (uint8_t)fcol;
                                static const int dr[4] = {1, 1, 0, 1}, dc[4] = {1, -1, 1, 0};
                                int nd = incl_hv ? 4 : 2;
                                for (int d = 0; d < nd; d++) {
                                    int nr = r + dr[d], nc = c + dc[d], steps = 0;
                                    while (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w && g_at(in, nr, nc) == bg) {
                                        nr += dr[d]; nc += dc[d]; steps++;
                                    }
                                    if (steps > 0 && nr >= 0 && nr < in->h && nc >= 0 && nc < in->w && g_at(in, nr, nc) == v) {
                                        int pr = r + dr[d], pc = c + dc[d];
                                        for (int s = 0; s < steps; s++, pr += dr[d], pc += dc[d]) {
                                            g_set(out, pr, pc, paint);
                                            if (ph == 0) chg++;
                                        }
                                    }
                                }
                            }
                    }
                }
                if (chg > 0) {
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "diag_conn(hv%d,c%d)", incl_hv, fcol);
                    check_and_record(T, &gs, 9, nm, 0, 0);
                }
            }
        }

        /* 4G.3: D4 orbit background symmetry completion (fill bg from unique non-bg in orbit!) */
        for (int sm = 0; sm < 6; sm++) { /* 0:H, 1:V, 2:HV, 3:D1, 4:D2, 5:R4 */
            GridSet gs; gs.valid = 1; int chg = 0;
            for (int ph = 0; ph < 2 && gs.valid; ph++) {
                int cnt = (ph == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt; i++) {
                    const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                    Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                    if (sm >= 3 && in->h != in->w) { gs.valid = 0; break; }
                    uint8_t bg = g_bg(in, 0);
                    *out = *in;
                    int h = in->h, w = in->w;
                    for (int r = 0; r < h; r++)
                        for (int c = 0; c < w; c++) {
                            if (g_at(in, r, c) != bg) continue;
                            uint8_t found = bg; int conflict = 0;
                            int pts_r[4], pts_c[4], np = 0;
                            if (sm == 0) { pts_r[np] = r; pts_c[np++] = w - 1 - c; }
                            else if (sm == 1) { pts_r[np] = h - 1 - r; pts_c[np++] = c; }
                            else if (sm == 2) {
                                pts_r[np] = r; pts_c[np++] = w - 1 - c;
                                pts_r[np] = h - 1 - r; pts_c[np++] = c;
                                pts_r[np] = h - 1 - r; pts_c[np++] = w - 1 - c;
                            } else if (sm == 3) { pts_r[np] = c; pts_c[np++] = r; }
                            else if (sm == 4) { pts_r[np] = w - 1 - c; pts_c[np++] = h - 1 - r; }
                            else {
                                pts_r[np] = c; pts_c[np++] = h - 1 - r;
                                pts_r[np] = h - 1 - r; pts_c[np++] = w - 1 - c;
                                pts_r[np] = w - 1 - c; pts_c[np++] = r;
                            }
                            for (int u = 0; u < np; u++) {
                                uint8_t v = g_at(in, pts_r[u], pts_c[u]);
                                if (v != bg) {
                                    if (found == bg) found = v;
                                    else if (found != v) conflict = 1;
                                }
                            }
                            if (!conflict && found != bg) { g_set(out, r, c, found); if (ph == 0) chg++; }
                        }
                }
            }
            if (gs.valid && chg > 0) {
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "sym_orbit_fill(%d)", sm);
                check_and_record(T, &gs, 7, nm, 0, 0);
            }
        }

        /* 4G.4: Stamp unique multi-cell sprite onto every 1-px isolated marker (same anchor color or center!) */
        for (int pmode = 2; pmode <= 3; pmode++) {
            for (int del_sprite = 0; del_sprite < 2; del_sprite++) {
                GridSet gs; gs.valid = 1; int stamped = 0;
                for (int ph = 0; ph < 2 && gs.valid; ph++) {
                    int cnt = (ph == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt && gs.valid; i++) {
                        const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                        Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                        uint8_t bg = g_bg(in, 0);
                        ObjList ol; extract_objects(in, bg, pmode, &ol);
                        int sp = -1, n_big = 0, n_dot = 0;
                        for (int j = 0; j < ol.n; j++) {
                            if (ol.o[j].area >= 2) { sp = j; n_big++; }
                            else n_dot++;
                        }
                        if (n_big != 1 || n_dot < 1) { gs.valid = 0; break; }
                        const Obj *so = &ol.o[sp];
                        if (so->bh > 7 || so->bw > 7) { gs.valid = 0; break; }
                        *out = *in;
                        if (del_sprite) {
                            for (int q = 0; q < so->cell_len; q++) out->c[ol.cells[so->cell_off + q]] = bg;
                        }
                        int cr = (so->r0 + so->r1) / 2, cc = (so->c0 + so->c1) / 2;
                        for (int j = 0; j < ol.n; j++) {
                            if (j == sp) continue;
                            const Obj *dot = &ol.o[j];
                            int ar = cr, ac = cc, anc_cnt = 0;
                            for (int q = 0; q < so->cell_len; q++) {
                                int idx = ol.cells[so->cell_off + q];
                                if (in->c[idx] == dot->color) { ar = idx / in->w; ac = idx % in->w; anc_cnt++; }
                            }
                            if (anc_cnt != 1) { ar = cr; ac = cc; }
                            for (int q = 0; q < so->cell_len; q++) {
                                int idx = ol.cells[so->cell_off + q];
                                int sr = idx / in->w, sc = idx % in->w;
                                int gr = dot->r0 + (sr - ar), gc = dot->c0 + (sc - ac);
                                if (gr >= 0 && gr < in->h && gc >= 0 && gc < in->w) {
                                    g_set(out, gr, gc, in->c[idx]);
                                    if (ph == 0) stamped++;
                                }
                            }
                        }
                    }
                }
                if (gs.valid && stamped > 0) {
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "sprite_on_dots(p%d,d%d)", pmode, del_sprite);
                    check_and_record(T, &gs, 10, nm, 0, 0);
                }
            }
        }
    }

    /* 4H: Majority-voted clean repeating tile extraction when output is strictly smaller */
    if (!T->all_same_dim && T->all_out_same && T->out_h0 >= 2 && T->out_w0 >= 2 && T->out_h0 <= 12 && T->out_w0 <= 12) {
        int ph_t = T->out_h0, pw_t = T->out_w0;
        int ok_sz = 1;
        for (int i = 0; i < T->n_tr; i++)
            if (base->tr[i].h < ph_t * 2 && base->tr[i].w < pw_t * 2) ok_sz = 0;
        if (ok_sz) {
            GridSet gs; gs.valid = 1;
            for (int ph = 0; ph < 2; ph++) {
                int cnt = (ph == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt; i++) {
                    const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                    Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                    out->h = ph_t; out->w = pw_t;
                    for (int r = 0; r < ph_t; r++)
                        for (int c = 0; c < pw_t; c++) {
                            int vcnt[10] = {0};
                            for (int rr = r; rr < in->h; rr += ph_t)
                                for (int cc = c; cc < in->w; cc += pw_t)
                                    vcnt[g_at(in, rr, cc)]++;
                            int bc = 0;
                            for (int col = 1; col < 10; col++) if (vcnt[col] > vcnt[bc]) bc = col;
                            g_set(out, r, c, (uint8_t)bc);
                        }
                }
            }
            check_and_record(T, &gs, 10, "period_maj_tile", 0, 0);
        }
    }
}

/* 4I: Stop-at-wall orthogonal/diagonal rays, sparse 2D modulo-tile & diagonal stripe completion,
 *     and D4-aligned 2-panel overlay/AND/OR/XOR */
static void try_wave4_rays_and_periodic_extrap(Task *T, const GridSet *base) {
    if (now_ms() >= T->deadline_ms) return;
    if (T->all_same_dim) {
        static const int masks[6] = {0x01, 0x02, 0x04, 0x08, 0x0F, 0xF0};
        int out_cols[10] = {0};
        for (int i = 0; i < T->n_tr; i++)
            for (int k = 0; k < T->tr_out[i].h * T->tr_out[i].w; k++) out_cols[T->tr_out[i].c[k]] = 1;
        /* Stop-at-wall rays (for src_col painting src_col or draw_col) */
        for (int sc = 1; sc < 10; sc++) {
            int present = 1;
            for (int i = 0; i < T->n_tr; i++) {
                int f = 0;
                for (int k = 0; k < base->tr[i].h * base->tr[i].w; k++) if (base->tr[i].c[k] == sc) { f = 1; break; }
                if (!f) { present = 0; break; }
            }
            if (!present) continue;
            for (int mi = 0; mi < 6; mi++) {
                for (int dc = 0; dc < 10; dc++) {
                    if (!out_cols[dc]) continue;
                    GridSet gs; gs.valid = 1;
                    for (int i = 0; i < T->n_tr; i++) op_shoot_rays(&base->tr[i], &gs.tr[i], g_bg(&base->tr[i], 0), masks[mi], sc, dc, 1);
                    for (int i = 0; i < T->n_te; i++) op_shoot_rays(&base->te[i], &gs.te[i], g_bg(&base->te[i], 0), masks[mi], sc, dc, 1);
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "ray_stop(m%d,s%d,d%d)", mi, sc, dc);
                    check_and_record(T, &gs, 9 + (dc != sc), nm, 0, 0);
                }
            }
        }

        /* Diagonal stripe extrapolation (r + c) % p or (r - c) % p from non-bg clues */
        for (int sgn = 0; sgn < 2; sgn++) {
            for (int per = 2; per <= 5; per++) {
                GridSet gs; gs.valid = 1;
                for (int ph = 0; ph < 2 && gs.valid; ph++) {
                    int cnt = (ph == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt && gs.valid; i++) {
                        const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                        Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                        uint8_t bg = g_bg(in, 0);
                        int lut[5] = {-1, -1, -1, -1, -1};
                        int ok = 1, filled = 0;
                        for (int r = 0; r < in->h && ok; r++)
                            for (int c = 0; c < in->w && ok; c++) {
                                uint8_t v = g_at(in, r, c);
                                if (v == bg) continue;
                                int idx = sgn == 0 ? ((r + c) % per) : (((r - c) % per + per) % per);
                                if (lut[idx] < 0) { lut[idx] = v; filled++; }
                                else if (lut[idx] != v) ok = 0;
                            }
                        if (!ok || filled < 2) { gs.valid = 0; break; }
                        out->h = in->h; out->w = in->w;
                        for (int r = 0; r < in->h; r++)
                            for (int c = 0; c < in->w; c++) {
                                int idx = sgn == 0 ? ((r + c) % per) : (((r - c) % per + per) % per);
                                g_set(out, r, c, lut[idx] >= 0 ? (uint8_t)lut[idx] : bg);
                            }
                    }
                }
                if (gs.valid) {
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "diag_stripe(s%d,p%d)", sgn, per);
                    check_and_record(T, &gs, 8 + per, nm, 0, 0);
                }
            }
        }

        /* Sparse 2D modulo-lattice fill (r % pr, c % pc) learned from non-bg pixels */
        for (int pr = 2; pr <= 4; pr++) {
            for (int pc = 2; pc <= 4; pc++) {
                GridSet gs; gs.valid = 1; int chg = 0;
                for (int ph = 0; ph < 2 && gs.valid; ph++) {
                    int cnt = (ph == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt && gs.valid; i++) {
                        const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                        Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                        if (in->h < pr * 2 || in->w < pc * 2) { gs.valid = 0; break; }
                        uint8_t bg = g_bg(in, 0);
                        int lut[16]; for (int k = 0; k < 16; k++) lut[k] = -1;
                        int ok = 1, n_clues = 0;
                        for (int r = 0; r < in->h && ok; r++)
                            for (int c = 0; c < in->w && ok; c++) {
                                uint8_t v = g_at(in, r, c);
                                if (v == bg) continue;
                                int idx = (r % pr) * pc + (c % pc);
                                if (lut[idx] < 0) { lut[idx] = v; n_clues++; }
                                else if (lut[idx] != v) ok = 0;
                            }
                        if (!ok || n_clues < 1 || n_clues > pr * pc) { gs.valid = 0; break; }
                        out->h = in->h; out->w = in->w;
                        for (int r = 0; r < in->h; r++)
                            for (int c = 0; c < in->w; c++) {
                                int idx = (r % pr) * pc + (c % pc);
                                uint8_t nv = lut[idx] >= 0 ? (uint8_t)lut[idx] : bg;
                                if (ph == 0 && nv != g_at(in, r, c)) chg++;
                                g_set(out, r, c, nv);
                            }
                    }
                }
                if (gs.valid && chg > 0) {
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "sparse_mod(%dx%d)", pr, pc);
                    check_and_record(T, &gs, 10, nm, 0, 0);
                }
            }
        }

        /* Slide every isolated object toward edge with trail across parser modes */
        for (int pmode = 0; pmode <= 2; pmode += 2) {
            for (int dir = 0; dir < 4; dir++) {
                GridSet gs; gs.valid = 1;
                for (int i = 0; i < T->n_tr; i++) op_rigid_gravity(&base->tr[i], &gs.tr[i], g_bg(&base->tr[i], 0), pmode, dir, 1);
                for (int i = 0; i < T->n_te; i++) op_rigid_gravity(&base->te[i], &gs.te[i], g_bg(&base->te[i], 0), pmode, dir, 1);
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "rgrav_trail(p%d,d%d)", pmode, dir);
                check_and_record(T, &gs, 9, nm, 0, 0);
            }
        }
    }

    /* 2-panel D4-aligned combine (p0 transformed by d4 combined with p1 via AND/OR/XOR/OVERLAY) */
    if (!T->all_same_dim) {
        static const int smodes[4] = {0, 1, 2, 9};
        for (int si = 0; si < 4; si++) {
            for (int d = 1; d < 8; d++) {
                for (int pop = 0; pop <= 5; pop++) {
                    GridSet gs; gs.valid = 1;
                    for (int ph = 0; ph < 2 && gs.valid; ph++) {
                        int cnt = (ph == 0) ? T->n_tr : T->n_te;
                        for (int i = 0; i < cnt && gs.valid; i++) {
                            const Grid *in = (ph == 0) ? &base->tr[i] : &base->te[i];
                            Grid ps[16]; int np = 0;
                            if (!split_panels(in, ps, &np, smodes[si]) || np != 2) { gs.valid = 0; break; }
                            Grid p0d; g_d4(&ps[0], &p0d, d);
                            if (p0d.h != ps[1].h || p0d.w != ps[1].w) { gs.valid = 0; break; }
                            ps[0] = p0d;
                            if (ph == 0 && (ps[0].h != T->tr_out[i].h || ps[0].w != T->tr_out[i].w)) { gs.valid = 0; break; }
                            Grid *out = (ph == 0) ? &gs.tr[i] : &gs.te[i];
                            if (!combine_panels(ps, 2, g_bg(in, 0), pop, out)) { gs.valid = 0; break; }
                        }
                    }
                    if (gs.valid) {
                        char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "panel_d4(s%d,d%d,op%d)", smodes[si], d, pop);
                        check_and_record(T, &gs, 11, nm, 0, 1);
                    }
                }
            }
        }
    }
}

/* ============================================================================
 * Phase BF Wave 5: Pure-C99 Universal ARC-1 + ARC-2 Object-Graph & Legend Families
 *   5A. In-context per-example legend / symbol-table binding (same-grid & divider-split)
 *   5B. Multi-rule conditional `if feat(o) == v then recolor(o, c)` decision tables
 *       (incl. cavities, touching-neighbor color, nearest-other-object, rank/extrema)
 *   5C. Object-to-object docking (cavity h_exact/h_d4 fit), anchor pull & mirror line
 *   5D. Multi-step local CA, diagonal/anti-diagonal bridging, wall-bounce laser rays,
 *       corner/4/8 halo outlines
 *   5E. Hollow-frame interior extraction/overlay, minority sub-tile anomaly crop,
 *       border-strip crop, and sorted color-frequency / bar-histogram summary matrices
 * ============================================================================ */

static uint64_t w5_obj_key(const Grid *g, const ObjList *ol, int oi, int fmode) {
    const Obj *o = &ol->o[oi];
    int h = g->h, w = g->w;
    switch (fmode) {
        case 0: return o->h_exact;
        case 1: return o->h_d4;
        case 2: return (uint64_t)o->n_holes;
        case 3: return (uint64_t)o->area;
        case 4: return (uint64_t)(o->bh * 64 + o->bw);
        case 5: {
            int mn = o->bh < o->bw ? o->bh : o->bw;
            int mx = o->bh > o->bw ? o->bh : o->bw;
            return (uint64_t)(mn * 64 + mx);
        }
        case 6: return (uint64_t)o->perimeter;
        case 7: return (uint64_t)o->barea;
        case 8: return (uint64_t)(o->is_rect * 4 + o->is_square * 2 + o->is_hollow_frame);
        case 9: return (uint64_t)o->touches_border;
        case 10: return (uint64_t)(o->sym_h * 2 + o->sym_v);
        case 11: return (uint64_t)o->n_adj4;
        case 12: return (uint64_t)o->n_adj8;
        case 13: return (uint64_t)o->n_contains;
        case 14: return (uint64_t)(o->contained_by >= 0 ? 1 : 0);
        case 15: return (uint64_t)(o->shape_freq > 1 ? 1 : 0);
        case 16: return (uint64_t)(o->shape_freq_d4 > 1 ? 1 : 0);
        case 17: return (uint64_t)(o->shape_freq_d4);
        case 18: return (uint64_t)(o->color * 16 + (o->n_holes < 15 ? o->n_holes : 15));
        case 19: return (uint64_t)(o->color * 8 + o->sym_h * 2 + o->sym_v);
        case 20: return (uint64_t)(o->color * 4 + o->is_rect * 2 + o->touches_border);
        case 21: return (uint64_t)(o->color * 2 + (o->contained_by >= 0 ? 1 : 0));
        case 22: return (uint64_t)(o->area == o->barea ? 1 : 0); /* solid rect vs non-rect */
        case 23: { /* area extrema class: 0=other, 1=min, 2=max, 3=both */
            int mn = o->area, mx = o->area;
            for (int j = 0; j < ol->n; j++) {
                if (ol->o[j].area < mn) mn = ol->o[j].area;
                if (ol->o[j].area > mx) mx = ol->o[j].area;
            }
            return (uint64_t)((o->area == mn ? 1 : 0) + (o->area == mx ? 2 : 0));
        }
        case 24: { /* area == mode area across grid objects */
            int best_cnt = 0, mode_a = o->area;
            for (int j = 0; j < ol->n; j++) {
                int c = 0;
                for (int k = 0; k < ol->n; k++) if (ol->o[k].area == ol->o[j].area) c++;
                if (c > best_cnt) { best_cnt = c; mode_a = ol->o[j].area; }
            }
            return (uint64_t)(o->area == mode_a ? 1 : 0);
        }
        case 25: { /* parity / quadrant / compactness bucket: distinct non-bg 4-touching neighbor count */
            static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
            int cmask = 0;
            for (int t = 0; t < o->cell_len; t++) {
                int idx = ol->cells[o->cell_off + t];
                int r = idx / w, c = idx % w;
                for (int d = 0; d < 4; d++) {
                    int nr = r + dr4[d], nc = c + dc4[d];
                    if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                        uint8_t cv = g_at(g, nr, nc);
                        if (cv != ol->bg && ol->owner[nr * w + nc] != oi) cmask |= (1 << cv);
                    }
                }
            }
            int pc = 0;
            for (int b = 0; b < 10; b++) if (cmask & (1 << b)) pc++;
            return (uint64_t)pc;
        }
        case 26: { /* rank of distinct area ascending (0, 1, 2, ...) */
            int rk = 0;
            for (int j = 0; j < ol->n; j++) {
                if (ol->o[j].area < o->area) {
                    int dup = 0;
                    for (int k = 0; k < j; k++) if (ol->o[k].area == ol->o[j].area) { dup = 1; break; }
                    if (!dup) rk++;
                }
            }
            return (uint64_t)rk;
        }
        case 27: { /* rank of distinct hole count ascending */
            int rk = 0;
            for (int j = 0; j < ol->n; j++) {
                if (ol->o[j].n_holes < o->n_holes) {
                    int dup = 0;
                    for (int k = 0; k < j; k++) if (ol->o[k].n_holes == ol->o[j].n_holes) { dup = 1; break; }
                    if (!dup) rk++;
                }
            }
            return (uint64_t)rk;
        }
        default: return (uint64_t)(o->barea - o->area); /* concavity / empty bbox pixels */
    }
}

/* 5A: Per-example in-context legend / symbol-table recoloring (same-grid & divider-split) */
static int w5_apply_legend_recolor_grid(const Grid *src_leg, const Grid *src_tgt, Grid *out,
                                        uint8_t bg, int pmode, int fmode, int neutral_col, int keep_legend, int unmap_mode) {
    ObjList ol_l, ol_t;
    extract_objects(src_leg, bg, pmode, &ol_l);
    extract_objects(src_tgt, bg, pmode, &ol_t);
    if (ol_l.n == 0 || ol_t.n == 0) return 0;

    uint64_t l_keys[MAX_OBJS];
    uint8_t l_cols[MAX_OBJS];
    int nl = 0;
    int same_grid = (src_leg == src_tgt);
    for (int i = 0; i < ol_l.n; i++) {
        uint8_t col = ol_l.o[i].color;
        if (same_grid && (int)col == neutral_col) continue;
        if (!same_grid && col == bg) continue;
        uint64_t k = w5_obj_key(src_leg, &ol_l, i, fmode);
        int clash = 0, dup = 0;
        for (int j = 0; j < nl; j++) {
            if (l_keys[j] == k) {
                if (l_cols[j] != col) { clash = 1; break; }
                dup = 1; break;
            }
        }
        if (clash) return 0;
        if (!dup && nl < MAX_OBJS) { l_keys[nl] = k; l_cols[nl] = col; nl++; }
    }
    if (nl == 0 || (unmap_mode > 0 && nl < 2)) return 0;

    *out = *src_tgt;
    int n_recolored = 0;
    for (int i = 0; i < ol_t.n; i++) {
        if (same_grid && (int)ol_t.o[i].color != neutral_col) {
            if (!keep_legend) {
                for (int t = 0; t < ol_t.o[i].cell_len; t++) out->c[ol_t.cells[ol_t.o[i].cell_off + t]] = bg;
            }
            continue;
        }
        if (!same_grid && neutral_col >= 0 && (int)ol_t.o[i].color != neutral_col) continue;
        uint64_t k = w5_obj_key(src_tgt, &ol_t, i, fmode);
        int found = -1;
        for (int j = 0; j < nl; j++) if (l_keys[j] == k) { found = l_cols[j]; break; }
        if (found < 0) {
            if (unmap_mode == 0) return 0;
            if (unmap_mode == 2) {
                for (int t = 0; t < ol_t.o[i].cell_len; t++) out->c[ol_t.cells[ol_t.o[i].cell_off + t]] = bg;
            }
            continue;
        }
        for (int t = 0; t < ol_t.o[i].cell_len; t++) out->c[ol_t.cells[ol_t.o[i].cell_off + t]] = (uint8_t)found;
        n_recolored++;
    }
    return n_recolored > 0;
}

static void try_wave5_incontext_legend_binding(Task *T, const GridSet *base) {
    static const int leg_feats[10] = {0, 1, 2, 3, 4, 5, 6, 7, 11, 26};
    /* Case 1: Same-dimension grid containing BOTH colored legend objects AND neutral target objects */
    if (T->all_same_dim) {
        int chg_mask = 0;
        for (int i = 0; i < T->n_tr; i++) {
            int n = base->tr[i].h * base->tr[i].w;
            for (int k = 0; k < n; k++)
                if (base->tr[i].c[k] != T->tr_out[i].c[k]) chg_mask |= (1 << base->tr[i].c[k]);
        }
        static const int bgms[3] = {0, 2, 3};
        for (int bi = 0; bi < 3; bi++) {
            int bgm = bgms[bi];
            if (bi > 0 && g_bg(&base->tr[0], bgm) == g_bg(&base->tr[0], 0)) continue;
            for (int pm = 0; pm < 2; pm++) {
                for (int nc = 0; nc < 10; nc++) {
                    if (!(chg_mask & (1 << nc))) continue;
                    for (int fi = 0; fi < 10; fi++) {
                        if (now_ms() >= T->deadline_ms) return;
                        int fm = leg_feats[fi];
                        for (int um = 0; um < 3; um++) {
                            for (int keep = 1; keep >= 0; keep--) {
                                GridSet gs; gs.valid = 1;
                                for (int i = 0; i < T->n_tr; i++) {
                                    uint8_t bg = g_bg(&base->tr[i], bgm);
                                    if (nc == bg || !w5_apply_legend_recolor_grid(&base->tr[i], &base->tr[i], &gs.tr[i], bg, pm, fm, nc, keep, um)) {
                                        gs.valid = 0; break;
                                    }
                                    if (!g_eq(&gs.tr[i], &T->tr_out[i])) { gs.valid = 0; break; }
                                }
                                if (!gs.valid) continue;
                                for (int i = 0; i < T->n_te; i++) {
                                    uint8_t bg = g_bg(&base->te[i], bgm);
                                    if (!w5_apply_legend_recolor_grid(&base->te[i], &base->te[i], &gs.te[i], bg, pm, fm, nc, keep, um)) {
                                        gs.valid = 0; break;
                                    }
                                }
                                if (gs.valid) {
                                    char nm[NAME_STRIDE];
                                    snprintf(nm, NAME_STRIDE, "w5_leg_same:b%d_p%d_f%d_n%d_k%d_u%d", bgm, pm, fm, nc, keep, um);
                                    task_record(T, gs.te, 13 + (keep ? 0 : 1) + (um ? 2 : 0), nm);
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    /* Case 2: Unequal divider splits grid into (legend panel, canvas panel) — outputs recolored canvas OR full grid! */
    for (int axis = 0; axis < 2; axis++) {
        Grid p0_tr[MAX_PAIRS], p1_tr[MAX_PAIRS], p0_te[MAX_TEST], p1_te[MAX_TEST];
        uint8_t dcol_tr[MAX_PAIRS], dcol_te[MAX_TEST];
        int ok_sp = 1;
        for (int i = 0; i < T->n_tr; i++)
            if (!split_unequal_divider(&base->tr[i], &p0_tr[i], &p1_tr[i], &dcol_tr[i], axis)) { ok_sp = 0; break; }
        for (int i = 0; i < T->n_te && ok_sp; i++)
            if (!split_unequal_divider(&base->te[i], &p0_te[i], &p1_te[i], &dcol_te[i], axis)) { ok_sp = 0; break; }
        if (!ok_sp) continue;
        for (int swap = 0; swap < 2; swap++) {
            const Grid *leg_tr = swap ? p1_tr : p0_tr;
            const Grid *tgt_tr = swap ? p0_tr : p1_tr;
            const Grid *leg_te = swap ? p1_te : p0_te;
            const Grid *tgt_te = swap ? p0_te : p1_te;
            int out_is_tgt = 1;
            for (int i = 0; i < T->n_tr; i++)
                if (tgt_tr[i].h != T->tr_out[i].h || tgt_tr[i].w != T->tr_out[i].w) { out_is_tgt = 0; break; }
            if (!out_is_tgt && !T->all_same_dim) continue;
            for (int pm = 0; pm < 2; pm++) {
                for (int fi = 0; fi < 10; fi++) {
                    if (now_ms() >= T->deadline_ms) return;
                    int fm = leg_feats[fi];
                    for (int um = 0; um < 3; um++) {
                        GridSet gs; gs.valid = 1;
                        for (int i = 0; i < T->n_tr; i++) {
                            uint8_t bg = g_bg(&tgt_tr[i], 2);
                            Grid rec;
                            if (!w5_apply_legend_recolor_grid(&leg_tr[i], &tgt_tr[i], &rec, bg, pm, fm, -1, 1, um)) {
                                gs.valid = 0; break;
                            }
                            if (out_is_tgt) {
                                gs.tr[i] = rec;
                            } else {
                                gs.tr[i] = base->tr[i];
                                int r0 = (axis == 0 && !swap) ? (p0_tr[i].h + 1) : 0;
                                int c0 = (axis == 1 && !swap) ? (p0_tr[i].w + 1) : 0;
                                for (int r = 0; r < rec.h; r++)
                                    for (int c = 0; c < rec.w; c++) g_set(&gs.tr[i], r0 + r, c0 + c, g_at(&rec, r, c));
                            }
                            if (!g_eq(&gs.tr[i], &T->tr_out[i])) { gs.valid = 0; break; }
                        }
                        if (!gs.valid) continue;
                        for (int i = 0; i < T->n_te; i++) {
                            uint8_t bg = g_bg(&tgt_te[i], 2);
                            Grid rec;
                            if (!w5_apply_legend_recolor_grid(&leg_te[i], &tgt_te[i], &rec, bg, pm, fm, -1, 1, um)) {
                                gs.valid = 0; break;
                            }
                            if (out_is_tgt) {
                                gs.te[i] = rec;
                            } else {
                                gs.te[i] = base->te[i];
                                int r0 = (axis == 0 && !swap) ? (p0_te[i].h + 1) : 0;
                                int c0 = (axis == 1 && !swap) ? (p0_te[i].w + 1) : 0;
                                for (int r = 0; r < rec.h; r++)
                                    for (int c = 0; c < rec.w; c++) g_set(&gs.te[i], r0 + r, c0 + c, g_at(&rec, r, c));
                            }
                        }
                        if (gs.valid) {
                            char nm[NAME_STRIDE];
                            snprintf(nm, NAME_STRIDE, "w5_leg_div:a%d_s%d_p%d_f%d_u%d", axis, swap, pm, fm, um);
                            task_record(T, gs.te, 12 + (um ? 2 : 0), nm);
                        }
                    }
                }
            }
        }
    }
    /* Case 3: In-context 1D palette bar (top/bottom row or left/right col) -> recolor objects by holes/area/rank */
    if (T->all_same_dim) {
        for (int side = 0; side < 4; side++) {
            for (int pm = 0; pm < 2; pm++) {
                for (int idx_mode = 0; idx_mode < 4; idx_mode++) { /* 0:n_holes, 1:area-1, 2:rank_area, 3:rank_holes */
                    if (now_ms() >= T->deadline_ms) return;
                    GridSet gs; gs.valid = 1;
                    for (int i = 0; i < T->n_tr; i++) {
                        const Grid *in = &base->tr[i];
                        uint8_t bg = g_bg(in, 0);
                        uint8_t pal[32]; int np = 0;
                        int len = (side < 2) ? in->w : in->h;
                        for (int k = 0; k < len; k++) {
                            uint8_t cv = (side == 0) ? g_at(in, 0, k) : (side == 1) ? g_at(in, in->h - 1, k)
                                       : (side == 2) ? g_at(in, k, 0) : g_at(in, k, in->w - 1);
                            if (cv != bg) pal[np++] = cv;
                        }
                        if (np < 2 || np > 9) { gs.valid = 0; break; }
                        /* Extract objects from grid excluding palette row/col */
                        Grid masked = *in;
                        for (int k = 0; k < len; k++) {
                            if (side == 0) g_set(&masked, 0, k, bg);
                            else if (side == 1) g_set(&masked, in->h - 1, k, bg);
                            else if (side == 2) g_set(&masked, k, 0, bg);
                            else g_set(&masked, k, in->w - 1, bg);
                        }
                        ObjList ol; extract_objects(&masked, bg, pm, &ol);
                        if (ol.n < 2) { gs.valid = 0; break; }
                        gs.tr[i] = *in;
                        for (int oi = 0; oi < ol.n; oi++) {
                            int fm = (idx_mode == 0) ? 2 : (idx_mode == 1) ? 3 : (idx_mode == 2) ? 26 : 27;
                            int idx = (int)w5_obj_key(&masked, &ol, oi, fm) - (idx_mode == 1 ? 1 : 0);
                            if (idx < 0 || idx >= np) { gs.valid = 0; break; }
                            for (int t = 0; t < ol.o[oi].cell_len; t++)
                                gs.tr[i].c[ol.cells[ol.o[oi].cell_off + t]] = pal[idx];
                        }
                        if (!gs.valid || !g_eq(&gs.tr[i], &T->tr_out[i])) { gs.valid = 0; break; }
                    }
                    if (!gs.valid) continue;
                    for (int i = 0; i < T->n_te; i++) {
                        const Grid *in = &base->te[i];
                        uint8_t bg = g_bg(in, 0);
                        uint8_t pal[32]; int np = 0;
                        int len = (side < 2) ? in->w : in->h;
                        for (int k = 0; k < len; k++) {
                            uint8_t cv = (side == 0) ? g_at(in, 0, k) : (side == 1) ? g_at(in, in->h - 1, k)
                                       : (side == 2) ? g_at(in, k, 0) : g_at(in, k, in->w - 1);
                            if (cv != bg) pal[np++] = cv;
                        }
                        if (np < 2) { gs.valid = 0; break; }
                        Grid masked = *in;
                        for (int k = 0; k < len; k++) {
                            if (side == 0) g_set(&masked, 0, k, bg);
                            else if (side == 1) g_set(&masked, in->h - 1, k, bg);
                            else if (side == 2) g_set(&masked, k, 0, bg);
                            else g_set(&masked, k, in->w - 1, bg);
                        }
                        ObjList ol; extract_objects(&masked, bg, pm, &ol);
                        gs.te[i] = *in;
                        for (int oi = 0; oi < ol.n; oi++) {
                            int fm = (idx_mode == 0) ? 2 : (idx_mode == 1) ? 3 : (idx_mode == 2) ? 26 : 27;
                            int idx = (int)w5_obj_key(&masked, &ol, oi, fm) - (idx_mode == 1 ? 1 : 0);
                            if (idx < 0 || idx >= np) { gs.valid = 0; break; }
                            for (int t = 0; t < ol.o[oi].cell_len; t++)
                                gs.te[i].c[ol.cells[ol.o[oi].cell_off + t]] = pal[idx];
                        }
                    }
                    if (gs.valid) {
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "w5_palbar:s%d_p%d_m%d", side, pm, idx_mode);
                        task_record(T, gs.te, 13, nm);
                    }
                }
            }
        }
    }
}

/* 5B: Multi-rule conditional `if feat(o) == v then recolor(o, c)` decision tables across ALL train pairs */
static void try_wave5_global_prop_recolor(Task *T, const GridSet *base) {
    if (!T->all_same_dim) return;
    for (int bgm = 0; bgm < 2; bgm++) {
        for (int pm = 0; pm <= 4; pm++) {
            if (now_ms() >= T->deadline_ms) return;
            /* Pre-check: every pixel NOT inside any object must remain unchanged in tr_out,
               AND every object must have a uniform output color in tr_out! */
            ObjList ols[MAX_PAIRS];
            uint8_t tgt_col[MAX_PAIRS][MAX_OBJS];
            int total_objs = 0, total_changed = 0;
            int uniform_ok = 1;
            for (int i = 0; i < T->n_tr; i++) {
                uint8_t bg = g_bg(&base->tr[i], bgm);
                extract_objects(&base->tr[i], bg, pm, &ols[i]);
                int n = base->tr[i].h * base->tr[i].w;
                for (int k = 0; k < n; k++) {
                    if (ols[i].owner[k] < 0 && base->tr[i].c[k] != T->tr_out[i].c[k]) {
                        uniform_ok = 0; break;
                    }
                }
                if (!uniform_ok) break;
                for (int oi = 0; oi < ols[i].n; oi++) {
                    const Obj *o = &ols[i].o[oi];
                    uint8_t c0 = T->tr_out[i].c[ols[i].cells[o->cell_off]];
                    for (int t = 1; t < o->cell_len; t++) {
                        if (T->tr_out[i].c[ols[i].cells[o->cell_off + t]] != c0) {
                            uniform_ok = 0; break;
                        }
                    }
                    if (!uniform_ok) break;
                    tgt_col[i][oi] = c0;
                    total_objs++;
                    if (c0 != o->color) total_changed++;
                }
                if (!uniform_ok) break;
            }
            if (!uniform_ok || total_changed == 0 || total_objs < 2) continue;

            /* Sub-family 5B-i: Relational color donation (touching border / enclosing / nearest other object) */
            for (int rmode = 0; rmode < 4; rmode++) {
                /* 0: 4-adj touching non-bg unique/mode color; 1: 8-adj touching; 2: nearest L1 other-color obj; 3: aligned row/col nearest */
                int ok_r = 1;
                for (int i = 0; i < T->n_tr && ok_r; i++) {
                    const Grid *g = &base->tr[i];
                    const ObjList *ol = &ols[i];
                    int h = g->h, w = g->w;
                    static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1}, dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};
                    for (int oi = 0; oi < ol->n; oi++) {
                        const Obj *o = &ol->o[oi];
                        int pred = (int)o->color;
                        if (rmode <= 1) {
                            int nd = (rmode == 0) ? 4 : 8;
                            int ccnt[10] = {0};
                            for (int t = 0; t < o->cell_len; t++) {
                                int idx = ol->cells[o->cell_off + t];
                                int r = idx / w, c = idx % w;
                                for (int d = 0; d < nd; d++) {
                                    int nr = r + dr8[d], nc = c + dc8[d];
                                    if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                                        if (ol->owner[nr * w + nc] != oi && g_at(g, nr, nc) != ol->bg)
                                            ccnt[g_at(g, nr, nc)]++;
                                    }
                                }
                            }
                            int bc = -1, bv = 0;
                            for (int c = 0; c < 10; c++) if (ccnt[c] > bv) { bv = ccnt[c]; bc = c; }
                            if (bc >= 0) pred = bc;
                        } else if (pm < 4) {
                            int best_d = 999999, bc = -1, tie = 0;
                            int cr = o->r0 + o->r1, cc = o->c0 + o->c1;
                            for (int oj = 0; oj < ol->n; oj++) {
                                if (oj == oi || ol->o[oj].color == o->color) continue;
                                if (rmode == 3) {
                                    int r_ov = !(ol->o[oj].r1 < o->r0 || ol->o[oj].r0 > o->r1);
                                    int c_ov = !(ol->o[oj].c1 < o->c0 || ol->o[oj].c0 > o->c1);
                                    if (!r_ov && !c_ov) continue;
                                }
                                int dr = (ol->o[oj].r0 + ol->o[oj].r1) - cr; if (dr < 0) dr = -dr;
                                int dc = (ol->o[oj].c0 + ol->o[oj].c1) - cc; if (dc < 0) dc = -dc;
                                int dist = dr + dc;
                                if (dist < best_d) { best_d = dist; bc = ol->o[oj].color; tie = 0; }
                                else if (dist == best_d && ol->o[oj].color != bc) tie = 1;
                            }
                            if (bc >= 0 && !tie) pred = bc;
                        }
                        if (pred != (int)tgt_col[i][oi]) { ok_r = 0; break; }
                    }
                }
                if (ok_r) {
                    Grid te_p[MAX_TEST];
                    static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1}, dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};
                    for (int i = 0; i < T->n_te; i++) {
                        const Grid *g = &base->te[i];
                        te_p[i] = *g;
                        ObjList ol; extract_objects(g, g_bg(g, bgm), pm, &ol);
                        int h = g->h, w = g->w;
                        for (int oi = 0; oi < ol.n; oi++) {
                            const Obj *o = &ol.o[oi];
                            int pred = (int)o->color;
                            if (rmode <= 1) {
                                int nd = (rmode == 0) ? 4 : 8;
                                int ccnt[10] = {0};
                                for (int t = 0; t < o->cell_len; t++) {
                                    int idx = ol.cells[o->cell_off + t];
                                    int r = idx / w, c = idx % w;
                                    for (int d = 0; d < nd; d++) {
                                        int nr = r + dr8[d], nc = c + dc8[d];
                                        if (nr >= 0 && nr < h && nc >= 0 && nc < w && ol.owner[nr * w + nc] != oi && g_at(g, nr, nc) != ol.bg)
                                            ccnt[g_at(g, nr, nc)]++;
                                    }
                                }
                                int bc = -1, bv = 0;
                                for (int c = 0; c < 10; c++) if (ccnt[c] > bv) { bv = ccnt[c]; bc = c; }
                                if (bc >= 0) pred = bc;
                            } else if (pm < 4) {
                                int best_d = 999999, bc = -1, tie = 0;
                                int cr = o->r0 + o->r1, cc = o->c0 + o->c1;
                                for (int oj = 0; oj < ol.n; oj++) {
                                    if (oj == oi || ol.o[oj].color == o->color) continue;
                                    if (rmode == 3) {
                                        int r_ov = !(ol.o[oj].r1 < o->r0 || ol.o[oj].r0 > o->r1);
                                        int c_ov = !(ol.o[oj].c1 < o->c0 || ol.o[oj].c0 > o->c1);
                                        if (!r_ov && !c_ov) continue;
                                    }
                                    int dr = (ol.o[oj].r0 + ol.o[oj].r1) - cr; if (dr < 0) dr = -dr;
                                    int dc = (ol.o[oj].c0 + ol.o[oj].c1) - cc; if (dc < 0) dc = -dc;
                                    int dist = dr + dc;
                                    if (dist < best_d) { best_d = dist; bc = ol.o[oj].color; tie = 0; }
                                    else if (dist == best_d && ol.o[oj].color != bc) tie = 1;
                                }
                                if (bc >= 0 && !tie) pred = bc;
                            }
                            for (int t = 0; t < o->cell_len; t++) te_p[i].c[ol.cells[o->cell_off + t]] = (uint8_t)pred;
                        }
                    }
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "w5_reldon:b%d_p%d_r%d", bgm, pm, rmode);
                    task_record(T, te_p, 11, nm);
                }
            }

            /* Sub-family 5B-ii: Exact multi-branch decision table `feat(o) -> out_color` */
            for (int fm = 0; fm <= 28; fm++) {
                uint64_t keys[64];
                uint8_t vals[64];
                int nk = 0, clash = 0, n_diff_vals = 0;
                for (int i = 0; i < T->n_tr && !clash; i++) {
                    for (int oi = 0; oi < ols[i].n; oi++) {
                        uint64_t k = w5_obj_key(&base->tr[i], &ols[i], oi, fm);
                        uint8_t v = tgt_col[i][oi];
                        int found = -1;
                        for (int j = 0; j < nk; j++) if (keys[j] == k) { found = j; break; }
                        if (found >= 0) {
                            if (vals[found] != v) { clash = 1; break; }
                        } else {
                            if (nk >= 64) { clash = 1; break; }
                            keys[nk] = k; vals[nk] = v; nk++;
                        }
                    }
                }
                if (clash || nk == 0) continue;
                /* Anti-overfit: avoid mapping 1 unique key per object! */
                if (nk > 10 || (total_objs >= 4 && nk * 4 > total_objs * 3 && fm <= 7)) continue;
                int vmask = 0;
                for (int j = 0; j < nk; j++) if (!(vmask & (1 << vals[j]))) { vmask |= (1 << vals[j]); n_diff_vals++; }
                if (n_diff_vals > 8) continue;

                Grid te_p[MAX_TEST];
                int te_ok = 1;
                for (int i = 0; i < T->n_te && te_ok; i++) {
                    const Grid *g = &base->te[i];
                    te_p[i] = *g;
                    ObjList ol; extract_objects(g, g_bg(g, bgm), pm, &ol);
                    for (int oi = 0; oi < ol.n; oi++) {
                        uint64_t k = w5_obj_key(g, &ol, oi, fm);
                        int found = -1;
                        for (int j = 0; j < nk; j++) if (keys[j] == k) { found = vals[j]; break; }
                        if (found < 0) { te_ok = 0; break; }
                        for (int t = 0; t < ol.o[oi].cell_len; t++) te_p[i].c[ol.cells[ol.o[oi].cell_off + t]] = (uint8_t)found;
                    }
                }
                if (te_ok) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "w5_prop_tbl:b%d_p%d_f%d_k%d", bgm, pm, fm, nk);
                    task_record(T, te_p, 12 + nk * 2, nm);
                }
            }
        }
    }
}

/* 5C: Object-to-object reflection across full divider line & exact-fit cavity docking */
static void try_wave5_object_relational_move(Task *T, const GridSet *base) {
    if (!T->all_same_dim) return;
    /* 5C-i: Mirror non-bg pixels across a full uniform horizontal or vertical line of color dcol */
    for (int axis = 0; axis < 2; axis++) {
        for (int erase_src = 0; erase_src < 2; erase_src++) {
            for (int side = 0; side < 3; side++) { /* 0: top/left->bot/right, 1: bot/right->top/left, 2: both */
                GridSet gs; gs.valid = 1;
                for (int pass = 0; pass < 2 && gs.valid; pass++) {
                    int cnt = (pass == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt; i++) {
                        const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                        Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                        uint8_t bg = g_bg(in, 0);
                        int h = in->h, w = in->w;
                        /* Find contiguous uniform full row/col line (width 1 or 2) */
                        int l0 = -1, l1 = -1; uint8_t lc = 0;
                        int lim = (axis == 0) ? h : w;
                        for (int k = 1; k < lim - 1; k++) {
                            uint8_t c0 = (axis == 0) ? g_at(in, k, 0) : g_at(in, 0, k);
                            if (c0 == bg) continue;
                            int full = 1;
                            int olen = (axis == 0) ? w : h;
                            for (int j = 1; j < olen; j++) {
                                uint8_t cj = (axis == 0) ? g_at(in, k, j) : g_at(in, j, k);
                                if (cj != c0) { full = 0; break; }
                            }
                            if (full) {
                                if (l0 < 0) { l0 = l1 = k; lc = c0; }
                                else if (k == l1 + 1 && c0 == lc) l1 = k;
                                else { l0 = -2; break; }
                            }
                        }
                        if (l0 < 0) { gs.valid = 0; break; }
                        *out = *in;
                        for (int r = 0; r < h; r++) {
                            for (int c = 0; c < w; c++) {
                                uint8_t v = g_at(in, r, c);
                                if (v == bg) continue;
                                int pos = (axis == 0) ? r : c;
                                if (pos >= l0 && pos <= l1) continue;
                                if (side == 0 && pos > l1) continue;
                                if (side == 1 && pos < l0) continue;
                                int mpos = (l0 + l1) - pos;
                                if (erase_src) g_set(out, r, c, bg);
                                if (axis == 0) {
                                    if (mpos >= 0 && mpos < h && g_at(out, mpos, c) == bg) g_set(out, mpos, c, v);
                                } else {
                                    if (mpos >= 0 && mpos < w && g_at(out, r, mpos) == bg) g_set(out, r, mpos, v);
                                }
                            }
                        }
                    }
                }
                if (gs.valid) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "w5_mirror_div:a%d_e%d_s%d", axis, erase_src, side);
                    check_and_record(T, &gs, 10, nm, 1, 0);
                }
            }
        }
    }
    /* 5C-ii: Exact-fit object-into-enclosed-cavity docking (by exact shape hash h_exact) */
    for (int erase_src = 0; erase_src < 2; erase_src++) {
        GridSet gs; gs.valid = 1;
        for (int pass = 0; pass < 2 && gs.valid; pass++) {
            int cnt = (pass == 0) ? T->n_tr : T->n_te;
            for (int i = 0; i < cnt; i++) {
                const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                uint8_t bg = g_bg(in, 0);
                ObjList obs, cavs;
                extract_objects(in, bg, 0, &obs);
                extract_objects(in, bg, 4, &cavs);
                if (cavs.n == 0 || obs.n < 2) { gs.valid = 0; break; }
                *out = *in;
                int docked = 0;
                for (int ci = 0; ci < cavs.n; ci++) {
                    int match = -1;
                    for (int oi = 0; oi < obs.n; oi++) {
                        if (obs.o[oi].h_exact == cavs.o[ci].h_exact && obs.o[oi].n_holes == 0) {
                            if (match < 0) match = oi;
                            else { match = -2; break; }
                        }
                    }
                    if (match >= 0) {
                        uint8_t col = obs.o[match].color;
                        for (int t = 0; t < cavs.o[ci].cell_len; t++) out->c[cavs.cells[cavs.o[ci].cell_off + t]] = col;
                        if (erase_src) {
                            for (int t = 0; t < obs.o[match].cell_len; t++) out->c[obs.cells[obs.o[match].cell_off + t]] = bg;
                        }
                        docked++;
                    }
                }
                if (docked == 0) { gs.valid = 0; break; }
            }
        }
        if (gs.valid) {
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "w5_dock_cav:e%d", erase_src);
            check_and_record(T, &gs, 12, nm, 1, 0);
        }
    }
}

/* 5D: Diagonal bridging, 45-deg X-rays / wall-bounce laser, corner/4/8 halo, iterated neighbor-count CA */
static void try_wave5_multistep_ca_and_rays(Task *T, const GridSet *base) {
    if (!T->all_same_dim) return;
    /* 5D-i: Same-color pair bridging along rows, cols, main-diags, anti-diags (dir_mask 1..15) */
    for (int bgm = 0; bgm < 2; bgm++) {
        static const int dmasks[5] = {4, 8, 12, 3, 15}; /* diag, antidiag, both diags, hv, all 4 axes */
        for (int mi = 0; mi < 5; mi++) {
            int dm = dmasks[mi];
            for (int fcol = -1; fcol < 10; fcol++) { /* -1 = endpoint color */
                if (fcol >= 0) {
                    /* Quick check: does fcol appear as a NEW pixel in tr_out[0]? */
                    int has_f = 0;
                    int n0 = base->tr[0].h * base->tr[0].w;
                    for (int k = 0; k < n0; k++)
                        if (T->tr_out[0].c[k] == (uint8_t)fcol && base->tr[0].c[k] != (uint8_t)fcol) { has_f = 1; break; }
                    if (!has_f) continue;
                }
                if (now_ms() >= T->deadline_ms) return;
                GridSet gs; gs.valid = 1;
                static const int dr4a[4] = {0, 1, 1, 1}, dc4a[4] = {1, 0, 1, -1};
                for (int pass = 0; pass < 2 && gs.valid; pass++) {
                    int cnt = (pass == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt; i++) {
                        const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                        Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                        uint8_t bg = g_bg(in, bgm);
                        int h = in->h, w = in->w;
                        *out = *in;
                        for (int r = 0; r < h; r++) {
                            for (int c = 0; c < w; c++) {
                                uint8_t cv = g_at(in, r, c);
                                if (cv == bg) continue;
                                for (int ax = 0; ax < 4; ax++) {
                                    if (!(dm & (1 << ax))) continue;
                                    int nr = r + dr4a[ax], nc = c + dc4a[ax];
                                    while (nr >= 0 && nr < h && nc >= 0 && nc < w && g_at(in, nr, nc) == bg) {
                                        nr += dr4a[ax]; nc += dc4a[ax];
                                    }
                                    if (nr >= 0 && nr < h && nc >= 0 && nc < w && g_at(in, nr, nc) == cv) {
                                        uint8_t pc = (fcol < 0) ? cv : (uint8_t)fcol;
                                        int pr = r + dr4a[ax], pc_i = c + dc4a[ax];
                                        while (pr != nr || pc_i != nc) {
                                            g_set(out, pr, pc_i, pc);
                                            pr += dr4a[ax]; pc_i += dc4a[ax];
                                        }
                                    }
                                }
                            }
                        }
                        if (pass == 0 && !g_eq(out, &T->tr_out[i])) { gs.valid = 0; break; }
                    }
                }
                if (gs.valid) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "w5_bridge:b%d_m%d_c%d", bgm, dm, fcol);
                    task_record(T, gs.te, 11 + (fcol >= 0 ? 1 : 0), nm);
                }
            }
        }
    }

    /* 5D-ii: 4-adj / 8-adj / corner-only halo outline with functional `src_col -> halo_col` map */
    for (int hmode = 0; hmode < 3; hmode++) { /* 0: 4-adj, 1: 8-adj, 2: corner-only (8 && !4) */
        if (now_ms() >= T->deadline_ms) return;
        int hmap[10];
        for (int c = 0; c < 10; c++) hmap[c] = -2;
        int ok = 1, changed = 0;
        static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
        static const int drd[4] = {-1, -1, 1, 1}, dcd[4] = {-1, 1, -1, 1};
        for (int i = 0; i < T->n_tr && ok; i++) {
            const Grid *in = &base->tr[i], *to = &T->tr_out[i];
            uint8_t bg = g_bg(in, 0);
            int h = in->h, w = in->w;
            for (int r = 0; r < h && ok; r++) {
                for (int c = 0; c < w; c++) {
                    uint8_t iv = g_at(in, r, c), ov = g_at(to, r, c);
                    if (iv != bg) { if (ov != iv) { ok = 0; break; } continue; }
                    int adj4 = -1, adjd = -1, multi = 0;
                    for (int d = 0; d < 4; d++) {
                        int nr = r + dr4[d], nc = c + dc4[d];
                        if (nr >= 0 && nr < h && nc >= 0 && nc < w && g_at(in, nr, nc) != bg) {
                            int v = g_at(in, nr, nc);
                            if (adj4 < 0) adj4 = v; else if (adj4 != v) multi = 1;
                        }
                        nr = r + drd[d]; nc = c + dcd[d];
                        if (nr >= 0 && nr < h && nc >= 0 && nc < w && g_at(in, nr, nc) != bg) {
                            int v = g_at(in, nr, nc);
                            if (adjd < 0) adjd = v; else if (adjd != v) multi = 1;
                        }
                    }
                    int src = -1;
                    if (hmode == 0) src = adj4;
                    else if (hmode == 1) { src = (adj4 >= 0) ? adj4 : adjd; if (adj4 >= 0 && adjd >= 0 && adj4 != adjd) multi = 1; }
                    else { src = (adj4 < 0) ? adjd : -1; }
                    if (src < 0) { if (ov != bg) { ok = 0; break; } continue; }
                    if (multi) { ok = 0; break; }
                    if (hmap[src] == -2) hmap[src] = (int)ov;
                    else if (hmap[src] != (int)ov) { ok = 0; break; }
                    if (ov != bg) changed++;
                }
            }
        }
        if (ok && changed > 0) {
            Grid te_p[MAX_TEST];
            int te_ok = 1;
            for (int i = 0; i < T->n_te && te_ok; i++) {
                const Grid *in = &base->te[i];
                te_p[i] = *in;
                uint8_t bg = g_bg(in, 0);
                int h = in->h, w = in->w;
                for (int r = 0; r < h && te_ok; r++) {
                    for (int c = 0; c < w; c++) {
                        if (g_at(in, r, c) != bg) continue;
                        int adj4 = -1, adjd = -1;
                        for (int d = 0; d < 4; d++) {
                            int nr = r + dr4[d], nc = c + dc4[d];
                            if (nr >= 0 && nr < h && nc >= 0 && nc < w && g_at(in, nr, nc) != bg) adj4 = g_at(in, nr, nc);
                            nr = r + drd[d]; nc = c + dcd[d];
                            if (nr >= 0 && nr < h && nc >= 0 && nc < w && g_at(in, nr, nc) != bg) adjd = g_at(in, nr, nc);
                        }
                        int src = (hmode == 0) ? adj4 : (hmode == 1) ? (adj4 >= 0 ? adj4 : adjd) : (adj4 < 0 ? adjd : -1);
                        if (src >= 0 && hmap[src] >= 0) g_set(&te_p[i], r, c, (uint8_t)hmap[src]);
                    }
                }
            }
            if (te_ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "w5_halo:m%d", hmode);
                task_record(T, te_p, 11, nm);
            }
        }
    }

    /* 5D-iii: Iterated threshold majority CA (`bg` with >= k same-color 4/8 neighbors -> color, t=1,2,3,fix) */
    for (int conn8 = 0; conn8 < 2; conn8++) {
        int min_k = conn8 ? 3 : 2, max_k = conn8 ? 6 : 4;
        static const int steps[4] = {1, 2, 3, 25};
        for (int kthr = min_k; kthr <= max_k; kthr++) {
            for (int si = 0; si < 4; si++) {
                if (now_ms() >= T->deadline_ms) return;
                int nst = steps[si];
                GridSet gs; gs.valid = 1;
                static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1}, dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};
                int nd = conn8 ? 8 : 4;
                for (int pass = 0; pass < 2 && gs.valid; pass++) {
                    int cnt = (pass == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt; i++) {
                        const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                        Grid cur = *in, nxt = *in;
                        uint8_t bg = g_bg(in, 0);
                        int h = in->h, w = in->w;
                        for (int st = 0; st < nst; st++) {
                            int chg = 0;
                            for (int r = 0; r < h; r++) {
                                for (int c = 0; c < w; c++) {
                                    uint8_t v = g_at(&cur, r, c);
                                    if (v != bg) { g_set(&nxt, r, c, v); continue; }
                                    int cc[10] = {0};
                                    for (int d = 0; d < nd; d++) {
                                        int nr = r + dr8[d], nc = c + dc8[d];
                                        if (nr >= 0 && nr < h && nc >= 0 && nc < w && g_at(&cur, nr, nc) != bg)
                                            cc[g_at(&cur, nr, nc)]++;
                                    }
                                    int bc = -1, bv = 0, tie = 0;
                                    for (int col = 0; col < 10; col++) {
                                        if (cc[col] > bv) { bv = cc[col]; bc = col; tie = 0; }
                                        else if (cc[col] == bv && bv > 0) tie = 1;
                                    }
                                    if (bc >= 0 && !tie && bv >= kthr) { g_set(&nxt, r, c, (uint8_t)bc); chg = 1; }
                                    else g_set(&nxt, r, c, bg);
                                }
                            }
                            cur = nxt;
                            if (!chg) break;
                        }
                        if (pass == 0) {
                            gs.tr[i] = cur;
                            if (!g_eq(&cur, &T->tr_out[i])) { gs.valid = 0; break; }
                        } else {
                            gs.te[i] = cur;
                        }
                    }
                }
                if (gs.valid) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "w5_ca_thr:c%d_k%d_t%d", conn8, kthr, nst);
                    task_record(T, gs.te, 11, nm);
                }
            }
        }
    }

    /* 5D-iv: 45-degree diagonal laser ray with wall reflection from isolated single-pixel markers */
    for (int bounce = 0; bounce < 2; bounce++) {
        for (int dir_m = 0; dir_m < 4; dir_m++) {
            static const int drd[4] = {-1, -1, 1, 1}, dcd[4] = {-1, 1, -1, 1};
            for (int mcol = 1; mcol < 10; mcol++) {
                int in_has = 0;
                for (int k = 0; k < base->tr[0].h * base->tr[0].w; k++)
                    if (base->tr[0].c[k] == (uint8_t)mcol) { in_has = 1; break; }
                if (!in_has) continue;
                GridSet gs; gs.valid = 1;
                for (int pass = 0; pass < 2 && gs.valid; pass++) {
                    int cnt = (pass == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt; i++) {
                        const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                        Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                        uint8_t bg = g_bg(in, 0);
                        int h = in->h, w = in->w;
                        *out = *in;
                        int fired = 0;
                        for (int r = 0; r < h; r++) {
                            for (int c = 0; c < w; c++) {
                                if (g_at(in, r, c) != (uint8_t)mcol) continue;
                                fired = 1;
                                int cr = r, cc = c, dr = drd[dir_m], dc = dcd[dir_m];
                                for (int st = 0; st < 120; st++) {
                                    int nr = cr + dr, nc = cc + dc;
                                    if (bounce) {
                                        if (nr < 0 || nr >= h) dr = -dr;
                                        if (nc < 0 || nc >= w) dc = -dc;
                                        nr = cr + dr; nc = cc + dc;
                                        if (nr < 0 || nr >= h || nc < 0 || nc >= w) break;
                                        if (g_at(in, nr, nc) != bg && g_at(in, nr, nc) != (uint8_t)mcol) {
                                            int br = (cr + dr >= 0 && cr + dr < h && g_at(in, cr + dr, cc) != bg);
                                            int bc = (cc + dc >= 0 && cc + dc < w && g_at(in, cr, cc + dc) != bg);
                                            if (br) dr = -dr;
                                            if (bc) dc = -dc;
                                            if (!br && !bc) { dr = -dr; dc = -dc; }
                                            nr = cr + dr; nc = cc + dc;
                                            if (nr < 0 || nr >= h || nc < 0 || nc >= w || (g_at(in, nr, nc) != bg && g_at(in, nr, nc) != (uint8_t)mcol)) break;
                                        }
                                    } else {
                                        if (nr < 0 || nr >= h || nc < 0 || nc >= w) break;
                                        if (g_at(in, nr, nc) != bg) break;
                                    }
                                    cr = nr; cc = nc;
                                    if (g_at(out, cr, cc) == bg) g_set(out, cr, cc, (uint8_t)mcol);
                                }
                            }
                        }
                        if (!fired || (pass == 0 && !g_eq(out, &T->tr_out[i]))) { gs.valid = 0; break; }
                    }
                }
                if (gs.valid) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "w5_diag_ray:b%d_d%d_c%d", bounce, dir_m, mcol);
                    task_record(T, gs.te, 12, nm);
                }
            }
        }
    }
}

/* 5E: Minority/anomaly sub-tile crop, uniform border-strip crop, hollow-frame interior, color-freq summary */
static void try_wave5_divider_subgrid_and_summary(Task *T, const GridSet *base) {
    /* 5E-i: Minority / unique anomaly block inside periodic equal-block tiled grid (with or without 1px sep) */
    for (int sep = 0; sep <= 1; sep++) {
        int oh = T->tr_out[0].h, ow = T->tr_out[0].w;
        if (oh < 2 || ow < 2) continue;
        int ok_dim = 1;
        for (int i = 0; i < T->n_tr; i++) {
            int bh = T->tr_out[i].h, bw = T->tr_out[i].w;
            if ((base->tr[i].h + sep) % (bh + sep) != 0 || (base->tr[i].w + sep) % (bw + sep) != 0) { ok_dim = 0; break; }
            int nr = (base->tr[i].h + sep) / (bh + sep), nc = (base->tr[i].w + sep) / (bw + sep);
            if (nr * nc < 3 || nr * nc > 36) { ok_dim = 0; break; }
        }
        if (!ok_dim || !T->all_out_same) continue;
        GridSet gs; gs.valid = 1;
        for (int pass = 0; pass < 2 && gs.valid; pass++) {
            int cnt = (pass == 0) ? T->n_tr : T->n_te;
            for (int i = 0; i < cnt; i++) {
                const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                if ((in->h + sep) % (oh + sep) != 0 || (in->w + sep) % (ow + sep) != 0) { gs.valid = 0; break; }
                int nr = (in->h + sep) / (oh + sep), nc = (in->w + sep) / (ow + sep);
                int nb = nr * nc;
                if (nb < 3 || nb > 36) { gs.valid = 0; break; }
                Grid blks[36];
                int bi = 0;
                for (int br = 0; br < nr; br++) {
                    for (int bc = 0; bc < nc; bc++) {
                        blks[bi].h = oh; blks[bi].w = ow;
                        for (int r = 0; r < oh; r++)
                            for (int c = 0; c < ow; c++)
                                g_set(&blks[bi], r, c, g_at(in, br * (oh + sep) + r, bc * (ow + sep) + c));
                        bi++;
                    }
                }
                int uniq = -1, n_uniq = 0;
                for (int a = 0; a < nb; a++) {
                    int eq = 0;
                    for (int b = 0; b < nb; b++) if (g_eq(&blks[a], &blks[b])) eq++;
                    if (eq == 1) { uniq = a; n_uniq++; }
                }
                if (n_uniq != 1) { gs.valid = 0; break; }
                if (pass == 0) gs.tr[i] = blks[uniq];
                else gs.te[i] = blks[uniq];
            }
        }
        if (gs.valid) {
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "w5_uniq_tile:sep%d", sep);
            check_and_record(T, &gs, 10, nm, 1, 1);
        }
    }

    /* 5E-ii: Sorted color-frequency summary (`1xK` or `Kx1` or bar histogram matrix) */
    for (int bgm = 0; bgm < 2; bgm++) {
        for (int desc = 1; desc >= 0; desc--) {
            for (int horiz = 0; horiz < 2; horiz++) {
                GridSet gs; gs.valid = 1;
                for (int pass = 0; pass < 2 && gs.valid; pass++) {
                    int cnt = (pass == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt; i++) {
                        const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                        Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                        uint8_t bg = g_bg(in, bgm);
                        int cc[10] = {0};
                        for (int k = 0; k < in->h * in->w; k++) cc[in->c[k]]++;
                        uint8_t cols[10]; int nc = 0;
                        for (int c = 0; c < 10; c++) if (c != bg && cc[c] > 0) cols[nc++] = (uint8_t)c;
                        if (nc == 0) { gs.valid = 0; break; }
                        for (int a = 0; a < nc; a++) {
                            for (int b = a + 1; b < nc; b++) {
                                int sw = desc ? (cc[cols[b]] > cc[cols[a]]) : (cc[cols[b]] < cc[cols[a]]);
                                if (sw) { uint8_t t = cols[a]; cols[a] = cols[b]; cols[b] = t; }
                            }
                        }
                        if (horiz) { out->h = 1; out->w = nc; for (int k = 0; k < nc; k++) out->c[k] = cols[k]; }
                        else { out->h = nc; out->w = 1; for (int k = 0; k < nc; k++) out->c[k] = cols[k]; }
                        if (pass == 0 && !g_eq(out, &T->tr_out[i])) { gs.valid = 0; break; }
                    }
                }
                if (gs.valid) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "w5_col_rank:b%d_d%d_h%d", bgm, desc, horiz);
                    task_record(T, gs.te, 9, nm);
                }
            }
        }
    }

    /* 5E-iii: Uniform outer border strip removal (`k = 1..4`) */
    for (int pad = 1; pad <= 4; pad++) {
        GridSet gs; gs.valid = 1;
        for (int i = 0; i < T->n_tr; i++) {
            if (base->tr[i].h - 2 * pad != T->tr_out[i].h || base->tr[i].w - 2 * pad != T->tr_out[i].w) { gs.valid = 0; break; }
            gs.tr[i].h = T->tr_out[i].h; gs.tr[i].w = T->tr_out[i].w;
            for (int r = 0; r < gs.tr[i].h; r++)
                for (int c = 0; c < gs.tr[i].w; c++)
                    g_set(&gs.tr[i], r, c, g_at(&base->tr[i], r + pad, c + pad));
        }
        if (!gs.valid) continue;
        for (int i = 0; i < T->n_te; i++) {
            int nh = base->te[i].h - 2 * pad, nw = base->te[i].w - 2 * pad;
            if (nh < 1 || nw < 1) { gs.valid = 0; break; }
            gs.te[i].h = nh; gs.te[i].w = nw;
            for (int r = 0; r < nh; r++)
                for (int c = 0; c < nw; c++)
                    g_set(&gs.te[i], r, c, g_at(&base->te[i], r + pad, c + pad));
        }
        if (gs.valid) {
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "w5_unpad:%d", pad);
            check_and_record(T, &gs, 7, nm, 1, 1);
        }
    }

    /* 5E-iv: Hollow uniform-border rectangle interior extraction (unique / largest / smallest / most-nonbg) */
    for (int sel = 0; sel < 4; sel++) {
        if (now_ms() >= T->deadline_ms) return;
        GridSet gs; gs.valid = 1;
        for (int pass = 0; pass < 2 && gs.valid; pass++) {
            int cnt = (pass == 0) ? T->n_tr : T->n_te;
            for (int i = 0; i < cnt; i++) {
                const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                uint8_t bg = g_bg(in, 0);
                ObjList ol; extract_objects(in, bg, 0, &ol);
                int best = -1, best_sc = (sel == 2) ? 999999 : -1, nf = 0;
                for (int oi = 0; oi < ol.n; oi++) {
                    const Obj *o = &ol.o[oi];
                    if (!o->is_hollow_frame || o->bh < 3 || o->bw < 3) continue;
                    nf++;
                    int ih = o->bh - 2, iw = o->bw - 2;
                    int sc = ih * iw;
                    if (sel == 3) {
                        sc = 0;
                        for (int r = o->r0 + 1; r < o->r1; r++)
                            for (int c = o->c0 + 1; c < o->c1; c++) if (g_at(in, r, c) != bg) sc++;
                    }
                    if (sel == 0) best = oi;
                    else if (sel == 2) { if (sc < best_sc) { best_sc = sc; best = oi; } }
                    else { if (sc > best_sc) { best_sc = sc; best = oi; } }
                }
                if (best < 0 || (sel == 0 && nf != 1)) { gs.valid = 0; break; }
                const Obj *o = &ol.o[best];
                Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                out->h = o->bh - 2; out->w = o->bw - 2;
                for (int r = 0; r < out->h; r++)
                    for (int c = 0; c < out->w; c++)
                        g_set(out, r, c, g_at(in, o->r0 + 1 + r, o->c0 + 1 + c));
            }
        }
        if (gs.valid) {
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "w5_frame_in:s%d", sel);
            check_and_record(T, &gs, 10, nm, 1, 1);
        }
    }
}

/* 5F: Seed-flood multicolor components, single-target-color object table, & pixel-in-object degree/seam recolor */
static void try_wave5_fg_recolor_advanced(Task *T, const GridSet *base) {
    if (!T->all_same_dim) return;
    /* 5F-i: Multicolor component (4/8-conn) flood to minority/majority/unique-non-neutral seed color */
    for (int pm = 2; pm <= 3; pm++) {
        for (int smode = 0; smode < 3; smode++) { /* 0: rarest color in comp, 1: mode color, 2: rarest only when count==1 */
            if (now_ms() >= T->deadline_ms) return;
            GridSet gs; gs.valid = 1;
            for (int pass = 0; pass < 2 && gs.valid; pass++) {
                int cnt = (pass == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt; i++) {
                    const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                    Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                    uint8_t bg = g_bg(in, 0);
                    ObjList ol; extract_objects(in, bg, pm, &ol);
                    *out = *in;
                    int any_chg = 0;
                    for (int oi = 0; oi < ol.n; oi++) {
                        const Obj *o = &ol.o[oi];
                        if (o->n_colors < 2) continue;
                        int cc[10] = {0};
                        for (int t = 0; t < o->cell_len; t++) cc[in->c[ol.cells[o->cell_off + t]]]++;
                        int pick = -1, best = (smode == 1) ? -1 : 999999, tie = 0;
                        for (int c = 0; c < 10; c++) {
                            if (c == bg || cc[c] == 0) continue;
                            if (smode == 1) {
                                if (cc[c] > best) { best = cc[c]; pick = c; tie = 0; }
                                else if (cc[c] == best) tie = 1;
                            } else {
                                if (cc[c] < best) { best = cc[c]; pick = c; tie = 0; }
                                else if (cc[c] == best) tie = 1;
                            }
                        }
                        if (pick >= 0 && !tie && (smode != 2 || best == 1)) {
                            for (int t = 0; t < o->cell_len; t++) out->c[ol.cells[o->cell_off + t]] = (uint8_t)pick;
                            any_chg = 1;
                        }
                    }
                    if (!any_chg || (pass == 0 && !g_eq(out, &T->tr_out[i]))) { gs.valid = 0; break; }
                }
            }
            if (gs.valid) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "w5_comp_seed:p%d_m%d", pm, smode);
                task_record(T, gs.te, 10, nm);
            }
        }
    }

    /* 5F-ii: Single-target-color filtered multi-rule object recolor (leaves all non-target colors untouched!) */
    int chg_mask = 0;
    for (int i = 0; i < T->n_tr; i++) {
        int n = base->tr[i].h * base->tr[i].w;
        for (int k = 0; k < n; k++)
            if (base->tr[i].c[k] != T->tr_out[i].c[k]) chg_mask |= (1 << base->tr[i].c[k]);
    }
    int n_chg_cols = 0, only_c = -1;
    for (int c = 0; c < 10; c++) if (chg_mask & (1 << c)) { n_chg_cols++; only_c = c; }
    if (n_chg_cols == 1 && only_c >= 0) {
        for (int pm = 0; pm <= 1; pm++) {
            ObjList ols[MAX_PAIRS];
            uint8_t tgt_col[MAX_PAIRS][MAX_OBJS];
            int uok = 1, n_tgt = 0;
            for (int i = 0; i < T->n_tr && uok; i++) {
                uint8_t bg = g_bg(&base->tr[i], 0);
                if (only_c == bg) { uok = 0; break; }
                extract_objects(&base->tr[i], bg, pm, &ols[i]);
                for (int oi = 0; oi < ols[i].n; oi++) {
                    const Obj *o = &ols[i].o[oi];
                    if ((int)o->color != only_c) continue;
                    uint8_t c0 = T->tr_out[i].c[ols[i].cells[o->cell_off]];
                    for (int t = 1; t < o->cell_len; t++)
                        if (T->tr_out[i].c[ols[i].cells[o->cell_off + t]] != c0) { uok = 0; break; }
                    if (!uok) break;
                    tgt_col[i][oi] = c0;
                    n_tgt++;
                }
            }
            if (!uok || n_tgt < 2) continue;
            for (int fm = 0; fm <= 28; fm++) {
                if (now_ms() >= T->deadline_ms) return;
                uint64_t keys[64]; uint8_t vals[64]; int nk = 0, clash = 0;
                for (int i = 0; i < T->n_tr && !clash; i++) {
                    for (int oi = 0; oi < ols[i].n; oi++) {
                        if ((int)ols[i].o[oi].color != only_c) continue;
                        uint64_t k = w5_obj_key(&base->tr[i], &ols[i], oi, fm);
                        uint8_t v = tgt_col[i][oi];
                        int f = -1;
                        for (int j = 0; j < nk; j++) if (keys[j] == k) { f = j; break; }
                        if (f >= 0) { if (vals[f] != v) { clash = 1; break; } }
                        else if (nk < 64) { keys[nk] = k; vals[nk] = v; nk++; }
                        else { clash = 1; break; }
                    }
                }
                if (clash || nk < 2 || nk > 8 || (n_tgt >= 4 && nk * 4 > n_tgt * 3 && fm <= 7)) continue;
                Grid te_p[MAX_TEST]; int te_ok = 1;
                for (int i = 0; i < T->n_te && te_ok; i++) {
                    const Grid *g = &base->te[i];
                    te_p[i] = *g;
                    ObjList ol; extract_objects(g, g_bg(g, 0), pm, &ol);
                    for (int oi = 0; oi < ol.n; oi++) {
                        if ((int)ol.o[oi].color != only_c) continue;
                        uint64_t k = w5_obj_key(g, &ol, oi, fm);
                        int f = -1;
                        for (int j = 0; j < nk; j++) if (keys[j] == k) { f = vals[j]; break; }
                        if (f < 0) { te_ok = 0; break; }
                        for (int t = 0; t < ol.o[oi].cell_len; t++) te_p[i].c[ol.cells[ol.o[oi].cell_off + t]] = (uint8_t)f;
                    }
                }
                if (te_ok) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "w5_col_tbl:c%d_p%d_f%d_k%d", only_c, pm, fm, nk);
                    task_record(T, te_p, 12 + nk * 2, nm);
                }
            }
            /* Also try: recolor only `only_c` objects by their touching (4/8-adj) non-bg neighbor color! */
            for (int rmode = 0; rmode < 2; rmode++) {
                static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1}, dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};
                int nd = rmode == 0 ? 4 : 8;
                GridSet gs; gs.valid = 1;
                for (int pass = 0; pass < 2 && gs.valid; pass++) {
                    int cnt = (pass == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt; i++) {
                        const Grid *g = (pass == 0) ? &base->tr[i] : &base->te[i];
                        Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                        *out = *g;
                        uint8_t bg = g_bg(g, 0);
                        ObjList ol; extract_objects(g, bg, pm, &ol);
                        int h = g->h, w = g->w;
                        for (int oi = 0; oi < ol.n; oi++) {
                            const Obj *o = &ol.o[oi];
                            if ((int)o->color != only_c) continue;
                            int cc[10] = {0};
                            for (int t = 0; t < o->cell_len; t++) {
                                int idx = ol.cells[o->cell_off + t];
                                int r = idx / w, c = idx % w;
                                for (int d = 0; d < nd; d++) {
                                    int nr = r + dr8[d], nc = c + dc8[d];
                                    if (nr >= 0 && nr < h && nc >= 0 && nc < w && ol.owner[nr * w + nc] != oi) {
                                        uint8_t cv = g_at(g, nr, nc);
                                        if (cv != bg && (int)cv != only_c) cc[cv]++;
                                    }
                                }
                            }
                            int bc = -1, bv = 0, tie = 0;
                            for (int c = 0; c < 10; c++) {
                                if (cc[c] > bv) { bv = cc[c]; bc = c; tie = 0; }
                                else if (cc[c] == bv && bv > 0) tie = 1;
                            }
                            if (bc >= 0 && !tie) {
                                for (int t = 0; t < o->cell_len; t++) out->c[ol.cells[o->cell_off + t]] = (uint8_t)bc;
                            }
                        }
                        if (pass == 0 && !g_eq(out, &T->tr_out[i])) { gs.valid = 0; break; }
                    }
                }
                if (gs.valid) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "w5_tgt_touch:c%d_p%d_r%d", only_c, pm, rmode);
                    task_record(T, gs.te, 11, nm);
                }
            }
        }
    }

    /* 5F-iii: Pixel-level local structural recolor (`(in_col, feat) -> out_col`, bg unchanged) */
    for (int pf = 0; pf < 7; pf++) {
        /* 0: n4_nonbg, 1: n8_nonbg, 2: n4_same, 3: n8_same, 4: is_interior4, 5: (r+c)%2, 6: touches_diff_nonbg4 */
        if (now_ms() >= T->deadline_ms) return;
        int tbl[128]; int tcnt[128];
        for (int k = 0; k < 128; k++) { tbl[k] = -1; tcnt[k] = 0; }
        int ok = 1, chg = 0;
        static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1}, dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};
        for (int i = 0; i < T->n_tr && ok; i++) {
            const Grid *in = &base->tr[i], *to = &T->tr_out[i];
            uint8_t bg = g_bg(in, 0);
            int h = in->h, w = in->w;
            for (int r = 0; r < h && ok; r++) {
                for (int c = 0; c < w; c++) {
                    uint8_t iv = g_at(in, r, c), ov = g_at(to, r, c);
                    if (iv == bg) { if (ov != bg) { ok = 0; break; } continue; }
                    int fv = 0;
                    if (pf <= 4 || pf == 6) {
                        int nd = (pf == 1 || pf == 3) ? 8 : 4;
                        for (int d = 0; d < nd; d++) {
                            int nr = r + dr8[d], nc = c + dc8[d];
                            if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                                uint8_t nv = g_at(in, nr, nc);
                                if ((pf == 0 || pf == 1 || pf == 4) && nv != bg) fv++;
                                else if ((pf == 2 || pf == 3) && nv == iv) fv++;
                                else if (pf == 6 && nv != bg && nv != iv) fv = 1;
                            }
                        }
                        if (pf == 4) fv = (fv == 4) ? 1 : 0;
                    } else {
                        fv = (r + c) & 1;
                    }
                    int key = (int)iv * 10 + fv;
                    if (key >= 128) { ok = 0; break; }
                    if (tbl[key] < 0) tbl[key] = (int)ov;
                    else if (tbl[key] != (int)ov) { ok = 0; break; }
                    tcnt[key]++;
                    if (ov != iv) chg++;
                }
            }
        }
        if (!ok || chg == 0) continue;
        Grid te_p[MAX_TEST]; int te_ok = 1;
        for (int i = 0; i < T->n_te && te_ok; i++) {
            const Grid *in = &base->te[i];
            te_p[i] = *in;
            uint8_t bg = g_bg(in, 0);
            int h = in->h, w = in->w;
            for (int r = 0; r < h && te_ok; r++) {
                for (int c = 0; c < w; c++) {
                    uint8_t iv = g_at(in, r, c);
                    if (iv == bg) continue;
                    int fv = 0;
                    if (pf <= 4 || pf == 6) {
                        int nd = (pf == 1 || pf == 3) ? 8 : 4;
                        for (int d = 0; d < nd; d++) {
                            int nr = r + dr8[d], nc = c + dc8[d];
                            if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                                uint8_t nv = g_at(in, nr, nc);
                                if ((pf == 0 || pf == 1 || pf == 4) && nv != bg) fv++;
                                else if ((pf == 2 || pf == 3) && nv == iv) fv++;
                                else if (pf == 6 && nv != bg && nv != iv) fv = 1;
                            }
                        }
                        if (pf == 4) fv = (fv == 4) ? 1 : 0;
                    } else {
                        fv = (r + c) & 1;
                    }
                    int key = (int)iv * 10 + fv;
                    if (tbl[key] < 0) { te_ok = 0; break; }
                    g_set(&te_p[i], r, c, (uint8_t)tbl[key]);
                }
            }
        }
        if (te_ok) {
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "w5_px_deg:f%d", pf);
            task_record(T, te_p, 12, nm);
        }
    }
}

/* 5G: Per-object bbox fill/frame, per-object symmetry completion, row/col intersection crosshair, 3->4 rect corner, cavity seed fill */
static void try_wave5_draw_on_bg(Task *T, const GridSet *base) {
    if (!T->all_same_dim) return;
    /* Quick gate: does output keep all non-bg input pixels intact? (or allow minor override in bbox) */
    int new_mask = 0;
    for (int i = 0; i < T->n_tr; i++) {
        int n = base->tr[i].h * base->tr[i].w;
        for (int k = 0; k < n; k++)
            if (base->tr[i].c[k] != T->tr_out[i].c[k]) new_mask |= (1 << T->tr_out[i].c[k]);
    }
    if (!new_mask) return;

    /* 5G-i: Per-object bounding-box fill (bmode=0) or hollow bbox frame (bmode=1) or per-object H/V/HV symmetry (bmode=2,3,4) */
    for (int pm = 0; pm <= 2; pm += 2) {
        for (int bmode = 0; bmode < 5; bmode++) {
            for (int fc = -1; fc < 10; fc++) {
                if (fc >= 0 && !(new_mask & (1 << fc))) continue;
                if (now_ms() >= T->deadline_ms) return;
                GridSet gs; gs.valid = 1;
                for (int pass = 0; pass < 2 && gs.valid; pass++) {
                    int cnt = (pass == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt; i++) {
                        const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                        Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                        uint8_t bg = g_bg(in, 0);
                        ObjList ol; extract_objects(in, bg, pm, &ol);
                        *out = *in;
                        for (int oi = 0; oi < ol.n; oi++) {
                            const Obj *o = &ol.o[oi];
                            if (o->bh < 2 && o->bw < 2) continue;
                            uint8_t pc = (fc < 0) ? o->color : (uint8_t)fc;
                            if (bmode <= 1) {
                                for (int r = o->r0; r <= o->r1; r++) {
                                    for (int c = o->c0; c <= o->c1; c++) {
                                        if (bmode == 1 && r > o->r0 && r < o->r1 && c > o->c0 && c < o->c1) continue;
                                        if (g_at(out, r, c) == bg) g_set(out, r, c, pc);
                                    }
                                }
                            } else {
                                for (int t = 0; t < o->cell_len; t++) {
                                    int idx = ol.cells[o->cell_off + t];
                                    int r = idx / in->w, c = idx % in->w;
                                    uint8_t v = (fc < 0) ? g_at(in, r, c) : (uint8_t)fc;
                                    int mr = o->r0 + o->r1 - r, mc = o->c0 + o->c1 - c;
                                    if ((bmode == 2 || bmode == 4) && g_at(out, mr, c) == bg) g_set(out, mr, c, v);
                                    if ((bmode == 3 || bmode == 4) && g_at(out, r, mc) == bg) g_set(out, r, mc, v);
                                    if (bmode == 4 && g_at(out, mr, mc) == bg) g_set(out, mr, mc, v);
                                }
                            }
                        }
                        if (pass == 0 && !g_eq(out, &T->tr_out[i])) { gs.valid = 0; break; }
                    }
                }
                if (gs.valid) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "w5_obj_draw:p%d_m%d_c%d", pm, bmode, fc);
                    task_record(T, gs.te, 11 + (fc >= 0 ? 1 : 0), nm);
                }
            }
        }
    }

    /* 5G-ii: Row-and-Col intersection crosshair (bg cell whose row AND col contain same non-bg color, or any non-bg) */
    for (int same_c = 0; same_c < 2; same_c++) {
        for (int fc = -1; fc < 10; fc++) {
            if (fc == -1 && !same_c) continue;
            if (fc >= 0 && !(new_mask & (1 << fc))) continue;
            GridSet gs; gs.valid = 1;
            for (int pass = 0; pass < 2 && gs.valid; pass++) {
                int cnt = (pass == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt; i++) {
                    const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                    Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                    uint8_t bg = g_bg(in, 0);
                    int h = in->h, w = in->w;
                    int rm[MAX_DIM] = {0}, cm[MAX_DIM] = {0};
                    for (int r = 0; r < h; r++)
                        for (int c = 0; c < w; c++)
                            if (g_at(in, r, c) != bg) { rm[r] |= (1 << g_at(in, r, c)); cm[c] |= (1 << g_at(in, r, c)); }
                    *out = *in;
                    for (int r = 0; r < h; r++) {
                        for (int c = 0; c < w; c++) {
                            if (g_at(in, r, c) != bg) continue;
                            if (same_c) {
                                int both = rm[r] & cm[c];
                                if (both && (both & (both - 1)) == 0) {
                                    int col = 0; while (!(both & (1 << col))) col++;
                                    g_set(out, r, c, (fc < 0) ? (uint8_t)col : (uint8_t)fc);
                                }
                            } else if (rm[r] && cm[c]) {
                                g_set(out, r, c, (uint8_t)fc);
                            }
                        }
                    }
                    if (pass == 0 && !g_eq(out, &T->tr_out[i])) { gs.valid = 0; break; }
                }
            }
            if (gs.valid) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "w5_rc_cross:s%d_c%d", same_c, fc);
                task_record(T, gs.te, 10 + (fc >= 0 ? 1 : 0), nm);
            }
        }
    }

    /* 5G-iii: 3-of-4 rectangle corner completion (axis-aligned same-color corners) */
    for (int fc = -1; fc < 10; fc++) {
        if (fc >= 0 && !(new_mask & (1 << fc))) continue;
        GridSet gs; gs.valid = 1;
        for (int pass = 0; pass < 2 && gs.valid; pass++) {
            int cnt = (pass == 0) ? T->n_tr : T->n_te;
            for (int i = 0; i < cnt; i++) {
                const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                uint8_t bg = g_bg(in, 0);
                int h = in->h, w = in->w;
                *out = *in;
                int added = 0;
                for (int r1 = 0; r1 < h; r1++) {
                    for (int c1 = 0; c1 < w; c1++) {
                        uint8_t v = g_at(in, r1, c1);
                        if (v == bg) continue;
                        for (int r2 = r1 + 1; r2 < h; r2++) {
                            for (int c2 = c1 + 1; c2 < w; c2++) {
                                int cnt_v = (g_at(in, r1, c1) == v) + (g_at(in, r1, c2) == v) +
                                            (g_at(in, r2, c1) == v) + (g_at(in, r2, c2) == v);
                                if (cnt_v != 3) continue;
                                uint8_t pc = (fc < 0) ? v : (uint8_t)fc;
                                if (g_at(in, r1, c2) == bg) { g_set(out, r1, c2, pc); added = 1; }
                                else if (g_at(in, r2, c1) == bg) { g_set(out, r2, c1, pc); added = 1; }
                                else if (g_at(in, r2, c2) == bg) { g_set(out, r2, c2, pc); added = 1; }
                            }
                        }
                    }
                }
                if (!added || (pass == 0 && !g_eq(out, &T->tr_out[i]))) { gs.valid = 0; break; }
            }
        }
        if (gs.valid) {
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "w5_rect3:c%d", fc);
            task_record(T, gs.te, 11, nm);
        }
    }

    /* 5G-iv: Enclosed hollow cavity flood-fill from unique interior seed pixel (or frame color) */
    for (int fmode = 0; fmode < 2; fmode++) { /* 0: seed pixel inside frame interior; 1: surrounding frame color */
        GridSet gs; gs.valid = 1;
        for (int pass = 0; pass < 2 && gs.valid; pass++) {
            int cnt = (pass == 0) ? T->n_tr : T->n_te;
            for (int i = 0; i < cnt; i++) {
                const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                uint8_t bg = g_bg(in, 0);
                int h = in->h, w = in->w;
                ObjList ol; extract_objects(in, bg, 0, &ol);
                *out = *in;
                int filled = 0;
                for (int oi = 0; oi < ol.n; oi++) {
                    const Obj *o = &ol.o[oi];
                    if (o->n_holes == 0 || o->bh < 3 || o->bw < 3) continue;
                    /* Flood exterior bg restricted to ignoring interior non-o pixels */
                    uint8_t vis[MAX_CELLS]; memset(vis, 0, (size_t)(h * w));
                    int16_t q[MAX_CELLS]; int qh = 0, qt = 0;
                    for (int r = 0; r < h; r++) {
                        for (int c = 0; c < w; c++) {
                            if (r == 0 || r == h - 1 || c == 0 || c == w - 1) {
                                int idx = r * w + c;
                                if (ol.owner[idx] != oi && !vis[idx]) { vis[idx] = 1; q[qt++] = (int16_t)idx; }
                            }
                        }
                    }
                    static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
                    while (qh < qt) {
                        int idx = q[qh++];
                        int r = idx / w, c = idx % w;
                        for (int d = 0; d < 4; d++) {
                            int nr = r + dr4[d], nc = c + dc4[d];
                            if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                                int ni = nr * w + nc;
                                if (ol.owner[ni] != oi && !vis[ni]) { vis[ni] = 1; q[qt++] = (int16_t)ni; }
                            }
                        }
                    }
                    int seed = -1, clash = 0;
                    for (int idx = 0; idx < h * w; idx++) {
                        if (!vis[idx] && ol.owner[idx] != oi && in->c[idx] != bg) {
                            if (seed < 0) seed = in->c[idx];
                            else if (seed != in->c[idx]) clash = 1;
                        }
                    }
                    uint8_t pc = bg;
                    if (fmode == 0 && seed >= 0 && !clash) pc = (uint8_t)seed;
                    else if (fmode == 1) pc = o->color;
                    else continue;
                    for (int idx = 0; idx < h * w; idx++) {
                        if (!vis[idx] && ol.owner[idx] != oi && out->c[idx] == bg) { out->c[idx] = pc; filled = 1; }
                    }
                }
                if (!filled || (pass == 0 && !g_eq(out, &T->tr_out[i]))) { gs.valid = 0; break; }
            }
        }
        if (gs.valid) {
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "w5_cav_seed:m%d", fmode);
            task_record(T, gs.te, 10, nm);
        }
    }
}

/* 5H: Dynamic single-color crop, 1x1 aggregate color summary, and non-uniform divider lattice reduction */
static void try_wave5_crop_and_lattice(Task *T, const GridSet *base) {
    /* 5H-i: Dynamic single-color bbox crop (0: rarest non-bg, 1: mode non-bg, 2: fixed col 1..9) */
    for (int keep_only = 0; keep_only < 2; keep_only++) {
        for (int cm = -2; cm < 10; cm++) {
            if (cm == 0) continue;
            GridSet gs; gs.valid = 1;
            for (int pass = 0; pass < 2 && gs.valid; pass++) {
                int cnt = (pass == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt; i++) {
                    const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                    uint8_t bg = g_bg(in, 0);
                    int h = in->h, w = in->w;
                    int tc = cm;
                    if (cm < 0) {
                        int cc[10] = {0};
                        for (int k = 0; k < h * w; k++) cc[in->c[k]]++;
                        int best = (cm == -1) ? -1 : 999999, pick = -1, tie = 0;
                        for (int c = 0; c < 10; c++) {
                            if (c == bg || cc[c] == 0) continue;
                            if (cm == -1) {
                                if (cc[c] > best) { best = cc[c]; pick = c; tie = 0; }
                                else if (cc[c] == best) tie = 1;
                            } else {
                                if (cc[c] < best) { best = cc[c]; pick = c; tie = 0; }
                                else if (cc[c] == best) tie = 1;
                            }
                        }
                        if (pick < 0 || tie) { gs.valid = 0; break; }
                        tc = pick;
                    }
                    int r0 = h, r1 = -1, c0 = w, c1 = -1;
                    for (int r = 0; r < h; r++)
                        for (int c = 0; c < w; c++)
                            if (g_at(in, r, c) == (uint8_t)tc) {
                                if (r < r0) r0 = r;
                                if (r > r1) r1 = r;
                                if (c < c0) c0 = c;
                                if (c > c1) c1 = c;
                            }
                    if (r1 < r0) { gs.valid = 0; break; }
                    Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                    out->h = r1 - r0 + 1; out->w = c1 - c0 + 1;
                    if (out->h == h && out->w == w && !keep_only) { gs.valid = 0; break; }
                    for (int r = 0; r < out->h; r++)
                        for (int c = 0; c < out->w; c++) {
                            uint8_t v = g_at(in, r0 + r, c0 + c);
                            g_set(out, r, c, (keep_only && v != (uint8_t)tc) ? bg : v);
                        }
                }
            }
            if (gs.valid) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "w5_col_crop:m%d_k%d", cm, keep_only);
                check_and_record(T, &gs, 10, nm, 1, 1);
            }
        }
    }

    /* 5H-ii: Non-uniform divider lattice reduction (full uniform rows & cols of any divider color -> cell mode/rarest) */
    for (int cell_m = 0; cell_m < 2; cell_m++) { /* 0: mode non-bg, 1: rarest non-bg */
        GridSet gs; gs.valid = 1;
        for (int pass = 0; pass < 2 && gs.valid; pass++) {
            int cnt = (pass == 0) ? T->n_tr : T->n_te;
            for (int i = 0; i < cnt; i++) {
                const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                int h = in->h, w = in->w;
                uint8_t bg = g_bg(in, 0);
                int rdiv[MAX_DIM] = {0}, cdiv[MAX_DIM] = {0};
                int dcol = -1;
                for (int r = 0; r < h; r++) {
                    uint8_t c0 = g_at(in, r, 0);
                    int full = 1;
                    for (int c = 1; c < w; c++) if (g_at(in, r, c) != c0) { full = 0; break; }
                    if (full && c0 != bg) { rdiv[r] = 1; if (dcol < 0) dcol = c0; else if (dcol != c0) dcol = -2; }
                }
                for (int c = 0; c < w; c++) {
                    uint8_t c0 = g_at(in, 0, c);
                    int full = 1;
                    for (int r = 1; r < h; r++) if (g_at(in, r, c) != c0) { full = 0; break; }
                    if (full && c0 != bg) { cdiv[c] = 1; if (dcol < 0) dcol = c0; else if (dcol != c0) dcol = -2; }
                }
                if (dcol < 0) { gs.valid = 0; break; }
                int rs0[MAX_DIM], rs1[MAX_DIM], nr = 0;
                int cs0[MAX_DIM], cs1[MAX_DIM], nc = 0;
                int r = 0;
                while (r < h) {
                    while (r < h && rdiv[r]) r++;
                    if (r >= h) break;
                    int s = r; while (r < h && !rdiv[r]) r++;
                    rs0[nr] = s; rs1[nr] = r - 1; nr++;
                }
                int c = 0;
                while (c < w) {
                    while (c < w && cdiv[c]) c++;
                    if (c >= w) break;
                    int s = c; while (c < w && !cdiv[c]) c++;
                    cs0[nc] = s; cs1[nc] = c - 1; nc++;
                }
                if (nr * nc < 2 || (nr == h && nc == w)) { gs.valid = 0; break; }
                Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                out->h = nr; out->w = nc;
                for (int br = 0; br < nr; br++) {
                    for (int bc = 0; bc < nc; bc++) {
                        int cc[10] = {0};
                        for (int rr = rs0[br]; rr <= rs1[br]; rr++)
                            for (int cc_i = cs0[bc]; cc_i <= cs1[bc]; cc_i++)
                                cc[g_at(in, rr, cc_i)]++;
                        int pick = bg, best = (cell_m == 0) ? 0 : 999999;
                        for (int col = 0; col < 10; col++) {
                            if (col == bg || cc[col] == 0) continue;
                            if (cell_m == 0) { if (cc[col] > best) { best = cc[col]; pick = col; } }
                            else { if (cc[col] < best) { best = cc[col]; pick = col; } }
                        }
                        g_set(out, br, bc, (uint8_t)pick);
                    }
                }
            }
        }
        if (gs.valid) {
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "w5_lat_red:m%d", cell_m);
            check_and_record(T, &gs, 10, nm, 1, 1);
        }
    }

    /* 5H-iii: 1x1 global aggregate color output (mode, rarest, max-obj-area, max-holes, most-objects) */
    if (T->all_out_same && T->out_h0 == 1 && T->out_w0 == 1) {
        for (int am = 0; am < 5; am++) {
            GridSet gs; gs.valid = 1;
            for (int pass = 0; pass < 2 && gs.valid; pass++) {
                int cnt = (pass == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt; i++) {
                    const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                    uint8_t bg = g_bg(in, 0);
                    int pick = -1;
                    if (am <= 1) {
                        int cc[10] = {0};
                        for (int k = 0; k < in->h * in->w; k++) cc[in->c[k]]++;
                        int best = (am == 0) ? -1 : 999999;
                        for (int c = 0; c < 10; c++) {
                            if (c == bg || cc[c] == 0) continue;
                            if (am == 0 ? (cc[c] > best) : (cc[c] < best)) { best = cc[c]; pick = c; }
                        }
                    } else {
                        ObjList ol; extract_objects(in, bg, 0, &ol);
                        if (am == 4) {
                            int oc[10] = {0};
                            for (int oi = 0; oi < ol.n; oi++) oc[ol.o[oi].color]++;
                            int best = -1;
                            for (int c = 0; c < 10; c++) if (oc[c] > best) { best = oc[c]; pick = c; }
                        } else {
                            int best = -1;
                            for (int oi = 0; oi < ol.n; oi++) {
                                int sc = (am == 2) ? ol.o[oi].area : ol.o[oi].n_holes;
                                if (sc > best) { best = sc; pick = ol.o[oi].color; }
                            }
                        }
                    }
                    if (pick < 0) { gs.valid = 0; break; }
                    Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                    out->h = 1; out->w = 1; out->c[0] = (uint8_t)pick;
                    if (pass == 0 && !g_eq(out, &T->tr_out[i])) { gs.valid = 0; break; }
                }
            }
            if (gs.valid) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "w5_agg1x1:m%d", am);
                task_record(T, gs.te, 9, nm);
            }
        }
    }
}

/* 5I: Marker-anchored sprite stamping, equal-block panel algebra (OR/AND/XOR/MAJ/UNIQ), & periodic modal panel repair */
static void try_wave5_stamp_and_multiblock(Task *T, const GridSet *base) {
    /* 5I-i: Unique multi-pixel sprite stamped at every singleton marker pixel (centered or recolored to marker) */
    if (T->all_same_dim) {
        for (int pm = 2; pm <= 3; pm++) {
            for (int recol = 0; recol < 2; recol++) {
                for (int erase_src = 0; erase_src < 2; erase_src++) {
                    if (now_ms() >= T->deadline_ms) return;
                    GridSet gs; gs.valid = 1;
                    for (int pass = 0; pass < 2 && gs.valid; pass++) {
                        int cnt = (pass == 0) ? T->n_tr : T->n_te;
                        for (int i = 0; i < cnt; i++) {
                            const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                            Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                            uint8_t bg = g_bg(in, 2);
                            ObjList ol; extract_objects(in, bg, pm, &ol);
                            int sp = -1, n_big = 0, n_dot = 0;
                            for (int oi = 0; oi < ol.n; oi++) {
                                if (ol.o[oi].area >= 2) { sp = oi; n_big++; }
                                else n_dot++;
                            }
                            if (n_big != 1 || n_dot == 0) { gs.valid = 0; break; }
                            const Obj *so = &ol.o[sp];
                            int cr = (so->r0 + so->r1) / 2, cc = (so->c0 + so->c1) / 2;
                            /* If sprite is odd-sized bbox, use exact center; if multicolor with unique minority dot, check center */
                            *out = *in;
                            if (erase_src) {
                                for (int t = 0; t < so->cell_len; t++) out->c[ol.cells[so->cell_off + t]] = bg;
                            }
                            for (int oi = 0; oi < ol.n; oi++) {
                                if (oi == sp) continue;
                                int mr = ol.o[oi].r0, mc = ol.o[oi].c0;
                                uint8_t mcol = ol.o[oi].color;
                                /* Check if sprite contains a unique pixel of color mcol -> use it as anchor! */
                                int ar = cr, ac = cc, am = 0;
                                for (int t = 0; t < so->cell_len; t++) {
                                    int idx = ol.cells[so->cell_off + t];
                                    if (in->c[idx] == mcol) { ar = idx / in->w; ac = idx % in->w; am++; }
                                }
                                if (am != 1) { ar = cr; ac = cc; }
                                for (int t = 0; t < so->cell_len; t++) {
                                    int idx = ol.cells[so->cell_off + t];
                                    int sr = idx / in->w, sc = idx % in->w;
                                    int tr = mr + (sr - ar), tc = mc + (sc - ac);
                                    if (tr >= 0 && tr < in->h && tc >= 0 && tc < in->w) {
                                        g_set(out, tr, tc, recol ? mcol : in->c[idx]);
                                    }
                                }
                            }
                            if (pass == 0 && !g_eq(out, &T->tr_out[i])) { gs.valid = 0; break; }
                        }
                    }
                    if (gs.valid) {
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "w5_stamp:p%d_r%d_e%d", pm, recol, erase_src);
                        task_record(T, gs.te, 11, nm);
                    }
                }
            }
        }
        /* 5I-ii: Same-dim equal-block modal panel repair (fixes corrupted/occluded tile in periodic grid) */
        for (int sep = 0; sep <= 1; sep++) {
            int h0 = base->tr[0].h, w0 = base->tr[0].w;
            for (int nr = 1; nr <= 6; nr++) {
                if ((h0 + sep) % nr != 0) continue;
                int bh = (h0 + sep) / nr - sep;
                if (bh < 2) continue;
                for (int nc = 1; nc <= 6; nc++) {
                    if (nr * nc < 3 || nr * nc > 36) continue;
                    if ((w0 + sep) % nc != 0) continue;
                    int bw = (w0 + sep) / nc - sep;
                    if (bw < 2) continue;
                    if (now_ms() >= T->deadline_ms) return;
                    /* Check uniform sep color if sep==1 */
                    GridSet gs; gs.valid = 1;
                    for (int pass = 0; pass < 2 && gs.valid; pass++) {
                        int cnt = (pass == 0) ? T->n_tr : T->n_te;
                        for (int i = 0; i < cnt; i++) {
                            const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                            if ((in->h + sep) % (bh + sep) != 0 || (in->w + sep) % (bw + sep) != 0) { gs.valid = 0; break; }
                            int r_n = (in->h + sep) / (bh + sep), c_n = (in->w + sep) / (bw + sep);
                            if (r_n * c_n < 3) { gs.valid = 0; break; }
                            Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                            *out = *in;
                            uint8_t bg = g_bg(in, 0);
                            int chg = 0;
                            for (int r = 0; r < bh; r++) {
                                for (int c = 0; c < bw; c++) {
                                    int cc[10] = {0};
                                    for (int br = 0; br < r_n; br++)
                                        for (int bc = 0; bc < c_n; bc++)
                                            cc[g_at(in, br * (bh + sep) + r, bc * (bw + sep) + c)]++;
                                    int best = 0, mv = bg;
                                    for (int col = 0; col < 10; col++) if (cc[col] > best) { best = cc[col]; mv = col; }
                                    if (best * 2 > r_n * c_n) {
                                        for (int br = 0; br < r_n; br++) {
                                            for (int bc = 0; bc < c_n; bc++) {
                                                int rr = br * (bh + sep) + r, cc_i = bc * (bw + sep) + c;
                                                if (g_at(out, rr, cc_i) != (uint8_t)mv) { g_set(out, rr, cc_i, (uint8_t)mv); chg = 1; }
                                            }
                                        }
                                    }
                                }
                            }
                            if (!chg || (pass == 0 && !g_eq(out, &T->tr_out[i]))) { gs.valid = 0; break; }
                        }
                    }
                    if (gs.valid) {
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "w5_tile_maj:s%d_%dx%d", sep, bh, bw);
                        task_record(T, gs.te, 11, nm);
                    }
                }
            }
        }
    }

    /* 5I-iii: Multi-block (3..36 panels) reduction to single panel via OR/AND/XOR/MAJ/UNIQ_NONBG/MODE_NONBG */
    if (T->all_out_same && T->out_h0 >= 2 && T->out_w0 >= 2) {
        int oh = T->out_h0, ow = T->out_w0;
        for (int sep = 0; sep <= 1; sep++) {
            int ok_d = 1;
            for (int i = 0; i < T->n_tr; i++) {
                if ((base->tr[i].h + sep) % (oh + sep) != 0 || (base->tr[i].w + sep) % (ow + sep) != 0) { ok_d = 0; break; }
                int nb = ((base->tr[i].h + sep) / (oh + sep)) * ((base->tr[i].w + sep) / (ow + sep));
                if (nb < 2 || nb > 36) { ok_d = 0; break; }
            }
            if (!ok_d) continue;
            for (int op = 0; op < 5; op++) { /* 0: OR(last), 1: AND, 2: XOR(odd), 3: MAJ(all), 4: UNIQ(count==1) */
                GridSet gs; gs.valid = 1;
                for (int pass = 0; pass < 2 && gs.valid; pass++) {
                    int cnt = (pass == 0) ? T->n_tr : T->n_te;
                    for (int i = 0; i < cnt; i++) {
                        const Grid *in = (pass == 0) ? &base->tr[i] : &base->te[i];
                        if ((in->h + sep) % (oh + sep) != 0 || (in->w + sep) % (ow + sep) != 0) { gs.valid = 0; break; }
                        int nr = (in->h + sep) / (oh + sep), nc = (in->w + sep) / (ow + sep);
                        int nb = nr * nc;
                        uint8_t bg = g_bg(in, 0);
                        Grid *out = (pass == 0) ? &gs.tr[i] : &gs.te[i];
                        out->h = oh; out->w = ow;
                        for (int r = 0; r < oh; r++) {
                            for (int c = 0; c < ow; c++) {
                                int nz = 0, last_c = bg, cc[10] = {0};
                                for (int br = 0; br < nr; br++) {
                                    for (int bc = 0; bc < nc; bc++) {
                                        uint8_t v = g_at(in, br * (oh + sep) + r, bc * (ow + sep) + c);
                                        cc[v]++;
                                        if (v != bg) { nz++; last_c = v; }
                                    }
                                }
                                uint8_t res = bg;
                                if (op == 0) res = (uint8_t)last_c;
                                else if (op == 1) res = (nz == nb) ? (uint8_t)last_c : bg;
                                else if (op == 2) res = (nz & 1) ? (uint8_t)last_c : bg;
                                else if (op == 3) {
                                    int best = 0;
                                    for (int col = 0; col < 10; col++) if (cc[col] > best) { best = cc[col]; res = (uint8_t)col; }
                                } else {
                                    res = (nz == 1) ? (uint8_t)last_c : bg;
                                }
                                g_set(out, r, c, res);
                            }
                        }
                    }
                }
                if (gs.valid) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "w5_mblk:s%d_o%d", sep, op);
                    check_and_record(T, &gs, 10, nm, 1, 1);
                }
            }
        }
    }
}

static void try_universal_wave5(Task *T, const GridSet *base) {
    if (now_ms() >= T->deadline_ms) return;
    try_wave5_incontext_legend_binding(T, base);
    if (now_ms() >= T->deadline_ms) return;
    try_wave5_global_prop_recolor(T, base);
    if (now_ms() >= T->deadline_ms) return;
    try_wave5_fg_recolor_advanced(T, base);
    if (now_ms() >= T->deadline_ms) return;
    try_wave5_draw_on_bg(T, base);
    if (now_ms() >= T->deadline_ms) return;
    try_wave5_stamp_and_multiblock(T, base);
    if (now_ms() >= T->deadline_ms) return;
    try_wave5_object_relational_move(T, base);
    if (now_ms() >= T->deadline_ms) return;
    try_wave5_multistep_ca_and_rays(T, base);
    if (now_ms() >= T->deadline_ms) return;
    try_wave5_divider_subgrid_and_summary(T, base);
    if (now_ms() >= T->deadline_ms) return;
    try_wave5_crop_and_lattice(T, base);
}

static void try_universal_wave4(Task *T, const GridSet *base) {
    if (now_ms() >= T->deadline_ms) return;
    try_wave4_panel_key_legend(T, base);
    if (now_ms() >= T->deadline_ms) return;
    try_wave4_frames_and_borders(T, base);
    if (now_ms() >= T->deadline_ms) return;
    try_wave4_bfs_and_cavities(T, base);
    if (now_ms() >= T->deadline_ms) return;
    try_wave4_subpatch_rewrite(T, base);
    if (now_ms() >= T->deadline_ms) return;
    try_wave4_poly_patch_and_obj_rewrite(T, base);
    if (now_ms() >= T->deadline_ms) return;
    try_wave4_lines_hull_and_sym(T, base);
    if (now_ms() >= T->deadline_ms) return;
    try_wave4_rays_and_periodic_extrap(T, base);
    if (now_ms() >= T->deadline_ms) return;
    try_wave4_coevolve_obj_2step(T, base);
    if (now_ms() >= T->deadline_ms) return;
    try_universal_wave5(T, base);
}

/* --------------------- Mirror Line, Shift, Lattice Collapse, Histograms --------------------- */
/* Panel / framed-strip 1D & 2D periodic denoising & repair */
static int op_panel_periodic_repair(const Grid *in, Grid *out, int per_row_mode) {
    int h = in->h, w = in->w;
    Grid rep = *in;
    int any_repaired = 0;

    /* Find framed rectangular panels (r0..r1, c0..c1) with uniform border color bcol */
    int found_panel = 0;
    for (int r0 = 0; r0 + 2 < h; r0++) {
        for (int c0 = 0; c0 + 4 < w; c0++) {
            uint8_t bcol = g_at(in, r0, c0);
            /* Walk right along top border */
            int c1 = c0;
            while (c1 + 1 < w && g_at(in, r0, c1 + 1) == bcol) c1++;
            if (c1 - c0 < 4) continue;
            /* Check if top border row is immediately above interior (avoid matching inside solid blocks) */
            if (r0 > 0 && g_at(in, r0 - 1, c0 + 1) == bcol && g_at(in, r0, c0 + 1) == bcol) {
                /* Only skip if previous row also had full bcol across c0..c1 */
                int prev_all = 1;
                for (int c = c0; c <= c1; c++) if (g_at(in, r0 - 1, c) != bcol) { prev_all = 0; break; }
                if (prev_all) continue;
            }
            int r1 = r0 + 1;
            while (r1 < h && g_at(in, r1, c0) == bcol && g_at(in, r1, c1) == bcol) {
                /* Stop at the first bottom-closing full-bcol row after at least 1 interior row */
                if (r1 - r0 >= 2) {
                    int all_b = 1;
                    for (int c = c0; c <= c1; c++) if (g_at(in, r1, c) != bcol) { all_b = 0; break; }
                    if (all_b) break;
                }
                r1++;
            }
            if (r1 >= h || r1 - r0 < 2) continue;
            int ok_bot = 1;
            for (int c = c0; c <= c1; c++) if (g_at(in, r1, c) != bcol) { ok_bot = 0; break; }
            if (!ok_bot) continue;
            if (r0 > 0 && c0 > 0 && g_at(in, r0 - 1, c0) == bcol && g_at(in, r0, c0 - 1) == bcol) continue;
            int ir0 = r0 + 1, ic0 = c0 + 1, ir1 = r1 - 1, ic1 = c1 - 1;
            int ih = ir1 - ir0 + 1, iw = ic1 - ic0 + 1;
            if (ih < 1 || iw < 3) continue;
            /* Skip if interior is uniformly solid bcol */
            int has_diff = 0;
            for (int r = ir0; r <= ir1 && !has_diff; r++)
                for (int c = ic0; c <= ic1; c++)
                    if (g_at(in, r, c) != bcol) { has_diff = 1; break; }
            if (!has_diff) continue;
            /* If an entire inner 1-px border of another color `pad` frames the interior, let that inner frame handle it */
            if (ir1 - ir0 >= 2 && ic1 - ic0 >= 4) {
                uint8_t pad = g_at(in, ir0, ic0);
                if (pad != bcol) {
                    int all_pad = 1;
                    for (int c = ic0; c <= ic1 && all_pad; c++)
                        if (g_at(in, ir0, c) != pad || g_at(in, ir1, c) != pad) all_pad = 0;
                    for (int r = ir0; r <= ir1 && all_pad; r++)
                        if (g_at(in, r, ic0) != pad || g_at(in, r, ic1) != pad) all_pad = 0;
                    if (all_pad) continue;
                }
            }
            found_panel = 1;
            if (per_row_mode) {
                for (int r = ir0; r <= ir1; r++) {
                    int best_p = 0, best_err = 9999;
                    uint8_t best_pat[12] = {0};
                    int maxp = iw / 2; if (maxp > 10) maxp = 10;
                    for (int pc = 1; pc <= maxp; pc++) {
                        uint8_t pat[12];
                        int err = 0;
                        for (int k = 0; k < pc; k++) {
                            int cnt[10] = {0};
                            for (int c = ic0 + k; c <= ic1; c += pc) cnt[g_at(in, r, c)]++;
                            int mc = 0, mn = -1;
                            for (int col = 0; col < 10; col++) if (cnt[col] > mn) { mn = cnt[col]; mc = col; }
                            pat[k] = (uint8_t)mc;
                            for (int c = ic0 + k; c <= ic1; c += pc) if (g_at(in, r, c) != pat[k]) err++;
                        }
                        if (err > 0 && err <= (iw / 4 + 1) && err < best_err) {
                            best_err = err; best_p = pc;
                            memcpy(best_pat, pat, (size_t)pc);
                        }
                    }
                    if (best_p > 0) {
                        for (int c = ic0; c <= ic1; c++) {
                            uint8_t v = best_pat[(c - ic0) % best_p];
                            if (g_at(&rep, r, c) != v) { g_set(&rep, r, c, v); any_repaired = 1; }
                        }
                    }
                }
            } else {
                int best_area = 9999, best_err = 9999, bpr = 0, bpc = 0;
                uint8_t bpat[64] = {0};
                int max_pr = ih < 7 ? ih : 7, max_pc = iw < 7 ? iw : 7;
                for (int pr = 1; pr <= max_pr; pr++) {
                    for (int pc = 1; pc <= max_pc; pc++) {
                        if (pr == ih && pc == iw) continue;
                        if (pr * pc > 48) continue;
                        uint8_t pat[64];
                        int err = 0;
                        for (int rr = 0; rr < pr; rr++) {
                            for (int cc = 0; cc < pc; cc++) {
                                int cnt[10] = {0};
                                for (int r = ir0 + rr; r <= ir1; r += pr)
                                    for (int c = ic0 + cc; c <= ic1; c += pc) cnt[g_at(in, r, c)]++;
                                int mc = 0, mn = -1;
                                for (int col = 0; col < 10; col++) if (cnt[col] > mn) { mn = cnt[col]; mc = col; }
                                pat[rr * pc + cc] = (uint8_t)mc;
                                for (int r = ir0 + rr; r <= ir1; r += pr)
                                    for (int c = ic0 + cc; c <= ic1; c += pc)
                                        if (g_at(in, r, c) != (uint8_t)mc) err++;
                            }
                        }
                        if (err > 0 && err <= ((ih * iw) / 5 + 1)) {
                            int area = pr * pc;
                            if (err < best_err || (err == best_err && area < best_area)) {
                                best_err = err; best_area = area; bpr = pr; bpc = pc;
                                memcpy(bpat, pat, (size_t)area);
                            }
                        }
                    }
                }
                if (bpr > 0) {
                    for (int r = ir0; r <= ir1; r++)
                        for (int c = ic0; c <= ic1; c++) {
                            uint8_t v = bpat[((r - ir0) % bpr) * bpc + ((c - ic0) % bpc)];
                            if (g_at(&rep, r, c) != v) { g_set(&rep, r, c, v); any_repaired = 1; }
                        }
                }
            }
        }
    }
    if (!found_panel && !per_row_mode && h >= 4 && w >= 4) {
        int best_err = 9999, bpr = 0, bpc = 0;
        uint8_t bpat[64] = {0};
        for (int pr = 1; pr <= (h < 7 ? h : 7); pr++) {
            for (int pc = 1; pc <= (w < 7 ? w : 7); pc++) {
                if (pr * pc > 48 || (pr == h && pc == w)) continue;
                uint8_t pat[64]; int err = 0;
                for (int rr = 0; rr < pr; rr++)
                    for (int cc = 0; cc < pc; cc++) {
                        int cnt[10] = {0};
                        for (int r = rr; r < h; r += pr)
                            for (int c = cc; c < w; c += pc) cnt[g_at(in, r, c)]++;
                        int mc = 0, mn = -1;
                        for (int col = 0; col < 10; col++) if (cnt[col] > mn) { mn = cnt[col]; mc = col; }
                        pat[rr * pc + cc] = (uint8_t)mc;
                        for (int r = rr; r < h; r += pr)
                            for (int c = cc; c < w; c += pc)
                                if (g_at(in, r, c) != (uint8_t)mc) err++;
                    }
                if (err > 0 && err <= ((h * w) / 8 + 1) && err < best_err) {
                    best_err = err; bpr = pr; bpc = pc; memcpy(bpat, pat, (size_t)(pr * pc));
                }
            }
        }
        if (bpr > 0) {
            for (int r = 0; r < h; r++)
                for (int c = 0; c < w; c++) {
                    uint8_t v = bpat[(r % bpr) * bpc + (c % bpc)];
                    if (g_at(&rep, r, c) != v) { g_set(&rep, r, c, v); any_repaired = 1; }
                }
        }
    }
    if (!any_repaired) return 0;
    *out = rep;
    return 1;
}

/* SIMD bitboard structural motif recolor: +, X, 3x3-solid, and neighbor-degree predicates */
static void op_bb_motif_recolor(const Grid *in, Grid *out, uint8_t src_col, uint8_t dst_col, int motif_kind) {
    BBGrid bb;
    bb_pack(in, &bb);
    *out = *in;
    int h = in->h, w = in->w;
    const uint32_t *m = bb.col_mask[src_col];
    uint32_t mark[MAX_DIM];
    memset(mark, 0, sizeof(mark));
    for (int r = 0; r < h; r++) {
        uint32_t row_m = m[r];
        if (!row_m) continue;
        uint32_t up = (r > 0) ? m[r - 1] : 0u;
        uint32_t dn = (r + 1 < h) ? m[r + 1] : 0u;
        uint32_t lf = (row_m << 1);
        uint32_t rt = (row_m >> 1);
        if (motif_kind == 0 || motif_kind == 1) {
            /* Plus-cross (+) center: all 4 cardinal neighbors == src_col */
            uint32_t ctr = row_m & up & dn & lf & rt;
            mark[r] |= ctr;
            if (motif_kind == 0 && ctr) {
                if (r > 0) mark[r - 1] |= ctr;
                if (r + 1 < h) mark[r + 1] |= ctr;
                mark[r] |= (ctr << 1) | (ctr >> 1);
            }
        } else if (motif_kind == 2 || motif_kind == 3) {
            /* Diagonal X center: all 4 diagonal neighbors == src_col */
            uint32_t ctr = row_m & (up << 1) & (up >> 1) & (dn << 1) & (dn >> 1);
            mark[r] |= ctr;
            if (motif_kind == 2 && ctr) {
                if (r > 0) mark[r - 1] |= (ctr << 1) | (ctr >> 1);
                if (r + 1 < h) mark[r + 1] |= (ctr << 1) | (ctr >> 1);
            }
        } else if (motif_kind == 4) {
            /* 3x3 solid block center */
            uint32_t u3 = up & (up << 1) & (up >> 1);
            uint32_t m3 = row_m & lf & rt;
            uint32_t d3 = dn & (dn << 1) & (dn >> 1);
            mark[r] |= (u3 & m3 & d3);
        } else {
            /* Exact cardinal degree == (motif_kind - 5) in 0..3 */
            int target_deg = motif_kind - 5;
            for (int c = 0; c < w; c++) {
                if (!(row_m & (1u << c))) continue;
                int deg = ((up >> c) & 1u) + ((dn >> c) & 1u) + ((lf >> c) & 1u) + ((rt >> c) & 1u);
                if (deg == target_deg) mark[r] |= (1u << c);
            }
        }
    }
    for (int r = 0; r < h; r++) {
        uint32_t mk = mark[r];
        while (mk) {
            int c = __builtin_ctz(mk);
            mk &= mk - 1u;
            if (c < w) g_set(out, r, c, dst_col);
        }
    }
}

static inline void _d4_transform(const Grid *src, Grid *dst, int k) {
    int h = src->h, w = src->w;
    if (k < 4) {
        if (k == 0) { *dst = *src; return; }
        if (k == 1) { /* flip_h */
            dst->h = h; dst->w = w;
            for (int r = 0; r < h; r++)
                for (int c = 0; c < w; c++) g_set(dst, r, c, g_at(src, r, w - 1 - c));
            return;
        }
        if (k == 2) { /* rot90 */
            dst->h = w; dst->w = h;
            for (int r = 0; r < w; r++)
                for (int c = 0; c < h; c++) g_set(dst, r, c, g_at(src, h - 1 - c, r));
            return;
        }
        /* rot180 */
        dst->h = h; dst->w = w;
        for (int r = 0; r < h; r++)
            for (int c = 0; c < w; c++) g_set(dst, r, c, g_at(src, h - 1 - r, w - 1 - c));
        return;
    }
    if (k == 4) { /* flip_v */
        dst->h = h; dst->w = w;
        for (int r = 0; r < h; r++)
            for (int c = 0; c < w; c++) g_set(dst, r, c, g_at(src, h - 1 - r, c));
        return;
    }
    if (k == 5) { /* rot270 */
        dst->h = w; dst->w = h;
        for (int r = 0; r < w; r++)
            for (int c = 0; c < h; c++) g_set(dst, r, c, g_at(src, c, w - 1 - r));
        return;
    }
    if (k == 6) { /* transpose */
        dst->h = w; dst->w = h;
        for (int r = 0; r < w; r++)
            for (int c = 0; c < h; c++) g_set(dst, r, c, g_at(src, c, r));
        return;
    }
    /* anti-transpose */
    dst->h = w; dst->w = h;
    for (int r = 0; r < w; r++)
        for (int c = 0; c < h; c++) g_set(dst, r, c, g_at(src, h - 1 - c, w - 1 - r));
}

/* 1-pixel Halo D4 Self-Similarity Inpainting (occluded patch recovery from non-mask halo) */
static int op_halo_d4_inpaint(const Grid *in, Grid *out, int mask_col, int crop_mask) {
    int h = in->h, w = in->w;
    int r0 = h, c0 = w, r1 = -1, c1 = -1, n_mask = 0;
    for (int r = 0; r < h; r++)
        for (int c = 0; c < w; c++)
            if (g_at(in, r, c) == mask_col) {
                n_mask++;
                if (r < r0) r0 = r; if (r > r1) r1 = r;
                if (c < c0) c0 = c; if (c > c1) c1 = c;
            }
    if (n_mask == 0 || n_mask == h * w) return 0;
    /* Ensure mask is mostly compact (rectangular occlusion) */
    int mh = r1 - r0 + 1, mw = c1 - c0 + 1;
    if (n_mask < (mh * mw) / 2) return 0;

    int hr0 = r0 > 0 ? r0 - 1 : 0;
    int hr1 = r1 + 1 < h ? r1 + 1 : h - 1;
    int hc0 = c0 > 0 ? c0 - 1 : 0;
    int hc1 = c1 + 1 < w ? c1 + 1 : w - 1;
    Grid win;
    if (!op_crop_bbox(in, &win, hr0, hc0, hr1, hc1)) return 0;

    int best_halo = -1;
    Grid best_patch;
    memset(&best_patch, 0, sizeof(best_patch));

    for (int k = 0; k < 8; k++) {
        Grid dw;
        _d4_transform(&win, &dw, k);
        int dh = dw.h, dww = dw.w;
        for (int rr = 0; rr + dh <= h; rr++) {
            for (int cc = 0; cc + dww <= w; cc++) {
                int ok = 1, halo_n = 0;
                for (int dr = 0; dr < dh && ok; dr++) {
                    for (int dc = 0; dc < dww; dc++) {
                        uint8_t vs = g_at(in, rr + dr, cc + dc);
                        uint8_t vw = g_at(&dw, dr, dc);
                        if ((int)vs == mask_col) { ok = 0; break; }
                        if ((int)vw != mask_col) {
                            if (vs != vw) { ok = 0; break; }
                            halo_n++;
                        }
                    }
                }
                if (ok && halo_n >= 6 && halo_n > best_halo) {
                    Grid src_patch;
                    if (!op_crop_bbox(in, &src_patch, rr, cc, rr + dh - 1, cc + dww - 1)) continue;
                    for (int km = 0; km < 8; km++) {
                        Grid dm;
                        _d4_transform(&src_patch, &dm, km);
                        if (dm.h != win.h || dm.w != win.w) continue;
                        int m_ok = 1;
                        for (int a = 0; a < win.h && m_ok; a++)
                            for (int b = 0; b < win.w; b++) {
                                uint8_t vw = g_at(&win, a, b);
                                if ((int)vw != mask_col && vw != g_at(&dm, a, b)) { m_ok = 0; break; }
                            }
                        if (m_ok) {
                            best_halo = halo_n;
                            best_patch = dm;
                            break;
                        }
                    }
                }
            }
        }
    }
    if (best_halo < 0) return 0;
    Grid rep = *in;
    for (int r = r0; r <= r1; r++)
        for (int c = c0; c <= c1; c++)
            if (g_at(&rep, r, c) == mask_col)
                g_set(&rep, r, c, g_at(&best_patch, r - hr0, c - hc0));
    if (crop_mask) return op_crop_bbox(&rep, out, r0, c0, r1, c1);
    *out = rep;
    return 1;
}

static void try_arc2_motif_and_panel_algebra(Task *T, const GridSet *base) {
    /* 0. Halo-D4 self-similarity patch inpaint (full or occluded bbox crop) */
    for (int crop = 0; crop < 2; crop++) {
        for (int mc = 0; mc < 10; mc++) {
            int ok_dim = 1;
            for (int i = 0; i < T->n_tr; i++) {
                int r0 = 99, c0 = 99, r1 = -1, c1 = -1;
                for (int r = 0; r < base->tr[i].h; r++)
                    for (int c = 0; c < base->tr[i].w; c++)
                        if (g_at(&base->tr[i], r, c) == mc) {
                            if (r < r0) r0 = r; if (r > r1) r1 = r;
                            if (c < c0) c0 = c; if (c > c1) c1 = c;
                        }
                if (r1 < 0) { ok_dim = 0; break; }
                int eh = crop ? (r1 - r0 + 1) : base->tr[i].h;
                int ew = crop ? (c1 - c0 + 1) : base->tr[i].w;
                if (eh != T->tr_out[i].h || ew != T->tr_out[i].w) { ok_dim = 0; break; }
            }
            if (!ok_dim) continue;
            GridSet gs; gs.valid = 1;
            for (int i = 0; i < T->n_tr; i++)
                if (!op_halo_d4_inpaint(&base->tr[i], &gs.tr[i], mc, crop)) { gs.valid = 0; break; }
            for (int i = 0; i < T->n_te && gs.valid; i++)
                if (!op_halo_d4_inpaint(&base->te[i], &gs.te[i], mc, crop)) { gs.valid = 0; break; }
            if (gs.valid) {
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "halo_d4(m%d,c%d)", mc, crop);
                check_and_record(T, &gs, 11 + crop, nm, 0, 1);
            }
        }
    }
    /* 1. Framed-panel & grid 1D/2D periodic denoising/repair */
    for (int prm = 0; prm < 2; prm++) {
        GridSet gs; gs.valid = 1;
        for (int i = 0; i < T->n_tr; i++)
            if (!op_panel_periodic_repair(&base->tr[i], &gs.tr[i], prm)) { gs.valid = 0; break; }
        for (int i = 0; i < T->n_te && gs.valid; i++)
            if (!op_panel_periodic_repair(&base->te[i], &gs.te[i], prm)) { gs.valid = 0; break; }
        if (gs.valid) {
            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "panel_per_rep(m%d)", prm);
            check_and_record(T, &gs, 11, nm, 0, 1);
        }
    }
    /* 2. Bitboard structural motif recolor (induced from train0 changed color pairs) */
    if (T->all_same_dim) {
        int seen_pair[10][10];
        memset(seen_pair, 0, sizeof(seen_pair));
        for (int r = 0; r < base->tr[0].h; r++) {
            for (int c = 0; c < base->tr[0].w; c++) {
                uint8_t a = g_at(&base->tr[0], r, c), b = g_at(&T->tr_out[0], r, c);
                if (a != b && a < 10 && b < 10) seen_pair[a][b] = 1;
            }
        }
        for (int sc = 0; sc < 10; sc++) {
            for (int dc = 0; dc < 10; dc++) {
                if (!seen_pair[sc][dc]) continue;
                for (int mk = 0; mk < 9; mk++) {
                    GridSet gs; gs.valid = 1;
                    for (int i = 0; i < T->n_tr; i++) op_bb_motif_recolor(&base->tr[i], &gs.tr[i], (uint8_t)sc, (uint8_t)dc, mk);
                    for (int i = 0; i < T->n_te; i++) op_bb_motif_recolor(&base->te[i], &gs.te[i], (uint8_t)sc, (uint8_t)dc, mk);
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "bb_motif(%d->%d,k%d)", sc, dc, mk);
                    check_and_record(T, &gs, 10, nm, 0, 1);
                }
            }
        }
    }
}


static void try_special_families(Task *T, const GridSet *base) {
    try_object_filter_and_inplace(T, base);
    try_template_analogy_and_stamp(T, base);
    try_magnet_and_marker_slide(T, base);
    try_row_col_sort_hist_proj(T, base);
    try_panel_fold_and_inplace(T, base);
    try_sparse_d4_stencil_ca(T, base);
    try_universal_wave2(T, base);
    try_universal_wave3(T, base);
    try_universal_wave4(T, base);
    /* 1. Constant non-bg translation (dr, dc) induced from train[0] */
    if (T->all_same_dim) {
        for (int keep = 0; keep < 2; keep++) {
            for (int wrap = 0; wrap < 2; wrap++) {
                for (int dr = -6; dr <= 6; dr++) {
                    for (int dc = -6; dc <= 6; dc++) {
                        if (dr == 0 && dc == 0) continue;
                        int ok = 1;
                        for (int i = 0; i < T->n_tr && ok; i++) {
                            const Grid *in = &base->tr[i];
                            uint8_t bg = g_bg(in, 0);
                            Grid g;
                            if (keep) g = *in; else g_fill(&g, in->h, in->w, bg);
                            for (int r = 0; r < in->h; r++)
                                for (int c = 0; c < in->w; c++) {
                                    uint8_t v = g_at(in, r, c);
                                    if (v == bg) continue;
                                    int nr = r + dr, nc = c + dc;
                                    if (wrap) { nr = (nr % in->h + in->h) % in->h; nc = (nc % in->w + in->w) % in->w; }
                                    if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w) g_set(&g, nr, nc, v);
                                }
                            if (!g_eq(&g, &T->tr_out[i])) ok = 0;
                        }
                        if (ok) {
                            Grid te_p[MAX_TEST];
                            for (int i = 0; i < T->n_te; i++) {
                                const Grid *in = &base->te[i];
                                uint8_t bg = g_bg(in, 0);
                                if (keep) te_p[i] = *in; else g_fill(&te_p[i], in->h, in->w, bg);
                                for (int r = 0; r < in->h; r++)
                                    for (int c = 0; c < in->w; c++) {
                                        uint8_t v = g_at(in, r, c);
                                        if (v == bg) continue;
                                        int nr = r + dr, nc = c + dc;
                                        if (wrap) { nr = (nr % in->h + in->h) % in->h; nc = (nc % in->w + in->w) % in->w; }
                                        if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w) g_set(&te_p[i], nr, nc, v);
                                    }
                            }
                            char nm[NAME_STRIDE];
                            snprintf(nm, NAME_STRIDE, "shift(%d,%d,k%d,w%d)", dr, dc, keep, wrap);
                            task_record(T, te_p, 11 + keep + wrap, nm);
                        }
                    }
                }
            }
        }
    }

    /* 2. Mirror across full divider row/col of single color */
    if (T->all_same_dim) {
        for (int side = 0; side < 2; side++) {
            int ok = 1;
            Grid te_p[MAX_TEST];
            for (int phase = 0; phase < 2 && ok; phase++) {
                int cnt = (phase == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt && ok; i++) {
                    const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                    uint8_t bg = g_bg(in, 0);
                    int m_row = -1, m_col = -1;
                    for (int r = 1; r < in->h - 1 && m_row < 0; r++) {
                        uint8_t v = g_at(in, r, 0); if (v == bg) continue;
                        int same = 1; for (int c = 1; c < in->w; c++) if (g_at(in, r, c) != v) { same = 0; break; }
                        if (same) m_row = r;
                    }
                    for (int c = 1; c < in->w - 1 && m_col < 0; c++) {
                        uint8_t v = g_at(in, 0, c); if (v == bg) continue;
                        int same = 1; for (int r = 1; r < in->h; r++) if (g_at(in, r, c) != v) { same = 0; break; }
                        if (same) m_col = c;
                    }
                    if (m_row < 0 && m_col < 0) { ok = 0; break; }
                    Grid g = *in;
                    if (m_row >= 0) {
                        for (int r = 0; r < in->h; r++) {
                            if (r == m_row) continue;
                            if ((side == 0 && r > m_row) || (side == 1 && r < m_row)) continue;
                            int mr = 2 * m_row - r;
                            if (mr >= 0 && mr < in->h)
                                for (int c = 0; c < in->w; c++)
                                    if (g_at(in, r, c) != bg) g_set(&g, mr, c, g_at(in, r, c));
                        }
                    }
                    if (m_col >= 0) {
                        for (int c = 0; c < in->w; c++) {
                            if (c == m_col) continue;
                            if ((side == 0 && c > m_col) || (side == 1 && c < m_col)) continue;
                            int mc = 2 * m_col - c;
                            if (mc >= 0 && mc < in->w)
                                for (int r = 0; r < in->h; r++)
                                    if (g_at(in, r, c) != bg) g_set(&g, r, mc, g_at(in, r, c));
                        }
                    }
                    if (phase == 0) { if (!g_eq(&g, &T->tr_out[i])) ok = 0; }
                    else te_p[i] = g;
                }
            }
            if (ok) {
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "mirror_line(%d)", side);
                task_record(T, te_p, 10, nm);
            }
        }
    }

    /* 3. Lattice collapse to nr x nc summary */
    for (int lmode = 0; lmode < 5; lmode++) {
        GridSet gs; gs.valid = 1;
        for (int phase = 0; phase < 2 && gs.valid; phase++) {
            int cnt = (phase == 0) ? T->n_tr : T->n_te;
            for (int i = 0; i < cnt; i++) {
                const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                Grid *out = (phase == 0) ? &gs.tr[i] : &gs.te[i];
                int nr, nc, r0s[MAX_DIM], r1s[MAX_DIM], c0s[MAX_DIM], c1s[MAX_DIM];
                uint8_t sc;
                if (!extract_lattice_cells(in, &nr, &nc, r0s, r1s, c0s, c1s, &sc)) { gs.valid = 0; break; }
                uint8_t bg = g_bg(in, 0);
                if (bg == sc) bg = 0;
                out->h = nr; out->w = nc;
                for (int r = 0; r < nr; r++)
                    for (int c = 0; c < nc; c++) {
                        int ccnt[10] = {0}, nb = 0, first_nb = bg;
                        for (int rr = r0s[r]; rr <= r1s[r]; rr++)
                            for (int cc = c0s[c]; cc <= c1s[c]; cc++) {
                                uint8_t v = g_at(in, rr, cc);
                                ccnt[v]++;
                                if (v != bg && v != sc) { nb++; if (first_nb == bg) first_nb = v; }
                            }
                        if (lmode == 0) g_set(out, r, c, (uint8_t)first_nb);
                        else if (lmode == 1) g_set(out, r, c, nb > 0 ? 1 : 0);
                        else if (lmode == 2) {
                            int b = bg, bn = 0;
                            for (int k = 0; k < 10; k++) if (k != bg && k != sc && ccnt[k] > bn) { bn = ccnt[k]; b = k; }
                            g_set(out, r, c, (uint8_t)b);
                        } else if (lmode == 3) {
                            int b = 0; for (int k = 1; k < 10; k++) if (ccnt[k] > ccnt[b]) b = k;
                            g_set(out, r, c, (uint8_t)b);
                        } else {
                            g_set(out, r, c, (uint8_t)(nb < 10 ? nb : 9));
                        }
                    }
            }
        }
        if (gs.valid) {
            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "lattice_col(%d)", lmode);
            check_and_record(T, &gs, 12, nm, 1, 1);
        }
    }

    /* 4. Panel algebra across divider & equal splits */
    for (int sm = 0; sm < 17; sm++) {
        for (int bm = 0; bm < 2; bm++) {
            int ok_split = 1;
            Grid tr_pan[MAX_PAIRS][16], te_pan[MAX_TEST][16];
            int tr_np[MAX_PAIRS], te_np[MAX_TEST];
            for (int i = 0; i < T->n_tr; i++) {
                if (!split_panels(&base->tr[i], tr_pan[i], &tr_np[i], sm)) { ok_split = 0; break; }
                int ph = tr_pan[i][0].h, pw = tr_pan[i][0].w;
                if (!((ph == T->tr_out[i].h && pw == T->tr_out[i].w) || (ph == T->tr_out[i].w && pw == T->tr_out[i].h))) { ok_split = 0; break; }
            }
            if (!ok_split) continue;
            for (int i = 0; i < T->n_te; i++)
                if (!split_panels(&base->te[i], te_pan[i], &te_np[i], sm)) { ok_split = 0; break; }
            if (!ok_split) continue;
            for (int pop = 0; pop < 17; pop++) {
                GridSet gs; gs.valid = 1;
                for (int i = 0; i < T->n_tr; i++)
                    if (!combine_panels(tr_pan[i], tr_np[i], g_bg(&base->tr[i], bm ? 2 : 0), pop, &gs.tr[i])) { gs.valid = 0; break; }
                for (int i = 0; i < T->n_te && gs.valid; i++)
                    if (!combine_panels(te_pan[i], te_np[i], g_bg(&base->te[i], bm ? 2 : 0), pop, &gs.te[i])) { gs.valid = 0; break; }
                if (gs.valid) {
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "panel(s%d,op%d,b%d)", sm, pop, bm);
                    check_and_record(T, &gs, 11, nm, 1, 1);
                }
            }
        }
    }

    /* 5. Dominant / rarest / unique color 1x1 summary + color histogram bars */
    if (T->all_out_same && T->out_h0 == 1 && T->out_w0 == 1) {
        for (int mode = 0; mode < 4; mode++) {
            GridSet gs; gs.valid = 1;
            for (int phase = 0; phase < 2; phase++) {
                int cnt = (phase == 0) ? T->n_tr : T->n_te;
                for (int i = 0; i < cnt; i++) {
                    const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                    Grid *out = (phase == 0) ? &gs.tr[i] : &gs.te[i];
                    uint8_t bg = g_bg(in, 0);
                    int cc[10] = {0};
                    for (int k = 0; k < in->h * in->w; k++) cc[in->c[k]]++;
                    int pick = bg;
                    if (mode == 0) { int bn = -1; for (int c = 0; c < 10; c++) if (c != bg && cc[c] > bn) { bn = cc[c]; pick = c; } }
                    else if (mode == 1) { int bn = 9999; for (int c = 0; c < 10; c++) if (c != bg && cc[c] > 0 && cc[c] < bn) { bn = cc[c]; pick = c; } }
                    else if (mode == 2) { int bn = -1; for (int c = 0; c < 10; c++) if (cc[c] > bn) { bn = cc[c]; pick = c; } }
                    else { int bn = 0; for (int c = 0; c < 10; c++) if (c != bg && cc[c] > 0) bn++; pick = bn < 10 ? bn : 9; }
                    g_fill(out, 1, 1, (uint8_t)pick);
                }
            }
            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "summary_1x1(%d)", mode);
            check_and_record(T, &gs, 12, nm, 0, 0);
        }
    }

    /* 6. Symmetry & Periodic inpainting / occluded-patch crop (try every mask color!) */
    for (int crop = 0; crop < 2; crop++) {
        for (int mc = 0; mc < 10; mc++) {
            for (int sk = 0; sk < 8; sk++) {
                GridSet gs; gs.valid = 1;
                for (int i = 0; i < T->n_tr; i++)
                    if (!op_sym_inpaint(&base->tr[i], &gs.tr[i], mc, sk, crop)) { gs.valid = 0; break; }
                for (int i = 0; i < T->n_te && gs.valid; i++)
                    if (!op_sym_inpaint(&base->te[i], &gs.te[i], mc, sk, crop)) { gs.valid = 0; break; }
                if (gs.valid) {
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "sym_inp(m%d,s%d,c%d)", mc, sk, crop);
                    check_and_record(T, &gs, 10 + crop, nm, 0, 1);
                }
            }
            {
                GridSet gs; gs.valid = 1;
                for (int i = 0; i < T->n_tr; i++)
                    if (!op_shifted_sym_inpaint(&base->tr[i], &gs.tr[i], mc, crop)) { gs.valid = 0; break; }
                for (int i = 0; i < T->n_te && gs.valid; i++)
                    if (!op_shifted_sym_inpaint(&base->te[i], &gs.te[i], mc, crop)) { gs.valid = 0; break; }
                if (gs.valid) {
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "shift_sym(m%d,c%d)", mc, crop);
                    check_and_record(T, &gs, 12 + crop, nm, 0, 1);
                }
            }
            {
                GridSet gs; gs.valid = 1;
                for (int i = 0; i < T->n_tr; i++)
                    if (!op_periodic_inpaint(&base->tr[i], &gs.tr[i], mc, crop)) { gs.valid = 0; break; }
                for (int i = 0; i < T->n_te && gs.valid; i++)
                    if (!op_periodic_inpaint(&base->te[i], &gs.te[i], mc, crop)) { gs.valid = 0; break; }
                if (gs.valid) {
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "per_inp(m%d,c%d)", mc, crop);
                    check_and_record(T, &gs, 11 + crop, nm, 0, 1);
                }
            }
        }
    }

    /* 7. Object selector crops across 4 parsers x 22 selectors x masked/unmasked */
    for (int pmode = 0; pmode < 4; pmode++) {
        for (int masked = 0; masked < 2; masked++) {
            for (int sel = 0; sel < 22; sel++) {
                GridSet gs; gs.valid = 1;
                for (int i = 0; i < T->n_tr; i++) {
                    if (!select_obj_crop(&base->tr[i], &gs.tr[i], g_bg(&base->tr[i], 0), pmode, sel, masked)) { gs.valid = 0; break; }
                    int ph = gs.tr[i].h, pw = gs.tr[i].w;
                    if (!((ph == T->tr_out[i].h && pw == T->tr_out[i].w) || (ph == T->tr_out[i].w && pw == T->tr_out[i].h))) { gs.valid = 0; break; }
                }
                if (!gs.valid) continue;
                for (int i = 0; i < T->n_te; i++)
                    if (!select_obj_crop(&base->te[i], &gs.te[i], g_bg(&base->te[i], 0), pmode, sel, masked)) { gs.valid = 0; break; }
                if (gs.valid) {
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "obj_crop(p%d,s%d,m%d)", pmode, sel, masked);
                    check_and_record(T, &gs, 11 + masked, nm, 1, 1);
                }
            }
        }
    }

    /* 8. Scaling, Downscaling, Tiling, Alternating Mirror Tiles, Kronecker */
    for (int kr = 1; kr <= 6; kr++) {
        for (int kc = 1; kc <= 6; kc++) {
            if (kr == 1 && kc == 1) continue;
            /* Upscale */
            if (base->tr[0].h * kr == T->tr_out[0].h && base->tr[0].w * kc == T->tr_out[0].w) {
                GridSet gs; gs.valid = 1;
                for (int i = 0; i < T->n_tr; i++) if (!op_upscale(&base->tr[i], &gs.tr[i], kr, kc)) { gs.valid = 0; break; }
                for (int i = 0; i < T->n_te && gs.valid; i++) if (!op_upscale(&base->te[i], &gs.te[i], kr, kc)) { gs.valid = 0; break; }
                if (gs.valid) {
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "upscale(%d,%d)", kr, kc);
                    check_and_record(T, &gs, 7, nm, 1, 1);
                }
                for (int am = 0; am < 7; am++) {
                    GridSet gt; gt.valid = 1;
                    for (int i = 0; i < T->n_tr; i++) if (!op_tile_alt(&base->tr[i], &gt.tr[i], kr, kc, am)) { gt.valid = 0; break; }
                    for (int i = 0; i < T->n_te && gt.valid; i++) if (!op_tile_alt(&base->te[i], &gt.te[i], kr, kc, am)) { gt.valid = 0; break; }
                    if (gt.valid) {
                        char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "tile(%d,%d,a%d)", kr, kc, am);
                        check_and_record(T, &gt, 8 + (am > 0), nm, 1, 1);
                    }
                }
            }
            /* Downscale */
            if (base->tr[0].h == T->tr_out[0].h * kr && base->tr[0].w == T->tr_out[0].w * kc) {
                for (int dm = 0; dm < 6; dm++) {
                    GridSet gs; gs.valid = 1;
                    for (int i = 0; i < T->n_tr; i++) if (!op_downscale(&base->tr[i], &gs.tr[i], kr, kc, g_bg(&base->tr[i], 0), dm)) { gs.valid = 0; break; }
                    for (int i = 0; i < T->n_te && gs.valid; i++) if (!op_downscale(&base->te[i], &gs.te[i], kr, kc, g_bg(&base->te[i], 0), dm)) { gs.valid = 0; break; }
                    if (gs.valid) {
                        char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "downscale(%d,%d,m%d)", kr, kc, dm);
                        check_and_record(T, &gs, 8, nm, 1, 1);
                    }
                }
            }
        }
    }
    /* Kronecker self-product */
    for (int km = 0; km < 3; km++) {
        for (int di = 0; di < 8; di++) {
            GridSet gs; gs.valid = 1;
            for (int i = 0; i < T->n_tr; i++)
                if (!op_kronecker(&base->tr[i], &gs.tr[i], g_bg(&base->tr[i], 0), km, di)) { gs.valid = 0; break; }
            for (int i = 0; i < T->n_te && gs.valid; i++)
                if (!op_kronecker(&base->te[i], &gs.te[i], g_bg(&base->te[i], 0), km, di)) { gs.valid = 0; break; }
            if (gs.valid) {
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "kron(m%d,d%d)", km, di);
                check_and_record(T, &gs, 9 + (di > 0), nm, 1, 1);
            }
        }
    }
    /* Periodic extrapolation to fixed output size */
    if (T->all_out_same) {
        GridSet gs; gs.valid = 1;
        for (int phase = 0; phase < 2 && gs.valid; phase++) {
            int cnt = (phase == 0) ? T->n_tr : T->n_te;
            for (int i = 0; i < cnt; i++) {
                const Grid *in = (phase == 0) ? &base->tr[i] : &base->te[i];
                Grid *out = (phase == 0) ? &gs.tr[i] : &gs.te[i];
                int pr, pc, sh;
                if (!find_best_period(in, -1, &pr, &pc, &sh)) { gs.valid = 0; break; }
                uint8_t tab[144]; memset(tab, 255, (size_t)(pr * pc));
                for (int r = 0; r < in->h; r++)
                    for (int c = 0; c < in->w; c++)
                        tab[(r % pr) * pc + ((c - (sh ? (r * sh) % pc : 0) + pc * 64) % pc)] = g_at(in, r, c);
                out->h = T->out_h0; out->w = T->out_w0;
                for (int r = 0; r < out->h; r++)
                    for (int c = 0; c < out->w; c++) {
                        uint8_t v = tab[(r % pr) * pc + ((c - (sh ? (r * sh) % pc : 0) + pc * 64) % pc)];
                        if (v == 255) { gs.valid = 0; break; }
                        g_set(out, r, c, v);
                    }
            }
        }
        if (gs.valid) check_and_record(T, &gs, 12, "periodic_extrap", 0, 1);
    }
    try_arc2_motif_and_panel_algebra(T, base);
}

/* Apply base op ID `oid` (0..95) to a single Grid */
#ifdef __GNUC__
__attribute__((noinline))
#endif
static int apply_base_op(const Grid *in, Grid *out, int oid) {
    uint8_t bg = g_bg(in, 0);
    if (oid < 8) { g_d4(in, out, oid); return 1; }
    switch (oid) {
        case 8: return op_crop_nonbg(in, out, bg);
        case 9: return op_crop_nonbg(in, out, g_bg(in, 2));
        case 10: return op_dedup_rc(in, out, 1, 0);
        case 11: return op_dedup_rc(in, out, 0, 1);
        case 12: return op_dedup_rc(in, out, 1, 1);
        case 13: return op_drop_bg_rc(in, out, bg, 1, 0);
        case 14: return op_drop_bg_rc(in, out, bg, 0, 1);
        case 15: return op_drop_bg_rc(in, out, bg, 1, 1);
        case 16: return op_crop_bbox(in, out, 1, 1, in->h - 2, in->w - 2);
        case 17: op_pixel_gravity(in, out, bg, 0, -1); return 1;
        case 18: op_pixel_gravity(in, out, bg, 1, -1); return 1;
        case 19: op_pixel_gravity(in, out, bg, 2, -1); return 1;
        case 20: op_pixel_gravity(in, out, bg, 3, -1); return 1;
        case 21: op_rigid_gravity(in, out, bg, 2, 0, 0); return 1;
        case 22: op_rigid_gravity(in, out, bg, 2, 1, 0); return 1;
        case 23: op_rigid_gravity(in, out, bg, 2, 2, 0); return 1;
        case 24: op_rigid_gravity(in, out, bg, 2, 3, 0); return 1;
        case 25: op_rigid_gravity(in, out, bg, 0, 0, 0); return 1;
        case 26: op_rigid_gravity(in, out, bg, 0, 1, 0); return 1;
        case 27: op_rigid_gravity(in, out, bg, 0, 2, 0); return 1;
        case 28: op_rigid_gravity(in, out, bg, 0, 3, 0); return 1;
        case 29: op_rigid_gravity(in, out, bg, 2, 0, 1); return 1;
        case 30: op_rigid_gravity(in, out, bg, 2, 1, 1); return 1;
        case 31: op_rigid_gravity(in, out, bg, 2, 2, 1); return 1;
        case 32: op_rigid_gravity(in, out, bg, 2, 3, 1); return 1;
        case 33: op_connect_same_color(in, out, bg, 0, -1); return 1;
        case 34: op_connect_same_color(in, out, bg, 1, -1); return 1;
        case 35: op_connect_same_color(in, out, bg, 2, -1); return 1;
        case 36: op_connect_same_color(in, out, bg, 3, -1); return 1;
        case 37: op_connect_same_color(in, out, bg, 4, -1); return 1;
        case 38: op_fill_cavities(in, out, bg, -1); return 1;
        case 39: op_morph(in, out, bg, 0, -1); return 1;
        case 40: op_morph(in, out, bg, 1, -1); return 1;
        case 41: op_morph(in, out, bg, 3, -1); return 1;
        case 42: op_morph(in, out, bg, 4, -1); return 1;
        case 43: op_morph(in, out, bg, 5, -1); return 1;
        case 44: op_morph(in, out, bg, 6, -1); return 1;
        case 45: op_morph(in, out, bg, 7, -1); return 1;
        case 46: op_fill_rc_unique(in, out, bg, 1, 0); return 1;
        case 47: op_fill_rc_unique(in, out, bg, 0, 1); return 1;
        case 48: op_fill_rc_unique(in, out, bg, 1, 1); return 1;
        case 49: op_rect_from_corners(in, out, bg, 0); return 1;
        case 50: op_rect_from_corners(in, out, bg, 1); return 1;
        case 51: op_shoot_rays(in, out, bg, 0x0F, -1, -1, 1); return 1;
        case 52: op_shoot_rays(in, out, bg, 0x0F, -1, -1, 0); return 1;
        case 53: op_shoot_rays(in, out, bg, 0xF0, -1, -1, 1); return 1;
        case 54: op_shoot_rays(in, out, bg, 0xFF, -1, -1, 1); return 1;
        case 55: op_shoot_rays(in, out, bg, 0x01, -1, -1, 1); return 1;
        case 56: op_shoot_rays(in, out, bg, 0x02, -1, -1, 1); return 1;
        case 57: op_shoot_rays(in, out, bg, 0x04, -1, -1, 1); return 1;
        case 58: op_shoot_rays(in, out, bg, 0x08, -1, -1, 1); return 1;
        case 59: return op_sym_inpaint(in, out, bg, 0, 0);
        case 60: return op_sym_inpaint(in, out, bg, 1, 0);
        case 61: return op_sym_inpaint(in, out, bg, 2, 0);
        case 62: return op_tile_alt(in, out, 1, 2, 1);
        case 63: return op_tile_alt(in, out, 2, 1, 2);
        case 64: return op_tile_alt(in, out, 2, 2, 3);
        case 65: return op_tile_alt(in, out, 2, 2, 6);
        /* Wave 6 general orthogonal grid-algebraic unary primitives (66..95) */
        case 66: case 67: case 68: case 69: {
            /* 1-px non-wrapping shift (U, D, L, R) filled with bg */
            static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
            int d = oid - 66;
            g_fill(out, in->h, in->w, bg);
            for (int r = 0; r < in->h; r++)
                for (int c = 0; c < in->w; c++) {
                    int nr = r + dr4[d], nc = c + dc4[d];
                    if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w)
                        g_set(out, nr, nc, g_at(in, r, c));
                }
            return 1;
        }
        case 70: case 71: case 72: case 73: {
            /* 1-px cyclic torus roll (U, D, L, R) */
            static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
            int d = oid - 70;
            out->h = in->h; out->w = in->w;
            for (int r = 0; r < in->h; r++)
                for (int c = 0; c < in->w; c++) {
                    int nr = (r + dr4[d] + in->h) % in->h;
                    int nc = (c + dc4[d] + in->w) % in->w;
                    g_set(out, nr, nc, g_at(in, r, c));
                }
            return 1;
        }
        case 74: {
            /* Binary fg <-> bg complement when exactly 1 non-bg color exists */
            int fg = -1, n = in->h * in->w;
            for (int k = 0; k < n; k++) {
                uint8_t v = in->c[k];
                if (v != bg) {
                    if (fg < 0) fg = v;
                    else if (fg != v) return 0;
                }
            }
            if (fg < 0) return 0;
            out->h = in->h; out->w = in->w;
            for (int k = 0; k < n; k++) out->c[k] = (in->c[k] == bg) ? (uint8_t)fg : bg;
            return 1;
        }
        case 75: {
            /* Denoise 8-isolated single fg pixels */
            *out = *in;
            for (int r = 0; r < in->h; r++)
                for (int c = 0; c < in->w; c++) {
                    uint8_t v = g_at(in, r, c);
                    if (v == bg) continue;
                    int nbr = 0;
                    for (int dr = -1; dr <= 1; dr++)
                        for (int dc = -1; dc <= 1; dc++) {
                            if (dr == 0 && dc == 0) continue;
                            int nr = r + dr, nc = c + dc;
                            if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w && g_at(in, nr, nc) != bg) nbr++;
                        }
                    if (nbr == 0) g_set(out, r, c, bg);
                }
            return 1;
        }
        case 76: {
            /* Hollow 4-interior of fg objects (keep only pixels touching bg or border) */
            *out = *in;
            for (int r = 1; r < in->h - 1; r++)
                for (int c = 1; c < in->w - 1; c++) {
                    uint8_t v = g_at(in, r, c);
                    if (v == bg) continue;
                    if (g_at(in, r - 1, c) != bg && g_at(in, r + 1, c) != bg &&
                        g_at(in, r, c - 1) != bg && g_at(in, r, c + 1) != bg)
                        g_set(out, r, c, bg);
                }
            return 1;
        }
        case 77: {
            /* 3x3 strict majority filter (>=5 matching neighbors) */
            *out = *in;
            for (int r = 0; r < in->h; r++)
                for (int c = 0; c < in->w; c++) {
                    int cnt[10] = {0}, tot = 0;
                    for (int dr = -1; dr <= 1; dr++)
                        for (int dc = -1; dc <= 1; dc++) {
                            int nr = r + dr, nc = c + dc;
                            if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w) { cnt[g_at(in, nr, nc)]++; tot++; }
                        }
                    int bc = g_at(in, r, c), bv = cnt[bc];
                    for (int col = 0; col < 10; col++) if (cnt[col] > bv) { bv = cnt[col]; bc = col; }
                    if (bv * 2 > tot) g_set(out, r, c, (uint8_t)bc);
                }
            return 1;
        }
        case 78: case 79: {
            /* Keep largest (78) or smallest (79) 4-connected fg component */
            int n = in->h * in->w;
            uint8_t vis[MAX_CELLS] = {0};
            int q[MAX_CELLS], best_sz = (oid == 78) ? -1 : 99999;
            int best_cells[MAX_CELLS], best_cnt = 0;
            for (int k = 0; k < n; k++) {
                if (vis[k] || in->c[k] == bg) continue;
                int qh = 0, qt = 0;
                q[qt++] = k; vis[k] = 1;
                while (qh < qt) {
                    int cur = q[qh++], r = cur / in->w, c = cur % in->w;
                    static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
                    for (int d = 0; d < 4; d++) {
                        int nr = r + dr4[d], nc = c + dc4[d];
                        if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w) {
                            int nk = nr * in->w + nc;
                            if (!vis[nk] && in->c[nk] != bg) { vis[nk] = 1; q[qt++] = nk; }
                        }
                    }
                }
                if ((oid == 78 && qt > best_sz) || (oid == 79 && qt < best_sz)) {
                    best_sz = qt; best_cnt = qt;
                    memcpy(best_cells, q, (size_t)qt * sizeof(int));
                }
            }
            if (best_cnt <= 0) return 0;
            g_fill(out, in->h, in->w, bg);
            for (int i = 0; i < best_cnt; i++) out->c[best_cells[i]] = in->c[best_cells[i]];
            return 1;
        }
        case 80: {
            /* Keep only the rarest non-bg color pixels */
            int cnt[10] = {0}, n = in->h * in->w;
            for (int k = 0; k < n; k++) cnt[in->c[k]]++;
            int rc = -1, rv = 99999;
            for (int c = 0; c < 10; c++) if (c != bg && cnt[c] > 0 && cnt[c] < rv) { rv = cnt[c]; rc = c; }
            if (rc < 0) return 0;
            g_fill(out, in->h, in->w, bg);
            for (int k = 0; k < n; k++) if (in->c[k] == rc) out->c[k] = (uint8_t)rc;
            return 1;
        }
        case 81: case 82: case 83: case 84: {
            /* Self-symmetry union on bg cells: flip_h(81), flip_v(82), rot180(83), transpose(84) */
            static const int d4m[4] = {4, 5, 2, 6};
            int dop = d4m[oid - 81];
            if (dop == 6 && in->h != in->w) return 0;
            Grid tf; g_d4(in, &tf, dop);
            *out = *in;
            int n = in->h * in->w;
            for (int k = 0; k < n; k++) if (out->c[k] == bg && tf.c[k] != bg) out->c[k] = tf.c[k];
            return 1;
        }
        case 85: case 86: {
            /* Self-symmetry XOR fg mask: flip_h(85), flip_v(86) */
            Grid tf; g_d4(in, &tf, (oid == 85) ? 4 : 5);
            g_fill(out, in->h, in->w, bg);
            int n = in->h * in->w;
            for (int k = 0; k < n; k++) {
                int a = (in->c[k] != bg), b = (tf.c[k] != bg);
                if (a ^ b) out->c[k] = a ? in->c[k] : tf.c[k];
            }
            return 1;
        }
        case 87: case 88: {
            /* Per-color bbox fill (87) or hollow 1-px frame (88) on bg cells */
            int r0[10], c0[10], r1[10], c1[10], seen_c[10] = {0};
            for (int col = 0; col < 10; col++) { r0[col] = 99; c0[col] = 99; r1[col] = -1; c1[col] = -1; }
            for (int r = 0; r < in->h; r++)
                for (int c = 0; c < in->w; c++) {
                    uint8_t v = g_at(in, r, c);
                    if (v == bg) continue;
                    seen_c[v]++;
                    if (r < r0[v]) r0[v] = r; if (r > r1[v]) r1[v] = r;
                    if (c < c0[v]) c0[v] = c; if (c > c1[v]) c1[v] = c;
                }
            *out = *in;
            for (int col = 0; col < 10; col++) {
                if (seen_c[col] < 2) continue;
                for (int r = r0[col]; r <= r1[col]; r++)
                    for (int c = c0[col]; c <= c1[col]; c++) {
                        if (oid == 88 && r > r0[col] && r < r1[col] && c > c0[col] && c < c1[col]) continue;
                        if (g_at(out, r, c) == bg) g_set(out, r, c, (uint8_t)col);
                    }
            }
            return 1;
        }
        case 89: {
            /* Sort rows ascending by non-bg pixel count */
            int ord[MAX_DIM], cnt[MAX_DIM];
            for (int r = 0; r < in->h; r++) {
                ord[r] = r; cnt[r] = 0;
                for (int c = 0; c < in->w; c++) if (g_at(in, r, c) != bg) cnt[r]++;
            }
            for (int i = 1; i < in->h; i++) {
                int k = ord[i], j = i - 1;
                while (j >= 0 && cnt[ord[j]] > cnt[k]) { ord[j + 1] = ord[j]; j--; }
                ord[j + 1] = k;
            }
            out->h = in->h; out->w = in->w;
            for (int r = 0; r < in->h; r++)
                memcpy(out->c + r * in->w, in->c + ord[r] * in->w, (size_t)in->w);
            return 1;
        }
        case 90: {
            /* Sort cols ascending by non-bg pixel count */
            int ord[MAX_DIM], cnt[MAX_DIM];
            for (int c = 0; c < in->w; c++) {
                ord[c] = c; cnt[c] = 0;
                for (int r = 0; r < in->h; r++) if (g_at(in, r, c) != bg) cnt[c]++;
            }
            for (int i = 1; i < in->w; i++) {
                int k = ord[i], j = i - 1;
                while (j >= 0 && cnt[ord[j]] > cnt[k]) { ord[j + 1] = ord[j]; j--; }
                ord[j + 1] = k;
            }
            out->h = in->h; out->w = in->w;
            for (int r = 0; r < in->h; r++)
                for (int c = 0; c < in->w; c++) g_set(out, r, c, g_at(in, r, ord[c]));
            return 1;
        }
        case 91: return (in->h >= 2 && (in->h % 2 == 0)) ? op_crop_bbox(in, out, 0, 0, in->h / 2 - 1, in->w - 1) : 0;
        case 92: return (in->h >= 2 && (in->h % 2 == 0)) ? op_crop_bbox(in, out, in->h / 2, 0, in->h - 1, in->w - 1) : 0;
        case 93: return (in->w >= 2 && (in->w % 2 == 0)) ? op_crop_bbox(in, out, 0, 0, in->h - 1, in->w / 2 - 1) : 0;
        case 94: return (in->w >= 2 && (in->w % 2 == 0)) ? op_crop_bbox(in, out, 0, in->w / 2, in->h - 1, in->w - 1) : 0;
        case 95: {
            /* Keep only 4-connected fg components touching the outer grid border */
            int n = in->h * in->w;
            uint8_t vis[MAX_CELLS] = {0};
            int q[MAX_CELLS], qh = 0, qt = 0;
            for (int r = 0; r < in->h; r++)
                for (int c = 0; c < in->w; c++) {
                    if (r != 0 && r != in->h - 1 && c != 0 && c != in->w - 1) continue;
                    int k = r * in->w + c;
                    if (!vis[k] && in->c[k] != bg) { vis[k] = 1; q[qt++] = k; }
                }
            while (qh < qt) {
                int cur = q[qh++], r = cur / in->w, c = cur % in->w;
                static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
                for (int d = 0; d < 4; d++) {
                    int nr = r + dr4[d], nc = c + dc4[d];
                    if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w) {
                        int nk = nr * in->w + nc;
                        if (!vis[nk] && in->c[nk] != bg) { vis[nk] = 1; q[qt++] = nk; }
                    }
                }
            }
            if (qt == 0) return 0;
            g_fill(out, in->h, in->w, bg);
            for (int k = 0; k < n; k++) if (vis[k]) out->c[k] = in->c[k];
            return 1;
        }
        case 96: {
            /* ARC-2 topological object-relation: keep ONLY strictly interior 4-connected fg objects (not touching any grid border) */
            int n = in->h * in->w;
            uint8_t vis[MAX_CELLS] = {0};
            int q[MAX_CELLS], qh = 0, qt = 0;
            for (int r = 0; r < in->h; r++)
                for (int c = 0; c < in->w; c++) {
                    if (r != 0 && r != in->h - 1 && c != 0 && c != in->w - 1) continue;
                    int k = r * in->w + c;
                    if (!vis[k] && in->c[k] != bg) { vis[k] = 1; q[qt++] = k; }
                }
            while (qh < qt) {
                int cur = q[qh++], r = cur / in->w, c = cur % in->w;
                static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
                for (int d = 0; d < 4; d++) {
                    int nr = r + dr4[d], nc = c + dc4[d];
                    if (nr >= 0 && nr < in->h && nc >= 0 && nc < in->w) {
                        int nk = nr * in->w + nc;
                        if (!vis[nk] && in->c[nk] != bg) { vis[nk] = 1; q[qt++] = nk; }
                    }
                }
            }
            int kept = 0;
            g_fill(out, in->h, in->w, bg);
            for (int k = 0; k < n; k++) {
                if (!vis[k] && in->c[k] != bg) { out->c[k] = in->c[k]; kept++; }
            }
            return kept > 0;
        }
        case 97: {
            /* ARC-2 symmetry completion: horizontal mirror union (fg(r,c) | fg(r,W-1-c)) */
            *out = *in;
            int changed = 0;
            for (int r = 0; r < in->h; r++)
                for (int c = 0; c < in->w; c++) {
                    uint8_t v = g_at(in, r, c);
                    uint8_t mv = g_at(in, r, in->w - 1 - c);
                    if (v == bg && mv != bg) { g_set(out, r, c, mv); changed = 1; }
                }
            return changed;
        }
        case 98: {
            /* ARC-2 symmetry completion: vertical mirror union (fg(r,c) | fg(H-1-r,c)) */
            *out = *in;
            int changed = 0;
            for (int r = 0; r < in->h; r++)
                for (int c = 0; c < in->w; c++) {
                    uint8_t v = g_at(in, r, c);
                    uint8_t mv = g_at(in, in->h - 1 - r, c);
                    if (v == bg && mv != bg) { g_set(out, r, c, mv); changed = 1; }
                }
            return changed;
        }
        case 99: {
            /* ARC-2 symmetry completion: 4-way dihedral mirror union (H + V + 180) */
            *out = *in;
            int changed = 0;
            for (int r = 0; r < in->h; r++)
                for (int c = 0; c < in->w; c++) {
                    if (g_at(in, r, c) != bg) continue;
                    uint8_t cand = g_at(in, r, in->w - 1 - c);
                    if (cand == bg) cand = g_at(in, in->h - 1 - r, c);
                    if (cand == bg) cand = g_at(in, in->h - 1 - r, in->w - 1 - c);
                    if (cand != bg) { g_set(out, r, c, cand); changed = 1; }
                }
            return changed;
        }
        default: return 0;
    }
}
#define NUM_BASE_OPS 100

/* Optional train-only online discrete bigram transition prior (0 neural floats) */
static uint16_t g_arc_bigram_prior[NUM_BASE_OPS][NUM_BASE_OPS];

void arc_fs_reset_bigram_prior(void) {
    memset(g_arc_bigram_prior, 0, sizeof(g_arc_bigram_prior));
}

void arc_fs_set_bigram_prior(int prev_op, int next_op, int weight) {
    if (prev_op >= 0 && prev_op < NUM_BASE_OPS && next_op >= 0 && next_op < NUM_BASE_OPS && weight >= 0) {
        g_arc_bigram_prior[prev_op][next_op] = (uint16_t)(weight > 60000 ? 60000 : weight);
    }
}

/* O(1) open-addressing 64-bit hash table for exact observational-equivalence dedup */
#define SEEN_HT_CAP 16384
#define SEEN_HT_MASK (SEEN_HT_CAP - 1)

static inline int seen_ht_insert(uint64_t *ht, uint64_t h) {
    if (h == 0) h = 0x9e3779b97f4a7c15ULL;
    uint32_t slot = (uint32_t)(h ^ (h >> 32)) & SEEN_HT_MASK;
    for (int probe = 0; probe < 12; probe++) {
        uint64_t cur = ht[slot];
        if (cur == h) return 0; /* duplicate */
        if (cur == 0) { ht[slot] = h; return 1; }
        slot = (slot + 1u) & SEEN_HT_MASK;
    }
    ht[slot] = h;
    return 1;
}

/* 6 general binary grid-algebraic combinators (0..5) */
#define NUM_BIN_OPS 6
static int apply_bin_grid(const Grid *a, const Grid *b, Grid *out, int bid) {
    if (a->h != b->h || a->w != b->w) return 0;
    uint8_t bga = g_bg(a, 0), bgb = g_bg(b, 0);
    int n = a->h * a->w;
    out->h = a->h; out->w = a->w;
    if (bid == 0) { /* b fg over a */
        for (int k = 0; k < n; k++) out->c[k] = (b->c[k] != bgb) ? b->c[k] : a->c[k];
    } else if (bid == 1) { /* a fg over b */
        for (int k = 0; k < n; k++) out->c[k] = (a->c[k] != bga) ? a->c[k] : b->c[k];
    } else if (bid == 2) { /* a fg minus b fg */
        for (int k = 0; k < n; k++) out->c[k] = (a->c[k] != bga && b->c[k] == bgb) ? a->c[k] : bga;
    } else if (bid == 3) { /* b fg minus a fg */
        for (int k = 0; k < n; k++) out->c[k] = (b->c[k] != bgb && a->c[k] == bga) ? b->c[k] : bgb;
    } else if (bid == 4) { /* a fg masked by b fg (keep b color) */
        for (int k = 0; k < n; k++) out->c[k] = (a->c[k] != bga && b->c[k] != bgb) ? b->c[k] : bgb;
    } else { /* xor fg */
        for (int k = 0; k < n; k++) {
            int fa = (a->c[k] != bga), fb = (b->c[k] != bgb);
            out->c[k] = (fa ^ fb) ? (fa ? a->c[k] : b->c[k]) : bgb;
        }
    }
    return 1;
}

static int apply_bin_gs(const Task *T, const GridSet *a, const GridSet *b, GridSet *out, int bid) {
    out->valid = 1;
    for (int i = 0; i < T->n_tr; i++) if (!apply_bin_grid(&a->tr[i], &b->tr[i], &out->tr[i], bid)) { out->valid = 0; return 0; }
    for (int i = 0; i < T->n_te; i++) if (!apply_bin_grid(&a->te[i], &b->te[i], &out->te[i], bid)) { out->valid = 0; return 0; }
    return 1;
}

static int apply_unary_gs(const Task *T, const GridSet *in, GridSet *out, int oid) {
    out->valid = 1;
    for (int i = 0; i < T->n_tr; i++) if (!apply_base_op(&in->tr[i], &out->tr[i], oid)) { out->valid = 0; return 0; }
    for (int i = 0; i < T->n_te; i++) if (!apply_base_op(&in->te[i], &out->te[i], oid)) { out->valid = 0; return 0; }
    return 1;
}

/* Discrete GraphTM-style bit-clause relational task prior (14 boolean features -> integer op votes) */
static void compute_graphtm_op_order(const Task *T, int prev_op, int out_order[NUM_BASE_OPS]) {
    int shrink = 1, grow = 1, fg_grew = 1, fg_shrank = 1, half_dim = 1;
    int sym_h = 1, sym_v = 1, sym_180 = 1, sym_diag = 1, fewer_cols = 0;
    for (int i = 0; i < T->n_tr; i++) {
        const Grid *pi = &T->tr_in[i], *po = &T->tr_out[i];
        if (po->h >= pi->h && po->w >= pi->w) shrink = 0;
        if (po->h <= pi->h && po->w <= pi->w) grow = 0;
        if (!((pi->h == po->h * 2 && pi->w == po->w) || (pi->w == po->w * 2 && pi->h == po->h))) half_dim = 0;
        uint8_t bgi = g_bg(pi, 0), bgo = g_bg(po, 0);
        int fgi = 0, fgo = 0, ci[10] = {0}, co[10] = {0};
        for (int k = 0; k < pi->h * pi->w; k++) { if (pi->c[k] != bgi) fgi++; ci[pi->c[k]] = 1; }
        for (int k = 0; k < po->h * po->w; k++) { if (po->c[k] != bgo) fgo++; co[po->c[k]] = 1; }
        if (fgo <= fgi) fg_grew = 0;
        if (fgo >= fgi) fg_shrank = 0;
        int nci = 0, nco = 0;
        for (int c = 0; c < 10; c++) { nci += ci[c]; nco += co[c]; }
        if (nco < nci) fewer_cols = 1;
        for (int r = 0; r < po->h && (sym_h || sym_v || sym_180); r++)
            for (int c = 0; c < po->w; c++) {
                uint8_t v = g_at(po, r, c);
                if (sym_h && v != g_at(po, r, po->w - 1 - c)) sym_h = 0;
                if (sym_v && v != g_at(po, po->h - 1 - r, c)) sym_v = 0;
                if (sym_180 && v != g_at(po, po->h - 1 - r, po->w - 1 - c)) sym_180 = 0;
            }
        if (po->h != po->w) sym_diag = 0;
        else for (int r = 0; r < po->h && sym_diag; r++)
            for (int c = r + 1; c < po->w; c++)
                if (g_at(po, r, c) != g_at(po, c, r)) { sym_diag = 0; break; }
    }
    int score[NUM_BASE_OPS];
    for (int op = 0; op < NUM_BASE_OPS; op++) {
        int s = 10;
        if (op < 8) s += 4;
        if (shrink && ((op >= 8 && op <= 16) || (op >= 91 && op <= 94))) s += 40;
        if (half_dim && (op >= 91 && op <= 94)) s += 55;
        if (grow && (op >= 62 && op <= 65)) s += 45;
        if (T->all_same_dim && (op >= 8 && op <= 16)) s -= 6;
        if (T->all_same_dim && (op >= 62 && op <= 65)) s -= 8;
        if (fg_grew && ((op >= 33 && op <= 61) || (op >= 81 && op <= 84) || op == 87 || op == 88 || op == 98 || op == 99)) s += 26;
        if (fg_shrank && (op == 75 || op == 76 || op == 78 || op == 79 || op == 80 || op == 95 || op == 96 || op == 97 || (op >= 41 && op <= 45))) s += 28;
        if (fewer_cols && (op == 78 || op == 79 || op == 80 || op == 95 || op == 96 || op == 97)) s += 16;
        if (sym_h && (op == 59 || op == 81 || op == 85 || op == 62)) s += 30;
        if (sym_v && (op == 60 || op == 82 || op == 86 || op == 63)) s += 30;
        if (sym_180 && (op == 61 || op == 83)) s += 26;
        if (sym_diag && op == 84) s += 26;
        if (T->all_same_dim && !fg_grew && !fg_shrank && ((op >= 17 && op <= 32) || (op >= 66 && op <= 73) || op == 89 || op == 90)) s += 24;
        if (prev_op >= 0 && prev_op < NUM_BASE_OPS) {
            int bw = (int)g_arc_bigram_prior[prev_op][op];
            if (bw > 0) s += (bw > 60 ? 60 : bw);
        }
        score[op] = s;
        out_order[op] = op;
    }
    /* Insertion sort descending by discrete clause score (NUM_BASE_OPS == 96, <1 us) */
    for (int i = 1; i < NUM_BASE_OPS; i++) {
        int k = out_order[i], j = i - 1;
        while (j >= 0 && score[out_order[j]] < score[k]) { out_order[j + 1] = out_order[j]; j--; }
        out_order[j + 1] = k;
    }
}

/* Strict anti-overfit 2-grid residual pixel LUT `(cur[k], base[k]) -> out[k]`.
 * Only fires when T->n_tr >= 2, deterministic on all train pairs, EVERY non-identity
 * rule is witnessed in >=2 distinct train examples, total non-id rules <= 6, and EVERY
 * test `(cur, base)` pair was seen during train. Preserves high prec@2! */
static void try_residual_pair_lut(Task *T, const GridSet *cur, const GridSet *base, int base_cost, const char *pfx) {
    if (T->n_tr < 2) return;
    int8_t lut[100];
    uint16_t ex_mask[100] = {0};
    memset(lut, -1, sizeof(lut));
    for (int i = 0; i < T->n_tr; i++) {
        const Grid *pc = &cur->tr[i], *pb = &base->tr[i], *po = &T->tr_out[i];
        if (pc->h != po->h || pc->w != po->w || pb->h != po->h || pb->w != po->w) return;
        int n = po->h * po->w;
        for (int k = 0; k < n; k++) {
            int key = (int)pc->c[k] * 10 + (int)pb->c[k];
            if (key < 0 || key >= 100) return;
            int8_t want = (int8_t)po->c[k];
            if (lut[key] == -1) lut[key] = want;
            else if (lut[key] != want) return;
            ex_mask[key] |= (uint16_t)(1u << i);
        }
    }
    int non_id_cur = 0, non_id_base = 0;
    for (int key = 0; key < 100; key++) {
        if (lut[key] < 0) continue;
        int cc = key / 10, bc = key % 10;
        if (lut[key] != cc) {
            non_id_cur++;
            /* Require >=2 distinct train examples supporting every non-identity rule */
            if (__builtin_popcount((unsigned)ex_mask[key]) < 2) return;
        }
        if (lut[key] != bc) non_id_base++;
    }
    if (non_id_cur == 0 || non_id_cur > 5 || non_id_base == 0) return;
    GridSet pred; pred.valid = 1;
    for (int i = 0; i < T->n_tr; i++) pred.tr[i] = T->tr_out[i];
    for (int i = 0; i < T->n_te; i++) {
        const Grid *pc = &cur->te[i], *pb = &base->te[i];
        if (pc->h != pb->h || pc->w != pb->w) return;
        pred.te[i].h = pc->h; pred.te[i].w = pc->w;
        int n = pc->h * pc->w;
        for (int k = 0; k < n; k++) {
            int key = (int)pc->c[k] * 10 + (int)pb->c[k];
            if (key < 0 || key >= 100 || lut[key] < 0) return;
            pred.te[i].c[k] = (uint8_t)lut[key];
        }
    }
    char nm[NAME_STRIDE];
    snprintf(nm, NAME_STRIDE, "w6lut:%.80s(r%d)", pfx, non_id_cur);
    task_record(T, pred.te, base_cost + 6 + non_id_cur * 2, nm);
}

static inline uint64_t xorshift64_step(uint64_t *st) {
    uint64_t x = *st;
    x ^= x << 13;
    x ^= x >> 7;
    x ^= x << 17;
    *st = x;
    return x;
}

/* FairlySymbolic-style Hamming + fg-IoU + color-hist + dim-ratio fitness (lower is better; 0 = exact!) */
static int score_gridset(const Task *T, const GridSet *gs) {
    int tot = 0;
    for (int i = 0; i < T->n_tr; i++) {
        const Grid *p = &gs->tr[i], *q = &T->tr_out[i];
        if (p->h == q->h && p->w == q->w) {
            int n = p->h * p->w, diff = 0, inter = 0, uni = 0;
            int hp[10] = {0}, hq[10] = {0};
            uint8_t bg = g_bg(q, 0);
            for (int k = 0; k < n; k++) {
                uint8_t vp = p->c[k], vq = q->c[k];
                hp[vp]++; hq[vq]++;
                if (vp != vq) diff++;
                int fp = (vp != bg), fq = (vq != bg);
                if (fp && fq) inter++;
                if (fp || fq) uni++;
            }
            int hl1 = 0;
            for (int c = 0; c < 10; c++) hl1 += abs(hp[c] - hq[c]);
            int px_term = (diff * 650) / (n > 0 ? n : 1);
            int iou_term = (uni > 0) ? (((uni - inter) * 200) / uni) : 0;
            int hist_term = (hl1 * 150) / (2 * (n > 0 ? n : 1));
            tot += px_term + iou_term + hist_term;
        } else if (p->h == q->w && p->w == q->h) {
            tot += 450;
        } else {
            tot += 700 + abs(p->h - q->h) * 10 + abs(p->w - q->w) * 10;
            if ((p->h > q->h && p->w >= q->w) || (q->h % p->h == 0 && q->w % p->w == 0)) tot -= 150;
        }
    }
    return tot / (T->n_tr > 0 ? T->n_tr : 1);
}

typedef struct {
    GridSet gs;
    uint64_t hash;
    int score;
    int cost;
    uint8_t gene[8];
    uint8_t glen;
    char name[64];
} BeamNode;

#define BEAM_CAP 40

static void beam_insert_sorted(BeamNode *arr, int *cnt, int cap, const BeamNode *cand) {
    if (*cnt < cap || cand->score < arr[*cnt - 1].score) {
        int pos = (*cnt < cap) ? (*cnt)++ : (cap - 1);
        arr[pos] = *cand;
        while (pos > 0 && arr[pos].score < arr[pos - 1].score) {
            BeamNode tmp = arr[pos]; arr[pos] = arr[pos - 1]; arr[pos - 1] = tmp;
            pos--;
        }
    }
}

static int eval_gene_gs(const Task *T, const GridSet *base, const uint8_t *gene, int glen, GridSet *out) {
    GridSet cur = *base, nxt;
    for (int i = 0; i < glen; i++) {
        uint8_t g = gene[i];
        if (g < NUM_BASE_OPS) {
            if (!apply_unary_gs(T, &cur, &nxt, (int)g)) return 0;
        } else if (g >= 128 && g < 128 + NUM_BIN_OPS) {
            if (!apply_bin_gs(T, &cur, base, &nxt, (int)(g - 128))) return 0;
        } else {
            return 0;
        }
        cur = nxt;
    }
    *out = cur;
    return 1;
}

/* ============================================================================
 * Phase BH-1 (Wave 7): Multi-Parser Object-Multigraph + Exact Bongard/Causality
 * Property Separator + Rigid Object Physics + Indicator Rays + Template Stamp
 * + Diff-Dim Bongard Crop/Sort + 2-Stage Sequential Composition (lambda >= 1.2)
 * Zero neural weights, zero eval tuning, pure C99 (reuses `extract_objects`).
 * ============================================================================ */

#define W7_NPREDS 32
#define W7_NLITS  64 /* 0..31 = pred p true; 32..63 = pred (p-32) false */

static void w7_compute_pred_masks(const ObjList *ol, uint32_t *masks) {
    int n = ol->n;
    if (n <= 0) return;
    int max_area = -1, min_area = 99999, max_holes = 0;
    int min_r0 = 999, max_r1 = -1, min_c0 = 999, max_c1 = -1;
    int col_freq[10] = {0};
    int key_col_dot = -1, key_col_big = -1;
    for (int i = 0; i < n; i++) {
        const Obj *ob = &ol->o[i];
        if (ob->area > max_area) { max_area = ob->area; key_col_big = ob->color; }
        if (ob->area < min_area) min_area = ob->area;
        if (ob->n_holes > max_holes) max_holes = ob->n_holes;
        if (ob->r0 < min_r0) min_r0 = ob->r0;
        if (ob->r1 > max_r1) max_r1 = ob->r1;
        if (ob->c0 < min_c0) min_c0 = ob->c0;
        if (ob->c1 > max_c1) max_c1 = ob->c1;
        if (ob->color < 10) col_freq[ob->color]++;
        if (ob->area == 1 && ob->n_adj8 == 0 && key_col_dot < 0) key_col_dot = ob->color;
    }
    int max_cf = 0, min_cf = 99999;
    for (int c = 0; c < 10; c++) {
        if (col_freq[c] > 0) {
            if (col_freq[c] > max_cf) max_cf = col_freq[c];
            if (col_freq[c] < min_cf) min_cf = col_freq[c];
        }
    }
    for (int i = 0; i < n; i++) {
        const Obj *ob = &ol->o[i];
        int afreq = 0;
        for (int j = 0; j < n; j++) if (ol->o[j].area == ob->area) afreq++;
        int cf = (ob->color < 10) ? col_freq[ob->color] : 0;
        uint32_t m = 0u;
        if (ob->area == 1) m |= (1u << 0);
        if (ob->area == max_area) m |= (1u << 1);
        if (ob->area == min_area) m |= (1u << 2);
        if (ob->is_rect) m |= (1u << 3);
        if (ob->is_square) m |= (1u << 4);
        if (ob->is_hollow_frame) m |= (1u << 5);
        if (ob->n_holes > 0) m |= (1u << 6);
        if (max_holes > 0 && ob->n_holes == max_holes) m |= (1u << 7);
        if (ob->touches_border) m |= (1u << 8);
        if (ob->sym_h) m |= (1u << 9);
        if (ob->sym_v) m |= (1u << 10);
        if (ob->shape_freq == 1) m |= (1u << 11);
        if (ob->shape_freq_d4 == 1) m |= (1u << 12);
        if (ob->n_adj4 > 0) m |= (1u << 13);
        if (ob->n_adj8 > 0) m |= (1u << 14);
        if (ob->contained_by >= 0) m |= (1u << 15);
        if (ob->n_contains > 0) m |= (1u << 16);
        if (ob->n_colors > 1) m |= (1u << 17);
        if (ob->bh == 1 && ob->bw > 1) m |= (1u << 18);
        if (ob->bw == 1 && ob->bh > 1) m |= (1u << 19);
        if (ob->bh > ob->bw) m |= (1u << 20);
        if (ob->bw > ob->bh) m |= (1u << 21);
        if (cf == 1) m |= (1u << 22);
        if (cf == max_cf && max_cf > min_cf) m |= (1u << 23);
        if (cf == min_cf && max_cf > min_cf) m |= (1u << 24);
        if (afreq == 1) m |= (1u << 25);
        if (ob->r0 == min_r0) m |= (1u << 26);
        if (ob->r1 == max_r1) m |= (1u << 27);
        if (ob->c0 == min_c0) m |= (1u << 28);
        if (ob->c1 == max_c1) m |= (1u << 29);
        if (max_area > min_area && 2 * ob->area > max_area + min_area) m |= (1u << 30);
        if ((key_col_dot >= 0 && ob->color == key_col_dot) || (key_col_dot < 0 && key_col_big >= 0 && ob->color == key_col_big)) m |= (1u << 31);
        masks[i] = m;
    }
}

static inline int w7_eval_lit(uint32_t mask, int lit) {
    if (lit < 0) return 1; /* wildcard true */
    if (lit < 32) return (int)((mask >> lit) & 1u);
    return (int)(((mask >> (lit - 32)) & 1u) == 0u);
}

/* Extended selector supporting color==c (lit 64..73) and color!=c (lit 74..83) */
static inline int w7_eval_sel(uint32_t mask, uint8_t obj_col, int lit) {
    if (lit < 64) return w7_eval_lit(mask, lit);
    if (lit < 74) return (int)(obj_col == (uint8_t)(lit - 64));
    return (int)(obj_col != (uint8_t)(lit - 74));
}

/* Exact Bongard separator: find 1 literal (l2=-1) or 2-literal conjunction (l1 & l2)
 * matching all `pos` masks and rejecting all `neg` masks. Returns 1 (1-lit), 2 (2-lit), or 0. */
static int w7_find_bongard_sep(
    const uint32_t *pos, int n_pos,
    const uint32_t *neg, int n_neg,
    int allow_pair,
    int *out_l1, int *out_l2
) {
    if (n_pos == 0) return 0;
    if (n_neg == 0) { *out_l1 = -1; *out_l2 = -1; return 1; }
    uint32_t all_one = 0xFFFFFFFFu, all_zero = 0xFFFFFFFFu;
    for (int i = 0; i < n_pos; i++) {
        all_one &= pos[i];
        all_zero &= ~pos[i];
    }
    int cand_lits[W7_NLITS], nc = 0;
    for (int p = 0; p < W7_NPREDS; p++) {
        if ((all_one >> p) & 1u) cand_lits[nc++] = p;
        if ((all_zero >> p) & 1u) cand_lits[nc++] = p + 32;
    }
    /* Prefer exact single literal (minimum MDL) */
    for (int ci = 0; ci < nc; ci++) {
        int l1 = cand_lits[ci], ok = 1;
        for (int j = 0; j < n_neg; j++) {
            if (w7_eval_lit(neg[j], l1)) { ok = 0; break; }
        }
        if (ok) { *out_l1 = l1; *out_l2 = -1; return 1; }
    }
    /* Strict anti-overfit gate for 2-literal conjunction */
    if (!allow_pair || nc < 2 || (n_pos + n_neg) < 4) return 0;
    for (int ci = 0; ci < nc; ci++) {
        int l1 = cand_lits[ci];
        for (int cj = ci + 1; cj < nc; cj++) {
            int l2 = cand_lits[cj], ok = 1;
            if ((l1 % 32) == (l2 % 32)) continue;
            for (int j = 0; j < n_neg; j++) {
                if (w7_eval_lit(neg[j], l1) && w7_eval_lit(neg[j], l2)) { ok = 0; break; }
            }
            if (ok) { *out_l1 = l1; *out_l2 = l2; return 2; }
        }
    }
    return 0;
}

/* Rigid-body object slide in direction dir (0=U,1=D,2=L,3=R) until border or static obstacle.
 * trail_mode: 0=clear vacated cells, 1=paint object's dominant color along swept path. */
static void w7_rigid_slide_grid(
    const Grid *in, const ObjList *ol, const uint32_t *masks,
    int l1, int l2, int dir, int trail_mode, Grid *out
) {
    static const int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
    int h = in->h, w = in->w, n = ol->n;
    uint8_t bg = ol->bg;
    int is_mob[MAX_OBJS];
    int ord[MAX_OBJS];
    int off_r[MAX_OBJS] = {0}, off_c[MAX_OBJS] = {0};
    for (int i = 0; i < n; i++) {
        is_mob[i] = (w7_eval_sel(masks[i], ol->o[i].color, l1) && w7_eval_sel(masks[i], ol->o[i].color, l2));
        ord[i] = i;
    }
    /* Sort objects front-to-back along movement direction so stacking behaves physically */
    for (int i = 1; i < n; i++) {
        int ki = ord[i], j = i - 1;
        while (j >= 0) {
            int kj = ord[j], swap = 0;
            if (dir == 0 && ol->o[kj].r0 > ol->o[ki].r0) swap = 1;
            else if (dir == 1 && ol->o[kj].r1 < ol->o[ki].r1) swap = 1;
            else if (dir == 2 && ol->o[kj].c0 > ol->o[ki].c0) swap = 1;
            else if (dir == 3 && ol->o[kj].c1 < ol->o[ki].c1) swap = 1;
            if (!swap) break;
            ord[j + 1] = kj; j--;
        }
        ord[j + 1] = ki;
    }
    int16_t occ[MAX_CELLS];
    for (int k = 0; k < h * w; k++) occ[k] = -1;
    g_fill(out, h, w, bg);
    /* Place static objects first */
    for (int i = 0; i < n; i++) {
        if (is_mob[i]) continue;
        const Obj *ob = &ol->o[i];
        for (int t = 0; t < ob->cell_len; t++) {
            int idx = ol->cells[ob->cell_off + t];
            occ[idx] = (int16_t)i;
            out->c[idx] = in->c[idx];
        }
    }
    /* Slide each mobile rigid object until hitting border or occupied cell */
    for (int oi = 0; oi < n; oi++) {
        int i = ord[oi];
        if (!is_mob[i]) continue;
        const Obj *ob = &ol->o[i];
        int sr = 0, sc = 0;
        for (int step = 1; step < MAX_DIM; step++) {
            int nr_off = sr + dr[dir], nc_off = sc + dc[dir], can = 1;
            for (int t = 0; t < ob->cell_len; t++) {
                int idx = ol->cells[ob->cell_off + t];
                int nr = idx / w + nr_off, nc = idx % w + nc_off;
                if (nr < 0 || nr >= h || nc < 0 || nc >= w || occ[nr * w + nc] != -1) { can = 0; break; }
            }
            if (!can) break;
            sr = nr_off; sc = nc_off;
        }
        off_r[i] = sr; off_c[i] = sc;
        if (trail_mode == 1) {
            int steps = abs(sr) + abs(sc);
            for (int s = 0; s < steps; s++) {
                int tr = dr[dir] * s, tc = dc[dir] * s;
                for (int t = 0; t < ob->cell_len; t++) {
                    int idx = ol->cells[ob->cell_off + t];
                    int rr = idx / w + tr, cc = idx % w + tc;
                    if (out->c[rr * w + cc] == bg) out->c[rr * w + cc] = in->c[idx];
                }
            }
        }
        for (int t = 0; t < ob->cell_len; t++) {
            int idx = ol->cells[ob->cell_off + t];
            int rr = idx / w + off_r[i], cc = idx % w + off_c[i];
            occ[rr * w + cc] = (int16_t)i;
            out->c[rr * w + cc] = in->c[idx];
        }
    }
}

/* Magnet slide: each mobile object moves along the cardinal axis toward the nearest
 * row- or col-overlapping static anchor (same_col_only=1 requires matching color). */
static void w7_magnet_slide_grid(
    const Grid *in, const ObjList *ol, const uint32_t *masks,
    int l1, int l2, int same_col_only, int trail_mode, Grid *out
) {
    int h = in->h, w = in->w, n = ol->n;
    uint8_t bg = ol->bg;
    int is_mob[MAX_OBJS];
    int16_t occ[MAX_CELLS];
    for (int k = 0; k < h * w; k++) occ[k] = -1;
    g_fill(out, h, w, bg);
    for (int i = 0; i < n; i++) {
        is_mob[i] = (w7_eval_sel(masks[i], ol->o[i].color, l1) && w7_eval_sel(masks[i], ol->o[i].color, l2));
        if (!is_mob[i]) {
            const Obj *ob = &ol->o[i];
            for (int t = 0; t < ob->cell_len; t++) {
                int idx = ol->cells[ob->cell_off + t];
                occ[idx] = (int16_t)i;
                out->c[idx] = in->c[idx];
            }
        }
    }
    static const int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
    for (int i = 0; i < n; i++) {
        if (!is_mob[i]) continue;
        const Obj *ob = &ol->o[i];
        int best_dir = -1, best_dist = 9999;
        uint8_t anchor_col = ob->color;
        for (int j = 0; j < n; j++) {
            if (is_mob[j]) continue;
            const Obj *an = &ol->o[j];
            if (same_col_only && an->color != ob->color) continue;
            int col_ov = !(ob->c1 < an->c0 || an->c1 < ob->c0);
            int row_ov = !(ob->r1 < an->r0 || an->r1 < ob->r0);
            if (col_ov && an->r1 < ob->r0 && (ob->r0 - an->r1) < best_dist) { best_dist = ob->r0 - an->r1; best_dir = 0; anchor_col = an->color; }
            if (col_ov && an->r0 > ob->r1 && (an->r0 - ob->r1) < best_dist) { best_dist = an->r0 - ob->r1; best_dir = 1; anchor_col = an->color; }
            if (row_ov && an->c1 < ob->c0 && (ob->c0 - an->c1) < best_dist) { best_dist = ob->c0 - an->c1; best_dir = 2; anchor_col = an->color; }
            if (row_ov && an->c0 > ob->c1 && (an->c0 - ob->c1) < best_dist) { best_dist = an->c0 - ob->c1; best_dir = 3; anchor_col = an->color; }
        }
        int sr = 0, sc = 0;
        if (best_dir >= 0) {
            for (int step = 1; step < MAX_DIM; step++) {
                int nr_off = sr + dr[best_dir], nc_off = sc + dc[best_dir], can = 1;
                for (int t = 0; t < ob->cell_len; t++) {
                    int idx = ol->cells[ob->cell_off + t];
                    int nr = idx / w + nr_off, nc = idx % w + nc_off;
                    if (nr < 0 || nr >= h || nc < 0 || nc >= w || occ[nr * w + nc] != -1) { can = 0; break; }
                }
                if (!can) break;
                sr = nr_off; sc = nc_off;
            }
            if (trail_mode > 0) {
                int steps = abs(sr) + abs(sc);
                for (int s = 0; s < steps; s++) {
                    int tr = dr[best_dir] * s, tc = dc[best_dir] * s;
                    for (int t = 0; t < ob->cell_len; t++) {
                        int idx = ol->cells[ob->cell_off + t];
                        int rr = idx / w + tr, cc = idx % w + tc;
                        if (out->c[rr * w + cc] == bg)
                            out->c[rr * w + cc] = (trail_mode == 2) ? anchor_col : in->c[idx];
                    }
                }
            }
        }
        for (int t = 0; t < ob->cell_len; t++) {
            int idx = ol->cells[ob->cell_off + t];
            int rr = idx / w + sr, cc = idx % w + sc;
            occ[rr * w + cc] = (int16_t)i;
            out->c[rr * w + cc] = in->c[idx];
        }
    }
}

/* Per-object reference-frame local transform (Monty-style).
 * act: 0=rot90, 1=rot180, 2=rot270, 3=flip_h, 4=flip_v, 5=fill_bbox, 6=hollow4,
 *      7=outline4(col), 8=outline8(col), 9=fill_holes(col), 10..13=mirror_adj(U,D,L,R) */
static void w7_local_obj_transform_grid(
    const Grid *in, const ObjList *ol, const uint32_t *masks,
    int l1, int l2, int act, uint8_t col, Grid *out
) {
    int h = in->h, w = in->w;
    uint8_t bg = ol->bg;
    *out = *in;
    for (int i = 0; i < ol->n; i++) {
        if (!(w7_eval_sel(masks[i], ol->o[i].color, l1) && w7_eval_sel(masks[i], ol->o[i].color, l2))) continue;
        const Obj *ob = &ol->o[i];
        if (act <= 4) {
            /* Clear original cells, apply D4 inside bbox if square (or flip/180 for any rect) */
            if ((act == 0 || act == 2) && ob->bh != ob->bw) continue;
            Grid sub, tf;
            g_fill(&sub, ob->bh, ob->bw, bg);
            for (int t = 0; t < ob->cell_len; t++) {
                int idx = ol->cells[ob->cell_off + t];
                sub.c[(idx / w - ob->r0) * ob->bw + (idx % w - ob->c0)] = in->c[idx];
                out->c[idx] = bg;
            }
            static const int d4_map[5] = {1, 2, 3, 4, 5};
            g_d4(&sub, &tf, d4_map[act]);
            for (int r = 0; r < tf.h; r++)
                for (int c = 0; c < tf.w; c++) {
                    uint8_t v = tf.c[r * tf.w + c];
                    if (v != bg) g_set(out, ob->r0 + r, ob->c0 + c, v);
                }
        } else if (act == 5) {
            for (int r = ob->r0; r <= ob->r1; r++)
                for (int c = ob->c0; c <= ob->c1; c++)
                    if (g_at(out, r, c) == bg) g_set(out, r, c, ob->color);
        } else if (act == 6) {
            for (int t = 0; t < ob->cell_len; t++) {
                int idx = ol->cells[ob->cell_off + t];
                int r = idx / w, c = idx % w;
                if (r > 0 && r < h - 1 && c > 0 && c < w - 1 &&
                    ol->owner[(r - 1) * w + c] == i && ol->owner[(r + 1) * w + c] == i &&
                    ol->owner[r * w + (c - 1)] == i && ol->owner[r * w + (c + 1)] == i)
                    out->c[idx] = bg;
            }
        } else if (act == 7 || act == 8) {
            static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
            static const int dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};
            int nd = (act == 7) ? 4 : 8;
            for (int t = 0; t < ob->cell_len; t++) {
                int idx = ol->cells[ob->cell_off + t];
                int r = idx / w, c = idx % w;
                for (int d = 0; d < nd; d++) {
                    int nr = r + dr8[d], nc = c + dc8[d];
                    if (nr >= 0 && nr < h && nc >= 0 && nc < w && in->c[nr * w + nc] == bg)
                        out->c[nr * w + nc] = col;
                }
            }
        } else if (act == 9) {
            for (int r = ob->r0; r <= ob->r1; r++)
                for (int c = ob->c0; c <= ob->c1; c++)
                    if (ol->mask_cav[r * w + c]) g_set(out, r, c, col);
        } else if (act >= 10 && act <= 13) {
            int d = act - 10;
            for (int t = 0; t < ob->cell_len; t++) {
                int idx = ol->cells[ob->cell_off + t];
                int r = idx / w, c = idx % w, nr = r, nc = c;
                if (d == 0) nr = ob->r0 - 1 - (r - ob->r0);
                else if (d == 1) nr = ob->r1 + 1 + (ob->r1 - r);
                else if (d == 2) nc = ob->c0 - 1 - (c - ob->c0);
                else nc = ob->c1 + 1 + (ob->c1 - c);
                if (nr >= 0 && nr < h && nc >= 0 && nc < w && out->c[nr * w + nc] == bg)
                    out->c[nr * w + nc] = in->c[idx];
            }
        }
    }
}

/* Attached 1-px indicator dot ray emitter: if a 1-px object sits adjacent to a multi-px object,
 * emit a ray pointing away from (rev=0) or through (rev=1) the host object. */
static void w7_indicator_ray_grid(const Grid *in, const ObjList *ol, int rev, int col_mode, Grid *out) {
    static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
    static const int dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};
    int h = in->h, w = in->w;
    uint8_t bg = ol->bg;
    *out = *in;
    for (int i = 0; i < ol->n; i++) {
        const Obj *dot = &ol->o[i];
        if (dot->area != 1) continue;
        int r = dot->r0, c = dot->c0;
        for (int d = 0; d < 8; d++) {
            int hr = r - dr8[d], hc = c - dc8[d];
            if (hr < 0 || hr >= h || hc < 0 || hc >= w) continue;
            int ho = ol->owner[hr * w + hc];
            if (ho < 0 || ho == i || ol->o[ho].area < 2) continue;
            int step_r = rev ? -dr8[d] : dr8[d];
            int step_c = rev ? -dc8[d] : dc8[d];
            uint8_t paint = (col_mode == 1) ? ol->o[ho].color : dot->color;
            int rr = r + step_r, cc = c + step_c;
            while (rr >= 0 && rr < h && cc >= 0 && cc < w) {
                uint8_t cur = in->c[rr * w + cc];
                if (cur != bg) {
                    if (rev && ol->owner[rr * w + cc] == ho) { rr += step_r; cc += step_c; continue; }
                    break;
                }
                out->c[rr * w + cc] = paint;
                rr += step_r; cc += step_c;
            }
        }
    }
}

/* Pairwise axis-aligned object connector (mode: 0=same_color, 1=same_shape_d4, 2=same_area, 3=any) */
static void w7_connect_objects_grid(const Grid *in, const ObjList *ol, int mode, int full_span, uint8_t fix_col, Grid *out) {
    int h = in->h, w = in->w, n = ol->n;
    uint8_t bg = ol->bg;
    *out = *in;
    for (int i = 0; i < n; i++) {
        const Obj *a = &ol->o[i];
        for (int j = i + 1; j < n; j++) {
            const Obj *b = &ol->o[j];
            if (mode == 0 && a->color != b->color) continue;
            if (mode == 1 && a->h_d4 != b->h_d4) continue;
            if (mode == 2 && a->area != b->area) continue;
            uint8_t pc = (fix_col < 10) ? fix_col : a->color;
            int r_lo = a->r0 > b->r0 ? a->r0 : b->r0;
            int r_hi = a->r1 < b->r1 ? a->r1 : b->r1;
            if (r_lo <= r_hi && (a->c1 + 1 < b->c0 || b->c1 + 1 < a->c0)) {
                int c_start = (a->c1 < b->c0) ? (a->c1 + 1) : (b->c1 + 1);
                int c_end   = (a->c1 < b->c0) ? (b->c0 - 1) : (a->c0 - 1);
                int rm0 = full_span ? r_lo : (r_lo + r_hi) / 2;
                int rm1 = full_span ? r_hi : rm0;
                int blocked = 0;
                for (int r = rm0; r <= rm1 && !blocked; r++)
                    for (int c = c_start; c <= c_end; c++)
                        if (in->c[r * w + c] != bg) { blocked = 1; break; }
                if (!blocked)
                    for (int r = rm0; r <= rm1; r++)
                        for (int c = c_start; c <= c_end; c++) out->c[r * w + c] = pc;
            }
            int c_lo = a->c0 > b->c0 ? a->c0 : b->c0;
            int c_hi = a->c1 < b->c1 ? a->c1 : b->c1;
            if (c_lo <= c_hi && (a->r1 + 1 < b->r0 || b->r1 + 1 < a->r0)) {
                int r_start = (a->r1 < b->r0) ? (a->r1 + 1) : (b->r1 + 1);
                int r_end   = (a->r1 < b->r0) ? (b->r0 - 1) : (a->r0 - 1);
                int cm0 = full_span ? c_lo : (c_lo + c_hi) / 2;
                int cm1 = full_span ? c_hi : cm0;
                int blocked = 0;
                for (int r = r_start; r <= r_end && !blocked; r++)
                    for (int c = cm0; c <= cm1; c++)
                        if (in->c[r * w + c] != bg) { blocked = 1; break; }
                if (!blocked)
                    for (int r = r_start; r <= r_end; r++)
                        for (int c = cm0; c <= cm1; c++) out->c[r * w + c] = pc;
            }
        }
    }
}

/* W7-I: Enclosed-region paint-bucket seed fill (if an enclosed bg pocket contains
 * a single-color isolated marker object, flood the pocket with that marker's color!) */
static void w7_seed_cavity_fill_grid(const Grid *in, uint8_t bg, int mode, Grid *out) {
    /* mode 0: wall = dominant non-bg color; flood bg cavities containing a unique non-wall seed color.
     * mode 1: for each hollow rect/frame object (4-conn mono), if interior contains a unique other fg color, fill interior bg with it. */
    int h = in->h, w = in->w, n = h * w;
    *out = *in;
    int cnt[10] = {0};
    for (int k = 0; k < n; k++) if (in->c[k] != bg && in->c[k] < 10) cnt[in->c[k]]++;
    uint8_t wall = 255; int best = 0;
    for (int c = 0; c < 10; c++) if (cnt[c] > best) { best = cnt[c]; wall = (uint8_t)c; }
    if (wall >= 10) return;
    /* Find connected components of non-wall cells; any component not touching border gets filled by its unique non-bg seed */
    uint8_t vis[MAX_CELLS] = {0};
    int16_t q[MAX_CELLS];
    static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
    for (int s = 0; s < n; s++) {
        if (vis[s] || in->c[s] == wall) continue;
        int qh = 0, qt = 0, touches = 0, seed = -1, multi_seed = 0, has_bg = 0;
        vis[s] = 1; q[qt++] = (int16_t)s;
        while (qh < qt) {
            int cur = q[qh++], r = cur / w, c = cur % w;
            if (r == 0 || r == h - 1 || c == 0 || c == w - 1) touches = 1;
            uint8_t v = in->c[cur];
            if (v == bg) has_bg = 1;
            else {
                if (seed == -1) seed = v;
                else if (seed != v) multi_seed = 1;
            }
            for (int d = 0; d < 4; d++) {
                int nr = r + dr4[d], nc = c + dc4[d];
                if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                    int ni = nr * w + nc;
                    if (!vis[ni] && in->c[ni] != wall) { vis[ni] = 1; q[qt++] = (int16_t)ni; }
                }
            }
        }
        if (!touches && has_bg && seed >= 0 && !multi_seed) {
            for (int t = 0; t < qt; t++) {
                int idx = q[t];
                if (mode == 0 || in->c[idx] == bg) out->c[idx] = (uint8_t)seed;
            }
        }
    }
}

/* W7-J: Pixel-level collinear span connector along H/V/D1/D2 (dir_mask bits 0..3)
 * with optional obstacle stopping (stop_obs) and fixed or source color. */
static void w7_collinear_span_grid(const Grid *in, uint8_t bg, int dir_mask, int stop_obs, uint8_t fix_col, Grid *out) {
    static const int dr[4] = {0, 1, 1, 1}, dc[4] = {1, 0, 1, -1};
    int h = in->h, w = in->w;
    *out = *in;
    for (int d = 0; d < 4; d++) {
        if (!((dir_mask >> d) & 1)) continue;
        for (int r = 0; r < h; r++) {
            for (int c = 0; c < w; c++) {
                uint8_t v = in->c[r * w + c];
                if (v == bg) continue;
                /* Scan forward to find matching pixel of color v */
                int rr = r + dr[d], cc = c + dc[d], steps = 0;
                while (rr >= 0 && rr < h && cc >= 0 && cc < w) {
                    uint8_t u = in->c[rr * w + cc];
                    if (u == v) {
                        if (steps > 0) {
                            uint8_t pc = (fix_col < 10) ? fix_col : v;
                            int pr = r + dr[d], pc_c = c + dc[d];
                            while (pr != rr || pc_c != cc) {
                                if (in->c[pr * w + pc_c] == bg) out->c[pr * w + pc_c] = pc;
                                pr += dr[d]; pc_c += dc[d];
                            }
                        }
                        break;
                    }
                    if (stop_obs && u != bg) break;
                    rr += dr[d]; cc += dc[d]; steps++;
                }
            }
        }
    }
}

/* W7-K: Masked single-color hole repair by global reflection/rot180 or exact 2D periodicity.
 * Finds a single color `mc` forming a contiguous solid rectangle (or mask) and repairs cells
 * of `mc` using symmetry/period verified on ALL non-mc cells of the grid! */
static int w7_repair_mask_grid(const Grid *in, uint8_t mc, int mode, Grid *out) {
    /* mode 0=flip_h, 1=flip_v, 2=rot180, 3=transpose(sq), 4=anti-transpose(sq), 5=period2d */
    int h = in->h, w = in->w, n = h * w, n_mc = 0;
    for (int k = 0; k < n; k++) if (in->c[k] == mc) n_mc++;
    if (n_mc == 0 || n_mc >= n / 2) return 0;
    *out = *in;
    if (mode <= 4) {
        if ((mode == 3 || mode == 4) && h != w) return 0;
        int checked = 0;
        for (int r = 0; r < h; r++) {
            for (int c = 0; c < w; c++) {
                int mr = r, mcol = c;
                if (mode == 0) mcol = w - 1 - c;
                else if (mode == 1) mr = h - 1 - r;
                else if (mode == 2) { mr = h - 1 - r; mcol = w - 1 - c; }
                else if (mode == 3) { mr = c; mcol = r; }
                else { mr = w - 1 - c; mcol = h - 1 - r; }
                uint8_t a = in->c[r * w + c], b = in->c[mr * w + mcol];
                if (a != mc && b != mc) {
                    if (a != b) return 0;
                    checked++;
                } else if (a == mc && b != mc) {
                    out->c[r * w + c] = b;
                } else if (a == mc && b == mc) {
                    return 0;
                }
            }
        }
        return checked >= 4;
    }
    /* mode 5: smallest exact 2D tile period (pr, pc) consistent with all non-mc cells */
    for (int pr = 1; pr <= (h > 12 ? 12 : h); pr++) {
        for (int pc = 1; pc <= (w > 12 ? 12 : w); pc++) {
            if (pr == h && pc == w) continue;
            if (pr * pc > 64) continue;
            int8_t tile[64];
            for (int t = 0; t < pr * pc; t++) tile[t] = -1;
            int ok = 1, sup = 0;
            for (int r = 0; r < h && ok; r++) {
                for (int c = 0; c < w; c++) {
                    uint8_t v = in->c[r * w + c];
                    if (v == mc) continue;
                    int ti = (r % pr) * pc + (c % pc);
                    if (tile[ti] == -1) tile[ti] = (int8_t)v;
                    else if (tile[ti] != (int8_t)v) { ok = 0; break; }
                    else sup++;
                }
            }
            if (!ok || sup < pr * pc) continue;
            for (int r = 0; r < h && ok; r++) {
                for (int c = 0; c < w; c++) {
                    if (in->c[r * w + c] != mc) continue;
                    int ti = (r % pr) * pc + (c % pc);
                    if (tile[ti] < 0) { ok = 0; break; }
                    out->c[r * w + c] = (uint8_t)tile[ti];
                }
            }
            if (ok) return 1;
        }
    }
    return 0;
}

/* W7-L: Rigid Jigsaw — drop isolated objects into exact D4-congruent (or exact) enclosed cavities */
static void w7_jigsaw_cavity_grid(const Grid *in, uint8_t bg, int allow_d4, Grid *out) {
    ObjList ol_obj, ol_cav;
    extract_objects(in, bg, 0, &ol_obj);
    extract_objects(in, bg, 4, &ol_cav);
    *out = *in;
    int used[MAX_OBJS] = {0};
    for (int ci = 0; ci < ol_cav.n; ci++) {
        const Obj *cv = &ol_cav.o[ci];
        for (int oi = 0; oi < ol_obj.n; oi++) {
            if (used[oi]) continue;
            const Obj *ob = &ol_obj.o[oi];
            if (ob->area != cv->area) continue;
            if (!allow_d4 && (ob->h_exact != cv->h_exact || ob->bh != cv->bh || ob->bw != cv->bw)) continue;
            if (allow_d4 && ob->h_d4 != cv->h_d4) continue;
            used[oi] = 1;
            for (int t = 0; t < ob->cell_len; t++) out->c[ol_obj.cells[ob->cell_off + t]] = bg;
            for (int t = 0; t < cv->cell_len; t++) out->c[ol_cav.cells[cv->cell_off + t]] = ob->color;
            break;
        }
    }
}

/* Single pass of Wave-7 Bongard object physics; optionally returns best strictly-improving
 * intermediate GridSet for 2-stage composition (`best_part`). */
static void w7_run_pass(
    Task *T, const GridSet *src, int base_cost, const char *pfx,
    double dl, GridSet *best_part, int *best_part_sc, char *best_part_nm
) {
    int stop_n = (T->n_sols < stop_n) ? 1 : 2;
    ObjList *tr_ol = (ObjList *)calloc((size_t)T->n_tr, sizeof(ObjList));
    ObjList *te_ol = (ObjList *)calloc((size_t)(T->n_te > 0 ? T->n_te : 1), sizeof(ObjList));
    uint32_t (*tr_m)[MAX_OBJS] = (uint32_t (*)[MAX_OBJS])calloc((size_t)T->n_tr, sizeof(*tr_m));
    uint32_t (*te_m)[MAX_OBJS] = (uint32_t (*)[MAX_OBJS])calloc((size_t)(T->n_te > 0 ? T->n_te : 1), sizeof(*te_m));
    if (!tr_ol || !te_ol || !tr_m || !te_m) {
        free(tr_ol); free(te_ol); free(tr_m); free(te_m); return;
    }

    int base_diff[MAX_PAIRS] = {0};
    int out_cols[10] = {0};
    if (T->all_same_dim) {
        for (int i = 0; i < T->n_tr; i++) {
            int n = src->tr[i].h * src->tr[i].w;
            for (int k = 0; k < n; k++) {
                if (src->tr[i].c[k] != T->tr_out[i].c[k]) {
                    base_diff[i]++;
                    out_cols[T->tr_out[i].c[k]] = 1;
                }
            }
        }
    }

    /* W7-I / J / K / L: Global Core-Knowledge field primitives (seed bucket, collinear span, mask repair, jigsaw) */
    if (T->all_same_dim && T->n_sols < stop_n && now_ms() < dl) {
        /* W7-I: Seeded cavity flood fill */
        for (int sm = 0; sm <= 1 && T->n_sols < stop_n; sm++) {
            GridSet gs; gs.valid = 1; int ch = 0;
            for (int i = 0; i < T->n_tr; i++) {
                w7_seed_cavity_fill_grid(&src->tr[i], g_bg(&src->tr[i], 0), sm, &gs.tr[i]);
                if (!g_eq(&gs.tr[i], &src->tr[i])) ch = 1;
            }
            if (!ch) continue;
            for (int i = 0; i < T->n_te; i++)
                w7_seed_cavity_fill_grid(&src->te[i], g_bg(&src->te[i], 0), sm, &gs.te[i]);
            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "%sw7_bucket(m%d)", pfx, sm);
            check_and_record(T, &gs, base_cost + 8, nm, 0, 0);
        }
        /* W7-J: Pixel-level collinear span (H/V/D1/D2, incl. diagonal spans!) */
        static const int dmasks[6] = {0x1, 0x2, 0x3, 0x4, 0xC, 0xF};
        for (int di = 0; di < 6 && T->n_sols < stop_n; di++) {
            for (int so = 0; so <= 1 && T->n_sols < stop_n; so++) {
                for (int fc = 10; fc >= 0 && T->n_sols < stop_n; fc--) {
                    if (fc < 10 && !out_cols[fc]) continue;
                    GridSet gs; gs.valid = 1; int ch = 0;
                    for (int i = 0; i < T->n_tr; i++) {
                        w7_collinear_span_grid(&src->tr[i], g_bg(&src->tr[i], 0), dmasks[di], so, (uint8_t)fc, &gs.tr[i]);
                        if (!g_eq(&gs.tr[i], &src->tr[i])) ch = 1;
                    }
                    if (!ch) continue;
                    for (int i = 0; i < T->n_te; i++)
                        w7_collinear_span_grid(&src->te[i], g_bg(&src->te[i], 0), dmasks[di], so, (uint8_t)fc, &gs.te[i]);
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "%sw7_span(m%d,s%d,c%d)", pfx, dmasks[di], so, fc);
                    check_and_record(T, &gs, base_cost + 8, nm, 0, 0);
                }
            }
        }
        /* W7-K: Masked hole repair via global symmetry or exact 2D tiling period */
        for (uint8_t mc = 0; mc < 10 && T->n_sols < stop_n; mc++) {
            for (int rm = 0; rm < 6 && T->n_sols < stop_n; rm++) {
                GridSet gs; gs.valid = 1; int ok = 1;
                for (int i = 0; i < T->n_tr && ok; i++)
                    if (!w7_repair_mask_grid(&src->tr[i], mc, rm, &gs.tr[i])) ok = 0;
                if (!ok) continue;
                for (int i = 0; i < T->n_te && ok; i++)
                    if (!w7_repair_mask_grid(&src->te[i], mc, rm, &gs.te[i])) ok = 0;
                if (!ok) continue;
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "%sw7_repair(mc%d,m%d)", pfx, mc, rm);
                check_and_record(T, &gs, base_cost + 7, nm, 0, 0);
            }
        }
        /* W7-L: Rigid jigsaw fit of free objects into exact/D4-matching enclosed cavities */
        for (int ad = 0; ad <= 1 && T->n_sols < stop_n; ad++) {
            GridSet gs; gs.valid = 1; int ch = 0;
            for (int i = 0; i < T->n_tr; i++) {
                w7_jigsaw_cavity_grid(&src->tr[i], g_bg(&src->tr[i], 0), ad, &gs.tr[i]);
                if (!g_eq(&gs.tr[i], &src->tr[i])) ch = 1;
            }
            if (!ch) continue;
            for (int i = 0; i < T->n_te; i++)
                w7_jigsaw_cavity_grid(&src->te[i], g_bg(&src->te[i], 0), ad, &gs.te[i]);
            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "%sw7_jigsaw(d%d)", pfx, ad);
            check_and_record(T, &gs, base_cost + 8, nm, 0, 0);
        }
    }

    int allow_pair = (T->n_tr >= 2);
    for (int pm = 0; pm < 5 && T->n_sols < stop_n; pm++) {
        if (now_ms() >= dl) break;
        if (pm == 4 && !T->all_same_dim) continue;
        int tot_objs = 0, any_empty = 0;
        for (int i = 0; i < T->n_tr; i++) {
            extract_objects(&src->tr[i], g_bg(&src->tr[i], 0), pm, &tr_ol[i]);
            w7_compute_pred_masks(&tr_ol[i], tr_m[i]);
            tot_objs += tr_ol[i].n;
            if (tr_ol[i].n == 0) any_empty = 1;
        }
        if (tot_objs < 2 || (any_empty && pm < 4)) continue;
        for (int i = 0; i < T->n_te; i++) {
            extract_objects(&src->te[i], g_bg(&src->te[i], 0), pm, &te_ol[i]);
            w7_compute_pred_masks(&te_ol[i], te_m[i]);
        }

        if (T->all_same_dim) {
            /* W7-A: Exact Bongard Conditional Keep / Delete */
            if (pm < 4 && T->n_tr >= 2) {
                uint32_t pos[MAX_PAIRS * MAX_OBJS], neg[MAX_PAIRS * MAX_OBJS];
                int np = 0, nn = 0, clean = 1;
                for (int i = 0; i < T->n_tr && clean; i++) {
                    const ObjList *ol = &tr_ol[i];
                    const Grid *gi = &src->tr[i], *go = &T->tr_out[i];
                    for (int oi = 0; oi < ol->n; oi++) {
                        const Obj *ob = &ol->o[oi];
                        int same = 1, all_bg = 1;
                        for (int t = 0; t < ob->cell_len; t++) {
                            int idx = ol->cells[ob->cell_off + t];
                            if (go->c[idx] != gi->c[idx]) same = 0;
                            if (go->c[idx] != ol->bg) all_bg = 0;
                        }
                        if (same) { if (np < MAX_PAIRS * MAX_OBJS) pos[np++] = tr_m[i][oi]; }
                        else if (all_bg) { if (nn < MAX_PAIRS * MAX_OBJS) neg[nn++] = tr_m[i][oi]; }
                        else { clean = 0; break; }
                    }
                }
                int l1 = -1, l2 = -1;
                if (clean && np >= 1 && nn >= 1) {
                    int ar = w7_find_bongard_sep(pos, np, neg, nn, allow_pair, &l1, &l2);
                    if (ar > 0 && (ar == 1 || (T->n_tr >= 3 || np + nn >= 5))) {
                        GridSet gs; gs.valid = 1;
                        for (int i = 0; i < T->n_tr; i++) {
                            g_fill(&gs.tr[i], src->tr[i].h, src->tr[i].w, tr_ol[i].bg);
                            for (int oi = 0; oi < tr_ol[i].n; oi++) {
                                if (!w7_eval_lit(tr_m[i][oi], l1) || !w7_eval_lit(tr_m[i][oi], l2)) continue;
                                const Obj *ob = &tr_ol[i].o[oi];
                                for (int t = 0; t < ob->cell_len; t++) {
                                    int idx = tr_ol[i].cells[ob->cell_off + t];
                                    gs.tr[i].c[idx] = src->tr[i].c[idx];
                                }
                            }
                        }
                        for (int i = 0; i < T->n_te; i++) {
                            g_fill(&gs.te[i], src->te[i].h, src->te[i].w, te_ol[i].bg);
                            for (int oi = 0; oi < te_ol[i].n; oi++) {
                                if (!w7_eval_lit(te_m[i][oi], l1) || !w7_eval_lit(te_m[i][oi], l2)) continue;
                                const Obj *ob = &te_ol[i].o[oi];
                                for (int t = 0; t < ob->cell_len; t++) {
                                    int idx = te_ol[i].cells[ob->cell_off + t];
                                    gs.te[i].c[idx] = src->te[i].c[idx];
                                }
                            }
                        }
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "%sw7_keep(p%d,l%d,%d)", pfx, pm, l1, l2);
                        check_and_record(T, &gs, base_cost + 6 + ar * 6, nm, 0, 0);
                    }
                }
            }

            /* W7-B: Exact Bongard Conditional Recolor (single + multi-color sequential!) */
            if (T->n_tr >= 2 && T->n_sols < stop_n) {
                int r_l1[10], r_l2[10], r_ar[10] = {0};
                int n_rules = 0;
                for (int cd = 0; cd < 10; cd++) {
                    if (!out_cols[cd]) continue;
                    uint32_t pos[MAX_PAIRS * MAX_OBJS], neg[MAX_PAIRS * MAX_OBJS];
                    int np = 0, nn = 0, pos_tr = 0;
                    for (int i = 0; i < T->n_tr; i++) {
                        const ObjList *ol = &tr_ol[i];
                        const Grid *gi = &src->tr[i], *go = &T->tr_out[i];
                        int saw_p = 0;
                        for (int oi = 0; oi < ol->n; oi++) {
                            const Obj *ob = &ol->o[oi];
                            int all_cd = 1, changed = 0, unchanged = 1;
                            for (int t = 0; t < ob->cell_len; t++) {
                                int idx = ol->cells[ob->cell_off + t];
                                if (go->c[idx] != cd) all_cd = 0;
                                if (go->c[idx] != gi->c[idx]) { changed = 1; unchanged = 0; }
                            }
                            if (all_cd && changed) {
                                if (np < MAX_PAIRS * MAX_OBJS) pos[np++] = tr_m[i][oi];
                                saw_p = 1;
                            } else if (unchanged || !all_cd) {
                                if (nn < MAX_PAIRS * MAX_OBJS) neg[nn++] = tr_m[i][oi];
                            }
                        }
                        pos_tr += saw_p;
                    }
                    if (np >= 2 && pos_tr >= 2 && nn >= 1) {
                        int l1 = -1, l2 = -1;
                        int ar = w7_find_bongard_sep(pos, np, neg, nn, (T->n_tr >= 3), &l1, &l2);
                        if (ar > 0) { r_l1[cd] = l1; r_l2[cd] = l2; r_ar[cd] = ar; n_rules++; }
                    }
                }
                if (n_rules >= 1 && n_rules <= 3) {
                    GridSet gs = *src;
                    int tot_ar = 0;
                    for (int cd = 0; cd < 10; cd++) {
                        if (!r_ar[cd]) continue;
                        tot_ar += r_ar[cd];
                        for (int i = 0; i < T->n_tr; i++)
                            for (int oi = 0; oi < tr_ol[i].n; oi++)
                                if (w7_eval_lit(tr_m[i][oi], r_l1[cd]) && w7_eval_lit(tr_m[i][oi], r_l2[cd])) {
                                    const Obj *ob = &tr_ol[i].o[oi];
                                    for (int t = 0; t < ob->cell_len; t++)
                                        gs.tr[i].c[tr_ol[i].cells[ob->cell_off + t]] = (uint8_t)cd;
                                }
                        for (int i = 0; i < T->n_te; i++)
                            for (int oi = 0; oi < te_ol[i].n; oi++)
                                if (w7_eval_lit(te_m[i][oi], r_l1[cd]) && w7_eval_lit(te_m[i][oi], r_l2[cd])) {
                                    const Obj *ob = &te_ol[i].o[oi];
                                    for (int t = 0; t < ob->cell_len; t++)
                                        gs.te[i].c[te_ol[i].cells[ob->cell_off + t]] = (uint8_t)cd;
                                }
                    }
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "%sw7_brec(p%d,nr%d,ar%d)", pfx, pm, n_rules, tot_ar);
                    check_and_record(T, &gs, base_cost + 6 + tot_ar * 6, nm, 0, 0);
                    if (best_part && T->n_sols < stop_n) {
                        int sc = score_gridset(T, &gs), strict_ok = 1;
                        for (int i = 0; i < T->n_tr; i++) {
                            int df = 0, nn2 = gs.tr[i].h * gs.tr[i].w;
                            for (int k = 0; k < nn2; k++) if (gs.tr[i].c[k] != T->tr_out[i].c[k]) df++;
                            if (df * 10 > base_diff[i] * 7) { strict_ok = 0; break; }
                        }
                        if (strict_ok && sc < *best_part_sc) {
                            *best_part = gs; *best_part_sc = sc;
                            snprintf(best_part_nm, 48, "w7_brec(p%d)|", pm);
                        }
                    }
                }
            }

            /* W7-B2: Dynamic Object-Property -> Color Map (strict support >= 2 per test key!) */
            if (T->n_tr >= 2 && T->n_sols < stop_n && now_ms() < dl) {
                for (int pk = 0; pk < 10 && T->n_sols < stop_n; pk++) {
                    int map_col[1024], map_cnt[1024];
                    for (int m = 0; m < 1024; m++) { map_col[m] = -1; map_cnt[m] = 0; }
                    int ok = 1, n_chg = 0, n_keys = 0;
                    for (int i = 0; i < T->n_tr && ok; i++) {
                        const ObjList *ol = &tr_ol[i];
                        const Grid *gi = &src->tr[i], *go = &T->tr_out[i];
                        for (int oi = 0; oi < ol->n; oi++) {
                            const Obj *ob = &ol->o[oi];
                            uint8_t c0 = go->c[ol->cells[ob->cell_off]];
                            for (int t = 1; t < ob->cell_len; t++)
                                if (go->c[ol->cells[ob->cell_off + t]] != c0) { ok = 0; break; }
                            if (!ok) break;
                            int key = -1;
                            if (pk == 0) key = ob->area;
                            else if (pk == 1) key = ob->n_holes;
                            else if (pk == 2) key = ob->bh * 32 + ob->bw;
                            else if (pk == 3) key = ob->perimeter;
                            else if (pk == 4) key = ob->n_adj4;
                            else if (pk == 5) key = ob->n_adj8;
                            else if (pk == 6) key = ob->shape_freq;
                            else if (pk == 7) key = ob->shape_freq_d4;
                            else if (pk == 8) key = (ob->sym_h ? 1 : 0) | (ob->sym_v ? 2 : 0) | (ob->is_rect ? 4 : 0) | (ob->is_square ? 8 : 0);
                            else key = ob->n_contains * 16 + (ob->contained_by >= 0 ? 1 : 0);
                            if (key < 0 || key >= 1024) { ok = 0; break; }
                            if (map_col[key] == -1) { map_col[key] = c0; map_cnt[key] = 1; n_keys++; }
                            else if (map_col[key] != c0) { ok = 0; break; }
                            else map_cnt[key]++;
                            if (c0 != gi->c[ol->cells[ob->cell_off]]) n_chg++;
                        }
                    }
                    if (!ok || n_chg < 2 || n_keys < 2) continue;
                    GridSet gs = *src;
                    for (int i = 0; i < T->n_tr; i++) gs.tr[i] = T->tr_out[i];
                    /* Verify no non-object background pixel changed on train! */
                    for (int i = 0; i < T->n_tr && ok; i++) {
                        int n = src->tr[i].h * src->tr[i].w;
                        for (int k = 0; k < n; k++)
                            if (tr_ol[i].owner[k] < 0 && src->tr[i].c[k] != T->tr_out[i].c[k]) { ok = 0; break; }
                    }
                    if (!ok) continue;
                    for (int i = 0; i < T->n_te && ok; i++) {
                        const ObjList *ol = &te_ol[i];
                        for (int oi = 0; oi < ol->n; oi++) {
                            const Obj *ob = &ol->o[oi];
                            int key = -1;
                            if (pk == 0) key = ob->area;
                            else if (pk == 1) key = ob->n_holes;
                            else if (pk == 2) key = ob->bh * 32 + ob->bw;
                            else if (pk == 3) key = ob->perimeter;
                            else if (pk == 4) key = ob->n_adj4;
                            else if (pk == 5) key = ob->n_adj8;
                            else if (pk == 6) key = ob->shape_freq;
                            else if (pk == 7) key = ob->shape_freq_d4;
                            else if (pk == 8) key = (ob->sym_h ? 1 : 0) | (ob->sym_v ? 2 : 0) | (ob->is_rect ? 4 : 0) | (ob->is_square ? 8 : 0);
                            else key = ob->n_contains * 16 + (ob->contained_by >= 0 ? 1 : 0);
                            if (key < 0 || key >= 1024 || map_col[key] < 0 || map_cnt[key] < 2) { ok = 0; break; }
                            for (int t = 0; t < ob->cell_len; t++)
                                gs.te[i].c[ol->cells[ob->cell_off + t]] = (uint8_t)map_col[key];
                        }
                    }
                    if (ok) {
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "%sw7_pmap(p%d,k%d,nk%d)", pfx, pm, pk, n_keys);
                        check_and_record(T, &gs, base_cost + 8 + n_keys * 2, nm, 0, 0);
                    }
                }
            }

            /* W7-B3: Relational Recolor by Unique Adjacent / Contained / Container / D4-Ref Color */
            if (pm < 2 && T->n_sols < stop_n && now_ms() < dl) {
                /* rm: 0=adj4 unique neighbor col, 1=adj8 unique neighbor col, 2=erase 1px cue after adj4,
                 *     3=erase 1px cue after adj8, 4=match D4-congruent unique-col/largest ref obj,
                 *     5=match parent container col, 6=match contained child col */
                for (int rm = 0; rm < 7 && T->n_sols < stop_n; rm++) {
                    GridSet gs = *src;
                    int changed = 0;
                    for (int pass = 0; pass < 2; pass++) {
                        int ngrids = pass ? T->n_te : T->n_tr;
                        for (int i = 0; i < ngrids; i++) {
                            const Grid *gi = pass ? &src->te[i] : &src->tr[i];
                            Grid *go = pass ? &gs.te[i] : &gs.tr[i];
                            const ObjList *ol = pass ? &te_ol[i] : &tr_ol[i];
                            int h = gi->h, w = gi->w;
                            static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
                            static const int dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};
                            for (int oi = 0; oi < ol->n; oi++) {
                                const Obj *ob = &ol->o[oi];
                                int nc_col = -1;
                                if (rm <= 3) {
                                    if (ob->area == 1) continue;
                                    int nd = (rm == 0 || rm == 2) ? 4 : 8;
                                    int cue_oid = -1, multi = 0;
                                    for (int t = 0; t < ob->cell_len && !multi; t++) {
                                        int idx = ol->cells[ob->cell_off + t];
                                        int r = idx / w, c = idx % w;
                                        for (int d = 0; d < nd; d++) {
                                            int nr = r + dr8[d], nc = c + dc8[d];
                                            if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                                            int nb = ol->owner[nr * w + nc];
                                            if (nb >= 0 && nb != oi && ol->o[nb].color != ob->color) {
                                                if (nc_col == -1) { nc_col = ol->o[nb].color; cue_oid = nb; }
                                                else if (nc_col != ol->o[nb].color) { multi = 1; break; }
                                            }
                                        }
                                    }
                                    if (multi) nc_col = -1;
                                    if (nc_col >= 0 && (rm == 2 || rm == 3) && cue_oid >= 0 && ol->o[cue_oid].area == 1) {
                                        const Obj *cb = &ol->o[cue_oid];
                                        for (int t = 0; t < cb->cell_len; t++)
                                            go->c[ol->cells[cb->cell_off + t]] = ol->bg;
                                    }
                                } else if (rm == 4) {
                                    /* Propagate unique non-majority color among D4-congruent peers */
                                    for (int oj = 0; oj < ol->n; oj++) {
                                        if (oj == oi || ol->o[oj].h_d4 != ob->h_d4) continue;
                                        if (ol->o[oj].color != ob->color && (ol->o[oj].touches_border || ol->o[oj].r0 < ob->r0)) {
                                            nc_col = ol->o[oj].color; break;
                                        }
                                    }
                                } else if (rm == 5 && ob->contained_by >= 0) {
                                    nc_col = ol->o[ob->contained_by].color;
                                } else if (rm == 6 && ob->n_contains == 1) {
                                    for (int oj = 0; oj < ol->n; oj++)
                                        if (ol->o[oj].contained_by == oi) { nc_col = ol->o[oj].color; break; }
                                }
                                if (nc_col >= 0 && nc_col != ob->color) {
                                    for (int t = 0; t < ob->cell_len; t++)
                                        go->c[ol->cells[ob->cell_off + t]] = (uint8_t)nc_col;
                                    if (!pass) changed = 1;
                                }
                            }
                        }
                    }
                    if (!changed) continue;
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "%sw7_relrec(p%d,r%d)", pfx, pm, rm);
                    check_and_record(T, &gs, base_cost + 9, nm, 0, 0);
                }
            }

            /* W7-C: Rigid Object Physics (Slide-Until-Hit & Magnet-Toward-Anchor) incl. color selectors */
            if (pm < 4 && T->n_sols < stop_n && now_ms() < dl) {
                int in_cols[10] = {0};
                for (int i = 0; i < T->n_tr; i++)
                    for (int oi = 0; oi < tr_ol[i].n; oi++)
                        if (tr_ol[i].o[oi].color < 10) in_cols[tr_ol[i].o[oi].color] = 1;
                int sels[32], nsels = 0;
                static const int key_lits[11] = {-1, 0, 32, 33, 2, 22, 35, 3, 40, 17, 46};
                for (int k = 0; k < 11; k++) sels[nsels++] = key_lits[k];
                for (int c = 0; c < 10; c++) if (in_cols[c]) { sels[nsels++] = 64 + c; sels[nsels++] = 74 + c; }
                for (int li = 0; li < nsels && T->n_sols < stop_n; li++) {
                    if (now_ms() >= dl) break;
                    int lit = sels[li];
                    for (int dir = 0; dir < 4 && T->n_sols < stop_n; dir++) {
                        for (int tm = 0; tm <= 1 && T->n_sols < stop_n; tm++) {
                            GridSet gs; gs.valid = 1;
                            int changed = 0;
                            for (int i = 0; i < T->n_tr; i++) {
                                w7_rigid_slide_grid(&src->tr[i], &tr_ol[i], tr_m[i], lit, -1, dir, tm, &gs.tr[i]);
                                if (!g_eq(&gs.tr[i], &src->tr[i])) changed = 1;
                            }
                            if (!changed) continue;
                            for (int i = 0; i < T->n_te; i++)
                                w7_rigid_slide_grid(&src->te[i], &te_ol[i], te_m[i], lit, -1, dir, tm, &gs.te[i]);
                            char nm[NAME_STRIDE];
                            snprintf(nm, NAME_STRIDE, "%sw7_slide(p%d,l%d,d%d,t%d)", pfx, pm, lit, dir, tm);
                            check_and_record(T, &gs, base_cost + 9 + (lit >= 0 ? 3 : 0), nm, 0, 0);
                            if (T->n_sols < stop_n && score_gridset(T, &gs) <= 220)
                                try_residual_pair_lut(T, &gs, src, base_cost + 12, nm);
                            if (best_part && T->n_sols < stop_n) {
                                int sc = score_gridset(T, &gs), strict_ok = 1;
                                for (int i = 0; i < T->n_tr; i++) {
                                    int df = 0, nn2 = gs.tr[i].h * gs.tr[i].w;
                                    for (int k = 0; k < nn2; k++) if (gs.tr[i].c[k] != T->tr_out[i].c[k]) df++;
                                    if (df * 10 > base_diff[i] * 7) { strict_ok = 0; break; }
                                }
                                if (strict_ok && sc < *best_part_sc) {
                                    *best_part = gs; *best_part_sc = sc;
                                    snprintf(best_part_nm, 48, "w7_slide(p%d,l%d,d%d)|", pm, lit, dir);
                                }
                            }
                        }
                    }
                    if (lit >= 0) {
                        for (int sc_only = 0; sc_only <= 1 && T->n_sols < stop_n; sc_only++) {
                            for (int tm = 0; tm <= 2 && T->n_sols < stop_n; tm++) {
                                GridSet gs; gs.valid = 1;
                                int changed = 0;
                                for (int i = 0; i < T->n_tr; i++) {
                                    w7_magnet_slide_grid(&src->tr[i], &tr_ol[i], tr_m[i], lit, -1, sc_only, tm, &gs.tr[i]);
                                    if (!g_eq(&gs.tr[i], &src->tr[i])) changed = 1;
                                }
                                if (!changed) continue;
                                for (int i = 0; i < T->n_te; i++)
                                    w7_magnet_slide_grid(&src->te[i], &te_ol[i], te_m[i], lit, -1, sc_only, tm, &gs.te[i]);
                                char nm[NAME_STRIDE];
                                snprintf(nm, NAME_STRIDE, "%sw7_mag(p%d,l%d,s%d,t%d)", pfx, pm, lit, sc_only, tm);
                                check_and_record(T, &gs, base_cost + 11, nm, 0, 0);
                            }
                        }
                    }
                }
            }

            /* W7-D: Per-Object Local Reference-Frame Transform (Monty-style, incl. color selectors!) */
            if (pm < 4 && T->n_sols < stop_n && now_ms() < dl) {
                int in_cols2[10] = {0};
                for (int i = 0; i < T->n_tr; i++)
                    for (int oi = 0; oi < tr_ol[i].n; oi++)
                        if (tr_ol[i].o[oi].color < 10) in_cols2[tr_ol[i].o[oi].color] = 1;
                int lsels[24], nls = 0;
                static const int loc_lits[11] = {-1, 0, 1, 2, 3, 4, 6, 8, 11, 22, 32};
                for (int k = 0; k < 11; k++) lsels[nls++] = loc_lits[k];
                for (int c = 0; c < 10 && nls < 24; c++) if (in_cols2[c]) lsels[nls++] = 64 + c;
                for (int li = 0; li < nls && T->n_sols < stop_n; li++) {
                    if (now_ms() >= dl) break;
                    int lit = lsels[li];
                    for (int act = 0; act < 14 && T->n_sols < stop_n; act++) {
                        int need_col = (act == 7 || act == 8 || act == 9);
                        for (int col = 0; col < (need_col ? 10 : 1) && T->n_sols < stop_n; col++) {
                            if (need_col && !out_cols[col]) continue;
                            GridSet gs; gs.valid = 1;
                            int changed = 0;
                            for (int i = 0; i < T->n_tr; i++) {
                                w7_local_obj_transform_grid(&src->tr[i], &tr_ol[i], tr_m[i], lit, -1, act, (uint8_t)col, &gs.tr[i]);
                                if (!g_eq(&gs.tr[i], &src->tr[i])) changed = 1;
                            }
                            if (!changed) continue;
                            for (int i = 0; i < T->n_te; i++)
                                w7_local_obj_transform_grid(&src->te[i], &te_ol[i], te_m[i], lit, -1, act, (uint8_t)col, &gs.te[i]);
                            char nm[NAME_STRIDE];
                            snprintf(nm, NAME_STRIDE, "%sw7_loc(p%d,l%d,a%d,c%d)", pfx, pm, lit, act, col);
                            check_and_record(T, &gs, base_cost + 9 + (lit >= 0 ? 3 : 0), nm, 0, 0);
                        }
                    }
                }
            }

            /* W7-F: Attached Indicator-Dot Ray Emitter & Pairwise Axis Connector */
            if (pm < 2 && T->n_sols < stop_n && now_ms() < dl) {
                for (int rev = 0; rev <= 1 && T->n_sols < stop_n; rev++) {
                    for (int cm = 0; cm <= 1 && T->n_sols < stop_n; cm++) {
                        GridSet gs; gs.valid = 1;
                        int changed = 0;
                        for (int i = 0; i < T->n_tr; i++) {
                            w7_indicator_ray_grid(&src->tr[i], &tr_ol[i], rev, cm, &gs.tr[i]);
                            if (!g_eq(&gs.tr[i], &src->tr[i])) changed = 1;
                        }
                        if (!changed) continue;
                        for (int i = 0; i < T->n_te; i++)
                            w7_indicator_ray_grid(&src->te[i], &te_ol[i], rev, cm, &gs.te[i]);
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "%sw7_iray(p%d,r%d,c%d)", pfx, pm, rev, cm);
                        check_and_record(T, &gs, base_cost + 10, nm, 0, 0);
                    }
                }
                for (int mode = 0; mode < 4 && T->n_sols < stop_n; mode++) {
                    for (int fs = 0; fs <= 1 && T->n_sols < stop_n; fs++) {
                        for (int fc = 0; fc <= 10 && T->n_sols < stop_n; fc++) {
                            if (fc < 10 && !out_cols[fc]) continue;
                            GridSet gs; gs.valid = 1;
                            int changed = 0;
                            for (int i = 0; i < T->n_tr; i++) {
                                w7_connect_objects_grid(&src->tr[i], &tr_ol[i], mode, fs, (uint8_t)fc, &gs.tr[i]);
                                if (!g_eq(&gs.tr[i], &src->tr[i])) changed = 1;
                            }
                            if (!changed) continue;
                            for (int i = 0; i < T->n_te; i++)
                                w7_connect_objects_grid(&src->te[i], &te_ol[i], mode, fs, (uint8_t)fc, &gs.te[i]);
                            char nm[NAME_STRIDE];
                            snprintf(nm, NAME_STRIDE, "%sw7_conn(p%d,m%d,f%d,c%d)", pfx, pm, mode, fs, fc);
                            check_and_record(T, &gs, base_cost + 10, nm, 0, 0);
                        }
                    }
                }
            }

            /* W7-E: Template Object Stamp onto 1-px Markers (center-aligned, keep/erase template) */
            if (pm >= 2 && pm <= 3 && T->n_sols < stop_n && now_ms() < dl) {
                for (int recol_m = 0; recol_m <= 1 && T->n_sols < stop_n; recol_m++) {
                    for (int del_tpl = 0; del_tpl <= 1 && T->n_sols < stop_n; del_tpl++) {
                        GridSet gs; gs.valid = 1;
                        int valid_all = 1;
                        for (int i = 0; i < T->n_tr && valid_all; i++) {
                            const ObjList *ol = &tr_ol[i];
                            const Grid *gi = &src->tr[i];
                            int tpl = -1, n_big = 0, n_mk = 0;
                            for (int oi = 0; oi < ol->n; oi++) {
                                if (ol->o[oi].area > 1) { tpl = oi; n_big++; }
                                else n_mk++;
                            }
                            if (n_big != 1 || n_mk < 1) { valid_all = 0; break; }
                            gs.tr[i] = *gi;
                            const Obj *tb = &ol->o[tpl];
                            int cr = (tb->r0 + tb->r1) / 2, cc = (tb->c0 + tb->c1) / 2;
                            if (del_tpl)
                                for (int t = 0; t < tb->cell_len; t++)
                                    gs.tr[i].c[ol->cells[tb->cell_off + t]] = ol->bg;
                            for (int oi = 0; oi < ol->n; oi++) {
                                if (oi == tpl || ol->o[oi].area != 1) continue;
                                int mr = ol->o[oi].r0, mc = ol->o[oi].c0;
                                uint8_t mcol = ol->o[oi].color;
                                for (int t = 0; t < tb->cell_len; t++) {
                                    int idx = ol->cells[tb->cell_off + t];
                                    int nr = mr + (idx / gi->w - cr), nc = mc + (idx % gi->w - cc);
                                    if (nr >= 0 && nr < gi->h && nc >= 0 && nc < gi->w)
                                        gs.tr[i].c[nr * gi->w + nc] = recol_m ? mcol : gi->c[idx];
                                }
                            }
                        }
                        if (!valid_all) continue;
                        for (int i = 0; i < T->n_te && valid_all; i++) {
                            const ObjList *ol = &te_ol[i];
                            const Grid *gi = &src->te[i];
                            int tpl = -1, n_big = 0;
                            for (int oi = 0; oi < ol->n; oi++) if (ol->o[oi].area > 1) { tpl = oi; n_big++; }
                            if (n_big != 1) { valid_all = 0; break; }
                            gs.te[i] = *gi;
                            const Obj *tb = &ol->o[tpl];
                            int cr = (tb->r0 + tb->r1) / 2, cc = (tb->c0 + tb->c1) / 2;
                            if (del_tpl)
                                for (int t = 0; t < tb->cell_len; t++)
                                    gs.te[i].c[ol->cells[tb->cell_off + t]] = ol->bg;
                            for (int oi = 0; oi < ol->n; oi++) {
                                if (oi == tpl || ol->o[oi].area != 1) continue;
                                int mr = ol->o[oi].r0, mc = ol->o[oi].c0;
                                uint8_t mcol = ol->o[oi].color;
                                for (int t = 0; t < tb->cell_len; t++) {
                                    int idx = ol->cells[tb->cell_off + t];
                                    int nr = mr + (idx / gi->w - cr), nc = mc + (idx % gi->w - cc);
                                    if (nr >= 0 && nr < gi->h && nc >= 0 && nc < gi->w)
                                        gs.te[i].c[nr * gi->w + nc] = recol_m ? mcol : gi->c[idx];
                                }
                            }
                        }
                        if (!valid_all) continue;
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "%sw7_stamp(p%d,r%d,d%d)", pfx, pm, recol_m, del_tpl);
                        check_and_record(T, &gs, base_cost + 10, nm, 0, 0);
                    }
                }
                /* W7-E2: Anchor-Dot Aligned Template Stamp (unique shared pixel color between template & 1-px markers) */
                for (int del_tpl = 0; del_tpl <= 1 && T->n_sols < stop_n; del_tpl++) {
                    for (int d4 = 0; d4 < 8 && T->n_sols < stop_n; d4++) {
                        GridSet gs; gs.valid = 1;
                        int ok_all = 1;
                        for (int pass = 0; pass < 2 && ok_all; pass++) {
                            int ngrids = pass ? T->n_te : T->n_tr;
                            for (int i = 0; i < ngrids && ok_all; i++) {
                                const ObjList *ol = pass ? &te_ol[i] : &tr_ol[i];
                                const Grid *gi = pass ? &src->te[i] : &src->tr[i];
                                Grid *go = pass ? &gs.te[i] : &gs.tr[i];
                                int tpl = -1, n_big = 0, n_mk = 0;
                                uint8_t mk_col = 255;
                                for (int oi = 0; oi < ol->n; oi++) {
                                    if (ol->o[oi].area > 1) { tpl = oi; n_big++; }
                                    else {
                                        n_mk++;
                                        if (mk_col == 255) mk_col = ol->o[oi].color;
                                        else if (mk_col != ol->o[oi].color) mk_col = 254;
                                    }
                                }
                                if (n_big != 1 || n_mk < 1 || mk_col >= 10) { ok_all = 0; break; }
                                const Obj *tb = &ol->o[tpl];
                                /* Extract template into bbox & apply d4 */
                                Grid sub, tf;
                                g_fill(&sub, tb->bh, tb->bw, ol->bg);
                                for (int t = 0; t < tb->cell_len; t++) {
                                    int idx = ol->cells[tb->cell_off + t];
                                    sub.c[(idx / gi->w - tb->r0) * tb->bw + (idx % gi->w - tb->c0)] = gi->c[idx];
                                }
                                g_d4(&sub, &tf, d4);
                                int ar = -1, ac = -1, n_anc = 0;
                                for (int r = 0; r < tf.h; r++)
                                    for (int c = 0; c < tf.w; c++)
                                        if (tf.c[r * tf.w + c] == mk_col) { ar = r; ac = c; n_anc++; }
                                if (n_anc != 1) { ok_all = 0; break; }
                                *go = *gi;
                                if (del_tpl)
                                    for (int t = 0; t < tb->cell_len; t++)
                                        go->c[ol->cells[tb->cell_off + t]] = ol->bg;
                                for (int oi = 0; oi < ol->n; oi++) {
                                    if (oi == tpl || ol->o[oi].area != 1) continue;
                                    int mr = ol->o[oi].r0, mc = ol->o[oi].c0;
                                    for (int r = 0; r < tf.h; r++)
                                        for (int c = 0; c < tf.w; c++) {
                                            uint8_t v = tf.c[r * tf.w + c];
                                            if (v == ol->bg) continue;
                                            int nr = mr + (r - ar), nc = mc + (c - ac);
                                            if (nr >= 0 && nr < gi->h && nc >= 0 && nc < gi->w)
                                                go->c[nr * gi->w + nc] = v;
                                        }
                                }
                            }
                        }
                        if (!ok_all) continue;
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "%sw7_astamp(p%d,d%d,e%d)", pfx, pm, d4, del_tpl);
                        check_and_record(T, &gs, base_cost + 9 + (d4 ? 2 : 0), nm, 0, 0);
                    }
                }
            }
        } else if (pm < 4 && T->n_tr >= 2) {
            /* W7-G: Diff-Dim Exact Bongard Unique-Object Crop (isolated mask or bbox slice) */
            for (int iso = 0; iso <= 1 && T->n_sols < stop_n; iso++) {
                uint32_t pos[MAX_PAIRS * MAX_OBJS], neg[MAX_PAIRS * MAX_OBJS];
                int np = 0, nn = 0, ok_all = 1;
                for (int i = 0; i < T->n_tr && ok_all; i++) {
                    const ObjList *ol = &tr_ol[i];
                    const Grid *gi = &src->tr[i], *go = &T->tr_out[i];
                    int match_oi = -1, n_match = 0;
                    for (int oi = 0; oi < ol->n; oi++) {
                        const Obj *ob = &ol->o[oi];
                        if (ob->bh != go->h || ob->bw != go->w) continue;
                        Grid sub;
                        if (iso) {
                            g_fill(&sub, ob->bh, ob->bw, ol->bg);
                            for (int t = 0; t < ob->cell_len; t++) {
                                int idx = ol->cells[ob->cell_off + t];
                                sub.c[(idx / gi->w - ob->r0) * ob->bw + (idx % gi->w - ob->c0)] = gi->c[idx];
                            }
                        } else {
                            op_crop_bbox(gi, &sub, ob->r0, ob->c0, ob->r1, ob->c1);
                        }
                        if (g_eq(&sub, go)) { match_oi = oi; n_match++; }
                    }
                    if (n_match != 1) { ok_all = 0; break; }
                    for (int oi = 0; oi < ol->n; oi++) {
                        if (oi == match_oi) pos[np++] = tr_m[i][oi];
                        else if (nn < MAX_PAIRS * MAX_OBJS) neg[nn++] = tr_m[i][oi];
                    }
                }
                if (!ok_all || np != T->n_tr || nn < 1) continue;
                int l1 = -1, l2 = -1;
                int ar = w7_find_bongard_sep(pos, np, neg, nn, (T->n_tr >= 3), &l1, &l2);
                if (ar <= 0) continue;
                GridSet gs; gs.valid = 1;
                int te_ok = 1;
                for (int i = 0; i < T->n_tr; i++) gs.tr[i] = T->tr_out[i];
                for (int i = 0; i < T->n_te && te_ok; i++) {
                    const ObjList *ol = &te_ol[i];
                    const Grid *gi = &src->te[i];
                    int pick = -1, cnt = 0;
                    for (int oi = 0; oi < ol->n; oi++) {
                        if (w7_eval_lit(te_m[i][oi], l1) && w7_eval_lit(te_m[i][oi], l2)) { pick = oi; cnt++; }
                    }
                    if (cnt != 1) { te_ok = 0; break; }
                    const Obj *ob = &ol->o[pick];
                    if (iso) {
                        g_fill(&gs.te[i], ob->bh, ob->bw, ol->bg);
                        for (int t = 0; t < ob->cell_len; t++) {
                            int idx = ol->cells[ob->cell_off + t];
                            gs.te[i].c[(idx / gi->w - ob->r0) * ob->bw + (idx % gi->w - ob->c0)] = gi->c[idx];
                        }
                    } else {
                        op_crop_bbox(gi, &gs.te[i], ob->r0, ob->c0, ob->r1, ob->c1);
                    }
                }
                if (te_ok) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "%sw7_bcrop(p%d,i%d,l%d,%d)", pfx, pm, iso, l1, l2);
                    check_and_record(T, &gs, base_cost + 7 + ar * 6, nm, 0, 0);
                }
            }
            /* W7-K2: Diff-Dim Masked-Hole Repair Crop (repair hole color mc via symmetry/2D-period, then crop hole bbox!) */
            if (pm == 0 && T->n_sols < stop_n && now_ms() < dl) {
                for (uint8_t mc = 0; mc < 10 && T->n_sols < stop_n; mc++) {
                    for (int rm = 0; rm < 6 && T->n_sols < stop_n; rm++) {
                        GridSet gs; gs.valid = 1; int ok = 1;
                        for (int pass = 0; pass < 2 && ok; pass++) {
                            int ng = pass ? T->n_te : T->n_tr;
                            for (int i = 0; i < ng && ok; i++) {
                                const Grid *gi = pass ? &src->te[i] : &src->tr[i];
                                Grid *go = pass ? &gs.te[i] : &gs.tr[i];
                                int r0 = 999, c0 = 999, r1 = -1, c1 = -1, cnt = 0;
                                for (int r = 0; r < gi->h; r++)
                                    for (int c = 0; c < gi->w; c++)
                                        if (gi->c[r * gi->w + c] == mc) {
                                            if (r < r0) r0 = r;
                                            if (r > r1) r1 = r;
                                            if (c < c0) c0 = c;
                                            if (c > c1) c1 = c;
                                            cnt++;
                                        }
                                if (cnt == 0 || cnt != (r1 - r0 + 1) * (c1 - c0 + 1)) { ok = 0; break; }
                                if (!pass && (r1 - r0 + 1 != T->tr_out[i].h || c1 - c0 + 1 != T->tr_out[i].w)) { ok = 0; break; }
                                Grid rep;
                                if (!w7_repair_mask_grid(gi, mc, rm, &rep)) { ok = 0; break; }
                                op_crop_bbox(&rep, go, r0, c0, r1, c1);
                            }
                        }
                        if (!ok) continue;
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "%sw7_repcrop(mc%d,m%d)", pfx, mc, rm);
                        check_and_record(T, &gs, base_cost + 7, nm, 0, 0);
                    }
                }
            }
            /* W7-G2: Divider-Line Subpanel Partition -> Odd-One-Out / Majority / Minority / NonBg-OR */
            if (pm == 0 && T->n_sols < stop_n && now_ms() < dl) {
                for (int rmode = 0; rmode < 4 && T->n_sols < stop_n; rmode++) {
                    GridSet gs; gs.valid = 1;
                    int ok_all = 1;
                    for (int pass = 0; pass < 2 && ok_all; pass++) {
                        int ngrids = pass ? T->n_te : T->n_tr;
                        for (int i = 0; i < ngrids && ok_all; i++) {
                            const Grid *gi = pass ? &src->te[i] : &src->tr[i];
                            Grid *go = pass ? &gs.te[i] : &gs.tr[i];
                            int h = gi->h, w = gi->w;
                            /* Find a uniform separator line color splitting rows and/or cols into equal panels */
                            int found_sep = 0;
                            for (uint8_t sc = 0; sc < 10 && !found_sep; sc++) {
                                int rs[32], re[32], nr = 0, cs[32], ce[32], nc = 0;
                                int in_seg = 0;
                                for (int r = 0; r < h; r++) {
                                    int full = 1;
                                    for (int c = 0; c < w; c++) if (gi->c[r * w + c] != sc) { full = 0; break; }
                                    if (!full && !in_seg) { rs[nr] = r; in_seg = 1; }
                                    else if (full && in_seg) { re[nr++] = r - 1; in_seg = 0; }
                                }
                                if (in_seg) re[nr++] = h - 1;
                                in_seg = 0;
                                for (int c = 0; c < w; c++) {
                                    int full = 1;
                                    for (int r = 0; r < h; r++) if (gi->c[r * w + c] != sc) { full = 0; break; }
                                    if (!full && !in_seg) { cs[nc] = c; in_seg = 1; }
                                    else if (full && in_seg) { ce[nc++] = c - 1; in_seg = 0; }
                                }
                                if (in_seg) ce[nc++] = w - 1;
                                int np = nr * nc;
                                if (np < 2 || np > 36) continue;
                                int ph = re[0] - rs[0] + 1, pw = ce[0] - cs[0] + 1;
                                if (ph < 1 || pw < 1) continue;
                                int eq = 1;
                                for (int r = 1; r < nr; r++) if (re[r] - rs[r] + 1 != ph) eq = 0;
                                for (int c = 1; c < nc; c++) if (ce[c] - cs[c] + 1 != pw) eq = 0;
                                if (!eq) continue;
                                if (!pass && (ph != T->tr_out[i].h || pw != T->tr_out[i].w)) continue;
                                Grid pans[36];
                                for (int r = 0; r < nr; r++)
                                    for (int c = 0; c < nc; c++)
                                        op_crop_bbox(gi, &pans[r * nc + c], rs[r], cs[c], re[r], ce[c]);
                                if (rmode == 0) {
                                    /* Unique odd-one-out panel */
                                    int odd = -1, n_odd = 0;
                                    if (np < 3) continue;
                                    for (int a = 0; a < np; a++) {
                                        int matches = 0;
                                        for (int b = 0; b < np; b++) if (a != b && g_eq(&pans[a], &pans[b])) matches++;
                                        if (matches == 0) { odd = a; n_odd++; }
                                    }
                                    if (n_odd == 1) { *go = pans[odd]; found_sep = 1; }
                                } else if (rmode == 1 || rmode == 2) {
                                    /* Cell-wise majority (1) or unique minority (2) */
                                    if (np < 3) continue;
                                    go->h = ph; go->w = pw;
                                    int valid_c = 1;
                                    for (int k = 0; k < ph * pw && valid_c; k++) {
                                        int cnt[10] = {0};
                                        for (int a = 0; a < np; a++) cnt[pans[a].c[k]]++;
                                        int pick = -1;
                                        if (rmode == 1) {
                                            int best = -1, ties = 0;
                                            for (int cc = 0; cc < 10; cc++) {
                                                if (cnt[cc] > best) { best = cnt[cc]; pick = cc; ties = 1; }
                                                else if (cnt[cc] == best) ties++;
                                            }
                                            if (ties != 1) valid_c = 0;
                                        } else {
                                            int best = 999, ties = 0;
                                            for (int cc = 0; cc < 10; cc++) {
                                                if (cnt[cc] > 0 && cnt[cc] < best) { best = cnt[cc]; pick = cc; ties = 1; }
                                                else if (cnt[cc] == best) ties++;
                                            }
                                            if (ties != 1) valid_c = 0;
                                        }
                                        if (valid_c) go->c[k] = (uint8_t)pick;
                                    }
                                    if (valid_c) found_sep = 1;
                                } else {
                                    /* Unique panel with largest fg pixel count */
                                    uint8_t pbg = g_bg(gi, 0);
                                    if (pbg == sc) pbg = 0;
                                    int best = -1, pick = -1, ties = 0;
                                    for (int a = 0; a < np; a++) {
                                        int fg = 0;
                                        for (int k = 0; k < ph * pw; k++) if (pans[a].c[k] != pbg) fg++;
                                        if (fg > best) { best = fg; pick = a; ties = 1; }
                                        else if (fg == best) ties++;
                                    }
                                    if (ties == 1) { *go = pans[pick]; found_sep = 1; }
                                }
                            }
                            if (!found_sep) ok_all = 0;
                        }
                    }
                    if (ok_all) {
                        char nm[NAME_STRIDE];
                        snprintf(nm, NAME_STRIDE, "%sw7_subpan(m%d)", pfx, rmode);
                        check_and_record(T, &gs, base_cost + 9, nm, 0, 0);
                    }
                }
            }
        }
    }
    free(tr_ol); free(te_ol); free(tr_m); free(te_m);
}

#ifdef __GNUC__
__attribute__((noinline))
#endif
static void try_wave7_bongard_object_physics(Task *T, const GridSet *base, double dl) {
    if ((T->n_sols >= 2 && T->sol_cost[0] <= 12) || now_ms() >= dl) return;
    GridSet *best_part = (GridSet *)calloc(1, sizeof(GridSet));
    int best_sc = score_gridset(T, base);
    char best_nm[48] = {0};
    w7_run_pass(T, base, 0, "", dl, best_part, &best_sc, best_nm);
    /* W7-H: 2-stage sequential object composition (for multi-rule ARC-2 tasks) */
    if (T->n_sols == 0 && best_part && best_nm[0] && now_ms() < dl) {
        w7_run_pass(T, best_part, 10, best_nm, dl, NULL, NULL, NULL);
        if (T->n_sols == 0 && T->all_same_dim && best_sc <= 220) {
            try_residual_pair_lut(T, best_part, base, 14, best_nm);
        }
    }
    free(best_part);
}

/* ============================================================================
 * Phase BI-1 (Wave 8): Pure C99 Object-Multigraph Exact Solvers + 6-Island
 * Co-Evolutionary Loop (3..8 sequential edits, 2nd-order Markov program prior,
 * online hindsight trace updates, ring migration, strict MDL lambda >= 1.25).
 * Zero neural weights, zero -lm, zero eval peeking, std=c99.
 * ============================================================================ */

#define W8_MARKOV_BUCKETS 1024
#define W8_MARKOV_MASK    (W8_MARKOV_BUCKETS - 1)
#define W8_ISLANDS        6
#define W8_POP            12
#define W8_MAX_GENE       8
#define W8_MAX_ATOMS      80

static uint32_t g_w8_markov2[W8_MARKOV_BUCKETS];
static int g_w8_markov2_init = 0;

static inline uint32_t w8_m2_bucket(int p2, int p1, int cur) {
    uint32_t h = (uint32_t)(p2 + 3) * 2654435761u;
    h ^= (uint32_t)(p1 + 7) * 2246822519u;
    h ^= (uint32_t)(cur + 11) * 3266489917u;
    return (h ^ (h >> 16)) & W8_MARKOV_MASK;
}

static void w8_ensure_markov2(void) {
    if (!g_w8_markov2_init) {
        for (int i = 0; i < W8_MARKOV_BUCKETS; i++) g_w8_markov2[i] = 4u;
        g_w8_markov2_init = 1;
    }
}

void arc_fs_reset_markov2_prior(void) {
    for (int i = 0; i < W8_MARKOV_BUCKETS; i++) g_w8_markov2[i] = 4u;
    g_w8_markov2_init = 1;
}

static void w8_boost_trace(const uint8_t *gene, int glen, uint32_t delta, uint32_t *local_m2) {
    for (int i = 0; i < glen; i++) {
        int p2 = (i >= 2) ? (int)gene[i - 2] : -2;
        int p1 = (i >= 1) ? (int)gene[i - 1] : -1;
        uint32_t b = w8_m2_bucket(p2, p1, (int)gene[i]);
        if (local_m2) {
            uint32_t nv = local_m2[b] + delta;
            local_m2[b] = nv > 2048u ? 2048u : nv;
        } else {
            uint32_t nv = g_w8_markov2[b] + delta;
            g_w8_markov2[b] = nv > 2048u ? 2048u : nv;
        }
    }
}

/* W8-A: Contact/proximity color infection (4-adj or 8-adj, optional fixpoint, optional delete src) */
static int w8_contact_infect_grid(const Grid *in, uint8_t bg, int conn8, int fixpt, int del_dot, uint8_t src_col, Grid *out) {
    static const int dr8[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
    static const int dc8[8] = {0, 0, -1, 1, -1, 1, -1, 1};
    int nd = conn8 ? 8 : 4;
    int h = in->h, w = in->w;
    *out = *in;
    ObjList ol;
    extract_objects(in, bg, conn8 ? 1 : 0, &ol);
    if (ol.n < 2) return 0;
    uint8_t ocol[MAX_OBJS];
    uint8_t is_src[MAX_OBJS];
    int n_src = 0;
    for (int i = 0; i < ol.n; i++) {
        ocol[i] = ol.o[i].color;
        if (src_col < 10) is_src[i] = (ol.o[i].color == src_col) ? 1 : 0;
        else is_src[i] = (ol.o[i].area == 1 && ol.o[i].n_adj8 > 0) ? 1 : 0;
        if (is_src[i]) n_src++;
    }
    if (n_src == 0) return 0;
    int iters = fixpt ? ol.n : 1;
    int any_chg = 0;
    for (int it = 0; it < iters; it++) {
        uint8_t next_c[MAX_OBJS];
        uint8_t next_s[MAX_OBJS];
        memcpy(next_c, ocol, (size_t)ol.n);
        memcpy(next_s, is_src, (size_t)ol.n);
        int chg = 0;
        for (int i = 0; i < ol.n; i++) {
            if (is_src[i]) continue;
            const Obj *ob = &ol.o[i];
            int hit_c = -1, conflict = 0;
            for (int t = 0; t < ob->cell_len && !conflict; t++) {
                int idx = ol.cells[ob->cell_off + t];
                int r = idx / w, c = idx % w;
                for (int d = 0; d < nd; d++) {
                    int nr = r + dr8[d], nc = c + dc8[d];
                    if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                    int ow = ol.owner[nr * w + nc];
                    if (ow >= 0 && ow != i && is_src[ow]) {
                        int sc = (int)ocol[ow];
                        if (hit_c == -1) hit_c = sc;
                        else if (hit_c != sc) { conflict = 1; break; }
                    }
                }
            }
            if (hit_c >= 0 && !conflict && (uint8_t)hit_c != ocol[i]) {
                next_c[i] = (uint8_t)hit_c;
                if (fixpt) next_s[i] = 1;
                chg = 1; any_chg = 1;
            }
        }
        memcpy(ocol, next_c, (size_t)ol.n);
        memcpy(is_src, next_s, (size_t)ol.n);
        if (!chg) break;
    }
    if (!any_chg) return 0;
    for (int i = 0; i < ol.n; i++) {
        const Obj *ob = &ol.o[i];
        int erase = (del_dot && ob->area == 1 && ((src_col < 10 && ob->color == src_col) || (src_col >= 10 && ob->n_adj8 > 0)));
        uint8_t pc = erase ? bg : ocol[i];
        for (int t = 0; t < ob->cell_len; t++) out->c[ol.cells[ob->cell_off + t]] = pc;
    }
    return 1;
}

/* W8-B: Congruent-shape (exact or D4) reference-to-target recolor */
static int w8_shape_ref_recolor_grid(const Grid *in, uint8_t bg, int pmode, int use_d4, uint8_t neut_col, int del_ref, Grid *out) {
    ObjList ol;
    extract_objects(in, bg, pmode, &ol);
    if (ol.n < 2) return 0;
    *out = *in;
    int chg = 0;
    uint8_t used_ref[MAX_OBJS] = {0};
    for (int i = 0; i < ol.n; i++) {
        if (ol.o[i].color != neut_col) continue;
        uint64_t hi = use_d4 ? ol.o[i].h_d4 : ol.o[i].h_exact;
        int rc = -1, conflict = 0, rid = -1;
        for (int j = 0; j < ol.n; j++) {
            if (i == j || ol.o[j].color == neut_col) continue;
            if (ol.o[j].area != ol.o[i].area) continue;
            uint64_t hj = use_d4 ? ol.o[j].h_d4 : ol.o[j].h_exact;
            if (hi == hj) {
                if (rc == -1) { rc = ol.o[j].color; rid = j; }
                else if (rc != ol.o[j].color) { conflict = 1; break; }
            }
        }
        if (rc >= 0 && !conflict) {
            for (int t = 0; t < ol.o[i].cell_len; t++) out->c[ol.cells[ol.o[i].cell_off + t]] = (uint8_t)rc;
            if (rid >= 0) used_ref[rid] = 1;
            chg = 1;
        }
    }
    if (chg && del_ref) {
        for (int j = 0; j < ol.n; j++) {
            if (!used_ref[j]) continue;
            for (int t = 0; t < ol.o[j].cell_len; t++) out->c[ol.cells[ol.o[j].cell_off + t]] = bg;
        }
    }
    return chg;
}

/* W8-C: Container <-> interior color inheritance (mode 0: interior gets frame col, 1: frame gets interior col, 2: fill frame cavity with frame col) */
static int w8_container_inherit_grid(const Grid *in, uint8_t bg, int mode, Grid *out) {
    ObjList ol;
    extract_objects(in, bg, 0, &ol);
    if (ol.n < 1) return 0;
    *out = *in;
    int chg = 0;
    if (mode == 2) {
        int w = in->w;
        for (int i = 0; i < ol.n; i++) {
            const Obj *ob = &ol.o[i];
            if (ob->n_holes <= 0) continue;
            for (int r = ob->r0; r <= ob->r1; r++) {
                for (int c = ob->c0; c <= ob->c1; c++) {
                    if (ol.mask_cav[r * w + c] && in->c[r * w + c] == bg) {
                        out->c[r * w + c] = ob->color;
                        chg = 1;
                    }
                }
            }
        }
        return chg;
    }
    for (int i = 0; i < ol.n; i++) {
        int par = ol.o[i].contained_by;
        if (par < 0 || par >= ol.n) continue;
        if (mode == 0 && ol.o[i].color != ol.o[par].color) {
            for (int t = 0; t < ol.o[i].cell_len; t++) out->c[ol.cells[ol.o[i].cell_off + t]] = ol.o[par].color;
            chg = 1;
        } else if (mode == 1 && ol.o[par].color != ol.o[i].color) {
            /* Only if unique interior color */
            int ok = 1;
            for (int j = 0; j < ol.n; j++) {
                if (ol.o[j].contained_by == par && ol.o[j].color != ol.o[i].color) { ok = 0; break; }
            }
            if (ok) {
                for (int t = 0; t < ol.o[par].cell_len; t++) out->c[ol.cells[ol.o[par].cell_off + t]] = ol.o[i].color;
                chg = 1;
            }
        }
    }
    return chg;
}

/* W8-D: Orthogonal BFS shortest-path connector around obstacles between unique same-color endpoint pairs */
static int w8_bfs_connect_grid(const Grid *in, uint8_t bg, uint8_t target_col, uint8_t paint_col, Grid *out) {
    static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
    int h = in->h, w = in->w, n = h * w;
    *out = *in;
    int chg = 0;
    int c_start = (target_col < 10) ? target_col : 0;
    int c_end = (target_col < 10) ? target_col : 9;
    int16_t q[MAX_CELLS], par[MAX_CELLS];
    for (int col = c_start; col <= c_end; col++) {
        if ((uint8_t)col == bg) continue;
        int pts[4], np = 0;
        for (int k = 0; k < n && np < 3; k++) if (in->c[k] == (uint8_t)col) pts[np++] = k;
        if (np != 2) continue;
        int s = pts[0], t = pts[1];
        for (int k = 0; k < n; k++) par[k] = -2;
        int qh = 0, qt = 0;
        par[s] = -1; q[qt++] = (int16_t)s;
        int found = 0;
        while (qh < qt) {
            int cur = q[qh++];
            if (cur == t) { found = 1; break; }
            int r = cur / w, c = cur % w;
            for (int d = 0; d < 4; d++) {
                int nr = r + dr4[d], nc = c + dc4[d];
                if (nr < 0 || nr >= h || nc < 0 || nc >= w) continue;
                int ni = nr * w + nc;
                if (par[ni] != -2) continue;
                if (ni == t || in->c[ni] == bg) {
                    par[ni] = (int16_t)cur;
                    q[qt++] = (int16_t)ni;
                }
            }
        }
        if (found) {
            uint8_t pc = (paint_col < 10) ? paint_col : (uint8_t)col;
            int cur = par[t];
            while (cur >= 0 && cur != s) {
                out->c[cur] = pc;
                chg = 1;
                cur = par[cur];
            }
        }
    }
    return chg;
}

/* W8-E: Reflect foreground across full H or V single-color divider bar (copy or move) */
static int w8_reflect_bar_grid(const Grid *in, uint8_t bg, int move_only, uint8_t recolor, Grid *out) {
    int h = in->h, w = in->w;
    *out = *in;
    /* Find unique full-row or full-col uniform non-bg bar */
    int bar_r = -1, n_br = 0, bar_c = -1, n_bc = 0;
    for (int r = 0; r < h; r++) {
        uint8_t v = g_at(in, r, 0);
        if (v == bg) continue;
        int ok = 1;
        for (int c = 1; c < w; c++) if (g_at(in, r, c) != v) { ok = 0; break; }
        if (ok) { bar_r = r; n_br++; }
    }
    for (int c = 0; c < w; c++) {
        uint8_t v = g_at(in, 0, c);
        if (v == bg) continue;
        int ok = 1;
        for (int r = 1; r < h; r++) if (g_at(in, r, c) != v) { ok = 0; break; }
        if (ok) { bar_c = c; n_bc++; }
    }
    int chg = 0;
    if (n_br == 1 && n_bc == 0) {
        if (move_only) {
            for (int r = 0; r < h; r++) if (r != bar_r) for (int c = 0; c < w; c++) g_set(out, r, c, bg);
        }
        for (int r = 0; r < h; r++) {
            if (r == bar_r) continue;
            int mr = 2 * bar_r - r;
            if (mr < 0 || mr >= h) continue;
            for (int c = 0; c < w; c++) {
                uint8_t v = g_at(in, r, c);
                if (v != bg && (move_only || g_at(out, mr, c) == bg)) {
                    g_set(out, mr, c, recolor < 10 ? recolor : v);
                    chg = 1;
                }
            }
        }
        return chg;
    }
    if (n_bc == 1 && n_br == 0) {
        if (move_only) {
            for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) if (c != bar_c) g_set(out, r, c, bg);
        }
        for (int c = 0; c < w; c++) {
            if (c == bar_c) continue;
            int mc = 2 * bar_c - c;
            if (mc < 0 || mc >= w) continue;
            for (int r = 0; r < h; r++) {
                uint8_t v = g_at(in, r, c);
                if (v != bg && (move_only || g_at(out, r, mc) == bg)) {
                    g_set(out, r, mc, recolor < 10 ? recolor : v);
                    chg = 1;
                }
            }
        }
        return chg;
    }
    return 0;
}

/* W8-F: Bouncing orthogonal ray from unique isolated 2-cell pointer or single pixel near edge */
static int w8_framed_interior_crop(const Grid *in, uint8_t bg, int sel_mode, Grid *out) {
    /* sel_mode: 0=largest hollow frame, 1=smallest hollow frame, 2=unique-color frame, 3=frame with most interior fg */
    ObjList ol;
    extract_objects(in, bg, 0, &ol);
    int best = -1, best_val = (sel_mode == 1) ? 999999 : -1, ties = 0;
    int cf[10] = {0};
    for (int i = 0; i < ol.n; i++) if (ol.o[i].is_hollow_frame && ol.o[i].color < 10) cf[ol.o[i].color]++;
    for (int i = 0; i < ol.n; i++) {
        const Obj *ob = &ol.o[i];
        if (!ob->is_hollow_frame || ob->bh < 3 || ob->bw < 3) continue;
        int val = 0;
        if (sel_mode == 0 || sel_mode == 1) val = (ob->bh - 2) * (ob->bw - 2);
        else if (sel_mode == 2) { if (cf[ob->color] != 1) continue; val = 1; }
        else {
            for (int r = ob->r0 + 1; r < ob->r1; r++)
                for (int c = ob->c0 + 1; c < ob->c1; c++)
                    if (g_at(in, r, c) != bg) val++;
        }
        int better = (sel_mode == 1) ? (val < best_val) : (val > best_val);
        if (best < 0 || better) { best = i; best_val = val; ties = 1; }
        else if (val == best_val) ties++;
    }
    if (best < 0 || ties != 1) return 0;
    const Obj *ob = &ol.o[best];
    int oh = ob->bh - 2, ow = ob->bw - 2;
    if (oh <= 0 || ow <= 0 || oh > MAX_DIM || ow > MAX_DIM) return 0;
    out->h = oh; out->w = ow;
    for (int r = 0; r < oh; r++)
        for (int c = 0; c < ow; c++)
            g_set(out, r, c, g_at(in, ob->r0 + 1 + r, ob->c0 + 1 + c));
    return 1;
}

/* W8-G: Regular grid-divider supergrid summary / cell fill */
static int w8_div_supergrid(const Grid *in, int mode, Grid *out) {
    /* mode 0=downscale unique non-bg/non-div color per cell; 1=fill each cell with its unique non-bg color; 2=downscale binary has-fg */
    int h = in->h, w = in->w;
    for (int dc = 0; dc < 10; dc++) {
        int rbars[MAX_DIM], nrb = 0, cbars[MAX_DIM], ncb = 0;
        for (int r = 0; r < h; r++) {
            int ok = 1;
            for (int c = 0; c < w; c++) if (g_at(in, r, c) != (uint8_t)dc) { ok = 0; break; }
            if (ok) rbars[nrb++] = r;
        }
        for (int c = 0; c < w; c++) {
            int ok = 1;
            for (int r = 0; r < h; r++) if (g_at(in, r, c) != (uint8_t)dc) { ok = 0; break; }
            if (ok) cbars[ncb++] = c;
        }
        if (nrb == 0 && ncb == 0) continue;
        int r0s[MAX_DIM], r1s[MAX_DIM], nr = 0;
        int c0s[MAX_DIM], c1s[MAX_DIM], nc = 0;
        int cur = 0;
        for (int i = 0; i < nrb; i++) {
            if (rbars[i] > cur) { r0s[nr] = cur; r1s[nr] = rbars[i] - 1; nr++; }
            cur = rbars[i] + 1;
        }
        if (cur < h) { r0s[nr] = cur; r1s[nr] = h - 1; nr++; }
        cur = 0;
        for (int i = 0; i < ncb; i++) {
            if (cbars[i] > cur) { c0s[nc] = cur; c1s[nc] = cbars[i] - 1; nc++; }
            cur = cbars[i] + 1;
        }
        if (cur < w) { c0s[nc] = cur; c1s[nc] = w - 1; nc++; }
        if (nr * nc < 2 || nr > MAX_DIM || nc > MAX_DIM) continue;
        if (mode == 0 || mode == 2) {
            if (nr == h && nc == w) continue;
            uint8_t bg = g_bg(in, 0);
            if (bg == (uint8_t)dc) bg = 0;
            out->h = nr; out->w = nc;
            int valid = 1;
            for (int ri = 0; ri < nr && valid; ri++) {
                for (int ci = 0; ci < nc; ci++) {
                    int cnt[10] = {0}, best = -1, bc = 0, fg_n = 0;
                    for (int r = r0s[ri]; r <= r1s[ri]; r++) {
                        for (int c = c0s[ci]; c <= c1s[ci]; c++) {
                            uint8_t v = g_at(in, r, c);
                            if (v != bg && v != (uint8_t)dc) { cnt[v]++; fg_n++; }
                        }
                    }
                    if (mode == 2) {
                        g_set(out, ri, ci, fg_n > 0 ? 1 : 0);
                    } else {
                        for (int k = 0; k < 10; k++) if (cnt[k] > bc) { bc = cnt[k]; best = k; }
                        g_set(out, ri, ci, best >= 0 ? (uint8_t)best : bg);
                    }
                }
            }
            if (valid) return 1;
        } else {
            uint8_t bg = g_bg(in, 0);
            if (bg == (uint8_t)dc) bg = 0;
            *out = *in;
            int chg = 0;
            for (int ri = 0; ri < nr; ri++) {
                for (int ci = 0; ci < nc; ci++) {
                    int seed = -1, multi = 0;
                    for (int r = r0s[ri]; r <= r1s[ri]; r++) {
                        for (int c = c0s[ci]; c <= c1s[ci]; c++) {
                            uint8_t v = g_at(in, r, c);
                            if (v != bg && v != (uint8_t)dc) {
                                if (seed == -1) seed = v;
                                else if (seed != v) multi = 1;
                            }
                        }
                    }
                    if (seed >= 0 && !multi) {
                        for (int r = r0s[ri]; r <= r1s[ri]; r++)
                            for (int c = c0s[ci]; c <= c1s[ci]; c++)
                                if (g_at(out, r, c) == bg) { g_set(out, r, c, (uint8_t)seed); chg = 1; }
                    }
                }
            }
            if (chg) return 1;
        }
    }
    return 0;
}

/* W8-H: Learned local relative stencil rewrite around a trigger color `tc` (strictly consistent
 * across ALL train pairs, radius <= 3, >= 3 trigger instances across >= 2 pairs, explains 100% of diff!) */
static void w8_try_trigger_stencil(Task *T, const GridSet *base, int base_cost, const char *pfx) {
    if (!T->all_same_dim || T->n_tr < 2) return;
    int R = 3, S = 7; /* 7x7 window centered at (3,3) */
    for (int tc = 0; tc < 10; tc++) {
        for (int bg_only = 0; bg_only <= 1; bg_only++) {
            int8_t st[49];
            for (int k = 0; k < 49; k++) st[k] = -2; /* -2=unseen, -1=keep unchanged, 0..9=paint */
            int n_trig = 0, pairs_hit = 0, conflict = 0;
            for (int pi = 0; pi < T->n_tr && !conflict; pi++) {
                const Grid *gi = &base->tr[pi], *go = &T->tr_out[pi];
                int h = gi->h, w = gi->w;
                uint8_t bg = g_bg(gi, 0);
                if (tc == (int)bg) { conflict = 1; break; }
                int p_trig = 0;
                for (int r = 0; r < h && !conflict; r++) {
                    for (int c = 0; c < w && !conflict; c++) {
                        if (g_at(gi, r, c) != (uint8_t)tc) continue;
                        p_trig++; n_trig++;
                        for (int dr = -R; dr <= R; dr++) {
                            int rr = r + dr;
                            if (rr < 0 || rr >= h) continue;
                            for (int dc = -R; dc <= R; dc++) {
                                int cc = c + dc;
                                if (cc < 0 || cc >= w) continue;
                                uint8_t iv = g_at(gi, rr, cc), ov = g_at(go, rr, cc);
                                if (bg_only && iv != bg && !(dr == 0 && dc == 0)) continue;
                                int8_t want = (ov == iv) ? -1 : (int8_t)ov;
                                int sk = (dr + R) * S + (dc + R);
                                if (st[sk] == -2) st[sk] = want;
                                else if (st[sk] != want) { conflict = 1; break; }
                            }
                        }
                    }
                }
                if (p_trig > 0) pairs_hit++;
            }
            if (conflict || n_trig < 3 || pairs_hit < 2) continue;
            int n_paint = 0;
            for (int k = 0; k < 49; k++) if (st[k] >= 0) n_paint++;
            if (n_paint == 0 || n_paint > 18) continue;
            /* Verify exact reconstruction on all train pairs */
            GridSet gs; gs.valid = 1;
            int exact = 1;
            for (int pi = 0; pi < T->n_tr && exact; pi++) {
                const Grid *gi = &base->tr[pi];
                Grid *go = &gs.tr[pi];
                *go = *gi;
                uint8_t bg = g_bg(gi, 0);
                for (int r = 0; r < gi->h; r++) {
                    for (int c = 0; c < gi->w; c++) {
                        if (g_at(gi, r, c) != (uint8_t)tc) continue;
                        for (int dr = -R; dr <= R; dr++) {
                            int rr = r + dr; if (rr < 0 || rr >= gi->h) continue;
                            for (int dc = -R; dc <= R; dc++) {
                                int cc = c + dc; if (cc < 0 || cc >= gi->w) continue;
                                int8_t wv = st[(dr + R) * S + (dc + R)];
                                if (wv < 0) continue;
                                if (bg_only && g_at(gi, rr, cc) != bg && !(dr == 0 && dc == 0)) continue;
                                g_set(go, rr, cc, (uint8_t)wv);
                            }
                        }
                    }
                }
                if (!g_eq(go, &T->tr_out[pi])) exact = 0;
            }
            if (!exact) continue;
            for (int pi = 0; pi < T->n_te; pi++) {
                const Grid *gi = &base->te[pi];
                Grid *go = &gs.te[pi];
                *go = *gi;
                uint8_t bg = g_bg(gi, 0);
                for (int r = 0; r < gi->h; r++) {
                    for (int c = 0; c < gi->w; c++) {
                        if (g_at(gi, r, c) != (uint8_t)tc) continue;
                        for (int dr = -R; dr <= R; dr++) {
                            int rr = r + dr; if (rr < 0 || rr >= gi->h) continue;
                            for (int dc = -R; dc <= R; dc++) {
                                int cc = c + dc; if (cc < 0 || cc >= gi->w) continue;
                                int8_t wv = st[(dr + R) * S + (dc + R)];
                                if (wv < 0) continue;
                                if (bg_only && g_at(gi, rr, cc) != bg && !(dr == 0 && dc == 0)) continue;
                                g_set(go, rr, cc, (uint8_t)wv);
                            }
                        }
                    }
                }
            }
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "%sw8_stencil(c%d,b%d,p%d)", pfx, tc, bg_only, n_paint);
            /* Strict lambda >= 1.25 MDL cost */
            int cost = base_cost + (int)((10 + n_paint) * 1.25);
            check_and_record(T, &gs, cost, nm, 0, 0);
        }
    }
}

/* W8-J: Exact unique multi-color sprite broadcast to every single-cell marker (centered or anchor-aligned) */
static int w8_sprite_stamp_grid(const Grid *in, uint8_t bg, int pmode, int align_mode, int del_src, uint8_t mcol, Grid *out) {
    /* align_mode: 0=center, 1=top-left, 2=anchor-pixel of mcol inside sprite */
    ObjList ol;
    extract_objects(in, bg, pmode, &ol);
    int sp = -1, n_big = 0;
    for (int i = 0; i < ol.n; i++) {
        if (ol.o[i].area >= 2 && (ol.o[i].n_colors >= 2 || ol.o[i].area >= 3)) { sp = i; n_big++; }
    }
    if (n_big != 1 || sp < 0) return 0;
    const Obj *sb = &ol.o[sp];
    int h = in->h, w = in->w;
    int ar = (sb->r0 + sb->r1) / 2, ac = (sb->c0 + sb->c1) / 2;
    if (align_mode == 1) { ar = sb->r0; ac = sb->c0; }
    else if (align_mode == 2) {
        int found = 0;
        for (int t = 0; t < sb->cell_len; t++) {
            int idx = ol.cells[sb->cell_off + t];
            if (in->c[idx] == mcol) { ar = idx / w; ac = idx % w; found++; }
        }
        if (found != 1) return 0;
    }
    *out = *in;
    if (del_src) {
        for (int t = 0; t < sb->cell_len; t++) out->c[ol.cells[sb->cell_off + t]] = bg;
    }
    int stamped = 0;
    for (int i = 0; i < ol.n; i++) {
        if (i == sp || ol.o[i].area != 1) continue;
        if (mcol < 10 && ol.o[i].color != mcol) continue;
        int mr = ol.o[i].r0, mc = ol.o[i].c0;
        for (int t = 0; t < sb->cell_len; t++) {
            int idx = ol.cells[sb->cell_off + t];
            int nr = mr + (idx / w - ar), nc = mc + (idx % w - ac);
            if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                uint8_t v = in->c[idx];
                if (mcol >= 10 && sb->n_colors == 1) v = ol.o[i].color;
                g_set(out, nr, nc, v);
            }
        }
        stamped++;
    }
    return stamped > 0;
}

/* W8-L: Learned exact per-object discrete property -> output color map (area, n_holes, bh, bw,
 * is_square+sym, shape_hash_d4, perimeter) — ZERO unseen test keys! */
static void w8_try_obj_prop_colormap(Task *T, const GridSet *base, int base_cost, const char *pfx) {
    if (!T->all_same_dim || T->n_tr < 2) return;
    ObjList tr_ol[MAX_PAIRS], te_ol[MAX_TEST];
    for (int pmode = 0; pmode <= 4; pmode += (pmode == 1 ? 3 : 1)) {
        /* pmode in {0 (4-mono), 1 (8-mono), 4 (cavities)} */
        int bg_ok = 1;
        for (int i = 0; i < T->n_tr; i++) {
            extract_objects(&base->tr[i], g_bg(&base->tr[i], 0), pmode, &tr_ol[i]);
            if (tr_ol[i].n == 0) bg_ok = 0;
        }
        if (!bg_ok) continue;
        for (int i = 0; i < T->n_te; i++) {
            extract_objects(&base->te[i], g_bg(&base->te[i], 0), pmode, &te_ol[i]);
        }
        for (int feat = 0; feat < 5; feat++) {
            /* 0=area, 1=n_holes, 2=max(bh,bw), 3=n_adj4, 4=h_d4 */
            uint64_t keys[64];
            uint8_t vals[64];
            int kcnt[64];
            int nk = 0, bad = 0, chg_objs = 0;
            for (int pi = 0; pi < T->n_tr && !bad; pi++) {
                const ObjList *ol = &tr_ol[pi];
                const Grid *go = &T->tr_out[pi];
                const Grid *gi = &base->tr[pi];
                /* Check no cell outside extracted objects changed */
                int n = gi->h * gi->w;
                for (int k = 0; k < n; k++) {
                    if (ol->owner[k] < 0 && gi->c[k] != go->c[k]) { bad = 1; break; }
                }
                if (bad) break;
                for (int oi = 0; oi < ol->n; oi++) {
                    const Obj *ob = &ol->o[oi];
                    uint8_t oc = go->c[ol->cells[ob->cell_off]];
                    for (int t = 1; t < ob->cell_len; t++) {
                        if (go->c[ol->cells[ob->cell_off + t]] != oc) { bad = 1; break; }
                    }
                    if (bad) break;
                    if (oc != gi->c[ol->cells[ob->cell_off]]) chg_objs++;
                    uint64_t fk = 0;
                    if (feat == 0) fk = (uint64_t)ob->area;
                    else if (feat == 1) fk = (uint64_t)ob->n_holes;
                    else if (feat == 2) fk = (uint64_t)(ob->bh > ob->bw ? ob->bh : ob->bw);
                    else if (feat == 3) fk = (uint64_t)ob->n_adj4;
                    else fk = ob->h_d4;
                    int pos = -1;
                    for (int k = 0; k < nk; k++) if (keys[k] == fk) { pos = k; break; }
                    if (pos < 0) {
                        if (nk >= 12) { bad = 1; break; }
                        keys[nk] = fk; vals[nk] = oc; kcnt[nk] = 1; nk++;
                    } else {
                        if (vals[pos] != oc) { bad = 1; break; }
                        kcnt[pos]++;
                    }
                }
            }
            if (bad || chg_objs < 2 || nk < 2 || nk > 8) continue;
            /* Anti-overfit: require average key support >= 1.5 and ZERO unseen test keys */
            int tot_obs = 0, distinct_v = 0, vmask = 0;
            for (int k = 0; k < nk; k++) { tot_obs += kcnt[k]; if (!(vmask & (1 << vals[k]))) { vmask |= (1 << vals[k]); distinct_v++; } }
            if (tot_obs * 2 < nk * 3 || distinct_v < 2) continue;
            GridSet gs; gs.valid = 1;
            for (int pi = 0; pi < T->n_tr; pi++) gs.tr[pi] = T->tr_out[pi];
            int te_ok = 1;
            for (int pi = 0; pi < T->n_te && te_ok; pi++) {
                const ObjList *ol = &te_ol[pi];
                gs.te[pi] = base->te[pi];
                for (int oi = 0; oi < ol->n; oi++) {
                    const Obj *ob = &ol->o[oi];
                    uint64_t fk = 0;
                    if (feat == 0) fk = (uint64_t)ob->area;
                    else if (feat == 1) fk = (uint64_t)ob->n_holes;
                    else if (feat == 2) fk = (uint64_t)(ob->bh > ob->bw ? ob->bh : ob->bw);
                    else if (feat == 3) fk = (uint64_t)ob->n_adj4;
                    else fk = ob->h_d4;
                    int pos = -1;
                    for (int k = 0; k < nk; k++) if (keys[k] == fk) { pos = k; break; }
                    if (pos < 0) { te_ok = 0; break; }
                    for (int t = 0; t < ob->cell_len; t++) gs.te[pi].c[ol->cells[ob->cell_off + t]] = vals[pos];
                }
            }
            if (!te_ok) continue;
            char nm[NAME_STRIDE];
            snprintf(nm, NAME_STRIDE, "%sw8_propcm(p%d,f%d,k%d)", pfx, pmode, feat, nk);
            int cost = base_cost + (int)((8 + nk * 2) * 1.25);
            check_and_record(T, &gs, cost, nm, 0, 0);
        }
    }
}

/* W8-I: Multi-objective fitness functions for the 6 islands */
static int w8_island_fitness(const Task *T, const GridSet *gs, int glen, int island) {
    int ham = score_gridset(T, gs);
    if (island == 0) return ham;
    if (island == 4) return ham + (int)(glen * 15); /* strict MDL lambda=1.25 parsimony */
    int n_tr = T->n_tr > 0 ? T->n_tr : 1;
    int acc = 0;
    if (island == 1) {
        /* Foreground binary mask Hamming (color-blind geometry island!) */
        for (int i = 0; i < T->n_tr; i++) {
            const Grid *p = &gs->tr[i], *t = &T->tr_out[i];
            if (p->h != t->h || p->w != t->w) { acc += 900 + abs(p->h - t->h) * 20 + abs(p->w - t->w) * 20; continue; }
            uint8_t pbg = g_bg(p, 0), tbg = g_bg(t, 0);
            int n = p->h * p->w, mis = 0;
            for (int k = 0; k < n; k++) if ((p->c[k] != pbg) != (t->c[k] != tbg)) mis++;
            acc += (mis * 1000) / (n > 0 ? n : 1);
        }
        return acc / n_tr + glen * 6;
    }
    if (island == 2) {
        /* Color histogram L1 + foreground count + bbox diff (translation-invariant island!) */
        for (int i = 0; i < T->n_tr; i++) {
            const Grid *p = &gs->tr[i], *t = &T->tr_out[i];
            int cp[10] = {0}, ct[10] = {0};
            int np = p->h * p->w, nt = t->h * t->w;
            for (int k = 0; k < np; k++) cp[p->c[k]]++;
            for (int k = 0; k < nt; k++) ct[t->c[k]]++;
            int l1 = 0;
            for (int c = 0; c < 10; c++) l1 += abs(cp[c] - ct[c]);
            int dim_pen = abs(p->h - t->h) * 30 + abs(p->w - t->w) * 30;
            acc += dim_pen + (l1 * 500) / (nt > 0 ? nt : 1);
        }
        return (acc / n_tr) + ham / 4 + glen * 5;
    }
    if (island == 3) {
        /* Row & col non-bg projection L1 (alignment / gravity / reflection island!) */
        for (int i = 0; i < T->n_tr; i++) {
            const Grid *p = &gs->tr[i], *t = &T->tr_out[i];
            if (p->h != t->h || p->w != t->w) { acc += 900 + abs(p->h - t->h) * 25 + abs(p->w - t->w) * 25; continue; }
            uint8_t pbg = g_bg(p, 0), tbg = g_bg(t, 0);
            int l1 = 0;
            for (int r = 0; r < p->h; r++) {
                int rp = 0, rt = 0;
                for (int c = 0; c < p->w; c++) { if (g_at(p, r, c) != pbg) rp++; if (g_at(t, r, c) != tbg) rt++; }
                l1 += abs(rp - rt);
            }
            for (int c = 0; c < p->w; c++) {
                int cp = 0, ct = 0;
                for (int r = 0; r < p->h; r++) { if (g_at(p, r, c) != pbg) cp++; if (g_at(t, r, c) != tbg) ct++; }
                l1 += abs(cp - ct);
            }
            acc += (l1 * 400) / (p->h * p->w > 0 ? p->h * p->w : 1);
        }
        return (acc / n_tr) + ham / 3 + glen * 5;
    }
    /* Island 5: Novelty / multi-step explorer (favors 3..6 step chains with strong partial pair progress) */
    int min_pair = 10000;
    for (int i = 0; i < T->n_tr; i++) {
        const Grid *p = &gs->tr[i], *t = &T->tr_out[i];
        if (p->h != t->h || p->w != t->w) continue;
        int n = p->h * p->w, mis = 0;
        for (int k = 0; k < n; k++) if (p->c[k] != t->c[k]) mis++;
        int sc = (mis * 1000) / (n > 0 ? n : 1);
        if (sc < min_pair) min_pair = sc;
    }
    return (ham * 2 + (min_pair < 10000 ? min_pair : ham)) / 3 - (glen >= 3 && glen <= 6 ? 18 : 0);
}

typedef struct {
    uint8_t kind; /* 0=base_unary, 1=bin_with_base, 2=w7_slide, 3=w7_magnet, 4=w7_local, 5=w7_ray,
                     6=w7_connect, 7=w7_cavity, 8=w7_collinear, 9=w7_jigsaw, 10=w8_infect,
                     11=w8_shape_ref, 12=w8_container, 13=w8_bfs, 14=w8_reflect_bar, 15=w8_divgrid */
    int16_t a, b, c;
} W8Atom;

static int w8_apply_atom(const Task *T, const GridSet *base, const GridSet *in, const W8Atom *at, GridSet *out) {
    if (at->kind == 0) return apply_unary_gs(T, in, out, at->a);
    if (at->kind == 1) return T->all_same_dim ? apply_bin_gs(T, in, base, out, at->a) : 0;
    out->valid = 1;
    int any_chg = 0;
    for (int pass = 0; pass < 2; pass++) {
        int lim = (pass == 0) ? T->n_tr : T->n_te;
        for (int i = 0; i < lim; i++) {
            const Grid *gi = (pass == 0) ? &in->tr[i] : &in->te[i];
            Grid *go = (pass == 0) ? &out->tr[i] : &out->te[i];
            uint8_t bg = g_bg(gi, 0);
            int ok = 1;
            if (at->kind == 2) {
                ObjList ol; uint32_t m[MAX_OBJS] = {0};
                extract_objects(gi, bg, 0, &ol);
                w7_compute_pred_masks(&ol, m);
                w7_rigid_slide_grid(gi, &ol, m, at->a, -1, at->b, at->c, go);
            } else if (at->kind == 3) {
                ObjList ol; uint32_t m[MAX_OBJS] = {0};
                extract_objects(gi, bg, 0, &ol);
                w7_compute_pred_masks(&ol, m);
                w7_magnet_slide_grid(gi, &ol, m, at->a, -1, at->b, at->c, go);
            } else if (at->kind == 4) {
                ObjList ol; uint32_t m[MAX_OBJS] = {0};
                extract_objects(gi, bg, 0, &ol);
                w7_compute_pred_masks(&ol, m);
                w7_local_obj_transform_grid(gi, &ol, m, at->a, -1, at->b, (uint8_t)at->c, go);
            } else if (at->kind == 5) {
                ObjList ol; extract_objects(gi, bg, 0, &ol);
                w7_indicator_ray_grid(gi, &ol, at->a, at->b, go);
            } else if (at->kind == 6) {
                ObjList ol; extract_objects(gi, bg, 0, &ol);
                w7_connect_objects_grid(gi, &ol, at->a, at->b, (uint8_t)at->c, go);
            } else if (at->kind == 7) {
                w7_seed_cavity_fill_grid(gi, bg, at->a, go);
            } else if (at->kind == 8) {
                w7_collinear_span_grid(gi, bg, at->a, at->b, (uint8_t)at->c, go);
            } else if (at->kind == 9) {
                w7_jigsaw_cavity_grid(gi, bg, at->a, go);
            } else if (at->kind == 10) {
                ok = w8_contact_infect_grid(gi, bg, at->a & 1, (at->a >> 1) & 1, at->b, (uint8_t)at->c, go);
                if (!ok) { *go = *gi; ok = 1; }
            } else if (at->kind == 11) {
                ok = w8_shape_ref_recolor_grid(gi, bg, 0, at->a, (uint8_t)at->b, at->c, go);
                if (!ok) { *go = *gi; ok = 1; }
            } else if (at->kind == 12) {
                ok = w8_container_inherit_grid(gi, bg, at->a, go);
                if (!ok) { *go = *gi; ok = 1; }
            } else if (at->kind == 13) {
                ok = w8_bfs_connect_grid(gi, bg, (uint8_t)at->a, (uint8_t)at->b, go);
                if (!ok) { *go = *gi; ok = 1; }
            } else if (at->kind == 14) {
                ok = w8_reflect_bar_grid(gi, bg, at->a, (uint8_t)at->b, go);
                if (!ok) { *go = *gi; ok = 1; }
            } else if (at->kind == 15) {
                ok = w8_div_supergrid(gi, at->a, go);
                if (!ok) return 0;
            } else {
                return 0;
            }
            if (!ok || !g_valid(go)) return 0;
            if (pass == 0 && !g_eq(gi, go)) any_chg = 1;
        }
    }
    return any_chg;
}

typedef struct {
    GridSet gs;
    uint64_t hash;
    int fit;
    int ham;
    uint8_t gene[W8_MAX_GENE];
    uint8_t glen;
} W8Indiv;

static void w8_pop_insert(W8Indiv *pop, int *cnt, int cap, const W8Indiv *cand) {
    for (int i = 0; i < *cnt; i++) {
        if (pop[i].hash == cand->hash) {
            if (cand->glen < pop[i].glen || (cand->glen == pop[i].glen && cand->fit < pop[i].fit)) {
                pop[i] = *cand;
                while (i > 0 && pop[i].fit < pop[i - 1].fit) {
                    W8Indiv tmp = pop[i]; pop[i] = pop[i - 1]; pop[i - 1] = tmp; i--;
                }
            }
            return;
        }
    }
    if (*cnt < cap || cand->fit < pop[*cnt - 1].fit) {
        int pos = (*cnt < cap) ? (*cnt)++ : (cap - 1);
        pop[pos] = *cand;
        while (pos > 0 && pop[pos].fit < pop[pos - 1].fit) {
            W8Indiv tmp = pop[pos]; pop[pos] = pop[pos - 1]; pop[pos - 1] = tmp; pos--;
        }
    }
}

static int w8_sample_op_markov2(int n_atoms, int p2, int p1, const uint32_t *local_m2, uint64_t *rng) {
    uint32_t tot = 0;
    uint32_t wts[W8_MAX_ATOMS];
    for (int a = 0; a < n_atoms; a++) {
        uint32_t b = w8_m2_bucket(p2, p1, a);
        uint32_t w = g_w8_markov2[b] + local_m2[b];
        if (a == p1) w = (w > 4u) ? (w / 4u) : 1u;
        wts[a] = w;
        tot += w;
    }
    if (tot == 0) return (int)(xorshift64_step(rng) % (uint64_t)n_atoms);
    uint32_t pick = (uint32_t)(xorshift64_step(rng) % (uint64_t)tot);
    uint32_t run = 0;
    for (int a = 0; a < n_atoms; a++) {
        run += wts[a];
        if (pick < run) return a;
    }
    return n_atoms - 1;
}

/* Try fast deterministic multigraph solvers first (low MDL, high precision) */
static void w8_run_exact_multigraph_solvers(Task *T, const GridSet *base, int base_cost, const char *pfx, double dl) {
    if (now_ms() >= dl) return;
    /* Find colors shared across training inputs and outputs */
    int in_col_cnt[10] = {0}, new_col_cnt[10] = {0};
    for (int i = 0; i < T->n_tr; i++) {
        int si[10] = {0}, so[10] = {0};
        for (int k = 0; k < base->tr[i].h * base->tr[i].w; k++) si[base->tr[i].c[k]] = 1;
        for (int k = 0; k < T->tr_out[i].h * T->tr_out[i].w; k++) so[T->tr_out[i].c[k]] = 1;
        for (int c = 0; c < 10; c++) { if (si[c]) in_col_cnt[c]++; if (so[c] && !si[c]) new_col_cnt[c]++; }
    }
    uint8_t top_new_col = 255;
    for (int c = 0; c < 10; c++) if (new_col_cnt[c] == T->n_tr) { top_new_col = (uint8_t)c; break; }

    /* Diff-dim solvers: framed interior crop & divider supergrid downscale */
    if (!T->all_same_dim) {
        for (int sm = 0; sm < 4 && T->n_sols == 0; sm++) {
            GridSet gs; gs.valid = 1;
            int ok = 1;
            for (int i = 0; i < T->n_tr && ok; i++)
                ok = w8_framed_interior_crop(&base->tr[i], g_bg(&base->tr[i], 0), sm, &gs.tr[i]);
            for (int i = 0; i < T->n_te && ok; i++)
                ok = w8_framed_interior_crop(&base->te[i], g_bg(&base->te[i], 0), sm, &gs.te[i]);
            if (ok) {
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "%sw8_frame_crop(m%d)", pfx, sm);
                check_and_record(T, &gs, base_cost + 9, nm, 1, 1);
            }
        }
        for (int dm = 0; dm <= 2 && T->n_sols == 0; dm += 2) {
            GridSet gs; gs.valid = 1;
            int ok = 1;
            for (int i = 0; i < T->n_tr && ok; i++) ok = w8_div_supergrid(&base->tr[i], dm, &gs.tr[i]);
            for (int i = 0; i < T->n_te && ok; i++) ok = w8_div_supergrid(&base->te[i], dm, &gs.te[i]);
            if (ok) {
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "%sw8_div_down(m%d)", pfx, dm);
                check_and_record(T, &gs, base_cost + 9, nm, 1, 1);
            }
        }
        return;
    }

    /* Same-dim exact multigraph solvers */
    /* W8-A: Contact infection */
    for (int conn8 = 0; conn8 <= 1 && T->n_sols == 0; conn8++) {
        for (int fixpt = 0; fixpt <= 1 && T->n_sols == 0; fixpt++) {
            for (int del_d = 0; del_d <= 1 && T->n_sols == 0; del_d++) {
                /* Wildcard 1-cell marker OR each shared input color */
                for (int sc = 10; sc >= 0 && T->n_sols == 0; sc--) {
                    if (sc < 10 && in_col_cnt[sc] < T->n_tr) continue;
                    GridSet gs; gs.valid = 1; int chg = 0;
                    for (int i = 0; i < T->n_tr; i++)
                        chg |= w8_contact_infect_grid(&base->tr[i], g_bg(&base->tr[i], 0), conn8, fixpt, del_d, (uint8_t)(sc == 10 ? 255 : sc), &gs.tr[i]);
                    if (!chg) continue;
                    for (int i = 0; i < T->n_te; i++)
                        w8_contact_infect_grid(&base->te[i], g_bg(&base->te[i], 0), conn8, fixpt, del_d, (uint8_t)(sc == 10 ? 255 : sc), &gs.te[i]);
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "%sw8_infect(c%d,f%d,d%d,s%d)", pfx, conn8, fixpt, del_d, sc);
                    check_and_record(T, &gs, base_cost + 10, nm, 0, 0);
                }
            }
        }
    }
    if (T->n_sols > 0 || now_ms() >= dl) return;

    /* W8-B: Congruent shape legend recolor */
    for (int nc = 0; nc < 10 && T->n_sols == 0; nc++) {
        if (in_col_cnt[nc] < T->n_tr) continue;
        for (int ud4 = 0; ud4 <= 1 && T->n_sols == 0; ud4++) {
            for (int dr = 0; dr <= 1 && T->n_sols == 0; dr++) {
                GridSet gs; gs.valid = 1; int chg = 0;
                for (int i = 0; i < T->n_tr; i++)
                    chg |= w8_shape_ref_recolor_grid(&base->tr[i], g_bg(&base->tr[i], 0), 0, ud4, (uint8_t)nc, dr, &gs.tr[i]);
                if (!chg) continue;
                for (int i = 0; i < T->n_te; i++)
                    w8_shape_ref_recolor_grid(&base->te[i], g_bg(&base->te[i], 0), 0, ud4, (uint8_t)nc, dr, &gs.te[i]);
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "%sw8_shaperef(c%d,d4_%d,dr%d)", pfx, nc, ud4, dr);
                check_and_record(T, &gs, base_cost + 10, nm, 0, 0);
            }
        }
    }
    if (T->n_sols > 0 || now_ms() >= dl) return;

    /* W8-C: Container <-> interior inheritance */
    for (int m = 0; m <= 2 && T->n_sols == 0; m++) {
        GridSet gs; gs.valid = 1; int chg = 0;
        for (int i = 0; i < T->n_tr; i++) chg |= w8_container_inherit_grid(&base->tr[i], g_bg(&base->tr[i], 0), m, &gs.tr[i]);
        if (!chg) continue;
        for (int i = 0; i < T->n_te; i++) w8_container_inherit_grid(&base->te[i], g_bg(&base->te[i], 0), m, &gs.te[i]);
        char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "%sw8_contain(m%d)", pfx, m);
        check_and_record(T, &gs, base_cost + 9, nm, 0, 0);
    }

    /* W8-D: Orthogonal BFS shortest-path connector */
    for (int pi = 0; pi < 2 && T->n_sols == 0; pi++) {
        uint8_t pc = (pi == 0) ? 255 : top_new_col;
        if (pi == 1 && pc >= 10) continue;
        GridSet gs; gs.valid = 1; int chg = 0;
        for (int i = 0; i < T->n_tr; i++) chg |= w8_bfs_connect_grid(&base->tr[i], g_bg(&base->tr[i], 0), 255, pc, &gs.tr[i]);
        if (!chg) continue;
        for (int i = 0; i < T->n_te; i++) w8_bfs_connect_grid(&base->te[i], g_bg(&base->te[i], 0), 255, pc, &gs.te[i]);
        char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "%sw8_bfs(p%d)", pfx, (int)pc);
        check_and_record(T, &gs, base_cost + 11, nm, 0, 0);
    }

    /* W8-E: Reflect across full divider bar */
    for (int mv = 0; mv <= 1 && T->n_sols == 0; mv++) {
        for (int ri = 0; ri < 2 && T->n_sols == 0; ri++) {
            uint8_t rc = (ri == 0) ? 255 : top_new_col;
            if (ri == 1 && rc >= 10) continue;
            GridSet gs; gs.valid = 1; int chg = 0;
            for (int i = 0; i < T->n_tr; i++) chg |= w8_reflect_bar_grid(&base->tr[i], g_bg(&base->tr[i], 0), mv, rc, &gs.tr[i]);
            if (!chg) continue;
            for (int i = 0; i < T->n_te; i++) w8_reflect_bar_grid(&base->te[i], g_bg(&base->te[i], 0), mv, rc, &gs.te[i]);
            char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "%sw8_refbar(m%d,r%d)", pfx, mv, (int)rc);
            check_and_record(T, &gs, base_cost + 9, nm, 0, 0);
        }
    }

    /* W8-G(mode 1): Fill uniform divider cells with their unique interior seed color */
    if (T->n_sols == 0) {
        GridSet gs; gs.valid = 1; int chg = 0;
        for (int i = 0; i < T->n_tr; i++) chg |= w8_div_supergrid(&base->tr[i], 1, &gs.tr[i]);
        if (chg) {
            int ok_te = 1;
            for (int i = 0; i < T->n_te; i++) if (!w8_div_supergrid(&base->te[i], 1, &gs.te[i])) gs.te[i] = base->te[i];
            if (ok_te) {
                char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "%sw8_div_fill", pfx);
                check_and_record(T, &gs, base_cost + 9, nm, 0, 0);
            }
        }
    }

    /* W8-J: Multi-color sprite broadcast to 1-cell markers */
    for (int pm = 2; pm <= 3 && T->n_sols == 0; pm++) {
        for (int am = 0; am <= 2 && T->n_sols == 0; am++) {
            for (int ds = 0; ds <= 1 && T->n_sols == 0; ds++) {
                int cmax = (am == 2) ? 9 : 10;
                for (int mc = 10; mc >= 0 && T->n_sols == 0; mc--) {
                    if (mc > cmax) continue;
                    if (mc < 10 && in_col_cnt[mc] < T->n_tr) continue;
                    GridSet gs; gs.valid = 1; int ok = 1;
                    for (int i = 0; i < T->n_tr && ok; i++)
                        ok = w8_sprite_stamp_grid(&base->tr[i], g_bg(&base->tr[i], 0), pm, am, ds, (uint8_t)(mc == 10 ? 255 : mc), &gs.tr[i]);
                    if (!ok) continue;
                    for (int i = 0; i < T->n_te; i++)
                        if (!w8_sprite_stamp_grid(&base->te[i], g_bg(&base->te[i], 0), pm, am, ds, (uint8_t)(mc == 10 ? 255 : mc), &gs.te[i])) ok = 0;
                    if (!ok) continue;
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "%sw8_sprite(p%d,a%d,d%d,m%d)", pfx, pm, am, ds, mc);
                    check_and_record(T, &gs, base_cost + 11, nm, 0, 0);
                }
            }
        }
    }

    /* W8-H & W8-L: Learned exact trigger stencil + discrete object property colormap */
    if (T->n_sols == 0 && now_ms() < dl) w8_try_trigger_stencil(T, base, base_cost, pfx);
    if (T->n_sols == 0 && now_ms() < dl) w8_try_obj_prop_colormap(T, base, base_cost, pfx);
}

/* W8-P: Pure C99 Exact Relational Cellular Rule-List (0 weights, translation & scale invariant).
 * Computes 32 relational + cardinal/diagonal ray + cavity + bbox + symmetry + object binary
 * predicates per cell and 12 dynamic relational output colors (nearest/between/mode/mirror/const).
 * Fits 1-rule or 2-rule (max 2- or 3-literal conjunction) exact pixel explainers across ALL train
 * pairs (both 1-pass and fixpoint-iterated). Ultra-high precision because 2-3 bits explain hundreds
 * of pixels simultaneously! */
#define W8P_NFEAT 32
#define W8P_NDYN  10 /* 0..9 const; 10=mode4, 11=mode8, 12=between_h, 13=between_v, 14=between_hv, 15=between_diag, 16=ray_maj, 17=mir_h, 18=mir_v, 19=rot180 */

typedef struct {
    uint32_t mask[MAX_CELLS];
    uint8_t dyn[MAX_CELLS][W8P_NDYN];
} W8PCellFeats;

static void w8p_extract_cell_feats(const Grid *g, uint8_t bg, W8PCellFeats *cf) {
    static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
    static const int drd[4] = {-1, -1, 1, 1}, dcd[4] = {-1, 1, -1, 1};
    int h = g->h, w = g->w, n = h * w;
    ObjList ol;
    extract_objects(g, bg, 0, &ol);
    uint32_t omask[MAX_OBJS] = {0};
    w7_compute_pred_masks(&ol, omask);

    uint8_t in_bbox[MAX_CELLS];
    memset(in_bbox, 0, (size_t)n);
    for (int i = 0; i < ol.n; i++) {
        const Obj *ob = &ol.o[i];
        if (ob->area <= 1) continue;
        for (int r = ob->r0; r <= ob->r1; r++)
            for (int c = ob->c0; c <= ob->c1; c++)
                in_bbox[r * w + c] = 1;
    }

    int row_fg[MAX_DIM] = {0}, col_fg[MAX_DIM] = {0};
    for (int r = 0; r < h; r++)
        for (int c = 0; c < w; c++)
            if (g->c[r * w + c] != bg) { row_fg[r]++; col_fg[c]++; }

    for (int r = 0; r < h; r++) {
        for (int c = 0; c < w; c++) {
            int idx = r * w + c;
            uint8_t cur = g->c[idx];
            int c4 = 0, cd = 0, cs4 = 0;
            int cnt4[10] = {0}, cnt8[10] = {0};
            int n4b[4] = {0}, ndb[4] = {0};
            for (int d = 0; d < 4; d++) {
                int nr = r + dr4[d], nc = c + dc4[d];
                if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                    uint8_t v = g->c[nr * w + nc];
                    if (v != bg) { c4++; n4b[d] = 1; cnt4[v]++; cnt8[v]++; if (v == cur) cs4++; }
                }
                int xr = r + drd[d], xc = c + dcd[d];
                if (xr >= 0 && xr < h && xc >= 0 && xc < w) {
                    uint8_t v = g->c[xr * w + xc];
                    if (v != bg) { cd++; ndb[d] = 1; cnt8[v]++; }
                }
            }
            int c8 = c4 + cd;
            int dcol4 = 0, dcol8 = 0, m4 = bg, b4 = 0, t4 = 0, m8 = bg, b8 = 0, t8 = 0;
            for (int k = 0; k < 10; k++) {
                if (cnt4[k] > 0) { dcol4++; if (cnt4[k] > b4) { b4 = cnt4[k]; m4 = k; t4 = 1; } else if (cnt4[k] == b4) t4++; }
                if (cnt8[k] > 0) { dcol8++; if (cnt8[k] > b8) { b8 = cnt8[k]; m8 = k; t8 = 1; } else if (cnt8[k] == b8) t8++; }
            }
            if (t4 > 1) m4 = 255;
            if (t8 > 1) m8 = 255;

            /* Nearest visible fg color along 4 cardinal + 4 diagonal rays */
            int rcol[4] = {-1, -1, -1, -1};
            for (int d = 0; d < 4; d++) {
                int rr = r + dr4[d], cc = c + dc4[d];
                while (rr >= 0 && rr < h && cc >= 0 && cc < w) {
                    uint8_t v = g->c[rr * w + cc];
                    if (v != bg) { rcol[d] = v; break; }
                    rr += dr4[d]; cc += dc4[d];
                }
            }
            int dcol_r[4] = {-1, -1, -1, -1};
            for (int d = 0; d < 4; d++) {
                int rr = r + drd[d], cc = c + dcd[d];
                while (rr >= 0 && rr < h && cc >= 0 && cc < w) {
                    uint8_t v = g->c[rr * w + cc];
                    if (v != bg) { dcol_r[d] = v; break; }
                    rr += drd[d]; cc += dcd[d];
                }
            }
            int bet_v_any = (rcol[0] >= 0 && rcol[1] >= 0);
            int bet_h_any = (rcol[2] >= 0 && rcol[3] >= 0);
            int bet_v_same = (bet_v_any && rcol[0] == rcol[1]);
            int bet_h_same = (bet_h_any && rcol[2] == rcol[3]);
            int bet_d1_same = (dcol_r[0] >= 0 && dcol_r[0] == dcol_r[3]);
            int bet_d2_same = (dcol_r[1] >= 0 && dcol_r[1] == dcol_r[2]);
            int bet_d_any = ((dcol_r[0] >= 0 && dcol_r[3] >= 0) || (dcol_r[1] >= 0 && dcol_r[2] >= 0));
            int n_rays4 = (rcol[0] >= 0) + (rcol[1] >= 0) + (rcol[2] >= 0) + (rcol[3] >= 0);
            int rcnt[10] = {0}, rmaj = 255, rb = 0, rt = 0;
            for (int d = 0; d < 4; d++) if (rcol[d] >= 0) rcnt[rcol[d]]++;
            for (int k = 0; k < 10; k++) {
                if (rcnt[k] > rb) { rb = rcnt[k]; rmaj = k; rt = 1; }
                else if (rcnt[k] == rb && rb > 0) rt++;
            }
            if (rt > 1 || rb == 0) rmaj = 255;

            uint8_t mh = g->c[r * w + (w - 1 - c)];
            uint8_t mv = g->c[(h - 1 - r) * w + c];
            uint8_t mr = g->c[(h - 1 - r) * w + (w - 1 - c)];

            int ow = ol.owner[idx];
            uint32_t om = (ow >= 0) ? omask[ow] : 0u;

            uint32_t fm = 0u;
            if (c4 >= 1) fm |= (1u << 0);
            if (c4 >= 2) fm |= (1u << 1);
            if (c4 >= 3) fm |= (1u << 2);
            if (c4 == 4) fm |= (1u << 3);
            if (cd >= 1) fm |= (1u << 4);
            if (cd >= 2) fm |= (1u << 5);
            if (c8 >= 1) fm |= (1u << 6);
            if (c8 >= 3) fm |= (1u << 7);
            if (c8 >= 5) fm |= (1u << 8);
            if (n4b[0] && n4b[1]) fm |= (1u << 9);   /* vertical pinch4 */
            if (n4b[2] && n4b[3]) fm |= (1u << 10);  /* horizontal pinch4 */
            if (ndb[0] && ndb[3]) fm |= (1u << 11);  /* diag1 pinch */
            if (ndb[1] && ndb[2]) fm |= (1u << 12);  /* diag2 pinch */
            if (bet_h_any) fm |= (1u << 13);
            if (bet_v_any) fm |= (1u << 14);
            if (bet_h_same) fm |= (1u << 15);
            if (bet_v_same) fm |= (1u << 16);
            if (bet_d1_same || bet_d2_same) fm |= (1u << 17);
            if (bet_d_any) fm |= (1u << 18);
            if (n_rays4 >= 3) fm |= (1u << 19);
            if (rb >= 2 && rt == 1) fm |= (1u << 20);
            if (ol.mask_cav[idx]) fm |= (1u << 21);
            if (in_bbox[idx]) fm |= (1u << 22);
            if (row_fg[r] > 0 && col_fg[c] > 0) fm |= (1u << 23);
            if (dcol4 >= 2) fm |= (1u << 24);
            if (dcol8 >= 2) fm |= (1u << 25);
            if (r == 0 || r == h - 1 || c == 0 || c == w - 1) fm |= (1u << 26);
            if (mh != bg) fm |= (1u << 27);
            if (mv != bg) fm |= (1u << 28);
            if (mr != bg) fm |= (1u << 29);
            if (ow >= 0 && (om & (1u << 0))) fm |= (1u << 30); /* isolated 1-cell obj */
            if (ow >= 0 && (om & (1u << 13))) fm |= (1u << 31); /* obj touches another obj */

            cf->mask[idx] = fm;
            cf->dyn[idx][0] = (uint8_t)(m4 < 10 ? m4 : 255);
            cf->dyn[idx][1] = (uint8_t)(m8 < 10 ? m8 : 255);
            cf->dyn[idx][2] = (uint8_t)(bet_h_same ? rcol[2] : 255);
            cf->dyn[idx][3] = (uint8_t)(bet_v_same ? rcol[0] : 255);
            cf->dyn[idx][4] = (uint8_t)(bet_h_same ? rcol[2] : (bet_v_same ? rcol[0] : 255));
            cf->dyn[idx][5] = (uint8_t)(bet_d1_same ? dcol_r[0] : (bet_d2_same ? dcol_r[1] : 255));
            cf->dyn[idx][6] = (uint8_t)(rmaj < 10 ? rmaj : 255);
            cf->dyn[idx][7] = (uint8_t)(mh != bg ? mh : 255);
            cf->dyn[idx][8] = (uint8_t)(mv != bg ? mv : 255);
            cf->dyn[idx][9] = (uint8_t)(mr != bg ? mr : 255);
        }
    }
}

static inline uint8_t w8p_eval_color(const W8PCellFeats *cf, int idx, int cmode) {
    if (cmode < 10) return (uint8_t)cmode;
    return cf->dyn[idx][cmode - 10];
}

static inline int w8p_eval_lit(uint32_t m, int lit) {
    if (lit < 0) return 1;
    if (lit < 32) return (int)((m >> lit) & 1u);
    return (int)(((m >> (lit - 32)) & 1u) == 0u);
}

static void w8_try_relational_cellular_rules(Task *T, const GridSet *base, double dl) {
    if (!T->all_same_dim || T->n_tr < 2 || now_ms() >= dl) return;
    /* Determine scope: only_bg_change (scope=0) or only_fg_change (scope=1) */
    int chg_bg = 0, chg_fg = 0, tot_chg = 0;
    for (int pi = 0; pi < T->n_tr; pi++) {
        const Grid *gi = &base->tr[pi], *go = &T->tr_out[pi];
        uint8_t bg = g_bg(gi, 0);
        int n = gi->h * gi->w;
        for (int k = 0; k < n; k++) {
            if (gi->c[k] != go->c[k]) {
                tot_chg++;
                if (gi->c[k] == bg) chg_bg++;
                else chg_fg++;
            }
        }
    }
    if (tot_chg == 0 || (chg_bg > 0 && chg_fg > 0)) return;
    int scope_fg = (chg_fg > 0) ? 1 : 0;

    W8PCellFeats *tr_cf = (W8PCellFeats *)calloc((size_t)T->n_tr, sizeof(W8PCellFeats));
    if (!tr_cf) return;
    for (int pi = 0; pi < T->n_tr; pi++)
        w8p_extract_cell_feats(&base->tr[pi], g_bg(&base->tr[pi], 0), &tr_cf[pi]);

    /* Collect positive (changed) & negative (unchanged in scope) masks */
    int n_pos = 0, n_neg = 0;
    uint32_t all_one = 0xFFFFFFFFu, all_zero = 0xFFFFFFFFu;
    int col_ok[10 + W8P_NDYN];
    for (int cm = 0; cm < 10 + W8P_NDYN; cm++) col_ok[cm] = 1;
    for (int pi = 0; pi < T->n_tr; pi++) {
        const Grid *gi = &base->tr[pi], *go = &T->tr_out[pi];
        uint8_t bg = g_bg(gi, 0);
        int n = gi->h * gi->w;
        for (int k = 0; k < n; k++) {
            int in_sc = scope_fg ? (gi->c[k] != bg) : (gi->c[k] == bg);
            if (!in_sc) continue;
            if (gi->c[k] != go->c[k]) {
                n_pos++;
                uint32_t m = tr_cf[pi].mask[k];
                all_one &= m;
                all_zero &= ~m;
                for (int cm = 0; cm < 10 + W8P_NDYN; cm++) {
                    if (col_ok[cm] && w8p_eval_color(&tr_cf[pi], k, cm) != go->c[k]) col_ok[cm] = 0;
                }
            } else {
                n_neg++;
            }
        }
    }
    /* Find valid output color mode (prefer dynamic relational >= 10 over constant if tied) */
    int valid_cm = -1;
    for (int cm = 10; cm < 10 + W8P_NDYN; cm++) if (col_ok[cm]) { valid_cm = cm; break; }
    if (valid_cm < 0) for (int cm = 0; cm < 10; cm++) if (col_ok[cm]) { valid_cm = cm; break; }

    /* Try exact 1-literal, 2-literal, or 3-literal conjunction separating ALL pos from ALL neg! */
    if (valid_cm >= 0 && n_pos >= 2 && n_neg >= 2) {
        int cand_lits[64], nl = 0;
        for (int b = 0; b < 32; b++) {
            if ((all_one >> b) & 1u) cand_lits[nl++] = b;
            if ((all_zero >> b) & 1u) cand_lits[nl++] = 32 + b;
        }
        int best_l1 = -1, best_l2 = -1, best_l3 = -1, found_k = 0;
        /* Check 1-lit */
        for (int i = 0; i < nl && !found_k; i++) {
            int l1 = cand_lits[i], fp = 0;
            for (int pi = 0; pi < T->n_tr && !fp; pi++) {
                const Grid *gi = &base->tr[pi], *go = &T->tr_out[pi];
                uint8_t bg = g_bg(gi, 0);
                for (int k = 0; k < gi->h * gi->w; k++) {
                    if ((scope_fg ? (gi->c[k] != bg) : (gi->c[k] == bg)) && gi->c[k] == go->c[k]) {
                        if (w8p_eval_lit(tr_cf[pi].mask[k], l1)) { fp = 1; break; }
                    }
                }
            }
            if (!fp) { best_l1 = l1; found_k = 1; }
        }
        /* Check 2-lit (require n_pos >= 3 to prevent 2-pixel chance coincidence) */
        for (int i = 0; i < nl && !found_k && n_pos >= 3 && now_ms() < dl; i++) {
            for (int j = i + 1; j < nl && !found_k; j++) {
                int l1 = cand_lits[i], l2 = cand_lits[j], fp = 0;
                for (int pi = 0; pi < T->n_tr && !fp; pi++) {
                    const Grid *gi = &base->tr[pi], *go = &T->tr_out[pi];
                    uint8_t bg = g_bg(gi, 0);
                    for (int k = 0; k < gi->h * gi->w; k++) {
                        if ((scope_fg ? (gi->c[k] != bg) : (gi->c[k] == bg)) && gi->c[k] == go->c[k]) {
                            uint32_t mm = tr_cf[pi].mask[k];
                            if (w8p_eval_lit(mm, l1) && w8p_eval_lit(mm, l2)) { fp = 1; break; }
                        }
                    }
                }
                if (!fp) { best_l1 = l1; best_l2 = l2; found_k = 2; }
            }
        }
        /* Check 3-lit (only when n_pos >= 4 and n_tr >= 3 to guarantee zero overfit!) */
        if (!found_k && n_pos >= 4 && T->n_tr >= 3 && nl <= 24) {
            for (int i = 0; i < nl && !found_k && now_ms() < dl; i++) {
                for (int j = i + 1; j < nl && !found_k; j++) {
                    for (int u = j + 1; u < nl && !found_k; u++) {
                        int l1 = cand_lits[i], l2 = cand_lits[j], l3 = cand_lits[u], fp = 0;
                        for (int pi = 0; pi < T->n_tr && !fp; pi++) {
                            const Grid *gi = &base->tr[pi], *go = &T->tr_out[pi];
                            uint8_t bg = g_bg(gi, 0);
                            for (int k = 0; k < gi->h * gi->w; k++) {
                                if ((scope_fg ? (gi->c[k] != bg) : (gi->c[k] == bg)) && gi->c[k] == go->c[k]) {
                                    uint32_t mm = tr_cf[pi].mask[k];
                                    if (w8p_eval_lit(mm, l1) && w8p_eval_lit(mm, l2) && w8p_eval_lit(mm, l3)) { fp = 1; break; }
                                }
                            }
                        }
                        if (!fp) { best_l1 = l1; best_l2 = l2; best_l3 = l3; found_k = 3; }
                    }
                }
            }
        }
        if (found_k > 0) {
            GridSet gs; gs.valid = 1;
            int te_ok = 1;
            for (int pi = 0; pi < T->n_tr; pi++) gs.tr[pi] = T->tr_out[pi];
            W8PCellFeats *tcf = (W8PCellFeats *)calloc(1, sizeof(W8PCellFeats));
            if (tcf) {
                for (int pi = 0; pi < T->n_te && te_ok; pi++) {
                    const Grid *gi = &base->te[pi];
                    uint8_t bg = g_bg(gi, 0);
                    w8p_extract_cell_feats(gi, bg, tcf);
                    gs.te[pi] = *gi;
                    for (int k = 0; k < gi->h * gi->w; k++) {
                        if (!(scope_fg ? (gi->c[k] != bg) : (gi->c[k] == bg))) continue;
                        uint32_t mm = tcf->mask[k];
                        if (w8p_eval_lit(mm, best_l1) && w8p_eval_lit(mm, best_l2) && w8p_eval_lit(mm, best_l3)) {
                            uint8_t pc = w8p_eval_color(tcf, k, valid_cm);
                            if (pc >= 10) { te_ok = 0; break; }
                            gs.te[pi].c[k] = pc;
                        }
                    }
                }
                free(tcf);
            } else te_ok = 0;
            if (te_ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "w8p_cell(s%d,c%d,k%d,%d_%d)", scope_fg, valid_cm, found_k, best_l1, best_l2);
                int cost = (int)((8 + found_k * 3) * 1.25);
                check_and_record(T, &gs, cost, nm, 0, 0);
            }
        }
    }

    /* Also try 1-literal & 2-literal DISJUNCTION (l1 || l2) with single color (e.g. between_h_same || between_v_same) */
    if (T->n_sols == 0 && valid_cm >= 0 && n_pos >= 3 && n_neg >= 2 && now_ms() < dl) {
        /* A literal `l` can be part of a sound disjunction iff it has ZERO false positives on ALL neg cells! */
        int pure_lits[64], np = 0;
        for (int l = 0; l < 64; l++) {
            int fp = 0, tp = 0;
            for (int pi = 0; pi < T->n_tr && !fp; pi++) {
                const Grid *gi = &base->tr[pi], *go = &T->tr_out[pi];
                uint8_t bg = g_bg(gi, 0);
                for (int k = 0; k < gi->h * gi->w; k++) {
                    if (!(scope_fg ? (gi->c[k] != bg) : (gi->c[k] == bg))) continue;
                    if (w8p_eval_lit(tr_cf[pi].mask[k], l)) {
                        if (gi->c[k] == go->c[k]) { fp = 1; break; }
                        tp++;
                    }
                }
            }
            if (!fp && tp > 0) pure_lits[np++] = l;
        }
        int dl1 = -1, dl2 = -1;
        for (int i = 0; i < np && dl1 < 0; i++) {
            for (int j = i + 1; j < np && dl1 < 0; j++) {
                int miss = 0;
                for (int pi = 0; pi < T->n_tr && !miss; pi++) {
                    const Grid *gi = &base->tr[pi], *go = &T->tr_out[pi];
                    uint8_t bg = g_bg(gi, 0);
                    for (int k = 0; k < gi->h * gi->w; k++) {
                        if ((scope_fg ? (gi->c[k] != bg) : (gi->c[k] == bg)) && gi->c[k] != go->c[k]) {
                            uint32_t mm = tr_cf[pi].mask[k];
                            if (!w8p_eval_lit(mm, pure_lits[i]) && !w8p_eval_lit(mm, pure_lits[j])) { miss = 1; break; }
                        }
                    }
                }
                if (!miss) { dl1 = pure_lits[i]; dl2 = pure_lits[j]; }
            }
        }
        if (dl1 >= 0) {
            GridSet gs; gs.valid = 1; int te_ok = 1;
            for (int pi = 0; pi < T->n_tr; pi++) gs.tr[pi] = T->tr_out[pi];
            W8PCellFeats *tcf = (W8PCellFeats *)calloc(1, sizeof(W8PCellFeats));
            if (tcf) {
                for (int pi = 0; pi < T->n_te && te_ok; pi++) {
                    const Grid *gi = &base->te[pi];
                    uint8_t bg = g_bg(gi, 0);
                    w8p_extract_cell_feats(gi, bg, tcf);
                    gs.te[pi] = *gi;
                    for (int k = 0; k < gi->h * gi->w; k++) {
                        if (!(scope_fg ? (gi->c[k] != bg) : (gi->c[k] == bg))) continue;
                        uint32_t mm = tcf->mask[k];
                        if (w8p_eval_lit(mm, dl1) || w8p_eval_lit(mm, dl2)) {
                            uint8_t pc = w8p_eval_color(tcf, k, valid_cm);
                            if (pc >= 10) { te_ok = 0; break; }
                            gs.te[pi].c[k] = pc;
                        }
                    }
                }
                free(tcf);
            } else te_ok = 0;
            if (te_ok) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "w8p_disj(s%d,c%d,%d|%d)", scope_fg, valid_cm, dl1, dl2);
                check_and_record(T, &gs, (int)(14 * 1.25), nm, 0, 0);
            }
        }
    }

    /* Fixpoint-iterated pure cellular growth/shrink (1-lit rules with 0 FP on output, max 10 rounds!) */
    if (T->n_sols == 0 && valid_cm >= 0 && n_pos >= 4 && T->n_tr >= 2 && now_ms() < dl) {
        static const int growth_lits[12] = {0, 1, 2, 4, 5, 7, 9, 10, 15, 16, 17, 21};
        W8PCellFeats *tmp_cf = (W8PCellFeats *)calloc(1, sizeof(W8PCellFeats));
        if (tmp_cf) {
            for (int li = 0; li < 12 && T->n_sols == 0 && now_ms() < dl; li++) {
                int lit = growth_lits[li];
                /* Check 0 FP on initial step */
                int bad0 = 0, any0 = 0;
                for (int pi = 0; pi < T->n_tr && !bad0; pi++) {
                    const Grid *gi = &base->tr[pi], *go = &T->tr_out[pi];
                    uint8_t bg = g_bg(gi, 0);
                    for (int k = 0; k < gi->h * gi->w; k++) {
                        if (!(scope_fg ? (gi->c[k] != bg) : (gi->c[k] == bg))) continue;
                        if (w8p_eval_lit(tr_cf[pi].mask[k], lit)) {
                            any0 = 1;
                            if (go->c[k] == gi->c[k]) { bad0 = 1; break; }
                        }
                    }
                }
                if (bad0 || !any0) continue;
                GridSet cur = *base;
                int ok_all = 1;
                for (int pi = 0; pi < T->n_tr && ok_all; pi++) {
                    uint8_t bg = g_bg(&base->tr[pi], 0);
                    for (int rd = 0; rd < 10; rd++) {
                        w8p_extract_cell_feats(&cur.tr[pi], bg, tmp_cf);
                        Grid nxt = cur.tr[pi];
                        int chg = 0;
                        for (int k = 0; k < nxt.h * nxt.w; k++) {
                            if (!(scope_fg ? (cur.tr[pi].c[k] != bg) : (cur.tr[pi].c[k] == bg))) continue;
                            if (w8p_eval_lit(tmp_cf->mask[k], lit)) {
                                uint8_t pc = w8p_eval_color(tmp_cf, k, valid_cm);
                                if (pc < 10 && pc != cur.tr[pi].c[k]) { nxt.c[k] = pc; chg = 1; }
                            }
                        }
                        cur.tr[pi] = nxt;
                        if (!chg) break;
                    }
                    if (!g_eq(&cur.tr[pi], &T->tr_out[pi])) ok_all = 0;
                }
                if (!ok_all) continue;
                for (int pi = 0; pi < T->n_te; pi++) {
                    uint8_t bg = g_bg(&base->te[pi], 0);
                    for (int rd = 0; rd < 10; rd++) {
                        w8p_extract_cell_feats(&cur.te[pi], bg, tmp_cf);
                        Grid nxt = cur.te[pi];
                        int chg = 0;
                        for (int k = 0; k < nxt.h * nxt.w; k++) {
                            if (!(scope_fg ? (cur.te[pi].c[k] != bg) : (cur.te[pi].c[k] == bg))) continue;
                            if (w8p_eval_lit(tmp_cf->mask[k], lit)) {
                                uint8_t pc = w8p_eval_color(tmp_cf, k, valid_cm);
                                if (pc < 10 && pc != cur.te[pi].c[k]) { nxt.c[k] = pc; chg = 1; }
                            }
                        }
                        cur.te[pi] = nxt;
                        if (!chg) break;
                    }
                }
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "w8p_fix(s%d,c%d,l%d)", scope_fg, valid_cm, lit);
                check_and_record(T, &cur, (int)(12 * 1.25), nm, 0, 0);
            }
            free(tmp_cf);
        }
    }

    /* Multi-color independent 1-or-2-literal relational cell rules (2..3 added colors, zero overlap!) */
    if (T->n_sols == 0 && valid_cm < 0 && T->n_tr >= 2 && now_ms() < dl) {
        int oc_cnt[10] = {0}, ocs[10], n_oc = 0;
        for (int pi = 0; pi < T->n_tr; pi++) {
            const Grid *gi = &base->tr[pi], *go = &T->tr_out[pi];
            uint8_t bg = g_bg(gi, 0);
            for (int k = 0; k < gi->h * gi->w; k++) {
                if ((scope_fg ? (gi->c[k] != bg) : (gi->c[k] == bg)) && gi->c[k] != go->c[k]) {
                    uint8_t c = go->c[k];
                    if (c < 10) { if (oc_cnt[c] == 0) ocs[n_oc++] = c; oc_cnt[c]++; }
                }
            }
        }
        if (n_oc >= 2 && n_oc <= 3) {
            int rl1[3] = {-1, -1, -1}, rl2[3] = {-1, -1, -1}, all_ok = 1;
            for (int oi = 0; oi < n_oc && all_ok && now_ms() < dl; oi++) {
                int tc = ocs[oi];
                if (oc_cnt[tc] < 3) { all_ok = 0; break; }
                uint32_t ao = 0xFFFFFFFFu, az = 0xFFFFFFFFu;
                for (int pi = 0; pi < T->n_tr; pi++) {
                    const Grid *gi = &base->tr[pi], *go = &T->tr_out[pi];
                    uint8_t bg = g_bg(gi, 0);
                    for (int k = 0; k < gi->h * gi->w; k++) {
                        if ((scope_fg ? (gi->c[k] != bg) : (gi->c[k] == bg)) && gi->c[k] != go->c[k] && go->c[k] == (uint8_t)tc) {
                            ao &= tr_cf[pi].mask[k];
                            az &= ~tr_cf[pi].mask[k];
                        }
                    }
                }
                int clits[64], ncl = 0;
                for (int b = 0; b < 32; b++) {
                    if ((ao >> b) & 1u) clits[ncl++] = b;
                    if ((az >> b) & 1u) clits[ncl++] = 32 + b;
                }
                int got = 0;
                for (int i = 0; i < ncl && !got; i++) {
                    int l1 = clits[i], fp = 0;
                    for (int pi = 0; pi < T->n_tr && !fp; pi++) {
                        const Grid *gi = &base->tr[pi], *go = &T->tr_out[pi];
                        uint8_t bg = g_bg(gi, 0);
                        for (int k = 0; k < gi->h * gi->w; k++) {
                            if (!(scope_fg ? (gi->c[k] != bg) : (gi->c[k] == bg))) continue;
                            int is_pos = (gi->c[k] != go->c[k] && go->c[k] == (uint8_t)tc);
                            if (!is_pos && w8p_eval_lit(tr_cf[pi].mask[k], l1)) { fp = 1; break; }
                        }
                    }
                    if (!fp) { rl1[oi] = l1; rl2[oi] = -1; got = 1; }
                }
                for (int i = 0; i < ncl && !got && oc_cnt[tc] >= 4 && T->n_tr >= 3; i++) {
                    for (int j = i + 1; j < ncl && !got; j++) {
                        int l1 = clits[i], l2 = clits[j], fp = 0;
                        for (int pi = 0; pi < T->n_tr && !fp; pi++) {
                            const Grid *gi = &base->tr[pi], *go = &T->tr_out[pi];
                            uint8_t bg = g_bg(gi, 0);
                            for (int k = 0; k < gi->h * gi->w; k++) {
                                if (!(scope_fg ? (gi->c[k] != bg) : (gi->c[k] == bg))) continue;
                                int is_pos = (gi->c[k] != go->c[k] && go->c[k] == (uint8_t)tc);
                                uint32_t mm = tr_cf[pi].mask[k];
                                if (!is_pos && w8p_eval_lit(mm, l1) && w8p_eval_lit(mm, l2)) { fp = 1; break; }
                            }
                        }
                        if (!fp) { rl1[oi] = l1; rl2[oi] = l2; got = 1; }
                    }
                }
                if (!got) all_ok = 0;
            }
            if (all_ok) {
                GridSet gs; gs.valid = 1; int te_ok = 1;
                for (int pi = 0; pi < T->n_tr; pi++) gs.tr[pi] = T->tr_out[pi];
                W8PCellFeats *tcf = (W8PCellFeats *)calloc(1, sizeof(W8PCellFeats));
                if (tcf) {
                    for (int pi = 0; pi < T->n_te && te_ok; pi++) {
                        const Grid *gi = &base->te[pi];
                        uint8_t bg = g_bg(gi, 0);
                        w8p_extract_cell_feats(gi, bg, tcf);
                        gs.te[pi] = *gi;
                        for (int k = 0; k < gi->h * gi->w; k++) {
                            if (!(scope_fg ? (gi->c[k] != bg) : (gi->c[k] == bg))) continue;
                            uint32_t mm = tcf->mask[k];
                            int hits = 0, hcol = -1;
                            for (int oi = 0; oi < n_oc; oi++) {
                                if (w8p_eval_lit(mm, rl1[oi]) && w8p_eval_lit(mm, rl2[oi])) { hits++; hcol = ocs[oi]; }
                            }
                            if (hits > 1) { te_ok = 0; break; }
                            if (hits == 1) gs.te[pi].c[k] = (uint8_t)hcol;
                        }
                    }
                    free(tcf);
                } else te_ok = 0;
                if (te_ok) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "w8p_mc(s%d,n%d)", scope_fg, n_oc);
                    check_and_record(T, &gs, (int)((10 + n_oc * 4) * 1.25), nm, 0, 0);
                }
            }
        }
    }
    free(tr_cf);
}

/* W8-N: Floating-box multi-sprite panel algebra for const-output-size diff-dim tasks
 * (extracts all isolated objects whose bbox == (oh, ow) even without full divider bars!) */
static void w8_try_floating_panel_algebra(Task *T, const GridSet *base, double dl) {
    if (T->all_same_dim || !T->all_out_same || T->n_tr < 2 || now_ms() >= dl) return;
    int oh = T->out_h0, ow = T->out_w0;
    if (oh < 2 || ow < 2 || oh > 15 || ow > 15) return;
    for (int pm = 2; pm <= 3 && T->n_sols == 0; pm++) {
        for (int rmode = 0; rmode < 5 && T->n_sols == 0; rmode++) {
            /* 0=OR/overlay, 1=AND, 2=XOR, 3=majority, 4=unique odd-one-out */
            GridSet gs; gs.valid = 1;
            int ok_all = 1;
            for (int pass = 0; pass < 2 && ok_all; pass++) {
                int lim = (pass == 0) ? T->n_tr : T->n_te;
                for (int pi = 0; pi < lim && ok_all; pi++) {
                    const Grid *gi = (pass == 0) ? &base->tr[pi] : &base->te[pi];
                    Grid *go = (pass == 0) ? &gs.tr[pi] : &gs.te[pi];
                    uint8_t bg = g_bg(gi, 0);
                    ObjList ol;
                    extract_objects(gi, bg, pm, &ol);
                    Grid boxes[16];
                    int nb = 0;
                    for (int oi = 0; oi < ol.n && nb < 16; oi++) {
                        if (ol.o[oi].bh == oh && ol.o[oi].bw == ow) {
                            boxes[nb].h = oh; boxes[nb].w = ow;
                            for (int r = 0; r < oh; r++)
                                for (int c = 0; c < ow; c++)
                                    g_set(&boxes[nb], r, c, g_at(gi, ol.o[oi].r0 + r, ol.o[oi].c0 + c));
                            nb++;
                        }
                    }
                    if (nb < 2 || (rmode >= 3 && nb < 3)) { ok_all = 0; break; }
                    g_fill(go, oh, ow, bg);
                    if (rmode == 4) {
                        int odd = -1, n_odd = 0;
                        for (int a = 0; a < nb; a++) {
                            int eq = 0;
                            for (int b = 0; b < nb; b++) if (a != b && g_eq(&boxes[a], &boxes[b])) eq++;
                            if (eq == 0) { odd = a; n_odd++; }
                        }
                        if (n_odd != 1) { ok_all = 0; break; }
                        *go = boxes[odd];
                    } else {
                        for (int k = 0; k < oh * ow; k++) {
                            int fg = 0, last_c = bg, cnt[10] = {0};
                            for (int a = 0; a < nb; a++) {
                                uint8_t v = boxes[a].c[k];
                                cnt[v]++;
                                if (v != bg) { fg++; last_c = v; }
                            }
                            if (rmode == 0) go->c[k] = (fg > 0) ? (uint8_t)last_c : bg;
                            else if (rmode == 1) go->c[k] = (fg == nb) ? (uint8_t)last_c : bg;
                            else if (rmode == 2) go->c[k] = ((fg & 1) == 1) ? (uint8_t)last_c : bg;
                            else {
                                int bc = 0, bv = bg;
                                for (int c = 0; c < 10; c++) if (cnt[c] > bc) { bc = cnt[c]; bv = c; }
                                go->c[k] = (uint8_t)bv;
                            }
                        }
                    }
                }
            }
            if (ok_all) {
                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "w8n_fltpan(p%d,m%d)", pm, rmode);
                check_and_record(T, &gs, 11, nm, 1, 0);
            }
        }
    }
}

static int w8_obj_matches_pred(const ObjList *ol, int oi, int h, int w, int pred, int min_a, int max_a) {
    const Obj *o = &ol->o[oi];
    (void)h;
    (void)w;
    if (pred == 0) return o->area == min_a && min_a < max_a;
    if (pred == 1) return o->area == max_a && min_a < max_a;
    if (pred == 2) return o->is_square && o->bh >= 2;
    if (pred == 3) return !o->is_square;
    if (pred == 4) return o->touches_border;
    if (pred == 5) return !o->touches_border;
    return o->n_holes > 0;
}

static void w8_try_bidirectional_obj_relation_cegis(Task *T, const GridSet *base, double dl) {
    if (!T->all_same_dim || T->n_tr < 2 || now_ms() >= dl) return;
    /* Bidirectional CEGIS check: infer target color directly from training diffs where input != output */
    int cand_tgt[10] = {0};
    for (int i = 0; i < T->n_tr; i++) {
        const Grid *gi = &base->tr[i];
        const Grid *go = &T->tr_out[i];
        for (int k = 0; k < gi->h * gi->w; k++) {
            if (gi->c[k] != go->c[k]) cand_tgt[go->c[k]] = 1;
        }
    }
    for (int pm = 1; pm <= 2 && T->n_sols == 0 && now_ms() < dl; pm++) {
        for (int pred = 0; pred < 7 && T->n_sols == 0; pred++) {
            for (int tc = 0; tc < 10 && T->n_sols == 0; tc++) {
                if (!cand_tgt[tc]) continue;
                GridSet gs;
                gs.valid = 1;
                int ok_all = 1;
                int any_changed = 0;
                for (int pass = 0; pass < 2 && ok_all; pass++) {
                    int lim = (pass == 0) ? T->n_tr : T->n_te;
                    for (int pi = 0; pi < lim && ok_all; pi++) {
                        const Grid *gi = (pass == 0) ? &base->tr[pi] : &base->te[pi];
                        Grid *go = (pass == 0) ? &gs.tr[pi] : &gs.te[pi];
                        uint8_t bg = g_bg(gi, 0);
                        ObjList ol;
                        extract_objects(gi, bg, pm, &ol);
                        if (ol.n < 2) { ok_all = 0; break; }
                        int min_a = 1 << 30, max_a = -1;
                        for (int oi = 0; oi < ol.n; oi++) {
                            if (ol.o[oi].area < min_a) min_a = ol.o[oi].area;
                            if (ol.o[oi].area > max_a) max_a = ol.o[oi].area;
                        }
                        *go = *gi;
                        int matched_here = 0;
                        for (int oi = 0; oi < ol.n; oi++) {
                            if (!w8_obj_matches_pred(&ol, oi, gi->h, gi->w, pred, min_a, max_a)) continue;
                            matched_here++;
                            const Obj *o = &ol.o[oi];
                            for (int cj = 0; cj < o->cell_len; cj++) {
                                int k = ol.cells[o->cell_off + cj];
                                if (go->c[k] != (uint8_t)tc) any_changed = 1;
                                go->c[k] = (uint8_t)tc;
                            }
                        }
                        if (matched_here == 0) { ok_all = 0; break; }
                        if (pass == 0 && !g_eq(go, &T->tr_out[pi])) { ok_all = 0; break; }
                    }
                }
                if (ok_all && any_changed) {
                    char nm[NAME_STRIDE];
                    snprintf(nm, NAME_STRIDE, "w8n_objrel_cegis(pm%d,p%d,c%d)", pm, pred, tc);
                    check_and_record(T, &gs, 11, nm, 1, 0);
                }
            }
        }
    }
}

#ifdef __GNUC__
__attribute__((noinline))
#endif
static void try_wave8_island_multigraph_ea(Task *T, const GridSet *base, double dl) {
    if (now_ms() >= dl) return;
    w8_ensure_markov2();

    /* Phase 1: Exact deterministic object-multigraph + relational cellular + floating-panel solvers */
    w8_run_exact_multigraph_solvers(T, base, 0, "", dl);
    if (T->n_sols == 0 && now_ms() < dl) w8_try_relational_cellular_rules(T, base, dl);
    if (T->n_sols == 0 && now_ms() < dl) w8_try_floating_panel_algebra(T, base, dl);
    if (T->n_sols == 0 && now_ms() < dl) w8_try_bidirectional_obj_relation_cegis(T, base, dl);
    if (T->n_sols > 0 || now_ms() >= dl) return;

    /* Build task-grounded W8Atom catalog combining object-multigraph ops + top GraphTM unary/binary ops */
    W8Atom atoms[W8_MAX_ATOMS];
    int na = 0;
    int in_col_cnt[10] = {0}, new_col_cnt[10] = {0};
    for (int i = 0; i < T->n_tr; i++) {
        int si[10] = {0}, so[10] = {0};
        for (int k = 0; k < base->tr[i].h * base->tr[i].w; k++) si[base->tr[i].c[k]] = 1;
        for (int k = 0; k < T->tr_out[i].h * T->tr_out[i].w; k++) so[T->tr_out[i].c[k]] = 1;
        for (int c = 0; c < 10; c++) { if (si[c]) in_col_cnt[c]++; if (so[c] && !si[c]) new_col_cnt[c]++; }
    }
    uint8_t paint_c = 255;
    for (int c = 1; c < 10; c++) if (new_col_cnt[c] > 0) { paint_c = (uint8_t)c; break; }
    if (paint_c >= 10) for (int c = 1; c < 10; c++) if (in_col_cnt[c] == T->n_tr) { paint_c = (uint8_t)c; break; }
    if (paint_c >= 10) paint_c = 1;

    /* 1. Physics & multigraph object atoms */
    for (int d = 0; d < 4 && na < W8_MAX_ATOMS; d++) atoms[na++] = (W8Atom){2, -1, (int16_t)d, 0}; /* rigid slide all */
    for (int d = 0; d < 4 && na < W8_MAX_ATOMS; d++) atoms[na++] = (W8Atom){2, 0, (int16_t)d, 1};  /* slide dots w/ trail */
    for (int sc = 0; sc <= 1 && na < W8_MAX_ATOMS; sc++) atoms[na++] = (W8Atom){3, -1, (int16_t)sc, 0}; /* magnet */
    for (int sc = 0; sc <= 1 && na < W8_MAX_ATOMS; sc++) atoms[na++] = (W8Atom){3, 0, (int16_t)sc, 1};  /* magnet dots trail */
    atoms[na++] = (W8Atom){4, -1, 5, 0};              /* fill_bbox */
    atoms[na++] = (W8Atom){4, -1, 6, 0};              /* hollow4 */
    atoms[na++] = (W8Atom){4, -1, 7, (int16_t)paint_c}; /* outline4 */
    atoms[na++] = (W8Atom){4, -1, 8, (int16_t)paint_c}; /* outline8 */
    atoms[na++] = (W8Atom){4, -1, 9, (int16_t)paint_c}; /* fill_holes */
    atoms[na++] = (W8Atom){4, -1, 3, 0};              /* local flip_h */
    atoms[na++] = (W8Atom){4, -1, 4, 0};              /* local flip_v */
    atoms[na++] = (W8Atom){4, -1, 1, 0};              /* local rot180 */
    atoms[na++] = (W8Atom){5, 0, 0, 0};               /* indicator ray */
    atoms[na++] = (W8Atom){5, 1, 0, 0};               /* rev indicator ray */
    atoms[na++] = (W8Atom){6, 0, 0, 255};             /* connect objects H/V */
    atoms[na++] = (W8Atom){6, 1, 1, 255};             /* connect same-col */
    atoms[na++] = (W8Atom){7, 0, 0, 0};               /* seed cavity fill */
    atoms[na++] = (W8Atom){8, 3, 1, 255};             /* collinear H+V stop_obs */
    atoms[na++] = (W8Atom){8, 3, 0, 255};             /* collinear H+V no-stop */
    atoms[na++] = (W8Atom){8, 12, 1, 255};            /* collinear diag stop_obs */
    atoms[na++] = (W8Atom){8, 15, 1, 255};            /* collinear 8-dir stop_obs */
    atoms[na++] = (W8Atom){9, 0, 0, 0};               /* jigsaw exact */
    atoms[na++] = (W8Atom){9, 1, 0, 0};               /* jigsaw d4 */
    atoms[na++] = (W8Atom){10, 0, 0, 255};            /* contact infect 4-adj */
    atoms[na++] = (W8Atom){10, 2, 0, 255};            /* contact infect 4-adj fixpt */
    atoms[na++] = (W8Atom){10, 1, 1, 255};            /* contact infect 8-adj del dot */
    atoms[na++] = (W8Atom){12, 0, 0, 0};              /* interior gets frame color */
    atoms[na++] = (W8Atom){12, 1, 0, 0};              /* frame gets interior color */
    atoms[na++] = (W8Atom){12, 2, 0, 0};              /* cavity gets frame color */
    atoms[na++] = (W8Atom){13, 255, 255, 0};          /* BFS shortest path */
    atoms[na++] = (W8Atom){14, 0, 255, 0};            /* reflect bar copy */
    atoms[na++] = (W8Atom){14, 1, 255, 0};            /* reflect bar move */
    if (T->all_same_dim) {
        atoms[na++] = (W8Atom){15, 1, 0, 0};          /* divider cell fill */
        for (int bid = 0; bid < NUM_BIN_OPS && na < W8_MAX_ATOMS; bid++)
            atoms[na++] = (W8Atom){1, (int16_t)bid, 0, 0};
    }
    /* Per-shared-color rigid slide + shape ref recolor (up to 2 shared fg colors) */
    int added_sc = 0;
    uint8_t bg0 = g_bg(&base->tr[0], 0);
    for (int c = 0; c < 10 && added_sc < 2 && na + 6 < W8_MAX_ATOMS; c++) {
        if ((uint8_t)c == bg0 || in_col_cnt[c] < T->n_tr) continue;
        atoms[na++] = (W8Atom){11, 0, (int16_t)c, 0};
        atoms[na++] = (W8Atom){11, 1, (int16_t)c, 0};
        atoms[na++] = (W8Atom){2, (int16_t)(64 + c), 1, 0}; /* color c slide down */
        atoms[na++] = (W8Atom){2, (int16_t)(64 + c), 3, 0}; /* color c slide right */
        atoms[na++] = (W8Atom){10, 2, 0, (int16_t)c};       /* infect from color c */
        added_sc++;
    }
    /* Fill remaining slots with top GraphTM base unary ops */
    int ord_u[NUM_BASE_OPS];
    compute_graphtm_op_order(T, -1, ord_u);
    for (int oi = 0; oi < NUM_BASE_OPS && na < W8_MAX_ATOMS; oi++) {
        int op = ord_u[oi];
        if (op == 0) continue;
        atoms[na++] = (W8Atom){0, (int16_t)op, 0, 0};
    }

    /* Heap-allocate 6 islands + local hindsight Markov table + dedup table */
    W8Indiv *isl = (W8Indiv *)calloc((size_t)(W8_ISLANDS * W8_POP), sizeof(W8Indiv));
    uint32_t *local_m2 = (uint32_t *)calloc(W8_MARKOV_BUCKETS, sizeof(uint32_t));
    uint64_t *seen = (uint64_t *)calloc(SEEN_HT_CAP, sizeof(uint64_t));
    if (!isl || !local_m2 || !seen) { free(isl); free(local_m2); free(seen); return; }

    int icnt[W8_ISLANDS] = {0};
    uint64_t h0 = gs_hash_train(base, T->n_tr);
    seen_ht_insert(seen, h0);
    int base_ham = score_gridset(T, base);
    uint64_t rng = h0 ^ 0x94d049bb133111ebULL;
    if (rng == 0) rng = 0x123456789abcdefULL;

    /* Seed all 6 islands with depth-1 atom applications that genuinely mutate the grid */
    for (int ai = 0; ai < na && T->n_sols == 0 && now_ms() < dl; ai++) {
        GridSet gs;
        if (!w8_apply_atom(T, base, base, &atoms[ai], &gs)) continue;
        uint64_t hv = gs_hash_train(&gs, T->n_tr);
        if (!seen_ht_insert(seen, hv)) continue;
        char nm[NAME_STRIDE];
        snprintf(nm, NAME_STRIDE, "w8a%d(k%d,%d)", ai, atoms[ai].kind, atoms[ai].a);
        int cost = (int)(12 * 1.25);
        if (check_and_record(T, &gs, cost, nm, 1, 0)) {
            uint8_t g1[1] = {(uint8_t)ai};
            w8_boost_trace(g1, 1, 12u, NULL);
            break;
        }
        int ham = score_gridset(T, &gs);
        if (ham < base_ham) {
            uint8_t g1[1] = {(uint8_t)ai};
            w8_boost_trace(g1, 1, 6u, local_m2);
        }
        for (int k = 0; k < W8_ISLANDS; k++) {
            W8Indiv ind;
            ind.gs = gs; ind.hash = hv; ind.ham = ham;
            ind.gene[0] = (uint8_t)ai; ind.glen = 1;
            ind.fit = w8_island_fitness(T, &gs, 1, k);
            w8_pop_insert(&isl[k * W8_POP], &icnt[k], W8_POP, &ind);
        }
    }

    /* Co-evolutionary generations: extend/mutate/crossover/shrink chains up to len 8! */
    int max_len_allowed = (T->n_tr >= 3) ? W8_MAX_GENE : 5;
    double ea_dl = now_ms() + 170.0;
    if (ea_dl > dl) ea_dl = dl;
    for (int gen = 0; gen < 60 && T->n_sols == 0 && now_ms() < ea_dl; gen++) {
        for (int k = 0; k < W8_ISLANDS && T->n_sols == 0 && now_ms() < ea_dl; k++) {
            W8Indiv *pop = &isl[k * W8_POP];
            int n_p = icnt[k];
            if (n_p == 0) continue;
            int trials = (k == 5) ? 14 : 11;
            for (int tr = 0; tr < trials && T->n_sols == 0 && now_ms() < ea_dl; tr++) {
                /* Tournament parent selection (bias toward top elites) */
                int pa_i = (int)(xorshift64_step(&rng) % (uint64_t)n_p);
                int pa_j = (int)(xorshift64_step(&rng) % (uint64_t)n_p);
                if (pa_j < pa_i) pa_i = pa_j;
                const W8Indiv *pa = &pop[pa_i];

                uint8_t cg[W8_MAX_GENE];
                int cl = 0;
                GridSet cur_gs;
                int fast_append = 0;
                uint64_t rmode = xorshift64_step(&rng) % 10u;

                if (rmode < 5u && pa->glen < max_len_allowed) {
                    /* 2nd-order Markov-guided sequential append (1 or 2 steps, avoids re-running prefix!) */
                    cl = pa->glen;
                    memcpy(cg, pa->gene, (size_t)cl);
                    int p2 = (cl >= 2) ? (int)cg[cl - 2] : -2;
                    int p1 = (cl >= 1) ? (int)cg[cl - 1] : -1;
                    int nxt_a = w8_sample_op_markov2(na, p2, p1, local_m2, &rng);
                    if (p1 >= 0 && nxt_a == p1 && atoms[nxt_a].kind == 1) continue;
                    if (!w8_apply_atom(T, base, &pa->gs, &atoms[nxt_a], &cur_gs)) continue;
                    cg[cl++] = (uint8_t)nxt_a;
                    if (rmode == 0u && cl < max_len_allowed) {
                        int nxt_b = w8_sample_op_markov2(na, p1, nxt_a, local_m2, &rng);
                        GridSet g2;
                        if (!(nxt_b == nxt_a && atoms[nxt_b].kind == 1) && w8_apply_atom(T, base, &cur_gs, &atoms[nxt_b], &g2)) {
                            cur_gs = g2;
                            cg[cl++] = (uint8_t)nxt_b;
                        }
                    }
                    fast_append = 1;
                } else if (rmode < 8u && n_p >= 2) {
                    /* 1-point gene crossover (intra- or cross-island) */
                    int src_k = (rmode == 7u) ? ((k + 1 + (int)(xorshift64_step(&rng) % (W8_ISLANDS - 1))) % W8_ISLANDS) : k;
                    if (icnt[src_k] == 0) src_k = k;
                    const W8Indiv *pb = &isl[src_k * W8_POP + (int)(xorshift64_step(&rng) % (uint64_t)icnt[src_k])];
                    int cut_a = 1 + (int)(xorshift64_step(&rng) % (uint64_t)pa->glen);
                    int st_b = (int)(xorshift64_step(&rng) % (uint64_t)pb->glen);
                    for (int u = 0; u < cut_a && cl < max_len_allowed; u++) cg[cl++] = pa->gene[u];
                    for (int u = st_b; u < pb->glen && cl < max_len_allowed; u++) cg[cl++] = pb->gene[u];
                } else if (rmode == 8u && pa->glen >= 1) {
                    /* Markov-guided point mutation */
                    cl = pa->glen;
                    memcpy(cg, pa->gene, (size_t)cl);
                    int mp = (int)(xorshift64_step(&rng) % (uint64_t)cl);
                    int p2 = (mp >= 2) ? (int)cg[mp - 2] : -2;
                    int p1 = (mp >= 1) ? (int)cg[mp - 1] : -1;
                    cg[mp] = (uint8_t)w8_sample_op_markov2(na, p2, p1, local_m2, &rng);
                } else if (pa->glen >= 3) {
                    /* MDL deletion / shrink operator (Elon's law inside EA!) */
                    int drop = (int)(xorshift64_step(&rng) % (uint64_t)pa->glen);
                    for (int u = 0; u < pa->glen; u++) if (u != drop) cg[cl++] = pa->gene[u];
                } else {
                    continue;
                }
                if (cl <= 1) continue;
                /* Reject degenerate duplicate binary-with-base combine inside short chains */
                int deg = 0, n_bin_base = 0;
                for (int u = 0; u < cl; u++) {
                    if (atoms[cg[u]].kind == 1) {
                        n_bin_base++;
                        if (u > 0 && cg[u] == cg[u - 1]) { deg = 1; break; }
                    }
                }
                if (deg || (cl <= 3 && n_bin_base >= 2)) continue;
                if (!fast_append) {
                    GridSet tmp = *base, nxt;
                    int ok = 1;
                    for (int u = 0; u < cl; u++) {
                        if (!w8_apply_atom(T, base, &tmp, &atoms[cg[u]], &nxt)) { ok = 0; break; }
                        tmp = nxt;
                    }
                    if (!ok) continue;
                    cur_gs = tmp;
                }
                uint64_t hv = gs_hash_train(&cur_gs, T->n_tr);
                if (!seen_ht_insert(seen, hv)) continue;

                char nm[NAME_STRIDE];
                snprintf(nm, NAME_STRIDE, "w8ea_i%d_l%d(%d_%d_%d)", k, cl, cg[0], cg[1], cl > 2 ? cg[2] : 0);
                /* Strict MDL lambda >= 1.25 cost + conservative anti-overfit gate */
                int mdl_cost = (int)((8 + cl * 6) * 1.25);
                int allow_cm = (cl <= 3) ? 1 : 0;
                if (check_and_record(T, &cur_gs, mdl_cost, nm, allow_cm, 0)) {
                    w8_boost_trace(cg, cl, 16u, NULL);
                    break;
                }
                int ham = score_gridset(T, &cur_gs);
                int fit = w8_island_fitness(T, &cur_gs, cl, k);

                /* Hindsight trace boost on strict improvement! */
                if (fit < pa->fit || ham < pa->ham) {
                    w8_boost_trace(cg, cl, (ham < pa->ham ? 8u : 4u), local_m2);
                }

                /* High-value mask-exact or near-miss finisher (strictly gated: zero unseen keys!) */
                if (T->all_same_dim && cl <= 3 && ham <= 180) {
                    char pfx[64];
                    snprintf(pfx, 64, "w8i%dl%d|", k, cl);
                    w8_try_obj_prop_colormap(T, &cur_gs, mdl_cost, pfx);
                    if (T->n_sols > 0) { w8_boost_trace(cg, cl, 16u, NULL); break; }
                }
                if (fit < pop[n_p - 1].fit || n_p < W8_POP) {
                    W8Indiv ni;
                    ni.gs = cur_gs; ni.hash = hv; ni.fit = fit; ni.ham = ham;
                    memcpy(ni.gene, cg, (size_t)cl); ni.glen = (uint8_t)cl;
                    w8_pop_insert(pop, &icnt[k], W8_POP, &ni);
                    n_p = icnt[k];
                }
            }
        }
        /* Ring migration every 2 generations: top-2 elites migrate i -> (i+1)%6 */
        if ((gen & 1) == 1 && T->n_sols == 0) {
            for (int k = 0; k < W8_ISLANDS; k++) {
                int dst = (k + 1) % W8_ISLANDS;
                int nmig = icnt[k] < 2 ? icnt[k] : 2;
                for (int m = 0; m < nmig; m++) {
                    W8Indiv mig = isl[k * W8_POP + m];
                    mig.fit = w8_island_fitness(T, &mig.gs, mig.glen, dst);
                    w8_pop_insert(&isl[dst * W8_POP], &icnt[dst], W8_POP, &mig);
                }
            }
        }
    }

    /* Post-EA 2-stage composition on best Island-0 elite if still unsolved */
    if (T->n_sols == 0 && icnt[0] > 0 && isl[0].ham < base_ham && isl[0].glen <= 4 && now_ms() < dl) {
        char pfx[48];
        snprintf(pfx, 48, "w8e0_l%d|", isl[0].glen);
        w8_run_exact_multigraph_solvers(T, &isl[0].gs, (int)((8 + isl[0].glen * 6) * 1.25), pfx, dl);
        if (T->n_sols == 0 && T->n_tr >= 3 && now_ms() < dl) {
            w8_try_relational_cellular_rules(T, &isl[0].gs, dl);
        }
    }

    free(seen);
    free(local_m2);
    free(isl);
}

int arc_fs_solve_task(
    int n_train,
    const int *tr_in_h, const int *tr_in_w, const uint8_t *tr_in_data,
    const int *tr_out_h, const int *tr_out_w, const uint8_t *tr_out_data,
    int n_test,
    const int *te_in_h, const int *te_in_w, const uint8_t *te_in_data,
    int *te_out_h, int *te_out_w, uint8_t *te_out_data,
    int *out_costs, char *out_names,
    int budget_ms
) {
    if (n_train <= 0 || n_train > MAX_PAIRS || n_test <= 0 || n_test > MAX_TEST) return 0;
    Task *T = (Task *)calloc(1, sizeof(Task));
    if (!T) return 0;
    T->n_tr = n_train;
    T->n_te = n_test;
    T->all_same_dim = 1;
    T->all_out_same = 1;
    T->deadline_ms = now_ms() + (budget_ms > 0 ? (double)budget_ms : 600.0);

    GridSet base;
    base.valid = 1;
    for (int i = 0; i < n_train; i++) {
        T->tr_in[i].h = tr_in_h[i]; T->tr_in[i].w = tr_in_w[i];
        T->tr_out[i].h = tr_out_h[i]; T->tr_out[i].w = tr_out_w[i];
        if (!g_valid(&T->tr_in[i]) || !g_valid(&T->tr_out[i])) { free(T); return 0; }
        memcpy(T->tr_in[i].c, tr_in_data + i * MAX_CELLS, (size_t)(T->tr_in[i].h * T->tr_in[i].w));
        memcpy(T->tr_out[i].c, tr_out_data + i * MAX_CELLS, (size_t)(T->tr_out[i].h * T->tr_out[i].w));
        base.tr[i] = T->tr_in[i];
        if (T->tr_in[i].h != T->tr_out[i].h || T->tr_in[i].w != T->tr_out[i].w) T->all_same_dim = 0;
        if (i == 0) { T->out_h0 = T->tr_out[0].h; T->out_w0 = T->tr_out[0].w; }
        else if (T->tr_out[i].h != T->out_h0 || T->tr_out[i].w != T->out_w0) T->all_out_same = 0;
    }
    for (int i = 0; i < n_test; i++) {
        T->te_in[i].h = te_in_h[i]; T->te_in[i].w = te_in_w[i];
        if (!g_valid(&T->te_in[i])) { free(T); return 0; }
        memcpy(T->te_in[i].c, te_in_data + i * MAX_CELLS, (size_t)(T->te_in[i].h * T->te_in[i].w));
        base.te[i] = T->te_in[i];
    }

    /* Stage 0: Identity + D4 + exact color map */
    check_and_record(T, &base, 2, "id", 1, 1);

    /* Stage 1: Direct inductive families (object multigraph, cavities, CA, flood, panels, sym/periodic, scaling) */
    if (T->all_same_dim) {
        try_obj_recolor_and_rel(T, &base, 0, "");
        try_compact_ca(T, &base, 0, "");
        /* Cavity fill / connect / outline with each target color present in train output */
        int out_cols[10] = {0};
        for (int i = 0; i < T->n_tr; i++)
            for (int k = 0; k < T->tr_out[i].h * T->tr_out[i].w; k++) out_cols[T->tr_out[i].c[k]] = 1;
        for (int col = 0; col < 10; col++) {
            if (!out_cols[col]) continue;
            GridSet gs; gs.valid = 1;
            for (int i = 0; i < T->n_tr; i++) op_fill_cavities(&base.tr[i], &gs.tr[i], g_bg(&base.tr[i], 0), col);
            for (int i = 0; i < T->n_te; i++) op_fill_cavities(&base.te[i], &gs.te[i], g_bg(&base.te[i], 0), col);
            char nm[64]; snprintf(nm, 64, "fill_cav(%d)", col); check_and_record(T, &gs, 7, nm, 0, 0);
            for (int mk = 0; mk < 5; mk++) {
                for (int i = 0; i < T->n_tr; i++) op_morph(&base.tr[i], &gs.tr[i], g_bg(&base.tr[i], 0), mk, col);
                for (int i = 0; i < T->n_te; i++) op_morph(&base.te[i], &gs.te[i], g_bg(&base.te[i], 0), mk, col);
                snprintf(nm, 64, "morph(%d,%d)", mk, col); check_and_record(T, &gs, 8, nm, 0, 0);
            }
            for (int cm = 0; cm < 4; cm++) {
                for (int i = 0; i < T->n_tr; i++) op_connect_same_color(&base.tr[i], &gs.tr[i], g_bg(&base.tr[i], 0), cm, col);
                for (int i = 0; i < T->n_te; i++) op_connect_same_color(&base.te[i], &gs.te[i], g_bg(&base.te[i], 0), cm, col);
                snprintf(nm, 64, "conn(%d,%d)", cm, col); check_and_record(T, &gs, 9, nm, 0, 0);
            }
            /* Pixel gravity with fixed wall color `col` */
            for (int dir = 0; dir < 4; dir++) {
                for (int i = 0; i < T->n_tr; i++) op_pixel_gravity(&base.tr[i], &gs.tr[i], g_bg(&base.tr[i], 0), dir, col);
                for (int i = 0; i < T->n_te; i++) op_pixel_gravity(&base.te[i], &gs.te[i], g_bg(&base.te[i], 0), dir, col);
                snprintf(nm, 64, "pgrav_wall(d%d,w%d)", dir, col); check_and_record(T, &gs, 9, nm, 0, 0);
            }
            /* Crosshair / ray shoot for specific source color */
            static const int masks[4] = {0x0C, 0x03, 0x0F, 0xF0};
            for (int mi = 0; mi < 4; mi++) {
                for (int i = 0; i < T->n_tr; i++) op_shoot_rays(&base.tr[i], &gs.tr[i], g_bg(&base.tr[i], 0), masks[mi], col, col, 0);
                for (int i = 0; i < T->n_te; i++) op_shoot_rays(&base.te[i], &gs.te[i], g_bg(&base.te[i], 0), masks[mi], col, col, 0);
                snprintf(nm, 64, "ray_c(m%d,c%d)", mi, col); check_and_record(T, &gs, 9, nm, 0, 0);
            }
        }
    }
    try_special_families(T, &base);

    /* Stage 2 (Wave 6): O(1)-OE Depth-1..6 GraphTM-prioritized Beam + Binary Combinators
     * + Strict Anti-Overfit Residual Finishing + Evolutionary Crossover/Mutation */
    if (now_ms() < T->deadline_ms && (T->n_sols < 2 || T->sol_cost[0] > 10)) {
        double w6_dl = now_ms() + 180.0;
        if (w6_dl > T->deadline_ms) w6_dl = T->deadline_ms;
        uint64_t *seen_ht = (uint64_t *)calloc(SEEN_HT_CAP, sizeof(uint64_t));
        BeamNode *cur_beam = (BeamNode *)calloc(BEAM_CAP + 1, sizeof(BeamNode));
        BeamNode *nxt_beam = (BeamNode *)calloc(BEAM_CAP + 1, sizeof(BeamNode));
        BeamNode *elites = (BeamNode *)calloc(24, sizeof(BeamNode));
        int n_cur = 0, n_elites = 0;
        if (seen_ht && cur_beam && nxt_beam && elites) {
            uint64_t h0 = gs_hash_train(&base, T->n_tr);
            seen_ht_insert(seen_ht, h0);
            int op_ord[NUM_BASE_OPS];
            compute_graphtm_op_order(T, -1, op_ord);

            /* Depth 1: evaluate ALL 95 non-id base ops in GraphTM priority order */
            for (int oi = 0; oi < NUM_BASE_OPS; oi++) {
                int op = op_ord[oi];
                if (op == 0) continue;
                if (now_ms() >= w6_dl) break;
                GridSet gs;
                if (!apply_unary_gs(T, &base, &gs, op)) continue;
                uint64_t hv = gs_hash_train(&gs, T->n_tr);
                if (!seen_ht_insert(seen_ht, hv)) continue;
                char nm[64]; snprintf(nm, 64, "op%d", op);
                check_and_record(T, &gs, 6, nm, 1, 1);
                if (T->all_same_dim) {
                    try_residual_pair_lut(T, &gs, &base, 6, nm);
                }
                int sc = score_gridset(T, &gs);
                BeamNode bn;
                bn.gs = gs; bn.hash = hv; bn.score = sc; bn.cost = 6;
                bn.gene[0] = (uint8_t)op; bn.glen = 1;
                snprintf(bn.name, 64, "op%d", op);
                /* Keep up to top-2 D4 ops plus all structural ops for diverse depth-2+ compositions */
                if (op >= 8 || sc < 420) {
                    beam_insert_sorted(cur_beam, &n_cur, BEAM_CAP, &bn);
                    beam_insert_sorted(elites, &n_elites, 20, &bn);
                }
                /* Also test fast depth-1 binary combine with base (e.g. shift+overlay, dilate-base) */
                if (op >= 17 && T->all_same_dim && sc < 520) {
                    for (int bid = 0; bid < NUM_BIN_OPS; bid++) {
                        GridSet gb;
                        if (!apply_bin_gs(T, &gs, &base, &gb, bid)) continue;
                        uint64_t hvb = gs_hash_train(&gb, T->n_tr);
                        if (!seen_ht_insert(seen_ht, hvb)) continue;
                        char nmb[64]; snprintf(nmb, 64, "op%d|b%d", op, bid);
                        check_and_record(T, &gb, 10, nmb, 1, 1);
                        int scb = score_gridset(T, &gb);
                        if (scb < sc) {
                            BeamNode bnb;
                            bnb.gs = gb; bnb.hash = hvb; bnb.score = scb; bnb.cost = 10;
                            bnb.gene[0] = (uint8_t)op; bnb.gene[1] = (uint8_t)(128 + bid); bnb.glen = 2;
                            snprintf(bnb.name, 64, "op%d|b%d", op, bid);
                            beam_insert_sorted(cur_beam, &n_cur, BEAM_CAP, &bnb);
                            beam_insert_sorted(elites, &n_elites, 20, &bnb);
                        }
                    }
                }
            }

            /* Depths 2..6: GraphTM-guided progressive-narrowing beam with inductive finishers */
            static const int exp_caps[5] = {24, 14, 10, 8, 6};
            static const int op_caps[5]  = {72, 44, 30, 24, 20};
            static const int nxt_caps[5] = {28, 18, 12, 10, 8};
            for (int depth = 2; depth <= 6; depth++) {
                if (now_ms() >= w6_dl) break;
                if (depth == 2 && T->n_sols >= 2 && T->sol_cost[0] <= 12) break;
                if (depth >= 3 && T->n_sols > 0) break;
                int d_idx = depth - 2;
                int n_nxt = 0;
                int lim_b = n_cur < exp_caps[d_idx] ? n_cur : exp_caps[d_idx];
                int lim_o = op_caps[d_idx];
                int cap_n = nxt_caps[d_idx];
                for (int bi = 0; bi < lim_b; bi++) {
                    if (now_ms() >= w6_dl) break;
                    if (depth >= 3 && T->n_sols > 0) break;
                    const BeamNode *bn = &cur_beam[bi];
                    if (bn->glen >= 7) continue;
                    /* Run exact object/CA/pair-LUT inductive finishers on strong near-miss states */
                    if (depth == 2 && bn->score < 400) {
                        char pfx[72]; snprintf(pfx, 72, "%s|", bn->name);
                        try_obj_recolor_and_rel(T, &bn->gs, bn->cost, pfx);
                        try_compact_ca(T, &bn->gs, bn->cost, pfx);
                        if (T->all_same_dim && bi < 10 && bn->glen <= 2) {
                            try_residual_pair_lut(T, &bn->gs, &base, bn->cost, bn->name);
                        }
                    } else if (depth >= 3 && bi < 8 && bn->score < 280 && bn->glen <= 3) {
                        char pfx[72]; snprintf(pfx, 72, "%s|", bn->name);
                        try_obj_recolor_and_rel(T, &bn->gs, bn->cost, pfx);
                        if (T->all_same_dim && (T->n_tr >= 3 || bn->glen <= 2)) {
                            try_residual_pair_lut(T, &bn->gs, &base, bn->cost, bn->name);
                        }
                    }
                    int last_op = (bn->glen > 0 && bn->gene[bn->glen - 1] < NUM_BASE_OPS) ? (int)bn->gene[bn->glen - 1] : -1;
                    int ord_d[NUM_BASE_OPS];
                    compute_graphtm_op_order(T, last_op, ord_d);
                    for (int oi = 0; oi < lim_o; oi++) {
                        int op2 = ord_d[oi];
                        if (op2 == 0) continue;
                        if (op2 == last_op && (op2 < 66 || op2 > 73)) continue; /* skip idempotent repeat except shifts/rolls */
                        if (now_ms() >= w6_dl) break;
                        GridSet gs2;
                        if (!apply_unary_gs(T, &bn->gs, &gs2, op2)) continue;
                        uint64_t hv = gs_hash_train(&gs2, T->n_tr);
                        if (!seen_ht_insert(seen_ht, hv)) continue;
                        char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "%.52s|op%d", bn->name, op2);
                        int ncost = bn->cost + 6;
                        check_and_record(T, &gs2, ncost, nm, 1, (depth <= 3));
                        int sc2 = score_gridset(T, &gs2);
                        if (T->all_same_dim && sc2 <= 240 && depth <= 4) {
                            try_residual_pair_lut(T, &gs2, &base, ncost, nm);
                        }
                        /* Strictly improving or near-plateau (for bridges like rot->op->rot_inv) */
                        int margin = (depth == 2) ? 120 : ((depth == 3) ? 45 : 15);
                        if (sc2 < bn->score + margin) {
                            BeamNode nb;
                            nb.gs = gs2; nb.hash = hv; nb.score = sc2; nb.cost = ncost;
                            memcpy(nb.gene, bn->gene, bn->glen);
                            nb.gene[bn->glen] = (uint8_t)op2;
                            nb.glen = (uint8_t)(bn->glen + 1);
                            snprintf(nb.name, 64, "%.52s|op%d", bn->name, op2);
                            beam_insert_sorted(nxt_beam, &n_nxt, cap_n, &nb);
                            beam_insert_sorted(elites, &n_elites, 20, &nb);
                        }
                    }
                    /* Binary combine with original base on same-dim states */
                    if (T->all_same_dim && bi < 8) {
                        for (int bid = 0; bid < NUM_BIN_OPS; bid++) {
                            GridSet gb;
                            if (!apply_bin_gs(T, &bn->gs, &base, &gb, bid)) continue;
                            uint64_t hvb = gs_hash_train(&gb, T->n_tr);
                            if (!seen_ht_insert(seen_ht, hvb)) continue;
                            char nmb[NAME_STRIDE]; snprintf(nmb, NAME_STRIDE, "%.52s|b%d", bn->name, bid);
                            int ncost = bn->cost + 5;
                            check_and_record(T, &gb, ncost, nmb, 1, 0);
                            int scb = score_gridset(T, &gb);
                            if (scb < bn->score) {
                                BeamNode nb;
                                nb.gs = gb; nb.hash = hvb; nb.score = scb; nb.cost = ncost;
                                memcpy(nb.gene, bn->gene, bn->glen);
                                nb.gene[bn->glen] = (uint8_t)(128 + bid);
                                nb.glen = (uint8_t)(bn->glen + 1);
                                snprintf(nb.name, 64, "%.52s|b%d", bn->name, bid);
                                beam_insert_sorted(nxt_beam, &n_nxt, cap_n, &nb);
                                beam_insert_sorted(elites, &n_elites, 20, &nb);
                            }
                        }
                    }
                }
                if (n_nxt == 0) break;
                memcpy(cur_beam, nxt_beam, (size_t)n_nxt * sizeof(BeamNode));
                n_cur = n_nxt;
            }

            /* Evolutionary phase (only if still unsolved): binary elite-elite combine + crossover/mutation */
            if (T->n_sols == 0 && n_elites >= 2 && now_ms() < w6_dl) {
                /* Direct pairwise binary combine of top-8 elites (AlexNot-style DAG recombination!) */
                int pe = n_elites < 8 ? n_elites : 8;
                for (int i = 0; i < pe && T->n_sols == 0; i++) {
                    for (int j = i + 1; j < pe && T->n_sols == 0; j++) {
                        if (now_ms() >= w6_dl) break;
                        /* Strict MDL cap on combined DAG size to prevent small-sample overfit */
                        int comb_len = (int)elites[i].glen + (int)elites[j].glen;
                        if (comb_len > 5) continue;
                        if (T->n_tr < 3 && comb_len > 4) continue;
                        for (int bid = 0; bid < NUM_BIN_OPS && T->n_sols == 0; bid++) {
                            GridSet gc;
                            if (!apply_bin_gs(T, &elites[i].gs, &elites[j].gs, &gc, bid)) continue;
                            uint64_t hvc = gs_hash_train(&gc, T->n_tr);
                            if (!seen_ht_insert(seen_ht, hvc)) continue;
                            char nmc[NAME_STRIDE];
                            snprintf(nmc, NAME_STRIDE, "ea_bin(%d,%.28s,%.28s)", bid, elites[i].name, elites[j].name);
                            check_and_record(T, &gc, elites[i].cost + elites[j].cost + 4, nmc, 1, 0);
                            if (T->all_same_dim && T->n_sols == 0 && comb_len <= 3 && T->n_tr >= 3 && score_gridset(T, &gc) <= 220) {
                                try_residual_pair_lut(T, &gc, &base, elites[i].cost + elites[j].cost + 6, nmc);
                            }
                        }
                    }
                }
                /* Deterministic xorshift64 gene crossover & point mutation (up to 180 trials) */
                uint64_t rng = h0 ^ 0xd1b54a32d192ed03ULL;
                if (rng == 0) rng = 1ULL;
                for (int it = 0; it < 180 && T->n_sols == 0; it++) {
                    if (now_ms() >= w6_dl) break;
                    const BeamNode *pa = &elites[xorshift64_step(&rng) % (uint64_t)n_elites];
                    const BeamNode *pb = &elites[xorshift64_step(&rng) % (uint64_t)n_elites];
                    uint8_t cg[8];
                    int cl = 0;
                    int mode = (int)(xorshift64_step(&rng) % 3u);
                    if (mode == 0 && pa->glen >= 1 && pb->glen >= 1) {
                        /* 1-point prefix/suffix crossover */
                        int cut_a = 1 + (int)(xorshift64_step(&rng) % (uint64_t)pa->glen);
                        int start_b = (int)(xorshift64_step(&rng) % (uint64_t)pb->glen);
                        for (int k = 0; k < cut_a && cl < 6; k++) cg[cl++] = pa->gene[k];
                        for (int k = start_b; k < pb->glen && cl < 6; k++) cg[cl++] = pb->gene[k];
                    } else if (mode == 1 && pa->glen >= 1) {
                        /* Point mutation favoring top-36 GraphTM ops */
                        cl = pa->glen;
                        memcpy(cg, pa->gene, (size_t)cl);
                        int mp = (int)(xorshift64_step(&rng) % (uint64_t)cl);
                        int pick = op_ord[xorshift64_step(&rng) % 40u];
                        if (pick == 0) pick = 17;
                        cg[mp] = (uint8_t)pick;
                    } else if (pa->glen < 6) {
                        /* Insert top-36 op or base-binary op */
                        cl = pa->glen;
                        memcpy(cg, pa->gene, (size_t)cl);
                        int ins = (int)(xorshift64_step(&rng) % 5u == 0u)
                            ? (128 + (int)(xorshift64_step(&rng) % NUM_BIN_OPS))
                            : op_ord[1 + (xorshift64_step(&rng) % 39u)];
                        cg[cl++] = (uint8_t)ins;
                    }
                    if (cl <= 1) continue;
                    if (T->n_tr < 3 && cl > 4) continue;
                    GridSet ge;
                    if (!eval_gene_gs(T, &base, cg, cl, &ge)) continue;
                    uint64_t hve = gs_hash_train(&ge, T->n_tr);
                    if (!seen_ht_insert(seen_ht, hve)) continue;
                    char nme[NAME_STRIDE];
                    snprintf(nme, NAME_STRIDE, "w6ea(l%d,g%d_%d_%d)", cl, cg[0], cg[1], cl > 2 ? cg[2] : 0);
                    int ecost = 5 + cl * 5;
                    check_and_record(T, &ge, ecost, nme, 1, 0);
                    int sce = score_gridset(T, &ge);
                    if (sce < elites[n_elites - 1].score) {
                        BeamNode ne;
                        ne.gs = ge; ne.hash = hve; ne.score = sce; ne.cost = ecost;
                        memcpy(ne.gene, cg, (size_t)cl); ne.glen = (uint8_t)cl;
                        snprintf(ne.name, 64, "ea%d_%d", cg[0], cg[1]);
                        beam_insert_sorted(elites, &n_elites, 20, &ne);
                    }
                }
            }

            /* Also try crop_nonbg -> special families (upscale, tile, panel, sym, kronecker!) */
            if (T->n_sols == 0 && now_ms() < T->deadline_ms) {
                GridSet cropped; cropped.valid = 1;
                for (int i = 0; i < T->n_tr; i++)
                    if (!op_crop_nonbg(&base.tr[i], &cropped.tr[i], g_bg(&base.tr[i], 0))) { cropped.valid = 0; break; }
                for (int i = 0; i < T->n_te && cropped.valid; i++)
                    if (!op_crop_nonbg(&base.te[i], &cropped.te[i], g_bg(&base.te[i], 0))) { cropped.valid = 0; break; }
                if (cropped.valid && gs_hash_train(&cropped, T->n_tr) != h0) {
                    int saved_same = T->all_same_dim;
                    T->all_same_dim = 1;
                    for (int i = 0; i < T->n_tr; i++)
                        if (cropped.tr[i].h != T->tr_out[i].h || cropped.tr[i].w != T->tr_out[i].w) T->all_same_dim = 0;
                    try_special_families(T, &cropped);
                    T->all_same_dim = saved_same;
                }
            }
        }
        free(elites);
        free(nxt_beam);
        free(cur_beam);
        free(seen_ht);
    }

    /* Stage 3 (Phase BH-1 / Wave 7): Multi-parser Bongard/Causality Object Physics */
    if ((T->n_sols < 2 || T->sol_cost[0] > 12) && now_ms() < T->deadline_ms) {
        double w7_dl = now_ms() + 140.0;
        if (w7_dl > T->deadline_ms) w7_dl = T->deadline_ms;
        try_wave7_bongard_object_physics(T, &base, w7_dl);
    }

    /* Stage 4 (Phase BI-1 / Wave 8): Exact Object-Multigraph + 6-Island Co-Evolution (3..8 edits,
     * 2nd-order Markov prior, online hindsight traces, strict MDL lambda >= 1.25). */
    if ((T->n_sols == 0 || (T->n_sols < 2 && T->sol_cost[0] > 18)) && now_ms() < T->deadline_ms) {
        try_wave8_island_multigraph_ea(T, &base, T->deadline_ms);
    }

    int ns = T->n_sols;
    for (int s = 0; s < ns; s++) {
        out_costs[s] = T->sol_cost[s];
        memcpy(out_names + s * NAME_STRIDE, T->sol_name[s], NAME_STRIDE);
        for (int i = 0; i < n_test; i++) {
            int idx = s * n_test + i;
            te_out_h[idx] = T->sol_te[s][i].h;
            te_out_w[idx] = T->sol_te[s][i].w;
            memcpy(te_out_data + idx * MAX_CELLS, T->sol_te[s][i].c, (size_t)(T->sol_te[s][i].h * T->sol_te[s][i].w));
        }
    }
    free(T);
    return ns;
}

