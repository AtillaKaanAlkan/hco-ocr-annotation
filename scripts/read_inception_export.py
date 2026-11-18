"""Read annotations exported from INCEpTION as UIMA CAS JSON.

Prints, for each file, the entities and the relations between them, and
can write them to a JSON Lines file for later use.

Usage:
    pip install dkpro-cassis
    python scripts/read_inception_export.py path/to/export/*.json --out annotations.jsonl

The layer and feature names must match the project setup described in
docs/inception_guide.md: a span layer "Entity" with a feature "category",
and a relation layer "EntityRelation" with a feature "label".
"""

import argparse
import json
from pathlib import Path

from cassis import load_cas_from_json


def find_type(cas, short_name):
    """Custom layers get a prefix in the type system (e.g. webanno.custom.Entity)."""
    for t in cas.typesystem.get_types():
        if t.name.split(".")[-1] == short_name:
            return t.name
    return None


def read_file(path):
    with open(path, "rb") as f:
        cas = load_cas_from_json(f)

    entity_type = find_type(cas, "Entity")
    relation_type = find_type(cas, "EntityRelation")
    if entity_type is None:
        raise SystemExit(f"{path}: no 'Entity' layer found. Check the layer names in the project.")

    entities, index = [], {}
    for fs in cas.select(entity_type):
        index[fs.xmiID] = len(entities)
        entities.append(
            {"id": len(entities), "begin": fs.begin, "end": fs.end, "text": fs.get_covered_text(), "category": fs.get("category")}
        )

    relations = []
    if relation_type is not None:
        for fs in cas.select(relation_type):
            # Governor = where the arrow starts, Dependent = where it points
            relations.append(
                {"source": index.get(fs.Governor.xmiID), "target": index.get(fs.Dependent.xmiID), "label": fs.get("label")}
            )

    return {"document": Path(path).stem, "entities": entities, "relations": relations}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="+", help="UIMA CAS JSON files exported from INCEpTION")
    parser.add_argument("--out", help="write all documents to this JSON Lines file")
    args = parser.parse_args()

    docs = [read_file(p) for p in args.files]
    for d in docs:
        print(f"{d['document']}: {len(d['entities'])} entities, {len(d['relations'])} relations")
        for r in d["relations"][:10]:
            src, tgt = d["entities"][r["source"]], d["entities"][r["target"]]
            print(f"   {src['text']!r} --{r['label']}--> {tgt['text']!r}")

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            for d in docs:
                f.write(json.dumps(d, ensure_ascii=False) + "\n")
        print("wrote", args.out)


if __name__ == "__main__":
    main()
