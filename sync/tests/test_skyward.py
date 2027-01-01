"""Invented classes and scores in Skyward's page layout."""

import pytest

from parsers import FormatChanged
from parsers import skyward as sky


def klass(cid, sec, name, period, teacher):
    return f"""<tr group-parent="9_{cid}_0_{sec}"><td><table id="classDesc_9_{cid}_0_{sec}">
    <tr><td rowspan="3"></td><td><span class="bld classDesc"><a>{name}</a></span></td></tr>
    <tr><td><label>Period</label>{period}<span>(8:00 AM - 8:49 AM)</span></td></tr>
    <tr><td><a>{teacher}</a></td></tr></table></td></tr>"""


def grade(cid, sec, term, letter):
    return f'<a id="showGradeInfo" data-cni="{cid}" data-sec="{sec}" data-lit="{term}">{letter}</a>'


GRADEBOOK = f"""<table id="grid_stuGradesGrid_9_001"><tr><th>Q1</th><th class="sf_highlightYellow">Q2</th>
<th class="sf_highlightYellow">SM1</th></tr>
<tr><td>{grade(11, "1", "Q1", "B")}{grade(11, "1", "Q2", "C+")}</td><td id="showGradeInfo" data-cni="11" data-lit="Q3"></td></tr></table>
<div>ALEX has <span>2</span> missing assignments:</div>
<table>{klass(11, "1", "POTTERY A", 1, "JANE DOE")}{klass(12, "1", "GYM", 2, "PAT ROE")}</table>"""


def row(aid, due, title, letter, pct, points, missing="", nocount="", absent=""):
    return f"""<tr><td colspan="2">{due}</td><td><a id="showAssignmentInfo" data-aid="{aid}">{title}</a></td><td>{letter} </td>
    <td>{pct}</td><td>{points}</td><td>{missing}</td><td>{nocount}</td><td>{absent}</td></tr>"""


MISS, NOCOUNT = '<img alt="Missing">', '<img alt="No Count">'
DETAIL = f"""<div id="gradeInfoDialog"><table id="grid_stuTermSummaryGrid_9_11_0_1"><tr><th>Q2 Grade<br>(10/26/2026 - 01/21/2027)</th><th>Score (%)</th></tr>
<tr><td>C+</td><td>78.50</td></tr></table>
<table id="grid_stuAssignmentSummaryGrid_9_11_0_1_7"><tr><th>Due</th></tr>
<tr class="sf_Section cat"><td></td><td>Homework<br><span>weighted at 20.00%</span></td><td>F</td><td>48.39</td><td>54.2 out of 112</td></tr>
{row(1, "12/09/26", "Bowl", "A", "100.00", "10 <span>out of</span> 10")}
{row(2, "12/08/26", "Mug", "F", "50.00", "2 out of 4", MISS)}
{row(3, "12/07/26", "Vase", "", "", "* out of 5")}
{row(4, "12/06/26", "Plate", "F", "0.00", "0 out of 8", absent="Excused")}
{row(5, "12/05/26", "Cup", "B", "85.00", "8.5 out of 10", nocount=NOCOUNT)}
</table></div>"""

MISSING = """<div id="missingAssignmentsDialog"><table id="grid_missAssignDialog_9_001"><tr><th>Due</th></tr>
<tr><td>12/08/2026 <span>(Q2)</span></td><td><a id="showAssignmentInfo" data-aid="2">Mug</a></td><td>POTTERY A</td>
<td>JANE DOE</td><td>Homework</td><td>4</td><td>Guardian Excusal</td></tr></table></div>"""


def test_gradebook_classes_and_letters():
    r = sky.parse_gradebook(GRADEBOOK)
    assert r["current_terms"] == ["Q2", "SM1"]
    assert r["missing_count"] == 2
    assert r["courses"] == [
        {
            "id": "11",
            "section": "1",
            "course": "POTTERY A",
            "period": "1",
            "teacher": "JANE DOE",
            "grades": {"Q1": "B", "Q2": "C+"},
        },
        {"id": "12", "section": "1", "course": "GYM", "period": "2", "teacher": "PAT ROE", "grades": {}},
    ]


def test_gradebook_without_classes_is_an_error():
    with pytest.raises(FormatChanged):
        sky.parse_gradebook("<p>Session timed out</p>")


def test_detail_summary():
    r = sky.parse_detail(DETAIL)
    assert (r["id"], r["section"], r["term"], r["grade"], r["percent"]) == ("11", "1", "Q2", "C+", 78.5)
    assert r["categories"] == [{"name": "Homework", "weight": 20.0, "percent": 48.39}]


def test_detail_assignments():
    a = sky.parse_detail(DETAIL)["assignments"]
    assert a[0] == {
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
    }
    assert [x["status"] for x in a] == ["graded", "missing", "ungraded", "graded", "graded"]
    assert a[2]["points"] is None and a[3]["absent"] == "Excused" and a[4]["counts"] is False


def test_detail_unknown_row_is_an_error():
    with pytest.raises(FormatChanged):
        sky.parse_detail(DETAIL.replace("2 out of 4", "two of four"))


def test_detail_not_open_is_an_error():
    with pytest.raises(FormatChanged):
        sky.parse_detail("<div id='gradeInfoDialog'></div>")


def test_missing():
    assert sky.parse_missing(MISSING) == [
        {
            "id": "2",
            "due": "2026-12-08",
            "term": "Q2",
            "title": "Mug",
            "course": "POTTERY A",
            "category": "Homework",
            "possible": 4.0,
            "absent": "Guardian Excusal",
        }
    ]


def test_skill_scores_do_not_replace_the_class_letter():
    skill = '<a id="showGradeInfo" data-cni="11" data-sec="1" data-lit="Q2" data-subjid="77">2</a>'
    r = sky.parse_gradebook(GRADEBOOK.replace("</table>", f"<tr><td>{skill}</td></tr></table>", 1))
    assert r["courses"][0]["grades"]["Q2"] == "C+"


def test_score_out_of_three_is_not_a_percentage():
    r = sky.parse_detail(DETAIL.replace("Score (%)", "Score (out of 3)").replace("78.50", "1.92"))
    assert (r["percent"], r["score"], r["score_max"]) == (None, 1.92, 3.0)
