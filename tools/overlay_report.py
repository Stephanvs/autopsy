"""Test presentation modules in a disposable, verified CLI export."""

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


def anchor(source, name):
    """Read an insertion boundary from the requested build revision."""
    prefix = f'priv const REPORT_{name}: str = r#"'
    value, end, _ = source.partition(prefix)[2].partition('"#')
    if source.count(prefix) != 1 or not end or not value.strip():
        raise OverlayError(f"Cannot identify a unique REPORT_{name} literal in --overlay-base")
    return value


def replace_literals(fixture, page, replacements, additions=(), anchors=None):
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
    if additions:
        if not anchors:
            raise OverlayError("New modules require the build's layout and startup anchors")
        body, end = anchors
        startup, close, _ = end.partition("</script>")
        at = js_end - len(startup)
        if (not body.startswith("</style>") or not page.startswith(body, css_end) or
                not close or not startup.strip() or at < ranges["JS"][0] or
                not page.endswith(end) or page.find(startup, ranges["JS"][0], js_end) != at or
                any(stop > at for _, stop, _ in edits)):
            raise OverlayError(f"{fixture} does not match the layout and startup in --overlay-base")
        for kind, position in (("CSS", css_end), ("JS", at)):
            lo, hi = ranges[kind]
            blocks = [parts[kind] for _, parts in additions]
            for i, (name, _) in enumerate(additions):
                literal = blocks[i].strip()
                if (page.find(literal, lo, hi) >= 0 or
                        any(literal in other for j, other in enumerate(blocks) if i != j) or
                        any(literal in after for _, section, _, after in replacements if section == kind)):
                    raise OverlayError(f"{fixture} already includes the new {name} {kind} literal")
            edits.append((position, position, "".join(blocks)))
    right = len(page)
    for start, end, text in sorted(edits, reverse=True):
        if end > right:
            raise OverlayError(f"Overlapping overlay literals in {fixture}")
        page = page[:start] + text + page[end:]
        right = start
    return page


def prepare_overlay(root, names, revision, new_names=()):
    def git(*args):
        try:
            data = subprocess.check_output(["git", *args], cwd=root, stderr=subprocess.PIPE, timeout=15)
            return data.decode("utf-8")
        except (OSError, UnicodeError, subprocess.SubprocessError) as error:
            raise OverlayError(f"Cannot read {args[-1]} from Git. Check --overlay-base and module names.") from error

    requested = [*names, *new_names]
    if len(set(requested)) != len(requested):
        raise OverlayError("Specify each module only once across --overlay and --overlay-new")
    commit = git("rev-parse", "--verify", "--end-of-options", revision + "^{commit}").strip()
    directory = Path("core/requests/report")
    replacements, additions, anchors = [], [], None
    existing = set()
    if new_names:
        existing = set(git("ls-tree", "--name-only", commit, "--", directory.as_posix() + "/").splitlines())
        anchors = tuple(anchor(git("cat-file", "blob", f"{commit}:{directory.as_posix()}/{file}.blood"), key)
                        for file, key in (("layout", "BODY"), ("browser", "END")))
    for name in requested:
        if not re.fullmatch(r"[a-z][a-z0-9-]*", name):
            raise OverlayError(f"Invalid report module {name!r}")
        module = name.replace("-", "_")
        path = directory / (module + ".blood")
        try:
            new = literals(module, (root / path).read_bytes().decode("utf-8"))
        except (OSError, UnicodeError) as error:
            raise OverlayError(f"Cannot read {path} as UTF-8") from error
        if name in new_names:
            if path.as_posix() in existing:
                raise OverlayError(f"{path} exists in {commit[:12]}. Use --overlay {name} for edits.")
            additions.append((name, new))
            continue
        old = literals(module, git("cat-file", "blob", f"{commit}:{path.as_posix()}"))
        if old == new:
            raise OverlayError(f"{path} has no presentation changes since {commit[:12]}")
        for kind in old:
            replacements.append((name, kind, old[kind], new[kind]))
    print(f"Testing local report edits over {commit[:12]} ({', '.join(requested)})", flush=True)
    return lambda fixture, page: replace_literals(fixture, page, replacements, additions, anchors)
