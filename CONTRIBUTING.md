# Contributing to DealGraph

From the documents of a company sale to a graph, and from the graph to risks and answers that cite each clause. Python in
`src/dealgraph`, React interface in `web`, made-up data rooms and their test in `benchmark`. Read
`docs/architecture.md` before changing how documents are read, and `docs/test.md` before changing the test.

## Commands

```sh
uv sync
uv run ruff format && uv run ruff check && uv run ty check && uv run pytest
cd web && npm ci && npm run lint && npm test && npm run build    # the build goes to src/dealgraph/web

# The interface with live reload. It asks the server on port 8080.
uv run dealgraph serve example/tallmora
cd web && npm run dev

# These need a model server.
uv run dealgraph read example/tallmora                           # only new and changed documents
uv run python benchmark/rooms.py --test 1 data/rooms/1           # write a test room
uv run python benchmark/score.py data/rooms/1                    # after reading it
```

## Terms

- **Data room**: the folder with the documents that a seller shows to a buyer.
- **Group**: the company for sale and all companies that it controls.
- **Fact**: one statement of a document in one of the forms of `ontology.py`, with the number of its line.
- **Line**: a sentence, a heading or a row of a table. The unit that everything cites.
- **Entity**: a company, a person or an authority, with all the ways in which the documents write its name.
- **Release**: a fact that takes back a guarantee, a pledge, a claim or a clause.
- **Finding**: a risk, with the steps that prove it.
- **Step**: one link of the chain, with its line.
- **Viewer**: somebody who may open some of the folders.
- **Plan**: a question as a start, links to follow, and a filter.

## Rules

- The model reads and translates. It never says that something is a risk, never merges two names, and never writes a
  sentence that a person sees.
- Every step cites a line. A fact whose line does not exist, or whose names are not in the document, is left out.
- Build everything for a viewer from the documents of that viewer. Never compute with all documents and filter later.
- Merge two names only by organisation number or by the same letters. Propose the rest.
- Change the instructions of the model with the example room only. The sentences under `test` in
  `benchmark/wording.toml` are for the measurement. Whoever reads a mistake in a test room and then changes the
  instructions has to write new test sentences.
- Test data is made up. Never commit a real contract or a real annual report, because they name people.
- If a number in the docs changes, change it in the README and in `docs/test.md`.
