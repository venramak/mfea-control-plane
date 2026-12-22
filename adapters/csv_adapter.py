"""Convert a one-row-per-asset catalog export (CSV) into an MFEA registry fragment (JSON).

Columns: asset_id,type,concept,owner,state,version,expires,purposes,classification,
         derived_from,freshness,valid_from,valid_to,contested   (lists separated by ';')
Rows that fail the asset schema are reported on stderr and left out; nothing is guessed.
"""
import csv, json, sys
from pathlib import Path
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
V = Draft202012Validator(json.loads((ROOT / "schemas" / "asset.schema.json").read_text()))


def split(v): return [x for x in (v or "").split(";") if x]


def main(path):
    assets, concepts, bad = {}, {}, 0
    for row in csv.DictReader(open(path, newline="")):
        a = {"type": row["type"], "concept": row["concept"], "owner": row["owner"] or "unassigned", "state": row["state"],
             "version": row["version"], "purposes": split(row["purposes"]), "classification": row["classification"],
             "freshness": row["freshness"] or "Fresh"}
        for k_csv, k in [("expires", "certification_expires"), ("valid_from", "valid_from"), ("valid_to", "valid_to")]:
            if row.get(k_csv):
                a[k] = row[k_csv]
        if row.get("derived_from"):
            a["derived_from"] = split(row["derived_from"])
        errs = [e.message for e in V.iter_errors(a)]
        if errs:
            print(f"skip {row['asset_id']}: {errs}", file=sys.stderr); bad += 1; continue
        assets[row["asset_id"]] = a
        if row.get("contested", "").lower() in ("yes", "true", "1"):
            concepts[row["concept"]] = {"contested": True}
    json.dump({"assets": assets, "concepts": concepts}, sys.stdout, indent=2)
    print(f"\n{len(assets)} assets mapped, {bad} skipped", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1])
