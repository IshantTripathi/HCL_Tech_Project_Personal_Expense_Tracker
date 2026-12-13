"""
Production Oracle Database Loader (`python/04_oracle_loader.py`).

Connects to an Oracle Database (Oracle XE / 23ai Free / Autonomous DB) using the
official `oracledb` driver in thin mode (no Instant Client needed), parses SQL*Plus
compatible scripts (handling both semicolon-terminated SQL statements and
slash-terminated PL/SQL blocks), and executes all project SQL & PL/SQL scripts in
strict dependency order with transaction handling and structured error reporting.

Usage:
    # Verify connectivity only:
    python python/04_oracle_loader.py --check

    # Execute full schema, seed data, views, PL/SQL package, trigger & tests:
    python python/04_oracle_loader.py --execute
"""

import argparse
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

from config import PLSQL_DIR, SQL_DIR

# Strict dependency execution order for Oracle deployment
EXECUTION_ORDER: List[Path] = [
    SQL_DIR / "01_oracle_schema.sql",
    SQL_DIR / "02_oracle_seed_data.sql",
    SQL_DIR / "04_oracle_views.sql",
    PLSQL_DIR / "01_budget_monitoring_pkg.sql",
    PLSQL_DIR / "02_budget_alert_trigger.sql",
    PLSQL_DIR / "03_plsql_test_suite.sql",
]

# SQL*Plus client-only directives that must be skipped when executing via oracledb
SQLPLUS_CLIENT_PREFIXES = (
    "PROMPT ",
    "PROMPT\t",
    "SET DEFINE ",
    "SET SERVEROUTPUT ",
    "SET FEEDBACK ",
    "SET VERIFY ",
    "SPOOL ",
)

PLSQL_START_RE = re.compile(
    r"^\s*(BEGIN|DECLARE|CREATE\s+(OR\s+REPLACE\s+)?(PACKAGE|PROCEDURE|FUNCTION|TRIGGER|TYPE))\b",
    re.IGNORECASE,
)


@dataclass
class OracleConnectionConfig:
    user: str
    password: str
    dsn: str  # e.g., "localhost:1521/XEPDB1" or "localhost:1521/FREEPDB1"


class OracleConnectionError(RuntimeError):
    """Raised when Oracle DB driver is missing or connection fails."""


class OracleExecutionError(RuntimeError):
    """Raised when a SQL or PL/SQL statement fails during deployment."""


def parse_oracle_script(script_text: str) -> List[str]:
    """
    Parse an Oracle SQL/PLSQL script into individual executable statements.
    - Strips SQL*Plus client directives (PROMPT, SET ...) and full-line `--` comments.
    - Keeps PL/SQL blocks intact until a standalone `/` terminator line.
    - Splits standard SQL DDL/DML statements on `;` when outside PL/SQL blocks.
    """
    statements: List[str] = []
    buffer: List[str] = []
    in_plsql_block = False

    for raw_line in script_text.splitlines():
        stripped = raw_line.strip()

        # Skip empty lines when buffer is empty
        if not stripped and not buffer:
            continue

        # Skip SQL*Plus client-only directives outside PL/SQL blocks
        if not in_plsql_block and (
            stripped.upper() == "PROMPT"
            or any(stripped.upper().startswith(p) for p in SQLPLUS_CLIENT_PREFIXES)
        ):
            continue

        # Skip pure comment lines when buffer is empty
        if not buffer and stripped.startswith("--"):
            continue

        # Detect start of PL/SQL block on first substantive line of a statement
        if not buffer and PLSQL_START_RE.match(stripped):
            in_plsql_block = True

        # Standalone `/` terminates a PL/SQL block (or re-executes in SQL*Plus)
        if stripped == "/":
            if buffer:
                stmt = "\n".join(buffer).strip()
                if stmt:
                    statements.append(stmt)
                buffer = []
            in_plsql_block = False
            continue

        buffer.append(raw_line)

        # Standard SQL statement ends with `;` at end of line when not in PL/SQL
        if not in_plsql_block and stripped.endswith(";"):
            stmt = "\n".join(buffer).strip()
            # Strip trailing semicolon for oracledb.Cursor.execute()
            if stmt.endswith(";"):
                stmt = stmt[:-1].strip()
            if stmt and stmt.upper() != "COMMIT":
                statements.append(stmt)
            buffer = []

    # Flush any trailing statement without terminator
    if buffer:
        stmt = "\n".join(buffer).strip()
        if not in_plsql_block and stmt.endswith(";"):
            stmt = stmt[:-1].strip()
        if stmt and stmt.upper() != "COMMIT":
            statements.append(stmt)

    return statements


def connect_to_oracle(cfg: OracleConnectionConfig):
    """
    Attempt to establish a connection to Oracle Database using `oracledb`.
    Raises OracleConnectionError with a clear diagnostic message if credentials
    are incomplete, driver is missing, or connection fails.
    """
    if not cfg.user or not cfg.password or not cfg.dsn:
        raise OracleConnectionError(
            "Incomplete Oracle credentials: ORACLE_USER, ORACLE_PASSWORD, and ORACLE_DSN are all required."
        )

    try:
        import oracledb  # type: ignore
    except ImportError as exc:
        raise OracleConnectionError(
            "Python package 'oracledb' is not installed. Install it via `pip install oracledb` "
            "on a machine with Oracle Database XE/Free or Autonomous DB access."
        ) from exc

    try:
        return oracledb.connect(user=cfg.user, password=cfg.password, dsn=cfg.dsn)
    except Exception as exc:
        raise OracleConnectionError(
            f"Failed to connect to Oracle DB at '{cfg.dsn}' as user '{cfg.user}': {exc}"
        ) from exc


def execute_script_file(conn, script_path: Path) -> Tuple[int, List[str]]:
    """
    Execute all statements in a single Oracle SQL/PLSQL file within a transaction.
    Rolls back the transaction on error and raises OracleExecutionError with context.
    Returns (executed_count, dbms_output_lines).
    """
    if not script_path.exists():
        raise FileNotFoundError(f"Required Oracle script not found: {script_path}")

    script_text = script_path.read_text(encoding="utf-8")
    statements = parse_oracle_script(script_text)
    executed = 0

    with conn.cursor() as cur:
        for idx, stmt in enumerate(statements, start=1):
            try:
                cur.execute(stmt)
                executed += 1
            except Exception as exc:
                conn.rollback()
                preview = " ".join(stmt.splitlines())[:140]
                raise OracleExecutionError(
                    f"Execution failed in {script_path.name} at statement #{idx}: {exc}\n"
                    f"Statement preview: {preview}"
                ) from exc
    conn.commit()
    return executed, []


def deploy_all_oracle_scripts(conn, script_paths: List[Path] = None) -> List[Tuple[str, int]]:
    """Execute all Oracle SQL and PL/SQL scripts in strict dependency order."""
    targets = script_paths if script_paths is not None else EXECUTION_ORDER
    summary: List[Tuple[str, int]] = []
    for path in targets:
        count, _ = execute_script_file(conn, path)
        summary.append((path.name, count))
        print(f"[OK] Executed {path.name} ({count} statements committed)")
    return summary


def load_config_from_env() -> OracleConnectionConfig:
    return OracleConnectionConfig(
        user=os.getenv("ORACLE_USER", "").strip(),
        password=os.getenv("ORACLE_PASSWORD", "").strip(),
        dsn=os.getenv("ORACLE_DSN", "localhost:1521/XEPDB1").strip(),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Oracle SQL & PL/SQL Deployment Loader")
    parser.add_argument("--check", action="store_true", help="Verify Oracle DB connectivity only")
    parser.add_argument("--execute", action="store_true", help="Deploy all SQL & PL/SQL scripts in dependency order")
    args = parser.parse_args()

    cfg = load_config_from_env()
    try:
        conn = connect_to_oracle(cfg)
    except OracleConnectionError as err:
        print(f"[BLOCKER / CONNECTION ERROR] {err}", file=sys.stderr)
        return 1

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT banner FROM v$version WHERE ROWNUM = 1")
            row = cur.fetchone()
            print(f"[OK] Connected to Oracle Database: {row[0] if row else 'Unknown'}")

        if args.execute:
            deploy_all_oracle_scripts(conn)
            print("[OK] Full Oracle SQL & PL/SQL deployment completed successfully.")
        else:
            print("[INFO] Connection verified. Pass --execute to deploy SQL and PL/SQL scripts.")
        return 0
    except (OracleExecutionError, FileNotFoundError) as err:
        print(f"[EXECUTION ERROR] {err}", file=sys.stderr)
        return 2
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
