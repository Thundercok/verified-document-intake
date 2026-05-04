"""Learned acceptor with a calibrated 1% risk threshold (design: ACCEPTOR.md). In-sample work only.

Instead of a v14 rule, one score per document decides: a small L2 logistic model over binary
signals the rules already compute (which readers agree, where the read came from, which veto would
fire), and one threshold picked by Learn-then-Test on held-out batches so that, with probability
>= 1 - DELTA, the error rate among accepts is <= ALPHA.

Inputs: `scan_rows.json` written by v13's code (rows carry every earlier version's read), plus the
batch's `docs.json` and `adjudication.json` for the label. No feature reads the PDF file name or
the listing (the file name nearly copies the answer key; README section 0).

Usage (repo root):
    .venv/bin/python audits/real_scans/acceptor.py features 3 4 ... 14   # -> work/acceptor/features.jsonl
    .venv/bin/python audits/real_scans/acceptor.py lobo                  # leave-one-batch-out report
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from rescore import ALPHA, DELTA, MIN_CERT, binom_cdf, cp_upper  # noqa: E402

# v13's frozen code (third_reader, run_scans) lives in the rescore sandboxes, not in the tree.
_box = next(iter(sorted((HERE / "work" / "rescore").glob("b*_v13"))), None)
if _box:
    sys.path[:0] = [str(_box / "src"), str(_box / "audits" / "real_scans")]

OUT = HERE / "work" / "acceptor"
KINDS = ("QĐ", "NĐ", "TT", "NQ", "VBHN", "TTg", "CT")
WHERE = ("page1", "auth", "passed", "fuzzy")


# ---------- candidate and features ----------


def candidate(x: dict) -> tuple[str, str | None, list | None, str | None]:
    """(source, number, date, where) of the read this document would be accepted on, before any veto."""
    v = x["v13"]
    num = v["num"] or v.get("rveto_num") or v.get("dveto_num") or v.get("veto_num") or v.get("register_num")
    if num:
        return "v11", num, v["date"], v["where"]
    r = x["V_raw2"]
    if r["pass"]:
        return "vision", r["num"], r["date"], "page1"
    return "none", None, None, None


def kind_of(num: str) -> str:
    """Document type from the candidate's own tail ("123/QĐ-BTC" -> "QĐ"), never from the listing."""
    t = num.split("/")[-1].split("-")[0].replace("Ð", "Đ")
    return t if t in KINDS else "other"


def features(x: dict) -> dict | None:
    """Binary signals for the candidate read; None when there is no candidate."""
    from third_reader import third_ok

    src, num, d, where = candidate(x)
    if num is None:
        return None
    v = x["v13"]
    same = lambda k: x[k]["num"] == num  # noqa: E731
    f = {
        "bias": 1,
        "src_vision": src == "vision",
        "scan": bool(x["scan"]),
        "multipage": (x["r"].get("pages") or 0) > 1,
        "qwen_agree_v3": bool(x["v3"]["agree"]),
        "v_drop_same": same("V_drop2"),
        "t_same": same("T_raw2") or same("T_drop2"),
        "layer_same": x["layer"]["num"] == num,
        "has_dstroke": "Đ" in num,
        "gemma_read": bool(x["v10"]["gemma_read"]),
        "gemma_agree": src == "v11" and third_ok(num, v.get("gemma")),
        "veto_register": src == "v11" and bool(v.get("register")),
        "veto_g": src == "v11" and bool(v.get("veto")),
        "veto_h": src == "v11" and bool(v.get("dveto")),
        "veto_r": src == "v11" and bool(v.get("rveto")),
        "v13_accept": bool(v["num"]),
    }
    # reader disagreement: how many readers give the same number / the same date / the same leading number
    lead = lambda n: (n or "").split("/")[0].lstrip("0")  # noqa: E731
    readers = [x[k] for k in ("V_raw2", "V_drop2", "T_raw2", "T_drop2")]
    f |= {
        "n_num_same": sum(1 for r in readers if r["num"] == num),
        "n_lead_same": sum(1 for r in readers if lead(r["num"]) == lead(num)),
        "n_lead_other": sum(1 for r in readers if r["num"] and lead(r["num"]) != lead(num)),
        "n_date_same": sum(1 for r in readers if d and r["date"] == d),
        "qwen_date_same": bool(d) and x["v3"].get("date") == d,
        "lead_len": len(lead(num)),
        "lead_ge4": len(lead(num)) >= 4,
        "year_in_num": "/20" in num,
        "pages_log": math.log1p(x["r"].get("pages") or 0),
        "head_red": float(x["r"].get("head_red") or 0) * 100,
        "gemma_lead_same": bool(x["v10"]["gemma_read"]) and lead(num) in (v.get("gemma") or ""),
    }
    f |= {f"where_{w}": where == w for w in WHERE[1:]}
    k = kind_of(num)
    f |= {f"kind_{t}": k == t for t in KINDS[1:] + ("other",)}
    return {k: (b if isinstance(b, float) else int(b)) for k, b in f.items()}


def label(x: dict, listing: list, adj: dict) -> bool:
    """True when the candidate equals the page (adjudicated where adjudicated, else the listing)."""
    from run_scans import truth4

    _, num, d, _ = candidate(x)
    t = listing[x["id"]]
    page = adj.get(str(x["id"]), {})
    pn = truth4(page.get("number", t["number"]))
    pd = tuple(int(y) for y in page.get("date", t["date"]).split("/"))
    return truth4(num) == pn and tuple(d or ()) == pd


def rows_path(batch: int) -> Path:
    """v13-code rows: the rescore sandbox (`rescore.py run N --as 13 --keep`) or the batch folder."""
    box = HERE / "work" / "rescore" / f"b{batch}_v13" / "data" / "private" / f"vbcp{batch}" / "scan_rows.json"
    return box if box.exists() else ROOT / "data" / "private" / f"vbcp{batch}" / "scan_rows.json"


def batch_range(token: str) -> list[int]:
    """`7` or an inclusive range `3..14` (the form ACCEPTOR.md uses)."""
    lo, sep, hi = token.partition("..")
    if not lo.isdigit() or (sep and not hi.isdigit()) or (sep and int(hi) < int(lo)):
        raise argparse.ArgumentTypeError(f"expected a batch number or a range like 3..14, got {token!r}")
    return list(range(int(lo), int(hi) + 1)) if sep else [int(lo)]


def missing_inputs(batches: list[int]) -> list[str]:
    missing = []
    for b in batches:
        priv = ROOT / "data" / "private" / f"vbcp{b}"
        for path in (rows_path(b), priv / "docs.json"):
            if not path.exists():
                missing.append(f"batch {b}: {path.relative_to(ROOT)} not found")
    return missing


def build(batches: list[int]) -> list[dict]:
    if missing := missing_inputs(batches):
        raise SystemExit("private batch data not found (it is not in the repository):\n" + "\n".join(missing))
    out = []
    for b in batches:
        rows = json.loads(rows_path(b).read_text(encoding="utf-8"))
        if "v13" not in rows[0]:
            raise SystemExit(f"batch {b}: {rows_path(b)} was not written by v13's code")
        priv = ROOT / "data" / "private" / f"vbcp{b}"
        listing = json.loads((priv / "docs.json").read_text(encoding="utf-8"))  # a list indexed by id
        adj = json.loads((priv / "adjudication.json").read_text(encoding="utf-8")) if (priv / "adjudication.json").exists() else {}
        for x in rows:
            f = features(x)
            out.append({"batch": b, "id": x["id"], "f": f, "ok": label(x, listing, adj) if f else None})
    return out


# ---------- model ----------


def fit(X: np.ndarray, y: np.ndarray, l2: float = 1.0) -> np.ndarray:
    """L2 logistic regression (bias column unpenalised), y = 1 for a correct read."""

    def loss(w: np.ndarray) -> tuple[float, np.ndarray]:
        z = X @ w
        p = 1 / (1 + np.exp(-z))
        nll = np.sum(np.logaddexp(0, z) - y * z)
        pen = 0.5 * l2 * np.sum(w[1:] ** 2)
        g = X.T @ (p - y) + l2 * np.r_[0, w[1:]]
        return nll + pen, g

    return minimize(loss, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B").x


def fit_gbm(X: np.ndarray, y: np.ndarray, rounds: int = 120, lr: float = 0.1, leaf_min: int = 20, l2: float = 5.0):
    """Gradient boosting, logistic loss, depth-2 trees, Newton leaves. Returns predict(X) -> logit."""
    base = math.log((y.mean() + 1e-6) / (1 - y.mean() + 1e-6))
    cand = [np.unique(np.quantile(X[:, j], [0.2, 0.4, 0.5, 0.6, 0.8, 0.99]) if len(np.unique(X[:, j])) > 2 else [0.5]) for j in range(X.shape[1])]

    def leaf(g, h, m):
        return -g[m].sum() / (h[m].sum() + l2)

    def best_split(g, h, m):
        G, H = g[m].sum(), h[m].sum()
        best = (0.0, None)
        for j in range(X.shape[1]):
            xj = X[m, j]
            for t in cand[j]:
                l = xj <= t
                nl, nr = l.sum(), (~l).sum()
                if nl < leaf_min or nr < leaf_min:
                    continue
                Gl, Hl = g[m][l].sum(), h[m][l].sum()
                gain = Gl**2 / (Hl + l2) + (G - Gl) ** 2 / (H - Hl + l2) - G**2 / (H + l2)
                if gain > best[0]:
                    best = (gain, (j, t))
        return best[1]

    F = np.full(len(y), base)
    trees = []
    for _ in range(rounds):
        p = 1 / (1 + np.exp(-F))
        g, h = p - y, np.maximum(p * (1 - p), 1e-6)
        allm = np.ones(len(y), bool)
        root = best_split(g, h, allm)
        if root is None:
            break
        j, t = root
        node = {"j": j, "t": t}
        for side, m in (("l", X[:, j] <= t), ("r", X[:, j] > t)):
            sp = best_split(g, h, m)
            if sp is None:
                node[side] = leaf(g, h, m)
            else:
                j2, t2 = sp
                a, b = m & (X[:, j2] <= t2), m & (X[:, j2] > t2)
                node[side] = {"j": j2, "t": t2, "l": leaf(g, h, a), "r": leaf(g, h, b)}
        trees.append(node)

        F += lr * _tree_eval(node, X)
    return lambda Z: base + lr * sum(_tree_eval(n, Z) for n in trees)


def _tree_eval(n: dict, X: np.ndarray) -> np.ndarray:
    def go(node, Z):
        if not isinstance(node, dict):
            return np.full(len(Z), node)
        l = Z[:, node["j"]] <= node["t"]
        out = np.empty(len(Z))
        out[l] = go(node["l"], Z[l]) if l.any() else 0
        out[~l] = go(node["r"], Z[~l]) if (~l).any() else 0
        return out

    return go(n, X)


def matrix(items: list[dict], names: list[str]) -> tuple[np.ndarray, np.ndarray]:
    X = np.array([[it["f"][n] for n in names] for it in items], dtype=float)
    y = np.array([1.0 if it["ok"] else 0.0 for it in items])
    return X, y


# ---------- Learn-then-Test threshold ----------


def ltt(scores: np.ndarray, ok: np.ndarray, alpha: float = ALPHA, delta: float = DELTA) -> float:
    """Loosest threshold whose accept set passes the binomial test, testing from strict to loose.

    Fixed-sequence testing over nested accept sets: H0(t) is "error among accepts >= alpha"; the
    p-value is P(Binomial(n_t, alpha) <= k_t). Stop at the first threshold that fails; every earlier
    one is certified jointly at level delta. Returns +inf when not even the strictest set passes."""
    order = np.argsort(-scores, kind="stable")
    s, wrong = scores[order], (~ok[order].astype(bool)).astype(int)
    best, k = math.inf, 0
    for i in range(len(s)):
        k += wrong[i]
        if i + 1 < len(s) and s[i + 1] == s[i]:
            continue  # ties enter together
        n = i + 1
        if n < MIN_CERT:
            continue  # same floor as rescore.verdicts
        if binom_cdf(k, n, alpha) > delta:
            break
        best = s[i]
    return best


def score_set(scores: np.ndarray, ok: np.ndarray, t: float, n_docs: int) -> dict:
    acc = scores >= t
    a, w = int(acc.sum()), int((acc & ~ok.astype(bool)).sum())
    p = binom_cdf(w, a, ALPHA) if a else 1.0
    return {
        "accepted": a,
        "wrong": w,
        "n": n_docs,
        "coverage": a / n_docs,
        "upper": cp_upper(w, a) if a else 1.0,
        "p": p,
        "certified": a >= MIN_CERT and p <= DELTA,
    }


def lobo(items: list[dict], l2: float = 1.0, n_cal: int = 3, model: str = "logit") -> list[dict]:
    """Leave one batch out: train on the others minus the n_cal latest, calibrate on those, test on it."""
    names = list(next(it["f"] for it in items if it["f"]))
    batches = sorted({it["batch"] for it in items})
    out = []
    for b in batches:
        rest = [x for x in batches if x != b]
        cal_b, train_b = rest[-n_cal:], rest[:-n_cal]
        pick = lambda bs: [it for it in items if it["batch"] in bs and it["f"]]  # noqa: E731
        Xr, yr = matrix(pick(train_b), names)
        if model == "gbm":
            w = np.zeros(len(names))
            score = fit_gbm(Xr, yr)
        else:
            w = fit(Xr, yr, l2=l2)
            score = lambda Z, w=w: Z @ w  # noqa: E731
        Xc, yc = matrix(pick(cal_b), names)
        t = ltt(score(Xc), yc)
        Xt, yt = matrix(pick([b]), names)
        n_docs = sum(1 for it in items if it["batch"] == b)
        v13 = Xt[:, names.index("v13_accept")] == 1
        out.append(
            {
                "batch": b,
                "train": train_b,
                "cal": cal_b,
                "threshold": t,
                "learned": score_set(score(Xt), yt, t, n_docs),
                "v13": score_set(v13.astype(float), yt, 1.0, n_docs),
                "weights": dict(zip(names, np.round(w, 2).tolist(), strict=True)),
            }
        )
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("features")
    f.add_argument("batches", nargs="+", type=batch_range, help="batch numbers or ranges, e.g. 3..14")
    lb = sub.add_parser("lobo")
    lb.add_argument("--l2", type=float, default=1.0)
    lb.add_argument("--model", choices=("logit", "gbm"), default="logit")
    lb.add_argument("--cal", type=int, default=3)
    args = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "features.jsonl"
    if args.cmd == "features":
        items = build(sorted({b for group in args.batches for b in group}))
        path.write_text("".join(json.dumps(it) + "\n" for it in items), encoding="utf-8")
        print(f"{len(items)} documents, {sum(1 for i in items if i['f'])} with a candidate -> {path}")
        return 0
    if not path.exists():
        raise SystemExit(f"{path.relative_to(ROOT)} not found: run `acceptor.py features 3..14` first")
    items = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    res = lobo(items, l2=args.l2, n_cal=args.cal, model=args.model)
    fmt = lambda s: f"{s['accepted']}/{s['n']} ({s['coverage']:.1%}), {s['wrong']} wrong, p={s['p']:.3f}{' C' if s['certified'] else ''}"  # noqa: E731
    for r in res:
        print(f"batch {r['batch']:>2}  learned {fmt(r['learned'])}  |  v13 {fmt(r['v13'])}")
    (OUT / f"lobo_{args.model}.json").write_text(json.dumps(res, indent=1, default=str) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
