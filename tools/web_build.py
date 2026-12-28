"""Stage only the files needed by Pygbag. No deployment."""
from hashlib import sha256
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / ".web-pilot" / "wolfeggs"


STAMP = APP.parent / "sources.sha256"


def source_signature():
    digest = sha256()
    for pattern in ("wolfeggs/**/*.py", "assets/*.png", "web/*.py", "web/*.js",
                    "tools/web_*.py", "requirements-web.txt"):
        for path in sorted(ROOT.glob(pattern)):
            digest.update(path.relative_to(ROOT).as_posix().encode())
            digest.update(sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def needs_build():
    from tools.web_icons import ICONS
    directory = APP / "build/web"
    required = ("index.html", "wolfeggs.tar.gz", "audio.js", "audio/version.txt",
                "site.webmanifest", *(name for name, _ in ICONS))
    return (not all((directory / name).is_file() for name in required)
            or not STAMP.is_file() or STAMP.read_text() != source_signature())


def build():
    signature = source_signature()
    APP.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "web/main.py", APP / "main.py")
    shutil.copyfile(ROOT / "web/game_stats.py", APP / "game_stats.py")
    shutil.copyfile(ROOT / "web/touch.py", APP / "touch.py")
    shutil.copyfile(ROOT / "web/browser_services.py", APP / "browser_services.py")
    from tools.web_assets import pack
    pack(APP / "assets")
    for path in (ROOT / "wolfeggs").rglob("*.py"):
        dest = APP / path.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
    subprocess.run([sys.executable, "-m", "pygbag", "--build", "--no_opt",
                    "--title", "Волк в курятнике — Четыре сезона", str(APP)], check=True)
    from tools.web_audio import render
    page = APP / "build/web/index.html"
    from tools import web_icons
    web_icons.render(page.parent)
    render(APP.parent / "audio")
    shutil.copytree(APP.parent / "audio", page.parent / "audio", dirs_exist_ok=True)
    shutil.copyfile(ROOT / "web/audio.js", page.parent / "audio.js")
    html = page.read_text(encoding="utf-8")
    default_icon = '<link rel="icon" type="image/png" href="favicon.png" sizes="16x16">'
    if default_icon not in html:
        raise RuntimeError("Pygbag favicon template changed")
    html = html.replace(default_icon, web_icons.links())
    html = html.replace('lang="en-us"', 'lang="ru"').replace('<script src=', '<meta charset="utf-8"><script src=', 1)
    # Skip the developer terminal and its serial imports in the player.
    html = html.replace('data-os="vtx,snd,gui"', 'data-os="snd,gui"')
    # Pygbag otherwise asks for confirmation even on the title screen.
    html = html.replace("can_close : 0", "can_close : 1")
    warmup = (ROOT / "web/warmup.js").read_text(encoding="utf-8")
    runtime = "https://pygame-web.github.io/cdn/0.9.3/"
    urls = (runtime + "cpython312/main.wasm", runtime + "cpython312/main.data", runtime + "cpythonrc.py")
    hints = "".join(f'<link rel="preload" as="fetch" crossorigin href="{url}">\n' for url in urls)
    html = html.replace("<script src=", hints + f"<script>{warmup}</script>\n<script src=", 1)
    html = html.replace("<body>", '<body><script src="audio.js"></script>')
    # Keep translated text in HTML. Only ASCII identifiers cross the WASM bridge.
    html = html.replace("    # unpack filesystem", '    platform.window.bootPhase("assets")\n    # unpack filesystem')
    html = html.replace("platform.window.infobox.innerText = msg", 'platform.window.bootPhase("click")')
    html = html.replace('platform.window.infobox.innerText = f"installing {pkg}"',
                        'platform.window.bootPhase("engine")')
    html = html.replace("    await shell.source(main", '    platform.window.bootPhase("engine")\n    await shell.source(main')
    html = html.replace("#7f7f7f", "#172644")
    html = html.replace('<body>', """<body>
        <div id="boot" role="status">Загрузка игры…</div>
        <script>
        const phases = {assets: "Загрузка графики…", click: "Нажмите на экран, чтобы начать",
                        engine: "Запуск игры…", scene: "Подготовка сцены…"};
        window.bootPhase = function (key) {
            const box = document.getElementById("boot");
            if (key === "ready") box.hidden = true;
            else if (phases[key]) box.textContent = phases[key];
        };
        </script>""")
    html = html.replace("</head>", """<style>
        body {background: #172644 !important; overflow: hidden;}
        #infobox, #transfer {display: none !important;}
        #boot {position:fixed; top:50%; left:50%; transform:translate(-50%, -50%);
               background:#172644; color:#ffe398; border:2px solid #ffc254; padding:16px 26px;
               font:bold 18px system-ui; text-align:center; pointer-events:none; z-index:9999;}
        #canvas {image-rendering: pixelated;}
    </style></head>""")
    html = html.replace('<meta name="viewport" content="height=device-height, initial-scale=1.0">', '')
    controls = (ROOT / 'web/mobile.js').read_text(encoding='utf-8')
    metrics = (ROOT / 'web/metrika.js').read_text(encoding='utf-8')
    html = html.replace('</body>', f'<script>{controls}</script><script>{metrics}</script></body>')
    assert 'wolfTaps' in html
    # Keep the prefetch and unpack URLs identical across browser cache updates.
    html = html.replace('"wolfeggs.tar.gz"', f'"wolfeggs.tar.gz?v={signature[:12]}"')
    page.write_text(html, encoding="utf-8")
    STAMP.write_text(signature)


if __name__ == "__main__":
    build()
