"""Shared installed-wheel and release dry-run gates; never publishes packages."""

from __future__ import annotations

import argparse
import ast
import re
import subprocess
import sys
import tempfile
import tomllib
import venv
from pathlib import Path


def release(expected_tag: str | None = None) -> None:
    project = tomllib.loads(Path("pyproject.toml").read_text())
    version = project["project"]["version"]
    init_version = None
    for node in ast.walk(ast.parse(Path("src/telemachy/__init__.py").read_text())):
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "__version__" for target in node.targets
        ):
            init_version = ast.literal_eval(node.value)
    if version != init_version:
        raise ValueError("pyproject.toml and __init__.py versions disagree")
    if expected_tag is not None and expected_tag != version:
        raise ValueError(f"tag {expected_tag} does not match declared version {version}")
    # A tagged release must have its own section; the dry-run on main may stage
    # the Unreleased block instead.
    headings = f"{re.escape(version)}" if expected_tag is not None else rf"Unreleased|{re.escape(version)}"
    pattern = re.compile(
        rf"^## \[(?:{headings})\][^\n]*\n(.*?)(?=^## \[|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    section = next(
        (match for match in pattern.finditer(Path("CHANGELOG.md").read_text()) if match.group(1).strip()),
        None,
    )
    if section is None:
        raise ValueError("CHANGELOG.md has no non-empty stageable release section")
    print(f"Release dry-run OK: version {version}, stageable changelog; no publish performed.")


def install() -> None:
    wheels = list(Path("dist").glob("*.whl"))
    if len(wheels) != 1:
        raise ValueError("The install check requires exactly one built wheel in dist")
    wheel = wheels[0].resolve()
    with tempfile.TemporaryDirectory(prefix="telemachy-install-") as directory:
        root = Path(directory)
        venv.EnvBuilder(with_pip=True).create(root / "venv")
        python = str(root / "venv" / "bin" / "python")
        # Install from the wheel alone: its Requires-Dist metadata must carry
        # every runtime dependency, exactly as `pip install telemachy` would.
        subprocess.run([python, "-m", "pip", "install", str(wheel)], cwd=root, check=True)
        subprocess.run(
            [
                python,
                "-I",
                "-c",
                "import telemachy; import telemachy.cli; print(telemachy.__version__)",
            ],
            cwd=root,
            check=True,
        )
        subprocess.run([python, "-I", "-m", "telemachy.cli", "--help"], cwd=root, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", choices=("install", "release"))
    parser.add_argument(
        "--tag",
        default=None,
        help="release version taken from the pushed tag; must match the declared version",
    )
    args = parser.parse_args()
    try:
        if args.check == "install":
            install()
        else:
            release(args.tag)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Package check failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
