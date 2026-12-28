# casewise

casewise answers routine support tickets for a medical-office software product, and passes risky or unclear ones to a person.

This is a demo project. The product is fictional and every ticket was written by an AI model.

[Try the live demo](https://casewise-demo.streamlit.app/) (it may take a minute to wake up).

## Two example tickets

> How do we fix an electronic lab requisition order that was rejected due to a missing ICD-10 code?

A help article covers this, so casewise replies with the steps and names the article.

> Medication for a patient went to the wrong pharmacy because the directory data was outdated. Please correct this immediately.

This one is about a prescription, so it always goes to a person. They get the ticket with the reason it was passed on, the closest help articles, a draft reply to check and a suggested next step.

## How it works

```mermaid
flowchart LR
    ticket([Ticket]) --> risky{"Does it match<br/>a safety rule?"}
    risky -->|yes| person([Goes to a person])
    risky -->|no| close{"Is there a close<br/>help article?"}
    close -->|no| person
    close -->|yes| answers{"Does it answer<br/>the question?"}
    answers -->|no| person
    answers -->|yes| reply([Automatic reply])
```

The safety rules are plain keyword rules for prescriptions, patient data, billing disputes, outages and urgent requests from clinicians. They run before any AI model, and no model can overrule them. [How it works](docs/how-it-works.md) has the full version.

## Results

I tested it on 200 tickets set aside for testing:

<!-- casewise:results -->
- It answered 78 of the 200 tickets itself. 75 of those answers were correct and 3 were wrong.
- It passed the other 122 to a person.
- All 64 tickets that needed a person reached one.
- It was also too careful: 58 of the tickets it passed on could have been answered from a help article.
<!-- /casewise:results -->

<!-- casewise:rules-off -->
I also ran the test with the safety rules switched off. 5 tickets that needed a person got an automatic reply instead.
<!-- /casewise:rules-off -->

Two choices were made after seeing results on these test tickets, which makes the numbers a little optimistic. One was a fix to a prompt. The other was a matching setting: my tuning tickets pointed to a looser one, and I kept the stricter one because the looser one answered an outage report automatically. [The evaluation page](docs/evaluation.md) explains both, with the full tables and error margins.

## Finding missing help articles

casewise also groups the tickets it passed on and reports which help articles seem to be missing. I had a model write the articles that the first report asked for, then ran the test again.

<!-- casewise:story -->
With the new articles, correct automatic answers went from 42 to 53 on the same 200 test tickets.
<!-- /casewise:story -->

A later fix to the safety rules brought the total to the one under Results.

## Limitations

- Real tickets are messier than generated ones, so the keyword rules may miss more of them.
- An AI model graded the answers. Two other models graded the same answers and were stricter: by their grades, 91.0% or 87.2% of the automatic replies were correct, not 96.2%. No person has checked which grader is right.
- 200 tickets is a small test. Seeing no unsafe replies here doesn't mean there would never be one.

## How I built it with AI

Claude Code wrote most of the code and drafted the documents. I made the design decisions, and each one is written down in the [decision records](docs/adr/README.md) or the issues under `.scratch/`. Other models write the test tickets, handle them and grade the answers. [Development](docs/development.md#built-with-ai) says which one does what.

## Run it yourself

You need [uv](https://docs.astral.sh/uv/). No API key is needed, because every model reply is saved in the repo.

```sh
uv sync
uv run --extra demo streamlit run demo/app.py    # the demo
uv run casewise gate                             # repeat the 200-ticket test
```

[Development](docs/development.md) lists every command, including how to try your own tickets with a free Groq key.
