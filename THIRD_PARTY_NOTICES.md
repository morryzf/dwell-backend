# Third-party notices

## Guided Access Pomodoro

Dwell includes a modified copy of [Guided Access Pomodoro](https://github.com/NyraSeithhh/guided-access-pomodoro).

Source by **NYRA**. Copyright (c) 2026 NYRA.

The component is used under the MIT License. Dwell's copy adds small public setters so the native Dwell focus screen can change durations and the Guided Access preference.

```text
MIT License

Copyright (c) 2026 NYRA

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Ephesis (iOS app)

The iOS app (`ios/Dwell/Fonts/Ephesis-Regular.ttf`) bundles the Ephesis typeface, the same font the web sidebar loads from Google Fonts.

Copyright 2004-2021 The Ephesis Project Authors (https://github.com/googlefonts/ephesis). Licensed under the SIL Open Font License, Version 1.1; the full license text is in `ios/Dwell/Fonts/Ephesis-OFL.txt`.


## IM FELL English and EB Garamond (iOS app)

The bedtime-story book pages in the iOS app bundle IM FELL English and IM FELL English SC (`ios/Dwell/Fonts/IMFellEnglish-Regular.ttf`, `IMFellEnglishSC-Regular.ttf`) for titles and EB Garamond (`EBGaramond.ttf`, `EBGaramond-Italic.ttf`) for the text, all from the Google Fonts repository.

IM FELL: Copyright (c) 2010, Igino Marini. EB Garamond: Copyright 2017 The EB Garamond Project Authors (https://github.com/octaviopardo/EBGaramond12). Both are licensed under the SIL Open Font License, Version 1.1; the full texts are in `ios/Dwell/Fonts/IMFell-OFL.txt` and `ios/Dwell/Fonts/EBGaramond-OFL.txt`.

The book's optional blackletter initial uses UnifrakturMaguntia (`ios/Dwell/Fonts/UnifrakturMaguntia-Book.ttf`, from the Google Fonts repository). Copyright (c) 2010, j. 'mach' wust, with Reserved Font Name UnifrakturMaguntia; Copyright (c) 2009, Peter Wiegel. Licensed under the SIL Open Font License, Version 1.1; the full text is in `ios/Dwell/Fonts/UnifrakturMaguntia-OFL.txt`.
## Emil Kowalski's skills (Claude Code)

`.claude/skills/` holds eight design and engineering skills (apple-design, animate, break-ui, emil-design-eng, find-animation-opportunities, mobile-native, review-animations, write-swift) copied unchanged from https://github.com/emilkowalski/skills at commit e8a175d.

Copyright (c) 2026 Emil Kowalski. Licensed under the MIT License; the full text is in `.claude/skills/LICENSE-emilkowalski`.

## Corvus Weather FX

Dwell's chat weather effects (rain, snow, fog, sunny light) use `fx.html` and `sky.html` from [Corvus Weather FX](https://github.com/3265807971-cloud/corvus-weather-fx), copied unchanged into `static/vendor/weather-fx/` (commit `9af6c71`, 2026-11-24). The web app overlays them as iframes; the iOS app bundles the folder and shows them in a transparent `WKWebView`.

They are licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) (attribution, non-commercial, share-alike). The full license is in `static/vendor/weather-fx/LICENSE.txt`, and the project's own third-party credits (including MIT-licensed frost artwork and the creators who inspired the effects) are in `static/vendor/weather-fx/THIRD-PARTY.md`. Dwell is a personal, non-commercial app. Any modified copies of these files are shared under the same license.

## impasto, from Akira's atelier

The headpiece studio's painting engine in `studio/impasto/` is the `impasto` skill from [akira-atelier](https://github.com/marikagura/akira-atelier) (commit `9dad29c`, 2026-12-25): the `oleum/` library, the `pen/` brush renderer, the `examples/` scripts and `SKILL.md`. Its sample paintings and banner are not included (they are under CC BY-NC 4.0, not the code license).

Copyright (c) 2026 Akira (github.com/marikagura). Licensed under the MIT License; the full text is in `studio/impasto/LICENSE`, and the project's own credits for its source material are in `studio/impasto/NOTICE.md`.

Dwell's changes, each marked "Dwell 改" in the file:
- `oleum/solvo.py` loads a prebuilt `kuw.so` on Linux (built by `deploy.sh`) instead of compiling with clang on macOS only.
- `pen/render-canvas.mjs` adds extra Chrome flags from `IMPASTO_CHROME_ARGS`, because Dwell runs the whole engine inside its own bubblewrap sandbox, where Chrome's sandbox can't start.
- `oleum/cum_textu.py`, `oleum/prova.sh` and `oleum/condere.sh` (the page preview and proof tools) are left out; Dwell shows the picture on the story page itself.

## specimen, from Akira's atelier

The small engraved objects in bedtime stories are drawn with the `specimen` skill from [akira-atelier](https://github.com/marikagura/akira-atelier) (commit `9dad29c`, 2026-12-25), copied unchanged into `studio/specimen/`: the `lib/` library, the `examples/` pieces, `references/` and `SKILL.md`. Its sample images (`assets/`) and demo films (`docs/`) are not included (they are under CC BY-NC 4.0, not the code license), and neither is its `scripts/` folder: Dwell renders pieces with its own `studio/spot.mjs`.

Copyright (c) 2026 Akira (github.com/marikagura). Licensed under the MIT License; the full text is in `studio/specimen/LICENSE`.
