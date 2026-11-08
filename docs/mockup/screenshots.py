"""Regenerate the README screenshots from the clickable prototype.

Usage (needs Python Playwright with Chromium installed):
    python3 docs/mockup/screenshots.py

Writes PNGs to docs/assets/screenshots/.
"""

import asyncio
import pathlib
import tempfile

from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "docs" / "mockup" / "index.html"
OUT = ROOT / "docs" / "assets" / "screenshots"

# The prototype is published as a page fragment; wrap it in a minimal document for local rendering.
HEAD = (
    '<!doctype html><html><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width,initial-scale=1">'
    "<style>[hidden]{display:none!important}body{margin:0}</style>"
)

DESKTOP = {"width": 1440, "height": 900}
PHONE = {"width": 390, "height": 844}

SHOTS = [
    # name, viewport, javascript to reach the state, scroll offset of the main pane
    ("forms-list", DESKTOP, "S.selected='f1';setView('forms')", 0),
    ("editor", DESKTOP, "S.formId='f1';S.activeQ=F().questions[2].id;setView('editor')", 0),
    ("responses-summary", DESKTOP, "S.formId='f4';setView('responses')", 380),
    ("drive-sheet", DESKTOP, "S.formId='f5';setView('responses')", 0),
    ("respond", DESKTOP, "S.formId='f1';setView('respond')", 0),
    ("teacher-view", DESKTOP, "S.formId='f2';setView('responses')", 0),
    ("respond-phone", PHONE, "S.formId='f4';setView('respond')", 0),
    ("editor-phone", PHONE, "S.formId='f1';S.activeQ=null;setView('editor')", 0),
]


async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        page_file = pathlib.Path(tmp) / "page.html"
        page_file.write_text(HEAD + SRC.read_text())
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            for name, viewport, js, scroll in SHOTS:
                ctx = await browser.new_context(
                    viewport=viewport, color_scheme="light", device_scale_factor=2 if viewport is PHONE else 1
                )
                page = await ctx.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                await page.goto(page_file.as_uri())
                await page.wait_for_timeout(500)
                await page.evaluate(js)
                await page.wait_for_timeout(400)
                if scroll:
                    await page.evaluate(
                        f"(document.querySelector('.canvas')||document.querySelector('.rs')).scrollTop={scroll}"
                    )
                # hide the prototype-only banner on respondent pages
                await page.add_style_tag(content=".rs-bar,.proto-pill{display:none!important}")
                await page.screenshot(path=str(OUT / f"{name}.png"))
                print(f"{name}.png", "errors:" if errors else "", *errors)
                await ctx.close()
            await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
