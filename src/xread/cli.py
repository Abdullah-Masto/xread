"""Command-line interface for xread."""

from __future__ import annotations

import argparse
import sys

from .policy import PolicyError, load_policy
from .reader import Reader
from .render import exit_code_for, render
from .targets import (InputError, parse_article_ref, parse_articles_ref, parse_post_ref, parse_profile_ref,
                      parse_timeline_ref, parse_thread_ref)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="xread",
        description="Read public X posts, profiles, timelines, threads and Articles without an account.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name: str, help_text: str) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=help_text)
        p.add_argument("ref", help="handle, post ID, or x.com link")
        p.add_argument("--format", choices=("text", "md", "json"), default=None, help="output format")
        return p

    add("post", "read one post by ID or link")
    add("profile", "read a profile by handle or link")
    p = add("timeline", "read one timeline snapshot")
    p.add_argument("--limit", type=int, default=None, help="posts to show (1-50)")
    p.add_argument("--cursor", default=None, help="continuation token from a previous call")
    p.add_argument("--user-id", default=None, help="numeric account ID for optional syndication")
    add("thread", "read an author thread")
    p = add("article", "read a long-form X Article")
    p.add_argument("--author", default=None, help="author handle, needed for internal Article IDs")
    p.add_argument("--cursor", default=None, help="index continuation token when scanning for an internal ID")
    p = add("articles", "list an author's Article index")
    p.add_argument("--limit", type=int, default=None, help="records to show (1-50)")
    p.add_argument("--cursor", default=None, help="continuation token from a previous call")
    add("search", "not available without an account")
    return parser


def _make_target(args):
    if args.command == "search":
        raise InputError("UNSUPPORTED_ANONYMOUS_SEARCH",
                         "Anonymous X-wide search is not available. Use a known handle, post or Article URL.")
    if args.command == "post":
        return parse_post_ref(args.ref)
    if args.command == "profile":
        return parse_profile_ref(args.ref)
    if args.command == "timeline":
        return parse_timeline_ref(args.ref, user_id=args.user_id)
    if args.command == "thread":
        return parse_thread_ref(args.ref)
    if args.command == "article":
        return parse_article_ref(args.ref, author=args.author)
    return parse_articles_ref(args.ref)


def main(argv: list[str] | None = None, *, reader_factory=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        policy = load_policy()
        fmt = args.format or policy.output_format
        target = _make_target(args)
    except (InputError, PolicyError) as exc:
        code = getattr(exc, "code", "CONFIG_ERROR")
        message = getattr(exc, "message", str(exc))
        print(f"error [{code}]: {message}", file=sys.stderr)
        return 2
    factory = reader_factory or (lambda p: Reader(p))
    try:
        with factory(policy) as reader:
            result = reader.read(target, limit=getattr(args, "limit", None), cursor=getattr(args, "cursor", None))
    except InputError as exc:
        print(f"error [{exc.code}]: {exc.message}", file=sys.stderr)
        return 2
    sys.stdout.write(render(result, fmt) + "\n")
    return exit_code_for(result)


if __name__ == "__main__":
    raise SystemExit(main())
