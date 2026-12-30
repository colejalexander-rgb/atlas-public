"""Settings by name. Until 30 December 2026 the portal was called Relay, so its older names still work."""
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEW,OLD = "ATLAS_","RELAY_"

def setting(name,default=""):
    """ATLAS_<name>, else the same setting under its older RELAY_ name. An empty value counts as not set."""
    return os.getenv(NEW+name) or os.getenv(OLD+name) or default

def database():
    """The database file. One already saved as relay.db stays in use and is never renamed, so no history is lost."""
    named = setting("DB")
    path = Path(named or "atlas.db")
    if path.name!="atlas.db" or path.exists(): return str(path)
    # Without Docker or a setting, the older version kept its file in its own folder, which was called relay.
    older = [path.with_name("relay.db"),*([] if named else [HERE.parent/"relay"/"relay.db"])]
    return str(next((p for p in older if p.is_file()),path))
