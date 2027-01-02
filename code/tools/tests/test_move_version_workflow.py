"""The workflow that moves a version, and each end of its client against an invented stage."""

import importlib.util
import json
import re
import threading
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = ROOT / ".github/workflows/move-version.yml"
SCRIPT = ROOT / "code/tools/scripts/move_version.py"
TERRAFORM = ROOT / "code/infra/terraform/app_environment"
CHANGE = {"kind": "Changed", "title": "Agent Welcome", "summary": "Prompt"}
FOUND = {
    "number": 28,
    "live": 27,
    "result": "a1" * 32,
    "liveEtag": '"0100-00"',
    "changes": [CHANGE],
    "platformRules": False,
    "environmentValues": [],
    "stops": [],
    "needs": [],
}
SAME = FOUND | {"live": 28, "changes": []}
FILE = {"number": 28, "file": "synthetic-private-file"}
NOTHING = "Nothing was published."


def workflow():
    return yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)


def test_only_a_person_starts_it_and_a_check_is_the_default():
    content = workflow()
    assert content["on"].keys() == {"workflow_dispatch"}
    inputs = content["on"]["workflow_dispatch"]["inputs"]
    assert inputs.keys() == {"source", "target", "version", "check_only"}
    assert inputs["check_only"]["type"] == "boolean" and inputs["check_only"]["default"] == "true"
    for stage in ("source", "target"):
        assert inputs[stage]["type"] == "choice" and inputs[stage]["options"] == ["int"]
    assert inputs["version"].keys() == {"description"}


def test_the_workflow_has_only_the_rights_it_needs():
    content = workflow()
    assert content["permissions"] == {"contents": "read", "id-token": "write"}
    assert content["jobs"].keys() == {"check", "publish"}
    for job in content["jobs"].values():
        assert "permissions" not in job
        for step in job["steps"]:
            if "uses" in step:
                assert re.search("@[0-9a-f]{40}$", step["uses"])
                assert step["with"] == {"persist-credentials": "false"}
            # A value from an input is never part of a command.
            assert "${{" not in step.get("run", "")
    assert "secrets." not in WORKFLOW.read_text() and "vars." not in WORKFLOW.read_text()


def test_only_the_publish_waits_for_an_approval_and_for_other_publishes():
    content = workflow()
    check, publish = content["jobs"]["check"], content["jobs"]["publish"]
    assert check["if"] == (
        "github.repository == 'PerfectThymeTech/allegro' && github.ref == 'refs/heads/main'"
    )
    assert not {"environment", "concurrency", "needs"} & check.keys()
    assert "concurrency" not in content
    # Without a status function, GitHub skips the publish after a check that failed.
    assert publish["needs"] == "check"
    assert publish["if"] == "needs.check.outputs.result != ''"
    assert publish["environment"] == "${{ inputs.target }}"
    assert publish["concurrency"] == {"group": "move-version-${{ inputs.target }}", "queue": "max"}
    assert check["outputs"].keys() == {"number", "result", "liveEtag"}
    steps = [job["steps"][-1] for job in (check, publish)]
    assert [step["run"].split()[-1] for step in steps] == ["check", "publish"]
    assert steps[0]["env"]["CHECK_ONLY"] == "${{ inputs.check_only }}"


def test_no_stage_is_switched_on():
    """A stage is one reviewed change here, after the review in the runbook."""
    assert json.loads(workflow()["env"]["MOVE_STAGES"]) == {}


def test_the_two_identities_get_no_azure_role():
    """Terraform knows who holds a role only after an apply, so its own tests can't tell."""
    named = {
        file.name
        for file in TERRAFORM.glob("*.tf")
        if "azurerm_user_assigned_identity.version_move" in file.read_text()
    }
    assert named == {"version_move.tf"}
    created = re.findall(r'^resource "(\w+)"', (TERRAFORM / "version_move.tf").read_text(), re.M)
    assert created == ["azurerm_user_assigned_identity", "azapi_resource"]
    assert "roleAssignments" not in (TERRAFORM / "version_move.tf").read_text()


@pytest.fixture
def move(monkeypatch, tmp_path, capsys):
    """Runs one step of the client. `answers` are those of the routes, in their order."""
    specification = importlib.util.spec_from_file_location("caller_move_version", SCRIPT)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    answers, seen = [], []

    class Everything(BaseHTTPRequestHandler):
        """GitHub, Entra and the consoles in one server."""

        def do_GET(self):
            self.answer()

        def do_POST(self):
            self.answer()

        def answer(self):
            path = urlsplit(self.path).path
            body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
            seen.append(SimpleNamespace(path=path, body=body, headers=dict(self.headers)))
            if path == "/github":
                status, content = 200, {"value": "synthetic-proof"}
            elif path.endswith("/token"):
                known = "client_assertion=synthetic-proof" in body
                status, content = (
                    (200, {"access_token": "synthetic-access"}) if known else (401, {})
                )
            else:
                status, content = answers.pop(0) if answers else (500, {})
            if status is None:
                self.close_connection = True
                return
            data = content if isinstance(content, bytes) else json.dumps(content).encode()
            self.send_response(status)
            if status == 302:
                self.send_header("Location", "/elsewhere")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_arguments):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Everything)
    thread = threading.Thread(target=server.serve_forever, args=(0.01,))
    thread.start()
    origin = f"https://127.0.0.1:{server.server_port}"
    monkeypatch.setattr(module, "ENTRA", origin)
    # The client speaks only HTTPS. This server has no certificate.
    monkeypatch.setattr(module, "HTTPSConnection", HTTPConnection)
    stage = {"origin": origin, "audience": "api://synthetic", "tenant": "synthetic-tenant"}
    stage |= {"check": "check-access", "publish": "publish-access"}
    summary, output = tmp_path / "summary", tmp_path / "output"

    def run(step, *replies, **values):
        answers[:], seen[:] = replies, []
        for file in (summary, output):
            file.write_text("")
        settings = {
            "MOVE_STAGES": json.dumps({"int": stage, "prd": stage}),
            "SOURCE": "int",
            "TARGET": "prd",
            "VERSION": "28",
            "CHECK_ONLY": "false",
            "RESULT": FOUND["result"],
            "LIVE_ETAG": FOUND["liveEtag"],
            "GITHUB_RUN_ID": "77",
            "GITHUB_STEP_SUMMARY": str(summary),
            "GITHUB_OUTPUT": str(output),
            "ACTIONS_ID_TOKEN_REQUEST_URL": f"{origin}/github?api-version=2",
            "ACTIONS_ID_TOKEN_REQUEST_TOKEN": "synthetic-request",
        }
        for key, value in (settings | values).items():
            monkeypatch.setenv(key, value)
        code = module.main(step)
        log = capsys.readouterr().out
        written = summary.read_text()
        assert "synthetic-" not in log + written + output.read_text()
        assert log.count("\n") == 1
        return SimpleNamespace(
            code=code, log=log, summary=written, output=output.read_text(), seen=list(seen)
        )

    yield run
    server.shutdown()
    thread.join()
    server.server_close()


def steps(run):
    return [item.path.rsplit("/", 1)[1] for item in run.seen if "/v1/move/" in item.path]


def test_a_check_hands_over_only_what_the_publish_compares(move):
    run = move("check", (200, FILE), (200, FOUND))
    assert run.code == 0 and steps(run) == ["export", "check"]
    assert run.output == f'number=28\nresult={FOUND["result"]}\nliveEtag="0100-00"\n'
    assert "- `Changed Agent Welcome Prompt`" in run.summary
    assert "the run waits for that" in run.summary
    proof, form = run.seen[0], parse_qs(run.seen[1].body)
    assert proof.headers["Authorization"].split() == ["Bearer", "synthetic-request"]
    assert run.seen[1].path == "/synthetic-tenant/oauth2/v2.0/token"
    assert run.seen[1].headers["Content-Type"] == "application/x-www-form-urlencoded"
    assert form["client_id"] == ["check-access"] and form["scope"] == ["api://synthetic/.default"]
    assert form["client_assertion"] == ["synthetic-proof"] and "client_secret" not in form
    bodies = [json.loads(item.body) for item in run.seen if "/v1/move/" in item.path]
    assert bodies == [{"number": 28, "run": "77"}, {"file": FILE["file"], "run": "77"}]


@pytest.mark.parametrize("only", ["true", "", "False"])
def test_only_a_clear_no_to_check_only_hands_anything_over(move, only):
    run = move("check", (200, FILE), (200, FOUND), CHECK_ONLY=only)
    assert (run.code, run.output) == (0, "") and run.summary.endswith(NOTHING + "\n")


@pytest.mark.parametrize("version", ["0", "-1", "028", "1.5", "R28", "1000000000", "28\n29"])
def test_a_wrong_version_number_reaches_no_stage(move, version):
    run = move("check", VERSION=version)
    assert run.code == 1 and run.seen == []
    assert "The version must be a number" in run.log and NOTHING in run.summary


def test_the_highest_version_number_and_a_space_are_fine(move):
    run = move("check", (422, {"code": "invalid_configuration"}), VERSION=" 999999999 ")
    assert "INT has no version R999999999." in run.log and steps(run) == ["export"]


@pytest.mark.parametrize(
    ("answer", "sentence"),
    [
        ((401, {}), "PRD refused the sign-in of the workflow."),
        ((403, {}), "PRD doesn't let the workflow in."),
        ((409, {}), "In PRD, the live version or the result of the check changed."),
        ((413, {}), "The version is too large for PRD."),
        ((422, {"code": "invalid_configuration"}), "PRD can't use this version."),
        ((422, {"code": "file_damaged"}), "The version arrived damaged in PRD."),
        ((422, {"code": "file_newer"}), "PRD runs an older release that can't read this version. "),
        ((503, {}), "PRD can't be reached, or something that it needs is away."),
        ((302, {}), "PRD can't be reached"),
        ((200, b"<html>"), "PRD can't be reached"),
        ((200, []), "PRD can't be reached"),
        ((None, {}), "PRD can't be reached"),
    ],
)
def test_each_refusal_has_its_sentence_and_no_redirect_is_followed(move, answer, sentence):
    run = move("check", (200, FILE), answer)
    assert run.code == 1 and run.output == ""
    assert run.log.startswith(f"::error title=Stopped::{sentence}")
    assert "### Stopped" in run.summary and sentence in run.summary and NOTHING in run.summary
    assert steps(run) == ["export", "check"]
    assert "/elsewhere" not in {item.path for item in run.seen}


def test_a_newer_file_says_to_move_the_images_first(move):
    run = move("check", (200, FILE), (422, {"code": "file_newer", "sentences": ["Newer"]}))
    assert "Move the images first." in run.log and "- `Newer`" in run.summary


def test_a_stage_that_isnt_set_up_and_a_failed_sign_in_stop(move):
    run = move("check", MOVE_STAGES="{}")
    assert "INT isn't set up for this workflow." in run.log and run.seen == []
    run = move("check", ACTIONS_ID_TOKEN_REQUEST_URL="https://127.0.0.1:1/?a=b")
    assert run.code == 1 and "The sign-in for INT failed." in run.log and steps(run) == []


@pytest.mark.parametrize(
    ("found", "only", "code", "last"),
    [
        (FOUND | {"stops": ["A voice"]}, "true", 1, NOTHING),
        (SAME | {"stops": ["A voice"]}, "false", 1, NOTHING),
        (SAME, "false", 0, NOTHING),
        (SAME | {"needs": ["A check"]}, "false", 0, NOTHING),
        (FOUND | {"needs": ["A check"]}, "true", 0, NOTHING),
        (FOUND | {"needs": ["A check"]}, "false", 1, NOTHING),
    ],
)
def test_each_end_of_a_check_without_a_publish(move, found, only, code, last):
    run = move("check", (200, FILE), (200, found), CHECK_ONLY=only)
    assert (run.code, run.output) == (code, "")
    assert run.summary.endswith(last + "\n")
    for sentence in found["stops"] + found["needs"]:
        assert f"### What is missing\n\n- `{sentence}`" in run.summary
    assert ("PRD can't publish this version." in run.summary) == bool(code)


def test_a_publish_uses_its_own_access_and_ends_when_the_version_is_live(move):
    run = move("publish", (200, FILE), (200, FOUND), (200, SAME))
    assert run.code == 0 and steps(run) == ["export", "publish", "check"]
    assert "The version is live in PRD, there as R28." in run.summary
    forms = [parse_qs(item.body)["client_id"] for item in run.seen if item.path.endswith("/token")]
    assert forms == [["check-access"], ["publish-access"], ["check-access"]]
    body = next(json.loads(item.body) for item in run.seen if item.path.endswith("/publish"))
    approved = {"result": FOUND["result"], "liveEtag": FOUND["liveEtag"]}
    assert body == {"file": FILE["file"], "run": "77"} | approved


MISSING = SAME | {"stops": ["A voice"]}


@pytest.mark.parametrize(
    ("published", "after", "code", "sentence"),
    [
        ((None, {}), (200, SAME), 0, "The version is live in PRD"),
        ((503, {}), (200, SAME), 0, "The version is live in PRD"),
        ((409, {}), (200, FOUND), 1, "Start the workflow again. The version isn't live in PRD."),
        ((409, {}), (200, SAME), 1, "The version is live in PRD, but not through this run."),
        ((200, FOUND), (200, FOUND), 1, "can't be confirmed. The version isn't live in PRD."),
        ((200, FOUND), (200, MISSING), 1, "is missing in PRD. The version is live in PRD."),
        ((200, FOUND), (503, {}), 1, "The publish in PRD can't be confirmed. Start a check only"),
        ((None, {}), (503, {}), 1, "Start a check only to see whether the version is live in PRD."),
    ],
)
def test_the_end_of_a_publish_says_whether_it_is_live(move, published, after, code, sentence):
    run = move("publish", (200, FILE), published, after)
    assert run.code == code and sentence in run.summary
    assert ("### Published" in run.summary) == (code == 0)
    if code:
        assert sentence in run.log and NOTHING not in run.summary


def test_names_from_a_stage_stay_text(move):
    name = "`` [x](https://example.com) @someone\n\n::warning::<b> 100%0A\x1b"
    change = {"kind": "Changed", "title": name, "summary": "Prompt"}
    found = FOUND | {"changes": [change], "stops": [name], "environmentValues": [name]}
    run = move("check", (200, FILE), (200, found))
    text = "'' [x](https://example.com) @someone ::warning::<b> 100%0A"
    assert f"- `Changed {text} Prompt`" in run.summary and run.summary.count(f"- `{text}`") == 2
    assert run.log.startswith("::error title=Stopped::") and "100%250A" in run.log
    for line in run.summary.splitlines():
        assert "someone" not in line or re.fullmatch("- `[^`]*`", line)
    assert "\x1b" not in run.summary + run.log


def test_a_changed_platform_rule_and_a_value_of_the_stage_are_notes(move):
    found = FOUND | {"platformRules": True, "environmentValues": ["A phone number stays"]}
    run = move("check", (200, FILE), (200, found))
    assert "### Notes\n\n- `Platform rules change." in run.summary
    assert "- `A phone number stays`" in run.summary and run.code == 0
