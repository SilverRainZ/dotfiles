#!/usr/bin/env bash
set -euo pipefail

fail() {
    printf 'tmux-preview: %s\n' "$*" >&2
    exit 1
}

(( $# > 0 )) || fail 'Usage: preview.sh FILE [FILE ...]'
[[ -n ${TMUX:-} && -n ${TMUX_PANE:-} ]] || fail 'Run from the main AI session inside tmux.'

pane=$(tmux display-message -p -t "$TMUX_PANE" '#{pane_id}')
[[ $pane == "$TMUX_PANE" ]] || fail "Target pane is unavailable: $TMUX_PANE"

files=()
for file in "$@"; do
    [[ -f $file && -r $file ]] || fail "Not a readable file: $file"
    files+=("$(realpath -e -- "$file")")
done

if (( ${#files[@]} > 2 )); then
    directory=$(dirname -- "${files[0]}")
    for file in "${files[@]:1}"; do
        while [[ $directory != / && $file != "$directory/"* ]]; do
            directory=$(dirname -- "$directory")
        done
    done
    new_pane=$(tmux split-window -h -d -l 50% -t "$pane" -c "$directory" \
        -P -F '#{pane_id}' "${SHELL:-/bin/bash}" -i)
    printf 'Opened directory pane %s in %s\n' "$new_pane" "$directory"
    exit 0
fi

remaining=${#files[@]}
for file in "${files[@]}"; do
    # Share the original pane's space without rearranging existing panes.
    size="$((100 / (remaining + 1)))%"
    directory=$(dirname -- "$file")
    mime=$(file -b --mime -- "$file")
    # Match la-print's image/text support before invoking it.
    if [[ $mime != image/* && $mime == *charset=binary* ]]; then
        new_pane=$(tmux split-window -h -d -l "$size" -t "$pane" -c "$directory" \
            -P -F '#{pane_id}' "${SHELL:-/bin/bash}" -i)
        printf 'Opened directory pane %s in %s for unsupported file %s\n' "$new_pane" "$directory" "$file"
    else
        # Expand the viewer command in the new pane, not in this shell.
        # shellcheck disable=SC2016
        new_pane=$(tmux split-window -h -d -l "$size" -t "$pane" -c "$directory" \
            -P -F '#{pane_id}' bash -c '
            export BAT_PAGING=never
            la-print "$@"
            preview_status=$?
            if (( preview_status != 0 )); then
                printf "\nla-print exited with status %s.\n" "$preview_status" >&2
            fi
            exec "${SHELL:-/bin/bash}" -i
        ' tmux-preview "$file")
        printf 'Opened preview pane %s for %s\n' "$new_pane" "$file"
    fi
    remaining=$((remaining - 1))
done
