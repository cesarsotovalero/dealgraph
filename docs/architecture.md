# Architecture

DealGraph is one Python program with a React interface. Its state is one SQLite file next to the folder with the
documents. It needs a model server to read new documents and to answer new questions, and for nothing else.

## From a folder to a risk

```mermaid
flowchart LR
    files["PDF, Word, HTML<br/>and text files"] --> lines["documents.py<br/>numbered lines"]
    lines --> extract["extract.py<br/>facts in closed forms"] <--> model["Model server<br/>on your computer"]
    extract --> check{"Line and names<br/>are there?"}
    check -- yes --> store[("SQLite")]
    check -- no --> out["Left out,<br/>and kept as such"]
    store --> names["names.py<br/>who is who"] --> graph["graph.py<br/>for one viewer"]
    graph --> flags["flags.py<br/>rules in plain code"] --> page["Interface and<br/>command line"]
    graph --> ask["ask.py<br/>runs a plan"] --> page
```

| Module | Job |
| --- | --- |
| `documents.py` | Reads files and cuts them into lines: sentences, headings and rows of tables |
| `ontology.py` | The closed list of facts. Its descriptions are the instructions of the model |
| `extract.py` | Asks the model for the facts of a document, then for its clauses, and checks them |
| `names.py` | Merges names by organisation number and letters, and proposes the rest |
| `graph.py` | Connects the facts of the documents that a viewer may open. Knows the group and what was released |
| `flags.py` | The rules that find risks |
| `ask.py` | Turns a question into a plan and runs it, or reads the closest passages |
| `passages.py` | Cuts passages and makes vectors for the search |
| `store.py` | The SQLite file |
| `model.py` | Talks to any model server with the HTTP interface of OpenAI |
| `room.py`, `api.py`, `cli.py` | One data room, its HTTP API and its commands |

## Reading a document

```mermaid
sequenceDiagram
    participant D as DealGraph
    participant M as Model server
    D->>M: the start of the document
    M-->>D: title, dates, parties and what they are called
    D->>M: the parties, and the text with numbered lines
    M-->>D: facts, each with the number of its line
    D->>M: the same, with the kinds of clauses
    M-->>D: clauses, each with the number of its line
    D->>D: replace "Kunden" by the name of the customer
    D->>D: leave out facts that point nowhere or name somebody who is not there
```

The model points to a line by its number instead of copying the sentence. That is faster, and a quote can't be wrong,
because the program takes it from the document.

Every document is read twice, once for facts such as loans and owners, and once for clauses. In one go, the small model
overlooked single sentences deep in a contract, such as the one that lets a second loan fall with the first.

There are 16 kinds of facts, such as *owns*, *guarantee*, *change of control* and *release*. One of them, *no
assignment*, is no risk in a sale of shares. It is there because the model otherwise takes "the contract may not be
transferred" for a clause about a new owner. Now such sentences have a place to go.

## Who is who

One wrong merge makes every answer that passes through it wrong. So two names are one company only if

- they have the same organisation number, also when the company has changed its name, or
- they have the same letters without the legal form: *Hedlunda Kemi AB* and *HEDLUNDA KEMI Aktiebolag*.

Two organisation numbers are always two companies, however alike the names are. For everything else, such as a typing
mistake, the page *Names* asks a person. The decision is stored apart from the facts, so it can be taken back without
reading anything again.

## What a viewer may know

Buyers, banks and advisers work behind information barriers. The file `deal.toml` says who may open which folders:

```toml
[viewers]
"Deal team" = ["*"]
"Lender" = ["1 *", "2 *"]
```

The graph of a viewer is built from their documents alone, including the merging of names. So a closed document can't
leak through a risk, an answer, a name or a count. A test goes through all combinations of closed documents.

There is no login. The server listens only on your own computer, and the menu *Show what they see* is for you to check
the barriers. For several users, put a server with a login in front, and let it choose the number of the viewer in the
address.

## Answering a question

```mermaid
flowchart LR
    q["Which supplier is owned<br/>by a board member?"] --> model["Model writes<br/>a plan"]
    model --> plan["start: board<br/>link: owns<br/>only: suppliers"]
    plan --> run{"Result in<br/>the graph?"}
    run -- yes --> chain["Names, each with<br/>its chain of lines"]
    run -- no --> text["Model reads the eight<br/>closest passages"]
```

A plan has a start, at most three links to follow, and a filter. The model can only choose from fixed lists, so a plan
always runs. The page shows the plan in words. If the question was read wrongly, you see it.

The model first says the chain in words, such as *board and chief executive owns somebody, of these the suppliers*, and
then fills in the fields. On the 24 questions about the example, a small model made the right plan for 14 without this
sentence and for 22 with it.

For other questions the model reads the eight passages that are closest to the question. It has to copy its answer from a
line and give the number of the line.

## Decisions

**Rules in code, not in a prompt.** Whether a guarantee goes to an outsider depends on who owns whom. Code answers that
the same way each time, and a lawyer can read the rule. The model only does what code can't: read Swedish and English.

**No graph database.** A data room has some thousand facts. The graph is built in memory in milliseconds, for each viewer
from their own documents. In one shared database, each query would have to respect the barriers, and one mistake would be
a leak. Kùzu, the embedded graph database that would fit best, was also [abandoned by its makers](https://www.theregister.com/2025/10/14/kuzudb_abandoned/) in 2025.

**Vectors are compared one by one.** Some hundred passages need no index.

**Open models on your computer.** A data room is confidential. By default nothing leaves the computer.

**Python.** Most of the work is in PDF and Word files, vectors and
measuring, and Python has the better libraries for these.

## Pages of PDF files

The text of a page is stored the way pdfium counts its letters. So the program can ask pdfium where a line stands, and
the interface marks it on the picture of the page. Word files have no pages, so their text is shown.

A PDF file without text, such as a scan, is listed as *not read*. DealGraph has no text recognition yet.

## API

`{viewer}` is the position in the list of `deal.json`, from 0.

| Request | Answer |
| --- | --- |
| `GET /api/deal.json` | What is sold, the viewers, example questions |
| `GET /api/{viewer}/findings.json` | The risks, with their steps |
| `GET /api/{viewer}/map.json` | Companies, people and the links between them |
| `GET /api/{viewer}/documents.json` | The documents |
| `GET /api/{viewer}/documents/{id}.json` | Lines, places on the page, and facts of one document |
| `GET /api/{viewer}/documents/{id}/{page}.png` | The picture of a page |
| `GET /api/{viewer}/names.json` | Entities, proposals and decisions |
| `POST /api/{viewer}/names` `{"one": "…", "other": "…", "same": true}` | Stores a decision. `null` takes it back |
| `POST /api/{viewer}/ask` `{"text": "…"}` | The answer, with its plan and steps |

`dealgraph export` writes the same answers as files. The [published example](https://www.cesarsotovalero.net/dealgraph/)
is such a folder, without a server.
