"""Apply a profile-declared SQLite update inside the demo directory."""

import sqlite3
from pathlib import Path

from pr_screenshots.placeholders import Placeholders


class SqlitePrepare:
    def apply(self, spec: dict, values: dict, demo_dir: Path) -> None:
        placeholders = Placeholders()
        db = Path(placeholders.expand(str(spec["db"]), values)).resolve()
        self._guard(db, demo_dir)
        sql = str(spec["sql"])
        params = [placeholders.expand(str(item), values) for item in spec.get("params") or []]
        con = sqlite3.connect(db)
        try:
            self._require_column(con, spec.get("require_column"))
            con.execute(sql, params)
            con.commit()
        finally:
            con.close()

    def _guard(self, db: Path, demo_dir: Path) -> None:
        root = demo_dir.resolve()
        if root not in db.parents and db != root:
            raise SystemExit(f"refusing SQLite update outside the demo dir: {db}")
        if not db.is_file():
            raise SystemExit(f"demo database missing: {db}")

    def _require_column(self, con: sqlite3.Connection, spec: object) -> None:
        if not spec:
            return
        table, column = str(spec).split(".", 1)
        cols = {row[1] for row in con.execute(f"PRAGMA table_info({table})")}
        if column not in cols:
            raise SystemExit(f"{table} has no {column} column")
