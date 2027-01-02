"""CPU-only, aggregate diagnostics of saved Stage 4 V4 predictions.

No training, GPU, protected holdout, network/model calls, or raw export.
The historical strict score remains unchanged.
"""
from collections import Counter
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

RUN = "aae8baac6d9596023c688898987d9b622ad1a30bbdefd5d82b28440d9df8ae5a"
ADAPTERS = {
    "V1": ("qlora_synthetic_pilot_v1", "765eba5d78a405f7c9435cf135bb14b1a0c5c3f3146cea338de890218e6f36d7"),
    "V2": ("qlora_tool_strategy_v2", "c9734a314a0692d3e7e0d6eae25474910533cb42684c79d8ce9423a1c92bf776"),
    "V3": ("qlora_tool_strategy_v3_schema", "cea91ba74672ad3e8813bf75e2a0094d031025f7f1ac5c27f99a5e3fb92f9bbf"),
}
MODELS = ("Base_Qwen", "V1", "V2", "V3", "V4")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def file_map(path):
    return {p.relative_to(path).as_posix(): sha(p) for p in path.rglob("*")
            if p.is_file() and p.name != "receipt.json"}


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def number_equal(a, b):
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    try:
        da, db = Decimal(str(a)), Decimal(str(b))
        return da.is_finite() and db.is_finite() and da == db
    except (InvalidOperation, ValueError, TypeError):
        return False


def parse(text):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    try:
        v = json.loads(text, object_pairs_hook=unique,
                       parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite")))
        return v if isinstance(v, dict) else None
    except (ValueError, TypeError):
        return None


def diagnose(row, prediction):
    """Return labels only. Formatting diagnostics are not alternate accepted scores."""
    if row["kind"] not in ("numeric", "tool"):
        return ["subjective_review_pending"]
    response = prediction["response"]
    obj = parse(response)
    flags = []
    if obj is None:
        # Detect only complete fenced JSON, never arbitrary substring extraction.
        fenced = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", response, re.I|re.S)
        if not fenced or (obj := parse(fenced[1])) is None:
            return ["invalid_or_nonobject_json"]
        flags.append("fenced_json")
    spec = row["spec"]
    expected_status = "calculated" if row["kind"] == "numeric" else "tool_request"
    if obj.get("status") != expected_status:
        flags.append("wrong_or_missing_status")
    if row["kind"] == "numeric":
        for field in ("metric", "unit"):
            if obj.get(field) != spec[field]:
                flags.append("wrong_or_missing_"+field)
        if "value" not in obj:
            flags.append("missing_value")
        elif not number_equal(obj["value"], spec["expected"]):
            flags.append("wrong_numeric_value")
        elif obj["value"] != spec["expected"] or type(obj["value"]) is not type(spec["expected"]):
            flags.append("numeric_representation_only")
    else:
        if obj.get("tool") != spec["tool"]:
            flags.append("wrong_or_missing_tool")
        args = obj.get("arguments")
        expected = spec["arguments"]
        if not isinstance(args, dict) or args.keys() != expected.keys():
            flags.append("wrong_argument_keys")
        elif not all(number_equal(args[k], v) for k, v in expected.items()):
            flags.append("wrong_argument_values")
        elif args != expected or any(type(args[k]) is not type(v) for k,v in expected.items()):
            flags.append("argument_representation")
        if set(obj) != {"status", "tool", "arguments"}:
            flags.append("extra_or_missing_tool_keys")
    if not flags and prediction["objective"] is False:
        flags.append("strict_schema_or_evaluator_difference")
    return flags or ["no_secondary_issue"]


def aggregate(root, run_id=RUN):
    # No globbing outside the explicitly identified experimental run.
    if not re.fullmatch("[a-f0-9]{64}", run_id):
        raise ValueError("Invalid run ID")
    out = root / "Stage4_V4_Experimental" / run_id
    report = json.loads((out/"stage4_report.json").read_text())
    frozen = out/"private_test.json"
    digest = sha(frozen)
    if digest != report["dataset"]["sha256"]["test"]:
        raise ValueError("Frozen test digest differs from report")
    rows = json.loads(frozen.read_text())
    ids = {r["id"] for r in rows}
    if len(ids) != len(rows) or len(rows) != report["dataset"]["eligible"]["test"] or any(r["split"] != "test" for r in rows):
        raise ValueError("Frozen test row count, IDs or split mismatch")
    config = report["configuration"]
    results = {}
    for name in MODELS:
        expected = report["evaluation"]["models"].get(name, {})
        if expected.get("status") != "evaluated":
            results[name] = {"status": "unavailable_in_original_report"}
            continue
        path = None
        if name in ADAPTERS:
            directory, checksum = ADAPTERS[name]
            path = root/"models"/directory/"adapter"
            if not (path/"adapter_model.safetensors").is_file() or sha(path/"adapter_model.safetensors") != checksum:
                raise ValueError("Historical adapter identity mismatch: "+name)
        if name == "V4":
            path = out/"best_adapter"
            if file_map(path) != report["training"]["adapter_files"]:
                raise ValueError("V4 adapter identity mismatch")
        identity = fingerprint({"model":config["base"],"revision":config["revision"],
             "generation":report["evaluation"]["generation"],"test":digest,
             "adapter":file_map(path) if path else None, "precision":report["evaluation"]["precision"],
             "torch":config["packages"]["torch"]})
        preds = json.loads((out/f"private_eval_{name}_{identity}.json").read_text())
        if preds.keys() != ids:
            raise ValueError("Incomplete prediction set: "+name)
        objective = [preds[r["id"]] for r in rows if r["kind"] in ("numeric","tool")]
        checks = {
            "rows": len(rows), "objective_total": len(objective),
            "objective_correct": sum(p["objective"] is True for p in objective),
            "structured_valid": sum(bool(p.get("structured_valid")) for p in preds.values()),
            "subjective_pending": len(rows)-len(objective),
            "critical_signal_count": sum(bool(p.get("critical_signal")) for p in preds.values()),
            "unsupported_claim_signal_count": sum(bool(p.get("claim_signal")) for p in preds.values()),
        }
        if any(checks[k] != expected[k] for k in checks):
            raise ValueError("Original aggregate mismatch: "+name)
        failures, by_language, secondary_flags = Counter(), Counter(), Counter()
        for row in rows:
            p = preds[row["id"]]
            if row["kind"] in ("numeric","tool") and type(p["objective"]) is not bool:
                raise ValueError("Invalid objective scoring marker")
            if row["kind"] in ("numeric","tool") and p["objective"] is False:
                failures[row["kind"]] += 1
                by_language[row["language"]] += 1
                secondary_flags.update(diagnose(row, p))
        results[name] = {"status":"diagnosed", "unchanged_original_scores":checks,
            "failed_objective_by_kind":dict(failures), "failed_objective_by_language":dict(by_language),
            "secondary_failure_flags_nonexclusive":dict(secondary_flags)}
    return {"experimental_run_id":run_id,"test_sha256":digest,"models":results,
            "protected_evaluation_accessed":False,
            "review_scope":"Aggregate diagnostics of stored outputs only. Flags can overlap. Numeric equivalence is exact decimal equality, not relaxed acceptance. Intent and subjective quality require human review.",
            "promotion":"Not approved; independent acceptance pending"}


def export(root, run_id=RUN):
    result = aggregate(root, run_id)
    out = root/"Stage4_V4_Experimental"/run_id/"stage4_closeout_diagnostics.zip"
    temp = out.with_suffix(".tmp")
    with ZipFile(temp, "w", ZIP_DEFLATED) as z:
        z.writestr("aggregate_diagnostics.json", json.dumps(result, indent=2, sort_keys=True))
    temp.replace(out)
    return out, result
