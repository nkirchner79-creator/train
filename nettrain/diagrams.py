"""Mermaid diagram render via mmdc, with sha256 cache."""
from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path

from .config import paths


class DiagramError(Exception):
    pass


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _mmdc_path() -> str | None:
    return shutil.which("mmdc")


def render_inline(mmd_text: str, *, fmt: str = "svg") -> Path:
    """Render mermaid text to assets cache. Returns path to rendered file."""
    cache = paths().render_cache_dir
    cache.mkdir(parents=True, exist_ok=True)
    out = cache / f"{_digest(mmd_text)}.{fmt}"
    if out.exists() and out.stat().st_size > 0:
        return out
    mmdc = _mmdc_path()
    if mmdc is None:
        raise DiagramError("mmdc not found in PATH; install @mermaid-js/mermaid-cli")
    src = cache / f"{_digest(mmd_text)}.mmd"
    src.write_text(mmd_text, encoding="utf-8")
    cmd = [mmdc, "-i", str(src), "-o", str(out), "-q"]
    puppet = paths().diagrams_dir / ".puppeteer.json"
    if puppet.exists():
        cmd += ["-p", str(puppet)]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=60)
    except subprocess.CalledProcessError as e:
        raise DiagramError(f"mmdc failed: {e.stderr.decode('utf-8', 'replace')[:500]}")
    except FileNotFoundError as e:
        raise DiagramError(f"mmdc invocation failed: {e}")
    return out


def render(mmd_path: Path, *, fmt: str = "svg") -> Path:
    text = Path(mmd_path).read_text(encoding="utf-8")
    return render_inline(text, fmt=fmt)


def render_all() -> list[Path]:
    rendered = []
    diag_dir = paths().diagrams_dir
    if not diag_dir.exists():
        return rendered
    for f in sorted(diag_dir.glob("*.mmd")):
        try:
            rendered.append(render(f))
        except DiagramError:
            continue
    return rendered
