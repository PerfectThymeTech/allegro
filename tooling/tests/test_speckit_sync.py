"""Tests for manifest handling in the Spec Kit sync workflow."""

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from textwrap import dedent

WORKFLOW = Path(__file__).resolve().parents[2] / ".github/workflows/speckit-sync.yml"


def run_step(name, cwd):
    workflow = WORKFLOW.read_text(encoding="utf-8")
    step = workflow.split(f"      - name: {name}\n        run: |\n", 1)[1]
    script = dedent(step.split("\n      - name:", 1)[0])
    subprocess.run(["bash", "-e", "-o", "pipefail", "-c", script], cwd=cwd, check=True)


class FinalHashesTest(unittest.TestCase):
    def test_only_the_hash_of_a_changed_file_is_replaced(self):
        files = {"b.md": b"new\n", "a.md": b"same\n"}
        right = {name: hashlib.sha256(content).hexdigest() for name, content in files.items()}

        def text(hashes):
            return json.dumps({"version": "1", "files": hashes, "ownership_modes": {}}, indent=2) + "\n"

        with tempfile.TemporaryDirectory() as tmp:
            for name, content in files.items():
                (Path(tmp) / name).write_bytes(content)
            manifest = Path(tmp) / ".specify/integrations/copilot.manifest.json"
            manifest.parent.mkdir(parents=True)
            manifest.write_text(text({**right, "b.md": hashlib.sha256(b"old\n").hexdigest()}), encoding="utf-8")
            run_step("Record the final hashes", tmp)
            self.assertEqual(manifest.read_text(encoding="utf-8"), text(right))

    def test_metadata_only_sync_leaves_nothing_to_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / ".github/skills/speckit-converge/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_bytes(b"unchanged skill\n")
            manifest = root / ".specify/integrations/copilot.manifest.json"
            manifest.parent.mkdir(parents=True)
            data = {
                "installed_at": "2026-01-01T00:00:00Z",
                "files": {skill.relative_to(root).as_posix(): hashlib.sha256(skill.read_bytes()).hexdigest()},
            }
            manifest.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            registries = [root / ".specify" / component / ".registry" for component in ("extensions", "presets")]
            for registry in registries:
                registry.parent.mkdir()
                registry.write_text("{}", encoding="utf-8")

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root, text=True)

            git("init", "-q", "--template=")
            git("add", "--", *(path.relative_to(root).as_posix() for path in (skill, manifest, *registries)))
            git(
                "-c", "user.name=Sync test", "-c", "user.email=test@example.com",
                "commit", "-qm", "Initial sync", "--no-gpg-sign",
            )

            data["installed_at"] = "2026-01-02T00:00:00Z"
            manifest.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            run_step("Record the final hashes", root)
            self.assertEqual(json.loads(manifest.read_text(encoding="utf-8")), data)

            run_step("Drop metadata-only changes", root)
            self.assertEqual(git("status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
