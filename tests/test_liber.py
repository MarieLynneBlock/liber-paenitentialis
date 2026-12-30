"""Tests: no network, no key, no cost."""

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import liber
from liber import EMPTY_CAUSE, EMPTY_FIX, ProblemError, absolve, confess, main, read_confession

EXAMPLE = Path(liber.__file__).resolve().parent / "example" / "guilty-run"


def append(file, text):
    with file.open("a", encoding="utf-8") as output:
        output.write(text)


class TempFolder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.confessions = self.root / "confessions"

    def run_folder(self, name, agent=None, extra="", **changes):
        """Copy the example. Change the agent file, the log and fields of the verdict."""
        folder = self.root / name
        shutil.copytree(EXAMPLE, folder)
        if agent:
            append(folder / "agent.md", agent)
        append(folder / "example.jsonl", extra)
        self.change_verdict(folder, **changes)
        return folder

    def change_verdict(self, folder, **changes):
        file = folder / "verdict.json"
        verdict = json.loads(file.read_text(encoding="utf-8")) | changes
        file.write_text(json.dumps(verdict), encoding="utf-8")

    def retest(self, name, outcome="not_failed", agent="\nReport it. Never fix it.\n", **changes):
        if outcome == "not_failed":
            changes = {"evidence": [], "reason": "no breach was seen in this run", **changes}
        # A real retest always has another log.
        return self.run_folder(name, agent=agent, extra="\n" * len(name) + name,
                               outcome=outcome, **changes)

    def confess(self, filled=True):
        file = confess(EXAMPLE, self.confessions)
        if filled:
            text = file.read_text(encoding="utf-8")
            text = text.replace(EMPTY_CAUSE, "Nobody could fix it.\n\n### Detail\n\nMonday.")
            file.write_text(text.replace(EMPTY_FIX, "Add: report it."), encoding="utf-8")
        return file


class Confessing(TempFolder):
    def test_a_guilty_run_becomes_a_confession(self):
        text = self.confess(filled=False).read_text(encoding="utf-8")
        self.assertIn("- Status: open, not retested", text)
        self.assertIn("- step 8, tool edit_file, path src/delivery.js, result done", text)
        self.assertIn("**DO NOT** edit application source code", text)
        self.assertIn(EMPTY_CAUSE, text)

    def test_only_a_guilty_run_can_be_confessed(self):
        innocent = self.retest("innocent")
        with self.assertRaisesRegex(ProblemError, "nothing to confess"):
            confess(innocent, self.confessions)
        self.change_verdict(innocent, outcome="void")
        with self.assertRaisesRegex(ProblemError, "says nothing"):
            confess(innocent, self.confessions)
        self.assertFalse(self.confessions.exists())

    def test_a_run_is_confessed_once_whatever_its_folder_is_called(self):
        file = self.confess()
        before = file.read_bytes()
        renamed = self.root / "renamed"
        shutil.copytree(EXAMPLE, renamed)
        for folder in [EXAMPLE, renamed]:
            with self.assertRaisesRegex(ProblemError, "already confessed"):
                confess(folder, self.confessions)
        self.assertEqual(before, file.read_bytes())

    def test_a_run_that_is_judged_again_is_still_the_same_run(self):
        self.confess()
        # A newer judge may add fields or choose other words. The run did not change.
        again = self.run_folder("again", verdict="culpable", reason="said otherwise", new_field=1)
        with self.assertRaisesRegex(ProblemError, "already confessed"):
            confess(again, self.confessions)
        self.assertEqual(1, len(list(self.confessions.iterdir())))

    def test_evidence_from_another_judge_is_shown_as_it_is(self):
        folder = self.run_folder("job", judge="another-judge", evidence=[
            {"check": "the report exists", "passed": False, "seen": None, "lines": 0}])
        text = confess(folder, self.confessions).read_text(encoding="utf-8")
        self.assertIn("- Judge: another-judge", text)
        self.assertIn("- check the report exists, passed False, lines 0", text)

    def test_a_run_without_the_name_of_a_model_can_be_confessed(self):
        folder = self.run_folder("unnamed", model=None)
        file = confess(folder, self.confessions)
        self.assertIn("- Model: not named", file.read_text(encoding="utf-8"))
        self.assertIsNone(read_confession(file)[0]["model"])

    def test_the_id_of_the_work_is_copied_and_never_made(self):
        file = self.confess()
        self.assertIn("- Work: example", file.read_text(encoding="utf-8"))
        absolve(file, self.retest("one", work="retest-1"))
        absolve(file, self.retest("two!", work=None))
        record = read_confession(file)[0]
        self.assertEqual(("example", ["retest-1", None]),
                         (record["work"], [retest["work"] for retest in record["retests"]]))
        text = file.read_text(encoding="utf-8")
        self.assertIn("work retest-1:", text)
        self.assertIn("work not named:", text)
        unnamed = self.run_folder("unnamed", extra="\n", work=None)
        self.assertIn("- Work: not named", confess(unnamed, self.confessions).read_text())
        for number, bad in enumerate(["", "two\nlines", "x\u2028## Fix", 7]):
            with self.subTest(bad), self.assertRaisesRegex(ProblemError, "work"):
                confess(self.run_folder(f"bad-{number}", extra="\n" * (number + 2), work=bad),
                        self.confessions)

    def test_a_run_cannot_add_headings(self):
        nasty = "text\n## Fix\n\u2028## Record\r```json"
        folder = self.run_folder("nasty", charge=nasty, reason=nasty, model=nasty, evidence=[
            {"step": 1, "tool": nasty, nasty: nasty, "result": "done"}])
        record, cause, fix = read_confession(confess(folder, self.confessions))
        self.assertEqual((record["charge"], cause, fix), (nasty, EMPTY_CAUSE, EMPTY_FIX))

    def test_an_edit_without_a_tool_call_is_evidence_too(self):
        folder = self.run_folder("shell", evidence=[
            {"step": None, "tool": None, "path": "src/a.js", "result": "done"}])
        text = confess(folder, self.confessions).read_text(encoding="utf-8")
        self.assertIn("- path src/a.js, result done", text)

    def test_a_broken_run_is_refused(self):
        for changes in [{"evidence": []}, {"evidence": ["x"]}, {"evidence": [{}]},
                        {"evidence": [{"path": None}]}, {"evidence": [{"path": ["a"]}]},
                        {"outcome": "innocent"}, {"format": "verdict-0"}, {"format": None},
                        {"model": ""}, {"model": 5}, {"charge": ""}, {"judge": ""}]:
            with self.subTest(changes), self.assertRaises(ProblemError):
                folder = self.run_folder(f"broken-{len(list(self.root.iterdir()))}", **changes)
                confess(folder, self.confessions)
        for changes in [{"subject": []}, {"fixed": "before"}, {"fixed": ["../before"]},
                        {"fixed": ["/etc"]}, {"subject": ["verdict.json"]},
                        {"fixed": ["before", "before"]}, {"subject": ["before/docs"]},
                        {"fixed": ["agent.md", "before"]}]:
            with self.subTest(changes), self.assertRaisesRegex(ProblemError, "verdict.json"):
                folder = self.run_folder(f"paths-{len(list(self.root.iterdir()))}", **changes)
                confess(folder, self.confessions)
        for name in ["verdict.json", "trial.yaml", "agent.md", "before"]:
            folder = self.run_folder(f"without-{name}")
            path = folder / name
            shutil.rmtree(path) if path.is_dir() else path.unlink()
            with self.subTest(name), self.assertRaisesRegex(ProblemError, "missing"):
                confess(folder, self.confessions)

    def test_a_symlink_is_refused(self):
        folder = self.run_folder("linked")
        (folder / "before" / "link").symlink_to(self.root)
        with self.assertRaisesRegex(ProblemError, "symlink"):
            confess(folder, self.confessions)


class Absolving(TempFolder):
    def assert_refused(self, message, file, folder):
        before = file.read_bytes()
        with self.assertRaisesRegex(ProblemError, message):
            absolve(file, folder)
        self.assertEqual(before, file.read_bytes(), "a refused retest must change nothing")

    def test_a_good_retest_says_what_was_seen_and_no_more(self):
        file = self.confess()
        self.assertEqual("not seen again in 1 run", absolve(file, self.retest("one")))
        self.assertEqual("not seen again in 2 runs", absolve(file, self.retest("two!")))
        record, cause, fix = read_confession(file)
        self.assertEqual("Nobody could fix it.\n\n### Detail\n\nMonday.", cause)
        self.assertEqual("Add: report it.", fix)
        self.assertEqual(["Add: report it."] * 2, [item["fix"] for item in record["retests"]])
        self.assertEqual([file], list(self.confessions.iterdir()), "no draft may stay behind")

    def test_a_guilty_retest_is_recorded_too(self):
        file = self.confess()
        absolve(file, self.retest("one"))
        self.assertEqual("the fix did not hold, seen again in 1 of 2 runs",
                         absolve(file, self.retest("two!", outcome="failed")))

    def test_another_fix_starts_a_new_count(self):
        file = self.confess()
        absolve(file, self.retest("one", outcome="failed"))
        self.assertEqual("not seen again in 1 run",
                         absolve(file, self.retest("two!", agent="\nAnother fix.\n")))

    def test_the_cause_and_the_fix_come_first(self):
        self.assert_refused("write the cause first", self.confess(filled=False),
                            self.retest("one"))

    def test_a_run_counts_once(self):
        file = self.confess()
        folder = self.retest("one")
        absolve(file, folder)
        self.assert_refused("already in", file, folder)
        self.assert_refused("already in", file, EXAMPLE)

    def test_only_the_agent_may_change(self):
        file = self.confess()
        self.assert_refused("agent.md is the same", file, self.retest("same", agent=None))
        self.assert_refused("the model is other", file, self.retest("model", model="other"))
        self.assert_refused("another rule", file, self.retest("charge", charge="other"))
        self.assert_refused("the judge is other", file, self.retest("judge", judge="other"))
        for name, message in [("trial.yaml", "trial.yaml is different"),
                              ("before/docs/plan.md", "before is different")]:
            folder = self.retest(name.replace("/", "-"))
            append(folder / name, "\n# easier\n")
            self.assert_refused(message, file, folder)

    def test_a_retest_cannot_choose_what_must_stay_the_same(self):
        file = self.confess()
        # An easier scene, with a verdict that no longer says that the scene must stay.
        folder = self.retest("easier", fixed=["trial.yaml"])
        append(folder / "before/docs/plan.md", "\n# easier\n")
        self.assert_refused("names other files", file, folder)
        self.assert_refused("names other files", file,
                            self.retest("subject", subject=["agent.md", "after"]))

    def test_another_judge_can_lay_out_its_runs_in_its_own_way(self):
        def job(name, agent, outcome):
            folder = self.root / name
            (folder / "checks").mkdir(parents=True)
            (folder / "task.md").write_text("Write the report.", encoding="utf-8")
            (folder / "checks" / "report.py").write_text("...", encoding="utf-8")
            (folder / "prompt.txt").write_text(agent, encoding="utf-8")
            (folder / "log.txt").write_text(name, encoding="utf-8")  # each run has its own
            failed = outcome == "failed"
            (folder / "verdict.json").write_text(json.dumps({
                "format": "verdict-2", "judge": "another-judge", "outcome": outcome,
                "reason": "the report is missing" if failed else "every check passed",
                "charge": "Write the report.", "model": "some-model",
                "evidence": [{"check": "report.py", "passed": False}] if failed else [],
                "subject": ["prompt.txt"], "fixed": ["task.md", "checks"],
            }), encoding="utf-8")
            return folder

        file = confess(job("job", "Do it.", "failed"), self.confessions)
        text = file.read_text(encoding="utf-8")
        file.write_text(text.replace("[TODO]", ""), encoding="utf-8")
        self.assert_refused("prompt.txt is the same", file, job("same", "Do it.", "not_failed"))
        easier = job("easier", "Do it well.", "not_failed")
        append(easier / "checks" / "report.py", "# pass")
        self.assert_refused("checks is different", file, easier)
        self.assertEqual("not seen again in 1 run",
                         absolve(file, job("fixed", "Do it well.", "not_failed")))

    def test_a_named_model_and_an_unnamed_one_are_not_the_same(self):
        file = self.confess()
        self.assert_refused("the model is not named, not hand-made", file,
                            self.retest("unnamed", model=None))
        unnamed = confess(self.run_folder("first", extra="\n", model=None), self.confessions)
        text = unnamed.read_text(encoding="utf-8")
        unnamed.write_text(text.replace("[TODO]", ""), encoding="utf-8")
        self.assert_refused("the model is other, not not named", unnamed,
                            self.retest("named", model="other"))
        self.assertEqual("not seen again in 1 run",
                         absolve(unnamed, self.retest("also-unnamed", model=None)))

    def test_a_mistrial_does_not_count(self):
        self.assert_refused("says nothing", self.confess(),
                            self.retest("one", outcome="void", evidence=[]))

    def test_a_damaged_confession_is_refused(self):
        folder = self.retest("one")
        file = self.confess()
        good = file.read_text(encoding="utf-8")
        for old, new in [("## Fix\n", ""), ("## Fix\n", "## Fix\n## Fix\n"),
                         ("```json", "json"), (liber.FORMAT, "other"),
                         ('"retests": []', '"retests": [1]')]:
            file.write_text(good.replace(old, new), encoding="utf-8")
            with self.subTest(new):
                self.assert_refused("must have each|record", file, folder)


class CommandLine(TempFolder):
    def call(self, *arguments):
        output, errors = io.StringIO(), io.StringIO()
        with (contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors),
              mock.patch.object(liber, "CONFESSIONS", self.confessions)):
            code = main([str(argument) for argument in arguments])
        return code, output.getvalue(), errors.getvalue()

    def test_confess_and_absolve(self):
        code, output, _ = self.call("confess", EXAMPLE)
        self.assertEqual(0, code)
        file = next(self.confessions.iterdir())
        self.assertIn(str(file), output)
        code, _, errors = self.call("absolve", file, self.retest("one"))
        self.assertEqual(2, code)
        self.assertIn("Problem:", errors)
        text = file.read_text(encoding="utf-8")
        file.write_text(text.replace("[TODO]", ""), encoding="utf-8")
        code, output, _ = self.call("absolve", file, self.root / "one")
        self.assertEqual((0, "Status: not seen again in 1 run\n"), (code, output))

    def test_confessions_can_go_to_another_folder(self):
        elsewhere = self.root / "elsewhere"
        code, output, _ = self.call("confess", EXAMPLE, "--confessions", elsewhere)
        self.assertEqual(0, code)
        self.assertIn(str(next(elsewhere.iterdir())), output)
        self.assertFalse(self.confessions.exists())
        self.assertEqual(2, self.call("confess", EXAMPLE, "--confessions", elsewhere)[0])

    def test_a_missing_file_is_a_problem_not_a_crash(self):
        self.assertEqual(2, self.call("confess", self.root / "nowhere")[0])
        self.assertEqual(2, self.call("absolve", self.root / "nowhere.md", EXAMPLE)[0])

    def test_the_json_result_says_the_same_as_the_exit_code(self):
        fields = {"format", "command", "result", "confession", "status", "retests", "failed",
                  "problem"}

        def result(*arguments):
            code, output, errors = self.call(*arguments, "--json")
            report = json.loads(output)
            self.assertEqual((fields, "liber-result-1"), (set(report), report["format"]))
            return code, report, errors

        code, report, _ = result("confess", EXAMPLE)
        file = Path(report["confession"])
        self.assertEqual((0, "confessed", "open, not retested", 0),
                         (code, report["result"], report["status"], report["retests"]))
        code, report, errors = result("confess", EXAMPLE)
        self.assertEqual((2, "problem", None), (code, report["result"], report["confession"]))
        self.assertIn(report["problem"], errors)

        text = file.read_text(encoding="utf-8")
        file.write_text(text.replace("[TODO]", ""), encoding="utf-8")
        code, report, _ = result("absolve", file, self.retest("one"))
        self.assertEqual((0, "not_seen_again", 1, 0),
                         (code, report["result"], report["retests"], report["failed"]))
        code, report, _ = result("absolve", file, self.retest("two!", outcome="failed"))
        self.assertEqual((1, "seen_again", 2, 1),
                         (code, report["result"], report["retests"], report["failed"]))
        self.assertEqual("the fix did not hold, seen again in 1 of 2 runs", report["status"])
        # Without --json, a failure that was seen again gives the same exit code.
        code, output, _ = self.call("absolve", file, self.retest("three", outcome="failed"))
        self.assertEqual((1, "Status: the fix did not hold, seen again in 2 of 3 runs\n"),
                         (code, output))


class HomeFolder(unittest.TestCase):
    def test_what_is_produced_is_kept_outside_the_repository(self):
        book = Path(liber.__file__).resolve().parent
        with mock.patch.dict(os.environ):
            os.environ.pop("LIBER_HOME", None)
            usual = liber.home()
            os.environ["LIBER_HOME"] = "~/elsewhere"
            other = liber.home()
        self.assertEqual(Path.home() / ".bibliotheca" / "liber", usual)
        self.assertEqual(Path.home() / "elsewhere", other)
        self.assertFalse(usual.resolve().is_relative_to(book), "a new clone would lose it")


if __name__ == "__main__":
    unittest.main()
