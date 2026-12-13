"""Architecture tests: the layering rules that ruff cannot express.

The project layers requests as router -> service -> database (see CLAUDE.md):
routers parse input and shape output, services own the queries and business
rules. Ruff already bans `HTTPException` and `os.environ` where they don't belong
(see `[tool.ruff.lint]` in pyproject.toml). These tests cover the rest by
inspecting the app itself, so they need no database.
"""

import ast
from pathlib import Path

from fastapi.routing import APIRoute

from app.main import app

ROUTERS_DIR = Path(__file__).parent.parent / "app" / "routers"

# Session methods that run SQL. A router calling one is doing a service's job.
DB_CALLS = {"query", "execute", "scalars", "scalar", "add", "delete", "commit", "flush"}

# Health checks stay unversioned so load balancers don't break on an API bump.
OUTSIDE_API_V1 = {"/", "/health"}


def test_every_route_is_under_api_v1_or_allowlisted():
    """A route registered straight on `app` skips versioning and is easy to miss."""
    paths = [r.path for r in app.routes if isinstance(r, APIRoute)]
    stray = [p for p in paths if not p.startswith("/api/v1") and p not in OUTSIDE_API_V1]
    assert stray == [], f"New routes go under the /api/v1 router in app/main.py: {stray}"


def test_routers_hold_no_queries():
    """Routers may import `Session` for type hints, but nothing else from SQLAlchemy.

    Reads the router source with `ast` rather than grepping, so comments and
    strings can't cause false hits. Only a session named `db` is recognised,
    which is the name every router uses.
    """
    offences = []
    for path in ROUTERS_DIR.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            # `from sqlalchemy... import select` / `import sqlalchemy`
            imports_sqlalchemy = (
                isinstance(node, ast.ImportFrom)
                and (node.module or "").startswith("sqlalchemy")
                and any(a.name != "Session" for a in node.names)
            ) or (
                isinstance(node, ast.Import)
                and any(a.name.startswith("sqlalchemy") for a in node.names)
            )
            # `db.query(...)`, `db.add(...)`, `db.commit()`, ...
            calls_db = (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in DB_CALLS
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "db"
            )
            if imports_sqlalchemy or calls_db:
                offences.append(f"{path.name}:{node.lineno}")
    assert offences == [], f"Queries live in app/services, not routers: {offences}"
