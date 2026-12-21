import sqlite3, json
from .privacy import store
from datetime import datetime
import math
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "aquasense.sqlite3"
MEASUREMENT_FIELDS = (
    "pH", "Temperature (°C)", "Dissolved Oxygen (mg/L)",
    "Turbidity (NTU)", "Electrical Conductivity (µS/cm)",
    "latitude", "longitude",
)

def _timestamp_key(value):
    text = str(value)
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).isoformat()
    except ValueError:
        return text

def _measurement_key(payload):
    values = []
    for key in MEASUREMENT_FIELDS:
        value = payload.get(key)
        if value is None or (isinstance(value, float) and math.isnan(value)):
            values.append(None)
        else:
            try:
                values.append(float(value))
            except (TypeError, ValueError):
                values.append(value)
    return (_timestamp_key(payload.get("timestamp")), tuple(values))

def connect():
    path = store.get()
    if path is None:
        # Standalone legacy tools may use DB_PATH. Never fall back to it in
        # a Streamlit callback, even when the script has not run yet.
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        if get_script_run_ctx(suppress_warning=True) is not None:
            raise RuntimeError("Private session storage has not been initialized.")
        path = DB_PATH
    con = sqlite3.connect(path, timeout=15)
    con.row_factory = sqlite3.Row
    return con

@contextmanager
def connection():
    """Commit successful work and always release the SQLite handle."""
    con = connect()
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

def init_db():
    with connection() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS observations (
          id INTEGER PRIMARY KEY AUTOINCREMENT, mode TEXT NOT NULL, source TEXT NOT NULL,
          station TEXT, timestamp TEXT, payload TEXT NOT NULL, profile TEXT, overall_status TEXT
        );
        CREATE TABLE IF NOT EXISTS alerts (
          id INTEGER PRIMARY KEY AUTOINCREMENT, mode TEXT NOT NULL, observation_id INTEGER,
          station TEXT, timestamp TEXT, parameter TEXT, status TEXT, value REAL, reason TEXT,
          acknowledged INTEGER DEFAULT 0, resolved INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS agent_activity (
          id INTEGER PRIMARY KEY AUTOINCREMENT, mode TEXT, timestamp TEXT, agent TEXT, action TEXT, record_id TEXT
        );
        CREATE INDEX IF NOT EXISTS activity_lookup ON agent_activity(mode,agent,id);
        CREATE TABLE IF NOT EXISTS processing_runs (
          id INTEGER PRIMARY KEY AUTOINCREMENT, mode TEXT, source TEXT, profile TEXT,
          processed_at TEXT, record_count INTEGER, duplicate_count INTEGER
        );
        """)
def save_run(mode, source, profile, results, activity, duplicate_count=0):
    init_db()
    with connection() as c:
        existing_keys = {
            (item["station"], _measurement_key(json.loads(item["payload"])))
            for item in c.execute(
                "SELECT station,payload FROM observations WHERE mode=? AND source=? AND profile=?",
                (mode, source, profile),
            ).fetchall()
        }
        inserted = {}
        for row in results:
            payload = {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k,v in row.items() if k not in ("assessment","alerts")}
            identity = (row.get("station"), _measurement_key(payload))
            if identity in existing_keys:
                continue
            payload_json = json.dumps(payload, default=str, sort_keys=True)
            cur = c.execute("INSERT INTO observations(mode,source,station,timestamp,payload,profile,overall_status) VALUES(?,?,?,?,?,?,?)",
                (mode, source, row.get("station"), str(row.get("timestamp")), payload_json, profile, row.get("overall_status","Not rated")))
            existing_keys.add(identity)
            obs_id = cur.lastrowid
            inserted[str(row.get("record_id") or "")] = obs_id
            for alert in row.get("alerts", []):
                c.execute("INSERT INTO alerts(mode,observation_id,station,timestamp,parameter,status,value,reason) VALUES(?,?,?,?,?,?,?,?)",
                    (mode, obs_id, row.get("station"), str(row.get("timestamp")), alert["parameter"], alert["status"], alert.get("value"), alert["reason"]))
        # Row numbers restart in each upload. Attach log entries to the new
        # observation's database identity and skip already persisted readings.
        for a in activity:
            observation = inserted.get(str(a.get("record_id") or ""))
            if observation is None:
                continue
            c.execute("INSERT INTO agent_activity(mode,timestamp,agent,action,record_id) VALUES(?,?,?,?,?)",
                      (mode, a["timestamp"], a["agent"], a["action"], str(observation)))
        c.execute("INSERT INTO processing_runs(mode,source,profile,processed_at,record_count,duplicate_count) VALUES(?,?,?,?,?,?)",
            (mode, source, profile, __import__("datetime").datetime.now().isoformat(timespec="seconds"), len(results), duplicate_count))

def read_table(sql, params=()):
    init_db()
    with connection() as c:
        return [dict(r) for r in c.execute(sql, params).fetchall()]

def clear_mode(mode):
    with connection() as c:
        c.execute("DELETE FROM alerts WHERE mode=?", (mode,))
        c.execute("DELETE FROM observations WHERE mode=?", (mode,))
        c.execute("DELETE FROM agent_activity WHERE mode=?", (mode,))
        c.execute("DELETE FROM processing_runs WHERE mode=?", (mode,))

def load_observations(mode):
    """Return saved observation payloads without modifying stored history."""
    rows = read_table(
        "SELECT id,source,payload,profile,overall_status FROM observations WHERE mode=? ORDER BY id",
        (mode,),
    )
    for row in rows:
        row["payload"] = json.loads(row["payload"])
    return rows

def update_alert(alert_id, *, acknowledged=None, resolved=None):
    """Update alert workflow flags using a parameterised, single-row update."""
    fields, values = [], []
    if acknowledged is not None:
        fields.append("acknowledged=?")
        values.append(int(bool(acknowledged)))
    if resolved is not None:
        fields.append("resolved=?")
        values.append(int(bool(resolved)))
    if not fields:
        return
    values.append(int(alert_id))
    with connection() as con:
        con.execute(f"UPDATE alerts SET {', '.join(fields)} WHERE id=?", values)
