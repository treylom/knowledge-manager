"""KM Tools v2 - knowledge-manager pipeline enforcement tools."""
import argparse
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # `python3 -I` leaves this folder out, and lib/ is here


def main():
    parser = argparse.ArgumentParser(
        prog="km-tools",
        description="knowledge-manager pipeline enforcement tools"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # lint
    lint_parser = subparsers.add_parser("lint", help="Calculate lint_score for a draft note")
    lint_parser.add_argument("draft", help="Path to draft markdown file")
    lint_parser.add_argument("--consistency", type=float, default=None)
    lint_parser.add_argument("--suggestions", type=float, default=None)
    lint_parser.add_argument("--coverage", type=float, default=None)
    lint_parser.add_argument(
        "--eval-source", default="llm",
        help="Provenance stamp for LLM-judged metrics: llm (default, back-compat) | self | subagent:<model>",
    )

    # parse-eval
    pe_parser = subparsers.add_parser(
        "parse-eval",
        help="Robustly extract an evaluator JSON object from a raw (possibly fenced/prose-wrapped) output file",
    )
    pe_parser.add_argument("raw_file", help="Path to file holding the raw evaluator output")
    pe_parser.add_argument(
        "--score-key", default=None,
        help="If set, extract this numeric key and clamp it to [0,1] instead of returning the whole object",
    )

    # diff
    diff_parser = subparsers.add_parser("diff", help="Section-level diff between two notes")
    diff_parser.add_argument("existing", help="Path to existing note")
    diff_parser.add_argument("new", help="Path to new content")

    # state
    state_parser = subparsers.add_parser("state", help="Pipeline state management")
    state_sub = state_parser.add_subparsers(dest="action", required=True)
    state_sub.add_parser("init", help="Start new session")
    complete_parser = state_sub.add_parser("complete", help="Mark STEP as completed")
    complete_parser.add_argument("step", help="STEP name (e.g. STEP-2)")
    check_parser = state_sub.add_parser("check", help="Check prerequisites for STEP")
    check_parser.add_argument("step", help="STEP name to check")
    state_sub.add_parser("show", help="Show current state")

    # score-links
    sl_parser = subparsers.add_parser(
        "score-links",
        help="Score candidate wikilinks and tier them (inline/related/log)",
    )
    sl_parser.add_argument(
        "input",
        help="JSON file: {target:{...}, candidates:[{...}], linking:{...}?}",
    )
    sl_parser.add_argument("--inline-threshold", type=float, default=None,
                           help="score >= this -> inline (default 0.6)")
    sl_parser.add_argument("--related-threshold", type=float, default=None,
                           help="score >= this -> related section (default 0.4)")
    sl_parser.add_argument("--scheme", choices=["v1", "v2"], default="v2",
                           help="scoring rubric: v2 = 0~100 axes (default) | v1 = 0~1 weighted sum")
    sl_parser.add_argument("--moc-gate", choices=["auto", "confirm"], default="auto",
                           help="v2 only: auto = register the closest MOC (default) | confirm = propose one candidate")

    # print-weights
    pw_parser = subparsers.add_parser(
        "print-weights",
        help="Print the link-scoring rubric as a markdown table (SoT for the skill doc)",
    )
    pw_parser.add_argument("--scheme", choices=["v2"], default="v2",
                           help="rubric to print (v2)")

    args = parser.parse_args()

    if args.command == "lint":
        from lib.lint import run_lint
        result = run_lint(args.draft, args.consistency, args.suggestions, args.coverage,
                          eval_source=args.eval_source)
    elif args.command == "parse-eval":
        from lib.eval_parse import extract_eval_json, extract_eval_score
        try:
            with open(args.raw_file, "r", encoding="utf-8") as f:
                raw = f.read()
        except OSError as e:
            result = {"error": "FILE_NOT_FOUND", "message": str(e)}
        else:
            result = (extract_eval_score(raw, args.score_key)
                      if args.score_key else extract_eval_json(raw))
    elif args.command == "diff":
        from lib.diff import run_diff
        result = run_diff(args.existing, args.new)
    elif args.command == "state":
        from lib.state import run_state
        result = run_state(args.action, getattr(args, "step", None))
    elif args.command == "score-links":
        from lib.link_scorer import (
            DEFAULT_INLINE_THRESHOLD,
            DEFAULT_RELATED_THRESHOLD,
            score_links,
        )
        from lib.adapters import load_adapter

        with open(args.input, encoding="utf-8") as f:
            payload = json.load(f)
        adapter = load_adapter(payload.get("linking"))
        result = score_links(
            payload.get("target", {}),
            payload.get("candidates", []),
            inline_threshold=(
                args.inline_threshold
                if args.inline_threshold is not None
                else DEFAULT_INLINE_THRESHOLD
            ),
            related_threshold=(
                args.related_threshold
                if args.related_threshold is not None
                else DEFAULT_RELATED_THRESHOLD
            ),
            adapter=adapter,
            scheme=args.scheme,
            moc_gate=args.moc_gate,
        )
    elif args.command == "print-weights":
        from lib.link_scorer import weights_table_markdown
        print(weights_table_markdown(args.scheme))
        return

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
