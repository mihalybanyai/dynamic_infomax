"""The infomax package (specs 000-002).

Floating-point errors raise (AGENTS.md, IR-3): importing the package sets numpy to raise on
an invalid operation (a NaN), a division by zero and an overflow, wherever it is imported
from (tests, the experiment runner, scripts). Underflow stays silent: `exp` of a large
negative number is 0, a true value. A site that needs another setting says so with an
`np.errstate` block and an `# IR-3:` justification.
"""
import numpy as _np

_np.seterr(divide="raise", over="raise", invalid="raise", under="ignore")
