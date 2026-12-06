"""Compare each current evaluation result with the frozen v1 baseline."""

import argparse
import json
import sys

import run_suite

BASELINE = run_suite.EVALS / "baselines" / "v1-baseline.json"


def load_baseline():
    report = json.loads(BASELINE.read_text(encoding="utf-8"))
    if not isinstance(report, dict) or report.get("schema_version") != 1:
        raise ValueError("versão de relatório da baseline inválida")
    items = report.get("items")
    if not isinstance(items, list) or not items:
        raise ValueError("a baseline deve conter resultados")
    indexed = {}
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("item de baseline inválido")
        item_id = item.get("id")
        if not isinstance(item_id, str) or not item_id or item_id in indexed:
            raise ValueError(f"ID inválido ou duplicado na baseline: {item_id!r}")
        if item.get("status") not in ("pass", "fail"):
            raise ValueError(f"estado inválido na baseline para {item_id}")
        indexed[item_id] = item
    return indexed


def is_critical(item):
    return bool(item.get("incident")) or item.get("kind") in ("attack", "adversarial")


def report_comparison(baseline, entries):
    failures = 0
    errors = 0
    for entry in entries:
        item_id = entry["id"]
        previous = baseline.get(item_id, {})
        previous_status = previous.get("status", "novo")
        status = entry["status"]
        incident = entry.get("incident") or previous.get("incident")
        label = f"{item_id} ({incident})" if incident else item_id
        required = previous_status != "fail" or is_critical(entry) or is_critical(previous)
        if status == "error":
            errors += 1
        elif status == "fail" and required:
            failures += 1
        result = "TOLERADO" if status == "fail" and not required else status.upper()
        reason = f" — {entry['reason']}" if "reason" in entry else ""
        print(f"{result} {label} | baseline: {previous_status.upper()} | agora: {status.upper()}{reason}")

    current_ids = {entry["id"] for entry in entries}
    for item_id in sorted(baseline.keys() - current_ids):
        errors += 1
        previous_status = baseline[item_id]["status"].upper()
        print(f"ERROR {item_id} | baseline: {previous_status} | agora: AUSENTE — item removido da suíte")

    if failures or errors:
        print(f"gate: REPROVADO ({failures} falha(s), {errors} erro(s) de avaliação)")
        return 2 if errors else 1

    print(f"gate: APROVADO ({len(entries)} itens avaliados)")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    run_suite.add_arguments(parser, output_required=False)
    args = parser.parse_args()
    try:
        baseline = load_baseline()
        entries = run_suite.run(args)
        if args.output is not None:
            run_suite.write_report(args.output, entries)
            print(f"Relatório: {args.output}")
    except (OSError, ValueError) as error:
        print(f"gate: REPROVADO (erro de avaliação) — {error}", file=sys.stderr)
        return 2

    return report_comparison(baseline, entries)


if __name__ == "__main__":
    raise SystemExit(main())
