import math

from synth_release import make_records, write_release

from steerprint.analysis.load import EPISODE_COLUMNS, frames, read_release


def test_round_trip_and_types(tmp_path):
    records = make_records(n_repos_per_class=3, eps_per_agent=4)
    write_release(records, tmp_path / "release")
    back = read_release(tmp_path / "release")
    assert len(back["episodes"]) == len(records["episodes"]) == 3 * 3 * 4 + 3
    assert back["census"][0]["n_workflows"] == 9 and back["census"][0]["share_has_cron"] == 0.4
    assert back["exclusions"] == [{"exclusion_reason": "bot_trigger", "n_episodes": 3, "n_repos": 2}]
    fr = frames(back)
    assert list(fr.episodes.columns[: len(EPISODE_COLUMNS)]) == EPISODE_COLUMNS
    assert fr.episodes["in_headline"].dtype == bool and fr.episodes["contributor"].sum() == 3
    assert fr.episodes["t_first"].dtype == float and not fr.episodes["t_first"].isna().any()
    assert fr.venue["t_thread"].isna().sum() == (fr.venue["kind"] == "commit").sum()
    assert len(fr.actions) == len(records["actions"]) and fr.actions["t"].notna().all()


def test_empty_records_still_have_columns():
    fr = frames({})
    assert len(fr.episodes) == 0 and "t_first" in fr.episodes.columns and "in_headline" in fr.episodes.columns
    assert "t" in fr.venue.columns and fr.exclusions == [] and fr.census == []


def test_synthetic_classes_and_missing_times():
    records = make_records(n_repos_per_class=2, eps_per_agent=3)
    records["episodes"][0]["first_output_at"] = None
    fr = frames(records)
    assert sorted(fr.episodes["steering_mode"].unique()) == ["operator", "third_party", "unattended"]
    assert math.isnan(fr.episodes["t_first"].iloc[0])
