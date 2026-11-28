from __future__ import annotations

import argparse
import json
import socket
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Sequence

from . import __version__
from .clipboard import copy_to_clipboard
from .engine import TYPE_ORDER, PromptResult, get_preset, improve_prompt
from .history import find_prompt, read_history, save_prompt
from .interactive import run_wizard


EXAMPLES = """EXAMPLES
  promptpilot
  promptpilot video "A launch film for a noise-cancelling headphone" --duration 30 --aspect 9:16
  promptpilot web "A portfolio for a product photographer" --pages "Home, Work, About, Contact"
  promptpilot app "A habit tracker with streaks" --platform "iOS and Android" --features "Onboarding, habits, reminders, stats"
  promptpilot image "A tiny bookstore floating above the clouds" --style "storybook oil painting"
  promptpilot write "Explain compound interest" --audience "teenagers" --tone "friendly"
  promptpilot research "Compare vector databases for a small SaaS" --depth "technical decision brief"
  promptpilot math "Solve x^2 - 5x + 6 = 0" --level "high school" --topic "quadratic equations"
  promptpilot science "Explain why the sky is blue" --field "physics" --audience "high school students"
  promptpilot improve "Plan a team offsite" --type general --role "an experienced operations lead"
  promptpilot "Review this code" --type general --role "a senior security engineer" --out prompt.txt
  promptpilot serve --host 0.0.0.0 --port 8000

ALIASES
  --format is an alias for --output
  --negative is an alias for --avoid
  --tech is an alias for --stack
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="promptpilot",
        description="Turn rough ideas into structured, ready-to-use prompts. Works offline; no API key required.",
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    parser.add_argument("words", nargs="*", metavar="IDEA", help="prompt type, idea, or history/copy command")
    parser.add_argument("-t", "--type", choices=TYPE_ORDER, type=str.lower, help="prompt type for improve or a bare idea")
    parser.add_argument("-c", "--context", help="background or current situation")
    parser.add_argument("-a", "--audience", help="target audience or intended users")
    parser.add_argument("-p", "--platform", help="target platform or destination")
    parser.add_argument("-s", "--style", help="visual or creative style")
    parser.add_argument("--tone", help="writing tone")
    parser.add_argument("--stack", "--tech", dest="stack", help="preferred technology stack")
    parser.add_argument("--pages", help="website pages or screens")
    parser.add_argument("--features", help="core features or user journeys")
    parser.add_argument("--duration", help="video duration")
    parser.add_argument("--aspect", help="aspect ratio")
    parser.add_argument("--language", help="response language")
    parser.add_argument("--constraints", help="requirements, limits, or must-haves")
    parser.add_argument("--output", "--format", dest="output", help="desired deliverable or format")
    parser.add_argument("--avoid", "--negative", dest="avoid", help="elements or approaches to avoid")
    parser.add_argument("--shots", help="requested shot count or shot approach")
    parser.add_argument("--camera", help="camera direction")
    parser.add_argument("--lighting", help="lighting direction")
    parser.add_argument("--audio", help="audio direction")
    parser.add_argument("--palette", help="color palette")
    parser.add_argument("--data", help="data or integration direction")
    parser.add_argument("--length", help="writing length")
    parser.add_argument("--sources", help="research source preferences")
    parser.add_argument("--depth", help="research or science depth")
    parser.add_argument("--level", help="mathematics education level")
    parser.add_argument("--topic", help="mathematics topic")
    parser.add_argument("--field", help="science field")
    parser.add_argument("--method", help="science or research approach")
    parser.add_argument("--notation", help="mathematics notation preference")
    parser.add_argument("--precision", help="mathematics precision preference")
    parser.add_argument("--role", help="expert role, especially for general prompts")
    parser.add_argument("--detail", dest="details", action="append", default=[], metavar="KEY=VALUE", help="add custom direction; repeat for multiple details")
    parser.add_argument("-i", "--input", dest="input_file", metavar="FILE", help="read the rough idea from a UTF-8 file")
    parser.add_argument("-o", "--out", metavar="FILE", help="write the improved prompt to a file")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    parser.add_argument("--quiet", action="store_true", help="print only the improved prompt")
    parser.add_argument("--save", action="store_true", help="save to local history")
    parser.add_argument("--copy", action="store_true", help="copy the improved prompt to the clipboard")
    parser.add_argument("--interactive", action="store_true", help="open the wizard even when input is piped")
    parser.add_argument("--no-color", action="store_true", help="disable ANSI colors")
    parser.add_argument("--host", default="127.0.0.1", help="web server bind address for promptpilot serve")
    parser.add_argument("--port", type=int, default=8000, help="web server port for promptpilot serve")
    parser.add_argument("-v", "--version", action="version", version=__version__)
    return parser


def _color(enabled: bool, code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if enabled else text


def _print_history(limit: int, as_json: bool, color: bool) -> None:
    records = read_history(limit)
    if as_json:
        print(json.dumps(records, ensure_ascii=False, indent=2))
        return
    if not records:
        print("No saved prompts yet. Add --save when generating a prompt.")
        return

    print(_color(color, "1;36", "SAVED PROMPTS"))
    for record in records:
        original = str(record.get("original", "")).replace("\n", " ")
        excerpt = original[:68]
        saved_at = str(record.get("savedAt", ""))
        try:
            saved_label = datetime.fromisoformat(saved_at.replace("Z", "+00:00")).astimezone().strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            saved_label = saved_at
        print(f"\n{_color(color, '1;33', record['id'])}  {record.get('type', '')}  {saved_label}")
        print(f"  {excerpt}{'…' if len(original) >= 68 else ''}")
    print("\nCopy one with: promptpilot copy <id>")


def _print_result(result: PromptResult, args: argparse.Namespace, saved_record: dict[str, Any] | None, color: bool) -> None:
    if args.json:
        payload = result.to_dict()
        payload["historyId"] = saved_record["id"] if saved_record else None
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    if not args.quiet:
        print(f"{_color(color, '1;36', 'PROMPTPILOT')} · {result.label}")
        print(f"Structure score: {result.score['before']} → {result.score['after']} (heuristic)")
    print(result.prompt)

    if not args.quiet:
        print(f"\n{_color(color, '1;33', 'WHY THIS IS STRONGER')}")
        for improvement in result.improvements:
            print(f"  + {improvement}")

    def notify(message: str) -> None:
        print(message, file=sys.stderr if args.quiet else sys.stdout)

    if saved_record:
        notify(f"\nSaved to local history: {saved_record['id']}")
    if args.out:
        notify(f"Prompt written to: {Path(args.out).resolve()}")
    if args.copy:
        notify("Prompt copied to clipboard.")


def _lan_addresses() -> list[str]:
    try:
        addresses = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        return []
    return sorted({item[4][0] for item in addresses if not item[4][0].startswith("127.")})


def _serve_web(host: str, port: int) -> int:
    if port < 1 or port > 65535:
        raise ValueError("Port must be between 1 and 65535.")
    try:
        from waitress import serve
        from .web.app import create_app
    except ImportError as error:
        raise RuntimeError('The web UI requires optional dependencies. Install them with: python -m pip install "promptpilot-cli[web]"') from error

    app = create_app()
    local_host = "localhost" if host in {"127.0.0.1", "localhost", "0.0.0.0"} else host
    print(f"PromptPilot web: http://{local_host}:{port}", flush=True)
    if host == "0.0.0.0":
        addresses = _lan_addresses()
        if addresses:
            print("Android or another device on the same Wi-Fi:", flush=True)
            for address in addresses:
                print(f"  http://{address}:{port}", flush=True)
        else:
            print(f"Android: use http://<your-PC-LAN-IP>:{port} on the same Wi-Fi.", flush=True)
    print("Press Ctrl+C to stop the server.", flush=True)
    try:
        serve(app, host=host, port=port)
    except KeyboardInterrupt:
        print("\nPromptPilot web server stopped.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    color = sys.stdout.isatty() and not args.no_color

    try:
        words = list(args.words)
        if words and words[0] == "history":
            raw_limit = words[1] if len(words) > 1 else "20"
            limit = int(raw_limit)
            if limit < 1 or limit > 100:
                raise ValueError("History limit must be an integer from 1 to 100.")
            _print_history(limit, args.json, color)
            return 0
        if words and words[0] == "copy":
            record = find_prompt(words[1] if len(words) > 1 else "")
            copy_to_clipboard(record["prompt"])
            print(f"Copied prompt {record['id']} to clipboard.")
            return 0
        if words and words[0] == "serve":
            return _serve_web(args.host, args.port)

        entering_wizard = args.interactive or (not words and not args.input_file and sys.stdin.isatty())
        if args.json and entering_wizard:
            raise ValueError("Interactive mode cannot be combined with --json.")

        prompt_type = args.type or "general"
        if words and words[0] == "improve":
            words.pop(0)
            if not args.type and words and words[0].lower() in TYPE_ORDER:
                prompt_type = words.pop(0).lower()
        elif not args.type and words and words[0].lower() in TYPE_ORDER:
            prompt_type = words.pop(0).lower()
        get_preset(prompt_type)

        idea = " ".join(words).strip()
        options = vars(args).copy()
        options["type"] = prompt_type
        should_save = args.save
        should_copy = args.copy

        if args.input_file and idea:
            raise ValueError("Use either a positional idea or --input, not both.")
        if args.input_file:
            idea = Path(args.input_file).read_text(encoding="utf-8").strip()

        if not idea:
            if entering_wizard:
                wizard = run_wizard(prompt_type)
                idea = wizard["idea"]
                options = wizard["options"]
                should_save = should_save or wizard["save"]
                should_copy = should_copy or wizard["copy"]
            else:
                raise ValueError('No task description provided. Run "promptpilot" for the interactive wizard or pass an idea.')

        result = improve_prompt(idea, options)
        saved_record = save_prompt(result) if should_save else None

        if args.out:
            output_path = Path(args.out).resolve()
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(result.prompt + "\n", encoding="utf-8")
        if should_copy:
            try:
                copy_to_clipboard(result.prompt)
            except RuntimeError:
                _print_result(result, argparse.Namespace(**{**vars(args), "copy": False}), saved_record, color)
                raise

        _print_result(result, args, saved_record, color)
        return 0
    except (ValueError, OSError, RuntimeError) as error:
        print(f"PromptPilot: {error}", file=sys.stderr)
        return 1
