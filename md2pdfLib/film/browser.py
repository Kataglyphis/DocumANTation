"""Render a flight over the city in a hidden Chrome, which has the graphics card this needs."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from collections.abc import Mapping, Sequence
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from md2pdfLib.film.artcraft import FONTS_VARIABLE, ArtCraftError
from md2pdfLib.presentation.pptx.pptx_common import brand_tokens

if TYPE_CHECKING:
    from md2pdfLib.film.city import Flight

BROWSER_VARIABLE = "CHROME_EXECUTABLE"
_NAMES = ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge")
_WINDOWS = Path("Google/Chrome/Application/chrome.exe")
WEB = Path(__file__).parent / "web"
# Pages side by side; one leaves the graphics card idle while its pictures are packed.
PAGES = 3
# The first picture waits for the drawings, each further one takes well under a second.
FIRST_SECONDS, FRAME_SECONDS = 120, 4
_FRAME_RE = re.compile(r"/frame/(\d{4,6})")
_PERSON_RE = re.compile(r"/person/(\d{4,6})")
_KINDS = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json",
    ".svg": "image/svg+xml",
}


def chrome() -> str:
    """The Chrome that ``CHROME_EXECUTABLE`` names, or the installed one."""
    if named := os.environ.get(BROWSER_VARIABLE):
        if found := shutil.which(named):
            return found
        raise ArtCraftError(f"{BROWSER_VARIABLE} names no program: {named}")
    for name in _NAMES:
        if found := shutil.which(name):
            return found
    for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        path = Path(os.environ.get(variable, "")) / _WINDOWS
        if os.environ.get(variable) and path.is_file():
            return str(path)
    raise ArtCraftError(f"no Chrome: install it, or name it in {BROWSER_VARIABLE}")


def brand_font() -> Path:
    """The bold TTF file of the brand font, for the names on the board."""
    name = brand_tokens()["fonts"]["main"]
    folders = [os.environ.get(FONTS_VARIABLE), "C:/Windows/Fonts", "/usr/share/fonts"]
    if local := os.environ.get("LOCALAPPDATA"):
        folders.append(f"{local}/Microsoft/Windows/Fonts")
    for folder in filter(None, folders):
        if found := next(iter(sorted(Path(folder).rglob(f"{name}-Bold.ttf"))), None):
            return found
    raise ArtCraftError(f"no {name}-Bold.ttf: name a folder that has it in {FONTS_VARIABLE}")


class _Studio(ThreadingHTTPServer):
    """Serves one flight to the pages on this machine only, and takes their pictures."""

    daemon_threads = True

    def __init__(self, files: Mapping[str, bytes], person: Path | None, out: Path, pages: int):
        super().__init__(("127.0.0.1", 0), _Handler)
        self.files, self.person, self.out = files, person, out
        self.waiting, self.errors = pages, list[str]()
        self.changed = threading.Condition()

    def over(self, error: str) -> None:
        """One page is done, or has failed with *error*."""
        with self.changed:
            self.waiting -= 1
            if error:
                self.errors.append(error)
            self.changed.notify_all()


class _Handler(BaseHTTPRequestHandler):
    @property
    def studio(self) -> _Studio:
        """The server of this request, which is always a studio."""
        assert isinstance(self.server, _Studio)
        return self.server

    def do_GET(self) -> None:
        """Send one of the page's files, a drawing, or a frame of the person."""
        path = urlsplit(self.path).path
        if path in self.studio.files:
            kind = _KINDS.get(Path(path).suffix, "text/plain")
            return self._send(200, self.studio.files[path], kind)
        if (found := _PERSON_RE.fullmatch(path)) and self.studio.person:
            picture = self.studio.person / f"{found[1]}.webp"
            if picture.is_file():
                return self._send(200, picture.read_bytes(), "image/webp")
        return self._send(404, b"", "text/plain")

    def do_POST(self) -> None:
        """Take a finished frame, or a page's last word."""
        data = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if found := _FRAME_RE.fullmatch(self.path):
            (self.studio.out / f"{found[1]}.jpg").write_bytes(data)
        elif self.path == "/over":
            self.studio.over(data.decode("utf-8", "replace"))
        else:
            return self._send(404, b"", "text/plain")
        return self._send(204, b"", "text/plain")

    def _send(self, status: int, data: bytes, kind: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: object) -> None:
        """Say nothing about single pictures."""


def _files(flight: Flight, frames: Sequence[int], quality: int) -> dict[str, bytes]:
    scene = flight.scene() | {"frames": list(frames), "quality": quality}
    files = {f"/{path.name}": path.read_bytes() for path in WEB.iterdir() if path.is_file()}
    files["/scene.json"] = json.dumps(scene).encode("utf-8")
    for name, sheet in flight.city.sheets(brand_font()).items():
        files[f"/{name}.svg"] = sheet.encode("utf-8")
    return files


def render(flight: Flight, out: Path, frames: Sequence[int], *, quality: int = 24) -> Path:
    """Render the numbered *frames* of *flight* as JPEG pictures into the folder *out*."""
    program = chrome()
    person = flight.speaker.frames if flight.speaker else None
    if person and not person.is_dir():
        raise ArtCraftError(f"no frames of the speaker in {person}")
    out.mkdir(parents=True, exist_ok=True)
    # A picture of an earlier render would hide one that is lost now.
    for frame in frames:
        (out / f"{frame:04d}.jpg").unlink(missing_ok=True)
    pages = min(PAGES, len(frames))
    with (
        _Studio(_files(flight, frames, quality), person, out, pages) as studio,
        tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profiles,
    ):
        threading.Thread(target=studio.serve_forever, daemon=True).start()
        running = [
            _open(program, Path(profiles) / str(page), f"{studio.server_port}", page, pages)
            for page in range(pages)
        ]
        try:
            _wait(studio, running, FIRST_SECONDS + FRAME_SECONDS * len(frames))
        finally:
            for page in running:
                page.terminate()
            for page in running:
                page.wait(20)
            studio.shutdown()
    if missing := [frame for frame in frames if not (out / f"{frame:04d}.jpg").is_file()]:
        raise ArtCraftError(f"{len(missing)} pictures are missing, the first is {missing[0]}")
    return out


def _open(program: str, profile: Path, port: str, page: int, pages: int) -> subprocess.Popen:
    url = f"http://127.0.0.1:{port}/city.html?page={page}&pages={pages}"
    options = ["--headless=new", "--no-first-run", "--disable-background-timer-throttling"]
    if os.name == "nt":
        # The default backend of a hidden Chrome may draw without the graphics card.
        options.append("--use-angle=d3d11")
    return subprocess.Popen(
        [program, *options, f"--user-data-dir={profile}", url],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _wait(studio: _Studio, running: Sequence[subprocess.Popen], seconds: float) -> None:
    """Wait until every page is done; a page that failed or closed ends the wait."""

    def finished() -> bool:
        closed = any(page.poll() is not None for page in running)
        return studio.waiting <= 0 or bool(studio.errors) or closed

    with studio.changed:
        left = seconds
        while not finished():
            if left <= 0:
                raise ArtCraftError(f"Chrome did not finish within {seconds:.0f} s")
            studio.changed.wait(1)
            left -= 1
        if studio.errors:
            raise ArtCraftError(f"the page failed: {studio.errors[0][:600]}")
        if studio.waiting > 0:
            raise ArtCraftError("Chrome closed before its pictures were done")
