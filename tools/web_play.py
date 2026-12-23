"""Serve the local pilot on loopback only."""
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from tools.web_build import APP, build, needs_build


def main():
    directory = APP / "build/web"
    if needs_build():
        build()
    handler = partial(SimpleHTTPRequestHandler, directory=str(directory))
    with ThreadingHTTPServer(("127.0.0.1", 8765), handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Open {url}  |  Ctrl+C to stop", flush=True)
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
