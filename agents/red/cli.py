"""python -m agents.red.cli shop --phase before --set seen [--products DIR] [--personas DIR] [--logs DIR] [--k N] [--query-generator mechanical|openai]
python -m agents.red.cli report --phase before [--logs DIR] [--personas DIR] [--products DIR] [--report PATH] [--classifier mechanical|openai]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from agents.search.index import SearchIndex

from . import paths
from .classify import get_classifier
from .config import load_config
from .query_gen import get_query_generator
from .report import build_report
from .schemas import Persona, Product
from .shopper import append_log, load_log, run_shop


def _flag(args: list[str], name: str) -> str | None:
    if name in args:
        i = args.index(name)
        return args[i + 1]
    return None


def _load_personas(personas_dir: Path, set_filter: str | None) -> list[Persona]:
    personas = []
    for path in sorted(personas_dir.glob("*.json")):
        persona = Persona.model_validate(json.loads(path.read_text()))
        if set_filter and set_filter != "all" and persona.set != set_filter:
            continue
        personas.append(persona)
    return personas


def _load_products(products_dir: Path | None) -> dict[str, Product]:
    index = SearchIndex(products_dir=products_dir) if products_dir else SearchIndex()
    return {p.id: p for p in index.products}


def cmd_shop(args: list[str]) -> None:
    config = load_config()
    if generator_override := _flag(args, "--query-generator"):
        config["red"]["query_generator"] = generator_override

    phase = _flag(args, "--phase") or "before"
    set_filter = _flag(args, "--set") or "all"
    k = int(_flag(args, "--k") or config["red"]["search_k"])
    products_dir = Path(p) if (p := _flag(args, "--products")) else None
    personas_dir = Path(_flag(args, "--personas") or paths.default_personas_dir())
    logs_dir = Path(_flag(args, "--logs") or paths.default_logs_dir())

    personas = _load_personas(personas_dir, set_filter)
    index = SearchIndex(products_dir=products_dir) if products_dir else SearchIndex()
    query_generator = get_query_generator(config)

    log_lines = run_shop(personas, index, query_generator, phase, k)
    append_log(log_lines, logs_dir / f"{phase}.jsonl")

    print(f"query_generator: {config['red']['query_generator']}")
    print(f"personas:        {personas_dir} (set={set_filter}, n={len(personas)})")
    print(f"products:        {index.products_dir} (n={len(index.products)})")
    print(f"log:             {logs_dir / f'{phase}.jsonl'}")
    for line in log_lines:
        print(f"  {line.persona_id}  query={line.query!r}  returned={line.returned}  chosen={line.chosen}")


def cmd_report(args: list[str]) -> None:
    config = load_config()
    if classifier_override := _flag(args, "--classifier"):
        config["red"]["classifier"] = classifier_override

    phase = _flag(args, "--phase") or "before"
    products_dir = Path(p) if (p := _flag(args, "--products")) else None
    personas_dir = Path(_flag(args, "--personas") or paths.default_personas_dir())
    logs_dir = Path(_flag(args, "--logs") or paths.default_logs_dir())
    report_path = Path(_flag(args, "--report") or paths.default_report_path())

    log_lines = load_log(logs_dir / f"{phase}.jsonl")
    personas_by_id = {p.id: p for p in _load_personas(personas_dir, "all")}
    products_by_id = _load_products(products_dir)
    classifier = get_classifier(config)

    report = build_report(log_lines, products_by_id, personas_by_id, phase, classifier)
    report_path.write_text(report.model_dump_json(indent=2))

    print(f"classifier:      {config['red']['classifier']}")
    print(f"log lines:       {len(log_lines)}")
    print(f"report:          {report_path}")
    print(f"intent clusters: {len(report.intent_clusters)}")
    print(f"never surfaced:  {len(report.never_surfaced)}")
    print(f"surfaced+lost:   {len(report.surfaced_but_lost)}")
    print(f"gaps:            {len(report.gaps)}")
    for gap in report.gaps:
        print(f"  {gap.id}  {gap.product_id}  intent={gap.intent!r}  class={gap.class_}")


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] not in ("shop", "report"):
        print("usage: python -m agents.red.cli shop|report [flags]")
        raise SystemExit(1)

    command, rest = sys.argv[1], sys.argv[2:]
    if command == "shop":
        cmd_shop(rest)
    else:
        cmd_report(rest)


if __name__ == "__main__":
    main()
