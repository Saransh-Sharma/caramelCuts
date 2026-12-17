"""Regenerate a held-out stress panel from Gradium's CC BY 4.0 test set."""
from collections import defaultdict
import hashlib
import json
import pyarrow.parquet as pq
from assets import GRADIUM, ROOT, fetch

READINGS = {
    "abbreviations": "Turn left onto Fifth Avenue.",
    "alnum_codes": "The batch code is L two two zero eight K seven.",
    "currency": "The fee is two hundred fifty dollars.",
    "files_urls": "Send it to support at example dot com.",
    "hash_numbers": "Model number K X three hundred is discontinued.",
    "math_symbols": "Press control plus C to copy.",
    "mixed_fields": "Case C S two zero two six zero eight one three is at step three of seven.",
    "order_numbers": "Order seven seven four one eight nine zero was refunded today.",
    "ordinals": "The second season starts in May.",
    "percents": "Fill the tank three quarters full.",
    "phones": "Emergency, call nine nine nine or one one two.",
    "plain_dates": "The company was founded in nineteen ninety eight.",
    "quantities": "The recipe serves four people.",
    "ranges": "Sizes small to extra large are back in stock.",
    "short_replies": "Paid nineteen dollars and ninety nine cents.",
    "slashed_dates": "Your subscription ends March third twenty twenty seven.",
    "temperature": "Cook the chicken to an internal seventy four degrees Celsius.",
    "times": "The call lasted one minute and forty two seconds.",
    "units": "The room is three point five meters by four point two meters.",
    "versions": "Version ten point zero point one nine zero four five is Windows ten.",
}


if __name__ == "__main__":
    groups = defaultdict(list)
    for record in pq.read_table(fetch("gradium.parquet", *GRADIUM)).to_pylist():
        groups[record["category"]].append(record)
    assert groups.keys() == READINGS.keys()
    out = ROOT / "Benchmarks/Corpus"
    items, entities = [], {}
    for category, examples in sorted(groups.items()):
        ex = min(examples, key=lambda r: hashlib.sha256(r["id"].encode()).digest())
        items.append({key: ex[key] for key in ["id", "text", "category"]} | {
            "mode": "live", "tone": "normal", "reference": READINGS[category]})
        entities[ex["id"]] = ex["entities"]
    (out / "stress.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in items))
    (out / "stress-entities.json").write_text(json.dumps(entities, ensure_ascii=False, indent=2) + "\n")
