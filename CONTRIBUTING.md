# Contributing to hone

Thanks for your interest in contributing to hone! We welcome contributions of all kinds: code, prompts,
documentation, bug reports, ideas and feedback.

## Before you contribute

All contributors must adhere to our [Code of Conduct](CODE_OF_CONDUCT.md).

## How to contribute

### 1. Report issues

If you found a bug, [open an issue](https://github.com/scream4ik/claude-hone/issues) with the `bug` label. Say what
happened, what you expected, and how to reproduce it. Add:

- the hone version (`claude plugin list` shows it) and the Claude Code version (`claude --version`);
- your OS, and whether Claude Code's sandbox is on;
- the output of `/hone:doctor`.

Plans, reports and transcripts can hold your code: quote only the lines that show the problem.

### 2. Suggest features

Open an issue with the `enhancement` label. A change to a prompt is easiest to judge with the run that showed the
problem: what an agent did, what it should have done, and which skill, agent or brief led it there.

### 3. Contribute code

#### Clone the repo and load the plugin from it

```sh
git clone https://github.com/scream4ik/claude-hone.git
claude --plugin-dir ./claude-hone
```

hone needs Python 3.9 or later and nothing else: it uses only the standard library.

#### Run the tests

```sh
python3 tests/run.py
```

It runs several test modules at a time. `python3 tests/run.py test_brief` runs one, and
`python3 -m unittest discover -s tests` runs them one after another.

CI runs them on Linux with Python 3.9 and 3.13, and on Windows, where the hooks and `bin/hone` run in Git Bash.

#### Lint and format

```sh
uvx ruff@0.17.8 check .
uvx ruff@0.17.8 format --check .
```

`ruff.toml` holds the settings, and CI runs both with this ruff version. `ruff format .` fixes the formatting.
`.git-blame-ignore-revs` lists the commit that formatted the whole code; `git config blame.ignoreRevsFile
.git-blame-ignore-revs` makes `git blame` skip it.

#### Run the evals after a prompt change

The tests check hone's code; the evals check its prompts. After a change in `skills/`, `agents/`, `briefs/` or
`docs/pipeline.md`, run the cases it can affect:

```sh
evals/run.sh --tag architect --runs 1
```

Each run calls the model and is billed to your Claude credential. [evals/README.md](evals/README.md) lists the tags
and what the cases cost.

#### Conventions

- Lines in Python and Markdown are at most 120 columns.
- Change one prompt at a time, and say in the pull request what the change should improve and how a retro can tell
  whether it did. Several prompt changes in one release cannot be told apart.
- A prompt file stays within its word ceiling, which `tests/test_prompt_sizes.py` holds: the longer a prompt, the
  easier it is for a model to miss one of its rules. When your change goes over it, first look for text to cut: a rule
  said twice, one that a hook or a check now enforces, or one that nothing needs any more. Raise the ceiling, in the
  same pull request and with the reason in its description, when every line left is needed. Lower it when you cut.
- A change to `lib/` or `hooks/` comes with a test that fails without it.
- Leave the version in `.claude-plugin/plugin.json` alone: the maintainer bumps it at release. Each release
  has a tag, `v<version>`, and a GitHub release that says what changed for a user of the plugin, so say that in your
  pull request too.

### Commit style

Please follow the [Conventional Commits](https://www.conventionalcommits.org/) convention:

```
<type>: short description
<type>(<scope>): short description
```

Use a scope when a commit focuses on one part of hone: a skill (`requirements`, `architect`, `development`, `retro`,
`audit`, `init`, `doctor`) or a part of the code (`hooks`, `archive`, `summary`).

Examples:

- `fix(architect): write the notes beside reads or the plan, never in a turn of their own`
- `fix(summary): count a sub-agent that stops more than once as one agent`
- `docs: say what to do after an audit, and end the audit with the next steps`

**Allowed types:**

- `feat`: a new feature
- `fix`: a bug fix
- `docs`: documentation only
- `style`: formatting only (white-space, line wrapping)
- `refactor`: a change that neither fixes a bug nor adds a feature
- `perf`: a performance improvement
- `test`: adding or fixing tests
- `chore`: other changes, such as a release
- `ci`: CI configuration changes
- `revert`: reverts a previous commit

### Submit a pull request

1. Fork the repository.
2. Create a branch (`git checkout -b fix/my-fix`).
3. Make your changes and commit them (`git commit -m "fix: ..."`).
4. Push to your fork and open a pull request against `main`.

Please make sure the tests and ruff pass before you submit.

## Thank you!

Your contributions help make hone better for everyone. We're glad to have you here!
