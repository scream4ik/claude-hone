# hone demo video: sources

The video is an HTML page whose every frame is a pure function of time (`setT(t)` in `scene.html`).
`render.py` screenshots it 30 times per second with headless Chrome and encodes with ffmpeg.

## Files
- `scene.html`  all scenes, text, styles and animation timing (single file, no assets)
- `render.py`   renders the 7 scenes to `scenes/s1..s7.mp4`, then joins them into `hone-demo.mp4`
- `preview.py`  screenshots chosen moments (seconds) as JPEG, for checking edits fast

## Run
    pip install playwright && playwright install chromium     # once
    # ffmpeg must be in PATH. To use your own Chrome: export CHROME_PATH=/path/to/chrome
    python preview.py 4.4 15 29.7        # check frames
    python render.py                     # about 1-2 min, writes hone-demo.mp4

git ignores the video. To publish a new one, drag `hone-demo.mp4` into a GitHub issue or pull request comment, and
put the `https://github.com/user-attachments/assets/...` link it gives in place of the old one in the repository's
README.

## Where to change things
- Text: the HTML at the top of `scene.html` (sections `#s1` ... `#s7`).
- Numbers on the stats slide: section `#s5`; the count-up targets are in `function s5` (`7*...`, `34*...`).
- Timing inside a scene: the `show(el, t, start, duration)` calls in `function s1` ... `s7`.
- Scene lengths: `const D=[5,4,6.5,9,6,6,6.5]` in `scene.html` AND `D = [...]` in `render.py` (keep equal).
- Colors: CSS variables at the top of `scene.html` (`--accent` amber, `--mint`, `--bg`).
- Fonts: Inter for text, DejaVu Sans Mono for the terminal (set in the CSS).
- Re-render only one scene: in `render.py` call `render_scene(i)` for that index, then run the concat step again.
