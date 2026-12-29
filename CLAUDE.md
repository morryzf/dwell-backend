# Dwell

- Backend: FastAPI in `app/`, SQLite. Tests: `python -m unittest discover -s tests`.
- Web: one file, `static/index.html` (vanilla HTML/CSS/JS, no build step).
- iOS app: SwiftUI in `ios/` (see `ios/README.md`). Built on GitHub Actions; the owner sideloads it.
- Deploy: a Tencent Cloud server, updated by running `./deploy.sh` there. Pushing doesn't deploy.
- Bedtime-story headpieces: `studio/` (the impasto painting engine, run in a bubblewrap sandbox by `app/studio.py`). One-time server setup is in `docs/studio.md`.
- Images for UI polish (ornaments, vines, textures): `tools/imagegen.py` calls jumeng (preferred) or OpenRouter image models (`models`, `draw`, `cutout` to make a flat background transparent and recolor to the Theme gold). Cloud sessions need the `dwell-backend` environment, whose network secrets hold the keys; locally, set `JUMENG_API_KEY` / `OPENROUTER_API_KEY`. jumeng's GPT images ignore transparent backgrounds, so draw on white and use `cutout`. Output goes to `imagegen-out/` (ignored); move picked assets into the repo.
- `docs/todo.md` lists what the owner and Claude have agreed to do later or still need to confirm. Read it at the start of a session; update it when something is done or newly agreed.

## iOS constraints

- Stay in **Swift 5 language mode** with an **iOS 17** deployment target. Don't migrate to Swift 6 or use APIs newer than iOS 17 without a version check. This overrides `write-swift`'s Swift 6 advice.
- The app starts from the web look (measure web computed styles, reuse the tokens in `ios/Dwell/Theme.swift`), but it doesn't have to match the web exactly. Where iOS can't do what the web does, or does it better, adapt to what the app supports (e.g. glass blur is five levels on system materials, not pixel sliders).

## Design skills

`.claude/skills/` has Emil Kowalski's skills (MIT, see `THIRD_PARTY_NOTICES.md`). Web examples in them are often React or Framer Motion; translate them to vanilla CSS/JS for `static/index.html` and to SwiftUI for `ios/`.
