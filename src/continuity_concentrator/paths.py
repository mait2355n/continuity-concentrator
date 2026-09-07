"""Static resources in a source checkout or a normally installed wheel.

The legacy example corpus keeps its repository-relative layout inside the
package. User project roots and v1 stores are always explicit and never use
this resource directory. Resource selection does not depend on the cwd.
"""

from __future__ import annotations

from pathlib import Path


def resource_root() -> Path:
    """Return adjacent checkout resources or the installed package assets."""
    package_dir = Path(__file__).resolve().parent
    checkout_root = package_dir.parent.parent
    if (
        package_dir.parent.name == "src"
        and (checkout_root / "pyproject.toml").is_file()
        and (checkout_root / "docs" / "schemas").is_dir()
    ):
        return checkout_root
    return package_dir / "_assets"


PROJECT_ROOT = resource_root()
EXAMPLES_DIR = PROJECT_ROOT / "examples"
SCHEMAS_DIR = PROJECT_ROOT / "docs" / "schemas"


def schema_path(name: str) -> Path:
    """Locate one bundled schema by filename, without traversing directories."""
    if not name or Path(name).name != name or "\\" in name or not name.endswith(".schema.json"):
        raise ValueError("A schema filename ending in .schema.json is required.")
    return SCHEMAS_DIR / name
