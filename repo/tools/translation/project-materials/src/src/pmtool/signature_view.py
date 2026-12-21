"""Compatibility view over the scanned declarations, without a second AST pass."""
from pathlib import Path
from . import db


def target_signatures(index):
    files = {f["id"]: f for f in db.records(index, "files")
             if f["language"] == "cangjie" and f.get("content") and f.get("evidence_allowed", True)}
    packages = sorted({f["package"] for f in files.values() if f.get("package")})
    result = {"schema_version": "1.0", "snapshot_id": db.metadata(index)["snapshot_id"],
              "packages": packages, "types": [], "callables": [], "source_file_count": len(files)}
    for m in db.records(index, "members"):
        if m["file_id"] not in files:
            continue
        kind, name = m["kind"], m["name"]
        is_type = kind in {"class", "struct", "interface", "enum", "type_alias"}
        if kind in {"method", "constructor"}:
            params = [p["name"] + ("!" if p["named"] else "") + ": " + p["type"]
                      if p["name"] and p["type"] else p["type"] or p["name"] for p in m["parameters"]]
            signature = name + "(" + ", ".join(params) + ")"
        elif is_type or kind in {"extension", "property", "field"}:
            signature = kind + " " + name
        else:
            continue
        if m.get("return_type"):
            signature += ": " + m["return_type"]
        result["types" if is_type else "callables"].append({
            "package": m["package"], "file": Path(files[m["file_id"]]["relative_path"]).name,
            "kind": kind, "name": name, "owner": m["owner"], "member_id": m["id"],
            "qualified_name": (m["owner"] + "." + name).strip("."),
            "modifiers": m["modifiers"], "signature": signature, "line": m["start_line"]})
    return result
