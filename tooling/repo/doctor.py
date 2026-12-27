"""Read-only setup and upgrade checks. Run from the repository root (docs/setup.md)."""

import argparse
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
from urllib.parse import quote


WORKFLOWS = ("sdd-intake", "assess-intake", "sdd-spec-review", "sdd-review-triage", "sdd-dashboard")
AGENTS = ("sdd-developer", "idea-assessor", "spec-reviewer", "review-triager")
WF = ".github/workflows/"
ACTION_LOCK = ".github/aw/actions-lock.json"
VERSION = r"[0-9]+\.[0-9]+\.[0-9]+"
SLUG = r"[a-zA-Z0-9][a-zA-Z0-9-]*/[a-zA-Z0-9_.-]+"


def field(pattern, text):
    matches = re.findall(pattern, text, re.M)
    return matches[0] if len(matches) == 1 else None


def mapping(text):
    try:
        value = json.loads(text)
    except (ValueError, RecursionError):
        return {}
    return value if isinstance(value, dict) else {}


def policy_json(text):
    """Don't let a duplicate field silently replace part of the evidence."""
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError
        return obj

    def invalid_constant(value):
        raise ValueError

    try:
        return json.loads(text or "", object_pairs_hook=unique, parse_constant=invalid_constant)
    except (ValueError, RecursionError):
        return None


def safe_text(value):
    return isinstance(value, str) and bool(value.strip()) and value.isprintable() and "\ufffd" not in value


def valid_branch(name):
    return (safe_text(name) and name not in ("@", "HEAD") and not name.startswith("-")
            and not name.endswith(".") and ".." not in name and "@{" not in name
            and not any(char in name for char in " ~^:?*[\\")
            and all(part and not part.startswith(".") and not part.endswith(".lock")
                    for part in name.split("/")))


class PolicyError(ValueError):
    """A safe report reason, never the raw input or a parser error."""


def required_checks(rules, *, local=False):
    """Map exact contexts to required providers; an empty set allows any provider."""
    source = "local" if local else "effective"
    if not isinstance(rules, list):
        raise PolicyError(f"invalid {source} rules")
    result = {}
    empty_list = False
    for rule in rules:
        kind = rule.get("type") if isinstance(rule, dict) else None
        if not safe_text(kind) or kind != kind.strip():
            raise PolicyError(f"invalid {source} rule type")
        if kind != "required_status_checks":
            continue
        params = rule.get("parameters")
        checks = params.get("required_status_checks") if isinstance(params, dict) else None
        if not isinstance(checks, list):
            raise PolicyError(f"invalid {source} required checks")
        if not checks:
            empty_list = True
        for check in checks:
            context = check.get("context") if isinstance(check, dict) else None
            if not safe_text(context):
                raise PolicyError(f"invalid {source} check context")
            providers = result.setdefault(context, set())
            if "integration_id" in check:
                provider = check["integration_id"]
                if type(provider) is not int or provider <= 0:
                    raise PolicyError(f"ambiguous {source} check provider")
                providers.add(provider)
    if local and not result:
        raise PolicyError("no local required checks declared")
    if local and empty_list:
        raise PolicyError("empty local required-check list alongside declared checks")
    return result


def check_differences(expected, effective):
    missing, additional = [], []
    for name in sorted(expected.keys() | effective.keys()):
        wanted, actual = expected.get(name), effective.get(name)
        if actual is None:
            missing.append(name)
        elif wanted is None:
            additional.append(name)
        else:
            if wanted - actual:
                missing.append(name)
            if actual - wanted:
                additional.append(name)
    return missing, additional


def provider_ids(providers):
    return ", ".join(map(str, sorted(providers))) or "any"


def provider_label(providers):
    if not providers:
        return "any provider"
    prefix = "provider" if len(providers) == 1 else "providers"
    return f"{prefix} {provider_ids(providers)}"


def check_detail(name, expected, effective, *, additional=False):
    wanted, actual = expected.get(name), effective.get(name)
    if wanted is None:
        detail = provider_label(actual)
    elif actual is None:
        detail = provider_label(wanted)
    elif additional and wanted - actual:
        # The missing line already shows both sets for a replacement.
        detail = "additional " + provider_label(actual - wanted)
    else:
        detail = f"expected {provider_ids(wanted)}, actual {provider_ids(actual)}"
        if wanted and actual:
            if additional:
                detail += "; additional " + provider_ids(actual - wanted)
            else:
                detail += "; missing " + provider_ids(wanted - actual)
    return f"{json.dumps(name)} ({detail})"


def block(text, key):
    """Only the template's indented, literal YAML mappings, not general YAML."""
    indent = " " * (len(key) - len(key.lstrip()) + 1)
    return field(rf"^{key}: *\n((?:^{indent}.*\n|^#.*\n|^\n)*)", text + "\n") or ""


def allowlist(text, key):
    line = field(rf"^{key}: *(\[.*\]) *(?:#.*)?$", text)
    if line:
        return {s.strip(" '\"") for s in line[1:-1].split(",")}
    items = block(text, key)
    if items:
        return set(re.findall(r"""^ +- ['"]?([\w.*:-]+)['"]? *(?:#.*)?$""", items, re.M)) or None
    return None


def commands(job):
    """Recognize literal run steps only. Never evaluate expressions, scripts or substitutions."""
    steps = re.findall(r"^      (?:- |  )run: +(.+)\n((?:^          .*\n|^\n)*)", job, re.M)
    for value, body in steps:
        for line in (body if value.rstrip() in ("|", "|-") else value).splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if re.search(r"[`$()<>\\]|^ *[>'\"]", line):
                yield None
                continue
            try:
                words = shlex.shlex(line, posix=True, punctuation_chars=";&|")
                words.whitespace_split = True
                command = []
                for word in list(words) + [";"]:
                    if word in (";", "&&", "||", "|", "&"):
                        if command and command[0] not in ("echo", "cd", "set", "true", "exit"):
                            yield command
                        command = []
                    else:
                        command.append(word)
            except ValueError:
                yield None


def option_end(args):
    """Locate the first positional argument in common package-manager invocations."""
    i = 0
    while i < len(args) and args[i].startswith("-") and args[i] != "--":
        takes_value = args[i] in {
            "--prefix", "--workspace", "-w", "--cwd", "--directory", "-C", "--project", "--package",
            "--python", "-p", "--registry", "--index", "--index-url", "--extra-index-url",
            "--with", "--with-editable", "--with-requirements", "--group", "--extra", "--env-file",
        }
        i += 2 if takes_value else 1
    return i


def package_command(command):
    """Keep manager options, not script arguments. None means review the delegated command manually."""
    exe, *args = command
    if exe in ("python", "python3") and args[:2] == ["-m", "pip"]:
        exe, args = "pip", args[2:]
    if "--" in args:
        args = args[:args.index("--")]
    if exe in ("npm", "pnpm", "yarn", "bun", "poetry", "uv"):
        i = option_end(args)
        action = args[i] if i < len(args) else ""
        if exe == "uv" and action == "run":
            options = args[i + 1:]
            args = args[:i + 1] + options[:option_end(options)]
        elif action in ("run", "run-script", "test", "start", "restart", "stop"):
            return None
    return [exe, *args]


def ecosystem(command):
    exe, *args = command
    i = option_end(args)
    action = args[i] if i < len(args) else ""
    if exe == "uv" and action == "run":
        additions = ("--with", "--with-editable", "--with-requirements")
        if "--no-sync" in args and not any(arg.split("=", 1)[0] in additions for arg in args):
            return None
        return "python"
    if exe == "uv" and action in ("pip", "tool") and i + 1 < len(args):
        action = args[i + 1]
    if exe in ("pip", "pip3", "uv", "poetry") and action in ("install", "sync", "add", "download", "update", "run"):
        return "python"
    if exe == "npx" or (exe in ("npm", "pnpm", "yarn", "bun") and (
            not args or action in ("ci", "install", "i", "add", "exec", "dlx"))):
        return "node"
    if exe == "dotnet" and "--no-restore" not in args and args and args[0] in ("restore", "test", "build", "publish"):
        return "dotnet"
    if exe == "go" and args and args[0] in ("mod", "test", "build", "get", "install"):
        return "go"
    if exe in ("gradle", "mvn"):
        return "java"
    return None


class Doctor:
    def __init__(self, root, scratch):
        self.root = root
        self.scratch = scratch
        self.failed = False
        self.files = {}
        # Do not inherit project-local executables, Git overrides, tokens or gh aliases.
        self.env = {k: os.environ[k] for k in ("SystemRoot", "HOME", "USERPROFILE", "APPDATA",
                    "LOCALAPPDATA", "XDG_DATA_HOME", "TMP", "TEMP") if k in os.environ}
        self.env.update(GH_NO_UPDATE_NOTIFIER="1", GH_NO_EXTENSION_UPDATE_NOTIFIER="1",
                        GH_PROMPT_DISABLED="1", GH_CONFIG_DIR=str(scratch), GIT_NO_LAZY_FETCH="1",
                        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL="")
        self.env["PATH"] = os.pathsep.join(
            entry for entry in os.get_exec_path()
            if Path(entry).is_absolute() and not Path(entry).resolve().is_relative_to(root))

    def check(self, result, name, fix):
        if result is False:
            self.failed = True
        status = {True: "VERIFIED", False: "FAILED", None: "UNKNOWN"}[result]
        print(f"{status:8} {name}" + ("" if result else f" - {fix}"))

    def read_regular(self, name):
        path = self.root / name
        try:
            if path.resolve() != path or not path.is_file():
                return None
            return path.read_bytes().decode("utf-8")
        except (OSError, UnicodeError, RuntimeError):
            return None

    def read(self, name):
        if name not in self.files:
            text = self.read_regular(name)
            if text is None:
                self.check(False, name, "restore a readable, regular UTF-8 file (no links)")
            self.files[name] = text or ""
        return self.files[name].replace("\r\n", "\n")

    def tool(self, name):
        path = shutil.which(name, path=self.env["PATH"])
        if path and not Path(path).resolve().is_relative_to(self.root):
            return path
        return None

    def run(self, *args, live=False):
        exe = self.tool(args[0])
        if not exe:
            return None
        try:
            result = subprocess.run([exe, *args[1:]], cwd=self.scratch, env=None if live else self.env,
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, timeout=90)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if result.returncode == 0:
            return result.stdout.decode("utf-8", errors="replace").strip()
        return None

    def versions(self, ci):
        for name in ("git", "bash", "python3", "gh", "uv"):
            self.check(bool(self.tool(name)), f"{name} on PATH", "provide the local setup tool outside the checkout")
        pin = self.read("tooling/speckit/VERSION").strip()
        init = mapping(self.read(".specify/init-options.json"))
        integration = mapping(self.read(".specify/integration.json"))
        self.check(bool(re.fullmatch(VERSION, pin)) and pin == init.get("speckit_version") == integration.get("version")
                   and init.get("integration") == integration.get("default_integration") == "copilot"
                   and init.get("ai_skills") is True, "Spec Kit pin and generated Copilot integration",
                   "check tooling/speckit/VERSION and run Spec Kit sync separately")
        aw = field(rf"^ +GH_AW_VERSION: (v{VERSION})\s*$", ci)
        setup = field(rf"^ +uses: github/gh-aw/actions/setup-cli@[0-9a-f]{{40}} +# (v{VERSION})$", ci)
        pinned = bool(aw and aw == setup and "version: ${{ env.GH_AW_VERSION }}" in ci)
        self.check(pinned,
                   "CI gh-aw pin and setup-cli", "align GH_AW_VERSION and the setup-cli release in ci.yml")

        def version(name, expected, *cmd):
            output = self.run(*cmd)
            actual = field(rf"\b(v?{VERSION})$", output or "")
            if not expected or not re.fullmatch("v?" + VERSION, expected):
                self.check(None, name, "repair the repository version pin first")
            elif output is None:
                self.check(False, name, f"provide {expected} and check `{' '.join(cmd)}`")
            else:
                self.check(actual == expected if actual else None, f"{name} {actual or 'version unclear'}",
                           f"check `{' '.join(cmd)}` against {expected}")
            return bool(expected and actual == expected)

        version("specify", pin, "specify", "--version")
        ready = version("gh-aw", aw, "gh", "aw", "version")
        return aw, ready and pinned

    def hooks(self):
        setup = self.read(WF + "copilot-setup-steps.yml")
        job = block(setup, "  copilot-setup-steps")
        lines = "\n".join(line for line in job.splitlines() if not line.lstrip().startswith("#"))
        required = ("SDD_SESSION_START=$(date -u +%s)", "GITHUB_ENV",
                    ".specify/extensions/agentic/.runtime/session-start", "/tmp/sdd-session-start",
                    "tooling/speckit/VERSION", "specify-cli==${version}", "gates.py budget")
        self.check(field(r"^    timeout-minutes: (\d+)$", job) == "59" and all(part in lines for part in required),
                   "cloud setup and session clock",
                   "review copilot-setup-steps.yml: 59 minutes, start time, hook fallbacks and pinned Specify")
        hooks = mapping(self.read(".github/hooks/speckit.json")).get("hooks")
        extension = "extensions/agentic/"
        events = block(self.read(".specify/" + extension + "extension.yml"), "events")
        for key, event, command in (("sessionStart", "session_start", "context"),
                                    ("postToolUse", "post_tool_use", "budget")):
            entries = hooks.get(key) if isinstance(hooks, dict) else None
            expected = f".specify/events.py speckit.agentic.{command} {event} "
            ok = isinstance(entries, list) and any(
                isinstance(item, dict) and item.get("type") == "command"
                and str(item.get("bash", "")).startswith("python3 " + expected)
                and str(item.get("powershell", "")).replace("'", "").startswith("& python " + expected)
                for item in entries)
            self.check(ok and f"command: speckit.agentic.{command}" in block(events, "  " + event),
                       f"{key} {command} hook", "restore the Spec Kit event bindings with Spec Kit sync")
        for script in ("scripts/python/gates.py", "scripts/bash/resolve-feature.sh"):
            source = self.read("tooling/speckit/" + extension + script)
            self.check(bool(source and self.read(".specify/" + extension + script) == source),
                       f"generated {script}", "run Spec Kit sync separately")
        self.check(bool(self.read(".specify/events.py").strip()), "Spec Kit event dispatcher",
                   "restore .specify/events.py with Spec Kit sync")
        skills = [self.read(f".github/skills/speckit-agentic-{slug}/SKILL.md").strip()
                  for slug in ("start", "assess", "status", "pr", "context", "budget")]
        self.check(all(skills), "Spec Kit agentic skills present", "run Spec Kit sync separately")

    def workflows(self, aw):
        entries = mapping(self.read(ACTION_LOCK)).get("entries")
        self.check(isinstance(entries, dict) and f"github/gh-aw-actions/setup@{aw}" in entries,
                   "gh-aw actions lock", "recompile with the CI pin and review .github/aw/actions-lock.json")
        profiles = {}
        for agent in AGENTS:
            text = self.read(f".github/agents/{agent}.agent.md").split("\n---\n")[0]
            profiles[agent] = field(r"^model: ([\w.-]+)$", text)
            self.check(bool(profiles[agent] and field(r"^name: (\S+)$", text) == agent),
                       f"{agent} profile", "check the profile name and explicit model")
        dev = profiles["sdd-developer"]
        engines = {}
        for name in WORKFLOWS:
            source = self.read(WF + name + ".md").split("\n---\n")[0]
            engine = block(source, "engine")
            engines[name] = field(r"^  model: (.+)$", engine)
            self.check(bool(engines[name] and field(r"^  id: (\S+)$", engine) == "copilot"
                            and field(r"^model-routing: (\S+)$", source) == "false"
                            and "\nif: vars.AGENTIC_WORKFLOWS == 'on'" in source
                            and "COPILOT_GITHUB_TOKEN: ${{ secrets.COPILOT_GITHUB_TOKEN }}" in source),
                       f"{name} engine and activation", "check model, routing, token reference and kill switch")
            lock = self.read(WF + name + ".lock.yml")
            meta = mapping(field(r"^# gh-aw-metadata: (.+)$", lock) or "")
            manifest = mapping(field(r"^# gh-aw-manifest: (.+)$", lock) or "")
            agents = manifest.get("agent_metadata")
            models = {v["name"]: v.get("model") for v in agents.values()
                      if isinstance(v, dict) and isinstance(v.get("name"), str)} if isinstance(agents, dict) else {}
            self.check(bool(aw and meta.get("compiler_version") == aw and meta.get("agent_model") == engines[name]
                            and all(model and models.get(key) == model for key, model in profiles.items())),
                       f"{name} lock metadata",
                       "check agent models and recompile all locks with the CI pin")
            if name.endswith("-intake"):
                agent = "sdd-developer" if name == "sdd-intake" else "idea-assessor"
                settings = block(source, "  assign-to-agent")
                self.check(bool(dev and profiles[agent] == dev and field(r"^    model: (\S+)$", settings) == dev
                                and field(r"^    custom-agent: (\S+)$", settings) == agent
                                and field(r"^    reasoning-effort: (\S+)$", settings) == "high"
                                and "github-token: ${{ secrets.GH_AW_AGENT_TOKEN }}" in settings
                                and "staged: ${{ vars.SDD_INTAKE_ASSIGN == 'manual' }}" in settings),
                           f"{name} assignment", "align custom agent, model, effort, token and manual switch")
            if name in ("sdd-spec-review", "sdd-review-triage"):
                agent = "spec-reviewer" if name == "sdd-spec-review" else "review-triager"
                self.check(f"  - .github/agents/{agent}.agent.md\n" in block(source, "imports"),
                           f"{name} agent import", f"check the {agent} profile reference")
        triage = self.read(WF + "sdd-review-triage.md").split("\n---\n")[0]
        tiers = mapping(field(r"^ +TIERS = (.+)$", triage) or "")
        strong, cheap = tiers.get("strong"), tiers.get("cheap")
        review = engines["sdd-spec-review"]
        self.check(bool(strong == f"{profiles['review-triager']}?effort=high"
                        and review == f"{profiles['spec-reviewer']}?effort=high"
                        and cheap == f"{profiles['review-triager']}?effort=medium"
                        and engines["sdd-review-triage"] == "${{ needs.lock.outputs.model || '" + strong + "' }}"
                        and field(r"^      model: (\S+)$", block(triage, "  threat-detection")) == strong
                        and engines["sdd-intake"] == engines["assess-intake"]
                        and all(re.fullmatch(r"[\w.-]+\?effort=(?:low|medium|high)", engines[k] or "")
                                for k in ("sdd-intake", "sdd-dashboard"))),
                   "review profiles, tiers, fallback, detection and intake pair",
                   "align model and effort settings per docs/setup.md#models-per-agent")
        if all(isinstance(m, str) and m for m in (dev, strong, cheap, review)):
            family = dev.split("-")[0]
            self.check(all(m.split("-")[0] != family for m in (strong, cheap, review)),
                       "review and developer model prefixes", "choose a separate reviewer family")
        return triage

    def project(self, ci, triage):
        job = block(ci, "  project")
        shell = allowlist(block(triage, "tools"), "  bash")
        network = ({"defaults"} if field(r"^network: (\S+)$", triage) == "defaults"
                   else allowlist(block(triage, "network"), "  allowed"))
        if not job:
            self.check(None, "project checks", "inspect the customized CI job and triage allowlists manually")
            return
        tools, packages, offline = set(), set(), set()
        unknown = False
        custom_registry = False
        no_index = False
        for cmd in commands(job):
            if (not cmd or not re.fullmatch(r"[a-zA-Z0-9_.+-]+", cmd[0])
                    or cmd[0] in ("if", "then", "else", "fi", "for", "do", "done", "while", "export")):
                unknown = True
                continue
            tools.add(cmd[0])
            cmd = package_command(cmd)
            if cmd is None:
                unknown = True
                continue
            package = ecosystem(cmd)
            if package == "python" and "--no-index" in cmd[1:]:
                # Disabling the index still permits direct URLs and remote --find-links.
                no_index = True
                continue
            if any(arg.startswith(("--registry", "--index-url", "--extra-index-url", "--source", "https://",
                                   "http://")) for arg in cmd[1:]):
                custom_registry = True
            if package:
                (offline if "--offline" in cmd[1:] else packages).add(package)
        if not tools and "No project code yet." in job and not unknown:
            self.check(None, "project checks", "replace the template placeholder when a stack is chosen")
            return
        if unknown or not tools:
            self.check(None, "custom or dynamic commands", "review CI steps, wrappers and registries manually")
        if custom_registry:
            self.check(None, "explicit package source or URL", "check the actual hosts against network.allowed")
        if no_index:
            self.check(None, "network.allowed: python (--no-index)",
                       "verify local files, direct URLs and --find-links sources manually")
        for name in sorted(tools):
            self.check(f"{name}:*" in shell if shell is not None else None, f"tools.bash: {name}",
                       "review the command-name rule in sdd-review-triage.md and recompile")
            self.check(True if self.tool(name) else None, f"local tool: {name}", "check the runner and setup steps")
        for package in sorted(packages):
            covered = None
            if network is not None and not custom_registry:
                if package in network:
                    covered = True
                elif not any("." in entry or "*" in entry for entry in network):
                    covered = False
            self.check(covered, f"network.allowed: {package}",
                       "review package hosts, mirrors and ecosystem rules in sdd-review-triage.md")
        for package in sorted(offline - packages):
            self.check(None, f"network.allowed: {package} (offline)", "verify the dependency cache on the runner")

    def customizations(self):
        version = self.read("tooling/TEMPLATE_VERSION").strip()
        if not re.fullmatch(VERSION, version):
            self.check(False, "template version", "restore tooling/TEMPLATE_VERSION before upgrading")
            return
        ref = "refs/template/tags/v" + version
        paths = [WF + "ci.yml", WF + "copilot-setup-steps.yml", WF + "sdd-review-triage.md",
                 ".github/hooks/speckit.json", ".github/copilot-instructions.md", ".github/CODEOWNERS",
                 ".github/ISSUE_TEMPLATE/config.yml", ".specify/memory/constitution.md"]
        changed = []
        for path in paths:
            baseline = self.run("git", "-C", str(self.root), "cat-file", "blob", ref + ":" + path)
            if baseline is None:
                self.check(None, f"local customizations against {ref}",
                           "compare project checks, setup, triage, hooks, instructions, owners, URLs and constitution "
                           "by hand (docs/versioning.md); no refs fetched")
                return
            if baseline.replace("\r\n", "\n") != self.read(path).strip():
                changed.append(path)
        self.check(None if changed else True, f"customization watchlist against {ref}",
                   "preserve local changes in " + ", ".join(changed))

    def compile(self, repo, ready):
        if not (repo and ready):
            self.check(None, "lock comparison", "provide --repo OWNER/REPO and the matching gh-aw CLI and CI pins")
            return
        names = [WF + name + suffix for name in WORKFLOWS for suffix in (".md", ".lock.yml")]
        names += [f".github/agents/{agent}.agent.md" for agent in AGENTS] + [WF + "aw.json", ACTION_LOCK]
        if any(not self.read(name) for name in names):
            self.check(None, "lock comparison", "restore the missing inputs first")
            return
        if any(path.relative_to(self.root).as_posix() not in names
               for path in (self.root / ".github/agents").glob("*.agent.md")):
            self.check(None, "lock comparison", "include custom agent profiles in a separate disposable checkout")
            return
        for workflow in WORKFLOWS:
            source = self.read(WF + workflow + ".md")
            imports = block(source, "imports")
            if (re.search(r"^imports:", source, re.M) and not imports
                    or any(not line.startswith("  - .github/agents/") or line[4:] not in names
                           for line in imports.splitlines() if line.strip() and not line.lstrip().startswith("#"))
                    or re.search(r"^\s*@include", source, re.M)):
                self.check(None, "lock comparison", "review custom imports in a separate disposable checkout")
                return
        # Never clone, copy .git, symlinks, environment files or the project tree.
        for name in names:
            target = self.scratch / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(self.files[name].encode("utf-8"))
        if (self.run("git", "init", "-q", "--template=") is None
                or self.run("git", "remote", "add", "origin", f"https://github.com/{repo}.git") is None
                or self.run("gh", "aw", "compile", "--no-check-update", "--schedule-seed", repo) is None):
            self.check(None, "lock comparison", "check Git, imports and gh aw compile in a disposable checkout")
            return
        changed = [name for name in names if not (self.scratch / name).is_file()
                   or (self.scratch / name).read_bytes() != self.files[name].encode("utf-8")]
        if any(p.is_file() and p.relative_to(self.scratch).as_posix() not in names
               for p in (self.scratch / ".github").rglob("*")):
            changed.append("additional .github outputs")
        self.check(not changed, f"generated locks for {repo}",
                   "recompile with the CI pin and review " + ", ".join(changed))

    def expected_checks(self, branch):
        text = self.read_regular("tooling/repo/rulesets/main.json")
        if text is None:
            raise PolicyError("local ruleset unreadable")
        policy = policy_json(text)
        if not isinstance(policy, dict):
            raise PolicyError("invalid local ruleset")
        if policy.get("target") != "branch" or policy.get("enforcement") != "active":
            raise PolicyError("local ruleset is not an active branch ruleset")
        if not any(policy.get("conditions") == {"ref_name": {"include": [ref], "exclude": []}}
                   for ref in ("~DEFAULT_BRANCH", f"refs/heads/{branch}")):
            raise PolicyError("cannot confirm local ruleset applies to the default branch")
        return required_checks(policy.get("rules"), local=True)

    def github_get(self, repo, endpoint, query=None):
        path = "repos/" + repo + endpoint
        args = ("--slurp", path) if query is None else (path, "--jq", query)
        return self.run("gh", "api", "--method", "GET", "--hostname", "github.com", "--paginate",
                        *args, live=True)

    def github_metadata(self, repo):
        query = "{owner: (.owner.type? // null), default_branch: .default_branch}"
        data = policy_json(self.github_get(repo, "", query))
        if not isinstance(data, dict):
            return None, None
        owner = data.get("owner")
        branch = data.get("default_branch")
        return (owner if owner in ("User", "Organization") else None,
                branch if valid_branch(branch) else None)

    def effective_checks(self, repo, branch):
        if not valid_branch(branch):
            raise PolicyError("default branch unavailable")
        endpoint = "/rules/branches/" + quote(branch, safe="") + "?per_page=100"
        response = self.github_get(repo, endpoint)
        if response is None:
            raise PolicyError("effective rules unavailable")
        pages = policy_json(response)
        if not isinstance(pages, list) or not pages or not all(isinstance(page, list) for page in pages):
            raise PolicyError("incomplete or invalid effective rules")
        return required_checks([rule for page in pages for rule in page])

    def compare_checks(self, repo, branch):
        if branch is None:
            self.check(None, "default branch unavailable", "verify the target repository and its default branch")
            return
        label = branch if re.fullmatch(r"[A-Za-z0-9_./-]+", branch) else json.dumps(branch)
        try:
            expected = self.expected_checks(branch)
        except PolicyError as reason:
            self.check(None, f"{label}: {reason}", "verify the checkout's tooling/repo/rulesets/main.json")
            return
        try:
            effective = self.effective_checks(repo, branch)
        except PolicyError as reason:
            self.check(None, f"{label}: {reason}", "check branch rules and read access with an administrator")
            return

        missing, additional = check_differences(expected, effective)
        if not missing and not additional:
            self.check(True, f"{label}: required checks match exactly", "")
        if missing:
            reason = "missing required checks"
            if all(name in effective for name in missing):
                reason = "missing provider restriction"
            elif any(name in effective for name in missing):
                reason = "missing required checks and provider restrictions"
            gaps = ", ".join(check_detail(name, expected, effective) for name in missing)
            self.check(False, f"{label}: {reason}: {gaps}",
                       "verify default-branch rules in Settings > Rules > Rulesets")
        if additional:
            extras = ", ".join(check_detail(name, expected, effective, additional=True) for name in additional)
            self.check(True, f"{label}: additional or stricter requirements: {extras}"
                       " - confirm inherited policy with the organization owner", "")

    def github(self, repo):
        def get(endpoint, query):
            return self.github_get(repo, endpoint, query)

        local = get("/actions/secrets", ".secrets[].name")
        owner, branch = self.github_metadata(repo)
        shared = get("/actions/organization-secrets", ".secrets[].name") if owner == "Organization" else (
            "" if owner == "User" else None)

        def listed(required):
            # Only a presence verdict crosses into the report, never a listing or lookup key.
            if required in (local or "").splitlines() or required in (shared or "").splitlines():
                return True
            return None if local is None or shared is None else False

        fix = "check Actions repository and shared organization secrets as an admin"
        self.check(listed("COPILOT_GITHUB_TOKEN"), "COPILOT_GITHUB_TOKEN name only", fix)
        self.check(listed("GH_AW_AGENT_TOKEN"), "GH_AW_AGENT_TOKEN name only", fix)
        self.compare_checks(repo, branch)
        locks = get("/contents/.github/workflows", ".[].name")
        missing = [name for name in WORKFLOWS if name + ".lock.yml" not in (locks or "").splitlines()]
        self.check(not missing if locks is not None else None, "default branch lock names",
                   "check default branch access and publish " + ", ".join(missing))
        enabled = get("/actions/permissions", ".enabled")
        self.check({"true": True, "false": False}.get(enabled), "repository Actions enabled",
                   "check Settings > Actions > General with an administrator")
        variables = get("/actions/variables", '.variables[] | select(.name == "AGENTIC_WORKFLOWS" or '
                        '.name == "SDD_INTAKE_ASSIGN" or .name == "SDD_AUTO_CONTINUE" or '
                        '.name == "SDD_TRIAGE" or .name == "SDD_DASHBOARD") | [.name,.value] | @tsv')
        values = dict(line.split("\t", 1) for line in (variables or "").splitlines() if "\t" in line)
        for key in ("AGENTIC_WORKFLOWS", "SDD_INTAKE_ASSIGN", "SDD_AUTO_CONTINUE", "SDD_TRIAGE", "SDD_DASHBOARD"):
            allowed = {"SDD_INTAKE_ASSIGN": ("auto", "manual"), "SDD_TRIAGE": ("auto", "on-request")}.get(key, ("on", "off"))
            value = values.get(key)
            # Actions expressions compare strings case-insensitively, and setup keeps the given case.
            valid = bool(value) and value.lower() in allowed
            state = value if valid else "unset" if not value and variables is not None else "unknown"
            self.check(None if variables is None or key not in values else valid,
                       f"{key}: {state}", f"review repository variables ({'/'.join(allowed)}; may be optional)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compile", action="store_true", help="recompile the five framework locks in isolation")
    parser.add_argument("--repo", help="GitHub OWNER/REPO for schedule seeding and metadata")
    parser.add_argument("--github", action="store_true", help="read GitHub.com activation metadata with gh")
    args = parser.parse_args()
    if args.repo is not None and (not re.fullmatch(SLUG, args.repo) or args.repo.split("/")[1] in (".", "..")):
        parser.error("expected --repo OWNER/REPO")
    if (args.github or args.compile) and not args.repo:
        parser.error("--github and --compile require --repo OWNER/REPO")
    root = Path.cwd().resolve()
    if (any(Path(os.environ[k]).resolve().is_relative_to(root) for k in ("TMPDIR", "TEMP", "TMP") if os.getenv(k))
            or Path(tempfile.gettempdir()).resolve().is_relative_to(root)):
        parser.error("set a temporary directory outside the checkout")
    with tempfile.TemporaryDirectory() as temp:
        doctor = Doctor(root, Path(temp))
        ci = doctor.read(WF + "ci.yml")
        pin, ready = doctor.versions(ci)
        doctor.hooks()
        triage = doctor.workflows(pin)
        doctor.project(ci, triage)
        doctor.customizations()
        if args.compile:
            doctor.compile(args.repo, ready)
        else:
            doctor.check(None, "full lock agreement", "use --compile --repo OWNER/REPO")
        if args.github:
            doctor.github(args.repo)
        else:
            doctor.check(None, "remote activation metadata", "use --github --repo OWNER/REPO")
        doctor.check(None, "runtime access", "confirm tokens, Copilot catalogs, runner tools and registry access live")
        return int(doctor.failed)


if __name__ == "__main__":
    raise SystemExit(main())
