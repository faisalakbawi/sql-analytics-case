"""Embedded PostgreSQL bring-up + Northwind load. No Docker needed.

Uses local PostgreSQL server binaries (embedded-postgres npm bundle if present,
else a system install; override with SQLCASE_PGBIN). Loads the Northwind sample
dump on first run. Data dir: ~/.sql-analytics-case/pgdata, port 5545.
"""
import glob
import os
import subprocess

def _find_pgbin():
    cands = (glob.glob(os.path.expanduser("~/jobtracker/node_modules/@embedded-postgres/linux-x64/native/bin"))
             + glob.glob(os.path.expanduser("~/.embedded-postgres/**/native/bin"), recursive=True)
             + glob.glob("/usr/lib/postgresql/*/bin"))
    for c in cands:
        if os.path.exists(os.path.join(c, "initdb")):
            return c
    raise RuntimeError("no PostgreSQL binaries with initdb found; set SQLCASE_PGBIN")

PGBIN = os.environ.get("SQLCASE_PGBIN") or _find_pgbin()
DATADIR = os.environ.get("SQLCASE_PGDATA", os.path.expanduser("~/.sql-analytics-case/pgdata"))
PORT = int(os.environ.get("SQLCASE_PGPORT", "5545"))
DBNAME = "northwind"
DSN = f"postgresql://postgres@127.0.0.1:{PORT}/{DBNAME}"
DUMP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "northwind.sql")


def _run(*args):
    return subprocess.run(args, capture_output=True, text=True, check=True)


def running():
    return subprocess.run([f"{PGBIN}/pg_ctl", "-D", DATADIR, "status"],
                          capture_output=True).returncode == 0


def init():
    if not os.path.exists(os.path.join(DATADIR, "PG_VERSION")):
        os.makedirs(DATADIR, exist_ok=True)
        _run(f"{PGBIN}/initdb", "-D", DATADIR, "-U", "postgres", "--auth=trust")


def start():
    if running():
        return
    pid = os.path.join(DATADIR, "postmaster.pid")
    if os.path.exists(pid):
        os.remove(pid)
    _run(f"{PGBIN}/pg_ctl", "-D", DATADIR, "-l", os.path.join(DATADIR, "log"),
         "-o", f"-p {PORT} -c listen_addresses=127.0.0.1 -k /tmp", "start", "-w", "-t", "30")


async def _load():
    import asyncpg
    conn = await asyncpg.connect(user="postgres", host="127.0.0.1", port=PORT, database="postgres")
    if not await conn.fetchval("SELECT 1 FROM pg_database WHERE datname=$1", DBNAME):
        await conn.execute(f'CREATE DATABASE "{DBNAME}"')
    await conn.close()
    conn = await asyncpg.connect(user="postgres", host="127.0.0.1", port=PORT, database=DBNAME)
    try:
        if await conn.fetchval("SELECT 1 FROM information_schema.tables WHERE table_name='orders'"):
            return
        sql = open(DUMP, encoding="utf-8", errors="replace").read()
        # strip psql meta-commands and the vacuum/analyze footer lines the dump ends with
        lines = [l for l in sql.splitlines() if not l.startswith("\\")]
        await conn.execute("\n".join(lines))
        # analytics views on top of the raw tables
        views = open(os.path.join(os.path.dirname(DUMP), "..", "sql", "views.sql"), encoding="utf-8").read()
        await conn.execute(views)
    finally:
        await conn.close()


def ensure():
    import asyncio
    init(); start()
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(_load())            # normal case: no loop yet
    else:
        import threading                # inside Jupyter a loop is already running
        t = threading.Thread(target=lambda: asyncio.run(_load()))
        t.start(); t.join()
    return DSN


if __name__ == "__main__":
    print("database ready:", ensure())
