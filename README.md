# Document extraction with `doc-extract`

Extract fields and line items from Excel, Word, and PDF files in the workbench. You can combine multiple documents, export the results, or fill an existing template. The skill works with Chinese and other source languages. It cites the source of each value, leaves missing values blank, and flags corrections, conflicts, and ambiguities for review. It makes no promises about unmeasured accuracy or completion time.

## Import and invocation

### Codex

Open this repository in Codex, or copy the entire `.agents/skills/doc-extract/` directory to `~/.agents/skills/doc-extract/`. In chat, use `$doc-extract` or describe the extraction task in natural language.

### DeepSeek Harness

Open this repository in DeepSeek Harness to discover the project skill in `.agents/skills/doc-extract/`. For a user installation, copy the same directory to `~/.agents/skills/doc-extract/` or `~/.dsh/skills/doc-extract/`. On Windows, use `%USERPROFILE%\.agents\skills\doc-extract` or `%USERPROFILE%\.dsh\skills\doc-extract`.

In chat, use `/doc-extract` or describe the extraction task in natural language. For manual installation, select the `doc-extract/` directory containing `SKILL.md`. Do not install the repository root as a skill. The entry must be `doc-extract/SKILL.md`.

### Work Buddy

Choose **Skills → Add skill → Upload skill** and select the ZIP file you built locally. If a GitHub Release is available, you can also import its `doc-extract-skill.zip`. The entry inside the archive is `doc-extract/SKILL.md`.

For a manual installation, copy `.agents/skills/doc-extract/` to the project's `.codebuddy/skills/doc-extract/` or to `~/.codebuddy/skills/doc-extract/` for your user account. On Windows, the user directory is `%USERPROFILE%\.codebuddy\skills\doc-extract`. If your client uses `~/.workbuddy/skills/` or the project's `.workbuddy/skills/`, place the `doc-extract/` directory there instead.

Use `/skills` to check the installation. Invoke the skill with `/doc-extract` or describe the extraction task in natural language.

## Pack and sync

Run the commands from the repository root. The default output is `dist/doc-extract-skill.zip`. Use `--output` to choose another path.

You can repeat `--sync DIR` to update several installations. **Each sync replaces `DIR/doc-extract/` and removes old files in that directory.** The compatibility alias `--sync-codebuddy DIR` also works alongside `--sync`.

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

Attach the source files and specify the fields, column order, or template. Include the template if you want it filled, and name the desired output format. With complete materials, the assistant works continuously in the same invocation and delivers all at once. It does not pause for approval between steps.

In step 1, the assistant only confirms that the file opens and which sheets or pages can be read. Do not read through all of the data at this step. If the structure is clear, the assistant goes straight into extraction. For scans or irregular layouts, it reads the entire relevant range during extraction.

The assistant uses the workbench's existing tools to read, interpret, and write files. It uses a direct structured parse when the layout allows it. A temporary helper script in the workbench is optional. The skill does not connect to an external extraction engine or require a script pipeline. Extra files such as a sidecar JSON file are created only on request.

Source checking is done while extracting. Each value has a page, paragraph, or sheet and row reference. Missing values stay blank. If a printed value appears beside a correction such as the Chinese label `修正值` ("corrected value"), the assistant records both values under **To be checked** and never silently chooses a value. The same rule applies to other conflicts and ambiguities.

Before delivery, the assistant does not reread the source or go back through the output row by row. For an output file, it only spot-checks the row count and key cells, along with any conflicts already flagged. The delivery checklist always includes **Extracted**, **Left blank**, **To be checked**, and **Could not be read**.

Keep keys and access tokens in your local configuration. Never send them in chat. The skill does not read or use external product tokens.

### Minimal usage example (fictional)

> Extract the document number, recipient, and piece count from `SampleReceipt.pdf`. Return one row in that column order and cite the source.

Page 1 is readable and clearly structured. Page 2 is too blurry to read. Confirm that scope briefly, then extract directly from page 1 and deliver the row and checklist together. Skip any separate read-through.

| Document number | Recipient | Piece count |
| --- | --- | --- |
| S-007 | | |

- **Extracted** — The header on page 1 gives the document number as `S-007`.
- **Left blank** — The recipient field on page 1 is empty.
- **To be checked** — The piece count on page 1 shows a printed `2` and a handwritten `3`. Confirm which count applies. Leave the cell blank until confirmed. Treat a value marked as a correction the same way.
- **Could not be read** — The writing on page 2 is too blurry to decipher.

### Notes on filling a template

- Use the supplied template or `{field_name}` placeholders. Preserve column names and order.
- Read the source before filling any field. Leave missing values blank and never infer a replacement.
- If a correction appears alongside a printed value or any values conflict, list all alternatives under **To be checked**. Never silently choose a value.
- For an output file, only spot-check the row count, key cells, and conflicts already flagged. Do not check every target field or review the whole table.
- If only chat is available, provide a copyable table or JSON and say "No file was generated."
