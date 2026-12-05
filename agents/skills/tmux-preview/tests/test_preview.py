import base64
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "preview.sh"


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.log = self.root / "tmux.jsonl"
        tmux = self.root / "tmux"
        tmux.write_text(
            "#!/usr/bin/env python3\n"
            "import json, os, sys\n"
            "with open(os.environ['TMUX_TEST_LOG'], 'a') as f:\n"
            "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
            "if os.environ.get('TMUX_TEST_FAIL'):\n"
            "    sys.exit(1)\n"
            "print('%42' if sys.argv[1] == 'display-message' else '%43')\n"
        )
        tmux.chmod(0o755)
        self.env = {
            **os.environ,
            "PATH": f"{self.root}:{os.environ['PATH']}",
            "TMUX": "/fake/socket,1,0",
            "TMUX_PANE": "%42",
            "TMUX_TEST_LOG": str(self.log),
        }
        self.env.pop("TMUX_TEST_FAIL", None)
        self.file = self.root / "report.md"
        self.file.write_text("# Preview\n")

    def run_script(self, *args):
        return subprocess.run(
            ["bash", str(SCRIPT), *map(str, args)],
            env=self.env, text=True, capture_output=True,
        )

    def calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def test_requires_files(self):
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Usage:", result.stderr)
        self.assertFalse(self.log.exists())

    def test_requires_tmux_context(self):
        for key in ("TMUX", "TMUX_PANE"):
            with self.subTest(key=key):
                old = self.env.pop(key)
                result = self.run_script(self.file)
                self.env[key] = old
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("inside tmux", result.stderr)
        self.assertFalse(self.log.exists())

    def test_missing_file_does_not_split(self):
        result = self.run_script(self.file, self.root / "missing")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Not a readable file", result.stderr)
        self.assertEqual(len(self.calls()), 1)

    def test_rejects_wrong_target(self):
        self.env["TMUX_PANE"] = "%99"
        result = self.run_script(self.file)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Target pane is unavailable", result.stderr)
        self.assertEqual(len(self.calls()), 1)

    def test_tmux_failure_does_not_split(self):
        self.env["TMUX_TEST_FAIL"] = "1"
        self.assertNotEqual(self.run_script(self.file).returncode, 0)
        self.assertEqual(len(self.calls()), 1)

    def run_viewer(self, command, status=0):
        viewer = self.root / "la-print"
        viewer.write_text(
            '#!/bin/bash\nprintf "file=%s\\n" "$@"\n'
            'printf "paging=%s\\n" "$BAT_PAGING"\n'
            'exit "${VIEWER_STATUS:-0}"\n'
        )
        viewer.chmod(0o755)
        shell = self.root / "test-shell"
        shell.write_text('#!/bin/bash\nprintf "shell=%s\\n" "$@"\n')
        shell.chmod(0o755)
        return subprocess.run(
            command, stdin=subprocess.DEVNULL, text=True, capture_output=True,
            env={**self.env, "SHELL": str(shell), "VIEWER_STATUS": str(status)},
        )

    def test_split_and_la_print_preserve_file_arguments(self):
        unusual = self.root / "space ' 中文; $(touch injected).md"
        unusual.write_text("hello\n")
        result = self.run_script(self.file, unusual)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("%43", result.stdout)
        target, *splits = self.calls()
        self.assertEqual(target, ["display-message", "-p", "-t", "%42", "#{pane_id}"])
        self.assertEqual(len(splits), 2)
        for split, file, size in zip(splits, (self.file, unusual), ("33%", "50%")):
            self.assertEqual(split[:10], [
                "split-window", "-h", "-d", "-l", size, "-t", "%42", "-c", str(file.parent), "-P",
            ])
            self.assertEqual(split[10:14], ["-F", "#{pane_id}", "bash", "-c"])
            self.assertEqual(split[15:], ["tmux-preview", str(file)])
            self.assertNotIn(str(file), split[14])
            viewed = self.run_viewer(split[12:])
            self.assertEqual(viewed.returncode, 0, viewed.stderr)
            self.assertIn(f"file={file}\n", viewed.stdout)
            self.assertIn("paging=never\nshell=-i\n", viewed.stdout)
            self.assertNotIn("press Enter", viewed.stdout)
        self.assertFalse((Path.cwd() / "injected").exists())

    def test_single_file_uses_its_directory(self):
        directory = self.root / "nested directory"
        directory.mkdir()
        file = directory / "report.md"
        file.write_text("hello\n")
        self.assertEqual(self.run_script(file).returncode, 0)
        split = self.calls()[1]
        self.assertEqual(split[4], "50%")
        self.assertEqual(split[8], str(directory))
        self.assertEqual(split[15:], ["tmux-preview", str(file)])

    def test_two_files_use_their_own_directories(self):
        other = self.root / "other"
        other.mkdir()
        file = other / "report.md"
        file.write_text("hello\n")
        self.assertEqual(self.run_script(self.file, file).returncode, 0)
        splits = self.calls()[1:]
        self.assertEqual([call[8] for call in splits], [str(self.root), str(other)])

    def test_more_than_two_files_open_one_directory_shell(self):
        files = [self.file]
        for name in ("second.md", "third.md"):
            file = self.root / name
            file.write_text("hello\n")
            files.append(file)
        self.env["SHELL"] = "/bin/zsh"
        result = self.run_script(*files)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Opened directory pane", result.stdout)
        self.assertEqual(len(self.calls()), 2)
        split = self.calls()[1]
        self.assertEqual(split[8], str(self.root))
        self.assertEqual(split[12:], ["/bin/zsh", "-i"])
        self.assertNotIn("la-print", " ".join(split))

    def test_more_than_two_files_use_nearest_common_parent(self):
        files = []
        for name in ("a", "ab", "a/nested"):
            directory = self.root / name
            directory.mkdir(parents=True, exist_ok=True)
            file = directory / "report.md"
            file.write_text("hello\n")
            files.append(file)
        self.assertEqual(self.run_script(*files).returncode, 0)
        self.assertEqual(len(self.calls()), 2)
        self.assertEqual(self.calls()[1][8], str(self.root))

    def test_unsupported_binary_opens_directory_shell(self):
        file = self.root / "archive.bin"
        file.write_bytes(b"\x00\xff\x00\xfe" * 32)
        self.env["SHELL"] = "/bin/zsh"
        result = self.run_script(file)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("unsupported file", result.stdout)
        split = self.calls()[1]
        self.assertEqual(split[8], str(file.parent))
        self.assertEqual(split[12:], ["/bin/zsh", "-i"])

    def test_image_with_binary_charset_still_previews(self):
        file = self.root / "pixel.png"
        file.write_bytes(base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
        ))
        result = self.run_script(file)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Opened preview pane", result.stdout)
        split = self.calls()[1]
        self.assertEqual(split[12:14], ["bash", "-c"])
        self.assertEqual(split[15:], ["tmux-preview", str(file)])

    def test_text_and_binary_get_different_pane_modes(self):
        file = self.root / "archive.bin"
        file.write_bytes(b"\x00\xff\x00\xfe" * 32)
        self.env["SHELL"] = "/bin/zsh"
        result = self.run_script(self.file, file)
        self.assertEqual(result.returncode, 0, result.stderr)
        splits = self.calls()[1:]
        self.assertEqual(len(splits), 2)
        self.assertEqual(splits[0][12:14], ["bash", "-c"])
        self.assertEqual(splits[1][12:], ["/bin/zsh", "-i"])
        self.assertEqual([call[4] for call in splits], ["33%", "50%"])

    def test_viewer_failure_still_starts_shell(self):
        self.assertEqual(self.run_script(self.file).returncode, 0)
        viewed = self.run_viewer(self.calls()[1][12:], status=7)
        self.assertEqual(viewed.returncode, 0, viewed.stderr)
        self.assertIn("la-print exited with status 7", viewed.stderr)
        self.assertIn("shell=-i", viewed.stdout)


if __name__ == "__main__":
    unittest.main()
