# Resume Pipeline

Edit my resume in Word, run one command, and my website updates itself.

`resume-pipeline publish` has Microsoft Word export the PDF, so it is identical to Word's own Save as PDF. It checks the PDF and pushes the Word file and the PDF to a private repo. A GitHub Action there reads the Word file into JSON, checks the PDF again, and commits the PDF and the JSON to [adammichaelspaulding.com](https://github.com/spauldia/adammichaelspaulding.com), which redeploys. The Word file never leaves the private repo.

```
Your laptop (macOS or Windows, with Word)
  resume-pipeline publish Adam_Spaulding_Resume.docx
    1. Read the Word file (stops if the layout is broken)
    2. Word exports the PDF
    3. Check: 1 page, and every line of the resume is in the PDF
    4. git push both files to the private resume repo
                 │
                 ▼
Private repo spauldia/resume: GitHub Actions, using this repo's action
    5. Read the Word file into resume.json, run the same checks
    6. Skip if the site already has this version
    7. Commit the PDF and resume.json to the site's main branch
                 │
                 ▼
adammichaelspaulding.com: the /resume page and the Download PDF button update together
```

A failed check publishes nothing. GitHub emails you when a run fails.

## Layout

| Path | What it holds |
|---|---|
| `pipeline/resume_pipeline/` | The command: Word, git and GitHub clients; the Word parser; PDF checks; the two publish steps |
| `pipeline/tests/` | Unit tests. `fixtures/sample.docx` is a made-up resume in the real layout, and `sample.pdf` is Word's export of it |
| `action.yml` | The GitHub Action the private resume repo runs |
| `examples/resume-repo/` | The private repo's workflow |

## Install the command

You'll need uv, git, and Microsoft Word.

```bash
uv tool install "git+https://github.com/spauldia/resume-pipeline#subdirectory=pipeline"
resume-pipeline publish path/to/Adam_Spaulding_Resume.docx
```

`resume-pipeline parse path/to/file.docx` prints the JSON the website would get, without publishing anything.

## Development

Run from `pipeline/`:

```bash
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
```
