import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

RESULTS_PATH = "results.csv"
OUTPUT_DIR = "analysis_output"


def binary_levels(df, cue):
    """Two-level grouping for a plain 0/1 cue column."""
    return df[cue].map({0: "0", 1: "1"})


def url_levels(df):
    """Fine-grained URL-count level, straight off the raw `url_count`
    column (exact counts 0-10, then bucketed tail for sparsity/n
    stability past that). This is the level of granularity that exposes
    the U-shape: phishing peaks at 1 URL, dips hard across 2-10, then
    spikes again in the long tail before dropping off past ~50."""
    def bucket(n):
        if n <= 10:
            return str(n)
        if n <= 20:
            return "11-20"
        if n <= 50:
            return "21-50"
        return "50+"

    order = [str(n) for n in range(11)] + ["11-20", "21-50", "50+"]
    return df["url_count"].apply(bucket), order


def subdomain_levels(df):
    """Ordinal subdomain-depth level, straight off the raw
    `subdomain_depth` column (exact number of dot-separated subdomain
    labels), rather than reconstructed from the gt_1/gt_2/gt_3 threshold
    cues -- gives the true per-level shape instead of cumulative buckets."""
    order = [str(n) for n in sorted(df["subdomain_depth"].unique())]
    return df["subdomain_depth"].astype(str), order


# Plain binary cues: shown as their own two-level ("0" / "1") groups.
BINARY_CUES = [
    "display_name_mismatch",
    "generic_greeting",
    "credential_or_payment_request",
    "abused_tld",
    "brand_outside_domain",
    "uses_url_shortener",
    "urgency_or_threat_language",
    "gain_framing",
    "loss_framing",
    "fear_exploitation",
    "curiosity_exploitation",
    "trust_exploitation",
]


def build_groups(df):
    """Return {group_name: (level_series, level_order)} for every cue
    or cue-cluster we want a phishing-probability-by-level breakdown for."""
    groups = {}

    for cue in BINARY_CUES:
        groups[cue] = (binary_levels(df, cue), ["0", "1"])

    groups["url_count"] = url_levels(df)
    groups["subdomain_depth"] = subdomain_levels(df)

    return groups


def summarise(levels, order, label):
    """Given a level series and label series, return an ordered DataFrame
    with, per level: how many phishing / benign emails sit at that level,
    what fraction of all phishing (pct_of_phishing) and of all benign
    (pct_of_benign) emails that is, and the likelihood ratio
    pct_of_phishing / pct_of_benign.

    Unlike P(phishing | level), the likelihood ratio doesn't depend on the
    dataset's phishing/benign mix: 1 = level is equally common in both
    classes (uninformative), >1 = more common in phishing, <1 = more common
    in benign. inf = level never seen in benign, 0 = never seen in phishing."""
    counts = (
        pd.crosstab(levels, label)
        .reindex(index=order, columns=[0, 1], fill_value=0)
        .rename(columns={0: "n_benign", 1: "n_phishing"})
    )
    table = counts[["n_phishing", "n_benign"]].copy()
    table["pct_of_phishing"] = table["n_phishing"] / (label == 1).sum()
    table["pct_of_benign"] = table["n_benign"] / (label == 0).sum()
    # numpy division: x/0 -> inf, 0/0 -> nan (level empty in both classes)
    with np.errstate(divide="ignore", invalid="ignore"):
        table["likelihood_ratio"] = (
            table["pct_of_phishing"].to_numpy()
            / table["pct_of_benign"].to_numpy()
        )
    return table


def plot_shape(table, group_name, out_dir):
    """Bar chart of the likelihood ratio per level on a log scale (so 2x and
    0.5x sit the same distance from the 'uninformative' line at 1). Levels
    whose ratio is inf or 0 can't be drawn on a log axis, so they're labelled
    as text instead of a bar."""
    n_levels = len(table)
    width = max(5, 0.5 * n_levels)
    fig, ax = plt.subplots(figsize=(width, 4))
    x = list(range(n_levels))
    lr = table["likelihood_ratio"]
    drawable = np.isfinite(lr) & (lr > 0)

    colors = ["#c0392b" if v > 1 else "#2c7fb8" for v in lr.fillna(1)]
    heights = lr.where(drawable, np.nan)
    ax.bar(x, heights, color=colors)
    ax.set_yscale("log")
    ax.axhline(1, color="black", linestyle="--", linewidth=1,
               label="1 = uninformative")

    finite = lr[drawable]
    lo = min(finite.min(), 1) if len(finite) else 0.1
    hi = max(finite.max(), 1) if len(finite) else 10
    ax.set_ylim(lo / 3, hi * 3)
    for xi, v in zip(x, lr):
        if np.isinf(v):
            ax.text(xi, hi * 1.5, "inf\n(0 benign)", ha="center", va="center",
                    fontsize=7, color="#c0392b")
        elif v == 0:
            ax.text(xi, lo / 1.5, "0\n(0 phish)", ha="center", va="center",
                    fontsize=7, color="#2c7fb8")

    ax.set_xticks(x)
    ax.set_xticklabels(table.index, rotation=45 if n_levels > 6 else 0,
                        ha="right" if n_levels > 6 else "center")
    ax.set_ylabel("% of phishing / % of benign (log)")
    ax.set_xlabel(group_name)
    ax.set_title(f"Likelihood ratio by level: {group_name}")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, f"{group_name}.png"), dpi=120)
    plt.close(fig)


def main():
    df = pd.read_csv(RESULTS_PATH)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    groups = build_groups(df)
    summary_rows = []

    for group_name, (levels, order) in groups.items():
        table = summarise(levels, order, df["label"])
        plot_shape(table, group_name, OUTPUT_DIR)

        print(f"\n=== {group_name} ===")
        print(table.to_string(float_format=lambda v: f"{v:.3f}"))

        for level_name, row in table.iterrows():
            summary_rows.append({"group": group_name, "level": level_name,
                                 **row.to_dict()})

    summary_df = pd.DataFrame(summary_rows)
    summary_path = os.path.join(OUTPUT_DIR, "cue_level_summary.csv")

    alphabetical = summary_df.sort_values("group", kind="stable")
    by_ratio = summary_df.sort_values("likelihood_ratio", ascending=False)

    with open(summary_path, "w", newline="") as f:
        f.write("# sorted alphabetically by cue/group\n")
        alphabetical.to_csv(f, index=False)
        f.write("\n# sorted by likelihood_ratio "
                "(pct_of_phishing / pct_of_benign), descending\n")
        by_ratio.to_csv(f, index=False)

    print(f"\nSaved level summary to {summary_path}")
    print(f"Saved per-group shape plots to {OUTPUT_DIR}/")


if __name__ == "__main__":
    main()
