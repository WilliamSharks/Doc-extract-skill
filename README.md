# 文档智能提取技能

本技能让工作台助手按固定规程，从 Excel、Word 或 PDF 提取字段或明细，并支持多份文档汇总、导出以及按现有模板回填。目标是比没有技能、临时发挥更稳、更准。不要把未经实测的准确率写成已验证结论。

## 导入与调用

### Codex

在 Codex 中打开本仓库，或将 `.agents/skills/doc-extract/` 整个目录复制到 `~/.agents/skills/doc-extract/`。在对话中用 `$doc-extract` 调用，或用自然语言描述提取任务。

### DeepSeek Harness

在 DeepSeek Harness 中打开本仓库，即可通过项目级 `.agents/skills/doc-extract/` 发现技能。也可以将同一目录复制到 `~/.agents/skills/doc-extract/` 或 `~/.dsh/skills/doc-extract/`。Windows 对应 `%USERPROFILE%\.agents\skills\doc-extract` 或 `%USERPROFILE%\.dsh\skills\doc-extract`。在对话中用 `/doc-extract` 调用，或用自然语言描述提取任务。入口必须是 `…/doc-extract/SKILL.md`，不要把整仓根目录当作技能目录。

### Work Buddy

在 Work Buddy 的「技能 → 添加技能 → 上传技能」中选择本地生成的 zip。发布后也可从 GitHub Release 下载 `doc-extract-skill.zip` 导入。包内入口为 `doc-extract/SKILL.md`。

也可以将 `.agents/skills/doc-extract/` 复制到项目 `.codebuddy/skills/doc-extract/` 或用户 `~/.codebuddy/skills/doc-extract/`（Windows 为 `%USERPROFILE%\.codebuddy\skills\doc-extract`）。若客户端使用 `~/.workbuddy/skills/` 或项目 `/.workbuddy/skills/`，以客户端实际目录为准。安装后用 `/skills` 查看，用 `/doc-extract` 调用，或用自然语言描述提取任务。

## 打包与同步

在仓库根目录运行命令，默认输出 `dist/doc-extract-skill.zip`。`--output` 可指定其他文件。`--sync DIR` 可重复使用，每次都用当前技能替换 `DIR/doc-extract/`，清除其中的旧文件。`--sync-codebuddy DIR` 是兼容别名，可与 `--sync` 同用。

**Bash**

```sh
bash scripts/pack_skill.sh
bash scripts/pack_skill.sh --output ./dist/doc-extract.zip
bash scripts/pack_skill.sh --sync-codebuddy "$HOME/.codebuddy/skills" --sync "$HOME/.agents/skills" --sync "$HOME/.dsh/skills"
```

**Windows 命令提示符（cmd）**

```bat
python scripts/pack_skill.py
python scripts/pack_skill.py --output "%USERPROFILE%\Downloads\doc-extract.zip"
python scripts/pack_skill.py --sync "%USERPROFILE%\.codebuddy\skills" --sync "%USERPROFILE%\.agents\skills" --sync "%USERPROFILE%\.dsh\skills"
```

如使用 Windows Python 启动器，默认打包命令为 `py -3 scripts/pack_skill.py`，其他参数写法相同。

## 如何使用

在对话中附上 Excel、Word 或 PDF。如有模板，一并附上并说明字段、列序和输出格式。材料齐全时，助手在同一次调用里连续完成六步并一次性交付：第 1 步只确认文件能打开、能读到哪些表或页，不要在这一步把全部数据先通读完；实质阅读并进第 3 步抽取和核对，边抽边核；交付前自检不再通读原文，也不把输出表或整份结果再逐行走一遍，若有输出文件只抽查行数、关键单元格和已标记的冲突项。交付清单使用「已提取」「留空」「待核」「未能读取」四个分类。

请将密钥和访问令牌留在自己的本机配置中，不要发送到聊天窗口。

### 最小使用示例（虚构）

> 请从附件《样品签收单.pdf》提取单号、签收人、件数，按这个列序返回一行，并注明出处。

假设第 1 页可读，第 2 页字迹模糊。先确认第 1 页能打开、第 2 页未能辨认，再按约定列序一次性交付，不要在确认可读范围时把全部数据先通读完。

| 单号 | 签收人 | 件数 |
| --- | --- | --- |
| 样-007 | | |

- **已提取**　单号为 `样-007`，见第 1 页表头。
- **留空**　第 1 页签收人栏为空。
- **待核**　第 1 页件数栏印有「2」，旁边手写「3」，需确认采用哪个值。
- **未能读取**　第 2 页字迹模糊，无法辨认。

### 模板回填注意点

- 直接采用用户模板或 `{字段名}` 占位符，保留列名和列序。
- 原文没有的值留空，不得推测补齐。
- 回填后若有输出文件，只抽查行数、关键单元格和已经标记的冲突项，不要抽查全部应填位置，也不要整表复核。
- 只有对话能力时，提供可复制的表格或 JSON，并明确告知用户「未生成文件」。
