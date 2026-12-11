# Visuals in a spec

Part of the [write-math-spec](../SKILL.md) skill.

Visual elements belong in specs when they clarify something prose
cannot. The default conventions:

## Generative models and probabilistic structure

Use **daft** (Python plate-notation package). It is a dev dependency
(`daft-pgm` in `pyproject.toml`), so `uv sync` installs it. The source
script and the rendered SVG both live in `diagrams/`, named to match the
spec: a script at `diagrams/NNN-short-name-pgm.py`
producing `diagrams/NNN-short-name-pgm.svg`. The spec embeds the SVG:

```markdown
![Generative model](../diagrams/NNN-short-name-pgm.svg)
```

A minimal daft script template:

```python
"""Plate-notation diagram for spec NNN-short-name.

Run: uv run python diagrams/NNN-short-name-pgm.py
Output: diagrams/NNN-short-name-pgm.svg
"""
import daft

pgm = daft.PGM()
# pgm.add_node("z", r"$z$", x=1, y=2)
# pgm.add_node("x", r"$x$", x=1, y=1, observed=True)
# pgm.add_edge("z", "x")
pgm.render()
pgm.savefig("diagrams/NNN-short-name-pgm.svg")
```

Both the script and the SVG are committed. The script is the source of
truth; the SVG is for rendering inside markdown.

Use daft for plate notation with simple node labels (single symbols,
basic subscripts, Greek letters). If a diagram needs richer math inside
nodes — long expressions, multi-line content, complex alignment —
escalate to TikZ (`tikz-bayesnet` LaTeX library). Note the escalation
in `meta/workflow-issues.md`.

## Algorithm / data-flow diagrams

Use **Mermaid** embedded directly inline in the spec markdown. GitHub,
VSCode preview, and Obsidian all render Mermaid natively. Example:

````markdown
```mermaid
graph LR
  X[Input X] --> F[Encoder f]
  F --> Z[Latent Z]
  Z --> G[Decoder g]
  G --> Y[Reconstruction Y]
```
````

No external rendering step. The text in the markdown *is* the diagram.

## When to include a diagram

A diagram earns its place when:

- The setup involves a graphical model. **Always** include a plate
  diagram for any spec with probabilistic structure.
- The algorithm has nontrivial control flow (branches, loops over
  populations, alternating updates).
- The data flow is hard to follow from prose alone.

A spec without a single diagram is a yellow flag: probabilistic content
without a plate diagram is usually under-specified, and an algorithm
without a flow diagram is often hiding a step.

