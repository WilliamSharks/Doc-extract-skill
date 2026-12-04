# 文档智能提取技能

本技能从 Excel、Word 或 PDF 提取字段或明细表，支持多份文档汇总、Word / Excel 导出以及按现有模板回填。Codex、DeepSeek Harness 和 Work Buddy 共用 `.agents/skills/doc-extract/` 下的技能正文和脚本。三个客户端导入技能都无需预先安装 Python 或本机产品。

本仓库提供技能包。带网页界面的本机程序见产品仓库 [WilliamSharks/Doc_extract](https://github.com/WilliamSharks/Doc_extract)。

## 导入与调用

### Codex

在 Codex 中打开本仓库，或将 `.agents/skills/doc-extract/` 整个目录复制到 `~/.agents/skills/doc-extract/`。在对话中用 `$doc-extract` 调用，或用自然语言描述提取任务。

### DeepSeek Harness

在 DeepSeek Harness 中打开本仓库，即可通过项目级 `.agents/skills/doc-extract/` 自动发现技能，无需再复制到 `.dsh/skills/`，也无需安装 `dsh-skills-anywhere` 等社区插件。在对话中用 `/doc-extract` 调用，或用自然语言描述提取任务。

如需在多个项目中使用，将 `.agents/skills/doc-extract/` 复制到 `~/.agents/skills/doc-extract/` 或 `~/.dsh/skills/doc-extract/`。Windows 对应 `%USERPROFILE%\.agents\skills\doc-extract` 或 `%USERPROFILE%\.dsh\skills\doc-extract`。

DeepSeek Harness 只在各搜索目录的下一层查找 `技能名/SKILL.md` 或平铺的 `技能名.md`。复制本技能时，入口必须是 `…/doc-extract/SKILL.md`，不要把整仓根目录当作技能目录。发现优先级从高到低如下，项目路径相对于项目根目录。

1. 项目 `/.dsh/skills`
2. 项目 `/.agents/skills`
3. 配置项 `customSkillDirs`
4. 用户 `$DSH_HOME/skills`，默认 `~/.dsh/skills`
5. 用户 `$DSH_AGENTS_HOME/skills`，默认 `~/.agents/skills`

### Work Buddy

在仓库根目录运行打包命令，默认生成 `dist/doc-extract-skill.zip`。制作 zip 使用 Bash 和 Python 3 标准库。

```sh
bash scripts/pack_skill.sh
```

在 Work Buddy 的「技能 → 添加技能 → 上传技能」中选择生成的 zip。包内从 `doc-extract/SKILL.md` 开始，同级有 `doc-extract/scripts/`。上传后客户端会进行安全检测，非高风险自动安装，高风险需手动确认。

也可以将 `.agents/skills/doc-extract/` 复制到项目 `.codebuddy/skills/doc-extract/` 或用户 `~/.codebuddy/skills/doc-extract/`（Windows 为 `%USERPROFILE%\.codebuddy\skills\doc-extract`）。若验收或实际客户端写入 `~/.workbuddy/skills/` 或项目 `/.workbuddy/skills/`，以客户端实际目录为准。安装后用 `/skills` 查看，用 `/doc-extract` 调用，或用自然语言描述提取任务。

打包时可用 `--output PATH` 指定 zip 路径，相对路径从当前工作目录算起。需要同时安装目录副本时，加上 `--sync-codebuddy <技能父目录>`。脚本会将该父目录下的 `doc-extract/` 整体更新为本次包内的内容。仅打包时不会创建 `.codebuddy/`。

```sh
bash scripts/pack_skill.sh --output ./dist/doc-extract.zip
bash scripts/pack_skill.sh --sync-codebuddy "$HOME/.codebuddy/skills"
```

## 提取示例

在对话中附上源文档和可选模板，说明要提取的字段、列序和输出格式，例如「从这三份合同提取合同号、含税金额和签订日期，按附表列序导出 Excel，缺项留空」。助手会在结果中标明本次使用的引擎，以及未读到的文件或字段。

## 引擎选择与回退机制

- 本机已有官方引擎且你的模型配置已就绪时，技能会优先调用官方解析模块。
- 当未安装官方引擎或模型未就绪时，助手会按同一套提取步骤直接处理，并在回复中说明：「本次由助手使用已有模型直接处理文档，不是正在调用官方引擎。」

## 安全提醒

请将 API 密钥和访问令牌保留在本机配置中，不要直接发送到聊天窗口。

## 可选：联动本机产品仓库或程序

以下配置完全可选，不影响单独使用本技能：

- 技能依次检查本地官方源码、固定版本官方缓存和本机已启动的官方程序。前两项的临时服务仅绑定 `127.0.0.1`，端口由系统分配。`8000` 用于复用已启动的官方程序。
- 如果本机产品源码放在其他目录，可以把你自己的 `demo/` 路径告知助手，或设置环境变量 `DOC_EXTRACT_DEMO`。
- 首次按需获取公开源码为可选项，仅获取 `v1.0.0` 的运行源码，依赖安装在用户缓存目录内。

## 开发者离线自测

开发者可在独立仓库根目录运行离线自测。用例仅使用假数据、内存 HTTP 服务和临时目录：

```sh
python3 -B -m unittest discover -s .agents/skills/doc-extract/tests -v
python3 -B -m unittest discover -s tests -v
```
