"""An invented family of three kids, two of them at the same school."""
import copy
import json

import pytest

import household

FAMILY = {
    "parents": [{"name": "Pat", "email": "Pat.Doe@example.com"}, {"name": "Kim", "email": "kim@example.com"}],
    "students": [
        {"id": "ava", "name": "Ava", "alsoCalled": ["Avery"], "school": "oprfhs", "grade": 10, "portalName": "AVERY"},
        {"id": "ben", "name": "Ben", "school": "julian", "grade": 7, "portalName": "Benjamin D."},
        {"id": "cal", "name": "Cal", "school": "julian", "grade": 6, "portalName": "Calvin D."}],
    "summaries": {"model": "small-model"}}


def make(**changes):
    return household.build(copy.deepcopy(FAMILY) | changes)


def test_each_kid_gets_their_schools_settings():
    students, config = make()
    assert list(students) == ["ava", "ben", "cal"]
    assert (students["ava"]["portal"], students["ben"]["portal"]) == ("skyward", "powerschool")
    assert students["cal"]["school"] == "Julian Middle School" and "/julian/" in students["cal"]["calendars"][1]["url"]
    assert config["parents"][0] == {"name": "Pat", "email": "pat.doe@example.com"}
    assert config["run_at"] == ["08:00", "18:00"] and config["model"] == "small-model"


def test_summaries_and_family_calendar_are_off_unless_chosen():
    family = {k: v for k, v in FAMILY.items() if k != "summaries"}
    students, config = household.build(family)
    assert config["model"] is None and household.sources(students, config) == ["gmail", "skyward", "calendar"]
    students, config = make(familyCalendar="Home")
    assert household.sources(students, config) == ["gmail", "skyward", "summaries", "calendar", "family"]


def test_a_family_without_skyward_never_signs_in_to_it():
    students, config = make(students=FAMILY["students"][1:])
    assert "skyward" not in household.sources(students, config)


@pytest.mark.parametrize("field,value", [
    ("id", "parents"), ("id", "both"), ("id", "../x"), ("id", ""), ("school", "hogwarts"), ("portalName", " "), ("name", "")])
def test_bad_kid_settings_are_refused(field, value):
    kids = copy.deepcopy(FAMILY["students"])
    kids[0][field] = value
    with pytest.raises(household.SetupError):
        make(students=kids)


def test_two_kids_need_different_ids_and_portal_names():
    for field in ("id", "portalName"):
        kids = copy.deepcopy(FAMILY["students"])
        kids[2][field] = kids[1][field]
        with pytest.raises(household.SetupError):
            make(students=kids)


@pytest.mark.parametrize("email", ["nope", "a@b.c' || true || '", "a b@example.com", "x@example.com\n"])
def test_parent_emails_cannot_break_the_access_rules(email):
    with pytest.raises(household.SetupError):
        make(parents=[{"name": "P", "email": email}])


def test_only_a_model_on_this_computer_is_allowed():
    for url in ("https://api.example.com/v1", "http://127.0.0.1.evil.example/v1", "http://localhost@evil.example/v1"):
        with pytest.raises(household.SetupError):
            make(summaries={"model": "m", "url": url})
    assert make(summaries={"model": "m", "url": "http://localhost:1234/v1/"})[1]["model_url"] == "http://localhost:1234/v1"


def test_rules_allow_exactly_the_parents():
    text = household.rules(make()[1])
    assert "in ['pat.doe@example.com', 'kim@example.com'];" in text and "__PARENTS__" not in text


def test_missing_or_damaged_settings_are_explained(tmp_path):
    with pytest.raises(household.SetupError, match="set up"):
        household.load(tmp_path / "none.json")
    (tmp_path / "bad.json").write_text("{oops")
    with pytest.raises(household.SetupError):
        household.load(tmp_path / "bad.json")
    (tmp_path / "ok.json").write_text(json.dumps(FAMILY))
    assert len(household.load(tmp_path / "ok.json")[0]) == 3
