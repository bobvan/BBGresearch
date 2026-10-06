"""SHIM (2026-10-05): phcguard was promoted to src/bbg/phcguard.py.  Research code may import production code; this
re-export keeps existing `from phcguard import ...` in tools/ working.  Edit src/bbg/phcguard.py, never this file.
(Loaded by file path under another module name: a plain `from phcguard import *` would re-import this shim.)"""
import importlib.util as _u, os as _os, sys as _sys
_p = _os.path.normpath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "src", "bbg", "phcguard.py"))
_s = _u.spec_from_file_location("bbg_phcguard", _p); _m = _u.module_from_spec(_s); _sys.modules["bbg_phcguard"] = _m
_s.loader.exec_module(_m)
globals().update({k: v for k, v in vars(_m).items() if not k.startswith("__")})
