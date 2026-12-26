<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-dark.svg">
    <img src="docs/images/logo.svg" alt="DealGraph" height="72">
  </picture>
</p>

<h3 align="center">Finds the risks in a company sale that no single document shows, and cites the clause behind each step.</h3>

<p align="center">
  <a href="https://github.com/cesarsotovalero/dealgraph/actions/workflows/ci.yml"><img src="https://github.com/cesarsotovalero/dealgraph/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/found-94%20of%20103%20planted%20risks-c4122f" alt="Found 94 of 103 planted risks">
  <img src="https://img.shields.io/badge/documents-Swedish%20and%20English-9a7527" alt="Documents in Swedish and English">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-9a7527" alt="MIT licence"></a>
</p>

<p align="center">
  <a href="https://www.cesarsotovalero.net/dealgraph/"><b>Try it in the browser</b></a> &nbsp;|&nbsp;
  <a href="#quick-start">Quick start</a> &nbsp;|&nbsp;
  <a href="docs/test.md">The test</a> &nbsp;|&nbsp;
  <a href="docs/architecture.md">Architecture</a>
</p>

Before a company is sold, the buyer's advisers read a data room: hundreds of contracts, loans, minutes and permits. The
worst surprises are in no single one of them. They are in how two or three fit together. DealGraph reads a Swedish data
room with an open model on your own computer, connects what the documents say about the same companies and people, and
follows the connections to the risks.

## One sale, five documents

Tallmora Holding AB is for sale. Its bank, Ytterhed Kredit, can demand its 95 million kronor back if the owner changes.
Buyers look for that clause, so they plan to borrow 95 million elsewhere. Four other documents change the plan:

1. A **loan agreement** between Mossebo Finans and a subsidiary says nothing about a new owner. But Mossebo can demand its
   55 million back if *another* loan of the group falls due early. So the first clause sets off this one.
2. In a **letter of guarantee**, a sister company answers for that second loan.
3. Two **pledges** give Mossebo the floating charge of the subsidiary and the shares in another one.

So the buyer needs 150 million. One agreement is in Swedish, the other in English, and none of the five documents mentions
the chain. DealGraph shows it, with the sentence behind each step:

![The risk "Mossebo Finans AB can call its loan because Ytterhed Kredit AB can", as five slips of paper tied by a red thread, each with its quote and document](docs/images/risk.png)

A click on a step opens the document at that sentence:

![The page of the English loan agreement beside the risk, with the clause marked in yellow](docs/images/clause.png)

The companies, people and documents are made up. [Open the example](https://www.cesarsotovalero.net/dealgraph/) to see all
21 risks in its 51 documents.

## One question, three documents

*Which supplier is owned by a member of the board?* No single document says it. DealGraph answers **Hedlunda Elektronik AB**
and shows how it got there:

| Step | Document |
| --- | --- |
| Stefan Norling is on the board of Tallmora Holding AB | 1.3 Registreringsbevis |
| Stefan Norling owns 75% of Hedlunda Elektronik AB | 3.13 Kreditupplysning |
| Hedlunda Elektronik AB is the supplier of Tallmora Mätteknik AB | 3.12 Leverantörsavtal |

## Why trust it

| Question | Answer |
| --- | --- |
| Does it find the risks? | **94 of 103** risks that were planted in five made-up data rooms with 258 documents. None of their clauses were used during the development |
| How often is it wrong? | 7 of its 101 findings were false alarms. Five were the same mistake |
| Does it beat a plain search? | On 120 questions, it gave exactly the right names to 75. The same model with a plain search for the closest passages gave 25 |
| Does it make things up? | It can misread a clause, so check the line that it points to. But it never writes a sentence that you see, and never says that something is a risk. Names that are not in the document are thrown away |
| Does it work on real documents? | On 42 real Swedish annual reports it found 38 of the 44 owners and subsidiaries that the text names. Nobody has tried it on a real data room yet |

[The whole test](docs/test.md), with what it misses and why the numbers look better than a real data room would.

## What it looks for

| Area | Risks |
| --- | --- |
| **Finance** | A loan that can be called on the sale. A loan that falls because another one does. A guarantee for a company that is not part of the sale. The same thing pledged twice |
| **Commercial** | A customer or supplier that can leave on the sale, and what the customer is worth. Several customers with one owner. Exclusivity, lowest prices, non-compete clauses. Deals with somebody on the board or with the seller. Contracts that end soon |
| **People** | Payments that fall due on the sale |
| **Legal** | A claim that the seller did not disclose. A permit or rights to software that belong to somebody outside the sale |

It also knows when a risk is gone: a guarantee that was released, a pledge that was given back, an amendment that takes a
clause away.

## What you can use it for

- **Read a data room.** Put the documents in a folder, and get a list of risks to check, each with its chain of clauses.
- **Ask questions** in Swedish or English that need several documents.
- **Work behind barriers.** Say who may open which folder. The bank then sees only the risks and names that its own
  documents show.
- **Test your own reader.** The [generator](benchmark/rooms.py) writes data rooms with planted risks and the right answers.

## Quick start

### In the browser

[Open the example](https://www.cesarsotovalero.net/dealgraph/). There is nothing to install. The menu *Show what they see*
switches between the deal team, a commercial adviser and a lender.

### The example on your computer

With [Docker](https://docs.docker.com/get-started/get-docker/) and nothing else:

```sh
docker build -t dealgraph https://github.com/cesarsotovalero/dealgraph.git
docker run --rm -p 127.0.0.1:8080:8080 dealgraph     # open http://localhost:8080
```

### Your own documents

You need [uv](https://docs.astral.sh/uv/), [Node](https://nodejs.org) 24 and [Ollama](https://ollama.com). Everything runs
on your computer, so no document leaves it. You need no key and pay nothing.

```sh
git clone https://github.com/cesarsotovalero/dealgraph && cd dealgraph
npm --prefix web ci && npm --prefix web run build
ollama pull gemma4:e4b-it-qat && ollama pull embeddinggemma-2:270m
```

Put the documents into a folder, as PDF, Word, HTML or text files, and add a file `deal.toml`:

```toml
target = "Name of the company for sale AB"
closing = 2027-03-31

[viewers]                    # optional: who may open which folders
"Deal team" = ["*"]
"Lender" = ["1 *", "2 *"]
```

```sh
uv run dealgraph read ~/my-data-room
uv run dealgraph serve ~/my-data-room      # open http://localhost:8080
```

Without a graphics card, a short document takes about 40 seconds. Each command needs the name of the folder:

| Command | What you get |
| --- | --- |
| `dealgraph read` | Reads new and changed documents. What it learns goes into one file next to the folder |
| `dealgraph flags` | The risks in the terminal |
| `dealgraph ask` | The answer to the question that follows the folder, with its steps |
| `dealgraph serve` | The web interface and the [HTTP API](docs/architecture.md#api) |
| `dealgraph export` | The interface as files, for a page without a server |

Any other server with the HTTP interface of OpenAI works too. Set `DEALGRAPH_MODEL_URL`, `DEALGRAPH_CHAT_MODEL`,
`DEALGRAPH_EMBEDDING_MODEL` and, if it asks for one, `DEALGRAPH_MODEL_KEY`. If that server is not yours, your documents go
there.

## How it works

### From documents to risks

A model is good at reading a clause and bad at being right every time. So it only reads. Plain code decides what is a risk,
in the same way each time, and a lawyer can check the rule.

```mermaid
flowchart TB
    subgraph reads["The model reads"]
        direction LR
        docs["Documents in<br/>Swedish or English"] --> forms["Forms with names<br/>and line numbers"]
    end
    subgraph decides["Plain code decides"]
        direction LR
        check["Checks the names<br/>against the text"] --> ties["Connects what<br/>you may see"] --> rules["Follows the links<br/>to the risks"]
    end
    reads --> decides
```

### The chain in the example

```mermaid
flowchart TB
    sale(["Granvik Invest sells Tallmora Holding"]) -- "loan agreement 2.1" --> a["Ytterhed Kredit may call 95 million"]
    a -- "loan agreement 2.2" --> b["Mossebo Finans may call 55 million"]
    b -- "guarantee 2.3" --> c["Tallmora Service<br/>has to pay"]
    b -- "pledge 2.4" --> d["Floating charge of<br/>Tallmora Mätteknik"]
    b -- "pledge 2.10" --> e["Shares in<br/>Tallmora Kalibrering"]
```

| Read more | |
| --- | --- |
| [The test](docs/test.md) | Results by kind of risk, what it misses, comparison with plain search, real annual reports |
| [Architecture](docs/architecture.md) | Modules, how a document is read, who is who, barriers, decisions, API |
| [Contributing](CONTRIBUTING.md) | Terms, commands, rules |

## Limits

- **It misses risks.** Read the documents anyway. DealGraph tells you what to read together.
- It knows [16 kinds of facts](src/dealgraph/ontology.py) and nothing else. Tax, pensions, environment and working
  conditions are not among them.
- No text recognition. A scanned page is listed as *not read*.
- No login. The server answers only your own computer. The menu *Show what they see* checks the barriers, it does not
  enforce them on other people.
- The test documents are made up, short and clean, and the same person wrote the documents and the rules. Real contracts
  are longer and worse.
- Two spellings of a name without an organisation number stay two companies until you say on the page *Names* that they
  are one.

Next: names that the model misspells, questions with three links, text recognition for scans, and long real contracts.

## Cite

GitHub shows the citation under *Cite this repository*. It comes from [CITATION.cff](CITATION.cff).

## Disclaimer

For research and education. Not legal or investment advice. A personal project. It is not affiliated with or endorsed by any
employer or company. All companies, people and documents in the example and the test are made up. Their organisation numbers
can't belong to a real company.

## Licence

[MIT](LICENSE)
