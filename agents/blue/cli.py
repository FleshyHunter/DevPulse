"""python -m agents.blue.cli adapt [--report PATH] [--products DIR] [--proposals DIR] [--drafter mechanical|openai]
python -m agents.blue.cli apply [--proposals DIR] [--products DIR]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from . import paths
from .config import load_config
from .drafter import get_drafter
from .schemas import Product, Report
from .triage import load_existing_by_gap, run_triage
from .apply import apply_approved
from .reindex import trigger_reindex


def _flag(args: list[str], name: str) -> str | None:
    if name in args:
        i = args.index(name)
        return args[i + 1]
    return None


def _load_products(products_dir: Path) -> dict[str, Product]:
    products: dict[str, Product] = {}
    for path in sorted(products_dir.glob("*.json")):
        product = Product.model_validate(json.loads(path.read_text()))
        products[product.id] = product
    return products


def cmd_adapt(args: list[str]) -> None:
    config = load_config()
    if drafter_override := _flag(args, "--drafter"):
        config["blue"]["drafter"] = drafter_override

    report_path = Path(_flag(args, "--report") or paths.default_report_path())
    products_dir = Path(_flag(args, "--products") or paths.default_products_dir())
    proposals_dir = Path(_flag(args, "--proposals") or paths.default_proposals_dir())
    proposals_dir.mkdir(exist_ok=True, parents=True)

    report = Report.model_validate(json.loads(report_path.read_text()))
    products = _load_products(products_dir)
    existing = load_existing_by_gap(proposals_dir)
    drafter = get_drafter(config)

    proposals = run_triage(report, products, drafter, existing)

    for proposal in proposals:
        (proposals_dir / f"{proposal.id}.json").write_text(proposal.model_dump_json(indent=2))

    print(f"drafter:   {config['blue']['drafter']}")
    print(f"report:    {report_path}")
    print(f"products:  {products_dir}")
    print(f"proposals: {proposals_dir}")
    for proposal in proposals:
        print(f"  {proposal.id}  gap={proposal.gap_id}  action={proposal.action}  status={proposal.status}")


def cmd_apply(args: list[str]) -> None:
    config = load_config()
    products_dir = Path(_flag(args, "--products") or paths.default_products_dir())
    proposals_dir = Path(_flag(args, "--proposals") or paths.default_proposals_dir())

    reindex_cfg = config["blue"]["reindex"]

    def reindex_fn() -> str:
        return trigger_reindex(reindex_cfg["server_url"], reindex_cfg["timeout_seconds"])

    applied = apply_approved(proposals_dir, products_dir, reindex_fn=reindex_fn)
    print(f"applied {len(applied)} proposal(s): {applied}")


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] not in ("adapt", "apply"):
        print("usage: python -m agents.blue.cli adapt|apply [flags]")
        raise SystemExit(1)

    command, rest = sys.argv[1], sys.argv[2:]
    if command == "adapt":
        cmd_adapt(rest)
    else:
        cmd_apply(rest)


if __name__ == "__main__":
    main()
