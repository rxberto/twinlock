"""Run every command the README and the first-five-minutes guide show.

Usage: python scripts/readme_commands.py --wheel dist/twinlock-X.Y.Z-py3-none-any.whl

Each command found in a ```bash block, or in `inline code` that starts like a
command, must match a rule below, or this fails: a new command in the README
cannot go unchecked. Each rule says how the command runs here, from a fresh
folder and a fresh virtual environment, as a reader on a clean machine would:

- `pip install twinlock` and `uvx twinlock` install the wheel built from this
  commit (the same files the release publishes);
- `sudo tcpdump` needs root and real traffic, so the example capture stands in
  for what it would write;
- `twinlock ui` and `twinlock demo` are started without a browser and asked
  for the bank's summary over 127.0.0.1, then stopped.

It prints how long the reader's path took: the phase 9 criterion is under five
minutes from nothing to the example map.
"""

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = [
    ROOT / "README.md",
    ROOT / "README.es.md",
    ROOT / "docs/guide/first-5-minutes.md",
    ROOT / "docs/guide/first-5-minutes.es.md",
]
STARTS = ("twinlock", "uvx ", "uv ", "pip ", "docker ", "git ", "sudo ", "make ", "tcpdump ")
LIMIT_S = 300
CAPTURES = ("my-network.pcap", "mi-red.pcap")
TARGETS = ("my-servers.toml", "mis-servidores.toml")


def commands(doc: Path) -> list[str]:
    text = doc.read_text(encoding="utf-8")
    found: list[str] = []
    for block in re.findall(r"```(?:bash|sh)\n(.*?)```", text, re.S):
        for line in block.splitlines():
            line = re.sub(r"\s+#.*$", "", line).strip()
            if line and not line.startswith("#"):
                found += [part.strip() for part in line.split("&&")]
    for span in re.findall(r"`([^`\n]+)`", text):
        if (span.startswith(STARTS) and " " in span) or span == "twinlock":
            found += [part.strip() for part in span.split("&&")]
    return found


class Reader:
    """A fresh folder and a fresh virtual environment, like a new machine."""

    def __init__(self, wheel: Path, home: Path) -> None:
        self.wheel, self.home = wheel.resolve(), home
        self.venv = home / "venv"
        self.port = 8790
        for name in CAPTURES:
            shutil.copy(ROOT / "examples/office.pcapng", home / name)
        for name in TARGETS:
            shutil.copy(ROOT / "examples/targets.toml", home / name)

    def env(self) -> dict[str, str]:
        env = dict(os.environ)
        env["PATH"] = f"{self.venv / 'bin'}{os.pathsep}{env['PATH']}"
        env.pop("VIRTUAL_ENV", None)
        env["UV_TOOL_DIR"], env["UV_TOOL_BIN_DIR"] = (
            str(self.home / "tools"),
            str(self.home / "tools-bin"),
        )
        return env

    def sh(self, cmd: str, cwd: Path | None = None) -> str:
        # The commands come from this repository's own docs, as a reader would type them.
        done = subprocess.run(  # noqa: S602
            cmd, shell=True, cwd=cwd or self.home, env=self.env(),
            capture_output=True, text=True, timeout=600, check=False,
        )  # fmt: skip
        if done.returncode != 0:
            raise RuntimeError(f"`{cmd}` exited {done.returncode}:\n{done.stdout}\n{done.stderr}")
        return done.stdout

    def install(self, extra: str = "") -> None:
        if not (self.venv / "bin/python").exists():
            self.sh(f"{sys.executable} -m venv {self.venv}")
        self.sh(f"{self.venv}/bin/pip install -q '{self.wheel}{extra}'")

    def uvx_demo(self) -> None:
        """`uvx twinlock demo`, through uvx itself, from this commit's wheel."""
        uvx = shutil.which("uvx")
        if uvx is None:
            raise RuntimeError("uvx is not installed")
        self.serve("demo", want_machines=True, program=[uvx, "--from", str(self.wheel), "twinlock"])

    def demo(self) -> None:
        self.install()
        self.serve("demo", want_machines=True)

    def serve(self, args: str, want_machines: bool, program: list[str] | None = None) -> None:
        """Start the interface without a browser, read the summary, stop it."""
        self.port += 1
        cmd = [*(program or [str(self.venv / "bin/twinlock")]), *args.split(), "--no-browser"]
        cmd += ["--port", str(self.port)]
        proc = subprocess.Popen(cmd, cwd=self.home, env=self.env(), stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)  # fmt: skip
        try:
            deadline = time.monotonic() + 60
            while True:
                try:
                    url = f"http://127.0.0.1:{self.port}/api/v1/summary"
                    with urllib.request.urlopen(url, timeout=5) as answer:
                        summary = json.load(answer)
                    page_url = f"http://127.0.0.1:{self.port}/"
                    with urllib.request.urlopen(page_url, timeout=5) as page:
                        if b"<html" not in page.read().lower():
                            raise RuntimeError(f"{args}: the interface is not served")
                    break
                except OSError:
                    if proc.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError(
                            f"{args} did not start:\n{proc.stdout.read() if proc.stdout else ''}"
                        ) from None
                    time.sleep(0.5)
            if want_machines and not summary.get("machines_active"):
                raise RuntimeError(f"{args}: the summary shows no machines: {summary}")
        finally:
            proc.send_signal(signal.SIGINT)
            proc.wait(timeout=30)


Rule = tuple[str, str, Callable[[Reader, str], None]]

RULES: list[Rule] = [
    (r"pip install twinlock", "installs this commit's wheel", lambda r, c: r.install()),
    (
        r"uv tool install twinlock",
        "installs this commit's wheel as a uv tool",
        lambda r, c: print(
            r.sh(f"uv tool install -q '{r.wheel}' && {r.home}/tools-bin/twinlock --version"), end=""
        ),
    ),
    (
        r"pip install 'twinlock\[agent\]'",
        "installs this commit's wheel with the agent extra",
        lambda r, c: r.install("[agent]"),
    ),
    (
        r"uvx twinlock demo",
        "through uvx, from this commit's wheel; the bank's summary must show machines",
        lambda r, c: r.uvx_demo(),
    ),
    (
        r"twinlock demo",
        "started without a browser; the bank's summary must show machines",
        lambda r, c: r.demo(),
    ),
    (
        r"twinlock ui",
        "started without a browser on the twin just imported",
        lambda r, c: r.serve("ui", want_machines=True),
    ),
    (
        r"sudo tcpdump -i en0 -w (my-network|mi-red)\.pcap .*",
        "needs root and live traffic: the example capture stands in",
        lambda r, c: None,
    ),
    (
        r"tcpdump -D",
        "lists the machine's interfaces: needs root on some systems",
        lambda r, c: None,
    ),
    (r"twinlock probe", "named in the text; the guide runs it in full", lambda r, c: None),
    (
        r"twinlock (--help|scan|report|cbom|twin import|simulate|plan)\b.*"
        r"|twinlock probe --targets \S+ --dry-run",
        "runs as written",
        lambda r, c: print(r.sh(c)[-300:], end=""),
    ),
    (
        r"docker run --rm -v \"\$PWD:/data\" ghcr.io/rxberto/twinlock"
        r" scan (my-network|mi-red)\.pcap",
        "runs in the release workflow against the image it builds",
        lambda r, c: None,
    ),
    (
        r"git clone https://github.com/rxberto/twinlock.git|cd twinlock",
        "CI is already a clone of the repository",
        lambda r, c: None,
    ),
    (
        r"make setup|make demo",
        "runs in the repository",
        lambda r, c: print(r.sh(c, ROOT)[-300:], end=""),
    ),
]


def rule_for(command: str) -> Rule:
    for rule in RULES:
        if re.fullmatch(rule[0], command):
            return rule
    raise SystemExit(
        f"No rule runs this command from the docs: {command!r}. Add one to {__file__}."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--wheel", type=Path, required=True)
    args = parser.parse_args()
    found = [(doc, c) for doc in DOCS for c in commands(doc)]
    for _, command in found:
        rule_for(command)  # every command is covered before anything runs
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="twinlock-readme-") as home:
        reader = Reader(args.wheel, Path(home))
        seen: set[str] = set()
        for doc, command in found:
            if command in seen:
                continue
            seen.add(command)
            _, how, run = rule_for(command)
            print(f"$ {command}    [{doc.relative_to(ROOT)}: {how}]", flush=True)
            run(reader, command)
    took = time.monotonic() - start
    print(f"\n{len(seen)} commands from {len(DOCS)} documents, {took:.0f} s.")
    if took > LIMIT_S:  # phase 9: a clean machine reaches the example map in under five minutes
        print(f"Longer than {LIMIT_S} s: a reader following the README would wait too long.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
