# 文档智能提取 Codex 技能

这是面向 Codex 的独立技能仓库，用来把 Excel、Word 或 PDF 文档提取成字段或明细表，并支持多份文档汇总、Word / Excel 导出以及按现有模板回填。

只要有 Codex 就能直接使用。Python、产品仓库和 Windows 安装程序都不是使用前提。

> 本仓库仅包含 Codex 技能，不是本机独立客户端程序。如果你需要带网页界面的本机运行工具，请前往独立产品仓库 [WilliamSharks/Doc_extract](https://github.com/WilliamSharks/Doc_extract)。

## 安装与导入

任选以下一种方式即可完成安装：

### 方式一：直接将本仓库导入 Codex

1. 获取本独立仓库。
2. 将本仓库作为项目直接导入 Codex，即可在对话中调用 `$doc-extract`。

### 方式二：复制到个人技能目录

1. 在本仓库根目录运行以下命令，把 `.agents/skills/doc-extract/` 完整复制到 `~/.agents/skills/doc-extract/`：

```sh
mkdir -p "$HOME/.agents/skills/doc-extract"
cp -R .agents/skills/doc-extract/. "$HOME/.agents/skills/doc-extract/"
```

2. 确认技能入口文件 `~/.agents/skills/doc-extract/SKILL.md` 存在后，即可在 Codex 中使用。

## 在 Codex 中使用

1. 在 Codex 中附上源文档（Excel、Word 或 PDF），如有固定格式要求，可一并附上模板文件。
2. 用自然语言说明提取目标，例如：
   > 用 `$doc-extract` 从这三份合同提取合同号、含税金额和签订日期，按附表列序导出 Excel，缺项留空。
3. 助手会按技能步骤完成提取，并在结果中标明本次使用的引擎，以及未读到的文件或字段。

## 引擎选择与回退机制

- 本机已有官方引擎且你的模型配置已就绪时，技能会优先调用官方解析模块。
- 当未安装官方引擎或模型未就绪时，助手会按同一套提取步骤直接处理，并在回复中说明：「本次由助手使用已有模型直接处理文档，不是正在调用官方引擎。」

## 安全提醒

请将 API 密钥和访问令牌保留在本机配置中，不要直接发送到聊天窗口。

## 可选：联动本机产品仓库或程序

以下配置完全可选，不影响单独使用本技能：

- 如果你已经启动了本机安装程序，技能可通过本机端口 `8000` 联动使用。
- 如果本机产品源码放在其他目录，可以把你自己的 `demo/` 路径告知助手，或设置环境变量 `DOC_EXTRACT_DEMO`。
- 首次按需获取公开源码为可选项，仅获取 `v1.0.0` 的运行源码，依赖安装在用户缓存目录内。

## 开发者离线自测

开发者可在独立仓库根目录运行离线自测。用例仅使用假数据、内存 HTTP 服务和临时目录：

```sh
python3 -B -m unittest discover -s .agents/skills/doc-extract/tests -v
```
