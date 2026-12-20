"""
Dependency bootstrap.
    python3 core/deps.py
    python3 core/deps.py --check   # только проверить, ничего не ставить
"""
import sys
import importlib
import subprocess
import argparse

# (import_name, pip_name) — import может отличаться от pip-имени
REQUIRED = [
    ("pandas", "pandas"),
    ("numpy", "numpy"),
    ("pytest", "pytest"),
    ("yaml", "pyyaml"),
    ("scipy", "scipy"),
    ("sqlite3", None),  # stdlib, просто проверка
]

OPTIONAL = [
    ("optuna", "optuna"),
    ("lightgbm", "lightgbm"),
    ("xgboost", "xgboost"),
    ("polars", "polars"),
]


def is_installed(import_name: str) -> bool:
    try:
        importlib.import_module(import_name)
        return True
    except ImportError:
        return False


def pip_install(pkg: str) -> bool:
    print(f"→ installing {pkg} ...")
    r = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", pkg])
    return r.returncode == 0


def ensure(pkgs, check_only: bool = False) -> dict:
    missing = []
    for imp, pip_name in pkgs:
        if is_installed(imp):
            print(f"✓ {imp}")
        else:
            print(f"✗ {imp} (missing)")
            missing.append((imp, pip_name))
    if missing and not check_only:
        for imp, pip_name in missing:
            if pip_name is None:
                print(f"! {imp} отсутствует, но это stdlib — проверь окружение")
                continue
            ok = pip_install(pip_name)
            print(f"  {'✓' if ok else '✗'} {pip_name}")
    return {"missing": [m[0] for m in missing]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--optional", action="store_true", help="также проверить optional")
    args = ap.parse_args()

    print("=== REQUIRED ===")
    res = ensure(REQUIRED, check_only=args.check)

    if args.optional:
        print("\n=== OPTIONAL ===")
        ensure(OPTIONAL, check_only=args.check)

    if res["missing"] and args.check:
        sys.exit(1)
