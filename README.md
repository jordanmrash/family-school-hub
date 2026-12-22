# Family School Hub

A private dashboard for one family: grades, missing work, attendance, school calendars and, optionally, summaries of teacher email. Each family runs its own copy with its own database. Nothing is shared between families.

**Status:** phase 1 of 4. The code works for any family at OPRFHS or in District 97, but setup is still manual. The setup wizard, installers and Windows support come next. It runs on a Mac only for now.

- `sync/`: reads the school portal and school emails twice a day, then saves to the family's Firestore database.
- `sync/schools.py`: the supported schools. Only OPRFHS and Brooks have been tested with real reports.
- `sync/household.py`: loads and checks one family's settings.
- `frontend/`: the website. One build works for every family.
- `firestore.rules.template`: who can read what. `render_rules.py` fills in the parents.

## Family settings

Settings live in `~/Library/Application Support/family-school-hub/family.json`, never in this folder. See `config/family.example.json`.

- `portalName`: the kid's first name in Skyward, or the name on PowerSchool emails, such as `Benjamin D.`
- `summaries`: leave out to run without an AI model. The model must run on the same computer.
- Two kids at OPRFHS each need their own Skyward sign-in: `setup_skyward.py ava`.

## Commands

```bash
cd sync && uv run python -m pytest                    # sync tests
npm --prefix frontend test                            # website tests
npm --prefix frontend run test:rules                  # access rule tests (needs Java)
cd sync && uv run python scripts/demo_preview.py      # invented family for local viewing
npm --prefix frontend run dev                         # view it locally
```

## Privacy

Passwords and keys live only in the macOS Keychain. Tests use invented people. Never commit real names, emails or school data.
