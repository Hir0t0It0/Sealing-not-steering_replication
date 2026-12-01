"""Estimators used by code/replicate_from_csv.py (Sections 3.1 and 4.1-4.3, Appendices C-E).

The numerical routines are those of the original analysis modules; only the routines for the reported analyses
are kept, and all labels are in English.
  absorb, fit, estimate     least squares with absorbed fixed effects and cluster-robust contrasts (Section 4.1)
  formal                    quarterly related-discussion contrasts behind Fig. 1 and Section 4.1
  entropy, holdout          entropy balancing with the last two premeeting quarters held out (Appendix D.2)
  compare                   multi-outcome comparisons with chair-country clustering (Fig. 2, Appendix D)
  timing_contrasts, timing_series   adoption at the meeting and on surrounding dates (Appendix E.1)
  linear, adoption_models   adoption models with two-way clustering (Figs. 3-4, Table S8)
  authorship_summaries      submission and negotiating-lead descriptives (Appendix E.2)
"""
import numpy as np
import pandas as pd
from scipy import stats
from scipy.linalg import qr
from scipy.optimize import root

Q = list(range(-8, 0)) + list(range(1, 9))
RESULTS, CURVES = [], []
CONTROLS = ["fmt_debate", "fmt_open_debate", "fmt_party_debate", "thematic", "cat_africa", "cat_mideast",
            "cat_europe", "cat_asia", "cat_americas", "first_on_topic", "urgency_cue", "weekend"]


# ------------------------------------------------------------------ fixed-effects least squares
def absorb(matrix, effects, weights):
    z = np.asarray(matrix, dtype=float).copy()
    for _ in range(1000):
        biggest = 0.
        for ids in effects:
            sums = np.bincount(ids, weights)
            for j in range(z.shape[1]):
                means = np.bincount(ids, weights * z[:, j], minlength=len(sums)) / np.maximum(sums, 1e-15)
                removed = means[ids]
                biggest = max(biggest, np.abs(removed[weights > 0]).max())
                z[:, j] -= removed
        if biggest < 2e-9:
            return z
    raise ValueError("FE convergence")


def fit(d, x, y, fe, cluster="pc", weights=None):
    x = np.asarray(x, dtype=float).reshape(len(d), -1)
    y = np.asarray(y, dtype=float).reshape(len(d), -1)
    w = np.ones(len(d)) if weights is None else weights
    z = absorb(np.column_stack((x, y)), [pd.factorize(d[k])[0] for k in fe], w)
    xr, yr = z[:, :x.shape[1]], z[:, x.shape[1]:]
    bread = np.linalg.inv(xr.T @ (xr * w[:, None]))
    coef = bread @ xr.T @ (yr * w[:, None])
    error = yr - xr @ coef
    group, ids = pd.factorize(d[cluster])
    influence = np.zeros((len(ids), *coef.shape))
    np.add.at(influence, group, (xr @ bread * w[:, None])[:, :, None] * error[:, None, :])
    influence *= np.sqrt(len(ids) / (len(ids) - 1))
    return coef, influence


def estimate(label, d, model, L, contrast, cluster="pc", curve=False):
    b, S = model
    v = float(L @ b @ contrast)
    scores = np.einsum("a,gab,b->g", L, S, contrast)
    se = np.linalg.norm(scores)
    G = d[cluster].nunique()
    crit = stats.t.ppf(.975, G - 1)
    record = dict(label=label, estimate=v, se=se, low=v - crit * se, high=v + crit * se,
                  p=2 * stats.t.sf(abs(v / se), G - 1), n=len(d), senior=int(d.gov_presided.sum()), clusters=G,
                  cluster=cluster)
    (CURVES if curve else RESULTS).append(record)
    return record


def qcontrast(pos, neg):
    c = np.zeros(16)
    for subset, sign in [(pos, 1), (neg, -1)]:
        for quarter in subset:
            c[Q.index(quarter)] += sign / len(subset)
    return c


RISE = qcontrast([-1], range(-8, -1))
NET = qcontrast(range(1, 9), range(-8, 0))
POST_PEAK = qcontrast(range(1, 9), [-1])
PROFILE = np.stack([qcontrast([q], range(-8, -4)) for q in Q if q >= -4], axis=1)


def formal(f):
    """Fig. 1 quarter profiles and the Section 4.1 summary contrasts on the complete two-year sample."""
    d = f.loc[f.avail24.eq(1)].copy()
    Y = d[Q].to_numpy()
    g = d.gov_presided.to_numpy()
    r = d.n_res.gt(0).to_numpy().astype(float)
    both = fit(d, g, Y, ["fmt_t"])
    for label, c in [("full_rise", RISE), ("full_net", NET), ("full_post_minus_peak", POST_PEAK)]:
        estimate(label, d, both, [1], c)
    groups = fit(d, np.column_stack((g, r, g * r)), Y, ["fmt_t"])
    for label, L in [("no_res", [1, 0, 0]), ("res", [1, 0, 1]), ("res_diff", [0, 0, 1])]:
        estimate(label + "_rise", d, groups, L, RISE)
        estimate(label + "_net", d, groups, L, NET)
    for j, q in enumerate([q for q in Q if q >= -4]):
        for lab, mod, L in [("all", both, [1]), ("no_res", groups, [1, 0, 0]), ("res", groups, [1, 0, 1])]:
            estimate(f"{lab}_q{q}", d, mod, L, PROFILE[:, j], curve=True)


# ------------------------------------------------------------------ entropy balancing (Appendix D.2)
def entropy(Y, T, base):
    mask = (T == 0) & (base > 0)
    treated = (T == 1) & (base > 0)
    target = np.average(Y[treated], axis=0, weights=base[treated])
    yc = Y[mask] - target

    def moments(beta, jac=False):
        linear_ = yc @ beta
        p = base[mask] * np.exp(linear_ - linear_.max())
        p /= p.sum()
        m = p @ yc
        if jac:
            return (yc - m).T @ (p[:, None] * (yc - m))
        return m
    opt = root(moments, np.zeros(Y.shape[1]), jac=lambda b: moments(b, True), tol=2e-9)
    if np.max(np.abs(moments(opt.x))) > 1e-6:
        raise ValueError("Balance failed")
    w = base.copy()
    eta = yc @ opt.x
    w[mask] = base[mask] * np.exp(eta - eta.max())
    w[mask] *= base[treated].sum() / w[mask].sum()
    return w


def holdout(d, label, draws=499):
    """Balance quarters -8 to -3 only; compare the held-out quarters -2 and -1 and the postmeeting quarters."""
    early = d[list(range(-8, -2))].to_numpy()
    moments = np.column_stack((early, np.expm1(early)))
    moments = (moments - moments.mean(axis=0)) / moments.std(axis=0)
    late = d[[-2, -1]].mean(axis=1).to_numpy()
    after = d[list(range(1, 9))].mean(axis=1).to_numpy()
    y = np.column_stack([late - early.mean(axis=1), after - early.mean(axis=1), after - late])
    treat = d.gov_presided.to_numpy()
    fmt = pd.factorize(d.format_theme)[0]
    pc = pd.factorize(d.pc)[0]
    clusters = pc.max() + 1

    def once(base):
        active = base > 0
        X, t_, c, Y = moments[active], treat[active], fmt[active], y[active]
        w = entropy(X, t_, base[active])
        sw = np.bincount(c, weights=w)
        residual = t_ - (np.bincount(c, weights=w * t_) / np.maximum(sw, 1e-18))[c]
        effect = (w * residual) @ Y / ((w * residual) @ t_)
        balance = np.max(abs(np.average(X[t_ == 0], weights=w[t_ == 0], axis=0)
                             - np.average(X[t_ == 1], weights=w[t_ == 1], axis=0)))
        return effect, w[t_ == 0].sum() ** 2 / (w[t_ == 0] @ w[t_ == 0]), balance
    point, ess, balance = once(np.ones(len(d)))
    rng = np.random.default_rng(21112026)
    bootstrap = []
    for _ in range(draws):
        base = np.bincount(rng.integers(0, clusters, clusters), minlength=clusters)[pc].astype(float)
        try:
            b, _, _ = once(base)
        except (ValueError, FloatingPointError):
            continue
        if np.isfinite(b).all():
            bootstrap.append(b)
    assert len(bootstrap) >= draws * .9 and balance < 1e-6
    lo, hi = np.quantile(bootstrap, [.025, .975], axis=0)
    return pd.DataFrame(dict(sample=label, contrast=["pre2_minus_early6", "post8_minus_early6", "post8_minus_pre2"],
                             n=len(d), senior=int(treat.sum()), clusters=clusters, estimate=point, low=lo, high=hi,
                             control_ess=ess, balance_error=balance, draws=draws, successful=len(bootstrap)))


# ------------------------------------------------------------------ comparisons by role (Fig. 2, Appendix D)
def compare(data, predictors, outcomes, contrasts, fe, cluster="pc"):
    assert data[fe + predictors + outcomes + [cluster]].notna().all().all()
    design = np.column_stack([pd.get_dummies(data[c], dtype=float).to_numpy() for c in fe])
    basis, upper, _ = qr(design, mode="economic", pivoting=True)
    diagonal = np.abs(upper.diagonal())
    rank = np.count_nonzero(diagonal > diagonal.max() * max(design.shape) * np.finfo(float).eps)
    basis = basis[:, :rank]
    xy = data[predictors + outcomes].to_numpy(dtype=float)
    residual = xy - basis @ (basis.T @ xy)
    x, y = np.split(residual, [len(predictors)], axis=1)
    bread = np.linalg.inv(x.T @ x)
    beta = bread @ x.T @ y
    group, names = pd.factorize(data[cluster])
    groups = len(names)
    scores = np.zeros((groups, *beta.shape))
    np.add.at(scores, group, (x @ bread)[:, :, None] * (y - x @ beta)[:, None, :])
    scores *= np.sqrt(groups / (groups - 1))
    crit = stats.t.ppf(.975, groups - 1)
    records = []
    for label, weights in contrasts.items():
        effect = weights @ beta
        se = np.linalg.norm(np.einsum("i,gij->gj", weights, scores), axis=0)
        for measure, est, lo, hi in zip(outcomes, effect, effect - crit * se, effect + crit * se):
            print(f"{label:20} {measure:22} {est:+.4f} [{lo:+.4f}, {hi:+.4f}]")
            records.append(dict(comparison=label, outcome=measure, n=len(data), senior=int(data.gov_presided.sum()),
                                cluster=cluster, groups=groups, estimate=est, low=lo, high=hi))
    return pd.DataFrame(records)


# ------------------------------------------------------------------ adoption calendar (Appendix E.1)
def timing_contrasts(d, outcomes, kind, specification):
    columns = ["topic", "pc", "format_theme", "year", "month"]
    fe = np.column_stack([pd.get_dummies(d[c], dtype=float) for c in columns])
    basis, upper, _ = qr(fe, mode="economic", pivoting=True)
    diag = np.abs(upper.diagonal())
    basis = basis[:, :sum(diag > diag.max() * max(fe.shape) * np.finfo(float).eps)]
    y = outcomes.to_numpy(dtype=float) * 100
    xy = np.column_stack([d.gov_presided, y])
    xy -= basis @ (basis.T @ xy)
    x, residualized = xy[:, 0], xy[:, 1:]
    beta = x @ residualized / (x @ x)
    influence = (x / (x @ x))[:, None] * (residualized - x[:, None] * beta)
    rows = []
    for cluster in ["topic", "pc"]:
        idx, groups = pd.factorize(d[cluster])
        scores = np.zeros((len(groups), len(beta)))
        np.add.at(scores, idx, influence)
        se = np.linalg.norm(scores, axis=0) * np.sqrt(len(groups) / (len(groups) - 1))
        threshold = stats.t.ppf(.975, len(groups) - 1)
        for j, measure in enumerate(outcomes):
            rows.append(dict(kind=kind, specification=specification, cluster=cluster, measure=measure,
                             n=len(d), senior=d.gov_presided.sum(), estimate_pp=beta[j],
                             low=beta[j] - threshold * se[j], high=beta[j] + threshold * se[j]))
    return rows


def day_index(dates):
    return dates.to_numpy(dtype="datetime64[D]").astype(int)


def timing_series(d, docs, date_column, focal_flag):
    result = pd.DataFrame(index=d.index)
    dates = {key: np.unique(day_index(g[date_column])) for key, g in docs.groupby("topic")}
    anchors = day_index(d.date)

    def within(lo, hi):
        a = np.zeros(len(d), bool)
        for key, ix in d.groupby("topic").indices.items():
            days = dates.get(key, np.empty(0, int))
            a[ix] = (np.searchsorted(days, anchors[ix] + hi, side="right")
                     > np.searchsorted(days, anchors[ix] + lo, side="left"))
        return a
    result["focal_meeting"] = focal_flag.to_numpy()
    result["calendar_day"] = within(0, 0)
    result["other_days_3"] = within(-3, -1) | within(1, 3)
    result["prior_7_days"] = within(-7, -1)
    result["next_7_days"] = within(1, 7)
    for w in range(-4, 5):
        result[f"week_{w}"] = within(7 * w - 3, 7 * w + 3)
    result = result.astype(int)
    result["week_0_minus_prior_week"] = result.week_0 - result["week_-1"]
    result["focal_minus_other_days_3"] = result.focal_meeting - result.other_days_3
    return result


# ------------------------------------------------------------------ adoption models (Figs. 3-4, Table S8)
def linear(d, outcomes, sample, controls=CONTROLS, fe=("pc", "year"), cl=("pc", "ym")):
    """Senior-chair coefficient by the Frisch-Waugh-Lovell theorem; two-way cluster-robust (CR0) variance."""
    x = d[["gov_presided", *controls]].to_numpy(float)
    y = np.column_stack(list(outcomes.values()))
    assert np.isfinite(x).all() and np.isfinite(y).all()
    z = absorb(np.column_stack((x, y)), [pd.factorize(d[v])[0] for v in fe], np.ones(len(d)))
    x, y = z[:, :x.shape[1]], z[:, x.shape[1]:]
    beta = np.linalg.lstsq(x, y, rcond=1e-12)[0]
    t_ = x[:, 0] - x[:, 1:] @ np.linalg.lstsq(x[:, 1:], x[:, 0], rcond=1e-12)[0]
    score = (t_ / (t_ @ t_))[:, None] * (y - x @ beta)

    def meat(labels):
        ix, groups = pd.factorize(labels)
        scores = np.zeros((len(groups), y.shape[1]))
        np.add.at(scores, ix, score)
        return (scores ** 2).sum(axis=0)
    variance = meat(d[cl[0]]) + meat(d[cl[1]]) - meat(pd.MultiIndex.from_frame(d[list(cl)]))
    assert (variance >= 0).all()
    se = np.sqrt(variance)
    rows = []
    for j, (name, raw) in enumerate(outcomes.items()):
        b = beta[0, j]
        rows.append(dict(sample=sample, outcome=name, n=len(d), senior=int(d.gov_presided.sum()),
                         other_mean=np.mean(raw[d.gov_presided.eq(0)]), senior_mean=np.mean(raw[d.gov_presided.eq(1)]),
                         estimate=b, se=se[j], low=b - 1.96 * se[j], high=b + 1.96 * se[j],
                         p=2 * stats.norm.sf(abs(b / se[j])), countries=d.pc.nunique(), months=d.ym.nunique()))
    return rows


def adoption_models(f):
    """Figs. 3-4 (adoption at the focal meeting by submitter and lead) and Table S8 (change in related meetings)."""
    rows = []

    def by_source(d, sample, field, official=False):
        own, other, unk = [d[field + s] for s in ("_yes", "_other", "_unk")]
        assert (own + other + unk).eq(d.resolution).all()
        items = {"presiding state": own, "other only": other, "unknown": unk,
                 "presiding state minus other only": own - other, "any resolution": d.resolution}
        if official:
            items.update({"presidential statement only": d.statement, "resolution or presidential statement": d["product"]})
        results = linear(d, {k: 100 * v for k, v in items.items()}, sample)
        assert np.isclose(sum(v["estimate"] for v in results[:3]), results[4]["estimate"])
        rows.extend(results)
    by_source(f, "submitters, 1990-2026", "sponsor_own", True)
    by_source(f[f.year.between(2008, 2023)], "UNSCRA leads, 2008-2023", "lead_own")
    d = f[f.avail24.eq(1)]
    for label, sub in [("complete 24-month window", d), ("no resolution adopted", d[d.resolution.eq(0)]),
                       ("resolution adopted", d[d.resolution.eq(1)])]:
        delta = np.log1p(sub.n_post24) - np.log1p(sub.n_pre24)
        rows.extend(linear(sub, {"related meetings, 24 months": delta}, label))
    for label, flag, outcome in [("complete 12-month window", "avail12", "theme12"),
                                 ("complete 24-month window", "avail24", "theme24_strict"),
                                 ("complete 24-month window, identical agenda label", "avail24", "theme24_topic")]:
        sub = f[f[flag].eq(1) & f[outcome].notna()]
        name = {"theme12": "related meetings, 12 months", "theme24_strict": "related meetings at similarity .20, 24 months",
                "theme24_topic": "meetings under the identical agenda label, 24 months"}[outcome]
        rows.extend(linear(sub, {name: sub[outcome]}, label))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ submission and leads (Appendix E.2)
def authorship_summaries(r, fr, seats):
    """Table S16 and the E.2 benchmarks. `seats` is the council-term calendar (data/appendix/council_terms.csv)."""
    rows, aligned, terms = [], [], []
    for label, q in [("all adopted resolutions", r[r.g.notna() & r.pres_cow.ne("")]),
                     ("focal meetings", fr.assign(g=fr.gov_presided))]:
        for gv, z in q.groupby("g"):
            chair = "senior" if gv else "other"
            u = z[z.doc_focus.notna()]
            known = u[u.lead_own.notna()]

            def row(metric, num, den, val=None):
                rows.append(dict(sample=label, chair=chair, metric=metric, numerator=num, n=den,
                                 value=val if val is not None else num / den))
            row("presiding state identified as lead / all resolutions, 2008-2023", u.lead_own.eq(1).sum(), len(u))
            row("presiding state lead / resolutions with an identified lead, 2008-2023", known.lead_own.sum(), len(known))
            row("thematic resolutions, 2008-2023", u.doc_focus.eq("Thematic").sum(), len(u))
            named = u[u.n_sponsors.gt(0)]
            row("median number of listed submitters, 2008-2023", None, len(named), named.n_sponsors.median())
            records = []
            for a in z[z.sponsor_own.notna()].itertuples():
                active = seats[seats.year.eq(a.year) & seats.start.le(a.adopt_date) & seats.end.ge(a.adopt_date)]
                if active.country.nunique() != 15 or a.pres_cow not in set(active.country):
                    continue
                m = len(set(active.country) & a.sponsor_codes)
                if 0 < m < 15:
                    records.append((a.pres_cow, a.sponsor_own, m / 15))
            v = pd.DataFrame(records, columns=["pc", "observed", "expected"])
            diff = v.observed - v.expected
            scores = (diff - diff.mean()).groupby(v.pc).sum() / len(v)
            se = np.sqrt(sum(scores ** 2) * len(scores) / (len(scores) - 1))
            aligned.append(dict(sample=label, chair=chair, n=len(v), observed_n=v.observed.sum(),
                                observed=v.observed.mean(), expected=v.expected.mean(), gap=diff.mean(),
                                low=diff.mean() - 1.96 * se, high=diff.mean() + 1.96 * se, countries=v.pc.nunique()))
        u = q[q.lead_own.notna()].copy()
        pairs = u[["res_no", "year", "adopt_date", "leads", "pres_cow", "doc_focus"]].explode("leads").rename(
            columns={"leads": "country"})
        pairs["own"] = pairs.country.eq(pairs.pres_cow)
        join = pairs.merge(seats[["country", "year", "permanent", "start", "end"]], on=["country", "year"], how="inner")
        elected = join[join.permanent.eq(0) & join.adopt_date.between(join.start, join.end)]
        assert not elected.duplicated(["res_no", "country"]).any()
        for focus, a in elected.groupby("doc_focus"):
            terms.append(dict(sample=label, leads="elected members serving on the adoption date", focus=focus,
                              own=a.own.sum(), pairs=len(a), rate=a.own.mean(), resolutions=a.res_no.nunique()))
    return pd.DataFrame(rows), pd.DataFrame(aligned), pd.DataFrame(terms)
