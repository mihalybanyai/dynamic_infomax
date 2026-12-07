"""Shared look of the essay's figures: Palatino to match newpx, the essay's text width,
and one colour per prior that stays the same in every figure."""

from pathlib import Path

import matplotlib as mpl
from matplotlib import font_manager

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"

MM = 1 / 25.4
TEXT_WIDTH = 147 * MM  # A4, KOMA DIV=10: 7/10 of 210 mm

# Okabe-Ito blue and vermillion, a pair that stays apart under the common colour
# deficiencies [recalled]; the uniform is a reference, so it gets grey.
# Warm colours for priors built from the budget, cool ones and grey for those without it.
COLOR = {
    "p*": "#D55E00",
    "p*_N/10": "#8A3300",
    "p*_10N": "#F0A070",
    "p_proj": "#E69F00",
    "p_LN^*": "#CC79A7",
    "p_J": "#0072B2",
    "p_LN": "#009E73",
    "p_U": "#8C8C8C",
}
# \ast comes from matplotlib's bundled cmsy10, whose odd timestamps make fontTools log two
# harmless notices when a PDF embeds it; left visible rather than filtered. Palatino's own
# asterisk is smaller and higher than the essay's math asterisk.
LABEL = {
    "p*": r"$p^{\ast}$",
    "p*_N/10": r"$p^{\ast}$, budget ÷ 10",
    "p*_10N": r"$p^{\ast}$, budget × 10",
    "p_proj": "MDL prior",
    "p_LN^*": "log-normal, budget-tuned",
    "p_J": "Jeffreys",
    "p_LN": "log-normal",
    "p_U": "uniform",
}
INK = "#222222"
MUTED = "#6B6B6B"
FAINT = "#BBBBBB"


FAMILY = "Palatino Essay"


def _register_palatino() -> None:
    """matplotlib reads only the first face of macOS's Palatino.ttc, so its italic is
    missing; split the collection into a gitignored cache and register every face.
    Without the system font the figures fall back to matplotlib's default serif."""
    ttc = Path("/System/Library/Fonts/Palatino.ttc")
    if not ttc.exists():
        return
    cache = HERE / ".fontcache"
    faces = [cache / f"Palatino-{s}.ttf" for s in ("Regular", "Italic", "Bold", "BoldItalic")]
    if not all(f.exists() for f in faces):
        from fontTools.misc.timeTools import timestampNow
        from fontTools.ttLib import TTCollection

        cache.mkdir(exist_ok=True)
        for font in TTCollection(ttc):
            # Apple stores these as Unix times where the format wants seconds since
            # 1904, and fontTools then warns at every PDF embedding; restamp them.
            font["head"].created = font["head"].modified = timestampNow()
            # A family name of its own, so that matplotlib does not resolve the regular
            # face back to the system collection.
            for rec in font["name"].names:
                if rec.nameID in (1, 16):
                    rec.string = FAMILY
            font.save(cache / f"Palatino-{font['name'].getDebugName(2).replace(' ', '')}.ttf")
    for f in faces:
        font_manager.fontManager.addfont(str(f))


def apply() -> None:
    _register_palatino()
    mpl.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": [FAMILY, "Palatino"],
            "mathtext.fontset": "custom",
            "mathtext.rm": FAMILY,
            "mathtext.it": f"{FAMILY}:italic",
            "mathtext.bf": f"{FAMILY}:bold",
            "font.size": 8.5,
            # Panel titles: a step above the text, bold, with room to breathe.
            "axes.titlesize": 9.5,
            "axes.titleweight": "bold",
            "axes.titlepad": 9.0,
            "axes.titlelocation": "left",
            "axes.labelsize": 8.5,
            "xtick.labelsize": 7.5,
            "ytick.labelsize": 7.5,
            "axes.edgecolor": MUTED,
            "axes.labelcolor": INK,
            "text.color": INK,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "axes.linewidth": 0.6,
            "xtick.major.width": 0.6,
            "ytick.major.width": 0.6,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "lines.linewidth": 1.6,
            "pdf.fonttype": 42,
            "savefig.dpi": 300,
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.02,
        }
    )
