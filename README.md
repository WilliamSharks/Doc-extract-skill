# Intelligent document extraction skill

This skill has the workbench assistant extract fields or line items from Excel, Word, or PDF files, and it supports aggregating multiple documents, exporting, and filling an existing template. The goal is steadier delivery, and to make conflicts, corrections, and ambiguities visible instead of silently picking a value. When the source is clearly structured and the materials are complete, confirm the readable range and extract in one pass. Do not present an accuracy rate that has not been measured, and do not promise a specific duration.

## Import and invocation

### Codex

Open this repository in Codex, or copy the entire `.agents/skills/doc-extract/` directory to `~/.agents/skills/doc-extract/`. In the conversation, invoke it with `$doc-extract`, or describe the extraction task in natural language.

### DeepSeek Harness

Open this repository in DeepSeek Harness, and the skill can be discovered from the project-level `.agents/skills/doc-extract/`. You can also copy the same directory to `~/.agents/skills/doc-extract/` or `~/.dsh/skills/doc-extract/`. On Windows, the corresponding paths are `%USERPROFILE%\.agents\skills\doc-extract` or `%USERPROFILE%\.dsh\skills\doc-extract`. In the conversation, invoke it with `/doc-extract`, or describe the extraction task in natural language. The entry must be `…/doc-extract/SKILL.md`. Do not treat the repository root as the skill directory.

### Work Buddy

In Work Buddy, select the locally generated zip under 「技能 → 添加技能 → 上传技能」 (Skills → Add skill → Upload skill). After a release is published, you can also download `doc-extract-skill.zip` from the GitHub Release and import it. The entry inside the package is `doc-extract/SKILL.md`.

You can also copy `.agents/skills/doc-extract/` to the project directory `.codebuddy/skills/doc-extract/` or the user directory `~/.codebuddy/skills/doc-extract/` (on Windows, `%USERPROFILE%\.codebuddy\skills\doc-extract`). If the client uses `~/.workbuddy/skills/` or the project directory `/.workbuddy/skills/`, the directory the client actually uses takes precedence. After installation, use `/skills` to view it, invoke it with `/doc-extract`, or describe the extraction task in natural language.

## Pack and sync

Run the command from the repository root. The default output is `dist/doc-extract-skill.zip`. `--output` can name another file. `--sync DIR` can be repeated; each time, it replaces `DIR/doc-extract/` with the current skill and clears the old files in that directory. `--sync-codebuddy DIR` is a compatibility alias and can be used together with `--sync`.

**Bash**

```sh
bash scripts/pack_skill.sh
bash scripts/pack_skill.sh --output ./dist/doc-extract.zip
bash scripts/pack_skill.sh --sync-codebuddy "$HOME/.codebuddy/skills" --sync "$HOME/.agents/skills" --sync "$HOME/.dsh/skills"
```

**Windows Command Prompt (cmd)**

```bat
python scripts/pack_skill.py
python scripts/pack_skill.py --output "%USERPROFILE%\Downloads\doc-extract.zip"
python scripts/pack_skill.py --sync "%USERPROFILE%\.codebuddy\skills" --sync "%USERPROFILE%\.agents\skills" --sync "%USERPROFILE%\.dsh\skills"
```

If you use the Windows Python launcher, the default pack command is `py -3 scripts/pack_skill.py`, and the other arguments are written the same way.

## How to use

Attach Excel, Word, or PDF files in the conversation. If you have a template, attach it as well and state the fields, the column order, and the output format. When the materials are complete, the assistant completes the work continuously in the same invocation and delivers all at once. When the source is clearly structured, Step 1 only confirms that the file opens and which sheets or pages can be read, then the assistant goes straight into extraction. Do not read through all of the data at this step. The assistant may use the workbench's existing file-read, understanding, and file-write capabilities, including a direct structured parse when that is sufficient. A helper script in the workbench is allowed. It does not hook up an external extraction engine, and it does not require a script pipeline or extra output files (such as a sidecar JSON) unless you asked for them. It does not add an extra full read, a long step-by-step narration, or a whole-table recheck. Empty source values stay empty, and checking is done while extracting. A printed value together with a correction such as 「修正值」, or any other conflict or ambiguity, goes into 「待核」 (to be checked) and is not chosen silently. Before delivery, the self-check does not read through the source again, and it does not walk the output table or the whole result row by row again. If there is an output file, the assistant only spot-checks the row count and key cells, and the items already marked as conflicts. The delivery list uses four categories: 「已提取」 (extracted), 「留空」 (left blank), 「待核」 (to be checked), and 「未能读取」 (could not be read).

Keep keys and access tokens in your own local configuration. Do not send them to the chat window.

### Minimal usage example (fictional)

> Please extract the document number, the recipient, and the piece count from the attached file `样品签收单.pdf`. Return one row in that column order, and cite the source.

Assume page 1 can be read and the writing on page 2 is blurred. First confirm that page 1 opens and that page 2 cannot be made out, then deliver all at once in the agreed column order. Do not read through all of the data while confirming what can be read. If the page is clearly structured, extract directly after that check and do not read it through again.

| Document number | Recipient | Piece count |
| --- | --- | --- |
| 样-007 | | |

- **已提取** (extracted): the document number is `样-007`, from the header on page 1.
- **留空** (left blank): the recipient field on page 1 is empty.
- **待核** (to be checked): the piece-count field on page 1 is printed as "2", with "3" handwritten beside it. Which value to use still needs to be confirmed. A printed value with 「修正值」 beside it is handled the same way and is not chosen silently.
- **未能读取** (could not be read): page 2 is blurred and cannot be made out.

### Notes on filling a template

- Use the user's template or `{字段名}` placeholders directly. Keep the column names and the column order.
- If the source has no value, leave it blank. Do not infer a value to fill it in.
- If a printed value and a correction such as 「修正值」, or another conflict, are both present, list the field under 「待核」 (to be checked) and do not choose one silently.
- After filling, if there is an output file, only spot-check the row count and key cells and the items already marked as conflicts. Do not spot-check every position that should be filled, and do not review the whole table.
- When the assistant can only reply in the conversation, provide a table or JSON that can be copied, and tell the user explicitly: "No file was generated."
