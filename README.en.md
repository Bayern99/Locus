# Locus

[简体中文](README.md) | English

Locus is a local tool for close reading. It keeps notes and reading progress separate for each edition of a book or paper. You can follow a question across chapters and return to the original page to check a quotation.

The repository includes one agent skill, `locus`, for reading, resuming earlier work, and writing. You can also use the command line to search PDFs by page, check quotations, save evidence, and export Markdown with endnotes or a self-contained HTML file with images.

## Requirements

Locus requires **Python 3.9 or later**. With just the standard library, you can search existing reading archives, check quotations against them, export Markdown, and save drafts with their evidence.

| Task | Additional requirement |
| --- | --- |
| Extract text from PDFs or check quotations against PDF pages | `pdftotext` from [Poppler](https://formulae.brew.sh/formula/poppler) |
| Render a PDF page as a PNG | `pdftoppm` from Poppler |
| Export or verify offline HTML | [Pandoc](https://formulae.brew.sh/formula/pandoc) with `--sandbox` support |
| Comment on a passage, reply, and revise the article | An agent connected to Magpie Artifacts |

### macOS

You can use the `python3` already on your Mac if it meets the version requirement. On a Mac Studio, we used Python 3.9.6 from [Apple's developer tools](https://docs.python.org/3/using/mac.html) to search archives, check quotations, export Markdown, and save drafts.

```sh
python3 --version
```

If `python3` is missing or older than 3.9, use the [Python installer for macOS](https://www.python.org/downloads/macos/). With Homebrew, install the tools you need for PDF or HTML support.

```sh
brew install poppler
brew install pandoc
```

## Installation

Clone the full repository and run `locus.py` from its root directory.

```sh
git clone https://github.com/Bayern99/Locus.git
cd Locus
python3 locus.py --version
```

In Codex, open the repository and start a new session. Type `$locus` followed by your request. If your agent does not discover the skill automatically, ask it to read [SKILL.md](.agents/skills/locus/SKILL.md). The skill depends on `locus.py`, the `engine/` directory, and the reference files in this repository.

The skill guides and most command-line messages are in Chinese. The examples below preserve the filenames that Locus expects.

## Connect a research project

By default, Locus looks for PDFs in `research/` and reading archives in `deep-reading/` under your project directory. For a project with PDFs alone, create just `research/`. Replace the example path with the path to your project root.

```sh
python3 locus.py link "/path/to/my-project"
python3 locus.py projects
python3 locus.py k-index
```

`link` saves the path locally. Linking the same directory twice creates just one entry. `projects` lists the connected directories. `k-index` lists the works and their identifiers, called `slug` in the output.

If you store files elsewhere, set `sources` for original documents and `readings` for reading archives in `locus.local.json`. See the [example configuration](locus.example.json).

Each new reading archive contains a single notebook in `notes.md`, a checked transcription in `source.md`, and a progress record in `checkpoint.json`. Replace `BOOK_ID` with the archive identifier from `k-index` to see the next section (`next`) and open questions (`rollingState`) recorded at the last checkpoint. See [Close reading](.agents/skills/locus/references/reading.md).

```sh
python3 locus.py k-read BOOK_ID
python3 locus.py k-read BOOK_ID --query "keyword"
python3 locus.py k-read BOOK_ID --ref REF
```

Replace `REF` with the full `ref` value from a search result to return to that passage. This also works for PDF pages.

## Extract and check PDF text

Locus uses `pdftotext` to read the text layer of a PDF. Replace `PDF_ID` with the PDF's `slug` from `k-index`. The `--page` option counts pages from the start of the file, including the cover. Use `--printed` to locate a page by its estimated printed number.

```sh
python3 locus.py k-read PDF_ID --query "keyword"
python3 locus.py k-read PDF_ID --page 8 --image
python3 locus.py k-read PDF_ID --page 8 --raw
```

If text from two columns runs together, `--raw` reads the text in the order it appears in the PDF's content stream. The `--image` option returns the local path to a page image so you can check column order, footnotes, and tables.

For scans, complex tables, or papers with many equations, we recommend [MinerU](https://github.com/opendatalab/MinerU) for local text and layout recognition. Run it separately. The [MinerU installation guide](https://opendatalab.github.io/MinerU/quick_start/) recommends a dedicated Python 3.12 virtual environment.

To use the extracted text in a reading archive, keep the original PDF page breaks. Check tables, equations, and quotations against the page images. Save the checked text in `source.md`. Start each page with a marker on its own line, such as `<!-- pdf-page: 8 -->`.

When citing the transcription, use the `ref` returned by the reading archive. If you cite the PDF by its own identifier, Locus checks the PDF's text layer.

## Check, export, and save a draft

When searching a reading archive, `k-read` labels original text as `source` and notes as `note`. Write the draft in Markdown. Place the original text's `ref` in the brackets shown below, immediately after the quotation. This example points to page 8 of a PDF.

```text
〔s1a2b3c4d5e:p8〕
```

`k-verify` checks that the reference resolves and compares quoted text with the cited material. If a paraphrase includes a number missing from the cited material, Locus can warn you and still save the draft. Read the surrounding passage to judge whether the source supports the claim.

Replace `RUN` with the directory containing your draft. For `k-run check --require edition`, keep the filenames shown here. The source draft is `70-核证版.md`. Locus generates the reading copy `71-阅读版.md`, its endnote map `71-阅读版.notes.json`, and `index.html`.

```sh
python3 locus.py k-verify RUN/70-核证版.md --brief
python3 locus.py k-unslop RUN/70-核证版.md
python3 locus.py k-export RUN/70-核证版.md --out RUN/71-阅读版.md --html RUN/index.html
python3 locus.py k-run check RUN --require edition
python3 locus.py k-save RUN/70-核证版.md --name paper
```

Without Pandoc, omit `--html RUN/index.html` and run `python3 locus.py k-run check RUN` to check the drafts and endnote map. The `--require edition` option requires the HTML file too. The offline HTML file includes images and endnotes. Readers can enlarge a figure, check a source, and return to the sentence they were reading.

`k-save` stores the draft and a snapshot of its evidence in `palace/personal/saves/` inside the Locus directory. Before moving or deleting the repository, back up that directory and `locus.local.json`, which records your project paths. Original documents, reading archives, and exports stay in your research project. Locus can rebuild the indexes and page images in `.cache/`.

[Commands and verification](.agents/skills/locus/references/kernel.md) · [Writing and review](.agents/skills/locus/references/workflow.md) · [Changelog](CHANGELOG.md)

## Tests

```sh
python3 -m unittest discover -s tests -p "test_*.py"
```

Install both Poppler and Pandoc to run the full suite. The test runner skips cases that depend on a missing tool.

<details>
<summary>Verify a full writing workflow or a Magpie revision</summary>

By default, `k-run check` checks only the stages present. Use `--require workflow` to check the full writing workflow. If an older comparison lacks fingerprints for both drafts, rerun `k-diff` on the current base and narrative drafts. Use the line numbers in `reviewLines` to check figures against the original pages.

```sh
python3 locus.py k-run check RUN --require workflow
```

To check a resolved Magpie comment attached to a page element, the local `magpie mcp artifacts` command must be available. The read-only script compares consecutive versions and checks that the expected text appears at the original location. Set `--width` to the window width used when the reader left the comment.

```sh
python3 tests/eval_magpie.py ARTIFACT_ID THREAD_ID OLD_DIR NEW_DIR --expect 'expected new text'
```

</details>
