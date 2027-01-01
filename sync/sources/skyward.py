"""Read one kid's grades from Skyward Family Access. One sign-in attempt per call; never changes anything."""

import logging
import re

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as Timeout
from playwright.sync_api import sync_playwright

from parsers import skyward as parse

URL = "https://skyward.iscorp.com/scripts/wsisa.dll/WService=wseduoakparkrfil/fwemnu01.w"
WAIT = 30000


log = logging.getLogger("sync")


class SkywardError(RuntimeError):
    pass


class AuthFailed(SkywardError):
    """Skyward rejected the saved username or password."""


def _sign_in(page, cred, url, popup_timeout):
    page.goto(url, wait_until="load")
    if page.url.split("/")[:3] != url.split("/")[:3]:
        raise SkywardError("Skyward redirected to another site; password not entered")
    page.get_by_role("textbox", name="Username").fill(cred["username"])
    page.locator("input[type=password]").first.fill(cred["password"])
    try:
        with page.expect_popup(timeout=popup_timeout) as popup:
            page.get_by_role("button", name="Sign In", exact=True).click()
    except Timeout:
        if re.search(r"invalid|incorrect|locked|disabled", page.locator("body").inner_text(), re.I):
            raise AuthFailed("Skyward rejected the saved sign-in") from None
        raise SkywardError("Skyward did not open Family Access after sign-in") from None
    home = popup.value
    home.wait_for_load_state("load")
    return home


def _read(home, name: str) -> dict:
    home.get_by_text("Gradebook", exact=True).first.evaluate("e => (e.closest('a') || e).click()")
    home.locator("table[id^=classDesc_]").first.wait_for(timeout=WAIT)
    parse.check_student(home.content(), name)
    book = parse.parse_gradebook(home.content())
    if book["missing_count"]:
        home.get_by_text("(Show All)").first.click()
        home.locator("table[id^=grid_missAssignDialog]").first.wait_for(timeout=WAIT, state="attached")
        home.wait_for_timeout(1000)
        book["missing"] = parse.parse_missing(home.content())
    else:
        book["missing"] = []
    if len(book["missing"]) != book["missing_count"]:
        raise SkywardError("Skyward's missing-work list is incomplete")
    book["details"] = []
    for course in book["courses"]:
        current = next((t for t in book["current_terms"] if t.startswith("Q")), None)
        for term in course["grades"]:  # every term with a grade: Q1, Q2, SM1 …
            try:
                home.locator(
                    f"a#showGradeInfo[data-cni='{course['id']}'][data-sec='{course['section']}']"
                    f"[data-lit='{term}']:not([data-subjid])"
                ).first.evaluate("e => e.click()")
                # The pop-up is reused, so wait until it shows this course *and* this term.
                home.wait_for_function(
                    """([cid, term]) => {
                    const t = document.querySelector(`#gradeInfoDialog table[id^='grid_stuTermSummaryGrid_'][id*='_${cid}_']`);
                    return !!t && (t.querySelector('tr')?.textContent || '').includes(term + ' Grade'); }""",
                    arg=[course["id"], term],
                    timeout=WAIT,
                )
                home.wait_for_timeout(500)
                detail = parse.parse_detail(home.content())
                if (detail["id"], detail["term"], detail["grade"]) != (course["id"], term, course["grades"][term]):
                    raise SkywardError("Skyward opened a different grade report than expected")
            except (SkywardError, parse.FormatChanged, PlaywrightError) as error:
                if term == current:
                    raise
                log.warning("skipped %s grade report: %s", term, type(error).__name__)  # earlier terms are extras
                continue
            book["details"].append(detail)
    return book


def _browser(p):
    """The computer's own Chrome or Edge, in a fresh hidden window. Without either, Playwright's, which the Mac app brings along."""
    for channel in ("chrome", "msedge", None):
        try:
            return p.chromium.launch(channel=channel)
        except PlaywrightError:
            continue
    raise SkywardError("Skyward needs Google Chrome or Microsoft Edge on this computer")


def check(cred: dict, name: str, url: str = URL, popup_timeout: int = WAIT) -> None:
    """Setup only: one sign-in, to confirm the password and that it opens this kid's page."""
    with sync_playwright() as p:
        browser = _browser(p)
        try:
            home = _sign_in(browser.new_page(), cred, url, popup_timeout)
            home.locator("#sf_StudentLabel").first.wait_for(timeout=WAIT, state="attached")
            parse.check_student(home.content(), name)
        finally:
            browser.close()


def fetch(cred: dict, name: str, url: str = URL, popup_timeout: int = WAIT) -> dict:
    with sync_playwright() as p:
        browser = _browser(p)
        try:
            return _read(_sign_in(browser.new_page(), cred, url, popup_timeout), name)
        finally:
            browser.close()
