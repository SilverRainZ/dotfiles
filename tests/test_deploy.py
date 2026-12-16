"""Integration tests using isolated local Git repositories and a synthetic HOME."""

import os
import shutil
import subprocess
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path

DEPLOY_SCRIPT = Path(__file__).resolve().parents[1] / "deploy.sh"
CACHE_ROOT = Path.home() / ".cache" / "agents" / "aifiles-migration"


class DeployIntegrationTests(unittest.TestCase):
    def setUp(self):
        CACHE_ROOT.mkdir(parents=True, exist_ok=True)
        temporary = tempfile.TemporaryDirectory(prefix="deploy tests ", dir=CACHE_ROOT)
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.home = self.root / "synthetic home"
        self.repo = self.root / "dotfiles checkout"
        self.upstream = self.root / "agents upstream"
        self.env = os.environ.copy()
        for key in list(self.env):
            if key.startswith("GIT_") or key in ("BASH_ENV", "ENV", "CDPATH"):
                self.env.pop(key)
        self.env.update(
            {
                "HOME": str(self.home),
                "XDG_CONFIG_HOME": str(self.home / ".config"),
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_TERMINAL_PROMPT": "0",
                "GIT_ALLOW_PROTOCOL": "file",
                "LC_ALL": "C",
            }
        )
        self.init_repo(self.upstream)
        for name, content in {
            "AGENTS.md": "Synthetic agent instructions.\n",
            "skill-lock.json": "{}\n",
            "agents/reviewer.md": "Synthetic reviewer.\n",
            "skills/example skill/SKILL.md": "Synthetic skill; never executed.\n",
            "prompts/pi/example.md": "Synthetic Pi prompt.\n",
            "prompts/opencode/example.md": "Synthetic OpenCode prompt.\n",
        }.items():
            self.put(self.upstream / name, content)
        self.commit(self.upstream)
        self.init_repo(self.repo)
        self.git(self.repo, "submodule", "add", str(self.upstream), "agents")
        shutil.copy2(DEPLOY_SCRIPT, self.repo / "deploy.sh")
        self.put(self.repo / "home/.profile", "# Synthetic profile\n")
        self.put(self.repo / "home/.example directory/settings", "setting\n")
        self.put(self.repo / "config/example app/settings", "setting\n")
        self.put(self.repo / "bin/example command", "#!/bin/sh\nexit 0\n")
        for app, entry in (("pi", "prompts"), ("opencode", "commands")):
            app_dir = self.repo / "config" / app
            app_dir.mkdir()
            (app_dir / "AGENTS.md").symlink_to("../../agents/AGENTS.md")
            (app_dir / entry).symlink_to(f"../../agents/prompts/{app}")
        mimocode = self.repo / "config/mimocode"
        mimocode.mkdir()
        (mimocode / "AGENTS.md").symlink_to("../opencode/AGENTS.md")
        (mimocode / "commands").symlink_to("../opencode/commands")
        claude = self.repo / "home/.claude"
        claude.mkdir()
        (claude / "CLAUDE.md").symlink_to("../../agents/AGENTS.md")
        self.put(claude / ".gitignore", "skills/\n")
        gemini = self.repo / "home/.gemini/config"
        gemini.mkdir(parents=True)
        (gemini / "AGENTS.md").symlink_to("../../../agents/AGENTS.md")
        self.commit(self.repo)

    def put(self, path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def git(self, directory, *args):
        result = subprocess.run(
            [
                "git",
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                "-c",
                "commit.gpgsign=false",
                "-c",
                "core.hooksPath=/dev/null",
                *args,
            ],
            cwd=directory,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def init_repo(self, path):
        path.mkdir()
        self.git(path, "init", "--quiet")

    def commit(self, path):
        self.git(path, "add", ".")
        self.git(path, "commit", "--quiet", "-m", "Synthetic integration fixture")

    @contextmanager
    def fresh_checkout(self):
        original_repo, original_home = self.repo, self.home
        original_env = self.env.copy()
        with tempfile.TemporaryDirectory(
            prefix="clone case ", dir=self.root
        ) as temporary:
            case = Path(temporary)
            self.repo = case / "checkout"
            self.home = case / "home"
            self.env.update(
                {
                    "HOME": str(self.home),
                    "XDG_CONFIG_HOME": str(self.home / ".config"),
                }
            )
            try:
                self.git(
                    case,
                    "clone",
                    "--recurse-submodules",
                    str(original_repo),
                    str(self.repo),
                )
                yield
            finally:
                self.repo, self.home = original_repo, original_home
                self.env = original_env

    def deploy(self, *args):
        return subprocess.run(
            ["bash", str(self.repo / "deploy.sh"), *args],
            cwd=self.root,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )

    def assert_success(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def assert_preflight_failure(self):
        result = self.deploy()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(
            "git submodule update --init --recursive", result.stdout + result.stderr
        )
        self.assertFalse(self.home.exists(), "Preflight failure must not create HOME")

    def expected_links(self):
        return {
            ".profile": "home/.profile",
            ".claude": "home/.claude",
            ".gemini": "home/.gemini",
            ".example directory": "home/.example directory",
            ".config/example app": "config/example app",
            ".config/pi": "config/pi",
            ".config/opencode": "config/opencode",
            ".config/mimocode": "config/mimocode",
            "bin/example command": "bin/example command",
            ".codex/AGENTS.md": "agents/AGENTS.md",
            ".agents/skills/example skill": "agents/skills/example skill",
            ".claude/skills/example skill": "agents/skills/example skill",
            ".agents/agents/reviewer.md": "agents/agents/reviewer.md",
            ".agents/.skill-lock.json": "agents/skill-lock.json",
        }

    def assert_links(self):
        for target, source in self.expected_links().items():
            with self.subTest(target=target):
                link = self.home / target
                self.assertTrue(link.is_symlink(), str(link))
                self.assertEqual(
                    link.resolve(strict=True), (self.repo / source).resolve(strict=True)
                )
        chains = {
            ".config/pi/AGENTS.md": ("config/pi/AGENTS.md", "agents/AGENTS.md"),
            ".config/pi/prompts": ("config/pi/prompts", "agents/prompts/pi"),
            ".config/opencode/AGENTS.md": (
                "config/opencode/AGENTS.md",
                "agents/AGENTS.md",
            ),
            ".config/opencode/commands": (
                "config/opencode/commands",
                "agents/prompts/opencode",
            ),
            ".config/mimocode/AGENTS.md": (
                "config/mimocode/AGENTS.md",
                "agents/AGENTS.md",
            ),
            ".config/mimocode/commands": (
                "config/mimocode/commands",
                "agents/prompts/opencode",
            ),
            ".claude/CLAUDE.md": ("home/.claude/CLAUDE.md", "agents/AGENTS.md"),
            ".gemini/config/AGENTS.md": (
                "home/.gemini/config/AGENTS.md",
                "agents/AGENTS.md",
            ),
        }
        for target, (entry, source) in chains.items():
            with self.subTest(chain=target):
                link = self.home / target
                expected = self.repo / source
                self.assertTrue(link.is_symlink())
                self.assertFalse(os.path.isabs(os.readlink(self.repo / entry)))
                self.assertEqual(
                    link.resolve(strict=True), expected.resolve(strict=True)
                )
                if expected.is_dir():
                    self.assertEqual(
                        (link / "example.md").read_text(),
                        (expected / "example.md").read_text(),
                    )
                else:
                    self.assertEqual(link.read_text(), expected.read_text())

    def test_uninitialized_submodule_has_no_home_side_effects(self):
        self.git(self.repo, "submodule", "deinit", "--force", "agents")
        self.assert_preflight_failure()

    def test_populated_agents_without_git_marker_is_rejected(self):
        (self.repo / "agents/.git").unlink()
        self.assert_preflight_failure()

    def test_missing_required_resources_have_no_home_side_effects(self):
        for relative in (
            "AGENTS.md",
            "skill-lock.json",
            "agents",
            "skills",
            "prompts/pi",
            "prompts/opencode",
        ):
            with self.subTest(resource=relative):
                if self.home.exists():
                    shutil.rmtree(self.home)
                source = self.repo / "agents" / relative
                backup = self.root / "resource backup"
                source.rename(backup)
                try:
                    self.assert_preflight_failure()
                finally:
                    backup.rename(source)

    def test_success_links_all_entries_with_spaces_and_relative_chains(self):
        self.assertTrue((self.repo / "agents/.git").is_file())
        self.assert_success(self.deploy())
        self.assert_links()

    def test_git_directory_marker_is_supported(self):
        marker = self.repo / "agents/.git"
        gitdir = self.git(
            self.repo / "agents", "rev-parse", "--absolute-git-dir"
        ).stdout.strip()
        self.git(self.repo / "agents", "config", "--unset", "core.worktree")
        marker.unlink()
        shutil.move(gitdir, marker)
        self.git(self.repo / "agents", "status", "--porcelain")
        self.assert_success(self.deploy())
        self.assert_links()

    def test_repeated_deployment(self):
        self.assert_success(self.deploy())
        self.assert_success(self.deploy())
        self.assert_links()

    def test_recursive_clone_uses_pinned_commit_and_keeps_sources_clean(self):
        pinned = self.git(self.repo, "rev-parse", "HEAD:agents").stdout.strip()
        self.put(self.upstream / "AGENTS.md", "New upstream revision, not pinned.\n")
        self.commit(self.upstream)
        latest = self.git(self.upstream, "rev-parse", "HEAD").stdout.strip()
        self.assertNotEqual(pinned, latest)
        with self.fresh_checkout():
            self.assertEqual(
                self.git(self.repo / "agents", "rev-parse", "HEAD").stdout.strip(),
                pinned,
            )
            for directory in (self.repo, self.repo / "agents"):
                self.assertEqual(
                    self.git(
                        directory, "status", "--porcelain", "--untracked-files=all"
                    ).stdout,
                    "",
                )
            self.assert_success(self.deploy())
            self.assert_success(self.deploy())
            self.assert_links()
            self.assertEqual(
                (self.home / ".codex/AGENTS.md").read_text(),
                "Synthetic agent instructions.\n",
            )
            self.assertEqual(
                self.git(self.repo / "agents", "rev-parse", "HEAD").stdout.strip(),
                pinned,
            )
            for directory in (self.repo, self.repo / "agents"):
                self.assertEqual(
                    self.git(
                        directory, "status", "--porcelain", "--untracked-files=all"
                    ).stdout,
                    "",
                )

    def test_verbose_deployment(self):
        result = self.deploy("-v")
        self.assert_success(result)
        self.assertIn(" -> ", result.stdout)
        self.assertIn(str(self.repo / "home/.profile"), result.stdout)
        self.assert_links()

    def test_equivalent_relative_and_trailing_slash_links(self):
        for target, source in self.expected_links().items():
            link = self.home / target
            link.parent.mkdir(parents=True, exist_ok=True)
            source_path = self.repo / source
            relative = os.path.relpath(source_path, link.parent.resolve())
            link.symlink_to(relative + ("/" if source_path.is_dir() else ""))
        self.assert_success(self.deploy())
        self.assert_links()

    def test_unrelated_skills_are_preserved(self):
        external = self.root / "other repo skill"
        self.put(external / "SKILL.md", "Unrelated skill\n")
        self.home.mkdir()
        (self.home / ".claude").symlink_to(self.repo / "home/.claude")
        for scope in (".agents", ".claude"):
            skills = self.home / scope / "skills"
            skills.mkdir(parents=True)
            (skills / "other repo").symlink_to(external)
            self.put(skills / "local skill/SKILL.md", "Local skill\n")
        self.assert_success(self.deploy())
        for scope in (".agents", ".claude"):
            skills = self.home / scope / "skills"
            self.assertEqual(os.readlink(skills / "other repo"), str(external))
            self.assertEqual(
                (skills / "other repo/SKILL.md").read_text(), "Unrelated skill\n"
            )
            self.assertEqual(
                (skills / "local skill/SKILL.md").read_text(), "Local skill\n"
            )
        self.assert_links()

    def test_conflicting_files_directories_and_symlinks_are_not_overwritten(self):
        for target in self.expected_links():
            for kind in ("file", "directory", "symlink", "dangling symlink"):
                with self.subTest(target=target, kind=kind), self.fresh_checkout():
                    if target.startswith(".claude/"):
                        self.home.mkdir()
                        (self.home / ".claude").symlink_to(self.repo / "home/.claude")
                    link = self.home / target
                    link.parent.mkdir(parents=True, exist_ok=True)
                    foreign = self.root / "foreign content"
                    self.put(foreign, "Keep foreign content\n")
                    if kind == "file":
                        self.put(link, "Keep existing file\n")
                    elif kind == "directory":
                        self.put(link / "sentinel", "Keep existing directory\n")
                    else:
                        destination = (
                            foreign
                            if kind == "symlink"
                            else self.root / "missing source"
                        )
                        link.symlink_to(destination)
                    result = self.deploy()
                    self.assertNotEqual(
                        result.returncode, 0, result.stdout + result.stderr
                    )
                    self.assertIn(link.name, result.stdout + result.stderr)
                    if kind == "file":
                        self.assertFalse(link.is_symlink())
                        self.assertEqual(link.read_text(), "Keep existing file\n")
                    elif kind == "directory":
                        self.assertFalse(link.is_symlink())
                        self.assertEqual(
                            (link / "sentinel").read_text(), "Keep existing directory\n"
                        )
                    else:
                        self.assertTrue(link.is_symlink())
                        self.assertEqual(os.readlink(link), str(destination))
                    self.assertEqual(foreign.read_text(), "Keep foreign content\n")


if __name__ == "__main__":
    unittest.main()
