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
    /* Up to 2 distinct solutions sorted by ascending MDL cost */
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

static void task_record(Task *T, const Grid te_pred[MAX_TEST], int cost, const char *name) {
    for (int i = 0; i < T->n_te; i++) if (!g_valid(&te_pred[i])) return;
    /* If identical prediction exists, keep lower MDL cost */
    for (int s = 0; s < T->n_sols; s++) {
        if (task_same_te(T, T->sol_te[s], te_pred)) {
            if (cost < T->sol_cost[s]) {
                T->sol_cost[s] = cost;
                snprintf(T->sol_name[s], NAME_STRIDE, "%s", name);
                if (s == 1 && T->sol_cost[1] < T->sol_cost[0]) {
                    int tc = T->sol_cost[0]; T->sol_cost[0] = T->sol_cost[1]; T->sol_cost[1] = tc;
                    char tn[NAME_STRIDE]; memcpy(tn, T->sol_name[0], NAME_STRIDE);
                    memcpy(T->sol_name[0], T->sol_name[1], NAME_STRIDE); memcpy(T->sol_name[1], tn, NAME_STRIDE);
                    for (int i = 0; i < T->n_te; i++) {
                        Grid tg = T->sol_te[0][i]; T->sol_te[0][i] = T->sol_te[1][i]; T->sol_te[1][i] = tg;
                    }
                }
            }
            return;
        }
    }
    if (T->n_sols < MAX_SOLS) {
        int s = T->n_sols++;
        T->sol_cost[s] = cost;
        snprintf(T->sol_name[s], NAME_STRIDE, "%s", name);
        for (int i = 0; i < T->n_te; i++) T->sol_te[s][i] = te_pred[i];
        if (T->n_sols == 2 && T->sol_cost[1] < T->sol_cost[0]) {
            int tc = T->sol_cost[0]; T->sol_cost[0] = T->sol_cost[1]; T->sol_cost[1] = tc;
            char tn[NAME_STRIDE]; memcpy(tn, T->sol_name[0], NAME_STRIDE);
            memcpy(T->sol_name[0], T->sol_name[1], NAME_STRIDE); memcpy(T->sol_name[1], tn, NAME_STRIDE);
            for (int i = 0; i < T->n_te; i++) {
                Grid tg = T->sol_te[0][i]; T->sol_te[0][i] = T->sol_te[1][i]; T->sol_te[1][i] = tg;
            }
        }
    } else if (cost < T->sol_cost[1]) {
        T->sol_cost[1] = cost;
        snprintf(T->sol_name[1], NAME_STRIDE, "%s", name);
        for (int i = 0; i < T->n_te; i++) T->sol_te[1][i] = te_pred[i];
        if (T->sol_cost[1] < T->sol_cost[0]) {
            int tc = T->sol_cost[0]; T->sol_cost[0] = T->sol_cost[1]; T->sol_cost[1] = tc;
            char tn[NAME_STRIDE]; memcpy(tn, T->sol_name[0], NAME_STRIDE);
            memcpy(T->sol_name[0], T->sol_name[1], NAME_STRIDE); memcpy(T->sol_name[1], tn, NAME_STRIDE);
            for (int i = 0; i < T->n_te; i++) {
                Grid tg = T->sol_te[0][i]; T->sol_te[0][i] = T->sol_te[1][i]; T->sol_te[1][i] = tg;
            }
        }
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

/* Shifted reflection axis inpaint (handles off-center H/V mirrors automatically) */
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
    int best_sc = -1, best_is_r = 0, best_s = 0;
    for (int is_r = 0; is_r < 2; is_r++) {
        int lim = is_r ? (2 * h - 2) : (2 * w - 2);
        for (int s = 1; s < lim; s++) {
            int agree = 0, clash = 0;
            for (int r = 0; r < h && !clash; r++) {
                for (int c = 0; c < w; c++) {
                    int mr = is_r ? (s - r) : r;
                    int mc = is_r ? c : (s - c);
                    if (mr < 0 || mr >= h || mc < 0 || mc >= w) continue;
                    uint8_t a = g_at(in, r, c), b = g_at(in, mr, mc);
                    if (a == mask_col || b == mask_col) continue;
                    if (a == b) agree++; else { clash = 1; break; }
                }
            }
            if (!clash && agree > best_sc && agree >= 6) {
                best_sc = agree; best_is_r = is_r; best_s = s;
            }
        }
    }
    if (best_sc < 0) return 0;
    Grid rep = *in;
    for (int r = 0; r < h; r++) {
        for (int c = 0; c < w; c++) {
            if (g_at(in, r, c) != mask_col) continue;
            int mr = best_is_r ? (best_s - r) : r;
            int mc = best_is_r ? c : (best_s - c);
            if (mr < 0 || mr >= h || mc < 0 || mc >= w) return 0;
            uint8_t b = g_at(in, mr, mc);
            if (b == mask_col) return 0;
            g_set(&rep, r, c, b);
        }
    }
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
                                if (bd < 999999 && !tie) { g_set(&g, r, c, (uint8_t)bc); ch = 1; }
                            }
                        if (phase == 0) { if (!g_eq(&g, &T->tr_out[i])) ok = 0; }
                        else te_p[i] = g;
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

/* --------------------- Mirror Line, Shift, Lattice Collapse, Histograms --------------------- */
static void try_special_families(Task *T, const GridSet *base) {
    try_object_filter_and_inplace(T, base);
    try_template_analogy_and_stamp(T, base);
    try_magnet_and_marker_slide(T, base);
    try_row_col_sort_hist_proj(T, base);
    try_panel_fold_and_inplace(T, base);
    try_sparse_d4_stencil_ca(T, base);
    try_universal_wave2(T, base);
    try_universal_wave3(T, base);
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
}

/* Apply base op ID `oid` (0..49) to a single Grid */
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
        default: return 0;
    }
}
#define NUM_BASE_OPS 66

/* Hamming + dim-ratio + bbox-IoU fitness (lower is better; 0 = exact match!) */
static int score_gridset(const Task *T, const GridSet *gs) {
    int tot = 0;
    for (int i = 0; i < T->n_tr; i++) {
        const Grid *p = &gs->tr[i], *q = &T->tr_out[i];
        if (p->h == q->h && p->w == q->w) {
            int n = p->h * p->w, diff = 0;
            for (int k = 0; k < n; k++) if (p->c[k] != q->c[k]) diff++;
            tot += (diff * 1000) / (n > 0 ? n : 1);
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
    char name[64];
} BeamNode;

#define BEAM_CAP 36
#define SEEN_CAP 4096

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

    /* Stage 2: Depth-1 base ops + OE deduplicated beam for depth-2 (and depth-3 if unsolved!) */
    if (now_ms() < T->deadline_ms && (T->n_sols < 2 || T->sol_cost[0] > 10)) {
        uint64_t *seen = (uint64_t *)calloc(SEEN_CAP, sizeof(uint64_t));
        BeamNode *beam = (BeamNode *)calloc(BEAM_CAP + 1, sizeof(BeamNode));
        int n_seen = 0, n_beam = 0;
        if (seen && beam) {
            uint64_t h0 = gs_hash_train(&base, T->n_tr);
            seen[n_seen++] = h0;
            for (int op = 1; op < NUM_BASE_OPS; op++) {
                if (now_ms() >= T->deadline_ms) break;
                GridSet gs; gs.valid = 1;
                for (int i = 0; i < T->n_tr; i++) if (!apply_base_op(&base.tr[i], &gs.tr[i], op)) { gs.valid = 0; break; }
                for (int i = 0; i < T->n_te && gs.valid; i++) if (!apply_base_op(&base.te[i], &gs.te[i], op)) { gs.valid = 0; break; }
                if (!gs.valid) continue;
                uint64_t hv = gs_hash_train(&gs, T->n_tr);
                int dup = 0;
                for (int s = 0; s < n_seen; s++) if (seen[s] == hv) { dup = 1; break; }
                if (dup) continue;
                if (n_seen < SEEN_CAP) seen[n_seen++] = hv;
                char nm[64]; snprintf(nm, 64, "op%d", op);
                check_and_record(T, &gs, 6, nm, 1, 1);
                /* Skip redundant D4-only prefixes inside beam to keep diversity high */
                if (op < 8) continue;
                int sc = score_gridset(T, &gs);
                if (n_beam < BEAM_CAP || sc < beam[n_beam - 1].score) {
                    int pos = n_beam < BEAM_CAP ? n_beam++ : BEAM_CAP - 1;
                    beam[pos].gs = gs; beam[pos].hash = hv; beam[pos].score = sc; beam[pos].cost = 6;
                    snprintf(beam[pos].name, 64, "op%d", op);
                    while (pos > 0 && beam[pos].score < beam[pos - 1].score) {
                        BeamNode tmp = beam[pos]; beam[pos] = beam[pos - 1]; beam[pos - 1] = tmp;
                        pos--;
                    }
                }
            }
            /* Expand top-24 beam states to depth-2 (base ops + inductive object/CA/panel learners!) */
            int exp_lim = n_beam < 24 ? n_beam : 24;
            for (int bi = 0; bi < exp_lim; bi++) {
                if (now_ms() >= T->deadline_ms) break;
                if (T->n_sols >= 2 && T->sol_cost[0] <= 12) break;
                const BeamNode *bn = &beam[bi];
                if (bn->score < 400) {
                    char pfx[72]; snprintf(pfx, 72, "%s|", bn->name);
                    try_obj_recolor_and_rel(T, &bn->gs, bn->cost, pfx);
                    try_compact_ca(T, &bn->gs, bn->cost, pfx);
                }
                for (int op2 = 8; op2 < NUM_BASE_OPS; op2++) {
                    if (now_ms() >= T->deadline_ms) break;
                    GridSet gs2; gs2.valid = 1;
                    for (int i = 0; i < T->n_tr; i++) if (!apply_base_op(&bn->gs.tr[i], &gs2.tr[i], op2)) { gs2.valid = 0; break; }
                    for (int i = 0; i < T->n_te && gs2.valid; i++) if (!apply_base_op(&bn->gs.te[i], &gs2.te[i], op2)) { gs2.valid = 0; break; }
                    if (!gs2.valid) continue;
                    uint64_t hv = gs_hash_train(&gs2, T->n_tr);
                    int dup = 0;
                    for (int s = 0; s < n_seen; s++) if (seen[s] == hv) { dup = 1; break; }
                    if (dup) continue;
                    if (n_seen < SEEN_CAP) seen[n_seen++] = hv;
                    char nm[NAME_STRIDE]; snprintf(nm, NAME_STRIDE, "%s|op%d", bn->name, op2);
                    check_and_record(T, &gs2, bn->cost + 7, nm, 1, 1);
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
        free(seen);
        free(beam);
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

