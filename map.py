# Copyright 2026 Kamal Nady
#
# This program is free software: you can redistribute it and/or modify it under the terms of
# the GNU Affero General Public License as published by the Free Software Foundation,
# version 3 of the License only.
#
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY;
# without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
# See the GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License along with this
# program. If not, see <https://www.gnu.org/licenses/>.
"""Turn a Jira CSV export into the Unblocker page, and open it.

    python map.py your-export.csv

Reads the export, works out the plan, writes everything into out/<file name>/ and opens the page.
Nothing is sent anywhere. See README.md for the options.
"""
import argparse
import io
import json
import os
import subprocess
import sys
import webbrowser
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))


def planner(*args):
    """Run one planner command, show what it says, and stop if it fails."""
    run = subprocess.run([sys.executable, "-m", "planner", *args], cwd=HERE,
                         env=dict(os.environ, PYTHONPATH=HERE, PYTHONIOENCODING="utf-8"),
                         capture_output=True, text=True, encoding="utf-8")
    text = (run.stdout or "") + (run.stderr or "")
    if text.strip():
        print(text.rstrip())
    if run.returncode:
        sys.exit(run.returncode)


def now_text():
    moment = datetime.now()
    hour = moment.hour % 12 or 12
    return "%s %d:%02d %s" % (moment.strftime("%Y-%m-%d"), hour, moment.minute,
                              "AM" if moment.hour < 12 else "PM")


def is_jira_export(path):
    with io.open(path, encoding="utf-8-sig", errors="replace") as f:
        return "Issue key" in f.readline()


def task_count(path):
    with io.open(path, encoding="utf-8") as f:
        data = json.load(f)
    tasks = data.get("tasks") if isinstance(data, dict) else data
    return len(tasks or [])


def main():
    ap = argparse.ArgumentParser(description="Turn a Jira CSV export into the Unblocker page.")
    ap.add_argument("export", help="the CSV Jira exported (or a task file written by hand, .json)")
    ap.add_argument("--in-hand", type=int, default=2, metavar="N",
                    help="how many tasks one person holds at once (default 2)")
    ap.add_argument("--quick", action="store_true",
                    help="skip the forecast: much faster, but no 80%% date")
    ap.add_argument("--start", metavar="WHEN", help='"YYYY-MM-DD h:mm AM" (default: now)')
    ap.add_argument("--hours-per-point", type=float, metavar="H",
                    help="hours for one story point, when a task has no time estimate")
    ap.add_argument("--link", default="Blocks", metavar="TYPE",
                    help='the link type meaning "cannot start until that is finished"')
    ap.add_argument("--developers", metavar="N",
                    help="for a task file that names no team: how many people work on it")
    ap.add_argument("--reviewers", type=int, metavar="N",
                    help="how many people review code (default: no reviewer is planned)")
    ap.add_argument("--review-hours", type=float, metavar="H",
                    help="hours a reviewer spends on one review")
    ap.add_argument("--status", action="append", default=[], metavar="NAME=STATE",
                    help='what one of your statuses means, such as "Code Review=review"; repeat for more')
    ap.add_argument("--out", metavar="FOLDER", help="where to write the results")
    ap.add_argument("--no-open", action="store_true", help="do not open the page")
    a = ap.parse_args()

    export = os.path.abspath(a.export)
    if not os.path.isfile(export):
        sys.exit("No file at %s" % export)
    name = os.path.splitext(os.path.basename(export))[0]
    out = os.path.abspath(a.out or os.path.join(HERE, "out", name))
    os.makedirs(out, exist_ok=True)

    if export.lower().endswith(".csv"):
        if not is_jira_export(export):
            sys.exit("%s has no \"Issue key\" column, so it is not a Jira export. Export it from "
                     "Jira's issue search with Export -> CSV (all fields)." % export)
        print("Reading the export...")
        tasks = os.path.join(out, "tasks.json")
        args = ["import-jira", export, "--out", tasks, "--link", a.link]
        if a.hours_per_point:
            args += ["--hours-per-point", str(a.hours_per_point)]
        if a.reviewers is not None:
            args += ["--reviewers", str(a.reviewers)]
        if a.review_hours is not None:
            args += ["--review-hours", str(a.review_hours)]
        for given in a.status:
            args += ["--status", given]
        planner(*args)
    else:
        tasks = export
    if not task_count(tasks):
        sys.exit("There is no task to plan in %s. The notes above say why." % export)

    settings = os.path.join(out, "settings.json")
    with open(settings, "w", encoding="utf-8") as f:
        json.dump({"in_hand": a.in_hand}, f)
    start = a.start or now_text()
    print("\nPlanning from %s, each person holding up to %d task%s at once%s..."
          % (start, a.in_hand, "" if a.in_hand == 1 else "s",
             " (quick: no forecast)" if a.quick else "; the forecast takes a few minutes on a big export"))
    more = ["--developers", a.developers] if a.developers else []
    planner("plan", tasks, "--parameters", settings, "--start", start, *more,
            "--runs", "0" if a.quick else "100", "--title", name, "--brief", "--out", out)

    page = os.path.join(out, "brief.html")
    print("\nThe map: %s" % page)
    if not a.no_open:
        webbrowser.open("file:///" + page.replace(os.sep, "/").lstrip("/"))


if __name__ == "__main__":
    main()
