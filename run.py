#!/usr/bin/env python
"""Single entry point for the Telegram AI Customer Support System.

Commands
--------
    python run.py initdb           Create tables + seed defaults (SQLite dev)
    python run.py migrate          Apply Alembic migrations
    python run.py api              Run the FastAPI backend + admin dashboard
    python run.py bot              Run the Telegram bot (long polling)
    python run.py all              Run the API and the bot together
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


# ───────────────────────────────────────────────────────────────── commands
def cmd_initdb(args: argparse.Namespace) -> None:
    from database.create_tables import init_database

    asyncio.run(init_database(create=not args.no_create))
    print("[initdb] database schema created and default data seeded.")


def cmd_migrate(args: argparse.Namespace) -> None:
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(ROOT / "alembic.ini"))
    command.upgrade(cfg, args.revision or "head")
    print("[migrate] migrations applied.")


def cmd_api(args: argparse.Namespace) -> None:
    import uvicorn

    from config.settings import settings

    uvicorn.run(
        "backend.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload and not settings.is_production,
        log_level=settings.log_level.lower(),
    )


def cmd_bot(args: argparse.Namespace) -> None:
    from bot.main import run_bot

    asyncio.run(run_bot())


async def _run_all(args: argparse.Namespace) -> None:
    import uvicorn

    from config.settings import settings
    from bot.main import run_bot

    server = uvicorn.Server(
        uvicorn.Config(
            "backend.main:app",
            host=args.host,
            port=args.port,
            reload=False,
            log_level=settings.log_level.lower(),
        )
    )
    await asyncio.gather(server.serve(), run_bot())


def cmd_all(args: argparse.Namespace) -> None:
    asyncio.run(_run_all(args))


# ───────────────────────────────────────────────────────────────── parser
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="run.py", description="Support System launcher")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("initdb", help="create tables and seed defaults")
    p_init.add_argument("--no-create", action="store_true", help="only seed, do not create tables")
    p_init.set_defaults(func=cmd_initdb)

    p_mig = sub.add_parser("migrate", help="apply alembic migrations")
    p_mig.add_argument("revision", nargs="?", default="head")
    p_mig.set_defaults(func=cmd_migrate)

    p_api = sub.add_parser("api", help="run the FastAPI backend + dashboard")
    p_api.add_argument("--host", default="127.0.0.1")
    p_api.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    p_api.add_argument("--reload", action="store_true")
    p_api.set_defaults(func=cmd_api)

    p_bot = sub.add_parser("bot", help="run the Telegram bot")
    p_bot.set_defaults(func=cmd_bot)

    p_all = sub.add_parser("all", help="run API and bot together")
    p_all.add_argument("--host", default="127.0.0.1")
    p_all.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    p_all.set_defaults(func=cmd_all)

    return parser


def _log_startup(args: argparse.Namespace) -> None:
    """Log startup details and the pink CHULA terminal banner."""
    try:
        from config.settings import settings

        driver = settings.database_url.split("://", 1)[0]
        print(f"[startup] command={args.command} db_driver={driver} app_env={settings.app_env}")
    except Exception:  # pragma: no cover - never block startup
        pass

    pink = "\\033[95m"
    reset = "\\033[0m"
    banner = r"""
 ██████╗██╗  ██╗██╗   ██╗██╗      █████╗
██╔════╝██║  ██║██║   ██║██║     ██╔══██╗
██║     ███████║██║   ██║██║     ███████║
██║     ██╔══██║██║   ██║██║     ██╔══██║
╚██████╗██║  ██║╚██████╔╝███████╗██║  ██║
 ╚═════╝╚═╝  ╚═╝ ╚═════╝ ╚══════╝╚═╝  ╚═╝
"""
    print(f"{pink}{banner}{reset}")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _log_startup(args)
    try:
        args.func(args)
    except ModuleNotFoundError as exc:
        print(f"[error] missing module: {exc}. Install dependencies: pip install -r requirements.txt")
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
