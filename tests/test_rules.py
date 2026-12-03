"""The Kiroween submission rules and the project's steering rules, checked by scripts/check_rules.py."""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check_rules.py"


def _load():
    spec = importlib.util.spec_from_file_location("check_rules", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_docs_rule_fires_on_a_file_that_does_not_exist(tmp_path):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "real.py").write_text("")
    (tmp_path / "README.md").write_text("Run `python scripts\\real.py` and then `python scripts\\gone.py`.\n[link](https://example.com/scripts/web.py)\n")
    mod = _load()
    mod.ROOT = tmp_path
    (level, rule, msg), = mod.docs()
    assert level == "FAIL" and "README.md:1 names scripts/gone.py" in msg and "real.py" not in msg and "web.py" not in msg
    (tmp_path / "scripts" / "gone.py").write_text("")
    assert mod.docs()[0][0] == "PASS"


def test_no_rule_is_broken():
    results = _load().run()
    failed = [f"{rule}: {msg}" for level, rule, msg in results if level == "FAIL"]
    assert not failed, "\n".join(failed)
    assert len(results) >= 20, "the checks themselves must not shrink away"
