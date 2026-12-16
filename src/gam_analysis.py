import contextlib
import copy
import csv
import io
import os
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pygam import LogisticGAM, s, l
from pygam.utils import OptimizationError
from scipy.stats import rankdata

RESULTS_PATH = "results.csv"
RAW_DATA_PATHS = ["src/data/CEAS_08.csv", "src/data/Nazario.csv"]
OUTPUT_DIR = "analysis_output"
N_FOLDS = 5
N_BOOT = 100
LAM_GRID = np.logspace(-3, 5, 20)

# The two count-style cues get a smooth term -- these are the ones with a
# non-monotonic shape in the Stage 1 analysis (analyse.py) that a plain
# logistic term can't represent. Their own derived binary threshold cues
# (single_url, url_count_gt_10, subdomain_depth_gt_1/2/3) are deliberately
# left out of the GAM inputs: they're just thresholded versions of the same
# two raw counts, so including both would be pure collinearity, not new
# information for the model.
SMOOTH_FEATURES = ["log_url_count", "subdomain_depth"]

# Every other cue is a plain 0/1 flag -- a linear term is the GAM's
# equivalent of the coefficient a plain logistic regression would fit.
LINEAR_FEATURES = [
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


URL_COUNT_CAP = 50


def build_features(df):
    features = df.copy()
    # url_count ranges 0-467 but is almost entirely 0-10, and the 134 rows
    # (0.3% of the dataset) above 50 are 133 legit / 1 phishing -- a thin,
    # lopsided tail stretching out to 467 that was dragging the spline into
    # wild, non-credible swings out past the range any real data supports.
    # Capping (Winsorizing) at 50 keeps those rows in the fit -- they still
    # count as "capped at 50", the strongest url_count level -- without
    # letting a handful of individual extreme values (e.g. 467) stretch the
    # curve's domain out where there's nothing to constrain it.
    features["url_count_capped"] = features["url_count"].clip(upper=URL_COUNT_CAP)
    features["log_url_count"] = np.log1p(features["url_count_capped"])
    return features


def plot_partial_dependence(gam, term_index, feature_name, x_transform, out_dir):
    term = gam.terms[term_index]
    XX = gam.generate_X_grid(term=term_index)
    pdep, confi = gam.partial_dependence(term=term_index, X=XX, width=0.95)

    x = x_transform(XX[:, term.feature])

    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(x, pdep, color="#c0392b")
    ax.fill_between(x, confi[:, 0], confi[:, 1], color="#c0392b", alpha=0.2)
    ax.set_xlabel(feature_name)
    ax.set_ylabel("partial effect (log-odds of phishing)")
    ax.set_title(f"GAM smooth term: {feature_name}")
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, f"gam_{feature_name}.png"), dpi=120)
    plt.close(fig)


def main():
    df = pd.read_csv(RESULTS_PATH)
    df = build_features(df)

    feature_names = SMOOTH_FEATURES + LINEAR_FEATURES
    X = df[feature_names].to_numpy()
    y = df["label"].to_numpy()

    # n_splines was originally 25 for log_url_count -- way more knots than the
    # data supports. 75% of emails have url_count <= 2, and the spline was
    # spending most of its flexibility chasing the handful of rows out past
    # 100 URLs, producing wild, non-credible swings (+/-100 log-odds) in a
    # region with almost no data. Dropped to 10 -- combined with the
    # URL_COUNT_CAP in build_features() that removes the sparse 51-467 tail
    # entirely, this is now enough knots for the 0-50 range the data
    # actually supports, without over-fitting it. subdomain_depth only has 7
    # distinct values in the data (and only 2 rows above depth=3), so 7
    # splines was essentially one knot per value -- dropped to 5.
    gam = fit_gam(X, y, feature_names)

    summary_buffer = io.StringIO()
    with contextlib.redirect_stdout(summary_buffer):
        gam.summary()
    summary_text = summary_buffer.getvalue()
    print(summary_text)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    summary_path = os.path.join(OUTPUT_DIR, "gam_summary.txt")
    with open(summary_path, "w") as f:
        f.write(summary_text)
    print(f"Saved GAM summary to {summary_path}")

    plot_partial_dependence(
        gam, 0, "url_count", lambda x: np.expm1(x), OUTPUT_DIR
    )
    plot_partial_dependence(
        gam, 1, "subdomain_depth", lambda x: x, OUTPUT_DIR
    )
    print(f"Saved GAM partial-dependence plots to {OUTPUT_DIR}/")

    takeaways_path = os.path.join(OUTPUT_DIR, "gam_takeaways.txt")
    write_takeaways(gam, feature_names, takeaways_path)
    print(f"Saved plain-language GAM takeaways to {takeaways_path}")

    cv_path = os.path.join(OUTPUT_DIR, "gam_cv.txt")
    sections = [
        cross_validate(X, y, feature_names, name, groups)
        for name, groups in cv_groupings(len(df)).items()
    ]
    with open(cv_path, "w") as f:
        f.write("\n\n\n".join(sections))
    print(f"Saved cross-validation results to {cv_path}")

    boot_path = os.path.join(OUTPUT_DIR, "gam_bootstrap.txt")
    bootstrap_coefficients(
        gam, X, y, feature_names, cv_groupings(len(df))["body template"], boot_path
    )
    print(f"Saved bootstrap intervals to {boot_path}")


def bootstrap_coefficients(gam, X, y, feature_names, groups, out_path, n_boot=N_BOOT):
    """Percentile intervals for the linear cue coefficients, as an honest
    alternative to pygam's p-values (which run too low for mixed spline +
    linear models). Resamples whole body-template groups, so near-copies
    stay together. Reuses the full-data fit's smoothing (lam) instead of
    re-running gridsearch each time. Some resamples fail to converge (sparse
    cues like brand_outside_domain can be perfectly separated in a resample);
    those are skipped and counted."""
    rng = np.random.default_rng(1)
    unique_groups = np.unique(groups)
    rows_by_group = pd.Series(np.arange(len(groups))).groupby(groups).apply(np.array).to_dict()
    linear_idx = range(len(SMOOTH_FEATURES), len(feature_names))

    coefs, failures = [], 0
    for _ in range(n_boot):
        picked = rng.choice(unique_groups, size=len(unique_groups), replace=True)
        rows = np.concatenate([rows_by_group[g] for g in picked])
        model = copy.deepcopy(gam)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                model.fit(X[rows], y[rows])
        except OptimizationError:
            failures += 1
            continue
        coefs.append([float(model.coef_[model.terms.get_coef_indices(i)][0]) for i in linear_idx])
    coefs = np.array(coefs)

    lines = [
        f"Bootstrap 95% intervals for the linear cue coefficients ({n_boot} resamples "
        f"by body template, {failures} failed to converge and were skipped)",
        "=" * 40,
        "",
    ]
    for j, i in enumerate(linear_idx):
        est = float(gam.coef_[gam.terms.get_coef_indices(i)][0])
        lo, hi = np.percentile(coefs[:, j], [2.5, 97.5])
        verdict = "includes 0" if lo <= 0 <= hi else "excludes 0"
        lines.append(f"{feature_names[i]:32s} {est:+.2f}  [{lo:+.2f}, {hi:+.2f}]  {verdict}")
    lines.append("")
    lines.append(
        "brand_outside_domain has 0 legit hits (quasi-separation), so its "
        "interval mostly reflects the smoothing penalty, not the data."
    )
    text = "\n".join(lines)
    print(text)
    with open(out_path, "w") as f:
        f.write(text)


def fit_gam(X, y, feature_names):
    terms = s(0, n_splines=10) + s(1, n_splines=5)
    for i in range(len(SMOOTH_FEATURES), len(feature_names)):
        terms += l(i)

    gam = LogisticGAM(terms)
    # Search a wider, more smoothness-biased lam (penalty) grid than the
    # pygam default so gridsearch can choose a flatter curve when the data
    # doesn't support a wiggly one, instead of just picking whatever the
    # narrow default range offers.
    with contextlib.redirect_stdout(io.StringIO()):
        gam.gridsearch(X, y, lam=LAM_GRID, progress=False)
    return gam


def cv_groupings(n_rows):
    """Group ids for grouped cross-validation, two ways. The corpus has big
    templated spam campaigns (e.g. the ~986-copy "lawsuit" CNN-style spam),
    and a plain random split would put near-copies of the same email in both
    train and test, flattering the test score. No two bodies are byte-for-byte
    identical (templates vary in links/numbers), so:
      - "body template": letters only, first 300 chars -- catches templates
        that differ only in links, numbers or punctuation.
      - "subject": a stricter check -- whole campaigns (e.g. the 2,930
        "Daily Top 10 from CNN.com" spam) and reply threads share one fold.
    Rows in results.csv line up 1:1 with the concatenated raw data
    (find_email_cues.py uses ignore_index), so the raw data is re-read here
    just to group them."""
    csv.field_size_limit(sys.maxsize)
    raw = pd.concat([pd.read_csv(p) for p in RAW_DATA_PATHS], ignore_index=True)
    assert len(raw) == n_rows, "raw data and results.csv are out of sync -- rerun find_email_cues.py"
    template = (
        raw["body"].fillna("").str.lower()
        .str.replace(r"[^a-z]+", " ", regex=True).str.strip().str[:300]
    )
    subject = raw["subject"].fillna("").str.lower().str.strip()
    return {
        "body template": pd.factorize(template)[0],
        "subject": pd.factorize(subject)[0],
    }


def auc(y_true, scores):
    # Mann-Whitney form of ROC AUC: probability a random phishing email
    # scores higher than a random legit one (ties count half).
    ranks = rankdata(scores)
    n_pos = int(y_true.sum())
    n_neg = len(y_true) - n_pos
    return (ranks[y_true == 1].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)


def cross_validate(X, y, feature_names, grouping_name, groups):
    """Grouped k-fold: every row in a group lands in the same fold.
    Reports train vs test AUC/accuracy per fold, so overfitting of the GAM
    itself shows up as a train/test gap. Returns the report text."""
    rng = np.random.default_rng(0)
    unique_groups = np.unique(groups)
    fold_of_group = rng.integers(0, N_FOLDS, size=len(unique_groups))
    fold = fold_of_group[groups]

    rows = []
    for k in range(N_FOLDS):
        train, test = fold != k, fold == k
        gam = fit_gam(X[train], y[train], feature_names)
        p_train = gam.predict_proba(X[train])
        p_test = gam.predict_proba(X[test])
        rows.append({
            "fold": k + 1,
            "n_test": int(test.sum()),
            "train_auc": auc(y[train], p_train),
            "test_auc": auc(y[test], p_test),
            "train_acc": float(((p_train >= 0.5) == y[train]).mean()),
            "test_acc": float(((p_test >= 0.5) == y[test]).mean()),
        })
    results = pd.DataFrame(rows)

    base_rate = max(y.mean(), 1 - y.mean())
    lines = [
        f"GAM {N_FOLDS}-fold cross-validation, grouped by {grouping_name}",
        "=" * 40,
        "",
        f"{len(unique_groups)} groups across {len(y)} rows; every row in a "
        "group sits in the same fold, so near-copies can't appear in both "
        "train and test.",
        f"Majority-class baseline accuracy: {base_rate:.3f}",
        "",
        results.to_string(index=False, float_format=lambda v: f"{v:.3f}"),
        "",
        f"Mean test AUC:      {results.test_auc.mean():.3f} (sd {results.test_auc.std():.3f})",
        f"Mean test accuracy: {results.test_acc.mean():.3f} (sd {results.test_acc.std():.3f})",
        f"Mean train-test AUC gap: {(results.train_auc - results.test_auc).mean():+.3f}",
    ]
    text = "\n".join(lines)
    print(text)
    return text


def write_takeaways(gam, feature_names, out_path):
    """Plain-language readout of the linear (yes/no cue) terms, since the
    raw summary() table is just a stats table -- p-values, coefficient signs,
    nothing that says what it means. gam.statistics_['p_values'] lines up
    1:1 with gam.terms (same order the model was built with), so no need to
    re-parse the printed summary text."""
    p_values = gam.statistics_["p_values"]

    rows = []
    for i, name in enumerate(feature_names):
        if name in ("log_url_count", "subdomain_depth"):
            continue  # smooth terms, covered by the partial-dependence plots
        idxs = gam.terms.get_coef_indices(i)
        coef = float(gam.coef_[idxs][0])
        p = float(p_values[i])
        rows.append((name, coef, p))

    strong = [r for r in rows if r[2] < 0.05 and r[1] > 0]
    weak = [r for r in rows if r[2] >= 0.05]
    backwards = [r for r in rows if r[2] < 0.05 and r[1] < 0]

    lines = []
    lines.append("GAM takeaways -- plain-language summary")
    lines.append("=" * 40)
    lines.append("")
    lines.append(
        "This model combines the two bendy-curve features (url_count, "
        "subdomain_depth -- see gam_url_count.png / gam_subdomain_depth.png) "
        "with every yes/no cue, all fitted together. That lets us see each "
        "cue's contribution *after* accounting for all the others, instead "
        "of looking at each cue in isolation like analyse.py does."
    )
    lines.append("")
    lines.append(
        "CAVEAT (important): pygam has a known, documented bug where these "
        "p-values run lower than they should -- see the warning printed "
        "when the model fits. Treat 'significant' below as a rough ranking "
        "of which cues are pulling real weight in the combined model, not "
        "as proof."
    )
    lines.append("")

    lines.append(f"Cues that look like they're pulling real, positive weight ({len(strong)}):")
    for name, coef, p in sorted(strong, key=lambda r: -r[1]):
        lines.append(f"  - {name}: coefficient {coef:+.2f}, p={p:.2e}")
    lines.append("")

    lines.append(
        f"Cues that look weak/redundant once everything else is in the model ({len(weak)}):"
    )
    for name, coef, p in weak:
        lines.append(f"  - {name}: coefficient {coef:+.2f}, p={p:.2e}")
    lines.append(
        "    (not statistically distinguishable from having no effect here "
        "-- doesn't mean the cue is useless, just that it's not adding much "
        "on top of what the other cues already cover)"
    )
    lines.append("")

    if backwards:
        lines.append(
            f"Cues pointing the 'wrong' way once combined with everything else ({len(backwards)}):"
        )
        for name, coef, p in backwards:
            lines.append(f"  - {name}: coefficient {coef:+.2f}, p={p:.2e}")
        lines.append(
            "    (negative coefficient = associated with LOWER phishing "
            "odds in the joint model. For uses_url_shortener this isn't a "
            "flip caused by the other features -- it already skews legit on "
            "its own (66 legit / 7 phishing hits): in the 2008 CEAS mail "
            "tinyurl links come mostly from a Channel 4 news newsletter and "
            "mailing lists, while the phishing hits are bit.ly links in the "
            "2015-2022 Nazario data. An era/corpus effect, not evidence that "
            "shorteners signal legit mail in general)"
        )
        lines.append("")

    with open(out_path, "w") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    main()
