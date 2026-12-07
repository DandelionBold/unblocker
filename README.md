# Unblocker

**Turn a Jira CSV export into one page that shows what blocks what, who can start right now, each
developer's paths through their work, and when it will really end.**

*This tool is one part of a larger project — about 5% of it.*

![The map: every open task as a square, every dependency as a line, one developer's path lit up](docs/unblocker-map.png)

On a big project the question is never "what is the next task". It is "which of these 3,000 tasks
can anybody actually start, which ones is everybody waiting for, and what should each person work
down so nobody stands still". Unblocker reads the dependencies your team already records in Jira and
answers that on one page:

- **When does it end?** The date the work ends by in 80 of every 100 simulated runs, the earliest it
  could ever end whatever the team size, and the end date for each team size.
- **Who can start what, right now?** Every task with nothing open before it, by person.
- **Each person's paths.** A path is a run of one person's tasks where each waits for the one before,
  so they can work straight down it without waiting on anyone. Every path is listed, longest first.
- **What is everybody waiting for?** The longest chain in the plan, the bottleneck, and for any task:
  what it waits for and what finishing it opens.

It reads only. It never writes to Jira, needs no account, no internet and no install, and nothing
leaves your machine. The page is one HTML file that works offline and can be sent to anyone.

## Quick start

You need **Python 3.11 or newer** and nothing else — no packages.

```
git clone https://github.com/DandelionBold/unblocker.git
cd unblocker
python map.py examples/jira-export.csv
```

The page opens in your browser. Then run it on your own export: `python map.py your-export.csv`.
On Windows you can also **drag the CSV onto `map.bat`**; on macOS or Linux, `./map.sh your-export.csv`.

## Export the right columns from Jira

In Jira's issue search, choose **Export → CSV (all fields)**. Unblocker reads these columns and
ignores the rest:

| Column | Used for |
|---|---|
| Issue key, Summary | the task |
| Status, **Status Category** | done, started or not started |
| Assignee | who holds it — the people with open work become the team |
| Original Estimate | its size: Jira writes it in seconds, Unblocker turns it into hours |
| **Inward / Outward issue link (Blocks)** | what it waits for |

Two of these matter more than the rest. **Without the issue links there are no dependencies**, and
the page will say every task can start at once. **Without Status Category**, a status Unblocker does
not recognise is read as not started — it tells you which ones it did not know.

If your team estimates in story points, pass `--hours-per-point` (for example `--hours-per-point 4`).
If your blocking link type has another name than `Blocks` (the name in the column header, as in
`Inward issue link (Dependency)`), pass it: `--link Dependency`. Unblocker lists every link type it
finds in the file, with how many there are.

## What the page shows

1. **When does this end?** — the 80% date (**quote this one**: the plan with nothing going wrong is
   almost never reached), the earliest possible end, and a bar for each team size with its date.
2. **The map** — every open task as a square, every "waits for" as a line.
   - A square's shape says its state: **solid** can start now, **solid with a hole** is started,
     **hollow** is blocked.
   - Point at a square to see what it is. Press it to see what it waits for and what it opens, and
     press any of those to walk the map.
   - Search by key or a word, show one person, show one state, zoom in.
   - Beside the map: **Can start now**, and **Paths** — the plan's longest chain, then every
     person's paths. Press a path to light its tasks and its links on the map.
3. **Who does what** — one block per person: their tasks and the links between them, the other
   people's work they wait on, every one of their paths, what they can start right now, and what
   finishing their current task opens.
4. **How it chose** — the rule it follows, and a few real choices it made.

## What it writes

Everything goes into `out/<your file name>/`:

| File | What it is |
|---|---|
| `brief.html` | **the page** — the one to open and send |
| `report.html` | the long version, with a row for every task (large on a big export) |
| `plan.json` | every number the pages show, for another program to read |
| `tasks.json` | the tasks as they were read from the export |

## Options

| Option | What it does |
|---|---|
| `--in-hand N` | how many tasks one person holds at once — one being built while another waits for review (default **2**). It moves the end date a lot: on a made-up set of 3,000 tasks, 1 instead of 2 put the end six months later, while 3 instead of 2 changed it by three days. |
| `--quick` | skip the forecast. The page then shows the plan with nothing going wrong, and says so — fine for a look, not for a date you repeat. |
| `--start "2026-12-08 9:00 AM"` | when the plan starts (default: now) |
| `--hours-per-point H` | hours for one story point, when a task has no time estimate |
| `--link TYPE` | the link type that means "cannot start until that is finished" (default `Blocks`) |
| `--developers N` | for a task file written by hand (like `examples/tasks.json`) that names no team |
| `--out FOLDER` | where to write the results |
| `--no-open` | do not open the page |

Measured on a made-up set of 3,000 tasks on one laptop: about three and a half minutes with the
forecast, about twenty seconds with `--quick`.

## How it works

1. **The graph.** Every `Blocks` link becomes "this task cannot start until that one is finished".
   Done tasks drop out; a link to a task that is not in the export is reported, not guessed.
2. **The longest chain.** The critical path: the run of tasks no team size can finish sooner.
3. **The schedule.** Whenever anything finishes, every free person first carries on what they already
   hold, and only then takes a new task — the one that frees the most work, going to whoever can
   finish it earliest.
4. **The forecast.** The plan is run a hundred times with the estimates allowed to run over, and the
   page quotes the day 80 of those runs end by.
5. **The paths.** Each person's own linked tasks are cut into chains, longest first, so every task
   is on one path at most.

It is plain arithmetic: the same export and the same settings always give the same page.

## The examples

- `examples/jira-export.csv` — a small Jira export with the awkward parts on purpose: an epic, a
  finished task, a status with no category, story points with no time estimate, a link of another
  type, and a link to a task that is not in the file. One developer is the author, Kamal Nady;
  every other name in it is made up.
- `examples/tasks.json` — the same kind of task list written by hand, if you would rather not export
  from Jira: `python map.py examples/tasks.json --developers 3`

## What it does not do

- It does not know who is on holiday or who is better at what.
- It does not know how long reviews take at your company. Unless told, review costs nobody any time
  in these numbers, so the dates are on the optimistic side — the page says so.
- It does not decide anything. It shows an order that keeps people busy; people still choose.
- A task with no estimate is given the middle of the others. The page tells you how many.

## License

Unblocker is free software under the **GNU Affero General Public License, version 3 only**
(AGPL-3.0-only) — see [`LICENSE`](LICENSE).

In short: you may use it, change it and share it, also inside a company. If you give someone a
changed version, or let people use a changed version over a network, you must give them its full
source under the same licence.

**Commercial licence.** To build Unblocker into a product or service without publishing your
changes, a separate commercial licence is available from the author: open an issue in this
repository to ask.

Contributions are welcome — see [`CONTRIBUTING.md`](CONTRIBUTING.md) first.

Created by Kamal Nady. Copyright 2026 Kamal Nady.
