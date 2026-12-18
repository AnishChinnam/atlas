import tempfile, unittest
from pathlib import Path
from harness.loop import FIXTURES, Task, run_task
from harness.policies import ScriptedPolicy, fixed_fix
from harness.sandbox import ToolError, Workspace
from harness.loop import PolicyError


class Sandbox(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ws = Workspace(self.tmp.name)

    def test_paths_cannot_escape(self):
        for bad in ["../outside.txt", "/etc/passwd", "a/../../b.txt"]:
            with self.assertRaises(ToolError, msg=bad):
                self.ws.write_file(bad, "x")

    def test_only_allowlisted_commands_run(self):
        with self.assertRaises(ToolError):
            self.ws.run(["rm", "-rf", "."])
        with self.assertRaises(ToolError):
            self.ws.run(["python", "-c", "print(1)"])

    def test_timeout_is_reported(self):
        with self.assertRaisesRegex(ToolError, "timed out"):
            self.ws.run(["python", "-m", "unittest"], timeout=0.001)


class Loop(unittest.TestCase):
    def run_script(self, name, actions, strategy="full"):
        return run_task(Task(name), ScriptedPolicy(actions), strategy, record=False)

    def test_scripted_fix_solves_each_fixture(self):
        for path in FIXTURES.iterdir():
            result = self.run_script(path.name, fixed_fix(path.name))
            self.assertTrue(result["solved"], path.name)
            self.assertEqual(result["outcome"], "solved")

    def test_locked_tests_cannot_be_rewritten(self):
        # The model writes a passing test file, but the grader restores the locked one.
        actions = [
            {"tool": "write_file", "args": {"path": "test_code.py", "content": "import unittest\n"}},
            {"tool": "finish", "args": {"summary": "done"}},
        ]
        result = self.run_script("median", actions)
        self.assertFalse(result["solved"])
        self.assertEqual(result["label"], "model")
        self.assertIn("premature_finish", result["reason"])

    def test_unavailable_tool_is_a_model_error(self):
        result = self.run_script("median", fixed_fix("median"), strategy="no_run_tests")
        self.assertEqual(result["label"], "model")
        self.assertIn("unavailable tool", result["reason"])

    def test_bad_arguments_are_a_model_error(self):
        result = self.run_script("median", [{"tool": "read_file", "args": {}}])
        self.assertEqual(result["label"], "model")

    def test_budget_exhaustion_is_runtime(self):
        actions = [{"tool": "list_files", "args": {}}] * 4
        result = self.run_script("median", actions, strategy="budget_4")
        self.assertEqual(result["label"], "runtime")
        self.assertIn("budget", result["reason"])

    def test_policy_failure_is_runtime(self):
        class Broken:
            def next(self, prompt, tools, steps):
                raise PolicyError("API call failed: boom")

        result = run_task(Task("median"), Broken(), "full", record=False)
        self.assertEqual(result["label"], "runtime")


if __name__ == "__main__":
    unittest.main()
