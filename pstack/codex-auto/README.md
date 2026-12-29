# pstack 中文自动调用版 · Codex

直接说「订单导出少了一行，帮我修好」或「先看看这个页面为什么慢，别改代码」。Codex 会根据目标选择排错、性能分析或只读调查流程。你可以照常描述问题，无需选择模型或记住命令。

这是 [Lauren Tan 的 pstack](https://github.com/cursor/plugins/tree/21a2ea88a5d73022a8f8079f6a710399e343113b/pstack) 的社区适配。基于 **0.15.51**，改动集中在 [`codex-auto` 分支的这个目录](https://github.com/Tianle566/pstack-codex-auto/tree/codex-auto/pstack/codex-auto)。上游 60 个技能和 22 份工作流程保留原文。

## 让 Codex 安装

复制下面这句话发给 Codex 即可。

> 请把 https://github.com/Tianle566/pstack-codex-auto 的 codex-auto 分支安装到我的全局 Codex。先检查 pstack/codex-auto/install.py 和 rules.md，再运行安装脚本与 --check。保留已有配置，遇到同名冲突先说明，安装后验证 pstack-auto 和 pstack:poteto-mode 是否可用。

## 手动安装

需要 Git 和 Python 3.10 或更新版本。以下命令可以直接在 PowerShell 中运行。macOS 和 Linux 上可将 `python` 换为 `python3`。

```sh
git clone --depth 1 --single-branch --branch codex-auto https://github.com/Tianle566/pstack-codex-auto.git
python pstack-codex-auto/pstack/codex-auto/install.py --dry-run
python pstack-codex-auto/pstack/codex-auto/install.py
python pstack-codex-auto/pstack/codex-auto/install.py --check
```

也可以[下载分支 ZIP](https://github.com/Tianle566/pstack-codex-auto/archive/refs/heads/codex-auto.zip)，解压后在仓库根目录执行 `python pstack/codex-auto/install.py`。安装器需要同级目录之外的上游文件，请保留整个 `pstack/` 目录。

安装器仅用 Python 标准库，不联网、不运行上游脚本。在下一轮对话试用。若当前窗口没有刷新，可重启 Codex。通过 `--check` 只能确认文件及规则与本地安装源一致，实际选用哪个流程仍由 Codex 根据任务和上下文判断。

## 试一试

| 你可以说 | 预期行为 |
| --- | --- |
| 点击保存没反应，帮我修好 | 复现问题，定位原因，修复后按原步骤复测 |
| 只查原因，先别改 | 只读查看实现，给出证据和建议 |
| 列表加载很慢，优化一下 | 记录基线，同条件复测，报告变化 |
| 加个导出按钮 | 选择适合项目的实现，验证生成的文件和原有功能 |
| 把这段代码整理一下，功能不变 | 先确定原有行为，重构后对比 |

也能直接指定 `$pstack-auto`、`$pstack:poteto-help` 或 `$pstack:poteto-mode`。一般问答、论文和简单文字修改不需要运行工程流程。

## 改动范围

默认安装到 `$CODEX_HOME`，未设置时使用 `~/.codex`。可以用 `--codex-home 路径` 试装到独立目录。

| 位置 | 内容 |
| --- | --- |
| `skills/pstack/` | 上游技能、脚本、指南、角色说明和许可证 |
| `skills/pstack-auto/` | [中文流程选择说明](skills/pstack-auto/SKILL.md) |
| `agents/` | 两个 Codex 角色 `poteto-agent.toml` 和 `comment-sicko.toml`，沿用本机模型配置 |
| `AGENTS.md` | 带标记的[自动调用规则](rules.md)，保留原有内容 |
| `.pstack-codex-auto.json` | 本地校验与卸载清单 |

自动选择流程不会授予提交、推送、发布、部署或删除数据的权限。安装器不修改 `config.toml` 和 Cursor 设置，不启用 Benny 自动化。上游的 Cursor 专属工具、跨厂商模型和后台任务需要各自的运行环境。部分可选脚本会用到 Bash、Bun、Java 或 Lean。无需运行面向 Cursor 的 `setup-pstack`。

## 更新和卸载

在克隆的仓库根目录运行。更新前可先检查新版本改动。

```sh
git pull --ff-only
python pstack/codex-auto/install.py
python pstack/codex-auto/install.py --check
```

卸载时使用相同的安装目录。

```sh
python pstack/codex-auto/install.py --uninstall --dry-run
python pstack/codex-auto/install.py --uninstall
```

遇到已有同名文件、受管文件手工修改或规则块冲突，安装器会停止并指出冲突。先保留自己的改动，核对差异后再处理。卸载会保留规则块以外的内容和其他技能。

如果使用非空的 `AGENTS.override.md`，Codex 会优先读取它。安装器会给出提示并保留该文件。需要自动选择流程时，可将 [rules.md](rules.md) 中的规则合并到你使用的覆盖文件。

开发者可在仓库根目录运行 `python -B -m unittest discover -s pstack/codex-auto/tests -v`。测试使用临时目录。

上游 pstack 的版权归 Lauren Tan 所有，遵循 [MIT 许可证](../LICENSE)。本目录新增的 Codex 适配也采用 [MIT 许可证](LICENSE)。
