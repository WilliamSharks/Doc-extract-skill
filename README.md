# 文档智能提取技能

本技能让工作台助手按固定规程，从 Excel、Word 或 PDF 提取字段或明细，并支持多份文档汇总、导出以及按现有模板回填。目标是比没有技能、临时发挥更稳、更准。不要把未经实测的准确率写成已验证结论。

## 导入与调用

### Codex

在 Codex 中打开本仓库，或将 `.agents/skills/doc-extract/` 整个目录复制到 `~/.agents/skills/doc-extract/`。在对话中用 `$doc-extract` 调用，或用自然语言描述提取任务。

### DeepSeek Harness

在 DeepSeek Harness 中打开本仓库，即可通过项目级 `.agents/skills/doc-extract/` 发现技能。也可以将同一目录复制到 `~/.agents/skills/doc-extract/` 或 `~/.dsh/skills/doc-extract/`。Windows 对应 `%USERPROFILE%\.agents\skills\doc-extract` 或 `%USERPROFILE%\.dsh\skills\doc-extract`。在对话中用 `/doc-extract` 调用，或用自然语言描述提取任务。入口必须是 `…/doc-extract/SKILL.md`，不要把整仓根目录当作技能目录。

### Work Buddy

在仓库根目录运行打包命令，默认生成 `dist/doc-extract-skill.zip`：

```sh
bash scripts/pack_skill.sh
```

在 Work Buddy 的「技能 → 添加技能 → 上传技能」中选择生成的 zip。包内从 `doc-extract/SKILL.md` 开始。也可以将 `.agents/skills/doc-extract/` 复制到项目 `.codebuddy/skills/doc-extract/` 或用户 `~/.codebuddy/skills/doc-extract/`（Windows 为 `%USERPROFILE%\.codebuddy\skills\doc-extract`）。若验收或实际客户端写入 `~/.workbuddy/skills/` 或项目 `/.workbuddy/skills/`，以客户端实际目录为准。安装后用 `/skills` 查看，用 `/doc-extract` 调用，或用自然语言描述提取任务。

打包时可用 `--output PATH` 指定 zip 路径。需要同时安装目录副本时，加上 `--sync-codebuddy <技能父目录>`，脚本会将该父目录下的 `doc-extract/` 更新为与技能正文一致的内容。

```sh
bash scripts/pack_skill.sh --output ./dist/doc-extract.zip
bash scripts/pack_skill.sh --sync-codebuddy "$HOME/.codebuddy/skills"
```

## 如何使用

在对话中附上源文档（Excel、Word 或 PDF）。如有固定格式要求，可一并附上模板，并说明要提取的字段、列序和输出格式。助手会先确认可读范围，再按锁定的规范抽取，交付时列出已提取项、留空项、待核项和未能读取的材料。

请将密钥和访问令牌留在自己的本机配置中，不要发送到聊天窗口。
