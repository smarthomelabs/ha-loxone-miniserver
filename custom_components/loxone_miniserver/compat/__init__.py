"""Custom-only compatibility with the legacy ``loxone`` integration (WP-P.20, owner decision D-1).

Nothing here goes to Home Assistant core: the takeover (:mod:`.takeover`), the
``loxone.*`` shim (:mod:`.takeover.shims`) and the five static state
attributes a taken-over entry keeps (:mod:`.legacy_attributes`). The custom
overlay's replacement files (``__init__.py``, ``config_flow.py``,
``options_flow.py``) wrap the core-bound modules and call in here; the
core-bound tree must not import this package (``tests/test_core_boundary.py``).
"""
