"""One-command pipeline (Member 6).

python -m src.pipeline                      offline run from data/raw (default)
python -m src.pipeline collect --estimate   how many OpenAlex works the scope holds
python -m src.pipeline collect              online collection
python -m src.pipeline collect --sample 10  10-record download into sample_run/
python -m src.pipeline stage clean          re-run one stage from saved files
python -m src.pipeline trace --random 3     trace final rows back to raw
python -m src.pipeline demo                 full run on SYNTHETIC data in demo_run/
"""
import argparse
import os
import shutil
import sys
from pathlib import Path

from . import cleaning, collect, files, integration, profiling, scraping, text_processing, transformation
from . import visualization
from .api import CollectionError, HttpClient
from .common import Context, load_env
from .logging_utils import get_logger, setup_logging
from .provenance import random_keys, trace
from .publishing import publish

CODE_ROOT = Path(__file__).resolve().parents[1]


def verify_raw(ctx):
    problems = files.verify_manifest(ctx.root)
    if problems:
        raise SystemExit("Raw verification failed:\n  " + "\n  ".join(problems[:20]))
    get_logger().info("raw files verified: %d", len(files.read_manifest(ctx.root)))


def is_synthetic(ctx):
    return any(files.latest_run(ctx.root, s).get("synthetic") for s in ("ror", "wikipedia", "openalex", "crossref"))


STAGES = [
    ("verify_raw", verify_raw),
    ("parse_ror", files.parse_ror),
    ("parse_wikipedia", scraping.parse_wikipedia),
    ("extract", collect.extract_works),
    ("clean", cleaning.run_cleaning),
    ("text", text_processing.build_text_features),
    ("integrate", integration.integrate),
    ("transform", transformation.prepare_works),
    ("terms", text_processing.build_top_terms),
    ("statistics", transformation.build_statistics),
    ("figures", lambda ctx: visualization.build_figures(ctx, is_synthetic(ctx))),
    ("profile", lambda ctx: profiling.build_reports(ctx, is_synthetic(ctx))),
    ("publish", lambda ctx: publish(ctx, is_synthetic(ctx))),
]


def run(ctx, only=None):
    verify_raw(ctx)
    synthetic = is_synthetic(ctx)
    if synthetic and ctx.root == CODE_ROOT:
        raise SystemExit("Synthetic data cannot be run in the project root.")
    for name, function in STAGES[1:]:
        if only and name != only:
            continue
        get_logger().info("stage start %s", name)
        function(ctx)
        get_logger().info("stage end %s", name)


def run_collection(ctx, args):
    load_env(ctx.root)
    sources = args.only or ["ror", "wikipedia", "openalex", "crossref"]
    email = os.environ.get("CONTACT_EMAIL", "")
    if "@" not in email:
        raise SystemExit("Set CONTACT_EMAIL in .env (copy .env.example).")
    if {"openalex"} & set(sources) and not os.environ.get("OPENALEX_API_KEY"):
        raise SystemExit("Set OPENALEX_API_KEY in .env (free key: openalex.org/settings/api).")
    if "wikipedia" in sources and not args.sample and ctx.config["http"]["min_delay_seconds"] < 1:
        raise ValueError("Wikipedia collection requires http.min_delay_seconds of at least 1")
    client = HttpClient(ctx.config["http"], email)

    if args.sample:  # defense: download 10 records without touching the official raw data
        if args.sample > 100:
            raise SystemExit("--sample is limited to 100 records")
        sample = Context(ctx.root / "sample_run", ctx.root / "config.yaml")
        setup_logging(sample.root)
        sample.interim("").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ctx.interim("ror_universities.csv"), sample.interim("ror_universities.csv"))
        sample.config["collection"]["crossref_lookup_limit"] = args.sample
        collect.collect_openalex(sample, client, args.sample)
        collect.collect_crossref(sample, client, args.sample)
        get_logger().info("sample saved under sample_run/data/raw, requests=%d", client.requests_made)
        return

    if "ror" in sources or not ctx.interim("ror_universities.csv").exists():
        if args.refresh or not has_complete(ctx, "ror"):
            files.collect_ror(ctx, client)
        files.parse_ror(ctx)
    if args.estimate:
        totals = collect.estimate(ctx, client)
        per_page = ctx.config["collection"]["openalex_per_page"]
        for year, total in totals.items():
            print(f"{year}: {total} works")
        total = sum(totals.values())
        print(f"Total {total} works, about {total // per_page + len(totals)} OpenAlex requests.")
        return
    if "wikipedia" in sources:
        scraping.collect_wikipedia(ctx, client)
    for source, function in (("openalex", collect.collect_openalex), ("crossref", collect.collect_crossref)):
        if source not in sources:
            continue
        if has_complete(ctx, source) and not args.refresh:
            previous = files.latest_run(ctx.root, source)
            if previous.get("years") != ctx.years():
                raise SystemExit(f"{source} raw data covers {previous.get('years')}; use --refresh for a new scope.")
            get_logger().info("%s: complete snapshot exists, not downloading again", source)
            continue
        function(ctx, client)
    get_logger().info("collection finished, requests=%d", client.requests_made)


def has_complete(ctx, source):
    try:
        return files.latest_run(ctx.root, source)["status"] == "complete"
    except FileNotFoundError:
        return False


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m src.pipeline", description="Project 23 pipeline")
    parser.add_argument("command", nargs="?", default="run",
                        choices=["run", "collect", "stage", "trace", "demo", "import-raw"])
    parser.add_argument("name", nargs="?", help="stage name for 'stage'")
    parser.add_argument("--root", default=str(CODE_ROOT), help="project root holding data/ and reports/")
    parser.add_argument("--only", nargs="+", choices=["ror", "wikipedia", "openalex", "crossref"])
    parser.add_argument("--estimate", action="store_true")
    parser.add_argument("--sample", type=int, default=0)
    parser.add_argument("--refresh", action="store_true", help="download a new snapshot even if one exists")
    parser.add_argument("--ror-zip")
    parser.add_argument("--ror-url", default="https://doi.org/10.5281/zenodo.6347574")
    parser.add_argument("--ror-retrieved", default="")
    parser.add_argument("--wiki-html")
    parser.add_argument("--wiki-retrieved", default="")
    parser.add_argument("--table", default="works")
    parser.add_argument("--key")
    parser.add_argument("--random", type=int, default=0)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args(argv)

    if args.command == "demo":
        from .demo_data import build_demo
        root = CODE_ROOT / "demo_run"
        build_demo(CODE_ROOT, root)
        setup_logging(root)
        run(Context(root))
        return 0

    root = Path(args.root).resolve()
    ctx = Context(root)
    if args.command == "trace":
        keys = random_keys(ctx, args.random, args.seed) if args.random else [args.key]
        if not keys[0]:
            parser.error("trace needs --key or --random N")
        for key in keys:
            print(trace(ctx, args.table, key), "\n")
        return 0

    setup_logging(ctx.root)
    try:
        if args.command == "import-raw":
            if not (args.ror_zip and args.wiki_html and args.ror_retrieved and args.wiki_retrieved):
                parser.error("import-raw needs --ror-zip --ror-retrieved --wiki-html --wiki-retrieved")
            files.import_existing(ctx.root, args.ror_zip, args.ror_url, args.ror_retrieved, args.wiki_html,
                                  args.wiki_retrieved)
            files.parse_ror(ctx)
            scraping.parse_wikipedia(ctx)
        elif args.command == "collect":
            run_collection(ctx, args)
        elif args.command == "stage":
            names = [name for name, _ in STAGES]
            if args.name not in names:
                parser.error(f"stage must be one of: {', '.join(names)}")
            run(ctx, only=args.name) if args.name != "verify_raw" else verify_raw(ctx)
        else:
            run(ctx)
    except (CollectionError, FileNotFoundError, ValueError) as error:
        get_logger().error("%s", error)
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
