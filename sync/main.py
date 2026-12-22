"""Family School Hub sync.

  main.py               run everything now
  main.py --if-stale    run only what is due (used by the schedule)
  main.py --dry-run     read everything, save nothing
  main.py --only gmail|skyward|summaries
  main.py --reset-skyward   allow sign-ins again after fixing the password
"""
import argparse
import fcntl
import json
import logging
import signal
import socket
import sys
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler
from pathlib import Path

import household
import keychain
import pipeline
import share
import summaries
from sources import calendars, family
from llm import runner
from notify import notify
from runstate import CHICAGO, STATE_DIR, RunState, SkywardGuard
from sources import gmail, skyward

LOGS = Path.home() / "Library" / "Logs" / "family-school-hub"
TIME_LIMIT = 15 * 60
log = logging.getLogger("sync")


class Paused(RuntimeError):
    pass


def describe(error: Exception) -> str:
    """Our own messages are safe to store; others could quote private data, so only name them."""
    ours = (Paused, skyward.SkywardError, keychain.SecretUnavailable, runner.ModelUnavailable, calendars.FeedError, pipeline.FormatChanged, household.SetupError)
    return str(error) if isinstance(error, ours) else type(error).__name__


def online() -> bool:
    try:
        socket.create_connection(("firestore.googleapis.com", 443), timeout=5).close()
        return True
    except OSError:
        return False


def names_to_run(state, names, now) -> list:
    """What is due. Without internet, wait for the next check instead of using up a try."""
    due = [n for n in names if state.due(n, now)]
    return due if due and online() else []


def look_back(store, owners, source, config, now) -> int:
    """Days of email to read: since the last good run of whichever page is furthest behind."""
    seen = [(store.get(o, "meta", "sync_status") or {}).get("sources", {}).get(source, {}).get("lastSuccess") for o in owners]
    if not all(seen):
        return config["first_run_days"]
    last = min(seen, key=datetime.fromisoformat)
    return max(config["email_days"], (now - datetime.fromisoformat(last)) // timedelta(days=1) + 2)


def run_gmail(store, students, config, now):
    days = look_back(store, list(students), "gmail", config, now)
    api = gmail.service()
    found = pipeline.read_mail([gmail.get(api, i) for i in gmail.list_ids(api, days, gmail.report_senders(students))], students)
    pipeline.save_mail(store, found, now)
    forwarders = config.get("classroom_forwarders", [])
    ids = gmail.list_ids(api, 0, search=gmail.classroom_search(config["first_run_days"], forwarders))
    digests = pipeline.read_classroom([gmail.get(api, i) for i in ids], students, forwarders)
    pipeline.save_classroom(store, digests, now)
    found.errors += digests.errors
    if found.errors:
        raise pipeline.FormatChanged(f"{len(found.errors)} school email(s) could not be read; first: {found.errors[0]}")


def read_skyward(student, profile) -> dict:
    """One sign-in. A kid's own saved Skyward sign-in is used if there is one, else the parent's."""
    try:
        name = f"skyward-{student}"
        saved = keychain.load(name)
    except keychain.SecretUnavailable:
        name = "skyward"
        saved = keychain.load(name)
    guard = SkywardGuard(STATE_DIR / f"{name}.json")
    if not guard.allowed():
        raise Paused("Skyward is paused: the saved password was rejected twice")
    try:
        book = skyward.fetch(json.loads(saved), profile["portalName"])
    except skyward.AuthFailed:
        guard.auth_failed()
        raise
    guard.succeeded()
    return book


def run_skyward(store, students, config, now):
    problems = []
    for student, profile in students.items():
        if profile["portal"] == "skyward":
            try:
                pipeline.save_skyward(store, student, read_skyward(student, profile), now)
            except Exception as problem:  # the other kids still get their grades
                problems.append(problem)
    if problems:
        raise min(problems, key=lambda p: not isinstance(p, (Paused, skyward.AuthFailed)))  # a password problem matters most


def run_summaries(store, students, config, now):
    api = gmail.service()
    days = config.get("summary_days") or look_back(store, ["parents"], "summaries", config, now)
    ids = gmail.list_ids(api, 0, search=gmail.personal_search(days, students, config.get("classroom_forwarders", [])))
    emails = [gmail.get(api, i) for i in summaries.pending(store.collection("internal", "ingest_log"), ids)]
    ai = runner.ai(config, students)
    summaries.save(store, emails, lambda mail, text: runner.summarize(mail, text, ai), now,
                   api.users().getProfile(userId="me").execute(num_retries=gmail.RETRIES)["emailAddress"])
    summaries.mark_replies(store, lambda thread, after: gmail.replied(api, thread, after), now)


def run_calendar(store, students, config, now):
    for student, profile in students.items():
        if profile.get("calendars"):
            events = calendars.read(profile["calendars"], now.date())
            store.write(student, "meta", {"calendar": {"asOf": now.isoformat(), "events": events}})


def run_family(store, students, config, now):
    if config.get("family_calendar"):
        events = family.read(config["family_calendar"], now.date())
        store.write("parents", "meta", {"family_calendar": {"asOf": now.isoformat(), "events": events}})


SOURCES = {"gmail": run_gmail, "skyward": run_skyward, "summaries": run_summaries, "calendar": run_calendar, "family": run_family}


def sync(store, names, students, config, now, state=None) -> dict:
    results, finals = {}, set()
    for name in names:
        results[name] = None
        try:
            SOURCES[name](store, students, config, now)
        except Exception as problem:
            results[name] = describe(problem)
            if isinstance(problem, (Paused, skyward.AuthFailed)):
                finals.add(name)  # never retry a rejected password the same day
            log.error("%s failed: %s", name, results[name])
    saved = False
    try:
        pipeline.save_status(store, results, now, students)
        store.write("parents", "meta", {"household": {"students": list(students), "summaries": bool(config.get("model"))}})
        for student, profile in students.items():
            pipeline.derive(store, student, profile, now)
        saved = True
        try:
            share.publish(store, list(students), now)
        except Exception as problem:  # kid links lag a little; the parents' view is already saved
            log.error("kid links not updated: %s", describe(problem))
    finally:  # the day only counts as done once everything is saved
        for name, error in results.items() if state else ():
            ok = saved and error is None
            state.record(name, now, ok=ok, final=name in finals)
            if not ok and not state.due(name, now):
                notify(f"{name.title()} could not update: {error or 'saving failed'}")
    return results


def summarize(store, students):
    for student in students:
        s = store.get(student, "meta", "current_state")
        if s:
            print(f"\n{s['profile']['name']}: grades as of {s['gradesAsOf']}; {s['kpis']['pastDue']} missing, "
                  f"{s['kpis']['ungraded']} not graded yet; attendance notes on {len(s['attendance'])} of the last 30 days")
            for c in s["courses"]:
                if c["grade"]:
                    print(f"  {c['name']}: {c['grade']}" + (f" ({c['percent']}%)" if c["percent"] is not None else ""))


def main() -> int:
    args = argparse.ArgumentParser()
    for flag in ("--if-stale", "--dry-run", "--reset-skyward"):
        args.add_argument(flag, action="store_true")
    args.add_argument("--only", choices=SOURCES)
    args.add_argument("--days", type=int, help="look this many days back for staff email, once")
    args = args.parse_args()

    LOGS.mkdir(parents=True, exist_ok=True)
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[RotatingFileHandler(LOGS / "sync.log", maxBytes=500_000, backupCount=3)])
    log.setLevel(logging.INFO)
    if args.reset_skyward:
        for saved in STATE_DIR.glob("skyward*.json"):
            SkywardGuard(saved).reset()
        print("Skyward sign-ins are allowed again.")
        return 0

    with open(STATE_DIR / "lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0  # another run is in progress
        try:
            students, config = household.load()
        except household.SetupError as error:
            log.error("not run: %s", error)
            print(error, file=sys.stderr)
            return 1
        config["summary_days"] = args.days
        state, now = RunState(run_at=config["run_at"]), datetime.now(CHICAGO)
        names = [args.only] if args.only else household.sources(students, config)
        if args.if_stale:
            names = names_to_run(state, names, now)
            if not names:
                return 0
        signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError()))
        signal.alarm(TIME_LIMIT)
        try:
            from store.firestore import Firestore, Preview
            store = Preview(Firestore()) if args.dry_run else Firestore()
            results = sync(store, names, students, config, now, None if args.dry_run else state)
        except Exception as error:
            log.error("sync stopped: %s", describe(error))
            print("Sync stopped:", describe(error), file=sys.stderr)
            return 1
    log.info("finished%s: %s", " (preview)" if args.dry_run else "", {k: v or "ok" for k, v in results.items()})
    if not args.if_stale:
        print({k: v or "ok" for k, v in results.items()})
        summarize(store, students)
    return int(any(results.values()))


if __name__ == "__main__":
    sys.exit(main())
