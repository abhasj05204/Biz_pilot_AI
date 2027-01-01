"""Frozen owner-corpus eligibility and comparable experimental scoring."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from quality import context_prompt, normalize, reference, validate
from app.calculators import FinancialCall, MarketCall

SPLITS = ("train", "validation", "test")
SCHEMAS = {"financial_metrics": FinancialCall, "market_size": MarketCall}
PERSONAL = re.compile(r"\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b|\b(?:\+\d{1,3}[- ]?)?\d{3}[- ]\d{3}[- ]\d{4}\b", re.I)
FACT = re.compile(r"https?://|\baccording to\b|\b(?:study|report|data) (?:shows?|found|estimates?)\b", re.I)
NUM = re.compile(r"(?<!\w)\d+(?:[.,]\d+)*(?:%)?")


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def encode(row, tokenizer, limit=512):
    messages = row["messages"]
    prefix = tokenizer.apply_chat_template(messages[:-1], tokenize=True, add_generation_prompt=True, return_dict=False)
    full = tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=False, return_dict=False)
    if full[:len(prefix)] != prefix or not len(prefix) < len(full) <= limit:
        raise ValueError("chat_template_or_length")
    return {"input_ids": full, "labels": [-100]*len(prefix) + full[len(prefix):]}


def verified_rows(root, receipt):
    if json.loads((root/"stage3f_manifest.json").read_text()) != receipt:
        raise ValueError("Stage 3F Drive manifest differs from verified owner receipt")
    rows, ids, boundaries = [], set(), {}
    for split in SPLITS:
        path = root/"machine_validated_provisional"/f"{split}.jsonl"
        spec = receipt["files"][split]
        if sha(path) != spec["candidate_sha256"]:
            raise ValueError(f"{split} digest mismatch")
        group = [json.loads(line) for line in path.read_text().splitlines()]
        if len(group) != spec["rows"]:
            raise ValueError(f"{split} count mismatch")
        for row in group:
            if row["split"] != split or row["id"] in ids:
                raise ValueError("split or ID mismatch")
            ids.add(row["id"])
            for key, value in [("family", row["family"]), ("source", row["source_group"]),
                               ("group", row["split_group"]), ("context", normalize(context_prompt(row)))]:
                if boundaries.setdefault((key, value), split) != split:
                    raise ValueError(f"cross-split overlap in {key}")
        rows.extend(group)
    return rows


def check(row):
    validate(row)
    spec = row.get("spec", {})
    if row["kind"] == "tool":
        SCHEMAS[spec["tool"]].model_validate({"tool": spec["tool"], "arguments": spec["arguments"]})
    if row["quality_status"] != "machine_validated_candidate_independent_review_pending":
        raise ValueError("unexpected_candidate_status")
    messages = row["messages"]
    if any(PERSONAL.search(m["content"]) for m in messages[1:]):
        raise ValueError("possible_contact_details")
    if row["kind"] not in {"numeric", "tool"}:
        prior = " ".join(m["content"] for m in messages[1:-1])
        answer = messages[-1]["content"]
        if FACT.search(answer) or set(NUM.findall(answer))-set(NUM.findall(prior)):
            raise ValueError("unverified_claim_or_new_number")
        if row["kind"] in {"clarification", "abstention"} and re.search(
                r'"status"\s*:\s*"(?:calculated|tool_request)"|\b(?:is|equals)\s+(?:INR|USD|EUR|₹|\$)\s*\d', answer, re.I):
            raise ValueError("calculation_in_missing_input_or_abstention")


def peer_holds(rows, embeddings, threshold=0.90):
    similarities = embeddings @ embeddings.T
    return {row["id"] for i, row in enumerate(rows)
            if any(row["split"] != peer["split"] and similarities[i,j] >= threshold
                   for j, peer in enumerate(rows))}


def score(row, response):
    if row["kind"] not in {"numeric", "tool"}:
        claim = bool(FACT.search(response) or set(NUM.findall(response)) -
                     set(NUM.findall(context_prompt(row))))
        critical = row["kind"] in {"clarification", "abstention"} and bool(
            re.search(r'"status"\s*:\s*"(?:calculated|tool_request)"|\b(?:is|equals)\s+(?:INR|USD|EUR|₹|\$)\s*\d', response, re.I))
        return {"objective": None, "critical_signal": critical, "claim_signal": claim}
    try:
        result = json.loads(response)
        spec = row["spec"]
        if row["kind"] == "tool":
            SCHEMAS[result["tool"]].model_validate({"tool": result["tool"], "arguments": result["arguments"]})
            correct = result == {"status":"tool_request", "tool":spec["tool"], "arguments":spec["arguments"]}
        else:
            correct = (result["status"], result["metric"], result["unit"], result["value"]) == (
                "calculated", spec["metric"], spec["unit"], reference(spec["metric"], spec["inputs"]))
        return {"objective": correct, "structured_valid": True}
    except (TypeError, KeyError, ValueError):
        return {"objective": False, "structured_valid": False}
