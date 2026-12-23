"""HYBRID AURELIS V6.2.3 — Guardian sécurité (audit lecture seule & hygiène secrets)."""
from __future__ import annotations

import ast
import os
import re
from pathlib import Path
from typing import Dict, List

FORBIDDEN_MT5_CALLS = (
    "order_" + "send",
    "order_" + "check",
    "order_" + "calc_margin",
    "positions_" + "close",
    "login",
)

SECRET_PATTERNS = [
    re.compile(r"(?i)(mt5_password|api_secret|broker_password|private_key)\s*=\s*['\"][^'\"]{6,}['\"]"),
    re.compile(r"(?i)bearer\s+[a-z0-9\-_.]{24,}"),
]


def scan_python_read_only(root_dir: Path) -> Dict[str, List[str]]:
    """Vérifie par analyse AST qu'aucun fichier Python n'appelle d'API d'exécution d'ordres."""
    violations: Dict[str, List[str]] = {}
    for py_file in sorted(root_dir.rglob("*.py")):
        if py_file.name == "guardian.py" or "test_" in py_file.name:
            continue
        source = py_file.read_text(encoding="utf-8", errors="ignore")
        try:
            tree = ast.parse(source, filename=str(py_file))
        except SyntaxError as exc:
            violations[str(py_file)] = [f"SyntaxError: {exc}"]
            continue
        hits: List[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_MT5_CALLS:
                hits.append(f"Ligne {node.lineno}: attribut interdit '.{node.attr}'")
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id in FORBIDDEN_MT5_CALLS:
                    hits.append(f"Ligne {node.lineno}: appel interdit '{node.func.id}()'")
        for pat in SECRET_PATTERNS:
            if pat.search(source):
                hits.append("Motif de secret potentiel détecté")
        if hits:
            violations[str(py_file)] = hits
    return violations


def assert_read_only_env() -> None:
    flag = os.getenv("AURELIS_READ_ONLY", "true").strip().lower()
    if flag not in {"1", "true", "yes", "on"}:
        raise RuntimeError("Sécurité : AURELIS_READ_ONLY doit rester activé ('true').")


if __name__ == "__main__":
    pc_dir = Path(__file__).resolve().parent
    issues = scan_python_read_only(pc_dir)
    if issues:
        print("ECHEC AUDIT SECURITE:")
        for fname, msgs in issues.items():
            for m in msgs:
                print(f" - {fname}: {m}")
        raise SystemExit(1)
    print("OK — Aucune fonction d'exécution d'ordre ni secret détecté.")
