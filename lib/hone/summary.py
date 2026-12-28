"""`hone summary`: what the archived runs did and cost, and the size of the prompt files, as Markdown for /hone:retro.

The numbers come from hone.metrics, measured from each run's files in the archive (hone.archive) on every call.

Standard library only.
"""

import re

from hone import archive, metrics

# The order of the session kinds in summary: the pipeline's phases, then sessions that ran no hone skill.
SESSION_ORDER = ("requirements", "architect", "development", "other")
# The prompt files a run loads, by owner: their size is what /hone:retro keeps from growing unchecked. The project's
# .claude/hone/<name>.md are its additions to the plugin's skill or agent of that name.
PLUGIN_PROMPTS = ("agents/*.md", "skills/*/SKILL.md", "briefs/*.md", "docs/*.md")
PROJECT_PROMPTS = ("CLAUDE.md", ".claude/agents/*.md", ".claude/skills/*/SKILL.md", ".claude/hone/*.md")


def print_prompt_sizes():
    print("\n## Prompt size\n")
    print("Words of the prompt files a run loads: the plugin's as installed, the project's in its working tree.\n")
    print("| Owner | File | Words |")
    print("|-------|------|-------|")
    total = 0
    owners = (("plugin", archive.PLUGIN_ROOT, PLUGIN_PROMPTS), ("project", archive.worktree_root(), PROJECT_PROMPTS))
    for owner, root, patterns in owners:
        for path in sorted({p for pattern in patterns for p in root.glob(pattern)}):
            words = len(path.read_text(encoding="utf-8").split())
            total += words
            print(f"| {owner} | {path.relative_to(root).as_posix()} | {words} |")
    print(f"| | Total | {total} |")


def cmd_summary(args):
    store = archive.archive_dir()
    run_ids = args.runs or [r for r in archive.all_runs(store) if r not in archive.covered_runs(store)]
    if not run_ids:
        print("No runs to summarise.")
        print_prompt_sizes()
        return
    runs = [archive.measured_run(store, r) for r in run_ids]

    print("## Runs\n")
    print(
        "| Run | Type | Status | Plugin | Project prompts | Steps | Fix rounds | Reviews | Blocking | Cleanup |"
        " Plan defects | Arbitrations | Escalations | Replans | Amendments | Stops |"
    )
    print(
        "|-----|------|--------|--------|-----------------|-------|------------|---------|----------|---------|"
        "--------------|--------------|-------------|---------|------------|-------|"
    )
    for run in runs:
        t = run["totals"]
        prompts = run["prompts_version"] + ("+dirty" if run.get("prompts_dirty") else "")
        print(
            f"| {run['run_id']} | {run.get('task_type') or '?'} | {run['status']} | {run.get('plugin_version', '?')}"
            f" | {prompts} | {t['steps']}"
            f" | {t['fix_rounds']} | {t['reviews']} | {t['blocking']} | {t['cleanup_found']} | {t['plan_defects']}"
            f" | {t['arbitrations']} | {t['escalations']} | {t['replans']} | {t['amendments']} | {t['stops']} |"
        )

    print("\n## By task type\n")
    print("Compare a metric only within a type: a removal goes wrong in other ways than a feature.\n")
    print(
        "| Type | Runs | Steps | Fix rounds per step | Blocking per review | Cleanup per review |"
        " Plan defects per step | Amendments per step | Output k per step |"
    )
    print(
        "|------|------|-------|---------------------|---------------------|--------------------|"
        "-----------------------|---------------------|-------------------|"
    )
    by_type = {}
    for run in runs:
        by_type.setdefault(run.get("task_type") or "?", []).append(run)
    for task_type, typed in sorted(by_type.items()):
        keys = ("steps", "fix_rounds", "reviews", "blocking", "cleanup_found", "plan_defects", "amendments")
        total = {k: sum(r["totals"][k] for r in typed) for k in keys}
        costed = [r for r in typed if r.get("events_with_usage")]
        costed_steps = sum(r["totals"]["steps"] for r in costed)
        output = (
            f"{sum(r['totals']['output_tokens'] for r in costed) / 1000 / costed_steps:.0f}"
            if costed_steps
            else "not logged"
        )
        steps, reviews = total["steps"] or 1, total["reviews"] or 1
        print(
            f"| {task_type} | {len(typed)} | {total['steps']} | {total['fix_rounds'] / steps:.2f}"
            f" | {total['blocking'] / reviews:.2f} | {total['cleanup_found'] / reviews:.2f}"
            f" | {total['plan_defects'] / steps:.2f} | {total['amendments'] / steps:.2f} | {output} |"
        )

    print("\n## Cost\n")
    print("Sub-agent time and tokens, summed over every coder, reviewer and arbiter of the run.\n")
    print("| Run | Models | Agent minutes | Minutes per step | Input k | Cache read k | Output k |")
    print("|-----|--------|---------------|------------------|---------|--------------|----------|")
    for run in runs:
        t = run["totals"]
        if not run.get("events_with_usage"):
            print(f"| {run['run_id']} | not logged | | | | | |")
            continue
        models = ", ".join(sorted({m for s in run["steps"].values() for m in s.get("models", [])}))
        minutes = t["seconds"] / 60
        per_step = minutes / t["steps"] if t["steps"] else 0
        print(
            f"| {run['run_id']} | {models} | {minutes:.0f} | {per_step:.1f} | {t['input_tokens'] / 1000:.0f}"
            f" | {t['cache_read_tokens'] / 1000:.0f} | {t['output_tokens'] / 1000:.0f} |"
        )

    print_agent_models(runs)
    print_tasks(runs)
    print_gates(runs)

    by_agent = {}
    for run in runs:
        for step in run["steps"].values():
            agent = coder_of(step.get("agent"))
            a = by_agent.setdefault(
                agent,
                {
                    "steps": 0,
                    "fix_rounds": 0,
                    "reviews": 0,
                    "blocking": 0,
                    "cleanup": 0,
                    "plan_defects": 0,
                    "arbitrations": 0,
                    "costed_steps": 0,
                    "seconds": 0,
                },
            )
            if run.get("events_with_usage"):
                a["costed_steps"] += 1
                a["seconds"] += step.get("seconds", 0)
            a["steps"] += 1
            a["fix_rounds"] += step["fix_rounds"]
            a["reviews"] += len(step["reviews"])
            a["blocking"] += sum(r["blocking"] for r in step["reviews"])
            a["cleanup"] += sum(r["cleanup"] for r in step["reviews"])
            a["plan_defects"] += step["plan_defects"]
            a["arbitrations"] += step["arbitrations"]

    print("\n## By agent\n")
    print(
        "| Agent | Steps | Fix rounds per step | Blocking per review | Cleanup per review | Plan defects |"
        " Arbitrations | Minutes per step |"
    )
    print(
        "|-------|-------|---------------------|---------------------|--------------------|--------------|"
        "--------------|------------------|"
    )
    for agent, a in sorted(by_agent.items()):
        per_step = a["fix_rounds"] / a["steps"] if a["steps"] else 0
        per_review_b = a["blocking"] / a["reviews"] if a["reviews"] else 0
        per_review_c = a["cleanup"] / a["reviews"] if a["reviews"] else 0
        minutes = f"{a['seconds'] / 60 / a['costed_steps']:.1f}" if a["costed_steps"] else "not logged"
        print(
            f"| {agent} | {a['steps']} | {per_step:.2f} | {per_review_b:.2f} | {per_review_c:.2f}"
            f" | {a['plan_defects']} | {a['arbitrations']} | {minutes} |"
        )

    print_sessions(runs)
    print_tools(runs)

    missing = [r["run_id"] for r in runs if not r.get("events_logged")]
    if missing:
        print(f"\nNo sub-agent events logged for: {', '.join(missing)} (hook not installed or not firing).")
    print_prompt_sizes()


def print_agent_models(runs):
    print("\n## Models by agent\n")
    print(
        "The models each sub-agent of the run ran on; the Sessions table has those of the sessions. A prompt change"
        " judged across runs in which its agent changed model is judged together with that change.\n"
    )
    print("| Run | Agent | Models |")
    print("|-----|-------|--------|")
    for run in runs:
        agent_models = run.get("agent_models") or {}
        if not agent_models:
            print(f"| {run['run_id']} | not logged | |")
        for agent, models in sorted(agent_models.items()):
            print(f"| {run['run_id']} | {agent} | {', '.join(sorted(models))} |")


def print_tasks(runs):
    print("\n## Cost by task\n")
    print(
        "The Cost table split by what each sub-agent was sent to do, per task. Fix, continued: a coder continued with"
        " SendMessage for its fix round. Review, again: a step's review after a fix round or an amendment.\n"
    )
    print("| Run | Task | Tasks | Turns per task | Input k per task | Cache read k per task | Output k per task |")
    print("|-----|------|-------|----------------|------------------|-----------------------|-------------------|")
    for run in runs:
        tasks = run.get("tasks") or {}
        order = [k for k in metrics.TASK_ORDER if k in tasks] + sorted(k for k in tasks if k not in metrics.TASK_ORDER)
        for task in order:
            sums, n = tasks[task], tasks[task]["tasks"]
            print(
                f"| {run['run_id']} | {task} | {n} | {sums['turns'] / n:.1f} | {sums['input_tokens'] / 1000 / n:.0f}"
                f" | {sums['cache_read_tokens'] / 1000 / n:.0f} | {sums['output_tokens'] / 1000 / n:.1f} |"
            )


def print_gates(runs):
    """The checks of the project's own that the steps of RUNS went through; nothing when there were none."""
    rows = [(run["run_id"], status, sums) for run in runs for status, sums in (run.get("gates") or {}).items()]
    if not rows:
        return
    print("\n## Gates\n")
    print("The project's own checks of a step after its review. A fix round that a gate asked for is in Fix rounds.\n")
    print("| Run | Gate | Reports | Approved | Blocking | Cleanup |")
    print("|-----|------|---------|----------|----------|---------|")
    for run_id, status, sums in rows:
        print(
            f"| {run_id} | {status} | {sums['reports']} | {sums['approved']} | {sums['blocking']} | {sums['cleanup']} |"
        )


def session_row(run_id, part, count, sums):
    models = ", ".join(sorted(sums["models"])) or "?"
    return (
        f"| {run_id} | {part} | {count} | {models} | {sums['turns']} | {sums['max_context'] / 1000:.0f}"
        f" | {sums['input_tokens'] / 1000:.0f} | {sums['cache_read_tokens'] / 1000:.0f}"
        f" | {sums['output_tokens'] / 1000:.0f} |"
    )


def print_sessions(runs):
    print("\n## Sessions\n")
    print(
        "Every session of the run, from the transcripts: the main conversation of each phase, and all their"
        " sub-agents. Development's not in events: sub-agents of /hone:development the Cost table misses, launched"
        " outside the orchestrator's templates or while its hook was missing. Architect: exploring, until its first"
        " write of the plan; writing and checking, from there on (the self-check and the user's review included), a"
        " split of the architect row above. Max context: the largest prompt of one turn.\n"
    )
    print("| Run | Part | Count | Models | Turns | Max context k | Input k | Cache read k | Output k |")
    print("|-----|------|-------|--------|-------|---------------|---------|--------------|----------|")
    for run in runs:
        measured = run.get("sessions")
        if not measured:
            print(f"| {run['run_id']} | not logged | | | | | | | |")
            continue
        total = metrics.new_session_sums()
        kinds = measured["kinds"]
        order = [k for k in SESSION_ORDER if k in kinds] + sorted(k for k in kinds if k not in SESSION_ORDER)
        phases = measured.get("phases") or {}
        for kind in order:
            print(session_row(run["run_id"], kind, kinds[kind]["sessions"], kinds[kind]))
            for part in (p for p in phases if p.startswith(f"{kind}: ")):
                print(session_row(run["run_id"], part, phases[part]["sessions"], phases[part]))
        parts = (("sub-agents", measured["subagents"]), ("of them development's not in events", measured["unlogged"]))
        for part, sums in parts:
            if sums["sessions"]:
                print(session_row(run["run_id"], part, sums["sessions"], sums))
        for sums in list(kinds.values()) + [measured["subagents"]]:
            for key in metrics.SESSION_KEYS:
                total[key] += sums[key]
            total["max_context"] = max(total["max_context"], sums["max_context"])
            total["models"] += [m for m in sums["models"] if m not in total["models"]]
        print(session_row(run["run_id"], "total", sum(k["sessions"] for k in kinds.values()), total))


def by_count(counts):
    return ", ".join(f"{kind} {n}" for kind, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))) or "none"


def print_tools(runs):
    print("\n## Tools\n")
    print(
        "The sub-agents' tool calls, from their transcripts. Polls: sleep and wait loops. Repeated: a command one agent"
        " ran 3 or more times. Slow: 60 s to 10 min from a command's call to its result. Waits: a call that took"
        " longer than the Bash tool's 10 min limit allows, so it waited for your approval or while the machine slept;"
        " its time is left out of Agent minutes, as is the time between the end of a sub-agent's turn and the next message"
        " it got, unless its own background command ran.\n"
    )
    print(
        "| Run | Sub-agents | Calls | Failed | Failures by kind | Polls | Repeated | Slow | Waits | Results k chars |"
    )
    print(
        "|-----|------------|-------|--------|------------------|-------|----------|------|-------|-----------------|"
    )
    by_agent = {}
    for run in runs:
        total = metrics.new_tools()
        for agent, tools in run["tools"].items():
            located = {
                field: [{**item, "run": run["run_id"]} for item in tools[field]]
                for field in ("repeated", "slow", "waits", "reads")
            }
            metrics.add_tools(total, tools)
            metrics.add_tools(by_agent.setdefault(agent, metrics.new_tools()), tools | located)
        if not total["agents"]:
            print(f"| {run['run_id']} | not logged | | | | | | | | |")
            continue
        print(
            f"| {run['run_id']} | {total['agents']} | {total['calls']} | {sum(total['failed'].values())}"
            f" | {by_count(total['failed'])} | {total['polls']} | {len(total['repeated'])} | {len(total['slow'])}"
            f" | {len(total['waits'])} | {chars_by_tool(total['result_chars'])} |"
        )
    if not by_agent:
        return

    print(
        "\n| Agent | Sub-agents | Calls per sub-agent | Failed | Failures by kind | Polls | Repeated | Slow | Waits |"
        " Results k chars per sub-agent |"
    )
    print(
        "|-------|------------|---------------------|--------|------------------|-------|----------|------|-------|"
        "-------------------------------|"
    )
    for agent, a in sorted(by_agent.items()):
        per_agent = {tool: chars / a["agents"] for tool, chars in a["result_chars"].items()}
        print(
            f"| {agent} | {a['agents']} | {a['calls'] / a['agents']:.1f} | {sum(a['failed'].values())}"
            f" | {by_count(a['failed'])} | {a['polls']} | {len(a['repeated'])} | {len(a['slow'])} | {len(a['waits'])}"
            f" | {chars_by_tool(per_agent)} |"
        )

    most_read = {}
    for a in by_agent.values():
        for item in a["reads"]:
            times, chars = most_read.get((item["run"], item["file"]), (0, 0))
            most_read[(item["run"], item["file"])] = (times + item["times"], chars + item["chars"])
    if most_read:
        print("\nFiles read most (each sub-agent keeps its top 5, so these are lower bounds):\n")
    for (run_id, file), (times, chars) in sorted(most_read.items(), key=lambda kv: -kv[1][1])[:10]:
        print(f"- {chars / 1000:.0f} k chars in {times} reads in {run_id}: `{file}`")

    repeated = sorted(
        ((item, agent) for agent, a in by_agent.items() for item in a["repeated"]), key=lambda x: -x[0]["times"]
    )
    slow = sorted(
        ((item, agent) for agent, a in by_agent.items() for item in a["slow"]), key=lambda x: -x[0]["seconds"]
    )
    if repeated or slow:
        print("\nCommands to look at:\n")
    for item, agent in repeated[:5]:
        print(f"- {item['times']}x by {agent} in {item['run']} {item['step']}: `{item['command']}`")
    for item, agent in slow[:5]:
        print(f"- {item['seconds']} s by {agent} in {item['run']} {item['step']}: `{item['command']}`")


def chars_by_tool(chars):
    """Characters of tool results put into the context, in thousands, the largest tools first."""
    ranked = sorted(chars.items(), key=lambda kv: (-kv[1], kv[0]))
    return ", ".join(f"{tool} {n / 1000:.0f}" for tool, n in ranked[:4]) or "not logged"


def coder_of(agent):
    """The coder of a step: the agent_type its coder events carry (`hone:coder`, `coder-db`), or, for a step without
    events, the agent its plan cell names first (a cell may read "`hone:coder` / api; review `hone:code-reviewer`")."""
    text = (agent or "").strip()
    quoted = re.search(r"`([^`]+)`", text)
    if quoted:
        return quoted.group(1)
    first = re.match(r"[\w:.-]+", text)
    return first.group() if first else "?"
