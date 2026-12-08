"""Read-only inventory and app readiness. No lifecycle, install, launch or browser actions."""
from concurrent.futures import ThreadPoolExecutor
from ipaddress import ip_address
from time import monotonic, sleep

from scripts.runtime.cli_connection import cli_json, _wait_running


def _schema_error(detail):
    """Use only fixed field names here. Never echo response data."""
    return ValueError(
        f"{detail}. GeeLark CLI response fields may have changed. "
        "Update the skill or run `python3 scripts/checks/run_all.py` "
        "from the skill directory for offline checks."
    )


def _fields(row, *keys):
    if not isinstance(row, dict):
        raise _schema_error("Expected an object for each inventory or version entry")
    out = {k: row[k] for k in keys if k in row}
    if any(v is not None and type(v) not in (str, int) for v in out.values()):
        raise _schema_error("Expected a string, integer or null for each selected inventory field")
    return out


def _server(proxy):
    try:
        return _ip(proxy.get("server") if isinstance(proxy, dict) else None)
    except ValueError:
        return None


def _project(command, item):
    """Return only the fields required for this operation, including nested values."""
    if command in ("phone list", "browser list"):
        out = _fields(item, "id", "serialNo")
        proxy = item.get("proxy")
        out["proxy"] = {"server": _server(proxy)}
        return out
    if command == "proxy list":
        return {**_fields(item, "id", "serialNo"), "server": _server(item)}
    if command == "phone app list":
        out = _fields(item, "packageName", "versionName", "installStatus")
        if len(out) != 3:
            raise _schema_error(
                "Installed app entry must include packageName, versionName and installStatus"
            )
        return out
    if command == "phone app installable-list":
        out = _fields(item, "id", "packageName")
        versions = item.get("appVersionInfoList")
        if not out.get("packageName") or not isinstance(versions, list):
            raise _schema_error(
                "App catalog entry needs a nonempty packageName and an appVersionInfoList array"
            )
        out["appVersionInfoList"] = [_fields(v, "id", "versionName") for v in versions]
        if any(len(v) != 2 for v in out["appVersionInfoList"]):
            raise _schema_error(
                "Each appVersionInfoList entry must include id and versionName"
            )
        return out
    raise ValueError("Unsupported inventory command")


def rows(args, key, *, identity="id", fetch=cli_json, deadline=None):
    """Reject incomplete inventories and overlapping pages, including on concurrent edits."""
    args = list(args)
    command = " ".join(args[:3] if args[:2] == ["phone", "app"] else args[:2])
    if command not in ("phone list", "browser list", "proxy list",
                       "phone app list", "phone app installable-list"):
        raise ValueError("Unsupported inventory command")
    page, total, result, seen = 1, None, [], set()
    while True:
        remaining = 25 if deadline is None else deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError("Inventory read exceeded its deadline")
        data = fetch([*args, "--page", str(page), "--page-size", "100"], timeout=min(25, remaining))
        if not isinstance(data, dict):
            raise _schema_error(
                "Expected a paginated inventory object with total and a record list"
            )
        keys = (key,) if isinstance(key, str) else key
        present = [k for k in keys if k in data]
        if len(present) != 1:
            raise _schema_error(
                "Expected exactly one matching inventory array (items or list)"
            )
        count, batch = data.get("total"), data[present[0]]
        if type(count) is not int or count < 0 or not isinstance(batch, list):
            raise _schema_error(
                "Inventory requires a nonnegative integer total and a list of records"
            )
        if total is not None and total != count:
            raise ValueError("Inventory changed; refresh before selecting")
        total = count
        for item in batch:
            projected = _project(command, item)
            ident = projected.get(identity)
            if not ident or ident in seen:
                raise ValueError("Missing or duplicate inventory identity")
            seen.add(ident)
            result.append(projected)
        if len(result) == total:
            return result
        if not batch or len(result) > total:
            raise ValueError("Incomplete inventory")
        page += 1


def _ip(host):
    try:
        if not isinstance(host, str) or "%" in host:
            raise ValueError
        raw = host.strip()
        if raw.startswith("[") and raw.endswith("]"):
            raw = raw[1:-1]
        address = ip_address(raw)
    except (AttributeError, ValueError):
        raise ValueError("Cannot verify the configured proxy IP") from None
    return str(getattr(address, "ipv4_mapped", None) or address)


def proxy_usage(phones, browsers):
    """Positive matches remain useful even if other environments are unresolved."""
    used, unknown = set(), 0
    for env in [*phones, *browsers]:
        proxy = env.get("proxy") if isinstance(env, dict) else None
        try:
            used.add(_ip(proxy.get("server") if isinstance(proxy, dict) else None))
        except ValueError:
            unknown += 1
    return {"used": sorted(used), "unknown_count": unknown}


def unused_configured_ips(proxies, phones, browsers):
    """Return candidates only when the whole supplied environment scope is known."""
    coverage = proxy_usage(phones, browsers)
    if coverage["unknown_count"]:
        raise ValueError("Environment proxy configuration unknown")
    used = set(coverage["used"])
    result = []
    for candidate in proxies:
        try:
            host = _ip(candidate.get("server"))
        except ValueError:  # hostname candidates do not establish distinct IPs
            continue
        if host not in used:
            result.append({"id": candidate["id"], "serialNo": candidate["serialNo"], "server": host})
    return result


def wait_installed(phone_id, package, version, device, *, timeout=180, fetch=cli_json):
    """Return only after the CLI row AND the connected device confirm the requested build.
    Caller binds device to this phone via connect_phone; neither installs nor retries a launch.
    The deadline bounds polling; supervise device RPCs with an outer process deadline.
    """
    if not all(isinstance(v, str) and v.strip() for v in (phone_id, package, version)) or "," in phone_id:
        raise ValueError("Supply one phone ID, exact package and version")
    if not 0 < timeout <= 600:
        raise ValueError("Readiness timeout must be in (0, 600]")
    end = monotonic() + timeout
    while monotonic() < end:
        apps = rows(["phone", "app", "list", "--env-id", phone_id], "items",
                    identity="packageName", fetch=fetch, deadline=end)
        match = next((a for a in apps if a["packageName"] == package and a.get("versionName") == version), None)
        if match is not None:
            status = match.get("installStatus")
            if type(status) is not int or status not in (0, 1):
                raise RuntimeError("Unknown or unsuccessful platform installation state")
            if status == 1 and device.app_info(package).get("versionName") == version:
                return {"package": package, "version": version, "platform_and_device_verified": True}
        sleep(min(2, max(0, end - monotonic())))
    raise TimeoutError("App installation not confirmed; inspect current state before retrying")

def ready_app_plan(phone_id, package, version, *, search, timeout=90):
    """After an authorized start request: overlap two reads, never start or install.
    Exact version required. Timings split platform-ready from catalog tail.
    Receipt is transient: use only in the same exclusive session, never serialize.
    """
    if not all(isinstance(s, str) and s.strip() for s in (phone_id, package, version, search)) or "," in phone_id:
        raise ValueError("One selected phone, package, exact version and search name required")
    if not 0 < timeout <= 180:
        raise ValueError("Timeout must be in (0, 180]")
    start = monotonic()

    def lookup():
        apps = rows(["phone", "app", "installable-list", "--env-id", phone_id, "--name", search],
                    "items", deadline=start + timeout)
        versions = [v for a in apps if a.get("packageName") == package
                    for v in a["appVersionInfoList"] if v.get("versionName") == version]
        if len(versions) != 1 or not versions[0].get("id"):
            raise ValueError("Exact requested build absent or ambiguous; do not substitute")
        return versions[0]["id"]

    with ThreadPoolExecutor(max_workers=1) as pool:
        catalog = pool.submit(lookup)
        receipt = _wait_running(phone_id, timeout)
        ready = monotonic()
        version_id = catalog.result()
    return {"version_id": version_id, "ready_receipt": receipt, "ready_at": ready,
            "catalog_tail_s": monotonic() - ready}
