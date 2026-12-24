"""The learned models' logistic regression in NumPy (intel/learn.py): it separates
what can be separated, follows sample and class weights, stores as JSON, and a model stored by an
older version (a scikit-learn pickle) is never unpickled: it is retrained once, then removed if
nothing replaced it."""
import pickle
from datetime import UTC, datetime

import numpy as np
from sqlalchemy import select

from mailr.db import sessionmaker
from mailr.intel import learn
from mailr.models import ClassifierModel, Job


def _data(k=2, n=400, d=40, seed=1):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, d))
    W = rng.normal(size=(k, d))
    return X, np.argmax(X @ W.T, axis=1)


def test_binary_and_multiclass_fit_separable_data():
    X, y = _data(2)
    m = learn.fit(X, y)
    assert (m.predict(X) == y).mean() > 0.95
    assert m.coef_.shape == (1, X.shape[1]) and m.predict_proba(X).shape == (len(y), 2)
    X, y = _data(4)
    names = np.asarray(["primary", "promotions", "social", "updates"])[y]
    m = learn.fit(X, names, max_iter=600)
    assert (m.predict(X) == names).mean() > 0.9
    assert list(m.classes_) == ["primary", "promotions", "social", "updates"]
    assert np.allclose(m.predict_proba(X).sum(axis=1), 1.0)


def test_weights_and_balance_move_the_boundary():
    rng = np.random.default_rng(3)
    X = rng.normal(size=(300, 3))
    y = (X[:, 0] + 0.8 * rng.normal(size=300) > 1.0).astype(int)  # few positives
    p_bal = learn.fit(X, y).predict_proba(X)[:, 1].mean()
    # Class balancing raises the positives' share of the probability mass above their share of rows.
    assert p_bal > y.mean()
    w = np.where(y == 1, 0.1, 1.0)
    assert learn.fit(X, y, w).predict_proba(X)[:, 1].mean() < p_bal


def test_models_round_trip_through_json():
    X, y = _data(2)
    t = learn.train_binary(X, y.astype(int))
    assert t and t.metrics["held_out"] > 0 and 0 <= t.metrics["precision"] <= 1
    blob = learn.dumps(t.model)
    assert blob.startswith(b"{") and b"mailr-logreg-1" in blob
    back = learn.loads(blob)
    assert np.allclose(back.predict_proba(X), t.model.predict_proba(X))
    assert learn.loads(learn.dumps(None)) is None


async def test_old_pickled_models_are_never_loaded_and_are_retrained_once(user):
    from mailr.intel.tasks import intel_train_all

    old = pickle.dumps({"model": "an old scikit-learn model", "features": [], "dim": 0})
    async with sessionmaker()() as db:
        db.add(ClassifierModel(user_id=user.id, target="importance", blob=old, metrics={"n": 40},
                               auto_apply=False, trained_at=datetime.now(UTC)))
        await db.commit()
    async with sessionmaker()() as db:
        assert await learn.load(db, user.id, "importance") is None
        assert await learn.retrain_legacy(db) >= 1
        jobs = (await db.execute(select(Job).where(Job.kind == "intel.train_all", Job.user_id == user.id))).scalars().all()
        assert len(jobs) == 1
    # The user has too little mail to train: the retrain leaves no new model, and the old one goes.
    await intel_train_all({"user_id": user.id}, None)
    async with sessionmaker()() as db:
        rows = (await db.execute(select(ClassifierModel).where(ClassifierModel.user_id == user.id))).scalars().all()
        assert rows == []
        assert await learn.retrain_legacy(db) == 0 or user.id not in (await db.execute(
            select(ClassifierModel.user_id))).scalars().all()
