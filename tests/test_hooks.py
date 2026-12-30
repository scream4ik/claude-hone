"""The plugin's hooks, run through hooks/python.sh as hooks/hooks.json runs them."""

import hashlib
import json
import os
from datetime import datetime, timedelta, timezone

from hone import archive, errlog
from support import ROOT, TempHomeCase, git, run_hook

# Records of a coder's transcript, for LogSubagentTest.logged_usage.
TASK = (0, "user", "Implement step S2 of plans/implementation-plan.md.")
SAYS = [{"type": "text", "text": "Done."}]
CALLS = [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "pytest -q"}}]
RESULT = [{"type": "tool_result", "tool_use_id": "t1", "content": "ok"}]
NOTICE = "[SYSTEM NOTIFICATION - NOT USER INPUT]\n<task-notification>\n<status>completed</status>"


class GuardTest(TempHomeCase):
    def guard(self, tool, **tool_input):
        return run_hook("guard_archive.py", {"tool_name": tool, "tool_input": tool_input})

    def test_blocks_every_path_into_the_archive(self):
        for tool, field, value in (
            ("Read", "file_path", "/home/me/.hone/shop-1a2b/hone-archive/runs/x/progress.md"),
            ("Bash", "command", "cat ~/shop-hone-archive/retros/2026-12-01.md"),
            ("Glob", "pattern", "**/hone-archive/**"),
            ("Grep", "path", "/home/me/.hone/shop-1a2b/hone-archive"),
            # "Ё" is 0xD0 0x81 in UTF-8, and 0x81 is not a character in cp1252: read in the Windows code page, this
            # input would fail to decode, and a guard that fails lets the call through.
            ("Read", "file_path", "C:/Users/Ёлка/.hone/shop-1a2b/hone-archive/runs/x/progress.md"),
        ):
            result = self.guard(tool, **{field: value})
            self.assertEqual(result.returncode, 2, (tool, value))
            self.assertIn("Only /hone:retro reviews past runs", result.stderr)

    def test_lets_the_hone_command_and_content_searches_through(self):
        self.assertEqual(self.guard("Bash", command="hone summary").returncode, 0)
        self.assertEqual(self.guard("Grep", pattern="hone-archive", path=".").returncode, 0)
        self.assertEqual(self.guard("Write", file_path="notes.md", content="see hone-archive").returncode, 0)

    def test_broken_input_never_blocks_and_is_logged(self):
        self.assertEqual(run_hook("guard_archive.py", "not json").returncode, 0)
        [entry] = errlog.read()
        self.assertEqual(entry["source"], "hook guard_archive")
        self.assertIn("JSONDecodeError", entry["error"])

    def test_a_working_guard_logs_nothing(self):
        self.guard("Read", file_path="/home/me/.hone/shop-1a2b/hone-archive/runs/x/progress.md")
        self.guard("Bash", command="hone summary")
        self.assertEqual(errlog.read(), [])

    def test_guards_every_tool(self):
        config = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        guard = config["hooks"]["PreToolUse"][0]
        self.assertEqual(guard["matcher"], "*")
        for tool, field in (("Monitor", "command"), ("PowerShell", "command"), ("mcp__files__read", "path")):
            result = self.guard(tool, **{field: "Get-Content ~/shop-hone-archive/runs/x/events.jsonl"})
            self.assertEqual(result.returncode, 2, tool)


class LogSubagentTest(TempHomeCase):
    def setUp(self):
        super().setUp()
        self.repo = self.make_repo()
        plans = self.repo / "plans"
        plans.mkdir()
        self.plan = plans / "implementation-plan.md"
        self.plan.write_text("# Implementation Plan: demo\n", encoding="utf-8")
        self.events = plans / "events.jsonl"

    def transcript(self, first_message, *assistant_records):
        path = self.tmp / "agent.jsonl"
        records = [
            {"type": "user", "timestamp": "2026-12-01T10:00:00Z", "message": {"role": "user", "content": first_message}}
        ]
        records += assistant_records
        path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")
        return str(path)

    def stop(self, transcript, **fields):
        payload = {"agent_transcript_path": transcript, "agent_type": "hone:coder", "agent_id": "a1", **fields}
        return run_hook("log_subagent.py", payload, env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.repo)})

    def logged(self):
        return (
            [json.loads(line) for line in self.events.read_text(encoding="utf-8").splitlines()]
            if self.events.exists()
            else []
        )

    def test_logs_a_pipeline_report_with_its_cost(self):
        def message(message_id, timestamp, output, cache_creation=0):
            usage = {
                "input_tokens": 10,
                "cache_creation_input_tokens": cache_creation,
                "cache_read_input_tokens": 500,
                "output_tokens": output,
            }
            return {
                "type": "assistant",
                "timestamp": timestamp,
                "message": {"id": message_id, "model": "claude-sonnet-5-5", "usage": usage, "content": []},
            }

        transcript = self.transcript(
            "Implement step S2 of plans/implementation-plan.md.\n\nThe plan is approved.",
            message("m1", "2026-12-01T10:00:10Z", 5, 90),
            message("m1", "2026-12-01T10:00:20Z", 40, 90),  # the same message again, with its final usage
            message("m2", "2026-12-01T10:01:00Z", 20),
        )
        result = self.stop(transcript, last_assistant_message="STATUS: DONE\nFILES CHANGED: src/a.py\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        [event] = self.logged()
        self.assertEqual(
            (event["kind"], event["step"], event["head"], event["inferred"]),
            ("implement", "S2", {"STATUS": "DONE"}, False),
        )
        self.assertEqual(event["plan_sha"], hashlib.sha256(self.plan.read_bytes()).hexdigest()[:12])
        self.assertEqual(event["plugin_version"], archive.plugin_version())
        self.assertEqual(
            event["usage"],
            {
                "model": "claude-sonnet-5-5",
                "turns": 2,
                "input_tokens": 110,
                "cache_read_tokens": 1000,
                "output_tokens": 60,
                "max_context": 600,
                "seconds": 60,
            },
        )

    def test_a_coder_continued_for_a_fix_round_logs_it_as_a_fix_with_its_own_cost(self):
        def message(message_id, timestamp, output):
            usage = {"input_tokens": 10, "cache_read_input_tokens": 500, "output_tokens": output}
            return {
                "type": "assistant",
                "timestamp": timestamp,
                "message": {"id": message_id, "model": "claude-sonnet-5-5", "usage": usage, "content": []},
            }

        fix = {
            "type": "user",
            "timestamp": "2026-12-01T10:05:00Z",
            "message": {
                "role": "user",
                "content": (
                    "The coordinator sent a message while you were working:\n"
                    "Step S2 of plans/implementation-plan.md: these changes are requested:\nThe BLOCKING list, in the brief."
                ),
            },
        }
        transcript = self.transcript(
            "Implement step S2 of plans/implementation-plan.md.",
            message("m1", "2026-12-01T10:01:00Z", 30),
            fix,
            message("m2", "2026-12-01T10:06:00Z", 7),
        )
        self.assertEqual(self.stop(transcript, last_assistant_message="STATUS: DONE\n").returncode, 0)
        [event] = self.logged()
        self.assertEqual((event["kind"], event["step"], event["task_no"], event["inferred"]), ("fix", "S2", 2, False))
        self.assertEqual(
            (event["usage"]["turns"], event["usage"]["output_tokens"], event["usage"]["seconds"]), (1, 7, 60)
        )

    def test_an_attachment_queued_hours_earlier_does_not_count_as_agent_time(self):
        usage = {"input_tokens": 10, "cache_read_input_tokens": 500, "output_tokens": 7}
        path = self.tmp / "agent.jsonl"
        records = [
            {"type": "attachment", "timestamp": "2026-12-01T03:00:00Z", "attachment": {"type": "queued_command"}},
            {
                "type": "user",
                "timestamp": "2026-12-01T10:00:00Z",
                "message": {"role": "user", "content": "Implement step S2 of plans/implementation-plan.md."},
            },
            {
                "type": "assistant",
                "timestamp": "2026-12-01T10:01:00Z",
                "message": {"id": "m1", "model": "claude-sonnet-5-5", "usage": usage, "content": []},
            },
            {"type": "attachment", "timestamp": "2026-12-01T18:00:00Z", "attachment": {"type": "queued_command"}},
        ]
        path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")
        self.assertEqual(self.stop(str(path), last_assistant_message="STATUS: DONE\n").returncode, 0)
        [event] = self.logged()
        self.assertEqual(event["usage"]["seconds"], 60)

    def logged_usage(self, *records):
        """The event of a coder whose transcript holds RECORDS, each (minutes from the start, type, content) and
        optionally more fields of the record."""
        path, rows = self.tmp / "agent.jsonl", []
        for number, (minutes, kind, content, *more) in enumerate(records):
            message = {"role": kind, "content": content}
            if kind == "assistant":
                usage = {"input_tokens": 10, "cache_read_input_tokens": 500, "output_tokens": 7}
                message |= {"id": f"m{number}", "model": "claude-sonnet-5-5", "usage": usage}
            when = f"2026-12-01T{10 + minutes // 60:02}:{minutes % 60:02}:00Z"
            rows.append({"type": kind, "timestamp": when, "message": message, **(more[0] if more else {})})
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        self.assertEqual(self.stop(str(path), last_assistant_message="STATUS: DONE\n").returncode, 0)
        [event] = self.logged()
        return event

    def test_the_time_between_a_turn_and_the_next_message_is_not_agent_time(self):
        event = self.logged_usage(
            TASK,
            (2, "assistant", SAYS),
            (122, "user", "Continue: the usage limit has reset."),
            (125, "assistant", SAYS),
        )
        self.assertEqual(event["usage"]["seconds"], 5 * 60)

    def test_the_wait_after_a_report_handed_back_is_not_agent_time(self):
        handback = [{"type": "tool_use", "id": "t1", "name": "SubagentHandback", "input": {"message": "STATUS: DONE"}}]
        event = self.logged_usage(
            TASK,
            (2, "assistant", handback),
            (2, "user", RESULT),
            (62, "user", "The coordinator sent a message while you were working:\nWhich test covers AC-2?"),
            (63, "assistant", SAYS),
        )
        self.assertEqual(event["usage"]["seconds"], 3 * 60)

    def test_the_wait_for_an_own_background_command_is_agent_time_up_to_an_hour(self):
        event = self.logged_usage(
            TASK,
            (1, "assistant", SAYS),
            (26, "user", NOTICE),  # a test suite of 25 minutes
            (27, "assistant", SAYS),
            (327, "user", NOTICE),  # the machine slept
            (328, "assistant", SAYS),
        )
        self.assertEqual(event["usage"]["seconds"], (1 + 25 + 1 + 60 + 1) * 60)

    def test_a_message_that_comes_while_a_tool_runs_takes_no_time_off(self):
        event = self.logged_usage(
            TASK,
            (1, "assistant", CALLS),
            (4, "user", "The user sent a new message while you were working:\nHurry up."),
            (6, "user", RESULT),
            (7, "assistant", SAYS),
        )
        self.assertEqual(event["usage"]["seconds"], 7 * 60)

    def test_a_compaction_starts_no_new_task(self):
        summary = "This session is being continued. The user asked: Implement step S2 of plans/implementation-plan.md."
        event = self.logged_usage(
            TASK,
            (3, "assistant", CALLS),
            (4, "user", RESULT),
            (5, "user", summary, {"isCompactSummary": True}),
            (6, "assistant", SAYS),
        )
        self.assertEqual((event["kind"], event["step"], event["task_no"]), ("implement", "S2", 1))
        self.assertEqual((event["usage"]["turns"], event["usage"]["output_tokens"]), (2, 14))
        self.assertEqual((event["usage"]["seconds"], event["tools"]["calls"]), (6 * 60, {"Bash": 1}))

    def test_a_note_after_the_step_id_still_names_the_task(self):
        fix = {
            "type": "user",
            "message": {
                "role": "user",
                "content": (
                    "The coordinator sent a message while you were working:\nStep X2 (an extra step of"
                    " plans/implementation-plan.md, section 3.7): these changes are requested:\nThe cleanup items."
                ),
            },
        }
        cleanup = {
            "type": "user",
            "message": {
                "role": "user",
                "content": (
                    "Step X2 (an extra step, section 3.7): the review approved the step, with cleanup items.\n"
                    "Fix the cleanup items in the brief. Run `hone brief fix X2 --package web --resumed` and follow it."
                ),
            },
        }
        transcript = self.transcript("Implement step X2 (an extra step) of plans/implementation-plan.md.", fix)
        self.assertEqual(self.stop(transcript, last_assistant_message="STATUS: DONE\n").returncode, 0)
        with open(transcript, "a", encoding="utf-8") as continued:
            continued.write(json.dumps(cleanup) + "\n")
        self.assertEqual(self.stop(transcript, last_assistant_message="STATUS: DONE\n").returncode, 0)
        events = [(e["kind"], e["step"], e["task_no"], e["inferred"]) for e in self.logged()]
        self.assertEqual(events, [("fix", "X2", 2, False), ("fix", "X2", 3, False)])

    def test_the_coder_of_an_extra_step_keeps_its_text_for_the_brief(self):
        for fails in ("", " If the command fails, reply BLOCKED with its output.",
                      " If the command fails, reply\nBLOCKED with its output."):  # fmt: skip
            transcript = self.transcript(
                "Implement step X1 of plans/implementation-plan.md.\n"
                f"Run `hone brief implement X1 --package web` and follow the brief it prints.{fails}\n"
                "Do: fix F-1.\nWrites: web/a.py"
            )
            self.assertEqual(self.stop(transcript, last_assistant_message="STATUS: DONE\n").returncode, 0)
        self.assertEqual([event["step_text"] for event in self.logged()], ["Do: fix F-1.\nWrites: web/a.py"] * 3)

    def test_only_the_coder_of_an_extra_step_keeps_its_text(self):
        for first in (
            "Implement step S1 of plans/implementation-plan.md.\nDo: as the plan says.",
            "Review step X1 of plans/implementation-plan.md.\nDo: fix F-1.",
        ):
            transcript = self.transcript(first)
            self.assertEqual(self.stop(transcript, last_assistant_message="STATUS: DONE\n").returncode, 0)
        self.assertEqual([e.get("step_text") for e in self.logged()], [None, None])

    def test_a_message_that_names_no_plan_is_no_task(self):
        transcript = self.transcript("Review step 3 (the parser) of the design doc.")
        self.assertEqual(self.stop(transcript, last_assistant_message="Looks fine.\n").returncode, 0)
        self.assertEqual(self.logged(), [])

    def test_an_extra_step_after_the_archive_reaches_the_archived_run(self):
        s1 = {"kind": "implement", "step": "S1", "head": {"STATUS": "DONE"}, "plugin_version": "0.1.0"}
        plans = self.write_run(self.repo, events=[s1])
        finish = self.hone("finish", "--status", "done", cwd=self.repo)
        self.assertEqual(finish.returncode, 0, finish.stderr)
        with open(plans / "progress.md", "a", encoding="utf-8") as f:
            f.write("| X1 | done | 0 |\n")

        transcript = self.transcript("Implement step X1 of plans/implementation-plan.md.\nIt is an extra step.")
        self.assertEqual(self.stop(transcript, last_assistant_message="STATUS: DONE\n").returncode, 0)
        self.assertEqual(errlog.read(), [])
        self.assertEqual([e["step"] for e in self.logged()], ["X1"])  # hone brief reads it here
        run_id = self.hone("runs", cwd=self.repo).stdout.split()[0]
        archived = self.hone("show", run_id, "events.jsonl", cwd=self.repo).stdout.splitlines()
        self.assertEqual([json.loads(line)["step"] for line in archived], ["S1", "X1"])
        self.assertIn("| X1 | done | 0 |", self.hone("show", run_id, "progress.md", cwd=self.repo).stdout)
        # The plugin was updated between the report and the extra step; a second report of that version adds nothing.
        self.assertEqual(self.stop(transcript, last_assistant_message="STATUS: DONE\n").returncode, 0)
        run = json.loads(self.hone("show", run_id, "run.json", cwd=self.repo).stdout)
        self.assertEqual(run["plugin_version"], f"0.1.0, {archive.plugin_version()}")

    def test_takes_the_report_from_a_handback_when_there_is_no_final_message(self):
        handback = {
            "type": "assistant",
            "timestamp": "2026-12-01T10:00:05Z",
            "message": {
                "content": [
                    {
                        "type": "tool_use",
                        "name": "SubagentHandback",
                        "input": {"message": "VERDICT: APPROVED\nBLOCKING: none\n"},
                    }
                ]
            },
        }
        transcript = self.transcript("Review step S1 of plans/implementation-plan.md (package api).", handback)
        self.assertEqual(self.stop(transcript).returncode, 0)
        [event] = self.logged()
        self.assertEqual((event["kind"], event["head"]), ("review", {"VERDICT": "APPROVED"}))

    def test_ignores_sub_agents_outside_a_run(self):
        transcript = self.transcript("Find the files that define the login form.")
        self.assertEqual(self.stop(transcript, last_assistant_message="Found three.").returncode, 0)
        self.assertEqual(self.logged(), [])
        self.assertEqual(errlog.read(), [])

    def test_a_message_in_other_words_counts_by_agent_type_and_report(self):
        # After the orchestrator's context is compacted, its messages may leave the templates.
        transcript = self.transcript("Final review of step S7 after the pre-commit round.")
        result = self.stop(transcript, agent_type="hone:code-reviewer", last_assistant_message="VERDICT: APPROVED\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        [event] = self.logged()
        self.assertEqual((event["kind"], event["step"], event["inferred"]), ("review", "S7", True))

    def test_a_project_coder_in_other_words_counts_by_hone_json(self):
        (self.repo / ".claude").mkdir()
        (self.repo / ".claude" / "hone.json").write_text(
            json.dumps({"packages": [{"name": "core", "path": ".", "coder": "core-coder"}]}), encoding="utf-8"
        )
        transcript = self.transcript("Please fix the two items the reviewer found.")
        self.stop(transcript, agent_type="core-coder", last_assistant_message="STATUS: DONE\nFILES CHANGED: a.py\n")
        [event] = self.logged()
        self.assertEqual((event["kind"], event["step"], event["inferred"]), ("fix", "?", True))

    def test_the_arbiters_decision_on_found_items_names_no_step(self):
        transcript = self.transcript(
            "Decide the found items F-1, F-2 of plans/progress.md.\nF-1 | app | a.py | Defect: found in step S2, a race"
        )
        self.stop(
            transcript, agent_type="hone:plan-arbiter", last_assistant_message="DECISION: FOUND_ITEMS\nF-1: FIX: lock\n"
        )
        [event] = self.logged()
        self.assertEqual((event["kind"], event["step"], event["inferred"]), ("arbitration", "?", False))
        self.assertEqual(event["head"], {"DECISION": "FOUND_ITEMS"})

    def test_other_agents_and_other_replies_are_not_inferred(self):
        self.stop(
            self.transcript("Review the login form."),
            agent_type="general-purpose",
            last_assistant_message="VERDICT: APPROVED\n",
        )
        self.stop(
            self.transcript("Look at step S2 again."),
            agent_type="hone:code-reviewer",
            last_assistant_message="It looks fine.",
        )
        self.assertEqual(self.logged(), [])

    def test_an_error_never_fails_and_is_logged_for_the_project(self):
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.repo)}
        self.assertEqual(run_hook("log_subagent.py", "not json", env=env).returncode, 0)
        [entry] = errlog.read()
        self.assertEqual((entry["source"], entry["project"]), ("hook log_subagent", str(self.repo)))

    def test_sums_up_the_tool_calls(self):
        records = []

        def call(call_id, started, name, finished, result, error=False, **tool_input):
            records.append(
                {
                    "type": "assistant",
                    "timestamp": f"2026-12-01T10:{started}Z",
                    "message": {"content": [{"type": "tool_use", "id": call_id, "name": name, "input": tool_input}]},
                }
            )
            records.append(
                {
                    "type": "user",
                    "timestamp": f"2026-12-01T10:{finished}Z",
                    "message": {
                        "content": [
                            {"type": "tool_result", "tool_use_id": call_id, "is_error": error, "content": result}
                        ]
                    },
                }
            )

        # A long poll, whose loop is past where a stored command is cut, and three commands alike in that part only.
        logs = "/var/tmp/" + "builds/" * 12
        poll = f"until grep -q done {logs}log; do sleep 5; done"
        call("t1", "00:01", "Bash", "00:05", "Exit code 1\nFAILED test_a", error=True, command="pytest -q")
        call("t2", "00:10", "Bash", "01:30", "done", command=poll.replace("done ", "done  ", 1))
        for n in range(3):
            call(f"t9{n}", "03:30", "Bash", "03:31", "ok", command=f"ls {logs}{'x' * 10}/{n}")
        call("t3", "01:31", "Bash", "01:40", "ok", command="rtk pytest -q")
        call("t4", "01:41", "Bash", "01:50", "ok", command="pytest -q")
        call(
            "t5",
            "02:00",
            "Grep",
            "02:00",
            "<tool_use_error>Error: No such tool available: Grep</tool_use_error>",
            error=True,
            pattern="x",
        )
        call(
            "t6",
            "02:01",
            "Bash",
            "02:01",
            "<tool_use_error>Blocked: sleep 100 followed by: cat log</tool_use_error>",
            error=True,
            command="sleep 100 && cat log",
        )
        call("t7", "02:10", "Bash", "03:15", "ok", command=f"API_TOKEN=abc123 curl -o {self.home}/out https://x")
        # Waited for an approval: longer than a Bash call can run, so a wait and no slow call.
        call("w1", "04:00", "Bash", "59:00", "ok", command="sed -n 1,9p a.py")
        # A script whose text says "while" and "do" is no poll.
        script = "python3 - <<'EOF'\nwhile True:\n    break  # do it once\nEOF\necho ok"
        call("h1", "03:43", "Bash", "03:43", "ok", command=script)
        call("t8", "03:20", "SubagentHandback", "03:20", "sent", message="STATUS: DONE")
        plan = str(self.repo / "plans" / "implementation-plan.md")
        call("r1", "03:40", "Read", "03:40", "line 1\nline 2", file_path=plan)
        call("r2", "03:41", "Read", "03:41", [{"type": "text", "text": "line 1\nline 2"}], file_path=plan)
        call("r3", "03:42", "Read", "03:42", "x" * 20, file_path=str(self.home / "notes.md"))
        transcript = self.transcript("Implement step S1 of plans/implementation-plan.md.", *records)

        self.assertEqual(self.stop(transcript, last_assistant_message="STATUS: DONE\n").returncode, 0)
        [event] = self.logged()
        self.assertEqual(
            event["tools"],
            {
                "calls": {"Bash": 11, "Grep": 1, "Read": 3},
                "failed": {"exit code": 1, "missing tool": 1, "blocked": 1},
                "polls": 2,
                "repeated": [{"command": "pytest -q", "times": 3}],
                "slow": [
                    {"command": poll[:90], "seconds": 80},
                    {"command": "API_TOKEN=*** curl -o ~/out https://x", "seconds": 65},
                ],
                "waits": [{"command": "sed -n 1,9p a.py", "seconds": 3300}],
                # Every character a result put into the context; a file inside the project is named relative to it.
                "result_chars": {"Bash": 117, "Grep": 68, "Read": 46},
                "reads": [
                    {"file": "plans/implementation-plan.md", "times": 2, "chars": 26},
                    {"file": "~/notes.md", "times": 1, "chars": 20},
                ],
            },
        )


class LogSessionTest(TempHomeCase):
    """A session writes its cost, and its sub-agents', to plans/sessions.json at every turn; once the run is archived,
    to the archived run."""

    def setUp(self):
        super().setUp()
        self.repo = self.make_repo()
        self.sessions = self.repo / "plans" / "sessions.json"
        self.folder = self.tmp / "transcripts"
        self.folder.mkdir()

    def transcript(self, name, first_message, outputs):
        """A transcript of one assistant message per output, each sent with 1000 cached tokens and 10 new ones."""
        records = [{"type": "user", "timestamp": "2026-12-01T10:00:00Z", "message": {"content": first_message}}]
        for n, output in enumerate(outputs):
            usage = {
                "input_tokens": 10,
                "cache_creation_input_tokens": 0,
                "cache_read_input_tokens": 1000 * (n + 1),
                "output_tokens": output,
            }
            records.append(
                {
                    "type": "assistant",
                    "timestamp": f"2026-12-01T10:0{n + 1}:00Z",
                    "message": {"id": f"{name}-{n}", "model": "claude-haiku-5-5", "usage": usage},
                }
            )
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
        return path

    def session(self, session_id, skill, outputs=(5,)):
        first = f"<command-message>hone:{skill}</command-message>\n<command-name>/hone:{skill}</command-name>"
        return self.transcript(f"{session_id}.jsonl", first if skill else "What does this module do?", outputs)

    def stop(self, path, session_id):
        payload = {"session_id": session_id, "transcript_path": str(path), "hook_event_name": "Stop"}
        result = run_hook("log_session.py", payload, env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.repo)})
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(errlog.read(), [])

    def recorded(self, path=None):
        path = path or self.sessions
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def requirements_written(self):
        (self.repo / "plans").mkdir()
        (self.repo / "plans" / "requirements.md").write_text("# Requirements\n", encoding="utf-8")

    def test_records_a_run_from_its_requirements_on(self):
        self.requirements_written()
        requirements = self.session("s1", "requirements", (5, 7))
        self.stop(requirements, "s1")
        [entry] = self.recorded().values()
        self.assertEqual(entry["kind"], "requirements")
        self.assertEqual(
            entry["usage"],
            {
                "model": "claude-haiku-5-5",
                "turns": 2,
                "input_tokens": 20,
                "cache_read_tokens": 3000,
                "output_tokens": 12,
                "max_context": 2010,
                "seconds": 120,
            },
        )
        self.assertEqual(entry["subagents"], {})

    def test_before_a_plan_only_requirements_and_architect_start_a_run(self):
        self.stop(self.session("s0", "requirements"), "s0")  # no plans/ yet: its last turn records it
        self.assertFalse(self.sessions.exists())
        self.requirements_written()
        for session_id, skill in (("s1", None), ("s2", "development"), ("s3", "retro"), ("s4", "architect")):
            self.stop(self.session(session_id, skill), session_id)
        self.assertEqual(list(self.recorded()), ["s4"])

    def test_during_a_run_every_session_counts_but_retro_and_audit(self):
        self.write_run(self.repo)
        for session_id, skill in (("s1", None), ("s2", "development"), ("s3", "audit")):
            self.stop(self.session(session_id, skill), session_id)
        self.assertEqual({k: v["kind"] for k, v in self.recorded().items()}, {"s1": "other", "s2": "development"})

    def test_measures_every_sub_agent_and_only_again_when_it_grew(self):
        self.write_run(self.repo)
        orchestrator = self.session("s1", "development")
        self.transcript("s1/subagents/agent-a1.jsonl", "Implement step S1 of plans/implementation-plan.md.", (40,))
        self.transcript("s1/subagents/agent-a2.jsonl", "Find the login form.", (3,))
        (self.folder / "s1" / "subagents" / "agent-a1.meta.json").write_text("{}", encoding="utf-8")
        self.stop(orchestrator, "s1")
        subagents = self.recorded()["s1"]["subagents"]
        self.assertEqual(sorted(subagents), ["a1", "a2"])
        self.assertEqual(subagents["a1"]["usage"]["output_tokens"], 40)

        # A measure kept from the last turn is not taken again: a stale one shows that it was kept.
        entries = self.recorded()
        entries["s1"]["subagents"]["a2"]["usage"]["output_tokens"] = 999
        self.sessions.write_text(json.dumps(entries), encoding="utf-8")
        self.transcript("s1/subagents/agent-a1.jsonl", "Implement step S1 of plans/implementation-plan.md.", (40, 2))
        self.stop(orchestrator, "s1")
        subagents = self.recorded()["s1"]["subagents"]
        self.assertEqual(
            (subagents["a1"]["usage"]["output_tokens"], subagents["a2"]["usage"]["output_tokens"]), (42, 999)
        )

    def test_an_architect_session_splits_at_its_first_write_of_the_plan(self):
        self.requirements_written()
        path = self.session("s1", "architect", (5, 7, 11))
        records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        plan = str(self.repo / "plans" / "implementation-plan.md")
        records[2]["message"]["content"] = [
            {
                "type": "tool_use",
                "id": "w1",
                "name": "Write",
                "input": {"file_path": plan, "content": "# Implementation Plan"},
            }
        ]
        path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
        self.stop(path, "s1")
        phases = self.recorded()["s1"]["phases"]
        self.assertEqual(
            {part: (u["turns"], u["output_tokens"]) for part, u in phases.items()},
            {"exploring": (1, 5), "writing and checking": (2, 18)},
        )

    def test_after_the_archive_the_run_keeps_its_own_sessions(self):
        self.write_run(self.repo)
        self.stop(self.session("s1", "architect"), "s1")
        finish = self.hone("finish", "--status", "done", cwd=self.repo)
        self.assertEqual(finish.returncode, 0, finish.stderr)
        self.assertFalse(self.sessions.exists())

        # The orchestrator's last turn ends after it archived the run; a question asked afterwards is no run's. Its
        # later edits of plans/progress.md (an extra step marked done) go to the archived run with its turns.
        with open(self.repo / "plans" / "progress.md", "a", encoding="utf-8") as f:
            f.write("| X1 | done | 0 |\n")
        self.stop(self.session("s2", "development", (5, 9)), "s2")
        self.stop(self.session("s3", None), "s3")
        run_id = self.hone("runs", cwd=self.repo).stdout.split()[0]
        archived = json.loads(self.hone("show", run_id, "sessions.json", cwd=self.repo).stdout)
        self.assertEqual({k: v["kind"] for k, v in archived.items()}, {"s1": "architect", "s2": "development"})
        self.assertEqual(archived["s2"]["usage"]["output_tokens"], 14)
        self.assertIn("| X1 | done | 0 |", self.hone("show", run_id, "progress.md", cwd=self.repo).stdout)
        summary = self.hone("summary", run_id, cwd=self.repo).stdout
        self.assertIn(f"| {run_id} | architect | 1 | claude-haiku-5-5 | 1 | 1 | 0 | 1 | 0 |", summary)
        self.assertIn(f"| {run_id} | total | 2 | claude-haiku-5-5 | 3 | 2 | 0 | 4 | 0 |", summary)

    def session_end(self, path, session_id):
        payload = {"session_id": session_id, "transcript_path": str(path), "hook_event_name": "SessionEnd"}
        result = self.hone("auto", cwd=self.repo, stdin=json.dumps(payload), env={"CLAUDE_PROJECT_DIR": str(self.repo)})
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
        self.assertEqual(errlog.read(), [])

    def test_the_session_end_records_the_turn_that_stop_read_too_early(self):
        self.write_run(self.repo)
        (self.repo / "plans" / "progress.md").write_text(
            "| Step | Status |\n|---|---|\n| S1 | in progress |\n", encoding="utf-8"
        )
        architect = self.session("s1", "architect", (5,))
        self.stop(architect, "s1")
        self.session("s1", "architect", (5, 9))  # the last message, written after Stop read the transcript
        self.session_end(architect, "s1")
        self.assertEqual(self.recorded()["s1"]["usage"]["turns"], 2)

    def test_the_session_end_records_a_finished_run_before_it_archives_it(self):
        self.write_run(self.repo)
        self.session_end(self.session("s1", "development", (5, 9)), "s1")
        self.assertFalse(self.sessions.exists())
        run_id = self.hone("runs", cwd=self.repo).stdout.split()[0]
        archived = json.loads(self.hone("show", run_id, "sessions.json", cwd=self.repo).stdout)
        self.assertEqual(archived["s1"]["usage"]["output_tokens"], 14)

    def test_an_error_never_fails_and_is_logged(self):
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.repo)}
        self.assertEqual(run_hook("log_session.py", "not json", env=env).returncode, 0)
        [entry] = errlog.read()
        self.assertEqual(entry["source"], "hook log_session")


class AfterCompactTest(TempHomeCase):
    def started_with(self, first_message):
        path = self.tmp / "session.jsonl"
        record = {"type": "user", "message": {"role": "user", "content": first_message}}
        path.write_text(json.dumps(record) + "\n", encoding="utf-8")
        return path

    def session_start(self, path, source="compact"):
        payload = {
            "session_id": "s1",
            "transcript_path": str(path),
            "source": source,
            "hook_event_name": "SessionStart",
        }
        result = run_hook("after_compact.py", payload)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        return result.stdout

    def test_sends_a_compacted_architect_back_to_its_notes(self):
        path = self.started_with("<command-name>/hone:architect</command-name>")
        self.assertIn("read plans/architect-notes.md and plans/requirements.md", self.session_start(path))
        self.assertEqual(errlog.read(), [])

    def test_sends_a_compacted_retro_and_audit_back_to_what_they_wrote(self):
        for skill, place in (("retro", "plans/retro-notes.md"), ("audit", "`hone audit-dir`")):
            with self.subTest(skill):
                text = self.session_start(self.started_with(f"<command-name>/hone:{skill}</command-name>"))
                self.assertIn(place, text)
                self.assertNotIn("architect", text)
                self.assertNotIn("{", text)

    def test_says_nothing_to_other_sessions_or_at_other_starts(self):
        architect = self.started_with("<command-name>/hone:architect</command-name>")
        self.assertEqual(self.session_start(architect, source="resume"), "")
        development = self.started_with("<command-name>/hone:development</command-name>")
        self.assertEqual(self.session_start(development), "")
        self.assertEqual(self.session_start(self.started_with("What does this module do?")), "")

    def test_an_error_never_fails_and_is_logged(self):
        self.assertEqual(run_hook("after_compact.py", "not json").returncode, 0)
        [entry] = errlog.read()
        self.assertEqual(entry["source"], "hook after_compact")


class AskAsToldTest(TempHomeCase):
    RULE = "## Questions\nSend a card with `notify`. AskUserQuestion only for quick questions.\n"

    def setUp(self):
        super().setUp()
        self.project = self.home / "shop"
        self.project.mkdir()
        self.path = self.home / "session.jsonl"
        self.reason = ""
        self.started("development")

    def add(self, record):
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")

    def started(self, skill):
        content = f"<command-name>/hone:{skill}</command-name>"
        self.add({"type": "user", "message": {"role": "user", "content": content}})

    def instruct(self, text=RULE, path=".claude/CLAUDE.md"):
        (self.home / path).parent.mkdir(parents=True, exist_ok=True)
        (self.home / path).write_text(text, encoding="utf-8")

    def ask(self, **fields):
        """What the orchestrator is told instead of the dialog; "" when the dialog opens."""
        return self.refusal(**fields).get("additionalContext", "")

    def refusal(self, **fields):
        payload = {"tool_name": "AskUserQuestion", "tool_input": {}, "transcript_path": str(self.path), **fields}
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
        result = run_hook("ask_as_told.py", payload, env={**env, "CLAUDE_PROJECT_DIR": str(self.project)})
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        output = json.loads(result.stdout)["hookSpecificOutput"] if result.stdout else {}
        self.reason = output.get("permissionDecisionReason", self.reason)
        return output

    def result(self, seconds_ago, **fields):
        """A refusal as Claude Code records it: with the reason, and without the additional context."""
        said = f"PreToolUse:AskUserQuestion hook error: {self.reason}"
        when = (datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)).isoformat()
        block = {"type": "tool_result", "content": said, **fields}
        self.add({"type": "user", "timestamp": when, "message": {"role": "user", "content": [block]}})

    def test_shows_the_section_that_names_the_dialog(self):
        self.instruct("# Me\nI like tea.\n" + self.RULE + "## Style\nShort.\n")
        said = self.ask()
        self.assertIn(self.RULE.strip(), said)
        self.assertIn(str(self.home / ".claude" / "CLAUDE.md"), said)
        self.assertNotIn("tea", said)
        self.assertNotIn("Short.", said)

    def test_the_user_sees_one_line_that_is_no_alarm(self):
        self.instruct()
        refusal = self.refusal()
        self.assertEqual((refusal["hookEventName"], refusal["permissionDecision"]), ("PreToolUse", "deny"))
        self.assertTrue(self.reason.startswith("Nothing is broken."))
        self.assertNotIn("\n", self.reason)
        self.assertLess(len(self.reason), 200)
        self.assertNotIn("Send a card", self.reason)

    def test_reads_the_projects_instructions_too(self):
        for name in ("CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md", ".claude/hone/development.md"):
            with self.subTest(name):
                self.instruct(path=f"shop/{name}")
                self.assertIn(self.RULE.strip(), self.ask())
                (self.project / name).unlink()

    def test_says_nothing_without_a_rule_on_the_dialog(self):
        self.assertEqual(self.ask(), "")
        self.instruct("## Questions\nAsk short questions.\n")
        self.assertEqual(self.ask(), "")

    def test_lets_the_same_question_through_when_it_comes_again(self):
        self.instruct()
        self.assertNotEqual(self.ask(), "")
        self.result(3600, is_error=True)  # of an earlier question
        self.result(60, is_error=True)
        self.assertEqual(self.ask(), "")

    def test_shows_the_rule_again_for_a_later_question(self):
        self.instruct()
        said = self.ask()
        self.result(3600, is_error=True)
        self.assertEqual(self.ask(), said)
        self.result(60, is_error=True)
        self.add({"type": "user", "toolUseResult": {"questions": [], "answers": {"Which?": "A"}}})
        self.assertEqual(self.ask(), said)

    def test_a_file_that_quotes_the_refusal_is_no_refusal(self):
        self.instruct()
        said = self.ask()
        self.result(60)
        self.assertEqual(self.ask(), said)

    def test_only_the_orchestrator_of_a_run_is_shown_it(self):
        self.instruct()
        self.assertEqual(self.ask(agent_id="a1"), "")
        self.started("retro")
        self.assertEqual(self.ask(), "")
        self.started("development")
        self.assertIn(self.RULE.strip(), self.ask())

    def test_watches_the_dialog_alone(self):
        hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
        [entry] = [h for h in hooks if "ask_as_told.py" in h["hooks"][0]["command"]]
        self.assertEqual(entry["matcher"], "AskUserQuestion")

    def test_an_error_never_stops_a_question_and_is_logged(self):
        self.instruct()
        self.assertEqual(self.ask(transcript_path=5.5), "")
        self.assertIn("hook ask_as_told", (self.home / ".hone" / "errors.log").read_text(encoding="utf-8"))


class CheckProgressTest(TempHomeCase):
    STEPS = "| Step | Wave | Status | Fix rounds | Arbitrations | Amendments | Notes |\n|---|---|---|---|---|---|---|\n"

    def edited(self, name, text, tool="Edit", relative=False):
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        payload = {
            "hook_event_name": "PostToolUse",
            "tool_name": tool,
            "tool_input": {"file_path": name if relative else str(path)},
            "cwd": str(self.tmp),
        }
        result = run_hook("check_progress.py", payload)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        return json.loads(result.stdout) if result.stdout else None

    def test_hands_the_rows_hone_would_misread_back_to_the_agent(self):
        text = self.STEPS + "| S1 | 1 | done | 0 | 0 | | note | another note |\n"
        for tool, relative in (("Edit", False), ("Write", True)):
            answer = self.edited("plans/progress.md", text, tool, relative)
            self.assertEqual(answer["decision"], "block")
            self.assertTrue(answer["reason"].startswith("hone: the tables of plans/progress.md are off their format"))
            self.assertIn("\n- line 3 (S1): 8 cells, its header has 7.", answer["reason"])
        self.assertEqual(errlog.read(), [])

    def ran(self, command, text, name="plans/progress.md"):
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        payload = {"hook_event_name": "PostToolUse", "tool_name": "Bash", "tool_input": {"command": command}}
        result = run_hook("check_progress.py", {**payload, "cwd": str(self.tmp)})
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        return json.loads(result.stdout) if result.stdout else None

    def test_checks_the_file_after_a_command_that_names_it(self):
        text = self.STEPS + "| S1 | 1 | done | 0 | 0 | | note | another note |\n"
        script = "python3 - <<'EOF'\np='plans/progress.md'\nopen(p, 'a').write('x')\nEOF"
        for command in (script, f'sed -i "" "s/a/b/" "{self.tmp}/plans/progress.md"'):
            answer = self.ran(command, text)
            self.assertEqual(answer["decision"], "block")
            self.assertIn("\n- line 3 (S1): 8 cells, its header has 7.", answer["reason"])
        self.assertIsNone(self.ran("rtk git status", text))
        self.assertIsNone(self.ran("cat plans/progress.md", self.STEPS + "| S1 | 1 | done | 0 | 0 | | note |\n"))
        self.assertEqual(errlog.read(), [])

    def test_a_path_that_climbs_means_the_file_of_the_sessions_own_work_tree(self):
        """After `cd packages/app`, which the hook does not see, `../../` from the top of a work tree inside the main
        checkout would lead to the plans/ of the main checkout, with the rows of another run."""
        main, tree = self.tmp / "main", self.tmp / "main" / "worktrees" / "feature"
        wrong = self.STEPS + "| {} | 1 | done | 0 | 0 | | note | another note |\n"
        right = self.STEPS + "| S2 | 1 | done | 0 | 0 | | note |\n"
        main.mkdir()
        git("init", "-q", cwd=main)
        git("commit", "-q", "--allow-empty", "-m", "start", cwd=main)
        git("worktree", "add", "-q", "-b", "feature", str(tree), cwd=main)
        (tree / "packages" / "app").mkdir(parents=True)
        for root in (main, tree):
            (root / "plans").mkdir()
        (main / "plans" / "progress.md").write_text(wrong.format("S1"), encoding="utf-8")

        def answer(command, cwd=tree):
            payload = {"hook_event_name": "PostToolUse", "tool_name": "Bash", "tool_input": {"command": command}}
            result = run_hook("check_progress.py", {**payload, "cwd": str(cwd)})
            self.assertEqual((result.returncode, result.stderr), (0, ""))
            return json.loads(result.stdout)["reason"] if result.stdout else None

        climbs = "cd packages/app && cat ../../plans/progress.md"
        self.assertIsNone(answer(climbs))  # this work tree has no file yet
        (tree / "plans" / "progress.md").write_text(right, encoding="utf-8")
        self.assertIsNone(answer(climbs))
        (tree / "plans" / "progress.md").write_text(wrong.format("S2"), encoding="utf-8")
        for command, cwd in ((climbs, tree), ("cat ../../plans/progress.md", tree / "packages" / "app")):
            self.assertIn("(S2): 8 cells", answer(command, cwd))
        # Any other path still means what it says.
        self.assertIn("(S1): 8 cells", answer(f'cat "{main.as_posix()}/plans/progress.md"'))
        self.assertIn("(S2): 8 cells", answer("cat worktrees/feature/plans/progress.md", main))
        self.assertEqual(errlog.read(), [])

    def test_says_nothing_about_right_tables_or_other_files(self):
        self.assertIsNone(self.edited("plans/progress.md", self.STEPS + "| S1 | 1 | done | 0 | 0 | | `a || b` |\n"))
        self.assertIsNone(self.edited("notes/progress.md", self.STEPS + "| S1 | 1 | done | 0 | 0 | | x | y |\n"))
        self.assertIsNone(self.edited("plans/requirements.md", self.STEPS + "| S1 | 1 | done | 0 | 0 | | x | y |\n"))
        self.assertEqual(errlog.read(), [])

    FINISHED = (
        STEPS
        + "| S1 | 1 | done | 0 | 0 | | |\n\n## Found\n\n| ID | Package | Found in | File | Problem | Status |\n"
        + "|---|---|---|---|---|---|\n| F-1 | app | S1 | a.py | a test that cannot fail | open |\n"
    )

    def configure(self, found_items):
        (self.tmp / ".claude").mkdir(exist_ok=True)
        hone_json = {"packages": [{"name": "app", "path": "."}], "found_items": found_items}
        (self.tmp / ".claude" / "hone.json").write_text(json.dumps(hone_json), encoding="utf-8")

    def reminder(self, text):
        self.configure("fix")
        answer = self.edited("plans/progress.md", text)
        self.assertNotIn("decision", answer)
        self.assertEqual(answer["hookSpecificOutput"]["hookEventName"], "PostToolUse")
        self.assertEqual(errlog.read(), [])
        context = answer["hookSpecificOutput"]["additionalContext"]
        self.assertTrue(
            context.startswith("hone: every step is done or left and `found_items` is `fix`: close the open found")
        )
        return context

    def test_reminds_the_finish_to_close_the_found_items_when_found_items_is_fix(self):
        context = self.reminder(self.FINISHED + "| F-2 | app | S1 | b.py | Tidy: an older copy | open |\n")
        self.assertIn("ask the user about none of them (Finish, step 2).", context)
        self.assertIn(" Mark them `left: tidy`: F-2.", context)
        self.assertIn(" Round 1 of 3: fix as extra steps, with `R1` as their Wave: F-1.", context)
        self.assertNotIn("rounds of extra steps are over", context)
        self.assertNotIn("First mark `fixed`", context)

    def test_several_items_to_fix_are_named_by_package_one_step_for_each(self):
        context = self.reminder(
            self.FINISHED
            + "| F-2 | web | S1 | b.ts | Defect: a lost error | open |\n"
            + "| F-3 | app | S1 | c.py | Tidy: an older copy | open |\n"
            + "| F-4 | app | S1 | d.py | Defect: a race | open |\n"
            + "| F-5 |  | S1 | e.md | Defect: a wrong command | open |\n"
        )
        self.assertIn(
            " Round 1 of 3: fix as extra steps, with `R1` as their Wave, one step for all the items of a package:"
            " F-1, F-4 (app); F-2 (web); F-5 (no package). An item with no plain fix",
            context,
        )

    def test_tidy_items_alone_start_no_round(self):
        context = self.reminder(self.FINISHED.replace("a test that cannot fail", "Tidy: an older copy"))
        self.assertIn(" Mark them `left: tidy`: F-1.", context)
        self.assertNotIn("Round", context)

    def test_what_the_extra_steps_found_goes_to_the_next_round_until_the_last(self):
        step = "| S1 | 1 | done | 0 | 0 | | |\n"
        for last, said, unsaid in (
            (2, " Round 3 of 3: fix as extra steps, with `R3` as their Wave: F-1.", "rounds of extra steps are over"),
            (3, " The 3 rounds of extra steps are over: start no other. Mark `left: found after the last round`: F-1.",
             "Round 4"),
        ):  # fmt: skip
            context = self.reminder(self.FINISHED.replace(step, step + f"| X{last} | R{last} | done | 0 | 0 | | |\n"))
            self.assertIn(said, context)
            self.assertNotIn(unsaid, context)
            self.assertNotIn("mark `fixed`", context)  # no extra step was sent to fix F-1

    def after_round(self, found, last=1, note="", events=()):
        """The reminder once extra step X<last> of round LAST, with NOTE, is done and the Found table holds FOUND."""
        (self.tmp / "plans").mkdir(exist_ok=True)
        log = "".join(json.dumps(event) + "\n" for event in events)
        (self.tmp / "plans" / "events.jsonl").write_text(log, encoding="utf-8")
        step = "| S1 | 1 | done | 0 | 0 | | |\n"
        before = self.FINISHED[: self.FINISHED.index("| F-1 |")]
        return self.reminder(before.replace(step, step + f"| X{last} | R{last} | done | 0 | 0 | | {note} |\n") + found)

    def test_only_what_an_extra_step_was_sent_to_fix_is_to_be_marked_fixed(self):
        found = (
            "| F-1 | app | S1 | a.py | Defect: a race | open |\n"
            "| F-2 | app | X1 | b.py | Defect: a lost error | open |\n"
        )
        sent = {"kind": "implement", "step": "X1", "agent_type": "hone:coder", "step_text": "Do: fix F-1. See F-2."}
        for note, events in (("fix the race (F-1); the review found F-2", ()), ("", (sent,))):
            context = self.after_round(found, note=note, events=events)
            self.assertIn(
                " First mark `fixed`, without a step, what a done extra step was sent to fix: F-1 (X1).", context
            )
            self.assertIn(" Round 2 of 3: fix as extra steps, with `R2` as their Wave: F-2. An item", context)
        context = self.after_round(found.replace("| X1 |", "| S1 |").replace("race | open", "race | fixed"), note="F-1")
        self.assertNotIn("First mark", context)
        context = self.after_round(found.splitlines()[0] + "\n", note="F-1")
        self.assertIn("F-1 (X1).", context)
        self.assertNotIn("Round", context)
        context = self.after_round(found, last=3, note="F-1")
        self.assertIn("what a done extra step was sent to fix: F-1 (X3).", context)
        self.assertIn("Mark `left: found after the last round`: F-2.", context)

    def test_a_defect_in_a_file_where_one_is_fixed_goes_to_the_arbiter(self):
        found = (
            "| F-1 | app | S1 | `src/a.py` (save) | Defect: a race | fixed |\n"
            "| F-2 | app | S1 | src/b.py | Tidy: a copy | fixed |\n"
            "| F-3 | app | X1 | src/a.py, src/c.py | Defect: a lost error | open |\n"
            "| F-4 | app | X1 | src/b.py | Defect: a leak | open |\n"
        )
        said = (
            " Round 2 of 3: send to `hone:plan-arbiter` first, plain fix or not, because a defect in the same file is"
            " already fixed: F-3, with F-1 under `after:`. What it says to fix becomes an extra step with `R2` as its"
            " Wave."
        )
        context = self.after_round(found)
        self.assertIn(said, context)
        self.assertIn(" Round 2 of 3: fix as extra steps, with `R2` as their Wave: F-4.", context)
        # An item that is only now to be marked fixed counts as well.
        context = self.after_round(found.replace("race | fixed", "race | open"), note="F-1")
        self.assertIn("sent to fix: F-1 (X1).", context)
        self.assertIn(said, context)
        # The arbiter has answered: its fix is an extra step like the others.
        answer = {
            "kind": "arbitration",
            "agent_type": "hone:plan-arbiter",
            "report": "DECISION: FOUND_ITEMS\nF-3: FIX: x",
        }
        context = self.after_round(found, events=(answer,))
        self.assertNotIn("because a defect in the same file", context)
        self.assertIn(" one step for all the items of a package: F-3, F-4 (app).", context)

    def test_before_the_report_says_that_an_item_left_is_no_question(self):
        self.configure("fix")
        left = self.FINISHED.replace("| open |", "| left: nobody chose the limit |")
        text = left + "| F-2 | app | S1 | b.py | Tidy: an older copy | left: tidy |\n"
        answer = self.edited("plans/progress.md", text)
        self.assertNotIn("decision", answer)
        context = answer["hookSpecificOutput"]["additionalContext"]
        self.assertIn("no found item is open. The ones left are closed too: F-1. `hone finish` prints", context)
        self.assertIn("add no question, decision or offer about them", context)
        for closed in (
            left.replace("| done |", "| review |"),
            left.replace("| left: nobody chose the limit |", "| fixed |"),
        ):
            self.assertIsNone(self.edited("plans/progress.md", closed))
        self.configure("ask")
        self.assertIsNone(self.edited("plans/progress.md", text))
        self.assertEqual(errlog.read(), [])

    def test_with_ask_reminds_to_ask_and_to_close_the_open_items_after_the_answer(self):
        self.configure("ask")
        text = self.FINISHED + "| F-2 | app | S1 | b.py | Tidy: an older copy | open |\n"
        answer = self.edited("plans/progress.md", text)
        self.assertNotIn("decision", answer)
        context = answer["hookSpecificOutput"]["additionalContext"]
        self.assertIn("these found items are open: F-2, F-1. Ask the user which to fix now.", context)
        self.assertIn("`left` for the others", context)
        self.assertNotIn("Round", context)
        self.assertIsNone(self.edited("plans/progress.md", self.FINISHED.replace("| done |", "| review |")))
        self.assertIsNone(self.edited("plans/progress.md", self.FINISHED.replace("| open |", "| fixed |")))
        self.assertEqual(errlog.read(), [])

    CLEANUP = (
        STEPS
        + "| S1 | 1 | coding | 0 | 0 | | |\n\n## Cleanup\n\n| ID | Package | Found in | File | Change | Status |\n"
        + "|---|---|---|---|---|---|\n| CL-1 | app | S1 review 1 | a.py | a typo | open |\n"
        + "| CL-2 | app | S1 review 1 | b.py | a stale name | open |\n"
    )

    def test_reminds_of_a_cleanup_item_that_is_fixed_and_approved_but_still_open(self):
        fix = {"kind": "fix", "step": "S1", "report": "STATUS: DONE\nCLEANUP: CL-1: fixed\n"}
        approval = {"kind": "review", "step": "S1", "report": "VERDICT: APPROVED\n", "head": {"VERDICT": "APPROVED"}}
        self.assertIsNone(self.edited("plans/progress.md", self.CLEANUP))
        log = self.tmp / "plans" / "events.jsonl"
        log.write_text(json.dumps(fix) + "\n", encoding="utf-8")
        self.assertIsNone(self.edited("plans/progress.md", self.CLEANUP))
        log.write_text(json.dumps(fix) + "\n" + json.dumps(approval) + "\n", encoding="utf-8")
        answer = self.edited("plans/progress.md", self.CLEANUP)
        self.assertNotIn("decision", answer)
        context = answer["hookSpecificOutput"]["additionalContext"]
        self.assertIn("still has them `open`: CL-1. Mark them `fixed`", context)
        self.assertIsNone(
            self.edited("plans/progress.md", self.CLEANUP.replace("| a typo | open |", "| a typo | fixed |"))
        )
        found = self.FINISHED.split("## Found")[1]
        both = self.edited("plans/progress.md", self.CLEANUP.replace("coding", "done") + "\n## Found" + found)
        context = both["hookSpecificOutput"]["additionalContext"]
        self.assertIn("CL-1. Mark them `fixed` (2.5).\nhone: every step is done or left and these found items", context)
        self.assertEqual(errlog.read(), [])

    def test_a_table_off_the_format_is_blocked_before_any_reminder(self):
        self.configure("fix")
        answer = self.edited("plans/progress.md", self.FINISHED + "| F-2 | app | S1 | b.py | x | open | extra |\n")
        self.assertEqual(answer["decision"], "block")
        self.assertNotIn("hookSpecificOutput", answer)

    def test_checks_every_edit_tool_and_the_shell(self):
        config = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        [check] = config["hooks"]["PostToolUse"]
        self.assertEqual(set(check["matcher"].split("|")), {"Edit", "MultiEdit", "Write", "Bash"})
        self.assertIn("check_progress.py", check["hooks"][0]["command"])

    def test_an_error_never_fails_and_is_logged(self):
        self.assertEqual(run_hook("check_progress.py", "not json").returncode, 0)
        [entry] = errlog.read()
        self.assertEqual(entry["source"], "hook check_progress")
