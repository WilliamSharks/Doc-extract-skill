---
name: doc-extract
description: 从 Excel、Word、PDF 提取结构化字段和明细，批量解析文档，按模板回填并导出 Word 或 Excel。优先使用本机可运行的文档智能提取官方引擎，仅有助手、没有官方引擎时可由助手直接处理。
---

# 文档智能提取

在 Codex 或 DeepSeek Harness 中打开本仓库，或将 `.agents/skills/doc-extract/` 复制到 `~/.agents/skills/doc-extract/`。Codex 用 `$doc-extract` 调用。DeepSeek Harness 也会发现 `~/.dsh/skills/doc-extract/`，用 `/doc-extract` 调用。

在 Work Buddy 的「技能 → 添加技能 → 上传技能」中导入本仓库打包脚本生成的 zip，或将同一技能目录复制到项目 `.codebuddy/skills/doc-extract/` 或用户 `~/.codebuddy/skills/doc-extract/`，用 `/doc-extract` 调用。三个客户端均可用自然语言描述提取任务，导入无需预装 Python、`Doc_extract` 源码或「文档智能提取」安装程序。

先确认可读取的源文件、提取要求、可选模板和要交付的文件格式。Excel 明细通常逐行输出，单份合同等通常按字段输出。用户已给出字段或模板时直接采用。向用户交付时说明实际使用的模式。

**按以下顺位选择可用引擎。** 所有路径都使用用户已有的模型或模型配置。不得向用户索要密钥或令牌到聊天窗口，不要回显环境变量、配置文件、令牌文件、鉴权头或原始错误响应。

1. **本地官方源码。** 优先用用户已有的 `demo/main.py` 和 `demo/backend/`。助手可指定 `--demo` 或 `DOC_EXTRACT_DEMO`，也会检查当前项目和常见的相邻 `Doc_extract` 目录。用对应虚拟环境或已有依赖的 Python 启动 `uvicorn main:app`，仅绑定 `127.0.0.1`，让系统分配端口。辅助脚本管理进程并在结束时关闭。临时令牌只放在子进程环境。源码运行产生的业务文件位于用户选择的产品根。不要把仅供审查、或含本地密钥与业务库的工作副本当作运行根来启动或导入。
2. **固定版本官方缓存。** 优先复用已准备好的 `v1.0.0` 缓存。允许首次获取时使用 `--fetch`，从公开仓库 `WilliamSharks/Doc_extract` 的固定 tag 读取目录，仅下载 `demo/main.py`、`demo/requirements.txt` 和 `demo/backend/` 下的 Python 源码。依赖安装到该版本缓存的 `.venv`。Linux/macOS 缓存位于 `${XDG_CACHE_HOME:-$HOME/.cache}/doc-extract/v1.0.0/`，Windows 位于 `%LOCALAPPDATA%\doc-extract\cache\v1.0.0\`。安装包、runtime、数据库、密钥和本地模型配置均不属于下载内容。网络或依赖不可用时继续下一顺位。
3. **本机已启动的官方程序。** 探测 `http://127.0.0.1:8000/health`，要求 `status=healthy` 和 `module=unified`，再在内存中使用 Bearer 令牌查 `GET /llm/config/status` 的 `model_ready`。令牌依次取自 `A23_API_TOKEN`、`--program-dir` 指定的程序根或其产品子目录内已有的 `.a23_token`，以及 Windows 默认程序目录 `%LOCALAPPDATA%\Programs\文档智能提取` 下已有的令牌。其他平台跳过 Windows 默认目录。只复用已在运行的服务。缺少 PATH 上的 Python 时也检查已有产品 venv；如只有安装程序，使用本机具有文件上传能力的 HTTP 客户端按下面的协议调用。
4. **助手直接处理。** 前三项均无可用官方引擎，或它们均缺少可用用户模型配置时，使用当前助手已有模型。只有助手、没有 Python / 产品源码 / 安装程序时直接执行此项。必须明确告知用户「本次由助手使用已有模型直接处理文档，不是正在调用官方引擎。」继续完成下列抽取步骤。收到 `mode=assistant` 只是交回助手的信号，文档尚待处理。

**运行官方流程。** 在技能目录下使用 `python3 -B scripts/doc_extract.py`（Windows 也可用 `py -3`），或使用 `sh scripts/run.sh`。辅助脚本使用 Python 3.10 及以上的标准库。`--probe` 只查服务和模型状态。正式提交时只运行一次，可直接传多份文件，省去单独探测。

```sh
sh scripts/run.sh --requirement '提取合同号、含税金额和签订日期' \
  --template "$HOME/Documents/列表.xlsx" --export "$HOME/Documents/合同汇总.xlsx" \
  "$HOME/Documents/合同甲.pdf" "$HOME/Documents/合同乙.docx"
```

`--template` 控制字段与解析模板，`--export` 生成标准台账。需要沿用原模板版式时同时加 `--fill-template`，指定与模板同扩展名的新文件。PDF 可用于解析模板，回填使用 DOCX 或 XLSX。具体模板不受产品支持时，保留已解析结果，说明是哪一步未完成。`mode=official` 表示选中了官方路径；只有出现成功的任务结果或实际导出文件才能宣称完成。解析错误、取消、超时或导出错误须如实报告，保留可用结果和任务编号，不要重新提交到其他引擎。

**官方 HTTP 协议。** 没有 Python 时，`mode=native_http` 提示用现有 PowerShell、Node 或等效本机客户端继续第三顺位。将鉴权头保存在进程内，停用代理、重定向、详细日志和命令回显，仅访问同一回环地址。没有脚本工具也可按第四顺位处理。官方可用且 `model_ready=true` 时必须用官方流水线。

1. 对每份源文档分别 `POST /upload`，multipart 文件字段名为 `file`，保存各自的 `task_id`。无论单份还是批量，必须先上传。
2. 单份用 `POST /llm/parse`，表单传 `task_id`、`user_requirement` 及可选文件 `template_file`。批量用 `POST /llm/parse/batch`，用重复的 `files` 文件字段提交原文，附相同要求和可选模板。保留 `uploads` 中的逐份上传回执；查询和导出使用批量接口新返回的 `tasks[].task_id`。使用服务器已有模型配置。
3. 按任务 `GET /task/{task_id}/result`，等待 `processing` 完成，取 `parsed` 或 `completed` 的 `fields` 或 `rows`。按任务记录错误和超时。上传回执和纯文本都不足以构成结构化解析结果。
4. 要求导出时用 `GET /export/docx` 或 `GET /export/xlsx`；单份传 `task_id`，批量用相应 `/batch` 路径及逗号分隔的 `task_ids`。原版式回填另走 `POST /autofill` 或 `/autofill/batch`，传相同任务编号字段和 `template_file`，从同一服务的 `/download/{文件名}` 取回填文件。打开或校验导出件后再交付。

**第四顺位的抽取步骤**

1. 逐文件确认可读范围。Excel 读取相关工作表、表头、单位及全部数据行；Word 按正文和表格的阅读顺序读取；PDF 逐页读取文字和表格，扫描页在已有识别能力下核读。加密、缺页、扫描不清或附件无法打开时，说清具体文件、页或所缺的可读材料。
2. 从要求和模板确定列名、列序、字段类型、单位、必填项与 `{字段名}` 占位符。区分单值字段与多行明细，复合表头保留层级，不用汇总值替代明细。
3. 逐页、逐表或逐记录匹配原文与字段。同义列仅在含义明确时映射。保留编号前导零、金额单位和原值；只有日期、单位或格式可确定时才规范化。保留能够定位的页码、段落或「表名＋行号」，原文缺失的值留空，歧义和冲突列为待核项。不得编造识别结果。
4. 单份按 `fields` 或按 `columns`、`rows` 组织结果。批量先逐份提取，保留文件归属，再按模板列序合并。核对源文件数、明细行数、关键字段和可验证的小计；只有用户要求或证据明确时才合并重复项。
5. 要求导出时在可用的文件工具中复制模板、填入已核对数据，保留原文件与目标列序，打开成品核对行数和关键单元格。只有对话能力时，交付可复制的表格或 JSON，并明确实际文件的生成状态。无法读取文档时指出缺少的源文件或可读页面，仅提交已经核实的内容。
