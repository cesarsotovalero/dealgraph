"""The command line."""

import argparse
import json
import shutil
import sys
from pathlib import Path

import uvicorn

from dealgraph.api import Views, app
from dealgraph.flags import findings
from dealgraph.model import ModelError
from dealgraph.room import Room

WEB = Path(__file__).parent / "web"

HELP = """The folder needs a file deal.toml that says what is sold:

target = "Name of the company for sale AB"
closing = 2027-03-31
"""


def read(args: argparse.Namespace) -> None:
    Room(args.folder).read(print)


def flags(args: argparse.Namespace) -> None:
    room = Room(args.folder)
    viewer = args.viewer or next(iter(room.deal.viewers))
    graph = room.graph(viewer)
    for f in findings(graph):
        print(f"\n{f.area}: {f.title}")
        for step in f.steps:
            document = graph.documents[step.source.document][0]
            page = document.page(document.lines[step.source.line].start)
            print(f"  - {step.text}\n    “{graph.quote(step.source)}”\n    {step.source.document}, page {page}")


def ask(args: argparse.Namespace) -> None:
    room = Room(args.folder)
    viewer = args.viewer or next(iter(room.deal.viewers))
    answer = room.ask(viewer, args.question)
    print("From the graph:" if answer.way == "graph" else "From the text:")
    for result in answer.results:
        print(f"\n{result.name}")
        for step in result.steps:
            print(f"  - {step.text}\n    “{room.graph(viewer).quote(step.source)}”\n    {step.source.document}")
    if not answer.results:
        print("The documents do not answer this.")


def serve(args: argparse.Namespace) -> None:
    uvicorn.run(app(Room(args.folder), WEB), host=args.host, port=args.port)


def export(args: argparse.Namespace) -> None:
    """Writes the interface and all its answers as files, for a page without a server."""
    views = Views(Room(args.folder))
    shutil.copytree(WEB, args.to, dirs_exist_ok=True)

    def write(name: str, data: object) -> None:
        path = args.to / "api" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, default=str))

    write("deal.json", {**views.deal(), "static": True})
    for v in range(len(views.viewers)):
        write(f"{v}/findings.json", views.findings(v))
        write(f"{v}/map.json", views.map(v))
        write(f"{v}/names.json", views.names(v))
        write(f"{v}/documents.json", views.documents(v))
        write(f"{v}/answers.json", [views.answer(v, q) for q in views.room.deal.questions])
        for d in views.documents(v):
            document = views.document(v, d["id"])
            write(f"{v}/documents/{d['id']}.json", document)
            for n in range(1, document["pages"] + 1):
                picture = args.to / f"api/{v}/documents/{d['id']}/{n}.png"
                picture.parent.mkdir(parents=True, exist_ok=True)
                picture.write_bytes(views.page(v, d["id"], n))


def main() -> None:
    parser = argparse.ArgumentParser(prog="dealgraph", description=sys.modules["dealgraph"].__doc__)
    commands = parser.add_subparsers(required=True, metavar="command")

    def command(run, name: str, words: str) -> argparse.ArgumentParser:
        sub = commands.add_parser(name, help=words, description=words)
        sub.add_argument("folder", type=Path, help="the folder with the documents")
        sub.set_defaults(run=run)
        return sub

    command(read, "read", "read new and changed documents, with a model server")
    command(flags, "flags", "list the risks and the lines that prove them").add_argument("--viewer")
    sub = command(ask, "ask", "answer a question")
    sub.add_argument("question")
    sub.add_argument("--viewer")
    sub = command(serve, "serve", "start the web interface")
    sub.add_argument("--host", default="127.0.0.1")
    sub.add_argument("--port", type=int, default=8080)
    command(export, "export", "write the interface as files, for a page without a server").add_argument("to", type=Path)

    args = parser.parse_args()
    if not (args.folder / "deal.toml").exists():
        sys.exit(f"There is no {args.folder / 'deal.toml'}. {HELP}")
    try:
        args.run(args)
    except ModelError as e:
        sys.exit(f"{e}\nSee the quick start in the README for how to start a model server.")
