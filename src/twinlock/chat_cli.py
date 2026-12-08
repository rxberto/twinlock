"""`twinlock ask`: one question about the twin, answered by Claude through Twinlock's tools."""

import argparse
import json
import sys
import unicodedata
from pathlib import Path


def safe(text: str) -> str:
    """Letters of any language stay; control and invisible characters become escapes.

    The answer carries names from the network, which anyone can choose.
    """
    return "".join(
        ch
        if ch == "\n" or unicodedata.category(ch) not in {"Cc", "Cf", "Cs", "Co", "Cn"}
        else ch.encode("unicode_escape").decode("ascii")
        for ch in text
    )


def add_parser(commands: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    p = commands.add_parser(
        "ask",
        help="ask Claude about the twin (sends pseudonymised data to Anthropic's API)",
        description=(
            "Sends your question to Anthropic's API, with your own credentials "
            "(`ant auth login`, or ANTHROPIC_API_KEY). Claude answers with Twinlock's "
            "read-only tools. Every address and name is replaced by a pseudonym before it "
            "leaves this machine; --show-sent prints exactly what went out. Everything else "
            "in Twinlock works without this. Needs: pip install 'twinlock[agent]'."
        ),
    )
    p.add_argument("question", help="your question, in any language")
    p.add_argument("--db", type=Path, default=Path("twin.db"), help="twin file (default twin.db)")
    p.add_argument("--aliases", type=Path, help="alias file: machines, networks, NAT")
    p.add_argument("--cap", type=float, default=0.50,
                   help="most US dollars this question may spend (default 0.50)")  # fmt: skip
    p.add_argument("--model", default="claude-opus-5-5", help="model (default claude-opus-5-5)")
    p.add_argument("--preview", action="store_true",
                   help="only show the question as it would be sent, and send nothing")  # fmt: skip
    p.add_argument("--show-sent", action="store_true", help="print every request as sent")
    p.add_argument("--json", action="store_true", help="print JSON")


def run(args: argparse.Namespace) -> int:
    from twinlock.adapters.agent_tools import ToolError, TwinTools
    from twinlock.adapters.chat import PRICES_SOURCE, Chat, ChatError, client
    from twinlock.core.twin import AliasError
    from twinlock.twin_cli import _aliases

    if not 0 < args.cap <= 100:
        print("twinlock: --cap must be more than 0 and at most 100 dollars", file=sys.stderr)
        return 2
    try:
        tools = TwinTools(args.db, _aliases(args))
        if args.preview:
            chat = Chat(tools, None, model=args.model, cap_usd=args.cap)
            print(safe(chat.preview(args.question)))
            return 0
        chat = Chat(tools, client(), model=args.model, cap_usd=args.cap)
        answer = chat.ask(args.question)
    except (ToolError, AliasError, ChatError) as err:
        print(f"twinlock: {err}", file=sys.stderr)
        return 2
    except Exception as err:  # the API's own errors
        from twinlock.adapters.api import _api_message

        print(f"twinlock: {_api_message(err)}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({
            "answer": answer.text, "answer_sent": answer.sent_text, "tools": answer.tools,
            "cost_usd": {"value": answer.cost_usd, "origin": "assumed", "source": PRICES_SOURCE},
            "unsupported": answer.unsupported, "stop": answer.stop,
            **({"sent": chat.sent} if args.show_sent else {}),
        }, indent=1))  # fmt: skip
        # (ASCII only: names from the network cannot reach the terminal raw.)
        return 0
    if args.show_sent:
        print(json.dumps(chat.sent, indent=1))  # ASCII only, as above
        print("")
    print(safe(answer.text))
    print("")
    used = ", ".join(c["name"] for c in answer.tools) or "none"
    print(f"Tools used: {used}. Cost: ${answer.cost_usd:.4f} (assumed: {PRICES_SOURCE}).")
    if answer.unsupported:
        print(f"Careful: these figures come from no tool: {', '.join(answer.unsupported)}")
    return 0
