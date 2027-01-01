"""An invented family of three kids, two of them at the same school."""

import copy

import pytest

import household

FAMILY = {
    "parents": ["Pat", "Kim"],
    "gmail": "Pat.Doe@example.com",
    "summaries": True,
    "students": [
        {"firstName": "Avery", "lastName": "Doe", "nickname": "Ava", "school": "oprfhs", "grade": 10},
        {"firstName": "Benjamin", "lastName": "Doe", "nickname": "Ben", "school": "julian", "grade": 7},
        {"firstName": "Calvin", "lastName": "Doe", "nickname": "Cal", "school": "julian", "grade": 6},
    ],
}


def make(**changes):
    return household.build(copy.deepcopy(FAMILY) | changes)


def test_each_kid_gets_their_schools_settings():
    students, config = make()
    assert list(students) == ["ava", "ben", "cal"]
    assert [(p["portal"], p["portalName"]) for p in students.values()] == [
        ("skyward", "Avery"),
        ("powerschool", "Benjamin D."),
        ("powerschool", "Calvin D."),
    ]
    assert students["cal"]["school"] == "Julian Middle School" and "/julian/" in students["cal"]["calendars"][1]["url"]
    assert config["gmail"] == "pat.doe@example.com" and config["run_at"] == ["08:00", "18:00"]


def test_optional_parts_are_off_unless_chosen():
    students, config = make(summaries=False)
    assert household.sources(students, config) == ["gmail", "skyward", "calendar"]
    students, config = make(familyCalendar=True)
    assert household.sources(students, config) == ["gmail", "skyward", "summaries", "calendar", "family"]


def test_a_family_without_skyward_never_signs_in_to_it():
    students, config = make(students=FAMILY["students"][1:])
    assert "skyward" not in household.sources(students, config)


@pytest.mark.parametrize(
    "field,value",
    [("firstName", " "), ("lastName", ""), ("school", "hogwarts"), ("grade", ""), ("grade", 13), ("firstName", None)],
)
def test_missing_kid_details_are_explained(field, value):
    kids = copy.deepcopy(FAMILY["students"])
    kids[0][field] = value
    with pytest.raises(household.SetupError):
        make(students=kids)


def test_kids_with_the_same_or_unusual_names_still_get_their_own_id():
    kids = [
        {"firstName": n, "lastName": "D", "school": s, "grade": 5}
        for n, s in (("Parents", "beye"), ("Zoë", "mann"), ("Zoë", "oprfhs"), ("李", "holmes"))
    ]
    ids = list(make(students=kids)[0])
    assert (
        len(set(ids)) == 4 and "parents" not in ids and all(household.re.fullmatch(r"[a-z][a-z0-9-]*", i) for i in ids)
    )


def test_two_kids_whose_reports_look_the_same_are_refused():
    twin = FAMILY["students"][1]
    with pytest.raises(household.SetupError, match="same name"):
        make(students=[twin, twin])


@pytest.mark.parametrize("address", ["nope", "a b@example.com", 'x"@example.com', "x@example.com\n", None])
def test_odd_email_addresses_are_refused(address):
    with pytest.raises(household.SetupError):
        make(gmail=address)


def test_settings_survive_saving_and_damage_is_explained(tmp_path):
    with pytest.raises(household.SetupError, match="set up"):
        household.load(tmp_path / "none.json")
    (tmp_path / "bad.json").write_text("{oops")
    with pytest.raises(household.SetupError):
        household.load(tmp_path / "bad.json")
    household.save(FAMILY, tmp_path / "ok.json")
    assert household.load(tmp_path / "ok.json") == make()


def test_summarizer_builtin_is_accepted():
    """household.build() accepts "summarizer": "builtin"."""
    students, config = make(summarizer="builtin")
    assert config["summarizer"] == "builtin"


def test_summarizer_gemini_is_accepted():
    """household.build() still accepts "summarizer": "gemini"."""
    students, config = make(summarizer="gemini")
    assert config["summarizer"] == "gemini"


def test_summarizer_own_is_accepted():
    """household.build() still accepts "summarizer": "own"."""
    students, config = make(summarizer="own")
    assert config["summarizer"] == "own"


def test_summarizer_invalid_is_rejected():
    """household.build() rejects an invalid summarizer."""
    with pytest.raises(household.SetupError, match="Choose which AI"):
        make(summarizer="invalid")
