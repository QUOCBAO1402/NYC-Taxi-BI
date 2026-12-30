"""Demo helper (read-only): chay 1 file .sql hoac 1 cau SQL tren warehouse.duckdb va in bang ket qua.
Dong "-- @ ..." trong file .sql la tieu de. Giua cac bang, bam Enter de di tiep.
"""
import sys, time
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[2]
arg = sys.argv[1]
p = Path(arg)
sql = p.read_text(encoding="utf-8-sig") if p.suffix == ".sql" and p.exists() else arg

stmts, title, buf = [], "", []
for ln in sql.splitlines():
    s = ln.strip()
    if s.startswith("-- @"):
        title = s[4:].strip()
    elif not s.startswith("--"):
        buf.append(ln)
        if s.endswith(";"):
            stmts.append((title, "\n".join(buf)))
            title, buf = "", []
if "".join(buf).strip():
    stmts.append((title, "\n".join(buf)))


def fmt(v, c):
    if v is None:
        return "NULL"
    if isinstance(v, float):
        return f"{v:,.4f}".rstrip("0").rstrip(".")
    if isinstance(v, int) and not isinstance(v, bool):
        plain = ("key", "year", "nam", "id", "month", "quarter", "hour", "gio", "quy", "thang")
        return str(v) if any(k in c.lower() for k in plain) else f"{v:,}"
    return str(v)


con = duckdb.connect(str(ROOT / "data/duckdb/warehouse.duckdb"), read_only=True)
for n, (title, s) in enumerate(stmts, 1):
    t0 = time.perf_counter()
    cur = con.execute(s)
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    ms = (time.perf_counter() - t0) * 1000
    data = [[fmt(v, cols[i]) for i, v in enumerate(r)] for r in rows]
    w = [max([len(c)] + [len(r[i]) for r in data]) for i, c in enumerate(cols)]
    if title:
        print(f"\n\033[93m=== {title} ===\033[0m")
    print(" | ".join(c.ljust(w[i]) for i, c in enumerate(cols)))
    print("-+-".join("-" * x for x in w))
    for r in data:
        print(" | ".join(r[i].ljust(w[i]) for i in range(len(cols))))
    print(f"({len(rows)} dòng, {ms:.1f} ms)")
    if n < len(stmts) and sys.stdin.isatty():
        input("\n[Enter: xem tiếp] ")
