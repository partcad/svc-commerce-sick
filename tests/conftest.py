#
# svc-commerce-sick, 2026
#
# Licensed under Apache License, Version 2.0.
#
"""Finds what the tests run: PartCAD's plugin toolkit, and the plugin this package enriches.

The plugin, sap_commerce.py, is //pub/svc/commerce/sap's: from $SAP_COMMERCE
when it is set (the script's path), else from a checkout of
github.com/partcad/svc-commerce-sap beside this one or inside it. It imports
PartCAD's 'plugin_models' wherever PartCAD runs it, which the tests find in
$PARTCAD_WRAPPERS, in the 'partcad' that is installed, or in a PartCAD
checkout beside this one.
"""

import importlib.util
import os
import pathlib
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_PACKAGE = os.path.dirname(_HERE)


def _wrappers():
    said = os.environ.get("PARTCAD_WRAPPERS")
    if said:
        return said
    try:
        spec = importlib.util.find_spec("partcad")
    except (ImportError, ValueError):
        spec = None
    if spec is not None and spec.origin:
        return os.path.join(os.path.dirname(spec.origin), "wrappers")
    return os.path.join(_PACKAGE, os.pardir, "partcad", "src", "partcad", "wrappers")


_PATH = os.path.abspath(_wrappers())
if not os.path.exists(os.path.join(_PATH, "plugin_models.py")):
    raise RuntimeError("PartCAD's plugin_models.py is not in %s: install partcad, or set PARTCAD_WRAPPERS" % _PATH)
if _PATH not in sys.path:
    sys.path.insert(0, _PATH)


def _sap_commerce():
    said = os.environ.get("SAP_COMMERCE")
    candidates = [said] if said else []
    candidates += [
        os.path.join(_PACKAGE, os.pardir, "svc-commerce-sap", "sap_commerce.py"),
        os.path.join(_PACKAGE, "svc-commerce-sap", "sap_commerce.py"),
    ]
    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            return pathlib.Path(candidate).resolve()
    raise RuntimeError("sap_commerce.py is not in %s: check out svc-commerce-sap, or set SAP_COMMERCE" % candidates)


@pytest.fixture(scope="session")
def sap_commerce():
    """The path of //pub/svc/commerce/sap's plugin script."""
    return _sap_commerce()
