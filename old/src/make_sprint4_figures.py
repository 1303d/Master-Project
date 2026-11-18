"""Figures for the Sprint 4 report and slides (reports/sprint4_final/figures/). Reads existing tables only.

    py src/make_sprint4_figures.py

One style for all: light surface, categorical slots in fixed order (blue, orange, aqua), recessive grid, thin
bars with direct labels. Every figure's data source is printed in its footer.
"""
import json
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "reports/sprint4_final/figures"
SURF, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
S1, S2, S3, MUTED = "#2a78d6", "#eb6834", "#1baf7a", "#a8a79f"
plt.rcParams.update({"figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF,
                     "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID,
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
                     "axes.titlesize": 11, "axes.titleweight": "bold", "legend.frameon": False})


def save(fig, name, source):
    fig.text(0.01, 0.005, f"Source: {source}", fontsize=7.5, color=INK2, ha="left", va="bottom")
    fig.savefig(OUT / name, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)


def fig_kmeans():
    u = pd.read_csv(ROOT / "reports/sprint4_kmeans/metrics_umap10.csv")
    r = pd.read_csv(ROOT / "reports/sprint4_kmeans/metrics_raw.csv")
    panels = [("inertia", "Inertia (lower = tighter)"), ("silhouette_space", "Silhouette (own space)"),
              ("davies_bouldin", "Davies-Bouldin (lower = better)"),
              ("calinski_harabasz", "Calinski-Harabasz (higher = better)"),
              ("sub_ami_mean", "Stability: AMI across 80% subsets")]
    fig, axs = plt.subplots(2, 3, figsize=(12, 6.4))
    for ax, (col, title) in zip(axs.flat, panels):
        ax.plot(u.K, u[col], color=S1, lw=2, marker="o", ms=4, label="UMAP-10")
        if r[col].notna().any():
            ax.plot(r.K, r[col], color=S2, lw=2, marker="o", ms=4, label="raw 384-d")
        ax.axvspan(200, 350, color=S1, alpha=0.07, lw=0)
        ax.axvline(250, color=INK2, lw=1, ls="--")
        ax.set_title(title, loc="left")
        ax.set_xlabel("K")
    axs.flat[4].axhline(0.842, color=S3, lw=1.5, ls=":")
    axs.flat[4].text(600, 0.848, "HDBSCAN 374 (.842)", color=INK2, fontsize=8, ha="right")
    axs.flat[0].legend(loc="upper right")
    ax = axs.flat[5]
    ax.axis("off")
    ax.text(0, 0.95, "Reading the curves", fontweight="bold", va="top")
    ax.text(0, 0.80, "• No clear elbow in either space.\n• Silhouette rises with K; it does not peak.\n"
            "• UMAP-10 stability is flat: AMI .887-.889\n  for K = 200-350 (shaded).\n"
            "• K = 250 chosen (dashed line).\n• Raw 384-d is unstable at every K\n  (AMI .54-.68).",
            va="top", color=INK2, linespacing=1.5)
    fig.suptitle("k-means sweep, K = 50-600 (11,093 skills; 5 seeds, five 80% subsets)", x=0.01, ha="left",
                 fontweight="bold")
    fig.tight_layout(rect=(0, 0.03, 1, 0.96))
    save(fig, "fig01_kmeans_metrics.png", "reports/sprint4_kmeans/metrics_umap10.csv, metrics_raw.csv, k_choice.md")


def fig_leaves():
    info = json.loads((ROOT / "reports/sprint4_review/hierarchy_library_separate/info.json").read_text())
    stages = [("HDBSCAN topics (Sprint 3)", 374, None), ("Eligible after Lochan's screens", 335, "39 excluded"),
              ("Leaves after the review", 330, "-6 removed, +1 reinstated"),
              ("Domain tree leaves", info["tree_leaves"], f"+ {info['library_branch_topics']} in Cross-sector Skills")]
    fig, ax = plt.subplots(figsize=(9, 3.6))
    y = list(range(len(stages)))[::-1]
    ax.barh(y, [s[1] for s in stages], color=[MUTED, MUTED, S1, S1], height=0.55)
    for yi, (lab, n, note) in zip(y, stages):
        ax.text(n + 4, yi, f"{n}" + (f"   ({note})" if note else ""), va="center", fontsize=10)
    ax.set_yticks(y, [s[0] for s in stages])
    ax.set_xlim(0, 470)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("topics")
    ax.set_title("Leaf topics before and after the review", loc="left")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    save(fig, "fig02_leaf_counts.png", "reports/sprint4_review/apply_report.md, step1_3_summary.json, "
         "hierarchy_library_separate/info.json")


def fig_status():
    st = pd.read_csv(ROOT / "reports/sprint4_review/skill_member_review.csv", keep_default_na=False)
    order = ["STAYS", "MOVE_CONFIRMED", "DESTINATION_CANDIDATE", "KNOWN_SKILL_OR_TOOL", "NOT_A_SKILL_CANDIDATE",
             "EXTRACTION_ERROR_CANDIDATE", "MANUAL_REVIEW"]
    c = st.status.value_counts().reindex(order).fillna(0).astype(int)
    fig, ax = plt.subplots(figsize=(9, 3.8))
    y = list(range(len(order)))[::-1]
    ax.barh(y, c.values, color=S1, height=0.55)
    for yi, v in zip(y, c.values):
        ax.text(v + 25, yi, f"{v:,}", va="center")
    ax.set_yticks(y, order)
    ax.set_xlim(0, c.max() * 1.15)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel(f"(skill, original topic) rows; total {len(st):,}")
    ax.set_title("Member status table: nothing is deleted", loc="left")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    save(fig, "fig03_member_status.png", "reports/sprint4_review/skill_member_review.csv")


def fig_tree():
    d = ROOT / "reports/sprint4_review/hierarchy_library_separate"
    h = pd.read_csv(d / "hierarchy.csv", keep_default_na=False)
    g = pd.read_csv(d / "group_names.csv", keep_default_na=False).set_index("group_id")
    l4s = [x for x in sorted(h.L4.unique()) if x != "LIB_L4"] + ["LIB_L4"]
    fig, ax = plt.subplots(figsize=(15, 8.6))
    ax.axis("off")
    ax.set_xlim(0, 3)
    ax.set_ylim(0, 3)
    for i, l4 in enumerate(l4s):
        cx, cy = i % 3, 2 - i // 3
        sub = h[h.L4 == l4]
        n = sub.topic_id.nunique()
        lib = l4 == "LIB_L4"
        ax.add_patch(FancyBboxPatch((cx + 0.03, cy + 0.04), 0.94, 0.92, boxstyle="round,pad=0,rounding_size=0.03",
                                    fc="#f1f0ec" if not lib else "#e8f6f0", ec=S3 if lib else GRID, lw=1.2))
        flag = " (flag: mixed)" if g.flag.get(l4, "") == "mixed" else ""
        import textwrap
        title = textwrap.fill(g.name[l4], 40)
        two = "\n" in title
        ax.text(cx + 0.07, cy + 0.9, title, fontweight="bold", fontsize=10.5, va="top")
        ax.text(cx + 0.07, cy + (0.705 if two else 0.79), f"{l4} · {n} leaf topics{flag}", fontsize=8.5, color=INK2,
                va="top")
        if lib:
            ax.text(cx + 0.07, cy + 0.66, "37 transversal topics, one group per level\n(separate branch, Dhanush's "
                    "decision)\n+ 908 library links to domain topics", fontsize=9, va="top", color=INK2,
                    linespacing=1.5)
            continue
        l3 = sub.groupby("L3").topic_id.nunique().sort_values(ascending=False)
        lines = [f"• {g.name[k]} ({v})" + (" *" if g.flag.get(k, "") == "mixed" else "") for k, v in l3.items()]
        ax.text(cx + 0.07, cy + (0.595 if two else 0.68), "\n".join(lines), fontsize=8.6, va="top", linespacing=1.45)
    fig.suptitle("Final hierarchy, top two levels (cut B): 8 domain groups + Cross-sector Skills. "
                 "(n) = leaf topics; * = gpt-oss flag 'mixed'. Group names are AI-generated, under review.",
                 x=0.01, ha="left", fontsize=11, fontweight="bold")
    save(fig, "fig04_tree_top_levels.png", "reports/sprint4_review/hierarchy_library_separate/hierarchy.csv, "
         "group_names.csv")


def fig_eval():
    before = pd.read_csv(ROOT / "reports/sprint4_hierarchy/esco_purity.csv")
    before = before[before.cut.isin(["-", "B"])]
    opt2 = pd.read_csv(ROOT / "reports/sprint4_review/hierarchy/evaluation.csv")
    final = pd.read_csv(ROOT / "reports/sprint4_review/hierarchy_library_separate/evaluation.csv")
    opt2, final = opt2[opt2.cut == "B"], final[final.cut == "B"]
    levels = ["L1 (leaves)", "L2", "L3", "L4"]
    fig, axs = plt.subplots(1, 3, figsize=(15, 4.6))
    ax = axs[0]
    w = 0.26
    for j, (df, lab, col) in enumerate([(before, "before review (335 leaves)", MUTED),
                                        (opt2, "after, all 330 in tree", S2),
                                        (final, "final: 293 + Cross-sector branch", S1)]):
        v = [df[(df.level == lv) & (df.esco_level == 1)].purity_minus_baseline.iloc[0] for lv in levels]
        xs = [i + (j - 1) * w for i in range(4)]
        ax.bar(xs, v, width=w - 0.03, color=col, label=lab)
        for x, vv in zip(xs, v):
            ax.text(x, vv + 0.004, f"{vv:.3f}".lstrip("0"), ha="center", fontsize=6.8)
    ax.set_xticks(range(4), ["leaves", "L2", "L3", "L4"])
    ax.set_title("ESCO purity minus random baseline\n(ESCO level 1)", loc="left")
    ax.legend(fontsize=7.5, loc="upper right")
    ax.set_ylim(0, 0.29)
    ax = axs[1]
    nn = final[final.esco_level == 1].set_index("level")
    lv3 = ["L2", "L3", "L4"]
    xs = range(3)
    ax.bar([x - 0.18 for x in xs], nn.loc[lv3, "nn_agreement"], width=0.34, color=S1, label="observed")
    ax.bar([x + 0.18 for x in xs], nn.loc[lv3, "nn_baseline"], width=0.34, color=MUTED, label="random labels")
    for x, a, b in zip(xs, nn.loc[lv3, "nn_agreement"], nn.loc[lv3, "nn_baseline"]):
        ax.text(x - 0.18, a + 0.01, f"{a:.3f}", ha="center", fontsize=7.5)
        ax.text(x + 0.18, b + 0.01, f"{b:.3f}", ha="center", fontsize=7.5)
    ax.set_xticks(list(xs), lv3)
    ax.set_ylim(0, 1)
    ax.set_title("Nearest-neighbour agreement (final)", loc="left")
    ax.set_xlabel("share of leaves whose nearest leaf is in the same group")
    ax.legend(fontsize=8, loc="upper left")
    ax = axs[2]
    ob = pd.read_csv(ROOT / "reports/sprint4_hierarchy/cuts_summary.csv")
    nb = pd.read_csv(ROOT / "reports/sprint4_review/hierarchy_library_separate/cuts_summary.csv")
    ob, nb = ob[ob.cut == "B"].set_index("level"), nb[nb.cut == "B"].set_index("level")
    for j, (df, lab, col) in enumerate([(ob, "before review", MUTED), (nb, "final", S1)]):
        v = df.loc[lv3, "ami_topic_subset"]
        xs2 = [i + (j - 0.5) * 0.36 for i in range(3)]
        ax.bar(xs2, v, width=0.33, color=col, label=lab)
        for x, vv in zip(xs2, v):
            ax.text(x, vv + 0.01, f"{vv:.3f}", ha="center", fontsize=7.5)
    ax.set_xticks(range(3), lv3)
    ax.set_ylim(0, 1)
    ax.set_title("Stability (AMI, 80% topic subsets)", loc="left")
    ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    save(fig, "fig05_eval_per_level.png", "reports/sprint4_hierarchy/esco_purity.csv, cuts_summary.csv; "
         "reports/sprint4_review/hierarchy*/evaluation.csv, cuts_summary.csv (cut B)")


def fig_models():
    sc = pd.read_csv(ROOT / "reports/v8_dev_evaluation_2026-10-30/free_models_scores.csv")
    pr = pd.read_csv(ROOT / "reports/v8_dev_evaluation_2026-10-30/free_models_paired.csv")
    print(sc.columns.tolist(), pr.columns.tolist())
    sc = sc[sc.gold == "v4"]
    order = ["claude-haiku-5-5_v8", "mistral-large-4-0_v8", "qwen_qwen3.8-27b_v8", "openai_gpt-oss-120b_v8"]
    label = {"claude-haiku-5-5_v8": "Claude Haiku 5.5\n(paid benchmark)", "mistral-large-4-0_v8": "Mistral Large 4\n(free)",
             "qwen_qwen3.8-27b_v8": "Qwen3.8 27B\n(free, Groq)", "openai_gpt-oss-120b_v8": "gpt-oss-120b\n(free, Groq)"}
    sc = sc.set_index("run").loc[order]
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.2), gridspec_kw={"width_ratios": [1.1, 1]})
    ax = axs[0]
    ax.bar(range(4), sc.F1_strict, color=[S1, S2, S3, MUTED], width=0.55)
    for i, v in enumerate(sc.F1_strict):
        ax.text(i, v + 0.01, f"{v:.3f}", ha="center")
    ax.set_xticks(range(4), [label[r] for r in order], fontsize=8.5)
    ax.set_ylim(0, 0.9)
    ax.set_title("Strict F1, prompt v8, gold v4 (dev, 50 postings)", loc="left")
    ax = axs[1]
    p = pr[(pr.gold == "v4") & (pr.metric == "strict") & (pr.baseline == "claude-haiku-5-5_v8")]
    p = p.set_index("this").loc[["mistral-large-4-0_v8", "openai_gpt-oss-120b_v8"]]
    rows = [("Mistral Large 4 - Haiku", p.loc["mistral-large-4-0_v8"]),
            ("gpt-oss-120b - Haiku", p.loc["openai_gpt-oss-120b_v8"])]
    q = pr[(pr.gold == "v4") & (pr.metric == "strict") & (pr.baseline == "qwen_qwen3.8-27b_v8")
           & (pr.this == "mistral-large-4-0_v8")].iloc[0]
    rows.append(("Mistral Large 4 - Qwen", q))
    for i, (lab, r) in enumerate(rows):
        ax.plot([r.ci95_low, r.ci95_high], [i, i], color=INK2, lw=2)
        ax.plot(r["diff"], i, "o", color=S1, ms=8)
        ax.text(0.09, i, f"{r['diff']:+.3f} [{r.ci95_low:+.3f}, {r.ci95_high:+.3f}]", va="center",
                fontsize=8.5)
    ax.axvline(0, color=INK2, lw=1)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.invert_yaxis()
    ax.set_xlim(-0.2, 0.26)
    ax.grid(axis="y", visible=False)
    ax.set_title("Paired difference in strict F1, 95% bootstrap interval\n(2,000 draws, same 50 postings)", loc="left")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    save(fig, "fig06_model_comparison.png", "reports/v8_dev_evaluation_2026-10-30/free_models_scores.csv, "
         "free_models_paired.csv, free_models_result.md")


def fig_naming():
    n = pd.read_csv(ROOT / "reports/sprint4_naming/topic_names.csv", keep_default_na=False)
    a = pd.read_csv(ROOT / "reports/sprint4_naming/agreement_with_lochan.csv", keep_default_na=False)
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.4))
    flags = ["ok", "vague", "mixed", "not_a_skill"]
    c = n.flag.value_counts().reindex(flags).fillna(0).astype(int)
    ax = axs[0]
    ax.bar(range(4), c.values, color=S1, width=0.55)
    for i, v in enumerate(c.values):
        ax.text(i, v + 5, str(v), ha="center")
    ax.set_xticks(range(4), flags)
    ax.set_title("Flags from the naming model (374 topics)", loc="left")
    ax.set_ylim(0, 370)
    ag = a.agreement.value_counts().reindex(["exact", "close", "different"]).fillna(0).astype(int)
    ax = axs[1]
    ax.bar(range(3), ag.values, color=S2, width=0.5)
    for i, v in enumerate(ag.values):
        ax.text(i, v + 5, str(v), ha="center")
    ax.set_xticks(range(3), ["exact", "close (cosine >= .80)", "different"])
    ax.set_title("Agreement with Lochan's earlier names (374)", loc="left")
    ax.set_ylim(0, 280)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    save(fig, "fig07_naming.png", "reports/sprint4_naming/topic_names.csv, agreement_with_lochan.csv, naming_report.md")


def fig_tokens():
    t = pd.read_csv(ROOT / "reports/token_calls.csv")
    t = t[t.called_at.str[:10] >= "2026-10-24"]
    step = {"skill_extraction_v3": "QwenBatch v3 (2,000-posting sample, paused)",
            "topic_naming_batch_v1": "Topic naming, gpt-oss-120b (374 topics)",
            "group_naming_batch_v1": "Group naming, gpt-oss-120b"}

    def lab(r):
        if r.prompt_version in step:
            return step[r.prompt_version]
        if r.model == "mistral-large-4-0":
            return "Mistral Large 4 v8 (dev + 433 batch postings)"
        if r.model == "claude-haiku-5-5":
            return "Haiku prompt tests v5-v8a (dev)"
        return "Other free-model dev runs (Qwen, gpt-oss, Gemini)"

    t["step"] = t.apply(lab, axis=1)
    g = t.groupby("step")[["tokens_in", "tokens_out"]].sum()
    g["total"] = g.sum(axis=1)
    g = g.sort_values("total")
    fig, ax = plt.subplots(figsize=(10, 3.8))
    y = range(len(g))
    ax.barh(y, g.tokens_in / 1e6, color=S1, height=0.55, label="input")
    ax.barh(y, g.tokens_out / 1e6, left=g.tokens_in / 1e6, color=S2, height=0.55, label="output")
    for yi, tot in zip(y, g.total):
        ax.text(tot / 1e6 + 0.05, yi, f"{tot:,.0f}", va="center", fontsize=8.5)
    ax.set_yticks(list(y), g.index, fontsize=8.5)
    ax.set_xlabel("million tokens")
    ax.set_xlim(0, g.total.max() / 1e6 * 1.22)
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower right")
    ax.set_title("Pipeline API tokens in Sprint 4 (calls logged 2026-10-24 to 2026-11-06)", loc="left")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    save(fig, "fig08_tokens.png", "reports/token_calls.csv (Qwen's 10 naming calls are not in it: 28,564 tokens "
         "from cache/groq/topic_naming)")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for f in (fig_kmeans, fig_leaves, fig_status, fig_tree, fig_eval, fig_models, fig_naming, fig_tokens):
        f()
