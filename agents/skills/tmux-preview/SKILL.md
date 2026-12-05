---
name: tmux-preview
description: Preview files and AI-written deliverables in tmux panes with la-print. Use when the user asks to see or preview files, or when presenting a saved report, plan, or explanation for the user to read. Not for the agent's own file inspection.
compatibility: Requires tmux, Bash, realpath, file, and la-print on PATH.
---

# tmux File Preview

## When to Use

- Use when the user explicitly asks to see or preview a file, or needs to read a longer AI-written deliverable.
- Save the content to a file first. Store temporary deliverables under `~/.cache/agents/<task-name>/`.
- Reply directly for short answers. Do not automatically split for routine code edits, test output, or subagent completion.
- Invoke only from the user-facing main session. Subagents should return file paths and let the main session decide what to display.

## Usage

Resolve the script path below to an absolute path within this skill directory. Pass each file path as a separate argument:

```bash
bash /absolute/path/to/tmux-preview/scripts/preview.sh /path/to/report.md
```

For two files, pass each as a separate argument. Each opens in its own new pane in the same window, with its working directory set to that file's directory:

```bash
bash /absolute/path/to/tmux-preview/scripts/preview.sh /path/to/SKILL.md /path/to/preview.sh
```

For files that `la-print` does not support, open a shell pane in the file's directory without running a preview. The script follows `la-print`'s MIME rules: images and non-binary content are previewable; other binary files open directory shells. With two files, each is handled independently.

For more than two files, pass all paths in a single invocation. The script opens only one shell pane, sets its working directory to the files' directory, and does not run `la-print`. If the files are in different directories, it uses their nearest common parent directory. Do not split the request into smaller invocations to bypass this rule.

The script uses the current `TMUX` socket and explicitly targets `TMUX_PANE`. It creates side-by-side splits in the same window without taking focus, sharing the original pane's space without rearranging other existing panes. For one or two supported files, it runs `la-print` directly, without relying on the `p` alias. File paths are passed as arguments, never interpolated into shell code.

The preview uses the pane's scrollback and disables nested `bat` paging. Use the mouse wheel or tmux copy mode to read earlier output. After `la-print` finishes, the pane starts the interactive shell specified by `$SHELL` (Bash if unset). It stays open without an extra Enter prompt.

## Results and Constraints

- Each successful split reports the new pane ID and its file path or directory. Briefly tell the user what opened and where; do not repeat file contents in chat.
- If tmux context is missing, the target pane is unavailable, a file is unreadable, or splitting fails, report the specific error. Do not guess another pane or silently switch viewers. If a later split fails, earlier preview panes remain open; report which files opened and which did not.
- If `la-print` fails, its error and exit status remain visible in the preview pane, which still returns to a shell. Creating a pane successfully does not imply that rendering succeeded.
- For one or two files, create one new pane per file, with its PWD set to that file's directory. Unsupported files open directory shells without previewing. For more than two files, create only one directory shell pane without previewing. Do not close or reuse the user's existing panes.
- Preview only requested files or intended deliverables. Do not automatically expose secrets, credentials, or other sensitive content.
