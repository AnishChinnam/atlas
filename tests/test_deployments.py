import os
import unittest
from unittest.mock import patch, Mock
from agent import deployments as deploy
from agent.diagnosis import requested


class DeploymentTests(unittest.TestCase):
    def test_question(self):
        self.assertTrue(requested("Why did my last deployment fail?"))
        self.assertFalse(requested("What is the checkout failure rate?"))

    @patch.dict(os.environ, ATLAS_DOCKER_CONTAINER="atlas-worker")
    @patch("agent.deployments.subprocess.run")
    def test_docker_allowlist(self, run):
        run.return_value = Mock(
            stdout=b"private contents\nModuleNotFoundError: private"
        )
        result = deploy.container_signals()
        self.assertEqual(result, {"state": "ok", "signals": ["missing-module"]})
        self.assertEqual(
            run.call_args.args[0],
            ["docker", "logs", "--since", "30m", "--tail", "200", "atlas-worker"],
        )
        os.environ["ATLAS_DOCKER_CONTAINER"] = "--all"
        self.assertEqual(deploy.container_signals()["state"], "unavailable")
        self.assertEqual(run.call_count, 1)

    @patch.dict(os.environ, ATLAS_ACTIONS_REPO="example/atlas")
    @patch("agent.deployments.github")
    def test_changed_files(self, api):
        sha = "1" * 40
        api.side_effect = [
            {"workflow_runs": [{"id": 1, "head_sha": sha}]},
            {
                "jobs": [
                    {
                        "id": 2,
                        "conclusion": "failure",
                        "steps": [{"number": 4, "conclusion": "failure"}],
                    }
                ]
            },
            ["timeout"],
            [{"number": 7}],
            {
                "files": [
                    {"filename": "requirements.txt"},
                    {"filename": ".github/workflows/test.yml"},
                ]
            },
        ]
        result = deploy.workflow_failure()
        self.assertEqual(result["jobs"], [dict(id=2, step=4, signals=["timeout"])])
        self.assertEqual(
            deploy.related_changes(result["sha"]),
            dict(prs=[7], areas=dict(dependencies=1, workflow=1), state="ok"),
        )
        self.assertRaises(ValueError, deploy.related_changes, "invalid")

    @patch.dict(
        os.environ, ATLAS_ACTIONS_REPO="example/atlas", ATLAS_ACTIONS_TOKEN="test-only"
    )
    @patch("agent.deployments.httpx.Client")
    def test_redirect_does_not_forward_credentials(self, client):
        http = client.return_value.__enter__.return_value
        http.get.return_value = Mock(
            status_code=302,
            headers={"location": "https://sample.blob.core.windows.net/log"},
        )
        stream = http.stream.return_value.__enter__.return_value
        stream.iter_bytes.return_value = [b"secret input: sample\nError: EADDRINUSE"]
        self.assertEqual(deploy.github("actions/jobs/1/logs", log=True), ["port-busy"])
        self.assertNotIn("headers", http.stream.call_args.kwargs)
        http.get.return_value.headers = {"location": "https://example.org"}
        self.assertRaises(ValueError, deploy.github, "actions/jobs/1/logs", True)
