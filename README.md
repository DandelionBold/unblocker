# Unblocker

**Turn a Jira CSV export into a small website on your own machine that shows what blocks what, who
can start right now, what is stuck in review, each person's work day by day, and how the project
will go: as a range of dates it is honest about, not one date to believe.**

*Unblocker is a small part of a larger project, [Shipyard](https://github.com/DandelionBold/shipyard): about 5% of it. Shipyard is not public yet; the link will work when it is.*

![The page "How it will go" on the heavy example (about 3,200 made-up tasks): the two days the plan names, read at last week's pace and at the average pace, and a lane for each of the five writers and two reviewers, a column for each day, with a zoom from months to hours](docs/unblocker-app.png)

On a big project the question is never "what is the next task". It is "which of these 3,000 tasks
can anybody actually start, which ones is everybody waiting for, and what should each person work
down so nobody stands still". Unblocker reads the dependencies your team already records in Jira and
answers that, a page for each question:

- **How will it go?** A lane for each person, day by day: who writes what, who reviews what, and for
  any task why it starts on its day. Zoom from months down to hours.
- **What limits it?** Code written against code merged, the pile waiting for review between them,
  and what one change would do (one more reviewer, writers who also review).
- **When is it done?** Two days, all code written and all merged, each as a range: if the team's
  last measured week holds, and at the average of the weeks measured. See **How far to trust the
  dates** before you repeat one.
- **Who can start what, right now?** Every task with nothing open before it, by person.
- **Each person's paths.** A path is a run of one person's tasks where each waits for the one before,
  so they can work straight down it without waiting on anyone. Every path is listed, longest first.
- **What is everybody waiting for?** The longest chain in the plan, the bottleneck, and for any task:
  what it waits for and what finishing it opens.

It reads only. It never writes to Jira, needs no account, no internet and no install, and nothing
leaves your machine.

## Start it

You need **Python 3.11 or newer** and nothing else — no packages.

```
git clone https://github.com/DandelionBold/unblocker.git
cd unblocker
python app.py examples/jira-export.csv
```

Then on your own export: `python app.py your-export.csv`. It reads the export, plans the work, and
opens the plan in your browser as a small website on this machine (port 8737). Keep
the terminal open while you use it; Ctrl+C stops it. A Jira export holds no start moment, so the plan
starts now unless you give `--start "2026-12-08 9:00 AM"`.

### A heavy example

```
python app.py examples/heavy-board.json
```

A board the size of a real big project: about 3,200 made-up tasks, five writers and two reviewers,
with a measured pace history. Nothing in it is real.

### The options that matter

| Option | What it does |
|---|---|
| `--reviewers N` | how many people review code at the same time |
| `--review-hours H` | how long one review takes, in hours |
| `--status "NAME=STATE"` | what one of your statuses means; repeat for more (see **Reviews**) |
| `--team FILE` | the team as a small JSON file: who writes, who reviews, each person's pace, and the settings below (see **The team and its pace**) |
| `--pace-history FILE` | what each person finished, by day or by week, so the pace is measured instead of typed |
| `--start-when RULE` | when a task may start: `merged` (the code before it is merged; the default) or `written` (the code before it is written and handed to review) |
| `--hand-out RULE` | who takes a task nobody is named for: `free` (whoever is free first), `earliest` (whoever would finish it earliest), `areas` (an owner of its area) or `longest` (the free writer who has gone longest without work, writing or reviewing) |
| `--area COLUMN` | what an area is in the export: `parent`, `component` or `label` |
| `--writers-review` | people who only write also review, but only when they have no task they can start |
| `--writers-review-together` | people who only write also review each other's work, in turn with their own writing; with nobody named to review, the writers are the reviewers |
| `--review-own RULE` | may a person who writes and reviews review a task they wrote: `when_needed` (the default: only when nobody else who reviews all along may) or `never` |
| `--order search` | try a fixed number of orders of the work with the same planner and plan the one that ends earliest, beside the day no order can end before. The same input gives the same plan on every machine. Each order is planned in full: on the heavy example it tries 11 and can take about a minute. `--search-tries N` sets how many orders (default: from the size of the board, at most 1,000) |
| `--target N`, `--review-target N` | what each writer is asked to finish, and each reviewer to pass, in a week. Drawn on the pages; they change nothing in the plan |
| `--records FOLDER` | where the weekly record for **Was it right?** is kept (default: `plan-history` beside the input) |
| `--in-hand N` | how many unfinished tasks one person may keep open. Under `merged` a task stays in their hands until it is merged, so with 1 nobody starts anything new while their code waits for review. It is a limit, not a multiplier: to plan for more work in a day, raise the pace |
| `--review-order ORDER` | which review a free reviewer takes: `frees_most` (the default here: the one that lets the most waiting work begin) or `first_come` |
| `--review-wait-days N` | with `frees_most`: every N working days a review has waited counts like freeing one more task, so an old review cannot be passed over for ever (default 20) |
| `--forecast` | also run the forecast, for the 50, 80 and 95% dates (slower; it can also be run from the Forecast page) |
| `--share` | let others on your network open it (see below) |
| `--port N` | serve on another port (default 8737) |

The team, each person's pace and sessions at once, days nobody works, a person's days away, the
rules above and how each status is read can also be changed on the Settings page; saving plans
again. A change there is kept while the app runs, not written to your team file, so a restart plans
from your files as they are. Re-read picks up a new export of the same file.

### The pages

| Page | The question it answers |
|---|---|
| How it will go | Who does what, day by day, and why does a task start when it does? |
| Overview | Where do we stand today? |
| Bottlenecks | What limits the end, and what would one change do? |
| Forecast | How sure do you want to be? The plan played many times, each with its own luck. |
| Was it right? | Each week's prediction against what really happened, and whether the dates have earned trust. |
| People | What does each person do, and what holds them? A team timeline; for each person their own map, their paths as lanes, and a month calendar. |
| Reviewers | Who reviews what, and when? Each reviewer's review path, a map of what each review holds, and their calendar. |
| Reviews | What should be reviewed first? |
| Tasks | Where is any one task, and why? |
| Paths | What can each person work straight down? |
| Map | What is connected to what? |
| Settings | The team and each pace, days away, the rules, and how statuses are read. |
| Data | What was read, and what the plan noticed. |

Every task and every person is a link, and every page has its own address you can bookmark.
Wherever tasks are listed there is a copy button: a task's key, a path's keys in order, a person's
next ten, the review order, or the current filter, as plain text or as a Jira search
(`key in (...)`) that opens the same list in Jira.

### Sharing on an office network

`python app.py your-export.csv --share` lets the other machines on your network open the address
the terminal prints. A reader there sees every page and can search, sort and filter, but cannot
change anything: no settings, no re-read, no forecast run. Only the machine that runs it can.
Nothing goes beyond your network.

## The team and its pace

A Jira export says who holds what, not how fast anyone works. Tell Unblocker in a small JSON file
and pass it with `--team`:

    {"developers": [{"id": "Kamal Nady", "velocity": 3}, {"id": "Omar Haddad", "velocity": 2},
                    {"id": "Sara Nasr", "velocity": 1}],
     "reviewers":  [{"id": "Sara Nasr", "velocity": 4}],
     "start_when": "written",
     "target_per_week": 10}

(These are the people in `examples/jira-export.csv`, so `python app.py examples/jira-export.csv
--team team.json` runs as written.)

- `velocity` is what a person finishes in one working day: tasks written, or reviews passed.
- A person in both lists writes and reviews; `"first": "review"` (the default) or `"write"` on
  their reviewers entry says which they do first.
- `parallel` is a person's sessions at once, a whole number from 1 to 20, counted against the week
  their pace was measured: 1 is as measured and changes nothing. A measured pace already holds
  whatever they ran side by side, so above 1 is a what-if you choose, like forcing a pace: 3 plans
  three times their pace, the pages say "forced", and their busy share is out of 3 sessions. A
  developer who reviews by `--writers-review` gives `review_parallel` for their reviewing.
- Leave `velocity` out and give a **pace history** instead, and the pace is measured: the count of
  each person's last full week over its working days. One move a line:

      {"measured_on": "2026-12-08",
       "events": [{"key": "APP-12", "kind": "written",  "day": "2026-12-01", "who": "Kamal Nady"},
                  {"key": "APP-12", "kind": "reviewed", "day": "2026-12-02", "who": "Sara Nasr"}]}

  `written` is the day a task was handed to review, `reviewed` the day its review passed. A day
  far above a person's other days (a bulk status change) is flagged and left out. On the Settings
  page a measured pace is shown as a fact; you can force another number to see what it would do,
  and go back to the measured one.

## How far to trust the dates

**The order of the work, who is blocked by what, and where the bottleneck is can be relied on.**
They follow from the links and the team, and the same input always gives the same plan.

**A date is only as good as the pace it rests on.** A plan made from one week's pace says what
happens *if that week repeats*, and a team's pace moves from week to week, sometimes a lot. So
Unblocker does not hand you one date:

- every headline day is shown twice, if the last measured week holds and at the average of the
  weeks measured, with how many weeks the pace has held;
- the Forecast page plays the plan many times with each person's pace drawn from their own
  measured weeks, and gives each day with its give-or-take;
- when more tasks are being created than written, it says so first: no end day means anything
  while the list grows, and the plan itself assumes no new task arrives;
- **Was it right?** keeps each plan and sets its weekly numbers against what really happened.
  Trust a date when four weekly predictions in a row have landed within a quarter.

Small differences are not real either: adding a person or raising a pace can move the end a day or
two the wrong way on a small board, so a tried change that moves a day by less than three working
days is reported as no real difference.

## One file to send to somebody: map.py

![The map: every open task as a square, every dependency as a line, one developer's path lit up](docs/unblocker-map.png)

When you want one page to send rather than a site to open, `python map.py your-export.csv` writes it
as one HTML file that works offline. On Windows you can also **drag the CSV onto `map.bat`**; on
macOS or Linux, `./map.sh your-export.csv`. The app also offers the same page under Data.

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
finds in the file, with how many there are. It also lists every status in the file, with how many
tasks are in each and how it read them, commonest first.

### Reviews

Code that is written but not merged is not finished: whatever waits for it cannot start yet. Tell
Unblocker which of your statuses mean that, and how many people review, and the page shows those
tasks as **in review** and never counts them as work that can start:

    python map.py your-export.csv --reviewers 2 --review-hours 1 --status "Code Review=review"

`--status "NAME=STATE"` says what one status means, and wins over the Status Category column.
STATE is one of `done`, `started`, `review`, `sent back`, `not started` or `cancelled`; the status
name is matched without regard to capitals. Repeat it for each status you want to set.
`--reviewers N` is how many people review, and `--review-hours H` how long one review takes them.
Left out, no reviewer is planned, as before.

## What the page shows

1. **When does this end?** — the plan's end, the day 80 of 100 simulated runs end by, and a bar for
   each team size with its date. Read them with **How far to trust the dates** above: the plan with
   nothing going wrong is almost never reached, and the 80% day is only as good as the estimates.
2. **The map** — every open task as a square, every "waits for" as a line.
   - A square's shape says its state: **solid** can start now, **solid with a hole** is started,
     **solid with one corner cut** is in review, **hollow** is blocked.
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
| `--reviewers N` | how many people review code (default: no reviewer is planned) |
| `--review-hours H` | hours a reviewer spends on one review |
| `--status "NAME=STATE"` | what one of your statuses means; repeat for more (see **Reviews**) |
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
4. **The forecast.** The plan is played many times with luck: task sizes allowed to run over, and,
   where paces were measured, each person's pace drawn from their own measured weeks, with people
   away. Each run ends on its own day; the page shows where they fall.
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

- It cannot promise a date. See **How far to trust the dates**.
- It does not plan for tasks that do not exist yet. It tells you when the list is growing.
- It does not read Jira by itself: it reads the export you give it, and a pace history if you have
  one. It knows who is away only if you tell it on the Settings page.
- For a task nobody is named for, the person it shows is its suggestion of who could take it.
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
