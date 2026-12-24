"""HYBRID AURELIS — Guardian sécurité (audit lecture seule & hygiène secrets).

Périmètre de l'audit :
- Fichiers Python : analyse AST (attributs et appels interdits, motifs de secrets).
- Fichiers web (.js, .html) : recherche textuelle des appels d'exécution d'ordres.
- NON audités : les EA MQL5 (.mq5, .mqh). Ils DOIVENT pouvoir passer des ordres.
  La règle lecture seule s'applique au superviseur Python et au Hub web uniquement.

La liste des appels interdits est lue dans aurelis_master_config.json (security.forbidden_mt5_calls),
et complétée par une liste de sécurité minimale codée en dur.
"""
from __future__ import annotations

import ast
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set

# Liste de sécurité minimale, toujours appliquée même si la config est absente.
BUILTIN_FORBIDDEN: Set[str] = {
    "order_send",
    "order_check",
    "order_calc_margin",
    "positions_close",
    "login",
}

WEB_FORBIDDEN_RE = re.compile(
    r"\b(order_send|order_check|order_calc_margin|positions_close)\s*\(",
)

SECRET_PATTERNS = [
    re.compile(r"(?i)(mt5_password|api_secret|broker_password|private_key)\s*=\s*['\"][^'\"]{6,}['\"]"),
    re.compile(r"(?i)bearer\s+[a-z0-9\-_.]{24,}"),
]

SCAN_PY_SUFFIXES = {".py"}
SCAN_WEB_SUFFIXES = {".js", ".html"}
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv"}


def load_forbidden_calls(config_path: Optional[Path] = None) -> Set[str]:
    """Union de la liste de sécurité codée en dur et de security.forbidden_mt5_calls."""
    forbidden = set(BUILTIN_FORBIDDEN)
    path = config_path or (Path(__file__).resolve().parent / "aurelis_master_config.json")
    try:
        with path.open("r", encoding="utf-8") as fh:
            cfg = json.load(fh)
        for name in cfg.get("security", {}).get("forbidden_mt5_calls", []):
            if isinstance(name, str) and name.strip():
                forbidden.add(name.strip())
    except (OSError, json.JSONDecodeError):
        pass
    return forbidden


def _iter_files(root_dir: Path, suffixes: Set[str]):
    for path in sorted(root_dir.rglob("*")):
        if not path.is_file() or path.suffix not in suffixes:
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        yield path


def scan_python_read_only(root_dir: Path, forbidden: Optional[Set[str]] = None) -> Dict[str, List[str]]:
    """Analyse AST de tous les .py (sauf guardian.py lui-même)."""
    forbidden = forbidden if forbidden is not None else load_forbidden_calls()
    violations: Dict[str, List[str]] = {}
    for py_file in _iter_files(root_dir, SCAN_PY_SUFFIXES):
        if py_file.name == "guardian.py":
            continue
        source = py_file.read_text(encoding="utf-8", errors="ignore")
        try:
            tree = ast.parse(source, filename=str(py_file))
        except SyntaxError as exc:
            violations[str(py_file)] = [f"SyntaxError: {exc}"]
            continue

        hits: List[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr in forbidden:
                hits.append(f"Ligne {node.lineno}: attribut interdit '.{node.attr}'")
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in forbidden:
                hits.append(f"Ligne {node.lineno}: appel interdit '{node.func.id}()'")
            elif isinstance(node, ast.ImportFrom) and node.module == "MetaTrader5":
                for alias in node.names:
                    if alias.name in forbidden:
                        hits.append(f"Ligne {node.lineno}: import interdit '{alias.name}'")
        for pat in SECRET_PATTERNS:
            if pat.search(source):
                hits.append("Motif de secret potentiel détecté")
                break
        if hits:
            violations[str(py_file)] = hits
    return violations


def scan_web_read_only(root_dir: Path) -> Dict[str, List[str]]:
    """Recherche textuelle dans les .js et .html du Hub (pas de MQL5, voir docstring)."""
    violations: Dict[str, List[str]] = {}
    for web_file in _iter_files(root_dir, SCAN_WEB_SUFFIXES):
        source = web_file.read_text(encoding="utf-8", errors="ignore")
        hits: List[str] = []
        for lineno, line in enumerate(source.splitlines(), start=1):
            if WEB_FORBIDDEN_RE.search(line):
                hits.append(f"Ligne {lineno}: appel d'exécution d'ordre interdit")
        for pat in SECRET_PATTERNS:
            if pat.search(source):
                hits.append("Motif de secret potentiel détecté")
                break
        if hits:
            violations[str(web_file)] = hits
    return violations


def assert_read_only_env() -> None:
    flag = os.getenv("AURELIS_READ_ONLY", "true").strip().lower()
    if flag not in {"1", "true", "yes", "on"}:
        raise RuntimeError("Sécurité : AURELIS_READ_ONLY doit rester activé ('true').")


def run_audit(root_dir: Path) -> Dict[str, Dict[str, List[str]]]:
    return {
        "python": scan_python_read_only(root_dir),
        "web": scan_web_read_only(root_dir),
    }


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in args
    root = Path(__file__).resolve().parent
    results = run_audit(root)
    issues = {k: v for section in results.values() for k, v in section.items()}

    if as_json:
        print(json.dumps({"ok": not issues, "issues": issues}, indent=2, ensure_ascii=False))
    elif issues:
        print("ECHEC AUDIT SECURITE :")
        for fname, msgs in issues.items():
            for msg in msgs:
                print(f" - {fname}: {msg}")
    else:
        print("OK : aucun appel d'exécution d'ordre ni secret détecté (Python + web).")

    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
