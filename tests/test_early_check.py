from steerprint import store
from steerprint.early_check import capped, class_counts, early_check, median_lag, summary_lines, tier_from_counts
from steerprint.episodes import Episode
from steerprint.link import Output


def ep(run_id, repo, mode, lag=None, product="claude_code", path=".github/workflows/a.yml"):
    first = None if lag is None else Output("issue_comment", str(run_id), 1, "claude[bot]", 1000.0 + lag, None, 1000.0 + lag)
    return Episode(
        run_id=run_id, repo=repo, path=path, owner_type="Organization", product=product, event="schedule",
        conclusion="success", triggering_login="m", role=None, role_basis="event", steering_mode=mode,
        contributor=False, exclusion_reason=None, steering_confidence=0.95, run_created_at=999.0,
        run_started_at=1000.0, run_updated_at=1100.0, trigger_thread=None, agent_login="claude[bot]",
        outputs=[] if first is None else [first], first_output=first, link_ambiguous=False,
        venue_truncated=False, commits_truncated=False, collected_at=2000.0, captured_live=False,
    )


def test_capped_keeps_smallest_ids_per_agent_class():
    eps = [ep(i, "o/r", "unattended", lag=60) for i in range(60)]
    kept = capped(eps, 50)
    assert len(kept) == 50
    assert sorted(str(e.run_id) for e in kept) == sorted(str(i) for i in range(60))[:50]


def test_class_counts_both_bases():
    eps = [ep(1, "o/a", "unattended", lag=60), ep(2, "o/b", "operator", lag=None), ep(3, "o/c", "third_party", lag=90)]
    fo = class_counts(eps, "first_output")
    rs = class_counts(eps, "run_start")
    assert fo["operator"] == {"episodes": 0, "repos": 0}
    assert rs["operator"] == {"episodes": 1, "repos": 1}
    assert fo["human"] == {"episodes": 1, "repos": 1}
    assert rs["human"] == {"episodes": 2, "repos": 2}


def test_tier_from_counts():
    full = {c: {"episodes": 40, "repos": 8} for c in ("unattended", "operator", "third_party", "human")}
    assert tier_from_counts(full, 8, 40) == "AB"
    thin = dict(full, third_party={"episodes": 5, "repos": 2})
    assert tier_from_counts(thin, 8, 40) == "C"
    none = dict(full, unattended={"episodes": 1, "repos": 1})
    assert tier_from_counts(none, 8, 40) == "D"


def test_median_lag_and_attention_lines():
    eps = [ep(1, "o/a", "operator", lag=10), ep(2, "o/a", "operator", lag=20), ep(3, "o/b", "unattended", lag=300)]
    lag = median_lag(eps)
    assert lag == {"claude_code": {"operator": 15.0, "unattended": 300.0}}
    report = {
        "generated_at": "2026-12-13T21:45:00Z",
        "headline_time_basis": "first_output",
        "counts": {b: {"unattended": {"episodes": 1, "repos": 1}} for b in ("first_output", "run_start")},
        "provisional_tier": {"first_output": "D", "run_start": "C"},
        "projection_factor": 2.0,
        "median_lag_s": lag,
        "lag_under_30s": ["claude_code/operator"],
        "needs_user_decision": True,
    }
    text = "\n".join(summary_lines(report))
    assert "ATTENTION: median lag under 30 s for claude_code/operator" in text
    assert "ask the user before changing the headline basis" in text


def test_early_check_on_empty_store(tmp_path):
    report = early_check(store.connect(tmp_path / "s.sqlite"), "2026-12-13T21:45:00Z")
    assert report["provisional_tier"] == {"first_output": "D", "run_start": "D"}
    assert report["needs_user_decision"] is False
    assert report["minimums"] == {"repos": 8, "episodes": 40}
    assert report["lag_under_30s"] == []
