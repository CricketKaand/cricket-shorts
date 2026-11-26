"""Small shared helpers: json state files, logging, http GET."""
import json, os, sys, time, urllib.request, urllib.error
from . import config as C

def log(*a):
    print("[ap]", *a, file=sys.stderr, flush=True)

def jload(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default

def jsave(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)

def http_get(url, timeout=25, tries=3, headers=None):
    """GET with retries; returns text or raises the last error."""
    err = None
    for i in range(tries):
        try:
            r = urllib.request.Request(url, headers={"User-Agent": C.UA, **(headers or {})})
            with urllib.request.urlopen(r, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "replace")
        except Exception as e:          # network flakiness: retry with backoff
            err = e; time.sleep(2 + 3 * i)
    raise err

def gh_out(key, val):
    """Write a step output for GitHub Actions (no-op locally)."""
    p = os.environ.get("GITHUB_OUTPUT")
    if p:
        with open(p, "a") as f:
            f.write(f"{key}={val}\n")

def summary(md):
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a") as f:
            f.write(md + "\n")
