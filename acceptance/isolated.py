"""Host settings for build tools and for each disposable RPC session."""

import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def environment(home, scripts=None):
    # Allowlist, since arbitrary variables can be credentials selected by key_env.
    env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "COMSPEC", "PATHEXT") if k in os.environ}
    home.mkdir(parents=True, exist_ok=True)
    temp = home / "tmp"
    temp.mkdir(exist_ok=True)
    env.update(
        HOME=str(home),
        USERPROFILE=str(home),
        APPDATA=str(home / "roaming"),
        LOCALAPPDATA=str(home / "local"),
        XDG_CONFIG_HOME=str(home / "cfg"),
        XDG_DATA_HOME=str(home / "data"),
        XDG_CACHE_HOME=str(home / "cache"),
        TMPDIR=str(temp),
        TEMP=str(temp),
        TMP=str(temp),
        PATH=os.defpath if scripts is None else os.pathsep.join((str(scripts), os.defpath)),
        PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONUTF8="1",
    )
    return env


def locations(env):
    home = Path(env["HOME"])
    if sys.platform == "darwin":
        config = data = home / "Library/Application Support"
    elif sys.platform == "win32":
        config, data = Path(env["APPDATA"]), Path(env["LOCALAPPDATA"])
    elif sys.platform.startswith("linux"):
        config = Path(env.get("XDG_CONFIG_HOME", home / ".config"))
        data = Path(env.get("XDG_DATA_HOME", home / ".local/share"))
    else:
        raise RuntimeError("No specified user directories for " + sys.platform)
    return config / "nunchi/config.toml", data / "nunchi/nunchi.sqlite"
