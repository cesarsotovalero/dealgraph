# The test

Does DealGraph find the risks, and does it beat a plain search with the same model? Real data rooms are secret, so the main
test uses made-up ones, where the right answers are known. A second test reads real annual reports.

## Made-up data rooms

[`benchmark/rooms.py`](../benchmark/rooms.py) invents a Swedish group, its seller, banks, customers, suppliers and people,
and writes the documents of its sale as PDF and Word files, two thirds of them in Swedish. Then it plants risks. Most need
several documents: a supplier's contract, a credit report that names its owner, and a register extract with that same person
on the board.

It also plants things that only look like a risk:

- a clause that says that a new owner changes *nothing*, and one about a new owner of the *other* party
- a clause that forbids handing over the contract, which a sale of the shares does not do
- a guarantee that was released, a pledge that was given back, and an amendment that takes a clause away
- a dispute that was settled
- two companies with nearly the same name, a typing mistake in a list, and a customer that has changed its name

The five test rooms have 258 documents, 103 planted risks and 120 questions. **Their sentences are other ones than those of
the example.** The instructions of the model and the rules were written with the example room and with a second one that has
the same sentences. The test rooms were read once, and nothing was changed after their results were known. You can write the
same rooms again:

```sh
for n in 1 2 3 4 5; do
  uv run python benchmark/rooms.py --test $n data/rooms/$n
  uv run dealgraph read data/rooms/$n
done
uv run python benchmark/score.py data/rooms/? --to benchmark/results.json
```

All numbers are for Gemma 4 E4B, an open model that runs on a laptop. [Every risk and answer](../benchmark/results.json) is
in the repository.

## Risks

DealGraph found 94 of the 103 risks. A risk counts as found if DealGraph reports the right kind of risk about the right
companies and people.

| Planted risk | Found |
| --- | ---: |
| A customer, supplier or landlord can end its contract on the sale | 17 of 22 |
| A loan can be called on the sale | 5 of 5 |
| A loan falls because another one does | 4 of 5 |
| A guarantee for a company that is not part of the sale | 5 of 5 |
| The same shares pledged twice | 5 of 5 |
| Customers with one owner | 5 of 5 |
| A deal with somebody on the board or with the seller | 10 of 10 |
| Exclusivity, lowest price or a non-compete clause | 5 of 6 |
| A contract that ends soon | 14 of 15 |
| A payment to a person on the sale | 10 of 10 |
| A claim that the seller did not disclose | 4 of 5 |
| A permit held by a company outside the sale | 5 of 5 |
| Rights to software that belong to others | 5 of 5 |

The 94 risks need 150 sentences to prove them, and their steps cite 149 of these.

**What it missed.** All nine are mistakes of the model, not of the rules:

- Three times, it misspelled a name when it copied it (*Lilhärna* for *Lillhärna*). DealGraph throws away what names nobody
  in the document, so the clause was lost.
- Twice, it took a clause about a new owner for a ban on handing over the contract. Once, it read such a clause both as a
  right and as the end of that right. Once, it mixed up buyer and seller.
- Once, it wrote "any other lender" as the name of the lender. Once, it did not see a clause about the lowest price.

**False alarms.** 7 of its 101 findings were wrong. Five are the same mistake, once in each room: it read the
yearly bonus in an employment contract as a payment for the sale. The other two follow from a misspelled name: a claim that
was in fact settled, and one that was reported as a dispute but not as an undisclosed one.

**Names.** No two companies were taken for one. Each room has a customer whose name is misspelled in one list. Four of these
five were proposed on the page *Names*, and the fifth was lost, because the model misspelled it once more.

## Questions

Each question was answered twice with the same model: by DealGraph, and by a plain search, where the model copies the answer
from the eight closest passages. An answer is right if it gives exactly the names that were asked for, no more and no less.

| Questions | DealGraph | Plain search |
| --- | ---: | ---: |
| One link, or no answer in the documents | 28 of 40 | 20 of 40 |
| Two links | 30 of 50 | 5 of 50 |
| Three links | 17 of 30 | 0 of 30 |
| **All** | **75 of 120** | **25 of 120** |
| In English | 43 of 60 | 13 of 60 |
| In Swedish | 32 of 60 | 12 of 60 |

Counted by names, DealGraph gave 139 of the 170 names that were asked for and 37 wrong ones. The plain search gave 37 and 52
wrong ones.

| What goes wrong in the 45 wrong answers | |
| --- | ---: |
| The model planned the wrong links, most often one too few: the landlord instead of the landlord's owner | 28 |
| The yearly bonus from above | 10 |
| A clause that was missed | 5 |
| A name although the documents have no answer | 2 |

So check the steps of an answer: they show which links it followed. And be careful with the comparison. The kinds of
questions were known when the instructions for planning were written, only the words are new. A larger model that reads
more passages would do better than this plain search.

## Real annual reports

Real reports name real people, so they are not in the repository, and only the counts are given here. They are 42 annual
reports of small Swedish companies from the open files of Bolagsverket, chosen because their text says who owns the company
or what it owns. The 44 owners and subsidiaries were listed from the text before the model read it. Six of the reports were
also read once while the instructions were being written.

- DealGraph found **38 of the 44**. Three times, the text names the parent company only in passing, in a sentence about
  hired staff or a payment. Once, the model wrote *the company* instead of its name, so the fact was thrown away. Two plain
  sentences about the owner were not read.
- It also gave 14 others. Eleven are right and were missing from the list, most of them companies that were bought during the
  year. Three name the head of the whole group as if it were the direct owner. Once, it took 250 shares for 250 percent.
- It filled in forms that don't fit. In 38 places, mostly sentences on ownership, it noted that a new owner changes nothing,
  which leads to no risk. Two sentences became an exclusivity, and a contribution within a group became a loan. In a sale,
  these three could have been false alarms.
- It also noted 24 seats on a board or in the management. These were not checked.

A report took about three minutes, because it is longer than the made-up documents.

## Why the numbers look better than a real data room would

- The same person wrote the rooms and the rules. A room has only things that DealGraph has a form for.
- The documents are short, most of them one page, and without scans, cross-references and appendices.
- Each clause was written in a few ways only. Lawyers have many more.
- Five rooms with 103 risks are a small test. With numbers this small, a few risks more or less mean little.
