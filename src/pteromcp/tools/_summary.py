from typing import Any

_FIELDS = ("id", "internal_id", "identifier", "uuid", "name", "node", "status", "suspended", "is_suspended")


def compact_servers(payload: dict[str, Any]) -> dict[str, Any]:
    rows = []
    for item in payload.get("data", []):
        attrs = item["attributes"]
        rows.append({"object": "server", "attributes": {k: attrs[k] for k in _FIELDS if k in attrs}})
    return {**payload, "data": rows}
