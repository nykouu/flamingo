#!/usr/bin/env python3
# Starts MusicBrainz Picard in the Qt style and colours Flamingo gives Qt
# programs (Kvantum's Flamingo theme). Picard's own start-up
# (picard/ui/theme.py) puts Qt's Fusion style and its own grey palette on
# every Linux desktop; PICARD_FORCE_FUSION=0 (set by tools/adapt-apps.py in
# Picard's launcher) keeps the style, and this keeps the palette: the one
# the style gave the application before Picard replaced it.
#
# Usage: picard-run.py picard [ARGS…]   (the desktop entry's own command
# follows, so taking this file away from the line leaves it as it was)
import os
import shutil
import sys

args = sys.argv[1:]
if args and os.path.basename(args[0]) == "picard":
    args = args[1:]

try:
    from PyQt6 import QtGui, QtWidgets
    import picard.ui.theme as theme
    from picard import register_excepthook
except Exception:
    # (another Python than Picard's, or a Picard laid out otherwise)
    exe = shutil.which("picard")
    if exe:
        os.execv(exe, [exe] + args)
    sys.exit("picard is not installed")

_kept = []


def _keep(palette):
    if not _kept:
        app = QtWidgets.QApplication.instance()
        if app is None:
            return
        _kept.append(QtGui.QPalette(app.palette()))
    palette.swap(QtGui.QPalette(_kept[0]))


for name in ("apply_dark_theme_to_palette", "apply_light_theme_to_palette"):
    if hasattr(theme, name):
        setattr(theme, name, _keep)
# (the style's highlight is Flamingo's accent already)
if hasattr(theme, "apply_accent_color_to_palette"):
    theme.apply_accent_color_to_palette = lambda palette, color: None

register_excepthook()
sys.argv = [sys.argv[0]] + args
from picard.tagger import main  # noqa: E402

main(autoupdate=False)
