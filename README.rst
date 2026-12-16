========
dotfiles
========

Configuration files of the software I use.

I use...
========

Softwares
---------

======================= ========================================================
Distribution            Arch Linux (for life) and macOS (for work)
Desktop environment     *N/A*
Window manager          Sway_
Web browser             Firefox
Shell                   Zsh_
Terminal                kitty_ and Alacritty_
Terminal multiplexer    tmux_
Editor                  Neovim_
IRC client              Srain_
Coding Agent            OpenCode_, ClaudeCode_, Codex, Pi_, and Antigravity_
AI Assistant            Hermes
======================= ========================================================

.. _Sway: config/sway/
.. _Zsh: home/.zshrc
.. _tmux: config/tmux/
.. _Neovim: config/nvim/
.. _Srain: config/srain/
.. _Alacritty: config/alacritty/
.. _kitty: config/kitty/
.. _OpenCode: config/opencode/
.. _ClaudeCode: home/.claude/
.. _Pi: config/pi/
.. _Antigravity: home/.gemini/

AI assets
---------

``agents/`` is the `aifiles`_ Git submodule. Shared instructions, agent
definitions, skills and prompt templates are documented there. Application
configuration and deployment remain in dotfiles.

.. _aifiles: https://github.com/SilverRainZ/aifiles

How to?
=======

Clone with the pinned aifiles submodule::

    git clone --recurse-submodules git@github.com:SilverRainZ/dotfiles.git
    cd dotfiles
    ./deploy.sh

For an existing checkout, initialize or synchronize the pinned submodule before
deploying::

    git submodule update --init --recursive
    ./deploy.sh

All deployment is owned by ``deploy.sh`` here; aifiles has no separate deployment
script. Deployment checks that the submodule is populated before creating any
links. It does not fetch updates or install third-party skills. Ordinary files
and links to different sources are not overwritten; resolve reported conflicts
explicitly. Skills from other repositories are preserved.

Shared asset changes are committed inside ``agents/`` first, followed by the
submodule pointer update in dotfiles. The aifiles commit must be available on its
remote before publishing the parent commit. A standalone ``~/git/aifiles``
checkout and ``dotfiles/agents`` are independent working trees.
