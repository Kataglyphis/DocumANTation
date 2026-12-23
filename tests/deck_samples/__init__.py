"""One module per component, named like its ``:::``, so no two developers edit the same file.

``SAMPLE`` is the component as an author writes it. The tests draw it on every tone. A component
that paints its own background sets ``OWN_GROUND = True`` and checks its contrast in its own tests.
"""

from __future__ import annotations

import importlib
from pathlib import Path

from md2pdfLib.presentation.pptx.content import Spec

_MODULES = {
    path.stem: importlib.import_module(f"{__name__}.{path.stem}")
    for path in sorted(Path(__file__).parent.glob("[!_]*.py"))
}
SAMPLES: dict[str, Spec] = {kind: module.SAMPLE for kind, module in _MODULES.items()}
OWN_GROUND = frozenset(k for k, module in _MODULES.items() if getattr(module, "OWN_GROUND", False))
