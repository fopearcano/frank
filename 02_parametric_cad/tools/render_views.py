"""
Shaded PNG renders of output/frank_layout.glb (three.js in headless Chromium).

Requirements: Node.js with the `playwright` package and its Chromium (pre-installed in the
cloud container). three.js r160 is downloaded once into tools/vendor/ (git-ignored).

Usage (from the repository root):
  .venv/bin/python 02_parametric_cad/tools/render_views.py
"""
from __future__ import annotations

import functools
import http.server
import pathlib
import shutil
import subprocess
import tempfile
import threading
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / "output"
VENDOR = HERE / "vendor"
THREE = "https://cdn.jsdelivr.net/npm/three@0.160.0/"
FILES = {"three.module.js": "build/three.module.js",
         "jsm/loaders/GLTFLoader.js": "examples/jsm/loaders/GLTFLoader.js",
         "jsm/utils/BufferGeometryUtils.js": "examples/jsm/utils/BufferGeometryUtils.js"}

VIEWS = [   # hide / ghost match glTF node names (part labels and sub-assembly names)
    ("shaded_iso", "view=iso:1.9&ghost=guards,wheel_housings,BG-"
                   "&title=FRANK%20-%20machine%20model%20(guards%20transparent)"),
    ("head_closeup", "view=head:4.2&target=0.1,0.7,0&hide=guards,electrical,handling"
                     "&ghost=wheel_housings,BG-&title=Cutting%20head%20-%20tunnel%20removed"),
    ("side_left", "view=side:1.7&hide=electrical&ghost=guards,wheel_housings,BG-"
                  "&title=Side%20view%20from%20the%20left"),
    ("outfeed_iso", "view=iso_out:1.9&ghost=guards,wheel_housings,BG-&title=View%20from%20the%20outfeed"),
    ("trip_flap_infeed", "view=front:6&target=-1.0,1.05,0&hide=handling,electrical"
                         "&title=Infeed%20tunnel%20with%20trip%20flap%20(SF-04)"),
    ("tensioner_closeup", "view=iso_out:7&target=0.2,0.45,-1.35&hide=handling&ghost=wheel_housings,guards"
                          "&title=Blade%20tensioner%20(idler%20side)"),
]


def main() -> int:
    for rel, src in FILES.items():
        dst = VENDOR / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            urllib.request.urlretrieve(THREE + src, dst)
    with tempfile.TemporaryDirectory() as tmp:
        web = pathlib.Path(tmp)
        shutil.copytree(VENDOR, web, dirs_exist_ok=True)
        shutil.copy(HERE / "render.html", web / "render.html")
        shutil.copy(OUT / "frank_layout.glb", web / "model.glb")
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass
        handler = functools.partial(Quiet, directory=str(web))
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        renders = OUT / "renders"
        renders.mkdir(exist_ok=True)
        env = {**__import__("os").environ, "RENDER_PORT": str(srv.server_address[1])}
        subprocess.run(["node", str(HERE / "render_glb.js"), str(renders),
                        *[f"{n}|{q}" for n, q in VIEWS]], check=True, env=env)
        srv.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
