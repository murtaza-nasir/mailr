"""`mailr e2e-seed --ingest EMAIL`: the CLI accepts the option the seeder handles."""

import sys

from mailr import cli


def test_e2e_seed_accepts_ingest(monkeypatch):
    seen: list[list[str]] = []
    import mailr.dev.e2e as e2e

    monkeypatch.setattr(e2e, "main", lambda: seen.append(sys.argv[1:]))
    monkeypatch.setattr(sys, "argv", ["mailr", "e2e-seed", "--ingest", "ann@example.org"])
    cli.main()
    assert seen == [["e2e-seed", "--ingest", "ann@example.org"]]
