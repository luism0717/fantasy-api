import ast
from pathlib import Path

from fastapi.routing import APIRoute

from app.main import app

ROUTERS_DIR = Path(__file__).parent.parent / "app" / "routers"
DB_CALLS = {"query", "execute", "scalars", "scalar", "add", "delete", "commit", "flush"}
OUTSIDE_API_V1 = {"/", "/health"}


def test_every_route_is_under_api_v1_or_allowlisted():
    paths = [r.path for r in app.routes if isinstance(r, APIRoute)]
    stray = [p for p in paths if not p.startswith("/api/v1") and p not in OUTSIDE_API_V1]
    assert stray == [], f"New routes go under the /api/v1 router in app/main.py: {stray}"


def test_routers_hold_no_queries():
    offences = []
    for path in ROUTERS_DIR.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            imports_sqlalchemy = (
                isinstance(node, ast.ImportFrom)
                and (node.module or "").startswith("sqlalchemy")
                and any(a.name != "Session" for a in node.names)
            ) or (
                isinstance(node, ast.Import)
                and any(a.name.startswith("sqlalchemy") for a in node.names)
            )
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
