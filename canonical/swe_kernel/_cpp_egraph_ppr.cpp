// Native C++17 Zero-Mem Bipartite PPR + Plotkin IR Anti-Unifier + E-Graph Canonicalizer
// Zero neural weights (`neural_weights=0`). Compiled to `_cpp_egraph_ppr.so`.

#include <algorithm>
#include <cctype>
#include <cstdint>
#include <cstring>
#include <functional>
#include <map>
#include <sstream>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace {

static std::string json_escape(const std::string& s) {
    std::string out;
    out.reserve(s.size() + 8);
    for (unsigned char c : s) {
        if (c == '"') out += "\\\"";
        else if (c == '\\') out += "\\\\";
        else if (c == '\n') out += "\\n";
        else if (c == '\r') out += "\\r";
        else if (c == '\t') out += "\\t";
        else if (c < 0x20) {
            char buf[8];
            snprintf(buf, sizeof(buf), "\\u%04x", c);
            out += buf;
        } else out.push_back(static_cast<char>(c));
    }
    return out;
}

// ============================================================================
// 1. Native C++17 Bipartite Entity-Context Personalized PageRank (Zero-Mem)
// Input protocol (tab-delimited UTF-8 safe):
//   Line 0: query_tok1 \x1f query_tok2 ...
//   Line i>=1: doc_idx \t token1 \x1f token2 ...
// ============================================================================
static std::string run_bipartite_ppr(const std::string& payload, int limit, double alpha, int iters) {
    std::vector<std::string> q_toks;
    std::vector<int> doc_ids;
    std::vector<std::vector<std::string>> doc_toks;

    size_t pos = 0;
    int line_no = 0;
    while (pos <= payload.size()) {
        size_t nl = payload.find('\n', pos);
        if (nl == std::string::npos) nl = payload.size();
        std::string line = payload.substr(pos, nl - pos);
        pos = nl + 1;
        if (line.empty()) {
            if (line_no == 0) line_no++;
            continue;
        }
        if (line_no == 0) {
            size_t p = 0;
            while (p < line.size()) {
                size_t sp = line.find('\x1f', p);
                if (sp == std::string::npos) sp = line.size();
                if (sp > p) q_toks.push_back(line.substr(p, sp - p));
                p = sp + 1;
            }
        } else {
            size_t tb = line.find('\t');
            if (tb != std::string::npos) {
                int did = std::atoi(line.substr(0, tb).c_str());
                std::vector<std::string> toks;
                size_t p = tb + 1;
                while (p < line.size()) {
                    size_t sp = line.find('\x1f', p);
                    if (sp == std::string::npos) sp = line.size();
                    if (sp > p) toks.push_back(line.substr(p, sp - p));
                    p = sp + 1;
                }
                doc_ids.push_back(did);
                doc_toks.push_back(std::move(toks));
            }
        }
        line_no++;
        if (nl == payload.size()) break;
    }

    const int n_docs = static_cast<int>(doc_ids.size());
    if (n_docs == 0 || q_toks.empty()) return "{\"hits\":[],\"seed_entities\":[]}";

    std::unordered_map<std::string, int> ent_id;
    std::vector<std::string> ent_names;
    std::vector<std::vector<int>> d2e(n_docs);
    std::vector<std::vector<int>> e2d;

    for (int i = 0; i < n_docs; ++i) {
        std::unordered_set<int> seen_local;
        for (const auto& t : doc_toks[i]) {
            auto it = ent_id.find(t);
            int eid;
            if (it == ent_id.end()) {
                eid = static_cast<int>(ent_names.size());
                ent_id.emplace(t, eid);
                ent_names.push_back(t);
                e2d.emplace_back();
            } else {
                eid = it->second;
            }
            if (seen_local.insert(eid).second) {
                d2e[i].push_back(eid);
                e2d[eid].push_back(i);
            }
        }
    }

    const int n_ents = static_cast<int>(ent_names.size());
    if (n_ents == 0) return "{\"hits\":[],\"seed_entities\":[]}";

    std::vector<double> seed_e(n_ents, 0.0);
    std::vector<int> seeds_used;
    double seed_sum = 0.0;
    for (const auto& qt : q_toks) {
        auto it = ent_id.find(qt);
        if (it != ent_id.end() && seed_e[it->second] == 0.0) {
            seed_e[it->second] = 1.0;
            seeds_used.push_back(it->second);
            seed_sum += 1.0;
        }
    }
    if (seed_sum <= 0.0) return "{\"hits\":[],\"seed_entities\":[]}";
    for (int eid : seeds_used) seed_e[eid] /= seed_sum;

    std::vector<double> pe = seed_e;
    std::vector<double> pd(n_docs, 0.0);
    std::vector<double> next_pe(n_ents, 0.0);

    for (int it = 0; it < std::max(1, iters); ++it) {
        std::fill(pd.begin(), pd.end(), 0.0);
        for (int e = 0; e < n_ents; ++e) {
            if (pe[e] <= 0.0 || e2d[e].empty()) continue;
            double share = pe[e] / static_cast<double>(e2d[e].size());
            for (int d : e2d[e]) pd[d] += share;
        }
        std::fill(next_pe.begin(), next_pe.end(), 0.0);
        for (int e : seeds_used) next_pe[e] = (1.0 - alpha) * seed_e[e];
        for (int d = 0; d < n_docs; ++d) {
            if (pd[d] <= 0.0 || d2e[d].empty()) continue;
            double share = alpha * pd[d] / static_cast<double>(d2e[d].size());
            for (int e : d2e[d]) next_pe[e] += share;
        }
        pe.swap(next_pe);
    }

    // Final doc scores
    std::fill(pd.begin(), pd.end(), 0.0);
    for (int e = 0; e < n_ents; ++e) {
        if (pe[e] <= 0.0 || e2d[e].empty()) continue;
        double share = pe[e] / static_cast<double>(e2d[e].size());
        for (int d : e2d[e]) pd[d] += share;
    }

    std::vector<int> order(n_docs);
    for (int i = 0; i < n_docs; ++i) order[i] = i;
    std::sort(order.begin(), order.end(), [&](int a, int b) {
        if (pd[a] != pd[b]) return pd[a] > pd[b];
        return doc_ids[a] < doc_ids[b];
    });

    std::unordered_set<int> seed_set(seeds_used.begin(), seeds_used.end());
    std::ostringstream os;
    os << "{\"seed_entities\":[";
    std::sort(seeds_used.begin(), seeds_used.end(), [&](int a, int b) { return ent_names[a] < ent_names[b]; });
    for (size_t i = 0; i < seeds_used.size(); ++i) {
        if (i) os << ",";
        os << "\"" << json_escape(ent_names[seeds_used[i]]) << "\"";
    }
    os << "],\"hits\":[";
    int emitted = 0;
    for (int idx : order) {
        if (emitted >= std::max(1, limit)) break;
        if (pd[idx] <= 0.0) break;
        if (emitted++) os << ",";
        std::vector<std::string> matched, bridges;
        for (int e : d2e[idx]) {
            if (seed_set.count(e)) matched.push_back(ent_names[e]);
            else bridges.push_back(ent_names[e]);
        }
        std::sort(matched.begin(), matched.end());
        std::sort(bridges.begin(), bridges.end(), [&](const std::string& a, const std::string& b) {
            return pe[ent_id[a]] > pe[ent_id[b]];
        });
        char sbuf[64];
        snprintf(sbuf, sizeof(sbuf), "%.6f", pd[idx]);
        os << "{\"doc_idx\":" << doc_ids[idx] << ",\"ppr_score\":" << sbuf << ",\"matched_entities\":[";
        for (size_t j = 0; j < matched.size(); ++j) {
            if (j) os << ",";
            os << "\"" << json_escape(matched[j]) << "\"";
        }
        os << "],\"bridge_entities\":[";
        for (size_t j = 0; j < std::min<size_t>(5, bridges.size()); ++j) {
            if (j) os << ",";
            os << "\"" << json_escape(bridges[j]) << "\"";
        }
        os << "]}";
    }
    os << "]}";
    return os.str();
}

// ============================================================================
// 2. Native C++17 S-Expr / IR Plotkin Anti-Unifier & Equivalence Canonicalizer
// Format: Op(arg1,arg2,...) or LeafAtom
// ============================================================================
struct IRTree {
    std::string op;
    std::vector<IRTree> ch;
};

static IRTree parse_ir(const std::string& s, size_t& pos) {
    while (pos < s.size() && std::isspace(static_cast<unsigned char>(s[pos]))) pos++;
    std::string tok;
    while (pos < s.size() && s[pos] != '(' && s[pos] != ')' && s[pos] != ',') {
        tok.push_back(s[pos++]);
    }
    while (!tok.empty() && std::isspace(static_cast<unsigned char>(tok.back()))) tok.pop_back();
    IRTree node{tok, {}};
    if (pos < s.size() && s[pos] == '(') {
        pos++;
        while (pos < s.size()) {
            while (pos < s.size() && std::isspace(static_cast<unsigned char>(s[pos]))) pos++;
            if (pos < s.size() && s[pos] == ')') { pos++; break; }
            node.ch.push_back(parse_ir(s, pos));
            while (pos < s.size() && std::isspace(static_cast<unsigned char>(s[pos]))) pos++;
            if (pos < s.size() && s[pos] == ',') pos++;
            else if (pos < s.size() && s[pos] == ')') { pos++; break; }
        }
    }
    return node;
}

static std::string ir_str(const IRTree& t) {
    if (t.ch.empty()) return t.op;
    std::string out = t.op + "(";
    for (size_t i = 0; i < t.ch.size(); ++i) {
        if (i) out += ",";
        out += ir_str(t.ch[i]);
    }
    out.push_back(')');
    return out;
}

static int ir_size(const IRTree& t) {
    int s = 1;
    for (const auto& c : t.ch) s += ir_size(c);
    return s;
}

static IRTree egraph_canon(IRTree t) {
    for (auto& c : t.ch) c = egraph_canon(std::move(c));
    // Commutative normalization (Add, Mult, BitAnd, BitOr, BitXor, Eq, NotEq)
    static const std::unordered_set<std::string> comm = {"Add", "Mult", "BitAnd", "BitOr", "BitXor", "Eq", "NotEq"};
    if (comm.count(t.op) && t.ch.size() == 2) {
        if (ir_str(t.ch[1]) < ir_str(t.ch[0])) std::swap(t.ch[0], t.ch[1]);
    }
    // Algebraic identities
    if (t.op == "Add" && t.ch.size() == 2) {
        if (t.ch[0].op == "Const:0" && t.ch[0].ch.empty()) return t.ch[1];
        if (t.ch[1].op == "Const:0" && t.ch[1].ch.empty()) return t.ch[0];
    }
    if (t.op == "Mult" && t.ch.size() == 2) {
        if (t.ch[0].op == "Const:1" && t.ch[0].ch.empty()) return t.ch[1];
        if (t.ch[1].op == "Const:1" && t.ch[1].ch.empty()) return t.ch[0];
        if ((t.ch[0].op == "Const:0" && t.ch[0].ch.empty()) || (t.ch[1].op == "Const:0" && t.ch[1].ch.empty())) {
            return IRTree{"Const:0", {}};
        }
    }
    if (t.op == "Sub" && t.ch.size() == 2 && ir_str(t.ch[0]) == ir_str(t.ch[1])) {
        return IRTree{"Const:0", {}};
    }
    return t;
}

struct PlotkinCtx {
    std::map<std::pair<std::string, std::string>, std::string> holes;
    std::map<std::string, std::pair<std::string, std::string>> bindings;
    int next_id = 0;

    IRTree lgg(const IRTree& a, const IRTree& b) {
        if (a.op == b.op && a.ch.size() == b.ch.size()) {
            IRTree out{a.op, {}};
            out.ch.reserve(a.ch.size());
            for (size_t i = 0; i < a.ch.size(); ++i) out.ch.push_back(lgg(a.ch[i], b.ch[i]));
            return out;
        }
        std::string sa = ir_str(a), sb = ir_str(b);
        auto key = std::make_pair(sa, sb);
        auto it = holes.find(key);
        if (it != holes.end()) return IRTree{it->second, {}};
        std::string h = "?h" + std::to_string(next_id++);
        holes.emplace(key, h);
        bindings.emplace(h, key);
        return IRTree{h, {}};
    }
};

static std::string run_plotkin_lgg_pair(const std::string& s1, const std::string& s2) {
    size_t p1 = 0, p2 = 0;
    IRTree t1 = egraph_canon(parse_ir(s1, p1));
    IRTree t2 = egraph_canon(parse_ir(s2, p2));
    PlotkinCtx ctx;
    IRTree pat = ctx.lgg(t1, t2);
    int total_nodes = ir_size(t1) + ir_size(t2);
    int pat_nodes = ir_size(pat);
    int holes = static_cast<int>(ctx.bindings.size());
    int saved = std::max(0, total_nodes - (pat_nodes + holes));
    double mdl_ratio = (pat_nodes + holes > 0) ? (static_cast<double>(total_nodes) / static_cast<double>(pat_nodes + holes)) : 1.0;

    std::ostringstream os;
    char mbuf[32];
    snprintf(mbuf, sizeof(mbuf), "%.4f", mdl_ratio);
    os << "{\"pattern\":\"" << json_escape(ir_str(pat))
       << "\",\"canon_a\":\"" << json_escape(ir_str(t1))
       << "\",\"canon_b\":\"" << json_escape(ir_str(t2))
       << "\",\"nodes_before\":" << total_nodes
       << ",\"pattern_nodes\":" << pat_nodes
       << ",\"hole_count\":" << holes
       << ",\"nodes_saved\":" << saved
       << ",\"mdl_ratio\":" << mbuf
       << ",\"bindings\":{";
    bool first = true;
    for (const auto& kv : ctx.bindings) {
        if (!first) os << ",";
        first = false;
        os << "\"" << json_escape(kv.first) << "\":[\"" << json_escape(kv.second.first) << "\",\"" << json_escape(kv.second.second) << "\"]";
    }
    os << "}}";
    return os.str();
}

// ============================================================================
// 3. Vestige-Style Alpha-Normalized AST Hunk Congruence & Batch E-Stitch
// ============================================================================
static IRTree alpha_norm_ir(const IRTree& t, std::unordered_map<std::string, std::string>& env, int& next_v) {
    IRTree out{t.op, {}};
    if (t.ch.empty() && (t.op.rfind("Var:", 0) == 0 || t.op.rfind("Name:", 0) == 0 || t.op.rfind("Id:", 0) == 0)) {
        auto it = env.find(t.op);
        if (it == env.end()) {
            std::string sym = "$v" + std::to_string(next_v++);
            env.emplace(t.op, sym);
            out.op = sym;
        } else {
            out.op = it->second;
        }
        return out;
    }
    out.ch.reserve(t.ch.size());
    for (const auto& c : t.ch) out.ch.push_back(alpha_norm_ir(c, env, next_v));
    return out;
}

static std::string run_git_ast_congruence(const std::string& payload) {
    // Lines: hunk_id \t before_ir \t after_ir
    struct HunkItem {
        std::string id;
        IRTree before_canon;
        IRTree after_canon;
        std::string norm_sig;
    };
    std::vector<HunkItem> items;
    size_t pos = 0;
    while (pos <= payload.size()) {
        size_t nl = payload.find('\n', pos);
        if (nl == std::string::npos) nl = payload.size();
        std::string line = payload.substr(pos, nl - pos);
        pos = nl + 1;
        if (!line.empty()) {
            size_t t1 = line.find('\t');
            size_t t2 = (t1 == std::string::npos) ? std::string::npos : line.find('\t', t1 + 1);
            if (t1 != std::string::npos && t2 != std::string::npos) {
                std::string hid = line.substr(0, t1);
                std::string sb = line.substr(t1 + 1, t2 - t1 - 1);
                std::string sa = line.substr(t2 + 1);
                size_t pb = 0, pa = 0;
                IRTree tb = egraph_canon(parse_ir(sb, pb));
                IRTree ta = egraph_canon(parse_ir(sa, pa));
                std::unordered_map<std::string, std::string> env;
                int nv = 0;
                IRTree nb = alpha_norm_ir(tb, env, nv);
                IRTree na = alpha_norm_ir(ta, env, nv);
                std::string sig = ir_str(nb) + " => " + ir_str(na);
                items.push_back({hid, std::move(tb), std::move(ta), std::move(sig)});
            }
        }
        if (nl == payload.size()) break;
    }

    std::map<std::string, std::vector<size_t>> classes;
    for (size_t i = 0; i < items.size(); ++i) classes[items[i].norm_sig].push_back(i);

    std::ostringstream os;
    os << "{\"hunk_count\":" << items.size() << ",\"congruence_class_count\":" << classes.size() << ",\"classes\":[";
    bool first_c = true;
    for (const auto& kv : classes) {
        if (!first_c) os << ",";
        first_c = false;
        const auto& idxs = kv.second;
        IRTree pat_b = items[idxs[0]].before_canon;
        IRTree pat_a = items[idxs[0]].after_canon;
        for (size_t k = 1; k < idxs.size(); ++k) {
            PlotkinCtx ctx;
            pat_b = ctx.lgg(pat_b, items[idxs[k]].before_canon);
            PlotkinCtx ctx2;
            pat_a = ctx2.lgg(pat_a, items[idxs[k]].after_canon);
        }
        os << "{\"alpha_signature\":\"" << json_escape(kv.first)
           << "\",\"lgg_before\":\"" << json_escape(ir_str(pat_b))
           << "\",\"lgg_after\":\"" << json_escape(ir_str(pat_a))
           << "\",\"count\":" << idxs.size() << ",\"hunk_ids\":[";
        for (size_t k = 0; k < idxs.size(); ++k) {
            if (k) os << ",";
            os << "\"" << json_escape(items[idxs[k]].id) << "\"";
        }
        os << "]}";
    }
    os << "]}";
    return os.str();
}

static std::string run_estitch_compress_batch(const std::string& payload, int min_savings) {
    // Lines: expr_ir
    std::vector<IRTree> trees;
    size_t pos = 0;
    while (pos <= payload.size()) {
        size_t nl = payload.find('\n', pos);
        if (nl == std::string::npos) nl = payload.size();
        std::string line = payload.substr(pos, nl - pos);
        pos = nl + 1;
        if (!line.empty()) {
            size_t p = 0;
            trees.push_back(egraph_canon(parse_ir(line, p)));
        }
        if (nl == payload.size()) break;
    }
    int nodes_before = 0;
    for (const auto& t : trees) nodes_before += ir_size(t);
    if (trees.size() < 2) {
        std::ostringstream os;
        os << "{\"expr_count\":" << trees.size() << ",\"nodes_before\":" << nodes_before
           << ",\"nodes_after\":" << nodes_before << ",\"mdl_ratio\":1.0,\"abstractions\":[]}";
        return os.str();
    }

    // Group by root operator + arity and extract strongest MDL Plotkin LGG abstractions
    std::vector<bool> used(trees.size(), false);
    struct AbsEntry {
        std::string pattern;
        int pat_nodes;
        int members;
        int nodes_saved;
    };
    std::vector<AbsEntry> abs_list;
    int nodes_after = 0;

    for (size_t i = 0; i < trees.size(); ++i) {
        if (used[i]) continue;
        std::vector<size_t> group = {i};
        IRTree cur_pat = trees[i];
        int cur_holes = 0;
        for (size_t j = i + 1; j < trees.size(); ++j) {
            if (used[j]) continue;
            if (trees[j].op != trees[i].op || trees[j].ch.size() != trees[i].ch.size()) continue;
            PlotkinCtx ctx;
            IRTree next_pat = ctx.lgg(cur_pat, trees[j]);
            if (ir_size(next_pat) >= 2 && static_cast<int>(ctx.bindings.size()) <= ir_size(next_pat)) {
                cur_pat = std::move(next_pat);
                cur_holes = static_cast<int>(ctx.bindings.size());
                group.push_back(j);
            }
        }
        int grp_before = 0;
        for (size_t idx : group) grp_before += ir_size(trees[idx]);
        int pnodes = ir_size(cur_pat);
        // Compressed cost: 1 definition of cur_pat + 1 call node + arg holes per instance
        int grp_after = pnodes + static_cast<int>(group.size()) * (1 + cur_holes);
        int saved = grp_before - grp_after;
        if (group.size() >= 2 && saved >= std::max(1, min_savings)) {
            for (size_t idx : group) used[idx] = true;
            nodes_after += grp_after;
            abs_list.push_back({ir_str(cur_pat), pnodes, static_cast<int>(group.size()), saved});
        }
    }
    for (size_t i = 0; i < trees.size(); ++i) {
        if (!used[i]) nodes_after += ir_size(trees[i]);
    }
    double mdl = (nodes_after > 0) ? (static_cast<double>(nodes_before) / static_cast<double>(nodes_after)) : 1.0;
    char mbuf[32];
    snprintf(mbuf, sizeof(mbuf), "%.4f", mdl);
    std::ostringstream os;
    os << "{\"expr_count\":" << trees.size()
       << ",\"nodes_before\":" << nodes_before
       << ",\"nodes_after\":" << nodes_after
       << ",\"mdl_ratio\":" << mbuf
       << ",\"abstractions\":[";
    for (size_t i = 0; i < abs_list.size(); ++i) {
        if (i) os << ",";
        os << "{\"pattern\":\"" << json_escape(abs_list[i].pattern)
           << "\",\"pattern_nodes\":" << abs_list[i].pat_nodes
           << ",\"members\":" << abs_list[i].members
           << ",\"nodes_saved\":" << abs_list[i].nodes_saved << "}";
    }
    os << "]}";
    return os.str();
}

// ============================================================================
// 4. Incremental Semi-Naive DeltaNodeTracker E-Graph (`passchaos/egraph` style)
//    - Hash-consed e-nodes + union-find with path compression
//    - Deferred upward congruence closure (`rebuild()`)
//    - Per-epoch `DeltaNodeTracker` matching ONLY newly interned/canonicalized
//      e-nodes & touched e-classes (`curr_delta` -> `next_delta`)
//    - Bottom-up minimum-AST-cost extraction + equivalence proof
// ============================================================================
struct DeltaEGraph {
    struct ENode {
        std::string op;
        std::vector<int> args;
        bool operator==(const ENode& o) const { return op == o.op && args == o.args; }
    };
    struct ENodeHash {
        size_t operator()(const ENode& n) const {
            size_t h = std::hash<std::string>{}(n.op);
            for (int c : n.args) {
                h ^= static_cast<size_t>(c) * 0x9e3779b97f4a7c15ULL + (h << 6) + (h >> 2);
            }
            return h;
        }
    };
    struct EClass {
        std::vector<int> node_ids;
        std::vector<int> parent_node_ids;
        bool dead = false;
    };

    std::vector<ENode> nodes;
    std::vector<int> node_class;
    std::vector<int> uf;
    std::vector<EClass> classes;
    std::unordered_map<ENode, int, ENodeHash> hashcons;
    std::vector<int> worklist;       // dirty eclasses for rebuild()
    std::vector<int> curr_delta;     // DeltaNodeTracker: node_ids active in current epoch
    std::vector<int> next_delta;     // DeltaNodeTracker: node_ids created/updated for next epoch
    int max_nodes_cap = 4096;

    int find(int id) {
        while (uf[id] != id) {
            uf[id] = uf[uf[id]];
            id = uf[id];
        }
        return id;
    }

    int intern(const std::string& op, std::vector<int> args) {
        for (int& a : args) a = find(a);
        ENode key{op, std::move(args)};
        auto it = hashcons.find(key);
        if (it != hashcons.end()) return find(it->second);
        if (static_cast<int>(nodes.size()) >= max_nodes_cap) return -1;
        int nid = static_cast<int>(nodes.size());
        int cid = static_cast<int>(classes.size());
        nodes.push_back(key);
        node_class.push_back(cid);
        uf.push_back(cid);
        EClass ec;
        ec.node_ids.push_back(nid);
        classes.push_back(std::move(ec));
        for (int a : key.args) {
            classes[a].parent_node_ids.push_back(nid);
        }
        hashcons.emplace(key, cid);
        next_delta.push_back(nid);
        return cid;
    }

    int intern_tree(const IRTree& t) {
        std::vector<int> cids;
        cids.reserve(t.ch.size());
        for (const auto& c : t.ch) {
            int cc = intern_tree(c);
            if (cc < 0) return -1;
            cids.push_back(cc);
        }
        return intern(t.op, std::move(cids));
    }

    bool unite(int a, int b) {
        a = find(a);
        b = find(b);
        if (a == b) return false;
        if (classes[a].node_ids.size() < classes[b].node_ids.size()) std::swap(a, b);
        uf[b] = a;
        classes[b].dead = true;
        for (int nid : classes[b].node_ids) {
            classes[a].node_ids.push_back(nid);
            node_class[nid] = a;
        }
        for (int pnid : classes[b].parent_node_ids) {
            classes[a].parent_node_ids.push_back(pnid);
        }
        classes[b].node_ids.clear();
        classes[b].parent_node_ids.clear();
        worklist.push_back(a);
        return true;
    }

    void rebuild() {
        while (!worklist.empty()) {
            std::vector<int> todo = std::move(worklist);
            worklist.clear();
            std::unordered_set<int> uniq;
            for (int c : todo) uniq.insert(find(c));
            for (int cid : uniq) {
                if (classes[cid].dead) continue;
                std::vector<int> pnodes = std::move(classes[cid].parent_node_ids);
                classes[cid].parent_node_ids.clear();
                std::unordered_set<int> seen_pn;
                for (int pnid : pnodes) {
                    if (!seen_pn.insert(pnid).second) continue;
                    ENode& en = nodes[pnid];
                    hashcons.erase(en);
                    bool changed = false;
                    for (int& a : en.args) {
                        int na = find(a);
                        if (na != a) { a = na; changed = true; }
                        classes[na].parent_node_ids.push_back(pnid);
                    }
                    int target_c = find(node_class[pnid]);
                    auto it = hashcons.find(en);
                    if (it != hashcons.end()) {
                        unite(target_c, it->second);
                    } else {
                        hashcons.emplace(en, target_c);
                        if (changed) next_delta.push_back(pnid);
                    }
                }
                // Deduplicate canonical node_ids within eclass
                auto& nvec = classes[cid].node_ids;
                std::sort(nvec.begin(), nvec.end());
                nvec.erase(std::unique(nvec.begin(), nvec.end()), nvec.end());
            }
        }
    }

    static bool is_pvar(const std::string& op, const IRTree& pat) {
        return pat.ch.empty() && !op.empty() && op[0] == '?';
    }

    bool match_node_at(int nid, const IRTree& pat, std::unordered_map<std::string, int>& env) {
        if (is_pvar(pat.op, pat)) {
            int cid = find(node_class[nid]);
            auto it = env.find(pat.op);
            if (it != env.end()) return it->second == cid;
            env.emplace(pat.op, cid);
            return true;
        }
        const ENode& en = nodes[nid];
        if (en.op != pat.op || en.args.size() != pat.ch.size()) return false;
        for (size_t i = 0; i < pat.ch.size(); ++i) {
            if (!match_class(en.args[i], pat.ch[i], env)) return false;
        }
        return true;
    }

    bool match_class(int cid, const IRTree& pat, std::unordered_map<std::string, int>& env) {
        cid = find(cid);
        if (is_pvar(pat.op, pat)) {
            auto it = env.find(pat.op);
            if (it != env.end()) return it->second == cid;
            env.emplace(pat.op, cid);
            return true;
        }
        for (int nid : classes[cid].node_ids) {
            std::unordered_map<std::string, int> snap = env;
            if (match_node_at(nid, pat, snap)) {
                env = std::move(snap);
                return true;
            }
        }
        return false;
    }

    int instantiate(const IRTree& rhs, const std::unordered_map<std::string, int>& env) {
        if (is_pvar(rhs.op, rhs)) {
            auto it = env.find(rhs.op);
            return (it != env.end()) ? find(it->second) : -1;
        }
        std::vector<int> cids;
        cids.reserve(rhs.ch.size());
        for (const auto& c : rhs.ch) {
            int cc = instantiate(c, env);
            if (cc < 0) return -1;
            cids.push_back(cc);
        }
        return intern(rhs.op, std::move(cids));
    }

    IRTree extract_best(int root_cid, int& out_cost) {
        int n_cls = static_cast<int>(classes.size());
        std::vector<int> cost(n_cls, 1 << 28);
        std::vector<int> best_nid(n_cls, -1);
        bool changed = true;
        for (int round = 0; round < n_cls + 2 && changed; ++round) {
            changed = false;
            for (int c = 0; c < n_cls; ++c) {
                if (classes[c].dead || find(c) != c) continue;
                for (int nid : classes[c].node_ids) {
                    const ENode& en = nodes[nid];
                    long long cur = 1;
                    bool ok = true;
                    for (int a : en.args) {
                        int ra = find(a);
                        if (cost[ra] >= (1 << 27)) { ok = false; break; }
                        cur += cost[ra];
                    }
                    if (ok && cur < cost[c]) {
                        cost[c] = static_cast<int>(cur);
                        best_nid[c] = nid;
                        changed = true;
                    }
                }
            }
        }
        int rroot = find(root_cid);
        out_cost = (best_nid[rroot] >= 0) ? cost[rroot] : 0;
        std::unordered_set<int> visiting;
        std::function<IRTree(int)> build = [&](int cid) -> IRTree {
            cid = find(cid);
            int bn = best_nid[cid];
            if (bn < 0 || !visiting.insert(cid).second) return IRTree{"Const:0", {}};
            const ENode& en = nodes[bn];
            IRTree out{en.op, {}};
            out.ch.reserve(en.args.size());
            for (int a : en.args) out.ch.push_back(build(a));
            visiting.erase(cid);
            return out;
        };
        return build(rroot);
    }
};

struct EGraphRule {
    IRTree lhs;
    IRTree rhs;
};

static std::vector<EGraphRule> default_egraph_rules() {
    static const char* kRules[][2] = {
        {"Add(?x,?y)", "Add(?y,?x)"},
        {"Mult(?x,?y)", "Mult(?y,?x)"},
        {"BitAnd(?x,?y)", "BitAnd(?y,?x)"},
        {"BitOr(?x,?y)", "BitOr(?y,?x)"},
        {"BitXor(?x,?y)", "BitXor(?y,?x)"},
        {"Add(?x,Const:0)", "?x"},
        {"Mult(?x,Const:1)", "?x"},
        {"Mult(?x,Const:0)", "Const:0"},
        {"Sub(?x,Const:0)", "?x"},
        {"Sub(?x,?x)", "Const:0"},
        {"BitXor(?x,?x)", "Const:0"},
        {"BitAnd(?x,?x)", "?x"},
        {"BitOr(?x,?x)", "?x"},
        {"Mult(?x,Const:2)", "Add(?x,?x)"},
        {"Add(?x,?x)", "Mult(?x,Const:2)"},
        {"Add(Add(?x,?y),?z)", "Add(?x,Add(?y,?z))"},
        {"Mult(Mult(?x,?y),?z)", "Mult(?x,Mult(?y,?z))"},
        {"Add(Mult(?x,?y),Mult(?x,?z))", "Mult(?x,Add(?y,?z))"},
        {"Mult(?x,Add(?y,?z))", "Add(Mult(?x,?y),Mult(?x,?z))"},
        {"Not(Not(?x))", "?x"},
        {"Neg(Neg(?x))", "?x"},
    };
    std::vector<EGraphRule> out;
    for (const auto& pair : kRules) {
        size_t p1 = 0, p2 = 0;
        out.push_back({parse_ir(pair[0], p1), parse_ir(pair[1], p2)});
    }
    return out;
}

static std::string run_delta_egraph_saturate(const std::string& payload, int max_iters, int max_nodes) {
    // Line 0: expr_a
    // Line 1: optional expr_b (empty if none)
    // Line >=2: optional extra rules `lhs => rhs`
    std::vector<std::string> lines;
    size_t pos = 0;
    while (pos <= payload.size()) {
        size_t nl = payload.find('\n', pos);
        if (nl == std::string::npos) nl = payload.size();
        lines.push_back(payload.substr(pos, nl - pos));
        pos = nl + 1;
        if (nl == payload.size()) break;
    }
    if (lines.empty() || lines[0].empty()) {
        return "{\"canonical\":\"\",\"equivalent\":false,\"epochs\":0,\"nodes\":0,\"eclasses\":0,\"delta_nodes_checked\":0,\"saturated\":true}";
    }
    size_t pa = 0;
    IRTree ta = parse_ir(lines[0], pa);
    int cost_before = ir_size(ta);
    bool has_b = (lines.size() >= 2 && !lines[1].empty());
    IRTree tb;
    if (has_b) {
        size_t pb = 0;
        tb = parse_ir(lines[1], pb);
    }
    std::vector<EGraphRule> rules = default_egraph_rules();
    for (size_t i = 2; i < lines.size(); ++i) {
        auto arrow = lines[i].find("=>");
        if (arrow != std::string::npos) {
            std::string lhs_s = lines[i].substr(0, arrow);
            std::string rhs_s = lines[i].substr(arrow + 2);
            size_t p1 = 0, p2 = 0;
            rules.push_back({parse_ir(lhs_s, p1), parse_ir(rhs_s, p2)});
        }
    }

    DeltaEGraph eg;
    eg.max_nodes_cap = std::max(64, max_nodes);
    int cid_a = eg.intern_tree(ta);
    int cid_b = has_b ? eg.intern_tree(tb) : -1;
    eg.curr_delta = std::move(eg.next_delta);
    eg.next_delta.clear();

    // Index rules by root op for O(1) delta dispatch
    std::unordered_map<std::string, std::vector<size_t>> rules_by_op;
    std::vector<size_t> wildcard_rules;
    for (size_t i = 0; i < rules.size(); ++i) {
        if (DeltaEGraph::is_pvar(rules[i].lhs.op, rules[i].lhs)) wildcard_rules.push_back(i);
        else rules_by_op[rules[i].lhs.op].push_back(i);
    }

    int epochs = 0;
    long long delta_checked = 0;
    bool saturated = false;
    for (int ep = 0; ep < std::max(1, max_iters); ++ep) {
        if (eg.curr_delta.empty()) { saturated = true; break; }
        epochs++;
        std::vector<std::pair<int, int>> pending_unions;
        std::unordered_set<int> seen_delta_nids;
        for (int nid : eg.curr_delta) {
            if (!seen_delta_nids.insert(nid).second) continue;
            delta_checked++;
            const std::string& op = eg.nodes[nid].op;
            auto rit = rules_by_op.find(op);
            if (rit != rules_by_op.end()) {
                for (size_t ridx : rit->second) {
                    std::unordered_map<std::string, int> env;
                    if (eg.match_node_at(nid, rules[ridx].lhs, env)) {
                        int rhs_cid = eg.instantiate(rules[ridx].rhs, env);
                        if (rhs_cid >= 0) pending_unions.emplace_back(eg.find(eg.node_class[nid]), rhs_cid);
                    }
                }
            }
            for (size_t ridx : wildcard_rules) {
                std::unordered_map<std::string, int> env;
                if (eg.match_node_at(nid, rules[ridx].lhs, env)) {
                    int rhs_cid = eg.instantiate(rules[ridx].rhs, env);
                    if (rhs_cid >= 0) pending_unions.emplace_back(eg.find(eg.node_class[nid]), rhs_cid);
                }
            }
        }
        bool merged = false;
        for (const auto& uv : pending_unions) {
            if (eg.unite(uv.first, uv.second)) merged = true;
        }
        if (merged) eg.rebuild();
        eg.curr_delta = std::move(eg.next_delta);
        eg.next_delta.clear();
        if (eg.curr_delta.empty() && !merged) { saturated = true; break; }
        if (static_cast<int>(eg.nodes.size()) >= eg.max_nodes_cap) break;
    }

    int cost_after = 0;
    IRTree best_a = eg.extract_best(cid_a, cost_after);
    bool equiv = has_b && (cid_a >= 0) && (cid_b >= 0) && (eg.find(cid_a) == eg.find(cid_b));
    int live_classes = 0;
    for (int c = 0; c < static_cast<int>(eg.classes.size()); ++c) {
        if (!eg.classes[c].dead && eg.find(c) == c) live_classes++;
    }
    std::ostringstream os;
    os << "{\"canonical\":\"" << json_escape(ir_str(best_a))
       << "\",\"equivalent\":" << (equiv ? "true" : "false")
       << ",\"epochs\":" << epochs
       << ",\"nodes\":" << eg.nodes.size()
       << ",\"eclasses\":" << live_classes
       << ",\"delta_nodes_checked\":" << delta_checked
       << ",\"saturated\":" << (saturated ? "true" : "false")
       << ",\"cost_before\":" << cost_before
       << ",\"cost_after\":" << cost_after
       << "}";
    return os.str();
}

// ============================================================================
// 5. Ruler-Style `cvec` Rewrite Rule Inference on DeltaEGraph (`0` weights)
//    - Enumerates bounded domain terms + any user-supplied IR expressions
//    - Saturates under existing rules to collapse already-derivable equalities
//    - Groups distinct e-classes with matching 16-pt characteristic vectors
//    - Validates candidate `(lhs, rhs)` on 32 independent counterexample tuples
//    - Greedily admits minimal orthogonal rules, re-saturating after each admit
// ============================================================================
static void collect_ir_vars(const IRTree& t, std::vector<std::string>& vars) {
    if (t.op.rfind("Var:", 0) == 0) {
        if (std::find(vars.begin(), vars.end(), t.op) == vars.end()) vars.push_back(t.op);
        return;
    }
    for (const auto& c : t.ch) collect_ir_vars(c, vars);
}

static IRTree rename_vars_to_pvars(const IRTree& t) {
    IRTree out;
    if (t.op.rfind("Var:", 0) == 0) {
        out.op = "?" + t.op.substr(4);
        return out;
    }
    out.op = t.op;
    out.ch.reserve(t.ch.size());
    for (const auto& c : t.ch) out.ch.push_back(rename_vars_to_pvars(c));
    return out;
}

static bool eval_ir_int64(const IRTree& t, const std::unordered_map<std::string, int64_t>& env, int64_t& val_out) {
    if (t.op.rfind("Const:", 0) == 0) {
        const std::string s = t.op.substr(6);
        char* endp = nullptr;
        long long v = std::strtoll(s.c_str(), &endp, 10);
        if (endp == s.c_str() || *endp != '\0') return false;
        val_out = static_cast<int64_t>(v);
        return true;
    }
    if (t.op.rfind("Var:", 0) == 0) {
        auto it = env.find(t.op);
        if (it == env.end()) return false;
        val_out = it->second;
        return true;
    }
    if ((t.op == "Neg" || t.op == "USub") && t.ch.size() == 1) {
        int64_t a = 0;
        if (!eval_ir_int64(t.ch[0], env, a)) return false;
        val_out = -a;
        return true;
    }
    if ((t.op == "Abs" || t.op == "Call:abs") && t.ch.size() == 1) {
        int64_t a = 0;
        if (!eval_ir_int64(t.ch[0], env, a)) return false;
        val_out = (a < 0) ? -a : a;
        return true;
    }
    if (t.ch.size() == 2) {
        int64_t a = 0, b = 0;
        if (!eval_ir_int64(t.ch[0], env, a) || !eval_ir_int64(t.ch[1], env, b)) return false;
        if (t.op == "Add") { val_out = a + b; return true; }
        if (t.op == "Sub") { val_out = a - b; return true; }
        if (t.op == "Mult") { val_out = a * b; return true; }
        if (t.op == "Min") { val_out = std::min(a, b); return true; }
        if (t.op == "Max") { val_out = std::max(a, b); return true; }
    }
    return false;
}

static std::string run_ruler_infer_rules(const std::string& payload, int max_depth, int max_rules) {
    // Payload lines: optional extra IRTree expressions, or `RULE:lhs => rhs` seed rules
    std::vector<IRTree> extra_trees;
    std::vector<EGraphRule> seed_rules = default_egraph_rules();
    size_t pos = 0;
    while (pos <= payload.size()) {
        size_t nl = payload.find('\n', pos);
        if (nl == std::string::npos) nl = payload.size();
        std::string line = payload.substr(pos, nl - pos);
        pos = nl + 1;
        if (!line.empty()) {
            if (line.rfind("RULE:", 0) == 0) {
                std::string body = line.substr(5);
                auto arrow = body.find("=>");
                if (arrow != std::string::npos) {
                    size_t p1 = 0, p2 = 0;
                    seed_rules.push_back({parse_ir(body.substr(0, arrow), p1), parse_ir(body.substr(arrow + 2), p2)});
                }
            } else {
                size_t p = 0;
                extra_trees.push_back(parse_ir(line, p));
            }
        }
        if (nl == payload.size()) break;
    }

    // Build bounded algebraic term pool up to `max_depth`
    std::vector<IRTree> pool;
    std::unordered_set<std::string> seen_str;
    auto push_term = [&](const IRTree& t) {
        std::string s = ir_str(t);
        if (seen_str.insert(s).second) pool.push_back(t);
    };
    const std::vector<std::string> base_atoms = {"Const:0", "Const:1", "Const:2", "Var:x", "Var:y"};
    for (const auto& a : base_atoms) push_term(IRTree{a, {}});
    for (const auto& et : extra_trees) push_term(et);

    const int depth_cap = std::max(1, std::min(max_depth, 2));
    for (int d = 0; d < depth_cap; ++d) {
        size_t cur_n = pool.size();
        if (cur_n > 180) break;
        for (size_t i = 0; i < cur_n && pool.size() < 420; ++i) {
            if (ir_size(pool[i]) <= 3) {
                push_term(IRTree{"Neg", {pool[i]}});
                push_term(IRTree{"Abs", {pool[i]}});
            }
            for (size_t j = 0; j < cur_n && pool.size() < 420; ++j) {
                if (ir_size(pool[i]) + ir_size(pool[j]) > 5) continue;
                push_term(IRTree{"Add", {pool[i], pool[j]}});
                push_term(IRTree{"Sub", {pool[i], pool[j]}});
                push_term(IRTree{"Mult", {pool[i], pool[j]}});
                push_term(IRTree{"Min", {pool[i], pool[j]}});
                push_term(IRTree{"Max", {pool[i], pool[j]}});
            }
        }
    }

    // 16-pt characteristic vector (cvec) + 32-pt independent validation set
    static const int64_t kCvecPts[16][3] = {
        {0,0,0}, {1,0,1}, {0,1,2}, {1,1,1}, {-1,2,3}, {2,-3,5}, {-2,-2,4}, {3,5,-1},
        {7,-4,2}, {-5,6,0}, {4,4,-3}, {-1,-1,-1}, {11,3,7}, {-8,9,2}, {6,-7,13}, {0,-5,8}
    };
    static const int64_t kValPts[32][3] = {
        {2,3,4}, {-3,7,-2}, {13,-11,5}, {0,9,-4}, {-9,0,6}, {17,19,-7}, {-13,-17,3}, {23,-5,11},
        {1,-1,0}, {-1,1,2}, {5,5,5}, {-6,6,-6}, {10,20,30}, {-15,8,4}, {9,-9,9}, {31,-29,17},
        {4,-1,8}, {-7,-3,12}, {14,2,-9}, {0,0,-7}, {8,0,0}, {0,-8,0}, {12,-12,1}, {-4,16,3},
        {21,11,-5}, {-19,5,13}, {3,17,-11}, {-2,25,6}, {15,-14,7}, {-10,-20,9}, {27,4,-8}, {-23,19,2}
    };

    std::vector<std::string> all_vars;
    for (const auto& t : pool) collect_ir_vars(t, all_vars);

    auto make_env = [&](const int64_t pt[3]) {
        std::unordered_map<std::string, int64_t> env;
        for (size_t k = 0; k < all_vars.size(); ++k) {
            int64_t v = pt[k % 3] + static_cast<int64_t>(k / 3) * 3;
            env[all_vars[k]] = v;
        }
        return env;
    };

    // Compute cvecs and group by exact fingerprint
    struct TermEntry {
        IRTree tree;
        std::string cvec_key;
        int size;
        int n_vars;
        int cid;
    };
    std::vector<TermEntry> entries;
    DeltaEGraph eg;
    eg.max_nodes_cap = 8192;

    for (const auto& t : pool) {
        std::string key;
        bool ok = true;
        for (int p = 0; p < 16; ++p) {
            int64_t v = 0;
            if (!eval_ir_int64(t, make_env(kCvecPts[p]), v)) { ok = false; break; }
            key += std::to_string(v);
            key.push_back(',');
        }
        if (!ok) continue;
        int cid = eg.intern_tree(t);
        if (cid < 0) continue;
        std::vector<std::string> tv;
        collect_ir_vars(t, tv);
        entries.push_back({t, std::move(key), ir_size(t), static_cast<int>(tv.size()), cid});
    }

    auto saturate_rules = [&](const std::vector<EGraphRule>& rset, int iters) {
        std::unordered_map<std::string, std::vector<size_t>> by_op;
        std::vector<size_t> wcards;
        for (size_t i = 0; i < rset.size(); ++i) {
            if (DeltaEGraph::is_pvar(rset[i].lhs.op, rset[i].lhs)) wcards.push_back(i);
            else by_op[rset[i].lhs.op].push_back(i);
        }
        for (int ep = 0; ep < iters; ++ep) {
            std::vector<std::pair<int, int>> unions;
            int n_cur = static_cast<int>(eg.nodes.size());
            for (int nid = 0; nid < n_cur; ++nid) {
                auto it = by_op.find(eg.nodes[nid].op);
                if (it != by_op.end()) {
                    for (size_t ri : it->second) {
                        std::unordered_map<std::string, int> env;
                        if (eg.match_node_at(nid, rset[ri].lhs, env)) {
                            int rc = eg.instantiate(rset[ri].rhs, env);
                            if (rc >= 0) unions.emplace_back(eg.find(eg.node_class[nid]), rc);
                        }
                    }
                }
                for (size_t ri : wcards) {
                    std::unordered_map<std::string, int> env;
                    if (eg.match_node_at(nid, rset[ri].lhs, env)) {
                        int rc = eg.instantiate(rset[ri].rhs, env);
                        if (rc >= 0) unions.emplace_back(eg.find(eg.node_class[nid]), rc);
                    }
                }
            }
            bool m = false;
            for (const auto& uv : unions) if (eg.unite(uv.first, uv.second)) m = true;
            if (m) eg.rebuild();
            else break;
            if (static_cast<int>(eg.nodes.size()) >= eg.max_nodes_cap) break;
        }
    };

    saturate_rules(seed_rules, 4);

    std::unordered_map<std::string, std::vector<size_t>> buckets;
    for (size_t i = 0; i < entries.size(); ++i) {
        buckets[entries[i].cvec_key].push_back(i);
    }

    struct CandRule {
        size_t lhs_idx;
        size_t rhs_idx;
        int total_cost;
        int cost_delta;
    };
    std::vector<CandRule> cands;
    for (const auto& kv : buckets) {
        const auto& idxs = kv.second;
        if (idxs.size() < 2) continue;
        // Pick smallest term as canonical RHS target and pair larger distinct-eclass terms as LHS
        size_t best_rhs = idxs[0];
        for (size_t idx : idxs) {
            if (entries[idx].size < entries[best_rhs].size) best_rhs = idx;
        }
        for (size_t idx : idxs) {
            if (idx == best_rhs) continue;
            if (entries[idx].n_vars == 0 && entries[best_rhs].n_vars == 0) continue; // skip trivial constant-only folding
            if (eg.find(entries[idx].cid) == eg.find(entries[best_rhs].cid)) continue;
            // Verify on independent 32-pt counterexample probe set
            bool valid = true;
            for (int p = 0; p < 32; ++p) {
                auto env = make_env(kValPts[p]);
                int64_t va = 0, vb = 0;
                if (!eval_ir_int64(entries[idx].tree, env, va) || !eval_ir_int64(entries[best_rhs].tree, env, vb) || va != vb) {
                    valid = false;
                    break;
                }
            }
            if (valid) {
                cands.push_back({idx, best_rhs, entries[idx].size + entries[best_rhs].size, entries[idx].size - entries[best_rhs].size});
            }
        }
    }

    std::sort(cands.begin(), cands.end(), [&](const CandRule& a, const CandRule& b) {
        if (a.total_cost != b.total_cost) return a.total_cost < b.total_cost;
        if (entries[a.lhs_idx].n_vars != entries[b.lhs_idx].n_vars)
            return entries[a.lhs_idx].n_vars > entries[b.lhs_idx].n_vars;
        return a.cost_delta > b.cost_delta;
    });

    struct OutRule { std::string lhs; std::string rhs; int cost_delta; };
    std::vector<OutRule> admitted;
    std::vector<EGraphRule> active_rules = seed_rules;
    for (const auto& cr : cands) {
        if (static_cast<int>(admitted.size()) >= std::max(1, max_rules)) break;
        if (eg.find(entries[cr.lhs_idx].cid) == eg.find(entries[cr.rhs_idx].cid)) continue;
        IRTree pl = rename_vars_to_pvars(entries[cr.lhs_idx].tree);
        IRTree pr = rename_vars_to_pvars(entries[cr.rhs_idx].tree);
        admitted.push_back({ir_str(pl), ir_str(pr), cr.cost_delta});
        active_rules.push_back({pl, pr});
        saturate_rules(active_rules, 2);
    }

    int live_classes = 0;
    for (int c = 0; c < static_cast<int>(eg.classes.size()); ++c) {
        if (!eg.classes[c].dead && eg.find(c) == c) live_classes++;
    }

    std::ostringstream os;
    os << "{\"terms_enumerated\":" << entries.size()
       << ",\"eclasses\":" << live_classes
       << ",\"rules_inferred\":" << admitted.size()
       << ",\"rules\":[";
    for (size_t i = 0; i < admitted.size(); ++i) {
        if (i) os << ",";
        os << "{\"lhs\":\"" << json_escape(admitted[i].lhs)
           << "\",\"rhs\":\"" << json_escape(admitted[i].rhs)
           << "\",\"rule\":\"" << json_escape(admitted[i].lhs + " => " + admitted[i].rhs)
           << "\",\"cost_delta\":" << admitted[i].cost_delta << "}";
    }
    os << "]}";
    return os.str();
}

static std::string run_segment_ui_widgets_2d(const std::string& payload, int min_w, int min_h) {
    // Format: rows separated by '\n', cells separated by '\t' (string tokens)
    std::vector<std::vector<std::string>> grid;
    std::unordered_map<std::string, int> counts;
    size_t pos = 0;
    while (pos <= payload.size()) {
        size_t nl = payload.find('\n', pos);
        if (nl == std::string::npos) nl = payload.size();
        if (nl > pos) {
            std::vector<std::string> row;
            size_t cpos = pos;
            while (cpos <= nl) {
                size_t tab = payload.find('\t', cpos);
                if (tab == std::string::npos || tab > nl) tab = nl;
                std::string tok = payload.substr(cpos, tab - cpos);
                counts[tok]++;
                row.push_back(std::move(tok));
                if (tab == nl) break;
                cpos = tab + 1;
            }
            if (!row.empty()) grid.push_back(std::move(row));
        }
        if (nl == payload.size()) break;
        pos = nl + 1;
    }
    int h = (int)grid.size();
    int w = h > 0 ? (int)grid[0].size() : 0;
    if (h == 0 || w == 0) return "[]";
    for (const auto& r : grid) {
        if ((int)r.size() != w) return "[]";
    }
    std::string bg;
    int bg_cnt = -1;
    for (const auto& kv : counts) {
        if (kv.second > bg_cnt) { bg_cnt = kv.second; bg = kv.first; }
    }
    std::vector<uint8_t> vis((size_t)h * (size_t)w, 0);
    struct WidgetBox { int x0, y0, x1, y1, area; double cx, cy; };
    std::vector<WidgetBox> out;
    std::vector<std::pair<int, int>> stack;
    for (int sr = 0; sr < h; ++sr) {
        for (int sc = 0; sc < w; ++sc) {
            size_t sidx = (size_t)sr * (size_t)w + (size_t)sc;
            if (vis[sidx] || grid[sr][sc] == bg) continue;
            vis[sidx] = 1;
            stack.clear();
            stack.push_back({sr, sc});
            int r0 = sr, r1 = sr, c0 = sc, c1 = sc, area = 0;
            while (!stack.empty()) {
                auto [r, c] = stack.back();
                stack.pop_back();
                ++area;
                if (r < r0) r0 = r; if (r > r1) r1 = r;
                if (c < c0) c0 = c; if (c > c1) c1 = c;
                for (int dr = -1; dr <= 1; ++dr) {
                    for (int dc = -1; dc <= 1; ++dc) {
                        if (dr == 0 && dc == 0) continue;
                        int nr = r + dr, nc = c + dc;
                        if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                            size_t nidx = (size_t)nr * (size_t)w + (size_t)nc;
                            if (!vis[nidx] && grid[nr][nc] != bg) {
                                vis[nidx] = 1;
                                stack.push_back({nr, nc});
                            }
                        }
                    }
                }
            }
            int bw = c1 - c0 + 1, bh = r1 - r0 + 1;
            if (bw >= min_w && bh >= min_h) {
                out.push_back({c0, r0, c1 + 1, r1 + 1, area, (c0 + c1 + 1) * 0.5, (r0 + r1 + 1) * 0.5});
            }
        }
    }
    std::sort(out.begin(), out.end(), [](const WidgetBox& a, const WidgetBox& b) {
        return a.y0 != b.y0 ? a.y0 < b.y0 : a.x0 < b.x0;
    });
    std::ostringstream os;
    os << "[";
    for (size_t i = 0; i < out.size(); ++i) {
        if (i) os << ",";
        os << "{\"bbox\":[" << out[i].x0 << "," << out[i].y0 << "," << out[i].x1 << "," << out[i].y1 << "]"
           << ",\"centroid\":[" << out[i].cx << "," << out[i].cy << "]"
           << ",\"width\":" << (out[i].x1 - out[i].x0)
           << ",\"height\":" << (out[i].y1 - out[i].y0)
           << ",\"area\":" << out[i].area << "}";
    }
    os << "]";
    return os.str();
}

// ============================================================================
// 8. Native C++17 Slotted E-Graph Alpha-Equivalence & AC Symmetry Canonicalizer
// Supports both Op(c1,c2,...) and S-expr (Op c1 c2 ...) syntax.
// ============================================================================
static IRTree parse_sexpr_or_ir(const std::string& s, size_t& pos) {
    while (pos < s.size() && std::isspace(static_cast<unsigned char>(s[pos]))) pos++;
    if (pos >= s.size()) return IRTree{"", {}};
    if (s[pos] == '(') {
        pos++;
        while (pos < s.size() && std::isspace(static_cast<unsigned char>(s[pos]))) pos++;
        std::string op;
        while (pos < s.size() && !std::isspace(static_cast<unsigned char>(s[pos])) && s[pos] != '(' && s[pos] != ')') {
            op.push_back(s[pos++]);
        }
        IRTree node{op, {}};
        while (pos < s.size()) {
            while (pos < s.size() && (std::isspace(static_cast<unsigned char>(s[pos])) || s[pos] == ',')) pos++;
            if (pos >= s.size()) break;
            if (s[pos] == ')') { pos++; break; }
            node.ch.push_back(parse_sexpr_or_ir(s, pos));
        }
        return node;
    }
    std::string tok;
    while (pos < s.size() && !std::isspace(static_cast<unsigned char>(s[pos])) && s[pos] != '(' && s[pos] != ')' && s[pos] != ',') {
        tok.push_back(s[pos++]);
    }
    IRTree node{tok, {}};
    if (pos < s.size() && s[pos] == '(') {
        pos++;
        while (pos < s.size()) {
            while (pos < s.size() && std::isspace(static_cast<unsigned char>(s[pos]))) pos++;
            if (pos < s.size() && s[pos] == ')') { pos++; break; }
            node.ch.push_back(parse_sexpr_or_ir(s, pos));
            while (pos < s.size() && std::isspace(static_cast<unsigned char>(s[pos]))) pos++;
            if (pos < s.size() && s[pos] == ',') pos++;
            else if (pos < s.size() && s[pos] == ')') { pos++; break; }
        }
    }
    return node;
}

static bool is_sym_atom_name(const std::string& tok) {
    if (tok.empty()) return false;
    if (!(std::isalpha(static_cast<unsigned char>(tok[0])) || tok[0] == '_')) return false;
    for (unsigned char c : tok) {
        if (!(std::isalnum(c) || c == '_')) return false;
    }
    return true;
}

static IRTree slotted_alpha_canon_rec(
    const IRTree& t,
    std::unordered_map<std::string, std::string>& slot_env,
    int& next_slot,
    bool in_slot_leaf
) {
    // Explicit AST symbol / slot leaves: sym(x), var(x), arg(x)
    if ((t.op == "sym" || t.op == "var" || t.op == "hole") && t.ch.size() == 1 && t.ch[0].ch.empty()) {
        const std::string& raw = t.ch[0].op;
        auto it = slot_env.find(raw);
        if (it == slot_env.end()) {
            std::string sname = "?s" + std::to_string(next_slot++);
            it = slot_env.emplace(raw, std::move(sname)).first;
        }
        return IRTree{"sym", {IRTree{it->second, {}}}};
    }
    // Preserve literals/constants verbatim
    if ((t.op == "const" || t.op == "lit") && t.ch.size() == 1) {
        return t;
    }
    // Bound argument list: Args(a, b, ...) or Lambda(Args(...), body)
    if (t.op == "Args") {
        IRTree out{"Args", {}};
        for (const auto& c : t.ch) {
            if (c.ch.empty() && is_sym_atom_name(c.op)) {
                auto it = slot_env.find(c.op);
                if (it == slot_env.end()) {
                    std::string sname = "?s" + std::to_string(next_slot++);
                    it = slot_env.emplace(c.op, std::move(sname)).first;
                }
                out.ch.push_back(IRTree{it->second, {}});
            } else {
                out.ch.push_back(slotted_alpha_canon_rec(c, slot_env, next_slot, false));
            }
        }
        return out;
    }
    if (t.ch.empty()) {
        if (in_slot_leaf || (is_sym_atom_name(t.op) && t.op != "None" && t.op != "True" && t.op != "False")) {
            // Leave bare symbolic variables as slots when inside expressions (skip numeric/bool literals)
            bool is_op_kw = (t.op == "Mod" || t.op == "Block" || t.op == "Return");
            if (!is_op_kw) {
                auto it = slot_env.find(t.op);
                if (it == slot_env.end()) {
                    std::string sname = "?s" + std::to_string(next_slot++);
                    it = slot_env.emplace(t.op, std::move(sname)).first;
                }
                return IRTree{it->second, {}};
            }
        }
        return t;
    }

    // Commutative / symmetric operators (Schreier-Sims canonical child permutation modulo slot renaming)
    static const std::unordered_set<std::string> comm_ops = {
        "Add", "Mult", "BitAnd", "BitOr", "BitXor", "Eq", "NotEq", "And", "Or",
        "+", "*", "&", "|", "^", "==", "!="
    };
    IRTree out{t.op, {}};
    // Note: for Fn(name, Args(...), Body), preserve function name as slot 0 or keep Fn signature
    if (t.op == "Fn" && t.ch.size() >= 3) {
        out.ch.push_back(slotted_alpha_canon_rec(t.ch[0], slot_env, next_slot, true));
        for (size_t i = 1; i < t.ch.size(); ++i) {
            out.ch.push_back(slotted_alpha_canon_rec(t.ch[i], slot_env, next_slot, false));
        }
        return out;
    }
    if (comm_ops.count(t.op) && t.ch.size() >= 2) {
        // Canonicalize each branch: primary key = isolated α-shape, tie-breaker = slot-env-aware normal form!
        struct Branch { IRTree raw; std::string shape_key; std::string env_key; };
        std::vector<Branch> brs;
        brs.reserve(t.ch.size());
        for (const auto& c : t.ch) {
            std::unordered_map<std::string, std::string> tmp_env;
            int tmp_id = 0;
            IRTree norm_c = slotted_alpha_canon_rec(c, tmp_env, tmp_id, false);
            auto env_copy = slot_env;
            int id_copy = next_slot;
            IRTree env_c = slotted_alpha_canon_rec(c, env_copy, id_copy, false);
            brs.push_back({c, ir_str(norm_c), ir_str(env_c)});
        }
        std::sort(brs.begin(), brs.end(), [](const Branch& a, const Branch& b) {
            if (a.shape_key != b.shape_key) return a.shape_key < b.shape_key;
            return a.env_key < b.env_key;
        });
        for (const auto& br : brs) {
            out.ch.push_back(slotted_alpha_canon_rec(br.raw, slot_env, next_slot, false));
        }
        return out;
    }
    for (const auto& c : t.ch) {
        out.ch.push_back(slotted_alpha_canon_rec(c, slot_env, next_slot, false));
    }
    return out;
}

static std::string run_slotted_alpha_canon(const std::string& expr) {
    size_t pos = 0;
    IRTree tree = parse_sexpr_or_ir(expr, pos);
    std::unordered_map<std::string, std::string> slot_env;
    int next_slot = 0;
    IRTree canon = slotted_alpha_canon_rec(tree, slot_env, next_slot, false);
    std::ostringstream os;
    os << "{\"canonical\":\"" << json_escape(ir_str(canon))
       << "\",\"slot_count\":" << next_slot << "}";
    return os.str();
}

// ============================================================================
// 9. Native C++17 Deterministic 5x7 Bitmap Glyph OCR over Segmented 2D Grids
// ============================================================================
struct GlyphTemplate { char ch; uint64_t mask; };
static constexpr uint64_t pack5x7(const char* r0, const char* r1, const char* r2, const char* r3, const char* r4, const char* r5, const char* r6) {
    const char* rows[7] = {r0, r1, r2, r3, r4, r5, r6};
    uint64_t m = 0;
    for (int y = 0; y < 7; ++y) {
        for (int x = 0; x < 5; ++x) {
            if (rows[y][x] == '#') m |= (1ULL << (y * 5 + x));
        }
    }
    return m;
}

static std::string run_ocr_widgets_5x7(const std::string& payload) {
    static const GlyphTemplate kFont[] = {
        {'A', pack5x7(".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#")},
        {'B', pack5x7("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####.")},
        {'C', pack5x7(".####", "#....", "#....", "#....", "#....", "#....", ".####")},
        {'D', pack5x7("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####.")},
        {'E', pack5x7("#####", "#....", "#....", "####.", "#....", "#....", "#####")},
        {'F', pack5x7("#####", "#....", "#....", "####.", "#....", "#....", "#....")},
        {'G', pack5x7(".####", "#....", "#....", "#..##", "#...#", "#...#", ".####")},
        {'H', pack5x7("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#")},
        {'I', pack5x7(".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###.")},
        {'J', pack5x7("..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##..")},
        {'K', pack5x7("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#")},
        {'L', pack5x7("#....", "#....", "#....", "#....", "#....", "#....", "#####")},
        {'M', pack5x7("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#")},
        {'N', pack5x7("#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#")},
        {'O', pack5x7(".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###.")},
        {'P', pack5x7("####.", "#...#", "#...#", "####.", "#....", "#....", "#....")},
        {'Q', pack5x7(".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#")},
        {'R', pack5x7("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#")},
        {'S', pack5x7(".####", "#....", "#....", ".###.", "....#", "....#", "####.")},
        {'T', pack5x7("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#..")},
        {'U', pack5x7("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###.")},
        {'V', pack5x7("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#..")},
        {'W', pack5x7("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#")},
        {'X', pack5x7("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#")},
        {'Y', pack5x7("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#..")},
        {'Z', pack5x7("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####")},
        {'0', pack5x7(".###.", "#..##", "#.#.#", "#.#.#", "##..#", "#...#", ".###.")},
        {'1', pack5x7("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###.")},
        {'2', pack5x7(".###.", "#...#", "....#", "..##.", ".#...", "#....", "#####")},
        {'3', pack5x7("####.", "....#", "....#", ".###.", "....#", "....#", "####.")},
        {'4', pack5x7("#...#", "#...#", "#...#", "#####", "....#", "....#", "....#")},
        {'5', pack5x7("#####", "#....", "####.", "....#", "....#", "#...#", ".###.")},
        {'6', pack5x7(".###.", "#....", "####.", "#...#", "#...#", "#...#", ".###.")},
        {'7', pack5x7("#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#...")},
        {'8', pack5x7(".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###.")},
        {'9', pack5x7(".###.", "#...#", "#...#", ".####", "....#", "....#", ".###.")},
    };
    std::vector<std::vector<std::string>> grid;
    std::unordered_map<std::string, int> counts;
    size_t pos = 0;
    while (pos <= payload.size()) {
        size_t nl = payload.find('\n', pos);
        if (nl == std::string::npos) nl = payload.size();
        if (nl > pos) {
            std::vector<std::string> row;
            size_t cpos = pos;
            while (cpos <= nl) {
                size_t tab = payload.find('\t', cpos);
                if (tab == std::string::npos || tab > nl) tab = nl;
                std::string tok = payload.substr(cpos, tab - cpos);
                counts[tok]++;
                row.push_back(std::move(tok));
                if (tab == nl) break;
                cpos = tab + 1;
            }
            if (!row.empty()) grid.push_back(std::move(row));
        }
        if (nl == payload.size()) break;
        pos = nl + 1;
    }
    int h = static_cast<int>(grid.size());
    int w = h > 0 ? static_cast<int>(grid[0].size()) : 0;
    if (h < 5 || w < 3) return "[]";
    for (const auto& r : grid) if (static_cast<int>(r.size()) != w) return "[]";
    std::string bg;
    int bg_cnt = -1;
    for (const auto& kv : counts) { if (kv.second > bg_cnt) { bg_cnt = kv.second; bg = kv.first; } }

    // 8-connected components corresponding to candidate glyph strokes (preserves diagonal strokes in A, K, S, V, X, Z)
    struct GlyphHit { std::string text; int x0, y0, x1, y1, dist; bool is_icon; };
    std::vector<GlyphHit> glyphs;

    auto score_box = [&](int r0, int r1, int c0, int c1, const std::string& fg_tok, bool any_fg,
                         std::string& out_txt, int& out_dist, double& out_cos2, bool& out_icon) -> bool {
        int bw = c1 - c0 + 1, bh = r1 - r0 + 1;
        if (bh < 5 || bw < 2 || bh > 64 || bw > 56 || bw > bh * 2) return false;
        uint64_t gmask = 0;
        double dens[35];
        double norm_d = 0.0;
        for (int gy = 0; gy < 7; ++gy) {
            int y_lo = r0 + (gy * bh) / 7;
            int y_hi = std::max(y_lo + 1, r0 + ((gy + 1) * bh) / 7);
            for (int gx = 0; gx < 5; ++gx) {
                int x_lo = c0 + (gx * bw) / 5;
                int x_hi = std::max(x_lo + 1, c0 + ((gx + 1) * bw) / 5);
                int fg_c = 0, tot_c = 0;
                for (int yy = y_lo; yy < y_hi; ++yy) {
                    for (int xx = x_lo; xx < x_hi; ++xx) {
                        tot_c++;
                        bool is_fg = any_fg ? (grid[yy][xx] != bg) : (grid[yy][xx] == fg_tok);
                        if (is_fg) fg_c++;
                    }
                }
                double dv = (tot_c > 0) ? ((double)fg_c / (double)tot_c) : 0.0;
                dens[gy * 5 + gx] = dv;
                norm_d += dv * dv;
                if (tot_c > 0 && fg_c * 3 >= tot_c) gmask |= (1ULL << (gy * 5 + gx));
            }
        }
        if (norm_d <= 1e-6) return false;
        char best_ch = 0;
        int best_d = 99;
        for (const auto& gt : kFont) {
            int d = __builtin_popcountll(gmask ^ gt.mask);
            if (d < best_d) { best_d = d; best_ch = gt.ch; }
        }
        double best_cos2 = 0.0;
        char cos_ch = 0;
        for (const auto& gt : kFont) {
            int pop = __builtin_popcountll(gt.mask);
            if (pop == 0) continue;
            double dot = 0.0;
            for (int b = 0; b < 35; ++b) {
                if ((gt.mask >> b) & 1ULL) dot += dens[b];
            }
            double cs2 = (dot * dot) / (norm_d * (double)pop);
            if (cs2 > best_cos2) { best_cos2 = cs2; cos_ch = gt.ch; }
        }
        if (best_d > 5 && cos_ch && best_cos2 >= 0.6084) {
            best_ch = cos_ch;
            best_d = 4;
        }
        // High-confidence topological UI icon bank (wins over weak Hamming letter match when cosine strictly dominates)
        if (bw >= 5 && bh >= 5 && bw <= bh * 2 && bh <= bw * 2) {
            struct IconTpl { const char* name; uint64_t mask; };
            static const IconTpl kIcons[] = {
                {"ICON_CLOSE",   pack5x7("#...#", ".#.#.", "..#..", ".#.#.", "#...#", ".....", ".....")},
                {"ICON_CLOSE",   pack5x7("#...#", ".#.#.", "..#..", "..#..", ".#.#.", "#...#", ".....")},
                {"ICON_MENU",    pack5x7("#####", ".....", "#####", ".....", "#####", ".....", ".....")},
                {"ICON_MENU",    pack5x7("#####", ".....", ".....", "#####", ".....", ".....", "#####")},
                {"ICON_PLUS",    pack5x7("..#..", "..#..", "#####", "..#..", "..#..", ".....", ".....")},
                {"ICON_CHECK",   pack5x7("....#", "...#.", "#.#..", ".#...", ".....", ".....", ".....")},
                {"ICON_CHECK",   pack5x7(".....", "....#", "...#.", "#.#..", ".#...", ".....", ".....")},
                {"ICON_SEARCH",  pack5x7(".##..", "#..#.", "#..#.", ".##..", "...#.", "....#", ".....")},
                {"ICON_BACK",    pack5x7("..#..", ".#...", "#####", ".#...", "..#..", ".....", ".....")},
                {"ICON_FORWARD", pack5x7("..#..", "...#.", "#####", "...#.", "..#..", ".....", ".....")},
                {"ICON_PLAY",    pack5x7("#....", "###..", "#####", "###..", "#....", ".....", ".....")},
            };
            double best_ic2 = 0.0;
            const char* best_ic = nullptr;
            for (const auto& it : kIcons) {
                int pop = __builtin_popcountll(it.mask);
                if (pop == 0) continue;
                double dot = 0.0;
                for (int b = 0; b < 35; ++b) {
                    if ((it.mask >> b) & 1ULL) dot += dens[b];
                }
                double cs2 = (dot * dot) / (norm_d * (double)pop);
                if (cs2 > best_ic2) { best_ic2 = cs2; best_ic = it.name; }
            }
            if (best_ic && ((best_ch == 0 || best_d > 5) ? (best_ic2 >= 0.72) : (best_ic2 >= 0.88 && best_ic2 > best_cos2 + 0.08))) {
                out_txt = best_ic;
                out_dist = 2;
                out_cos2 = best_ic2;
                out_icon = true;
                return true;
            }
        }
        if (best_ch && best_d <= 5) {
            out_txt = std::string(1, best_ch);
            out_dist = best_d;
            out_cos2 = best_cos2;
            out_icon = false;
            return true;
        }
        return false;
    };

    auto match_box = [&](int r0, int r1, int c0, int c1, const std::string& fg_tok, bool any_fg) {
        std::string txt;
        int dist = 99;
        double cs2 = 0.0;
        bool is_ic = false;
        if (score_box(r0, r1, c0, c1, fg_tok, any_fg, txt, dist, cs2, is_ic)) {
            glyphs.push_back({txt, c0, r0, c1 + 1, r1 + 1, dist, is_ic});
        }
    };

    auto extract_pass = [&](bool any_fg) {
        std::vector<uint8_t> vis((size_t)h * (size_t)w, 0);
        std::vector<std::pair<int, int>> st;
        struct SmallFrag { int r0, r1, c0, c1; std::string fg; };
        std::vector<SmallFrag> small_frags;

        for (int sr = 0; sr < h; ++sr) {
            for (int sc = 0; sc < w; ++sc) {
                size_t sidx = (size_t)sr * (size_t)w + (size_t)sc;
                if (vis[sidx] || grid[sr][sc] == bg) continue;
                vis[sidx] = 1;
                st.clear();
                st.push_back({sr, sc});
                int r0 = sr, r1 = sr, c0 = sc, c1 = sc;
                std::string fg_tok = grid[sr][sc];
                while (!st.empty()) {
                    auto [r, c] = st.back();
                    st.pop_back();
                    if (r < r0) r0 = r; if (r > r1) r1 = r;
                    if (c < c0) c0 = c; if (c > c1) c1 = c;
                    for (int dr = -1; dr <= 1; ++dr) {
                        for (int dc = -1; dc <= 1; ++dc) {
                            if (dr == 0 && dc == 0) continue;
                            int nr = r + dr, nc = c + dc;
                            if (nr >= 0 && nr < h && nc >= 0 && nc < w) {
                                size_t nidx = (size_t)nr * (size_t)w + (size_t)nc;
                                if (!vis[nidx] && (any_fg ? (grid[nr][nc] != bg) : (grid[nr][nc] == fg_tok))) {
                                    vis[nidx] = 1;
                                    st.push_back({nr, nc});
                                }
                            }
                        }
                    }
                }
                int bw = c1 - c0 + 1, bh = r1 - r0 + 1;
                if (bh < 5 || bw < 2) {
                    if (bw >= 2 && bw <= 32 && bh <= 32) small_frags.push_back({r0, r1, c0, c1, fg_tok});
                    continue;
                }
                if (bh > 64) continue;
                // Wide touching/kerned glyph blob -> greedy cosine-maximizing sliding-window glyph cutter
                if (bw > (int)(bh * 1.15) && bw >= 8 && bw <= 240) {
                    std::vector<GlyphHit> seg_hits;
                    int cur_x = c0;
                    int cw_min = std::max(3, (bh * 45) / 100);
                    int cw_max = std::min(bw, std::max(cw_min + 2, (bh * 105) / 100));
                    bool seg_ok = true;
                    while (cur_x <= c1) {
                        int rem = c1 - cur_x + 1;
                        if (rem < 2) break;
                        std::string best_t;
                        int best_d = 99, best_w = 0;
                        double best_c2 = 0.0;
                        bool best_ic = false;
                        int hi_w = std::min(rem, cw_max);
                        int lo_w = std::min(rem, cw_min);
                        for (int cw = lo_w; cw <= hi_w; ++cw) {
                            std::string t_c;
                            int d_c = 99;
                            double c2 = 0.0;
                            bool ic = false;
                            if (score_box(r0, r1, cur_x, cur_x + cw - 1, fg_tok, any_fg, t_c, d_c, c2, ic) && !ic) {
                                if (c2 > best_c2 || (std::abs(c2 - best_c2) < 1e-6 && d_c < best_d)) {
                                    best_c2 = c2; best_d = d_c; best_t = t_c; best_w = cw; best_ic = ic;
                                }
                            }
                        }
                        if (best_w <= 0 || best_c2 < 0.62) { seg_ok = false; break; }
                        seg_hits.push_back({best_t, cur_x, r0, cur_x + best_w, r1 + 1, best_d, best_ic});
                        cur_x += best_w;
                        // Skip blank separator columns if any
                        while (cur_x <= c1) {
                            bool col_has = false;
                            for (int rr = r0; rr <= r1; ++rr) {
                                if (any_fg ? (grid[rr][cur_x] != bg) : (grid[rr][cur_x] == fg_tok)) { col_has = true; break; }
                            }
                            if (col_has) break;
                            cur_x++;
                        }
                    }
                    if (seg_ok && !seg_hits.empty()) {
                        for (auto& sh : seg_hits) glyphs.push_back(std::move(sh));
                        continue;
                    }
                }
                match_box(r0, r1, c0, c1, fg_tok, any_fg);
            }
        }

        // Cluster nearby multi-bar small fragments (e.g. hamburger MENU icon, '=', ':') into icon boxes
        if (!small_frags.empty()) {
            std::vector<uint8_t> used(small_frags.size(), 0);
            for (size_t i = 0; i < small_frags.size(); ++i) {
                if (used[i]) continue;
                used[i] = 1;
                int r0 = small_frags[i].r0, r1 = small_frags[i].r1;
                int c0 = small_frags[i].c0, c1 = small_frags[i].c1;
                bool changed = true;
                while (changed) {
                    changed = false;
                    for (size_t j = 0; j < small_frags.size(); ++j) {
                        if (used[j]) continue;
                        const auto& f = small_frags[j];
                        if (f.c1 >= c0 - 4 && f.c0 <= c1 + 4 && f.r1 >= r0 - 6 && f.r0 <= r1 + 6) {
                            used[j] = 1;
                            r0 = std::min(r0, f.r0); r1 = std::max(r1, f.r1);
                            c0 = std::min(c0, f.c0); c1 = std::max(c1, f.c1);
                            changed = true;
                        }
                    }
                }
                match_box(r0, r1, c0, c1, small_frags[i].fg, any_fg);
            }
        }
    };

    extract_pass(false);
    if (glyphs.empty()) {
        // Fallback for anti-aliased TrueType glyphs where edge shading splits single-color components
        extract_pass(true);
    }
    if (glyphs.empty()) return "[]";
    std::sort(glyphs.begin(), glyphs.end(), [](const GlyphHit& a, const GlyphHit& b) {
        if (std::abs(a.y0 - b.y0) > 3) return a.y0 < b.y0;
        return a.x0 < b.x0;
    });
    struct WordBox { std::string text; int x0, y0, x1, y1, total_dist; bool is_icon; };
    std::vector<WordBox> words;
    for (const auto& g : glyphs) {
        if (!g.is_icon && !words.empty() && !words.back().is_icon) {
            auto& wcur = words.back();
            int gap = g.x0 - wcur.x1;
            int dy = std::abs(g.y0 - wcur.y0);
            int gh = std::max(5, g.y1 - g.y0);
            if (dy <= 3 && gap >= 0 && gap <= std::max(3, gh / 2)) {
                wcur.text += g.text;
                wcur.x1 = std::max(wcur.x1, g.x1);
                wcur.y0 = std::min(wcur.y0, g.y0);
                wcur.y1 = std::max(wcur.y1, g.y1);
                wcur.total_dist += g.dist;
                continue;
            }
        }
        words.push_back({g.text, g.x0, g.y0, g.x1, g.y1, g.dist, g.is_icon});
    }
    std::ostringstream os;
    os << "[";
    for (size_t i = 0; i < words.size(); ++i) {
        if (i) os << ",";
        double cx = (words[i].x0 + words[i].x1) * 0.5;
        double cy = (words[i].y0 + words[i].y1) * 0.5;
        os << "{\"text\":\"" << json_escape(words[i].text)
           << "\",\"left\":" << words[i].x0
           << ",\"top\":" << words[i].y0
           << ",\"width\":" << (words[i].x1 - words[i].x0)
           << ",\"height\":" << (words[i].y1 - words[i].y0)
           << ",\"centroid\":[" << cx << "," << cy << "]"
           << ",\"dist\":" << words[i].total_dist << "}";
    }
    os << "]";
    return os.str();
}

thread_local std::string g_last_result;

}  // namespace

extern "C" {

const char* cpp_ppr_retrieve(const char* payload, int limit, double alpha, int iters) {
    if (!payload) return "{\"hits\":[],\"seed_entities\":[]}";
    g_last_result = run_bipartite_ppr(std::string(payload), limit, alpha, iters);
    return g_last_result.c_str();
}

const char* cpp_plotkin_lgg(const char* expr_a, const char* expr_b) {
    if (!expr_a || !expr_b) return "{\"pattern\":\"?h0\"}";
    g_last_result = run_plotkin_lgg_pair(std::string(expr_a), std::string(expr_b));
    return g_last_result.c_str();
}

const char* cpp_egraph_canon(const char* expr) {
    if (!expr) return "";
    size_t p = 0;
    g_last_result = ir_str(egraph_canon(parse_ir(std::string(expr), p)));
    return g_last_result.c_str();
}

const char* cpp_git_ast_congruence(const char* payload) {
    if (!payload) return "{\"hunk_count\":0,\"congruence_class_count\":0,\"classes\":[]}";
    g_last_result = run_git_ast_congruence(std::string(payload));
    return g_last_result.c_str();
}

const char* cpp_estitch_compress_batch(const char* payload, int min_savings) {
    if (!payload) return "{\"expr_count\":0,\"nodes_before\":0,\"nodes_after\":0,\"mdl_ratio\":1.0,\"abstractions\":[]}";
    g_last_result = run_estitch_compress_batch(std::string(payload), min_savings);
    return g_last_result.c_str();
}

const char* cpp_delta_egraph_saturate(const char* payload, int max_iters, int max_nodes) {
    if (!payload) return "{\"canonical\":\"\",\"equivalent\":false,\"epochs\":0,\"nodes\":0,\"eclasses\":0,\"delta_nodes_checked\":0,\"saturated\":true}";
    g_last_result = run_delta_egraph_saturate(std::string(payload), max_iters, max_nodes);
    return g_last_result.c_str();
}

const char* cpp_ruler_infer_rules(const char* payload, int max_depth, int max_rules) {
    g_last_result = run_ruler_infer_rules(payload ? std::string(payload) : std::string(), max_depth, max_rules);
    return g_last_result.c_str();
}

const char* cpp_segment_ui_widgets_2d(const char* payload, int min_w, int min_h) {
    g_last_result = run_segment_ui_widgets_2d(payload ? std::string(payload) : std::string(), min_w, min_h);
    return g_last_result.c_str();
}

const char* cpp_slotted_alpha_canon(const char* expr) {
    if (!expr) return "{\"canonical\":\"\",\"slot_count\":0}";
    g_last_result = run_slotted_alpha_canon(std::string(expr));
    return g_last_result.c_str();
}

const char* cpp_ocr_widgets_5x7(const char* payload) {
    g_last_result = run_ocr_widgets_5x7(payload ? std::string(payload) : std::string());
    return g_last_result.c_str();
}

}
