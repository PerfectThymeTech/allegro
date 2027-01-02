"""The two steps of move-version.yml. Everybody can read a run, so only names leave it, as text."""

import json
import os
import re
import sys
from contextlib import suppress
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlencode

ENTRA = "https://login.microsoftonline.com"
REFUSED = {
    "file_newer": "{} runs an older release that can't read this version. Move the images first.",
    "file_damaged": "The version arrived damaged in {}. Start the workflow again.",
    401: "{} refused the sign-in of the workflow. An administrator checks its access.",
    403: "{} doesn't let the workflow in. An administrator checks the setting and the roles.",
    409: "In {}, the live version or the result of the check changed. Start the workflow again.",
    413: "The version is too large for {}.",
    422: "{} can't use this version.",
}
AWAY = "{} can't be reached, or something that it needs is away. Start the workflow again later."


class Stopped(Exception):
    """A sentence for the person who started the run, what a stage named, and what is live."""

    def __init__(self, sentence: str, named=(), live: str = "Nothing was published.") -> None:
        super().__init__(sentence)
        self.named, self.live = list(named), live


def send(address: str, headers: dict[str, str], body: bytes | None = None) -> tuple[int, dict]:
    """Return the status and the JSON of the answer, or 0 if none came. Follows no redirect."""
    (host, path), status, content = address.removeprefix("https://").split("/", 1), 0, None
    with suppress(OSError, HTTPException, ValueError):
        connection = HTTPSConnection(host, timeout=60)
        connection.request("GET" if body is None else "POST", f"/{path}", body, headers)
        answer = connection.getresponse()
        status = answer.status
        content = json.loads(answer.read())
    return status, content if isinstance(content, dict) else {}


def call(stage: str, step: str, **body) -> dict:
    """Sign in with GitHub's own sign-in, which needs no stored key, and call one route."""
    name, place = stage.upper(), json.loads(os.environ["MOVE_STAGES"]).get(stage)
    if place is None:
        raise Stopped(f"{name} isn't set up for this workflow. An administrator does that once.")
    github = {"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]}
    proof = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=api://AzureADTokenExchange"
    form = {
        "client_id": place["publish" if step == "publish" else "check"],
        "scope": place["audience"] + "/.default",
        "grant_type": "client_credentials",
        "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
        "client_assertion": send(proof, github)[1].get("value", ""),
    }
    entra = f"{ENTRA}/{place['tenant']}/oauth2/v2.0/token"
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    token = send(entra, headers, urlencode(form).encode())[1].get("access_token")
    if not token:
        raise Stopped(f"The sign-in for {name} failed. An administrator checks its access.")
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
    data = json.dumps(body | {"run": os.environ["GITHUB_RUN_ID"]}).encode()
    status, answer = send(f"{place['origin']}/v1/move/{step}", headers, data)
    if status == 200 and answer:
        return answer
    if step == "export" and status == 422 and "number" in body:
        raise Stopped(f"{name} has no version R{body['number']}.")
    sentence = REFUSED.get(answer.get("code")) or REFUSED.get(status, AWAY)
    raise Stopped(sentence.format(name), answer.get("sentences") or ())


def plain(text: object) -> str:
    """Make one line in which nothing of a name works as markup, a link or a command."""
    line = "".join(sign if sign.isprintable() else " " for sign in str(text))
    return " ".join(line.replace("`", "'").split())


def items(title: str, lines: list[str]) -> list[str]:
    return [f"### {title}", "\n".join(f"- `{plain(line)}`" for line in lines)] if lines else []


def check(source: str, target: str, version: str, show: list[str]) -> None:
    if not re.fullmatch("([1-9][0-9]{0,8})?", version):
        raise Stopped("The version must be a number, for example 28, or empty for the live one.")
    file = call(source, "export", **({"number": int(version)} if version else {}))["file"]
    found, name = call(target, "check", file=file), target.upper()
    changes = [f"{c['kind']} {c['title']} {c['summary']}" for c in found["changes"]]
    title = f"R{found['number']} compared with R{found['live']}, which is live in {name}"
    show += items(title, changes or ["Nothing would change."])
    rules = ["Platform rules change. The approval also confirms this."]
    show += items("Notes", (rules if found["platformRules"] else []) + found["environmentValues"])
    wanted = changes and os.environ["CHECK_ONLY"] == "false"
    if found["stops"] or (wanted and found["needs"]):
        raise Stopped(f"{name} can't publish this version.", found["stops"] + found["needs"])
    show += items("What is missing", found["needs"])
    if wanted:
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            output.writelines(f"{k}={plain(found[k])}\n" for k in ("number", "result", "liveEtag"))
    after = "The publish is next. If an approval is set up for it, the run waits for that."
    show.append(after if wanted else "Nothing was published.")


def publish(source: str, target: str, version: str, show: list[str]) -> None:
    name, file = target.upper(), call(source, "export", number=int(version))["file"]
    approved = {"result": os.environ["RESULT"], "liveEtag": os.environ["LIVE_ETAG"]}
    refused = Stopped(f"The publish in {name} can't be confirmed.")
    try:
        call(target, "publish", file=file, **approved)
    except Stopped as stopped:
        refused = stopped
    refused.live = f"Start a check only to see whether the version is live in {name}."
    # The content decides, so this also holds if the answer of the publish got lost.
    try:
        found = call(target, "check", file=file)
    except Stopped:
        raise refused from None
    if found["changes"]:
        refused.live = f"The version isn't live in {name}."
        raise refused
    if str(refused) == REFUSED[409].format(name):
        refused.live = f"The version is live in {name}, but not through this run."
        raise refused
    live = f"The version is live in {name}"
    if found["stops"]:
        raise Stopped(f"Something that it uses is missing in {name}.", found["stops"], f"{live}.")
    show += ["### Published", f"{live}, there as R{found['live']}."]


def main(step: str) -> int:
    source, target = os.environ["SOURCE"], os.environ["TARGET"]
    version, code = os.environ["VERSION"].strip(), 0
    title = f"`R{plain(version)}`" if version else "the live version"
    show = [f"## Move {title} from {source.upper()} to {target.upper()}"]
    try:
        {"check": check, "publish": publish}[step](source, target, version, show)
        print(show[-1])
    except Stopped as stopped:
        sentence, code = f"{stopped} {stopped.live}", 1
        show += [*items("What is missing", stopped.named), "### Stopped", sentence]
        error = plain(" ".join([sentence, *stopped.named])).replace("%", "%25")
        print(f"::error title=Stopped::{error}")
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        summary.write("\n\n".join(show) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
