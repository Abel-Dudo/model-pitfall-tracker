#!/usr/bin/env python3
"""Batch-patch terminal-bench task docker-compose.yaml to inject:
  1. HTTP_PROXY pointing at the WSL host's Clash proxy (host.docker.internal:7897)
  2. PIP_INDEX_URL / UV_INDEX_URL pointing at Tsinghua mirror
  3. extra_hosts mapping host.docker.internal to host-gateway

Why mirror: even with HTTP_PROXY, container pip downloads from
files.pythonhosted.org are unreliable through mihomo. Tsinghua mirror is
geographically closer and much faster (5s vs 120s+).

Strategy:
- Find all docker-compose.yaml under terminal-bench cache
- For each `services.<name>`, ensure all required env vars are present
  (idempotent; merges with existing)
- If file already patched (proxy present), top up missing index vars only
"""
from pathlib import Path
import yaml

ROOT = Path.home() / ".cache/terminal-bench/terminal-bench-core/0.1.1"

PROXY_HOST = "http://host.docker.internal:7897"
MIRROR = "https://pypi.tuna.tsinghua.edu.cn/simple"
MIRROR_HOST = "pypi.tuna.tsinghua.edu.cn"

DESIRED_VARS = {
    "HTTP_PROXY": PROXY_HOST,
    "HTTPS_PROXY": PROXY_HOST,
    "http_proxy": PROXY_HOST,
    "https_proxy": PROXY_HOST,
    "NO_PROXY": f"localhost,127.0.0.1,host.docker.internal,{MIRROR_HOST}",
    "no_proxy": f"localhost,127.0.0.1,host.docker.internal,{MIRROR_HOST}",
    "PIP_INDEX_URL": MIRROR,
    "PIP_DISABLE_PIP_VERSION_CHECK": "1",
    "PIP_CACHE_DIR": "/cache/pip",
    "UV_INDEX_URL": MIRROR,
    "UV_DEFAULT_INDEX": MIRROR,
    "UV_CACHE_DIR": "/cache/uv",
}

_HOME = Path.home()
DESIRED_VOLUMES = [
    f"{_HOME}/.cache/tb-pip-cache:/cache/pip",
    f"{_HOME}/.cache/tb-uv-cache:/cache/uv",
]


def merge_env(svc: dict) -> bool:
    """Merge DESIRED_VARS into svc['environment']. Returns True if changed."""
    env = svc.get("environment")
    changed = False
    if env is None:
        svc["environment"] = []
        env = svc["environment"]

    if isinstance(env, dict):
        for k, v in DESIRED_VARS.items():
            if env.get(k) != v:
                env[k] = v
                changed = True
    elif isinstance(env, list):
        existing = {}
        for item in env:
            if isinstance(item, str) and "=" in item:
                k, v = item.split("=", 1)
                existing[k] = v
        # remove stale entries
        env[:] = [
            item for item in env
            if not (isinstance(item, str) and "=" in item
                    and item.split("=", 1)[0] in DESIRED_VARS)
        ]
        # add desired
        for k, v in DESIRED_VARS.items():
            env.append(f"{k}={v}")
            if existing.get(k) != v:
                changed = True
    return changed


def merge_extra_hosts(svc: dict) -> bool:
    eh = svc.get("extra_hosts") or []
    if isinstance(eh, list):
        if not any("host.docker.internal" in str(e) for e in eh):
            eh.append("host.docker.internal:host-gateway")
            svc["extra_hosts"] = eh
            return True
    return False


def merge_volumes(svc: dict) -> bool:
    """Add cache volume mounts if absent. Skips test/server-only services
    (only the client container needs cache for run-tests.sh)."""
    vols = svc.get("volumes") or []
    if not isinstance(vols, list):
        return False
    changed = False
    existing_mounts = {v.split(":")[1] for v in vols if isinstance(v, str) and ":" in v}
    for vol_str in DESIRED_VOLUMES:
        target = vol_str.split(":")[1]
        if target not in existing_mounts:
            vols.append(vol_str)
            changed = True
    if changed:
        svc["volumes"] = vols
    return changed


def patch(path: Path) -> tuple[bool, str]:
    """Returns (changed, status_string)."""
    try:
        doc = yaml.safe_load(path.read_text())
    except yaml.YAMLError as e:
        return False, f"YAML error: {e}"
    if not doc or "services" not in doc:
        return False, "no services"

    changed = False
    for svc_name, svc in doc["services"].items():
        if merge_env(svc):
            changed = True
        if merge_extra_hosts(svc):
            changed = True
        # Only mount cache to client container — server containers don't run pip
        if svc_name == "client":
            if merge_volumes(svc):
                changed = True

    if changed:
        path.write_text(yaml.safe_dump(doc, sort_keys=False))
        return True, "patched"
    return False, "already up-to-date"


def main():
    files = sorted(ROOT.glob("*/docker-compose.yaml"))
    counts = {"patched": 0, "already up-to-date": 0, "other": 0}
    for p in files:
        changed, status = patch(p)
        if status in counts:
            counts[status] += 1
        else:
            counts["other"] += 1
            print(f"  {p.parent.name}: {status}")
    print(f"\nTotal {len(files)} task compose files:")
    for k, v in counts.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
