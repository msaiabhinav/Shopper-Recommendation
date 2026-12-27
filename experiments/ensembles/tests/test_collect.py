"""Saving the printed tables of a round. Every number here is made up."""

from __future__ import annotations

from test_tables import a_round, changed, the_log_of

from experiments.ensembles import collect, tables
from experiments.ensembles.tables import RUN, WEEKS


def test_the_tables_of_a_round_are_saved_in_the_folder_of_the_round(tmp_path):
    log = the_log_of(a_round())
    folder = collect.collect(log, "1234", "5678", tmp_path)
    assert folder == tmp_path / "round_1_selection"
    back, source = tables.saved(folder)
    assert source == {
        "what": "Round 1 of the ensemble experiment: selection weeks.",
        "round": 1,
        "github_run": "1234",
        "github_job": "5678",
        "tables": source["tables"],
    }
    assert [tuple(row.values()) for row in back[WEEKS]] == tables.check_all(a_round())[WEEKS]

    # The log of another round goes into the folder of that round.
    third = changed(a_round(), RUN, 0, "round_number", 3)
    assert collect.collect(the_log_of(third), "1234", "5679", tmp_path).name == "round_3_live"
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "round_1_selection",
        "round_3_live",
    ]


def test_the_command_says_what_it_saved_and_stops_on_a_bad_log(tmp_path, capsys):
    file = tmp_path / "log.txt"
    file.write_text(the_log_of(a_round()), encoding="utf-8")
    results = tmp_path / "results"
    args = ["--log", str(file), "--run", "1234", "--job", "5678", "--results", str(results)]
    assert collect.main(args) == 0
    said = capsys.readouterr().out
    assert "ensemble_weekly: 1599 rows saved" in said
    assert said.strip().endswith(f"Saved in {results / 'round_1_selection'}")

    # A number of a run that is no number.
    assert collect.main([*args[:3], "../somewhere", *args[4:]]) == 1
    assert capsys.readouterr().out.startswith("Stopped: The run and the job are numbers")
    # A round that does not exist.
    file.write_text(the_log_of(changed(a_round(), RUN, 0, "round_number", 4)), encoding="utf-8")
    assert collect.main(args) == 1
    assert "there is no such round" in capsys.readouterr().out
    # A log without the tables.
    file.write_text("2026-12-27T20:00:00.1234567Z Nothing was printed.\n", encoding="utf-8")
    assert collect.main(args) == 1
    assert "all five tables" in capsys.readouterr().out
