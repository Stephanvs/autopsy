"""Replace existing report presentation modules in a disposable, verified CLI export."""

from pathlib import Path
import re
import subprocess


class OverlayError(ValueError):
    pass


def literals(module, source):
    """Accept only a pair of raw literals. Changes to Blood code need a rebuild."""
    namespace, separator, rest = source.strip().partition("\n")
    if not separator or namespace.strip() != "namespace gutted":
        raise OverlayError(f"Unexpected namespace in {module}.blood")
    parts = {}
    for kind in ("CSS", "JS"):
        constant = f"REPORT_{module.upper()}_{kind}"
        prefix = f'priv const {constant}: str = r#"'
        rest = rest.lstrip()
        if not rest.startswith(prefix):
            raise OverlayError(f"Expected a raw {constant} literal in {module}.blood. Rebuild the CLI.")
        value, end, rest = rest[len(prefix):].partition('"#')
        if not end or not value.strip() or re.search(r"</(?:script|style|body)\b", value, re.I):
            raise OverlayError(f"Invalid or unsafe {constant} literal in {module}.blood")
        parts[kind] = value
    if rest.strip():
        raise OverlayError(f"Extra code in {module}.blood requires a rebuild")
    return parts


def replace_literals(fixture, page, replacements):
    """Verify all locations in the original before changing any offsets."""
    # A separate application/json element precedes the single runtime script.
    markers = ("<style>", "</style>", '<script id="data" type="application/json">', "</script>", "<script>")
    positions = [page.find(marker) for marker in markers] + [page.rfind("</script>")]
    if (positions != sorted(positions) or
            any(page.count(marker) != (2 if marker == "</script>" else 1) for marker in markers)):
        raise OverlayError(f"{fixture} has unexpected report boundaries")
    css, css_end, _, _, js, js_end = positions
    ranges = {"CSS": (css + len("<style>"), css_end), "JS": (js + len("<script>"), js_end)}
    edits = []
    for module, kind, before, after in replacements:
        lo, hi = ranges[kind]
        start = page.find(before, lo, hi)
        if start < 0 or page.find(before, start+1, hi) >= 0:
            raise OverlayError(f"{fixture} needs exactly one matching {module} {kind} literal. "
                               "Check the selected probes and --overlay-base, or rebuild the CLI.")
        if before != after and before in after and page.find(after, lo, hi) >= 0:
            raise OverlayError(f"{fixture} already contains the local {module} {kind} literal")
        edits.append((start, start+len(before), after))
    right = len(page)
    for start, end, text in sorted(edits, reverse=True):
        if end > right:
            raise OverlayError(f"Overlapping overlay literals in {fixture}")
        page = page[:start] + text + page[end:]
        right = start
    return page


def prepare_overlay(root, names, revision):
    def git(*args):
        try:
            data = subprocess.check_output(["git", *args], cwd=root, stderr=subprocess.PIPE, timeout=15)
            return data.decode("utf-8")
        except (OSError, UnicodeError, subprocess.SubprocessError) as error:
            raise OverlayError(f"Cannot read {args[-1]} from Git. Check --overlay-base and rebuild for new modules.") from error

    if len(set(names)) != len(names):
        raise OverlayError("Specify each --overlay module only once")
    commit = git("rev-parse", "--verify", "--end-of-options", revision + "^{commit}").strip()
    replacements = []
    for name in names:
        if not re.fullmatch(r"[a-z][a-z0-9-]*", name):
            raise OverlayError(f"Invalid report module {name!r}")
        module = name.replace("-", "_")
        path = Path("core/requests/report") / (module + ".blood")
        old = literals(module, git("cat-file", "blob", f"{commit}:{path.as_posix()}"))
        try:
            new = literals(module, (root / path).read_bytes().decode("utf-8"))
        except (OSError, UnicodeError) as error:
            raise OverlayError(f"Cannot read {path} as UTF-8") from error
        if old == new:
            raise OverlayError(f"{path} has no presentation changes since {commit[:12]}")
        for kind in old:
            replacements.append((name, kind, old[kind], new[kind]))
    print(f"Testing local report edits over {commit[:12]} ({', '.join(names)})", flush=True)
    return lambda fixture, page: replace_literals(fixture, page, replacements)
