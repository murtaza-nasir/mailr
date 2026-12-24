"""Shared training utilities for the per-user learned models (tier 2).

Inputs are the message embedding (384-d) concatenated with the cheap feature vector. Models are
logistic regressions (LogReg below: class-balanced, sample-weighted, L2, fitted with L-BFGS in
NumPy), small enough to train in seconds on CPU, stored in ClassifierModel as JSON (their
coefficients) with held-out metrics.

Models stored before 0.40.68 were scikit-learn pickles. They are not loaded (no pickle is read
from the database); the API retrains every user who has one once at startup (retrain_legacy),
and until then that model does not apply.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

import numpy as np
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from mailr.intel.features import FEATURES
from mailr.models import EMBED_DIM, ClassifierModel

log = logging.getLogger("mailr.learn")

_CACHE: dict[tuple[int, str], tuple[Any, Any]] = {}  # (user, target) -> (trained_at, model)


def row_vector(embedding, feats: list[float]) -> np.ndarray:
    emb = np.zeros(EMBED_DIM, dtype=np.float32) if embedding is None else np.asarray(embedding, dtype=np.float32)
    return np.concatenate([emb, np.asarray(feats, dtype=np.float32) * 0.5])


# L2 strength as scikit-learn's C (the models were trained with C=2.0 before 0.40.68).
C = 2.0
FORMAT = "mailr-logreg-1"


class LogReg:
    """A fitted logistic regression: `classes_`, `coef_` (one row for two classes, else one per
    class: multinomial) and `intercept_`, with predict_proba and predict as scikit-learn has them."""

    def __init__(self, classes: list[Any], coef: np.ndarray, intercept: np.ndarray):
        self.classes_ = np.asarray(classes)
        self.coef_ = np.asarray(coef, dtype=np.float64)
        self.intercept_ = np.asarray(intercept, dtype=np.float64)

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        z = np.asarray(X, dtype=np.float64) @ self.coef_.T + self.intercept_
        if len(self.classes_) == 2:
            p = 1.0 / (1.0 + np.exp(-np.clip(z[:, 0], -500, 500)))
            return np.column_stack([1.0 - p, p])
        z = z - z.max(axis=1, keepdims=True)
        e = np.exp(z)
        return e / e.sum(axis=1, keepdims=True)

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.classes_[np.argmax(self.predict_proba(X), axis=1)]

    def to_json(self) -> dict[str, Any]:
        return {"classes": self.classes_.tolist(), "coef": self.coef_.tolist(), "intercept": self.intercept_.tolist()}

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> LogReg:
        return cls(d["classes"], np.asarray(d["coef"]), np.asarray(d["intercept"]))


def _lbfgs(f, x: np.ndarray, max_iter: int, m: int = 10, gtol: float = 1e-5) -> np.ndarray:
    """Minimise the smooth convex f (returning value and gradient) from x: L-BFGS with a
    backtracking (Armijo) line search."""
    fx, g = f(x)
    S: list[np.ndarray] = []
    Y: list[np.ndarray] = []
    for _ in range(max_iter):
        if np.max(np.abs(g)) <= gtol:
            break
        q = g.copy()
        alphas = []
        for s, y in zip(reversed(S), reversed(Y), strict=True):
            rho = 1.0 / (y @ s)
            a = rho * (s @ q)
            q -= a * y
            alphas.append((rho, a, s, y))
        q *= (S[-1] @ Y[-1]) / (Y[-1] @ Y[-1]) if S else 1.0 / max(1.0, float(np.linalg.norm(g)))
        for rho, a, s, y in reversed(alphas):
            q += s * (a - rho * (y @ q))
        d = -q
        gd = g @ d
        if gd >= 0:  # not a descent direction: start again from the gradient
            S.clear()
            Y.clear()
            d, gd = -g, -(g @ g)
        t = 1.0
        while True:
            xn = x + t * d
            fn, gn = f(xn)
            if fn <= fx + 1e-4 * t * gd or t < 1e-12:
                break
            t *= 0.5
        s, y = xn - x, gn - g
        if s @ y > 1e-12:
            S.append(s)
            Y.append(y)
            if len(S) > m:
                S.pop(0)
                Y.pop(0)
        done = abs(fx - fn) <= 1e-10 * max(1.0, abs(fx))
        x, fx, g = xn, fn, gn
        if done:
            break
    return x


def fit(X: np.ndarray, y: np.ndarray, w: np.ndarray | None = None, max_iter: int = 400) -> LogReg:
    """Fit as scikit-learn's LogisticRegression(C=C, class_weight="balanced") with sample weights:
    minimise C·Σ wᵢ·loss(xᵢ, yᵢ) + ½‖W‖² (the intercept is not penalised), here divided by C·Σwᵢ."""
    X = np.asarray(X, dtype=np.float64)
    y = np.asarray(y)
    classes, yi = np.unique(y, return_inverse=True)
    n, dim = X.shape
    k = len(classes)
    counts = np.bincount(yi, minlength=k)
    sw = (np.ones(n) if w is None else np.asarray(w, dtype=np.float64)) * (n / (k * counts))[yi]
    total = float(sw.sum()) or 1.0
    reg = 1.0 / (C * total)
    rows = 1 if k == 2 else k
    onehot = np.eye(k)[yi]

    def f(theta: np.ndarray) -> tuple[float, np.ndarray]:
        W = theta[: rows * dim].reshape(rows, dim)
        b = theta[rows * dim:]
        z = X @ W.T + b
        if k == 2:
            t = (yi == 1).astype(np.float64)
            z0 = z[:, 0]
            loss = np.logaddexp(0.0, z0) - t * z0
            r = (1.0 / (1.0 + np.exp(-np.clip(z0, -500, 500))) - t)[:, None]
        else:
            zm = z.max(axis=1, keepdims=True)
            lse = zm[:, 0] + np.log(np.exp(z - zm).sum(axis=1))
            loss = lse - (z * onehot).sum(axis=1)
            r = np.exp(z - lse[:, None]) - onehot
        r = r * (sw / total)[:, None]
        val = float((sw * loss).sum() / total + 0.5 * reg * (W * W).sum())
        grad = np.concatenate([(r.T @ X + reg * W).ravel(), r.sum(axis=0)])
        return val, grad

    theta = _lbfgs(f, np.zeros(rows * dim + rows), max_iter)
    return LogReg(classes.tolist(), theta[: rows * dim].reshape(rows, dim), theta[rows * dim:])


def split(n_or_y: np.ndarray, test_size: float = 0.25, seed: int = 7) -> tuple[np.ndarray, np.ndarray]:
    """Stratified train and test indices: about `test_size` of each class held out (at least one)."""
    y = np.asarray(n_or_y)
    rng = np.random.default_rng(seed)
    test: list[int] = []
    for c in np.unique(y):
        idx = rng.permutation(np.flatnonzero(y == c))
        test += idx[: max(1, round(test_size * len(idx)))].tolist()
    mask = np.zeros(len(y), dtype=bool)
    mask[test] = True
    return np.flatnonzero(~mask), np.flatnonzero(mask)


@dataclass
class Trained:
    model: Any
    metrics: dict[str, Any]


def train_binary(X: np.ndarray, y: np.ndarray, w: np.ndarray | None = None) -> Trained | None:
    n_pos, n_neg = int(y.sum()), int(len(y) - y.sum())
    if n_pos < 5 or n_neg < 5:
        return None
    w = np.ones(len(y)) if w is None else w
    metrics: dict[str, Any] = {"n": len(y), "positives": n_pos, "negatives": n_neg}
    if n_pos >= 8 and n_neg >= 8:
        tr, te = split(y)
        m = fit(X[tr], y[tr], w[tr])
        yte = y[te]
        pred = m.predict_proba(X[te])[:, 1] >= 0.5
        tp = int(((pred == 1) & (yte == 1)).sum())
        fp = int(((pred == 1) & (yte == 0)).sum())
        fn = int(((pred == 0) & (yte == 1)).sum())
        metrics.update(precision=tp / (tp + fp) if tp + fp else 0.0, recall=tp / (tp + fn) if tp + fn else 0.0,
                       held_out=len(yte), held_out_positives=int(yte.sum()))
    else:
        metrics.update(precision=None, recall=None, held_out=0)
    return Trained(fit(X, y, w), metrics)


def train_multiclass(X: np.ndarray, y: list[str], w: np.ndarray | None = None) -> Trained | None:
    classes = sorted(set(y))
    if len(classes) < 2 or len(y) < 10:
        return None
    ya = np.asarray(y)
    w = np.ones(len(y)) if w is None else w
    metrics: dict[str, Any] = {"n": len(y), "classes": {c: int((ya == c).sum()) for c in classes}}
    counts = [int((ya == c).sum()) for c in classes]
    if min(counts) >= 3 and len(y) >= 20:
        tr, te = split(ya)
        m = fit(X[tr], ya[tr], w[tr], max_iter=600)
        metrics["accuracy"] = float((m.predict(X[te]) == ya[te]).mean())
        metrics["held_out"] = len(te)
    return Trained(fit(X, ya, w, max_iter=600), metrics)


def dumps(model: LogReg | None) -> bytes:
    return json.dumps({"format": FORMAT, "features": FEATURES, "dim": EMBED_DIM,
                       "model": None if model is None else model.to_json()}).encode()


def loads(blob: bytes, what: str = "model") -> LogReg | None:
    if not blob or not bytes(blob).startswith(b"{"):
        # A model from before 0.40.68 (a scikit-learn pickle): retrained, never unpickled.
        log.warning("%s: stored model is in the old format, not applied until retrained", what)
        return None
    try:
        d = json.loads(bytes(blob))
        if d.get("features") != FEATURES or d.get("dim") != EMBED_DIM:
            return None  # trained on an older feature layout; retrain
        return None if d.get("model") is None else LogReg.from_json(d["model"])
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        # The model stops applying until it is retrained: say which one.
        log.warning("%s: stored model does not load, not applied until retrained: %s", what, e)
        return None


def _legacy():
    """Rows whose model is not JSON (scikit-learn pickles from before 0.40.68)."""
    return func.substring(ClassifierModel.blob, 1, 1) != b"{"


async def retrain_legacy(db: AsyncSession) -> int:
    """Queue a full retrain for every user with an old-format model (API startup, once per such
    user until it is replaced). Returns the number of users queued."""
    from mailr.core.jobs import enqueue

    uids = sorted(set((await db.execute(select(ClassifierModel.user_id).where(_legacy()))).scalars()))
    for uid in uids:
        await enqueue(db, "intel.train_all", {"user_id": uid}, user_id=uid, dedupe_key=f"intel.train_all:{uid}")
    await db.commit()
    return len(uids)


async def drop_legacy(db: AsyncSession, user_id: int) -> None:
    """After a full retrain: an old-format model that was not replaced (too little data now) goes."""
    await db.execute(delete(ClassifierModel).where(ClassifierModel.user_id == user_id, _legacy()))


async def save(db: AsyncSession, user_id: int, target: str, t: Trained, auto_apply: bool = False) -> None:
    from datetime import UTC, datetime

    stmt = insert(ClassifierModel).values(user_id=user_id, target=target, blob=dumps(t.model),
                                          metrics=t.metrics, auto_apply=auto_apply, trained_at=datetime.now(UTC))
    stmt = stmt.on_conflict_do_update(index_elements=["user_id", "target"],
                                      set_={"blob": stmt.excluded.blob, "metrics": stmt.excluded.metrics,
                                            "auto_apply": stmt.excluded.auto_apply,
                                            "trained_at": stmt.excluded.trained_at})
    await db.execute(stmt)
    _CACHE.pop((user_id, target), None)


async def load(db: AsyncSession, user_id: int, target: str) -> tuple[Any, ClassifierModel] | None:
    row = (await db.execute(select(ClassifierModel).where(ClassifierModel.user_id == user_id,
                                                          ClassifierModel.target == target))).scalar_one_or_none()
    if row is None:
        return None
    cached = _CACHE.get((user_id, target))
    if cached and cached[0] == row.trained_at:
        return cached[1], row
    model = loads(row.blob, f"user {user_id}, {target}")
    if model is None:
        return None
    _CACHE[(user_id, target)] = (row.trained_at, model)
    return model, row
