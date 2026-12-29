[🇬🇧 English](README.md) | [🇯🇵 日本語](README.ja.md)

# mgmt-kit

[![board](https://github.com/yktsnet/mgmt-kit/actions/workflows/board.yml/badge.svg)](https://github.com/yktsnet/mgmt-kit/actions/workflows/board.yml)

This repository connects the work of teams that build with AI agents to the non-engineers who evaluate it, so that hiring, growth, and reviews are all decided on the same criteria.
At its center is Board, a web app. Verdicts only need to be written in a familiar spreadsheet.

| Part | What it is | How Board uses it | Location |
|---|---|---|---|
| ladder | The criteria: eight axes, five levels, and a statement for each cell | It becomes the first version of Board's definition, which you then refine in Board's settings | `ladder/` |
| usage | A daily tally of each member's Claude Code usage and GitHub activity | Adds counts of the workflow skills to the review of axis B (running AI development workflows) and shows usage on the Now tab | `usage/` |
| Board | The web app that turns verdicts in the sheets into levels and shows reviews, the current state, and hiring | — | `board/` |

Documents linked from this page are in Japanese unless noted.

## Screens

| | |
|---|---|
| **Review**<br>![One person's review page: levels on the eight axes, with a verdict and evidence for each item](board/docs/screenshots/review.png) | **Now**<br>![Now: the one axis to raise next, and Claude Code usage](board/docs/screenshots/now.png) |
| The verdict and evidence on each item determine the level on each axis and the person's level. The Reviewer submits, and a Manager approves. Items on axis B that call for skill counts show them, taken from Claude Code usage data | Between reviews, pick one axis for each person to raise next. Claude Code usage is shown next to the team average |
| **Hiring**<br>![Hiring list: the level each opening requires, and each candidate's level per axis](board/docs/screenshots/hiring.png) | **Settings**<br>![Settings: items and evidence for the axis × level definition](board/docs/screenshots/settings.png) |
| Interviews are judged on the same items as current members. Axes below the opening's required level are shown in red. You also advance the hiring stage here | Set the items and version of the axis × level definition, each member's Reviewer and roles, and the openings. A version already used by a review or interview cannot be edited; create a new version instead |

## Why

The people who decide hiring, growth, and reviews are often not engineers, but executives or HR. Engineers' work, though, shows up in repository output and in how they use AI, both of which are hard for those people to read. If they decide without being able to read it, the criteria vary with who is looking, and hiring, growth, and reviews each run on their own scale. People then have to keep reconciling the differences between them.

mgmt-kit lets executives and HR decide hiring, growth, and reviews on one set of criteria, called ladder, without changing how they work. They only need to write verdicts and interview notes in spreadsheets. Engineers set up and run Board, which turns them into levels.

ladder is a table. Its eight axes are what gets measured, and its five levels, L1 to L5, are how much a person can be trusted to handle alone. Each cell has a statement that tells you what to open in the repository to check whether it holds.

The statements cannot be checked if the team keeps these things in different places. So the team gets workflows, which are procedures for developing with AI agents, that make the form and location of output consistent. [sdlc-kit](https://github.com/yktsnet/sdlc-kit) distributes them. Build the workflows after deciding the axes. If you standardize without deciding what to measure, only the file formats match, and the output never contains what a review needs.

Members and candidates share the same axes; only the evidence differs. If you hire by a separate standard, the scale no longer fits once you start developing the people you hired.

## In Use

The development company I work for uses this approach. At the start there were no numbers showing who used AI, how much, or what came out of it, and everyone's output had a different shape. So aligning the procedures and tallying usage and results began at the same time.

| | Before | Since |
|---|---|---|
| Use of AI | Too many people to see who was using it, and how much | The daily tally shows it, so people who are not getting much out of it can be approached and taught |
| Output | A different shape for each person, so it could not be compared | The procedures are aligned, and even newcomers produce the same shape |
| Hiring | Judgment varied with who was looking | Job postings are written and candidates are judged on the same criteria as current members |

Procedures were first tried in my own development environment, then introduced one at a time to suit each project and person. They keep being revised with feedback from the people who use them. This repository is a general version of what the company uses, with its internal values removed.

## Quick Start

```bash
git clone https://github.com/yktsnet/mgmt-kit.git
cd mgmt-kit/board
docker compose up
```

To start it without Docker, see [board/README.md](board/README.md) (in Japanese).

Open http://localhost:8000. With no configuration, it starts in demo mode on the ten fictional members and candidates in `board/samples/`; pick a member on the login screen. Settings, review states, and records live in a volume, so they survive `docker compose down` and `up`.

For real use, such as in a company, set environment variables so that Board uses Google sign-in and reads sheets from Drive. The variables come in three groups: sign-in (`BOARD_GOOGLE_CLIENT_ID`, `BOARD_ALLOWED_DOMAIN`, `BOARD_MANAGERS`, `BOARD_SESSION_KEY`), reading the sheets (`BOARD_SOURCE`, `BOARD_DRIVE_FOLDER_ID`, `BOARD_SERVICE_ACCOUNT_KEY`, `BOARD_SYNC_INTERVAL`), and usage data (`BOARD_USAGE_DIR`). [board/docs/setup.md](board/docs/setup.md) explains each value and the setup steps, and [board/docs/sheets.md](board/docs/sheets.md) describes the layout of the sheets on Drive.

## How it works

```mermaid
flowchart TD
    Dev(["👩‍💻 Engineers"]) ==>|develop with workflow skills| Out[/"📁 Repo output"/]
    Dev -.->|usage records| Use[/"📊 AI usage data"/]
    Out -.->|counts of commits, PRs| Use
    Out ==>|checked against verdict texts| Rev(["🧑‍⚖️ Reviewer"])
    subgraph Biz["What executives and HR touch"]
        Sheet[/"📝 Spreadsheets"/] -.-> Board{{"📋 Board"}}
    end
    Rev ==>|write verdicts| Sheet
    Use -.->|running the workflows?| Board
    Board ==>|levels, next axis| Boss(["👔 Executives, HR"])
```

Thick lines are actions people take; dotted lines are data that usage and Board collect and read automatically.

Running the workflows leaves a record of the work in both the output and the usage data, and each supports a different judgment.

- **Output sets the level.** The workflows keep output in a consistent form and place, and each ladder statement says what to open in the repository to check whether it holds. Reviewers open the place a statement points to, judge it, and write the verdict and its evidence in the sheet. Candidates have no output, so interviewers apply the same statements to what they hear in interviews
- **Usage data shows whether people develop the way the workflows prescribe.** Every day, usage collects each member's Claude Code usage (tokens, skills, subagents) and GitHub activity (commits, PRs, issues, lines), so you can see whether the amount used turns into a matching amount of work in issues and PRs. [The target state](usage/tools/usage/claude-code/README.md#あるべき姿) explains what to look at and how to tell what is missing

Executives and HR only touch the sheets and Board's screens. Verdicts are written in the sheets, so reviewers and interviewers do not need to be engineers either. People decide whether to hire someone and which axis to raise next; Board lays out what they need to make that decision.

### Roles

| Role | Tabs | Scope |
|---|---|---|
| Manager | Review, Now, Hiring, Settings | Everything. Can approve reviews |
| Reviewer (a member with assignees) | Review, Now | Reviews and records of their assignees. Their own review only once Approved |
| Member with Hiring | Now, Hiring | All of hiring |
| Member | Now | Their own row and the team average. Once their own review is Approved, the Review tab shows it too |

Roles can overlap. [board/docs/decisions.md](board/docs/decisions.md#見せる範囲) gives the rules for what each role sees and the reasons for them.

## Tech Stack

| Layer | Technology | Reason |
|---|---|---|
| Screens and API | FastAPI with Jinja2 HTML | No frontend build; you can change everything in Python |
| Input | Google Sheets (Sheets API); the demo reads local `.xlsx` (openpyxl) | Decision makers only write in a familiar sheet. Production and the demo read it the same way |
| Storage | SQLite (a Docker volume) | The definition, members, states, and records live only in Board and are never duplicated in the sheets |
| Sign-in | Sign in with Google (google-auth) | No passwords to store, and Workspace controls who can get in |
| Usage data | usage's daily JSON | Reads the daily tally as is and adds it to the evidence |
| Run | Docker Compose | `docker compose up` alone starts the demo |

## Design Decisions

- **Input is Google Sheets, not Excel**: `.xlsx` files on Drive run into compatibility mode and sync conflicts. The work is entering values and simple tallies, which needs no Excel-only features
- **Sheets are read as copies; Board holds the definition, members and roles, openings, and review and hiring states**: with the definition or assignments in both places, you cannot tell which one is right
- **The definition is versioned, and a version used by a review or interview cannot be edited**: the basis of past verdicts must not change later
- **Candidates are judged on the same items as members**: this puts both on one scale. Candidates have no usage data, so hiring does not show it
- **One rule limits what each role sees**: filtering the list, the person page, the Now tab, and the API separately would leak something somewhere
- **Usage data alone never sets a score**: it only shows how things stand between reviews

[board/docs/decisions.md](board/docs/decisions.md) (Japanese) lists every decision and what is out of scope.

## Without Board

You can also bring in just the ladder and the usage reports, without Board.

**Scoring skill**: copy it, together with `docs/`, into the repository that holds the work of the person being scored. The result is a score on each of the eight axes, the level, and the one axis to raise next. By default it is not written to a file. Whoever decides to keep results first decides where they go and how real names are handled.

```bash
git clone https://github.com/yktsnet/mgmt-kit.git
cp mgmt-kit/ladder/docs/{ladder,scoring,hiring,adapt}.md ~/repos/target/docs/
cp -r mgmt-kit/ladder/.claude/skills/ladder-score ~/repos/target/.claude/skills/
```

**Usage reports**: these lay out each member's Claude Code usage every day and also count the organization's GitHub Actions minutes. `usage/` mirrors the layout of the repository it goes into, so copy it into a repository for management and delete the sample data and roster.

```bash
cp -R mgmt-kit/usage/. <management-repo>/
cd <management-repo>/tools/usage
rm -rf claude-code/{data,members,charts} github-actions/{data,charts} claude-code/github.json
```

Then follow the setup steps in the copied [tools/usage/README.md](usage/tools/usage/README.md#導入の手順) and change the values it lists as specific to your organization.

## Scope

- usage assumes a team that works through GitHub issues and PRs and uses Claude Code. Work done on GitLab or with other agents cannot be evaluated
- Candidates have no usage data, so usage applies only to current members
- [The list of guarantees](docs/guarantees.md) records what Board promises and the tests that hold it to those promises. It is generated from the `Guarantee:` comment right before each test. People do not read the list through: they ask what they want to know, and the agent looks it up and answers with the promise and the test that holds it. Behavior not listed there may change without notice
- All people, repositories, and data in the samples are fictional. `scripts/sample-usage.py` generates the dummy usage data, then each report's `render.py` rebuilds its tables and charts

## Docs

| Document | Contents |
|---|---|
| [ladder/docs/ladder.md](ladder/docs/ladder.md) | Eight axes, five levels, the statement for each cell, and what to read when judging. ladder/README.md explains how the source of truth is split |
| [ladder/docs/personas.md](ladder/docs/personas.md) | Reference personas for each level |
| [ladder/docs/scoring.md](ladder/docs/scoring.md) | Scoring a member and choosing the next axis to raise |
| [ladder/docs/hiring.md](ladder/docs/hiring.md) | Applying the same axes to candidates |
| [ladder/docs/adapt.md](ladder/docs/adapt.md) | What to replace when bringing it into your company |
| [ladder/docs/ref/sources.md](ladder/docs/ref/sources.md) | The public ladders it builds on, and their licenses |
| [ladder/README.md](ladder/README.md) | Slides that show the whole ladder at a glance |
| [usage/tools/usage/claude-code/README.md](usage/tools/usage/claude-code/README.md) | The Claude Code usage tables, and the target state |
| [board/README.md](board/README.md) | Where to start if you're changing Board |
| [training/README.md](training/README.md) | A proposal for AI study sessions for engineers placed at client sites |

## License

MIT
