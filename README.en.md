# GeorgePM

[![GeorgePM Tests](https://github.com/george1101-hub/GeorgePM/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/george1101-hub/GeorgePM/actions/workflows/tests.yml)

[中文](README.md) · [Example](examples/meeting-room/README.md) · [Validation](VALIDATION.md) · [Contributing](#contributing) · [MIT license](LICENSE)

GeorgePM v0.5.0 gives a product team three skills for writing requirements, reviewing interactive prototypes and handing specifications to engineering and QA. Start at the stage that matches your question. Prompts can be in English. The detailed templates and the example UI are in Chinese.

| Skill | Try asking |
| --- | --- |
| [pm-define](skills/pm-define/SKILL.md) | Review this PRD for ambiguous rules. Show one user action that would expose each ambiguity. Leave the draft unchanged. |
| [pm-prototype](skills/pm-prototype/SKILL.md) | Fix just the cancel dialog. Preserve the surrounding UI and check that reopening it does not restore stale highlights. |
| [pm-deliver](skills/pm-deliver/SKILL.md) | Trace AC-004 to the current specification. Which outcomes were simulated and which have service-level evidence? |

## Ask a short question

Use the decision you need to choose a skill. The same booking example can lead to three different questions.

- **pm-define** — “Someone proposed a ten-minute gap. The team agreed only to reword the warning. What changes in the PRD?”
- **pm-prototype** — “The booking succeeded. Why does the same slot now show a conflict? Can this clip establish smooth motion?”
- **pm-deliver** — “QA passed the old rule. Does that cover AC-004 after the booking boundary changed?”

Review requests stay read-only. Translation, transcription and ordinary video edits do not start a product workflow. Existing commands, full deliverables and focused edits remain available.

If a short question misses its skill, name it explicitly or merge the optional [project instructions](docs/project-routing.md) into your project's `AGENTS.md` or `CLAUDE.md`. Keep existing instructions. The plugin does not edit your settings. See [how Codex lists skills](https://learn.chatgpt.com/docs/build-skills).

## Try the offline example

Extract the package and open [demo.html](examples/meeting-room/demo.html) in a browser. In the first room, try booking 11:00–12:00. The existing reservation ends at 11:30, so the app reports a conflict and keeps your input. Change the start to 11:30. The two intervals now touch and the booking succeeds. Reload to reset the demo.

![The meeting-room demo with a time selector and a list of bookings](docs/images/meeting-room.png)

Follow AC-004 from the [PRD](examples/meeting-room/stage1-prd.md) through the [prototype map](examples/meeting-room/stage2-contract.md) to the [handoff](examples/meeting-room/stage3-delivery.md). This example runs in memory. It covers one interaction flow. The full review workbench is described [separately](docs/visual-examples.md).

## Review a recording

Watch the [8.4-second silent clip](examples/meeting-room/booking.mp4). Why does the same time range succeed and then fail? Ask for timestamps, the matching acceptance criteria, and what remains unverified on the server. The [review guide for GPT-6.3 Astra](docs/recording-review.md) covers interview audio, screen recordings and longer tasks. These are optional capabilities. The [written walkthrough](examples/meeting-room/README.md) works without media tools.

## Trace a decision across versions

Run this at the extracted package root with Python 3.10 or later.

```sh
python3 scripts/check_handoff.py --example --trace AC-004 --baseline examples/meeting-room/previous-prd.md
```

The fictional earlier PRD treats adjacent meetings as a conflict. The current rule allows them. `baseline.changes` lists the IDs, changed columns and locations. `trace.rows` shows the matching source, prototype and delivery rows, including their text and line numbers. The current documents can agree even when the rule changed. Review the change separately from the consistency result.

Try a single REQ, AC or EP with `--trace`. Omit it to keep row contents out of the report. With `--baseline`, supply a previous marked PRD and pass the current documents in workflow order. See the [walkthrough](examples/meeting-room/README.md) and [format guide](docs/handoff-check.md).

## Use the local package

Replace the quoted path with the extracted directory containing `plugin.json`, including its hidden folders. Choose the commands for your host.

**Codex CLI**

```sh
codex plugin marketplace add "/absolute/path/to/GeorgePM"
codex plugin add georgepm@georgepm-marketplace
```

**Claude Code CLI**

```sh
claude plugin marketplace add "/absolute/path/to/GeorgePM"
claude plugin install georgepm@georgepm-marketplace
```

For the [public repository](https://github.com/george1101-hub/GeorgePM), use `george1101-hub/GeorgePM` in place of the path. Its current release may differ from your local package. See the [OpenAI packaging guide](https://developers.openai.com/plugins/build/plugins) and [Claude Code installation guide](https://code.claude.com/docs/en/plugins/install). You can also copy an individual skill with its entire directory into a supported skills location.

## Verify a handoff

Use Python 3.10+ at the package root. These checks use only the standard library.

```sh
python3 scripts/check_handoff.py --example
python3 scripts/validate_package.py
```

The [optional handoff checker](docs/handoff-check.md) reads marked Markdown tables in workflow order. It checks requirement, acceptance and event links, then compares inherited Given, When and Then text. Missing links and unexpected changes produce a nonzero exit status. Human review is still needed to establish whether the rules are correct and the service works.

Browser tests require an existing Playwright installation and Chromium. The package includes no model runtime, account credentials or automatic publisher.

## Contributing

**Every change, including documentation, must go through a pull request (PR) and pass automated tests before it can be merged into `main`. Direct pushes and force pushes to `main` are blocked even when tests pass.**

1. **Create a branch** from the latest `main`. If you don't have write access, fork the repository first and create the branch in your fork.
2. **Make and test your changes.** Run the two commands above from the repository root. See [Validation](VALIDATION.md) for additional checks relevant to your changes. Use fictional data and keep private information and credentials out of commits.
3. **Open a PR.** Push your branch and target `main` in `george1101-hub/GeorgePM`. Explain what changed, who or what it affects, and how you tested it. For bug fixes, include reproduction steps and the expected and actual results.
4. **Wait for the automated tests to pass.** Open the PR's **Checks** tab and look for [GeorgePM Tests](https://github.com/george1101-hub/GeorgePM/actions/workflows/tests.yml). The required check `Package, handoff and Chromium` blocks merging while pending or failing. If it fails, review the logs and push a fix to the same branch. If `main` changes, update your branch and wait for all required checks to pass again.
