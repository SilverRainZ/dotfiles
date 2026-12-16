#!/bin/bash
set -euo pipefail
shopt -s nullglob

cd -- "$(dirname -- "$0")"

submodule_missing() {
    echo 'Initialize the agents submodule first: git submodule update --init --recursive' >&2
    exit 1
}

[[ -f agents/.git || -d agents/.git ]] || submodule_missing
for file in agents/AGENTS.md agents/skill-lock.json; do
    [[ -f $file ]] || submodule_missing
done
for directory in agents/agents agents/skills agents/prompts/pi agents/prompts/opencode; do
    [[ -d $directory ]] || submodule_missing
done

LN_OPTS=(-sfn)
if [[ ${1:-} == -v ]]; then
    LN_OPTS+=(-v)
fi

relink(){
    local name=${3:-$(basename -- "$1")}
    local target="$2/$name"
    if [[ -e $target || -L $target ]]; then
        if [[ ! -L $target || ! $target -ef "$PWD/$1" ]]; then
            printf 'Refusing to replace existing path: %s\n' "$target" >&2
            return 1
        fi
    fi
    mkdir -p -- "$2"
    ln "${LN_OPTS[@]}" -- "$PWD/$1" "$target"
}

echo Installing home dotfiles...
for f in home/.*; do
    [ "$f" = "home/." ] || [ "$f" = "home/.." ] && continue
    relink "$f" ~
done

echo Installing XDG config...
for f in config/*; do
    relink "$f" ~/.config
done

echo Installing user bin...
for f in bin/*; do
    relink "$f" ~/bin
done

echo Installing Codex configuration...
relink agents/AGENTS.md ~/.codex

echo Installing shared skill manifest...
relink agents/skill-lock.json ~/.agents .skill-lock.json

echo Installing skills for general agents...
for dir in agents/skills/*/; do
    [ -d "$dir" ] || continue
    relink "$dir" ~/.agents/skills
done

echo Installing skills for ClaudeCode...
for dir in agents/skills/*/; do
    [ -d "$dir" ] || continue
    relink "$dir" ~/.claude/skills
done

echo Installing Agents for general agents...
for dir in agents/agents/*; do
    relink "$dir" ~/.agents/agents
done
