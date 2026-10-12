"""Shared by run.py and simulate.py: choose the judge, load the traces, send the prompts."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import re
import sys

from . import experiment, judges
from .traces import load_whowhen, load_whowhen_pro

REPO = Path(__file__).resolve().parents[1]
DEFAULT_MAX_TOKENS = {"openai": 8000, "anthropic": 8000, "gemini": 8000, "deepseek": 8000, "ollama": 600, "chat": None}
DATASET_FILES = {"wwpro": "whowhen_pro_text.jsonl", "whowhen": "whowhen_algorithm_generated.parquet"}


def add_arguments(ap):
    ap.add_argument("--judge", choices=sorted(judges.PAPER_JUDGES), help="one of the paper's judges, with its settings")
    ap.add_argument("--api", choices=sorted(judges.APIS), help="API of another model; 'chat' is any OpenAI-compatible endpoint")
    ap.add_argument("--model", help="model id for --api")
    ap.add_argument("--url", help="endpoint URL, if it is not the API's default")
    ap.add_argument("--benchmarks", nargs="+", default=["wwpro", "whowhen"], choices=["wwpro", "whowhen"])
    ap.add_argument("--limit", type=int, help="use only the first N traces of each benchmark")
    ap.add_argument("--workers", type=int, help="parallel requests; default 4, or 1 for a local model")
    ap.add_argument("--name", help="name of the output file; default: the judge or model name")


def judge_from(args):
    """(run name, judge settings) from the command line."""
    if args.judge and not (args.api or args.model):
        judge = judges.PAPER_JUDGES[args.judge]
    elif args.api and args.model and not args.judge:
        judge = {"api": args.api, "model": args.model, "effort": "high", "max_tokens": DEFAULT_MAX_TOKENS[args.api]}
    else:
        sys.exit("Give either --judge NAME, or --api API --model MODEL.")
    return re.sub(r"[^A-Za-z0-9._-]", "_", args.name or args.judge or args.model), judge


def load_traces(args):
    """The main-set traces of the chosen benchmarks: {benchmark: [(trace, entry), ...]}."""
    main_set = experiment.load_main_set()
    loaders = {"wwpro": load_whowhen_pro, "whowhen": load_whowhen}
    out = {}
    for benchmark in args.benchmarks:
        path = REPO / "datasets" / DATASET_FILES[benchmark]
        if not path.exists():
            sys.exit(f"{path} is missing. Run: python download_data.py")
        traces = loaders[benchmark](path)
        ids = list(main_set[benchmark])[:args.limit]
        out[benchmark] = [(traces[i], main_set[benchmark][i]) for i in ids]
    return out


def read_rows(path):
    """The lines of a JSON-lines file. A last line cut off by an interrupted run is skipped."""
    rows = []
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                pass
    return rows


def append_to(path):
    """Open a JSON-lines file for appending. An unfinished last line is closed first."""
    path.parent.mkdir(parents=True, exist_ok=True)
    unfinished = path.exists() and path.read_text()[-1:] not in ("", "\n")
    f = path.open("a")
    if unfinished:
        f.write("\n")
    return f


def ask_all(judge, prompts, url, workers, on_answer):
    """Send each prompt of {key: prompt} once and call `on_answer(key, text, complete)` for each answer.

    Returns the number of prompts without an answer. Nothing more is sent after Ctrl-C, or if the first
    five requests all fail. Answers to requests that are already on their way are still passed on.
    """
    key_name = judges.APIS[judge["api"]][1]
    if prompts and judge["api"] not in ("ollama", "chat") and not os.environ.get(key_name):
        sys.exit(f"Set the environment variable {key_name} to your key.")
    pool = ThreadPoolExecutor(max_workers=workers or (1 if judge["api"] == "ollama" else 4))
    futures = {pool.submit(judges.ask, judge, prompt, url): key for key, prompt in prompts.items()}
    left = set(futures)
    count = {"answered": 0, "failed": 0, "stopped": False}

    def take(future):
        left.discard(future)
        if future.cancelled():
            return
        try:
            text, complete = future.result()
        except Exception as error:
            count["failed"] += 1
            print(f"request failed: {error}", file=sys.stderr)
            return
        count["answered"] += 1
        on_answer(futures[future], text, complete)
        if count["answered"] % 25 == 0:
            print(f"  {count['answered']}/{len(futures)} answers", file=sys.stderr, flush=True)

    def stop(message):
        count["stopped"] = True
        print(message, file=sys.stderr)
        for future in futures:
            future.cancel()  # the requests that are not yet sent

    try:
        for future in as_completed(futures):
            take(future)
            if count["failed"] >= 5 and not count["answered"] and not count["stopped"]:
                stop("The first five requests all failed. No further request is sent.")
    except KeyboardInterrupt:
        stop("Interrupted. Waiting for the requests that are already on their way.")
        for future in list(left):
            take(future)
        pool.shutdown()
        raise SystemExit(130)
    pool.shutdown()
    return len(prompts) - count["answered"]
