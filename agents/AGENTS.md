## 基础约束

- 无论我用中文还是英文提问，你都必须用中文回答（代码注释、commit message 等按其他规则单独处理）
- 尽量简洁回复，无需多余解释和总结
- 当你输出代码时，始终用英文写注释，并避免注释过多
- 修改代码时，始终保留原有注释
- 删除代码时不要留「墓碑注释」（如「这里以前有 xxx，现在挪到别处了」）

## Git 工作流

- 所有 GitHub 相关操作（读 issue、开 PR、查看 diff）统一使用 `gh` CLI，不要用 WebFetch
- 复杂任务先创建新分支，参考已有分支命名风格
- 开启 PR 时，默认是 draft 状态，如果存在 dev 分支，默认 target dev

## 项目约定

- 当我要求实现某个功能时，除非说明在当前目录修改，否则默认创建一个新的 git worktree
- 完成代码改动后，运行项目对应的测试和 lint 命令确认无误
- 复杂或独立的子任务优先委派给 subagent 执行
- 需要落地临时文件（下载、测试数据、中间产物）时放 `~/.cache/agents/<任务名>/`，不要直接在 `~` 根目录建目录，用完清掉
- 向用户展示已保存的文件或较长的文字交付物时，使用 `tmux-preview` skill；短回答仍直接回复

## 需要批准

- 任何数据库操作（包括只读 SELECT、结构检查和写操作）都必须事先说明目标数据库、操作目的及拟执行的 SQL，获得我的明确批准后才能执行；Supabase 业务库和 Railway 编排队列库均适用。批准仅限已说明的操作，后续新增操作需重新请示。

- 所有涉及安装 **非隔离环境软件包** 的操作始终需要我 approve，不得自动执行，例如：

- `pacman -S`、`pip install`、`flatpak install` 需要 approve
- `uv pip install` 这种在 venv 里的不需要 approve

## 禁止事项

- 永远不许执行 `git reset --hard` 和 `git restore` 操作
- 除非我明确要求，否则不得执行 `git commit --ammed`、`git push`、`git rebase`
- 此类禁止事项的允许没有延续性，同会话的下次执行依然需要我的批准


## 工具使用规则

各种工具的特定用法，模型使用工具时应优先参考这里的说明。

### Pi Coding Agent

只有 Pi Coding Agent 才需要关注这一节。

#### 记忆 (pi-memory)

三层分工，不得混用：

- **MEMORY.md** = 长期事实/偏好/教训的**草稿箱**。只收「稳定到值得晋升 AGENTS.md」的候选；项目事件、过程记录、流水账一律不进
- **daily log** = 跨 session 交接。只写「另一个 session 接手时必须知道」的信息；每次 `memory_write(daily)` 前先自问「下个 session 没有这条会做错事吗」，不会就别写
- **scratchpad** = 待办清单。事项完成或失效即勾掉；session 开始看到未勾项时，主动向我确认是否还有效

晋升流程：MEMORY.md 条目稳定后，由我过目确认 → 写进 AGENTS.md（全局或项目级）→ `memory_forget` 清掉原条目（有 recovery 兜底）。

#### context-mode

- `ctx_resume` 恢复**当前** session 时裸调 `ctx_resume({})`,绝不传 `session: ""`(空串会报错);schema 里 `session`/`seq` 无文档,不要零值填充可选参数
- 同理,所有 MCP/扩展工具的可选参数:不知道值就**省略**,不要猜 `0`/`1`/`""`

#### 多会话协作 (pi-intercom)

- `send` / `ask` 必须**同时**带 `to`(或 `cwd`)和 `message`;只传 `to` 不传内容会直接报错
- 只想确认对方是否在线时,用 `list` / `list-cwd` / `status` 探测,不要发空 `send`
- 报错 `"Missing 'to' or 'cwd', or missing 'message' parameter"` 不会指明缺哪个参数,自查:`to`/`cwd` 至少一个 + `message` 必填
