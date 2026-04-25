# Napkin

A local skill used in this repository to give the agent persistent operational memory.

The agent maintains a markdown file in this repo (`.napkin/napkin.md`) where it tracks recurring mistakes, corrections, preferences, and reliable tactics. It reads the file at session start and curates it continuously while working.

This is a lightweight runbook, not a session log.

## How it is used here

This repository already contains the skill in [.github/skills/napkin](.github/skills/napkin).
It is intended to keep the agent aligned with cdc-btg execution rules and recurring architectural guardrails.

## How it works

1. **Session start**: Agent reads `.napkin/napkin.md` in the current repo. If it doesn't exist, it creates one.
2. **During work**: Agent curates recurring mistakes, corrections, patterns and preferences as they happen.
3. **Over sessions**: The napkin compounds and reduces repeated mistakes in this repo.

## What gets logged

- Wrong assumptions that are likely to repeat in cdc-btg
- Your corrections and working preferences
- Tool or environment surprises that affect execution reliability
- Architectural guardrails worth repeating
- Approaches that consistently work in this codebase

## The napkin

Lives at `.napkin/napkin.md` in this repo. The agent curates the structure to match the project's domain and operating model.

For cdc-btg, the most useful entries tend to be:

- mandatory container-based execution rules;
- validation order and coverage expectations;
- event-driven domain flow guardrails;
- SQS/SNS reliability and payload handling gotchas;
- stable testing patterns used by the project.

You can `.gitignore` it or commit it. Committing it shares the same learned patterns with other contributors.

## License

MIT
