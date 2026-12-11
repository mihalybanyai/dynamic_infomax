"""Check the repo against the consistency rules in ../SKILL.md.

Run from the repo root:  uv run python skills/check-consistency/scripts/check_repo.py
Add --spec-close at a spec's close to run the S rules as well. Prints one line per rule
(PASS / FAIL, with the offending items) and exits 1 on any FAIL.
Items matching EXCEPTIONS are listed with their reason but do not fail. Standard library
only; a run takes about a second. Rule IDs match SKILL.md; a rule marked manual there
has no check here.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SKILLS = ROOT / "skills"
LINKS = ROOT / ".claude" / "skills"

# Top-level names a backticked path may start with to count as a repo path (C3).
TOP = (
    "AGENTS.md README.md GLOSSARY.md pyproject.toml uv.lock .gitignore .claude/ skills/ "
    "specs/ src/ tests/ experiments/ notes/ meta/ docs/ diagrams/ tutorials/ literature/ "
    "resources/ empirics/ writing/"
).split()
# Items that do not fail their rule: rule ID -> (regex on the item, reason). Two kinds
# (SKILL.md, "Exceptions"): artefacts older than the convention, which are not backfilled,
# and findings recorded in specs/known-issues.md, which wait until a spec builds on them.
EXCEPTIONS: dict[str, list[tuple[str, str]]] = {
    "C5": [
        (r"^00[01]-", "specs 000 and 001 predate the linked status table and §0.1; not backfilled"),
    ],
    "C3": [
        (r"^skills/manage-randomness/SKILL\.md:\d+: path src/infomax/provenance\.py ", "KI-002-1"),
    ],
    "C6": [
        (r"^src/infomax/prior\.py:", "KI-000-1"),
        (r"^src/infomax/quadrature\.py:", "KI-002-2"),
    ],
    "C7": [
        (r"^experiments/000-static-fig1/",
         "early experiment (2026-05-19), run three days after the PLAN.md rule; not backfilled"),
    ],
    "C12": [
        (r'^tests/spec002_common\.py:\d+: with np\.errstate\(divide="ignore"\):', "KI-002-3"),
    ],
}
# Marks of a template or pattern rather than a real path.
TEMPLATE = re.compile(r"NNN|<|>|\*|\{|…|\.\.\.|XX|YYYY")


def tracked() -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True)
    return out.stdout.split("\n")[:-1]


def strip_fences(text: str) -> list[tuple[int, str]]:
    """The (line number, line) pairs outside fenced code blocks."""
    res, fence = [], False
    for i, ln in enumerate(text.splitlines(), 1):
        if ln.lstrip().startswith(("```", "~~~")):
            fence = not fence
            continue
        if not fence:
            res.append((i, ln))
    return res


def slugs(path: Path) -> set[str]:
    """GitHub-style heading anchors of a markdown file."""
    seen: dict[str, int] = {}
    out = set()
    for _, ln in strip_fences(path.read_text()):
        m = re.match(r"#{1,6}\s+(.*?)\s*#*\s*$", ln)
        if not m:
            continue
        s = re.sub(r"[^\w\- ]", "", m.group(1).lower()).replace(" ", "-")
        n = seen.get(s, 0)
        seen[s] = n + 1
        out.add(s if n == 0 else f"{s}-{n}")
    return out


def live_documents() -> list[tuple[Path, str]]:
    """The documents whose paths must resolve (C3), with the text to check.

    Records (specs, red-team reports, handoffs, codegen logs, resolved workflow issues)
    keep the paths they were written with.
    """
    files = [ROOT / "AGENTS.md", ROOT / "README.md", ROOT / "GLOSSARY.md",
             ROOT / "notes" / "README.md", ROOT / "meta" / "workflow-overview.md"]
    files += sorted(SKILLS.rglob("*.md")) + sorted((ROOT / "tutorials").rglob("*.md"))
    files += sorted((ROOT / "docs").glob("*/README.md"))
    docs = [(f, f.read_text()) for f in files if f.exists()]
    wi = (ROOT / "meta" / "workflow-issues.md").read_text()
    docs.append((ROOT / "meta" / "workflow-issues.md", wi.split("## Resolved")[0]))
    return docs


def c1_skill_links() -> list[str]:
    bad = []
    for d in sorted(p for p in SKILLS.iterdir() if (p / "SKILL.md").exists()):
        link = LINKS / d.name
        if not link.is_symlink():
            bad.append(f".claude/skills/{d.name}: missing")
        elif Path(link.readlink()) != Path("../../skills") / d.name:
            bad.append(f".claude/skills/{d.name}: points to {link.readlink()}")
    for link in sorted(LINKS.iterdir()) if LINKS.exists() else []:
        if not (link.is_symlink() and (link / "SKILL.md").exists()):
            bad.append(f".claude/skills/{link.name}: not a link to a skill")
    return bad


def c2_skill_format() -> list[str]:
    bad = []
    index = (SKILLS / "README.md").read_text()
    for d in sorted(p for p in SKILLS.iterdir() if p.is_dir()):
        f = d / "SKILL.md"
        if not f.exists():
            bad.append(f"skills/{d.name}/: no SKILL.md")
            continue
        text = f.read_text()
        m = re.match(r"---\n(.*?)\n---\n", text, re.S)
        if not m:
            bad.append(f"skills/{d.name}/SKILL.md: no frontmatter")
            continue
        fm = m.group(1)
        name = re.search(r"^name:\s*(.+)$", fm, re.M)
        if not name or name.group(1).strip() != d.name:
            bad.append(f"skills/{d.name}/SKILL.md: name is not '{d.name}'")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", d.name) or len(d.name) > 64:
            bad.append(f"skills/{d.name}/: folder name breaks the standard")
        desc = re.search(r"^description:\s*(>-?|\|-?)?\s*\n?((?:\s.*\n?|.*\n?)*?)(?=^\S|\Z)",
                         fm + "\n", re.M)
        words = " ".join(desc.group(2).split()) if desc else ""
        if not words:
            bad.append(f"skills/{d.name}/SKILL.md: no description")
        elif len(words) > 1024:
            bad.append(f"skills/{d.name}/SKILL.md: description is {len(words)} characters")
        if text.count("\n") >= 500:
            bad.append(f"skills/{d.name}/SKILL.md: {text.count(chr(10))} lines (limit 500)")
        if f"`{d.name}/`" not in index:
            bad.append(f"skills/README.md: does not list {d.name}/")
    return bad


def c3_live_paths() -> list[str]:
    bad = []
    for f, text in live_documents():
        rel = f.relative_to(ROOT)
        # Open workflow issues name files they propose or that are gone, on purpose:
        # only their links must resolve.
        paths_too = rel != Path("meta/workflow-issues.md")
        for n, ln in strip_fences(text):
            for target in re.findall(r"\]\(([^)\s]+)\)", re.sub(r"`[^`]*`", "", ln)):
                if re.match(r"[a-z]+:", target) or TEMPLATE.search(target):
                    continue
                path, _, anchor = target.partition("#")
                dest = (f.parent / path).resolve() if path else f
                if not dest.exists():
                    bad.append(f"{rel}:{n}: link to missing {target}")
                elif anchor and dest.suffix == ".md" and anchor not in slugs(dest):
                    bad.append(f"{rel}:{n}: no heading #{anchor} in {dest.relative_to(ROOT)}")
            # Backticked paths, and bare ones with a file extension (README's to-do lists).
            bare = re.findall(r"(?<![\w`(/.\[])((?:[\w.-]+/)+[\w.-]+\.[a-z]{1,4})\b",
                              re.sub(r"`[^`]*`|\]\([^)]*\)", "", ln))
            for p in (re.findall(r"`([^`\s]+)`", ln) + bare) if paths_too else []:
                p = p.split("::")[0].rstrip(".,;:")
                if not p.startswith(tuple(TOP)) or TEMPLATE.search(p):
                    continue
                if not (ROOT / p.split("#")[0]).exists():
                    bad.append(f"{rel}:{n}: path {p} does not exist")
    return bad


def c4_lockfile() -> list[str]:
    out = subprocess.run(["uv", "lock", "--check", "--offline"], cwd=ROOT,
                         capture_output=True, text=True)
    return [] if out.returncode == 0 else [out.stderr.strip().splitlines()[-1]]


def c5_spec_structure() -> list[str]:
    bad = []
    allowed = {"draft", "reviewed", "needs-revision", "n/a"}
    for f in sorted((ROOT / "specs").glob("[0-9][0-9][0-9]-*.md")):
        if "redteam" in f.name:
            continue
        text, anchors = f.read_text(), slugs(f)
        rows = re.findall(r"^\| \[[^\]]+\]\(#([^)]+)\) \| ([^|]+)\|", text, re.M)
        if not rows:
            bad.append(f"{f.name}: no status table")
        for anchor, status in rows:
            if anchor not in anchors:
                bad.append(f"{f.name}: status row #{anchor} has no heading")
            if status.strip() not in allowed:
                bad.append(f"{f.name}: status '{status.strip()}' for #{anchor}")
        if "### 0.1 Human summary" not in text:
            bad.append(f"{f.name}: no '### 0.1 Human summary'")
    return bad


def c6_tests_per_module() -> list[str]:
    tests = " ".join(p.read_text() for p in (ROOT / "tests").glob("*.py"))
    imported = set(re.findall(r"(?:from|import) infomax\.(\w+)", tests))
    for names in re.findall(r"from infomax import ([\w, ]+)", tests):
        imported |= {n.strip() for n in names.split(",")}
    mods = sorted(p.stem for p in (ROOT / "src" / "infomax").glob("*.py") if p.stem != "__init__")
    return [f"src/infomax/{m}.py: no test file imports it" for m in mods if m not in imported]


def c7_experiment_plans() -> list[str]:
    return [f"{d.relative_to(ROOT)}/: no PLAN.md"
            for d in sorted((ROOT / "experiments").glob("[0-9][0-9][0-9]-*/"))
            if not (d / "PLAN.md").exists()]


def c8_diagram_sources() -> list[str]:
    files = {p for p in tracked() if p.startswith("diagrams/")}
    bad = [f"{p}: no rendered .svg" for p in sorted(files)
           if p.endswith(".py") and p[:-3] + ".svg" not in files]
    bad += [f"{p}: no source .py" for p in sorted(files)
            if p.endswith(".svg") and p[:-4] + ".py" not in files]
    return bad


def c9_notes_map() -> list[str]:
    notes = ROOT / "notes"
    index = (notes / "README.md").read_text()
    entries = sorted(p for p in notes.iterdir() if p.name != "README.md" and not p.name.startswith("."))
    return [f"notes/{p.name}: not in notes/README.md" for p in entries
            if p.name not in index and p.stem not in index]


def c10_uv_only() -> list[str]:
    bad = []
    code = [p for d in ("src", "tests", "experiments", "diagrams")
            for p in sorted((ROOT / d).rglob("*.py"))]
    for f, text in live_documents() + [(p, p.read_text()) for p in code]:
        if f.name == "tutorial-uv.md":  # explains what uv replaces
            continue
        for n, ln in enumerate(text.splitlines(), 1):
            negated = re.search(r"\b(never|no|not|without)\W+pip install", ln, re.I)
            if re.search(r"\bpip install\b", ln) and not negated:
                bad.append(f"{f.relative_to(ROOT)}:{n}: pip install")
    return bad


def c11_never_committed() -> list[str]:
    pat = re.compile(r"(^|/)(__pycache__|output|\.venv)/|\.py[cod]$|^transcripts/|"
                     r"settings\.local\.json$|(^|/)\.env|\.(key|pem)$")
    return [f"{p}: tracked" for p in tracked() if pat.search(p)]


def c12_suppressions() -> list[str]:
    pat = re.compile(r"errstate\([^)]*ignore|(filterwarnings|simplefilter)\(\s*['\"]ignore|"
                     r"except\s*:|except\s+(Base)?Exception\s*:\s*(pass)?\s*$")
    bad = []
    for d in ("src", "tests", "experiments"):
        for f in sorted((ROOT / d).rglob("*.py")):
            lines = f.read_text().splitlines()
            for i, ln in enumerate(lines):
                if pat.search(ln):
                    near = lines[max(0, i - 3): i + 2]
                    if not any("#" in x for x in near):
                        bad.append(f"{f.relative_to(ROOT)}:{i + 1}: {ln.strip()[:60]}")
    return bad


def s1_bootstrap_pack() -> list[str]:
    if not (ROOT / "bootstrap.py").exists():  # a project set up by it has none
        return []
    out = subprocess.run([sys.executable, "bootstrap.py", "--check"], cwd=ROOT,
                         capture_output=True, text=True)
    return [] if out.returncode == 0 else [out.stdout.strip() or out.stderr.strip()]


def s2_overview_names_skills() -> list[str]:
    overview = ROOT / "meta" / "workflow-overview.md"
    if not overview.exists():
        return ["meta/workflow-overview.md: missing"]
    text = overview.read_text()
    return [f"meta/workflow-overview.md: does not name {d.name}"
            for d in sorted(p for p in SKILLS.iterdir() if (p / "SKILL.md").exists())
            if d.name not in text]


RULES = [
    ("C1", "every skill is linked from .claude/skills/", c1_skill_links),
    ("C2", "skills follow the Agent Skills format and are indexed", c2_skill_format),
    ("C3", "paths and links in live documents resolve", c3_live_paths),
    ("C4", "uv.lock matches pyproject.toml", c4_lockfile),
    ("C5", "specs have a valid status table and a §0.1", c5_spec_structure),
    ("C6", "every src module has a test suite", c6_tests_per_module),
    ("C7", "every experiment has a PLAN.md", c7_experiment_plans),
    ("C8", "diagram scripts and renders come in pairs", c8_diagram_sources),
    ("C9", "notes/README.md maps every note", c9_notes_map),
    ("C10", "uv only: no pip install", c10_uv_only),
    ("C11", "nothing on the never-commit list is tracked", c11_never_committed),
    ("C12", "every warning suppression carries a comment (IR-3)", c12_suppressions),
    ("S1", "bootstrap.py packs the current workflow files", s1_bootstrap_pack),
    ("S2", "the workflow overview names every skill", s2_overview_names_skills),
]


def main() -> int:
    spec_close = "--spec-close" in sys.argv[1:]
    rules = [r for r in RULES if spec_close or not r[0].startswith("S")]
    failed = 0
    for rid, what, check in rules:
        bad, excepted = [], []
        for item in check():
            why = next((r for p, r in EXCEPTIONS.get(rid, []) if re.search(p, item)), None)
            (bad if why is None else excepted).append((item, why))
        line = f"{'PASS' if not bad else 'FAIL'}  {rid:<4} {what}"
        line += f" ({len(bad)})" if bad else ""
        line += f" [{len(excepted)} excepted]" if excepted else ""
        print(line)
        for item, _ in bad:
            print(f"        {item}")
        for item, why in excepted:
            print(f"      ~ {item}  ({why})")
        failed += bool(bad)
    more = "" if spec_close else " Spec-close rules (S…) run with --spec-close."
    print(f"\n{len(rules) - failed}/{len(rules)} rules pass. Manual rules: see SKILL.md.{more}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
