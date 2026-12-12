import utils.db as db


def _setup(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATABASE_PATH", str(tmp_path / "data" / "test.db"))
    db.init_database()


def _cands(*rows):
    return [
        {"name": n, "file_name": f, "ats": a, "semantic": s, "overall": o}
        for n, f, a, s, o in rows
    ]


def test_summary_lists_top_candidate_and_count(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    db.save_screening(1, "Data Analyst", "jd", _cands(("A", "a.pdf", 70, 50, 62), ("B", "b.pdf", 90, 80, 86)))
    rows = db.get_history_summary(1)
    assert len(rows) == 1
    assert rows[0]["job_role"] == "Data Analyst"
    assert rows[0]["n_candidates"] == 2
    assert rows[0]["top_name"] == "B" and rows[0]["top_score"] == 86


def test_summary_newest_first_and_per_user(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    first = db.save_screening(1, "Old", "jd", _cands(("A", "a.pdf", 1, 1, 1)))
    second = db.save_screening(1, "New", "jd", _cands(("B", "b.pdf", 2, 2, 2)))
    db.save_screening(2, "Other user", "jd", _cands(("C", "c.pdf", 3, 3, 3)))
    ids = [r["id"] for r in db.get_history_summary(1)]
    assert ids == [second, first]
    assert [r["job_role"] for r in db.get_history_summary(2)] == ["Other user"]


def test_delete_one_screening_only_touches_owner(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    sid = db.save_screening(1, "Role", "jd", _cands(("A", "a.pdf", 1, 1, 1)))
    assert db.delete_screening(sid, 2) == 0                 # another user cannot delete it
    assert len(db.get_screening_candidates(sid, 1)) == 1
    assert db.delete_screening(sid, 1) == 1
    assert db.get_history_summary(1) == []
    assert db.get_screening_candidates(sid, 1) == []        # candidates are gone too


def test_delete_all_history_keeps_other_users(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    db.save_screening(1, "R1", "jd", _cands(("A", "a.pdf", 1, 1, 1)))
    db.save_screening(1, "R2", "jd", _cands(("B", "b.pdf", 2, 2, 2)))
    db.save_screening(2, "Keep", "jd", _cands(("C", "c.pdf", 3, 3, 3)))
    assert db.delete_screening_history(1) == 2
    assert db.get_history_summary(1) == []
    assert len(db.get_history_summary(2)) == 1


def test_empty_history_is_fine(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    assert db.get_history_summary(1) == []
    assert db.delete_screening_history(1) == 0
