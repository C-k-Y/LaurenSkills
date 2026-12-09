"""Recompute a paired text-accuracy and generation-throughput report offline."""

import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path
from string import hexdigits


def require(condition, message):
    if not condition:
        raise ValueError(message)


def label(value, field):
    require(isinstance(value, str) and value.strip(), f"missing {field}")
    return value


def digest(value, field):
    label(value, field)
    require(len(value) == 64 and all(c in hexdigits for c in value), f"invalid SHA-256: {field}")
    return value.lower()


def ids(values, field):
    require(isinstance(values, list), f"{field} must be a list")
    unique = {label(v, field) for v in values}
    require(len(unique) == len(values), f"duplicate ID in {field}")
    return unique


def number(record, field, *, integer=False):
    value = record[field]
    types = (int,) if integer else (int, Decimal)
    require(type(value) in types and Decimal(value).is_finite() and value >= 0,
            f"{field} must be a finite nonnegative {'integer' if integer else 'number'}")
    return value


def task_ref(task):
    return {k: label(task[k], k) for k in ("run_id", "report_id", "artifact")}


def summarize(side, samples, requests):
    weights = digest(side["weights_sha256"], "weights_sha256")
    require(digest(side["loaded_weights_sha256"], "loaded_weights_sha256") == weights,
            "service loaded different weights")
    fmt = label(side["format"], "format").upper()
    require(label(side["loaded_format"], "loaded_format").upper() == fmt, "service format mismatch")
    accuracy, perf = side["accuracy"], side["performance"]
    cases = accuracy["cases"]
    require(isinstance(cases, dict) and cases.keys() == samples, "accuracy sample IDs differ from plan")
    require(all(v in ("correct", "incorrect", "missing") for v in cases.values()), "unknown verdict")
    correct = sum(v == "correct" for v in cases.values())
    attempted = number(perf, "attempted", integer=True)
    succeeded = number(perf, "succeeded", integer=True)
    require(attempted == requests and succeeded <= attempted, "performance request counts differ from plan")
    tokens = number(perf, "output_tokens", integer=True)
    seconds = number(perf, "elapsed_s")
    require(seconds > 0 and (succeeded > 0 or tokens == 0), "invalid performance totals")
    speed = Decimal(tokens) / Decimal(seconds)
    metrics = {}
    for field in ("ttft_p50_ms", "tpot_p50_ms", "peak_memory_gib"):
        metrics[field] = None if perf[field] is None else float(number(perf, field))
    weight_bytes = number(side, "weight_bytes", integer=True)
    require(weight_bytes > 0, "empty weights")
    summary = {
        "format": fmt, "weights_sha256": weights, "weight_bytes": weight_bytes,
        "service_binding": label(side["service_binding"], "service_binding"),
        "loading_evidence": label(side["loading_evidence"], "loading_evidence"),
        "accuracy": task_ref(accuracy), "performance": task_ref(perf),
        "correct": correct, "total": len(samples), "missing": sum(v == "missing" for v in cases.values()),
        "accuracy_pct": round(100 * correct / len(samples), 6), "failed_requests": attempted - succeeded,
        "attempted": attempted, "succeeded": succeeded, "output_tokens": tokens,
        "elapsed_s": float(seconds), "output_tokens_per_s": round(float(speed), 6), **metrics,
    }
    return summary


def compare(record):
    require(record["schema_version"] == 1 and type(record["schema_version"]) is int, "unknown schema_version")
    require(record["evidence_type"] in ("fixture", "measurement"), "invalid evidence_type")
    require(record["scope"] in ("lite", "full"), "invalid scope")
    samples = ids(record["holdout_ids"], "holdout_ids")
    tuning = ids(record["tuning_ids"], "tuning_ids")
    calibration = ids(record["calibration_ids"], "calibration_ids")
    require(samples and not samples.intersection(calibration | tuning), "empty or contaminated holdout")
    requests = number(record, "expected_requests", integer=True)
    require(requests > 0, "empty performance load")
    base, quant = record["baseline"], record["quantized"]
    left = summarize(base, samples, requests)
    right = summarize(quant, samples, requests)
    require(left["format"] in ("BF16", "FP16") and right["format"] not in ("BF16", "FP16", "FP32"),
            "expected a full-precision baseline and a quantized candidate")
    require(left["weights_sha256"] != right["weights_sha256"], "both services use the same weights")
    parent = digest(quant["parent_weights_sha256"], "parent_weights_sha256")
    require(parent == left["weights_sha256"], "quantized weights have a different parent")
    config = digest(quant["recipe_sha256"], "recipe_sha256")
    toolchain = label(quant["quantizer_version"], "quantizer_version")
    fingerprints = {}
    for key in ("accuracy_protocol_sha256", "hardware_runtime_sha256", "workload_sha256"):
        fingerprints[key] = digest(base[key], key)
        require(fingerprints[key] == digest(quant[key], key), f"comparison conditions differ: {key}")
    refs = [side[k] for side in (left, right) for k in ("accuracy", "performance")]
    if record["evidence_type"] == "measurement":
        evidence = [ref["artifact"] for ref in refs] + [left["loading_evidence"], right["loading_evidence"]]
        require(not any(item.lower().startswith("fixture://") for item in evidence),
                "fixture evidence in a measurement record")
    for key in ("run_id", "report_id"):
        require(len({ref[key] for ref in refs}) == len(refs), f"reused {key} across tasks")

    diff = right["correct"] - left["correct"]
    bp, qp = base["performance"], quant["performance"]
    # Compare products before rounding the displayed ratio or percentage points.
    numerator = Decimal(qp["output_tokens"]) * bp["elapsed_s"]
    denominator = Decimal(bp["output_tokens"]) * qp["elapsed_s"]
    ratio = round(float(numerator / denominator), 6) if denominator else None
    limits = record.get("thresholds")
    status = "not_assessed"
    if left["failed_requests"] or right["failed_requests"] or ratio is None:
        status = "incomplete"
    if limits is not None:
        loss = number(limits, "max_accuracy_loss_pp")
        gain = number(limits, "min_throughput_ratio")
        require(loss <= 100 and gain > 0, "invalid thresholds")
        if status != "incomplete":
            meets = -100 * diff <= loss * len(samples) and numerator >= gain * denominator
            status = "pass" if meets else "fail"
    return {
        "evidence_type": record["evidence_type"], "scope": record["scope"],
        "model_revision": label(record["model_revision"], "model_revision"),
        "parent_weights_sha256": parent, "recipe_sha256": config, "quantizer_version": toolchain,
        **fingerprints, "baseline": left, "quantized": right,
        "accuracy_delta_pp": round(100 * diff / len(samples), 6), "throughput_ratio": ratio,
        "thresholds": None if limits is None else {"max_accuracy_loss_pp": float(loss),
                                                   "min_throughput_ratio": float(gain)},
        "threshold_status": status,
    }


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    args = parser.parse_args()
    try:
        record = json.loads(args.record.read_text(encoding="utf-8-sig"), parse_float=Decimal,
                            object_pairs_hook=unique_keys)
        report = compare(record)
        print(json.dumps(report, indent=2, ensure_ascii=True, allow_nan=False))
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError) as error:
        parser.exit(2, f"invalid comparison: {error}\n")


if __name__ == "__main__":
    main()
