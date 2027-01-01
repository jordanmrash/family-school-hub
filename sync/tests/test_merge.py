"""Invented data."""

from store import merge

BOOK = {
    "current_terms": ["Q2", "SM1"],
    "missing_count": 2,
    "courses": [
        {
            "id": "11",
            "section": "1",
            "course": "POTTERY A",
            "period": "1",
            "teacher": "JANE DOE",
            "grades": {"Q1": "B", "Q2": "C+"},
        }
    ],
    "missing": [
        {
            "id": "2",
            "due": "2026-12-08",
            "term": "Q2",
            "title": "Mug",
            "course": "POTTERY A",
            "category": "Homework",
            "possible": 4.0,
            "absent": None,
        },
        {
            "id": "9",
            "due": "2026-10-01",
            "term": "Q1",
            "title": "Old",
            "course": "POTTERY A",
            "category": "Homework",
            "possible": 5.0,
            "absent": None,
        },
    ],
    "details": [
        {
            "id": "11",
            "section": "1",
            "term": "Q2",
            "grade": "C+",
            "percent": 78.5,
            "score": None,
            "score_max": None,
            "categories": [{"name": "Homework", "weight": 20.0, "percent": 48.0}],
            "assignments": [
                {
                    "id": "1",
                    "due": "2026-12-09",
                    "title": "Bowl",
                    "category": "Homework",
                    "mark": "A",
                    "percent": 100.0,
                    "points": 10.0,
                    "possible": 10.0,
                    "counts": True,
                    "absent": None,
                    "status": "graded",
                },
                {
                    "id": "2",
                    "due": "2026-12-08",
                    "title": "Mug",
                    "category": "Homework",
                    "mark": "F",
                    "percent": 50.0,
                    "points": 2.0,
                    "possible": 4.0,
                    "counts": True,
                    "absent": None,
                    "status": "missing",
                },
            ],
        }
    ],
}


def progress(grade="B", assignments=()):
    return {
        "term": "T2",
        "student": "Alex R.",
        "course": "Choir 6",
        "period": "1(A)",
        "teacher": "Roe",
        "grade": grade,
        "assignments": list(assignments),
    }


def item(title, date, status="graded"):
    return {
        "date": date,
        "title": title,
        "mark": "A",
        "points": 1.0,
        "possible": 1.0,
        "exempt": False,
        "status": status,
    }


SUMMARY = {
    "as_of": "2026-12-11",
    "courses": [{"period": "1(A)", "course": "Choir 6", "teacher": "Roe", "grade": "B", "absences": 3, "tardies": 1}],
}


def test_skyward_courses_and_assignments():
    courses, work = merge.from_skyward(BOOK)
    assert courses == [
        {
            "courseId": "skyward-11-1",
            "name": "POTTERY A",
            "teacher": "JANE DOE",
            "period": "1",
            "term": "Q2",
            "grade": "C+",
            "percent": 78.5,
            "score": None,
            "scoreMax": None,
            "grades": {"Q1": "B", "Q2": "C+"},
            "categories": BOOK["details"][0]["categories"],
        }
    ]
    assert {k: v["status"] for k, v in work.items()} == {
        "skyward-1": "graded",
        "skyward-2": "past_due",
        "skyward-9": "past_due",
    }
    assert work["skyward-2"]["points"] == 2.0 and work["skyward-9"]["courseId"] == "skyward-11-1"


def test_powerschool_combines_summary_and_reports():
    courses, work = merge.from_powerschool(SUMMARY, [progress(assignments=[item("Song", "2026-12-01", "missing")])])
    assert courses[0] | {} == {
        "courseId": "choir-6",
        "name": "Choir 6",
        "teacher": "Roe",
        "period": "1(A)",
        "term": "T2",
        "grade": "B",
        "percent": None,
        "score": None,
        "scoreMax": None,
        "grades": {"T2": "B"},
        "categories": [],
        "absences": 3,
        "tardies": 1,
    }
    assert [w["status"] for w in work.values()] == ["past_due"]


def test_powerschool_key_survives_a_date_change():
    a = merge.from_powerschool(SUMMARY, [progress(assignments=[item("Song", "2026-12-01")])])[1]
    b = merge.from_powerschool(SUMMARY, [progress(assignments=[item("song ", "2026-12-05")])])[1]
    assert a.keys() == b.keys()


def test_powerschool_same_title_twice_keeps_both():
    work = merge.from_powerschool(
        SUMMARY, [progress(assignments=[item("Quiz", "2026-12-01"), item("Quiz", "2026-12-08")])]
    )[1]
    assert len(work) == 2


def doc(status, term="Q2", source="skyward"):
    return {"status": status, "term": term, "source": source, "firstSeen": "2026-12-01", "title": "x", "courseId": "c"}


def test_item_no_longer_missing_is_cleared_even_from_an_old_term():
    out = merge.reconcile({"a": doc("past_due", "Q1")}, {}, "skyward", {"Q2"}, "2026-12-13")
    assert out["a"]["status"] == "not_listed"


def test_old_term_grades_are_left_alone():
    assert merge.reconcile({"a": doc("graded", "Q1")}, {}, "skyward", {"Q2"}, "2026-12-13") == {}


def test_first_seen_is_kept():
    new = {"a": {"status": "graded", "term": "Q2", "source": "skyward"}}
    out = merge.reconcile({"a": doc("past_due")}, new, "skyward", {"Q2"}, "2026-12-13")
    assert (out["a"]["firstSeen"], out["a"]["lastSeen"], out["a"]["status"]) == ("2026-12-01", "2026-12-13", "graded")


def test_other_sources_are_untouched():
    assert merge.reconcile({"a": doc("past_due", source="other")}, {}, "skyward", {"Q2"}, "2026-12-13") == {}


def test_week_ago_uses_nearest_snapshot_on_or_before():
    snaps = {"2026-12-01": 1, "2026-12-05": 2, "2026-12-07": 3}
    assert merge.week_ago(snaps, "2026-12-13") == 2
    assert merge.week_ago({"2026-12-10": 1}, "2026-12-13") is None


def test_every_term_is_kept_with_the_current_one_on_top():
    q1 = BOOK["details"][0] | {
        "term": "Q1",
        "grade": "B",
        "percent": 84.0,
        "assignments": [
            {
                "id": "77",
                "due": "2026-10-01",
                "title": "Q1 only",
                "category": "Homework",
                "mark": "A",
                "percent": 100.0,
                "points": 1.0,
                "possible": 1.0,
                "counts": True,
                "absent": None,
                "status": "graded",
            }
        ],
    }
    sm1 = BOOK["details"][0] | {"term": "SM1", "grade": "B-", "percent": 81.2, "categories": [], "assignments": []}
    courses, work = merge.from_skyward(BOOK | {"details": [q1, BOOK["details"][0], sm1]})
    c = courses[0]
    assert (c["term"], c["grade"], c["percent"]) == ("Q2", "C+", 78.5)
    assert {t: (v["grade"], v["percent"]) for t, v in c["terms"].items()} == {
        "Q1": ("B", 84.0),
        "Q2": ("C+", 78.5),
        "SM1": ("B-", 81.2),
    }
    assert "skyward-77" not in work  # earlier terms add grades, not old assignments
