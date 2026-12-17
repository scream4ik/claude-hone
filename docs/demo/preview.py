"""Quick look without a full render: python preview.py 4.4 15 29.7  -> preview_<t>.jpg (1920x1080).
Scene start times (s): 0, 5, 9, 15.5, 24.5, 30.5, 36.5; total 43."""

import asyncio
import os
import sys
from pathlib import Path

from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent


async def main(times):
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME_PATH"):
            kw["executable_path"] = os.environ["CHROME_PATH"]
        b = await p.chromium.launch(**kw)
        pg = await b.new_page(viewport={"width": 1920, "height": 1080})
        await pg.goto((HERE / "scene.html").as_uri())
        await pg.evaluate("document.fonts.ready")
        for t in times:
            await pg.evaluate("t=>setT(t)", t)
            await pg.screenshot(path=str(HERE / f"preview_{t}.jpg"), type="jpeg", quality=92)
        await b.close()


asyncio.run(main([float(a) for a in sys.argv[1:]] or [4.4]))
