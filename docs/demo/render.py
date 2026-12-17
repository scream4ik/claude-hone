"""Render scene.html to hone-demo.mp4 (1920x1080, 30 fps, no audio).

Needs: Python 3.9+, `pip install playwright` + `playwright install chromium`, ffmpeg in PATH.
Fonts: Inter (text) and DejaVu Sans Mono (terminal) should be installed; otherwise Chrome falls back to system fonts.
Optional: CHROME_PATH=/path/to/chrome to use an existing Chrome instead of Playwright's Chromium.
"""

import asyncio
import os
import subprocess
import sys
import time
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = (HERE / "scene.html").as_uri()
OUT = HERE / "hone-demo.mp4"
SCENES = HERE / "scenes"
CHROME = os.environ.get("CHROME_PATH")  # None -> Playwright's bundled Chromium
FPS = 30
# Scene lengths in seconds. Keep in sync with `const D=[...]` in scene.html.
D = [5, 4, 6.5, 9, 6, 6, 6.5]
ST = [sum(D[:i]) for i in range(len(D))]


def render_scene(i):
    async def run():
        from playwright.async_api import async_playwright

        SCENES.mkdir(exist_ok=True)
        n = round(D[i] * FPS)
        final, tmp = SCENES / f"s{i + 1}.mp4", SCENES / f"s{i + 1}.tmp.mp4"
        ff = subprocess.Popen(
            [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-f",
                "image2pipe",
                "-framerate",
                str(FPS),
                "-c:v",
                "mjpeg",
                "-i",
                "-",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "20",
                "-pix_fmt",
                "yuv420p",
                "-r",
                str(FPS),
                "-movflags",
                "+faststart",
                str(tmp),
            ],
            stdin=subprocess.PIPE,
        )
        async with async_playwright() as p:
            kw = {"args": ["--no-sandbox"]}
            if CHROME:
                kw["executable_path"] = CHROME
            b = await p.chromium.launch(**kw)
            pg = await b.new_page(viewport={"width": 1920, "height": 1080})
            await pg.goto(PAGE)
            await pg.evaluate("document.fonts.ready")
            for k in range(n):
                await pg.evaluate("t=>setT(t)", ST[i] + k / FPS)  # frame = pure function of time
                ff.stdin.write(await pg.screenshot(type="jpeg", quality=92))
            await b.close()
        ff.stdin.close()
        rc = ff.wait()
        if rc == 0:
            os.replace(tmp, final)
        return i, rc, n

    return asyncio.run(run())


if __name__ == "__main__":
    t0 = time.time()
    with Pool(2) as pool:
        for i, rc, n in pool.imap_unordered(render_scene, sorted(range(len(D)), key=lambda i: -D[i])):
            print(f"scene {i + 1}: rc={rc} frames={n} t={time.time() - t0:.0f}s", flush=True)
    files = [SCENES / f"s{i + 1}.mp4" for i in range(len(D))]
    if not all(f.exists() for f in files):
        sys.exit("some scenes failed")
    lst = SCENES / "list.txt"
    lst.write_text("".join(f"file '{f.name}'\n" for f in files))
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(OUT)],
        check=True,
    )
    print("done:", OUT)
