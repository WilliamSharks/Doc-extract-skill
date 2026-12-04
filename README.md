# 文档智能提取 Codex 技能

把 Excel、Word 或 PDF 提取成字段或明细表，支持多份文档汇总、Word / Excel 导出和按现有模板回填。只要有 Codex 就能使用。已有官方引擎且用户模型就绪时，技能优先调用它。

将本独立仓库作为项目导入 Codex，或把 `.agents/skills/doc-extract/` 整个目录复制到 `~/.agents/skills/doc-extract/`。安装后的入口是 `~/.agents/skills/doc-extract/SKILL.md`。在仓库根目录，可用以下命令复制到个人技能目录。

```sh
mkdir -p "$HOME/.agents/skills/doc-extract"
cp -R .agents/skills/doc-extract/. "$HOME/.agents/skills/doc-extract/"
```

在 Codex 中附上源文档及可选模板，例如「用 `$doc-extract` 从这三份合同提取合同号、含税金额和签订日期，按附表列序导出 Excel，缺项留空」。助手会标明本次使用的引擎，并说明未读到的文件或字段。

如果产品源码放在其他位置，把用户自己的 `demo/` 路径交给助手，或设置 `DOC_EXTRACT_DEMO`。已启动的安装程序可通过本机端口 8000 使用。首次获取公开源码是可选项，仅取 `v1.0.0` 的运行源码，依赖装在用户缓存内。Python、产品仓库和安装程序都不是使用前提。密钥和令牌留在本机，不要发送到聊天窗口。

开发者可在独立仓库根目录运行离线自测。用例只使用假数据、内存 HTTP 服务和临时目录。

```sh
python3 -B -m unittest discover -s .agents/skills/doc-extract/tests -v
```
