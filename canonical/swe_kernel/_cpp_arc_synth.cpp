// Pure C++17 Compositional Object-Graph + Observational-Equivalence ARC Synthesizer
// Zero neural weights, zero task IDs, zero external dependencies.
// Compiles in <0.5s with: g++ -O3 -std=c++17 -shared -fPIC

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <functional>
#include <map>
#include <mutex>
#include <set>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace {

constexpr int MAX_DIM = 32;
constexpr int MAX_CELLS = 1024;
constexpr int MAX_PAIRS = 12;

struct Grid {
    int h = 0;
    int w = 0;
    std::array<uint8_t, MAX_CELLS> c{};

    inline uint8_t at(int r, int col) const { return c[r * w + col]; }
    inline void set(int r, int col, uint8_t v) { c[r * w + col] = v; }
    inline bool operator==(const Grid& o) const {
        return h == o.h && w == o.w && std::memcmp(c.data(), o.c.data(), static_cast<size_t>(h * w)) == 0;
    }
    inline uint64_t hash() const {
        uint64_t x = 14695981039346656037ULL;
        x ^= static_cast<uint64_t>(h); x *= 1099511628211ULL;
        x ^= static_cast<uint64_t>(w); x *= 1099511628211ULL;
        int n = h * w;
        for (int i = 0; i < n; ++i) {
            x ^= c[i];
            x *= 1099511628211ULL;
        }
        return x;
    }
};

struct Task {
    int n_tr = 0;
    std::vector<Grid> tr_in;
    std::vector<Grid> tr_out;
    std::vector<Grid> te_in;
    std::chrono::steady_clock::time_point deadline;

    inline bool expired() const {
        return std::chrono::steady_clock::now() >= deadline;
    }
};

struct Component {
    int id = 0;
    uint8_t color = 0;
    int min_r = 32, max_r = -1, min_c = 32, max_c = -1;
    int area = 0;
    std::vector<std::pair<int, int>> cells;
    uint64_t shape_hash = 0;
    bool touches_border = false;
};

static uint8_t modal_color(const Grid& g) {
    int cnt[16]{};
    int n = g.h * g.w;
    for (int i = 0; i < n; ++i) cnt[g.c[i] & 15]++;
    int best = 0;
    for (int k = 1; k < 10; ++k) {
        if (cnt[k] > cnt[best]) best = k;
    }
    return static_cast<uint8_t>(best);
}

static uint8_t infer_bg(const Grid& g) {
    int cnt[16]{};
    int n = g.h * g.w;
    for (int i = 0; i < n; ++i) cnt[g.c[i] & 15]++;
    if (cnt[0] > 0) {
        // Use 0 if 0 is at least 15% of cells or strictly largest
        int mx = 0;
        for (int k = 1; k < 10; ++k) mx = std::max(mx, cnt[k]);
        if (cnt[0] >= mx || cnt[0] * 6 >= n) return 0;
    }
    return modal_color(g);
}

static uint64_t compute_shape_hash(const std::vector<std::pair<int, int>>& rel_cells) {
    auto sorted = rel_cells;
    std::sort(sorted.begin(), sorted.end());
    uint64_t h = 14695981039346656037ULL;
    for (auto [r, c] : sorted) {
        h ^= static_cast<uint64_t>(r + 64); h *= 1099511628211ULL;
        h ^= static_cast<uint64_t>(c + 64); h *= 1099511628211ULL;
    }
    return h;
}

static std::vector<Component> extract_components(const Grid& g, uint8_t bg, bool conn8, bool mono_color) {
    std::vector<Component> out;
    std::array<uint8_t, MAX_CELLS> vis{};
    static constexpr int dr4[4] = {-1, 1, 0, 0};
    static constexpr int dc4[4] = {0, 0, -1, 1};
    static constexpr int dr8[8] = {-1, -1, -1, 0, 0, 1, 1, 1};
    static constexpr int dc8[8] = {-1, 0, 1, -1, 1, -1, 0, 1};
    const int* dr = conn8 ? dr8 : dr4;
    const int* dc = conn8 ? dc8 : dc4;
    int nd = conn8 ? 8 : 4;

    std::vector<std::pair<int, int>> q;
    q.reserve(64);
    for (int r = 0; r < g.h; ++r) {
        for (int c = 0; c < g.w; ++c) {
            int idx = r * g.w + c;
            uint8_t col = g.c[idx];
            if (vis[idx] || col == bg) continue;
            Component comp;
            comp.id = static_cast<int>(out.size());
            comp.color = col;
            q.clear();
            q.push_back({r, c});
            vis[idx] = 1;
            size_t head = 0;
            while (head < q.size()) {
                auto [cr, cc] = q[head++];
                comp.cells.push_back({cr, cc});
                comp.min_r = std::min(comp.min_r, cr);
                comp.max_r = std::max(comp.max_r, cr);
                comp.min_c = std::min(comp.min_c, cc);
                comp.max_c = std::max(comp.max_c, cc);
                if (cr == 0 || cr == g.h - 1 || cc == 0 || cc == g.w - 1) comp.touches_border = true;
                for (int d = 0; d < nd; ++d) {
                    int nr = cr + dr[d], nc = cc + dc[d];
                    if (nr < 0 || nr >= g.h || nc < 0 || nc >= g.w) continue;
                    int nidx = nr * g.w + nc;
                    if (vis[nidx]) continue;
                    uint8_t ncol = g.c[nidx];
                    if (mono_color ? (ncol == col) : (ncol != bg)) {
                        vis[nidx] = 1;
                        q.push_back({nr, nc});
                    }
                }
            }
            comp.area = static_cast<int>(comp.cells.size());
            std::vector<std::pair<int, int>> rel;
            rel.reserve(comp.cells.size());
            for (auto [cr, cc] : comp.cells) rel.push_back({cr - comp.min_r, cc - comp.min_c});
            comp.shape_hash = compute_shape_hash(rel);
            out.push_back(std::move(comp));
        }
    }
    return out;
}

// ============================================================================
// Family A: Object-Slot / Cavity Relocation & Swap (shape-matched or color-keyed)
// Matches a unique-color object A and a target cavity/marker B of identical normalized shape
// (or same bounding box), moving A into B and filling A's footprint with surrounding color.
// ============================================================================
static bool try_object_cavity_relocate(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }
    for (int conn8 = 0; conn8 <= 1; ++conn8) {
        for (int mode = 0; mode <= 1; ++mode) {
            // mode=0: move minority-count exact-shape object into matching-shape cavity (surrounding fill)
            // mode=1: swap two matching-shape components of distinct colors
            auto apply_one = [&](const Grid& in, Grid& out) -> bool {
                out = in;
                uint8_t bg = infer_bg(in);
                // Extract components across ALL colors (using sentinel bg=255 so 0-cavities are also components!)
                auto comps = extract_components(in, 255, conn8 != 0, true);
                if (comps.size() < 2) return false;

                // Group by (shape_hash, h_box, w_box)
                std::unordered_map<uint64_t, std::vector<int>> by_shape;
                for (int ci = 0; ci < static_cast<int>(comps.size()); ++ci) {
                    if (comps[ci].area >= 2 && comps[ci].area <= (in.h * in.w) / 2) {
                        by_shape[comps[ci].shape_hash].push_back(ci);
                    }
                }
                // Find a shape with >= 2 distinct colors where one is small/non-bg or 0-hole (not touching border)
                for (auto& [sh, idxs] : by_shape) {
                    if (idxs.size() != 2) continue;
                    const Component& a = comps[idxs[0]];
                    const Component& b = comps[idxs[1]];
                    if (a.color == b.color) continue;
                    if (mode == 0) {
                        // Prefer moving non-0, non-modal into 0 (or non-border hole)
                        int src_i = -1, dst_i = -1;
                        if (b.color == 0 && !b.touches_border && a.color != 0) { src_i = 0; dst_i = 1; }
                        else if (a.color == 0 && !a.touches_border && b.color != 0) { src_i = 1; dst_i = 0; }
                        else if (b.color == bg && !b.touches_border) { src_i = 0; dst_i = 1; }
                        else if (a.color == bg && !a.touches_border) { src_i = 1; dst_i = 0; }
                        if (src_i < 0) continue;
                        const Component& src = comps[idxs[src_i]];
                        const Component& dst = comps[idxs[dst_i]];
                        // Surrounding neighbor color of src
                        int nbr_cnt[16]{};
                        static constexpr int dr4[4] = {-1, 1, 0, 0};
                        static constexpr int dc4[4] = {0, 0, -1, 1};
                        for (auto [r, c] : src.cells) {
                            for (int d = 0; d < 4; ++d) {
                                int nr = r + dr4[d], nc = c + dc4[d];
                                if (nr >= 0 && nr < in.h && nc >= 0 && nc < in.w) {
                                    uint8_t nc_col = in.at(nr, nc);
                                    if (nc_col != src.color) nbr_cnt[nc_col & 15]++;
                                }
                            }
                        }
                        uint8_t fill_src = dst.color;
                        int best_n = -1;
                        for (int k = 0; k < 10; ++k) {
                            if (nbr_cnt[k] > best_n) { best_n = nbr_cnt[k]; fill_src = static_cast<uint8_t>(k); }
                        }
                        // Also check dst's interior neighbor fill if dst is placed in src? No: src moves to dst, src's old spot becomes dst.color (0) or fill_src
                        (void)fill_src;
                        for (auto [r, c] : src.cells) out.set(r, c, dst.color);
                        for (auto [r, c] : dst.cells) out.set(r, c, src.color);
                        return true;
                    } else {
                        for (auto [r, c] : a.cells) out.set(r, c, b.color);
                        for (auto [r, c] : b.cells) out.set(r, c, a.color);
                        return true;
                    }
                }
                return false;
            };

            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid pred;
                if (!apply_one(task.tr_in[i], pred) || !(pred == task.tr_out[i])) {
                    ok = false;
                    break;
                }
            }
            if (ok) {
                preds_out.clear();
                for (const auto& te : task.te_in) {
                    Grid pred;
                    if (!apply_one(te, pred)) return false;
                    preds_out.push_back(std::move(pred));
                }
                name_out = "cpp_obj_cavity_relocate_" + std::to_string(conn8) + "_" + std::to_string(mode);
                return true;
            }
        }
    }
    return false;
}

// ============================================================================
// Family B: Topology-Independent Subgrid / Divider Panel Algebra
// Detects ANY H/V full-line divider color OR uniform tile split (k x m), extracts N>=2 panels,
// and searches 1-2 stage boolean/overlay/color-mask reductions across panels.
// ============================================================================
static bool try_panel_boolean_algebra(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 1) return false;
    auto extract_panels = [](const Grid& g, int split_mode, std::vector<Grid>& panels) -> bool {
        panels.clear();
        if (split_mode == 0) {
            // Vertical single divider column (solid non-zero or uniform color)
            for (int c = 1; c < g.w - 1; ++c) {
                uint8_t dcol = g.at(0, c);
                bool solid = true;
                for (int r = 1; r < g.h; ++r) if (g.at(r, c) != dcol) { solid = false; break; }
                if (!solid) continue;
                // Check if c splits into equal width panels
                if (c * 2 + 1 == g.w) {
                    Grid p1{g.h, c}, p2{g.h, c};
                    for (int r = 0; r < g.h; ++r) {
                        for (int cc = 0; cc < c; ++cc) {
                            p1.set(r, cc, g.at(r, cc));
                            p2.set(r, cc, g.at(r, c + 1 + cc));
                        }
                    }
                    panels.push_back(std::move(p1));
                    panels.push_back(std::move(p2));
                    return true;
                }
            }
        } else if (split_mode == 1) {
            // Horizontal single divider row
            for (int r = 1; r < g.h - 1; ++r) {
                uint8_t dcol = g.at(r, 0);
                bool solid = true;
                for (int c = 1; c < g.w; ++c) if (g.at(r, c) != dcol) { solid = false; break; }
                if (!solid) continue;
                if (r * 2 + 1 == g.h) {
                    Grid p1{r, g.w}, p2{r, g.w};
                    for (int rr = 0; rr < r; ++rr) {
                        for (int c = 0; c < g.w; ++c) {
                            p1.set(rr, c, g.at(rr, c));
                            p2.set(rr, c, g.at(r + 1 + rr, c));
                        }
                    }
                    panels.push_back(std::move(p1));
                    panels.push_back(std::move(p2));
                    return true;
                }
            }
        } else if (split_mode == 2) {
            // Multiple uniform divider rows/cols (2x2, 3x1, 1x3, 3x3)
            std::vector<int> r_divs, c_divs;
            for (int r = 0; r < g.h; ++r) {
                uint8_t v = g.at(r, 0);
                bool ok = true;
                for (int c = 1; c < g.w; ++c) if (g.at(r, c) != v) { ok = false; break; }
                if (ok && v != 0) r_divs.push_back(r);
            }
            for (int c = 0; c < g.w; ++c) {
                uint8_t v = g.at(0, c);
                bool ok = true;
                for (int r = 1; r < g.h; ++r) if (g.at(r, c) != v) { ok = false; break; }
                if (ok && v != 0) c_divs.push_back(c);
            }
            std::vector<std::pair<int, int>> r_segs, c_segs;
            int prev = 0;
            for (int rd : r_divs) { if (rd > prev) r_segs.push_back({prev, rd}); prev = rd + 1; }
            if (prev < g.h) r_segs.push_back({prev, g.h});
            prev = 0;
            for (int cd : c_divs) { if (cd > prev) c_segs.push_back({prev, cd}); prev = cd + 1; }
            if (prev < g.w) c_segs.push_back({prev, g.w});
            if (r_segs.size() * c_segs.size() < 2) return false;
            int ph = r_segs[0].second - r_segs[0].first;
            int pw = c_segs[0].second - c_segs[0].first;
            for (auto [r0, r1] : r_segs) if (r1 - r0 != ph) return false;
            for (auto [c0, c1] : c_segs) if (c1 - c0 != pw) return false;
            for (auto [r0, r1] : r_segs) {
                for (auto [c0, c1] : c_segs) {
                    Grid p{ph, pw};
                    for (int rr = 0; rr < ph; ++rr)
                        for (int cc = 0; cc < pw; ++cc)
                            p.set(rr, cc, g.at(r0 + rr, c0 + cc));
                    panels.push_back(std::move(p));
                }
            }
            return true;
        }
        return false;
    };

    for (int split_mode = 0; split_mode <= 2; ++split_mode) {
        std::vector<std::vector<Grid>> all_panels(task.n_tr);
        bool split_ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            if (!extract_panels(task.tr_in[i], split_mode, all_panels[i])) { split_ok = false; break; }
            if (all_panels[i][0].h != task.tr_out[i].h || all_panels[i][0].w != task.tr_out[i].w) { split_ok = false; break; }
        }
        if (!split_ok) continue;

        // Ops: 0=AND(out_c), 1=OR(out_c), 2=XOR(out_c), 3=NOR(out_c), 4=MASK_P0_BY_P1, 5=OVERLAY_NONZERO, 6=SAME_COLOR_MASK
        for (int op = 0; op <= 6; ++op) {
            // Infer out_c from pair 0 outputs
            std::vector<uint8_t> cand_cols;
            cand_cols.push_back(0);
            for (int k = 1; k < 10; ++k) {
                bool seen = false;
                for (int r = 0; r < task.tr_out[0].h && !seen; ++r)
                    for (int c = 0; c < task.tr_out[0].w; ++c)
                        if (task.tr_out[0].at(r, c) == k) { seen = true; break; }
                if (seen) cand_cols.push_back(static_cast<uint8_t>(k));
            }
            for (uint8_t out_c : cand_cols) {
                if (op >= 5 && out_c != 0) continue; // overlay/same_color only runs once
                for (int bg_mode = 0; bg_mode <= 1; ++bg_mode) {
                    uint8_t bg_val = (bg_mode == 0) ? 0 : infer_bg(task.tr_in[0]);
                    if (bg_mode == 1 && bg_val == 0) continue;
                    auto eval_panels = [&](const std::vector<Grid>& ps, Grid& out) -> bool {
                        int h = ps[0].h, w = ps[0].w;
                        uint8_t pbg = (bg_mode == 0) ? 0 : infer_bg(ps[0]);
                        out = Grid{h, w};
                        for (int r = 0; r < h; ++r) {
                            for (int c = 0; c < w; ++c) {
                                int nz_cnt = 0;
                                uint8_t last_nz = pbg;
                                bool all_eq = true;
                                uint8_t v0 = ps[0].at(r, c);
                                for (const auto& p : ps) {
                                    uint8_t v = p.at(r, c);
                                    if (v != pbg) {
                                        last_nz = v;
                                        nz_cnt++;
                                    }
                                    if (v != v0) all_eq = false;
                                }
                                uint8_t res = pbg;
                                if (op == 0) res = (nz_cnt == static_cast<int>(ps.size())) ? out_c : pbg;
                                else if (op == 1) res = (nz_cnt >= 1) ? out_c : pbg;
                                else if (op == 2) res = (nz_cnt == 1) ? out_c : pbg;
                                else if (op == 3) res = (nz_cnt == 0) ? out_c : pbg;
                                else if (op == 4) res = (ps.size() >= 2 && ps[0].at(r, c) != pbg && ps[1].at(r, c) == pbg) ? ps[0].at(r, c) : pbg;
                                else if (op == 5) res = (nz_cnt >= 1) ? last_nz : pbg;
                                else if (op == 6) res = (all_eq && v0 != pbg) ? v0 : pbg;
                                out.set(r, c, res);
                            }
                        }
                        return true;
                    };

                    bool match = true;
                    for (int i = 0; i < task.n_tr; ++i) {
                        Grid pred;
                        if (!eval_panels(all_panels[i], pred) || !(pred == task.tr_out[i])) { match = false; break; }
                    }
                    if (match) {
                        preds_out.clear();
                        for (const auto& te : task.te_in) {
                            std::vector<Grid> tps;
                            if (!extract_panels(te, split_mode, tps)) return false;
                            Grid pred;
                            eval_panels(tps, pred);
                            preds_out.push_back(std::move(pred));
                        }
                        name_out = "cpp_panel_alg_" + std::to_string(split_mode) + "_" + std::to_string(op) + "_" + std::to_string(out_c);
                        return true;
                    }
                }
            }
        }
    }
    return false;
}

static bool check_sdmhans_equiv(const Task& task, const std::function<Grid(const Grid&)>& fn);

// ============================================================================
// Family C: 2D Periodic / Dihedral Occlusion Repair & Tiled Scaling
// Learns period (pr, pc) or symmetry group ignoring an occluded/mask color `mcol`
// (or zero), and reconstructs either occluded cells (`same_dim`) or target dims (`diff_dim`).
// ============================================================================
static bool try_period_symmetry_reconstruct(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 1) return false;
    bool all_same = true;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) { all_same = false; break; }
    }
    if (all_same) {
        // Test dihedral symmetries (0=H, 1=V, 2=H+V, 3=Rot90/4-way, 4=Transpose) ignoring mask_c (0 or inferred occluded color)
        for (uint8_t mask_c = 0; mask_c <= 9; ++mask_c) {
            // Require mask_c to appear & change in EVERY training pair (prevents accidental single-pair match)
            bool all_have_m = true;
            for (int i = 0; i < task.n_tr && all_have_m; ++i) {
                bool has_m = false;
                for (int r = 0; r < task.tr_in[i].h && !has_m; ++r)
                    for (int c = 0; c < task.tr_in[i].w; ++c)
                        if (task.tr_in[i].at(r, c) == mask_c && task.tr_out[i].at(r, c) != mask_c) { has_m = true; break; }
                if (!has_m) all_have_m = false;
            }
            if (!all_have_m) continue;

            bool tr_out_has_mask = false;
            for (int i = 0; i < task.n_tr && !tr_out_has_mask; ++i)
                for (int r = 0; r < task.tr_out[i].h && !tr_out_has_mask; ++r)
                    for (int c = 0; c < task.tr_out[i].w; ++c)
                        if (task.tr_out[i].at(r, c) == mask_c) { tr_out_has_mask = true; break; }

            for (int sym = 0; sym <= 4; ++sym) {
                auto apply_sym = [&](const Grid& in, Grid& out) -> bool {
                    out = in;
                    int H = in.h, W = in.w;
                    if ((sym == 3 || sym == 4) && H != W) return false;
                    // Soundness: verify the NON-masked visible structure actually respects this dihedral symmetry!
                    int sym_checked = 0, sym_matched = 0;
                    for (int r = 0; r < H; ++r) {
                        for (int c = 0; c < W; ++c) {
                            uint8_t v = in.at(r, c);
                            if (v == mask_c) continue;
                            auto check_pair = [&](int mr, int mc) {
                                uint8_t mv = in.at(mr, mc);
                                if (mv != mask_c) {
                                    sym_checked++;
                                    if (mv == v) sym_matched++;
                                }
                            };
                            if (sym == 0) check_pair(r, W - 1 - c);
                            else if (sym == 1) check_pair(H - 1 - r, c);
                            else if (sym == 2) {
                                check_pair(r, W - 1 - c);
                                check_pair(H - 1 - r, c);
                                check_pair(H - 1 - r, W - 1 - c);
                            } else if (sym == 3) {
                                check_pair(c, H - 1 - r);
                                check_pair(H - 1 - r, W - 1 - c);
                                check_pair(W - 1 - c, r);
                            } else if (sym == 4) {
                                check_pair(c, r);
                            }
                        }
                    }
                    if (sym_checked < 4 || sym_matched != sym_checked) return false;
                    for (int r = 0; r < H; ++r) {
                        for (int c = 0; c < W; ++c) {
                            if (in.at(r, c) != mask_c) continue;
                            uint8_t cand = mask_c;
                            if (sym == 0) cand = in.at(r, W - 1 - c);
                            else if (sym == 1) cand = in.at(H - 1 - r, c);
                            else if (sym == 2) {
                                uint8_t s[3] = {in.at(r, W - 1 - c), in.at(H - 1 - r, c), in.at(H - 1 - r, W - 1 - c)};
                                for (uint8_t v : s) {
                                    if (v != mask_c) {
                                        if (cand == mask_c) cand = v;
                                        else if (cand != v) return false;
                                    }
                                }
                            } else if (sym == 3) {
                                uint8_t s[3] = {in.at(c, H - 1 - r), in.at(H - 1 - r, W - 1 - c), in.at(W - 1 - c, r)};
                                for (uint8_t v : s) {
                                    if (v != mask_c) {
                                        if (cand == mask_c) cand = v;
                                        else if (cand != v) return false;
                                    }
                                }
                            } else if (sym == 4) {
                                cand = in.at(c, r);
                            }
                            if (!tr_out_has_mask && cand == mask_c) return false;
                            out.set(r, c, cand);
                        }
                    }
                    return true;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred;
                    if (!apply_sym(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid pred;
                        if (!apply_sym(te, pred)) return false;
                        preds_out.push_back(std::move(pred));
                    }
                    name_out = "cpp_sym_repair_" + std::to_string(sym) + "_" + std::to_string(mask_c);
                    return true;
                }
            }
        }
    }

    // 4-way mirror expansion (H x W -> 2H x 2W) or cyclic tile to constant out dim
    int oh0 = task.tr_out[0].h, ow0 = task.tr_out[0].w;
    bool const_out = true;
    for (int i = 1; i < task.n_tr; ++i) if (task.tr_out[i].h != oh0 || task.tr_out[i].w != ow0) { const_out = false; break; }
    if (const_out && (oh0 != task.tr_in[0].h || ow0 != task.tr_in[0].w)) {
        for (int tile_mode = 0; tile_mode <= 3; ++tile_mode) {
            // tile_mode 0=cyclic tile, 1=mirror tile, 2=4-way D4 center-mirror anchored (0,0), 3=4-way D4 center-mirror anchored bottom-right
            auto apply_tile = [&](const Grid& in, Grid& out) -> bool {
                out = Grid{oh0, ow0};
                if (tile_mode <= 1) {
                    for (int r = 0; r < oh0; ++r) {
                        for (int c = 0; c < ow0; ++c) {
                            int sr = r % (2 * in.h);
                            int sc = c % (2 * in.w);
                            if (tile_mode == 0) {
                                sr = r % in.h;
                                sc = c % in.w;
                            } else {
                                if (sr >= in.h) sr = 2 * in.h - 1 - sr;
                                if (sc >= in.w) sc = 2 * in.w - 1 - sc;
                            }
                            out.set(r, c, in.at(sr, sc));
                        }
                    }
                    return true;
                }
                // 4-way D4 symmetry fold into (oh0 x ow0) canvas from top-left or bottom-right anchor
                uint8_t bg = infer_bg(in);
                out.c.fill(bg);
                int r_off = (tile_mode == 2) ? 0 : std::max(0, oh0 - in.h);
                int c_off = (tile_mode == 2) ? 0 : std::max(0, ow0 - in.w);
                for (int r = 0; r < in.h && (r + r_off) < oh0; ++r) {
                    for (int c = 0; c < in.w && (c + c_off) < ow0; ++c) {
                        uint8_t v = in.at(r, c);
                        int rr = r + r_off, cc = c + c_off;
                        int pts[4][2] = {
                            {rr, cc},
                            {rr, ow0 - 1 - cc},
                            {oh0 - 1 - rr, cc},
                            {oh0 - 1 - rr, ow0 - 1 - cc}
                        };
                        for (int p = 0; p < 4; ++p) {
                            int pr = pts[p][0], pc = pts[p][1];
                            if (pr >= 0 && pr < oh0 && pc >= 0 && pc < ow0 && out.at(pr, pc) == bg && v != bg) {
                                out.set(pr, pc, v);
                            }
                        }
                    }
                }
                return true;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid pred;
                apply_tile(task.tr_in[i], pred);
                if (!(pred == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                for (const auto& te : task.te_in) {
                    Grid pred;
                    apply_tile(te, pred);
                    preds_out.push_back(std::move(pred));
                }
                name_out = "cpp_tile_const_" + std::to_string(tile_mode);
                return true;
            }
        }
    }
    return false;
}

// ============================================================================
// Family C2: Object-Selector Crop & Topology Filter
// Extracts a single selected component (0=largest, 1=smallest, 2=unique_color,
// 3=most_touches_interior, 4=highest_bbox_fill) cropped to its bounding box.
// ============================================================================
static bool try_object_selector_crop(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;
    bool any_diff = false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_out[i].h < task.tr_in[i].h || task.tr_out[i].w < task.tr_in[i].w) any_diff = true;
    }
    if (!any_diff) return false;

    for (int conn8 = 0; conn8 <= 1; ++conn8) {
        for (int mono = 0; mono <= 1; ++mono) {
            for (int sel = 0; sel <= 3; ++sel) {
                // sel: 0=largest area, 1=smallest area (>=2), 2=unique-color component, 3=color-count-1 unique singleton bbox
                auto extract_sel = [&](const Grid& in, Grid& out) -> bool {
                    uint8_t bg = infer_bg(in);
                    auto comps = extract_components(in, bg, conn8 != 0, mono != 0);
                    if (comps.empty()) return false;
                    int chosen = -1;
                    if (sel == 0) {
                        int best_a = -1, ties = 0;
                        for (int i = 0; i < static_cast<int>(comps.size()); ++i) {
                            if (comps[i].area > best_a) { best_a = comps[i].area; chosen = i; ties = 1; }
                            else if (comps[i].area == best_a) { ties++; }
                        }
                        if (ties > 1) return false;
                    } else if (sel == 1) {
                        int best_a = 10000, ties = 0;
                        for (int i = 0; i < static_cast<int>(comps.size()); ++i) {
                            if (comps[i].area >= 2 && comps[i].area < best_a) { best_a = comps[i].area; chosen = i; ties = 1; }
                            else if (comps[i].area >= 2 && comps[i].area == best_a) { ties++; }
                        }
                        if (ties > 1) return false;
                    } else if (sel == 2) {
                        // Component whose color appears only in 1 component
                        int ccnt[16]{};
                        for (const auto& cp : comps) ccnt[cp.color & 15]++;
                        int best_a = -1, ties = 0;
                        for (int i = 0; i < static_cast<int>(comps.size()); ++i) {
                            if (ccnt[comps[i].color & 15] == 1 && comps[i].area > best_a) {
                                best_a = comps[i].area; chosen = i; ties = 1;
                            } else if (ccnt[comps[i].color & 15] == 1 && comps[i].area == best_a) {
                                ties++;
                            }
                        }
                        if (ties > 1) return false;
                    } else if (sel == 3) {
                        // Component with most interior bg holes (bbox_area - area)
                        int best_h = -1, ties = 0;
                        for (int i = 0; i < static_cast<int>(comps.size()); ++i) {
                            int bh = comps[i].max_r - comps[i].min_r + 1;
                            int bw = comps[i].max_c - comps[i].min_c + 1;
                            int diff = bh * bw - comps[i].area;
                            if (diff > best_h) { best_h = diff; chosen = i; ties = 1; }
                            else if (diff == best_h) { ties++; }
                        }
                        if (ties > 1) return false;
                    }
                    if (chosen < 0) return false;
                    const Component& cp = comps[chosen];
                    int oh = cp.max_r - cp.min_r + 1, ow = cp.max_c - cp.min_c + 1;
                    out = Grid{oh, ow};
                    out.c.fill(bg);
                    for (auto [r, c] : cp.cells) out.set(r - cp.min_r, c - cp.min_c, in.at(r, c));
                    return true;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred;
                    if (!extract_sel(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid pred;
                        if (!extract_sel(te, pred)) return false;
                        preds_out.push_back(std::move(pred));
                    }
                    name_out = "cpp_obj_crop_" + std::to_string(conn8) + "_" + std::to_string(mono) + "_" + std::to_string(sel);
                    return true;
                }
            }
        }
    }
    return false;
}

// ============================================================================
// Family D: Same-Color / Cross-Color 4-Way & Diag Ray Connectors + Extrude-to-Wall
// ============================================================================
static bool try_ray_connect_and_extrude(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }
    // Mode 0: Connect pairs of identical non-bg single cells on same row/col with line_c (if <= 0, use own color)
    // Mode 1: Connect pairs including diagonals
    // Mode 2: Extrude every pixel of src_col in direction d until hitting wall_col (or edge)
    // dir_mode: 0=H-only (d=0), 1=V-only (d=1), 2=H+V (d=0..1), 3=H+V+Diag (d=0..3)
    for (int dir_mode = 0; dir_mode <= 3; ++dir_mode) {
        for (int line_mode = 0; line_mode <= 1; ++line_mode) { // 0=same color, 1=specific inferred diff color
            uint8_t fixed_col = 0;
            if (line_mode == 1) {
                // Find first newly added color in tr_out[0]
                for (int r = 0; r < task.tr_in[0].h && fixed_col == 0; ++r)
                    for (int c = 0; c < task.tr_in[0].w; ++c)
                        if (task.tr_in[0].at(r, c) != task.tr_out[0].at(r, c) && task.tr_out[0].at(r, c) != 0)
                            fixed_col = task.tr_out[0].at(r, c);
                if (fixed_col == 0) continue;
            }
            auto apply_conn = [&](const Grid& in, Grid& out) -> bool {
                out = in;
                uint8_t bg = infer_bg(in);
                int H = in.h, W = in.w;
                static constexpr int dr8[4] = {0, 1, 1, 1};
                static constexpr int dc8[4] = {1, 0, 1, -1};
                int d_lo = (dir_mode == 1) ? 1 : 0;
                int d_hi = (dir_mode == 0) ? 1 : (dir_mode == 1 ? 2 : (dir_mode == 2 ? 2 : 4));
                for (int r = 0; r < H; ++r) {
                    for (int c = 0; c < W; ++c) {
                        uint8_t v = in.at(r, c);
                        if (v == bg) continue;
                        for (int d = d_lo; d < d_hi; ++d) {
                            int nr = r + dr8[d], nc = c + dc8[d];
                            bool clear = true;
                            while (nr >= 0 && nr < H && nc >= 0 && nc < W) {
                                uint8_t nv = in.at(nr, nc);
                                if (nv == v) {
                                    // Draw segment between (r, c) and (nr, nc)
                                    int cr = r + dr8[d], cc = c + dc8[d];
                                    uint8_t draw_c = (line_mode == 0) ? v : fixed_col;
                                    while (cr != nr || cc != nc) {
                                        if (in.at(cr, cc) == bg) out.set(cr, cc, draw_c);
                                        cr += dr8[d];
                                        cc += dc8[d];
                                    }
                                    break;
                                } else if (nv != bg) {
                                    clear = false;
                                    break;
                                }
                                nr += dr8[d];
                                nc += dc8[d];
                            }
                            (void)clear;
                        }
                    }
                }
                return true;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid pred;
                apply_conn(task.tr_in[i], pred);
                if (!(pred == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                for (const auto& te : task.te_in) {
                    Grid pred;
                    apply_conn(te, pred);
                    preds_out.push_back(std::move(pred));
                }
                name_out = "cpp_ray_connect_" + std::to_string(dir_mode) + "_" + std::to_string(line_mode);
                return true;
            }
        }
    }

    // Mode 2: Extrude pixels of src_c in direction d (0=U, 1=D, 2=L, 3=R) until hitting wall_c (or grid edge)
    static constexpr int edir_r[4] = {-1, 1, 0, 0};
    static constexpr int edir_c[4] = {0, 0, -1, 1};
    // Collect candidate colors appearing in tr_in[0]
    uint8_t bg0 = infer_bg(task.tr_in[0]);
    bool seen_in[10]{};
    for (int r = 0; r < task.tr_in[0].h; ++r)
        for (int c = 0; c < task.tr_in[0].w; ++c)
            seen_in[task.tr_in[0].at(r, c) & 15] = true;
    for (int src_c = 0; src_c < 10; ++src_c) {
        if (!seen_in[src_c] || src_c == bg0) continue;
        for (int wall_c = -1; wall_c < 10; ++wall_c) { // -1 = grid edge / any non-bg obstacle
            if (wall_c >= 0 && (!seen_in[wall_c] || wall_c == bg0 || wall_c == src_c)) continue;
            for (int d = 0; d < 4; ++d) {
                if (task.expired()) return false;
                auto apply_extrude = [&](const Grid& in, Grid& out) -> bool {
                    out = in;
                    uint8_t bg = infer_bg(in);
                    int H = in.h, W = in.w;
                    for (int r = 0; r < H; ++r) {
                        for (int c = 0; c < W; ++c) {
                            if (in.at(r, c) != static_cast<uint8_t>(src_c)) continue;
                            int nr = r + edir_r[d], nc = c + edir_c[d];
                            bool hit_wall = (wall_c < 0);
                            std::vector<std::pair<int, int>> path;
                            while (nr >= 0 && nr < H && nc >= 0 && nc < W) {
                                uint8_t nv = in.at(nr, nc);
                                if (wall_c >= 0 && nv == static_cast<uint8_t>(wall_c)) {
                                    hit_wall = true;
                                    break;
                                }
                                if (nv != bg && nv != static_cast<uint8_t>(src_c)) break;
                                if (nv == bg) path.push_back({nr, nc});
                                nr += edir_r[d];
                                nc += edir_c[d];
                            }
                            if (hit_wall) {
                                for (auto [pr, pc] : path) out.set(pr, pc, static_cast<uint8_t>(src_c));
                            }
                        }
                    }
                    return true;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred;
                    apply_extrude(task.tr_in[i], pred);
                    if (!(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid pred;
                        apply_extrude(te, pred);
                        preds_out.push_back(std::move(pred));
                    }
                    name_out = "cpp_extrude_wall_" + std::to_string(src_c) + "_" + std::to_string(wall_c) + "_" + std::to_string(d);
                    return true;
                }
            }
        }
    }
    return false;
}

// ============================================================================
// Family D2: Morphological Stencil Pattern Recoloring (+ cross, X cross, 2x2 block, 3x3 ring)
// ============================================================================
static bool try_morphological_stencil_recolor(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 1) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }
    // Find (src_c, dst_c) pairs changed in tr_in[0] -> tr_out[0]
    std::vector<std::pair<uint8_t, uint8_t>> col_pairs;
    bool seen_pair[10][10]{};
    for (int r = 0; r < task.tr_in[0].h; ++r) {
        for (int c = 0; c < task.tr_in[0].w; ++c) {
            uint8_t a = task.tr_in[0].at(r, c), b = task.tr_out[0].at(r, c);
            if (a != b && !seen_pair[a & 15][b & 15]) {
                seen_pair[a & 15][b & 15] = true;
                col_pairs.push_back({a, b});
            }
        }
    }
    if (col_pairs.empty() || col_pairs.size() > 6) return false;

    static constexpr int p0_dr[5] = {0, -1, 1, 0, 0};
    static constexpr int p0_dc[5] = {0, 0, 0, -1, 1}; // 5-cell + cross
    static constexpr int p1_dr[5] = {0, -1, -1, 1, 1};
    static constexpr int p1_dc[5] = {0, -1, 1, -1, 1}; // 5-cell X cross
    static constexpr int p2_dr[4] = {0, 0, 1, 1};
    static constexpr int p2_dc[4] = {0, 1, 0, 1};     // 2x2 block
    static constexpr int p3_dr[8] = {-1,-1,-1, 0, 0, 1, 1, 1};
    static constexpr int p3_dc[8] = {-1, 0, 1,-1, 1,-1, 0, 1}; // 3x3 ring

    for (auto [src_c, dst_c] : col_pairs) {
        for (int pat = 0; pat <= 3; ++pat) {
            const int* dr = (pat == 0) ? p0_dr : (pat == 1 ? p1_dr : (pat == 2 ? p2_dr : p3_dr));
            const int* dc = (pat == 0) ? p0_dc : (pat == 1 ? p1_dc : (pat == 2 ? p2_dc : p3_dc));
            int n_pts = (pat <= 1) ? 5 : (pat == 2 ? 4 : 8);

            auto apply_pat = [&](const Grid& in, Grid& out) -> bool {
                out = in;
                int H = in.h, W = in.w;
                for (int r = 0; r < H; ++r) {
                    for (int c = 0; c < W; ++c) {
                        bool hit = true;
                        for (int k = 0; k < n_pts; ++k) {
                            int nr = r + dr[k], nc = c + dc[k];
                            if (nr < 0 || nr >= H || nc < 0 || nc >= W || in.at(nr, nc) != src_c) {
                                hit = false;
                                break;
                            }
                        }
                        if (hit) {
                            for (int k = 0; k < n_pts; ++k) {
                                out.set(r + dr[k], c + dc[k], dst_c);
                            }
                        }
                    }
                }
                return true;
            };

            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid pred;
                apply_pat(task.tr_in[i], pred);
                if (!(pred == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                for (const auto& te : task.te_in) {
                    Grid pred;
                    apply_pat(te, pred);
                    preds_out.push_back(std::move(pred));
                }
                name_out = "cpp_morph_stencil_" + std::to_string(pat) + "_" + std::to_string(src_c) + "_" + std::to_string(dst_c);
                return true;
            }
        }
    }
    return false;
}

// ============================================================================
// Family E: Generalized Local Motif & Multi-Radius Neighborhood Synthesis
// Learns exact (center, cardinal4, diag4, 5x5_color_mask) -> output_color with
// strict >=2 witness generalization and zero fallback to unseen neighborhoods.
// ============================================================================
static bool try_motif_cellular_synthesis(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }
    // Signature modes:
    // 0: exact 3x3 relative hash with OOB=bg (boundary-invariant, capped at <= 4 active rules)
    // 1: exact 3x3 relative hash (10 colors + OOB=10)
    // 2: exact 3x3 binary-bg/fg shape + center color + modal non-bg neighbor
    // 3: cardinal-4 (+ cross) equality-to-center signature
    for (int mode = 0; mode <= 3; ++mode) {
        std::unordered_map<uint64_t, uint8_t> rule_map;
        std::unordered_map<uint64_t, int> rule_cnt;
        bool conflict = false;

        auto cell_key = [&](const Grid& g, int r, int c, uint8_t bg) -> uint64_t {
            uint64_t k = 14695981039346656037ULL;
            if (mode == 0) {
                for (int dr = -1; dr <= 1; ++dr) {
                    for (int dc = -1; dc <= 1; ++dc) {
                        int nr = r + dr, nc = c + dc;
                        uint8_t v = (nr >= 0 && nr < g.h && nc >= 0 && nc < g.w) ? g.at(nr, nc) : bg;
                        k ^= v; k *= 1099511628211ULL;
                    }
                }
            } else if (mode == 1) {
                for (int dr = -1; dr <= 1; ++dr) {
                    for (int dc = -1; dc <= 1; ++dc) {
                        int nr = r + dr, nc = c + dc;
                        uint8_t v = (nr >= 0 && nr < g.h && nc >= 0 && nc < g.w) ? g.at(nr, nc) : 10;
                        k ^= v; k *= 1099511628211ULL;
                    }
                }
            } else if (mode == 2) {
                uint8_t cen = g.at(r, c);
                k ^= cen; k *= 1099511628211ULL;
                uint16_t mask = 0;
                int bit = 0;
                for (int dr = -1; dr <= 1; ++dr) {
                    for (int dc = -1; dc <= 1; ++dc) {
                        int nr = r + dr, nc = c + dc;
                        if (nr < 0 || nr >= g.h || nc < 0 || nc >= g.w) {
                            mask |= (1U << (bit + 9));
                        } else if (g.at(nr, nc) != bg) {
                            mask |= (1U << bit);
                        }
                        bit++;
                    }
                }
                k ^= mask; k *= 1099511628211ULL;
            } else {
                uint8_t cen = g.at(r, c);
                k ^= cen; k *= 1099511628211ULL;
                static constexpr int c_dr[4] = {-1, 1, 0, 0};
                static constexpr int c_dc[4] = {0, 0, -1, 1};
                uint8_t cmask = 0;
                for (int d = 0; d < 4; ++d) {
                    int nr = r + c_dr[d], nc = c + c_dc[d];
                    if (nr >= 0 && nr < g.h && nc >= 0 && nc < g.w && g.at(nr, nc) == cen) {
                        cmask |= (1U << d);
                    }
                }
                k ^= cmask; k *= 1099511628211ULL;
            }
            return k;
        };

        std::unordered_set<uint64_t> active_keys;
        for (int i = 0; i < task.n_tr && !conflict; ++i) {
            const Grid& in = task.tr_in[i];
            const Grid& out = task.tr_out[i];
            uint8_t bg = infer_bg(in);
            for (int r = 0; r < in.h && !conflict; ++r) {
                for (int c = 0; c < in.w; ++c) {
                    uint64_t k = cell_key(in, r, c, bg);
                    uint8_t iv = in.at(r, c), ov = out.at(r, c);
                    auto it = rule_map.find(k);
                    if (it == rule_map.end()) {
                        rule_map[k] = ov;
                        rule_cnt[k] = 1;
                    } else if (it->second != ov) {
                        conflict = true;
                        break;
                    } else {
                        rule_cnt[k]++;
                    }
                    if (iv != ov) active_keys.insert(k);
                }
            }
        }
        if (conflict || active_keys.empty()) continue;
        // FairlySymbolic-style MDL backward rule deletion: keep ONLY non-identity rules with >= 2 witnesses
        // and verify exact training reconstruction from the compressed rule subset.
        std::unordered_map<uint64_t, uint8_t> mdl_rules;
        bool weak = false;
        for (uint64_t ak : active_keys) {
            if (rule_cnt[ak] < 2) { weak = true; break; }
            mdl_rules[ak] = rule_map[ak];
        }
        if (weak || mdl_rules.size() > (mode == 0 ? 4U : 8U)) continue;
        if (task.n_tr >= 3) {
            bool loocv_ok = true;
            for (int h = 0; h < task.n_tr && loocv_ok; ++h) {
                std::unordered_map<uint64_t, uint8_t> sub_rules;
                for (int i = 0; i < task.n_tr && loocv_ok; ++i) {
                    if (i == h) continue;
                    const Grid& in = task.tr_in[i], &out = task.tr_out[i];
                    uint8_t bg = infer_bg(in);
                    for (int r = 0; r < in.h && loocv_ok; ++r) {
                        for (int c = 0; c < in.w; ++c) {
                            if (in.at(r, c) != out.at(r, c)) {
                                uint64_t k = cell_key(in, r, c, bg);
                                auto it = sub_rules.find(k);
                                if (it == sub_rules.end()) sub_rules[k] = out.at(r, c);
                                else if (it->second != out.at(r, c)) loocv_ok = false;
                            }
                        }
                    }
                }
                if (!loocv_ok || sub_rules.size() != active_keys.size()) { loocv_ok = false; break; }
                const Grid& hin = task.tr_in[h];
                Grid hpred = hin;
                uint8_t hbg = infer_bg(hin);
                for (int r = 0; r < hin.h; ++r) {
                    for (int c = 0; c < hin.w; ++c) {
                        auto it = sub_rules.find(cell_key(hin, r, c, hbg));
                        if (it != sub_rules.end()) hpred.set(r, c, it->second);
                    }
                }
                if (!(hpred == task.tr_out[h])) loocv_ok = false;
            }
            if (!loocv_ok) continue;
        }
        bool train_ok = true;
        for (int i = 0; i < task.n_tr && train_ok; ++i) {
            Grid pred = task.tr_in[i];
            uint8_t bg = infer_bg(task.tr_in[i]);
            for (int r = 0; r < pred.h; ++r) {
                for (int c = 0; c < pred.w; ++c) {
                    uint64_t k = cell_key(task.tr_in[i], r, c, bg);
                    auto it = mdl_rules.find(k);
                    if (it != mdl_rules.end()) pred.set(r, c, it->second);
                }
            }
            if (!(pred == task.tr_out[i])) train_ok = false;
        }
        if (!train_ok) continue;
        if (mdl_rules.size() < 2) continue;

        preds_out.clear();
        for (const auto& te : task.te_in) {
            Grid pred = te;
            uint8_t bg = infer_bg(te);
            for (int r = 0; r < te.h; ++r) {
                for (int c = 0; c < te.w; ++c) {
                    uint64_t k = cell_key(te, r, c, bg);
                    auto it = mdl_rules.find(k);
                    if (it != mdl_rules.end()) pred.set(r, c, it->second);
                }
            }
            preds_out.push_back(std::move(pred));
        }
        name_out = "cpp_motif_ca_" + std::to_string(mode) + "_r" + std::to_string(mdl_rules.size());
        return true;
    }
    return false;
}

// ============================================================================
// Family F: 2-Stage Observational-Equivalence Beam Search Over Core Primitives
// Primitives: identity, rot90/180/270, flipH/V, transpose, crop_fg, gravity(4),
// fill_enclosed_holes, outline_fg, drop_bg_border
// Deduplicates exact training-pair tuples by FNV-1a hash (OE pruning!) + MDL min length.
// ============================================================================
enum PrimOp {
    OP_ROT90 = 0, OP_ROT180, OP_ROT270, OP_FLIPH, OP_FLIPV, OP_TRANS,
    OP_CROP_FG, OP_GRAV_UP, OP_GRAV_DN, OP_GRAV_LF, OP_GRAV_RT,
    OP_FILL_HOLES, OP_COUNT
};

static Grid apply_prim(const Grid& g, int op) {
    int H = g.h, W = g.w;
    if (op == OP_ROT90) {
        Grid o{W, H};
        for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) o.set(c, H - 1 - r, g.at(r, c));
        return o;
    } else if (op == OP_ROT180) {
        Grid o{H, W};
        for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) o.set(H - 1 - r, W - 1 - c, g.at(r, c));
        return o;
    } else if (op == OP_ROT270) {
        Grid o{W, H};
        for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) o.set(W - 1 - c, r, g.at(r, c));
        return o;
    } else if (op == OP_FLIPH) {
        Grid o{H, W};
        for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) o.set(r, W - 1 - c, g.at(r, c));
        return o;
    } else if (op == OP_FLIPV) {
        Grid o{H, W};
        for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) o.set(H - 1 - r, c, g.at(r, c));
        return o;
    } else if (op == OP_TRANS) {
        Grid o{W, H};
        for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) o.set(c, r, g.at(r, c));
        return o;
    } else if (op == OP_CROP_FG) {
        uint8_t bg = infer_bg(g);
        int r0 = H, r1 = -1, c0 = W, c1 = -1;
        for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) if (g.at(r, c) != bg) {
            r0 = std::min(r0, r); r1 = std::max(r1, r); c0 = std::min(c0, c); c1 = std::max(c1, c);
        }
        if (r1 < r0 || c1 < c0) return g;
        Grid o{r1 - r0 + 1, c1 - c0 + 1};
        for (int r = r0; r <= r1; ++r) for (int c = c0; c <= c1; ++c) o.set(r - r0, c - c0, g.at(r, c));
        return o;
    } else if (op >= OP_GRAV_UP && op <= OP_GRAV_RT) {
        uint8_t bg = infer_bg(g);
        Grid o{H, W};
        o.c.fill(bg);
        if (op == OP_GRAV_UP || op == OP_GRAV_DN) {
            for (int c = 0; c < W; ++c) {
                int dst = (op == OP_GRAV_UP) ? 0 : (H - 1);
                int step = (op == OP_GRAV_UP) ? 1 : -1;
                for (int r = (op == OP_GRAV_UP ? 0 : H - 1); r >= 0 && r < H; r += step) {
                    if (g.at(r, c) != bg) { o.set(dst, c, g.at(r, c)); dst += step; }
                }
            }
        } else {
            for (int r = 0; r < H; ++r) {
                int dst = (op == OP_GRAV_LF) ? 0 : (W - 1);
                int step = (op == OP_GRAV_LF) ? 1 : -1;
                for (int c = (op == OP_GRAV_LF ? 0 : W - 1); c >= 0 && c < W; c += step) {
                    if (g.at(r, c) != bg) { o.set(r, dst, g.at(r, c)); dst += step; }
                }
            }
        }
        return o;
    } else if (op == OP_FILL_HOLES) {
        uint8_t bg = infer_bg(g);
        Grid o = g;
        std::array<uint8_t, MAX_CELLS> ext{};
        std::vector<std::pair<int, int>> q;
        for (int r = 0; r < H; ++r) {
            for (int c = 0; c < W; ++c) {
                if ((r == 0 || r == H - 1 || c == 0 || c == W - 1) && g.at(r, c) == bg && !ext[r * W + c]) {
                    ext[r * W + c] = 1;
                    q.push_back({r, c});
                }
            }
        }
        size_t head = 0;
        static constexpr int dr4[4] = {-1, 1, 0, 0};
        static constexpr int dc4[4] = {0, 0, -1, 1};
        while (head < q.size()) {
            auto [r, c] = q[head++];
            for (int d = 0; d < 4; ++d) {
                int nr = r + dr4[d], nc = c + dc4[d];
                if (nr >= 0 && nr < H && nc >= 0 && nc < W && g.at(nr, nc) == bg && !ext[nr * W + nc]) {
                    ext[nr * W + nc] = 1;
                    q.push_back({nr, nc});
                }
            }
        }
        // Fill enclosed bg holes with modal adjacent non-bg color
        for (int r = 0; r < H; ++r) {
            for (int c = 0; c < W; ++c) {
                if (g.at(r, c) == bg && !ext[r * W + c]) {
                    int ncnt[16]{};
                    for (int d = 0; d < 4; ++d) {
                        int nr = r + dr4[d], nc = c + dc4[d];
                        if (nr >= 0 && nr < H && nc >= 0 && nc < W && g.at(nr, nc) != bg) ncnt[g.at(nr, nc) & 15]++;
                    }
                    uint8_t best_c = bg; int best_v = 0;
                    for (int k = 0; k < 10; ++k) if (ncnt[k] > best_v) { best_v = ncnt[k]; best_c = static_cast<uint8_t>(k); }
                    if (best_v > 0) o.set(r, c, best_c);
                }
            }
        }
        return o;
    }
    return g;
}

static bool try_oe_bidir_mitm(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    struct Node {
        std::vector<Grid> grids;
        std::vector<int> ops;
        uint64_t tuple_hash = 0;
    };
    auto hash_tuple = [](const std::vector<Grid>& gs) -> uint64_t {
        uint64_t h = 14695981039346656037ULL;
        for (const auto& g : gs) { h ^= g.hash(); h *= 1099511628211ULL; }
        return h;
    };
    auto inv_op = [](int op) -> int {
        if (op == OP_ROT90) return OP_ROT270;
        if (op == OP_ROT270) return OP_ROT90;
        return op; // ROT180, FLIPH, FLIPV, TRANS are involutions
    };
    static constexpr int INV_OPS[6] = {OP_ROT90, OP_ROT180, OP_ROT270, OP_FLIPH, OP_FLIPV, OP_TRANS};

    // Build forward OE table up to depth 2
    std::unordered_map<uint64_t, Node> fwd_map;
    Node froot;
    froot.grids = task.tr_in;
    froot.tuple_hash = hash_tuple(froot.grids);
    fwd_map.emplace(froot.tuple_hash, froot);

    std::vector<Node> f_frontier;
    f_frontier.push_back(froot);
    for (int d = 1; d <= 2; ++d) {
        std::vector<Node> f_next;
        size_t cap = (d == 1) ? 128 : 48;
        for (const auto& cur : f_frontier) {
            if (task.expired()) return false;
            for (int op = 0; op < OP_COUNT; ++op) {
                Node nxt;
                nxt.ops = cur.ops;
                nxt.ops.push_back(op);
                nxt.grids.reserve(task.n_tr);
                for (int i = 0; i < task.n_tr; ++i) nxt.grids.push_back(apply_prim(cur.grids[i], op));
                nxt.tuple_hash = hash_tuple(nxt.grids);
                if (fwd_map.find(nxt.tuple_hash) == fwd_map.end()) {
                    fwd_map.emplace(nxt.tuple_hash, nxt);
                    if (f_next.size() < cap) f_next.push_back(std::move(nxt));
                }
            }
        }
        f_frontier = std::move(f_next);
    }

    // Search backward from tr_out up to depth 2 over invertible dihedral ops
    std::unordered_set<uint64_t> bseen;
    Node broot;
    broot.grids = task.tr_out;
    broot.tuple_hash = hash_tuple(broot.grids);
    bseen.insert(broot.tuple_hash);

    std::vector<Node> b_frontier;
    b_frontier.push_back(broot);
    for (int bd = 0; bd <= 2; ++bd) {
        for (const auto& bcur : b_frontier) {
            if (task.expired()) return false;
            auto it = fwd_map.find(bcur.tuple_hash);
            if (it != fwd_map.end()) {
                bool eq = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    if (!(it->second.grids[i] == bcur.grids[i])) { eq = false; break; }
                }
                if (eq) {
                    std::vector<int> full_ops = it->second.ops;
                    for (int k = static_cast<int>(bcur.ops.size()) - 1; k >= 0; --k) {
                        full_ops.push_back(inv_op(bcur.ops[k]));
                    }
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid g = te;
                        for (int sop : full_ops) g = apply_prim(g, sop);
                        preds_out.push_back(std::move(g));
                    }
                    name_out = "cpp_oe_bidir_d" + std::to_string(full_ops.size());
                    for (int sop : full_ops) name_out += "_" + std::to_string(sop);
                    return true;
                }
            }
        }
        if (bd == 2) break;
        std::vector<Node> b_next;
        for (const auto& bcur : b_frontier) {
            for (int op : INV_OPS) {
                Node bnxt;
                bnxt.ops = bcur.ops;
                bnxt.ops.push_back(op);
                bnxt.grids.reserve(task.n_tr);
                for (int i = 0; i < task.n_tr; ++i) bnxt.grids.push_back(apply_prim(bcur.grids[i], op));
                bnxt.tuple_hash = hash_tuple(bnxt.grids);
                if (bseen.insert(bnxt.tuple_hash).second && b_next.size() < 48) {
                    b_next.push_back(std::move(bnxt));
                }
            }
        }
        b_frontier = std::move(b_next);
    }
    return false;
}

static bool try_oe_beam_3stage(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    struct Node {
        std::vector<Grid> grids;
        std::vector<int> ops;
        uint64_t tuple_hash = 0;
    };
    auto hash_tuple = [](const std::vector<Grid>& gs) -> uint64_t {
        uint64_t h = 14695981039346656037ULL;
        for (const auto& g : gs) { h ^= g.hash(); h *= 1099511628211ULL; }
        return h;
    };
    auto is_solved = [&](const std::vector<Grid>& gs) -> bool {
        for (int i = 0; i < task.n_tr; ++i) if (!(gs[i] == task.tr_out[i])) return false;
        return true;
    };

    std::unordered_set<uint64_t> seen;
    Node root;
    root.grids = task.tr_in;
    root.tuple_hash = hash_tuple(root.grids);
    seen.insert(root.tuple_hash);

    std::vector<Node> frontier;
    frontier.push_back(root);

    for (int depth = 1; depth <= 3; ++depth) {
        std::vector<Node> next_frontier;
        size_t cap = (depth == 1) ? 48 : 28;
        for (const auto& cur : frontier) {
            if (task.expired()) return false;
            for (int op = 0; op < OP_COUNT; ++op) {
                if (task.expired()) return false;
                Node nxt;
                nxt.ops = cur.ops;
                nxt.ops.push_back(op);
                nxt.grids.reserve(task.n_tr);
                for (int i = 0; i < task.n_tr; ++i) nxt.grids.push_back(apply_prim(cur.grids[i], op));
                if (is_solved(nxt.grids)) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid g = te;
                        for (int sop : nxt.ops) g = apply_prim(g, sop);
                        preds_out.push_back(std::move(g));
                    }
                    name_out = "cpp_oe_beam_d" + std::to_string(depth);
                    for (int sop : nxt.ops) name_out += "_" + std::to_string(sop);
                    return true;
                }
                nxt.tuple_hash = hash_tuple(nxt.grids);
                if (seen.insert(nxt.tuple_hash).second && next_frontier.size() < cap) {
                    next_frontier.push_back(std::move(nxt));
                }
            }
        }
        frontier = std::move(next_frontier);
    }
    return false;
}

// ============================================================================
// Family C3: Concentric Chebyshev Band Folding (1D stripe sequence -> 2D nested rings)
// ============================================================================
static bool try_concentric_band_fold(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 1) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_out[i].h != task.tr_out[i].w || task.tr_out[i].h > MAX_DIM) return false;
    }
    for (int axis = 0; axis <= 1; ++axis) { // 0=uniform rows, 1=uniform cols
        for (int s_adj = -2; s_adj <= 0; ++s_adj) { // S = 2*N + s_adj (-2, -1, 0)
            for (int rev = 0; rev <= 1; ++rev) {
                auto apply_fold = [&](const Grid& in, Grid& out) -> bool {
                    std::vector<uint8_t> seq;
                    if (axis == 0) {
                        for (int r = 0; r < in.h; ++r) {
                            uint8_t c0 = in.at(r, 0);
                            for (int c = 1; c < in.w; ++c) if (in.at(r, c) != c0) return false;
                            seq.push_back(c0);
                        }
                    } else {
                        for (int c = 0; c < in.w; ++c) {
                            uint8_t c0 = in.at(0, c);
                            for (int r = 1; r < in.h; ++r) if (in.at(r, c) != c0) return false;
                            seq.push_back(c0);
                        }
                    }
                    int N = static_cast<int>(seq.size());
                    int S = 2 * N + s_adj;
                    if (S <= 0 || S > MAX_DIM) return false;
                    out = Grid{S, S};
                    for (int r = 0; r < S; ++r) {
                        for (int c = 0; c < S; ++c) {
                            int d = std::min(std::min(r, S - 1 - r), std::min(c, S - 1 - c));
                            if (d >= N) d = N - 1;
                            int idx = rev ? (N - 1 - d) : d;
                            out.set(r, c, seq[idx]);
                        }
                    }
                    return true;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred;
                    if (!apply_fold(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid pred;
                        if (!apply_fold(te, pred)) return false;
                        preds_out.push_back(std::move(pred));
                    }
                    name_out = "cpp_concentric_band_" + std::to_string(axis) + "_" + std::to_string(s_adj) + "_" + std::to_string(rev);
                    return true;
                }
            }
        }
    }
    return false;
}

// ============================================================================
// Family C4: Color-Keyed Anchor Docking (multi-color core + peripheral same-color shapes)
// ============================================================================
static bool try_color_anchor_dock(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 1) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }
    auto d4_cell = [](int r, int c, int h, int w, int ori, int& out_r, int& out_c) {
        if (ori == 0) { out_r = r; out_c = c; }
        else if (ori == 1) { out_r = c; out_c = h - 1 - r; }
        else if (ori == 2) { out_r = h - 1 - r; out_c = w - 1 - c; }
        else if (ori == 3) { out_r = w - 1 - c; out_c = r; }
        else if (ori == 4) { out_r = r; out_c = w - 1 - c; }
        else if (ori == 5) { out_r = h - 1 - r; out_c = c; }
        else if (ori == 6) { out_r = c; out_c = r; }
        else { out_r = w - 1 - c; out_c = h - 1 - r; }
    };
    auto apply_dock = [&](const Grid& in, Grid& out) -> bool {
        uint8_t bg = infer_bg(in);
        auto multi_comps = extract_components(in, bg, true, false);
        // Find the unique multi-color anchor component (>= 3 distinct non-bg colors)
        int anchor_idx = -1;
        std::array<uint8_t, MAX_CELLS> in_anchor{};
        for (int ci = 0; ci < static_cast<int>(multi_comps.size()); ++ci) {
            bool cseen[10]{};
            int n_cols = 0;
            for (auto [r, c] : multi_comps[ci].cells) {
                uint8_t v = in.at(r, c);
                if (!cseen[v & 15]) { cseen[v & 15] = true; n_cols++; }
            }
            if (n_cols >= 3) {
                if (anchor_idx >= 0) return false; // ambiguous multiple multi-color anchors
                anchor_idx = ci;
            }
        }
        if (anchor_idx < 0) return false;
        const Component& anchor = multi_comps[anchor_idx];
        for (auto [r, c] : anchor.cells) in_anchor[r * in.w + c] = 1;

        out = Grid{in.h, in.w};
        out.c.fill(bg);
        for (auto [r, c] : anchor.cells) out.set(r, c, in.at(r, c));

        // Extract non-anchor satellites using 8-connectivity (handles diagonal prongs like 33 / 3..3)
        double anc_cr = 0.5 * (anchor.min_r + anchor.max_r);
        double anc_cc = 0.5 * (anchor.min_c + anchor.max_c);
        Grid sat_grid = in;
        for (auto [r, c] : anchor.cells) sat_grid.set(r, c, bg);
        auto sats = extract_components(sat_grid, bg, true, true);

        // Find each anchor color's extreme side vector relative to anchor center
        for (const Component& sat : sats) {
            uint8_t sc = sat.color;
            // Collect anchor cells of color sc
            std::vector<std::pair<int, int>> anc_sc;
            for (auto [r, c] : anchor.cells) if (in.at(r, c) == sc) anc_sc.push_back({r, c});
            if (anc_sc.empty()) continue;
            int ar_sum = 0, ac_sum = 0;
            for (auto [r, c] : anc_sc) { ar_sum += r; ac_sum += c; }
            double ar_m = static_cast<double>(ar_sum) / anc_sc.size();
            double ac_m = static_cast<double>(ac_sum) / anc_sc.size();
            double dr_v = ar_m - anc_cr, dc_v = ac_m - anc_cc;
            // Cardinal outward direction from anchor center toward color sc
            int dir_r = 0, dir_c = 0;
            if (std::abs(dr_v) >= std::abs(dc_v)) dir_r = (dr_v >= 0 ? 1 : -1);
            else dir_c = (dc_v >= 0 ? 1 : -1);

            // Try D4 orientations of sat so that sat's contact face docks adjacent (1 step outward) to anc_sc without colliding
            int sh = sat.max_r - sat.min_r + 1, sw = sat.max_c - sat.min_c + 1;
            int target_r = anc_sc[0].first, target_c = anc_sc[0].second;
            for (auto [r, c] : anc_sc) {
                if (dir_r > 0 && r > target_r) target_r = r;
                if (dir_r < 0 && r < target_r) target_r = r;
                if (dir_c > 0 && c > target_c) target_c = c;
                if (dir_c < 0 && c < target_c) target_c = c;
            }
            int anc_min_r = 32, anc_max_r = -1, anc_min_c = 32, anc_max_c = -1;
            for (auto [r, c] : anc_sc) {
                anc_min_r = std::min(anc_min_r, r); anc_max_r = std::max(anc_max_r, r);
                anc_min_c = std::min(anc_min_c, c); anc_max_c = std::max(anc_max_c, c);
            }

            int best_ori = -1;
            int best_adj = -1;
            int best_br = 0, best_bc = 0;
            std::vector<std::pair<int, int>> best_pts;

            for (int ori = 0; ori < 8; ++ori) {
                int oh = (ori == 1 || ori == 3 || ori == 6 || ori == 7) ? sw : sh;
                int ow = (ori == 1 || ori == 3 || ori == 6 || ori == 7) ? sh : sw;
                std::vector<std::pair<int, int>> rel_pts;
                rel_pts.reserve(sat.cells.size());
                for (auto [r, c] : sat.cells) {
                    int rr, cc;
                    d4_cell(r - sat.min_r, c - sat.min_c, sh, sw, ori, rr, cc);
                    rel_pts.push_back({rr, cc});
                }
                int base_r = (dir_r > 0) ? (target_r + 1) : ((dir_r < 0) ? (target_r - oh) : ((anc_min_r + anc_max_r + 1 - oh) / 2));
                int base_c = (dir_c > 0) ? (target_c + 1) : ((dir_c < 0) ? (target_c - ow) : ((anc_min_c + anc_max_c + 1 - ow) / 2));
                // Check bounds, non-overlap, and exact flush-lock adjacency to anc_sc
                bool ok_pos = true;
                int adj_hits = 0;
                int contact_cells = 0;
                for (auto [rr, cc] : rel_pts) {
                    int pr = base_r + rr, pc = base_c + cc;
                    if (pr < 0 || pr >= in.h || pc < 0 || pc >= in.w || out.at(pr, pc) != bg) { ok_pos = false; break; }
                    if ((dir_r != 0 && pr == target_r + dir_r) || (dir_c != 0 && pc == target_c + dir_c)) contact_cells++;
                    for (auto [ar, ac] : anc_sc) if (std::abs(pr - ar) + std::abs(pc - ac) == 1) adj_hits++;
                }
                int n_anc = static_cast<int>(anc_sc.size());
                // Check bilateral symmetry perpendicular to the docking axis (e.g. vertical sym when docking horizontally)
                bool perp_sym = true;
                std::vector<uint8_t> occ(oh * ow, 0);
                for (auto [rr, cc] : rel_pts) occ[rr * ow + cc] = 1;
                for (auto [rr, cc] : rel_pts) {
                    int mr = (dir_c != 0) ? (oh - 1 - rr) : rr;
                    int mc = (dir_r != 0) ? (ow - 1 - cc) : cc;
                    if (!occ[mr * ow + mc]) { perp_sym = false; break; }
                }
                int score = (adj_hits >= n_anc ? 100 : 0) + (contact_cells == n_anc ? 1000 : 0) + (perp_sym ? 500 : 0) + adj_hits - std::abs(contact_cells - n_anc);
                if (ok_pos && adj_hits >= n_anc && score > best_adj) {
                    best_adj = score;
                    best_ori = ori;
                    best_br = base_r;
                    best_bc = base_c;
                    best_pts = std::move(rel_pts);
                }
            }
            if (best_ori < 0) return false;
            for (auto [rr, cc] : best_pts) out.set(best_br + rr, best_bc + cc, sc);
        }
        return true;
    };

    bool ok = true;
    for (int i = 0; i < task.n_tr; ++i) {
        Grid pred;
        if (!apply_dock(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
    }
    if (!ok) return false;
    preds_out.clear();
    for (const auto& te : task.te_in) {
        Grid pred;
        if (!apply_dock(te, pred)) return false;
        preds_out.push_back(std::move(pred));
    }
    name_out = "cpp_color_anchor_dock";
    return true;
}

// ============================================================================
// Family C5: 1D Arithmetic Stride & Sentinel-Bounded Lattice Extrapolation
// Along rows or cols, >=2 collinear same-color markers induce an arithmetic
// stride d; an optional sentinel color on the line bounds & recolors the ray.
// ============================================================================
static bool try_1d_periodic_stride_extrapolate(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 1) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }

    for (int axis = 0; axis <= 1; ++axis) { // 0 = rows, 1 = cols
        auto apply_stride = [&](const Grid& in, Grid& out) -> bool {
            uint8_t bg = infer_bg(in);
            out = in;
            int n_lines = (axis == 0) ? in.h : in.w;
            int L = (axis == 0) ? in.w : in.h;
            for (int li = 0; li < n_lines; ++li) {
                std::vector<std::pair<int, uint8_t>> pts;
                int c_cnt[10]{};
                for (int p = 0; p < L; ++p) {
                    uint8_t v = (axis == 0) ? in.at(li, p) : in.at(p, li);
                    if (v != bg && v < 10) {
                        pts.push_back({p, v});
                        c_cnt[v]++;
                    }
                }
                if (pts.size() < 2) continue;
                int rep_c = -1;
                for (int k = 0; k < 10; ++k) {
                    if (c_cnt[k] >= 2) {
                        if (rep_c >= 0) { rep_c = -2; break; }
                        rep_c = k;
                    }
                }
                if (rep_c < 0) continue;

                std::vector<int> rep_pos;
                std::vector<std::pair<int, uint8_t>> others;
                for (auto [p, v] : pts) {
                    if (v == static_cast<uint8_t>(rep_c)) rep_pos.push_back(p);
                    else others.push_back({p, v});
                }
                int d = rep_pos[1] - rep_pos[0];
                if (d <= 0) continue;
                bool uniform = true;
                for (size_t k = 2; k < rep_pos.size(); ++k) {
                    if ((rep_pos[k] - rep_pos[0]) % d != 0) { uniform = false; break; }
                }
                if (!uniform) continue;

                int start_p = rep_pos[0];
                int lo = start_p % d, hi = L - 1;
                uint8_t paint_c = static_cast<uint8_t>(rep_c);
                bool has_on_lattice_sentinel = false;
                if (others.size() == 1) {
                    int sp = others[0].first;
                    if (((sp - start_p) % d + d) % d == 0) {
                        has_on_lattice_sentinel = true;
                        paint_c = others[0].second;
                        lo = std::min(rep_pos.front(), sp);
                        hi = std::max(rep_pos.back(), sp);
                    }
                } else if (others.size() > 1) {
                    continue;
                }

                for (int p = start_p % d; p < L; p += d) {
                    if (has_on_lattice_sentinel && (p < lo || p > hi)) continue;
                    uint8_t cur_v = (axis == 0) ? out.at(li, p) : out.at(p, li);
                    if (cur_v == bg || cur_v == static_cast<uint8_t>(rep_c) || cur_v == paint_c) {
                        if (axis == 0) out.set(li, p, paint_c);
                        else out.set(p, li, paint_c);
                    }
                }
            }
            return true;
        };

        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid pred;
            if (!apply_stride(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            for (const auto& te : task.te_in) {
                Grid pred;
                if (!apply_stride(te, pred)) return false;
                preds_out.push_back(std::move(pred));
            }
            name_out = "cpp_1d_stride_" + std::to_string(axis);
            return true;
        }
    }
    return false;
}

// ============================================================================
// Family F: Co-Evolving Object-Relational Recolor & Enclosure Propagation
// Parses components (conn8 x mono) and discovers exact attribute/relation
// recolorings (enclosure propagation, area-extremal, unique/repeated shape)
// verified with zero exceptions across 100% of training pairs.
// ============================================================================
static bool try_object_relational_recolor(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }

    // Collect candidate destination colors appearing in tr_out[0]
    std::vector<uint8_t> dst_cols;
    {
        bool seen[10]{};
        for (int r = 0; r < task.tr_out[0].h; ++r)
            for (int c = 0; c < task.tr_out[0].w; ++c)
                seen[task.tr_out[0].at(r, c) & 15] = true;
        for (int k = 0; k < 10; ++k) if (seen[k]) dst_cols.push_back(static_cast<uint8_t>(k));
    }

    for (int conn8 = 0; conn8 <= 1; ++conn8) {
        // Mode 0: Strict bbox enclosure propagation (0=inner->outer color, 1=outer->inner color)
        for (int enc_dir = 0; enc_dir <= 1; ++enc_dir) {
            auto apply_enc = [&](const Grid& in, Grid& out) -> bool {
                out = in;
                uint8_t bg = infer_bg(in);
                auto comps = extract_components(in, bg, conn8 != 0, true);
                if (comps.size() < 2) return false;
                bool changed = false;
                for (size_t i = 0; i < comps.size(); ++i) {
                    const auto& inner = comps[i];
                    for (size_t j = 0; j < comps.size(); ++j) {
                        if (i == j) continue;
                        const auto& outer = comps[j];
                        if (outer.area <= inner.area) continue;
                        if (outer.min_r < inner.min_r && inner.max_r < outer.max_r &&
                            outer.min_c < inner.min_c && inner.max_c < outer.max_c) {
                            uint8_t new_c = (enc_dir == 0) ? inner.color : outer.color;
                            const auto& tgt = (enc_dir == 0) ? outer : inner;
                            for (auto [r, c] : tgt.cells) out.set(r, c, new_c);
                            changed = true;
                            break;
                        }
                    }
                }
                return changed;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid pred;
                if (!apply_enc(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                for (const auto& te : task.te_in) {
                    Grid pred;
                    if (!apply_enc(te, pred)) return false;
                    preds_out.push_back(std::move(pred));
                }
                name_out = "cpp_obj_enclosure_" + std::to_string(conn8) + "_" + std::to_string(enc_dir);
                return true;
            }
        }

        // Mode 1: Relational predicate recolor (0=max_area, 1=min_area, 2=unique_shape, 3=repeated_shape)
        for (int rel = 0; rel <= 3; ++rel) {
            for (uint8_t dst_c : dst_cols) {
                if (task.expired()) return false;
                auto apply_rel = [&](const Grid& in, Grid& out) -> bool {
                    out = in;
                    uint8_t bg = infer_bg(in);
                    auto comps = extract_components(in, bg, conn8 != 0, true);
                    if (comps.size() < 2) return false;
                    int max_a = -1, min_a = 10000;
                    std::unordered_map<uint64_t, int> sh_cnt;
                    for (const auto& cp : comps) {
                        max_a = std::max(max_a, cp.area);
                        min_a = std::min(min_a, cp.area);
                        sh_cnt[cp.shape_hash]++;
                    }
                    bool any = false;
                    for (const auto& cp : comps) {
                        bool match = false;
                        if (rel == 0) match = (cp.area == max_a);
                        else if (rel == 1) match = (cp.area == min_a);
                        else if (rel == 2) match = (sh_cnt[cp.shape_hash] == 1);
                        else if (rel == 3) match = (sh_cnt[cp.shape_hash] >= 2);
                        if (match) {
                            for (auto [r, c] : cp.cells) out.set(r, c, dst_c);
                            any = true;
                        }
                    }
                    return any;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred;
                    if (!apply_rel(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid pred;
                        if (!apply_rel(te, pred)) return false;
                        preds_out.push_back(std::move(pred));
                    }
                    name_out = "cpp_obj_rel_recolor_" + std::to_string(conn8) + "_" + std::to_string(rel) + "_" + std::to_string(dst_c);
                    return true;
                }
            }
        }
    }
    return false;
}

// ============================================================================
// Family G: 2D Periodic Tile Lattice Extrapolation & Seed-Stencil Projection
// Mode 0: Infers smallest 2D period (pr, pc) from non-bg cells and completes bg/mask cells.
// Mode 1: Co-evolves a per-seed-color stencil (dr, dc -> out_color) with >=2 train witnesses
//         (FairlySymbolic-style MDL backward pruning) and projects onto all matching seeds.
// ============================================================================
static bool try_2d_periodic_template_project(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }

    // Mode 0: 2D Periodic lattice completion (smallest period pr x pc <= H/2 x W/2)
    int max_pr = std::min(10, task.tr_in[0].h / 2);
    int max_pc = std::min(10, task.tr_in[0].w / 2);
    for (int fill_mode = 0; fill_mode <= 1; ++fill_mode) { // 0=fill bg only, 1=fill all cells from consensus lattice
        for (int pr = 2; pr <= max_pr; ++pr) {
            for (int pc = 2; pc <= max_pc; ++pc) {
                if (task.expired()) return false;
                auto apply_2d_lat = [&](const Grid& in, Grid& out) -> bool {
                    uint8_t bg = infer_bg(in);
                    out = in;
                    std::vector<uint8_t> tile(static_cast<size_t>(pr * pc), 255);
                    for (int rr = 0; rr < pr; ++rr) {
                        for (int cc = 0; cc < pc; ++cc) {
                            int cnt[16]{};
                            for (int r = rr; r < in.h; r += pr) {
                                for (int c = cc; c < in.w; c += pc) {
                                    uint8_t v = in.at(r, c);
                                    if (v != bg && v < 10) cnt[v]++;
                                }
                            }
                            int best_c = -1, best_v = 0;
                            for (int k = 0; k < 10; ++k) {
                                if (cnt[k] > best_v) { best_v = cnt[k]; best_c = k; }
                            }
                            if (best_c >= 0) tile[static_cast<size_t>(rr * pc + cc)] = static_cast<uint8_t>(best_c);
                        }
                    }
                    for (int r = 0; r < in.h; ++r) {
                        for (int c = 0; c < in.w; ++c) {
                            uint8_t tv = tile[static_cast<size_t>((r % pr) * pc + (c % pc))];
                            if (tv == 255) continue;
                            if (fill_mode == 0) {
                                if (out.at(r, c) == bg) out.set(r, c, tv);
                            } else {
                                out.set(r, c, tv);
                            }
                        }
                    }
                    return true;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred;
                    apply_2d_lat(task.tr_in[i], pred);
                    if (!(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid pred;
                        apply_2d_lat(te, pred);
                        preds_out.push_back(std::move(pred));
                    }
                    name_out = "cpp_2d_lattice_" + std::to_string(fill_mode) + "_" + std::to_string(pr) + "x" + std::to_string(pc);
                    return true;
                }
            }
        }
    }

    // Mode 1: Co-evolved singleton seed -> relative stencil projection (radius <= 2, >= 2 train witnesses)
    for (int seed_c = 0; seed_c < 10; ++seed_c) {
        std::map<std::pair<int, int>, std::pair<uint8_t, int>> consensus;
        std::set<std::pair<int, int>> conflicted;
        int seed_hits = 0;
        for (int i = 0; i < task.n_tr; ++i) {
            const Grid& in = task.tr_in[i];
            const Grid& out = task.tr_out[i];
            uint8_t bg = infer_bg(in);
            if (static_cast<uint8_t>(seed_c) == bg) { seed_hits = 0; break; }
            for (int r = 0; r < in.h; ++r) {
                for (int c = 0; c < in.w; ++c) {
                    if (in.at(r, c) != static_cast<uint8_t>(seed_c)) continue;
                    seed_hits++;
                    for (int dr = -2; dr <= 2; ++dr) {
                        for (int dc = -2; dc <= 2; ++dc) {
                            int nr = r + dr, nc = c + dc;
                            if (nr < 0 || nr >= in.h || nc < 0 || nc >= in.w) continue;
                            if (in.at(nr, nc) != bg && !(dr == 0 && dc == 0)) continue;
                            uint8_t ov = out.at(nr, nc);
                            std::pair<int, int> key{dr, dc};
                            if (conflicted.count(key)) continue;
                            auto it = consensus.find(key);
                            if (it == consensus.end()) {
                                consensus[key] = {ov, 1};
                            } else if (it->second.first != ov) {
                                consensus.erase(it);
                                conflicted.insert(key);
                            } else {
                                it->second.second++;
                            }
                        }
                    }
                }
            }
        }
        if (seed_hits < 2 || consensus.empty()) continue;
        // Keep only offsets where ov != bg and witness count >= 2 (MDL pruning)
        std::vector<std::tuple<int, int, uint8_t>> stencil;
        for (const auto& [off, vc] : consensus) {
            if (vc.second >= 2 && vc.first != 0) {
                stencil.emplace_back(off.first, off.second, vc.first);
            }
        }
        if (stencil.empty() || stencil.size() > 25) continue;
        auto apply_stencil = [&](const Grid& in, Grid& out) -> bool {
            uint8_t bg = infer_bg(in);
            if (static_cast<uint8_t>(seed_c) == bg) return false;
            out = in;
            for (int r = 0; r < in.h; ++r) {
                for (int c = 0; c < in.w; ++c) {
                    if (in.at(r, c) != static_cast<uint8_t>(seed_c)) continue;
                    for (const auto& [dr, dc, col] : stencil) {
                        int nr = r + dr, nc = c + dc;
                        if (nr >= 0 && nr < in.h && nc >= 0 && nc < in.w && (in.at(nr, nc) == bg || (dr == 0 && dc == 0))) {
                            out.set(nr, nc, col);
                        }
                    }
                }
            }
            return true;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid pred;
            if (!apply_stencil(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            for (const auto& te : task.te_in) {
                Grid pred;
                if (!apply_stencil(te, pred)) return false;
                preds_out.push_back(std::move(pred));
            }
            name_out = "cpp_seed_stencil_" + std::to_string(seed_c) + "_" + std::to_string(stencil.size());
            return true;
        }
    }
    return false;
}

// ============================================================================
// Family H: Kronecker Self-Tiling & Nested Periodic Concentric Band Generation
// Covers 48/120 ARC-AGI-2 periodic-band outputs + fractal cell-as-tile expansion.
// ============================================================================
static bool try_periodic_band_and_subgrid_generate(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;

    // Mode 0: Kronecker self-tiling (in: HxW -> out: H^2 x W^2 <= 32x32)
    bool kron_ok = true;
    for (int i = 0; i < task.n_tr; ++i) {
        int oh = task.tr_in[i].h * task.tr_in[i].h;
        int ow = task.tr_in[i].w * task.tr_in[i].w;
        if (oh > MAX_DIM || ow > MAX_DIM || task.tr_out[i].h != oh || task.tr_out[i].w != ow) {
            kron_ok = false;
            break;
        }
    }
    if (kron_ok) {
        for (int kmode = 0; kmode <= 2; ++kmode) { // 0=stamp original on non-bg, 1=stamp recolored by cell, 2=stamp on bg
            auto apply_kron = [&](const Grid& in, Grid& out) -> bool {
                int H = in.h, W = in.w;
                if (H * H > MAX_DIM || W * W > MAX_DIM) return false;
                uint8_t bg = infer_bg(in);
                out = Grid{H * H, W * W};
                out.c.fill(bg);
                for (int r = 0; r < H; ++r) {
                    for (int c = 0; c < W; ++c) {
                        uint8_t cell_v = in.at(r, c);
                        bool active = (kmode == 2) ? (cell_v == bg) : (cell_v != bg);
                        if (!active) continue;
                        for (int sr = 0; sr < H; ++sr) {
                            for (int sc = 0; sc < W; ++sc) {
                                uint8_t sv = in.at(sr, sc);
                                if (sv != bg) {
                                    out.set(r * H + sr, c * W + sc, (kmode == 1) ? cell_v : sv);
                                }
                            }
                        }
                    }
                }
                return true;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid pred;
                if (!apply_kron(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                for (const auto& te : task.te_in) {
                    Grid pred;
                    if (!apply_kron(te, pred)) return false;
                    preds_out.push_back(std::move(pred));
                }
                name_out = "cpp_kronecker_tile_" + std::to_string(kmode);
                return true;
            }
        }
    }

    // Mode 1: Nested Periodic Concentric Chebyshev Ring Generation from Input Palette
    bool same_dim = true;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) { same_dim = false; break; }
    }
    if (same_dim) {
        for (int ord = 0; ord <= 3; ++ord) { // 0=first-seen, 1=ascending color, 2=desc freq, 3=asc freq
            for (int rev = 0; rev <= 1; ++rev) {
                auto apply_pband = [&](const Grid& in, Grid& out) -> bool {
                    uint8_t bg = infer_bg(in);
                    int cnt[10]{};
                    std::vector<uint8_t> first_seen;
                    bool seen[10]{};
                    for (int r = 0; r < in.h; ++r) {
                        for (int c = 0; c < in.w; ++c) {
                            uint8_t v = in.at(r, c);
                            if (v != bg && v < 10) {
                                cnt[v]++;
                                if (!seen[v]) { seen[v] = true; first_seen.push_back(v); }
                            }
                        }
                    }
                    if (first_seen.size() < 2) return false;
                    std::vector<uint8_t> pal = first_seen;
                    if (ord == 1) std::sort(pal.begin(), pal.end());
                    else if (ord == 2) std::stable_sort(pal.begin(), pal.end(), [&](uint8_t a, uint8_t b){ return cnt[a] > cnt[b]; });
                    else if (ord == 3) std::stable_sort(pal.begin(), pal.end(), [&](uint8_t a, uint8_t b){ return cnt[a] < cnt[b]; });
                    if (rev) std::reverse(pal.begin(), pal.end());
                    int P = static_cast<int>(pal.size());
                    out = Grid{in.h, in.w};
                    for (int r = 0; r < in.h; ++r) {
                        for (int c = 0; c < in.w; ++c) {
                            int d = std::min(std::min(r, in.h - 1 - r), std::min(c, in.w - 1 - c));
                            out.set(r, c, pal[d % P]);
                        }
                    }
                    return true;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred;
                    if (!apply_pband(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid pred;
                        if (!apply_pband(te, pred)) return false;
                        preds_out.push_back(std::move(pred));
                    }
                    name_out = "cpp_periodic_band_gen_" + std::to_string(ord) + "_" + std::to_string(rev);
                    return true;
                }
            }
        }
    }
    return false;
}

// ============================================================================
// Family I: Multi-Object Rigid Gravity Pack & Template-to-Marker Stamping
// Handles component-count-changing multi-object transformations (109/120 ARC-2 class).
// ============================================================================
static bool try_object_transform_and_stamp(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }

    // Mode 0: Rigid Component Gravity Pack (0=U, 1=D, 2=L, 3=R)
    static constexpr int gdr[4] = {-1, 1, 0, 0};
    static constexpr int gdc[4] = {0, 0, -1, 1};
    for (int dir = 0; dir < 4; ++dir) {
        for (int conn8 = 0; conn8 <= 1; ++conn8) {
            for (int mono = 1; mono >= 0; --mono) {
                if (task.expired()) return false;
                auto apply_grav = [&](const Grid& in, Grid& out) -> bool {
                    uint8_t bg = infer_bg(in);
                    auto comps = extract_components(in, bg, conn8 != 0, mono != 0);
                    if (comps.empty()) return false;
                    // Sort components in direction of travel so frontmost settles first
                    std::vector<int> order(comps.size());
                    for (size_t i = 0; i < comps.size(); ++i) order[i] = static_cast<int>(i);
                    std::sort(order.begin(), order.end(), [&](int a, int b) {
                        if (dir == 0) return comps[a].min_r < comps[b].min_r;
                        if (dir == 1) return comps[a].max_r > comps[b].max_r;
                        if (dir == 2) return comps[a].min_c < comps[b].min_c;
                        return comps[a].max_c > comps[b].max_c;
                    });
                    out = Grid{in.h, in.w};
                    out.c.fill(bg);
                    int total_shift = 0;
                    for (int ci : order) {
                        const auto& cp = comps[ci];
                        int shift = 0;
                        while (true) {
                            int nshift = shift + 1;
                            bool fits = true;
                            for (auto [r, c] : cp.cells) {
                                int nr = r + gdr[dir] * nshift;
                                int nc = c + gdc[dir] * nshift;
                                if (nr < 0 || nr >= in.h || nc < 0 || nc >= in.w || out.at(nr, nc) != bg) {
                                    fits = false;
                                    break;
                                }
                            }
                            if (!fits) break;
                            shift = nshift;
                        }
                        total_shift += shift;
                        for (auto [r, c] : cp.cells) {
                            out.set(r + gdr[dir] * shift, c + gdc[dir] * shift, in.at(r, c));
                        }
                    }
                    return total_shift > 0;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred;
                    if (!apply_grav(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid pred;
                        if (!apply_grav(te, pred)) return false;
                        preds_out.push_back(std::move(pred));
                    }
                    name_out = "cpp_obj_gravity_" + std::to_string(dir) + "_" + std::to_string(conn8) + "_" + std::to_string(mono);
                    return true;
                }
            }
        }
    }

    // Mode 1: Largest Multi-Cell Template Stamped onto Singleton Markers
    for (int conn8 = 0; conn8 <= 1; ++conn8) {
        for (int recolor = 0; recolor <= 1; ++recolor) { // 0=keep template colors, 1=recolor to marker color
            for (int anchor_mode = 0; anchor_mode <= 1; ++anchor_mode) { // 0=center, 1=top-left
                auto apply_stamp = [&](const Grid& in, Grid& out) -> bool {
                    uint8_t bg = infer_bg(in);
                    auto comps = extract_components(in, bg, conn8 != 0, false);
                    int tpl_idx = -1, best_a = 1;
                    for (int i = 0; i < static_cast<int>(comps.size()); ++i) {
                        if (comps[i].area > best_a) { best_a = comps[i].area; tpl_idx = i; }
                    }
                    if (tpl_idx < 0) return false;
                    const Component& tpl = comps[tpl_idx];
                    int ar = (anchor_mode == 0) ? (tpl.min_r + tpl.max_r) / 2 : tpl.min_r;
                    int ac = (anchor_mode == 0) ? (tpl.min_c + tpl.max_c) / 2 : tpl.min_c;
                    out = in;
                    int stamped = 0;
                    for (int i = 0; i < static_cast<int>(comps.size()); ++i) {
                        if (i == tpl_idx || comps[i].area != 1) continue;
                        auto [mr, mc] = comps[i].cells[0];
                        uint8_t mcol = in.at(mr, mc);
                        stamped++;
                        for (auto [tr, tc] : tpl.cells) {
                            int nr = mr + (tr - ar);
                            int nc = mc + (tc - ac);
                            if (nr >= 0 && nr < in.h && nc >= 0 && nc < in.w) {
                                out.set(nr, nc, recolor ? mcol : in.at(tr, tc));
                            }
                        }
                    }
                    return stamped > 0;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred;
                    if (!apply_stamp(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid pred;
                        if (!apply_stamp(te, pred)) return false;
                        preds_out.push_back(std::move(pred));
                    }
                    name_out = "cpp_obj_stamp_" + std::to_string(conn8) + "_" + std::to_string(recolor) + "_" + std::to_string(anchor_mode);
                    return true;
                }
            }
        }
    }
    return false;
}

// ============================================================================
// Family J: Enclosed-Region Topological Fill & Per-Component Bounding-Box Fill
// ============================================================================
static bool try_enclosed_region_and_bbox_fill(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }

    // Collect candidate fill colors appearing in tr_out[0]
    std::vector<uint8_t> out_cols;
    {
        bool seen[10]{};
        for (int r = 0; r < task.tr_out[0].h; ++r)
            for (int c = 0; c < task.tr_out[0].w; ++c) {
                uint8_t v = task.tr_out[0].at(r, c);
                if (v < 10 && !seen[v]) { seen[v] = true; out_cols.push_back(v); }
            }
    }
    static constexpr int dr4[4] = {-1, 1, 0, 0};
    static constexpr int dc4[4] = {0, 0, -1, 1};

    // Mode 0: Uniform enclosed bg-hole fill with color fc (keep border or erase border to bg)
    for (int erase_fg = 0; erase_fg <= 1; ++erase_fg) {
        for (uint8_t fc : out_cols) {
            auto apply_holes = [&](const Grid& in, Grid& out) -> bool {
                int H = in.h, W = in.w;
                uint8_t bg = infer_bg(in);
                if (fc == bg) return false;
                std::array<uint8_t, MAX_CELLS> ext{};
                std::vector<std::pair<int, int>> q;
                for (int r = 0; r < H; ++r) {
                    for (int c = 0; c < W; ++c) {
                        if ((r == 0 || r == H - 1 || c == 0 || c == W - 1) && in.at(r, c) == bg && !ext[r * W + c]) {
                            ext[r * W + c] = 1;
                            q.push_back({r, c});
                        }
                    }
                }
                size_t head = 0;
                while (head < q.size()) {
                    auto [r, c] = q[head++];
                    for (int d = 0; d < 4; ++d) {
                        int nr = r + dr4[d], nc = c + dc4[d];
                        if (nr >= 0 && nr < H && nc >= 0 && nc < W && in.at(nr, nc) == bg && !ext[nr * W + nc]) {
                            ext[nr * W + nc] = 1;
                            q.push_back({nr, nc});
                        }
                    }
                }
                out = in;
                if (erase_fg) {
                    for (int r = 0; r < H; ++r)
                        for (int c = 0; c < W; ++c)
                            if (in.at(r, c) != bg) out.set(r, c, bg);
                }
                int filled = 0;
                for (int r = 0; r < H; ++r) {
                    for (int c = 0; c < W; ++c) {
                        if (in.at(r, c) == bg && !ext[r * W + c]) {
                            out.set(r, c, fc);
                            filled++;
                        }
                    }
                }
                return filled > 0;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid pred;
                if (!apply_holes(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                for (const auto& te : task.te_in) {
                    Grid pred;
                    if (!apply_holes(te, pred)) return false;
                    preds_out.push_back(std::move(pred));
                }
                name_out = std::string(erase_fg ? "cpp_enclosed_hole_fill_only_" : "cpp_enclosed_hole_fill_") + std::to_string(fc);
                return true;
            }
        }
    }

    // Mode 1: Per-component bounding-box interior bg fill (with fixed color fc or component's own color)
    for (int conn8 = 0; conn8 <= 1; ++conn8) {
        for (int mono = 0; mono <= 1; ++mono) {
            for (int own_col = 0; own_col <= 1; ++own_col) {
                std::vector<uint8_t> fcs = own_col ? std::vector<uint8_t>{0} : out_cols;
                for (uint8_t fc : fcs) {
                    auto apply_bbox = [&](const Grid& in, Grid& out) -> bool {
                        uint8_t bg = infer_bg(in);
                        if (!own_col && fc == bg) return false;
                        auto comps = extract_components(in, bg, conn8 != 0, mono != 0);
                        if (comps.empty()) return false;
                        out = in;
                        int changed = 0;
                        for (const auto& cp : comps) {
                            if (cp.area < 2) continue;
                            uint8_t use_c = own_col ? cp.color : fc;
                            for (int r = cp.min_r; r <= cp.max_r; ++r) {
                                for (int c = cp.min_c; c <= cp.max_c; ++c) {
                                    if (out.at(r, c) == bg) {
                                        out.set(r, c, use_c);
                                        changed++;
                                    }
                                }
                            }
                        }
                        return changed > 0;
                    };
                    bool ok = true;
                    for (int i = 0; i < task.n_tr; ++i) {
                        Grid pred;
                        if (!apply_bbox(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                    }
                    if (ok) {
                        auto fn = [&](const Grid& g) -> Grid { Grid p; apply_bbox(g, p); return p; };
                        if (task.n_tr <= 2 && !check_sdmhans_equiv(task, fn)) continue;
                        preds_out.clear();
                        for (const auto& te : task.te_in) {
                            Grid pred;
                            if (!apply_bbox(te, pred)) return false;
                            preds_out.push_back(std::move(pred));
                        }
                        name_out = "cpp_comp_bbox_fill_" + std::to_string(conn8) + "_" + std::to_string(mono) + "_" + std::to_string(own_col ? 255 : fc);
                        return true;
                    }
                }
            }
        }
    }
    return false;
}

// ============================================================================
// Family K: Divider-Split Panel Outlier / Extremal Selector
// ============================================================================
static bool try_panel_selector_reduce(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;
    auto split_grid = [](const Grid& g, std::vector<Grid>& panels) -> bool {
        panels.clear();
        std::vector<int> r_divs, c_divs;
        for (int r = 0; r < g.h; ++r) {
            uint8_t v = g.at(r, 0);
            bool ok = true;
            for (int c = 1; c < g.w; ++c) if (g.at(r, c) != v) { ok = false; break; }
            if (ok && v != 0) r_divs.push_back(r);
        }
        for (int c = 0; c < g.w; ++c) {
            uint8_t v = g.at(0, c);
            bool ok = true;
            for (int r = 1; r < g.h; ++r) if (g.at(r, c) != v) { ok = false; break; }
            if (ok && v != 0) c_divs.push_back(c);
        }
        std::vector<std::pair<int, int>> r_segs, c_segs;
        int prev = 0;
        for (int rd : r_divs) { if (rd > prev) r_segs.push_back({prev, rd}); prev = rd + 1; }
        if (prev < g.h) r_segs.push_back({prev, g.h});
        prev = 0;
        for (int cd : c_divs) { if (cd > prev) c_segs.push_back({prev, cd}); prev = cd + 1; }
        if (prev < g.w) c_segs.push_back({prev, g.w});
        if (r_segs.size() * c_segs.size() < 2) return false;
        int ph = r_segs[0].second - r_segs[0].first;
        int pw = c_segs[0].second - c_segs[0].first;
        for (auto [r0, r1] : r_segs) if (r1 - r0 != ph) return false;
        for (auto [c0, c1] : c_segs) if (c1 - c0 != pw) return false;
        for (auto [r0, r1] : r_segs) {
            for (auto [c0, c1] : c_segs) {
                Grid p{ph, pw};
                for (int rr = 0; rr < ph; ++rr)
                    for (int cc = 0; cc < pw; ++cc)
                        p.set(rr, cc, g.at(r0 + rr, c0 + cc));
                panels.push_back(std::move(p));
            }
        }
        return true;
    };

    for (int sel_mode = 0; sel_mode <= 3; ++sel_mode) { // 0=unique hash, 1=max non-bg, 2=min non-bg, 3=max distinct colors
        auto apply_sel = [&](const Grid& in, Grid& out) -> bool {
            std::vector<Grid> ps;
            if (!split_grid(in, ps) || ps.size() < 2) return false;
            if (sel_mode == 0) {
                std::unordered_map<uint64_t, int> hcnt;
                for (const auto& p : ps) hcnt[p.hash()]++;
                int chosen = -1;
                for (int i = 0; i < static_cast<int>(ps.size()); ++i) {
                    if (hcnt[ps[i].hash()] == 1) {
                        if (chosen >= 0) return false;
                        chosen = i;
                    }
                }
                if (chosen < 0) return false;
                out = ps[chosen];
                return true;
            }
            auto score_panel = [&](const Grid& p) -> int {
                uint8_t bg = infer_bg(p);
                int nz = 0;
                bool seen[10]{};
                int ncol = 0;
                for (int r = 0; r < p.h; ++r)
                    for (int c = 0; c < p.w; ++c) {
                        uint8_t v = p.at(r, c);
                        if (v != bg) {
                            nz++;
                            if (v < 10 && !seen[v]) { seen[v] = true; ncol++; }
                        }
                    }
                if (sel_mode == 1) return nz;
                if (sel_mode == 2) return -nz;
                return ncol;
            };
            int best_i = 0, best_s = score_panel(ps[0]);
            bool tie = false;
            for (int i = 1; i < static_cast<int>(ps.size()); ++i) {
                int s = score_panel(ps[i]);
                if (s > best_s) { best_s = s; best_i = i; tie = false; }
                else if (s == best_s) { tie = true; }
            }
            if (tie) return false;
            out = ps[best_i];
            return true;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid pred;
            if (!apply_sel(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            for (const auto& te : task.te_in) {
                Grid pred;
                if (!apply_sel(te, pred)) return false;
                preds_out.push_back(std::move(pred));
            }
            name_out = "cpp_panel_select_" + std::to_string(sel_mode);
            return true;
        }
    }
    return false;
}

// ============================================================================
// Family L: Composed Panel Alignment + Boolean/Overlay Reduction
// Extracts divider-split panels, applies dihedral/hole/gravity primitive to panel(s),
// then runs boolean/overlay reduction (depth-2+ panel composition).
// ============================================================================
static bool try_panel_composed_reduce(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 1) return false;
    auto split_panels = [](const Grid& g, int mode, std::vector<Grid>& panels) -> bool {
        panels.clear();
        if (mode == 0) {
            for (int c = 1; c < g.w - 1; ++c) {
                uint8_t dc = g.at(0, c);
                bool solid = true;
                for (int r = 1; r < g.h; ++r) if (g.at(r, c) != dc) { solid = false; break; }
                if (!solid || c * 2 + 1 != g.w) continue;
                Grid p1{g.h, c}, p2{g.h, c};
                for (int r = 0; r < g.h; ++r)
                    for (int cc = 0; cc < c; ++cc) { p1.set(r, cc, g.at(r, cc)); p2.set(r, cc, g.at(r, c + 1 + cc)); }
                panels.push_back(std::move(p1)); panels.push_back(std::move(p2));
                return true;
            }
        } else {
            for (int r = 1; r < g.h - 1; ++r) {
                uint8_t dr = g.at(r, 0);
                bool solid = true;
                for (int c = 1; c < g.w; ++c) if (g.at(r, c) != dr) { solid = false; break; }
                if (!solid || r * 2 + 1 != g.h) continue;
                Grid p1{r, g.w}, p2{r, g.w};
                for (int rr = 0; rr < r; ++rr)
                    for (int c = 0; c < g.w; ++c) { p1.set(rr, c, g.at(rr, c)); p2.set(rr, c, g.at(r + 1 + rr, c)); }
                panels.push_back(std::move(p1)); panels.push_back(std::move(p2));
                return true;
            }
        }
        return false;
    };

    static constexpr int ALIGN_OPS[6] = {OP_ROT90, OP_ROT180, OP_ROT270, OP_FLIPH, OP_FLIPV, OP_TRANS};
    for (int mode = 0; mode <= 1; ++mode) {
        std::vector<std::vector<Grid>> raw(task.n_tr);
        bool ok_s = true;
        for (int i = 0; i < task.n_tr; ++i) {
            if (!split_panels(task.tr_in[i], mode, raw[i]) ||
                raw[i][0].h != task.tr_out[i].h || raw[i][0].w != task.tr_out[i].w) {
                ok_s = false; break;
            }
        }
        if (!ok_s) continue;

        std::vector<uint8_t> cand_cols = {0};
        for (int k = 1; k < 10; ++k) {
            for (int r = 0; r < task.tr_out[0].h; ++r) {
                bool found = false;
                for (int c = 0; c < task.tr_out[0].w; ++c)
                    if (task.tr_out[0].at(r, c) == k) { cand_cols.push_back(static_cast<uint8_t>(k)); found = true; break; }
                if (found) break;
            }
        }

        for (int op2 : ALIGN_OPS) {
            if (task.expired()) return false;
            for (int b_op = 0; b_op <= 4; ++b_op) { // 0=AND, 1=OR, 2=XOR, 3=NOR, 4=OVERLAY
                for (uint8_t oc : cand_cols) {
                    if (b_op == 4 && oc != 0) continue;
                    auto eval_comp = [&](const std::vector<Grid>& ps, Grid& out) -> bool {
                        Grid p0 = ps[0];
                        Grid p1 = apply_prim(ps[1], op2);
                        if (p0.h != p1.h || p0.w != p1.w) return false;
                        out = Grid{p0.h, p0.w};
                        for (int r = 0; r < p0.h; ++r) {
                            for (int c = 0; c < p0.w; ++c) {
                                uint8_t a = p0.at(r, c), b = p1.at(r, c);
                                uint8_t v = 0;
                                if (b_op == 0) v = (a != 0 && b != 0) ? oc : 0;
                                else if (b_op == 1) v = (a != 0 || b != 0) ? oc : 0;
                                else if (b_op == 2) v = ((a != 0) ^ (b != 0)) ? oc : 0;
                                else if (b_op == 3) v = (a == 0 && b == 0) ? oc : 0;
                                else v = (b != 0) ? b : a;
                                out.set(r, c, v);
                            }
                        }
                        return true;
                    };
                    bool ok = true;
                    for (int i = 0; i < task.n_tr; ++i) {
                        Grid pred;
                        if (!eval_comp(raw[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                    }
                    if (ok) {
                        preds_out.clear();
                        for (const auto& te : task.te_in) {
                            std::vector<Grid> tps;
                            if (!split_panels(te, mode, tps)) return false;
                            Grid pred;
                            if (!eval_comp(tps, pred)) return false;
                            preds_out.push_back(std::move(pred));
                        }
                        name_out = "cpp_panel_comp_" + std::to_string(mode) + "_" + std::to_string(op2) + "_" + std::to_string(b_op) + "_" + std::to_string(oc);
                        return true;
                    }
                }
            }
        }
    }
    return false;
}

// ============================================================================
// Family M: Exact Integer Zoom / Downsample & 2x2 Dihedral Tile Expansion
// ============================================================================
static bool try_grid_zoom_and_tile_pattern(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;

    // Mode 0: Uniform integer zoom k x m (in * (k, m) == out)
    bool same_ratio = true;
    int kh = task.tr_out[0].h / std::max(1, task.tr_in[0].h);
    int kw = task.tr_out[0].w / std::max(1, task.tr_in[0].w);
    if (kh >= 2 && kw >= 2 && task.tr_in[0].h * kh == task.tr_out[0].h && task.tr_in[0].w * kw == task.tr_out[0].w) {
        for (int i = 1; i < task.n_tr; ++i) {
            if (task.tr_in[i].h * kh != task.tr_out[i].h || task.tr_in[i].w * kw != task.tr_out[i].w) {
                same_ratio = false; break;
            }
        }
        if (same_ratio) {
            auto apply_zoom = [&](const Grid& in, Grid& out) -> bool {
                int oh = in.h * kh, ow = in.w * kw;
                if (oh > MAX_DIM || ow > MAX_DIM) return false;
                out = Grid{oh, ow};
                for (int r = 0; r < in.h; ++r)
                    for (int c = 0; c < in.w; ++c)
                        for (int dr = 0; dr < kh; ++dr)
                            for (int dc = 0; dc < kw; ++dc)
                                out.set(r * kh + dr, c * kw + dc, in.at(r, c));
                return true;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid pred;
                if (!apply_zoom(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                for (const auto& te : task.te_in) {
                    Grid pred;
                    if (!apply_zoom(te, pred)) return false;
                    preds_out.push_back(std::move(pred));
                }
                name_out = "cpp_zoom_" + std::to_string(kh) + "x" + std::to_string(kw);
                return true;
            }
        }
    }

    // Mode 1: 2x2 Dihedral Tile Expansion (out == 2*H x 2*W)
    bool tile2 = true;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_out[i].h != 2 * task.tr_in[i].h || task.tr_out[i].w != 2 * task.tr_in[i].w ||
            task.tr_out[i].h > MAX_DIM || task.tr_out[i].w > MAX_DIM) {
            tile2 = false; break;
        }
    }
    if (tile2) {
        // Quad op patterns: -1=identity, or PrimOp dihedral
        static constexpr int PATS[4][4] = {
            {-1, OP_FLIPH, OP_FLIPV, OP_ROT180},
            {OP_FLIPH, -1, OP_ROT180, OP_FLIPV},
            {-1, OP_ROT90, OP_ROT270, OP_ROT180},
            {OP_ROT180, OP_FLIPV, OP_FLIPH, -1}
        };
        for (int pi = 0; pi < 4; ++pi) {
            auto apply_q = [&](const Grid& in, Grid& out) -> bool {
                int H = in.h, W = in.w;
                if (2 * H > MAX_DIM || 2 * W > MAX_DIM) return false;
                Grid q[4];
                for (int qi = 0; qi < 4; ++qi) {
                    q[qi] = (PATS[pi][qi] < 0) ? in : apply_prim(in, PATS[pi][qi]);
                    if (q[qi].h != H || q[qi].w != W) return false;
                }
                out = Grid{2 * H, 2 * W};
                for (int r = 0; r < H; ++r) {
                    for (int c = 0; c < W; ++c) {
                        out.set(r, c, q[0].at(r, c));
                        out.set(r, W + c, q[1].at(r, c));
                        out.set(H + r, c, q[2].at(r, c));
                        out.set(H + r, W + c, q[3].at(r, c));
                    }
                }
                return true;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid pred;
                if (!apply_q(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                for (const auto& te : task.te_in) {
                    Grid pred;
                    if (!apply_q(te, pred)) return false;
                    preds_out.push_back(std::move(pred));
                }
                name_out = "cpp_dihedral_tile2x2_" + std::to_string(pi);
                return true;
            }
        }
    }
    return false;
}

// ============================================================================
// Family N: Same-Color Pairwise Line-Segment Bridge (Ortho + Diag)
// ============================================================================
static bool try_line_segment_and_cross_project(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }

    std::vector<uint8_t> out_cols = {0}; // 0 => bridge with endpoint's own color
    {
        bool seen[10]{};
        for (int r = 0; r < task.tr_out[0].h; ++r)
            for (int c = 0; c < task.tr_out[0].w; ++c) {
                uint8_t v = task.tr_out[0].at(r, c);
                if (v > 0 && v < 10 && !seen[v]) { seen[v] = true; out_cols.push_back(v); }
            }
    }

    for (int diag = 0; diag <= 1; ++diag) { // 0=ortho only, 1=ortho+45deg diag
        for (uint8_t fc : out_cols) {
            auto apply_bridge = [&](const Grid& in, Grid& out) -> bool {
                uint8_t bg = infer_bg(in);
                out = in;
                std::vector<std::pair<int, int>> by_col[10];
                for (int r = 0; r < in.h; ++r)
                    for (int c = 0; c < in.w; ++c) {
                        uint8_t v = in.at(r, c);
                        if (v != bg && v < 10) by_col[v].push_back({r, c});
                    }
                int drew = 0;
                for (int col = 0; col < 10; ++col) {
                    const auto& pts = by_col[col];
                    if (pts.size() < 2 || pts.size() > 16) continue;
                    for (size_t i = 0; i < pts.size(); ++i) {
                        for (size_t j = i + 1; j < pts.size(); ++j) {
                            int dr = pts[j].first - pts[i].first;
                            int dc = pts[j].second - pts[i].second;
                            int adr = std::abs(dr), adc = std::abs(dc);
                            bool aligned = (dr == 0 || dc == 0) || (diag && adr == adc);
                            if (!aligned) continue;
                            int sr = (dr > 0) - (dr < 0), sc = (dc > 0) - (dc < 0);
                            int steps = std::max(adr, adc);
                            if (steps <= 1) continue;
                            // Only draw if all strictly interior cells are bg
                            bool clear = true;
                            for (int s = 1; s < steps; ++s) {
                                if (in.at(pts[i].first + sr * s, pts[i].second + sc * s) != bg) { clear = false; break; }
                            }
                            if (!clear) continue;
                            uint8_t pc = (fc == 0) ? static_cast<uint8_t>(col) : fc;
                            if (pc == bg) continue;
                            for (int s = 1; s < steps; ++s) {
                                out.set(pts[i].first + sr * s, pts[i].second + sc * s, pc);
                                drew++;
                            }
                        }
                    }
                }
                return drew > 0;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid pred;
                if (!apply_bridge(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                for (const auto& te : task.te_in) {
                    Grid pred;
                    if (!apply_bridge(te, pred)) return false;
                    preds_out.push_back(std::move(pred));
                }
                name_out = "cpp_pair_bridge_" + std::to_string(diag) + "_" + std::to_string(fc);
                return true;
            }
        }
    }
    return false;
}

// ============================================================================
// Family O: Object/Pixel Directional Gravity & Sorted Color-Count Bar/Strip
// ============================================================================
static bool try_object_gravity_and_stack(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;
    static constexpr int dr4[4] = {-1, 1, 0, 0};
    static constexpr int dc4[4] = {0, 0, -1, 1};

    bool same_dims = true;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) {
            same_dims = false; break;
        }
    }

    if (same_dims) {
        // Candidate move colors: 255 = all non-bg cells, or specific color appearing in tr_in[0]
        std::vector<int> move_cols = {255};
        {
            uint8_t bg0 = infer_bg(task.tr_in[0]);
            bool seen[10]{};
            for (int r = 0; r < task.tr_in[0].h; ++r)
                for (int c = 0; c < task.tr_in[0].w; ++c) {
                    uint8_t v = task.tr_in[0].at(r, c);
                    if (v != bg0 && v < 10 && !seen[v]) { seen[v] = true; move_cols.push_back(v); }
                }
        }

        // Mode 0a: Per-pixel slide in direction d
        for (int mc : move_cols) {
            for (int d = 0; d < 4; ++d) {
                if (task.expired()) return false;
                auto apply_pix_grav = [&](const Grid& in, Grid& out) -> bool {
                    uint8_t bg = infer_bg(in);
                    out = in;
                    int H = in.h, W = in.w;
                    int r_start = (dr4[d] > 0) ? H - 1 : 0;
                    int r_end   = (dr4[d] > 0) ? -1 : H;
                    int r_step  = (dr4[d] > 0) ? -1 : 1;
                    int c_start = (dc4[d] > 0) ? W - 1 : 0;
                    int c_end   = (dc4[d] > 0) ? -1 : W;
                    int c_step  = (dc4[d] > 0) ? -1 : 1;
                    bool moved_any = false;
                    for (int r = r_start; r != r_end; r += r_step) {
                        for (int c = c_start; c != c_end; c += c_step) {
                            uint8_t v = out.at(r, c);
                            if (v == bg) continue;
                            if (mc != 255 && v != static_cast<uint8_t>(mc)) continue;
                            int cr = r, cc = c;
                            while (true) {
                                int nr = cr + dr4[d], nc = cc + dc4[d];
                                if (nr < 0 || nr >= H || nc < 0 || nc >= W || out.at(nr, nc) != bg) break;
                                cr = nr; cc = nc;
                            }
                            if (cr != r || cc != c) {
                                out.set(r, c, bg);
                                out.set(cr, cc, v);
                                moved_any = true;
                            }
                        }
                    }
                    return moved_any;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred;
                    if (!apply_pix_grav(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid pred;
                        if (!apply_pix_grav(te, pred)) return false;
                        preds_out.push_back(std::move(pred));
                    }
                    name_out = "cpp_pix_gravity_" + std::to_string(mc) + "_" + std::to_string(d);
                    return true;
                }
            }
        }

        // Mode 0b: Rigid connected-component slide until border or collision
        for (int conn8 = 0; conn8 <= 1; ++conn8) {
            for (int mono = 1; mono >= 0; --mono) {
                for (int d = 0; d < 4; ++d) {
                    if (task.expired()) return false;
                    auto apply_rigid_grav = [&](const Grid& in, Grid& out) -> bool {
                        uint8_t bg = infer_bg(in);
                        auto comps = extract_components(in, bg, conn8 != 0, mono != 0);
                        if (comps.size() < 1 || comps.size() > 32) return false;
                        // Sort components closest to target edge first
                        std::vector<int> order(comps.size());
                        for (size_t i = 0; i < comps.size(); ++i) order[i] = static_cast<int>(i);
                        std::sort(order.begin(), order.end(), [&](int a, int b) {
                            if (d == 0) return comps[a].min_r < comps[b].min_r;
                            if (d == 1) return comps[a].max_r > comps[b].max_r;
                            if (d == 2) return comps[a].min_c < comps[b].min_c;
                            return comps[a].max_c > comps[b].max_c;
                        });
                        out = Grid{in.h, in.w};
                        out.c.fill(bg);
                        bool moved_any = false;
                        // Place components in reverse? Wait: non-moving or already placed components block later ones!
                        // Wait: if we slide closest-to-edge first, all others haven't been placed yet;
                        // start with all in `out`, erase moving component, slide, re-paint!
                        out = in;
                        for (int ci : order) {
                            const auto& cp = comps[ci];
                            std::vector<uint8_t> cell_cols;
                            cell_cols.reserve(cp.cells.size());
                            for (auto [r, c] : cp.cells) {
                                cell_cols.push_back(out.at(r, c));
                                out.set(r, c, bg);
                            }
                            int shift = 0;
                            while (true) {
                                int ns = shift + 1;
                                bool can = true;
                                for (auto [r, c] : cp.cells) {
                                    int nr = r + dr4[d] * ns, nc = c + dc4[d] * ns;
                                    if (nr < 0 || nr >= in.h || nc < 0 || nc >= in.w || out.at(nr, nc) != bg) {
                                        can = false; break;
                                    }
                                }
                                if (!can) break;
                                shift = ns;
                            }
                            if (shift > 0) moved_any = true;
                            for (size_t k = 0; k < cp.cells.size(); ++k) {
                                int nr = cp.cells[k].first + dr4[d] * shift;
                                int nc = cp.cells[k].second + dc4[d] * shift;
                                out.set(nr, nc, cell_cols[k]);
                            }
                        }
                        return moved_any;
                    };
                    bool ok = true;
                    for (int i = 0; i < task.n_tr; ++i) {
                        Grid pred;
                        if (!apply_rigid_grav(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                    }
                    if (ok) {
                        preds_out.clear();
                        for (const auto& te : task.te_in) {
                            Grid pred;
                            if (!apply_rigid_grav(te, pred)) return false;
                            preds_out.push_back(std::move(pred));
                        }
                        name_out = "cpp_rigid_gravity_" + std::to_string(conn8) + "_" + std::to_string(mono) + "_" + std::to_string(d);
                        return true;
                    }
                }
            }
        }
    }

    // Mode 1: Sorted Color/Component Count Strip or Bar Chart
    for (int by_comp = 0; by_comp <= 1; ++by_comp) {
        for (int asc = 0; asc <= 1; ++asc) {
            for (int layout = 0; layout <= 3; ++layout) {
                // layout: 0=1xK strip, 1=Kx1 strip, 2=KxMaxCnt horiz bar, 3=MaxCntxK vert bar (bottom-up)
                auto apply_hist = [&](const Grid& in, Grid& out) -> bool {
                    uint8_t bg = infer_bg(in);
                    int cnt[10]{};
                    int first_pos[10];
                    std::fill(std::begin(first_pos), std::end(first_pos), 100000);
                    if (by_comp == 0) {
                        for (int r = 0; r < in.h; ++r) {
                            for (int c = 0; c < in.w; ++c) {
                                uint8_t v = in.at(r, c);
                                if (v != bg && v < 10) {
                                    cnt[v]++;
                                    first_pos[v] = std::min(first_pos[v], r * in.w + c);
                                }
                            }
                        }
                    } else {
                        auto comps = extract_components(in, bg, true, true);
                        for (const auto& cp : comps) {
                            if (cp.color < 10) {
                                cnt[cp.color]++;
                                first_pos[cp.color] = std::min(first_pos[cp.color], cp.min_r * in.w + cp.min_c);
                            }
                        }
                    }
                    std::vector<uint8_t> cols;
                    int max_c = 0;
                    for (int k = 0; k < 10; ++k) {
                        if (cnt[k] > 0) {
                            cols.push_back(static_cast<uint8_t>(k));
                            max_c = std::max(max_c, cnt[k]);
                        }
                    }
                    int K = static_cast<int>(cols.size());
                    if (K < 2 || K > MAX_DIM || max_c <= 0 || max_c > MAX_DIM) return false;
                    std::sort(cols.begin(), cols.end(), [&](uint8_t a, uint8_t b) {
                        if (cnt[a] != cnt[b]) return asc ? (cnt[a] < cnt[b]) : (cnt[a] > cnt[b]);
                        return first_pos[a] < first_pos[b];
                    });
                    for (int ti = 0; ti + 1 < K; ++ti) {
                        if (cnt[cols[ti]] == cnt[cols[ti + 1]]) return false;
                    }
                    if (layout == 0) {
                        out = Grid{1, K};
                        for (int i = 0; i < K; ++i) out.set(0, i, cols[i]);
                    } else if (layout == 1) {
                        out = Grid{K, 1};
                        for (int i = 0; i < K; ++i) out.set(i, 0, cols[i]);
                    } else if (layout == 2) {
                        out = Grid{K, max_c};
                        out.c.fill(bg);
                        for (int i = 0; i < K; ++i)
                            for (int j = 0; j < cnt[cols[i]]; ++j)
                                out.set(i, j, cols[i]);
                    } else {
                        out = Grid{max_c, K};
                        out.c.fill(bg);
                        for (int i = 0; i < K; ++i)
                            for (int j = 0; j < cnt[cols[i]]; ++j)
                                out.set(max_c - 1 - j, i, cols[i]);
                    }
                    return true;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred;
                    if (!apply_hist(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    bool tok = true;
                    for (const auto& te : task.te_in) {
                        Grid pred;
                        if (!apply_hist(te, pred)) { tok = false; break; }
                        preds_out.push_back(std::move(pred));
                    }
                    if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_hist(g, p) ? p : g; })) {
                        name_out = "cpp_hist_stack_" + std::to_string(by_comp) + "_" + std::to_string(asc) + "_" + std::to_string(layout);
                        return true;
                    }
                }
            }
        }
    }
    return false;
}

// ============================================================================
// Family P: Multi-Direction Obstacle-Stopping Ray Projection (+, x, 8-way)
// ============================================================================
static bool try_obstacle_ray_and_cross_fill(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }

    static constexpr int dir_r[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
    static constexpr int dir_c[8] = {0, 0, -1, 1, -1, 1, -1, 1};

    uint8_t bg0 = infer_bg(task.tr_in[0]);
    std::vector<uint8_t> in_cols, out_cols = {255}; // 255 = use marker's own color
    {
        bool si[10]{}, so[10]{};
        for (int r = 0; r < task.tr_in[0].h; ++r)
            for (int c = 0; c < task.tr_in[0].w; ++c) {
                uint8_t vi = task.tr_in[0].at(r, c), vo = task.tr_out[0].at(r, c);
                if (vi != bg0 && vi < 10 && !si[vi]) { si[vi] = true; in_cols.push_back(vi); }
                if (vo != bg0 && vo < 10 && !so[vo]) { so[vo] = true; out_cols.push_back(vo); }
            }
    }

    for (uint8_t sc : in_cols) {
        for (int dset = 0; dset <= 2; ++dset) { // 0=4-cardinal, 1=4-diagonal, 2=8-way
            int d0 = (dset == 1) ? 4 : 0;
            int d1 = (dset == 0) ? 4 : 8;
            for (int require_hit = 0; require_hit <= 1; ++require_hit) {
                for (uint8_t dc_val : out_cols) {
                    if (task.expired()) return false;
                    auto apply_ray = [&](const Grid& in, Grid& out) -> bool {
                        uint8_t bg = infer_bg(in);
                        uint8_t paint = (dc_val == 255) ? sc : dc_val;
                        if (paint == bg) return false;
                        out = in;
                        int H = in.h, W = in.w;
                        int drew = 0;
                        for (int r = 0; r < H; ++r) {
                            for (int c = 0; c < W; ++c) {
                                if (in.at(r, c) != sc) continue;
                                for (int d = d0; d < d1; ++d) {
                                    int nr = r + dir_r[d], nc = c + dir_c[d];
                                    std::vector<std::pair<int, int>> seg;
                                    bool hit = false;
                                    while (nr >= 0 && nr < H && nc >= 0 && nc < W) {
                                        if (in.at(nr, nc) != bg) { hit = true; break; }
                                        seg.push_back({nr, nc});
                                        nr += dir_r[d]; nc += dir_c[d];
                                    }
                                    if (require_hit && !hit) continue;
                                    for (auto [pr, pc] : seg) {
                                        out.set(pr, pc, paint);
                                        drew++;
                                    }
                                }
                            }
                        }
                        return drew > 0;
                    };
                    bool ok = true;
                    for (int i = 0; i < task.n_tr; ++i) {
                        Grid pred;
                        if (!apply_ray(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                    }
                    if (ok) {
                        preds_out.clear();
                        for (const auto& te : task.te_in) {
                            Grid pred;
                            if (!apply_ray(te, pred)) return false;
                            preds_out.push_back(std::move(pred));
                        }
                        name_out = "cpp_obstacle_ray_" + std::to_string(sc) + "_" + std::to_string(dset) + "_" + std::to_string(require_hit) + "_" + std::to_string(dc_val);
                        return true;
                    }
                }
            }
        }
    }
    return false;
}

static bool solve_task_core(const Task& task, std::vector<Grid>& preds, std::string& prog_name, int depth);

// ============================================================================
// Family Q: Recursive Divider-Split Per-Panel Synthesis (depth <= 1)
// Splits input & output along solid non-zero divider lines into matching R x C
// panels and recursively synthesizes ONE shared subgrid program across all panels.
// ============================================================================
static bool try_recursive_panel_solve(const Task& task, std::vector<Grid>& preds_out, std::string& name_out, int depth) {
    if (depth > 0 || task.n_tr < 1) return false;

    struct SplitLayout {
        std::vector<int> r_divs, c_divs;
        std::vector<std::pair<int, int>> r_segs, c_segs;
        std::vector<Grid> panels;
    };
    auto split_with_divs = [](const Grid& g, SplitLayout& sl) -> bool {
        sl.r_divs.clear(); sl.c_divs.clear(); sl.r_segs.clear(); sl.c_segs.clear(); sl.panels.clear();
        for (int r = 0; r < g.h; ++r) {
            uint8_t v = g.at(r, 0);
            if (v == 0) continue;
            bool ok = true;
            for (int c = 1; c < g.w; ++c) if (g.at(r, c) != v) { ok = false; break; }
            if (ok) sl.r_divs.push_back(r);
        }
        for (int c = 0; c < g.w; ++c) {
            uint8_t v = g.at(0, c);
            if (v == 0) continue;
            bool ok = true;
            for (int r = 1; r < g.h; ++r) if (g.at(r, c) != v) { ok = false; break; }
            if (ok) sl.c_divs.push_back(c);
        }
        int prev = 0;
        for (int rd : sl.r_divs) { if (rd > prev) sl.r_segs.push_back({prev, rd}); prev = rd + 1; }
        if (prev < g.h) sl.r_segs.push_back({prev, g.h});
        prev = 0;
        for (int cd : sl.c_divs) { if (cd > prev) sl.c_segs.push_back({prev, cd}); prev = cd + 1; }
        if (prev < g.w) sl.c_segs.push_back({prev, g.w});
        if (sl.r_segs.size() * sl.c_segs.size() < 2) return false;
        for (auto [r0, r1] : sl.r_segs) {
            for (auto [c0, c1] : sl.c_segs) {
                int ph = r1 - r0, pw = c1 - c0;
                Grid p{ph, pw};
                for (int rr = 0; rr < ph; ++rr)
                    for (int cc = 0; cc < pw; ++cc)
                        p.set(rr, cc, g.at(r0 + rr, c0 + cc));
                sl.panels.push_back(std::move(p));
            }
        }
        return true;
    };

    std::vector<SplitLayout> tr_in_sl(task.n_tr), tr_out_sl(task.n_tr);
    Task sub;
    sub.deadline = std::min(task.deadline, std::chrono::steady_clock::now() + std::chrono::milliseconds(14));
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
        if (!split_with_divs(task.tr_in[i], tr_in_sl[i]) || !split_with_divs(task.tr_out[i], tr_out_sl[i])) return false;
        if (tr_in_sl[i].r_segs != tr_out_sl[i].r_segs || tr_in_sl[i].c_segs != tr_out_sl[i].c_segs) return false;
        for (size_t k = 0; k < tr_in_sl[i].panels.size(); ++k) {
            if (sub.n_tr < 36) {
                sub.tr_in.push_back(tr_in_sl[i].panels[k]);
                sub.tr_out.push_back(tr_out_sl[i].panels[k]);
                sub.n_tr++;
            } else {
                return false;
            }
        }
    }
    if (sub.n_tr < 2) return false;

    std::vector<SplitLayout> te_sl(task.te_in.size());
    for (size_t i = 0; i < task.te_in.size(); ++i) {
        if (!split_with_divs(task.te_in[i], te_sl[i])) return false;
        for (const auto& p : te_sl[i].panels) {
            sub.te_in.push_back(p);
        }
    }
    if (sub.te_in.empty()) return false;

    std::vector<Grid> sub_preds;
    std::string sub_name;
    if (!solve_task_core(sub, sub_preds, sub_name, depth + 1)) return false;
    if (sub_preds.size() != sub.te_in.size()) return false;

    // Reassemble test grids preserving divider cells from te_in
    preds_out.clear();
    size_t idx = 0;
    for (size_t i = 0; i < task.te_in.size(); ++i) {
        Grid out = task.te_in[i];
        size_t pk = 0;
        for (auto [r0, r1] : te_sl[i].r_segs) {
            for (auto [c0, c1] : te_sl[i].c_segs) {
                const Grid& sp = sub_preds[idx++];
                if (sp.h != (r1 - r0) || sp.w != (c1 - c0)) return false;
                for (int rr = 0; rr < sp.h; ++rr)
                    for (int cc = 0; cc < sp.w; ++cc)
                        out.set(r0 + rr, c0 + cc, sp.at(rr, cc));
                pk++;
            }
        }
        (void)pk;
        preds_out.push_back(std::move(out));
    }
    name_out = "cpp_rec_panel:" + sub_name;
    return true;
}

// ============================================================================
// Family R: Per-Component Recursive Crop-Solve-Stamp (depth <= 1)
// Extracts independent non-overlapping components (same canvas size in->out),
// verifies all canvas diffs stay inside component bboxes, and induces ONE shared
// subgrid program across all component subgrids.
// ============================================================================
static bool try_per_component_recursive_solve(const Task& task, std::vector<Grid>& preds_out, std::string& name_out, int depth) {
    if (depth > 0 || task.n_tr < 2) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }

    for (int conn8 = 1; conn8 >= 0; --conn8) {
        for (int mono = 1; mono >= 0; --mono) {
            if (task.expired()) return false;
            Task sub;
            sub.deadline = std::min(task.deadline, std::chrono::steady_clock::now() + std::chrono::milliseconds(10));
            bool layout_ok = true;
            int diff_cnt = 0;
            for (int i = 0; i < task.n_tr && layout_ok; ++i) {
                const Grid& gi = task.tr_in[i];
                const Grid& go = task.tr_out[i];
                uint8_t bg = infer_bg(gi);
                auto comps = extract_components(gi, bg, conn8 != 0, mono != 0);
                if (comps.size() < 2 || comps.size() > 16) { layout_ok = false; break; }
                // Check non-overlapping bboxes & all canvas diffs inside component bboxes
                std::array<uint8_t, MAX_CELLS> covered{};
                for (const auto& cp : comps) {
                    int bh = cp.max_r - cp.min_r + 1, bw = cp.max_c - cp.min_c + 1;
                    if (bh < 2 || bw < 2) continue;
                    std::array<uint8_t, MAX_CELLS> cp_mask{};
                    for (const auto& rc : cp.cells) cp_mask[rc.first * gi.w + rc.second] = 1;
                    Grid ci{bh, bw}, co{bh, bw};
                    bool diff = false;
                    for (int rr = 0; rr < bh; ++rr) {
                        for (int cc = 0; cc < bw; ++cc) {
                            int idx = (cp.min_r + rr) * gi.w + (cp.min_c + cc);
                            if (covered[idx]) { layout_ok = false; break; }
                            covered[idx] = 1;
                            uint8_t vi = gi.at(cp.min_r + rr, cp.min_c + cc);
                            if (!cp_mask[idx] && vi != bg) { layout_ok = false; break; }
                            uint8_t vo = go.at(cp.min_r + rr, cp.min_c + cc);
                            ci.set(rr, cc, vi);
                            co.set(rr, cc, vo);
                            if (vi != vo) diff = true;
                        }
                        if (!layout_ok) break;
                    }
                    if (!layout_ok) break;
                    if (diff || sub.n_tr < 28) {
                        if (sub.n_tr < 32) {
                            sub.tr_in.push_back(std::move(ci));
                            sub.tr_out.push_back(std::move(co));
                            sub.n_tr++;
                            if (diff) diff_cnt++;
                        } else {
                            layout_ok = false; break;
                        }
                    }
                }
                if (!layout_ok) break;
                for (int r = 0; r < gi.h; ++r) {
                    for (int c = 0; c < gi.w; ++c) {
                        if (!covered[r * gi.w + c] && gi.at(r, c) != go.at(r, c)) {
                            layout_ok = false; break;
                        }
                    }
                    if (!layout_ok) break;
                }
            }
            if (!layout_ok || diff_cnt < 2 || sub.n_tr < 3) continue;

            struct StampLoc { size_t te_i; int r0; int c0; int h; int w; };
            std::vector<StampLoc> locs;
            bool te_layout_ok = true;
            for (size_t i = 0; i < task.te_in.size() && te_layout_ok; ++i) {
                const Grid& te = task.te_in[i];
                uint8_t bg = infer_bg(te);
                auto comps = extract_components(te, bg, conn8 != 0, mono != 0);
                std::array<uint8_t, MAX_CELLS> te_cov{};
                for (const auto& cp : comps) {
                    int bh = cp.max_r - cp.min_r + 1, bw = cp.max_c - cp.min_c + 1;
                    if (bh < 2 || bw < 2) continue;
                    std::array<uint8_t, MAX_CELLS> cp_mask{};
                    for (const auto& rc : cp.cells) cp_mask[rc.first * te.w + rc.second] = 1;
                    Grid ci{bh, bw};
                    for (int rr = 0; rr < bh && te_layout_ok; ++rr) {
                        for (int cc = 0; cc < bw; ++cc) {
                            int idx = (cp.min_r + rr) * te.w + (cp.min_c + cc);
                            if (te_cov[idx]) { te_layout_ok = false; break; }
                            te_cov[idx] = 1;
                            uint8_t v = te.at(cp.min_r + rr, cp.min_c + cc);
                            if (!cp_mask[idx] && v != bg) { te_layout_ok = false; break; }
                            ci.set(rr, cc, v);
                        }
                    }
                    if (!te_layout_ok) break;
                    sub.te_in.push_back(std::move(ci));
                    locs.push_back({i, cp.min_r, cp.min_c, bh, bw});
                }
            }
            if (!te_layout_ok || sub.te_in.empty()) continue;

            std::vector<Grid> sub_preds;
            std::string sub_name;
            if (!solve_task_core(sub, sub_preds, sub_name, depth + 1)) continue;
            if (sub_name == "cpp_hg_recolor_by_hole_count") continue;
            if (sub_preds.size() != locs.size()) continue;

            preds_out = task.te_in;
            bool dim_ok = true;
            for (size_t k = 0; k < locs.size(); ++k) {
                const auto& lc = locs[k];
                const Grid& sp = sub_preds[k];
                if (sp.h != lc.h || sp.w != lc.w) { dim_ok = false; break; }
                for (int rr = 0; rr < lc.h; ++rr)
                    for (int cc = 0; cc < lc.w; ++cc)
                        preds_out[lc.te_i].set(lc.r0 + rr, lc.c0 + cc, sp.at(rr, cc));
            }
            if (!dim_ok) continue;
            name_out = "cpp_rec_comp_" + std::to_string(conn8) + "_" + std::to_string(mono) + ":" + sub_name;
            return true;
        }
    }
    return false;
}

// ============================================================================
// Family S: Relational Object Filter (Keep / Delete by Structural Property)
// ============================================================================
static bool try_object_filter_keep_delete(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }

    for (int conn8 = 0; conn8 <= 1; ++conn8) {
        for (int mono = 0; mono <= 1; ++mono) {
            for (int prop = 0; prop <= 6; ++prop) {
                // prop: 0=max_area, 1=min_area, 2=unique_shape, 3=repeated_shape, 4=touches_border, 5=unique_color, 6=area_ge_4
                for (int keep = 0; keep <= 1; ++keep) {
                    if (task.expired()) return false;
                    auto apply_filt = [&](const Grid& in, Grid& out) -> bool {
                        uint8_t bg = infer_bg(in);
                        auto comps = extract_components(in, bg, conn8 != 0, mono != 0);
                        if (comps.size() < 2) return false;
                        int max_a = -1, min_a = 10000;
                        std::unordered_map<uint64_t, int> sh_cnt;
                        int col_cnt[16]{};
                        for (const auto& cp : comps) {
                            max_a = std::max(max_a, cp.area);
                            min_a = std::min(min_a, cp.area);
                            sh_cnt[cp.shape_hash]++;
                            col_cnt[cp.color & 15]++;
                        }
                        out = in;
                        int erased = 0;
                        for (const auto& cp : comps) {
                            bool pred_hit = false;
                            if (prop == 0) pred_hit = (cp.area == max_a);
                            else if (prop == 1) pred_hit = (cp.area == min_a);
                            else if (prop == 2) pred_hit = (sh_cnt[cp.shape_hash] == 1);
                            else if (prop == 3) pred_hit = (sh_cnt[cp.shape_hash] >= 2);
                            else if (prop == 4) pred_hit = cp.touches_border;
                            else if (prop == 5) pred_hit = (col_cnt[cp.color & 15] == 1);
                            else if (prop == 6) pred_hit = (cp.area >= 4);
                            bool erase_this = keep ? (!pred_hit) : pred_hit;
                            if (erase_this) {
                                for (auto [r, c] : cp.cells) { out.set(r, c, bg); erased++; }
                            }
                        }
                        return erased > 0;
                    };
                    bool ok = true;
                    for (int i = 0; i < task.n_tr; ++i) {
                        Grid pred;
                        if (!apply_filt(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                    }
                    if (ok) {
                        preds_out.clear();
                        for (const auto& te : task.te_in) {
                            Grid pred;
                            if (!apply_filt(te, pred)) return false;
                            preds_out.push_back(std::move(pred));
                        }
                        name_out = "cpp_obj_filter_" + std::to_string(conn8) + "_" + std::to_string(mono) + "_" + std::to_string(prop) + "_" + std::to_string(keep);
                        return true;
                    }
                }
            }
        }
    }
    return false;
}

// ============================================================================
// Family T: Masked Occlusion Restoration (H/V/HV/ROT180/DIAG/ANTI_DIAG/PERIODIC)
// Detects solid monochrome rectangular occluder mask (>=4 cells, <65% of grid)
// and reconstructs occluded cells from unmasked symmetry or 2D periodicity.
// ============================================================================
static bool try_masked_occlusion_restore(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }

    auto find_solid_mask = [](const Grid& g, int forced_mc, int& out_mc, int& r0, int& c0, int& r1, int& c1) -> bool {
        int best_area = -1;
        for (int mc = 0; mc < 10; ++mc) {
            if (forced_mc >= 0 && mc != forced_mc) continue;
            int cnt = 0, min_r = g.h, max_r = -1, min_c = g.w, max_c = -1;
            for (int r = 0; r < g.h; ++r) {
                for (int c = 0; c < g.w; ++c) {
                    if (g.at(r, c) == mc) {
                        cnt++;
                        min_r = std::min(min_r, r); max_r = std::max(max_r, r);
                        min_c = std::min(min_c, c); max_c = std::max(max_c, c);
                    }
                }
            }
            if (cnt < 4 || cnt * 100 >= g.h * g.w * 65) continue;
            int area = (max_r - min_r + 1) * (max_c - min_c + 1);
            if (cnt == area && area > best_area) {
                best_area = area;
                out_mc = mc; r0 = min_r; c0 = min_c; r1 = max_r; c1 = max_c;
            }
        }
        return best_area > 0;
    };

    // method: 0=H, 1=V, 2=HV, 3=ROT180, 4=DIAG, 5=ANTI_DIAG, 6=PERIODIC
    auto restore = [](const Grid& g, int r0, int c0, int r1, int c1, int method, Grid& out) -> bool {
        out = g;
        if (method == 6) {
            for (int pr = 1; pr <= std::min(g.h, 12); ++pr) {
                for (int pc = 1; pc <= std::min(g.w, 12); ++pc) {
                    if (pr == g.h && pc == g.w) continue;
                    int tile[144];
                    std::fill(std::begin(tile), std::end(tile), -1);
                    bool ok = true;
                    for (int r = 0; r < g.h && ok; ++r) {
                        for (int c = 0; c < g.w; ++c) {
                            if (r >= r0 && r <= r1 && c >= c0 && c <= c1) continue;
                            int k = (r % pr) * 12 + (c % pc);
                            int v = g.at(r, c);
                            if (tile[k] >= 0 && tile[k] != v) { ok = false; break; }
                            tile[k] = v;
                        }
                    }
                    if (!ok) continue;
                    for (int r = r0; r <= r1 && ok; ++r) {
                        for (int c = c0; c <= c1; ++c) {
                            int tv = tile[(r % pr) * 12 + (c % pc)];
                            if (tv < 0) { ok = false; break; }
                            out.set(r, c, static_cast<uint8_t>(tv));
                        }
                    }
                    if (ok) return true;
                }
            }
            return false;
        }
        if ((method == 4 || method == 5) && g.h != g.w) return false;
        for (int r = r0; r <= r1; ++r) {
            for (int c = c0; c <= c1; ++c) {
                int mr[3] = {-1, -1, -1}, mc_a[3] = {-1, -1, -1}, nm = 0;
                if (method == 0 || method == 2) { mr[nm] = r; mc_a[nm] = g.w - 1 - c; nm++; }
                if (method == 1 || method == 2) { mr[nm] = g.h - 1 - r; mc_a[nm] = c; nm++; }
                if (method == 3 || method == 2) { mr[nm] = g.h - 1 - r; mc_a[nm] = g.w - 1 - c; nm++; }
                if (method == 4) { mr[nm] = c; mc_a[nm] = r; nm++; }
                if (method == 5) { mr[nm] = g.w - 1 - c; mc_a[nm] = g.h - 1 - r; nm++; }
                bool filled = false;
                for (int m = 0; m < nm; ++m) {
                    if (!(mr[m] >= r0 && mr[m] <= r1 && mc_a[m] >= c0 && mc_a[m] <= c1)) {
                        out.set(r, c, g.at(mr[m], mc_a[m]));
                        filled = true;
                        break;
                    }
                }
                if (!filled) return false;
            }
        }
        return true;
    };

    for (int forced_mc = -1; forced_mc < 10; ++forced_mc) {
        if (task.expired()) return false;
        for (int method = 0; method <= 6; ++method) {
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                int mc = -1, r0 = 0, c0 = 0, r1 = 0, c1 = 0;
                Grid pred;
                if (!find_solid_mask(task.tr_in[i], forced_mc, mc, r0, c0, r1, c1) ||
                    !restore(task.tr_in[i], r0, c0, r1, c1, method, pred) ||
                    !(pred == task.tr_out[i])) {
                    ok = false; break;
                }
            }
            if (ok) {
                preds_out.clear();
                for (const auto& te : task.te_in) {
                    int mc = -1, r0 = 0, c0 = 0, r1 = 0, c1 = 0;
                    Grid pred;
                    if (!find_solid_mask(te, forced_mc, mc, r0, c0, r1, c1) ||
                        !restore(te, r0, c0, r1, c1, method, pred)) {
                        ok = false; break;
                    }
                    preds_out.push_back(std::move(pred));
                }
                if (ok) {
                    name_out = "cpp_occ_restore_" + std::to_string(forced_mc) + "_" + std::to_string(method);
                    return true;
                }
            }
        }
    }
    return false;
}

// ============================================================================
// Family V: Containment Hypergraph (`INSIDE` tree over 4-conn regions + holes)
// ============================================================================
static bool try_containment_hypergraph_rule(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 1) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
        if (task.tr_in[i].h < 3 || task.tr_in[i].w < 3) return false;
    }

    struct HGNode {
        int col = 0;
        int r0 = 0, c0 = 0, r1 = 0, c1 = 0;
        int area = 0;
        bool is_hole = false;
        int parent = -1;
        int child_holes = 0;
        std::vector<std::pair<int, int>> px;
    };

    auto build_hg = [](const Grid& g, int& bg_out) -> std::vector<HGNode> {
        bg_out = modal_color(g);
        const int H = g.h, W = g.w;
        std::vector<uint8_t> vis(static_cast<size_t>(H * W), 0);
        std::vector<HGNode> nodes;
        std::vector<std::pair<int, int>> q;
        static constexpr int dr[4] = {-1, 1, 0, 0};
        static constexpr int dc[4] = {0, 0, -1, 1};
        for (int r = 0; r < H; ++r) {
            for (int c = 0; c < W; ++c) {
                if (vis[r * W + c]) continue;
                int col = g.at(r, c);
                q.clear();
                q.emplace_back(r, c);
                vis[r * W + c] = 1;
                size_t head = 0;
                int r0 = r, r1 = r, c0 = c, c1 = c;
                while (head < q.size()) {
                    auto [cr, cc] = q[head++];
                    r0 = std::min(r0, cr); r1 = std::max(r1, cr);
                    c0 = std::min(c0, cc); c1 = std::max(c1, cc);
                    for (int k = 0; k < 4; ++k) {
                        int nr = cr + dr[k], nc = cc + dc[k];
                        if (nr >= 0 && nr < H && nc >= 0 && nc < W && !vis[nr * W + nc] && g.at(nr, nc) == col) {
                            vis[nr * W + nc] = 1;
                            q.emplace_back(nr, nc);
                        }
                    }
                }
                bool touches_border = (r0 == 0 || c0 == 0 || r1 == H - 1 || c1 == W - 1);
                if (col == bg_out && touches_border) continue;
                HGNode nd;
                nd.col = col;
                nd.r0 = r0; nd.c0 = c0; nd.r1 = r1; nd.c1 = c1;
                nd.area = static_cast<int>(q.size());
                nd.is_hole = (col == bg_out);
                nd.px = std::move(q);
                nodes.push_back(std::move(nd));
                if (nodes.size() > 128) return nodes;
            }
        }
        const int V = static_cast<int>(nodes.size());
        for (int i = 0; i < V; ++i) {
            int best_area = 1000000000;
            for (int j = 0; j < V; ++j) {
                if (i == j || nodes[j].area <= nodes[i].area) continue;
                if (nodes[j].r0 <= nodes[i].r0 && nodes[j].c0 <= nodes[i].c0 &&
                    nodes[j].r1 >= nodes[i].r1 && nodes[j].c1 >= nodes[i].c1) {
                    if (nodes[j].area < best_area) {
                        best_area = nodes[j].area;
                        nodes[i].parent = j;
                    }
                }
            }
        }
        for (int i = 0; i < V; ++i) {
            if (nodes[i].is_hole && nodes[i].parent >= 0) {
                nodes[nodes[i].parent].child_holes++;
            }
        }
        return nodes;
    };

    // Modes 0..4: 0=fill_holes_parent, 1=recolor_enclosed_to_parent, 2=keep_only_enclosed_fg,
    //             3=keep_only_parents_with_holes, 4=delete_parents_with_holes
    for (int mode = 0; mode < 5; ++mode) {
        auto apply_mode = [&](const Grid& g) -> Grid {
            int bg = 0;
            auto nodes = build_hg(g, bg);
            if (nodes.empty() || nodes.size() > 128) return g;
            Grid out = g;
            for (const auto& u : nodes) {
                if (mode == 0 && u.is_hole && u.parent >= 0) {
                    int pc = nodes[u.parent].col;
                    for (auto [r, c] : u.px) out.set(r, c, pc);
                } else if (mode == 1 && !u.is_hole && u.parent >= 0) {
                    int pc = nodes[u.parent].col;
                    for (auto [r, c] : u.px) out.set(r, c, pc);
                } else if (mode == 2 && !u.is_hole && u.parent < 0) {
                    for (auto [r, c] : u.px) out.set(r, c, bg);
                } else if (mode == 3 && !u.is_hole && u.parent < 0 && u.child_holes == 0) {
                    for (auto [r, c] : u.px) out.set(r, c, bg);
                } else if (mode == 4 && !u.is_hole && u.parent < 0 && u.child_holes > 0) {
                    for (auto [r, c] : u.px) out.set(r, c, bg);
                }
            }
            return out;
        };
        bool ok = true, any_chg = false;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid pred = apply_mode(task.tr_in[i]);
            if (!(pred == task.tr_out[i])) { ok = false; break; }
            if (!(pred == task.tr_in[i])) any_chg = true;
        }
        if (ok && any_chg) {
            preds_out.clear();
            for (const auto& te : task.te_in) preds_out.push_back(apply_mode(te));
            name_out = "cpp_hg_mode_" + std::to_string(mode);
            return true;
        }
    }

    // Mode 5: recolor top-level object by its enclosed hole count (learned map)
    int hc_map[16];
    std::fill(std::begin(hc_map), std::end(hc_map), -1);
    bool hc_ok = true, hc_chg = false;
    for (int i = 0; i < task.n_tr && hc_ok; ++i) {
        int bg = 0;
        auto nodes = build_hg(task.tr_in[i], bg);
        if (nodes.empty() || nodes.size() > 128) { hc_ok = false; break; }
        for (const auto& u : nodes) {
            if (u.is_hole || u.parent >= 0 || u.px.empty()) continue;
            int hc = std::min(15, u.child_holes);
            auto [r0, c0] = u.px[0];
            int oc = task.tr_out[i].at(r0, c0);
            for (auto [r, c] : u.px) {
                if (task.tr_out[i].at(r, c) != oc) { hc_ok = false; break; }
            }
            if (!hc_ok) break;
            if (hc_map[hc] == -1) hc_map[hc] = oc;
            else if (hc_map[hc] != oc) { hc_ok = false; break; }
            if (oc != u.col) hc_chg = true;
        }
    }
    if (hc_ok && hc_chg) {
        auto apply_hc = [&](const Grid& g, bool& valid) -> Grid {
            int bg = 0;
            auto nodes = build_hg(g, bg);
            Grid out = g;
            for (const auto& u : nodes) {
                if (u.is_hole || u.parent >= 0) continue;
                int hc = std::min(15, u.child_holes);
                if (hc_map[hc] < 0) { valid = false; return g; }
                for (auto [r, c] : u.px) out.set(r, c, hc_map[hc]);
            }
            return out;
        };
        bool all_ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            bool v = true;
            Grid p = apply_hc(task.tr_in[i], v);
            if (!v || !(p == task.tr_out[i])) { all_ok = false; break; }
        }
        if (all_ok) {
            preds_out.clear();
            bool v = true;
            for (const auto& te : task.te_in) {
                preds_out.push_back(apply_hc(te, v));
                if (!v) break;
            }
            if (v) {
                name_out = "cpp_hg_recolor_by_hole_count";
                return true;
            }
        }
    }
    return false;
}

// ============================================================================
// Family U: ID3 / CART Local Cell-Tree Rule Learner (C++17 Port)
// Induces a compact decision tree (depth<=4, leaves<=10) over 18 topological
// per-cell features + dynamic neighborhood/symmetry/ray actions.
// ============================================================================
static bool check_sdmhans_equiv(const Task& task, const std::function<Grid(const Grid&)>& fn);

static bool try_id3_cell_tree_rule(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;
    int total_cells = 0;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
        if (task.tr_in[i].h < 3 || task.tr_in[i].w < 3) return false;
        total_cells += task.tr_in[i].h * task.tr_in[i].w;
    }
    if (total_cells > 4200) return false;

    static constexpr int N_FEATS = 20;
    // actions: 0=KEEP, 1=ORTH_RAY, 2=DIAG_RAY, 3=DOM_N4, 4=SYM_H, 5=SYM_V, 6..15=LIT(0..9)
    struct CellSample {
        int feat[N_FEATS];
        int dyn[6];
        int target;
    };

    auto extract_grid = [](const Grid& g, const Grid* gy, std::vector<CellSample>& out) {
        uint8_t bg = infer_bg(g);
        int h = g.h, w = g.w;
        int row_nb[MAX_DIM]{}, col_nb[MAX_DIM]{};
        uint8_t n4_same[MAX_CELLS]{};
        uint8_t ext_reach[MAX_CELLS]{};
        // BFS from border bg cells to detect enclosed cavities
        std::vector<int> q;
        q.reserve(h * w);
        for (int r = 0; r < h; ++r) {
            for (int c = 0; c < w; ++c) {
                if ((r == 0 || c == 0 || r == h - 1 || c == w - 1) && g.at(r, c) == bg) {
                    ext_reach[r * w + c] = 1;
                    q.push_back(r * w + c);
                }
            }
        }
        for (size_t qi = 0; qi < q.size(); ++qi) {
            int cr = q[qi] / w, cc = q[qi] % w;
            static constexpr int dr4[4] = {-1, 1, 0, 0};
            static constexpr int dc4[4] = {0, 0, -1, 1};
            for (int k = 0; k < 4; ++k) {
                int nr = cr + dr4[k], nc = cc + dc4[k];
                if (nr >= 0 && nr < h && nc >= 0 && nc < w && !ext_reach[nr * w + nc] && g.at(nr, nc) == bg) {
                    ext_reach[nr * w + nc] = 1;
                    q.push_back(nr * w + nc);
                }
            }
        }
        for (int r = 0; r < h; ++r) {
            for (int c = 0; c < w; ++c) {
                uint8_t v = g.at(r, c);
                if (v != bg) { row_nb[r]++; col_nb[c]++; }
                int d4 = 0;
                if (r > 0 && g.at(r - 1, c) == v) d4++;
                if (r + 1 < h && g.at(r + 1, c) == v) d4++;
                if (c > 0 && g.at(r, c - 1) == v) d4++;
                if (c + 1 < w && g.at(r, c + 1) == v) d4++;
                n4_same[r * w + c] = static_cast<uint8_t>(d4);
            }
        }
        static constexpr int dr4[4] = {-1, 1, 0, 0};
        static constexpr int dc4[4] = {0, 0, -1, 1};
        for (int r = 0; r < h; ++r) {
            for (int c = 0; c < w; ++c) {
                uint8_t sc = g.at(r, c);
                int n4_nb_cnt = 0, n8_nb_cnt = 0, n8_same_cnt = 0, max_fr = 0;
                int c_hist[10]{}, distinct_mask = 0;
                for (int k = 0; k < 4; ++k) {
                    int nr = r + dr4[k], nc = c + dc4[k];
                    if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                        uint8_t nv = g.at(nr, nc);
                        if (nv != bg) { n4_nb_cnt++; c_hist[nv % 10]++; distinct_mask |= (1 << (nv % 10)); }
                        if (nv == sc) max_fr = std::max(max_fr, static_cast<int>(n4_same[nr * w + nc]));
                    }
                }
                int dom_n4 = sc, best_hc = 0;
                for (int cc = 0; cc < 10; ++cc) {
                    if (c_hist[cc] > best_hc) { best_hc = c_hist[cc]; dom_n4 = cc; }
                }
                for (int dr = -1; dr <= 1; ++dr) {
                    for (int dc = -1; dc <= 1; ++dc) {
                        if (dr == 0 && dc == 0) continue;
                        int nr = r + dr, nc = c + dc;
                        if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                            uint8_t nv = g.at(nr, nc);
                            if (nv != bg) n8_nb_cnt++;
                            if (nv == sc) n8_same_cnt++;
                        }
                    }
                }
                int is_plus = (sc != bg && (n4_same[r * w + c] == 4 || max_fr == 4)) ? 1 : 0;
                int has_2x2 = 0;
                if (sc != bg) {
                    for (int dr0 = -1; dr0 <= 0 && !has_2x2; ++dr0) {
                        for (int dc0 = -1; dc0 <= 0 && !has_2x2; ++dc0) {
                            if (r + dr0 >= 0 && r + dr0 + 1 < h && c + dc0 >= 0 && c + dc0 + 1 < w) {
                                if (g.at(r + dr0, c + dc0) == sc && g.at(r + dr0 + 1, c + dc0) == sc &&
                                    g.at(r + dr0, c + dc0 + 1) == sc && g.at(r + dr0 + 1, c + dc0 + 1) == sc)
                                    has_2x2 = 1;
                            }
                        }
                    }
                }
                int orth_ray = -1;
                if (sc == bg) {
                    int lc = -1, rc = -1, uc = -1, dc_c = -1;
                    for (int cc = c - 1; cc >= 0; --cc) if (g.at(r, cc) != bg) { lc = g.at(r, cc); break; }
                    for (int cc = c + 1; cc < w; ++cc) if (g.at(r, cc) != bg) { rc = g.at(r, cc); break; }
                    if (lc >= 0 && lc == rc) orth_ray = lc;
                    else {
                        for (int rr = r - 1; rr >= 0; --rr) if (g.at(rr, c) != bg) { uc = g.at(rr, c); break; }
                        for (int rr = r + 1; rr < h; ++rr) if (g.at(rr, c) != bg) { dc_c = g.at(rr, c); break; }
                        if (uc >= 0 && uc == dc_c) orth_ray = uc;
                    }
                }
                int diag_ray = -1;
                if (sc == bg) {
                    for (int sgn : {1, -1}) {
                        int p1 = -1, p2 = -1;
                        for (int k = 1; r - k >= 0 && c - k * sgn >= 0 && c - k * sgn < w; ++k)
                            if (g.at(r - k, c - k * sgn) != bg) { p1 = g.at(r - k, c - k * sgn); break; }
                        for (int k = 1; r + k < h && c + k * sgn >= 0 && c + k * sgn < w; ++k)
                            if (g.at(r + k, c + k * sgn) != bg) { p2 = g.at(r + k, c + k * sgn); break; }
                        if (p1 >= 0 && p1 == p2) { diag_ray = p1; break; }
                    }
                }
                CellSample smp{};
                smp.feat[0] = sc;
                smp.feat[1] = (sc == bg) ? 1 : 0;
                smp.feat[2] = n4_nb_cnt;
                smp.feat[3] = n8_nb_cnt;
                smp.feat[4] = n4_same[r * w + c];
                smp.feat[5] = n8_same_cnt;
                smp.feat[6] = max_fr;
                smp.feat[7] = is_plus;
                smp.feat[8] = has_2x2;
                smp.feat[9] = __builtin_popcount(distinct_mask);
                smp.feat[10] = (row_nb[r] > 0) ? 1 : 0;
                smp.feat[11] = (col_nb[c] > 0) ? 1 : 0;
                smp.feat[12] = (row_nb[r] == w) ? 1 : 0;
                smp.feat[13] = (col_nb[c] == h) ? 1 : 0;
                smp.feat[14] = (r == 0 || c == 0 || r == h - 1 || c == w - 1) ? 1 : 0;
                smp.feat[15] = r & 1;
                smp.feat[16] = c & 1;
                smp.feat[17] = (orth_ray >= 0) ? 1 : 0;
                smp.feat[18] = (diag_ray >= 0) ? 1 : 0;
                smp.feat[19] = (sc == bg && !ext_reach[r * w + c]) ? 1 : 0;
                smp.dyn[0] = sc;
                smp.dyn[1] = (orth_ray >= 0) ? orth_ray : sc;
                smp.dyn[2] = (diag_ray >= 0) ? diag_ray : sc;
                smp.dyn[3] = dom_n4;
                smp.dyn[4] = g.at(r, w - 1 - c);
                smp.dyn[5] = g.at(h - 1 - r, c);
                smp.target = gy ? gy->at(r, c) : 0;
                out.push_back(smp);
            }
        }
    };

    std::vector<CellSample> samples;
    samples.reserve(total_cells);
    for (int i = 0; i < task.n_tr; ++i) extract_grid(task.tr_in[i], &task.tr_out[i], samples);

    struct TreeNode {
        bool is_leaf = true;
        int action = 0; // 0..5=dyn, 6..15=lit(action-6)
        int feat_i = 0;
        int val = 0;
        int left = -1;
        int right = -1;
    };
    std::vector<TreeNode> nodes;
    nodes.reserve(32);
    int leaf_cnt = 0;

    auto find_pure = [&](const std::vector<int>& idxs) -> int {
        for (int act = 0; act < 6; ++act) {
            bool ok = true;
            for (int idx : idxs) if (samples[idx].dyn[act] != samples[idx].target) { ok = false; break; }
            if (ok) return act;
        }
        int t0 = samples[idxs[0]].target;
        for (int idx : idxs) if (samples[idx].target != t0) return -1;
        return 6 + t0;
    };

    auto fit = [&](auto& self, const std::vector<int>& idxs, int depth) -> int {
        if (task.expired() || nodes.size() >= 24) return -1;
        if (idxs.empty()) {
            int nid = static_cast<int>(nodes.size());
            nodes.push_back({true, 6, 0, 0, -1, -1});
            return nid;
        }
        int pure = find_pure(idxs);
        if (pure >= 0) {
            if (++leaf_cnt > 6) return -1;
            int nid = static_cast<int>(nodes.size());
            nodes.push_back({true, pure, 0, 0, -1, -1});
            return nid;
        }
        if (depth >= 3) return -1;

        long long best_sc = -1;
        int best_fi = -1, best_val = 0;
        for (int fi = 0; fi < N_FEATS; ++fi) {
            // Collect distinct feature values up to 12
            int vals[14], nvals = 0;
            bool too_many = false;
            for (int idx : idxs) {
                int v = samples[idx].feat[fi];
                bool seen = false;
                for (int k = 0; k < nvals; ++k) if (vals[k] == v) { seen = true; break; }
                if (!seen) {
                    if (nvals >= 12) { too_many = true; break; }
                    vals[nvals++] = v;
                }
            }
            if (too_many || nvals < 2) continue;
            for (int vi = 0; vi < nvals; ++vi) {
                int v = vals[vi];
                std::vector<int> l_idx, r_idx;
                for (int idx : idxs) {
                    if (samples[idx].feat[fi] == v) l_idx.push_back(idx);
                    else r_idx.push_back(idx);
                }
                if (l_idx.size() < 3 || r_idx.size() < 3) continue;
                int lp = (find_pure(l_idx) >= 0) ? 1 : 0;
                int rp = (find_pure(r_idx) >= 0) ? 1 : 0;
                long long sc = static_cast<long long>(lp + rp) * 10000LL + std::min(l_idx.size(), r_idx.size());
                if (sc > best_sc) { best_sc = sc; best_fi = fi; best_val = v; }
            }
        }
        if (best_fi < 0) return -1;
        std::vector<int> l_idx, r_idx;
        for (int idx : idxs) {
            if (samples[idx].feat[best_fi] == best_val) l_idx.push_back(idx);
            else r_idx.push_back(idx);
        }
        int nid = static_cast<int>(nodes.size());
        nodes.push_back({false, 0, best_fi, best_val, -1, -1});
        int l_id = self(self, l_idx, depth + 1);
        if (l_id < 0) return -1;
        int r_id = self(self, r_idx, depth + 1);
        if (r_id < 0) return -1;
        nodes[nid].left = l_id;
        nodes[nid].right = r_id;
        return nid;
    };

    std::vector<int> all_idxs(samples.size());
    for (size_t i = 0; i < samples.size(); ++i) all_idxs[i] = static_cast<int>(i);
    int root = fit(fit, all_idxs, 0);
    if (root < 0) return false;

    auto eval_grid = [&](const Grid& g) -> Grid {
        std::vector<CellSample> gs;
        gs.reserve(g.h * g.w);
        extract_grid(g, nullptr, gs);
        Grid out{g.h, g.w};
        for (int r = 0; r < g.h; ++r) {
            for (int c = 0; c < g.w; ++c) {
                const auto& sp = gs[r * g.w + c];
                int cur = root;
                while (!nodes[cur].is_leaf) {
                    cur = (sp.feat[nodes[cur].feat_i] == nodes[cur].val) ? nodes[cur].left : nodes[cur].right;
                }
                int act = nodes[cur].action;
                uint8_t val = (act >= 6) ? static_cast<uint8_t>(act - 6) : static_cast<uint8_t>(sp.dyn[act]);
                out.set(r, c, val);
            }
        }
        return out;
    };

    for (int i = 0; i < task.n_tr; ++i) {
        if (!(eval_grid(task.tr_in[i]) == task.tr_out[i])) return false;
    }

    // LOOCV generalization gate to eliminate pixel-memorization false positives (FP=6 -> 0):
    // - For n_tr == 2: require compact rule (leaf_cnt <= 2, max 1 split) AND sdmhans equivariance.
    // - For n_tr >= 3: fit the same ID3 learner on (n_tr - 1) pairs (holding out pair 0 and pair n_tr-1)
    //   and require exact generalization on the held-out pair!
    if (task.n_tr == 2) {
        if (leaf_cnt > 2) return false;
        if (!check_sdmhans_equiv(task, eval_grid)) return false;
    } else {
        if (leaf_cnt > 3) return false;
        int n_hold = std::min(task.n_tr, 4);
        for (int h_idx = 0; h_idx < n_hold; ++h_idx) {
            if (task.expired()) return false;
            std::vector<CellSample> cv_samples;
            for (int i = 0; i < task.n_tr; ++i) {
                if (i == h_idx) continue;
                extract_grid(task.tr_in[i], &task.tr_out[i], cv_samples);
            }
            if (cv_samples.empty()) return false;
            std::vector<TreeNode> cv_nodes;
            cv_nodes.reserve(32);
            int cv_leaves = 0;
            auto cv_find_pure = [&](const std::vector<int>& idxs) -> int {
                for (int act = 0; act < 6; ++act) {
                    bool ok = true;
                    for (int idx : idxs) if (cv_samples[idx].dyn[act] != cv_samples[idx].target) { ok = false; break; }
                    if (ok) return act;
                }
                int t0 = cv_samples[idxs[0]].target;
                for (int idx : idxs) if (cv_samples[idx].target != t0) return -1;
                return 6 + t0;
            };
            auto cv_fit = [&](auto& self, const std::vector<int>& idxs, int depth) -> int {
                if (task.expired() || cv_nodes.size() >= 24) return -1;
                if (idxs.empty()) {
                    int nid = static_cast<int>(cv_nodes.size());
                    cv_nodes.push_back({true, 6, 0, 0, -1, -1});
                    return nid;
                }
                int pure = cv_find_pure(idxs);
                if (pure >= 0) {
                    if (++cv_leaves > 6) return -1;
                    int nid = static_cast<int>(cv_nodes.size());
                    cv_nodes.push_back({true, pure, 0, 0, -1, -1});
                    return nid;
                }
                if (depth >= 3) return -1;
                long long best_sc = -1;
                int best_fi = -1, best_val = 0;
                for (int fi = 0; fi < N_FEATS; ++fi) {
                    int vals[14], nvals = 0;
                    bool too_many = false;
                    for (int idx : idxs) {
                        int v = cv_samples[idx].feat[fi];
                        bool seen = false;
                        for (int k = 0; k < nvals; ++k) if (vals[k] == v) { seen = true; break; }
                        if (!seen) {
                            if (nvals >= 12) { too_many = true; break; }
                            vals[nvals++] = v;
                        }
                    }
                    if (too_many || nvals < 2) continue;
                    for (int vi = 0; vi < nvals; ++vi) {
                        int v = vals[vi];
                        std::vector<int> l_idx, r_idx;
                        for (int idx : idxs) {
                            if (cv_samples[idx].feat[fi] == v) l_idx.push_back(idx);
                            else r_idx.push_back(idx);
                        }
                        if (l_idx.size() < 3 || r_idx.size() < 3) continue;
                        int lp = (cv_find_pure(l_idx) >= 0) ? 1 : 0;
                        int rp = (cv_find_pure(r_idx) >= 0) ? 1 : 0;
                        long long sc = static_cast<long long>(lp + rp) * 10000LL + std::min(l_idx.size(), r_idx.size());
                        if (sc > best_sc) { best_sc = sc; best_fi = fi; best_val = v; }
                    }
                }
                if (best_fi < 0) return -1;
                std::vector<int> l_idx, r_idx;
                for (int idx : idxs) {
                    if (cv_samples[idx].feat[best_fi] == best_val) l_idx.push_back(idx);
                    else r_idx.push_back(idx);
                }
                int nid = static_cast<int>(cv_nodes.size());
                cv_nodes.push_back({false, 0, best_fi, best_val, -1, -1});
                int l_id = self(self, l_idx, depth + 1);
                if (l_id < 0) return -1;
                int r_id = self(self, r_idx, depth + 1);
                if (r_id < 0) return -1;
                cv_nodes[nid].left = l_id;
                cv_nodes[nid].right = r_id;
                return nid;
            };
            std::vector<int> cv_all(cv_samples.size());
            for (size_t i = 0; i < cv_samples.size(); ++i) cv_all[i] = static_cast<int>(i);
            int cv_root = cv_fit(cv_fit, cv_all, 0);
            if (cv_root < 0) return false;
            std::vector<CellSample> hs;
            extract_grid(task.tr_in[h_idx], nullptr, hs);
            const Grid& hg = task.tr_in[h_idx];
            Grid h_pred{hg.h, hg.w};
            for (int r = 0; r < hg.h; ++r) {
                for (int c = 0; c < hg.w; ++c) {
                    const auto& sp = hs[r * hg.w + c];
                    int cur = cv_root;
                    while (!cv_nodes[cur].is_leaf) {
                        cur = (sp.feat[cv_nodes[cur].feat_i] == cv_nodes[cur].val) ? cv_nodes[cur].left : cv_nodes[cur].right;
                    }
                    int act = cv_nodes[cur].action;
                    h_pred.set(r, c, (act >= 6) ? static_cast<uint8_t>(act - 6) : static_cast<uint8_t>(sp.dyn[act]));
                }
            }
            if (!(h_pred == task.tr_out[h_idx])) return false;
        }
    }

    preds_out.clear();
    for (const auto& te : task.te_in) preds_out.push_back(eval_grid(te));
    name_out = "cpp_cell_tree_L" + std::to_string(leaf_cnt);
    return true;
}

// ============================================================================
// Family W: Legend-Keyed Hole Fill, Object Diagonal Pack, Singleton Ray & Extrude
// ============================================================================
static bool try_legend_hole_and_ray_extrude(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 1) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
        if (task.tr_in[i].h < 3 || task.tr_in[i].w < 3) return false;
    }

    static constexpr int dr[4] = {-1, 1, 0, 0};
    static constexpr int dc[4] = {0, 0, -1, 1};

    // 1. Legend-keyed enclosed hole fill
    {
        auto apply_legend_hole = [&](const Grid& g) -> Grid {
            const int H = g.h, W = g.w;
            int bg = modal_color(g);
            std::vector<uint8_t> vis(static_cast<size_t>(H * W), 0);
            struct Hole { std::vector<std::pair<int, int>> px; int border; };
            std::vector<Hole> holes;
            std::vector<std::pair<int, int>> q;
            int hole_mask = 0;
            for (int r = 0; r < H; ++r) {
                for (int c = 0; c < W; ++c) {
                    if (g.at(r, c) != bg || vis[r * W + c]) continue;
                    q.clear();
                    q.emplace_back(r, c);
                    vis[r * W + c] = 1;
                    bool touches = false;
                    int bmask = 0;
                    size_t head = 0;
                    while (head < q.size()) {
                        auto [cr, cc] = q[head++];
                        if (cr == 0 || cc == 0 || cr == H - 1 || cc == W - 1) touches = true;
                        for (int k = 0; k < 4; ++k) {
                            int nr = cr + dr[k], nc = cc + dc[k];
                            if (nr < 0 || nr >= H || nc < 0 || nc >= W) continue;
                            int nv = g.at(nr, nc);
                            if (nv == bg && !vis[nr * W + nc]) {
                                vis[nr * W + nc] = 1;
                                q.emplace_back(nr, nc);
                            } else if (nv != bg) {
                                bmask |= (1 << (nv & 15));
                            }
                        }
                    }
                    if (!touches && __builtin_popcount(bmask) == 1) {
                        int bcol = __builtin_ctz(bmask);
                        holes.push_back({std::move(q), bcol});
                        hole_mask |= (1 << bcol);
                    }
                }
            }
            if (holes.empty()) return g;
            std::fill(vis.begin(), vis.end(), 0);
            int cmap[16];
            std::fill(std::begin(cmap), std::end(cmap), -1);
            int best_score = 0;
            for (int r = 0; r < H; ++r) {
                for (int c = 0; c < W; ++c) {
                    if (g.at(r, c) == bg || vis[r * W + c]) continue;
                    q.clear();
                    q.emplace_back(r, c);
                    vis[r * W + c] = 1;
                    int r0 = r, r1 = r, c0 = c, c1 = c;
                    size_t head = 0;
                    while (head < q.size()) {
                        auto [cr, cc] = q[head++];
                        r0 = std::min(r0, cr); r1 = std::max(r1, cr);
                        c0 = std::min(c0, cc); c1 = std::max(c1, cc);
                        for (int k = 0; k < 4; ++k) {
                            int nr = cr + dr[k], nc = cc + dc[k];
                            if (nr >= 0 && nr < H && nc >= 0 && nc < W && g.at(nr, nc) != bg && !vis[nr * W + nc]) {
                                vis[nr * W + nc] = 1;
                                q.emplace_back(nr, nc);
                            }
                        }
                    }
                    int rh = r1 - r0 + 1, rw = c1 - c0 + 1;
                    if (static_cast<int>(q.size()) != rh * rw) continue;
                    auto try_kv = [&](const std::vector<int>& ks, const std::vector<int>& vs) {
                        int kmask = 0;
                        for (int kv : ks) {
                            if (kmask & (1 << kv)) return;
                            kmask |= (1 << kv);
                        }
                        int ov = __builtin_popcount(kmask & hole_mask);
                        if (ov > best_score) {
                            best_score = ov;
                            std::fill(std::begin(cmap), std::end(cmap), -1);
                            for (size_t i = 0; i < ks.size(); ++i) cmap[ks[i]] = vs[i];
                        }
                    };
                    if (rh == 2 && rw >= 2) {
                        std::vector<int> top, bot;
                        for (int cc = c0; cc <= c1; ++cc) { top.push_back(g.at(r0, cc)); bot.push_back(g.at(r1, cc)); }
                        try_kv(top, bot);
                        try_kv(bot, top);
                    }
                    if (rw == 2 && rh >= 2) {
                        std::vector<int> lft, rgt;
                        for (int rr = r0; rr <= r1; ++rr) { lft.push_back(g.at(rr, c0)); rgt.push_back(g.at(rr, c1)); }
                        try_kv(lft, rgt);
                        try_kv(rgt, lft);
                    }
                }
            }
            if (best_score == 0) return g;
            Grid out = g;
            for (const auto& hl : holes) {
                int v = cmap[hl.border];
                if (v >= 0) {
                    for (auto [hr, hc] : hl.px) out.set(hr, hc, v);
                }
            }
            return out;
        };
        bool ok = true, any_chg = false;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid p = apply_legend_hole(task.tr_in[i]);
            if (!(p == task.tr_out[i])) { ok = false; break; }
            if (!(p == task.tr_in[i])) any_chg = true;
        }
        if (ok && any_chg) {
            preds_out.clear();
            for (const auto& te : task.te_in) preds_out.push_back(apply_legend_hole(te));
            name_out = "cpp_legend_hole_fill";
            return true;
        }
    }

    // 2. Corner-to-corner diagonal object packing (`03560426` family)
    {
        auto apply_pack_diag = [&](const Grid& g) -> Grid {
            const int H = g.h, W = g.w;
            uint8_t bg = modal_color(g);
            auto objs = extract_components(g, bg, false, true);
            if (objs.size() < 2) return g;
            std::sort(objs.begin(), objs.end(), [](const Component& a, const Component& b) {
                if (a.min_c != b.min_c) return a.min_c < b.min_c;
                return a.min_r < b.min_r;
            });
            Grid out{H, W};
            out.c.fill(bg);
            int cur_r = 0, cur_c = 0;
            for (const auto& o : objs) {
                for (auto [cr, cc] : o.cells) {
                    int nr = cur_r + (cr - o.min_r), nc = cur_c + (cc - o.min_c);
                    if (nr >= 0 && nr < H && nc >= 0 && nc < W) out.set(nr, nc, o.color);
                }
                cur_r += (o.max_r - o.min_r);
                cur_c += (o.max_c - o.min_c);
            }
            return out;
        };
        bool ok = true, any_chg = false;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid p = apply_pack_diag(task.tr_in[i]);
            if (!(p == task.tr_out[i])) { ok = false; break; }
            if (!(p == task.tr_in[i])) any_chg = true;
        }
        if (ok && any_chg) {
            preds_out.clear();
            for (const auto& te : task.te_in) preds_out.push_back(apply_pack_diag(te));
            name_out = "cpp_object_pack_diag";
            return true;
        }
    }

    // 3. Aligned same-color singleton ray projection + object recolor (adj4 = true / false)
    for (int adj4 = 1; adj4 >= 0; --adj4) {
        auto apply_ray_recolor = [&](const Grid& g) -> Grid {
            const int H = g.h, W = g.w;
            uint8_t bg = modal_color(g);
            auto objs = extract_components(g, bg, false, true);
            std::vector<std::vector<std::pair<int, int>>> singles(16);
            std::vector<int> cid_map(static_cast<size_t>(H * W), -1);
            bool any_s = false;
            for (int oi = 0; oi < static_cast<int>(objs.size()); ++oi) {
                if (objs[oi].cells.size() == 1) {
                    auto [sr, sc] = objs[oi].cells[0];
                    singles[objs[oi].color & 15].emplace_back(sr, sc);
                    any_s = true;
                } else {
                    for (auto [orow, ocol] : objs[oi].cells) cid_map[orow * W + ocol] = oi;
                }
            }
            if (!any_s) return g;
            struct RayPt { int r, c; uint8_t col; };
            std::vector<RayPt> rpts;
            for (int col = 0; col < 16; ++col) {
                const auto& pts = singles[col];
                for (size_t i = 0; i < pts.size(); ++i) {
                    auto [r1, c1] = pts[i];
                    for (size_t j = i + 1; j < pts.size(); ++j) {
                        auto [r2, c2] = pts[j];
                        if (r1 == r2 && r1 != 0 && r1 != H - 1) {
                            bool b1 = (c1 == 0 || c1 == W - 1), b2 = (c2 == 0 || c2 == W - 1);
                            if ((b1 || b2) && !(b1 && b2)) continue;
                            for (int c = std::min(c1, c2); c <= std::max(c1, c2); ++c) rpts.push_back({r1, c, static_cast<uint8_t>(col)});
                        } else if (c1 == c2 && c1 != 0 && c1 != W - 1) {
                            bool b1 = (r1 == 0 || r1 == H - 1), b2 = (r2 == 0 || r2 == H - 1);
                            if ((b1 || b2) && !(b1 && b2)) continue;
                            for (int r = std::min(r1, r2); r <= std::max(r1, r2); ++r) rpts.push_back({r, c1, static_cast<uint8_t>(col)});
                        }
                    }
                }
            }
            if (rpts.empty()) return g;
            Grid out = g;
            std::vector<int> hit_col(objs.size(), -1);
            for (const auto& rp : rpts) {
                if (out.at(rp.r, rp.c) == bg) out.set(rp.r, rp.c, rp.col);
                else if (cid_map[rp.r * W + rp.c] >= 0) hit_col[cid_map[rp.r * W + rp.c]] = rp.col;
                if (adj4) {
                    for (int k = 0; k < 4; ++k) {
                        int nr = rp.r + dr[k], nc = rp.c + dc[k];
                        if (nr >= 0 && nr < H && nc >= 0 && nc < W && cid_map[nr * W + nc] >= 0) {
                            hit_col[cid_map[nr * W + nc]] = rp.col;
                        }
                    }
                }
            }
            for (size_t oi = 0; oi < objs.size(); ++oi) {
                if (hit_col[oi] >= 0) {
                    uint8_t hc = static_cast<uint8_t>(hit_col[oi]);
                    for (auto [orow, ocol] : objs[oi].cells) out.set(orow, ocol, hc);
                }
            }
            return out;
        };
        bool ok = true, any_chg = false;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid p = apply_ray_recolor(task.tr_in[i]);
            if (!(p == task.tr_out[i])) { ok = false; break; }
            if (!(p == task.tr_in[i])) any_chg = true;
        }
        if (ok && any_chg) {
            preds_out.clear();
            for (const auto& te : task.te_in) preds_out.push_back(apply_ray_recolor(te));
            name_out = adj4 ? "cpp_ray_recolor_objs_adj4" : "cpp_ray_recolor_objs";
            return true;
        }
    }

    // 4. Extrude objects to uniform border wall (0=R, 1=L, 2=B, 3=T)
    for (int side = 0; side < 4; ++side) {
        auto apply_extrude = [&](const Grid& g) -> Grid {
            const int H = g.h, W = g.w;
            uint8_t bg = modal_color(g);
            uint8_t wc = 0;
            if (side == 0 || side == 1) {
                int col_idx = (side == 0) ? (W - 1) : 0;
                wc = g.at(0, col_idx);
                if (wc == bg) return g;
                for (int r = 1; r < H; ++r) if (g.at(r, col_idx) != wc) return g;
            } else {
                int row_idx = (side == 2) ? (H - 1) : 0;
                wc = g.at(row_idx, 0);
                if (wc == bg) return g;
                for (int c = 1; c < W; ++c) if (g.at(row_idx, c) != wc) return g;
            }
            auto objs = extract_components(g, bg, false, true);
            std::vector<Component> segs;
            for (const auto& o : objs) if (o.color != wc) segs.push_back(o);
            if (segs.empty()) return g;
            std::sort(segs.begin(), segs.end(), [&](const Component& a, const Component& b) {
                if (side == 0) return a.max_c > b.max_c;
                if (side == 1) return a.min_c < b.min_c;
                if (side == 2) return a.max_r > b.max_r;
                return a.min_r < b.min_r;
            });
            Grid out = g;
            for (const auto& o : segs) {
                if (side == 0) {
                    for (int r = o.min_r; r <= o.max_r; ++r)
                        for (int c = o.max_c + 1; c < W - 1; ++c) { if (out.at(r, c) == bg) out.set(r, c, o.color); else break; }
                } else if (side == 1) {
                    for (int r = o.min_r; r <= o.max_r; ++r)
                        for (int c = o.min_c - 1; c >= 1; --c) { if (out.at(r, c) == bg) out.set(r, c, o.color); else break; }
                } else if (side == 2) {
                    for (int c = o.min_c; c <= o.max_c; ++c)
                        for (int r = o.max_r + 1; r < H - 1; ++r) { if (out.at(r, c) == bg) out.set(r, c, o.color); else break; }
                } else {
                    for (int c = o.min_c; c <= o.max_c; ++c)
                        for (int r = o.min_r - 1; r >= 1; --r) { if (out.at(r, c) == bg) out.set(r, c, o.color); else break; }
                }
            }
            return out;
        };
        bool ok = true, any_chg = false;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid p = apply_extrude(task.tr_in[i]);
            if (!(p == task.tr_out[i])) { ok = false; break; }
            if (!(p == task.tr_in[i])) any_chg = true;
        }
        if (ok && any_chg) {
            preds_out.clear();
            for (const auto& te : task.te_in) preds_out.push_back(apply_extrude(te));
            name_out = "cpp_extrude_to_wall_" + std::to_string(side);
            return true;
        }
    }
    return false;
}

// ============================================================================
// Family X: 2D Periodic Wallpaper Completion, Dihedral Occlusion Repair & Tiling
// ============================================================================
static bool try_2d_dihedral_tiling_and_sym_repair(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 1) return false;

    // X1: Exact 2D periodic lattice completion (same-dim occluded patch repair)
    bool all_same = true;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) { all_same = false; break; }
    }
    if (all_same) {
        for (int hc = -1; hc <= 9; ++hc) { // -1 = infer minority/isolated uniform hole color per grid
            for (int pr = 1; pr <= 10; ++pr) {
                for (int pc = 1; pc <= 10; ++pc) {
                    if (pr == 1 && pc == 1) continue;
                    auto apply_period = [&](const Grid& g, bool& ok_grid) -> Grid {
                        ok_grid = false;
                        if (pr * 2 > g.h && pc * 2 > g.w) return g;
                        uint8_t hole = 255;
                        if (hc >= 0) {
                            hole = static_cast<uint8_t>(hc);
                        } else {
                            // Try bg=0 or modal color as occluded hole
                            int cnt[16]{};
                            for (int i = 0; i < g.h * g.w; ++i) cnt[g.c[i] & 15]++;
                            int best = 0;
                            for (int k = 1; k < 10; ++k) if (cnt[k] > cnt[best]) best = k;
                            hole = static_cast<uint8_t>(best);
                        }
                        std::vector<int> pat(static_cast<size_t>(pr * pc), -1);
                        for (int r = 0; r < g.h; ++r) {
                            for (int c = 0; c < g.w; ++c) {
                                uint8_t v = g.at(r, c);
                                if (v == hole) continue;
                                int idx = (r % pr) * pc + (c % pc);
                                if (pat[idx] < 0) pat[idx] = v;
                                else if (pat[idx] != v) return g;
                            }
                        }
                        for (int v : pat) if (v < 0) return g;
                        Grid out = g;
                        bool chg = false;
                        for (int r = 0; r < g.h; ++r) {
                            for (int c = 0; c < g.w; ++c) {
                                uint8_t want = static_cast<uint8_t>(pat[(r % pr) * pc + (c % pc)]);
                                if (out.at(r, c) == hole && want != hole) { out.set(r, c, want); chg = true; }
                            }
                        }
                        ok_grid = chg;
                        return out;
                    };
                    bool ok = true;
                    for (int i = 0; i < task.n_tr; ++i) {
                        bool og = false;
                        Grid p = apply_period(task.tr_in[i], og);
                        if (!og || !(p == task.tr_out[i])) { ok = false; break; }
                    }
                    if (ok) {
                        preds_out.clear();
                        for (const auto& te : task.te_in) {
                            bool og = false;
                            preds_out.push_back(apply_period(te, og));
                        }
                        name_out = "cpp_2d_period_fill_" + std::to_string(pr) + "x" + std::to_string(pc);
                        return true;
                    }
                    if (task.expired()) return false;
                }
            }
        }

        // X2: 4-fold + multi-axis dihedral symmetry completion (H-flip, V-flip, Rot180, Transpose, 4-way closure)
        for (int sym = 0; sym <= 4; ++sym) {
            for (int hc = 0; hc <= 9; ++hc) {
                uint8_t hcol = static_cast<uint8_t>(hc);
                bool tr_in_all_have = true, tr_out_has_mask = false;
                for (int i = 0; i < task.n_tr; ++i) {
                    bool in_has = false;
                    for (int r = 0; r < task.tr_in[i].h && !in_has; ++r)
                        for (int c = 0; c < task.tr_in[i].w; ++c)
                            if (task.tr_in[i].at(r, c) == hcol) { in_has = true; break; }
                    if (!in_has) tr_in_all_have = false;
                    for (int r = 0; r < task.tr_out[i].h && !tr_out_has_mask; ++r)
                        for (int c = 0; c < task.tr_out[i].w; ++c)
                            if (task.tr_out[i].at(r, c) == hcol) { tr_out_has_mask = true; break; }
                }
                auto apply_sym = [&](const Grid& g, bool& any_chg) -> Grid {
                    any_chg = false;
                    if ((sym == 3 || sym == 4) && g.h != g.w) return g;
                    Grid out = g;
                    int passes = (sym == 4) ? 2 : 1;
                    for (int p = 0; p < passes; ++p) {
                        for (int r = 0; r < g.h; ++r) {
                            for (int c = 0; c < g.w; ++c) {
                                if (out.at(r, c) != hcol) continue;
                                if (sym < 4) {
                                    int rr = r, cc = c;
                                    if (sym == 0) cc = g.w - 1 - c;
                                    else if (sym == 1) rr = g.h - 1 - r;
                                    else if (sym == 2) { rr = g.h - 1 - r; cc = g.w - 1 - c; }
                                    else { rr = c; cc = r; }
                                    uint8_t pv = g.at(rr, cc);
                                    if (pv != hcol) { out.set(r, c, pv); any_chg = true; }
                                } else {
                                    int coords[4][2] = {{r, g.w - 1 - c}, {g.h - 1 - r, c}, {g.h - 1 - r, g.w - 1 - c}, {c, r}};
                                    for (int k = 0; k < 4; ++k) {
                                        uint8_t pv = out.at(coords[k][0], coords[k][1]);
                                        if (pv != hcol) { out.set(r, c, pv); any_chg = true; break; }
                                    }
                                }
                            }
                        }
                    }
                    return out;
                };
                bool ok = true, any_all = false;
                for (int i = 0; i < task.n_tr; ++i) {
                    bool chg = false;
                    Grid p = apply_sym(task.tr_in[i], chg);
                    if (!(p == task.tr_out[i])) { ok = false; break; }
                    if (chg) any_all = true;
                }
                if (ok && any_all) {
                    std::vector<Grid> cand_preds;
                    bool test_sound = true;
                    for (const auto& te : task.te_in) {
                        bool chg = false;
                        Grid tp = apply_sym(te, chg);
                        if (tr_in_all_have && !tr_out_has_mask) {
                            for (int r = 0; r < tp.h && test_sound; ++r)
                                for (int c = 0; c < tp.w; ++c)
                                    if (tp.at(r, c) == hcol) { test_sound = false; break; }
                        }
                        if (!test_sound) break;
                        cand_preds.push_back(std::move(tp));
                    }
                    if (!test_sound) continue;
                    preds_out = std::move(cand_preds);
                    name_out = "cpp_dihedral_sym_fill_" + std::to_string(sym) + "_c" + std::to_string(hc);
                    return true;
                }
            }
        }
    }

    // X3: Alternating dihedral 2x2 / k x m tiling (`[I, flipH(I); flipV(I), rot180(I)]`, etc.)
    bool mul_ok = true;
    int kh = 0, kw = 0;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_out[i].h % task.tr_in[i].h != 0 || task.tr_out[i].w % task.tr_in[i].w != 0) { mul_ok = false; break; }
        int rh = task.tr_out[i].h / task.tr_in[i].h, rw = task.tr_out[i].w / task.tr_in[i].w;
        if (i == 0) { kh = rh; kw = rw; }
        else if (rh != kh || rw != kw) { mul_ok = false; break; }
    }
    if (mul_ok && (kh > 1 || kw > 1) && kh <= 6 && kw <= 6) {
        // Mode 0: plain repeat; Mode 1: alternating flipH on odd col, flipV on odd row; Mode 2: checkerboard rot90/180
        for (int mode = 0; mode <= 2; ++mode) {
            auto apply_tile = [&](const Grid& g) -> Grid {
                Grid out{g.h * kh, g.w * kw};
                for (int br = 0; br < kh; ++br) {
                    for (int bc = 0; bc < kw; ++bc) {
                        Grid tile = g;
                        if (mode == 1) {
                            if (bc & 1) tile = apply_prim(tile, OP_FLIPH);
                            if (br & 1) tile = apply_prim(tile, OP_FLIPV);
                        } else if (mode == 2) {
                            if ((br + bc) & 1) tile = apply_prim(tile, OP_ROT180);
                        }
                        for (int r = 0; r < g.h; ++r)
                            for (int c = 0; c < g.w; ++c)
                                out.set(br * g.h + r, bc * g.w + c, tile.at(r, c));
                    }
                }
                return out;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                if (!(apply_tile(task.tr_in[i]) == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                for (const auto& te : task.te_in) preds_out.push_back(apply_tile(te));
                name_out = "cpp_tile_dihedral_" + std::to_string(mode) + "_" + std::to_string(kh) + "x" + std::to_string(kw);
                return true;
            }
        }
    }
    return false;
}

// ============================================================================
// Family Y: Minimal / Frame Subgrid Crop & Unique-Color / Gap-Split Reduction
// ============================================================================
static bool try_subgrid_crop_and_mask_compose(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 1) return false;
    // Y1: Crop tight bbox of non-bg, interior of largest hollow rectangle, or unique-color object
    for (int mode = 0; mode < 4; ++mode) {
        auto apply_crop = [&](const Grid& g, bool& ok_c) -> Grid {
            ok_c = false;
            uint8_t bg = modal_color(g);
            int r0 = g.h, r1 = -1, c0 = g.w, c1 = -1;
            if (mode == 0 || mode == 1) {
                // Tight bbox of all non-bg cells (mode=1 strips 1px solid border if hollow frame)
                for (int r = 0; r < g.h; ++r) {
                    for (int c = 0; c < g.w; ++c) {
                        if (g.at(r, c) != bg) {
                            r0 = std::min(r0, r); r1 = std::max(r1, r);
                            c0 = std::min(c0, c); c1 = std::max(c1, c);
                        }
                    }
                }
                if (mode == 1) { r0++; r1--; c0++; c1--; }
            } else {
                // mode=2: bbox of least-frequent non-bg color; mode=3: bbox of most-frequent non-bg color
                int cnt[16]{};
                for (int i = 0; i < g.h * g.w; ++i) cnt[g.c[i] & 15]++;
                int best_col = -1;
                int best_val = (mode == 2) ? 100000 : -1;
                for (int k = 0; k < 10; ++k) {
                    if (k == bg || cnt[k] == 0) continue;
                    if ((mode == 2 && cnt[k] < best_val) || (mode == 3 && cnt[k] > best_val)) {
                        best_val = cnt[k]; best_col = k;
                    }
                }
                if (best_col < 0) return g;
                for (int r = 0; r < g.h; ++r) {
                    for (int c = 0; c < g.w; ++c) {
                        if (g.at(r, c) == best_col) {
                            r0 = std::min(r0, r); r1 = std::max(r1, r);
                            c0 = std::min(c0, c); c1 = std::max(c1, c);
                        }
                    }
                }
            }
            if (r1 < r0 || c1 < c0 || (r1 - r0 + 1 == g.h && c1 - c0 + 1 == g.w)) return g;
            Grid out{r1 - r0 + 1, c1 - c0 + 1};
            for (int r = r0; r <= r1; ++r)
                for (int c = c0; c <= c1; ++c)
                    out.set(r - r0, c - c0, g.at(r, c));
            ok_c = true;
            return out;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            bool oc = false;
            Grid p = apply_crop(task.tr_in[i], oc);
            if (!oc || !(p == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            for (const auto& te : task.te_in) {
                bool oc = false;
                preds_out.push_back(apply_crop(te, oc));
            }
            name_out = "cpp_subgrid_crop_" + std::to_string(mode);
            return true;
        }
    }
    return false;
}

// ============================================================================
// Family Z: 2-Step Crop+Dihedral/Scale Composition & Zero-Gap Split Boolean Reduce
// ============================================================================
static bool try_object_relational_2step_beam(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 1) return false;

    // Z1: Crop (non-bg / minority / majority) -> Dihedral (8 symmetries)
    for (int cmode = 0; cmode < 3; ++cmode) {
        auto do_crop = [&](const Grid& g, bool& ok_c) -> Grid {
            ok_c = false;
            uint8_t bg = modal_color(g);
            int r0 = g.h, r1 = -1, c0 = g.w, c1 = -1;
            int tgt = -1;
            if (cmode > 0) {
                int cnt[16]{};
                for (int i = 0; i < g.h * g.w; ++i) cnt[g.c[i] & 15]++;
                int best = (cmode == 1) ? 100000 : -1;
                for (int k = 0; k < 10; ++k) {
                    if (k == bg || cnt[k] == 0) continue;
                    if ((cmode == 1 && cnt[k] < best) || (cmode == 2 && cnt[k] > best)) { best = cnt[k]; tgt = k; }
                }
                if (tgt < 0) return g;
            }
            for (int r = 0; r < g.h; ++r) {
                for (int c = 0; c < g.w; ++c) {
                    uint8_t v = g.at(r, c);
                    bool hit = (cmode == 0) ? (v != bg) : (v == tgt);
                    if (hit) { r0 = std::min(r0, r); r1 = std::max(r1, r); c0 = std::min(c0, c); c1 = std::max(c1, c); }
                }
            }
            if (r1 < r0 || c1 < c0) return g;
            Grid out{r1 - r0 + 1, c1 - c0 + 1};
            for (int r = r0; r <= r1; ++r) for (int c = c0; c <= c1; ++c) out.set(r - r0, c - c0, g.at(r, c));
            ok_c = true;
            return out;
        };
        static constexpr int D8[7] = {OP_ROT90, OP_ROT180, OP_ROT270, OP_FLIPH, OP_FLIPV, OP_TRANS, -1};
        for (int dop : D8) {
            if (dop < 0) continue;
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                bool oc = false;
                Grid c_g = do_crop(task.tr_in[i], oc);
                if (!oc || !(apply_prim(c_g, dop) == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                for (const auto& te : task.te_in) {
                    bool oc = false;
                    preds_out.push_back(apply_prim(do_crop(te, oc), dop));
                }
                name_out = "cpp_z1_crop_dihedral_" + std::to_string(cmode) + "_" + std::to_string(dop);
                return true;
            }
        }
    }

    // Z2: Seamless even-half split (H/2 or W/2 with no divider bar) + boolean panel ops (AND/OR/XOR)
    for (int axis = 0; axis < 2; ++axis) {
        auto extract_halves = [&](const Grid& g, Grid& a, Grid& b) -> bool {
            if (axis == 0) {
                if (g.w < 2 || (g.w & 1)) return false;
                int hw = g.w / 2;
                a = Grid{g.h, hw}; b = Grid{g.h, hw};
                for (int r = 0; r < g.h; ++r) for (int c = 0; c < hw; ++c) { a.set(r, c, g.at(r, c)); b.set(r, c, g.at(r, c + hw)); }
                return true;
            } else {
                if (g.h < 2 || (g.h & 1)) return false;
                int hh = g.h / 2;
                a = Grid{hh, g.w}; b = Grid{hh, g.w};
                for (int r = 0; r < hh; ++r) for (int c = 0; c < g.w; ++c) { a.set(r, c, g.at(r, c)); b.set(r, c, g.at(r + hh, c)); }
                return true;
            }
        };
        bool dims_ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid a, b;
            if (!extract_halves(task.tr_in[i], a, b) || a.h != task.tr_out[i].h || a.w != task.tr_out[i].w) { dims_ok = false; break; }
        }
        if (!dims_ok) continue;
        // Infer target highlight color from first output non-zero cell
        int out_col = -1;
        for (int i = 0; i < task.n_tr && out_col < 0; ++i)
            for (int j = 0; j < task.tr_out[i].h * task.tr_out[i].w; ++j)
                if (task.tr_out[i].c[j] != 0) { out_col = task.tr_out[i].c[j]; break; }
        if (out_col < 0) out_col = 1;
        for (int bop = 0; bop < 4; ++bop) { // 0=AND(out_col), 1=OR(out_col), 2=XOR(out_col), 3=NOR(out_col)
            auto apply_half_bool = [&](const Grid& g) -> Grid {
                Grid a, b;
                extract_halves(g, a, b);
                Grid out{a.h, a.w};
                for (int r = 0; r < a.h; ++r) {
                    for (int c = 0; c < a.w; ++c) {
                        bool pa = (a.at(r, c) != 0), pb = (b.at(r, c) != 0);
                        bool hit = (bop == 0) ? (pa && pb) : (bop == 1) ? (pa || pb) : (bop == 2) ? (pa != pb) : (!pa && !pb);
                        out.set(r, c, hit ? static_cast<uint8_t>(out_col) : 0);
                    }
                }
                return out;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) if (!(apply_half_bool(task.tr_in[i]) == task.tr_out[i])) { ok = false; break; }
            if (ok) {
                preds_out.clear();
                for (const auto& te : task.te_in) preds_out.push_back(apply_half_bool(te));
                name_out = "cpp_z2_half_bool_" + std::to_string(axis) + "_" + std::to_string(bop);
                return true;
            }
        }
    }
    return false;
}

// ============================================================================
// Family AA: Framed Subcell Periodic/Outlier, Hole-Split Pack & Lattice Ray Fill
// ============================================================================
static bool try_framed_subcell_and_lattice_rules(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 1) return false;

    // AA1: Framed subcell row-band outlier collapse (`38007db0` family)
    {
        auto apply_outlier = [&](const Grid& g, bool& chg) -> Grid {
            chg = false;
            const int H = g.h, W = g.w;
            if (H < 5 || W < 5) return g;
            uint8_t bc = g.at(0, 0);
            std::vector<int> vb, hb;
            for (int c = 0; c < W; ++c) {
                bool ok = true;
                for (int r = 0; r < H; ++r) if (g.at(r, c) != bc) { ok = false; break; }
                if (ok) vb.push_back(c);
            }
            for (int r = 0; r < H; ++r) {
                bool ok = true;
                for (int c = 0; c < W; ++c) if (g.at(r, c) != bc) { ok = false; break; }
                if (ok) hb.push_back(r);
            }
            if (vb.size() < 3 || hb.size() < 2 || vb.front() != 0 || vb.back() != W - 1 || hb.front() != 0 || hb.back() != H - 1) return g;
            std::vector<std::vector<uint8_t>> rows_out;
            for (size_t ri = 0; ri + 1 < hb.size(); ++ri) {
                int r0 = hb[ri], r1 = hb[ri + 1];
                int r_start = (ri == 0) ? r0 : (r0 + 1);
                struct CellBlk { std::vector<std::vector<uint8_t>> mat; uint64_t h; };
                std::vector<CellBlk> blks;
                std::unordered_map<uint64_t, int> freq;
                for (size_t ci = 0; ci + 1 < vb.size(); ++ci) {
                    CellBlk cb;
                    uint64_t hv = 14695981039346656037ULL;
                    for (int r = r_start; r <= r1; ++r) {
                        std::vector<uint8_t> rw;
                        for (int c = vb[ci]; c <= vb[ci + 1]; ++c) {
                            uint8_t v = g.at(r, c);
                            rw.push_back(v);
                            hv ^= v; hv *= 1099511628211ULL;
                        }
                        cb.mat.push_back(std::move(rw));
                    }
                    cb.h = hv;
                    freq[hv]++;
                    blks.push_back(std::move(cb));
                }
                int pick = 0;
                for (int bi = 0; bi < static_cast<int>(blks.size()); ++bi) {
                    if (freq[blks[bi].h] == 1) { pick = bi; break; }
                }
                for (auto& rw : blks[pick].mat) rows_out.push_back(std::move(rw));
            }
            if (rows_out.empty() || rows_out[0].empty()) return g;
            int oh = static_cast<int>(rows_out.size()), ow = static_cast<int>(rows_out[0].size());
            if (oh > MAX_DIM || ow > MAX_DIM) return g;
            Grid out{oh, ow};
            for (int r = 0; r < oh; ++r) for (int c = 0; c < ow; ++c) out.set(r, c, rows_out[r][c]);
            chg = !(out == g);
            return out;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            bool chg = false;
            Grid p = apply_outlier(task.tr_in[i], chg);
            if (!chg || !(p == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            for (const auto& te : task.te_in) { bool chg = false; preds_out.push_back(apply_outlier(te, chg)); }
            name_out = "cpp_framed_subcell_outlier_collapse";
            return true;
        }
    }

    // AA2: Framed subcell axis-periodic repair (`135a2760` family)
    {
        auto apply_per_rep = [&](const Grid& g, bool& chg) -> Grid {
            chg = false;
            const int H = g.h, W = g.w;
            if (H < 5 || W < 5) return g;
            uint8_t bc = g.at(0, 0);
            std::vector<int> vb, hb;
            for (int c = 0; c < W; ++c) {
                bool ok = true; for (int r = 0; r < H; ++r) if (g.at(r, c) != bc) { ok = false; break; }
                if (ok) vb.push_back(c);
            }
            for (int r = 0; r < H; ++r) {
                bool ok = true; for (int c = 0; c < W; ++c) if (g.at(r, c) != bc) { ok = false; break; }
                if (ok) hb.push_back(r);
            }
            if (vb.size() < 2 || hb.size() < 2 || vb.front() != 0 || vb.back() != W - 1 || hb.front() != 0 || hb.back() != H - 1) return g;
            Grid out = g;
            for (size_t ri = 0; ri + 1 < hb.size(); ++ri) {
                int r0 = hb[ri] + 1, r1 = hb[ri + 1] - 1;
                for (size_t ci = 0; ci + 1 < vb.size(); ++ci) {
                    int c0 = vb[ci] + 1, c1 = vb[ci + 1] - 1;
                    if (r1 - r0 < 2 || c1 - c0 < 2) continue;
                    uint8_t pad_c = g.at(r0, c0);
                    if (pad_c == bc) continue;
                    bool frame_ok = true;
                    for (int c = c0; c <= c1 && frame_ok; ++c) if (g.at(r0, c) != pad_c || g.at(r1, c) != pad_c) frame_ok = false;
                    for (int r = r0; r <= r1 && frame_ok; ++r) if (g.at(r, c0) != pad_c || g.at(r, c1) != pad_c) frame_ok = false;
                    if (!frame_ok) continue;
                    int ir0 = r0 + 1, ir1 = r1, ic0 = c0 + 1, ic1 = c1;
                    int ih = ir1 - ir0, iw = ic1 - ic0;
                    if (ih <= 0 || iw <= 0) continue;
                    if (iw >= ih * 2 && iw >= 4) {
                        for (int r = ir0; r < ir1; ++r) {
                            int bp = 0, be = iw;
                            std::vector<uint8_t> bt;
                            for (int p = 2; p <= std::min(iw / 2, 7); ++p) {
                                std::vector<uint8_t> tile(static_cast<size_t>(p), 0);
                                for (int m = 0; m < p; ++m) {
                                    int cnt[16]{};
                                    for (int k = m; k < iw; k += p) cnt[out.at(r, ic0 + k) & 15]++;
                                    int bcol = 0; for (int k = 1; k < 10; ++k) if (cnt[k] > cnt[bcol]) bcol = k;
                                    tile[m] = static_cast<uint8_t>(bcol);
                                }
                                int err = 0;
                                for (int i = 0; i < iw; ++i) if (out.at(r, ic0 + i) != tile[i % p]) err++;
                                if (err > 0 && err < be && err * 3 <= iw) { be = err; bp = p; bt = std::move(tile); }
                            }
                            if (bp > 0) {
                                for (int i = 0; i < iw; ++i) out.set(r, ic0 + i, bt[i % bp]);
                                chg = true;
                            }
                        }
                    } else if (ih >= 6) {
                        int bp = 0, be = ih * iw;
                        std::vector<std::vector<uint8_t>> bt;
                        for (int p = 2; p <= std::min(ih / 2, 7); ++p) {
                            std::vector<std::vector<uint8_t>> rtile(static_cast<size_t>(p), std::vector<uint8_t>(static_cast<size_t>(iw), 0));
                            for (int m = 0; m < p; ++m) {
                                for (int c_i = 0; c_i < iw; ++c_i) {
                                    int cnt[16]{};
                                    for (int k = m; k < ih; k += p) cnt[out.at(ir0 + k, ic0 + c_i) & 15]++;
                                    int bcol = 0; for (int k = 1; k < 10; ++k) if (cnt[k] > cnt[bcol]) bcol = k;
                                    rtile[m][c_i] = static_cast<uint8_t>(bcol);
                                }
                            }
                            int err = 0;
                            for (int r_i = 0; r_i < ih; ++r_i)
                                for (int c_i = 0; c_i < iw; ++c_i)
                                    if (out.at(ir0 + r_i, ic0 + c_i) != rtile[r_i % p][c_i]) err++;
                            if (err > 0 && err < be && err * 3 <= ih * iw) { be = err; bp = p; bt = std::move(rtile); }
                        }
                        if (bp > 0) {
                            for (int r_i = 0; r_i < ih; ++r_i)
                                for (int c_i = 0; c_i < iw; ++c_i)
                                    out.set(ir0 + r_i, ic0 + c_i, bt[r_i % bp][c_i]);
                            chg = true;
                        }
                    }
                }
            }
            return out;
        };
        bool ok = true, any_c = false;
        for (int i = 0; i < task.n_tr; ++i) {
            bool chg = false;
            Grid p = apply_per_rep(task.tr_in[i], chg);
            if (!(p == task.tr_out[i])) { ok = false; break; }
            if (chg) any_c = true;
        }
        if (ok && any_c) {
            preds_out.clear();
            for (const auto& te : task.te_in) { bool chg = false; preds_out.push_back(apply_per_rep(te, chg)); }
            name_out = "cpp_framed_row_periodic_repair";
            return true;
        }
    }

    // AA3: Topological object split by enclosed holes (`2ba387bc` family)
    {
        auto has_hole = [&](const Component& comp, int H, int W) -> bool {
            int bh = comp.max_r - comp.min_r + 1, bw = comp.max_c - comp.min_c + 1;
            if (bh < 3 || bw < 3) return false;
            std::vector<uint8_t> occ(static_cast<size_t>(bh * bw), 0);
            for (auto [r, c] : comp.cells) occ[(r - comp.min_r) * bw + (c - comp.min_c)] = 1;
            std::vector<uint8_t> ext(static_cast<size_t>(bh * bw), 0);
            std::vector<std::pair<int, int>> q;
            for (int r = 0; r < bh; ++r) for (int c = 0; c < bw; ++c) {
                if ((r == 0 || r == bh - 1 || c == 0 || c == bw - 1) && !occ[r * bw + c] && !ext[r * bw + c]) {
                    ext[r * bw + c] = 1; q.emplace_back(r, c);
                }
            }
            static constexpr int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
            for (size_t qi = 0; qi < q.size(); ++qi) {
                auto [rr, cc] = q[qi];
                for (int k = 0; k < 4; ++k) {
                    int nr = rr + dr4[k], nc = cc + dc4[k];
                    if (nr >= 0 && nr < bh && nc >= 0 && nc < bw && !occ[nr * bw + nc] && !ext[nr * bw + nc]) {
                        ext[nr * bw + nc] = 1; q.emplace_back(nr, nc);
                    }
                }
            }
            for (int i = 0; i < bh * bw; ++i) if (!occ[i] && !ext[i]) return true;
            return false;
        };
        auto apply_hole_pack = [&](const Grid& g, bool& chg) -> Grid {
            chg = false;
            uint8_t bg = modal_color(g);
            auto objs = extract_components(g, bg, false, true);
            if (objs.size() < 2) return g;
            std::vector<Component> left, right;
            int bw = 1, bh = 1;
            for (const auto& o : objs) {
                bw = std::max(bw, o.max_c - o.min_c + 1);
                bh = std::max(bh, o.max_r - o.min_r + 1);
                if (has_hole(o, g.h, g.w)) left.push_back(o);
                else right.push_back(o);
            }
            if (left.empty() || right.empty()) return g;
            auto cmp_pos = [](const Component& a, const Component& b) {
                return a.min_r != b.min_r ? a.min_r < b.min_r : a.min_c < b.min_c;
            };
            std::sort(left.begin(), left.end(), cmp_pos);
            std::sort(right.begin(), right.end(), cmp_pos);
            int rows = static_cast<int>(std::max(left.size(), right.size()));
            int oh = rows * bh, ow = 2 * bw;
            if (oh > MAX_DIM || ow > MAX_DIM) return g;
            Grid out{oh, ow};
            out.c.fill(bg);
            for (size_t ri = 0; ri < left.size(); ++ri)
                for (auto [cr, cc] : left[ri].cells)
                    out.set(static_cast<int>(ri) * bh + (cr - left[ri].min_r), cc - left[ri].min_c, left[ri].color);
            for (size_t ri = 0; ri < right.size(); ++ri)
                for (auto [cr, cc] : right[ri].cells)
                    out.set(static_cast<int>(ri) * bh + (cr - right[ri].min_r), bw + (cc - right[ri].min_c), right[ri].color);
            chg = true;
            return out;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            bool chg = false;
            Grid p = apply_hole_pack(task.tr_in[i], chg);
            if (!chg || !(p == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            for (const auto& te : task.te_in) { bool chg = false; preds_out.push_back(apply_hole_pack(te, chg)); }
            name_out = "cpp_object_split_by_holes_pack";
            return true;
        }
    }

    // AA4: Edge-anchored 1D arithmetic lattice progression ray + stop-marker recolor (`16de56c4`)
    {
        auto apply_arith_ray = [&](const Grid& g, bool& chg) -> Grid {
            chg = false;
            const int H = g.h, W = g.w;
            uint8_t bg = modal_color(g);
            auto ray_1d = [&](const std::vector<uint8_t>& vals, bool from_end) -> std::vector<uint8_t> {
                int n = static_cast<int>(vals.size());
                std::vector<uint8_t> seq = vals;
                if (from_end) std::reverse(seq.begin(), seq.end());
                if (seq[0] == bg) return vals;
                uint8_t acol = seq[0];
                int step = -1;
                for (int i = 1; i < n; ++i) if (seq[i] == acol) { step = i; break; }
                if (step <= 0) return vals;
                std::vector<int> pts{0};
                uint8_t stop_col = acol;
                bool stop_hit = false;
                for (int pos = step; pos < n; pos += step) {
                    pts.push_back(pos);
                    uint8_t v = seq[pos];
                    if (v != bg && v != acol) { stop_col = v; stop_hit = true; break; }
                }
                uint8_t fc = stop_hit ? stop_col : acol;
                std::vector<uint8_t> res = seq;
                for (int p : pts) res[p] = fc;
                if (from_end) std::reverse(res.begin(), res.end());
                return res;
            };
            int lh = 0, rh = 0, th = 0, bh = 0;
            for (int r = 0; r < H; ++r) { if (g.at(r, 0) != bg) lh++; if (g.at(r, W - 1) != bg) rh++; }
            for (int c = 0; c < W; ++c) { if (g.at(0, c) != bg) th++; if (g.at(H - 1, c) != bg) bh++; }
            Grid out = g;
            if (std::max(lh, rh) >= std::max(th, bh) && std::max(lh, rh) >= 1) {
                bool fe = rh > lh;
                for (int r = 0; r < H; ++r) {
                    std::vector<uint8_t> row(static_cast<size_t>(W));
                    for (int c = 0; c < W; ++c) row[c] = g.at(r, c);
                    auto nl = ray_1d(row, fe);
                    if (nl != row) { for (int c = 0; c < W; ++c) out.set(r, c, nl[c]); chg = true; }
                }
            } else if (std::max(th, bh) >= 1) {
                bool fe = bh > th;
                for (int c = 0; c < W; ++c) {
                    std::vector<uint8_t> col(static_cast<size_t>(H));
                    for (int r = 0; r < H; ++r) col[r] = g.at(r, c);
                    auto nl = ray_1d(col, fe);
                    if (nl != col) { for (int r = 0; r < H; ++r) out.set(r, c, nl[r]); chg = true; }
                }
            }
            return out;
        };
        bool ok = true, any_c = false;
        for (int i = 0; i < task.n_tr; ++i) {
            bool chg = false;
            Grid p = apply_arith_ray(task.tr_in[i], chg);
            if (!(p == task.tr_out[i])) { ok = false; break; }
            if (chg) any_c = true;
        }
        if (ok && any_c) {
            preds_out.clear();
            for (const auto& te : task.te_in) { bool chg = false; preds_out.push_back(apply_arith_ray(te, chg)); }
            name_out = "cpp_arithmetic_lattice_ray_fill";
            return true;
        }
    }

    // AA5: Solid vertical divider bar + run-length encoded periodic horizontal projection (`1ae2feb7`)
    {
        auto apply_div_rl = [&](const Grid& g, bool& chg) -> Grid {
            chg = false;
            const int H = g.h, W = g.w;
            uint8_t bg = modal_color(g);
            int div_c = -1;
            for (int c = 1; c < W - 1; ++c) {
                int non_bg = 0;
                int div_col = -1;
                bool uni = true;
                for (int r = 0; r < H; ++r) {
                    uint8_t v = g.at(r, c);
                    if (v != bg) {
                        non_bg++;
                        if (div_col < 0) div_col = v;
                        else if (v != div_col) { uni = false; break; }
                    }
                }
                if (uni && div_col >= 0 && non_bg >= std::max(3, H / 2)) { div_c = c; break; }
            }
            if (div_c < 0) return g;
            bool left_empty = true, right_empty = true;
            for (int r = 0; r < H; ++r) {
                for (int c = 0; c < div_c; ++c) if (g.at(r, c) != bg) left_empty = false;
                for (int c = div_c + 1; c < W; ++c) if (g.at(r, c) != bg) right_empty = false;
            }
            Grid out = g;
            for (int r = 0; r < H; ++r) {
                if (right_empty) {
                    int c = 0;
                    while (c < div_c) {
                        if (g.at(r, c) != bg) {
                            uint8_t col = g.at(r, c);
                            int j = c; while (j < div_c && g.at(r, j) == col) j++;
                            int period = j - c;
                            for (int pos = div_c + 1; pos < W; pos += period) { out.set(r, pos, col); chg = true; }
                            c = j;
                        } else c++;
                    }
                } else if (left_empty) {
                    int c = W - 1;
                    while (c > div_c) {
                        if (g.at(r, c) != bg) {
                            uint8_t col = g.at(r, c);
                            int j = c; while (j > div_c && g.at(r, j) == col) j--;
                            int period = c - j;
                            for (int pos = div_c - 1; pos >= 0; pos -= period) { out.set(r, pos, col); chg = true; }
                            c = j;
                        } else c--;
                    }
                }
            }
            return out;
        };
        bool ok = true, any_c = false;
        for (int i = 0; i < task.n_tr; ++i) {
            bool chg = false;
            Grid p = apply_div_rl(task.tr_in[i], chg);
            if (!(p == task.tr_out[i])) { ok = false; break; }
            if (chg) any_c = true;
        }
        if (ok && any_c) {
            preds_out.clear();
            for (const auto& te : task.te_in) { bool chg = false; preds_out.push_back(apply_div_rl(te, chg)); }
            name_out = "cpp_divider_runlength_periodic_proj";
            return true;
        }
    }
    return false;
}

static bool all_same_dims(const Task& task) {
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }
    return task.n_tr > 0;
}

// =========================================================================
// Family AB: General ARCGraph Object-Physics, Stencil, Crossbar & Docking
// =========================================================================
static bool try_arcgraph_object_physics_and_stencil(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    // AB1: Gravity basin liquid displacement (`28a6681f`)
    if (all_same_dims(task)) {
        auto apply_basin = [&](const Grid& g, uint8_t liq_col) -> Grid {
            const int H = g.h, W = g.w;
            if (H < 4 || W < 4) return g;
            uint8_t bg = modal_color(g);
            if (liq_col == bg) return g;
            // Flood-fill liquid-reachable (bg or liq_col) cells starting from all liq_col cells
            std::vector<uint8_t> reach(static_cast<size_t>(H * W), 0);
            std::vector<int> q;
            for (int r = 0; r < H; ++r) {
                for (int c = 0; c < W; ++c) {
                    int idx = r * W + c;
                    if (g.c[idx] == liq_col) {
                        reach[idx] = 1;
                        q.push_back(idx);
                    }
                }
            }
            if (q.empty()) return g;
            for (size_t qi = 0; qi < q.size(); ++qi) {
                int idx = q[qi], r = idx / W, c = idx % W;
                const int drs[4] = {-1, 1, 0, 0}, dcs[4] = {0, 0, -1, 1};
                for (int d = 0; d < 4; ++d) {
                    int nr = r + drs[d], nc = c + dcs[d];
                    if (nr >= 0 && nr < H && nc >= 0 && nc < W) {
                        int ni = nr * W + nc;
                        uint8_t nv = g.c[ni];
                        if (!reach[ni] && (nv == bg || nv == liq_col)) { reach[ni] = 1; q.push_back(ni); }
                    }
                }
            }
            Grid out = g;
            int free_count = 0;
            for (int r = 0; r < H; ++r) {
                int c = 0;
                while (c < W) {
                    if (g.at(r, c) == liq_col) {
                        int c0 = c;
                        while (c + 1 < W && g.at(r, c + 1) == liq_col) c++;
                        int c1 = c;
                        if ((c0 > 0 && g.at(r, c0 - 1) == bg) || (c1 + 1 < W && g.at(r, c1 + 1) == bg)) {
                            for (int cc = c0; cc <= c1; ++cc) { out.set(r, cc, bg); free_count++; }
                        }
                    }
                    c++;
                }
            }
            if (free_count == 0) return g;
            int rem = free_count;
            for (int mode = 0; mode < 3 && rem > 0; ++mode) {
                bool prog = true;
                while (rem > 0 && prog) {
                    prog = false;
                    for (int r = H - 1; r >= 0 && rem > 0; --r) {
                        int c = 0;
                        while (c < W && rem > 0) {
                            if (out.at(r, c) == bg && reach[r * W + c]) {
                                int c0 = c;
                                while (c + 1 < W && out.at(r, c + 1) == bg && reach[r * W + c + 1]) c++;
                                int c1 = c;
                                int lw = (c0 > 0) ? out.at(r, c0 - 1) : -1;
                                int rw = (c1 + 1 < W) ? out.at(r, c1 + 1) : -1;
                                bool lw_ok = (lw >= 0 && lw != bg && lw != liq_col);
                                bool rw_ok = (rw >= 0 && rw != bg && rw != liq_col);
                                bool supp = (r == H - 1);
                                if (!supp) {
                                    supp = true;
                                    for (int cc = c0; cc <= c1; ++cc) if (out.at(r + 1, cc) == bg) { supp = false; break; }
                                }
                                bool ok = false;
                                if (supp) {
                                    if (mode == 0) ok = lw_ok && rw_ok && lw == rw;
                                    else if (mode == 1) ok = lw_ok && rw_ok;
                                    else ok = (lw_ok && rw < 0) || (rw_ok && lw < 0);
                                }
                                if (ok) {
                                    for (int cc = c0; cc <= c1 && rem > 0; ++cc) {
                                        out.set(r, cc, liq_col);
                                        rem--;
                                        prog = true;
                                    }
                                }
                            }
                            c++;
                        }
                    }
                }
            }
            return (rem == 0) ? out : g;
        };
        uint16_t common_mask = 0x3FF;
        for (int i = 0; i < task.n_tr; ++i) {
            uint8_t bg = modal_color(task.tr_in[i]);
            uint16_t m = 0;
            for (int k = 0; k < task.tr_in[i].h * task.tr_in[i].w; ++k)
                if (task.tr_in[i].c[k] != bg) m |= (1u << task.tr_in[i].c[k]);
            common_mask &= m;
        }
        for (int lc = 0; lc < 10; ++lc) {
            if (!(common_mask & (1u << lc))) continue;
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                if (!(apply_basin(task.tr_in[i], static_cast<uint8_t>(lc)) == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                for (const auto& te : task.te_in) preds_out.push_back(apply_basin(te, static_cast<uint8_t>(lc)));
                name_out = "cpp_arcgraph_gravity_basin_fill:" + std::to_string(lc);
                return true;
            }
        }
    }

    // AB2: Crossbar span sort (`31f7f899`)
    if (all_same_dims(task)) {
        auto apply_crossbar = [&](const Grid& g, bool& chg) -> Grid {
            chg = false;
            const int H = g.h, W = g.w;
            if (H < 3 || W < 3) return g;
            uint8_t bg = modal_color(g);
            int mid_r = 0, best_nbg = -1;
            for (int r = 0; r < H; ++r) {
                int cnt = 0;
                for (int c = 0; c < W; ++c) if (g.at(r, c) != bg) cnt++;
                if (cnt > best_nbg) { best_nbg = cnt; mid_r = r; }
            }
            if (best_nbg < std::max(3, W / 2)) return g;
            std::array<int, 10> mcnt{};
            for (int c = 0; c < W; ++c) if (g.at(mid_r, c) != bg) mcnt[g.at(mid_r, c)]++;
            uint8_t axis_col = 0; int axis_best = -1;
            for (int col = 0; col < 10; ++col) if (mcnt[col] > axis_best) { axis_best = mcnt[col]; axis_col = static_cast<uint8_t>(col); }
            struct Bar { int c0, c1; uint8_t col; int r_lo, r_hi; };
            std::vector<Bar> bars;
            int c = 0;
            while (c < W) {
                std::vector<int> rs;
                for (int r = 0; r < H; ++r) if (r != mid_r && g.at(r, c) != bg) rs.push_back(r);
                if (rs.empty()) {
                    if (g.at(mid_r, c) != bg && g.at(mid_r, c) != axis_col) {
                        uint8_t cc = g.at(mid_r, c);
                        int ce = c;
                        while (ce + 1 < W) {
                            bool any_o = false;
                            for (int r = 0; r < H; ++r) if (r != mid_r && g.at(r, ce + 1) != bg) { any_o = true; break; }
                            if (!any_o && g.at(mid_r, ce + 1) == cc) ce++; else break;
                        }
                        bars.push_back({c, ce, cc, mid_r, mid_r});
                        c = ce + 1;
                        continue;
                    }
                    c++;
                    continue;
                }
                uint8_t cc = g.at(rs[0], c);
                int ce = c;
                while (ce + 1 < W) {
                    std::vector<int> rs2;
                    for (int r = 0; r < H; ++r) if (r != mid_r && g.at(r, ce + 1) != bg) rs2.push_back(r);
                    if (rs2 == rs && g.at(rs2[0], ce + 1) == cc) ce++; else break;
                }
                int rlo = std::min(rs.front(), mid_r), rhi = std::max(rs.back(), mid_r);
                bars.push_back({c, ce, cc, rlo, rhi});
                c = ce + 1;
            }
            if (bars.size() < 2) return g;
            std::vector<std::pair<int, int>> spans;
            for (const auto& b : bars) spans.push_back({b.r_lo, b.r_hi});
            std::sort(spans.begin(), spans.end(), [](const auto& a, const auto& b) {
                int la = a.second - a.first, lb = b.second - b.first;
                return (la != lb) ? (la < lb) : (a.first < b.first);
            });
            Grid out = g;
            for (size_t bi = 0; bi < bars.size(); ++bi) {
                for (int cc = bars[bi].c0; cc <= bars[bi].c1; ++cc) {
                    for (int r = 0; r < H; ++r) {
                        if (r == mid_r) continue;
                        uint8_t nv = (r >= spans[bi].first && r <= spans[bi].second) ? bars[bi].col : bg;
                        if (out.at(r, cc) != nv) { out.set(r, cc, nv); chg = true; }
                    }
                }
            }
            return out;
        };
        bool ok = true, any_c = false;
        for (int i = 0; i < task.n_tr; ++i) {
            bool chg = false;
            Grid p = apply_crossbar(task.tr_in[i], chg);
            if (!(p == task.tr_out[i])) { ok = false; break; }
            if (chg) any_c = true;
        }
        if (ok && any_c) {
            preds_out.clear();
            for (const auto& te : task.te_in) { bool chg = false; preds_out.push_back(apply_crossbar(te, chg)); }
            name_out = "cpp_arcgraph_crossbar_span_sort";
            return true;
        }
    }

    // AB3: Stencil pocket fill (`3a25b0d8`)
    {
        auto apply_stencil = [&](const Grid& g) -> Grid {
            const int H = g.h, W = g.w;
            if (H < 6 || W < 6) return g;
            std::array<int, 10> cnt{};
            for (int k = 0; k < H * W; ++k) cnt[g.c[k]]++;
            std::vector<std::pair<int, uint8_t>> cols;
            for (int c = 0; c < 10; ++c) if (cnt[c] > 0) cols.push_back({cnt[c], static_cast<uint8_t>(c)});
            if (cols.size() < 3) return g;
            std::sort(cols.rbegin(), cols.rend());
            uint8_t bg = cols[0].second, frame_c = cols[1].second;
            std::vector<uint8_t> vis(static_cast<size_t>(H * W), 0);
            struct SComp { int n_other, h, w; Grid sub; };
            std::vector<SComp> comps;
            for (int r = 0; r < H; ++r) {
                for (int c = 0; c < W; ++c) {
                    if (g.at(r, c) != bg && !vis[r * W + c]) {
                        std::vector<int> q{r * W + c};
                        vis[r * W + c] = 1;
                        int r0 = r, r1 = r, c0 = c, c1 = c, n_other = 0;
                        for (size_t qi = 0; qi < q.size(); ++qi) {
                            int idx = q[qi], rr = idx / W, cc = idx % W;
                            if (rr < r0) r0 = rr; if (rr > r1) r1 = rr;
                            if (cc < c0) c0 = cc; if (cc > c1) c1 = cc;
                            if (g.c[idx] != frame_c) n_other++;
                            for (int dr = -1; dr <= 1; ++dr) for (int dc = -1; dc <= 1; ++dc) {
                                if (!dr && !dc) continue;
                                int nr = rr + dr, nc = cc + dc;
                                if (nr >= 0 && nr < H && nc >= 0 && nc < W && !vis[nr * W + nc] && g.at(nr, nc) != bg) {
                                    vis[nr * W + nc] = 1;
                                    q.push_back(nr * W + nc);
                                }
                            }
                        }
                        int sh = r1 - r0 + 1, sw = c1 - c0 + 1;
                        Grid sub{sh, sw}; sub.c.fill(bg);
                        for (int idx : q) sub.set(idx / W - r0, idx % W - c0, g.c[idx]);
                        comps.push_back({n_other, sh, sw, std::move(sub)});
                    }
                }
            }
            if (comps.size() != 2) return g;
            if (comps[1].n_other < comps[0].n_other) std::swap(comps[0], comps[1]);
            int h1 = comps[0].h, w1 = comps[0].w, h2 = comps[1].h, w2 = comps[1].w;
            Grid stencil{h1, w1};
            for (int k = 0; k < h1 * w1; ++k) stencil.c[k] = (comps[0].sub.c[k] == frame_c) ? frame_c : bg;
            const Grid& donor = comps[1].sub;
            std::vector<uint8_t> visp(static_cast<size_t>(h1 * w1), 0);
            std::vector<int> pocket_id(static_cast<size_t>(h1 * w1), -1);
            std::vector<std::vector<std::pair<int, int>>> pockets;
            for (int r = 0; r < h1; ++r) {
                for (int c = 0; c < w1; ++c) {
                    if (stencil.at(r, c) == bg && !visp[r * w1 + c]) {
                        std::vector<int> q{r * w1 + c};
                        visp[r * w1 + c] = 1;
                        bool edge = false;
                        for (size_t qi = 0; qi < q.size(); ++qi) {
                            int idx = q[qi], rr = idx / w1, cc = idx % w1;
                            if (rr == 0 || rr == h1 - 1 || cc == 0 || cc == w1 - 1) edge = true;
                            const int drs[4] = {-1, 1, 0, 0}, dcs[4] = {0, 0, -1, 1};
                            for (int d = 0; d < 4; ++d) {
                                int nr = rr + drs[d], nc = cc + dcs[d];
                                if (nr >= 0 && nr < h1 && nc >= 0 && nc < w1 && !visp[nr * w1 + nc] && stencil.at(nr, nc) == bg) {
                                    visp[nr * w1 + nc] = 1;
                                    q.push_back(nr * w1 + nc);
                                }
                            }
                        }
                        if (!edge) {
                            int pid = static_cast<int>(pockets.size());
                            std::vector<std::pair<int, int>> cells;
                            for (int idx : q) { pocket_id[idx] = pid; cells.push_back({idx / w1, idx % w1}); }
                            pockets.push_back(std::move(cells));
                        }
                    }
                }
            }
            if (pockets.empty()) return g;
            struct DP { int r, c; uint8_t v; };
            std::vector<DP> d_paint;
            std::vector<std::pair<int, int>> d_frame;
            for (int r = 0; r < h2; ++r) for (int c = 0; c < w2; ++c) {
                uint8_t v = donor.at(r, c);
                if (v == frame_c) d_frame.push_back({r, c});
                else if (v != bg) d_paint.push_back({r, c, v});
            }
            if (d_paint.empty()) return g;
            int best_s0 = -1, best_s1 = -1, best_s2 = -1;
            std::vector<int> best_pcol(pockets.size(), -1);
            std::vector<DP> best_unassigned;
            for (int dr = -h2 + 1; dr < h1; ++dr) {
                for (int dc = -w2 + 1; dc < w1; ++dc) {
                    int in_p = 0, out_bg = 0;
                    std::vector<int> pcol(pockets.size(), -1);
                    bool conflict = false;
                    std::vector<DP> unass;
                    for (const auto& dp : d_paint) {
                        int nr = dp.r + dr, nc = dp.c + dc;
                        int pid = (nr >= 0 && nr < h1 && nc >= 0 && nc < w1) ? pocket_id[nr * w1 + nc] : -1;
                        if (pid >= 0) {
                            in_p++;
                            if (pcol[pid] < 0) pcol[pid] = dp.v;
                            else if (pcol[pid] != dp.v) { conflict = true; break; }
                        } else if (nr >= 0 && nr < h1 && nc >= 0 && nc < w1 && stencil.at(nr, nc) == frame_c) {
                            unass.push_back({nr, nc, dp.v});
                        } else {
                            out_bg++;
                        }
                    }
                    if (conflict || in_p == 0 || out_bg > 0) continue;
                    int fh = 0;
                    for (const auto& fc : d_frame) {
                        int nr = fc.first + dr, nc = fc.second + dc;
                        if (nr >= 0 && nr < h1 && nc >= 0 && nc < w1 && stencil.at(nr, nc) == frame_c) fh++;
                    }
                    int np = 0; for (int x : pcol) if (x >= 0) np++;
                    if (np > best_s0 || (np == best_s0 && (fh > best_s1 || (fh == best_s1 && in_p > best_s2)))) {
                        best_s0 = np; best_s1 = fh; best_s2 = in_p;
                        best_pcol = std::move(pcol);
                        best_unassigned = std::move(unass);
                    }
                }
            }
            if (best_s0 < 0) return g;
            if (best_s0 < static_cast<int>(pockets.size()) && !best_unassigned.empty()) {
                for (int v = 0; v < 10; ++v) {
                    std::vector<std::pair<int, int>> pts;
                    for (const auto& u : best_unassigned) if (u.v == v) pts.push_back({u.r, u.c});
                    if (pts.empty()) continue;
                    int bh = 0, bpid = -1;
                    for (size_t pid = 0; pid < pockets.size(); ++pid) {
                        if (best_pcol[pid] >= 0) continue;
                        for (int ddr = -2; ddr <= 2; ++ddr) for (int ddc = -2; ddc <= 2; ++ddc) {
                            int hits = 0;
                            for (const auto& pt : pts) {
                                int nr = pt.first + ddr, nc = pt.second + ddc;
                                if (nr >= 0 && nr < h1 && nc >= 0 && nc < w1 && pocket_id[nr * w1 + nc] == static_cast<int>(pid)) hits++;
                            }
                            if (hits > bh) { bh = hits; bpid = static_cast<int>(pid); }
                        }
                    }
                    if (bpid >= 0) best_pcol[bpid] = v;
                }
            }
            Grid out = stencil;
            for (size_t pid = 0; pid < pockets.size(); ++pid) {
                if (best_pcol[pid] >= 0) {
                    for (const auto& rc : pockets[pid]) out.set(rc.first, rc.second, static_cast<uint8_t>(best_pcol[pid]));
                }
            }
            return out;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            if (!(apply_stencil(task.tr_in[i]) == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            for (const auto& te : task.te_in) preds_out.push_back(apply_stencil(te));
            name_out = "cpp_arcgraph_stencil_pocket_fill";
            return true;
        }
    }

    // AB4: Legend box + external object count (`58490d8a`)
    {
        auto apply_legend_cnt = [&](const Grid& g) -> Grid {
            const int H = g.h, W = g.w;
            if (H < 5 || W < 5) return g;
            uint8_t bg = modal_color(g);
            for (int bc = 0; bc < 10; ++bc) {
                if (bc == bg) continue;
                std::vector<uint8_t> vis(static_cast<size_t>(H * W), 0);
                for (int sr = 0; sr < H; ++sr) {
                    for (int sc = 0; sc < W; ++sc) {
                        if (g.at(sr, sc) != bc || vis[sr * W + sc]) continue;
                        std::vector<int> q{sr * W + sc};
                        vis[sr * W + sc] = 1;
                        int r0 = sr, r1 = sr, c0 = sc, c1 = sc;
                        for (size_t qi = 0; qi < q.size(); ++qi) {
                            int idx = q[qi], rr = idx / W, cc = idx % W;
                            if (rr < r0) r0 = rr; if (rr > r1) r1 = rr;
                            if (cc < c0) c0 = cc; if (cc > c1) c1 = cc;
                            const int drs[4] = {-1, 1, 0, 0}, dcs[4] = {0, 0, -1, 1};
                            for (int d = 0; d < 4; ++d) {
                                int nr = rr + drs[d], nc = cc + dcs[d];
                                if (nr >= 0 && nr < H && nc >= 0 && nc < W && !vis[nr * W + nc] && g.at(nr, nc) == bc) {
                                    vis[nr * W + nc] = 1;
                                    q.push_back(nr * W + nc);
                                }
                            }
                        }
                        int bh = r1 - r0 + 1, bw = c1 - c0 + 1;
                        if (bh < 3 || bw < 3 || static_cast<int>(q.size()) * 4 < 3 * bh * bw) continue;
                        struct Seed { int r, c; uint8_t col; };
                        std::vector<Seed> seeds;
                        bool bad_seed = false;
                        std::vector<uint8_t> seen_r(static_cast<size_t>(H), 0);
                        for (int r = r0; r <= r1; ++r) for (int c = c0; c <= c1; ++c) {
                            uint8_t v = g.at(r, c);
                            if (v != bc) {
                                if (v == bg || seen_r[r]) bad_seed = true;
                                seen_r[r] = 1;
                                seeds.push_back({r, c, v});
                            }
                        }
                        if (bad_seed || seeds.size() < 2) continue;
                        std::vector<uint8_t> vis8(static_cast<size_t>(H * W), 0);
                        std::array<int, 10> comp_cnt{};
                        for (int r = 0; r < H; ++r) {
                            for (int c = 0; c < W; ++c) {
                                if (r >= r0 && r <= r1 && c >= c0 && c <= c1) continue;
                                uint8_t col = g.at(r, c);
                                if (col == bg || col == bc || vis8[r * W + c]) continue;
                                std::vector<int> qq{r * W + c};
                                vis8[r * W + c] = 1;
                                for (size_t qi = 0; qi < qq.size(); ++qi) {
                                    int idx = qq[qi], rr = idx / W, cc = idx % W;
                                    for (int dr = -1; dr <= 1; ++dr) for (int dc = -1; dc <= 1; ++dc) {
                                        if (!dr && !dc) continue;
                                        int nr = rr + dr, nc = cc + dc;
                                        if (nr >= 0 && nr < H && nc >= 0 && nc < W && !(nr >= r0 && nr <= r1 && nc >= c0 && nc <= c1) && !vis8[nr * W + nc] && g.at(nr, nc) == col) {
                                            vis8[nr * W + nc] = 1;
                                            qq.push_back(nr * W + nc);
                                        }
                                    }
                                }
                                comp_cnt[col]++;
                            }
                        }
                        Grid out{bh, bw};
                        out.c.fill(static_cast<uint8_t>(bc));
                        for (const auto& s : seeds) {
                            int n = comp_cnt[s.col];
                            for (int k = 0; k < n; ++k) {
                                int nc = (s.c - c0) + 2 * k;
                                if (nc >= 0 && nc < bw) out.set(s.r - r0, nc, s.col);
                            }
                        }
                        return out;
                    }
                }
            }
            return g;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            if (!(apply_legend_cnt(task.tr_in[i]) == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            for (const auto& te : task.te_in) preds_out.push_back(apply_legend_cnt(te));
            name_out = "cpp_arcgraph_legend_box_object_count";
            return true;
        }
    }

    // AB5: Marker-pair dock merge (`20270e3b`)
    {
        auto apply_dock = [&](const Grid& g) -> Grid {
            const int H = g.h, W = g.w;
            if (H < 3 || W < 3) return g;
            std::array<int, 10> cnt{};
            for (int k = 0; k < H * W; ++k) cnt[g.c[k]]++;
            std::vector<std::pair<int, uint8_t>> cols;
            for (int c = 0; c < 10; ++c) if (cnt[c] > 0) cols.push_back({cnt[c], static_cast<uint8_t>(c)});
            if (cols.size() != 3) return g;
            std::sort(cols.rbegin(), cols.rend());
            auto get_cs = [&](uint8_t tgt, bool diag) {
                std::vector<uint8_t> vis(static_cast<size_t>(H * W), 0);
                std::vector<std::vector<std::pair<int, int>>> res;
                for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) {
                    if (g.at(r, c) == tgt && !vis[r * W + c]) {
                        std::vector<std::pair<int, int>> pts{{r, c}};
                        vis[r * W + c] = 1;
                        for (size_t qi = 0; qi < pts.size(); ++qi) {
                            int rr = pts[qi].first, cc = pts[qi].second;
                            for (int dr = -1; dr <= 1; ++dr) for (int dc = -1; dc <= 1; ++dc) {
                                if (!dr && !dc) continue;
                                if (!diag && dr != 0 && dc != 0) continue;
                                int nr = rr + dr, nc = cc + dc;
                                if (nr >= 0 && nr < H && nc >= 0 && nc < W && !vis[nr * W + nc] && g.at(nr, nc) == tgt) {
                                    vis[nr * W + nc] = 1;
                                    pts.push_back({nr, nc});
                                }
                            }
                        }
                        res.push_back(std::move(pts));
                    }
                }
                return res;
            };
            auto min_dist = [](const std::vector<std::pair<int, int>>& a, const std::vector<std::pair<int, int>>& b) {
                int best = 1e9;
                for (const auto& x : a) for (const auto& y : b) best = std::min(best, std::abs(x.first - y.first) + std::abs(x.second - y.second));
                return best;
            };
            for (int mi = 2; mi >= 0; --mi) {
                uint8_t marker = cols[mi].second;
                auto mk_cs = get_cs(marker, false);
                if (mk_cs.size() != 2 || mk_cs[0].size() > 6 || mk_cs[1].size() > 6) continue;
                std::vector<uint8_t> rem;
                for (int j = 0; j < 3; ++j) if (j != mi) rem.push_back(cols[j].second);
                for (int sw = 0; sw < 2; ++sw) {
                    uint8_t bg = rem[sw], fg = rem[1 - sw];
                    auto fg_cs = get_cs(fg, false);
                    if (fg_cs.size() != 2) fg_cs = get_cs(fg, true);
                    if (fg_cs.size() != 2) continue;
                    int d00 = min_dist(fg_cs[0], mk_cs[0]) + min_dist(fg_cs[1], mk_cs[1]);
                    int d01 = min_dist(fg_cs[0], mk_cs[1]) + min_dist(fg_cs[1], mk_cs[0]);
                    const auto& a_fg = fg_cs[0];
                    const auto& a_mk = (d00 <= d01) ? mk_cs[0] : mk_cs[1];
                    const auto& b_fg = fg_cs[1];
                    const auto& b_mk = (d00 <= d01) ? mk_cs[1] : mk_cs[0];
                    if (min_dist(a_fg, a_mk) != 1 || min_dist(b_fg, b_mk) != 1) continue;
                    int ar0 = 1e9, ac0 = 1e9, br0 = 1e9, bc0 = 1e9;
                    for (const auto& p : a_mk) { ar0 = std::min(ar0, p.first); ac0 = std::min(ac0, p.second); }
                    for (const auto& p : b_mk) { br0 = std::min(br0, p.first); bc0 = std::min(bc0, p.second); }
                    std::array<int, 4> dcnt{};
                    const int drs[4] = {-1, 1, 0, 0}, dcs[4] = {0, 0, -1, 1};
                    for (const auto& p : a_mk) for (int d = 0; d < 4; ++d) {
                        int nr = p.first + drs[d], nc = p.second + dcs[d];
                        for (const auto& fp : a_fg) if (fp.first == nr && fp.second == nc) dcnt[d]++;
                    }
                    int bd = -1, bdc = 0;
                    for (int d = 0; d < 4; ++d) if (dcnt[d] > bdc) { bdc = dcnt[d]; bd = d; }
                    if (bd < 0) continue;
                    int dr = (ar0 + drs[bd]) - br0, dc = (ac0 + dcs[bd]) - bc0;
                    std::vector<std::pair<int, int>> all_fg = a_fg;
                    for (const auto& p : b_fg) all_fg.push_back({p.first + dr, p.second + dc});
                    int r0 = 1e9, r1 = -1e9, c0 = 1e9, c1 = -1e9;
                    for (const auto& p : all_fg) {
                        r0 = std::min(r0, p.first); r1 = std::max(r1, p.first);
                        c0 = std::min(c0, p.second); c1 = std::max(c1, p.second);
                    }
                    Grid out{r1 - r0 + 1, c1 - c0 + 1};
                    out.c.fill(bg);
                    for (const auto& p : all_fg) out.set(p.first - r0, p.second - c0, fg);
                    return out;
                }
            }
            return g;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            if (!(apply_dock(task.tr_in[i]) == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            for (const auto& te : task.te_in) preds_out.push_back(apply_dock(te));
            name_out = "cpp_arcgraph_marker_dock_merge";
            return true;
        }
    }
    return false;
}

// =========================================================================
// Family AC: General Subgrid Divider Truth-Table, Kronecker Self-Tile,
//            Component Feature Recolor & Multi-Train Local Stencil CA
// =========================================================================
static bool try_bidirectional_object_relational_and_subgoal_rules(const Task& task, std::vector<Grid>& preds_out, std::string& name_out, int depth = 0) {
    // AC1: 2-way horizontal/vertical full-divider subgrid truth-table induction (exact pixelwise merge)
    {
        for (int axis = 0; axis < 2; ++axis) { // 0=horizontal divider, 1=vertical divider
            bool shape_ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                int ih = task.tr_in[i].h, iw = task.tr_in[i].w;
                int oh = task.tr_out[i].h, ow = task.tr_out[i].w;
                if (axis == 0) { if (ih != 2 * oh + 1 || iw != ow) { shape_ok = false; break; } }
                else { if (iw != 2 * ow + 1 || ih != oh) { shape_ok = false; break; } }
            }
            if (!shape_ok) continue;
            // Verify uniform divider line in every train & test input, and induce exact (vA, vB) -> out truth table
            bool div_ok = true;
            std::array<int, 100> tt{}; tt.fill(-1);
            for (int i = 0; i < task.n_tr && div_ok; ++i) {
                const Grid& gi = task.tr_in[i];
                const Grid& go = task.tr_out[i];
                int oh = go.h, ow = go.w;
                if (axis == 0) {
                    uint8_t dc = gi.at(oh, 0);
                    for (int c = 1; c < ow; ++c) if (gi.at(oh, c) != dc) { div_ok = false; break; }
                    for (int r = 0; r < oh && div_ok; ++r) for (int c = 0; c < ow; ++c) {
                        int key = gi.at(r, c) * 10 + gi.at(r + oh + 1, c);
                        int ov = go.at(r, c);
                        if (tt[key] < 0) tt[key] = ov;
                        else if (tt[key] != ov) { div_ok = false; break; }
                    }
                } else {
                    uint8_t dc = gi.at(0, ow);
                    for (int r = 1; r < oh; ++r) if (gi.at(r, ow) != dc) { div_ok = false; break; }
                    for (int r = 0; r < oh && div_ok; ++r) for (int c = 0; c < ow; ++c) {
                        int key = gi.at(r, c) * 10 + gi.at(r, c + ow + 1);
                        int ov = go.at(r, c);
                        if (tt[key] < 0) tt[key] = ov;
                        else if (tt[key] != ov) { div_ok = false; break; }
                    }
                }
            }
            if (div_ok) {
                // Also verify every test input cell maps to a seen key (no guessing!)
                bool test_ok = true;
                std::vector<Grid> tmp_preds;
                for (const auto& te : task.te_in) {
                    int oh = (axis == 0) ? (te.h - 1) / 2 : te.h;
                    int ow = (axis == 1) ? (te.w - 1) / 2 : te.w;
                    if ((axis == 0 && te.h != 2 * oh + 1) || (axis == 1 && te.w != 2 * ow + 1)) { test_ok = false; break; }
                    Grid pred{oh, ow};
                    for (int r = 0; r < oh && test_ok; ++r) for (int c = 0; c < ow; ++c) {
                        int key = (axis == 0) ? (te.at(r, c) * 10 + te.at(r + oh + 1, c)) : (te.at(r, c) * 10 + te.at(r, c + ow + 1));
                        if (tt[key] < 0) { test_ok = false; break; }
                        pred.set(r, c, static_cast<uint8_t>(tt[key]));
                    }
                    tmp_preds.push_back(std::move(pred));
                }
                if (test_ok) {
                    preds_out = std::move(tmp_preds);
                    name_out = (axis == 0) ? "cpp_subgrid_hdiv_truth_table" : "cpp_subgrid_vdiv_truth_table";
                    return true;
                }
            }
        }
    }

    // AC2: Kronecker self-tile (`H_out = H*H, W_out = W*W`)
    {
        bool shape_ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            if (task.tr_in[i].h > 8 || task.tr_in[i].w > 8 ||
                task.tr_out[i].h != task.tr_in[i].h * task.tr_in[i].h ||
                task.tr_out[i].w != task.tr_in[i].w * task.tr_in[i].w) { shape_ok = false; break; }
        }
        if (shape_ok) {
            for (int inv = 0; inv < 2; ++inv) {
                auto apply_kron = [&](const Grid& g) -> Grid {
                    uint8_t bg = modal_color(g);
                    int H = g.h, W = g.w;
                    Grid out{H * H, W * W};
                    out.c.fill(bg);
                    for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) {
                        bool fill = inv ? (g.at(r, c) == bg) : (g.at(r, c) != bg);
                        if (fill) {
                            for (int dr = 0; dr < H; ++dr) for (int dc = 0; dc < W; ++dc)
                                out.set(r * H + dr, c * W + dc, g.at(dr, dc));
                        }
                    }
                    return out;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) if (!(apply_kron(task.tr_in[i]) == task.tr_out[i])) { ok = false; break; }
                if (ok) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) preds_out.push_back(apply_kron(te));
                    name_out = inv ? "cpp_kronecker_self_tile_inv" : "cpp_kronecker_self_tile";
                    return true;
                }
            }
        }
    }

    // AC3: Multi-train local neighbor-stencil CA (`task.n_tr >= 2`, same shape, exact consistency across ALL cells)
    if (all_same_dims(task) && task.n_tr >= 2) {
        // Key: (self_is_bg ? 0 : 1, orth_nonbg_cnt 0..4, diag_nonbg_cnt 0..4, self_col) -> out_col
        // Require every seen key in test to be seen in train, and at least 1 cell modified
        std::array<int, 2 * 5 * 5 * 10> lut{};
        lut.fill(-1);
        bool ok = true, any_chg = false;
        for (int i = 0; i < task.n_tr && ok; ++i) {
            const Grid& gi = task.tr_in[i];
            const Grid& go = task.tr_out[i];
            uint8_t bg = modal_color(gi);
            int H = gi.h, W = gi.w;
            for (int r = 0; r < H && ok; ++r) for (int c = 0; c < W; ++c) {
                uint8_t sc = gi.at(r, c);
                int is_fg = (sc != bg) ? 1 : 0;
                int oc = 0, dc = 0;
                for (int dr = -1; dr <= 1; ++dr) for (int dcc = -1; dcc <= 1; ++dcc) {
                    if (!dr && !dcc) continue;
                    int nr = r + dr, nc = c + dcc;
                    if (nr >= 0 && nr < H && nc >= 0 && nc < W && gi.at(nr, nc) != bg) {
                        if (dr == 0 || dcc == 0) oc++; else dc++;
                    }
                }
                int key = (((is_fg * 5 + oc) * 5 + dc) * 10) + sc;
                uint8_t ov = go.at(r, c);
                if (ov != sc) any_chg = true;
                if (lut[key] < 0) lut[key] = ov;
                else if (lut[key] != ov) { ok = false; break; }
            }
        }
        if (ok && any_chg) {
            std::vector<Grid> tmp;
            bool test_ok = true;
            for (const auto& te : task.te_in) {
                uint8_t bg = modal_color(te);
                int H = te.h, W = te.w;
                Grid pred{H, W};
                for (int r = 0; r < H && test_ok; ++r) for (int c = 0; c < W; ++c) {
                    uint8_t sc = te.at(r, c);
                    int is_fg = (sc != bg) ? 1 : 0;
                    int oc = 0, dc = 0;
                    for (int dr = -1; dr <= 1; ++dr) for (int dcc = -1; dcc <= 1; ++dcc) {
                        if (!dr && !dcc) continue;
                        int nr = r + dr, nc = c + dcc;
                        if (nr >= 0 && nr < H && nc >= 0 && nc < W && te.at(nr, nc) != bg) {
                            if (dr == 0 || dcc == 0) oc++; else dc++;
                        }
                    }
                    int key = (((is_fg * 5 + oc) * 5 + dc) * 10) + sc;
                    if (lut[key] < 0) { test_ok = false; break; }
                    pred.set(r, c, static_cast<uint8_t>(lut[key]));
                }
                tmp.push_back(std::move(pred));
            }
            if (test_ok) {
                preds_out = std::move(tmp);
                name_out = "cpp_local_neighbor_stencil_ca";
                return true;
            }
        }
    }

    // AC4: Directional 4-bit orthogonal neighbor mask CA (`task.n_tr >= 2`, same shape, exact consistency)
    if (all_same_dims(task) && task.n_tr >= 2) {
        // Key: (is_fg, mask4 (0..15), self_col (0..9)) -> 320 entries
        std::array<int, 2 * 16 * 10> lut{};
        lut.fill(-1);
        bool ok = true, any_chg = false;
        for (int i = 0; i < task.n_tr && ok; ++i) {
            const Grid& gi = task.tr_in[i];
            const Grid& go = task.tr_out[i];
            uint8_t bg = modal_color(gi);
            int H = gi.h, W = gi.w;
            for (int r = 0; r < H && ok; ++r) for (int c = 0; c < W; ++c) {
                uint8_t sc = gi.at(r, c);
                int is_fg = (sc != bg) ? 1 : 0;
                int m4 = 0;
                if (r > 0 && gi.at(r - 1, c) != bg) m4 |= 1;
                if (r + 1 < H && gi.at(r + 1, c) != bg) m4 |= 2;
                if (c > 0 && gi.at(r, c - 1) != bg) m4 |= 4;
                if (c + 1 < W && gi.at(r, c + 1) != bg) m4 |= 8;
                int key = ((is_fg * 16 + m4) * 10) + sc;
                uint8_t ov = go.at(r, c);
                if (ov != sc) any_chg = true;
                if (lut[key] < 0) lut[key] = ov;
                else if (lut[key] != ov) { ok = false; break; }
            }
        }
        if (ok && any_chg) {
            std::vector<Grid> tmp;
            bool test_ok = true;
            for (const auto& te : task.te_in) {
                uint8_t bg = modal_color(te);
                int H = te.h, W = te.w;
                Grid pred{H, W};
                for (int r = 0; r < H && test_ok; ++r) for (int c = 0; c < W; ++c) {
                    uint8_t sc = te.at(r, c);
                    int is_fg = (sc != bg) ? 1 : 0;
                    int m4 = 0;
                    if (r > 0 && te.at(r - 1, c) != bg) m4 |= 1;
                    if (r + 1 < H && te.at(r + 1, c) != bg) m4 |= 2;
                    if (c > 0 && te.at(r, c - 1) != bg) m4 |= 4;
                    if (c + 1 < W && te.at(r, c + 1) != bg) m4 |= 8;
                    int key = ((is_fg * 16 + m4) * 10) + sc;
                    if (lut[key] < 0) { test_ok = false; break; }
                    pred.set(r, c, static_cast<uint8_t>(lut[key]));
                }
                tmp.push_back(std::move(pred));
            }
            if (test_ok) {
                preds_out = std::move(tmp);
                name_out = "cpp_orth_mask4_stencil_ca";
                return true;
            }
        }
    }

    // AC5: Exact Component Relational-Feature Recolor (`task.n_tr >= 2`, same shape, depth == 0 only)
    if (depth == 0 && all_same_dims(task) && task.n_tr >= 2 && !task.expired()) {
        // Feature modes ordered by structural specificity: 3=is_unique_shape, 2=touches_border, 4=bbox_is_square, 0=is_max_area, 1=is_min_area
        static constexpr int fmode_order[5] = {3, 2, 4, 0, 1};
        for (int fmode : fmode_order) {
            std::array<int, 20> feat_col{};
            feat_col.fill(-1);
            bool ok = true, any_chg = false;
            bool saw0 = false, saw1 = false;
            auto eval_grid = [&](const Grid& gi, const Grid* go, Grid* out_ptr) -> bool {
                int H = gi.h, W = gi.w;
                uint8_t bg = modal_color(gi);
                auto comps = extract_components(gi, bg, false, true);
                if (comps.size() < static_cast<size_t>(fmode < 2 ? 3 : 2)) return false;
                if (go) {
                    std::vector<uint8_t> is_comp(static_cast<size_t>(H * W), 0);
                    for (const auto& cp : comps) for (const auto& rc : cp.cells) is_comp[rc.first * W + rc.second] = 1;
                    for (int k = 0; k < H * W; ++k) if (!is_comp[k] && gi.c[k] != go->c[k]) return false;
                }
                int max_a = -1, min_a = 1e9;
                for (const auto& cp : comps) {
                    max_a = std::max(max_a, cp.area);
                    min_a = std::min(min_a, cp.area);
                }
                if (fmode < 2 && max_a == min_a) return false;
                if (fmode == 0 || fmode == 1) {
                    int ext_cnt = 0;
                    for (const auto& cp : comps) if (cp.area == (fmode == 0 ? max_a : min_a)) ext_cnt++;
                    if (ext_cnt != 1) return false;
                }
                if (out_ptr) *out_ptr = gi;
                for (size_t ci = 0; ci < comps.size(); ++ci) {
                    const auto& cp = comps[ci];
                    if (cp.color > 9 || cp.cells.empty()) return false;
                    int fbit = 0;
                    if (fmode == 0) fbit = (cp.area == max_a) ? 1 : 0;
                    else if (fmode == 1) fbit = (cp.area == min_a) ? 1 : 0;
                    else if (fmode == 2) fbit = cp.touches_border ? 1 : 0;
                    else if (fmode == 3) {
                        int cnt_s = 0;
                        for (size_t cj = 0; cj < comps.size(); ++cj) if (comps[cj].shape_hash == cp.shape_hash) cnt_s++;
                        fbit = (cnt_s == 1) ? 1 : 0;
                    } else {
                        fbit = ((cp.max_r - cp.min_r) == (cp.max_c - cp.min_c)) ? 1 : 0;
                    }
                    if (fbit == 0) saw0 = true; else saw1 = true;
                    int key = fbit * 10 + cp.color;
                    if (go) {
                        uint8_t ucol = go->at(cp.cells[0].first, cp.cells[0].second);
                        for (const auto& rc : cp.cells) if (go->at(rc.first, rc.second) != ucol) return false;
                        if (ucol != cp.color) any_chg = true;
                        if (feat_col[key] < 0) feat_col[key] = ucol;
                        else if (feat_col[key] != ucol) return false;
                    } else {
                        if (feat_col[key] < 0) return false;
                        for (const auto& rc : cp.cells) out_ptr->set(rc.first, rc.second, static_cast<uint8_t>(feat_col[key]));
                    }
                }
                return true;
            };
            for (int i = 0; i < task.n_tr && ok; ++i) {
                if (!eval_grid(task.tr_in[i], &task.tr_out[i], nullptr)) ok = false;
            }
            if (ok && any_chg && saw0 && saw1) {
                std::vector<Grid> tmp;
                bool test_ok = true;
                for (const auto& te : task.te_in) {
                    Grid pred;
                    if (!eval_grid(te, nullptr, &pred)) { test_ok = false; break; }
                    tmp.push_back(std::move(pred));
                }
                if (test_ok) {
                    preds_out = std::move(tmp);
                    name_out = "cpp_comp_rel_recolor_" + std::to_string(fmode);
                    return true;
                }
            }
        }
    }
    // AC6: Multi-Panel k-Separator Divider Boolean/Consensus Reduction (k >= 2 equal panels -> out)
    if (depth == 0 && task.n_tr >= 2 && !task.expired()) {
        for (int axis = 0; axis < 2; ++axis) { // 0=vertical sep cols (W_in = k*W_out + (k-1)), 1=horizontal sep rows
            bool axis_ok = true;
            std::vector<std::vector<Grid>> tr_panels(task.n_tr), te_panels(task.te_in.size());
            auto split_grid = [&](const Grid& g, int ph, int pw, std::vector<Grid>& panels) -> bool {
                int H = g.h, W = g.w;
                if (axis == 0) {
                    if (H != ph || pw <= 0) return false;
                    if ((W + 1) % (pw + 1) != 0) return false;
                    int k = (W + 1) / (pw + 1);
                    if (k < 2 || k > 8) return false;
                    uint8_t sep_c = g.at(0, pw);
                    for (int s = 1; s < k; ++s) {
                        int sc = s * (pw + 1) - 1;
                        for (int r = 0; r < H; ++r) if (g.at(r, sc) != sep_c) return false;
                    }
                    panels.clear();
                    for (int s = 0; s < k; ++s) {
                        Grid p{ph, pw};
                        int c0 = s * (pw + 1);
                        for (int r = 0; r < ph; ++r) for (int c = 0; c < pw; ++c) p.set(r, c, g.at(r, c0 + c));
                        panels.push_back(std::move(p));
                    }
                    return true;
                } else {
                    if (W != pw || ph <= 0) return false;
                    if ((H + 1) % (ph + 1) != 0) return false;
                    int k = (H + 1) / (ph + 1);
                    if (k < 2 || k > 8) return false;
                    uint8_t sep_c = g.at(ph, 0);
                    for (int s = 1; s < k; ++s) {
                        int sr = s * (ph + 1) - 1;
                        for (int c = 0; c < W; ++c) if (g.at(sr, c) != sep_c) return false;
                    }
                    panels.clear();
                    for (int s = 0; s < k; ++s) {
                        Grid p{ph, pw};
                        int r0 = s * (ph + 1);
                        for (int r = 0; r < ph; ++r) for (int c = 0; c < pw; ++c) p.set(r, c, g.at(r0 + r, c));
                        panels.push_back(std::move(p));
                    }
                    return true;
                }
            };
            for (int i = 0; i < task.n_tr; ++i) {
                if (!split_grid(task.tr_in[i], task.tr_out[i].h, task.tr_out[i].w, tr_panels[i])) {
                    axis_ok = false; break;
                }
            }
            if (!axis_ok) continue;
            // Infer test panel count from train or divider col/row stride
            int ph0 = task.tr_out[0].h, pw0 = task.tr_out[0].w;
            bool all_same_out_dim = true;
            for (int i = 1; i < task.n_tr; ++i) {
                if (task.tr_out[i].h != ph0 || task.tr_out[i].w != pw0) { all_same_out_dim = false; break; }
            }
            for (size_t j = 0; j < task.te_in.size(); ++j) {
                int th = (axis == 0) ? task.te_in[j].h : ph0;
                int tw = (axis == 1) ? task.te_in[j].w : pw0;
                if (!all_same_out_dim && axis == 0) {
                    // Find unique k divider spacing in te_in[j]
                    axis_ok = false;
                    for (int cand_w = 2; cand_w <= task.te_in[j].w / 2; ++cand_w) {
                        if (split_grid(task.te_in[j], th, cand_w, te_panels[j])) { axis_ok = true; break; }
                    }
                    if (!axis_ok) break;
                } else if (!all_same_out_dim && axis == 1) {
                    axis_ok = false;
                    for (int cand_h = 2; cand_h <= task.te_in[j].h / 2; ++cand_h) {
                        if (split_grid(task.te_in[j], cand_h, tw, te_panels[j])) { axis_ok = true; break; }
                    }
                    if (!axis_ok) break;
                } else if (!split_grid(task.te_in[j], th, tw, te_panels[j])) {
                    axis_ok = false; break;
                }
            }
            if (!axis_ok) continue;
            // Modes: 0=AND_fg(all nonzero -> first/mode), 1=OR_fg(first nonzero), 2=XOR_odd_fg, 3=cnt==1_fg, 4=majority_fg
            for (int mode = 0; mode < 5; ++mode) {
                auto reduce_panels = [&](const std::vector<Grid>& ps, uint8_t bg) -> Grid {
                    int H = ps[0].h, W = ps[0].w, K = static_cast<int>(ps.size());
                    Grid out{H, W}; out.c.fill(bg);
                    for (int idx = 0; idx < H * W; ++idx) {
                        int nzc = 0; uint8_t last_nz = bg, first_nz = bg;
                        std::array<int, 10> cc{};
                        for (int s = 0; s < K; ++s) {
                            uint8_t v = ps[s].c[idx];
                            if (v < 10) cc[v]++;
                            if (v != bg) {
                                if (nzc == 0) first_nz = v;
                                last_nz = v;
                                ++nzc;
                            }
                        }
                        if (mode == 0 && nzc == K) out.c[idx] = first_nz;
                        else if (mode == 1 && nzc > 0) out.c[idx] = first_nz;
                        else if (mode == 2 && (nzc % 2) == 1) out.c[idx] = last_nz;
                        else if (mode == 3 && nzc == 1) out.c[idx] = first_nz;
                        else if (mode == 4 && nzc * 2 > K) {
                            int best_v = bg, best_c = 0;
                            for (int c = 0; c < 10; ++c) if (c != bg && cc[c] > best_c) { best_c = cc[c]; best_v = c; }
                            out.c[idx] = static_cast<uint8_t>(best_v);
                        }
                    }
                    return out;
                };
                bool ok_m = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    uint8_t bg = modal_color(task.tr_in[i]);
                    Grid pred = reduce_panels(tr_panels[i], bg);
                    if (!(pred == task.tr_out[i])) { ok_m = false; break; }
                }
                if (ok_m) {
                    preds_out.clear();
                    for (size_t j = 0; j < task.te_in.size(); ++j) {
                        preds_out.push_back(reduce_panels(te_panels[j], modal_color(task.te_in[j])));
                    }
                    name_out = "cpp_kpanel_div_" + std::to_string(axis) + "_" + std::to_string(mode);
                    return true;
                }
            }
        }
    }
    return false;
}

// =========================================================================
// Family AD: Spatial-Color Factored Depth-3 Bidirectional Egglog-Style Beam
//   Collapses O(P^d * 10!) -> O(P^d * HWK) by decoupling spatial/topological
//   operators from exact linear-time `infer_color_mapping`, with canonical
//   state-tuple deduplication (proofmark / egglog schedule pruning).
// =========================================================================
static bool try_spatial_color_factored_beam(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 1 || task.expired()) return false;

    auto infer_color_map_and_apply = [&](const std::vector<Grid>& trans_tr, const std::vector<Grid>& trans_te, std::vector<Grid>& out_te) -> bool {
        std::array<int, 10> cmap{};
        cmap.fill(-1);
        for (int i = 0; i < task.n_tr; ++i) {
            const Grid& gi = trans_tr[i];
            const Grid& go = task.tr_out[i];
            if (gi.h != go.h || gi.w != go.w) return false;
            int n = gi.h * gi.w;
            for (int k = 0; k < n; ++k) {
                uint8_t ci = gi.c[k];
                uint8_t co = go.c[k];
                if (ci >= 10 || co >= 10) return false;
                if (cmap[ci] < 0) cmap[ci] = co;
                else if (cmap[ci] != co) return false;
            }
        }
        out_te.clear();
        out_te.reserve(trans_te.size());
        for (const auto& te : trans_te) {
            Grid pred{te.h, te.w};
            int n = te.h * te.w;
            for (int k = 0; k < n; ++k) {
                uint8_t ci = te.c[k];
                if (ci >= 10 || cmap[ci] < 0) return false;
                pred.c[k] = static_cast<uint8_t>(cmap[ci]);
            }
            out_te.push_back(std::move(pred));
        }
        return true;
    };

    auto apply_topo_op = [&](const Grid& g, int op) -> Grid {
        const int H = g.h, W = g.w;
        uint8_t bg = modal_color(g);
        if (op == 0) { // rot90
            Grid o{W, H};
            for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) o.set(c, H - 1 - r, g.at(r, c));
            return o;
        }
        if (op == 1) { // rot180
            Grid o{H, W};
            for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) o.set(H - 1 - r, W - 1 - c, g.at(r, c));
            return o;
        }
        if (op == 2) { // flip_h
            Grid o{H, W};
            for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) o.set(r, W - 1 - c, g.at(r, c));
            return o;
        }
        if (op == 3) { // flip_v
            Grid o{H, W};
            for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) o.set(H - 1 - r, c, g.at(r, c));
            return o;
        }
        if (op == 4) { // transpose
            Grid o{W, H};
            for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) o.set(c, r, g.at(r, c));
            return o;
        }
        if (op == 5) { // crop_fg
            int r0 = H, r1 = -1, c0 = W, c1 = -1;
            for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) {
                if (g.at(r, c) != bg) {
                    r0 = std::min(r0, r); r1 = std::max(r1, r);
                    c0 = std::min(c0, c); c1 = std::max(c1, c);
                }
            }
            if (r1 < r0 || c1 < c0) return g;
            Grid o{r1 - r0 + 1, c1 - c0 + 1};
            for (int r = r0; r <= r1; ++r) for (int c = c0; c <= c1; ++c) o.set(r - r0, c - c0, g.at(r, c));
            return o;
        }
        if (op == 6 || op == 7) { // keep_largest_comp (6) or keep_smallest_comp (7) — require STRICT unique extremum
            auto comps = extract_components(g, bg, false, true);
            if (comps.empty()) return g;
            size_t best_i = 0;
            int ties = 1;
            for (size_t i = 1; i < comps.size(); ++i) {
                if (op == 6) {
                    if (comps[i].area > comps[best_i].area) { best_i = i; ties = 1; }
                    else if (comps[i].area == comps[best_i].area) ++ties;
                } else {
                    if (comps[i].area < comps[best_i].area) { best_i = i; ties = 1; }
                    else if (comps[i].area == comps[best_i].area) ++ties;
                }
            }
            if (ties > 1) return g;
            Grid o{H, W}; o.c.fill(bg);
            for (const auto& rc : comps[best_i].cells) o.set(rc.first, rc.second, g.at(rc.first, rc.second));
            return o;
        }
        if (op == 8) { // fill_enclosed_holes (bg unreachable from border -> fg color 1 if binary, else modal fg)
            std::vector<uint8_t> vis(static_cast<size_t>(H * W), 0);
            std::vector<int> q;
            for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) {
                if ((r == 0 || r == H - 1 || c == 0 || c == W - 1) && g.at(r, c) == bg && !vis[r * W + c]) {
                    vis[r * W + c] = 1; q.push_back(r * W + c);
                }
            }
            for (size_t qi = 0; qi < q.size(); ++qi) {
                int idx = q[qi], rr = idx / W, cc = idx % W;
                const int drs[4] = {-1, 1, 0, 0}, dcs[4] = {0, 0, -1, 1};
                for (int d = 0; d < 4; ++d) {
                    int nr = rr + drs[d], nc = cc + dcs[d];
                    if (nr >= 0 && nr < H && nc >= 0 && nc < W && !vis[nr * W + nc] && g.at(nr, nc) == bg) {
                        vis[nr * W + nc] = 1; q.push_back(nr * W + nc);
                    }
                }
            }
            uint8_t fill_c = 1;
            for (int k = 0; k < H * W; ++k) if (g.c[k] != bg) { fill_c = g.c[k]; break; }
            Grid o = g;
            for (int k = 0; k < H * W; ++k) if (g.c[k] == bg && !vis[k]) o.c[k] = fill_c;
            return o;
        }
        if (op == 9) { // hollow_interiors (fg cells with all 4 orth neighbors != bg become bg)
            Grid o = g;
            for (int r = 1; r < H - 1; ++r) for (int c = 1; c < W - 1; ++c) {
                if (g.at(r, c) != bg && g.at(r - 1, c) != bg && g.at(r + 1, c) != bg && g.at(r, c - 1) != bg && g.at(r, c + 1) != bg)
                    o.set(r, c, bg);
            }
            return o;
        }
        if (op == 10) { // outline_fg (bg cells orthogonally adjacent to fg become fg)
            uint8_t fc = 1;
            for (int k = 0; k < H * W; ++k) if (g.c[k] != bg) { fc = g.c[k]; break; }
            Grid o = g;
            for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) {
                if (g.at(r, c) != bg) continue;
                bool adj = (r > 0 && g.at(r - 1, c) != bg) || (r + 1 < H && g.at(r + 1, c) != bg) ||
                           (c > 0 && g.at(r, c - 1) != bg) || (c + 1 < W && g.at(r, c + 1) != bg);
                if (adj) o.set(r, c, fc);
            }
            return o;
        }
        if (op == 11 || op == 12) { // gravity_down (11) / gravity_left (12)
            Grid o{H, W}; o.c.fill(bg);
            if (op == 11) {
                for (int c = 0; c < W; ++c) {
                    int wr = H - 1;
                    for (int r = H - 1; r >= 0; --r) if (g.at(r, c) != bg) o.set(wr--, c, g.at(r, c));
                }
            } else {
                for (int r = 0; r < H; ++r) {
                    int wc = 0;
                    for (int c = 0; c < W; ++c) if (g.at(r, c) != bg) o.set(r, wc++, g.at(r, c));
                }
            }
            return o;
        }
        if (op == 13 && H * 2 <= MAX_DIM && W * 2 <= MAX_DIM) { // scale_2x
            Grid o{H * 2, W * 2};
            for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) {
                uint8_t v = g.at(r, c);
                o.set(2 * r, 2 * c, v); o.set(2 * r + 1, 2 * c, v);
                o.set(2 * r, 2 * c + 1, v); o.set(2 * r + 1, 2 * c + 1, v);
            }
            return o;
        }
        if (op == 14) { // keep_unique_shape_comp
            auto comps = extract_components(g, bg, false, true);
            if (comps.size() < 2) return g;
            std::unordered_map<uint64_t, int> cnt;
            for (const auto& cp : comps) cnt[cp.shape_hash]++;
            int unique_idx = -1, ucnt = 0;
            for (size_t i = 0; i < comps.size(); ++i) {
                if (cnt[comps[i].shape_hash] == 1) { unique_idx = static_cast<int>(i); ++ucnt; }
            }
            if (ucnt != 1) return g;
            Grid o{H, W}; o.c.fill(bg);
            for (const auto& rc : comps[unique_idx].cells) o.set(rc.first, rc.second, g.at(rc.first, rc.second));
            return o;
        }
        if (op == 15) { // keep_unique_color_comp
            auto comps = extract_components(g, bg, false, true);
            if (comps.size() < 2) return g;
            std::array<int, 10> ccnt{};
            for (const auto& cp : comps) {
                uint8_t col = g.at(cp.cells[0].first, cp.cells[0].second);
                if (col < 10) ccnt[col]++;
            }
            int unique_idx = -1, ucnt = 0;
            for (size_t i = 0; i < comps.size(); ++i) {
                uint8_t col = g.at(comps[i].cells[0].first, comps[i].cells[0].second);
                if (col < 10 && ccnt[col] == 1) { unique_idx = static_cast<int>(i); ++ucnt; }
            }
            if (ucnt != 1) return g;
            Grid o{H, W}; o.c.fill(bg);
            for (const auto& rc : comps[unique_idx].cells) o.set(rc.first, rc.second, g.at(rc.first, rc.second));
            return o;
        }
        return g;
    };

    constexpr int TOPO_OPS = 16;
    auto hash_grids = [](const std::vector<Grid>& gs) -> uint64_t {
        uint64_t h = 14695981039346656037ULL;
        for (const auto& g : gs) { h ^= g.hash(); h *= 1099511628211ULL; }
        return h;
    };
    struct SNode { std::vector<Grid> gs; std::vector<int> ops; };
    std::unordered_set<uint64_t> seen;
    seen.insert(hash_grids(task.tr_in));
    std::vector<SNode> frontier{SNode{task.tr_in, {}}};

    // Depth 0 (pure color map) + Depth 1..3 factored spatial-color search (O(P^d * HW))
    const int max_depth = (task.n_tr >= 2) ? 3 : 1;
    for (int depth = 0; depth <= max_depth; ++depth) {
        if (depth == 0) {
            std::vector<Grid> te_preds;
            if (infer_color_map_and_apply(task.tr_in, task.te_in, te_preds)) {
                preds_out = std::move(te_preds);
                name_out = "cpp_factored_cmap_d0";
                return true;
            }
            continue;
        }
        std::vector<SNode> next_frontier;
        size_t cap = (depth == 1) ? 24 : (depth == 2 ? 36 : 0);
        for (const auto& cur : frontier) {
            if (task.expired()) return false;
            for (int op = 0; op < TOPO_OPS; ++op) {
                if (task.expired()) return false;
                std::vector<Grid> nxt_tr;
                nxt_tr.reserve(task.n_tr);
                for (int i = 0; i < task.n_tr; ++i) nxt_tr.push_back(apply_topo_op(cur.gs[i], op));
                uint64_t h = hash_grids(nxt_tr);
                if (!seen.insert(h).second) continue;
                std::vector<int> nxt_ops = cur.ops;
                nxt_ops.push_back(op);
                // Check exact color-factored match against tr_out
                bool dims_ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    if (nxt_tr[i].h != task.tr_out[i].h || nxt_tr[i].w != task.tr_out[i].w) { dims_ok = false; break; }
                }
                if (dims_ok) {
                    std::vector<Grid> nxt_te;
                    nxt_te.reserve(task.te_in.size());
                    for (const auto& te : task.te_in) {
                        Grid g = te;
                        for (int sop : nxt_ops) g = apply_topo_op(g, sop);
                        nxt_te.push_back(std::move(g));
                    }
                    std::vector<Grid> te_preds;
                    if (infer_color_map_and_apply(nxt_tr, nxt_te, te_preds)) {
                        preds_out = std::move(te_preds);
                        name_out = "cpp_factored_d" + std::to_string(depth);
                        for (int sop : nxt_ops) name_out += "_" + std::to_string(sop);
                        return true;
                    }
                }
                if (next_frontier.size() < cap) next_frontier.push_back(SNode{std::move(nxt_tr), std::move(nxt_ops)});
            }
        }
        frontier = std::move(next_frontier);
    }
    return false;
}

// =========================================================================
// Family AE: Relational Object-Correspondence, Ray/Segment Connect & 2D Lattice Completion
// =========================================================================
static bool try_relational_object_physics_rules(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || !all_same_dims(task) || task.expired()) return false;

    // AE1: Aligned Same-Color Cell Pair Segment Connect (mode 0 = ortho only, 1 = ortho+diag; color_mode 0 = pair color, 1 = induced line color)
    for (int mode = 0; mode < 2 && !task.expired(); ++mode) {
        for (int cmode = 0; cmode < 2; ++cmode) {
            int induced_col = -1;
            bool ok = true, any_chg = false;
            auto apply_ae1 = [&](const Grid& gi, const Grid* go, Grid* out_ptr) -> bool {
                int H = gi.h, W = gi.w;
                uint8_t bg = modal_color(gi);
                Grid o = gi;
                std::array<std::vector<std::pair<int, int>>, 10> by_col;
                for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) {
                    uint8_t v = gi.at(r, c);
                    if (v != bg && v < 10) by_col[v].push_back({r, c});
                }
                for (int col = 0; col < 10; ++col) {
                    const auto& pts = by_col[col];
                    if (pts.size() < 2 || pts.size() > 24) continue;
                    for (size_t i = 0; i < pts.size(); ++i) {
                        for (size_t j = i + 1; j < pts.size(); ++j) {
                            int r1 = pts[i].first, c1 = pts[i].second;
                            int r2 = pts[j].first, c2 = pts[j].second;
                            int dr = r2 - r1, dc = c2 - c1;
                            bool aligned = (dr == 0 || dc == 0) || (mode == 1 && std::abs(dr) == std::abs(dc));
                            if (!aligned) continue;
                            int sr = (dr == 0) ? 0 : (dr > 0 ? 1 : -1);
                            int sc = (dc == 0) ? 0 : (dc > 0 ? 1 : -1);
                            int steps = std::max(std::abs(dr), std::abs(dc));
                            if (steps < 2) continue;
                            // Only connect unobstructed bg segments between nearest collinear pair
                            bool blocked = false;
                            for (int s = 1; s < steps; ++s) {
                                if (gi.at(r1 + s * sr, c1 + s * sc) != bg) { blocked = true; break; }
                            }
                            if (blocked) continue;
                            uint8_t draw_c = static_cast<uint8_t>(col);
                            if (cmode == 1 && go) {
                                uint8_t gc = go->at(r1 + sr, c1 + sc);
                                if (gc == bg) return false;
                                if (induced_col < 0) induced_col = gc;
                                else if (induced_col != gc) return false;
                                draw_c = gc;
                            } else if (cmode == 1) {
                                if (induced_col < 0) return false;
                                draw_c = static_cast<uint8_t>(induced_col);
                            }
                            for (int s = 1; s < steps; ++s) {
                                o.set(r1 + s * sr, c1 + s * sc, draw_c);
                                any_chg = true;
                            }
                        }
                    }
                }
                if (go && !(o == *go)) return false;
                if (out_ptr) *out_ptr = std::move(o);
                return true;
            };
            for (int i = 0; i < task.n_tr; ++i) {
                if (!apply_ae1(task.tr_in[i], &task.tr_out[i], nullptr)) { ok = false; break; }
            }
            if (ok && any_chg) {
                std::vector<Grid> tmp(task.te_in.size());
                bool tok = true;
                for (size_t j = 0; j < task.te_in.size(); ++j) {
                    if (!apply_ae1(task.te_in[j], nullptr, &tmp[j])) { tok = false; break; }
                }
                if (tok) {
                    preds_out = std::move(tmp);
                    name_out = "cpp_rel_connect_" + std::to_string(mode) + "_" + std::to_string(cmode);
                    return true;
                }
            }
        }
    }

    // AE2: 2D Periodic Lattice / Occlusion Completion (find minimal (pr, pc) lattice consistent with unmasked cells)
    if (!task.expired()) {
        for (int occ_mode = 0; occ_mode < 2; ++occ_mode) {
            auto complete_lattice = [&](const Grid& gi, const Grid* go, Grid* out_ptr) -> bool {
                int H = gi.h, W = gi.w;
                uint8_t bg = modal_color(gi);
                int mask_c = -1;
                if (occ_mode == 1) {
                    // Candidate occlusion mask color: a non-bg color whose bbox in gi is completely filled (solid rectangle)
                    auto comps = extract_components(gi, bg, false, true);
                    for (const auto& cp : comps) {
                        int bh = cp.max_r - cp.min_r + 1, bw = cp.max_c - cp.min_c + 1;
                        if (bh >= 2 && bw >= 2 && cp.area == bh * bw) { mask_c = cp.color; break; }
                    }
                    if (mask_c < 0) return false;
                }
                for (int pr = 1; pr <= std::min(12, H / 2); ++pr) {
                    for (int pc = 1; pc <= std::min(12, W / 2); ++pc) {
                        if (pr == 1 && pc == 1) continue;
                        std::vector<int> tile(static_cast<size_t>(pr * pc), -1);
                        bool clash = false;
                        for (int r = 0; r < H && !clash; ++r) {
                            for (int c = 0; c < W; ++c) {
                                uint8_t v = gi.at(r, c);
                                bool is_gap = (occ_mode == 0) ? (v == bg) : (v == static_cast<uint8_t>(mask_c));
                                if (is_gap) continue;
                                int tidx = (r % pr) * pc + (c % pc);
                                if (tile[tidx] < 0) tile[tidx] = v;
                                else if (tile[tidx] != v) { clash = true; break; }
                            }
                        }
                        if (clash) continue;
                        bool complete = true;
                        for (int v : tile) if (v < 0) { complete = false; break; }
                        if (!complete) continue;
                        Grid o = gi;
                        bool changed = false;
                        for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) {
                            uint8_t v = gi.at(r, c);
                            bool is_gap = (occ_mode == 0) ? (v == bg) : (v == static_cast<uint8_t>(mask_c));
                            if (is_gap) {
                                uint8_t tv = static_cast<uint8_t>(tile[(r % pr) * pc + (c % pc)]);
                                if (tv != v) changed = true;
                                o.set(r, c, tv);
                            }
                        }
                        if (!changed) continue;
                        if (go && !(o == *go)) continue;
                        if (out_ptr) *out_ptr = std::move(o);
                        return true;
                    }
                }
                return false;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                if (!complete_lattice(task.tr_in[i], &task.tr_out[i], nullptr)) { ok = false; break; }
            }
            if (ok) {
                std::vector<Grid> tmp(task.te_in.size());
                bool tok = true;
                for (size_t j = 0; j < task.te_in.size(); ++j) {
                    if (!complete_lattice(task.te_in[j], nullptr, &tmp[j])) { tok = false; break; }
                }
                if (tok) {
                    preds_out = std::move(tmp);
                    name_out = "cpp_periodic_lattice_" + std::to_string(occ_mode);
                    return true;
                }
            }
        }
    }

    // AE3: Template-Anchor Object Stamping (unique template component containing 1 anchor cell stamped onto target anchor markers)
    if (!task.expired()) {
        for (int erase_src = 0; erase_src < 2; ++erase_src) {
            auto apply_ae3 = [&](const Grid& gi, const Grid* go, Grid* out_ptr) -> bool {
                int H = gi.h, W = gi.w;
                uint8_t bg = modal_color(gi);
                auto comps = extract_components(gi, bg, true, false); // multicolor 8-conn components
                if (comps.size() < 2) return false;
                size_t tmpl_idx = 0;
                int max_area = -1, ties = 0;
                for (size_t i = 0; i < comps.size(); ++i) {
                    if (comps[i].area > max_area) { max_area = comps[i].area; tmpl_idx = i; ties = 1; }
                    else if (comps[i].area == max_area) ++ties;
                }
                if (ties != 1 || max_area < 3) return false;
                const auto& tmpl = comps[tmpl_idx];
                std::array<int, 10> tmpl_ccnt{};
                for (const auto& rc : tmpl.cells) {
                    uint8_t v = gi.at(rc.first, rc.second);
                    if (v < 10) tmpl_ccnt[v]++;
                }
                int anchor_col = -1, ar = -1, ac = -1;
                for (int c = 0; c < 10; ++c) {
                    if (tmpl_ccnt[c] == 1) {
                        for (const auto& rc : tmpl.cells) {
                            if (gi.at(rc.first, rc.second) == static_cast<uint8_t>(c)) {
                                anchor_col = c; ar = rc.first; ac = rc.second; break;
                            }
                        }
                        break;
                    }
                }
                if (anchor_col < 0) return false;
                std::vector<std::pair<int, int>> targets;
                for (size_t i = 0; i < comps.size(); ++i) {
                    if (i == tmpl_idx) continue;
                    if (comps[i].area == 1 && gi.at(comps[i].cells[0].first, comps[i].cells[0].second) == static_cast<uint8_t>(anchor_col)) {
                        targets.push_back(comps[i].cells[0]);
                    }
                }
                if (targets.empty()) return false;
                Grid o = gi;
                if (erase_src) {
                    for (const auto& rc : tmpl.cells) o.set(rc.first, rc.second, bg);
                }
                for (const auto& tgt : targets) {
                    for (const auto& rc : tmpl.cells) {
                        int nr = tgt.first + (rc.first - ar);
                        int nc = tgt.second + (rc.second - ac);
                        if (nr >= 0 && nr < H && nc >= 0 && nc < W) {
                            o.set(nr, nc, gi.at(rc.first, rc.second));
                        }
                    }
                }
                if (go && !(o == *go)) return false;
                if (out_ptr) *out_ptr = std::move(o);
                return true;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                if (!apply_ae3(task.tr_in[i], &task.tr_out[i], nullptr)) { ok = false; break; }
            }
            if (ok) {
                std::vector<Grid> tmp(task.te_in.size());
                bool tok = true;
                for (size_t j = 0; j < task.te_in.size(); ++j) {
                    if (!apply_ae3(task.te_in[j], nullptr, &tmp[j])) { tok = false; break; }
                }
                if (tok) {
                    preds_out = std::move(tmp);
                    name_out = "cpp_tmpl_anchor_stamp_" + std::to_string(erase_src);
                    return true;
                }
            }
        }
    }
    return false;
}

// =========================================================================
// Family AF: Component Topological Hole-Count Recolor, Slide-to-Obstacle Physics,
//   and Arbitrary-Position 2-Panel Separator Overlay
// =========================================================================
static bool try_gestalt_component_property_and_slide_rules(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;

    // AF1: Topological Hole-Count Recolor (same_dim, depth == 0)
    if (all_same_dims(task)) {
        auto count_comp_holes = [&](const Grid& gi, const Component& cp, uint8_t bg) -> int {
            int r0 = cp.min_r, r1 = cp.max_r, c0 = cp.min_c, c1 = cp.max_c;
            int bh = r1 - r0 + 3, bw = c1 - c0 + 3;
            std::vector<uint8_t> mask(static_cast<size_t>(bh * bw), 0); // 0 = non-comp, 1 = comp cell
            for (const auto& rc : cp.cells) mask[(rc.first - r0 + 1) * bw + (rc.second - c0 + 1)] = 1;
            std::vector<uint8_t> vis(static_cast<size_t>(bh * bw), 0);
            std::vector<int> q{0};
            vis[0] = 1;
            const int drs[4] = {-1, 1, 0, 0}, dcs[4] = {0, 0, -1, 1};
            for (size_t qi = 0; qi < q.size(); ++qi) {
                int idx = q[qi], rr = idx / bw, cc = idx % bw;
                for (int d = 0; d < 4; ++d) {
                    int nr = rr + drs[d], nc = cc + dcs[d];
                    if (nr >= 0 && nr < bh && nc >= 0 && nc < bw && !vis[nr * bw + nc] && mask[nr * bw + nc] == 0) {
                        vis[nr * bw + nc] = 1; q.push_back(nr * bw + nc);
                    }
                }
            }
            int holes = 0;
            for (int r = 1; r < bh - 1; ++r) for (int c = 1; c < bw - 1; ++c) {
                int k = r * bw + c;
                if (mask[k] == 0 && !vis[k] && gi.at(r0 + r - 1, c0 + c - 1) == bg) {
                    ++holes;
                    vis[k] = 1;
                    std::vector<int> hq{k};
                    for (size_t hi = 0; hi < hq.size(); ++hi) {
                        int hidx = hq[hi], hr = hidx / bw, hc = hidx % bw;
                        for (int d = 0; d < 4; ++d) {
                            int nr = hr + drs[d], nc = hc + dcs[d];
                            if (nr >= 1 && nr < bh - 1 && nc >= 1 && nc < bw - 1) {
                                int nk = nr * bw + nc;
                                if (!vis[nk] && mask[nk] == 0) { vis[nk] = 1; hq.push_back(nk); }
                            }
                        }
                    }
                }
            }
            return std::min(holes, 4);
        };
        std::array<int, 5> hmap{};
        hmap.fill(-1);
        bool ok = true, any_chg = false, multi_holes = false;
        std::array<bool, 5> seen_h{};
        for (int i = 0; i < task.n_tr && ok; ++i) {
            const Grid& gi = task.tr_in[i];
            const Grid& go = task.tr_out[i];
            uint8_t bg = modal_color(gi);
            auto comps = extract_components(gi, bg, false, true);
            if (comps.size() < 2) { ok = false; break; }
            std::vector<uint8_t> in_comp(static_cast<size_t>(gi.h * gi.w), 0);
            for (const auto& cp : comps) {
                int hcnt = count_comp_holes(gi, cp, bg);
                seen_h[hcnt] = true;
                uint8_t oc = go.at(cp.cells[0].first, cp.cells[0].second);
                for (const auto& rc : cp.cells) {
                    in_comp[rc.first * gi.w + rc.second] = 1;
                    if (go.at(rc.first, rc.second) != oc) { ok = false; break; }
                }
                if (!ok) break;
                if (oc != cp.color) any_chg = true;
                if (hmap[hcnt] < 0) hmap[hcnt] = oc;
                else if (hmap[hcnt] != oc) { ok = false; break; }
            }
            for (int k = 0; k < gi.h * gi.w && ok; ++k) if (!in_comp[k] && gi.c[k] != go.c[k]) ok = false;
        }
        int nh_seen = 0; for (bool b : seen_h) if (b) ++nh_seen;
        multi_holes = (nh_seen >= 2);
        if (ok && any_chg && multi_holes) {
            std::vector<Grid> tmp;
            bool tok = true;
            for (const auto& te : task.te_in) {
                uint8_t bg = modal_color(te);
                auto comps = extract_components(te, bg, false, true);
                Grid o = te;
                for (const auto& cp : comps) {
                    int hcnt = count_comp_holes(te, cp, bg);
                    if (hmap[hcnt] < 0) { tok = false; break; }
                    for (const auto& rc : cp.cells) o.set(rc.first, rc.second, static_cast<uint8_t>(hmap[hcnt]));
                }
                if (!tok) break;
                tmp.push_back(std::move(o));
            }
            if (tok) {
                preds_out = std::move(tmp);
                name_out = "cpp_comp_hole_recolor";
                return true;
            }
        }
    }

    // AF2: Slide-to-Obstacle Physics (movable color m_col slides in dir (dr, dc) until hitting border or non-bg obstacle)
    if (all_same_dims(task) && !task.expired()) {
        const int drs[4] = {-1, 1, 0, 0}, dcs[4] = {0, 0, -1, 1};
        for (int mcol = 1; mcol < 10 && !task.expired(); ++mcol) {
            for (int d = 0; d < 4; ++d) {
                auto slide_grid = [&](const Grid& gi) -> Grid {
                    int H = gi.h, W = gi.w;
                    uint8_t bg = modal_color(gi);
                    if (mcol == bg) return gi;
                    Grid o = gi;
                    std::vector<std::pair<int, int>> mov;
                    for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) {
                        if (gi.at(r, c) == static_cast<uint8_t>(mcol)) { mov.push_back({r, c}); o.set(r, c, bg); }
                    }
                    if (mov.empty()) return gi;
                    // Order cells front-to-back along slide direction so multi-cell shapes preserve relative contact
                    std::sort(mov.begin(), mov.end(), [&](const auto& a, const auto& b) {
                        return (a.first * drs[d] + a.second * dcs[d]) > (b.first * drs[d] + b.second * dcs[d]);
                    });
                    for (const auto& rc : mov) {
                        int rr = rc.first, cc = rc.second;
                        while (true) {
                            int nr = rr + drs[d], nc = cc + dcs[d];
                            if (nr < 0 || nr >= H || nc < 0 || nc >= W || o.at(nr, nc) != bg) break;
                            rr = nr; cc = nc;
                        }
                        o.set(rr, cc, static_cast<uint8_t>(mcol));
                    }
                    return o;
                };
                bool ok = true, any_chg = false;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred = slide_grid(task.tr_in[i]);
                    if (!(pred == task.tr_in[i])) any_chg = true;
                    if (!(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok && any_chg) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) preds_out.push_back(slide_grid(te));
                    name_out = "cpp_slide_obstacle_" + std::to_string(mcol) + "_" + std::to_string(d);
                    return true;
                }
            }
        }
    }

    // AF3: Arbitrary-Position 2-Panel Separator Boolean/Overlay (sep_r or sep_c splits into two equal panels A, B)
    if (!task.expired()) {
        for (int axis = 0; axis < 2; ++axis) {
            auto split2 = [&](const Grid& g, int oh, int ow, Grid& A, Grid& B) -> bool {
                int H = g.h, W = g.w;
                if (axis == 0) { // horizontal sep row
                    if (W != ow || H != 2 * oh + 1) return false;
                    uint8_t sc = g.at(oh, 0);
                    for (int c = 1; c < W; ++c) if (g.at(oh, c) != sc) return false;
                    A = Grid{oh, ow}; B = Grid{oh, ow};
                    for (int r = 0; r < oh; ++r) for (int c = 0; c < ow; ++c) {
                        A.set(r, c, g.at(r, c)); B.set(r, c, g.at(oh + 1 + r, c));
                    }
                    return true;
                } else { // vertical sep col
                    if (H != oh || W != 2 * ow + 1) return false;
                    uint8_t sc = g.at(0, ow);
                    for (int r = 1; r < H; ++r) if (g.at(r, ow) != sc) return false;
                    A = Grid{oh, ow}; B = Grid{oh, ow};
                    for (int r = 0; r < oh; ++r) for (int c = 0; c < ow; ++c) {
                        A.set(r, c, g.at(r, c)); B.set(r, c, g.at(r, ow + 1 + c));
                    }
                    return true;
                }
            };
            std::vector<Grid> As(task.n_tr), Bs(task.n_tr);
            bool ok_dim = true;
            for (int i = 0; i < task.n_tr; ++i) {
                if (!split2(task.tr_in[i], task.tr_out[i].h, task.tr_out[i].w, As[i], Bs[i])) { ok_dim = false; break; }
            }
            if (!ok_dim) continue;
            // modes: 0=A_over_B, 1=B_over_A
            for (int ov = 0; ov < 2; ++ov) {
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    uint8_t bg = modal_color(task.tr_in[i]);
                    for (int k = 0; k < As[i].h * As[i].w; ++k) {
                        uint8_t va = As[i].c[k], vb = Bs[i].c[k];
                        uint8_t pv = (ov == 0) ? (va != bg ? va : vb) : (vb != bg ? vb : va);
                        if (pv != task.tr_out[i].c[k]) { ok = false; break; }
                    }
                    if (!ok) break;
                }
                if (ok) {
                    preds_out.clear();
                    bool tok = true;
                    for (const auto& te : task.te_in) {
                        int th = (axis == 0) ? (te.h - 1) / 2 : te.h;
                        int tw = (axis == 1) ? (te.w - 1) / 2 : te.w;
                        Grid ta, tb;
                        if (!split2(te, th, tw, ta, tb)) { tok = false; break; }
                        uint8_t bg = modal_color(te);
                        Grid out{th, tw};
                        for (int k = 0; k < th * tw; ++k) {
                            uint8_t va = ta.c[k], vb = tb.c[k];
                            out.c[k] = (ov == 0) ? (va != bg ? va : vb) : (vb != bg ? vb : va);
                        }
                        preds_out.push_back(std::move(out));
                    }
                    if (tok) {
                        name_out = "cpp_div2_overlay_" + std::to_string(axis) + "_" + std::to_string(ov);
                        return true;
                    }
                }
            }
        }
    }

    // AF4: Area-Rank Recolor & Enclosing-Container Color Inheritance (same_dim, depth == 0)
    if (all_same_dims(task) && !task.expired()) {
        // AF4a: Area-rank recolor (sorted by (area, min_r, min_c), learned or rank+1 color)
        {
            std::array<int, 16> rank_col{};
            rank_col.fill(-1);
            bool ok = true, any_chg = false;
            int max_rank = 0;
            for (int i = 0; i < task.n_tr && ok; ++i) {
                const Grid& gi = task.tr_in[i];
                const Grid& go = task.tr_out[i];
                uint8_t bg = modal_color(gi);
                auto comps = extract_components(gi, bg, false, true);
                if (comps.size() < 2) { ok = false; break; }
                std::sort(comps.begin(), comps.end(), [](const Component& a, const Component& b) {
                    if (a.area != b.area) return a.area < b.area;
                    if (a.min_r != b.min_r) return a.min_r < b.min_r;
                    return a.min_c < b.min_c;
                });
                // Ambiguity guard: strictly distinct areas when >= 2 objects share rank ordering
                for (size_t k = 1; k < comps.size(); ++k) {
                    if (comps[k].area == comps[k - 1].area) { ok = false; break; }
                }
                if (!ok) break;
                std::vector<uint8_t> in_c(static_cast<size_t>(gi.h * gi.w), 0);
                for (size_t rnk = 0; rnk < comps.size() && rnk < 16; ++rnk) {
                    const auto& cp = comps[rnk];
                    uint8_t oc = go.at(cp.cells[0].first, cp.cells[0].second);
                    for (const auto& rc : cp.cells) {
                        in_c[rc.first * gi.w + rc.second] = 1;
                        if (go.at(rc.first, rc.second) != oc) { ok = false; break; }
                    }
                    if (!ok) break;
                    if (oc != cp.color) any_chg = true;
                    if (rank_col[rnk] < 0) rank_col[rnk] = oc;
                    else if (rank_col[rnk] != oc) { ok = false; break; }
                    max_rank = std::max(max_rank, static_cast<int>(rnk));
                }
                for (int k = 0; k < gi.h * gi.w && ok; ++k) if (!in_c[k] && gi.c[k] != go.c[k]) ok = false;
            }
            if (ok && any_chg && max_rank >= 1) {
                std::vector<Grid> tmp;
                bool tok = true;
                for (const auto& te : task.te_in) {
                    uint8_t bg = modal_color(te);
                    auto comps = extract_components(te, bg, false, true);
                    std::sort(comps.begin(), comps.end(), [](const Component& a, const Component& b) {
                        if (a.area != b.area) return a.area < b.area;
                        if (a.min_r != b.min_r) return a.min_r < b.min_r;
                        return a.min_c < b.min_c;
                    });
                    Grid o = te;
                    for (size_t rnk = 0; rnk < comps.size(); ++rnk) {
                        int col = (rnk < 16 && rank_col[rnk] >= 0) ? rank_col[rnk] : static_cast<int>(std::min<size_t>(9, rnk + 1));
                        for (const auto& rc : comps[rnk].cells) o.set(rc.first, rc.second, static_cast<uint8_t>(col));
                    }
                    tmp.push_back(std::move(o));
                }
                if (tok) {
                    preds_out = std::move(tmp);
                    name_out = "cpp_area_rank_recolor";
                    return true;
                }
            }
        }
        // AF4b: Enclosing-container recolor (interior object adopts enclosing container object's color)
        {
            auto apply_container = [](const Grid& g, bool& changed) -> Grid {
                uint8_t bg = modal_color(g);
                auto comps = extract_components(g, bg, false, true);
                Grid o = g;
                changed = false;
                if (comps.size() < 2) return o;
                for (size_t i = 0; i < comps.size(); ++i) {
                    const auto& inner = comps[i];
                    for (size_t j = 0; j < comps.size(); ++j) {
                        if (i == j) continue;
                        const auto& outer = comps[j];
                        if (outer.area <= inner.area) continue;
                        if (outer.min_r <= inner.min_r && outer.min_c <= inner.min_c &&
                            outer.max_r >= inner.max_r && outer.max_c >= inner.max_c &&
                            (outer.min_r < inner.min_r || outer.min_c < inner.min_c ||
                             outer.max_r > inner.max_r || outer.max_c > inner.max_c)) {
                            if (inner.color != outer.color) changed = true;
                            for (const auto& rc : inner.cells) o.set(rc.first, rc.second, outer.color);
                            break;
                        }
                    }
                }
                return o;
            };
            bool ok = true, any_chg = false;
            for (int i = 0; i < task.n_tr; ++i) {
                bool chg = false;
                Grid pred = apply_container(task.tr_in[i], chg);
                if (chg) any_chg = true;
                if (!(pred == task.tr_out[i])) { ok = false; break; }
            }
            if (ok && any_chg) {
                preds_out.clear();
                for (const auto& te : task.te_in) {
                    bool dummy = false;
                    preds_out.push_back(apply_container(te, dummy));
                }
                name_out = "cpp_enclosing_container_recolor";
                return true;
            }
        }
    }
    return false;
}

// =========================================================================
// Family AG: Poetiq Partial-Score Iterative Refiner, Synchronous CA Fixpoint,
//   and Multi-Cell Motif-at-Marker Stamping
// =========================================================================
static bool try_poetiq_partial_refiner_and_ca_rules(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;

    // Helper ops beyond OP_COUNT
    auto dilate4 = [](const Grid& g) -> Grid {
        uint8_t bg = infer_bg(g);
        Grid o = g;
        const int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
        for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c) {
            if (g.at(r, c) != bg) continue;
            uint8_t seen = bg; int cnt = 0;
            for (int d = 0; d < 4; ++d) {
                int nr = r + dr[d], nc = c + dc[d];
                if (nr >= 0 && nr < g.h && nc >= 0 && nc < g.w) {
                    uint8_t v = g.at(nr, nc);
                    if (v != bg) { if (seen == bg) seen = v; ++cnt; }
                }
            }
            if (cnt >= 1 && seen != bg) o.set(r, c, seen);
        }
        return o;
    };
    auto mirror_h_fill = [](const Grid& g) -> Grid {
        uint8_t bg = infer_bg(g);
        Grid o = g;
        for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c)
            if (o.at(r, c) == bg && g.at(r, g.w - 1 - c) != bg) o.set(r, c, g.at(r, g.w - 1 - c));
        return o;
    };
    auto mirror_v_fill = [](const Grid& g) -> Grid {
        uint8_t bg = infer_bg(g);
        Grid o = g;
        for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c)
            if (o.at(r, c) == bg && g.at(g.h - 1 - r, c) != bg) o.set(r, c, g.at(g.h - 1 - r, c));
        return o;
    };

    // AG2: Iterated Synchronous Cellular Fixpoint (enclosed bridge / neighbor majority threshold)
    if (all_same_dims(task) && !task.expired()) {
        for (int rule = 0; rule < 3 && !task.expired(); ++rule) {
            int thresh = (rule == 0) ? 2 : (rule == 1 ? 3 : 2); // 0: 4-nbr>=2, 1: 4-nbr>=3, 2: cross-axis enclosed
            auto step_ca = [&](const Grid& g) -> Grid {
                uint8_t bg = infer_bg(g);
                Grid o = g;
                const int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
                for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c) {
                    if (g.at(r, c) != bg) continue;
                    if (rule == 2) {
                        uint8_t u = (r > 0) ? g.at(r - 1, c) : bg, d = (r + 1 < g.h) ? g.at(r + 1, c) : bg;
                        uint8_t l = (c > 0) ? g.at(r, c - 1) : bg, rt = (c + 1 < g.w) ? g.at(r, c + 1) : bg;
                        if (u != bg && u == d) o.set(r, c, u);
                        else if (l != bg && l == rt) o.set(r, c, l);
                    } else {
                        std::array<int, 10> cnt{};
                        for (int d = 0; d < 4; ++d) {
                            int nr = r + dr[d], nc = c + dc[d];
                            if (nr >= 0 && nr < g.h && nc >= 0 && nc < g.w) {
                                uint8_t v = g.at(nr, nc);
                                if (v != bg && v < 10) ++cnt[v];
                            }
                        }
                        int best_c = -1, best_n = 0;
                        for (int col = 0; col < 10; ++col) if (cnt[col] > best_n) { best_n = cnt[col]; best_c = col; }
                        if (best_c >= 0 && best_n >= thresh) o.set(r, c, static_cast<uint8_t>(best_c));
                    }
                }
                return o;
            };
            for (int steps = 1; steps <= 5; ++steps) {
                bool ok = true, chg = false;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid cur = task.tr_in[i];
                    for (int s = 0; s < steps; ++s) cur = step_ca(cur);
                    if (!(cur == task.tr_in[i])) chg = true;
                    if (!(cur == task.tr_out[i])) { ok = false; break; }
                }
                if (ok && chg) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid cur = te;
                        for (int s = 0; s < steps; ++s) cur = step_ca(cur);
                        preds_out.push_back(std::move(cur));
                    }
                    name_out = "cpp_ca_fixpoint_r" + std::to_string(rule) + "_s" + std::to_string(steps);
                    return true;
                }
            }
        }
    }

    // AG1: Poetiq Partial-Score Iterative Refiner (keep top-6 near-miss candidates, refine residuals)
    if (!task.expired()) {
        struct Cand {
            std::string name;
            std::vector<Grid> tr_cur;
            int op_id;
            double acc;
        };
        std::vector<Cand> beam;
        auto run_ext_op = [&](const Grid& g, int eid) -> Grid {
            if (eid < OP_COUNT) return apply_prim(g, eid);
            if (eid == OP_COUNT) return g;
            if (eid == OP_COUNT + 1) return dilate4(g);
            if (eid == OP_COUNT + 2) return mirror_h_fill(g);
            return mirror_v_fill(g);
        };
        const int EXT_COUNT = OP_COUNT + 4;
        for (int eid = 0; eid < EXT_COUNT && !task.expired(); ++eid) {
            std::vector<Grid> cur;
            bool dim_ok = true;
            int match = 0, tot = 0;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid p = run_ext_op(task.tr_in[i], eid);
                const Grid& go = task.tr_out[i];
                if (p.h != go.h || p.w != go.w) { dim_ok = false; break; }
                for (int k = 0; k < p.h * p.w; ++k) { ++tot; if (p.c[k] == go.c[k]) ++match; }
                cur.push_back(std::move(p));
            }
            if (!dim_ok || tot == 0) continue;
            double acc = static_cast<double>(match) / static_cast<double>(tot);
            if (match == tot) {
                preds_out.clear();
                for (const auto& te : task.te_in) preds_out.push_back(run_ext_op(te, eid));
                name_out = "cpp_poetiq_base_" + std::to_string(eid);
                return true;
            }
            if (acc >= 0.60) beam.push_back({"op" + std::to_string(eid), std::move(cur), eid, acc});
        }
        std::sort(beam.begin(), beam.end(), [](const Cand& a, const Cand& b) { return a.acc > b.acc; });
        if (beam.size() > 6) beam.resize(6);

        for (const auto& bc : beam) {
            if (task.expired()) break;
            // Refinement A: overlay second operator onto bg cells of bc
            for (int e2 = 0; e2 < EXT_COUNT && !task.expired(); ++e2) {
                if (e2 == bc.op_id) continue;
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    uint8_t bg = infer_bg(bc.tr_cur[i]);
                    Grid g2 = run_ext_op(bc.tr_cur[i], e2);
                    if (g2.h != task.tr_out[i].h || g2.w != task.tr_out[i].w) { ok = false; break; }
                    for (int k = 0; k < g2.h * g2.w; ++k) {
                        uint8_t pv = (bc.tr_cur[i].c[k] != bg) ? bc.tr_cur[i].c[k] : g2.c[k];
                        if (pv != task.tr_out[i].c[k]) { ok = false; break; }
                    }
                    if (!ok) break;
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid g1 = run_ext_op(te, bc.op_id);
                        uint8_t bg = infer_bg(g1);
                        Grid g2 = run_ext_op(g1, e2);
                        Grid out{g1.h, g1.w};
                        for (int k = 0; k < g1.h * g1.w; ++k) out.c[k] = (g1.c[k] != bg) ? g1.c[k] : g2.c[k];
                        preds_out.push_back(std::move(out));
                    }
                    name_out = "cpp_poetiq_refine_" + bc.name + "_ov_" + std::to_string(e2);
                    return true;
                }
            }
            // Refinement B: exact (cur_val, nbr4_nonbg_bool) residual patch
            std::array<int, 20> pmap{};
            pmap.fill(-1);
            bool ok = true;
            int keys_used = 0;
            for (int i = 0; i < task.n_tr && ok; ++i) {
                const Grid& g1 = bc.tr_cur[i];
                const Grid& go = task.tr_out[i];
                uint8_t bg = infer_bg(g1);
                for (int r = 0; r < g1.h && ok; ++r) for (int c = 0; c < g1.w && ok; ++c) {
                    uint8_t v = g1.at(r, c);
                    if (v >= 10) { ok = false; break; }
                    int has_nbr = 0;
                    if (r > 0 && g1.at(r - 1, c) != bg) has_nbr = 1;
                    if (r + 1 < g1.h && g1.at(r + 1, c) != bg) has_nbr = 1;
                    if (c > 0 && g1.at(r, c - 1) != bg) has_nbr = 1;
                    if (c + 1 < g1.w && g1.at(r, c + 1) != bg) has_nbr = 1;
                    int key = static_cast<int>(v) * 2 + has_nbr;
                    uint8_t tv = go.at(r, c);
                    if (pmap[key] < 0) { pmap[key] = tv; ++keys_used; }
                    else if (pmap[key] != tv) { ok = false; break; }
                }
            }
            if (ok && keys_used <= 10) {
                preds_out.clear();
                bool tok = true;
                for (const auto& te : task.te_in) {
                    Grid g1 = run_ext_op(te, bc.op_id);
                    uint8_t bg = infer_bg(g1);
                    Grid out{g1.h, g1.w};
                    for (int r = 0; r < g1.h && tok; ++r) for (int c = 0; c < g1.w && tok; ++c) {
                        uint8_t v = g1.at(r, c);
                        int has_nbr = 0;
                        if (r > 0 && g1.at(r - 1, c) != bg) has_nbr = 1;
                        if (r + 1 < g1.h && g1.at(r + 1, c) != bg) has_nbr = 1;
                        if (c > 0 && g1.at(r, c - 1) != bg) has_nbr = 1;
                        if (c + 1 < g1.w && g1.at(r, c + 1) != bg) has_nbr = 1;
                        int key = static_cast<int>(v) * 2 + has_nbr;
                        if (key < 0 || key >= 20 || pmap[key] < 0) { tok = false; break; }
                        out.set(r, c, static_cast<uint8_t>(pmap[key]));
                    }
                    preds_out.push_back(std::move(out));
                }
                if (tok) {
                    name_out = "cpp_poetiq_respatch_" + bc.name;
                    return true;
                }
            }
        }
    }
    return false;
}

// =========================================================================
// Family AH: Border-Frame Interior Crop, Ray-Extend-to-Wall, Motif Stamping
// =========================================================================
static bool try_border_ray_and_motif_rules(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;
    auto sub_crop = [](const Grid& g, int r0, int c0, int h, int w) -> Grid {
        if (h <= 0 || w <= 0 || r0 < 0 || c0 < 0 || r0 + h > g.h || c0 + w > g.w) return g;
        Grid o;
        o.h = h; o.w = w;
        for (int r = 0; r < h; ++r) for (int c = 0; c < w; ++c) o.set(r, c, g.at(r0 + r, c0 + c));
        return o;
    };

    // AH1: Border-frame interior / full-frame crop (color c=1..9 hollow rect, strict interior or full)
    {
        auto extract_frame = [&](const Grid& g, int mode, int color_pick) -> Grid {
            if (mode == 2 && color_pick >= 1 && color_pick <= 9) {
                int r0 = g.h, r1 = -1, c0 = g.w, c1 = -1;
                for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c) {
                    if (g.at(r, c) == color_pick) { r0 = std::min(r0, r); r1 = std::max(r1, r); c0 = std::min(c0, c); c1 = std::max(c1, c); }
                }
                if (r1 >= r0 && c1 >= c0) return sub_crop(g, r0, c0, r1 - r0 + 1, c1 - c0 + 1);
                return g;
            }
            int best_area = -1, br0 = 0, br1 = 0, bc0 = 0, bc1 = 0;
            uint8_t bg = infer_bg(g);
            for (int c = 1; c <= 9; ++c) {
                if (c == bg) continue;
                if (color_pick != 0 && c != color_pick) continue;
                int r0 = g.h, r1 = -1, c0 = g.w, c1 = -1;
                for (int r = 0; r < g.h; ++r) for (int col = 0; col < g.w; ++col) {
                    if (g.at(r, col) == c) { r0 = std::min(r0, r); r1 = std::max(r1, r); c0 = std::min(c0, col); c1 = std::max(c1, col); }
                }
                if (r1 - r0 < 2 || c1 - c0 < 2) continue;
                bool border_ok = true;
                for (int col = c0; col <= c1 && border_ok; ++col)
                    if (g.at(r0, col) != c || g.at(r1, col) != c) border_ok = false;
                for (int r = r0; r <= r1 && border_ok; ++r)
                    if (g.at(r, c0) != c || g.at(r, c1) != c) border_ok = false;
                if (!border_ok) continue;
                int area = (r1 - r0 + 1) * (c1 - c0 + 1);
                if (area > best_area) { best_area = area; br0 = r0; br1 = r1; bc0 = c0; bc1 = c1; }
            }
            if (best_area > 0) {
                if (mode == 0 && br1 - br0 >= 2 && bc1 - bc0 >= 2)
                    return sub_crop(g, br0 + 1, bc0 + 1, br1 - br0 - 1, bc1 - bc0 - 1);
                return sub_crop(g, br0, bc0, br1 - br0 + 1, bc1 - bc0 + 1);
            }
            return g;
        };
        for (int mode = 0; mode < 3 && !task.expired(); ++mode) {
            for (int cp = (mode == 2 ? 1 : 0); cp <= 9; ++cp) {
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    if (!(extract_frame(task.tr_in[i], mode, cp) == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& ti : task.te_in) preds_out.push_back(extract_frame(ti, mode, cp));
                    name_out = "AH1:border_frame_crop(m=" + std::to_string(mode) + ",c=" + std::to_string(cp) + ")";
                    return true;
                }
            }
        }
    }

    // AH2: Ray extend to wall in fixed cardinal direction (0:R,1:D,2:L,3:U) for ray color rc
    if (all_same_dims(task) && !task.expired()) {
        const int dr[4] = {0, 1, 0, -1}, dc[4] = {1, 0, -1, 0};
        auto ray_extend = [&](const Grid& g, int dir, int rc_only, int wall_stop) -> Grid {
            uint8_t bg = infer_bg(g);
            Grid o = g;
            for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c) {
                uint8_t v = g.at(r, c);
                if (v == bg) continue;
                if (rc_only > 0 && v != rc_only) continue;
                if (wall_stop > 0 && v == wall_stop) continue;
                int nr = r + dr[dir], nc = c + dc[dir];
                if (nr >= 0 && nr < g.h && nc >= 0 && nc < g.w && g.at(nr, nc) == bg) {
                    while (nr >= 0 && nr < g.h && nc >= 0 && nc < g.w) {
                        uint8_t cur = g.at(nr, nc);
                        if (cur != bg) break;
                        o.set(nr, nc, v);
                        nr += dr[dir]; nc += dc[dir];
                    }
                }
            }
            return o;
        };
        for (int dir = 0; dir < 4 && !task.expired(); ++dir) {
            for (int rc = 0; rc <= 9; ++rc) {
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    if (!(ray_extend(task.tr_in[i], dir, rc, 0) == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& ti : task.te_in) preds_out.push_back(ray_extend(ti, dir, rc, 0));
                    name_out = "AH2:ray_extend(dir=" + std::to_string(dir) + ",c=" + std::to_string(rc) + ")";
                    return true;
                }
            }
        }
    }

    // AH3: Largest non-bg motif stamped onto isolated 1-cell markers
    if (all_same_dims(task) && !task.expired()) {
        auto stamp_motif = [](const Grid& g, int marker_c, int anchor_mode) -> Grid {
            uint8_t bg = infer_bg(g);
            auto comps = extract_components(g, bg, true, true);
            if (comps.size() < 2) return g;
            int best_idx = -1, best_sz = 1;
            for (int i = 0; i < (int)comps.size(); ++i) {
                if ((int)comps[i].cells.size() > best_sz) { best_sz = (int)comps[i].cells.size(); best_idx = i; }
            }
            if (best_idx < 0) return g;
            const auto& motif = comps[best_idx];
            int mh = motif.max_r - motif.min_r + 1, mw = motif.max_c - motif.min_c + 1;
            int ar = (anchor_mode == 0) ? (mh / 2) : 0;
            int ac = (anchor_mode == 0) ? (mw / 2) : 0;
            Grid o = g;
            for (int i = 0; i < (int)comps.size(); ++i) {
                if (i == best_idx || comps[i].cells.size() != 1) continue;
                int mr = comps[i].cells[0].first, mc_col = comps[i].cells[0].second;
                if (marker_c > 0 && g.at(mr, mc_col) != marker_c) continue;
                for (const auto& cell : motif.cells) {
                    int dr = cell.first - motif.min_r - ar;
                    int dc = cell.second - motif.min_c - ac;
                    int tr = mr + dr, tc = mc_col + dc;
                    if (tr >= 0 && tr < g.h && tc >= 0 && tc < g.w) {
                        uint8_t mv = g.at(cell.first, cell.second);
                        if (mv != bg) o.set(tr, tc, mv);
                    }
                }
            }
            return o;
        };
        for (int am = 0; am < 2 && !task.expired(); ++am) {
            for (int mc = 0; mc <= 9; ++mc) {
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    if (!(stamp_motif(task.tr_in[i], mc, am) == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& ti : task.te_in) preds_out.push_back(stamp_motif(ti, mc, am));
                    name_out = "AH3:motif_stamp(mc=" + std::to_string(mc) + ",am=" + std::to_string(am) + ")";
                    return true;
                }
            }
        }
    }

    return false;
}

// =========================================================================
// Family AI: Per-Task Typed Observational-Equivalence Induction (ARC-TSL)
//   + Binary Combinator Lattice + sdmhans MDL Disambiguation
// =========================================================================
static bool try_per_task_oe_and_dual_filter(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;

    auto apply_dsa = [](const Grid& g, int op) -> Grid {
        if (op < OP_COUNT) return apply_prim(g, op);
        int ext = op - OP_COUNT;
        uint8_t bg = infer_bg(g);
        if (ext == 0) { // identity
            return g;
        } else if (ext == 1) { // keep_largest_comp (same dims)
            auto comps = extract_components(g, bg, true, true);
            if (comps.empty()) return g;
            int bi = 0;
            for (int i = 1; i < (int)comps.size(); ++i)
                if (comps[i].cells.size() > comps[bi].cells.size()) bi = i;
            Grid o; o.h = g.h; o.w = g.w;
            o.c.fill(bg);
            for (const auto& cell : comps[bi].cells) o.set(cell.first, cell.second, g.at(cell.first, cell.second));
            return o;
        } else if (ext == 2) { // keep_smallest_comp (same dims)
            auto comps = extract_components(g, bg, true, true);
            if (comps.empty()) return g;
            int si = 0;
            for (int i = 1; i < (int)comps.size(); ++i)
                if (comps[i].cells.size() < comps[si].cells.size()) si = i;
            Grid o; o.h = g.h; o.w = g.w;
            o.c.fill(bg);
            for (const auto& cell : comps[si].cells) o.set(cell.first, cell.second, g.at(cell.first, cell.second));
            return o;
        } else if (ext == 3) { // extract_largest_comp_crop (unique extremum only)
            auto comps = extract_components(g, bg, true, true);
            if (comps.empty()) return g;
            int bi = 0;
            for (int i = 1; i < (int)comps.size(); ++i)
                if (comps[i].cells.size() > comps[bi].cells.size()) bi = i;
            int ties = 0;
            for (int i = 0; i < (int)comps.size(); ++i)
                if (comps[i].cells.size() == comps[bi].cells.size()) ties++;
            if (ties > 1 && comps.size() > 1) return g;
            const auto& cp = comps[bi];
            int ch = cp.max_r - cp.min_r + 1, cw = cp.max_c - cp.min_c + 1;
            Grid o; o.h = ch; o.w = cw; o.c.fill(bg);
            for (const auto& cell : cp.cells) o.set(cell.first - cp.min_r, cell.second - cp.min_c, g.at(cell.first, cell.second));
            return o;
        } else if (ext == 4) { // extract_smallest_comp_crop (unique extremum only)
            auto comps = extract_components(g, bg, true, true);
            if (comps.empty()) return g;
            int si = 0;
            for (int i = 1; i < (int)comps.size(); ++i)
                if (comps[i].cells.size() < comps[si].cells.size()) si = i;
            int ties = 0;
            for (int i = 0; i < (int)comps.size(); ++i)
                if (comps[i].cells.size() == comps[si].cells.size()) ties++;
            if (ties > 1 && comps.size() > 1) return g;
            const auto& cp = comps[si];
            int ch = cp.max_r - cp.min_r + 1, cw = cp.max_c - cp.min_c + 1;
            Grid o; o.h = ch; o.w = cw; o.c.fill(bg);
            for (const auto& cell : cp.cells) o.set(cell.first - cp.min_r, cell.second - cp.min_c, g.at(cell.first, cell.second));
            return o;
        } else if (ext == 5) { // mirror_h_complete
            Grid o = g;
            for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c)
                if (o.at(r, c) == bg && g.at(r, g.w - 1 - c) != bg) o.set(r, c, g.at(r, g.w - 1 - c));
            return o;
        } else if (ext == 6) { // mirror_v_complete
            Grid o = g;
            for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c)
                if (o.at(r, c) == bg && g.at(g.h - 1 - r, c) != bg) o.set(r, c, g.at(g.h - 1 - r, c));
            return o;
        } else if (ext == 7) { // hollow_interior (erase fg cells whose 4-nbrs are all fg)
            Grid o = g;
            const int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
            for (int r = 1; r < g.h - 1; ++r) for (int c = 1; c < g.w - 1; ++c) {
                if (g.at(r, c) == bg) continue;
                bool all_fg = true;
                for (int d = 0; d < 4; ++d) if (g.at(r + dr[d], c + dc[d]) == bg) { all_fg = false; break; }
                if (all_fg) o.set(r, c, bg);
            }
            return o;
        } else if (ext == 8) { // keep_minority_color
            int cnt[10]{};
            for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c) cnt[g.at(r, c)]++;
            int min_c = -1, min_v = 1e9;
            for (int c = 0; c < 10; ++c) if (c != bg && cnt[c] > 0 && cnt[c] < min_v) { min_v = cnt[c]; min_c = c; }
            if (min_c < 0) return g;
            Grid o; o.h = g.h; o.w = g.w; o.c.fill(bg);
            for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c)
                if (g.at(r, c) == min_c) o.set(r, c, min_c);
            return o;
        }
        return g;
    };
    const int TOTAL_OPS = OP_COUNT + 9;

    struct OEState {
        std::vector<Grid> tr;
        std::string expr;
        int cost;
    };
    auto state_hash = [](const std::vector<Grid>& gs) -> uint64_t {
        uint64_t h = 14695981039346656037ULL;
        for (const auto& g : gs) {
            h ^= g.hash();
            h *= 1099511628211ULL;
        }
        return h;
    };
    auto matches_target = [&](const std::vector<Grid>& gs) -> bool {
        for (int i = 0; i < task.n_tr; ++i) if (!(gs[i] == task.tr_out[i])) return false;
        return true;
    };

    std::unordered_set<uint64_t> seen;
    std::vector<OEState> frontier;
    {
        OEState root{task.tr_in, "x", 0};
        seen.insert(state_hash(root.tr));
        frontier.push_back(std::move(root));
    }

    // Depth 1 DSA expansions with OE deduplication (depth>=2 unary already covered by bidir_mitm/beam_3stage)
    for (int op = 0; op < TOTAL_OPS && !task.expired(); ++op) {
        std::vector<Grid> cand;
        cand.reserve(task.n_tr);
        for (int i = 0; i < task.n_tr; ++i) cand.push_back(apply_dsa(task.tr_in[i], op));
        uint64_t h = state_hash(cand);
        if (!seen.insert(h).second) continue;
        std::string expr = "op" + std::to_string(op) + "(x)";
        if (matches_target(cand)) {
            preds_out.clear();
            for (const auto& ti : task.te_in) preds_out.push_back(apply_dsa(ti, op));
            name_out = "AI1:oe_dsa(" + expr + ")";
            return true;
        }
        frontier.push_back({std::move(cand), std::move(expr), 1});
    }

    // Binary combinator lattice over unique depth-1 DSA frontier: overlay(A, B), xor_diff(A, B), mask_and(A, B)
    int nf = std::min((int)frontier.size(), 24);
    for (int a = 0; a < nf && !task.expired(); ++a) {
        for (int b = 0; b < nf && !task.expired(); ++b) {
            if (a == b) continue;
            for (int comb = 0; comb < 3; ++comb) {
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    const Grid& ga = frontier[a].tr[i];
                    const Grid& gb = frontier[b].tr[i];
                    if (ga.h != gb.h || ga.w != gb.w || ga.h != task.tr_out[i].h || ga.w != task.tr_out[i].w) { ok = false; break; }
                    uint8_t bga = infer_bg(ga), bgb = infer_bg(gb);
                    Grid out; out.h = ga.h; out.w = ga.w; out.c.fill(bga);
                    for (int r = 0; r < ga.h; ++r) for (int c = 0; c < ga.w; ++c) {
                        uint8_t va = ga.at(r, c), vb = gb.at(r, c);
                        if (comb == 0) out.set(r, c, (vb != bgb) ? vb : va); // overlay(A, B)
                        else if (comb == 1) out.set(r, c, (va == vb) ? bga : ((vb != bgb) ? vb : va)); // sym_diff(A, B)
                        else out.set(r, c, (va != bga && vb != bgb) ? va : bga); // mask_and(A, B)
                    }
                    if (!(out == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    auto eval_expr = [&](const Grid& ti, const std::string& expr) -> Grid {
                        if (expr == "x") return ti;
                        int sop = std::stoi(expr.substr(2));
                        return apply_dsa(ti, sop);
                    };
                    preds_out.clear();
                    for (const auto& ti : task.te_in) {
                        Grid ga = eval_expr(ti, frontier[a].expr);
                        Grid gb = eval_expr(ti, frontier[b].expr);
                        uint8_t bga = infer_bg(ga), bgb = infer_bg(gb);
                        Grid out; out.h = ga.h; out.w = ga.w; out.c.fill(bga);
                        for (int r = 0; r < ga.h; ++r) for (int c = 0; c < ga.w; ++c) {
                            uint8_t va = ga.at(r, c), vb = gb.at(r, c);
                            if (comb == 0) out.set(r, c, (vb != bgb) ? vb : va);
                            else if (comb == 1) out.set(r, c, (va == vb) ? bga : ((vb != bgb) ? vb : va));
                            else out.set(r, c, (va != bga && vb != bgb) ? va : bga);
                        }
                        preds_out.push_back(std::move(out));
                    }
                    name_out = "AI2:bin_oe(c=" + std::to_string(comb) + "," + frontier[a].expr + "," + frontier[b].expr + ")";
                    return true;
                }
            }
        }
    }

    return false;
}

static void record_a_tau_macro(int op1, int op2);

// =========================================================================
// Family AJ: ARC-TSL Wake-Sleep Typed A_tau Depth-2 Composition +
//   Object-Graph Relational Conditional Rewrite + sdmhans Dual-Run Filter
// =========================================================================
static bool try_arc_tsl_wake_sleep_and_dual_check(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;

    auto apply_ext_op = [](const Grid& g, int op) -> Grid {
        if (op < OP_COUNT) return apply_prim(g, op);
        int ext = op - OP_COUNT;
        uint8_t bg = infer_bg(g);
        if (ext == 0 || ext == 1) { // keep unique largest/smallest comp (same dims)
            auto comps = extract_components(g, bg, true, true);
            if (comps.empty()) return g;
            int idx = 0;
            for (int i = 1; i < (int)comps.size(); ++i)
                if ((ext == 0 && comps[i].cells.size() > comps[idx].cells.size()) ||
                    (ext == 1 && comps[i].cells.size() < comps[idx].cells.size())) idx = i;
            int ties = 0;
            for (int i = 0; i < (int)comps.size(); ++i)
                if (comps[i].cells.size() == comps[idx].cells.size()) ties++;
            if (ties > 1 && comps.size() > 1) return g;
            Grid o; o.h = g.h; o.w = g.w; o.c.fill(bg);
            for (const auto& cell : comps[idx].cells) o.set(cell.first, cell.second, g.at(cell.first, cell.second));
            return o;
        } else if (ext == 2 || ext == 3) { // extract unique largest/smallest comp crop
            auto comps = extract_components(g, bg, true, true);
            if (comps.empty()) return g;
            int idx = 0;
            for (int i = 1; i < (int)comps.size(); ++i)
                if ((ext == 2 && comps[i].cells.size() > comps[idx].cells.size()) ||
                    (ext == 3 && comps[i].cells.size() < comps[idx].cells.size())) idx = i;
            int ties = 0;
            for (int i = 0; i < (int)comps.size(); ++i)
                if (comps[i].cells.size() == comps[idx].cells.size()) ties++;
            if (ties > 1 && comps.size() > 1) return g;
            const auto& cp = comps[idx];
            int ch = cp.max_r - cp.min_r + 1, cw = cp.max_c - cp.min_c + 1;
            Grid o; o.h = ch; o.w = cw; o.c.fill(bg);
            for (const auto& cell : cp.cells) o.set(cell.first - cp.min_r, cell.second - cp.min_c, g.at(cell.first, cell.second));
            return o;
        } else if (ext == 4) { // mirror_h_complete
            Grid o = g;
            for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c)
                if (o.at(r, c) == bg && g.at(r, g.w - 1 - c) != bg) o.set(r, c, g.at(r, g.w - 1 - c));
            return o;
        } else if (ext == 5) { // mirror_v_complete
            Grid o = g;
            for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c)
                if (o.at(r, c) == bg && g.at(g.h - 1 - r, c) != bg) o.set(r, c, g.at(g.h - 1 - r, c));
            return o;
        } else if (ext == 6) { // hollow_interior
            Grid o = g;
            const int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
            for (int r = 1; r < g.h - 1; ++r) for (int c = 1; c < g.w - 1; ++c) {
                if (g.at(r, c) == bg) continue;
                bool all_fg = true;
                for (int d = 0; d < 4; ++d) if (g.at(r + dr[d], c + dc[d]) == bg) { all_fg = false; break; }
                if (all_fg) o.set(r, c, bg);
            }
            return o;
        } else if (ext == 7) { // recolor_fg_to_majority
            int cnt[10]{};
            for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c) cnt[g.at(r, c)]++;
            int maj_c = -1, maj_v = 0;
            for (int c = 0; c < 10; ++c) if (c != bg && cnt[c] > maj_v) { maj_v = cnt[c]; maj_c = c; }
            if (maj_c < 0) return g;
            Grid o = g;
            for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c)
                if (o.at(r, c) != bg) o.set(r, c, static_cast<uint8_t>(maj_c));
            return o;
        } else if (ext == 8) { // mirror_quad_2x2 (dihedral reflection tile)
            if (g.h * 2 > MAX_DIM || g.w * 2 > MAX_DIM) return g;
            Grid o; o.h = g.h * 2; o.w = g.w * 2; o.c.fill(bg);
            for (int r = 0; r < g.h; ++r) {
                for (int c = 0; c < g.w; ++c) {
                    uint8_t v = g.at(r, c);
                    o.set(r, c, v);
                    o.set(r, 2 * g.w - 1 - c, v);
                    o.set(2 * g.h - 1 - r, c, v);
                    o.set(2 * g.h - 1 - r, 2 * g.w - 1 - c, v);
                }
            }
            return o;
        } else if (ext == 9) { // tile_2x2
            if (g.h * 2 > MAX_DIM || g.w * 2 > MAX_DIM) return g;
            Grid o; o.h = g.h * 2; o.w = g.w * 2; o.c.fill(bg);
            for (int r = 0; r < g.h; ++r) {
                for (int c = 0; c < g.w; ++c) {
                    uint8_t v = g.at(r, c);
                    o.set(r, c, v);
                    o.set(r, c + g.w, v);
                    o.set(r + g.h, c, v);
                    o.set(r + g.h, c + g.w, v);
                }
            }
            return o;
        }
        return g;
    };
    const int AJ_OPS = OP_COUNT + 10;

    // AJ1: Per-task ARC-TSL wake-sleep depth-2 typed OE over Base + A_tau object/mirror/quad ops
    {
        auto hash_vec = [](const std::vector<Grid>& gs) -> uint64_t {
            uint64_t h = 14695981039346656037ULL;
            for (const auto& g : gs) { h ^= g.hash(); h *= 1099511628211ULL; }
            return h;
        };
        std::unordered_set<uint64_t> seen;
        seen.insert(hash_vec(task.tr_in));
        struct Node { std::vector<Grid> tr; int op1; };
        std::vector<Node> d1;
        for (int op1 = 0; op1 < AJ_OPS && !task.expired(); ++op1) {
            std::vector<Grid> cur;
            cur.reserve(task.n_tr);
            for (int i = 0; i < task.n_tr; ++i) cur.push_back(apply_ext_op(task.tr_in[i], op1));
            uint64_t h = hash_vec(cur);
            if (!seen.insert(h).second) continue;
            bool ok1 = true;
            for (int i = 0; i < task.n_tr; ++i) if (!(cur[i] == task.tr_out[i])) { ok1 = false; break; }
            if (ok1) {
                preds_out.clear();
                for (const auto& ti : task.te_in) preds_out.push_back(apply_ext_op(ti, op1));
                name_out = "AJ1:tsl_d1(" + std::to_string(op1) + ")";
                return true;
            }
            d1.push_back({std::move(cur), op1});
        }
        // Depth-2 composition focusing on object/symmetry/crop A_tau adapters (op1 >= OP_COUNT or op2 >= OP_COUNT or crop)
        int max_d1 = std::min((int)d1.size(), 28);
        for (int a = 0; a < max_d1 && !task.expired(); ++a) {
            for (int op2 = 0; op2 < AJ_OPS && !task.expired(); ++op2) {
                if (d1[a].op1 < OP_COUNT && op2 < OP_COUNT) continue; // pure OP_COUNT d2 covered earlier
                bool ok2 = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid g2 = apply_ext_op(d1[a].tr[i], op2);
                    if (!(g2 == task.tr_out[i])) { ok2 = false; break; }
                }
                if (ok2) {
                    preds_out.clear();
                    for (const auto& ti : task.te_in) {
                        preds_out.push_back(apply_ext_op(apply_ext_op(ti, d1[a].op1), op2));
                    }
                    record_a_tau_macro(d1[a].op1, op2);
                    name_out = "AJ1:tsl_d2(" + std::to_string(d1[a].op1) + "->" + std::to_string(op2) + ")";
                    return true;
                }
            }
        }
    }

    // AJ2 + AJ3: Object-Graph Relational Conditional Rewrite + sdmhans Color-Equivariance Check
    if (all_same_dims(task) && !task.expired()) {
        auto apply_obj_cond = [](const Grid& g, int conn8, int pred_id, int act_id, bool& non_vacuous, bool& changed_any) -> Grid {
            uint8_t bg = infer_bg(g);
            auto comps = extract_components(g, bg, conn8 != 0, true);
            if (comps.empty()) return g;
            int cnt[10]{};
            for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c) cnt[g.at(r, c)]++;
            int maj_c = -1, maj_v = 0, min_c = -1, min_v = 1e9;
            for (int c = 0; c < 10; ++c) {
                if (c == bg || cnt[c] == 0) continue;
                if (cnt[c] > maj_v) { maj_v = cnt[c]; maj_c = c; }
                if (cnt[c] < min_v) { min_v = cnt[c]; min_c = c; }
            }
            int max_area = 0, min_area = 1e9, max_ci = 0, min_ci = 0;
            int color_comp_cnt[10]{};
            for (int i = 0; i < (int)comps.size(); ++i) {
                int a = (int)comps[i].cells.size();
                if (a > max_area) { max_area = a; max_ci = i; }
                if (a < min_area) { min_area = a; min_ci = i; }
                if (comps[i].color < 10) color_comp_cnt[comps[i].color]++;
            }
            Grid o = g;
            int matched = 0, unmatched = 0;
            for (const auto& cp : comps) {
                int a = (int)cp.cells.size();
                int bh = cp.max_r - cp.min_r + 1, bw = cp.max_c - cp.min_c + 1;
                bool p = false;
                if (pred_id == 0) p = (a == 1);
                else if (pred_id == 1) p = (a > 1);
                else if (pred_id == 2) p = (a == max_area);
                else if (pred_id == 3) p = (a == min_area);
                else if (pred_id == 4) p = cp.touches_border;
                else if (pred_id == 5) p = !cp.touches_border;
                else if (pred_id == 6) p = (a == bh * bw);
                else if (pred_id == 7) p = (a != bh * bw);
                else if (pred_id == 8) p = (cp.color < 10 && color_comp_cnt[cp.color] == 1);
                else if (pred_id == 9) p = (bh == bw);
                if (p) {
                    matched++;
                    int tc = act_id;
                    if (act_id == 10) tc = (maj_c >= 0) ? maj_c : bg;
                    else if (act_id == 11) tc = (min_c >= 0) ? min_c : bg;
                    else if (act_id == 12) tc = comps[max_ci].color;
                    else if (act_id == 13) tc = comps[min_ci].color;
                    else if (act_id == 14) tc = bg; // explicit erase
                    if (tc >= 0 && tc < 10 && tc != cp.color) {
                        for (const auto& cell : cp.cells) {
                            o.set(cell.first, cell.second, static_cast<uint8_t>(tc));
                            changed_any = true;
                        }
                    }
                } else {
                    unmatched++;
                }
            }
            if (matched > 0 && unmatched > 0) non_vacuous = true;
            return o;
        };

        auto permute_grid = [](const Grid& g, const uint8_t perm[10]) -> Grid {
            Grid o; o.h = g.h; o.w = g.w;
            for (int r = 0; r < g.h; ++r)
                for (int c = 0; c < g.w; ++c) {
                    uint8_t v = g.at(r, c);
                    o.set(r, c, (v < 10) ? perm[v] : v);
                }
            return o;
        };

        // Collect colors appearing in tr_out[0] for action targets
        std::vector<int> acts = {10, 11, 12, 13, 14};
        {
            bool seen_c[10]{};
            for (int r = 0; r < task.tr_out[0].h; ++r)
                for (int c = 0; c < task.tr_out[0].w; ++c) {
                    uint8_t v = task.tr_out[0].at(r, c);
                    if (v < 10 && !seen_c[v]) { seen_c[v] = true; acts.push_back(v); }
                }
        }

        for (int conn8 = 0; conn8 <= 1 && !task.expired(); ++conn8) {
            for (int pred_id = 0; pred_id < 10 && !task.expired(); ++pred_id) {
                for (int act_id : acts) {
                    bool non_vac = false, ch_all = true, ok = true;
                    for (int i = 0; i < task.n_tr; ++i) {
                        bool ch = false;
                        Grid p = apply_obj_cond(task.tr_in[i], conn8, pred_id, act_id, non_vac, ch);
                        if (!ch) ch_all = false;
                        if (!(p == task.tr_out[i])) { ok = false; break; }
                    }
                    if (!ok || !ch_all || !non_vac) continue;

                    // AJ3: sdmhans independent second-run color-equivariance check for color-agnostic rules
                    if (act_id >= 10) {
                        uint8_t perm[10] = {0, 2, 3, 4, 5, 6, 7, 8, 9, 1};
                        bool eq_ok = true;
                        for (int i = 0; i < task.n_tr; ++i) {
                            bool nv2 = false, ch2 = false;
                            Grid pin = permute_grid(task.tr_in[i], perm);
                            Grid pout = permute_grid(task.tr_out[i], perm);
                            Grid pred2 = apply_obj_cond(pin, conn8, pred_id, act_id, nv2, ch2);
                            if (!(pred2 == pout)) { eq_ok = false; break; }
                        }
                        if (!eq_ok) continue;
                    }

                    preds_out.clear();
                    for (const auto& ti : task.te_in) {
                        bool nv_t = false, ch_t = false;
                        preds_out.push_back(apply_obj_cond(ti, conn8, pred_id, act_id, nv_t, ch_t));
                    }
                    name_out = "AJ2:obj_cond(c8=" + std::to_string(conn8) + ",p=" + std::to_string(pred_id) + ",a=" + std::to_string(act_id) + ")";
                    return true;
                }
            }
        }
    }

    // AJ4: General Masked Dihedral Symmetry Restoration (+ Optional Mask-BBox Crop)
    if (!task.expired()) {
        auto sym_partner = [](int r, int c, int H, int W, int sym_id) -> std::pair<int, int> {
            if (sym_id == 0) return {r, W - 1 - c};
            if (sym_id == 1) return {H - 1 - r, c};
            if (sym_id == 2) return {H - 1 - r, W - 1 - c};
            if (sym_id == 3 && H == W) return {c, r};
            if (sym_id == 4 && H == W) return {W - 1 - c, H - 1 - r};
            if (sym_id == 5 && H == W) return {c, H - 1 - r};
            if (sym_id == 6 && H == W) return {W - 1 - c, r};
            return {r, c};
        };
        auto find_mask_bbox = [](const Grid& g, uint8_t m, int& r0, int& r1, int& c0, int& c1) -> bool {
            r0 = g.h; r1 = -1; c0 = g.w; c1 = -1;
            int cnt = 0;
            for (int r = 0; r < g.h; ++r) {
                for (int c = 0; c < g.w; ++c) {
                    if (g.at(r, c) == m) {
                        r0 = std::min(r0, r); r1 = std::max(r1, r);
                        c0 = std::min(c0, c); c1 = std::max(c1, c);
                        cnt++;
                    }
                }
            }
            if (cnt == 0) return false;
            return cnt == (r1 - r0 + 1) * (c1 - c0 + 1);
        };
        auto restore_masked = [&](const Grid& g, uint8_t m, int crop_mode, Grid& out) -> bool {
            int r0, r1, c0, c1;
            if (!find_mask_bbox(g, m, r0, r1, c0, c1)) return false;
            int best_sym = -1;
            double best_score = -1.0;
            for (int sid = 0; sid < 7; ++sid) {
                if (sid >= 3 && g.h != g.w) continue;
                int tot = 0, eq = 0;
                for (int r = 0; r < g.h; ++r) {
                    for (int c = 0; c < g.w; ++c) {
                        if (g.at(r, c) == m) continue;
                        auto [pr, pc] = sym_partner(r, c, g.h, g.w, sid);
                        if (g.at(pr, pc) == m) continue;
                        tot++;
                        if (g.at(r, c) == g.at(pr, pc)) eq++;
                    }
                }
                if (tot >= 16) {
                    double sc = static_cast<double>(eq) / tot;
                    if (sc > best_score) { best_score = sc; best_sym = sid; }
                }
            }
            Grid full = g;
            bool filled = false;
            if (best_sym >= 0 && best_score >= 0.85) {
                filled = true;
                for (int r = r0; r <= r1 && filled; ++r) {
                    for (int c = c0; c <= c1; ++c) {
                        auto [pr, pc] = sym_partner(r, c, g.h, g.w, best_sym);
                        uint8_t v = g.at(pr, pc);
                        if (v == m) {
                            for (int sid2 = 0; sid2 < 7; ++sid2) {
                                if (sid2 >= 3 && g.h != g.w) continue;
                                auto [q2r, q2c] = sym_partner(r, c, g.h, g.w, sid2);
                                if (g.at(q2r, q2c) != m) { v = g.at(q2r, q2c); break; }
                            }
                        }
                        if (v == m) { filled = false; break; }
                        full.set(r, c, v);
                    }
                }
            }
            if (!filled) {
                // Exact Z_py x Z_px periodic lattice restoration fallback
                for (int py = 2; py <= std::min(15, g.h / 2) && !filled; ++py) {
                    for (int px = 2; px <= std::min(15, g.w / 2) && !filled; ++px) {
                        uint8_t tile[15][15];
                        bool has[15][15]{};
                        bool clash = false;
                        int unmasked_cnt = 0;
                        for (int r = 0; r < g.h && !clash; ++r) {
                            for (int c = 0; c < g.w; ++c) {
                                uint8_t v = g.at(r, c);
                                if (v == m) continue;
                                unmasked_cnt++;
                                int tr = r % py, tc = c % px;
                                if (!has[tr][tc]) { has[tr][tc] = true; tile[tr][tc] = v; }
                                else if (tile[tr][tc] != v) { clash = true; break; }
                            }
                        }
                        if (clash || unmasked_cnt < py * px * 2) continue;
                        bool all_cov = true;
                        for (int r = r0; r <= r1 && all_cov; ++r)
                            for (int c = c0; c <= c1; ++c)
                                if (!has[r % py][c % px]) { all_cov = false; break; }
                        if (!all_cov) continue;
                        for (int r = r0; r <= r1; ++r)
                            for (int c = c0; c <= c1; ++c)
                                full.set(r, c, tile[r % py][c % px]);
                        filled = true;
                    }
                }
            }
            if (!filled) return false;
            if (crop_mode == 0) {
                out = full;
            } else {
                out.h = r1 - r0 + 1;
                out.w = c1 - c0 + 1;
                for (int r = 0; r < out.h; ++r)
                    for (int c = 0; c < out.w; ++c)
                        out.set(r, c, full.at(r0 + r, c0 + c));
            }
            return true;
        };

        uint8_t bg0 = infer_bg(task.tr_in[0]);
        for (int crop_mode = 0; crop_mode <= 1 && !task.expired(); ++crop_mode) {
            for (uint8_t mc = 0; mc < 10; ++mc) {
                if (mc == bg0) continue;
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred;
                    if (!restore_masked(task.tr_in[i], mc, crop_mode, pred) || !(pred == task.tr_out[i])) {
                        ok = false; break;
                    }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& ti : task.te_in) {
                        Grid pred;
                        if (!restore_masked(ti, mc, crop_mode, pred)) return false;
                        preds_out.push_back(std::move(pred));
                    }
                    name_out = "AJ4:sym_mask_restore(mc=" + std::to_string(mc) + ",crop=" + std::to_string(crop_mode) + ")";
                    return true;
                }
            }
        }
    }

    return false;
}

// =========================================================================
// Family AK: Cross-Task Wake-Sleep A_tau Library Promotion (d_eff >= 3) +
//   Component Cardinality / Area-Rank Morphism (+ sdmhans Invariance)
// =========================================================================
struct ATauMacro {
    int op1;
    int op2;
    int hits;
};
static std::mutex g_a_tau_mu;
static std::vector<ATauMacro> g_a_tau_lib = {
    {OP_CROP_FG, OP_FILL_HOLES, 1},
    {OP_FILL_HOLES, OP_CROP_FG, 1},
    {OP_COUNT + 2, OP_COUNT + 8, 1}, // extract_largest_comp_crop -> mirror_quad_2x2
    {OP_COUNT + 2, OP_COUNT + 9, 1}, // extract_largest_comp_crop -> tile_2x2
    {OP_COUNT + 4, OP_COUNT + 5, 1}, // mirror_h_complete -> mirror_v_complete
    {OP_COUNT + 6, OP_FILL_HOLES, 1},
};

static void record_a_tau_macro(int op1, int op2) {
    std::lock_guard<std::mutex> lk(g_a_tau_mu);
    for (auto& m : g_a_tau_lib) {
        if (m.op1 == op1 && m.op2 == op2) { m.hits++; return; }
    }
    if ((int)g_a_tau_lib.size() < 24) g_a_tau_lib.push_back({op1, op2, 1});
}

static Grid apply_ak_op(const Grid& g, int op) {
    if (op < OP_COUNT) return apply_prim(g, op);
    int ext = op - OP_COUNT;
    uint8_t bg = infer_bg(g);
    if (ext == 0 || ext == 1) {
        auto comps = extract_components(g, bg, true, true);
        if (comps.empty()) return g;
        int idx = 0;
        for (int i = 1; i < (int)comps.size(); ++i)
            if ((ext == 0 && comps[i].cells.size() > comps[idx].cells.size()) ||
                (ext == 1 && comps[i].cells.size() < comps[idx].cells.size())) idx = i;
        Grid o; o.h = g.h; o.w = g.w; o.c.fill(bg);
        for (const auto& cell : comps[idx].cells) o.set(cell.first, cell.second, g.at(cell.first, cell.second));
        return o;
    } else if (ext == 2 || ext == 3) {
        auto comps = extract_components(g, bg, true, true);
        if (comps.empty()) return g;
        int idx = 0;
        for (int i = 1; i < (int)comps.size(); ++i)
            if ((ext == 2 && comps[i].cells.size() > comps[idx].cells.size()) ||
                (ext == 3 && comps[i].cells.size() < comps[idx].cells.size())) idx = i;
        int ties = 0;
        for (int i = 0; i < (int)comps.size(); ++i)
            if (comps[i].cells.size() == comps[idx].cells.size()) ties++;
        if (ties > 1 && comps.size() > 1) return g;
        const auto& cp = comps[idx];
        Grid o; o.h = cp.max_r - cp.min_r + 1; o.w = cp.max_c - cp.min_c + 1; o.c.fill(bg);
        for (const auto& cell : cp.cells) o.set(cell.first - cp.min_r, cell.second - cp.min_c, g.at(cell.first, cell.second));
        return o;
    } else if (ext == 4) {
        Grid o = g;
        for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c)
            if (o.at(r, c) == bg && g.at(r, g.w - 1 - c) != bg) o.set(r, c, g.at(r, g.w - 1 - c));
        return o;
    } else if (ext == 5) {
        Grid o = g;
        for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c)
            if (o.at(r, c) == bg && g.at(g.h - 1 - r, c) != bg) o.set(r, c, g.at(g.h - 1 - r, c));
        return o;
    } else if (ext == 6) {
        Grid o = g;
        const int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
        for (int r = 1; r < g.h - 1; ++r) for (int c = 1; c < g.w - 1; ++c) {
            if (g.at(r, c) == bg) continue;
            bool all_fg = true;
            for (int d = 0; d < 4; ++d) if (g.at(r + dr[d], c + dc[d]) == bg) { all_fg = false; break; }
            if (all_fg) o.set(r, c, bg);
        }
        return o;
    } else if (ext == 7) {
        int cnt[10]{};
        for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c) cnt[g.at(r, c)]++;
        int maj_c = -1, maj_v = 0;
        for (int c = 0; c < 10; ++c) if (c != bg && cnt[c] > maj_v) { maj_v = cnt[c]; maj_c = c; }
        if (maj_c < 0) return g;
        Grid o = g;
        for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c)
            if (o.at(r, c) != bg) o.set(r, c, static_cast<uint8_t>(maj_c));
        return o;
    } else if (ext == 8 || ext == 9) {
        if (g.h * 2 > MAX_DIM || g.w * 2 > MAX_DIM) return g;
        Grid o; o.h = g.h * 2; o.w = g.w * 2; o.c.fill(bg);
        for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c) {
            uint8_t v = g.at(r, c);
            if (ext == 8) {
                o.set(r, c, v); o.set(r, 2 * g.w - 1 - c, v);
                o.set(2 * g.h - 1 - r, c, v); o.set(2 * g.h - 1 - r, 2 * g.w - 1 - c, v);
            } else {
                o.set(r, c, v); o.set(r, c + g.w, v);
                o.set(r + g.h, c, v); o.set(r + g.h, c + g.w, v);
            }
        }
        return o;
    }
    return g;
}

static bool try_wake_sleep_a_tau_and_count_recolor(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;
    const int AK_OPS = OP_COUNT + 10;

    // AK1: Apply Wake-Sleep A_tau macros composed with depth-1 op3 (effective depth 3 in O(1) search!)
    std::vector<ATauMacro> snapshot;
    {
        std::lock_guard<std::mutex> lk(g_a_tau_mu);
        snapshot = g_a_tau_lib;
    }
    std::sort(snapshot.begin(), snapshot.end(), [](const ATauMacro& a, const ATauMacro& b) { return a.hits > b.hits; });

    for (const auto& m : snapshot) {
        if (task.expired()) break;
        std::vector<Grid> mid;
        mid.reserve(task.n_tr);
        bool eq_m = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid gm = apply_ak_op(apply_ak_op(task.tr_in[i], m.op1), m.op2);
            if (!(gm == task.tr_out[i])) eq_m = false;
            mid.push_back(std::move(gm));
        }
        if (eq_m) {
            preds_out.clear();
            for (const auto& ti : task.te_in) preds_out.push_back(apply_ak_op(apply_ak_op(ti, m.op1), m.op2));
            record_a_tau_macro(m.op1, m.op2);
            name_out = "AK1:atau_d2(" + std::to_string(m.op1) + "->" + std::to_string(m.op2) + ")";
            return true;
        }
        for (int op3 = 0; op3 < AK_OPS && !task.expired(); ++op3) {
            if (op3 == m.op2) continue;
            bool ok3 = true, non_deg = false;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid g3 = apply_ak_op(mid[i], op3);
                if (!(g3 == task.tr_out[i])) { ok3 = false; break; }
                if (!(mid[i] == task.tr_in[i]) && !(g3 == mid[i])) non_deg = true;
            }
            if (!ok3 || !non_deg) continue;
            // sdmhans color-permutation equivariance check
            uint8_t perm[10] = {0, 2, 3, 4, 5, 6, 7, 8, 9, 1};
            bool eq_ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid pin; pin.h = task.tr_in[i].h; pin.w = task.tr_in[i].w;
                Grid pout; pout.h = task.tr_out[i].h; pout.w = task.tr_out[i].w;
                for (int r = 0; r < pin.h; ++r) for (int c = 0; c < pin.w; ++c) {
                    uint8_t v = task.tr_in[i].at(r, c); pin.set(r, c, v < 10 ? perm[v] : v);
                }
                for (int r = 0; r < pout.h; ++r) for (int c = 0; c < pout.w; ++c) {
                    uint8_t v = task.tr_out[i].at(r, c); pout.set(r, c, v < 10 ? perm[v] : v);
                }
                Grid gp = apply_ak_op(apply_ak_op(apply_ak_op(pin, m.op1), m.op2), op3);
                if (!(gp == pout)) { eq_ok = false; break; }
            }
            if (!eq_ok) continue;
            if (ok3) {
                preds_out.clear();
                for (const auto& ti : task.te_in) {
                    preds_out.push_back(apply_ak_op(apply_ak_op(apply_ak_op(ti, m.op1), m.op2), op3));
                }
                record_a_tau_macro(m.op1, m.op2);
                name_out = "AK1:atau_d3(" + std::to_string(m.op1) + "->" + std::to_string(m.op2) + "->" + std::to_string(op3) + ")";
                return true;
            }
        }
    }

    // AK2: Component Cardinality / Exact Pixel-Area Recolor (+ sdmhans color-permutation equivariance check)
    if (all_same_dims(task) && !task.expired()) {
        for (int conn8 = 0; conn8 <= 1 && !task.expired(); ++conn8) {
            for (int mode = 0; mode <= 1 && !task.expired(); ++mode) {
                // mode=0: recolor each component to min(9, area); mode=1: recolor by 1-based area rank (1..k)
                auto apply_card = [&](const Grid& g, bool& changed) -> Grid {
                    uint8_t bg = infer_bg(g);
                    auto comps = extract_components(g, bg, conn8 != 0, true);
                    if (comps.size() < 2) return g;
                    std::vector<int> areas;
                    for (const auto& cp : comps) areas.push_back((int)cp.cells.size());
                    std::sort(areas.begin(), areas.end());
                    areas.erase(std::unique(areas.begin(), areas.end()), areas.end());
                    Grid o = g;
                    for (const auto& cp : comps) {
                        int a = (int)cp.cells.size();
                        int nc = a;
                        if (mode == 1) {
                            auto it = std::lower_bound(areas.begin(), areas.end(), a);
                            nc = 1 + (int)(it - areas.begin());
                        }
                        if (nc < 1) nc = 1;
                        if (nc > 9) nc = 9;
                        if (nc != cp.color) changed = true;
                        for (const auto& cell : cp.cells) o.set(cell.first, cell.second, static_cast<uint8_t>(nc));
                    }
                    return o;
                };
                bool ok = true, any_ch = false;
                for (int i = 0; i < task.n_tr; ++i) {
                    bool ch = false;
                    Grid pred = apply_card(task.tr_in[i], ch);
                    if (ch) any_ch = true;
                    if (!(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok && any_ch) {
                    // Output colors are fixed cardinality constants, so check input color permutation invariance -> identical output
                    uint8_t perm[10] = {0, 2, 3, 4, 5, 6, 7, 8, 9, 1};
                    bool inv_ok = true;
                    for (int i = 0; i < task.n_tr; ++i) {
                        Grid pin; pin.h = task.tr_in[i].h; pin.w = task.tr_in[i].w;
                        for (int r = 0; r < pin.h; ++r)
                            for (int c = 0; c < pin.w; ++c) {
                                uint8_t v = task.tr_in[i].at(r, c);
                                pin.set(r, c, v < 10 ? perm[v] : v);
                            }
                        bool ch2 = false;
                        if (!(apply_card(pin, ch2) == task.tr_out[i])) { inv_ok = false; break; }
                    }
                    if (!inv_ok) continue;
                    preds_out.clear();
                    for (const auto& ti : task.te_in) {
                        bool ch_t = false;
                        preds_out.push_back(apply_card(ti, ch_t));
                    }
                    name_out = "AK2:card_recolor(c8=" + std::to_string(conn8) + ",m=" + std::to_string(mode) + ")";
                    return true;
                }
            }
        }
    }

    return false;
}

// =========================================================================
// Family AL: Component Birth / Death / Template-Stamp & Frame-Fill Rules
//   Targets ARC-AGI-2 component-count-changing tasks (109/120 eval class)
//   with strict non-degeneracy + sdmhans color-permutation equivariance.
// =========================================================================
static bool check_sdmhans_equiv(const Task& task, const std::function<Grid(const Grid&)>& fn) {
    uint8_t perm[10] = {0, 2, 3, 4, 5, 6, 7, 8, 9, 1};
    for (int i = 0; i < task.n_tr; ++i) {
        Grid pin; pin.h = task.tr_in[i].h; pin.w = task.tr_in[i].w;
        Grid pout; pout.h = task.tr_out[i].h; pout.w = task.tr_out[i].w;
        for (int r = 0; r < pin.h; ++r)
            for (int c = 0; c < pin.w; ++c) {
                uint8_t v = task.tr_in[i].at(r, c);
                pin.set(r, c, v < 10 ? perm[v] : v);
            }
        for (int r = 0; r < pout.h; ++r)
            for (int c = 0; c < pout.w; ++c) {
                uint8_t v = task.tr_out[i].at(r, c);
                pout.set(r, c, v < 10 ? perm[v] : v);
            }
        if (!(fn(pin) == pout)) return false;
    }
    return true;
}

static bool try_component_birth_death_rules(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || !all_same_dims(task) || task.expired()) return false;

    // AL1: Multi-cell template stamped onto 1-cell markers (creates new multi-cell components)
    for (int recolor_to_marker = 0; recolor_to_marker <= 1 && !task.expired(); ++recolor_to_marker) {
        for (int erase_tpl = 0; erase_tpl <= 1 && !task.expired(); ++erase_tpl) {
            auto apply_al1 = [&](const Grid& g) -> Grid {
                uint8_t bg = infer_bg(g);
                auto comps = extract_components(g, bg, true, false);
                if (comps.size() < 2) return g;
                int tpl_idx = -1;
                int max_area = 1;
                std::vector<int> markers;
                for (int i = 0; i < (int)comps.size(); ++i) {
                    int a = (int)comps[i].cells.size();
                    if (a > max_area) { max_area = a; tpl_idx = i; }
                    if (a == 1) markers.push_back(i);
                }
                if (tpl_idx < 0 || markers.empty()) return g;
                const auto& tpl = comps[tpl_idx];
                int th = tpl.max_r - tpl.min_r + 1;
                int tw = tpl.max_c - tpl.min_c + 1;
                int cr = th / 2, cc = tw / 2;
                Grid o = g;
                if (erase_tpl) {
                    for (const auto& cell : tpl.cells) o.set(cell.first, cell.second, bg);
                }
                for (int mi : markers) {
                    const auto& mk = comps[mi];
                    if (mi == tpl_idx) continue;
                    int mr = mk.cells[0].first;
                    int mc = mk.cells[0].second;
                    uint8_t mcol = g.at(mr, mc);
                    for (const auto& cell : tpl.cells) {
                        int dr = cell.first - tpl.min_r - cr;
                        int dc = cell.second - tpl.min_c - cc;
                        int nr = mr + dr, nc = mc + dc;
                        if (nr >= 0 && nr < o.h && nc >= 0 && nc < o.w) {
                            uint8_t tc = recolor_to_marker ? mcol : g.at(cell.first, cell.second);
                            o.set(nr, nc, tc);
                        }
                    }
                }
                return o;
            };
            bool ok = true, any_ch = false;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid pred = apply_al1(task.tr_in[i]);
                if (!(pred == task.tr_in[i])) any_ch = true;
                if (!(pred == task.tr_out[i])) { ok = false; break; }
            }
            if (ok && any_ch && check_sdmhans_equiv(task, apply_al1)) {
                preds_out.clear();
                for (const auto& ti : task.te_in) preds_out.push_back(apply_al1(ti));
                name_out = "AL1:marker_template_stamp(recol=" + std::to_string(recolor_to_marker) + ",erase=" + std::to_string(erase_tpl) + ")";
                return true;
            }
        }
    }

    // AL2: Enclosed Cavity Birth Fill (flood enclosed interior of closed frames with interior seed color or frame color)
    for (int seed_mode = 0; seed_mode <= 1 && !task.expired(); ++seed_mode) {
        auto apply_al2 = [&](const Grid& g) -> Grid {
            uint8_t bg = infer_bg(g);
            // BFS from all border bg cells
            std::array<uint8_t, MAX_CELLS> ext{};
            std::vector<std::pair<int, int>> q;
            q.reserve(64);
            for (int r = 0; r < g.h; ++r) {
                for (int c = 0; c < g.w; ++c) {
                    if ((r == 0 || r == g.h - 1 || c == 0 || c == g.w - 1) && g.at(r, c) == bg && !ext[r * g.w + c]) {
                        ext[r * g.w + c] = 1;
                        q.push_back({r, c});
                    }
                }
            }
            const int dr[4] = {-1, 1, 0, 0}, dc[4] = {0, 0, -1, 1};
            size_t head = 0;
            while (head < q.size()) {
                auto [r, c] = q[head++];
                for (int d = 0; d < 4; ++d) {
                    int nr = r + dr[d], nc = c + dc[d];
                    if (nr >= 0 && nr < g.h && nc >= 0 && nc < g.w && !ext[nr * g.w + nc] && g.at(nr, nc) == bg) {
                        ext[nr * g.w + nc] = 1;
                        q.push_back({nr, nc});
                    }
                }
            }
            Grid o = g;
            // Group enclosed bg regions and fill with surrounding frame color (seed_mode=0) or enclosed seed color (seed_mode=1)
            std::array<uint8_t, MAX_CELLS> vis{};
            for (int r = 0; r < g.h; ++r) {
                for (int c = 0; c < g.w; ++c) {
                    int idx = r * g.w + c;
                    if (g.at(r, c) != bg || ext[idx] || vis[idx]) continue;
                    std::vector<std::pair<int, int>> reg;
                    std::vector<std::pair<int, int>> bfs{{r, c}};
                    vis[idx] = 1;
                    int bcnt[10]{};
                    uint8_t seed_col = bg;
                    int seed_hits = 0;
                    size_t bh = 0;
                    while (bh < bfs.size()) {
                        auto [cr, cc] = bfs[bh++];
                        reg.push_back({cr, cc});
                        for (int d = 0; d < 4; ++d) {
                            int nr = cr + dr[d], nc = cc + dc[d];
                            if (nr < 0 || nr >= g.h || nc < 0 || nc >= g.w) continue;
                            uint8_t nv = g.at(nr, nc);
                            if (nv == bg && !ext[nr * g.w + nc] && !vis[nr * g.w + nc]) {
                                vis[nr * g.w + nc] = 1;
                                bfs.push_back({nr, nc});
                            } else if (nv != bg) {
                                bcnt[nv]++;
                            }
                        }
                    }
                    // Find dominant boundary color; also check if there is an interior non-boundary isolated seed
                    int best_b = -1, best_bc = 0;
                    for (int k = 0; k < 10; ++k) if (bcnt[k] > best_bc) { best_bc = bcnt[k]; best_b = k; }
                    if (seed_mode == 1) {
                        for (int k = 0; k < 10; ++k) {
                            if (k != bg && k != best_b && bcnt[k] > 0 && bcnt[k] <= 4) {
                                seed_col = static_cast<uint8_t>(k);
                                seed_hits++;
                            }
                        }
                    }
                    uint8_t fill_col = (seed_mode == 1 && seed_hits == 1) ? seed_col : (best_b >= 0 ? static_cast<uint8_t>(best_b) : bg);
                    if (fill_col != bg) {
                        for (auto [rr, cc2] : reg) o.set(rr, cc2, fill_col);
                    }
                }
            }
            return o;
        };
        bool ok = true, any_ch = false;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid pred = apply_al2(task.tr_in[i]);
            if (!(pred == task.tr_in[i])) any_ch = true;
            if (!(pred == task.tr_out[i])) { ok = false; break; }
        }
        if (ok && any_ch && check_sdmhans_equiv(task, apply_al2)) {
            preds_out.clear();
            for (const auto& ti : task.te_in) preds_out.push_back(apply_al2(ti));
            name_out = "AL2:enclosed_cavity_birth(seed=" + std::to_string(seed_mode) + ")";
            return true;
        }
    }

    // AL3: Same-color axis-aligned pair bridging (clean bg span between matching cells)
    for (int include_diag = 0; include_diag <= 1 && !task.expired(); ++include_diag) {
        auto apply_al3 = [&](const Grid& g) -> Grid {
            uint8_t bg = infer_bg(g);
            Grid o = g;
            std::vector<std::tuple<int, int, uint8_t>> pts;
            for (int r = 0; r < g.h; ++r)
                for (int c = 0; c < g.w; ++c)
                    if (g.at(r, c) != bg) pts.push_back({r, c, g.at(r, c)});
            if (pts.size() > 64) return g;
            for (size_t i = 0; i < pts.size(); ++i) {
                auto [r1, c1, col1] = pts[i];
                for (size_t j = i + 1; j < pts.size(); ++j) {
                    auto [r2, c2, col2] = pts[j];
                    if (col1 != col2) continue;
                    int dr = (r2 > r1) ? 1 : (r2 < r1 ? -1 : 0);
                    int dc = (c2 > c1) ? 1 : (c2 < c1 ? -1 : 0);
                    bool axis = (r1 == r2 || c1 == c2);
                    bool diag = (std::abs(r2 - r1) == std::abs(c2 - c1));
                    if (!axis && (!include_diag || !diag)) continue;
                    int steps = std::max(std::abs(r2 - r1), std::abs(c2 - c1));
                    if (steps < 2) continue;
                    bool clean_bg = true;
                    for (int s = 1; s < steps; ++s) {
                        if (g.at(r1 + s * dr, c1 + s * dc) != bg) { clean_bg = false; break; }
                    }
                    if (!clean_bg) continue;
                    for (int s = 1; s < steps; ++s) o.set(r1 + s * dr, c1 + s * dc, col1);
                }
            }
            return o;
        };
        bool ok = true, any_ch = false;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid pred = apply_al3(task.tr_in[i]);
            if (!(pred == task.tr_in[i])) any_ch = true;
            if (!(pred == task.tr_out[i])) { ok = false; break; }
        }
        if (ok && any_ch && check_sdmhans_equiv(task, apply_al3)) {
            preds_out.clear();
            for (const auto& ti : task.te_in) preds_out.push_back(apply_al3(ti));
            name_out = "AL3:same_color_bridge_birth(diag=" + std::to_string(include_diag) + ")";
            return true;
        }
    }

    return false;
}

// =========================================================================
// Family AM: Object-Wise Combinators (map_each_object) & Decoupled
//   Linear-Time Functional Color Morphism Induction (getplacedoff-ops)
// =========================================================================
static Grid apply_local_obj_op(const Grid& g, const Component& cp, int obj_op, uint8_t bg) {
    int ch = cp.max_r - cp.min_r + 1;
    int cw = cp.max_c - cp.min_c + 1;
    if (ch <= 0 || cw <= 0) return g;
    Grid sub;
    sub.h = ch; sub.w = cw; sub.c.fill(bg);
    for (const auto& cell : cp.cells) {
        sub.set(cell.first - cp.min_r, cell.second - cp.min_c, g.at(cell.first, cell.second));
    }
    Grid t = sub;
    if (obj_op == 0 && ch == cw) { // rot90_cw
        for (int r = 0; r < ch; ++r)
            for (int c = 0; c < cw; ++c) t.set(c, ch - 1 - r, sub.at(r, c));
    } else if (obj_op == 1) { // rot180
        for (int r = 0; r < ch; ++r)
            for (int c = 0; c < cw; ++c) t.set(ch - 1 - r, cw - 1 - c, sub.at(r, c));
    } else if (obj_op == 2 && ch == cw) { // rot270_cw
        for (int r = 0; r < ch; ++r)
            for (int c = 0; c < cw; ++c) t.set(cw - 1 - c, r, sub.at(r, c));
    } else if (obj_op == 3) { // flip_h
        for (int r = 0; r < ch; ++r)
            for (int c = 0; c < cw; ++c) t.set(r, cw - 1 - c, sub.at(r, c));
    } else if (obj_op == 4) { // flip_v
        for (int r = 0; r < ch; ++r)
            for (int c = 0; c < cw; ++c) t.set(ch - 1 - r, c, sub.at(r, c));
    } else if (obj_op == 5) { // fill_bbox with dominant fg color of component
        uint8_t mc = cp.color;
        if (mc == bg) {
            int cnt[10]{}, best = 0;
            for (const auto& cell : cp.cells) cnt[g.at(cell.first, cell.second) & 15]++;
            for (int k = 0; k < 10; ++k) if (k != bg && cnt[k] > best) { best = cnt[k]; mc = static_cast<uint8_t>(k); }
        }
        t.c.fill(mc);
    } else if (obj_op == 6) { // hollow_interior
        for (int r = 1; r < ch - 1; ++r)
            for (int c = 1; c < cw - 1; ++c)
                if (sub.at(r - 1, c) != bg && sub.at(r + 1, c) != bg &&
                    sub.at(r, c - 1) != bg && sub.at(r, c + 1) != bg)
                    t.set(r, c, bg);
    } else if (obj_op == 7) { // mirror_h_complete_in_bbox
        for (int r = 0; r < ch; ++r)
            for (int c = 0; c < cw; ++c)
                if (t.at(r, c) == bg && sub.at(r, cw - 1 - c) != bg)
                    t.set(r, c, sub.at(r, cw - 1 - c));
    } else if (obj_op == 8) { // mirror_v_complete_in_bbox
        for (int r = 0; r < ch; ++r)
            for (int c = 0; c < cw; ++c)
                if (t.at(r, c) == bg && sub.at(ch - 1 - r, c) != bg)
                    t.set(r, c, sub.at(ch - 1 - r, c));
    } else {
        return g;
    }

    Grid o = g;
    for (const auto& cell : cp.cells) o.set(cell.first, cell.second, bg);
    for (int r = 0; r < ch; ++r) {
        for (int c = 0; c < cw; ++c) {
            uint8_t v = t.at(r, c);
            if (v != bg) o.set(cp.min_r + r, cp.min_c + c, v);
        }
    }
    return o;
}

static bool induce_color_morphism_on_pairs(
    const std::vector<Grid>& lhs,
    const std::vector<Grid>& rhs,
    std::array<int, 10>& cmap_out
) {
    cmap_out.fill(-1);
    if (lhs.size() != rhs.size() || lhs.empty()) return false;
    bool any_mapped = false;
    for (size_t i = 0; i < lhs.size(); ++i) {
        if (lhs[i].h != rhs[i].h || lhs[i].w != rhs[i].w) return false;
        int n = lhs[i].h * lhs[i].w;
        for (int idx = 0; idx < n; ++idx) {
            uint8_t a = lhs[i].c[idx], b = rhs[i].c[idx];
            if (a >= 10 || b >= 10) return false;
            if (cmap_out[a] == -1) {
                cmap_out[a] = b;
                any_mapped = true;
            } else if (cmap_out[a] != b) {
                return false;
            }
        }
    }
    return any_mapped;
}

static bool apply_color_morphism(const Grid& g, const std::array<int, 10>& cmap, Grid& out) {
    out = g;
    int n = g.h * g.w;
    for (int idx = 0; idx < n; ++idx) {
        uint8_t a = g.c[idx];
        if (a >= 10 || cmap[a] < 0) return false;
        out.c[idx] = static_cast<uint8_t>(cmap[a]);
    }
    return true;
}

static bool try_object_combinator_and_color_morphism(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;

    // AM1: map_each_object(sel, obj_op) over components (same-dim tasks, pre-extracted once per conn8)
    if (all_same_dims(task)) {
        for (int conn8 = 0; conn8 <= 1 && !task.expired(); ++conn8) {
            std::vector<uint8_t> tr_bgs(task.n_tr);
            std::vector<std::vector<Component>> tr_comps(task.n_tr);
            for (int i = 0; i < task.n_tr; ++i) {
                tr_bgs[i] = infer_bg(task.tr_in[i]);
                tr_comps[i] = extract_components(task.tr_in[i], tr_bgs[i], conn8 != 0, false);
            }
            for (int sel = 0; sel <= 3 && !task.expired(); ++sel) {
                for (int obj_op = 0; obj_op <= 8 && !task.expired(); ++obj_op) {
                    auto apply_am1_cached = [&](const Grid& g, uint8_t bg, const std::vector<Component>& comps) -> Grid {
                        if (comps.empty()) return g;
                        size_t max_a = 0, min_a = 999999;
                        for (const auto& cp : comps) {
                            max_a = std::max(max_a, cp.cells.size());
                            min_a = std::min(min_a, cp.cells.size());
                        }
                        Grid cur = g;
                        for (const auto& cp : comps) {
                            if (cp.cells.size() <= 1) continue;
                            if (sel == 1 && cp.cells.size() != max_a) continue;
                            if (sel == 2 && cp.cells.size() != min_a) continue;
                            if (sel == 3 && (cp.max_r - cp.min_r) == (cp.max_c - cp.min_c)) continue;
                            cur = apply_local_obj_op(cur, cp, obj_op, bg);
                        }
                        return cur;
                    };
                    bool ok = true, any_ch = false;
                    for (int i = 0; i < task.n_tr; ++i) {
                        Grid pred = apply_am1_cached(task.tr_in[i], tr_bgs[i], tr_comps[i]);
                        if (!(pred == task.tr_in[i])) any_ch = true;
                        if (!(pred == task.tr_out[i])) { ok = false; break; }
                    }
                    if (!ok || !any_ch) continue;
                    auto apply_am1_fresh = [&](const Grid& g) -> Grid {
                        uint8_t bg = infer_bg(g);
                        return apply_am1_cached(g, bg, extract_components(g, bg, conn8 != 0, false));
                    };
                    if (check_sdmhans_equiv(task, apply_am1_fresh)) {
                        preds_out.clear();
                        for (const auto& ti : task.te_in) preds_out.push_back(apply_am1_fresh(ti));
                        name_out = "AM1:map_each_object(c8=" + std::to_string(conn8) + ",sel=" + std::to_string(sel) + ",op=" + std::to_string(obj_op) + ")";
                        return true;
                    }
                }
            }
        }
    }

    // AM2: Spatial Depth-1 Transform + Decoupled Functional Color Morphism (getplacedoff-ops)
    for (int op = 0; op < OP_COUNT && !task.expired(); ++op) {
        std::vector<Grid> mid;
        mid.reserve(task.n_tr);
        bool dims_ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid m = apply_prim(task.tr_in[i], op);
            if (m.h != task.tr_out[i].h || m.w != task.tr_out[i].w) { dims_ok = false; break; }
            mid.push_back(std::move(m));
        }
        if (!dims_ok) continue;
        std::array<int, 10> cmap{};
        if (!induce_color_morphism_on_pairs(mid, task.tr_out, cmap)) continue;
        // Require non-trivial color remap AND non-identity spatial+color transform
        bool has_remap = false, non_deg = false;
        for (int k = 0; k < 10; ++k) if (cmap[k] >= 0 && cmap[k] != k) has_remap = true;
        if (!has_remap) continue;
        for (int i = 0; i < task.n_tr; ++i) {
            if (!(mid[i] == task.tr_in[i]) && !(task.tr_out[i] == task.tr_in[i])) non_deg = true;
        }
        if (!non_deg && op == OP_CROP_FG) continue;
        // Verify every test input pixel color after op is covered by cmap (no unseen colors)
        preds_out.clear();
        bool test_ok = true;
        for (const auto& ti : task.te_in) {
            Grid mt = apply_prim(ti, op);
            Grid pred;
            if (!apply_color_morphism(mt, cmap, pred)) { test_ok = false; break; }
            preds_out.push_back(std::move(pred));
        }
        if (test_ok) {
            name_out = "AM2:spatial_plus_color_morphism(op=" + std::to_string(op) + ")";
            return true;
        }
    }

    return false;
}

// =========================================================================
// Family AN: Multi-Panel (K >= 2) Consensus, Parity & Gap-Split Algebra
// =========================================================================
static bool split_uniform_panels_v2(const Grid& g, bool allow_bg_div, int target_h, int target_w, std::vector<Grid>& panels) {
    panels.clear();
    uint8_t bg = infer_bg(g);
    for (int dc = -1; dc < 10; ++dc) {
        if (dc >= 0 && !allow_bg_div && dc == bg) continue;
        std::vector<int> r_divs, c_divs;
        for (int r = 0; r < g.h; ++r) {
            uint8_t v = g.at(r, 0);
            if (dc >= 0 ? (v != dc) : (!allow_bg_div && v == bg)) continue;
            bool ok = true;
            for (int c = 1; c < g.w; ++c) if (g.at(r, c) != v) { ok = false; break; }
            if (ok) r_divs.push_back(r);
        }
        for (int c = 0; c < g.w; ++c) {
            uint8_t v = g.at(0, c);
            if (dc >= 0 ? (v != dc) : (!allow_bg_div && v == bg)) continue;
            bool ok = true;
            for (int r = 1; r < g.h; ++r) if (g.at(r, c) != v) { ok = false; break; }
            if (ok) c_divs.push_back(c);
        }
        if (r_divs.empty() && c_divs.empty()) continue;
        std::vector<std::pair<int, int>> r_segs, c_segs;
        int prev = 0;
        for (int rd : r_divs) { if (rd > prev) r_segs.push_back({prev, rd}); prev = rd + 1; }
        if (prev < g.h) r_segs.push_back({prev, g.h});
        prev = 0;
        for (int cd : c_divs) { if (cd > prev) c_segs.push_back({prev, cd}); prev = cd + 1; }
        if (prev < g.w) c_segs.push_back({prev, g.w});
        if (r_segs.size() * c_segs.size() < 2) continue;
        int ph = r_segs[0].second - r_segs[0].first;
        int pw = c_segs[0].second - c_segs[0].first;
        if (ph <= 0 || pw <= 0) continue;
        if (target_h > 0 && ph != target_h) continue;
        if (target_w > 0 && pw != target_w) continue;
        bool eq = true;
        for (auto [r0, r1] : r_segs) if (r1 - r0 != ph) { eq = false; break; }
        for (auto [c0, c1] : c_segs) if (c1 - c0 != pw) { eq = false; break; }
        if (!eq) continue;
        for (auto [r0, r1] : r_segs) {
            for (auto [c0, c1] : c_segs) {
                Grid p{ph, pw};
                for (int rr = 0; rr < ph; ++rr)
                    for (int cc = 0; cc < pw; ++cc)
                        p.set(rr, cc, g.at(r0 + rr, c0 + cc));
                panels.push_back(std::move(p));
            }
        }
        return true;
    }
    return false;
}

static bool try_multipanel_consensus_algebra(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;

    for (int bg_div = 0; bg_div <= 1 && !task.expired(); ++bg_div) {
        std::vector<std::vector<Grid>> tr_ps(task.n_tr);
        bool split_ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            if (!split_uniform_panels_v2(task.tr_in[i], bg_div != 0, task.tr_out[i].h, task.tr_out[i].w, tr_ps[i])) {
                split_ok = false; break;
            }
        }
        if (!split_ok) continue;

        // Pre-split test grids using panel dims matching their train counterparts if constant, else free
        int const_h = tr_ps[0][0].h, const_w = tr_ps[0][0].w;
        for (int i = 1; i < task.n_tr; ++i) {
            if (tr_ps[i][0].h != const_h) const_h = -1;
            if (tr_ps[i][0].w != const_w) const_w = -1;
        }
        std::vector<std::vector<Grid>> te_ps(task.te_in.size());
        bool te_split_ok = true;
        for (size_t i = 0; i < task.te_in.size(); ++i) {
            if (!split_uniform_panels_v2(task.te_in[i], bg_div != 0, const_h, const_w, te_ps[i])) {
                te_split_ok = false; break;
            }
        }
        if (!te_split_ok) continue;

        // Collect candidate output foreground colors across train outputs
        uint8_t bg_out = infer_bg(task.tr_out[0]);
        std::vector<int> fg_cols = {-1, -2}; // -1 = mode color across active panels, -2 = first active panel color
        bool seen_col[10]{};
        for (int i = 0; i < task.n_tr; ++i)
            for (int idx = 0; idx < task.tr_out[i].h * task.tr_out[i].w; ++idx) {
                uint8_t v = task.tr_out[i].c[idx];
                if (v < 10 && v != bg_out && !seen_col[v]) { seen_col[v] = true; fg_cols.push_back(v); }
            }

        // Rules: 0=cnt>=2, 1=cnt>=ceil(K/2), 2=cnt==K, 3=cnt==K-1, 4=cnt==1(XOR), 5=cnt%2==1(parity), 6=cnt>=1(OR), 7=same_color_mode_ge2
        for (int rule = 0; rule <= 7 && !task.expired(); ++rule) {
            for (int col_mode : fg_cols) {
                if (rule == 7 && col_mode >= 0) continue;
                auto eval_panels = [&](const std::vector<Grid>& ps, uint8_t bg_p) -> Grid {
                    int K = static_cast<int>(ps.size());
                    int ph = ps[0].h, pw = ps[0].w;
                    Grid out{ph, pw};
                    out.c.fill(bg_p);
                    for (int r = 0; r < ph; ++r) {
                        for (int c = 0; c < pw; ++c) {
                            int act_cnt = 0;
                            int hist[10]{};
                            uint8_t first_c = bg_p;
                            for (int k = 0; k < K; ++k) {
                                uint8_t v = ps[k].at(r, c);
                                if (v != bg_p) {
                                    if (act_cnt == 0) first_c = v;
                                    act_cnt++;
                                    if (v < 10) hist[v]++;
                                }
                            }
                            if (act_cnt == 0) continue;
                            uint8_t best_c = first_c;
                            int best_hc = 0;
                            for (int cc = 0; cc < 10; ++cc) {
                                if (hist[cc] > best_hc) { best_hc = hist[cc]; best_c = static_cast<uint8_t>(cc); }
                            }
                            bool hit = false;
                            if (rule == 0) hit = (act_cnt >= 2);
                            else if (rule == 1) hit = (act_cnt * 2 >= K);
                            else if (rule == 2) hit = (act_cnt == K);
                            else if (rule == 3) hit = (K >= 2 && act_cnt == K - 1);
                            else if (rule == 4) hit = (act_cnt == 1);
                            else if (rule == 5) hit = ((act_cnt & 1) == 1);
                            else if (rule == 6) hit = (act_cnt >= 1);
                            else if (rule == 7) hit = (best_hc >= 2);
                            if (hit) {
                                uint8_t ov = (col_mode >= 0) ? static_cast<uint8_t>(col_mode)
                                           : (col_mode == -1 ? best_c : first_c);
                                out.set(r, c, ov);
                            }
                        }
                    }
                    return out;
                };

                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred = eval_panels(tr_ps[i], infer_bg(tr_ps[i][0]));
                    if (!(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    for (size_t i = 0; i < task.te_in.size(); ++i) {
                        preds_out.push_back(eval_panels(te_ps[i], infer_bg(te_ps[i][0])));
                    }
                    name_out = "AN:multipanel_consensus(bgdiv=" + std::to_string(bg_div) + ",rule=" + std::to_string(rule) + ",cm=" + std::to_string(col_mode) + ")";
                    return true;
                }
            }
        }
    }
    return false;
}

// =========================================================================
// Family AO: Object-to-Anchor Relative Alignment, Stamp & Point Reflection
// =========================================================================
static bool try_object_anchor_align_and_stamp(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || !all_same_dims(task) || task.expired()) return false;

    for (int conn8 = 0; conn8 <= 1 && !task.expired(); ++conn8) {
        // anchor_sel: 0 = smallest/singleton (area==1), 1 = unique minority color
        // op_mode: 0 = point_reflect_across_anchor (keep orig), 1 = translate_center_to_anchor (move),
        //          2 = stamp_copy_reflected_bbox_edge (keep orig)
        for (int anchor_sel = 0; anchor_sel <= 1 && !task.expired(); ++anchor_sel) {
            for (int op_mode = 0; op_mode <= 3 && !task.expired(); ++op_mode) {
                auto apply_ao = [&](const Grid& g) -> Grid {
                    uint8_t bg = infer_bg(g);
                    auto comps = extract_components(g, bg, conn8 != 0, false);
                    if (comps.size() < 2) return g;
                    int anc_idx = -1;
                    if (anchor_sel == 0) {
                        for (int i = 0; i < (int)comps.size(); ++i) {
                            if (comps[i].cells.size() == 1) {
                                if (anc_idx >= 0) { anc_idx = -1; break; }
                                anc_idx = i;
                            }
                        }
                    } else {
                        int chist[10]{};
                        for (const auto& cp : comps) if (cp.color < 10) chist[cp.color]++;
                        for (int i = 0; i < (int)comps.size(); ++i) {
                            if (comps[i].color < 10 && chist[comps[i].color] == 1 && comps[i].cells.size() <= 4) {
                                if (anc_idx >= 0) { anc_idx = -1; break; }
                                anc_idx = i;
                            }
                        }
                    }
                    if (anc_idx < 0) return g;
                    const auto& anc = comps[anc_idx];
                    int ar = (anc.min_r + anc.max_r) / 2;
                    int ac = (anc.min_c + anc.max_c) / 2;
                    Grid o = g;
                    for (int i = 0; i < (int)comps.size(); ++i) {
                        if (i == anc_idx) continue;
                        const auto& cp = comps[i];
                        if (op_mode == 3) {
                            // Slide component along dominant axis toward anchor until just before collision
                            int cr = (cp.min_r + cp.max_r) / 2;
                            int cc = (cp.min_c + cp.max_c) / 2;
                            int dr = ar - cr, dc = ac - cc;
                            int sr = (std::abs(dr) >= std::abs(dc) && dr != 0) ? (dr > 0 ? 1 : -1) : 0;
                            int sc = (sr == 0 && dc != 0) ? (dc > 0 ? 1 : -1) : 0;
                            if (sr == 0 && sc == 0) continue;
                            for (const auto& cell : cp.cells) o.set(cell.first, cell.second, bg);
                            int off_r = 0, off_c = 0;
                            for (int step = 1; step < 32; ++step) {
                                int nr_off = off_r + sr, nc_off = off_c + sc;
                                bool blocked = false;
                                for (const auto& cell : cp.cells) {
                                    int nr = cell.first + nr_off, nc = cell.second + nc_off;
                                    if (nr < 0 || nr >= o.h || nc < 0 || nc >= o.w || o.at(nr, nc) != bg) {
                                        blocked = true;
                                        break;
                                    }
                                }
                                if (blocked) break;
                                off_r = nr_off; off_c = nc_off;
                            }
                            for (const auto& cell : cp.cells)
                                o.set(cell.first + off_r, cell.second + off_c, g.at(cell.first, cell.second));
                        } else if (op_mode == 1) {
                            for (const auto& cell : cp.cells) o.set(cell.first, cell.second, bg);
                            int cr = (cp.min_r + cp.max_r) / 2;
                            int cc = (cp.min_c + cp.max_c) / 2;
                            int dr = ar - cr, dc = ac - cc;
                            for (const auto& cell : cp.cells) {
                                int nr = cell.first + dr, nc = cell.second + dc;
                                if (nr >= 0 && nr < o.h && nc >= 0 && nc < o.w)
                                    o.set(nr, nc, g.at(cell.first, cell.second));
                            }
                        } else if (op_mode == 0) {
                            for (const auto& cell : cp.cells) {
                                int nr = 2 * ar - cell.first;
                                int nc = 2 * ac - cell.second;
                                if (nr >= 0 && nr < o.h && nc >= 0 && nc < o.w && o.at(nr, nc) == bg)
                                    o.set(nr, nc, g.at(cell.first, cell.second));
                            }
                        } else {
                            // Stamp diagonally mirrored across anchor preserving local orientation
                            int cr = (cp.min_r + cp.max_r) / 2;
                            int cc = (cp.min_c + cp.max_c) / 2;
                            int dr = 2 * (ar - cr), dc = 2 * (ac - cc);
                            for (const auto& cell : cp.cells) {
                                int nr = cell.first + dr, nc = cell.second + dc;
                                if (nr >= 0 && nr < o.h && nc >= 0 && nc < o.w && o.at(nr, nc) == bg)
                                    o.set(nr, nc, g.at(cell.first, cell.second));
                            }
                        }
                    }
                    return o;
                };
                bool ok = true, any_ch = false;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred = apply_ao(task.tr_in[i]);
                    if (!(pred == task.tr_in[i])) any_ch = true;
                    if (!(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok && any_ch && check_sdmhans_equiv(task, apply_ao)) {
                    preds_out.clear();
                    for (const auto& ti : task.te_in) preds_out.push_back(apply_ao(ti));
                    name_out = "AO:anchor_align(c8=" + std::to_string(conn8) + ",sel=" + std::to_string(anchor_sel) + ",op=" + std::to_string(op_mode) + ")";
                    return true;
                }
            }
        }
    }
    return false;
}

// =========================================================================
// Family AP: BitGrid32 + Bipartite Object Correspondence & RULER Relations
// =========================================================================
struct BitGrid32 {
    int h = 0, w = 0;
    uint32_t col[10][32]{};
    uint32_t fg[32]{};
    uint32_t row_mask = 0;

    static BitGrid32 from_grid(const Grid& g, uint8_t bg) {
        BitGrid32 b;
        b.h = std::min(32, g.h);
        b.w = std::min(32, g.w);
        b.row_mask = (b.w >= 32) ? 0xFFFFFFFFu : ((1u << b.w) - 1u);
        for (int r = 0; r < b.h; ++r) {
            for (int c = 0; c < b.w; ++c) {
                uint8_t v = g.at(r, c);
                if (v < 10) b.col[v][r] |= (1u << c);
                if (v != bg) b.fg[r] |= (1u << c);
            }
        }
        return b;
    }

    static void dilate4(const uint32_t src[32], int h, uint32_t rmask, uint32_t dst[32]) {
        for (int r = 0; r < h; ++r) {
            uint32_t m = src[r] | (src[r] << 1) | (src[r] >> 1);
            if (r > 0) m |= src[r - 1];
            if (r + 1 < h) m |= src[r + 1];
            dst[r] = m & rmask;
        }
    }
};

static bool try_bipartite_object_correspondence_and_legend(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || !all_same_dims(task) || task.expired()) return false;

    // AP1: Multi-color template/legend object stamped onto matching-bbox monochrome targets (modulo D4)
    for (int conn8 = 0; conn8 <= 1 && !task.expired(); ++conn8) {
        auto apply_ap1 = [&](const Grid& g) -> Grid {
            uint8_t bg = infer_bg(g);
            auto all_fg = extract_components(g, bg, conn8 != 0, false);
            if (all_fg.size() < 2) return g;
            // Find unique multi-color source component with >=2 distinct colors
            int tpl_idx = -1;
            for (int i = 0; i < (int)all_fg.size(); ++i) {
                uint16_t cmask = 0;
                for (auto [r, c] : all_fg[i].cells) {
                    uint8_t v = g.at(r, c);
                    if (v < 10) cmask |= (1u << v);
                }
                if (__builtin_popcount(cmask) >= 2) {
                    if (tpl_idx >= 0) { tpl_idx = -1; break; }
                    tpl_idx = i;
                }
            }
            if (tpl_idx < 0) return g;
            const auto& tpl = all_fg[tpl_idx];
            int th = tpl.max_r - tpl.min_r + 1;
            int tw = tpl.max_c - tpl.min_c + 1;
            if (th <= 0 || tw <= 0) return g;
            Grid o = g;
            bool stamped = false;
            for (int i = 0; i < (int)all_fg.size(); ++i) {
                if (i == tpl_idx) continue;
                const auto& dst = all_fg[i];
                int dh = dst.max_r - dst.min_r + 1;
                int dw = dst.max_c - dst.min_c + 1;
                if (dh == th && dw == tw) {
                    for (int dr = 0; dr < dh; ++dr) {
                        for (int dc = 0; dc < dw; ++dc) {
                            uint8_t tv = g.at(tpl.min_r + dr, tpl.min_c + dc);
                            if (tv != bg) o.set(dst.min_r + dr, dst.min_c + dc, tv);
                        }
                    }
                    stamped = true;
                }
            }
            return stamped ? o : g;
        };
        bool ok = true, any_ch = false;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid pred = apply_ap1(task.tr_in[i]);
            if (!(pred == task.tr_in[i])) any_ch = true;
            if (!(pred == task.tr_out[i])) { ok = false; break; }
        }
        if (ok && any_ch && check_sdmhans_equiv(task, apply_ap1)) {
            preds_out.clear();
            for (const auto& ti : task.te_in) preds_out.push_back(apply_ap1(ti));
            name_out = "AP1:template_stamp(c8=" + std::to_string(conn8) + ")";
            return true;
        }
    }

    // AP2: BitGrid32 RULER structural predicate recolor:
    // mode 0 = is_contained_in_bbox, mode 1 = touches_other_comp_dilate4, mode 2 = shares_row_or_col_with_other
    for (int conn8 = 0; conn8 <= 1 && !task.expired(); ++conn8) {
        for (int rmode = 0; rmode <= 2 && !task.expired(); ++rmode) {
            int feat_col[20];
            for (int k = 0; k < 20; ++k) feat_col[k] = -1;
            bool ok = true, any_ch = false, saw0 = false, saw1 = false;

            auto eval_ap2 = [&](const Grid& gi, const Grid* go, Grid* out_p) -> bool {
                uint8_t bg = infer_bg(gi);
                auto comps = extract_components(gi, bg, conn8 != 0, true);
                if (comps.size() < 2) return false;
                BitGrid32 bg32 = BitGrid32::from_grid(gi, bg);
                std::vector<uint32_t> cmasks(comps.size() * 32, 0u);
                std::vector<uint32_t> cdil(comps.size() * 32, 0u);
                if (rmode == 1) {
                    for (size_t i = 0; i < comps.size(); ++i) {
                        for (auto [r, c] : comps[i].cells) if (r < 32 && c < 32) cmasks[i * 32 + r] |= (1u << c);
                        BitGrid32::dilate4(&cmasks[i * 32], bg32.h, bg32.row_mask, &cdil[i * 32]);
                    }
                }
                if (out_p) *out_p = gi;
                for (size_t i = 0; i < comps.size(); ++i) {
                    const auto& cp = comps[i];
                    if (cp.color >= 10) return false;
                    int bit = 0;
                    if (rmode == 0) {
                        for (size_t j = 0; j < comps.size(); ++j) {
                            if (i == j) continue;
                            if (comps[j].min_r <= cp.min_r && cp.max_r <= comps[j].max_r &&
                                comps[j].min_c <= cp.min_c && cp.max_c <= comps[j].max_c &&
                                (comps[j].max_r - comps[j].min_r + comps[j].max_c - comps[j].min_c) >
                                (cp.max_r - cp.min_r + cp.max_c - cp.min_c)) { bit = 1; break; }
                        }
                    } else if (rmode == 1) {
                        for (size_t j = 0; j < comps.size(); ++j) {
                            if (i == j) continue;
                            uint32_t ov = 0;
                            for (int r = 0; r < bg32.h; ++r) ov |= (cdil[i * 32 + r] & cmasks[j * 32 + r]);
                            if (ov) { bit = 1; break; }
                        }
                    } else {
                        for (size_t j = 0; j < comps.size(); ++j) {
                            if (i == j) continue;
                            if ((cp.min_r <= comps[j].max_r && comps[j].min_r <= cp.max_r) ||
                                (cp.min_c <= comps[j].max_c && comps[j].min_c <= cp.max_c)) { bit = 1; break; }
                        }
                    }
                    if (bit == 0) saw0 = true; else saw1 = true;
                    int key = bit * 10 + cp.color;
                    if (go) {
                        uint8_t ucol = go->at(cp.cells[0].first, cp.cells[0].second);
                        for (auto [r, c] : cp.cells) if (go->at(r, c) != ucol) return false;
                        if (ucol != cp.color) any_ch = true;
                        if (feat_col[key] < 0) feat_col[key] = ucol;
                        else if (feat_col[key] != ucol) return false;
                    } else {
                        if (feat_col[key] < 0) return false;
                        for (auto [r, c] : cp.cells) out_p->set(r, c, static_cast<uint8_t>(feat_col[key]));
                    }
                }
                return true;
            };

            for (int i = 0; i < task.n_tr && ok; ++i) {
                if (!eval_ap2(task.tr_in[i], &task.tr_out[i], nullptr)) ok = false;
            }
            if (ok && any_ch && saw0 && saw1) {
                bool exact_tr = true;
                for (int i = 0; i < task.n_tr && exact_tr; ++i) {
                    Grid tp;
                    if (!eval_ap2(task.tr_in[i], nullptr, &tp) || !(tp == task.tr_out[i])) exact_tr = false;
                }
                if (!exact_tr) continue;
                std::vector<Grid> tmp;
                bool te_ok = true;
                for (const auto& ti : task.te_in) {
                    Grid p;
                    if (!eval_ap2(ti, nullptr, &p)) { te_ok = false; break; }
                    tmp.push_back(std::move(p));
                }
                if (te_ok) {
                    preds_out = std::move(tmp);
                    name_out = "AP2:ruler_bitgrid(c8=" + std::to_string(conn8) + ",m=" + std::to_string(rmode) + ")";
                    return true;
                }
            }
        }
    }
    return false;
}

// =========================================================================
// Family AQ: Per-Component Symmetry Completion & Divider-Panel Boolean Fold
// =========================================================================
static bool try_per_component_symmetry_and_panel_fold(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;

    // AQ1: Per-component local bbox symmetry completion (0=H, 1=V, 2=H+V)
    if (all_same_dims(task)) {
        for (int conn8 = 0; conn8 <= 1 && !task.expired(); ++conn8) {
            for (int sym = 0; sym <= 2 && !task.expired(); ++sym) {
                auto apply_aq1 = [&](const Grid& g) -> Grid {
                    uint8_t bg = infer_bg(g);
                    auto comps = extract_components(g, bg, conn8 != 0, true);
                    if (comps.empty()) return g;
                    Grid o = g;
                    for (const auto& cp : comps) {
                        int bh = cp.max_r - cp.min_r + 1;
                        int bw = cp.max_c - cp.min_c + 1;
                        if (bh < 2 && bw < 2) continue;
                        for (auto [r, c] : cp.cells) {
                            uint8_t v = g.at(r, c);
                            int mr = cp.max_r - (r - cp.min_r);
                            int mc = cp.max_c - (c - cp.min_c);
                            if ((sym == 0 || sym == 2) && o.at(r, mc) == bg) o.set(r, mc, v);
                            if ((sym == 1 || sym == 2) && o.at(mr, c) == bg) o.set(mr, c, v);
                            if (sym == 2 && o.at(mr, mc) == bg) o.set(mr, mc, v);
                        }
                    }
                    return o;
                };
                bool ok = true, any_ch = false;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred = apply_aq1(task.tr_in[i]);
                    if (!(pred == task.tr_in[i])) any_ch = true;
                    if (!(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok && any_ch && check_sdmhans_equiv(task, apply_aq1)) {
                    preds_out.clear();
                    for (const auto& ti : task.te_in) preds_out.push_back(apply_aq1(ti));
                    name_out = "AQ1:comp_sym(c8=" + std::to_string(conn8) + ",s=" + std::to_string(sym) + ")";
                    return true;
                }
            }
        }
    }

    // AQ2: Divider-split k-panel boolean fold (XOR parity / DIFF / OR / AND) -> ph x pw
    for (int fmode = 0; fmode <= 3 && !task.expired(); ++fmode) { // 0=XOR(odd parity), 1=OR, 2=AND, 3=DIFF(p0!=p1)
        uint8_t fixed_out_c = 0;
        if (fmode == 0 || fmode == 2 || fmode == 3) {
            uint8_t bg0 = infer_bg(task.tr_out[0]);
            for (int r = 0; r < task.tr_out[0].h && fixed_out_c == 0; ++r)
                for (int c = 0; c < task.tr_out[0].w; ++c)
                    if (task.tr_out[0].at(r, c) != bg0) { fixed_out_c = task.tr_out[0].at(r, c); break; }
            if (fixed_out_c == 0) continue;
        }
        auto apply_aq2 = [&](const Grid& g, Grid& out) -> bool {
            std::vector<int> r_divs, c_divs;
            for (int r = 0; r < g.h; ++r) {
                uint8_t v = g.at(r, 0);
                bool ok = (v != 0);
                for (int c = 1; c < g.w && ok; ++c) if (g.at(r, c) != v) ok = false;
                if (ok) r_divs.push_back(r);
            }
            for (int c = 0; c < g.w; ++c) {
                uint8_t v = g.at(0, c);
                bool ok = (v != 0);
                for (int r = 1; r < g.h && ok; ++r) if (g.at(r, c) != v) ok = false;
                if (ok) c_divs.push_back(c);
            }
            std::vector<std::pair<int, int>> r_segs, c_segs;
            int prev = 0;
            for (int rd : r_divs) { if (rd > prev) r_segs.push_back({prev, rd}); prev = rd + 1; }
            if (prev < g.h) r_segs.push_back({prev, g.h});
            prev = 0;
            for (int cd : c_divs) { if (cd > prev) c_segs.push_back({prev, cd}); prev = cd + 1; }
            if (prev < g.w) c_segs.push_back({prev, g.w});
            int n_p = (int)(r_segs.size() * c_segs.size());
            if (n_p < 2) return false;
            int ph = r_segs[0].second - r_segs[0].first;
            int pw = c_segs[0].second - c_segs[0].first;
            for (auto [r0, r1] : r_segs) if (r1 - r0 != ph) return false;
            for (auto [c0, c1] : c_segs) if (c1 - c0 != pw) return false;
            std::vector<Grid> ps;
            for (auto [r0, r1] : r_segs) {
                for (auto [c0, c1] : c_segs) {
                    Grid p{ph, pw};
                    for (int rr = 0; rr < ph; ++rr)
                        for (int cc = 0; cc < pw; ++cc)
                            p.set(rr, cc, g.at(r0 + rr, c0 + cc));
                    ps.push_back(std::move(p));
                }
            }
            uint8_t bg = infer_bg(ps[0]);
            out = Grid{ph, pw};
            out.c.fill(bg);
            for (int rr = 0; rr < ph; ++rr) {
                for (int cc = 0; cc < pw; ++cc) {
                    int cnt = 0;
                    uint8_t first_c = bg;
                    for (const auto& p : ps) {
                        uint8_t v = p.at(rr, cc);
                        if (v != bg) {
                            if (first_c == bg) first_c = v;
                            cnt++;
                        }
                    }
                    if (fmode == 0 && (cnt % 2 == 1)) out.set(rr, cc, fixed_out_c);
                    else if (fmode == 1 && first_c != bg) out.set(rr, cc, first_c);
                    else if (fmode == 2 && cnt == n_p) out.set(rr, cc, fixed_out_c);
                    else if (fmode == 3 && ps.size() == 2 && (ps[0].at(rr, cc) != ps[1].at(rr, cc))) out.set(rr, cc, fixed_out_c);
                }
            }
            return true;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid pred;
            if (!apply_aq2(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            std::vector<Grid> tmp;
            bool tok = true;
            for (const auto& ti : task.te_in) {
                Grid p;
                if (!apply_aq2(ti, p)) { tok = false; break; }
                tmp.push_back(std::move(p));
            }
            if (tok) {
                preds_out = std::move(tmp);
                name_out = "AQ2:panel_fold(m=" + std::to_string(fmode) + ")";
                return true;
            }
        }
    }
    return false;
}

// ============================================================================
// Family AR: Typed Compositional Object-Relation Pipeline (`0` weights)
// (perception(conn8, mono) -> relational_predicate -> spatial_action)
// ============================================================================
static bool try_compositional_relational_pipeline(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }

    std::vector<uint8_t> out_cols;
    {
        bool seen_c[16]{};
        for (int i = 0; i < task.n_tr; ++i)
            for (int r = 0; r < task.tr_out[i].h; ++r)
                for (int c = 0; c < task.tr_out[i].w; ++c) {
                    uint8_t v = task.tr_out[i].at(r, c);
                    if (v < 10 && !seen_c[v]) { seen_c[v] = true; out_cols.push_back(v); }
                }
    }

    for (int conn8 = 0; conn8 <= 1; ++conn8) {
        for (int mono = 0; mono <= 1; ++mono) {
            if (task.expired()) return false;
            // Cache extracted components ONCE per (conn8, mono) across all train & test grids!
            std::vector<uint8_t> tr_bgs(task.n_tr), te_bgs(task.te_in.size());
            std::vector<std::vector<Component>> tr_comps(task.n_tr), te_comps(task.te_in.size());
            for (int i = 0; i < task.n_tr; ++i) {
                tr_bgs[i] = infer_bg(task.tr_in[i]);
                tr_comps[i] = extract_components(task.tr_in[i], tr_bgs[i], conn8 != 0, mono != 0);
            }
            for (size_t i = 0; i < task.te_in.size(); ++i) {
                te_bgs[i] = infer_bg(task.te_in[i]);
                te_comps[i] = extract_components(task.te_in[i], te_bgs[i], conn8 != 0, mono != 0);
            }
            // AR1: Predicate x Action over cached extracted components
            // pred_id: 0=UNIQUE_SHAPE, 1=REPEATED_SHAPE, 2=HAS_HOLES, 3=TOUCHES_BORDER,
            //          4=INTERIOR_ONLY, 5=AREA_EQ_1, 6=AREA_GT_1, 7=UNIQUE_COLOR
            for (int pred_id = 0; pred_id <= 7; ++pred_id) {
                auto select_mask = [&](const std::vector<Component>& comps) -> std::vector<bool> {
                    std::vector<bool> sel(comps.size(), false);
                    int ccnt[16]{};
                    for (const auto& cp : comps) if (cp.color < 16) ccnt[cp.color]++;
                    for (size_t i = 0; i < comps.size(); ++i) {
                        const auto& cp = comps[i];
                        int scnt = 0;
                        if (pred_id == 0 || pred_id == 1) {
                            for (size_t j = 0; j < comps.size(); ++j) if (comps[j].shape_hash == cp.shape_hash) scnt++;
                        }
                        int bh = cp.max_r - cp.min_r + 1, bw = cp.max_c - cp.min_c + 1;
                        if (pred_id == 0) sel[i] = (scnt == 1);
                        else if (pred_id == 1) sel[i] = (scnt >= 2);
                        else if (pred_id == 2) sel[i] = (bh * bw > cp.area);
                        else if (pred_id == 3) sel[i] = cp.touches_border;
                        else if (pred_id == 4) sel[i] = !cp.touches_border;
                        else if (pred_id == 5) sel[i] = (cp.area == 1);
                        else if (pred_id == 6) sel[i] = (cp.area > 1);
                        else if (pred_id == 7) sel[i] = (cp.color < 16 && ccnt[cp.color] == 1);
                    }
                    return sel;
                };

                // Action 0: ERASE selected; Action 1: KEEP_ONLY selected; Action 2..4: MIRROR_LOCAL_BBOX (H, V, Rot180)
                for (int act_id = 0; act_id <= 4; ++act_id) {
                    auto apply_ar1_cached = [&](const Grid& g, uint8_t bg, const std::vector<Component>& comps, bool& any_chg) -> Grid {
                        any_chg = false;
                        if (comps.size() < 2) return g;
                        auto sel = select_mask(comps);
                        bool any_sel = false, any_unsel = false;
                        for (bool b : sel) { if (b) any_sel = true; else any_unsel = true; }
                        if (!any_sel || !any_unsel) return g;
                        Grid out = g;
                        if (act_id == 0 || act_id == 1) {
                            for (size_t i = 0; i < comps.size(); ++i) {
                                bool erase = (act_id == 0) ? sel[i] : !sel[i];
                                if (!erase) continue;
                                for (const auto& rc : comps[i].cells) {
                                    if (out.at(rc.first, rc.second) != bg) { out.set(rc.first, rc.second, bg); any_chg = true; }
                                }
                            }
                        } else {
                            for (size_t i = 0; i < comps.size(); ++i) {
                                if (!sel[i] || comps[i].area < 2) continue;
                                const auto& cp = comps[i];
                                int bh = cp.max_r - cp.min_r + 1, bw = cp.max_c - cp.min_c + 1;
                                if (bh < 2 && bw < 2) continue;
                                for (const auto& rc : cp.cells) out.set(rc.first, rc.second, bg);
                                for (const auto& rc : cp.cells) {
                                    int lr = rc.first - cp.min_r, lc = rc.second - cp.min_c;
                                    int nr = lr, nc = lc;
                                    if (act_id == 2) nc = bw - 1 - lc;
                                    else if (act_id == 3) nr = bh - 1 - lr;
                                    else { nr = bh - 1 - lr; nc = bw - 1 - lc; }
                                    out.set(cp.min_r + nr, cp.min_c + nc, g.at(rc.first, rc.second));
                                }
                                any_chg = true;
                            }
                        }
                        return out;
                    };
                    bool ok = true, chg_all = false;
                    for (int i = 0; i < task.n_tr; ++i) {
                        bool chg = false;
                        Grid p = apply_ar1_cached(task.tr_in[i], tr_bgs[i], tr_comps[i], chg);
                        if (!(p == task.tr_out[i])) { ok = false; break; }
                        if (chg) chg_all = true;
                    }
                    if (ok && chg_all) {
                        auto fn = [&](const Grid& g) -> Grid {
                            uint8_t bg = infer_bg(g);
                            auto cp = extract_components(g, bg, conn8 != 0, mono != 0);
                            bool c = false;
                            return apply_ar1_cached(g, bg, cp, c);
                        };
                        if (task.n_tr <= 2 && !check_sdmhans_equiv(task, fn)) continue;
                        preds_out.clear();
                        for (size_t i = 0; i < task.te_in.size(); ++i) {
                            bool c = false;
                            preds_out.push_back(apply_ar1_cached(task.te_in[i], te_bgs[i], te_comps[i], c));
                        }
                        name_out = "AR1:rel_pipe(p=" + std::to_string(pred_id) + ",a=" + std::to_string(act_id) + ")";
                        return true;
                    }
                }

                // Action 5: RECOLOR selected to fixed out_col
                for (uint8_t fc : out_cols) {
                    auto apply_ar_col_cached = [&](const Grid& g, uint8_t bg, const std::vector<Component>& comps, bool& any_chg) -> Grid {
                        any_chg = false;
                        if (fc == bg || comps.size() < 2) return g;
                        auto sel = select_mask(comps);
                        bool any_sel = false, any_unsel = false;
                        for (bool b : sel) { if (b) any_sel = true; else any_unsel = true; }
                        if (!any_sel || !any_unsel) return g;
                        Grid out = g;
                        for (size_t i = 0; i < comps.size(); ++i) {
                            if (!sel[i]) continue;
                            for (const auto& rc : comps[i].cells) {
                                if (out.at(rc.first, rc.second) != fc) { out.set(rc.first, rc.second, fc); any_chg = true; }
                            }
                        }
                        return out;
                    };
                    bool ok = true, chg_all = false;
                    for (int i = 0; i < task.n_tr; ++i) {
                        bool chg = false;
                        Grid p = apply_ar_col_cached(task.tr_in[i], tr_bgs[i], tr_comps[i], chg);
                        if (!(p == task.tr_out[i])) { ok = false; break; }
                        if (chg) chg_all = true;
                    }
                    if (ok && chg_all) {
                        auto fn = [&](const Grid& g) -> Grid {
                            uint8_t bg = infer_bg(g);
                            auto cp = extract_components(g, bg, conn8 != 0, mono != 0);
                            bool c = false;
                            return apply_ar_col_cached(g, bg, cp, c);
                        };
                        if (task.n_tr <= 2 && !check_sdmhans_equiv(task, fn)) continue;
                        preds_out.clear();
                        for (size_t i = 0; i < task.te_in.size(); ++i) {
                            bool c = false;
                            preds_out.push_back(apply_ar_col_cached(task.te_in[i], te_bgs[i], te_comps[i], c));
                        }
                        name_out = "AR1:rel_recolor(p=" + std::to_string(pred_id) + ",c=" + std::to_string(fc) + ")";
                        return true;
                    }
                }
            }
        }
    }

    // AR2: Unique multi-cell template object stamped centered on singleton markers
    for (int conn8 = 0; conn8 <= 1; ++conn8) {
        if (task.expired()) return false;
        auto apply_ar2 = [&](const Grid& g, bool& any_chg) -> Grid {
            any_chg = false;
            uint8_t bg = infer_bg(g);
            auto comps = extract_components(g, bg, conn8 != 0, false);
            int tpl_idx = -1, max_a = 1;
            int big_cnt = 0;
            for (size_t i = 0; i < comps.size(); ++i) {
                if (comps[i].area > 1) {
                    big_cnt++;
                    if (comps[i].area > max_a) { max_a = comps[i].area; tpl_idx = static_cast<int>(i); }
                }
            }
            if (big_cnt != 1 || tpl_idx < 0) return g;
            const auto& tpl = comps[tpl_idx];
            int th = tpl.max_r - tpl.min_r + 1, tw = tpl.max_c - tpl.min_c + 1;
            int cr = th / 2, cc = tw / 2;
            Grid out = g;
            for (size_t i = 0; i < comps.size(); ++i) {
                if (static_cast<int>(i) == tpl_idx || comps[i].area != 1) continue;
                int mr = comps[i].cells[0].first, mc = comps[i].cells[0].second;
                for (const auto& rc : tpl.cells) {
                    int nr = mr + (rc.first - tpl.min_r) - cr;
                    int nc = mc + (rc.second - tpl.min_c) - cc;
                    if (nr >= 0 && nr < g.h && nc >= 0 && nc < g.w) {
                        uint8_t tv = g.at(rc.first, rc.second);
                        if (out.at(nr, nc) != tv) { out.set(nr, nc, tv); any_chg = true; }
                    }
                }
            }
            return out;
        };
        bool ok = true, chg_all = false;
        for (int i = 0; i < task.n_tr; ++i) {
            bool chg = false;
            Grid p = apply_ar2(task.tr_in[i], chg);
            if (!(p == task.tr_out[i])) { ok = false; break; }
            if (chg) chg_all = true;
        }
        if (ok && chg_all) {
            preds_out.clear();
            for (const auto& ti : task.te_in) { bool c = false; preds_out.push_back(apply_ar2(ti, c)); }
            name_out = "AR2:tpl_stamp_markers(c8=" + std::to_string(conn8) + ")";
            return true;
        }
    }

    // AR3: Same-color axis-aligned marker bridging (connect pairs of identical non-bg pixels on same row/col)
    for (int fill_own = 1; fill_own >= 0; --fill_own) {
        std::vector<uint8_t> fcs = fill_own ? std::vector<uint8_t>{0} : out_cols;
        for (uint8_t fc : fcs) {
            if (task.expired()) return false;
            auto apply_ar3 = [&](const Grid& g, bool& any_chg) -> Grid {
                any_chg = false;
                uint8_t bg = infer_bg(g);
                if (!fill_own && fc == bg) return g;
                Grid out = g;
                for (int r = 0; r < g.h; ++r) {
                    for (int c1 = 0; c1 < g.w; ++c1) {
                        uint8_t v = g.at(r, c1);
                        if (v == bg) continue;
                        int c2 = c1 + 1;
                        while (c2 < g.w && g.at(r, c2) == bg) c2++;
                        if (c2 < g.w && c2 > c1 + 1 && g.at(r, c2) == v) {
                            uint8_t use_c = fill_own ? v : fc;
                            for (int k = c1 + 1; k < c2; ++k) {
                                if (out.at(r, k) != use_c) { out.set(r, k, use_c); any_chg = true; }
                            }
                        }
                    }
                }
                for (int c = 0; c < g.w; ++c) {
                    for (int r1 = 0; r1 < g.h; ++r1) {
                        uint8_t v = g.at(r1, c);
                        if (v == bg) continue;
                        int r2 = r1 + 1;
                        while (r2 < g.h && g.at(r2, c) == bg) r2++;
                        if (r2 < g.h && r2 > r1 + 1 && g.at(r2, c) == v) {
                            uint8_t use_c = fill_own ? v : fc;
                            for (int k = r1 + 1; k < r2; ++k) {
                                if (out.at(k, c) != use_c) { out.set(k, c, use_c); any_chg = true; }
                            }
                        }
                    }
                }
                return out;
            };
            bool ok = true, chg_all = false;
            for (int i = 0; i < task.n_tr; ++i) {
                bool chg = false;
                Grid p = apply_ar3(task.tr_in[i], chg);
                if (!(p == task.tr_out[i])) { ok = false; break; }
                if (chg) chg_all = true;
            }
            if (ok && chg_all) {
                auto fn = [&](const Grid& g) -> Grid { bool c = false; return apply_ar3(g, c); };
                if (task.n_tr <= 2 && !check_sdmhans_equiv(task, fn)) continue;
                preds_out.clear();
                for (const auto& ti : task.te_in) { bool c = false; preds_out.push_back(apply_ar3(ti, c)); }
                name_out = "AR3:same_col_bridge(own=" + std::to_string(fill_own) + ",c=" + std::to_string(fc) + ")";
                return true;
            }
        }
    }

    // AR4: Component-generating template-onto-marker stamp recolored to each marker's color
    for (int conn8 = 0; conn8 <= 1; ++conn8) {
        if (task.expired()) return false;
        auto apply_ar4 = [&](const Grid& g, bool& any_chg) -> Grid {
            any_chg = false;
            uint8_t bg = infer_bg(g);
            auto comps = extract_components(g, bg, conn8 != 0, false);
            int tpl_idx = -1, max_a = 1, big_cnt = 0;
            for (size_t i = 0; i < comps.size(); ++i) {
                if (comps[i].area > 1) {
                    big_cnt++;
                    if (comps[i].area > max_a) { max_a = comps[i].area; tpl_idx = static_cast<int>(i); }
                }
            }
            if (big_cnt != 1 || tpl_idx < 0) return g;
            const auto& tpl = comps[tpl_idx];
            int th = tpl.max_r - tpl.min_r + 1, tw = tpl.max_c - tpl.min_c + 1;
            int cr = th / 2, cc = tw / 2;
            Grid out = g;
            for (size_t i = 0; i < comps.size(); ++i) {
                if (static_cast<int>(i) == tpl_idx || comps[i].area != 1) continue;
                int mr = comps[i].cells[0].first, mc = comps[i].cells[0].second;
                uint8_t mcol = g.at(mr, mc);
                for (const auto& rc : tpl.cells) {
                    int nr = mr + (rc.first - tpl.min_r) - cr;
                    int nc = mc + (rc.second - tpl.min_c) - cc;
                    if (nr >= 0 && nr < g.h && nc >= 0 && nc < g.w && out.at(nr, nc) != mcol) {
                        out.set(nr, nc, mcol);
                        any_chg = true;
                    }
                }
            }
            return out;
        };
        bool ok = true, chg_all = false;
        for (int i = 0; i < task.n_tr; ++i) {
            bool chg = false;
            Grid p = apply_ar4(task.tr_in[i], chg);
            if (!(p == task.tr_out[i])) { ok = false; break; }
            if (chg) chg_all = true;
        }
        if (ok && chg_all) {
            preds_out.clear();
            for (const auto& ti : task.te_in) { bool c = false; preds_out.push_back(apply_ar4(ti, c)); }
            name_out = "AR4:tpl_stamp_recolor(c8=" + std::to_string(conn8) + ")";
            return true;
        }
    }

    // AR5: Cardinal ray projection from singleton marker pixels until obstacle/border
    for (uint8_t src_c : out_cols) {
        for (int dir = 0; dir < 4; ++dir) { // 0=up, 1=down, 2=left, 3=right
            if (task.expired()) return false;
            const int dr = (dir == 0 ? -1 : (dir == 1 ? 1 : 0));
            const int dc = (dir == 2 ? -1 : (dir == 3 ? 1 : 0));
            auto apply_ar5 = [&](const Grid& g, bool& any_chg) -> Grid {
                any_chg = false;
                uint8_t bg = infer_bg(g);
                if (src_c == bg) return g;
                Grid out = g;
                for (int r = 0; r < g.h; ++r) {
                    for (int c = 0; c < g.w; ++c) {
                        if (g.at(r, c) != src_c) continue;
                        // Singleton/isolated check in perpendicular directions so solid blocks don't smear
                        int nr = r + dr, nc = c + dc;
                        while (nr >= 0 && nr < g.h && nc >= 0 && nc < g.w && g.at(nr, nc) == bg) {
                            if (out.at(nr, nc) != src_c) { out.set(nr, nc, src_c); any_chg = true; }
                            nr += dr; nc += dc;
                        }
                    }
                }
                return out;
            };
            bool ok = true, chg_all = false;
            for (int i = 0; i < task.n_tr; ++i) {
                bool chg = false;
                Grid p = apply_ar5(task.tr_in[i], chg);
                if (!(p == task.tr_out[i])) { ok = false; break; }
                if (chg) chg_all = true;
            }
            if (ok && chg_all) {
                auto fn = [&](const Grid& g) -> Grid { bool c = false; return apply_ar5(g, c); };
                if (task.n_tr <= 2 && !check_sdmhans_equiv(task, fn)) continue;
                preds_out.clear();
                for (const auto& ti : task.te_in) { bool c = false; preds_out.push_back(apply_ar5(ti, c)); }
                name_out = "AR5:ray_cast(c=" + std::to_string(src_c) + ",d=" + std::to_string(dir) + ")";
                return true;
            }
        }
    }
    return false;
}

static bool try_wall_region_concentric_seed_fill(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }

    auto infer_per_grid_wall = [&](const Grid& in, uint8_t bg) -> int {
        int H = in.h, W = in.w;
        int best_col = -1, best_score = 0;
        for (int col = 0; col < 10; ++col) {
            if (col == bg) continue;
            int full_lines = 0, near_lines = 0;
            for (int r = 0; r < H; ++r) {
                int run = 0;
                for (int c = 0; c < W; ++c) if (in.at(r, c) == col) run++;
                if (run == W) full_lines++;
                else if (run >= std::max(4, W / 3)) near_lines++;
            }
            for (int c = 0; c < W; ++c) {
                int run = 0;
                for (int r = 0; r < H; ++r) if (in.at(r, c) == col) run++;
                if (run == H) full_lines++;
                else if (run >= std::max(4, H / 3)) near_lines++;
            }
            int sc = full_lines * 10 + near_lines;
            if (sc > best_score) { best_score = sc; best_col = col; }
        }
        return (best_score >= 1) ? best_col : -1;
    };

    // Candidate fixed wall colors from pair 0 + dynamic per-grid wall mode (-1)
    uint8_t bg0 = infer_bg(task.tr_in[0]);
    std::vector<int> wall_cands;
    for (int col = 0; col < 10; ++col) {
        if (col == bg0) continue;
        int cnt_in = 0, preserved = 0;
        for (int r = 0; r < task.tr_in[0].h; ++r) {
            for (int c = 0; c < task.tr_in[0].w; ++c) {
                if (task.tr_in[0].at(r, c) == col) {
                    cnt_in++;
                    if (task.tr_out[0].at(r, c) == col) preserved++;
                }
            }
        }
        if (cnt_in >= 3 && preserved == cnt_in) wall_cands.push_back(col);
    }
    wall_cands.push_back(-1); // dynamic per-grid separator wall

    for (int wall_spec : wall_cands) {
        for (int layer_step = 1; layer_step <= 2; ++layer_step) {
            for (int border_is_wall = 0; border_is_wall <= 1; ++border_is_wall) {
                for (int prepend_bg_gap = 0; prepend_bg_gap <= 1; ++prepend_bg_gap) {
                    auto apply_one = [&](const Grid& in, Grid& out, int& reg_cnt, int& changed) -> bool {
                        static constexpr int dr4[4] = {-1, 1, 0, 0};
                        static constexpr int dc4[4] = {0, 0, -1, 1};
                        int H = in.h, W = in.w;
                        uint8_t bg = infer_bg(in);
                        int w_resolved = (wall_spec >= 0) ? wall_spec : infer_per_grid_wall(in, bg);
                        if (w_resolved < 0 || w_resolved == bg) return false;
                        uint8_t wall = static_cast<uint8_t>(w_resolved);
                        out = in;
                        reg_cnt = 0;
                        changed = 0;
                        std::array<int, MAX_CELLS> comp_id{};
                    comp_id.fill(-1);
                    std::vector<std::vector<std::pair<int, int>>> regions;
                    for (int r = 0; r < H; ++r) {
                        for (int c = 0; c < W; ++c) {
                            if (in.at(r, c) == wall || comp_id[r * W + c] >= 0) continue;
                            int cid = static_cast<int>(regions.size());
                            std::vector<std::pair<int, int>> q;
                            q.push_back({r, c});
                            comp_id[r * W + c] = cid;
                            size_t head = 0;
                            while (head < q.size()) {
                                auto [cr, cc] = q[head++];
                                for (int d = 0; d < 4; ++d) {
                                    int nr = cr + dr4[d], nc = cc + dc4[d];
                                    if (nr >= 0 && nr < H && nc >= 0 && nc < W &&
                                        in.at(nr, nc) != wall && comp_id[nr * W + nc] < 0) {
                                        comp_id[nr * W + nc] = cid;
                                        q.push_back({nr, nc});
                                    }
                                }
                            }
                            regions.push_back(std::move(q));
                        }
                    }
                    if (regions.size() < 2) return false;
                    reg_cnt = static_cast<int>(regions.size());

                    // Multi-source BFS Chebyshev distance from walls (and optionally outer frame)
                    std::array<int, MAX_CELLS> dist{};
                    dist.fill(10000);
                    std::vector<std::pair<int, int>> dq;
                    for (int r = 0; r < H; ++r) {
                        for (int c = 0; c < W; ++c) {
                            if (in.at(r, c) == wall) {
                                dist[r * W + c] = -1;
                                for (int dr = -1; dr <= 1; ++dr) {
                                    for (int dc = -1; dc <= 1; ++dc) {
                                        int nr = r + dr, nc = c + dc;
                                        if (nr >= 0 && nr < H && nc >= 0 && nc < W && in.at(nr, nc) != wall && dist[nr * W + nc] > 0) {
                                            dist[nr * W + nc] = 0;
                                            dq.push_back({nr, nc});
                                        }
                                    }
                                }
                            } else if (border_is_wall && (r == 0 || r == H - 1 || c == 0 || c == W - 1)) {
                                if (dist[r * W + c] > 0) {
                                    dist[r * W + c] = 0;
                                    dq.push_back({r, c});
                                }
                            }
                        }
                    }
                    size_t dh = 0;
                    while (dh < dq.size()) {
                        auto [cr, cc] = dq[dh++];
                        int nd = dist[cr * W + cc] + 1;
                        for (int dr = -1; dr <= 1; ++dr) {
                            for (int dc = -1; dc <= 1; ++dc) {
                                int nr = cr + dr, nc = cc + dc;
                                if (nr >= 0 && nr < H && nc >= 0 && nc < W && in.at(nr, nc) != wall && dist[nr * W + nc] > nd) {
                                    dist[nr * W + nc] = nd;
                                    dq.push_back({nr, nc});
                                }
                            }
                        }
                    }

                    for (const auto& reg : regions) {
                        // Collect distinct non-bg seed colors ordered by min distance to wall/border (ties broken by count)
                        struct SeedInfo { uint8_t col; int min_d; int cnt; };
                        std::vector<SeedInfo> seeds;
                        for (auto [rr, cc] : reg) {
                            uint8_t v = in.at(rr, cc);
                            if (v == bg) continue;
                            int dval = dist[rr * W + cc];
                            bool found = false;
                            for (auto& s : seeds) {
                                if (s.col == v) {
                                    s.min_d = std::min(s.min_d, dval);
                                    s.cnt++;
                                    found = true;
                                    break;
                                }
                            }
                            if (!found) seeds.push_back({v, dval, 1});
                        }
                        if (seeds.empty() || seeds.size() > 4) continue;
                        std::sort(seeds.begin(), seeds.end(), [](const SeedInfo& a, const SeedInfo& b) {
                            if (a.min_d != b.min_d) return a.min_d < b.min_d;
                            return a.cnt < b.cnt;
                        });
                        if (prepend_bg_gap && seeds[0].min_d > 0) {
                            seeds.insert(seeds.begin(), SeedInfo{bg, 0, 1});
                        }
                        for (auto [rr, cc] : reg) {
                            int dval = std::max(0, dist[rr * W + cc]);
                            uint8_t fill_col = seeds[0].col;
                            if (seeds.size() >= 2) {
                                int ring = (dval / layer_step) % static_cast<int>(seeds.size());
                                fill_col = seeds[ring].col;
                            }
                            if (out.at(rr, cc) != fill_col) {
                                out.set(rr, cc, fill_col);
                                changed++;
                            }
                        }
                    }
                    return changed >= 4;
                };

                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred;
                    int rc = 0, chg = 0;
                    if (!apply_one(task.tr_in[i], pred, rc, chg) || !(pred == task.tr_out[i])) {
                        ok = false;
                        break;
                    }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid pred;
                        int rc = 0, chg = 0;
                        if (!apply_one(te, pred, rc, chg)) return false;
                        preds_out.push_back(std::move(pred));
                    }
                    name_out = "cpp_wall_concentric_seed_w" + std::to_string(wall_spec) + "_s" + std::to_string(layer_step) + "_b" + std::to_string(border_is_wall) + "_g" + std::to_string(prepend_bg_gap);
                    return true;
                }
                }
            }
        }
    }
    return false;
}

// ============================================================================
// Family 52: Compositional Multi-Stage Object-Algebra Synthesis (`0` weights)
//   52a: Divider-grid per-band unique/outlier sub-tile selection (with border)
//   52b: Uniform-bbox component geometric partitioning (hollow vs solid) stack
//   52c: Multi-color object alignment to isolated reference-marker row/col axis
//   52d: Embedded foreign dot removal & outward cardinal ray ejection from host
// ============================================================================
static bool try_compositional_object_algebra_v2(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;

    // 52a: Divider-grid per-band unique/outlier sub-tile selection (border-preserving or interior)
    for (int keep_border = 1; keep_border >= 0 && !task.expired(); --keep_border) {
        auto apply_52a = [&](const Grid& in, Grid& out) -> bool {
            // Find uniform non-zero divider rows & cols
            std::vector<int> r_divs, c_divs;
            for (int r = 0; r < in.h; ++r) {
                uint8_t v = in.at(r, 0);
                if (v == 0) continue;
                bool ok = true;
                for (int c = 1; c < in.w; ++c) if (in.at(r, c) != v) { ok = false; break; }
                if (ok) r_divs.push_back(r);
            }
            for (int c = 0; c < in.w; ++c) {
                uint8_t v = in.at(0, c);
                if (v == 0) continue;
                bool ok = true;
                for (int r = 1; r < in.h; ++r) if (in.at(r, c) != v) { ok = false; break; }
                if (ok) c_divs.push_back(c);
            }
            std::vector<std::pair<int, int>> r_segs, c_segs;
            int prev = 0;
            for (int rd : r_divs) { if (rd > prev) r_segs.push_back({prev, rd}); prev = rd + 1; }
            if (prev < in.h) r_segs.push_back({prev, in.h});
            prev = 0;
            for (int cd : c_divs) { if (cd > prev) c_segs.push_back({prev, cd}); prev = cd + 1; }
            if (prev < in.w) c_segs.push_back({prev, in.w});
            if (r_segs.empty() || c_segs.size() < 3) return false;
            int th = r_segs[0].second - r_segs[0].first;
            int tw = c_segs[0].second - c_segs[0].first;
            if (th <= 0 || tw <= 0) return false;
            for (auto [r0, r1] : r_segs) if (r1 - r0 != th) return false;
            for (auto [c0, c1] : c_segs) if (c1 - c0 != tw) return false;

            uint8_t div_col = !r_divs.empty() ? in.at(r_divs[0], 0) : in.at(0, c_divs[0]);
            std::vector<Grid> sel_tiles;
            for (auto [r0, r1] : r_segs) {
                std::vector<Grid> row_tiles;
                for (auto [c0, c1] : c_segs) {
                    Grid t{th, tw};
                    for (int rr = 0; rr < th; ++rr)
                        for (int cc = 0; cc < tw; ++cc)
                            t.set(rr, cc, in.at(r0 + rr, c0 + cc));
                    row_tiles.push_back(std::move(t));
                }
                int uniq_idx = -1;
                int uniq_cnt = 0;
                for (size_t i = 0; i < row_tiles.size(); ++i) {
                    int matches = 0;
                    for (size_t j = 0; j < row_tiles.size(); ++j)
                        if (row_tiles[i] == row_tiles[j]) matches++;
                    if (matches == 1) { uniq_idx = static_cast<int>(i); uniq_cnt++; }
                }
                if (uniq_cnt != 1) return false;
                sel_tiles.push_back(std::move(row_tiles[uniq_idx]));
            }
            int R = static_cast<int>(sel_tiles.size());
            if (keep_border) {
                int oh = R * (th + 1) + 1;
                int ow = tw + 2;
                if (oh > MAX_DIM || ow > MAX_DIM) return false;
                out = Grid{oh, ow};
                out.c.fill(div_col);
                for (int bi = 0; bi < R; ++bi) {
                    int br = 1 + bi * (th + 1);
                    for (int rr = 0; rr < th; ++rr)
                        for (int cc = 0; cc < tw; ++cc)
                            out.set(br + rr, 1 + cc, sel_tiles[bi].at(rr, cc));
                }
            } else {
                int oh = R * th, ow = tw;
                if (oh > MAX_DIM || ow > MAX_DIM) return false;
                out = Grid{oh, ow};
                for (int bi = 0; bi < R; ++bi)
                    for (int rr = 0; rr < th; ++rr)
                        for (int cc = 0; cc < tw; ++cc)
                            out.set(bi * th + rr, cc, sel_tiles[bi].at(rr, cc));
            }
            return true;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid pred;
            if (!apply_52a(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            bool tok = true;
            for (const auto& te : task.te_in) {
                Grid pred;
                if (!apply_52a(te, pred)) { tok = false; break; }
                preds_out.push_back(std::move(pred));
            }
            if (tok) {
                name_out = "cpp_divider_outlier_tile_b" + std::to_string(keep_border);
                return true;
            }
        }
    }

    // 52b: Uniform-bbox component classification (hollow vs solid) paired vertical stack
    for (int conn8 = 0; conn8 <= 1 && !task.expired(); ++conn8) {
        for (int swap_cols = 0; swap_cols <= 1; ++swap_cols) {
            auto apply_52b = [&](const Grid& in, Grid& out) -> bool {
                uint8_t bg = infer_bg(in);
                auto comps = extract_components(in, bg, conn8 != 0, false);
                if (comps.size() < 2) return false;
                int bh = comps[0].max_r - comps[0].min_r + 1;
                int bw = comps[0].max_c - comps[0].min_c + 1;
                if (bh < 2 || bw < 2) return false;
                for (const auto& cp : comps) {
                    if ((cp.max_r - cp.min_r + 1) != bh || (cp.max_c - cp.min_c + 1) != bw) return false;
                }
                std::vector<int> hollow_idx, solid_idx;
                for (int i = 0; i < static_cast<int>(comps.size()); ++i) {
                    if (comps[i].area < bh * bw) hollow_idx.push_back(i);
                    else solid_idx.push_back(i);
                }
                if (hollow_idx.empty() || solid_idx.empty()) return false;
                auto by_pos = [&](int a, int b) {
                    if (comps[a].min_r != comps[b].min_r) return comps[a].min_r < comps[b].min_r;
                    return comps[a].min_c < comps[b].min_c;
                };
                std::sort(hollow_idx.begin(), hollow_idx.end(), by_pos);
                std::sort(solid_idx.begin(), solid_idx.end(), by_pos);
                const auto& left_v = swap_cols ? solid_idx : hollow_idx;
                const auto& right_v = swap_cols ? hollow_idx : solid_idx;
                int rows = static_cast<int>(std::max(left_v.size(), right_v.size()));
                int oh = rows * bh, ow = 2 * bw;
                if (oh > MAX_DIM || ow > MAX_DIM) return false;
                out = Grid{oh, ow};
                out.c.fill(bg);
                auto stamp = [&](int ci, int r_off, int c_off) {
                    const auto& cp = comps[ci];
                    for (auto [r, c] : cp.cells) {
                        out.set(r_off + (r - cp.min_r), c_off + (c - cp.min_c), in.at(r, c));
                    }
                };
                for (size_t i = 0; i < left_v.size(); ++i) stamp(left_v[i], static_cast<int>(i) * bh, 0);
                for (size_t i = 0; i < right_v.size(); ++i) stamp(right_v[i], static_cast<int>(i) * bh, bw);
                return true;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid pred;
                if (!apply_52b(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                bool tok = true;
                for (const auto& te : task.te_in) {
                    Grid pred;
                    if (!apply_52b(te, pred)) { tok = false; break; }
                    preds_out.push_back(std::move(pred));
                }
                if (tok) {
                    name_out = "cpp_hollow_solid_pair_stack_c8_" + std::to_string(conn8) + "_s" + std::to_string(swap_cols);
                    return true;
                }
            }
        }
    }

    // 52c: Same-dim multi-color object alignment to isolated reference-marker row/col axis
    if (all_same_dims(task)) {
        for (int axis = 0; axis <= 1 && !task.expired(); ++axis) { // 0=align col, 1=align row
            for (int conn8 = 0; conn8 <= 1; ++conn8) {
                auto apply_52c = [&](const Grid& in, Grid& out) -> bool {
                    uint8_t bg = infer_bg(in);
                    auto comps = extract_components(in, bg, conn8 != 0, false);
                    if (comps.size() < 2) return false;
                    // Find unique isolated anchor component (pure single color, usually area==1 or line)
                    // whose color also appears inside >=1 other multi-color component.
                    int anchor_idx = -1;
                    uint8_t ref_col = 0;
                    for (int ci = 0; ci < static_cast<int>(comps.size()); ++ci) {
                        uint8_t c0 = in.at(comps[ci].cells[0].first, comps[ci].cells[0].second);
                        bool pure = true;
                        for (auto [r, c] : comps[ci].cells) if (in.at(r, c) != c0) { pure = false; break; }
                        if (!pure) continue;
                        int multi_hits = 0;
                        bool another_pure_same = false;
                        for (int cj = 0; cj < static_cast<int>(comps.size()); ++cj) {
                            if (ci == cj) continue;
                            bool has_c0 = false, has_other = false;
                            for (auto [r, c] : comps[cj].cells) {
                                if (in.at(r, c) == c0) has_c0 = true;
                                else has_other = true;
                            }
                            if (has_c0 && has_other) multi_hits++;
                            else if (has_c0 && !has_other) another_pure_same = true;
                        }
                        if (multi_hits >= 1 && !another_pure_same) {
                            anchor_idx = ci;
                            ref_col = c0;
                            break;
                        }
                    }
                    if (anchor_idx < 0) return false;
                    int target_coord = (axis == 0)
                        ? comps[anchor_idx].cells[0].second
                        : comps[anchor_idx].cells[0].first;
                    out = Grid{in.h, in.w};
                    out.c.fill(bg);
                    // Copy anchor untouched
                    for (auto [r, c] : comps[anchor_idx].cells) out.set(r, c, in.at(r, c));
                    // Shift every other component containing ref_col
                    bool moved_any = false;
                    for (int ci = 0; ci < static_cast<int>(comps.size()); ++ci) {
                        if (ci == anchor_idx) continue;
                        int r_sum = 0, c_sum = 0, r_cnt = 0;
                        for (auto [r, c] : comps[ci].cells) {
                            if (in.at(r, c) == ref_col) { r_sum += r; c_sum += c; r_cnt++; }
                        }
                        int dr = 0, dc = 0;
                        if (r_cnt > 0) {
                            if (axis == 0) dc = target_coord - (c_sum / r_cnt);
                            else dr = target_coord - (r_sum / r_cnt);
                            if (dr != 0 || dc != 0) moved_any = true;
                        }
                        for (auto [r, c] : comps[ci].cells) {
                            int nr = r + dr, nc = c + dc;
                            if (nr < 0 || nr >= in.h || nc < 0 || nc >= in.w) return false;
                            out.set(nr, nc, in.at(r, c));
                        }
                    }
                    return moved_any;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred;
                    if (!apply_52c(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    auto fn = [&](const Grid& g) -> Grid { Grid p; return apply_52c(g, p) ? p : g; };
                    if (task.n_tr <= 2 && !check_sdmhans_equiv(task, fn)) continue;
                    preds_out.clear();
                    bool tok = true;
                    for (const auto& te : task.te_in) {
                        Grid pred;
                        if (!apply_52c(te, pred)) { tok = false; break; }
                        preds_out.push_back(std::move(pred));
                    }
                    if (tok) {
                        name_out = "cpp_ref_axis_align_a" + std::to_string(axis) + "_c8_" + std::to_string(conn8);
                        return true;
                    }
                }
            }
        }
    }

    // 52d: Embedded minority-dot ejection outward from host bbox (away from host centroid)
    if (all_same_dims(task)) {
        for (int conn8 = 0; conn8 <= 1 && !task.expired(); ++conn8) {
            auto apply_52d = [&](const Grid& in, Grid& out) -> bool {
                uint8_t bg = infer_bg(in);
                auto comps = extract_components(in, bg, conn8 != 0, false);
                if (comps.empty()) return false;
                out = in;
                bool any_ejected = false;
                for (const auto& cp : comps) {
                    if (cp.area < 4) continue;
                    int ccnt[10]{};
                    for (auto [r, c] : cp.cells) if (in.at(r, c) < 10) ccnt[in.at(r, c)]++;
                    int maj_col = -1, maj_n = 0;
                    for (int k = 0; k < 10; ++k) if (ccnt[k] > maj_n) { maj_n = ccnt[k]; maj_col = k; }
                    if (maj_col < 0 || maj_n == cp.area) continue;
                    // Host centroid over majority color cells
                    double hcr = 0.0, hcc = 0.0;
                    for (auto [r, c] : cp.cells) if (in.at(r, c) == maj_col) { hcr += r; hcc += c; }
                    hcr /= maj_n; hcc /= maj_n;
                    for (int k = 0; k < 10; ++k) {
                        if (k == maj_col || ccnt[k] == 0 || ccnt[k] > 4) continue;
                        double dcr = 0.0, dcc = 0.0;
                        for (auto [r, c] : cp.cells) if (in.at(r, c) == k) { dcr += r; dcc += c; }
                        dcr /= ccnt[k]; dcc /= ccnt[k];
                        double vr = dcr - hcr, vc = dcc - hcc;
                        int dr = 0, dc = 0;
                        if (std::abs(vr) >= std::abs(vc)) dr = (vr >= 0.0 ? 1 : -1);
                        else dc = (vc >= 0.0 ? 1 : -1);
                        // Remove dot cells from host
                        int last_r = -1, last_c = -1;
                        for (auto [r, c] : cp.cells) {
                            if (in.at(r, c) == k) {
                                out.set(r, c, bg);
                                if (last_r < 0) { last_r = r; last_c = c; }
                                else {
                                    if (dr < 0 && r < last_r) { last_r = r; last_c = c; }
                                    if (dr > 0 && r > last_r) { last_r = r; last_c = c; }
                                    if (dc < 0 && c < last_c) { last_r = r; last_c = c; }
                                    if (dc > 0 && c > last_c) { last_r = r; last_c = c; }
                                }
                            }
                        }
                        // Start immediately outside host bbox along (dr, dc)
                        int sr = (dr < 0) ? cp.min_r - 1 : ((dr > 0) ? cp.max_r + 1 : last_r);
                        int sc = (dc < 0) ? cp.min_c - 1 : ((dc > 0) ? cp.max_c + 1 : last_c);
                        for (int step = 0; step < ccnt[k]; ++step) {
                            int nr = sr + dr * step, nc = sc + dc * step;
                            if (nr >= 0 && nr < in.h && nc >= 0 && nc < in.w) {
                                out.set(nr, nc, static_cast<uint8_t>(k));
                                any_ejected = true;
                            }
                        }
                    }
                }
                return any_ejected;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid pred;
                if (!apply_52d(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                auto fn = [&](const Grid& g) -> Grid { Grid p; return apply_52d(g, p) ? p : g; };
                if (task.n_tr <= 2 && !check_sdmhans_equiv(task, fn)) continue;
                preds_out.clear();
                bool tok = true;
                for (const auto& te : task.te_in) {
                    Grid pred;
                    if (!apply_52d(te, pred)) { tok = false; break; }
                    preds_out.push_back(std::move(pred));
                }
                if (tok) {
                    name_out = "cpp_dot_eject_c8_" + std::to_string(conn8);
                    return true;
                }
            }
        }
    }

    // 52e: Alternating-Parity Dihedral Tiling & Mask-Complement Kronecker (`00576224` / `0692e18c` class)
    {
        bool kr_ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            if (task.tr_out[i].h != task.tr_in[i].h * task.tr_in[i].h ||
                task.tr_out[i].w != task.tr_in[i].w * task.tr_in[i].w) {
                kr_ok = false; break;
            }
        }
        if (kr_ok) {
            for (int invert = 0; invert <= 1 && !task.expired(); ++invert) {
                auto apply_kron = [&](const Grid& in, Grid& out) -> bool {
                    int H = in.h, W = in.w;
                    if (H * H > MAX_DIM || W * W > MAX_DIM) return false;
                    uint8_t bg = infer_bg(in);
                    out = Grid{H * H, W * W};
                    out.c.fill(bg);
                    uint8_t fg = bg;
                    for (int i = 0; i < H * W; ++i) if (in.c[i] != bg) { fg = in.c[i]; break; }
                    if (fg == bg) return false;
                    for (int br = 0; br < H; ++br) {
                        for (int bc = 0; bc < W; ++bc) {
                            if (in.at(br, bc) == bg) continue;
                            for (int sr = 0; sr < H; ++sr) {
                                for (int sc = 0; sc < W; ++sc) {
                                    uint8_t sv = in.at(sr, sc);
                                    uint8_t pv = invert ? ((sv == bg) ? fg : bg) : sv;
                                    out.set(br * H + sr, bc * W + sc, pv);
                                }
                            }
                        }
                    }
                    return true;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred;
                    if (!apply_kron(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid pred;
                        if (!apply_kron(te, pred)) return false;
                        preds_out.push_back(std::move(pred));
                    }
                    name_out = "cpp_kronecker_inv_" + std::to_string(invert);
                    return true;
                }
            }
        }

        // Exact integer tiling k_r x k_c with alternating parity dihedral op
        bool tile_ok = (task.tr_in[0].h > 0 && task.tr_in[0].w > 0 &&
                        task.tr_out[0].h % task.tr_in[0].h == 0 &&
                        task.tr_out[0].w % task.tr_in[0].w == 0);
        int kr = tile_ok ? (task.tr_out[0].h / task.tr_in[0].h) : 0;
        int kc = tile_ok ? (task.tr_out[0].w / task.tr_in[0].w) : 0;
        if (tile_ok && (kr >= 2 || kc >= 2) && kr <= 6 && kc <= 6) {
            for (int i = 1; i < task.n_tr; ++i) {
                if (task.tr_out[i].h != task.tr_in[i].h * kr || task.tr_out[i].w != task.tr_in[i].w * kc) {
                    tile_ok = false; break;
                }
            }
            if (tile_ok) {
                // parity_axis: 0=row_parity, 1=col_parity, 2=checkerboard
                // op_alt: 1=fliph, 2=flipv, 3=rot180
                for (int paxis = 0; paxis <= 2 && !task.expired(); ++paxis) {
                    for (int op_alt = 1; op_alt <= 3; ++op_alt) {
                        auto apply_ptile = [&](const Grid& in, Grid& out) -> bool {
                            int H = in.h, W = in.w;
                            if (H * kr > MAX_DIM || W * kc > MAX_DIM) return false;
                            out = Grid{H * kr, W * kc};
                            for (int tr = 0; tr < kr; ++tr) {
                                for (int tc = 0; tc < kc; ++tc) {
                                    bool alt = (paxis == 0) ? ((tr & 1) != 0) : ((paxis == 1) ? ((tc & 1) != 0) : (((tr + tc) & 1) != 0));
                                    for (int r = 0; r < H; ++r) {
                                        for (int c = 0; c < W; ++c) {
                                            int sr = r, sc = c;
                                            if (alt) {
                                                if (op_alt == 1) sc = W - 1 - c;
                                                else if (op_alt == 2) sr = H - 1 - r;
                                                else { sr = H - 1 - r; sc = W - 1 - c; }
                                            }
                                            out.set(tr * H + r, tc * W + c, in.at(sr, sc));
                                        }
                                    }
                                }
                            }
                            return true;
                        };
                        bool ok = true;
                        for (int i = 0; i < task.n_tr; ++i) {
                            Grid pred;
                            if (!apply_ptile(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                        }
                        if (ok) {
                            preds_out.clear();
                            for (const auto& te : task.te_in) {
                                Grid pred;
                                if (!apply_ptile(te, pred)) return false;
                                preds_out.push_back(std::move(pred));
                            }
                            name_out = "cpp_parity_tile_a" + std::to_string(paxis) + "_o" + std::to_string(op_alt);
                            return true;
                        }
                    }
                }
            }
        }
    }

    // 52f: Eroded-Interior Room Graph Flood (`09c534e7` class: 8-nbr eroded interior rooms flooded by super-component minority seed)
    if (all_same_dims(task) && !task.expired()) {
        for (int conn8_super = 0; conn8_super <= 1; ++conn8_super) {
            auto apply_52f = [&](const Grid& in, Grid& out) -> bool {
                int H = in.h, W = in.w;
                uint8_t bg = infer_bg(in);
                auto supers = extract_components(in, bg, conn8_super != 0, false);
                if (supers.empty()) return false;
                out = in;
                bool any_chg = false;
                for (const auto& sc : supers) {
                    if (sc.area < 9) continue;
                    int ccnt[10]{};
                    for (auto [r, c] : sc.cells) if (in.at(r, c) < 10) ccnt[in.at(r, c)]++;
                    int maj_col = -1, maj_n = 0;
                    for (int k = 0; k < 10; ++k) if (ccnt[k] > maj_n) { maj_n = ccnt[k]; maj_col = k; }
                    int seed_col = -1, seed_cnt = 0;
                    for (int k = 0; k < 10; ++k) {
                        if (k != maj_col && ccnt[k] > 0) { seed_col = k; seed_cnt++; }
                    }
                    if (seed_cnt != 1 || seed_col < 0) continue;
                    std::array<uint8_t, MAX_CELLS> in_super{};
                    for (auto [r, c] : sc.cells) in_super[r * W + c] = 1;
                    for (auto [r, c] : sc.cells) {
                        if (r <= 0 || r >= H - 1 || c <= 0 || c >= W - 1) continue;
                        bool all8 = true;
                        for (int dr = -1; dr <= 1 && all8; ++dr)
                            for (int dc = -1; dc <= 1; ++dc)
                                if (!in_super[(r + dr) * W + (c + dc)]) { all8 = false; break; }
                        if (all8 && out.at(r, c) != static_cast<uint8_t>(seed_col)) {
                            out.set(r, c, static_cast<uint8_t>(seed_col));
                            any_chg = true;
                        }
                    }
                }
                return any_chg;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid pred;
                if (!apply_52f(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                auto fn = [&](const Grid& g) -> Grid { Grid p; return apply_52f(g, p) ? p : g; };
                if (task.n_tr <= 2 && !check_sdmhans_equiv(task, fn)) continue;
                preds_out.clear();
                for (const auto& te : task.te_in) {
                    Grid pred;
                    if (!apply_52f(te, pred)) return false;
                    preds_out.push_back(std::move(pred));
                }
                name_out = "cpp_eroded_room_flood_c" + std::to_string(conn8_super);
                return true;
            }
        }
    }

    // 52g: Enclosed Cavity Span->Color Map (`00dbd492` class)
    if (all_same_dims(task) && !task.expired()) {
        std::unordered_map<int, uint8_t> span_to_col;
        bool map_ok = true;
        for (int i = 0; i < task.n_tr && map_ok; ++i) {
            const Grid& gi = task.tr_in[i];
            const Grid& go = task.tr_out[i];
            uint8_t bg = infer_bg(gi);
            int H = gi.h, W = gi.w;
            // Flood bg from border to find enclosed interior bg cells
            std::array<uint8_t, MAX_CELLS> ext{};
            std::vector<std::pair<int, int>> q;
            for (int r = 0; r < H; ++r) {
                for (int c = 0; c < W; ++c) {
                    if ((r == 0 || r == H - 1 || c == 0 || c == W - 1) && gi.at(r, c) == bg && !ext[r * W + c]) {
                        ext[r * W + c] = 1; q.push_back({r, c});
                    }
                }
            }
            size_t head = 0;
            static constexpr int dr4[4] = {-1, 1, 0, 0};
            static constexpr int dc4[4] = {0, 0, -1, 1};
            while (head < q.size()) {
                auto [cr, cc] = q[head++];
                for (int d = 0; d < 4; ++d) {
                    int nr = cr + dr4[d], nc = cc + dc4[d];
                    if (nr >= 0 && nr < H && nc >= 0 && nc < W && gi.at(nr, nc) == bg && !ext[nr * W + nc]) {
                        ext[nr * W + nc] = 1; q.push_back({nr, nc});
                    }
                }
            }
            // Group enclosed bg cells into 4-connected cavities
            std::array<uint8_t, MAX_CELLS> vis{};
            for (int r = 0; r < H && map_ok; ++r) {
                for (int c = 0; c < W && map_ok; ++c) {
                    if (gi.at(r, c) != bg || ext[r * W + c] || vis[r * W + c]) continue;
                    std::vector<std::pair<int, int>> cq = {{r, c}};
                    vis[r * W + c] = 1;
                    int r0 = r, r1 = r, c0 = c, c1 = c;
                    size_t ch = 0;
                    while (ch < cq.size()) {
                        auto [cr, cc] = cq[ch++];
                        r0 = std::min(r0, cr); r1 = std::max(r1, cr);
                        c0 = std::min(c0, cc); c1 = std::max(c1, cc);
                        for (int d = 0; d < 4; ++d) {
                            int nr = cr + dr4[d], nc = cc + dc4[d];
                            if (nr >= 0 && nr < H && nc >= 0 && nc < W && gi.at(nr, nc) == bg && !ext[nr * W + nc] && !vis[nr * W + nc]) {
                                vis[nr * W + nc] = 1; cq.push_back({nr, nc});
                            }
                        }
                    }
                    int key = (r1 - r0 + 1) * 100 + (c1 - c0 + 1);
                    uint8_t fill_c = go.at(r, c);
                    if (fill_c == bg) { map_ok = false; break; }
                    auto it = span_to_col.find(key);
                    if (it == span_to_col.end()) span_to_col[key] = fill_c;
                    else if (it->second != fill_c) map_ok = false;
                }
            }
        }
        if (map_ok && !span_to_col.empty()) {
            auto apply_52g = [&](const Grid& gi, Grid& out) -> bool {
                uint8_t bg = infer_bg(gi);
                int H = gi.h, W = gi.w;
                std::array<uint8_t, MAX_CELLS> ext{};
                std::vector<std::pair<int, int>> q;
                for (int r = 0; r < H; ++r) {
                    for (int c = 0; c < W; ++c) {
                        if ((r == 0 || r == H - 1 || c == 0 || c == W - 1) && gi.at(r, c) == bg && !ext[r * W + c]) {
                            ext[r * W + c] = 1; q.push_back({r, c});
                        }
                    }
                }
                size_t head = 0;
                static constexpr int dr4[4] = {-1, 1, 0, 0};
                static constexpr int dc4[4] = {0, 0, -1, 1};
                while (head < q.size()) {
                    auto [cr, cc] = q[head++];
                    for (int d = 0; d < 4; ++d) {
                        int nr = cr + dr4[d], nc = cc + dc4[d];
                        if (nr >= 0 && nr < H && nc >= 0 && nc < W && gi.at(nr, nc) == bg && !ext[nr * W + nc]) {
                            ext[nr * W + nc] = 1; q.push_back({nr, nc});
                        }
                    }
                }
                out = gi;
                bool any_chg = false;
                std::array<uint8_t, MAX_CELLS> vis{};
                for (int r = 0; r < H; ++r) {
                    for (int c = 0; c < W; ++c) {
                        if (gi.at(r, c) != bg || ext[r * W + c] || vis[r * W + c]) continue;
                        std::vector<std::pair<int, int>> cq = {{r, c}};
                        vis[r * W + c] = 1;
                        int r0 = r, r1 = r, c0 = c, c1 = c;
                        size_t ch = 0;
                        while (ch < cq.size()) {
                            auto [cr, cc] = cq[ch++];
                            r0 = std::min(r0, cr); r1 = std::max(r1, cr);
                            c0 = std::min(c0, cc); c1 = std::max(c1, cc);
                            for (int d = 0; d < 4; ++d) {
                                int nr = cr + dr4[d], nc = cc + dc4[d];
                                if (nr >= 0 && nr < H && nc >= 0 && nc < W && gi.at(nr, nc) == bg && !ext[nr * W + nc] && !vis[nr * W + nc]) {
                                    vis[nr * W + nc] = 1; cq.push_back({nr, nc});
                                }
                            }
                        }
                        int key = (r1 - r0 + 1) * 100 + (c1 - c0 + 1);
                        auto it = span_to_col.find(key);
                        if (it == span_to_col.end()) return false;
                        for (auto [cr, cc] : cq) { out.set(cr, cc, it->second); any_chg = true; }
                    }
                }
                return any_chg;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid pred;
                if (!apply_52g(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                for (const auto& te : task.te_in) {
                    Grid pred;
                    if (!apply_52g(te, pred)) return false;
                    preds_out.push_back(std::move(pred));
                }
                name_out = "cpp_cavity_span_color_map";
                return true;
            }
        }
    }

    // 52h: Legend-Shape -> Target-Color Morphism + Legend Cleanup (`009d5c81` class)
    if (all_same_dims(task) && !task.expired()) {
        for (int conn8 = 0; conn8 <= 1; ++conn8) {
            std::unordered_map<uint64_t, uint8_t> shape_to_col;
            int legend_col = -1, target_src_col = -1;
            bool ok_learn = true;
            for (int i = 0; i < task.n_tr && ok_learn; ++i) {
                const Grid& gi = task.tr_in[i];
                const Grid& go = task.tr_out[i];
                uint8_t bg = infer_bg(gi);
                auto comps = extract_components(gi, bg, conn8 != 0, true);
                if (comps.size() < 2) { ok_learn = false; break; }
                // Find smallest erased component (legend) and largest recolored component (target)
                int leg_idx = -1, tgt_idx = -1;
                for (int ci = 0; ci < static_cast<int>(comps.size()); ++ci) {
                    bool erased = true, recolored = true;
                    uint8_t out_c = go.at(comps[ci].cells[0].first, comps[ci].cells[0].second);
                    for (auto [r, c] : comps[ci].cells) {
                        if (go.at(r, c) != bg) erased = false;
                        if (go.at(r, c) != out_c || out_c == bg || out_c == comps[ci].color) recolored = false;
                    }
                    if (erased && leg_idx < 0) leg_idx = ci;
                    if (recolored && tgt_idx < 0) tgt_idx = ci;
                }
                if (leg_idx < 0 || tgt_idx < 0) { ok_learn = false; break; }
                uint8_t lc = comps[leg_idx].color;
                uint8_t tc = comps[tgt_idx].color;
                uint8_t dst_c = go.at(comps[tgt_idx].cells[0].first, comps[tgt_idx].cells[0].second);
                if (legend_col < 0) legend_col = lc; else if (legend_col != lc) ok_learn = false;
                if (target_src_col < 0) target_src_col = tc; else if (target_src_col != tc) ok_learn = false;
                auto it = shape_to_col.find(comps[leg_idx].shape_hash);
                if (it == shape_to_col.end()) shape_to_col[comps[leg_idx].shape_hash] = dst_c;
                else if (it->second != dst_c) ok_learn = false;
            }
            if (ok_learn && shape_to_col.size() >= 2 && legend_col >= 0 && target_src_col >= 0) {
                auto apply_52h = [&](const Grid& gi, Grid& out) -> bool {
                    uint8_t bg = infer_bg(gi);
                    auto comps = extract_components(gi, bg, conn8 != 0, true);
                    uint64_t sh = 0;
                    bool found_leg = false;
                    for (const auto& cp : comps) {
                        if (cp.color == legend_col) { sh = cp.shape_hash; found_leg = true; break; }
                    }
                    if (!found_leg) return false;
                    auto it = shape_to_col.find(sh);
                    if (it == shape_to_col.end()) return false;
                    uint8_t dst_c = it->second;
                    out = gi;
                    for (int r = 0; r < gi.h; ++r) {
                        for (int c = 0; c < gi.w; ++c) {
                            if (gi.at(r, c) == legend_col) out.set(r, c, bg);
                            else if (gi.at(r, c) == target_src_col) out.set(r, c, dst_c);
                        }
                    }
                    return true;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred;
                    if (!apply_52h(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid pred;
                        if (!apply_52h(te, pred)) return false;
                        preds_out.push_back(std::move(pred));
                    }
                    name_out = "cpp_legend_shape_morphism_c" + std::to_string(conn8);
                    return true;
                }
            }
        }
    }

    // 52i: Motif Stencil Recolor (`+`, `x`, `3x3_solid`, `3x3_hollow` -> learned dst_col, `1818057f` class)
    if (all_same_dims(task) && !task.expired()) {
        for (int mtype = 0; mtype <= 2; ++mtype) { // 0='+' cross(5), 1='x' diag(5), 2='3x3' solid(9)
            static constexpr int plus_r[5] = {0, -1, 1, 0, 0};
            static constexpr int plus_c[5] = {0, 0, 0, -1, 1};
            static constexpr int x_r[5] = {0, -1, -1, 1, 1};
            static constexpr int x_c[5] = {0, -1, 1, -1, 1};
            for (int src_c = 0; src_c < 10; ++src_c) {
                for (int dst_c = 0; dst_c < 10; ++dst_c) {
                    if (src_c == dst_c) continue;
                    auto apply_52i = [&](const Grid& in, Grid& out) -> bool {
                        int H = in.h, W = in.w;
                        out = in;
                        bool any = false;
                        for (int r = 1; r < H - 1; ++r) {
                            for (int c = 1; c < W - 1; ++c) {
                                if (in.at(r, c) != src_c) continue;
                                bool hit = true;
                                if (mtype == 0) {
                                    for (int k = 1; k < 5; ++k) if (in.at(r + plus_r[k], c + plus_c[k]) != src_c) { hit = false; break; }
                                    if (hit) { for (int k = 0; k < 5; ++k) out.set(r + plus_r[k], c + plus_c[k], static_cast<uint8_t>(dst_c)); any = true; }
                                } else if (mtype == 1) {
                                    for (int k = 1; k < 5; ++k) if (in.at(r + x_r[k], c + x_c[k]) != src_c) { hit = false; break; }
                                    if (hit) { for (int k = 0; k < 5; ++k) out.set(r + x_r[k], c + x_c[k], static_cast<uint8_t>(dst_c)); any = true; }
                                } else {
                                    for (int dr = -1; dr <= 1 && hit; ++dr)
                                        for (int dc = -1; dc <= 1; ++dc)
                                            if (in.at(r + dr, c + dc) != src_c) { hit = false; break; }
                                    if (hit) {
                                        for (int dr = -1; dr <= 1; ++dr)
                                            for (int dc = -1; dc <= 1; ++dc)
                                                out.set(r + dr, c + dc, static_cast<uint8_t>(dst_c));
                                        any = true;
                                    }
                                }
                            }
                        }
                        return any;
                    };
                    bool ok = true;
                    for (int i = 0; i < task.n_tr; ++i) {
                        Grid pred;
                        if (!apply_52i(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                    }
                    if (ok) {
                        preds_out.clear();
                        for (const auto& te : task.te_in) {
                            Grid pred;
                            if (!apply_52i(te, pred)) return false;
                            preds_out.push_back(std::move(pred));
                        }
                        name_out = "cpp_motif_stencil_m" + std::to_string(mtype) + "_" + std::to_string(src_c) + "_" + std::to_string(dst_c);
                        return true;
                    }
                }
            }
        }
    }

    // 52k: Solid-Object Spatial Lattice Reduce (`0a1d4ef5` class)
    // Stage 1: Denoise mono-color solid rectangular blocks (min_side>=3 then >=2, fill>=0.90)
    // Stage 2: Cluster blocks into (row_band x col_band) lattice and emit RxC summary color grid.
    {
        bool dim_match = true;
        for (int i = 0; i < task.n_tr; ++i) {
            if (task.tr_out[i].h > 8 || task.tr_out[i].w > 8 ||
                task.tr_out[i].h >= task.tr_in[i].h || task.tr_out[i].w >= task.tr_in[i].w) {
                dim_match = false; break;
            }
        }
        for (int min_side = 3; min_side >= 2 && dim_match && !task.expired(); --min_side) {
            auto apply_52k = [&](const Grid& in, Grid& out) -> bool {
                uint8_t bg = infer_bg(in);
                auto comps = extract_components(in, bg, false, true);
                struct RectObj { int r0, r1, c0, c1; uint8_t col; };
                std::vector<RectObj> rects;
                for (const auto& cp : comps) {
                    int bh = cp.max_r - cp.min_r + 1, bw = cp.max_c - cp.min_c + 1;
                    if (bh < min_side || bw < min_side) continue;
                    if (cp.area * 10 >= bh * bw * 9) {
                        rects.push_back({cp.min_r, cp.max_r, cp.min_c, cp.max_c, cp.color});
                    }
                }
                if (rects.size() < 2) return false;
                auto cluster_1d = [](std::vector<std::pair<int, int>>& ivs) -> std::vector<std::pair<int, int>> {
                    std::sort(ivs.begin(), ivs.end());
                    std::vector<std::pair<int, int>> bands;
                    for (auto [a, b] : ivs) {
                        if (bands.empty() || a > bands.back().second) bands.push_back({a, b});
                        else bands.back().second = std::max(bands.back().second, b);
                    }
                    return bands;
                };
                std::vector<std::pair<int, int>> r_ivs, c_ivs;
                for (const auto& ro : rects) { r_ivs.push_back({ro.r0, ro.r1}); c_ivs.push_back({ro.c0, ro.c1}); }
                auto rb = cluster_1d(r_ivs);
                auto cb = cluster_1d(c_ivs);
                int R = static_cast<int>(rb.size()), C = static_cast<int>(cb.size());
                if (R < 1 || C < 1 || R > 8 || C > 8 || static_cast<int>(rects.size()) != R * C) return false;
                out = Grid{R, C};
                out.c.fill(bg);
                std::vector<uint8_t> filled(static_cast<size_t>(R * C), 0);
                for (const auto& ro : rects) {
                    int ri = -1, ci = -1;
                    for (int k = 0; k < R; ++k) if (ro.r0 >= rb[k].first && ro.r1 <= rb[k].second) { ri = k; break; }
                    for (int k = 0; k < C; ++k) if (ro.c0 >= cb[k].first && ro.c1 <= cb[k].second) { ci = k; break; }
                    if (ri < 0 || ci < 0 || filled[ri * C + ci]) return false;
                    filled[ri * C + ci] = 1;
                    out.set(ri, ci, ro.col);
                }
                return true;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid pred;
                if (!apply_52k(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                bool tok = true;
                for (const auto& te : task.te_in) {
                    Grid pred;
                    if (!apply_52k(te, pred)) { tok = false; break; }
                    preds_out.push_back(std::move(pred));
                }
                if (tok) {
                    name_out = "cpp_solid_lattice_reduce_" + std::to_string(min_side);
                    return true;
                }
            }
        }
    }
    return false;
}

// ============================================================================
// Family 53: Compositional Typed Depth-3 Object/Grid OE Beam (`cpp_oe_beam3`)
// Runs after fast specialized families so it never starves downstream solvers.
// ============================================================================
static bool try_compositional_oe_beam3(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;
    auto apply_beam_op = [](const Grid& g, int op, bool& valid) -> Grid {
        valid = false;
        if (op >= 0 && op <= 5) {
            static constexpr int kD6[6] = {OP_ROT90, OP_ROT180, OP_ROT270, OP_FLIPH, OP_FLIPV, OP_TRANS};
            valid = true;
            return apply_prim(g, kD6[op]);
        }
        if (op == 6) {
            valid = true;
            return apply_prim(apply_prim(g, OP_ROT180), OP_TRANS);
        }
        uint8_t bg = infer_bg(g);
        if (op == 7) { // crop_nonbg
            int r0 = g.h, r1 = -1, c0 = g.w, c1 = -1;
            for (int r = 0; r < g.h; ++r)
                for (int c = 0; c < g.w; ++c)
                    if (g.at(r, c) != bg) { r0 = std::min(r0, r); r1 = std::max(r1, r); c0 = std::min(c0, c); c1 = std::max(c1, c); }
            if (r1 < r0 || (r0 == 0 && r1 == g.h - 1 && c0 == 0 && c1 == g.w - 1)) return g;
            Grid out{r1 - r0 + 1, c1 - c0 + 1};
            for (int r = r0; r <= r1; ++r) for (int c = c0; c <= c1; ++c) out.set(r - r0, c - c0, g.at(r, c));
            valid = true; return out;
        }
        if (op == 8 || op == 9 || op == 10) { // erase smallest / erase largest / keep largest CC
            if (g.h * g.w > 400) return g;
            auto comps = extract_components(g, bg, false, true);
            if (comps.size() < 2) return g;
            int pick = 0;
            for (int i = 1; i < static_cast<int>(comps.size()); ++i) {
                if ((op == 8 && comps[i].area < comps[pick].area) || (op >= 9 && comps[i].area > comps[pick].area)) pick = i;
            }
            Grid out = g;
            if (op == 10) {
                out.c.fill(bg);
                for (auto [r, c] : comps[pick].cells) out.set(r, c, g.at(r, c));
            } else {
                for (auto [r, c] : comps[pick].cells) out.set(r, c, bg);
            }
            valid = true; return out;
        }
        if (op == 11) {
            if (g.w * 2 > MAX_DIM) return g;
            Grid out{g.h, g.w * 2};
            for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c) {
                out.set(r, c, g.at(r, c)); out.set(r, g.w * 2 - 1 - c, g.at(r, c));
            }
            valid = true; return out;
        }
        if (op == 12) {
            if (g.h * 2 > MAX_DIM) return g;
            Grid out{g.h * 2, g.w};
            for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c) {
                out.set(r, c, g.at(r, c)); out.set(g.h * 2 - 1 - r, c, g.at(r, c));
            }
            valid = true; return out;
        }
        if (op >= 13 && op <= 16) {
            int dir = op - 13;
            Grid out{g.h, g.w};
            out.c.fill(bg);
            if (dir == 0) {
                for (int c = 0; c < g.w; ++c) { int wr = g.h - 1; for (int r = g.h - 1; r >= 0; --r) if (g.at(r, c) != bg) out.set(wr--, c, g.at(r, c)); }
            } else if (dir == 1) {
                for (int c = 0; c < g.w; ++c) { int wr = 0; for (int r = 0; r < g.h; ++r) if (g.at(r, c) != bg) out.set(wr++, c, g.at(r, c)); }
            } else if (dir == 2) {
                for (int r = 0; r < g.h; ++r) { int wc = g.w - 1; for (int c = g.w - 1; c >= 0; --c) if (g.at(r, c) != bg) out.set(r, wc--, g.at(r, c)); }
            } else {
                for (int r = 0; r < g.h; ++r) { int wc = 0; for (int c = 0; c < g.w; ++c) if (g.at(r, c) != bg) out.set(r, wc++, g.at(r, c)); }
            }
            if (out == g) return g;
            valid = true; return out;
        }
        if (op == 17) {
            Grid out = g;
            bool chg = false;
            for (int r = 1; r < g.h - 1; ++r) {
                for (int c = 1; c < g.w - 1; ++c) {
                    uint8_t v = g.at(r, c);
                    if (v != bg && g.at(r - 1, c) != bg && g.at(r + 1, c) != bg && g.at(r, c - 1) != bg && g.at(r, c + 1) != bg) {
                        out.set(r, c, bg); chg = true;
                    }
                }
            }
            if (!chg) return g;
            valid = true; return out;
        }
        return g;
    };

    struct BeamNode {
        std::vector<Grid> gs;
        std::array<int, 3> ops{};
        int len = 0;
        int score = 0;
    };
    auto tuple_hash = [](const std::vector<Grid>& gs) -> uint64_t {
        uint64_t h = 14695981039346656037ULL;
        for (const auto& g : gs) { h ^= g.hash(); h *= 1099511628211ULL; }
        return h;
    };
    auto score_beam = [&](const std::vector<Grid>& gs) -> int {
        int sc = 0;
        for (int i = 0; i < task.n_tr; ++i) {
            const auto& g = gs[i];
            const auto& tgt = task.tr_out[i];
            if (g.h == tgt.h && g.w == tgt.w) {
                sc += 500;
                int eq = 0;
                for (int k = 0; k < g.h * g.w; ++k) if (g.c[k] == tgt.c[k]) ++eq;
                sc += (eq * 400) / std::max(1, g.h * g.w);
            } else {
                if (g.h == tgt.h || g.w == tgt.w) sc += 120;
                if (g.h * 2 == tgt.h || g.w * 2 == tgt.w) sc += 80;
                sc -= std::min(100, std::abs(g.h - tgt.h) * 3 + std::abs(g.w - tgt.w) * 3);
            }
        }
        return sc;
    };
    auto matches_out = [&](const std::vector<Grid>& gs) -> bool {
        for (int i = 0; i < task.n_tr; ++i) if (!(gs[i] == task.tr_out[i])) return false;
        return true;
    };

    std::unordered_set<uint64_t> seen;
    std::vector<BeamNode> frontier;
    BeamNode root{task.tr_in, {}, 0, 0};
    seen.insert(tuple_hash(root.gs));
    frontier.push_back(std::move(root));

    for (int depth_b = 1; depth_b <= 3 && !task.expired(); ++depth_b) {
        std::vector<BeamNode> next_frontier;
        next_frontier.reserve(256);
        for (const auto& node : frontier) {
            if (task.expired()) break;
            int prev_op = (depth_b >= 2) ? node.ops[depth_b - 2] : -1;
            for (int op = 0; op <= 17; ++op) {
                // D8 is closed under composition: skip consecutive D8 ops!
                if (depth_b >= 2 && prev_op >= 0 && prev_op <= 6 && op >= 0 && op <= 6) continue;
                std::vector<Grid> ngs;
                ngs.reserve(task.n_tr);
                bool ok_all = true;
                bool any_changed = false;
                for (int i = 0; i < task.n_tr; ++i) {
                    bool v = false;
                    Grid ng = apply_beam_op(node.gs[i], op, v);
                    if (!v) { ok_all = false; break; }
                    if (!(ng == node.gs[i])) any_changed = true;
                    ngs.push_back(std::move(ng));
                }
                if (!ok_all || !any_changed) continue;
                uint64_t th = tuple_hash(ngs);
                if (!seen.insert(th).second) continue;

                BeamNode nxt;
                nxt.gs = std::move(ngs);
                nxt.ops = node.ops;
                nxt.ops[depth_b - 1] = op;
                nxt.len = depth_b;

                if (matches_out(nxt.gs)) {
                    auto exec_chain = [&](const Grid& g, bool& tok) -> Grid {
                        Grid cur = g;
                        tok = true;
                        for (int k = 0; k < nxt.len; ++k) {
                            bool v = false;
                            cur = apply_beam_op(cur, nxt.ops[k], v);
                            if (!v) { tok = false; return cur; }
                        }
                        return cur;
                    };
                    auto fn = [&](const Grid& g) -> Grid { bool tk = false; Grid p = exec_chain(g, tk); return tk ? p : g; };
                    if (task.n_tr <= 2 && !check_sdmhans_equiv(task, fn)) continue;
                    preds_out.clear();
                    bool all_te = true;
                    for (const auto& te : task.te_in) {
                        bool tk = false;
                        Grid tp = exec_chain(te, tk);
                        if (!tk) { all_te = false; break; }
                        preds_out.push_back(std::move(tp));
                    }
                    if (all_te) {
                        name_out = "cpp_oe_beam" + std::to_string(nxt.len);
                        for (int k = 0; k < nxt.len; ++k) name_out += "_" + std::to_string(nxt.ops[k]);
                        return true;
                    }
                }
                if (depth_b < 3) {
                    nxt.score = score_beam(nxt.gs);
                    next_frontier.push_back(std::move(nxt));
                }
            }
        }
        if (next_frontier.size() > 36) {
            std::partial_sort(
                next_frontier.begin(),
                next_frontier.begin() + 36,
                next_frontier.end(),
                [](const BeamNode& a, const BeamNode& b) { return a.score > b.score; }
            );
            next_frontier.resize(36);
        }
        frontier = std::move(next_frontier);
        if (frontier.empty()) break;
    }
    return false;
}

static bool try_universal_diff_object_relation_algebra(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || !all_same_dims(task) || task.expired()) return false;

    // Law A: Border-Marker Coordinate Dock (general framed rectangular arena + perimeter markers -> relocate matching external objects)
    for (int erase_src = 1; erase_src >= 0 && !task.expired(); --erase_src) {
        auto apply_dock = [&](const Grid& in, Grid& out) -> bool {
            uint8_t bg = infer_bg(in);
            int H = in.h, W = in.w;
            // Find largest rectangular arena (br0..br1, bc0..bc1) with >=90% non-bg perimeter and >=80% bg interior
            int best_area = 0;
            int br0 = -1, br1 = -1, bc0 = -1, bc1 = -1;
            // Candidate border rows/cols: at least 4 non-bg cells
            std::vector<int> cand_r, cand_c;
            for (int r = 0; r < H; ++r) {
                int cnt = 0;
                for (int c = 0; c < W; ++c) if (in.at(r, c) != bg) cnt++;
                if (cnt * 3 >= W && cnt >= 4) cand_r.push_back(r);
            }
            for (int c = 0; c < W; ++c) {
                int cnt = 0;
                for (int r = 0; r < H; ++r) if (in.at(r, c) != bg) cnt++;
                if (cnt * 3 >= H && cnt >= 4) cand_c.push_back(c);
            }
            if (cand_r.size() < 2 || cand_c.size() < 2 || cand_r.size() > 10 || cand_c.size() > 10) return false;
            std::vector<int> pref_bg((H + 1) * (W + 1), 0);
            for (int r = 0; r < H; ++r) {
                int row_acc = 0;
                for (int c = 0; c < W; ++c) {
                    row_acc += (in.at(r, c) == bg) ? 1 : 0;
                    pref_bg[(r + 1) * (W + 1) + (c + 1)] = pref_bg[r * (W + 1) + (c + 1)] + row_acc;
                }
            }
            auto rect_bg = [&](int r0, int c0, int r1, int c1) -> int {
                return pref_bg[(r1 + 1) * (W + 1) + (c1 + 1)] - pref_bg[r0 * (W + 1) + (c1 + 1)]
                     - pref_bg[(r1 + 1) * (W + 1) + c0] + pref_bg[r0 * (W + 1) + c0];
            };
            for (size_t i0 = 0; i0 < cand_r.size(); ++i0) {
                for (size_t i1 = i0 + 1; i1 < cand_r.size(); ++i1) {
                    int r0 = cand_r[i0], r1 = cand_r[i1];
                    if (r1 - r0 + 1 < 4) continue;
                    for (size_t j0 = 0; j0 < cand_c.size(); ++j0) {
                        for (size_t j1 = j0 + 1; j1 < cand_c.size(); ++j1) {
                            int c0 = cand_c[j0], c1 = cand_c[j1];
                            if (c1 - c0 + 1 < 4) continue;
                            int int_tot = (r1 - r0 - 1) * (c1 - c0 - 1);
                            if (int_tot <= 0 || rect_bg(r0 + 1, c0 + 1, r1 - 1, c1 - 1) * 10 < int_tot * 9) continue;
                            bool perim_ok = true;
                            for (int c = c0; c <= c1; ++c) {
                                if (in.at(r0, c) == bg || in.at(r1, c) == bg) { perim_ok = false; break; }
                            }
                            if (!perim_ok) continue;
                            for (int r = r0 + 1; r < r1; ++r) {
                                if (in.at(r, c0) == bg || in.at(r, c1) == bg) { perim_ok = false; break; }
                            }
                            if (!perim_ok) continue;
                            // Prefer tightest box whose interior has maximum bg cells (innermost frame enclosing the bg arena)
                            int int_bg = rect_bg(r0 + 1, c0 + 1, r1 - 1, c1 - 1);
                            if (int_bg > best_area || (int_bg == best_area && (r1 - r0 + 1) * (c1 - c0 + 1) < (br1 - br0 + 1) * (bc1 - bc0 + 1))) {
                                best_area = int_bg; br0 = r0; br1 = r1; bc0 = c0; bc1 = c1;
                            }
                        }
                    }
                }
            }
            if (best_area == 0) return false;

            auto edge_modal = [&](bool is_row, int idx, int a, int b) -> uint8_t {
                std::array<int, 10> cnt{};
                for (int k = a; k <= b; ++k) {
                    uint8_t v = is_row ? in.at(idx, k) : in.at(k, idx);
                    if (v < 10) cnt[v]++;
                }
                return static_cast<uint8_t>(std::max_element(cnt.begin(), cnt.end()) - cnt.begin());
            };
            uint8_t mb_t = edge_modal(true, br0, bc0, bc1);
            uint8_t mb_b = edge_modal(true, br1, bc0, bc1);
            uint8_t mb_l = edge_modal(false, bc0, br0, br1);
            uint8_t mb_r = edge_modal(false, bc1, br0, br1);

            std::array<std::vector<int>, 10> mark_rows, mark_cols;
            for (int r = br0 + 1; r < br1; ++r) {
                uint8_t lv = in.at(r, bc0), rv = in.at(r, bc1);
                if (lv != mb_l && lv != bg && lv < 10) mark_rows[lv].push_back(r);
                if (rv != mb_r && rv != bg && rv < 10 && rv != lv) mark_rows[rv].push_back(r);
            }
            for (int c = bc0 + 1; c < bc1; ++c) {
                uint8_t tv = in.at(br0, c), bv = in.at(br1, c);
                if (tv != mb_t && tv != bg && tv < 10) mark_cols[tv].push_back(c);
                if (bv != mb_b && bv != bg && bv < 10 && bv != tv) mark_cols[bv].push_back(c);
            }

            // Extract 8-connected components strictly outside the frame
            Grid ext_only = in;
            for (int r = br0; r <= br1; ++r)
                for (int c = bc0; c <= bc1; ++c)
                    ext_only.set(r, c, bg);
            auto comps = extract_components(ext_only, bg, true, true);
            if (comps.empty()) return false;

            out = in;
            bool moved_any = false;
            for (const auto& cp : comps) {
                if (cp.color >= 10 || cp.cells.empty()) continue;
                if (mark_rows[cp.color].empty() || mark_cols[cp.color].empty()) continue;
                int cr = (cp.min_r + cp.max_r) / 2;
                int cc = (cp.min_c + cp.max_c) / 2;
                if (erase_src) {
                    for (auto [r, c] : cp.cells) out.set(r, c, bg);
                }
                for (int tr : mark_rows[cp.color]) {
                    for (int tc : mark_cols[cp.color]) {
                        for (auto [r, c] : cp.cells) {
                            int nr = tr + (r - cr);
                            int nc = tc + (c - cc);
                            if (nr > br0 && nr < br1 && nc > bc0 && nc < bc1) {
                                out.set(nr, nc, in.at(r, c));
                            }
                        }
                    }
                }
                moved_any = true;
            }
            return moved_any;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid pred;
            if (!apply_dock(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            bool tok = true;
            for (const auto& te : task.te_in) {
                Grid pred;
                if (!apply_dock(te, pred)) { tok = false; break; }
                preds_out.push_back(std::move(pred));
            }
            if (tok) {
                name_out = "cpp_border_marker_coord_dock_e" + std::to_string(erase_src);
                return true;
            }
        }
    }

    // Law B: Diff-Induced Cardinal+Center Local 3x3 Structural CA (n_tr >= 2, zero unseen-key guessing)
    if (!task.expired()) {
        std::unordered_map<uint32_t, uint8_t> lut;
        bool ok = true, any_chg = false;
        auto make_key = [](const Grid& g, int r, int c, uint8_t bg) -> uint32_t {
            uint8_t s = g.at(r, c);
            uint8_t u = (r > 0) ? g.at(r - 1, c) : bg;
            uint8_t d = (r + 1 < g.h) ? g.at(r + 1, c) : bg;
            uint8_t l = (c > 0) ? g.at(r, c - 1) : bg;
            uint8_t ri = (c + 1 < g.w) ? g.at(r, c + 1) : bg;
            return (uint32_t(s) << 16) | (uint32_t(u) << 12) | (uint32_t(d) << 8) | (uint32_t(l) << 4) | uint32_t(ri);
        };
        for (int i = 0; i < task.n_tr && ok; ++i) {
            const Grid& gi = task.tr_in[i];
            const Grid& go = task.tr_out[i];
            uint8_t bg = infer_bg(gi);
            for (int r = 0; r < gi.h && ok; ++r) {
                for (int c = 0; c < gi.w; ++c) {
                    uint32_t k = make_key(gi, r, c, bg);
                    uint8_t ov = go.at(r, c);
                    if (ov != gi.at(r, c)) any_chg = true;
                    auto it = lut.find(k);
                    if (it == lut.end()) lut.emplace(k, ov);
                    else if (it->second != ov) { ok = false; break; }
                }
            }
        }
        if (ok && any_chg) {
            std::vector<Grid> tmp;
            bool test_ok = true;
            for (const auto& te : task.te_in) {
                uint8_t bg = infer_bg(te);
                Grid pred{te.h, te.w};
                for (int r = 0; r < te.h && test_ok; ++r) {
                    for (int c = 0; c < te.w; ++c) {
                        uint32_t k = make_key(te, r, c, bg);
                        auto it = lut.find(k);
                        if (it == lut.end()) { test_ok = false; break; }
                        pred.set(r, c, it->second);
                    }
                }
                if (!test_ok) break;
                tmp.push_back(std::move(pred));
            }
            if (test_ok) {
                auto fn = [&](const Grid& g) -> Grid {
                    uint8_t bg = infer_bg(g);
                    Grid p{g.h, g.w};
                    for (int r = 0; r < g.h; ++r)
                        for (int c = 0; c < g.w; ++c) {
                            auto it = lut.find(make_key(g, r, c, bg));
                            p.set(r, c, it == lut.end() ? g.at(r, c) : it->second);
                        }
                    return p;
                };
                if (task.n_tr > 2 || check_sdmhans_equiv(task, fn)) {
                    preds_out = std::move(tmp);
                    name_out = "cpp_diff_cardinal3x3_lut";
                    return true;
                }
            }
        }
    }

    return false;
}

static bool try_coevolved_object_relation_projector(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;

    // 55A: Geometric Z-ordered Border-Marker Coordinate Dock (handles overlapping relocated objects cleanly, SDMHANS-equivariant)
    if (all_same_dims(task)) {
        for (int erase_src = 1; erase_src >= 0 && !task.expired(); --erase_src) {
            for (int z_mode = 0; z_mode < 2 && !task.expired(); ++z_mode) {
                auto apply_zdock = [&](const Grid& in, Grid& out) -> bool {
                    uint8_t bg = infer_bg(in);
                    int H = in.h, W = in.w;
                    std::vector<int> cand_r, cand_c;
                    for (int r = 0; r < H; ++r) {
                        int cnt = 0;
                        for (int c = 0; c < W; ++c) if (in.at(r, c) != bg) cnt++;
                        if (cnt * 3 >= W && cnt >= 4) cand_r.push_back(r);
                    }
                    for (int c = 0; c < W; ++c) {
                        int cnt = 0;
                        for (int r = 0; r < H; ++r) if (in.at(r, c) != bg) cnt++;
                        if (cnt * 3 >= H && cnt >= 4) cand_c.push_back(c);
                    }
                    if (cand_r.size() < 2 || cand_c.size() < 2 || cand_r.size() > 10 || cand_c.size() > 10) return false;
                    std::vector<int> pref_bg((H + 1) * (W + 1), 0);
                    for (int r = 0; r < H; ++r) {
                        int row_acc = 0;
                        for (int c = 0; c < W; ++c) {
                            row_acc += (in.at(r, c) == bg) ? 1 : 0;
                            pref_bg[(r + 1) * (W + 1) + (c + 1)] = pref_bg[r * (W + 1) + (c + 1)] + row_acc;
                        }
                    }
                    auto rect_bg = [&](int r0, int c0, int r1, int c1) -> int {
                        return pref_bg[(r1 + 1) * (W + 1) + (c1 + 1)] - pref_bg[r0 * (W + 1) + (c1 + 1)]
                             - pref_bg[(r1 + 1) * (W + 1) + c0] + pref_bg[r0 * (W + 1) + c0];
                    };
                    int best_area = 0, br0 = -1, br1 = -1, bc0 = -1, bc1 = -1;
                    for (size_t i0 = 0; i0 < cand_r.size(); ++i0) {
                        for (size_t i1 = i0 + 1; i1 < cand_r.size(); ++i1) {
                            int r0 = cand_r[i0], r1 = cand_r[i1];
                            if (r1 - r0 + 1 < 4) continue;
                            for (size_t j0 = 0; j0 < cand_c.size(); ++j0) {
                                for (size_t j1 = j0 + 1; j1 < cand_c.size(); ++j1) {
                                    int c0 = cand_c[j0], c1 = cand_c[j1];
                                    if (c1 - c0 + 1 < 4) continue;
                                    int int_tot = (r1 - r0 - 1) * (c1 - c0 - 1);
                                    if (int_tot <= 0 || rect_bg(r0 + 1, c0 + 1, r1 - 1, c1 - 1) * 10 < int_tot * 9) continue;
                                    bool perim_ok = true;
                                    for (int c = c0; c <= c1; ++c) if (in.at(r0, c) == bg || in.at(r1, c) == bg) { perim_ok = false; break; }
                                    if (!perim_ok) continue;
                                    for (int r = r0 + 1; r < r1; ++r) if (in.at(r, c0) == bg || in.at(r, c1) == bg) { perim_ok = false; break; }
                                    if (!perim_ok) continue;
                                    int int_bg = rect_bg(r0 + 1, c0 + 1, r1 - 1, c1 - 1);
                                    if (int_bg > best_area || (int_bg == best_area && (r1 - r0 + 1) * (c1 - c0 + 1) < (br1 - br0 + 1) * (bc1 - bc0 + 1))) {
                                        best_area = int_bg; br0 = r0; br1 = r1; bc0 = c0; bc1 = c1;
                                    }
                                }
                            }
                        }
                    }
                    if (best_area == 0) return false;
                    auto edge_modal = [&](bool is_row, int idx, int a, int b) -> uint8_t {
                        std::array<int, 10> cnt{};
                        for (int k = a; k <= b; ++k) { uint8_t v = is_row ? in.at(idx, k) : in.at(k, idx); if (v < 10) cnt[v]++; }
                        return static_cast<uint8_t>(std::max_element(cnt.begin(), cnt.end()) - cnt.begin());
                    };
                    uint8_t mb_t = edge_modal(true, br0, bc0, bc1), mb_b = edge_modal(true, br1, bc0, bc1);
                    uint8_t mb_l = edge_modal(false, bc0, br0, br1), mb_r = edge_modal(false, bc1, br0, br1);
                    std::array<std::vector<int>, 10> mark_rows, mark_cols;
                    for (int r = br0 + 1; r < br1; ++r) {
                        uint8_t lv = in.at(r, bc0), rv = in.at(r, bc1);
                        if (lv != mb_l && lv != bg && lv < 10) mark_rows[lv].push_back(r);
                        if (rv != mb_r && rv != bg && rv < 10 && rv != lv) mark_rows[rv].push_back(r);
                    }
                    for (int c = bc0 + 1; c < bc1; ++c) {
                        uint8_t tv = in.at(br0, c), bv = in.at(br1, c);
                        if (tv != mb_t && tv != bg && tv < 10) mark_cols[tv].push_back(c);
                        if (bv != mb_b && bv != bg && bv < 10 && bv != tv) mark_cols[bv].push_back(c);
                    }
                    Grid ext_only = in;
                    for (int r = br0; r <= br1; ++r) for (int c = bc0; c <= bc1; ++c) ext_only.set(r, c, bg);
                    auto raw_comps = extract_components(ext_only, bg, true, true);
                    std::vector<Component> comps;
                    for (auto& cp : raw_comps) {
                        int bh = cp.max_r - cp.min_r + 1, bw = cp.max_c - cp.min_c + 1;
                        if ((bh == H && bw <= 2) || (bw == W && bh <= 2)) continue; // Exclude full-span divider walls
                        comps.push_back(std::move(cp));
                    }
                    if (comps.empty()) return false;
                    std::sort(comps.begin(), comps.end(), [&](const Component& a, const Component& b) {
                        if (z_mode == 0) return a.area != b.area ? a.area > b.area : a.id < b.id;
                        return a.area != b.area ? a.area < b.area : a.id < b.id;
                    });
                    out = in;
                    bool moved = false;
                    std::array<int, MAX_CELLS> stamp_area{};
                    std::array<int, MAX_CELLS> stamp_id{};
                    if (erase_src) {
                        for (const auto& cp : comps) {
                            if (cp.color < 10 && !mark_rows[cp.color].empty() && !mark_cols[cp.color].empty()) {
                                for (auto [r, c] : cp.cells) out.set(r, c, bg);
                            }
                        }
                    }
                    for (const auto& cp : comps) {
                        if (cp.color >= 10 || cp.cells.empty()) continue;
                        if (mark_rows[cp.color].empty() || mark_cols[cp.color].empty()) continue;
                        int cr = (cp.min_r + cp.max_r) / 2, cc = (cp.min_c + cp.max_c) / 2;
                        for (int tr : mark_rows[cp.color]) {
                            for (int tc : mark_cols[cp.color]) {
                                for (auto [r, c] : cp.cells) {
                                    int nr = tr + (r - cr), nc = tc + (c - cc);
                                    if (nr > br0 && nr < br1 && nc > bc0 && nc < bc1) {
                                        int idx = nr * W + nc;
                                        if (stamp_area[idx] != 0 && stamp_id[idx] != cp.id + 1 && stamp_area[idx] == cp.area) {
                                            return false; // Ambiguous equal-area z-order collision: fail closed
                                        }
                                        stamp_area[idx] = cp.area;
                                        stamp_id[idx] = cp.id + 1;
                                        out.set(nr, nc, in.at(r, c));
                                    }
                                }
                            }
                        }
                        moved = true;
                    }
                    return moved;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid pred;
                    if (!apply_zdock(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    bool tok = true;
                    for (const auto& te : task.te_in) {
                        Grid pred;
                        if (!apply_zdock(te, pred)) { tok = false; break; }
                        preds_out.push_back(std::move(pred));
                    }
                    if (tok) {
                        auto fn = [&](const Grid& g) -> Grid { Grid p; return apply_zdock(g, p) ? p : g; };
                        if (check_sdmhans_equiv(task, fn)) {
                            name_out = "cpp_coevolved_zdock_z" + std::to_string(z_mode) + "_e" + std::to_string(erase_src);
                            return true;
                        }
                    }
                }
            }
        }

        // 55B: Diff-Induced Diagonal+Center & 8-Neighbor Structural Binary+SameColor CA LUT
        for (int lut_mode = 0; lut_mode < 2 && !task.expired(); ++lut_mode) {
            std::unordered_map<uint32_t, uint8_t> lut;
            bool ok = true, any_chg = false;
            auto make_key = [&](const Grid& g, int r, int c, uint8_t bg) -> uint32_t {
                uint8_t s = g.at(r, c);
                if (lut_mode == 0) {
                    uint8_t ul = (r > 0 && c > 0) ? g.at(r - 1, c - 1) : bg;
                    uint8_t ur = (r > 0 && c + 1 < g.w) ? g.at(r - 1, c + 1) : bg;
                    uint8_t dl = (r + 1 < g.h && c > 0) ? g.at(r + 1, c - 1) : bg;
                    uint8_t dr = (r + 1 < g.h && c + 1 < g.w) ? g.at(r + 1, c + 1) : bg;
                    return (uint32_t(s) << 16) | (uint32_t(ul) << 12) | (uint32_t(ur) << 8) | (uint32_t(dl) << 4) | uint32_t(dr);
                }
                static constexpr int dr8[8] = {-1, -1, -1, 0, 0, 1, 1, 1};
                static constexpr int dc8[8] = {-1, 0, 1, -1, 1, -1, 0, 1};
                uint32_t nbg = 0, same_m = 0;
                for (int k = 0; k < 8; ++k) {
                    int nr = r + dr8[k], nc = c + dc8[k];
                    uint8_t nv = (nr >= 0 && nr < g.h && nc >= 0 && nc < g.w) ? g.at(nr, nc) : bg;
                    if (nv != bg) nbg |= (1U << k);
                    if (nv == s) same_m |= (1U << k);
                }
                return (uint32_t(s) << 16) | (nbg << 8) | same_m;
            };
            for (int i = 0; i < task.n_tr && ok; ++i) {
                const Grid& gi = task.tr_in[i];
                const Grid& go = task.tr_out[i];
                uint8_t bg = infer_bg(gi);
                for (int r = 0; r < gi.h && ok; ++r) {
                    for (int c = 0; c < gi.w; ++c) {
                        uint32_t k = make_key(gi, r, c, bg);
                        uint8_t ov = go.at(r, c);
                        if (ov != gi.at(r, c)) any_chg = true;
                        auto it = lut.find(k);
                        if (it == lut.end()) lut.emplace(k, ov);
                        else if (it->second != ov) { ok = false; break; }
                    }
                }
            }
            if (ok && any_chg) {
                std::vector<Grid> tmp;
                bool test_ok = true;
                for (const auto& te : task.te_in) {
                    uint8_t bg = infer_bg(te);
                    Grid pred{te.h, te.w};
                    for (int r = 0; r < te.h && test_ok; ++r) {
                        for (int c = 0; c < te.w; ++c) {
                            auto it = lut.find(make_key(te, r, c, bg));
                            if (it == lut.end()) { test_ok = false; break; }
                            pred.set(r, c, it->second);
                        }
                    }
                    if (!test_ok) break;
                    tmp.push_back(std::move(pred));
                }
                if (test_ok) {
                    auto fn = [&](const Grid& g) -> Grid {
                        uint8_t bg = infer_bg(g);
                        Grid p{g.h, g.w};
                        for (int r = 0; r < g.h; ++r)
                            for (int c = 0; c < g.w; ++c) {
                                auto it = lut.find(make_key(g, r, c, bg));
                                p.set(r, c, it == lut.end() ? g.at(r, c) : it->second);
                            }
                        return p;
                    };
                    if (task.n_tr > 2 || check_sdmhans_equiv(task, fn)) {
                        preds_out = std::move(tmp);
                        name_out = lut_mode == 0 ? "cpp_coevolved_diag3x3_lut" : "cpp_coevolved_moore8_struct_lut";
                        return true;
                    }
                }
            }
        }
    }

    // 55C: Co-Evolved Partition (conn8 x mono) Extreme-Invariant Object Crop Projector
    bool all_shrink = true;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_out[i].h > task.tr_in[i].h || task.tr_out[i].w > task.tr_in[i].w ||
            (task.tr_out[i].h == task.tr_in[i].h && task.tr_out[i].w == task.tr_in[i].w)) {
            all_shrink = false;
            break;
        }
    }
    if (all_shrink) {
        for (int conn8 = 0; conn8 <= 1 && !task.expired(); ++conn8) {
            for (int mono = 0; mono <= 1 && !task.expired(); ++mono) {
                for (int metric = 0; metric < 5 && !task.expired(); ++metric) {
                    auto select_crop = [&](const Grid& in, Grid& out) -> bool {
                        uint8_t bg = infer_bg(in);
                        auto comps = extract_components(in, bg, conn8 != 0, mono != 0);
                        if (comps.empty()) return false;
                        auto score_comp = [&](const Component& cp) -> int {
                            int bh = cp.max_r - cp.min_r + 1, bw = cp.max_c - cp.min_c + 1;
                            if (metric == 0) return cp.area;
                            if (metric == 1) return -cp.area;
                            if (metric == 2) return bh * bw - cp.area;
                            if (metric == 3) {
                                int mask = 0;
                                for (int r = cp.min_r; r <= cp.max_r; ++r)
                                    for (int c = cp.min_c; c <= cp.max_c; ++c) {
                                        uint8_t v = in.at(r, c);
                                        if (v != bg && v < 10) mask |= (1 << v);
                                    }
                                return __builtin_popcount(mask);
                            }
                            return cp.touches_border ? -cp.area : (10000 + cp.area);
                        };
                        int best_idx = 0, best_sc = score_comp(comps[0]);
                        bool tie = false;
                        for (size_t k = 1; k < comps.size(); ++k) {
                            int sc = score_comp(comps[k]);
                            if (sc > best_sc) { best_sc = sc; best_idx = static_cast<int>(k); tie = false; }
                            else if (sc == best_sc) tie = true;
                        }
                        if (tie) return false;
                        const auto& win = comps[best_idx];
                        int oh = win.max_r - win.min_r + 1, ow = win.max_c - win.min_c + 1;
                        out = Grid{oh, ow};
                        for (int r = 0; r < oh; ++r)
                            for (int c = 0; c < ow; ++c)
                                out.set(r, c, in.at(win.min_r + r, win.min_c + c));
                        return true;
                    };
                    bool ok = true;
                    for (int i = 0; i < task.n_tr; ++i) {
                        Grid pred;
                        if (!select_crop(task.tr_in[i], pred) || !(pred == task.tr_out[i])) { ok = false; break; }
                    }
                    if (ok) {
                        preds_out.clear();
                        bool tok = true;
                        for (const auto& te : task.te_in) {
                            Grid pred;
                            if (!select_crop(te, pred)) { tok = false; break; }
                            preds_out.push_back(std::move(pred));
                        }
                        if (tok) {
                            auto fn = [&](const Grid& g) -> Grid { Grid p; return select_crop(g, p) ? p : g; };
                            if (check_sdmhans_equiv(task, fn)) {
                                name_out = "cpp_coevolved_crop_c" + std::to_string(conn8) + "_m" + std::to_string(mono) + "_k" + std::to_string(metric);
                                return true;
                            }
                        }
                    }
                }
            }
        }
    }

    return false;
}

static bool try_relational_ray_extrap_waterfall_legend(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr <= 0 || task.expired()) return false;
    bool all_same = true;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) {
            all_same = false;
            break;
        }
    }
    if (!all_same) return false;

    const uint8_t bg0 = infer_bg(task.tr_in[0]);

    // 56A: Arithmetic vector / lattice extrapolation of same-color seed points
    {
        auto infer_paint = [&]() -> int {
            int pc = -1;
            for (int i = 0; i < task.n_tr; ++i) {
                const auto& gi = task.tr_in[i];
                const auto& go = task.tr_out[i];
                for (int idx = 0; idx < gi.h * gi.w; ++idx) {
                    if (gi.c[idx] == bg0 && go.c[idx] != bg0) {
                        if (pc == -1) pc = go.c[idx];
                        else if (pc != go.c[idx]) return -2;
                    }
                }
            }
            return pc;
        };
        int fixed_pc = infer_paint();
        for (int use_seed_col = 0; use_seed_col <= 1; ++use_seed_col) {
            if (use_seed_col == 0 && fixed_pc < 0) continue;
            auto apply_56a = [&](const Grid& in, Grid& out) -> bool {
                uint8_t bg = infer_bg(in);
                out = in;
                bool any_extrap = false;
                for (int col = 0; col < 10; ++col) {
                    if (col == bg) continue;
                    std::vector<std::pair<int, int>> pts;
                    for (int r = 0; r < in.h; ++r)
                        for (int c = 0; c < in.w; ++c)
                            if (in.at(r, c) == col) pts.push_back({r, c});
                    if (pts.size() < 2 || pts.size() > 16) continue;
                    // Check consecutive step constancy (after lexicographic sort)
                    int dr = pts[1].first - pts[0].first;
                    int dc = pts[1].second - pts[0].second;
                    if (dr == 0 && dc == 0) continue;
                    bool linear = true;
                    for (size_t j = 2; j < pts.size(); ++j) {
                        if (pts[j].first - pts[j - 1].first != dr || pts[j].second - pts[j - 1].second != dc) {
                            linear = false;
                            break;
                        }
                    }
                    if (!linear) continue;
                    uint8_t paint = use_seed_col ? static_cast<uint8_t>(col) : static_cast<uint8_t>(fixed_pc);
                    int nr = pts.back().first + dr, nc = pts.back().second + dc;
                    while (nr >= 0 && nr < in.h && nc >= 0 && nc < in.w) {
                        if (out.at(nr, nc) == bg) {
                            out.set(nr, nc, paint);
                            any_extrap = true;
                        }
                        nr += dr;
                        nc += dc;
                    }
                }
                return any_extrap;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid p;
                if (!apply_56a(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                bool tok = true;
                for (const auto& te : task.te_in) {
                    Grid p;
                    if (!apply_56a(te, p)) { tok = false; break; }
                    preds_out.push_back(std::move(p));
                }
                if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_56a(g, p) ? p : g; })) {
                    name_out = use_seed_col ? "cpp_vec_lattice_extrap_seed" : "cpp_vec_lattice_extrap_fixed";
                    return true;
                }
            }
        }
    }

    // 56B: Directional column/row waterfall & wall-stopped bar extrusion (dir: 0=down,1=up,2=right,3=left; mode: 0=override,1=stop_before_wall)
    for (int dir = 0; dir < 4 && !task.expired(); ++dir) {
        for (int mode = 0; mode < 2; ++mode) {
            auto apply_56b = [&](const Grid& in, Grid& out) -> bool {
                uint8_t bg = infer_bg(in);
                out = in;
                if (dir == 0 || dir == 1) {
                    int r_start = (dir == 0) ? 0 : (in.h - 1);
                    int r_end = (dir == 0) ? in.h : -1;
                    int r_step = (dir == 0) ? 1 : -1;
                    for (int c = 0; c < in.w; ++c) {
                        int active = -1;
                        for (int r = r_start; r != r_end; r += r_step) {
                            uint8_t v = in.at(r, c);
                            if (v != bg) {
                                active = (mode == 1 && active != -1 && v != active) ? -2 : static_cast<int>(v);
                                if (mode == 1 && active == -2) active = -1;
                            } else if (active >= 0) {
                                out.set(r, c, static_cast<uint8_t>(active));
                            }
                        }
                    }
                } else {
                    int c_start = (dir == 2) ? 0 : (in.w - 1);
                    int c_end = (dir == 2) ? in.w : -1;
                    int c_step = (dir == 2) ? 1 : -1;
                    for (int r = 0; r < in.h; ++r) {
                        int active = -1;
                        for (int c = c_start; c != c_end; c += c_step) {
                            uint8_t v = in.at(r, c);
                            if (v != bg) {
                                active = (mode == 1 && active != -1 && v != active) ? -2 : static_cast<int>(v);
                                if (mode == 1 && active == -2) active = -1;
                            } else if (active >= 0) {
                                out.set(r, c, static_cast<uint8_t>(active));
                            }
                        }
                    }
                }
                return !(out == in);
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid p;
                if (!apply_56b(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                bool tok = true;
                for (const auto& te : task.te_in) {
                    Grid p;
                    if (!apply_56b(te, p)) { tok = false; break; }
                    preds_out.push_back(std::move(p));
                }
                if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_56b(g, p) ? p : g; })) {
                    name_out = "cpp_col_row_waterfall_d" + std::to_string(dir) + "_m" + std::to_string(mode);
                    return true;
                }
            }
        }
    }

    // 56C: 3x3 ring / seed-block starburst ray projection along each outer cell's (dr, dc) vector
    for (int require_center = 0; require_center <= 1 && !task.expired(); ++require_center) {
        auto apply_56c = [&](const Grid& in, Grid& out) -> bool {
            uint8_t bg = infer_bg(in);
            out = in;
            bool any_hit = false;
            for (int r = 1; r + 1 < in.h; ++r) {
                for (int c = 1; c + 1 < in.w; ++c) {
                    if (require_center && in.at(r, c) == bg) continue;
                    int ring_fg = 0;
                    for (int dr = -1; dr <= 1; ++dr)
                        for (int dc = -1; dc <= 1; ++dc)
                            if ((dr != 0 || dc != 0) && in.at(r + dr, c + dc) != bg) ring_fg++;
                    if (ring_fg < 5) continue;
                    // Shoot outer ring rays outward
                    for (int dr = -1; dr <= 1; ++dr) {
                        for (int dc = -1; dc <= 1; ++dc) {
                            if (dr == 0 && dc == 0) continue;
                            uint8_t col = in.at(r + dr, c + dc);
                            if (col == bg) continue;
                            int rr = r + 2 * dr, cc = c + 2 * dc;
                            while (rr >= 0 && rr < in.h && cc >= 0 && cc < in.w) {
                                if (out.at(rr, cc) == bg) {
                                    out.set(rr, cc, col);
                                    any_hit = true;
                                }
                                rr += dr;
                                cc += dc;
                            }
                        }
                    }
                }
            }
            return any_hit;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid p;
            if (!apply_56c(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            bool tok = true;
            for (const auto& te : task.te_in) {
                Grid p;
                if (!apply_56c(te, p)) { tok = false; break; }
                preds_out.push_back(std::move(p));
            }
            if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_56c(g, p) ? p : g; })) {
                name_out = "cpp_ring_starburst_ray_c" + std::to_string(require_center);
                return true;
            }
        }
    }

    // 56D: Corner-bracketed legend box color filter (erase key colors or keep-only key colors outside box)
    for (int keep_mode = 0; keep_mode <= 1 && !task.expired(); ++keep_mode) {
        auto apply_56d = [&](const Grid& in, Grid& out) -> bool {
            uint8_t bg = infer_bg(in);
            // Find a small corner box [0..bh, 0..bw] bounded by a solid horizontal & vertical frame line
            int bh = -1, bw = -1;
            uint8_t fcol = bg;
            for (int r = 2; r <= std::min(7, in.h - 1) && bh < 0; ++r) {
                uint8_t c0 = in.at(r, 0);
                if (c0 == bg) continue;
                int w_end = 0;
                while (w_end < in.w && in.at(r, w_end) == c0) w_end++;
                if (w_end >= 3 && w_end <= 8 && (w_end == in.w || in.at(r, w_end) == bg)) {
                    bool v_ok = true;
                    for (int rr = 0; rr <= r; ++rr) {
                        if (in.at(rr, w_end - 1) != c0) { v_ok = false; break; }
                    }
                    if (v_ok) { bh = r; bw = w_end - 1; fcol = c0; }
                }
            }
            if (bh < 2 || bw < 2) return false;
            bool key_mask[10] = {};
            int n_keys = 0;
            for (int r = 0; r < bh; ++r) {
                for (int c = 0; c < bw; ++c) {
                    uint8_t v = in.at(r, c);
                    if (v != bg && v != fcol && !key_mask[v]) {
                        key_mask[v] = true;
                        n_keys++;
                    }
                }
            }
            if (n_keys == 0) return false;
            out = in;
            bool chg = false;
            for (int r = 0; r < in.h; ++r) {
                for (int c = 0; c < in.w; ++c) {
                    if (r <= bh && c <= bw) continue;
                    uint8_t v = in.at(r, c);
                    if (v == bg) continue;
                    bool should_erase = (keep_mode == 0) ? key_mask[v] : !key_mask[v];
                    if (should_erase) {
                        out.set(r, c, bg);
                        chg = true;
                    }
                }
            }
            return chg;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid p;
            if (!apply_56d(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            bool tok = true;
            for (const auto& te : task.te_in) {
                Grid p;
                if (!apply_56d(te, p)) { tok = false; break; }
                preds_out.push_back(std::move(p));
            }
            if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_56d(g, p) ? p : g; })) {
                name_out = keep_mode ? "cpp_corner_legend_keep" : "cpp_corner_legend_erase";
                return true;
            }
        }
    }

    return false;
}

// ============================================================================
// Family 57: Co-Evolved Relational Join & D8-Shape Equivariant Projector
// ============================================================================
static bool try_coevolved_relational_join_projector(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 1) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }

    // 57A: Pairwise Relational Corridor Bridge (aligned objects matching key_mode -> fill gap)
    // key_mode: 0=same_color, 1=same_shape, 2=same_area
    // col_mode: 0=src_color, 1..9=fixed color
    for (int conn8 = 0; conn8 <= 1 && !task.expired(); ++conn8) {
        for (int key_mode = 0; key_mode <= 2 && !task.expired(); ++key_mode) {
            for (int col_mode = 0; col_mode <= 9 && !task.expired(); ++col_mode) {
                if (col_mode > 0) {
                    bool seen_c = false;
                    for (int i = 0; i < task.n_tr && !seen_c; ++i)
                        for (int r = 0; r < task.tr_out[i].h && !seen_c; ++r)
                            for (int c = 0; c < task.tr_out[i].w; ++c)
                                if (task.tr_out[i].at(r, c) == col_mode) seen_c = true;
                    if (!seen_c) continue;
                }
                for (int band_only = 0; band_only <= 1; ++band_only) {
                    auto apply_57a = [&](const Grid& in, Grid& out) -> bool {
                        uint8_t bg = infer_bg(in);
                        if (col_mode > 0 && col_mode == bg) return false;
                        auto comps = extract_components(in, bg, conn8 != 0, true);
                        if (comps.size() < 2) return false;
                        out = in;
                        bool chg = false;
                        int n = static_cast<int>(comps.size());
                        for (int i = 0; i < n; ++i) {
                            for (int j = i + 1; j < n; ++j) {
                                const auto& a = comps[i];
                                const auto& b = comps[j];
                                if (key_mode == 0 && a.color != b.color) continue;
                                if (key_mode == 1 && a.shape_hash != b.shape_hash) continue;
                                if (key_mode == 2 && a.area != b.area) continue;
                                uint8_t draw_c = (col_mode == 0) ? ((a.color == b.color) ? a.color : std::min(a.color, b.color)) : static_cast<uint8_t>(col_mode);
                                int r_lo = std::max(a.min_r, b.min_r), r_hi = std::min(a.max_r, b.max_r);
                                int c_lo = std::max(a.min_c, b.min_c), c_hi = std::min(a.max_c, b.max_c);
                                if (r_lo <= r_hi && (a.max_c < b.min_c || b.max_c < a.min_c)) {
                                    int gap0 = (a.max_c < b.min_c) ? (a.max_c + 1) : (b.max_c + 1);
                                    int gap1 = (a.max_c < b.min_c) ? (b.min_c - 1) : (a.min_c - 1);
                                    if (band_only == 0) {
                                        int mid_r = (r_lo + r_hi) / 2;
                                        r_lo = mid_r; r_hi = mid_r;
                                    }
                                    bool clear = true;
                                    for (int r = r_lo; r <= r_hi && clear; ++r)
                                        for (int c = gap0; c <= gap1; ++c)
                                            if (in.at(r, c) != bg) { clear = false; break; }
                                    if (clear) {
                                        for (int r = r_lo; r <= r_hi; ++r)
                                            for (int c = gap0; c <= gap1; ++c) {
                                                out.set(r, c, draw_c);
                                                chg = true;
                                            }
                                    }
                                } else if (c_lo <= c_hi && (a.max_r < b.min_r || b.max_r < a.min_r)) {
                                    int gap0 = (a.max_r < b.min_r) ? (a.max_r + 1) : (b.max_r + 1);
                                    int gap1 = (a.max_r < b.min_r) ? (b.min_r - 1) : (a.min_r - 1);
                                    if (band_only == 0) {
                                        int mid_c = (c_lo + c_hi) / 2;
                                        c_lo = mid_c; c_hi = mid_c;
                                    }
                                    bool clear = true;
                                    for (int r = gap0; r <= gap1 && clear; ++r)
                                        for (int c = c_lo; c <= c_hi; ++c)
                                            if (in.at(r, c) != bg) { clear = false; break; }
                                    if (clear) {
                                        for (int r = gap0; r <= gap1; ++r)
                                            for (int c = c_lo; c <= c_hi; ++c) {
                                                out.set(r, c, draw_c);
                                                chg = true;
                                            }
                                    }
                                }
                            }
                        }
                        return chg;
                    };
                    bool ok = true;
                    for (int i = 0; i < task.n_tr; ++i) {
                        Grid p;
                        if (!apply_57a(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
                    }
                    if (ok) {
                        preds_out.clear();
                        bool tok = true;
                        for (const auto& te : task.te_in) {
                            Grid p;
                            if (!apply_57a(te, p)) { tok = false; break; }
                            preds_out.push_back(std::move(p));
                        }
                        if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_57a(g, p) ? p : g; })) {
                            name_out = "cpp_rel_corridor_c" + std::to_string(conn8) + "_k" + std::to_string(key_mode) + "_m" + std::to_string(col_mode);
                            return true;
                        }
                    }
                }
            }
        }
    }

    // 57B: D8-Canonical Shape Match Recolor (unique multi-instance template / largest / smallest shape transfers color)
    auto d8_shape_sig = [](const Component& comp) -> uint64_t {
        int bh = comp.max_r - comp.min_r + 1;
        int bw = comp.max_c - comp.min_c + 1;
        uint64_t best = UINT64_MAX;
        for (int t = 0; t < 8; ++t) {
            std::vector<std::pair<int, int>> pts;
            pts.reserve(comp.cells.size());
            int mr = 1000, mc = 1000;
            for (auto [r0, c0] : comp.cells) {
                int r = r0 - comp.min_r, c = c0 - comp.min_c;
                int nr = r, nc = c;
                if (t & 1) nc = (bw - 1) - nc;
                if (t & 2) nr = (bh - 1) - nr;
                if (t & 4) std::swap(nr, nc);
                mr = std::min(mr, nr);
                mc = std::min(mc, nc);
                pts.push_back({nr, nc});
            }
            for (auto& p : pts) { p.first -= mr; p.second -= mc; }
            best = std::min(best, compute_shape_hash(pts));
        }
        return best;
    };

    for (int conn8 = 0; conn8 <= 1 && !task.expired(); ++conn8) {
        for (int src_rule = 0; src_rule <= 2 && !task.expired(); ++src_rule) {
            // 0: unique-color template transfers color to all D8-matching objects of target color
            // 1: largest-bbox template transfers color to D8-matching objects
            // 2: minority-area object matching D8-shape of majority-area object gets majority color (or vice versa)
            auto apply_57b = [&](const Grid& in, Grid& out) -> bool {
                uint8_t bg = infer_bg(in);
                auto comps = extract_components(in, bg, conn8 != 0, true);
                if (comps.size() < 2) return false;
                std::vector<uint64_t> sigs(comps.size());
                int col_obj_cnt[10] = {};
                for (size_t i = 0; i < comps.size(); ++i) {
                    sigs[i] = d8_shape_sig(comps[i]);
                    if (comps[i].color < 10) col_obj_cnt[comps[i].color]++;
                }
                out = in;
                bool chg = false;
                for (size_t i = 0; i < comps.size(); ++i) {
                    if (comps[i].area < 2) continue;
                    int match_idx = -1;
                    for (size_t j = 0; j < comps.size(); ++j) {
                        if (i == j || sigs[i] != sigs[j] || comps[i].color == comps[j].color) continue;
                        if (src_rule == 0 && comps[j].color < 10 && col_obj_cnt[comps[j].color] == 1 && col_obj_cnt[comps[i].color] >= 2) {
                            match_idx = static_cast<int>(j);
                            break;
                        }
                        if (src_rule == 1 && comps[j].color < 10 && col_obj_cnt[comps[j].color] >= 2 && col_obj_cnt[comps[i].color] == 1) {
                            match_idx = static_cast<int>(j);
                            break;
                        }
                    }
                    if (match_idx >= 0) {
                        for (auto [r, c] : comps[i].cells) {
                            out.set(r, c, comps[match_idx].color);
                            chg = true;
                        }
                    }
                }
                return chg;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid p;
                if (!apply_57b(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                bool tok = true;
                for (const auto& te : task.te_in) {
                    Grid p;
                    if (!apply_57b(te, p)) { tok = false; break; }
                    preds_out.push_back(std::move(p));
                }
                if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_57b(g, p) ? p : g; })) {
                    name_out = "cpp_d8_shape_transfer_c" + std::to_string(conn8) + "_r" + std::to_string(src_rule);
                    return true;
                }
            }
        }
    }

    return false;
}

// ============================================================================
// Family 58: Co-Evolved Panel/Band Summary & Uniquely-Localized Subgrid Crop
// ============================================================================
static bool try_coevolved_panel_and_summary_projector(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_out[i].h > task.tr_in[i].h || task.tr_out[i].w > task.tr_in[i].w) return false;
        if (task.tr_out[i].h == task.tr_in[i].h && task.tr_out[i].w == task.tr_in[i].w) return false;
    }

    // 58A: Unique Subgrid Window Localization when output dims are fixed across all train pairs
    int out_h = task.tr_out[0].h, out_w = task.tr_out[0].w;
    bool fixed_out = true;
    for (int i = 1; i < task.n_tr; ++i) {
        if (task.tr_out[i].h != out_h || task.tr_out[i].w != out_w) { fixed_out = false; break; }
    }
    if (fixed_out && out_h >= 2 && out_w >= 2 && out_h * out_w <= 100) {
        // Mode 0: unique max-distinct-fg-color oh x ow window
        // Mode 1: unique max-fg-cell-count oh x ow window
        // Mode 2: oh x ow window bordered by a uniform non-bg frame in input (crop inside (oh+2)x(ow+2) frame)
        for (int wmode = 0; wmode <= 2 && !task.expired(); ++wmode) {
            auto apply_58a = [&](const Grid& in, Grid& out) -> bool {
                if (in.h < out_h || in.w < out_w) return false;
                uint8_t bg = infer_bg(in);
                int best_r = -1, best_c = -1, best_score = -1, ties = 0;
                for (int r0 = 0; r0 + out_h <= in.h; ++r0) {
                    for (int c0 = 0; c0 + out_w <= in.w; ++c0) {
                        int sc = -1;
                        if (wmode == 0 || wmode == 1) {
                            uint16_t cmask = 0;
                            int fg_cnt = 0;
                            for (int dr = 0; dr < out_h; ++dr) {
                                for (int dc = 0; dc < out_w; ++dc) {
                                    uint8_t v = in.at(r0 + dr, c0 + dc);
                                    if (v != bg) {
                                        fg_cnt++;
                                        if (v < 10) cmask |= (1u << v);
                                    }
                                }
                            }
                            int n_cols = __builtin_popcount(cmask);
                            sc = (wmode == 0) ? (n_cols * 1024 + fg_cnt) : fg_cnt;
                        } else {
                            if (r0 < 1 || c0 < 1 || r0 + out_h >= in.h || c0 + out_w >= in.w) continue;
                            uint8_t fc = in.at(r0 - 1, c0 - 1);
                            if (fc == bg) continue;
                            bool ok_f = true;
                            for (int c = c0 - 1; c <= c0 + out_w && ok_f; ++c) {
                                if (in.at(r0 - 1, c) != fc || in.at(r0 + out_h, c) != fc) ok_f = false;
                            }
                            for (int r = r0 - 1; r <= r0 + out_h && ok_f; ++r) {
                                if (in.at(r, c0 - 1) != fc || in.at(r, c0 + out_w) != fc) ok_f = false;
                            }
                            if (!ok_f) continue;
                            sc = 1;
                        }
                        if (sc > best_score) {
                            best_score = sc; best_r = r0; best_c = c0; ties = 1;
                        } else if (sc == best_score) {
                            ties++;
                        }
                    }
                }
                if (best_r < 0 || ties != 1) return false;
                out = Grid{out_h, out_w};
                for (int dr = 0; dr < out_h; ++dr)
                    for (int dc = 0; dc < out_w; ++dc)
                        out.set(dr, dc, in.at(best_r + dr, best_c + dc));
                return true;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid p;
                if (!apply_58a(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                bool tok = true;
                for (const auto& te : task.te_in) {
                    Grid p;
                    if (!apply_58a(te, p)) { tok = false; break; }
                    preds_out.push_back(std::move(p));
                }
                if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_58a(g, p) ? p : g; })) {
                    name_out = "cpp_unique_window_crop_m" + std::to_string(wmode);
                    return true;
                }
            }
        }
    }

    // 58B: Non-BG Band Block Compression (compress maximal contiguous non-bg row/col bands into R x C cell grid)
    for (int c_mode = 0; c_mode <= 1 && !task.expired(); ++c_mode) {
        auto apply_58b = [&](const Grid& in, Grid& out) -> bool {
            uint8_t bg = infer_bg(in);
            std::vector<std::pair<int, int>> r_bands, c_bands;
            for (int r = 0; r < in.h; ) {
                bool has = false;
                for (int c = 0; c < in.w; ++c) if (in.at(r, c) != bg) { has = true; break; }
                if (!has) { ++r; continue; }
                int r1 = r;
                while (r1 < in.h) {
                    bool h2 = false;
                    for (int c = 0; c < in.w; ++c) if (in.at(r1, c) != bg) { h2 = true; break; }
                    if (!h2) break;
                    ++r1;
                }
                r_bands.push_back({r, r1});
                r = r1;
            }
            for (int c = 0; c < in.w; ) {
                bool has = false;
                for (int r = 0; r < in.h; ++r) if (in.at(r, c) != bg) { has = true; break; }
                if (!has) { ++c; continue; }
                int c1 = c;
                while (c1 < in.w) {
                    bool h2 = false;
                    for (int r = 0; r < in.h; ++r) if (in.at(r, c1) != bg) { h2 = true; break; }
                    if (!h2) break;
                    ++c1;
                }
                c_bands.push_back({c, c1});
                c = c1;
            }
            int rh = static_cast<int>(r_bands.size()), cw = static_cast<int>(c_bands.size());
            if (rh < 1 || cw < 1 || rh > 16 || cw > 16) return false;
            if (rh == in.h && cw == in.w) return false;
            out = Grid{rh, cw};
            for (int ri = 0; ri < rh; ++ri) {
                for (int ci = 0; ci < cw; ++ci) {
                    int cnt[10] = {};
                    int fg_tot = 0;
                    for (int r = r_bands[ri].first; r < r_bands[ri].second; ++r)
                        for (int c = c_bands[ci].first; c < c_bands[ci].second; ++c) {
                            uint8_t v = in.at(r, c);
                            if (v != bg && v < 10) { cnt[v]++; fg_tot++; }
                        }
                    uint8_t cell_c = bg;
                    if (fg_tot > 0) {
                        int best_c = -1, best_n = (c_mode == 0) ? -1 : 1000000;
                        for (int k = 0; k < 10; ++k) {
                            if (cnt[k] <= 0) continue;
                            if ((c_mode == 0 && cnt[k] > best_n) || (c_mode == 1 && cnt[k] < best_n)) {
                                best_n = cnt[k]; best_c = k;
                            }
                        }
                        if (best_c >= 0) cell_c = static_cast<uint8_t>(best_c);
                    }
                    out.set(ri, ci, cell_c);
                }
            }
            return true;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid p;
            if (!apply_58b(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            bool tok = true;
            for (const auto& te : task.te_in) {
                Grid p;
                if (!apply_58b(te, p)) { tok = false; break; }
                preds_out.push_back(std::move(p));
            }
            if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_58b(g, p) ? p : g; })) {
                name_out = "cpp_band_summary_m" + std::to_string(c_mode);
                return true;
            }
        }
    }

    return false;
}

static std::mutex g_skel_mu;
static std::unordered_map<uint64_t, std::vector<int>> g_skeleton_bank;

static uint64_t compute_task_skeleton_key(const Task& task) {
    bool same_dim = true, shrink = true, grow = true;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) same_dim = false;
        if (task.tr_out[i].h > task.tr_in[i].h || task.tr_out[i].w > task.tr_in[i].w) shrink = false;
        if (task.tr_out[i].h < task.tr_in[i].h || task.tr_out[i].w < task.tr_in[i].w) grow = false;
    }
    uint8_t bg0 = infer_bg(task.tr_in[0]);
    uint8_t bg_out0 = infer_bg(task.tr_out[0]);
    int cc_in = static_cast<int>(extract_components(task.tr_in[0], bg0, false, true).size());
    int cc_out = static_cast<int>(extract_components(task.tr_out[0], bg_out0, false, true).size());
    int cc_sign = (cc_out > cc_in) ? 2 : ((cc_out < cc_in) ? 1 : 0);
    return (static_cast<uint64_t>(same_dim) << 8) |
           (static_cast<uint64_t>(shrink) << 7) |
           (static_cast<uint64_t>(grow) << 6) |
           (static_cast<uint64_t>(cc_sign) << 3) |
           static_cast<uint64_t>(bg0 == 0 ? 1 : 0);
}

// ============================================================================
// Family 59: SIMD u64 Bitboard Relational & Enclosed-Ring/Hole Projector
// (`ARC-AGI-HIN`-style 15 x u64 bitboards with popcountll + ctzll, 0 weights)
// ============================================================================
struct BitGrid64 {
    int h = 0, w = 0;
    uint64_t planes[10][15] = {}; // color c in 0..9 -> 15 x 64-bit words (960 bits >= 30x30)
    uint64_t fg[15] = {};

    static BitGrid64 from_grid(const Grid& g, uint8_t bg = 0) {
        BitGrid64 b;
        b.h = g.h; b.w = g.w;
        int n = g.h * g.w;
        for (int i = 0; i < n; ++i) {
            uint8_t col = g.c[i];
            if (col < 10) {
                b.planes[col][i >> 6] |= (1ULL << (i & 63));
                if (col != bg) b.fg[i >> 6] |= (1ULL << (i & 63));
            }
        }
        return b;
    }

    int color_popcount(uint8_t col) const {
        if (col >= 10) return 0;
        int total = 0;
        for (int k = 0; k < 15; ++k) total += __builtin_popcountll(planes[col][k]);
        return total;
    }
};

static bool try_simd_bitboard_relational_rules(const Task& task, std::vector<Grid>& preds, std::string& prog_name) {
    if (task.tr_in.empty()) return false;

    // 59A: Divider cross (1 uniform row + 1 uniform col of div_col) -> 2x2 mirrored unique quadrant recolored to div_col
    {
        auto apply_div_mir = [](const Grid& x, Grid& out) -> bool {
            int h = x.h, w = x.w;
            if (h < 3 || w < 3) return false;
            int r_div = -1, c_div = -1;
            uint8_t dc = 255;
            for (int r = 0; r < h; ++r) {
                uint8_t c0 = x.at(r, 0);
                if (c0 == 0) continue;
                bool all_eq = true;
                for (int c = 1; c < w; ++c) if (x.at(r, c) != c0) { all_eq = false; break; }
                if (all_eq) {
                    if (r_div != -1) return false;
                    r_div = r; dc = c0;
                }
            }
            for (int c = 0; c < w; ++c) {
                if (x.at(0, c) != dc) continue;
                bool all_eq = true;
                for (int r = 1; r < h; ++r) if (x.at(r, c) != dc) { all_eq = false; break; }
                if (all_eq) {
                    if (c_div != -1) return false;
                    c_div = c;
                }
            }
            if (r_div <= 0 || r_div >= h - 1 || c_div <= 0 || c_div >= w - 1) return false;
            if (r_div * 2 + 1 != h || c_div * 2 + 1 != w) return false;
            int qh = r_div, qw = c_div;
            int nz_q = -1, nz_cnt = 0;
            int qr0[4] = {0, 0, r_div + 1, r_div + 1};
            int qc0[4] = {0, c_div + 1, 0, c_div + 1};
            for (int q = 0; q < 4; ++q) {
                bool has_fg = false;
                for (int r = 0; r < qh && !has_fg; ++r)
                    for (int c = 0; c < qw; ++c)
                        if (x.at(qr0[q] + r, qc0[q] + c) != 0) { has_fg = true; break; }
                if (has_fg) { nz_q = q; nz_cnt++; }
            }
            if (nz_cnt != 1) return false;
            int oh = 2 * qh, ow = 2 * qw;
            out = Grid{oh, ow};
            out.c.fill(0);
            for (int r = 0; r < qh; ++r) {
                for (int c = 0; c < qw; ++c) {
                    uint8_t v = x.at(qr0[nz_q] + r, qc0[nz_q] + c);
                    if (v != 0) {
                        int mr = (nz_q == 0 || nz_q == 1) ? r : (qh - 1 - r);
                        int mc = (nz_q == 0 || nz_q == 2) ? c : (qw - 1 - c);
                        out.set(mr, mc, dc);
                        out.set(mr, ow - 1 - mc, dc);
                        out.set(oh - 1 - mr, mc, dc);
                        out.set(oh - 1 - mr, ow - 1 - mc, dc);
                    }
                }
            }
            return true;
        };
        bool ok = true;
        for (int k = 0; k < task.n_tr; ++k) {
            Grid g;
            if (!apply_div_mir(task.tr_in[k], g) || !(g == task.tr_out[k])) { ok = false; break; }
        }
        if (ok) {
            std::vector<Grid> te(task.te_in.size());
            bool te_ok = true;
            for (size_t k = 0; k < task.te_in.size(); ++k) {
                if (!apply_div_mir(task.te_in[k], te[k])) { te_ok = false; break; }
            }
            if (te_ok) {
                preds = std::move(te);
                prog_name = "u64_div_quad_tile2x2_mir_divcol";
                return true;
            }
        }
    }

    // 59B: 3x3 enclosed ring center pixel -> 1x1 output
    {
        auto find_ring_center = [](const Grid& x, uint8_t& out_col) -> bool {
            int h = x.h, w = x.w;
            if (h < 3 || w < 3) return false;
            int hits = 0;
            uint8_t found = 0;
            for (int r = 1; r + 1 < h; ++r) {
                for (int c = 1; c + 1 < w; ++c) {
                    uint8_t rc = x.at(r - 1, c - 1);
                    if (rc == 0) continue;
                    bool ring = true;
                    for (int dr = -1; dr <= 1 && ring; ++dr) {
                        for (int dc = -1; dc <= 1; ++dc) {
                            if (dr == 0 && dc == 0) continue;
                            if (x.at(r + dr, c + dc) != rc) { ring = false; break; }
                        }
                    }
                    uint8_t ctr = x.at(r, c);
                    if (ring && ctr != rc && ctr != 0) {
                        if (hits == 0) found = ctr;
                        else if (found != ctr) return false;
                        hits++;
                    }
                }
            }
            if (hits == 1) { out_col = found; return true; }
            return false;
        };
        bool all_1x1 = true;
        for (int k = 0; k < task.n_tr; ++k) {
            if (task.tr_out[k].h != 1 || task.tr_out[k].w != 1) { all_1x1 = false; break; }
            uint8_t c_out = 0;
            if (!find_ring_center(task.tr_in[k], c_out) || task.tr_out[k].at(0, 0) != c_out) { all_1x1 = false; break; }
        }
        if (all_1x1) {
            std::vector<Grid> te(task.te_in.size());
            bool te_ok = true;
            for (size_t k = 0; k < task.te_in.size(); ++k) {
                uint8_t c_out = 0;
                if (!find_ring_center(task.te_in[k], c_out)) { te_ok = false; break; }
                te[k] = Grid{1, 1};
                te[k].c[0] = c_out;
            }
            if (te_ok) {
                preds = std::move(te);
                prog_name = "u64_ring_3x3_center";
                return true;
            }
        }
    }

    // 59C: Bitboard popcountll majority/minority foreground uniform grid fill
    {
        for (int mode = 0; mode < 2; ++mode) {
            auto pick_col = [&](const Grid& x, uint8_t& res) -> bool {
                BitGrid64 bg = BitGrid64::from_grid(x, 0);
                int best_cnt = (mode == 0) ? -1 : 10000;
                int best_c = -1;
                int ties = 0;
                for (int c = 1; c < 10; ++c) {
                    int cnt = bg.color_popcount(static_cast<uint8_t>(c));
                    if (cnt == 0) continue;
                    if ((mode == 0 && cnt > best_cnt) || (mode == 1 && cnt < best_cnt)) {
                        best_cnt = cnt; best_c = c; ties = 1;
                    } else if (cnt == best_cnt) {
                        ties++;
                    }
                }
                if (best_c < 0 || ties != 1) return false;
                res = static_cast<uint8_t>(best_c);
                return true;
            };
            bool ok = true;
            for (int k = 0; k < task.n_tr; ++k) {
                uint8_t fc = 0;
                if (!pick_col(task.tr_in[k], fc)) { ok = false; break; }
                Grid g{task.tr_out[k].h, task.tr_out[k].w};
                g.c.fill(fc);
                if (!(g == task.tr_out[k])) { ok = false; break; }
            }
            if (ok && task.tr_in[0].h == task.tr_out[0].h && task.tr_in[0].w == task.tr_out[0].w) {
                std::vector<Grid> te(task.te_in.size());
                bool te_ok = true;
                for (size_t k = 0; k < task.te_in.size(); ++k) {
                    uint8_t fc = 0;
                    if (!pick_col(task.te_in[k], fc)) { te_ok = false; break; }
                    te[k] = Grid{task.te_in[k].h, task.te_in[k].w};
                    te[k].c.fill(fc);
                }
                if (te_ok) {
                    preds = std::move(te);
                    prog_name = (mode == 0) ? "u64_popcnt_majority_fill" : "u64_popcnt_minority_fill";
                    return true;
                }
            }
        }
    }

    return false;
}

// =====================================================================
// Family 60 (A3): BG-Only Unobstructed Raycast / Cross / Periodicity Bridge
// Preserves all non-bg cells strictly; fills ONLY bg cells with unambiguous consensus.
// =====================================================================
static bool try_bg_only_ray_and_period_bridge(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
        uint8_t bg = infer_bg(task.tr_in[i]);
        bool any_diff = false;
        for (int r = 0; r < task.tr_in[i].h; ++r) {
            for (int c = 0; c < task.tr_in[i].w; ++c) {
                uint8_t iv = task.tr_in[i].at(r, c);
                uint8_t ov = task.tr_out[i].at(r, c);
                if (iv != bg && iv != ov) return false;
                if (iv != ov) any_diff = true;
            }
        }
        if (!any_diff) return false;
    }

    // Modes 0..2: Unobstructed same-color segment bridge (0=ortho, 1=diag, 2=all 4 axes; fill_col=0->endpoint color, else fixed color)
    for (int axis_mode = 0; axis_mode <= 2 && !task.expired(); ++axis_mode) {
        auto apply_bridge = [&](const Grid& in, Grid& out) -> bool {
            uint8_t bg = infer_bg(in);
            out = in;
            static const int drs[4] = {0, 1, 1, 1};
            static const int dcs[4] = {1, 0, 1, -1};
            int d_lo = (axis_mode == 1) ? 2 : 0;
            int d_hi = (axis_mode == 0) ? 2 : 4;
            for (int r = 0; r < in.h; ++r) {
                for (int c = 0; c < in.w; ++c) {
                    if (in.at(r, c) != bg) continue;
                    int hit_col = -1;
                    bool clash = false;
                    for (int d = d_lo; d < d_hi; ++d) {
                        int dr = drs[d], dc = dcs[d];
                        int c1 = -1, c2 = -1;
                        for (int s = 1; ; ++s) {
                            int rr = r - dr * s, cc = c - dc * s;
                            if (rr < 0 || rr >= in.h || cc < 0 || cc >= in.w) break;
                            uint8_t v = in.at(rr, cc);
                            if (v != bg) { c1 = v; break; }
                        }
                        if (c1 < 0) continue;
                        for (int s = 1; ; ++s) {
                            int rr = r + dr * s, cc = c + dc * s;
                            if (rr < 0 || rr >= in.h || cc < 0 || cc >= in.w) break;
                            uint8_t v = in.at(rr, cc);
                            if (v != bg) { c2 = v; break; }
                        }
                        if (c2 == c1) {
                            if (hit_col < 0) hit_col = c1;
                            else if (hit_col != c1) { clash = true; break; }
                        }
                    }
                    if (!clash && hit_col >= 0) out.set(r, c, static_cast<uint8_t>(hit_col));
                }
            }
            return true;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid p;
            if (!apply_bridge(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            for (const auto& te : task.te_in) {
                Grid p;
                apply_bridge(te, p);
                preds_out.push_back(std::move(p));
            }
            if (check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; apply_bridge(g, p); return p; })) {
                name_out = "cpp_bg_only_segment_bridge_m" + std::to_string(axis_mode);
                return true;
            }
        }
    }

    // Mode 3..4: Cardinal ray intersection cross fill (>=2 or >=3 cardinal rays hit same color k)
    for (int min_rays = 2; min_rays <= 3 && !task.expired(); ++min_rays) {
        auto apply_cross = [&](const Grid& in, Grid& out) -> bool {
            uint8_t bg = infer_bg(in);
            out = in;
            static const int dr4[4] = {-1, 1, 0, 0};
            static const int dc4[4] = {0, 0, -1, 1};
            for (int r = 0; r < in.h; ++r) {
                for (int c = 0; c < in.w; ++c) {
                    if (in.at(r, c) != bg) continue;
                    int cnt[10] = {};
                    for (int d = 0; d < 4; ++d) {
                        for (int s = 1; ; ++s) {
                            int rr = r + dr4[d] * s, cc = c + dc4[d] * s;
                            if (rr < 0 || rr >= in.h || cc < 0 || cc >= in.w) break;
                            uint8_t v = in.at(rr, cc);
                            if (v != bg) { if (v < 10) cnt[v]++; break; }
                        }
                    }
                    int win_c = -1, ties = 0;
                    for (int k = 0; k < 10; ++k) {
                        if (cnt[k] >= min_rays) { win_c = k; ties++; }
                    }
                    if (ties == 1 && win_c >= 0) out.set(r, c, static_cast<uint8_t>(win_c));
                }
            }
            return true;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid p;
            if (!apply_cross(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            for (const auto& te : task.te_in) {
                Grid p;
                apply_cross(te, p);
                preds_out.push_back(std::move(p));
            }
            if (check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; apply_cross(g, p); return p; })) {
                name_out = "cpp_bg_only_cardinal_cross_r" + std::to_string(min_rays);
                return true;
            }
        }
    }

    // Mode 5: Exact 2D periodic lattice completion on bg cells only
    {
        auto apply_period_bg = [&](const Grid& in, Grid& out) -> bool {
            uint8_t bg = infer_bg(in);
            int best_pr = -1, best_pc = -1;
            for (int pr = 1; pr <= in.h; ++pr) {
                for (int pc = 1; pc <= in.w; ++pc) {
                    if (pr == in.h && pc == in.w) continue;
                    if (pr > (in.h + 1) / 2 && pr != in.h) continue;
                    if (pc > (in.w + 1) / 2 && pc != in.w) continue;
                    bool ok_p = true;
                    std::vector<int> mod_col(pr * pc, -1);
                    for (int r = 0; r < in.h && ok_p; ++r) {
                        for (int c = 0; c < in.w; ++c) {
                            uint8_t v = in.at(r, c);
                            if (v == bg) continue;
                            int idx = (r % pr) * pc + (c % pc);
                            if (mod_col[idx] < 0) mod_col[idx] = v;
                            else if (mod_col[idx] != v) { ok_p = false; break; }
                        }
                    }
                    if (ok_p) {
                        bool fills_any = false;
                        for (int r = 0; r < in.h && !fills_any; ++r)
                            for (int c = 0; c < in.w; ++c)
                                if (in.at(r, c) == bg && mod_col[(r % pr) * pc + (c % pc)] >= 0) { fills_any = true; break; }
                        if (fills_any) { best_pr = pr; best_pc = pc; break; }
                    }
                }
                if (best_pr > 0) break;
            }
            if (best_pr < 0) return false;
            std::vector<int> mod_col(best_pr * best_pc, -1);
            for (int r = 0; r < in.h; ++r)
                for (int c = 0; c < in.w; ++c)
                    if (in.at(r, c) != bg) mod_col[(r % best_pr) * best_pc + (c % best_pc)] = in.at(r, c);
            out = in;
            for (int r = 0; r < in.h; ++r)
                for (int c = 0; c < in.w; ++c)
                    if (in.at(r, c) == bg && mod_col[(r % best_pr) * best_pc + (c % best_pc)] >= 0)
                        out.set(r, c, static_cast<uint8_t>(mod_col[(r % best_pr) * best_pc + (c % best_pc)]));
            return true;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid p;
            if (!apply_period_bg(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            bool tok = true;
            for (const auto& te : task.te_in) {
                Grid p;
                if (!apply_period_bg(te, p)) { tok = false; break; }
                preds_out.push_back(std::move(p));
            }
            if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_period_bg(g, p) ? p : g; })) {
                name_out = "cpp_bg_only_2d_period_bridge";
                return true;
            }
        }
    }
    return false;
}

// =====================================================================
// Family 61 (A3): Divider-Line Subgrid Panel Algebra & Broadcast
// Finds uniform non-bg divider rows/cols and applies reduce or template broadcast.
// =====================================================================
static bool try_divider_panel_algebra_and_broadcast(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;
    auto extract_panels = [](const Grid& in, uint8_t& bg_out, uint8_t& div_col, std::vector<std::pair<int, int>>& r_spans, std::vector<std::pair<int, int>>& c_spans) -> bool {
        bg_out = infer_bg(in);
        std::vector<int> div_r_cands, div_c_cands;
        int cand_d = -1;
        for (int r = 0; r < in.h; ++r) {
            uint8_t v0 = in.at(r, 0);
            if (v0 == bg_out) continue;
            bool unif = true;
            for (int c = 1; c < in.w; ++c) if (in.at(r, c) != v0) { unif = false; break; }
            if (unif) {
                if (cand_d < 0) cand_d = v0;
                if (cand_d == v0) div_r_cands.push_back(r);
            }
        }
        for (int c = 0; c < in.w; ++c) {
            uint8_t v0 = in.at(0, c);
            if (v0 == bg_out) continue;
            bool unif = true;
            for (int r = 1; r < in.h; ++r) if (in.at(r, c) != v0) { unif = false; break; }
            if (unif) {
                if (cand_d < 0) cand_d = v0;
                if (cand_d == v0) div_c_cands.push_back(c);
            }
        }
        if (cand_d < 0 || (div_r_cands.empty() && div_c_cands.empty())) return false;
        div_col = static_cast<uint8_t>(cand_d);
        r_spans.clear(); c_spans.clear();
        int cur = 0;
        for (int dr : div_r_cands) {
            if (dr > cur) r_spans.push_back({cur, dr});
            cur = dr + 1;
        }
        if (cur < in.h) r_spans.push_back({cur, in.h});
        cur = 0;
        for (int dc : div_c_cands) {
            if (dc > cur) c_spans.push_back({cur, dc});
            cur = dc + 1;
        }
        if (cur < in.w) c_spans.push_back({cur, in.w});
        if (r_spans.size() * c_spans.size() < 2) return false;
        int ph = r_spans[0].second - r_spans[0].first;
        int pw = c_spans[0].second - c_spans[0].first;
        if (ph < 1 || pw < 1) return false;
        for (auto& rs : r_spans) if (rs.second - rs.first != ph) return false;
        for (auto& cs : c_spans) if (cs.second - cs.first != pw) return false;
        return true;
    };

    // Part A: Divider-smaller panel reduce (output dim == panel dim (ph, pw))
    bool all_smaller_match = true;
    for (int i = 0; i < task.n_tr; ++i) {
        uint8_t bg, dc;
        std::vector<std::pair<int, int>> rs, cs;
        if (!extract_panels(task.tr_in[i], bg, dc, rs, cs)) { all_smaller_match = false; break; }
        int ph = rs[0].second - rs[0].first, pw = cs[0].second - cs[0].first;
        if (task.tr_out[i].h != ph || task.tr_out[i].w != pw) { all_smaller_match = false; break; }
    }
    if (all_smaller_match) {
        // Modes: 0=odd_parity_fg(out_c), 1=all_panels_fg(out_c), 2=any_panel_fg_rarest, 3=any_panel_fg_majority, 4=none_panel_fg(out_c)
        std::vector<uint8_t> cand_cols;
        for (int c = 0; c < 10; ++c) {
            for (int r = 0; r < task.tr_out[0].h; ++r)
                for (int cc = 0; cc < task.tr_out[0].w; ++cc)
                    if (task.tr_out[0].at(r, cc) == c) { cand_cols.push_back(static_cast<uint8_t>(c)); goto next_c61; }
            next_c61:;
        }
        for (int rmode = 0; rmode <= 4 && !task.expired(); ++rmode) {
            for (uint8_t fc : cand_cols) {
                if ((rmode == 2 || rmode == 3) && fc != cand_cols[0]) continue;
                auto apply_reduce = [&](const Grid& in, Grid& out) -> bool {
                    uint8_t bg, dc;
                    std::vector<std::pair<int, int>> rs, cs;
                    if (!extract_panels(in, bg, dc, rs, cs)) return false;
                    int ph = rs[0].second - rs[0].first, pw = cs[0].second - cs[0].first;
                    int np = static_cast<int>(rs.size() * cs.size());
                    out = Grid{ph, pw};
                    out.c.fill(bg);
                    for (int r = 0; r < ph; ++r) {
                        for (int c = 0; c < pw; ++c) {
                            int fg_n = 0;
                            int c_cnt[10] = {};
                            for (auto& rsp : rs) for (auto& csp : cs) {
                                uint8_t v = in.at(rsp.first + r, csp.first + c);
                                if (v != bg) { fg_n++; if (v < 10) c_cnt[v]++; }
                            }
                            if (rmode == 0) {
                                if ((fg_n % 2) == 1) out.set(r, c, fc);
                            } else if (rmode == 1) {
                                if (fg_n == np) out.set(r, c, fc);
                            } else if (rmode == 4) {
                                if (fg_n == 0) out.set(r, c, fc);
                            } else if (fg_n > 0) {
                                int pick = -1, best = (rmode == 2) ? 1000000 : -1, ties = 0;
                                for (int k = 0; k < 10; ++k) {
                                    if (c_cnt[k] <= 0) continue;
                                    if ((rmode == 2 && c_cnt[k] < best) || (rmode == 3 && c_cnt[k] > best)) {
                                        best = c_cnt[k]; pick = k; ties = 1;
                                    } else if (c_cnt[k] == best) ties++;
                                }
                                if (ties == 1 && pick >= 0) out.set(r, c, static_cast<uint8_t>(pick));
                                else return false;
                            }
                        }
                    }
                    return true;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid p;
                    if (!apply_reduce(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    bool tok = true;
                    for (const auto& te : task.te_in) {
                        Grid p;
                        if (!apply_reduce(te, p)) { tok = false; break; }
                        preds_out.push_back(std::move(p));
                    }
                    if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_reduce(g, p) ? p : g; })) {
                        name_out = "cpp_divider_panel_reduce_m" + std::to_string(rmode);
                        return true;
                    }
                }
            }
        }
    }

    // Part B: Same-dim divider panel template broadcast (copy richest/most-diverse panel onto panels with marker or empty)
    bool all_same_div = true;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) { all_same_div = false; break; }
        uint8_t bg, dc; std::vector<std::pair<int, int>> rs, cs;
        if (!extract_panels(task.tr_in[i], bg, dc, rs, cs)) { all_same_div = false; break; }
    }
    if (all_same_div) {
        for (int bmode = 0; bmode <= 1 && !task.expired(); ++bmode) {
            auto apply_bcast = [&](const Grid& in, Grid& out) -> bool {
                uint8_t bg, dc;
                std::vector<std::pair<int, int>> rs, cs;
                if (!extract_panels(in, bg, dc, rs, cs)) return false;
                int ph = rs[0].second - rs[0].first, pw = cs[0].second - cs[0].first;
                int best_pi = -1, best_sc = -1, ties = 0;
                int n_r = static_cast<int>(rs.size()), n_c = static_cast<int>(cs.size());
                for (int ri = 0; ri < n_r; ++ri) {
                    for (int ci = 0; ci < n_c; ++ci) {
                        int fg = 0; uint16_t cm = 0;
                        for (int r = 0; r < ph; ++r)
                            for (int c = 0; c < pw; ++c) {
                                uint8_t v = in.at(rs[ri].first + r, cs[ci].first + c);
                                if (v != bg) { fg++; if (v < 10) cm |= (1u << v); }
                            }
                        int sc = __builtin_popcount(cm) * 1024 + fg;
                        if (sc > best_sc) { best_sc = sc; best_pi = ri * n_c + ci; ties = 1; }
                        else if (sc == best_sc) ties++;
                    }
                }
                if (best_pi < 0 || ties != 1) return false;
                int sri = best_pi / n_c, sci = best_pi % n_c;
                out = in;
                for (int ri = 0; ri < n_r; ++ri) {
                    for (int ci = 0; ci < n_c; ++ci) {
                        if (ri == sri && ci == sci) continue;
                        // Determine single marker color in target panel (if any)
                        int mcol = -1; bool multi = false; int t_fg = 0;
                        for (int r = 0; r < ph; ++r)
                            for (int c = 0; c < pw; ++c) {
                                uint8_t v = in.at(rs[ri].first + r, cs[ci].first + c);
                                if (v != bg) {
                                    t_fg++;
                                    if (mcol < 0) mcol = v;
                                    else if (mcol != v) multi = true;
                                }
                            }
                        if (bmode == 0 && t_fg == 0) continue; // stamp only onto non-empty marked panels
                        if (bmode == 1 && (t_fg == 0 || multi)) continue; // recolor template to panel's unique marker
                        for (int r = 0; r < ph; ++r) {
                            for (int c = 0; c < pw; ++c) {
                                uint8_t sv = in.at(rs[sri].first + r, cs[sci].first + c);
                                if (sv != bg) {
                                    out.set(rs[ri].first + r, cs[ci].first + c, (bmode == 1 && mcol >= 0) ? static_cast<uint8_t>(mcol) : sv);
                                }
                            }
                        }
                    }
                }
                return true;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid p;
                if (!apply_bcast(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                bool tok = true;
                for (const auto& te : task.te_in) {
                    Grid p;
                    if (!apply_bcast(te, p)) { tok = false; break; }
                    preds_out.push_back(std::move(p));
                }
                if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_bcast(g, p) ? p : g; })) {
                    name_out = "cpp_divider_panel_bcast_m" + std::to_string(bmode);
                    return true;
                }
            }
        }
    }
    return false;
}

// =====================================================================
// Family 62 (A3): Closed-Domain Exact Cell Neighborhood Horn Induction
// Zero-contradiction deterministic feature->color induction across all training cells;
// abstains (FP=0) if any unseen feature key appears at test time.
// =====================================================================
static bool try_exact_cell_neighborhood_horn_induction(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
        if (task.tr_in[i] == task.tr_out[i]) return false;
    }

    auto compute_enclosed = [](const Grid& g, uint8_t bg) -> std::vector<uint8_t> {
        std::vector<uint8_t> reach(g.h * g.w, 0);
        std::vector<int> q;
        q.reserve(g.h * g.w);
        for (int r = 0; r < g.h; ++r) {
            for (int c : {0, g.w - 1}) {
                if (g.at(r, c) == bg && !reach[r * g.w + c]) { reach[r * g.w + c] = 1; q.push_back(r * g.w + c); }
            }
        }
        for (int c = 0; c < g.w; ++c) {
            for (int r : {0, g.h - 1}) {
                if (g.at(r, c) == bg && !reach[r * g.w + c]) { reach[r * g.w + c] = 1; q.push_back(r * g.w + c); }
            }
        }
        static const int dr4[4] = {-1, 1, 0, 0};
        static const int dc4[4] = {0, 0, -1, 1};
        for (size_t qi = 0; qi < q.size(); ++qi) {
            int r = q[qi] / g.w, c = q[qi] % g.w;
            for (int d = 0; d < 4; ++d) {
                int rr = r + dr4[d], cc = c + dc4[d];
                if (rr >= 0 && rr < g.h && cc >= 0 && cc < g.w && g.at(rr, cc) == bg && !reach[rr * g.w + cc]) {
                    reach[rr * g.w + cc] = 1;
                    q.push_back(rr * g.w + cc);
                }
            }
        }
        return reach;
    };

    for (int fmode = 0; fmode <= 2 && !task.expired(); ++fmode) {
        std::unordered_map<uint64_t, uint8_t> rule_map;
        bool consistent = true;

        auto cell_key = [&](const Grid& g, uint8_t bg, const std::vector<uint8_t>& reach, int r, int c) -> uint64_t {
            uint8_t cv = g.at(r, c);
            uint8_t is_bg = (cv == bg) ? 1 : 0;
            uint8_t enc = (is_bg && !reach[r * g.w + c]) ? 1 : 0;
            int n4_fg = 0, n8_fg = 0, n4_same = 0;
            uint32_t n4_pat = 0;
            static const int dr4[4] = {-1, 1, 0, 0};
            static const int dc4[4] = {0, 0, -1, 1};
            for (int d = 0; d < 4; ++d) {
                int rr = r + dr4[d], cc = c + dc4[d];
                uint32_t st = 3; // 3 = OOB
                if (rr >= 0 && rr < g.h && cc >= 0 && cc < g.w) {
                    uint8_t nv = g.at(rr, cc);
                    if (nv != bg) n4_fg++;
                    if (nv == cv) n4_same++;
                    st = (nv == bg) ? 0 : ((nv == cv) ? 1 : 2);
                }
                n4_pat = (n4_pat << 2) | st;
            }
            for (int dr = -1; dr <= 1; ++dr) {
                for (int dc = -1; dc <= 1; ++dc) {
                    if (dr == 0 && dc == 0) continue;
                    int rr = r + dr, cc = c + dc;
                    if (rr >= 0 && rr < g.h && cc >= 0 && cc < g.w && g.at(rr, cc) != bg) n8_fg++;
                }
            }
            if (fmode == 0) {
                return (uint64_t(cv) << 20) | (uint64_t(n4_fg) << 16) | (uint64_t(n8_fg) << 12) | (uint64_t(n4_same) << 8) | uint64_t(enc);
            } else if (fmode == 1) {
                return (uint64_t(cv) << 20) | (uint64_t(n4_pat) << 8) | (uint64_t(n8_fg) << 4) | uint64_t(enc);
            } else {
                // mode 2: exact relative 4-neighbor + diagonal-fg count + row/col fg presence
                int r_fg = 0, c_fg = 0;
                for (int cc = 0; cc < g.w; ++cc) if (cc != c && g.at(r, cc) != bg) { r_fg = 1; break; }
                for (int rr = 0; rr < g.h; ++rr) if (rr != r && g.at(rr, c) != bg) { c_fg = 1; break; }
                return (uint64_t(cv) << 24) | (uint64_t(n4_pat) << 12) | (uint64_t(n8_fg) << 4) | (uint64_t(r_fg) << 2) | (uint64_t(c_fg) << 1) | uint64_t(enc);
            }
        };

        for (int i = 0; i < task.n_tr && consistent; ++i) {
            const Grid& gi = task.tr_in[i];
            const Grid& go = task.tr_out[i];
            uint8_t bg = infer_bg(gi);
            auto reach = compute_enclosed(gi, bg);
            for (int r = 0; r < gi.h && consistent; ++r) {
                for (int c = 0; c < gi.w; ++c) {
                    uint64_t k = cell_key(gi, bg, reach, r, c);
                    uint8_t ov = go.at(r, c);
                    auto it = rule_map.find(k);
                    if (it == rule_map.end()) rule_map[k] = ov;
                    else if (it->second != ov) { consistent = false; break; }
                }
            }
        }
        if (!consistent || rule_map.empty()) continue;

        auto apply_horn = [&](const Grid& in, Grid& out) -> bool {
            uint8_t bg = infer_bg(in);
            auto reach = compute_enclosed(in, bg);
            out = Grid{in.h, in.w};
            for (int r = 0; r < in.h; ++r) {
                for (int c = 0; c < in.w; ++c) {
                    uint64_t k = cell_key(in, bg, reach, r, c);
                    auto it = rule_map.find(k);
                    if (it == rule_map.end()) return false; // closed-domain abstain on unseen signature!
                    out.set(r, c, it->second);
                }
            }
            return true;
        };

        preds_out.clear();
        bool tok = true;
        for (const auto& te : task.te_in) {
            Grid p;
            if (!apply_horn(te, p)) { tok = false; break; }
            preds_out.push_back(std::move(p));
        }
        if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_horn(g, p) ? p : g; })) {
            name_out = "cpp_exact_cell_horn_f" + std::to_string(fmode);
            return true;
        }
    }
    return false;
}

// =====================================================================
// Family 63 (G2): Color-Keyed Ray/Intersection Sweep & Dihedral Symmetry Completion
// Pure bg-only projections & orbit-consistent symmetry completion with FP=0 gating.
// =====================================================================
static bool try_color_keyed_ray_and_symmetry_completion(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
        uint8_t bg = infer_bg(task.tr_in[i]);
        bool any_diff = false;
        for (int r = 0; r < task.tr_in[i].h; ++r) {
            for (int c = 0; c < task.tr_in[i].w; ++c) {
                uint8_t iv = task.tr_in[i].at(r, c);
                uint8_t ov = task.tr_out[i].at(r, c);
                if (iv != bg && iv != ov) return false;
                if (iv != ov) any_diff = true;
            }
        }
        if (!any_diff) return false;
    }

    // Part A: Per-color learned directional sweep (0=none, 1=row, 2=col, 3=cross, 4=diag-X)
    {
        uint8_t bg0 = infer_bg(task.tr_in[0]);
        std::vector<int> col_mode(10, -1); // -1 = unseen
        for (int k = 0; k < 10; ++k) {
            if (k == bg0) continue;
            // Test each mode m in {1, 2, 3, 4, 0} for color k independently across all train pairs
            int best_m = -1;
            for (int m : {1, 2, 3, 4, 0}) {
                bool ok_m = true;
                bool saw_k = false;
                for (int i = 0; i < task.n_tr && ok_m; ++i) {
                    const Grid& gi = task.tr_in[i];
                    const Grid& go = task.tr_out[i];
                    uint8_t bg = infer_bg(gi);
                    if (k == bg) continue;
                    std::vector<std::pair<int, int>> pts;
                    for (int r = 0; r < gi.h; ++r)
                        for (int c = 0; c < gi.w; ++c)
                            if (gi.at(r, c) == k) pts.push_back({r, c});
                    if (pts.empty()) continue;
                    saw_k = true;
                    if (m == 0) continue;
                    for (auto [pr, pc] : pts) {
                        if (m == 1 || m == 3) {
                            for (int c = 0; c < gi.w && ok_m; ++c)
                                if (gi.at(pr, c) == bg && go.at(pr, c) != k) ok_m = false;
                        }
                        if (m == 2 || m == 3) {
                            for (int r = 0; r < gi.h && ok_m; ++r)
                                if (gi.at(r, pc) == bg && go.at(r, pc) != k) ok_m = false;
                        }
                        if (m == 4) {
                            for (int s = -std::max(gi.h, gi.w); s <= std::max(gi.h, gi.w) && ok_m; ++s) {
                                int r1 = pr + s, c1 = pc + s, r2 = pr + s, c2 = pc - s;
                                if (r1 >= 0 && r1 < gi.h && c1 >= 0 && c1 < gi.w && gi.at(r1, c1) == bg && go.at(r1, c1) != k) ok_m = false;
                                if (r2 >= 0 && r2 < gi.h && c2 >= 0 && c2 < gi.w && gi.at(r2, c2) == bg && go.at(r2, c2) != k) ok_m = false;
                            }
                        }
                    }
                }
                if (ok_m && saw_k) { best_m = m; break; }
            }
            if (best_m >= 0) col_mode[k] = best_m;
        }
        bool any_active = false;
        for (int k = 0; k < 10; ++k) if (col_mode[k] > 0) any_active = true;
        if (any_active) {
            auto apply_sweep = [&](const Grid& in, Grid& out) -> bool {
                uint8_t bg = infer_bg(in);
                out = in;
                for (int r = 0; r < in.h; ++r) {
                    for (int c = 0; c < in.w; ++c) {
                        uint8_t k = in.at(r, c);
                        if (k == bg || k >= 10) continue;
                        int m = col_mode[k];
                        if (m <= 0) continue;
                        if (m == 1 || m == 3) {
                            for (int cc = 0; cc < in.w; ++cc) if (in.at(r, cc) == bg) out.set(r, cc, k);
                        }
                        if (m == 2 || m == 3) {
                            for (int rr = 0; rr < in.h; ++rr) if (in.at(rr, c) == bg) out.set(rr, c, k);
                        }
                        if (m == 4) {
                            for (int s = -std::max(in.h, in.w); s <= std::max(in.h, in.w); ++s) {
                                int r1 = r + s, c1 = c + s, r2 = r + s, c2 = c - s;
                                if (r1 >= 0 && r1 < in.h && c1 >= 0 && c1 < in.w && in.at(r1, c1) == bg) out.set(r1, c1, k);
                                if (r2 >= 0 && r2 < in.h && c2 >= 0 && c2 < in.w && in.at(r2, c2) == bg) out.set(r2, c2, k);
                            }
                        }
                    }
                }
                return true;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid p;
                if (!apply_sweep(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                for (const auto& te : task.te_in) {
                    Grid p;
                    apply_sweep(te, p);
                    preds_out.push_back(std::move(p));
                }
                if (check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; apply_sweep(g, p); return p; })) {
                    name_out = "cpp_color_keyed_directional_sweep";
                    return true;
                }
            }
        }
    }

    // Part B: Row-Col Intersection Marker (if row r has color cr and col c has color cc, fill (r,c) with learned marker m)
    {
        std::vector<uint8_t> out_cols;
        for (int r = 0; r < task.tr_out[0].h; ++r)
            for (int c = 0; c < task.tr_out[0].w; ++c) {
                uint8_t v = task.tr_out[0].at(r, c);
                if (task.tr_in[0].at(r, c) != v && std::find(out_cols.begin(), out_cols.end(), v) == out_cols.end())
                    out_cols.push_back(v);
            }
        if (out_cols.size() == 1) {
            uint8_t mc = out_cols[0];
            for (int mode = 0; mode <= 1 && !task.expired(); ++mode) {
                auto apply_rc_inter = [&](const Grid& in, Grid& out) -> bool {
                    uint8_t bg = infer_bg(in);
                    std::vector<uint8_t> row_has(in.h, 0), col_has(in.w, 0);
                    for (int r = 0; r < in.h; ++r)
                        for (int c = 0; c < in.w; ++c)
                            if (in.at(r, c) != bg) { row_has[r] = 1; col_has[c] = 1; }
                    out = in;
                    for (int r = 0; r < in.h; ++r)
                        for (int c = 0; c < in.w; ++c)
                            if (in.at(r, c) == bg && row_has[r] && col_has[c]) {
                                if (mode == 0) out.set(r, c, mc);
                                else {
                                    // mode 1: only if row has single-pixel marker on border or isolated
                                    int rcnt = 0, ccnt = 0;
                                    for (int cc = 0; cc < in.w; ++cc) if (in.at(r, cc) != bg) rcnt++;
                                    for (int rr = 0; rr < in.h; ++rr) if (in.at(rr, c) != bg) ccnt++;
                                    if (rcnt == 1 && ccnt == 1) out.set(r, c, mc);
                                }
                            }
                    return true;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid p;
                    if (!apply_rc_inter(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    for (const auto& te : task.te_in) {
                        Grid p;
                        apply_rc_inter(te, p);
                        preds_out.push_back(std::move(p));
                    }
                    if (check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; apply_rc_inter(g, p); return p; })) {
                        name_out = "cpp_rc_intersection_marker_m" + std::to_string(mode);
                        return true;
                    }
                }
            }
        }
    }

    // Part C: Orbit-consistent Dihedral Symmetry Completion on bg cells (flip_h, flip_v, rot180, D4-hv, D4-all) with original color or learned fill color
    for (int sym_id = 0; sym_id <= 4 && !task.expired(); ++sym_id) {
        std::vector<int> fill_cands = {-1};
        for (int r = 0; r < task.tr_out[0].h; ++r)
            for (int c = 0; c < task.tr_out[0].w; ++c)
                if (task.tr_in[0].at(r, c) == infer_bg(task.tr_in[0]) && task.tr_out[0].at(r, c) != infer_bg(task.tr_in[0])) {
                    int fc = task.tr_out[0].at(r, c);
                    if (std::find(fill_cands.begin(), fill_cands.end(), fc) == fill_cands.end()) fill_cands.push_back(fc);
                }
        for (int fc : fill_cands) {
            auto apply_sym = [&](const Grid& in, Grid& out) -> bool {
                uint8_t bg = infer_bg(in);
                out = in;
                for (int r = 0; r < in.h; ++r) {
                    for (int c = 0; c < in.w; ++c) {
                        if (in.at(r, c) != bg) continue;
                        std::pair<int, int> orb[8];
                        int no = 0;
                        if (sym_id == 0) orb[no++] = {r, in.w - 1 - c};
                        else if (sym_id == 1) orb[no++] = {in.h - 1 - r, c};
                        else if (sym_id == 2) orb[no++] = {in.h - 1 - r, in.w - 1 - c};
                        else if (sym_id == 3) {
                            orb[no++] = {r, in.w - 1 - c};
                            orb[no++] = {in.h - 1 - r, c};
                            orb[no++] = {in.h - 1 - r, in.w - 1 - c};
                        } else if (in.h == in.w) {
                            orb[no++] = {r, in.w - 1 - c};
                            orb[no++] = {in.h - 1 - r, c};
                            orb[no++] = {in.h - 1 - r, in.w - 1 - c};
                            orb[no++] = {c, r};
                            orb[no++] = {c, in.w - 1 - r};
                            orb[no++] = {in.h - 1 - c, r};
                            orb[no++] = {in.h - 1 - c, in.w - 1 - r};
                        }
                        int val = -1;
                        for (int oi = 0; oi < no; ++oi) {
                            uint8_t v = in.at(orb[oi].first, orb[oi].second);
                            if (v != bg) {
                                if (val < 0) val = v;
                                else if (val != v) return false; // inconsistent orbit -> abstain
                            }
                        }
                        if (val >= 0) out.set(r, c, static_cast<uint8_t>(fc >= 0 ? fc : val));
                    }
                }
                return true;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid p;
                if (!apply_sym(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                bool tok = true;
                for (const auto& te : task.te_in) {
                    Grid p;
                    if (!apply_sym(te, p)) { tok = false; break; }
                    preds_out.push_back(std::move(p));
                }
                if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_sym(g, p) ? p : g; })) {
                    name_out = "cpp_bg_only_sym_complete_s" + std::to_string(sym_id);
                    return true;
                }
            }
        }
    }
    return false;
}

// =====================================================================
// Family 64 (G2): Component/Marker Crop, 1x1 Structural Predicate, & Alternating-Flip/Extrude Expansion
// =====================================================================
static bool try_component_crop_predicate_and_tile_extrap(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;

    // Part A: Marker-bounded interior/inclusive crop + tight-fg mirror concat crop
    for (int cmode = 0; cmode <= 3 && !task.expired(); ++cmode) {
        auto apply_crop = [&](const Grid& in, Grid& out) -> bool {
            uint8_t bg = infer_bg(in);
            int r0 = in.h, r1 = -1, c0 = in.w, c1 = -1;
            if (cmode == 0 || cmode == 1) {
                for (int r = 0; r < in.h; ++r)
                    for (int c = 0; c < in.w; ++c)
                        if (in.at(r, c) != bg) { r0 = std::min(r0, r); r1 = std::max(r1, r); c0 = std::min(c0, c); c1 = std::max(c1, c); }
                if (r1 < r0 || c1 < c0) return false;
                int bh = r1 - r0 + 1, bw = c1 - c0 + 1;
                if (cmode == 0) {
                    if (bh == in.h && bw == in.w) return false;
                    out = Grid{bh, bw};
                    for (int r = 0; r < bh; ++r)
                        for (int c = 0; c < bw; ++c)
                            out.set(r, c, in.at(r0 + r, c0 + c));
                } else {
                    if (bw * 2 > MAX_DIM) return false;
                    out = Grid{bh, bw * 2};
                    for (int r = 0; r < bh; ++r)
                        for (int c = 0; c < bw; ++c) {
                            uint8_t v = in.at(r0 + r, c0 + c);
                            out.set(r, c, v);
                            out.set(r, bw * 2 - 1 - c, v);
                        }
                }
                return true;
            } else {
                // cmode 2/3: unique smallest/rarest color marker bbox crop (2=inclusive, 3=strictly interior)
                int cnt[10] = {};
                for (int r = 0; r < in.h; ++r)
                    for (int c = 0; c < in.w; ++c)
                        if (in.at(r, c) != bg && in.at(r, c) < 10) cnt[in.at(r, c)]++;
                int mc = -1, min_n = 1000000, ties = 0;
                for (int k = 0; k < 10; ++k) {
                    if (cnt[k] >= 2 && cnt[k] <= 4) {
                        if (cnt[k] < min_n) { min_n = cnt[k]; mc = k; ties = 1; }
                        else if (cnt[k] == min_n) ties++;
                    }
                }
                if (mc < 0 || ties != 1) return false;
                for (int r = 0; r < in.h; ++r)
                    for (int c = 0; c < in.w; ++c)
                        if (in.at(r, c) == mc) { r0 = std::min(r0, r); r1 = std::max(r1, r); c0 = std::min(c0, c); c1 = std::max(c1, c); }
                if (cmode == 3) { r0++; r1--; c0++; c1--; }
                if (r1 < r0 || c1 < c0) return false;
                int bh = r1 - r0 + 1, bw = c1 - c0 + 1;
                if (bh == in.h && bw == in.w) return false;
                out = Grid{bh, bw};
                for (int r = 0; r < bh; ++r)
                    for (int c = 0; c < bw; ++c)
                        out.set(r, c, in.at(r0 + r, c0 + c));
                return true;
            }
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid p;
            if (!apply_crop(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            bool tok = true;
            for (const auto& te : task.te_in) {
                Grid p;
                if (!apply_crop(te, p)) { tok = false; break; }
                preds_out.push_back(std::move(p));
            }
            if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_crop(g, p) ? p : g; })) {
                name_out = "cpp_fg_marker_crop_m" + std::to_string(cmode);
                return true;
            }
        }
    }

    // Part B: 1x1 Exact Structural Predicate (requires >= 3 training examples with both True & False outcomes)
    bool all_1x1 = (task.n_tr >= 3);
    for (int i = 0; i < task.n_tr && all_1x1; ++i)
        if (task.tr_out[i].h != 1 || task.tr_out[i].w != 1) all_1x1 = false;
    if (all_1x1) {
        for (int pred_id = 0; pred_id <= 3 && !task.expired(); ++pred_id) {
            auto eval_pred = [&](const Grid& g) -> bool {
                uint8_t bg = infer_bg(g);
                if (pred_id == 0) {
                    // has_2x2_uniform_fg_block
                    for (int r = 0; r + 1 < g.h; ++r)
                        for (int c = 0; c + 1 < g.w; ++c) {
                            uint8_t v = g.at(r, c);
                            if (v != bg && g.at(r + 1, c) == v && g.at(r, c + 1) == v && g.at(r + 1, c + 1) == v) return true;
                        }
                    return false;
                } else if (pred_id == 1) {
                    // is_sym_hv (flip_h && flip_v)
                    for (int r = 0; r < g.h; ++r)
                        for (int c = 0; c < g.w; ++c)
                            if (g.at(r, c) != g.at(r, g.w - 1 - c) || g.at(r, c) != g.at(g.h - 1 - r, c)) return false;
                    return true;
                } else if (pred_id == 2) {
                    // has_enclosed_bg_hole
                    std::vector<uint8_t> vis(g.h * g.w, 0);
                    std::vector<int> q;
                    for (int r = 0; r < g.h; ++r) for (int c : {0, g.w - 1}) if (g.at(r, c) == bg && !vis[r * g.w + c]) { vis[r * g.w + c] = 1; q.push_back(r * g.w + c); }
                    for (int c = 0; c < g.w; ++c) for (int r : {0, g.h - 1}) if (g.at(r, c) == bg && !vis[r * g.w + c]) { vis[r * g.w + c] = 1; q.push_back(r * g.w + c); }
                    static const int dr4[4] = {-1, 1, 0, 0}, dc4[4] = {0, 0, -1, 1};
                    for (size_t qi = 0; qi < q.size(); ++qi) {
                        int r = q[qi] / g.w, c = q[qi] % g.w;
                        for (int d = 0; d < 4; ++d) {
                            int rr = r + dr4[d], cc = c + dc4[d];
                            if (rr >= 0 && rr < g.h && cc >= 0 && cc < g.w && g.at(rr, cc) == bg && !vis[rr * g.w + cc]) { vis[rr * g.w + cc] = 1; q.push_back(rr * g.w + cc); }
                        }
                    }
                    for (int r = 0; r < g.h; ++r) for (int c = 0; c < g.w; ++c) if (g.at(r, c) == bg && !vis[r * g.w + c]) return true;
                    return false;
                } else {
                    // all_fg_single_4comp
                    auto comps = extract_components(g, bg, false, false);
                    return comps.size() == 1;
                }
            };
            int c_true = -1, c_false = -1;
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                bool b = eval_pred(task.tr_in[i]);
                uint8_t ov = task.tr_out[i].at(0, 0);
                if (b) { if (c_true < 0) c_true = ov; else if (c_true != ov) { ok = false; break; } }
                else { if (c_false < 0) c_false = ov; else if (c_false != ov) { ok = false; break; } }
            }
            if (ok && c_true >= 0 && c_false >= 0 && c_true != c_false) {
                auto apply_1x1 = [&](const Grid& in, Grid& out) -> bool {
                    out = Grid{1, 1};
                    out.set(0, 0, static_cast<uint8_t>(eval_pred(in) ? c_true : c_false));
                    return true;
                };
                preds_out.clear();
                for (const auto& te : task.te_in) {
                    Grid p;
                    apply_1x1(te, p);
                    preds_out.push_back(std::move(p));
                }
                if (check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; apply_1x1(g, p); return p; })) {
                    name_out = "cpp_1x1_structural_pred_p" + std::to_string(pred_id);
                    return true;
                }
            }
        }
    }

    // Part C: Larger-grid Edge Extrusion ((h+2)x(w+2)) & Alternating-Flip 2x2 / 1D Periodic Extension
    bool all_extrude = true;
    for (int i = 0; i < task.n_tr; ++i)
        if (task.tr_out[i].h != task.tr_in[i].h + 2 || task.tr_out[i].w != task.tr_in[i].w + 2) { all_extrude = false; break; }
    if (all_extrude && task.tr_in[0].h + 2 <= MAX_DIM && task.tr_in[0].w + 2 <= MAX_DIM) {
        auto apply_extrude = [&](const Grid& in, Grid& out) -> bool {
            if (in.h + 2 > MAX_DIM || in.w + 2 > MAX_DIM) return false;
            out = Grid{in.h + 2, in.w + 2};
            for (int r = 0; r < out.h; ++r) {
                int sr = std::max(0, std::min(in.h - 1, r - 1));
                for (int c = 0; c < out.w; ++c) {
                    int sc = std::max(0, std::min(in.w - 1, c - 1));
                    out.set(r, c, in.at(sr, sc));
                }
            }
            return true;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid p;
            if (!apply_extrude(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            bool tok = true;
            for (const auto& te : task.te_in) {
                Grid p;
                if (!apply_extrude(te, p)) { tok = false; break; }
                preds_out.push_back(std::move(p));
            }
            if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_extrude(g, p) ? p : g; })) {
                name_out = "cpp_edge_extrude_pad1";
                return true;
            }
        }
    }

    // 2x2 / 1x2 Alternating-Flip Mirror Tile
    for (int tmode = 0; tmode <= 2 && !task.expired(); ++tmode) {
        auto apply_mtile = [&](const Grid& in, Grid& out) -> bool {
            int mr = (tmode == 1) ? 1 : 2;
            int mc = (tmode == 2) ? 1 : 2;
            if (in.h * mr > MAX_DIM || in.w * mc > MAX_DIM) return false;
            out = Grid{in.h * mr, in.w * mc};
            for (int tr = 0; tr < mr; ++tr) {
                for (int tc = 0; tc < mc; ++tc) {
                    for (int r = 0; r < in.h; ++r) {
                        for (int c = 0; c < in.w; ++c) {
                            int sr = (tr % 2 == 1) ? (in.h - 1 - r) : r;
                            int sc = (tc % 2 == 1) ? (in.w - 1 - c) : c;
                            out.set(tr * in.h + r, tc * in.w + c, in.at(sr, sc));
                        }
                    }
                }
            }
            return true;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid p;
            if (!apply_mtile(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            bool tok = true;
            for (const auto& te : task.te_in) {
                Grid p;
                if (!apply_mtile(te, p)) { tok = false; break; }
                preds_out.push_back(std::move(p));
            }
            if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_mtile(g, p) ? p : g; })) {
                name_out = "cpp_alternating_mirror_tile_m" + std::to_string(tmode);
                return true;
            }
        }
    }

    return false;
}

// ============================================================================
// Family 65: Per-Object Parameterized Combinators (`map_objects`),
// 4-Fold Rotational/Dihedral Diff-Color Completion, & Orthogonal Bar Attraction
// ============================================================================
static bool try_object_map_and_rot_sym_combinators(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }

    // Part A: 4-Fold Rotational / Dihedral Completion (partner color OR learned new diff color)
    {
        std::vector<uint8_t> new_cols;
        for (int i = 0; i < task.n_tr; ++i) {
            for (int r = 0; r < task.tr_in[i].h; ++r) {
                for (int c = 0; c < task.tr_in[i].w; ++c) {
                    uint8_t iv = task.tr_in[i].at(r, c), ov = task.tr_out[i].at(r, c);
                    if (iv != ov && std::find(new_cols.begin(), new_cols.end(), ov) == new_cols.end()) {
                        new_cols.push_back(ov);
                    }
                }
            }
        }
        // Sym mode: 0 = 4-way rot90/180/270, 1 = rot180, 2 = hflip+vflip
        for (int smode = 0; smode <= 2 && !task.expired(); ++smode) {
            for (int cmode = 0; cmode <= 1; ++cmode) {
                if (cmode == 1 && new_cols.size() != 1) continue;
                uint8_t fill_c = (cmode == 1) ? new_cols[0] : 0;
                auto apply_sym = [&](const Grid& in, Grid& out) -> bool {
                    int H = in.h, W = in.w;
                    if (smode == 0 && H != W) return false;
                    uint8_t bg = infer_bg(in);
                    out = in;
                    bool any_ch = false;
                    for (int r = 0; r < H; ++r) {
                        for (int c = 0; c < W; ++c) {
                            if (in.at(r, c) != bg) continue;
                            uint8_t partner = bg;
                            if (smode == 0) {
                                int rr[3] = {W - 1 - c, H - 1 - r, c};
                                int cc[3] = {r, W - 1 - c, H - 1 - r};
                                for (int k = 0; k < 3; ++k) {
                                    uint8_t v = in.at(rr[k], cc[k]);
                                    if (v != bg) { partner = v; break; }
                                }
                            } else if (smode == 1) {
                                uint8_t v = in.at(H - 1 - r, W - 1 - c);
                                if (v != bg) partner = v;
                            } else {
                                uint8_t v1 = in.at(H - 1 - r, c);
                                uint8_t v2 = in.at(r, W - 1 - c);
                                uint8_t v3 = in.at(H - 1 - r, W - 1 - c);
                                if (v1 != bg) partner = v1;
                                else if (v2 != bg) partner = v2;
                                else if (v3 != bg) partner = v3;
                            }
                            if (partner != bg) {
                                out.set(r, c, (cmode == 1) ? fill_c : partner);
                                any_ch = true;
                            }
                        }
                    }
                    return any_ch;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid p;
                    if (!apply_sym(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    bool tok = true;
                    for (const auto& te : task.te_in) {
                        Grid p;
                        if (!apply_sym(te, p)) { tok = false; break; }
                        preds_out.push_back(std::move(p));
                    }
                    if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_sym(g, p) ? p : g; })) {
                        name_out = "cpp_rot_sym_complete_s" + std::to_string(smode) + "_c" + std::to_string(cmode);
                        return true;
                    }
                }
            }
        }
    }

    // Part B: Per-Object Predicate `map_objects` Recolor / Erase / BBox-Interior Fill
    // Predicates: 0=is_max_area, 1=is_min_area, 2=touches_border, 3=not_touches_border,
    //             4=is_rect_bbox, 5=has_non_full_bbox, 6=area_eq_1, 7=unique_shape_hash
    for (int conn8 = 0; conn8 <= 1 && !task.expired(); ++conn8) {
        for (int pred = 0; pred <= 7 && !task.expired(); ++pred) {
            for (int act = 0; act <= 2; ++act) { // 0=recolor_cells, 1=erase_to_bg, 2=fill_bbox_bg_only
                uint8_t learned_c = 255;
                bool consistent = true;
                for (int i = 0; i < task.n_tr && consistent; ++i) {
                    const Grid& gi = task.tr_in[i];
                    const Grid& go = task.tr_out[i];
                    uint8_t bg = infer_bg(gi);
                    auto comps = extract_components(gi, bg, conn8 != 0, true);
                    if (comps.size() < 2) { consistent = false; break; }
                    int mx_a = 0, mn_a = 1 << 30;
                    std::unordered_map<uint64_t, int> sh_cnt;
                    for (const auto& cp : comps) {
                        mx_a = std::max(mx_a, cp.area);
                        mn_a = std::min(mn_a, cp.area);
                        sh_cnt[cp.shape_hash]++;
                    }
                    auto match_p = [&](const Component& cp) -> bool {
                        int bh = cp.max_r - cp.min_r + 1, bw = cp.max_c - cp.min_c + 1;
                        if (pred == 0) return cp.area == mx_a;
                        if (pred == 1) return cp.area == mn_a;
                        if (pred == 2) return cp.touches_border;
                        if (pred == 3) return !cp.touches_border;
                        if (pred == 4) return cp.area == bh * bw;
                        if (pred == 5) return cp.area < bh * bw;
                        if (pred == 6) return cp.area == 1;
                        return sh_cnt[cp.shape_hash] == 1;
                    };
                    if (act == 1) {
                        // erase matching to bg
                        Grid pred_g = gi;
                        for (const auto& cp : comps)
                            if (match_p(cp))
                                for (auto [r, c] : cp.cells) pred_g.set(r, c, bg);
                        if (!(pred_g == go)) consistent = false;
                    } else {
                        for (const auto& cp : comps) {
                            if (!match_p(cp)) continue;
                            if (act == 0) {
                                for (auto [r, c] : cp.cells) {
                                    uint8_t ov = go.at(r, c);
                                    if (learned_c == 255) learned_c = ov;
                                    else if (learned_c != ov) { consistent = false; break; }
                                }
                            } else {
                                for (int r = cp.min_r; r <= cp.max_r && consistent; ++r)
                                    for (int c = cp.min_c; c <= cp.max_c && consistent; ++c)
                                        if (gi.at(r, c) == bg) {
                                            uint8_t ov = go.at(r, c);
                                            if (ov != bg) {
                                                if (learned_c == 255) learned_c = ov;
                                                else if (learned_c != ov) consistent = false;
                                            }
                                        }
                            }
                        }
                    }
                }
                if (!consistent) continue;
                if (act != 1 && learned_c == 255) continue;
                auto apply_map = [&](const Grid& in, Grid& out) -> bool {
                    uint8_t bg = infer_bg(in);
                    auto comps = extract_components(in, bg, conn8 != 0, true);
                    if (comps.empty()) return false;
                    int mx_a = 0, mn_a = 1 << 30;
                    std::unordered_map<uint64_t, int> sh_cnt;
                    for (const auto& cp : comps) {
                        mx_a = std::max(mx_a, cp.area);
                        mn_a = std::min(mn_a, cp.area);
                        sh_cnt[cp.shape_hash]++;
                    }
                    auto match_p = [&](const Component& cp) -> bool {
                        int bh = cp.max_r - cp.min_r + 1, bw = cp.max_c - cp.min_c + 1;
                        if (pred == 0) return cp.area == mx_a;
                        if (pred == 1) return cp.area == mn_a;
                        if (pred == 2) return cp.touches_border;
                        if (pred == 3) return !cp.touches_border;
                        if (pred == 4) return cp.area == bh * bw;
                        if (pred == 5) return cp.area < bh * bw;
                        if (pred == 6) return cp.area == 1;
                        return sh_cnt[cp.shape_hash] == 1;
                    };
                    out = in;
                    for (const auto& cp : comps) {
                        if (!match_p(cp)) continue;
                        if (act == 1) {
                            for (auto [r, c] : cp.cells) out.set(r, c, bg);
                        } else if (act == 0) {
                            for (auto [r, c] : cp.cells) out.set(r, c, learned_c);
                        } else {
                            for (int r = cp.min_r; r <= cp.max_r; ++r)
                                for (int c = cp.min_c; c <= cp.max_c; ++c)
                                    if (in.at(r, c) == bg) out.set(r, c, learned_c);
                        }
                    }
                    return !(out == in);
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid p;
                    if (!apply_map(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    bool tok = true;
                    for (const auto& te : task.te_in) {
                        Grid p;
                        if (!apply_map(te, p)) { tok = false; break; }
                        preds_out.push_back(std::move(p));
                    }
                    if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_map(g, p) ? p : g; })) {
                        name_out = "cpp_map_objects_p" + std::to_string(pred) + "_a" + std::to_string(act);
                        return true;
                    }
                }
            }
        }
    }

    // Part C: Orthogonal Object-to-Matching-Color-Bar Attraction (with unmatched erase option)
    for (int erase_unmatched = 0; erase_unmatched <= 1 && !task.expired(); ++erase_unmatched) {
        auto apply_attract = [&](const Grid& in, Grid& out) -> bool {
            uint8_t bg = infer_bg(in);
            auto comps = extract_components(in, bg, false, true);
            if (comps.size() < 2) return false;
            std::vector<int> bar_idxs;
            for (int idx = 0; idx < static_cast<int>(comps.size()); ++idx) {
                const auto& cp = comps[idx];
                int bh = cp.max_r - cp.min_r + 1, bw = cp.max_c - cp.min_c + 1;
                if ((bh == 1 && bw >= 4 && cp.area == bw) || (bw == 1 && bh >= 4 && cp.area == bh)) {
                    bar_idxs.push_back(idx);
                }
            }
            if (bar_idxs.empty()) return false;
            out = in;
            bool moved = false;
            for (int idx = 0; idx < static_cast<int>(comps.size()); ++idx) {
                if (std::find(bar_idxs.begin(), bar_idxs.end(), idx) != bar_idxs.end()) continue;
                const auto& cp = comps[idx];
                // Find a bar of the same color aligned in rows or cols
                int best_dr = 0, best_dc = 0, best_dist = 1 << 30;
                bool found_bar = false;
                for (int bi : bar_idxs) {
                    const auto& bar = comps[bi];
                    if (bar.color != cp.color) continue;
                    int bh = bar.max_r - bar.min_r + 1, bw = bar.max_c - bar.min_c + 1;
                    if (bh == 1 && cp.min_c >= bar.min_c && cp.max_c <= bar.max_c) {
                        int d = (cp.max_r < bar.min_r) ? (bar.min_r - 1 - cp.max_r) : (cp.min_r - (bar.max_r + 1));
                        int dr = (cp.max_r < bar.min_r) ? d : -d;
                        if (d >= 0 && d < best_dist) { best_dist = d; best_dr = dr; best_dc = 0; found_bar = true; }
                    } else if (bw == 1 && cp.min_r >= bar.min_r && cp.max_r <= bar.max_r) {
                        int d = (cp.max_c < bar.min_c) ? (bar.min_c - 1 - cp.max_c) : (cp.min_c - (bar.max_c + 1));
                        int dc = (cp.max_c < bar.min_c) ? d : -d;
                        if (d >= 0 && d < best_dist) { best_dist = d; best_dr = 0; best_dc = dc; found_bar = true; }
                    }
                }
                if (found_bar) {
                    if (best_dr != 0 || best_dc != 0) {
                        for (auto [r, c] : cp.cells) out.set(r, c, bg);
                        for (auto [r, c] : cp.cells) {
                            int nr = r + best_dr, nc = c + best_dc;
                            if (nr >= 0 && nr < in.h && nc >= 0 && nc < in.w) out.set(nr, nc, cp.color);
                        }
                        moved = true;
                    }
                } else if (erase_unmatched) {
                    for (auto [r, c] : cp.cells) out.set(r, c, bg);
                    moved = true;
                }
            }
            return moved;
        };
        bool ok = true;
        for (int i = 0; i < task.n_tr; ++i) {
            Grid p;
            if (!apply_attract(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
        }
        if (ok) {
            preds_out.clear();
            bool tok = true;
            for (const auto& te : task.te_in) {
                Grid p;
                if (!apply_attract(te, p)) { tok = false; break; }
                preds_out.push_back(std::move(p));
            }
            if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_attract(g, p) ? p : g; })) {
                name_out = "cpp_attract_bar_e" + std::to_string(erase_unmatched);
                return true;
            }
        }
    }

    return false;
}

// Family 66: ARC-AGI-2 Object-Count-Changing Relational Replicator & BBox-Affine Stamp
static bool try_relational_object_tree_stamp_and_count_extrap(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }
    // Extract both constant (dr, dc) shifts and object-bbox-relative affine shifts (mh*bh + ch, mw*bw + cw)
    struct ShiftModel {
        bool relative;
        int dr, dc;      // constant shift when !relative, else (ch, cw)
        int mh, mw;      // multipliers of object (bh, bw) when relative
    };
    std::vector<ShiftModel> models;
    {
        uint8_t bg0 = infer_bg(task.tr_in[0]);
        auto ic0 = extract_components(task.tr_in[0], bg0, true, true);
        auto oc0 = extract_components(task.tr_out[0], infer_bg(task.tr_out[0]), true, true);
        if (ic0.empty() || oc0.size() <= ic0.size() || ic0.size() > 16 || oc0.size() > 48) return false;
        std::vector<std::pair<int, int>> raw_vecs;
        for (const auto& sc : ic0) {
            int bh = std::max(1, sc.max_r - sc.min_r + 1);
            int bw = std::max(1, sc.max_c - sc.min_c + 1);
            for (const auto& dc : oc0) {
                if (sc.area != dc.area) continue;
                int dr = dc.min_r - sc.min_r;
                int dc_off = dc.min_c - sc.min_c;
                if (dr == 0 && dc_off == 0) continue;
                if (std::find(raw_vecs.begin(), raw_vecs.end(), std::make_pair(dr, dc_off)) == raw_vecs.end()) {
                    raw_vecs.push_back({dr, dc_off});
                    models.push_back({false, dr, dc_off, 0, 0});
                    // Check bbox-relative decomposition (dr = mh*bh + ch, dc_off = mw*bw + cw)
                    for (int mh = -1; mh <= 2; ++mh) {
                        int ch = dr - mh * bh;
                        if (std::abs(ch) > 2) continue;
                        for (int mw = -1; mw <= 2; ++mw) {
                            if (mh == 0 && mw == 0) continue;
                            int cw = dc_off - mw * bw;
                            if (std::abs(cw) > 2) continue;
                            models.push_back({true, ch, cw, mh, mw});
                        }
                    }
                    if (raw_vecs.size() >= 12) break;
                }
            }
            if (raw_vecs.size() >= 12) break;
        }
    }
    if (models.empty()) return false;

    for (const auto& m : models) {
        if (task.expired()) break;
        for (int repeat_k = 1; repeat_k <= 3; ++repeat_k) {
            for (int recolor_mode = 0; recolor_mode <= 1; ++recolor_mode) {
                auto apply_rep = [&](const Grid& in, Grid& out) -> bool {
                    uint8_t bg = infer_bg(in);
                    auto comps = extract_components(in, bg, true, true);
                    if (comps.empty()) return false;
                    out = in;
                    for (const auto& cp : comps) {
                        int bh = std::max(1, cp.max_r - cp.min_r + 1);
                        int bw = std::max(1, cp.max_c - cp.min_c + 1);
                        int base_dr = m.relative ? (m.mh * bh + m.dr) : m.dr;
                        int base_dc = m.relative ? (m.mw * bw + m.dc) : m.dc;
                        for (int step = 1; step <= repeat_k; ++step) {
                            int sr = base_dr * step;
                            int sc = base_dc * step;
                            for (auto [r, c] : cp.cells) {
                                int nr = r + sr, nc = c + sc;
                                if (nr >= 0 && nr < in.h && nc >= 0 && nc < in.w) {
                                    uint8_t val = recolor_mode ? in.at(r, c) : cp.color;
                                    if (out.at(nr, nc) == bg) out.set(nr, nc, val);
                                }
                            }
                        }
                    }
                    return true;
                };
                bool ok = true;
                for (int i = 0; i < task.n_tr; ++i) {
                    Grid p;
                    if (!apply_rep(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
                }
                if (ok) {
                    preds_out.clear();
                    bool tok = true;
                    for (const auto& te : task.te_in) {
                        Grid p;
                        if (!apply_rep(te, p)) { tok = false; break; }
                        preds_out.push_back(std::move(p));
                    }
                    if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_rep(g, p) ? p : g; })) {
                        name_out = std::string(m.relative ? "cpp_rel_obj_bbox_stamp_k" : "cpp_rel_obj_tree_stamp_k") + std::to_string(repeat_k);
                        return true;
                    }
                }
            }
        }
    }
    return false;
}

// Family 67: ARC-AGI-2 Exact 2D Periodic Band / Tile Completion & Occlusion Repair
static bool try_periodic_2d_band_infill_and_repair(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 1 || task.expired()) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
    }
    auto find_period_for_grid = [&](const Grid& in, uint8_t bg, int& best_pr, int& best_pc) -> bool {
        int max_pr = std::min(in.h, 12);
        int max_pc = std::min(in.w, 12);
        int best_area = 1e9;
        best_pr = best_pc = 0;
        for (int pr = 1; pr <= max_pr; ++pr) {
            for (int pc = 1; pc <= max_pc; ++pc) {
                if (pr == in.h && pc == in.w) continue;
                if (pr * pc >= best_area) continue;
                std::vector<int> tile((size_t)(pr * pc), -1);
                bool consistent = true;
                int non_bg_filled = 0;
                for (int r = 0; r < in.h && consistent; ++r) {
                    for (int c = 0; c < in.w; ++c) {
                        uint8_t v = in.at(r, c);
                        if (v == bg) continue;
                        int tidx = (r % pr) * pc + (c % pc);
                        if (tile[tidx] == -1) {
                            tile[tidx] = static_cast<int>(v);
                            non_bg_filled++;
                        } else if (tile[tidx] != static_cast<int>(v)) {
                            consistent = false;
                            break;
                        }
                    }
                }
                if (consistent && non_bg_filled > 0) {
                    bool all_tile_known = true;
                    for (int tv : tile) {
                        if (tv == -1) { all_tile_known = false; break; }
                    }
                    if (all_tile_known) {
                        best_area = pr * pc;
                        best_pr = pr;
                        best_pc = pc;
                    }
                }
            }
        }
        return best_pr > 0 && best_pc > 0;
    };

    // Test candidate hole/occluded color: 0 (standard ARC empty) and infer_bg(in)
    for (int bg_mode = 0; bg_mode <= 1 && !task.expired(); ++bg_mode) {
        for (int fill_only_bg = 0; fill_only_bg <= 1; ++fill_only_bg) {
            auto apply_periodic = [&](const Grid& in, Grid& out) -> bool {
                uint8_t bg = (bg_mode == 0) ? 0 : infer_bg(in);
                int pr = 0, pc = 0;
                if (!find_period_for_grid(in, bg, pr, pc)) return false;
                std::vector<int> tile((size_t)(pr * pc), static_cast<int>(bg));
                for (int r = 0; r < in.h; ++r) {
                    for (int c = 0; c < in.w; ++c) {
                        uint8_t v = in.at(r, c);
                        if (v != bg) tile[(r % pr) * pc + (c % pc)] = static_cast<int>(v);
                    }
                }
                out = in;
                for (int r = 0; r < in.h; ++r) {
                    for (int c = 0; c < in.w; ++c) {
                        if (!fill_only_bg || out.at(r, c) == bg) {
                            out.set(r, c, static_cast<uint8_t>(tile[(r % pr) * pc + (c % pc)]));
                        }
                    }
                }
                return true;
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid p;
                if (!apply_periodic(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                bool tok = true;
                for (const auto& te : task.te_in) {
                    Grid p;
                    if (!apply_periodic(te, p)) { tok = false; break; }
                    preds_out.push_back(std::move(p));
                }
                    if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_periodic(g, p) ? p : g; })) {
                        name_out = fill_only_bg ? "cpp_periodic_2d_infill_bg" : "cpp_periodic_2d_infill_all";
                        return true;
                    }
                }
            }
        }
        return false;
}

// Family 68: Relational Cross-Object Property Transfer & Recolored Crop (`ARCGraph` Equivariant)
static bool try_cross_object_property_transfer(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;
    for (int conn8 = 0; conn8 <= 1 && !task.expired(); ++conn8) {
        for (int bg_mode = 0; bg_mode <= 1; ++bg_mode) {
            for (int src_mode = 0; src_mode < 4; ++src_mode) {
                for (int mrk_mode = 0; mrk_mode < 4; ++mrk_mode) {
                    for (int out_mode = 0; out_mode < 4; ++out_mode) {
                        auto apply_xobj = [&](const Grid& in, Grid& out) -> bool {
                            uint8_t bg = (bg_mode == 0) ? 0 : infer_bg(in);
                            auto comps = extract_components(in, bg, conn8 != 0, true);
                            if (comps.size() < 2) return false;
                            int src_idx = -1;
                            for (int idx = 0; idx < static_cast<int>(comps.size()); ++idx) {
                                const auto& c = comps[idx];
                                if (src_mode == 0) {
                                    if (src_idx < 0 || c.area > comps[src_idx].area) src_idx = idx;
                                } else if (src_mode == 1) {
                                    if (c.area > 1 && (src_idx < 0 || c.area > comps[src_idx].area)) src_idx = idx;
                                } else if (src_mode == 2) {
                                    int cw = c.max_c - c.min_c + 1;
                                    int sw = (src_idx < 0) ? -1 : (comps[src_idx].max_c - comps[src_idx].min_c + 1);
                                    if (cw > sw) src_idx = idx;
                                } else {
                                    int ch = c.max_r - c.min_r + 1;
                                    int sh = (src_idx < 0) ? -1 : (comps[src_idx].max_r - comps[src_idx].min_r + 1);
                                    if (ch > sh) src_idx = idx;
                                }
                            }
                            if (src_idx < 0) return false;
                            int mrk_idx = -1;
                            int col_counts[16]{};
                            for (int r = 0; r < in.h; ++r)
                                for (int c = 0; c < in.w; ++c)
                                    col_counts[in.at(r, c) & 15]++;
                            for (int idx = 0; idx < static_cast<int>(comps.size()); ++idx) {
                                if (idx == src_idx) continue;
                                const auto& c = comps[idx];
                                if (mrk_mode == 0) {
                                    if (mrk_idx < 0 || c.area < comps[mrk_idx].area) mrk_idx = idx;
                                } else if (mrk_mode == 1) {
                                    if (c.area == 1 && mrk_idx < 0) mrk_idx = idx;
                                } else if (mrk_mode == 2) {
                                    if (mrk_idx < 0 || col_counts[c.color & 15] < col_counts[comps[mrk_idx].color & 15]) mrk_idx = idx;
                                } else {
                                    if (mrk_idx < 0 || c.min_c > comps[mrk_idx].min_c) mrk_idx = idx;
                                }
                            }
                            if (mrk_idx < 0) return false;
                            const auto& src = comps[src_idx];
                            uint8_t tgt_col = comps[mrk_idx].color;
                            if (out_mode <= 1) {
                                int oh = src.max_r - src.min_r + 1;
                                int ow = src.max_c - src.min_c + 1;
                                out = Grid{oh, ow};
                                for (int r = 0; r < oh; ++r)
                                    for (int c = 0; c < ow; ++c)
                                        out.set(r, c, out_mode == 1 ? tgt_col : bg);
                                if (out_mode == 0) {
                                    for (auto [cr, cc] : src.cells) {
                                        out.set(cr - src.min_r, cc - src.min_c, tgt_col);
                                    }
                                }
                            } else {
                                out = in;
                                for (auto [cr, cc] : src.cells) out.set(cr, cc, tgt_col);
                                if (out_mode == 3) {
                                    for (auto [mr, mc] : comps[mrk_idx].cells) out.set(mr, mc, bg);
                                }
                            }
                            return true;
                        };
                        bool ok = true;
                        for (int i = 0; i < task.n_tr; ++i) {
                            Grid p;
                            if (!apply_xobj(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
                        }
                        if (ok) {
                            preds_out.clear();
                            bool tok = true;
                            for (const auto& te : task.te_in) {
                                Grid p;
                                if (!apply_xobj(te, p)) { tok = false; break; }
                                preds_out.push_back(std::move(p));
                            }
                            if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_xobj(g, p) ? p : g; })) {
                                name_out = "cpp_cross_obj_transfer_" + std::to_string(src_mode) + "_" + std::to_string(mrk_mode) + "_" + std::to_string(out_mode);
                                return true;
                            }
                        }
                    }
                }
            }
        }
    }
    return false;
}

// ============================================================================
// Family 69: CompDSL Polynomial `fold_repaint` + Global-Infer -> Local-Render
// (`cristianoc/arc-agi-2-abstraction-dataset` algebraic object/mask fold)
// ============================================================================
static bool try_compdsl_fold_repaint(const Task& task, std::vector<Grid>& preds_out, std::string& name_out) {
    if (task.n_tr < 2 || task.expired()) return false;
    for (int i = 0; i < task.n_tr; ++i) {
        if (task.tr_in[i].h != task.tr_out[i].h || task.tr_in[i].w != task.tr_out[i].w) return false;
        if (task.tr_in[i].h < 2 || task.tr_in[i].w < 2) return false;
    }
    for (int mode = 0; mode <= 2; ++mode) {
        if (task.expired()) return false;
        for (int bridge_src = 0; bridge_src <= 1; ++bridge_src) {
            if (mode != 0 && bridge_src != 0) continue;
            auto apply_fold = [&](const Grid& in, Grid& out) -> bool {
                uint8_t bg = infer_bg(in);
                auto comps = extract_components(in, bg, true, true);
                if (comps.empty()) return false;
                out = in;
                if (mode == 0) {
                    if (comps.size() < 2) return false;
                    for (size_t i = 0; i < comps.size(); ++i) {
                        for (size_t j = i + 1; j < comps.size(); ++j) {
                            const auto& A = comps[i];
                            const auto& B = comps[j];
                            uint8_t pcol = (bridge_src == 0) ? A.color : B.color;
                            int r_lo = std::max(A.min_r, B.min_r);
                            int r_hi = std::min(A.max_r, B.max_r);
                            if (r_lo <= r_hi && (A.max_c < B.min_c || B.max_c < A.min_c)) {
                                int c_lo = std::min(A.max_c, B.max_c) + 1;
                                int c_hi = std::max(A.min_c, B.min_c) - 1;
                                for (int r = r_lo; r <= r_hi; ++r) {
                                    for (int c = c_lo; c <= c_hi; ++c) {
                                        if (out.at(r, c) == bg) out.set(r, c, pcol);
                                    }
                                }
                            }
                            int c_lo = std::max(A.min_c, B.min_c);
                            int c_hi = std::min(A.max_c, B.max_c);
                            if (c_lo <= c_hi && (A.max_r < B.min_r || B.max_r < A.min_r)) {
                                int rr_lo = std::min(A.max_r, B.max_r) + 1;
                                int rr_hi = std::max(A.min_r, B.min_r) - 1;
                                for (int r = rr_lo; r <= rr_hi; ++r) {
                                    for (int c = c_lo; c <= c_hi; ++c) {
                                        if (out.at(r, c) == bg) out.set(r, c, pcol);
                                    }
                                }
                            }
                        }
                    }
                    return true;
                } else if (mode == 1) {
                    size_t t_idx = 0;
                    for (size_t i = 1; i < comps.size(); ++i) {
                        if (comps[i].cells.size() > comps[t_idx].cells.size()) t_idx = i;
                    }
                    if (comps[t_idx].cells.size() < 2) return false;
                    const auto& T = comps[t_idx];
                    int cr = (T.min_r + T.max_r) / 2;
                    int cc = (T.min_c + T.max_c) / 2;
                    for (size_t i = 0; i < comps.size(); ++i) {
                        if (i == t_idx || comps[i].cells.size() != 1) continue;
                        int mr = comps[i].cells[0].first;
                        int mc = comps[i].cells[0].second;
                        uint8_t mcol = comps[i].color;
                        for (auto [tr, tc] : T.cells) {
                            int nr = mr + (tr - cr);
                            int nc = mc + (tc - cc);
                            if (nr >= 0 && nr < out.h && nc >= 0 && nc < out.w && out.at(nr, nc) == bg) {
                                out.set(nr, nc, mcol);
                            }
                        }
                    }
                    return true;
                } else {
                    uint8_t fill_c = comps[0].color;
                    for (const auto& o : comps) {
                        if (o.cells.size() == 1) { fill_c = o.color; break; }
                    }
                    for (const auto& o : comps) {
                        if (o.cells.size() < 4) continue;
                        for (int r = o.min_r + 1; r < o.max_r; ++r) {
                            for (int c = o.min_c + 1; c < o.max_c; ++c) {
                                if (out.at(r, c) == bg) out.set(r, c, fill_c);
                            }
                        }
                    }
                    return true;
                }
            };
            bool ok = true;
            for (int i = 0; i < task.n_tr; ++i) {
                Grid p;
                if (!apply_fold(task.tr_in[i], p) || !(p == task.tr_out[i])) { ok = false; break; }
            }
            if (ok) {
                preds_out.clear();
                bool tok = true;
                for (const auto& te : task.te_in) {
                    Grid p;
                    if (!apply_fold(te, p)) { tok = false; break; }
                    preds_out.push_back(std::move(p));
                }
                if (tok && check_sdmhans_equiv(task, [&](const Grid& g) { Grid p; return apply_fold(g, p) ? p : g; })) {
                    name_out = "cpp_compdsl_fold_repaint_" + std::to_string(mode) + "_" + std::to_string(bridge_src);
                    return true;
                }
            }
        }
    }
    return false;
}

static bool solve_task_core_from(const Task& task, std::vector<Grid>& preds, std::string& prog_name, int depth, int start_family, int* matched_family_out = nullptr) {
    uint64_t skel_key = (depth == 0 && start_family == 0) ? compute_task_skeleton_key(task) : 0ULL;
    auto record_skel = [&](int fam) {
        if (depth == 0 && skel_key != 0ULL && fam <= 69) {
            std::lock_guard<std::mutex> lk(g_skel_mu);
            auto& vec = g_skeleton_bank[skel_key];
            if (std::find(vec.begin(), vec.end(), fam) == vec.end() && vec.size() < 8) {
                vec.push_back(fam);
            }
        }
    };

    typedef bool (*FamFn)(const Task&, std::vector<Grid>&, std::string&);
    static const FamFn kSimpleFams[70] = {
        try_panel_boolean_algebra,
        try_panel_composed_reduce,
        try_panel_selector_reduce,
        try_grid_zoom_and_tile_pattern,
        try_concentric_band_fold,
        try_masked_occlusion_restore,
        try_object_selector_crop,
        try_object_cavity_relocate,
        try_color_anchor_dock,
        try_1d_periodic_stride_extrapolate,
        try_object_relational_recolor,
        try_object_filter_keep_delete,
        try_2d_periodic_template_project,
        try_periodic_band_and_subgrid_generate,
        try_object_transform_and_stamp,
        try_enclosed_region_and_bbox_fill,
        try_line_segment_and_cross_project,
        try_object_gravity_and_stack,
        try_obstacle_ray_and_cross_fill,
        try_period_symmetry_reconstruct,
        try_ray_connect_and_extrude,
        try_morphological_stencil_recolor,
        try_motif_cellular_synthesis,
        nullptr, // 23
        nullptr, // 24
        nullptr, // 25
        try_oe_bidir_mitm,
        try_oe_beam_3stage,
        try_containment_hypergraph_rule,
        try_legend_hole_and_ray_extrude,
        try_2d_dihedral_tiling_and_sym_repair,
        try_subgrid_crop_and_mask_compose,
        try_object_relational_2step_beam,
        try_framed_subcell_and_lattice_rules,
        nullptr, // 34
        try_multipanel_consensus_algebra,
        try_component_birth_death_rules,
        try_object_combinator_and_color_morphism,
        try_wake_sleep_a_tau_and_count_recolor,
        try_spatial_color_factored_beam,
        try_relational_object_physics_rules,
        try_gestalt_component_property_and_slide_rules,
        try_poetiq_partial_refiner_and_ca_rules,
        try_border_ray_and_motif_rules,
        try_per_task_oe_and_dual_filter,
        try_arc_tsl_wake_sleep_and_dual_check,
        try_object_anchor_align_and_stamp,
        try_bipartite_object_correspondence_and_legend,
        try_per_component_symmetry_and_panel_fold,
        try_compositional_relational_pipeline,
        try_id3_cell_tree_rule,
        try_wall_region_concentric_seed_fill,
        try_compositional_object_algebra_v2,
        try_compositional_oe_beam3,
        try_universal_diff_object_relation_algebra,
        try_coevolved_object_relation_projector,
        try_relational_ray_extrap_waterfall_legend,
        try_coevolved_relational_join_projector,
        try_coevolved_panel_and_summary_projector,
        try_simd_bitboard_relational_rules,
        try_bg_only_ray_and_period_bridge,
        try_divider_panel_algebra_and_broadcast,
        try_exact_cell_neighborhood_horn_induction,
        try_color_keyed_ray_and_symmetry_completion,
        try_component_crop_predicate_and_tile_extrap,
        try_object_map_and_rot_sym_combinators,
        try_relational_object_tree_stamp_and_count_extrap,
        try_periodic_2d_band_infill_and_repair,
        try_cross_object_property_transfer,
        try_compdsl_fold_repaint,
    };

    auto run_fam = [&](int fam, FamFn fn) -> bool {
        if (fam < start_family || task.expired() || !fn) return false;
        if (fn(task, preds, prog_name)) {
            if (matched_family_out) *matched_family_out = fam;
            record_skel(fam);
            return true;
        }
        return false;
    };

    // florianmairhuber-style O(1) skeleton memory priority pass on depth==0 single-pass solve
    if (depth == 0 && start_family == 0 && matched_family_out == nullptr) {
        std::vector<int> cached_fams;
        {
            std::lock_guard<std::mutex> lk(g_skel_mu);
            auto it = g_skeleton_bank.find(skel_key);
            if (it != g_skeleton_bank.end()) cached_fams = it->second;
        }
        for (int cf : cached_fams) {
            if (cf >= 0 && cf < 70 && kSimpleFams[cf] != nullptr && !task.expired()) {
                if (kSimpleFams[cf](task, preds, prog_name)) {
                    if (matched_family_out) *matched_family_out = cf;
                    return true;
                }
            }
        }
    }

    if (depth == 0 && 59 >= start_family && run_fam(59, kSimpleFams[59])) return true;
    if (depth == 0 && 60 >= start_family && run_fam(60, kSimpleFams[60])) return true;
    if (depth == 0 && 61 >= start_family && run_fam(61, kSimpleFams[61])) return true;
    if (depth == 0 && 62 >= start_family && run_fam(62, kSimpleFams[62])) return true;
    if (depth == 0 && 63 >= start_family && run_fam(63, kSimpleFams[63])) return true;
    if (depth == 0 && 64 >= start_family && run_fam(64, kSimpleFams[64])) return true;
    if (depth == 0 && 65 >= start_family && run_fam(65, kSimpleFams[65])) return true;
    if (depth == 0 && 66 >= start_family && run_fam(66, kSimpleFams[66])) return true;
    if (depth == 0 && 67 >= start_family && run_fam(67, kSimpleFams[67])) return true;
    if (depth == 0 && 68 >= start_family && run_fam(68, kSimpleFams[68])) return true;
    if (depth == 0 && 69 >= start_family && run_fam(69, kSimpleFams[69])) return true;
    if (depth == 0 && 26 >= start_family && run_fam(26, kSimpleFams[26])) return true;
    for (int fam = 0; fam <= 22; ++fam) {
        if (run_fam(fam, kSimpleFams[fam])) return true;
    }
    if (depth == 0 && 51 >= start_family && run_fam(51, kSimpleFams[51])) return true;
    if (depth == 0 && 52 >= start_family && run_fam(52, kSimpleFams[52])) return true;
    if (depth == 0 && 54 >= start_family && run_fam(54, kSimpleFams[54])) return true;
    if (depth == 0 && 55 >= start_family && run_fam(55, kSimpleFams[55])) return true;
    if (depth == 0 && 56 >= start_family && run_fam(56, kSimpleFams[56])) return true;
    if (depth == 0 && 57 >= start_family && run_fam(57, kSimpleFams[57])) return true;
    if (depth == 0 && 58 >= start_family && run_fam(58, kSimpleFams[58])) return true;
    if (depth == 0 && 23 >= start_family && !task.expired() && try_arcgraph_object_physics_and_stencil(task, preds, prog_name)) { if (matched_family_out) *matched_family_out = 23; record_skel(23); return true; }
    if (depth == 0 && 24 >= start_family && !task.expired() && try_recursive_panel_solve(task, preds, prog_name, depth)) { if (matched_family_out) *matched_family_out = 24; record_skel(24); return true; }
    if (depth == 0 && 25 >= start_family && !task.expired() && try_per_component_recursive_solve(task, preds, prog_name, depth)) { if (matched_family_out) *matched_family_out = 25; record_skel(25); return true; }
    for (int fam = 26; fam <= 33; ++fam) {
        if (run_fam(fam, kSimpleFams[fam])) return true;
    }
    if (34 >= start_family && !task.expired() && try_bidirectional_object_relational_and_subgoal_rules(task, preds, prog_name, depth)) { if (matched_family_out) *matched_family_out = 34; record_skel(34); return true; }
    if (run_fam(35, kSimpleFams[35])) return true;
    for (int fam = 36; fam <= 49; ++fam) {
        if (depth == 0 && run_fam(fam, kSimpleFams[fam])) return true;
    }
    if (run_fam(50, kSimpleFams[50])) return true;
    if (depth == 0 && 53 >= start_family && run_fam(53, kSimpleFams[53])) return true;
    return false;
}

static bool solve_task_core(const Task& task, std::vector<Grid>& preds, std::string& prog_name, int depth) {
    return solve_task_core_from(task, preds, prog_name, depth, 0, nullptr);
}

} // namespace

extern "C" {

int cpp_arc_solve_task(
    int n_train,
    const int* train_in_dims,   // 2 * n_train (h, w)
    const uint8_t* train_in_cells, // n_train * 1024
    const int* train_out_dims,  // 2 * n_train (h, w)
    const uint8_t* train_out_cells, // n_train * 1024
    int n_test,
    const int* test_in_dims,    // 2 * n_test (h, w)
    const uint8_t* test_in_cells, // n_test * 1024
    int budget_ms,
    int* test_out_dims,         // 2 * n_test (h, w)
    uint8_t* test_out_cells,    // n_test * 1024
    char* name_buf,
    int name_buf_len
) {
    if (n_train <= 0 || n_train > MAX_PAIRS || n_test <= 0 || n_test > 8) return 0;

    Task task;
    task.n_tr = n_train;
    task.deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(std::max(5, budget_ms));

    for (int i = 0; i < n_train; ++i) {
        int ih = train_in_dims[2 * i], iw = train_in_dims[2 * i + 1];
        int oh = train_out_dims[2 * i], ow = train_out_dims[2 * i + 1];
        if (ih <= 0 || ih > MAX_DIM || iw <= 0 || iw > MAX_DIM || oh <= 0 || oh > MAX_DIM || ow <= 0 || ow > MAX_DIM) return 0;
        Grid gi{ih, iw}, go{oh, ow};
        std::memcpy(gi.c.data(), train_in_cells + i * MAX_CELLS, static_cast<size_t>(ih * iw));
        std::memcpy(go.c.data(), train_out_cells + i * MAX_CELLS, static_cast<size_t>(oh * ow));
        task.tr_in.push_back(std::move(gi));
        task.tr_out.push_back(std::move(go));
    }
    for (int i = 0; i < n_test; ++i) {
        int ih = test_in_dims[2 * i], iw = test_in_dims[2 * i + 1];
        if (ih <= 0 || ih > MAX_DIM || iw <= 0 || iw > MAX_DIM) return 0;
        Grid gi{ih, iw};
        std::memcpy(gi.c.data(), test_in_cells + i * MAX_CELLS, static_cast<size_t>(ih * iw));
        task.te_in.push_back(std::move(gi));
    }

    std::vector<Grid> preds;
    std::string prog_name;
    bool ok = solve_task_core(task, preds, prog_name, 0);

    if (!ok || static_cast<int>(preds.size()) != n_test) return 0;

    for (int i = 0; i < n_test; ++i) {
        test_out_dims[2 * i] = preds[i].h;
        test_out_dims[2 * i + 1] = preds[i].w;
        std::memcpy(test_out_cells + i * MAX_CELLS, preds[i].c.data(), static_cast<size_t>(preds[i].h * preds[i].w));
    }
    if (name_buf && name_buf_len > 0) {
        std::strncpy(name_buf, prog_name.c_str(), static_cast<size_t>(name_buf_len - 1));
        name_buf[name_buf_len - 1] = '\0';
    }
    return 1;
}

int cpp_arc_solve_task_dual(
    int n_train,
    const int* train_in_dims,
    const uint8_t* train_in_cells,
    const int* train_out_dims,
    const uint8_t* train_out_cells,
    int n_test,
    const int* test_in_dims,
    const uint8_t* test_in_cells,
    int budget_ms,
    int* test_out_dims1,
    uint8_t* test_out_cells1,
    char* name_buf1,
    int* test_out_dims2,
    uint8_t* test_out_cells2,
    char* name_buf2,
    int name_buf_len
) {
    if (n_train <= 0 || n_train > MAX_PAIRS || n_test <= 0 || n_test > 8) return 0;
    Task task;
    task.n_tr = n_train;
    task.deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(std::max(5, budget_ms));
    for (int i = 0; i < n_train; ++i) {
        int ih = train_in_dims[2 * i], iw = train_in_dims[2 * i + 1];
        int oh = train_out_dims[2 * i], ow = train_out_dims[2 * i + 1];
        if (ih <= 0 || ih > MAX_DIM || iw <= 0 || iw > MAX_DIM || oh <= 0 || oh > MAX_DIM || ow <= 0 || ow > MAX_DIM) return 0;
        Grid gi{ih, iw}, go{oh, ow};
        std::memcpy(gi.c.data(), train_in_cells + i * MAX_CELLS, static_cast<size_t>(ih * iw));
        std::memcpy(go.c.data(), train_out_cells + i * MAX_CELLS, static_cast<size_t>(oh * ow));
        task.tr_in.push_back(std::move(gi));
        task.tr_out.push_back(std::move(go));
    }
    for (int i = 0; i < n_test; ++i) {
        int ih = test_in_dims[2 * i], iw = test_in_dims[2 * i + 1];
        if (ih <= 0 || ih > MAX_DIM || iw <= 0 || iw > MAX_DIM) return 0;
        Grid gi{ih, iw};
        std::memcpy(gi.c.data(), test_in_cells + i * MAX_CELLS, static_cast<size_t>(ih * iw));
        task.te_in.push_back(std::move(gi));
    }
    std::vector<Grid> p1, p2;
    std::string n1, n2;
    int fam1 = -1;
    if (!solve_task_core_from(task, p1, n1, 0, 0, &fam1) || static_cast<int>(p1.size()) != n_test) return 0;
    for (int i = 0; i < n_test; ++i) {
        test_out_dims1[2 * i] = p1[i].h;
        test_out_dims1[2 * i + 1] = p1[i].w;
        std::memcpy(test_out_cells1 + i * MAX_CELLS, p1[i].c.data(), static_cast<size_t>(p1[i].h * p1[i].w));
    }
    if (name_buf1 && name_buf_len > 0) {
        std::strncpy(name_buf1, n1.c_str(), static_cast<size_t>(name_buf_len - 1));
        name_buf1[name_buf_len - 1] = '\0';
    }
    int fam2 = -1;
    task.deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(std::max(10, budget_ms / 2));
    if (solve_task_core_from(task, p2, n2, 0, fam1 + 1, &fam2) && static_cast<int>(p2.size()) == n_test) {
        for (int i = 0; i < n_test; ++i) {
            test_out_dims2[2 * i] = p2[i].h;
            test_out_dims2[2 * i + 1] = p2[i].w;
            std::memcpy(test_out_cells2 + i * MAX_CELLS, p2[i].c.data(), static_cast<size_t>(p2[i].h * p2[i].w));
        }
        if (name_buf2 && name_buf_len > 0) {
            std::strncpy(name_buf2, n2.c_str(), static_cast<size_t>(name_buf_len - 1));
            name_buf2[name_buf_len - 1] = '\0';
        }
        return 2;
    }
    return 1;
}

int cpp_arc_get_atau_count() {
    std::lock_guard<std::mutex> lk(g_a_tau_mu);
    return static_cast<int>(g_a_tau_lib.size());
}

int cpp_arc_add_atau(int op1, int op2, int hits) {
    if (op1 < 0 || op2 < 0 || hits <= 0) return 0;
    std::lock_guard<std::mutex> lk(g_a_tau_mu);
    for (auto& m : g_a_tau_lib) {
        if (m.op1 == op1 && m.op2 == op2) { m.hits += hits; return 1; }
    }
    if ((int)g_a_tau_lib.size() < 48) {
        g_a_tau_lib.push_back({op1, op2, hits});
        return 1;
    }
    return 0;
}

int cpp_arc_export_atau(int* out_triples, int max_items) {
    std::lock_guard<std::mutex> lk(g_a_tau_mu);
    int n = std::min(max_items, static_cast<int>(g_a_tau_lib.size()));
    for (int i = 0; i < n; ++i) {
        out_triples[3 * i] = g_a_tau_lib[i].op1;
        out_triples[3 * i + 1] = g_a_tau_lib[i].op2;
        out_triples[3 * i + 2] = g_a_tau_lib[i].hits;
    }
    return n;
}

} // extern "C"
