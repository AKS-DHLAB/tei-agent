# TEI Agent

**The model proposes, the code verifies, the editor decides.**

TEI Agent turns plain text into TEI P5 (4.12.0, `tei_all`) with a large language model, under deterministic checks and editorial conventions that the researcher states in plain language. The LLM proposes markup block by block; code checks every proposal against the source text and the schema's attribute allow-lists and validates the assembled file; decisions that rest on editorial convention go back to the researcher through an agent and are recorded in the TEI header.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
Version 0.1.4 · Python package and single-file browser edition · [한국어 README](README.ko.md)

> This repository accompanies the paper *The Model Proposes, the Code Verifies, the Editor Decides: Dividing Roles in LLM-Assisted TEI Encoding with TEI Agent* (Haein Ji and Byungjun Kim, submitted to DH2027). All runs reported in the paper, and the scripts that produced and scored them, are in [`bench/results/2026-11-30-knote`](bench/results/2026-11-30-knote). See [Reproducing the evaluation](#reproducing-the-evaluation).

![The automatic first pass](docs/figures/pipeline.png)

## Quick start

**Browser edition (no installation).** Download [`dist/TEI_Agent.html`](dist/TEI_Agent.html) (about 2.5 MB) and open it in Chrome or Edge. Choose an AI service, enter your own API key (it is stored only in that browser), paste a text, and press *Analyse · start auto-tagging*. Validation against `tei_all` 4.12.0 runs in the browser (libxml2 compiled to WebAssembly). Do not open the file through a drive or mail preview.

**Python package (Python 3.10 or later).**

```sh
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ".[mcp]"
cp .env.example .env                 # then set DEEPSEEK_API_KEY=... in .env
tei-agent serve                      # web app at http://127.0.0.1:8765
```

Command line:

```sh
tei-agent tag novel.txt -o novel.xml --accept-recommended --repair   # batch
tei-agent tag novel.txt -o novel.xml --preset knote_conventions       # with the KNoTE conventions
tei-agent tag poem.txt -o poem.xml --genre poetry --interactive       # dialogue in the terminal
tei-agent validate file.xml                                           # tei_all 4.12.0 (RELAX NG)
tei-agent fix existing.xml -o fixed.xml                               # repair schema errors in existing TEI
```

## How it works

The automatic first pass has seven steps; white boxes in the figure are deterministic code, grey boxes LLM calls.

1. **Segmentation** (code): the text is divided into numbered blocks.
2. **Analysis** (LLM): genre, languages, and structure, which select one of ten genre profiles and the language rules.
3. **Entity registry** (LLM): persons, places, and organisations with `xml:id`s shared by all blocks.
4. **Tagging** (LLM): blocks of about 2,500 characters, four in parallel. Each prompt is assembled by code from four rule layers (TEI rules for 39 tags, rules for twelve languages, genre profile, project rules), two openly licensed exemplars, and the attributes that the 588 element definitions of `tei_all` allow.
5. **Verification** (code): markup is stripped and the text compared with the source, ignoring whitespace; attribute names are checked against the allow-lists. A failing block is returned once with the exact error; if it still fails, the previous markup is kept and the block is flagged.
6. **Recommendation** (LLM): further tags and header values, each with evidence.
7. **Assembly** (code): `teiHeader` and `standOff` are built by code, provenance is recorded in `respStmt`, `appInfo`, and `revisionDesc`, and the file is validated with RELAX NG.

In the **refinement loop**, the researcher instructs an agent in plain language ("Tag every reference to 'the captain' as rs and link it to General Tracy"). With 19 tools, the agent inspects the markup, records general instructions as project rules in `editorialDecl`, applies changes, and reports counts; every change passes steps 5 and 7 again and can be undone.

**Design principles**

- *The source is preserved.* Editorial content (`reg`, `corr`, `expan`, `ex`, `supplied`, `note`) is excluded from the comparison; `orig`, `sic`, and `abbr` are not, so a reading cannot be replaced by a correction.
- *Validity is checked, not requested.*
- *The model proposes but does not decide facts.* Header values and authority identifiers need support from Wikidata or the source, or are marked for verification.
- *Conventions belong to the project.* Project rules are stated in plain language, applied consistently, and recorded in the edition.

## Reproducing the evaluation

All runs used TEI Agent 0.1.4 and DeepSeek-V4.1-Flash (API model `deepseek-flash`, temperature 0.1, reasoning disabled) on 30 November 2026. Every output, report, and script is in [`bench/results/2026-11-30-knote`](bench/results/2026-11-30-knote); its own README describes each folder.

**Data.** Korean gold files are KNoTE stories 03, 08, 13, 15, 18, 22, 24, and 28 at commit `5508acc` of [AKS-DHLAB/KNoTE](https://github.com/AKS-DHLAB/KNoTE), saved as `ko-knote-NN.xml` (the manifests refer to them by these ids). The English (ELTeC, Tupper) and German (GerDraCor, Kleist) excerpts are fetched at pinned commits with `python scripts/fetch_bench.py en-eltec-tupper de-drama-kleist` (see `bench/manifest.json`).

**Conditions in the paper and where to find them**

| Paper | Condition | Script | Results |
|---|---|---|---|
| (1) | Prompt-only baseline | `baseline.py` (Korean short stories), `baseline_gen.py` (long stories, English, German) | `baseline_r1/`, `baseline_r2/`, `long/baseline_r1/`, `other/baseline_en/`, `other/baseline_de/` |
| (1b) | Baseline + post-hoc check + one whole-document retry | `retry.py` | `retry/` |
| (1c) | Block-and-check wrapper (no registry, rule layers, allow-lists, or recommendations) | `wrapper.py` | `wrapper/` |
| (2) | TEI Agent, general TEI rules | `scripts/eval_gold.py --no-presets --accept rs,measure,time` | `agent_neutral_r1/`, `agent_neutral_r2/`, `other/agent_r1/`, `other/agent_r2/` |
| (3) | TEI Agent, KNoTE conventions as project rules | `scripts/eval_gold.py --accept rs,measure,time` | `agent_preset_r1/`, `agent_preset_r2/`, `long/agent_preset_r1/` |
| (3−) | As (3), recommendations not accepted | `scripts/eval_gold.py` (no `--accept`) | `agent_preset_noaccept_r1/`, `agent_preset_noaccept_r2/` |
| 6.6 | Agent case study | `case.py` | `case/` |

**Tables in the paper and the analyses behind them**

| Paper | Script | Output |
|---|---|---|
| Table 2 (fidelity and validity) | run reports (`*_report.json`, `summary.json`) | in each run folder |
| Table 3 (accuracy) | `summ.py`, `v9stats.py`, `person_f1.py`, `speaker_agreement.py`, `wrapper_scores.py`, `step6.py`; intervals: `bootstrap.py`, `bootstrap_person.py` | `errors/*.json` |
| Table 4 (identifiers across blocks) | `ref_consistency.py` | `errors/ref_consistency.json` |
| Table 5 (disagreements) | `table3.py`, `analyse.py` | `errors/` |
| Diagnostics (re-requested blocks, wrapper on a long story) | `rerequest_reasons.py`, `sorrows_diag.py` | `errors/rerequest_reasons.json` |

To run TEI Agent on the KNoTE stories:

```sh
export TEI_AGENT_PROVIDER=deepseek DEEPSEEK_API_KEY=...
K=bench/results/2026-11-30-knote
python scripts/eval_gold.py --manifest $K/manifest.json --data path/to/knote-gold \
       --accept rs,measure,time --workers 3 --out runs/agent_preset_r1
```

The scripts in the results folder are kept exactly as they were run. They were executed from a working directory in which the gold files lay in `data/`, the run folders under `res/` and `res2/`, and the checkout at a fixed path (`REPO` at the top of each script); adjust these paths to rerun them. The complete set of runs costs a few US dollars at DeepSeek list prices. Model outputs vary between runs and sessions; the paper reports this variation.

## LLM providers

| Service | Python (`.env`) | Default model |
|---|---|---|
| DeepSeek (default) | `TEI_AGENT_PROVIDER=deepseek`, `DEEPSEEK_API_KEY` | `deepseek-flash` |
| ChatGPT (OpenAI) | `TEI_AGENT_PROVIDER=openai`, `OPENAI_API_KEY` | `gpt-6.1-terra` |
| Claude (Anthropic) | `TEI_AGENT_PROVIDER=anthropic`, `ANTHROPIC_API_KEY` (and `pip install anthropic`) | `claude-opus-5-5` |
| Gemini (Google) | `TEI_AGENT_PROVIDER=gemini`, `GEMINI_API_KEY` | `gemini-3.5-flash` |

In the browser edition the service and model are chosen on the start screen or under ⚙ Settings. **Only DeepSeek has been evaluated with real API calls**; the other connections were tested with simulated responses only. Because the checks run after generation, they do not depend on the provider, but model-independence is a design property, not yet an empirical result.

## Few-shot exemplars and licences

Exemplars are openly licensed TEI files (CC0 or CC BY): three KNoTE stories (Korean prose), ELTeC (English, French, German, Spanish novels), GerDraCor and RusDraCor (drama), EEBO-TCP (early modern English print), I.Sicily (EpiDoc), ParlaMint-GB (parliamentary speech), DISCO (Spanish sonnets), the Schnitzler letters (German correspondence), and the Kōi Genji monogatari text database (Japanese). Sources and licence checks are listed in [`docs/references.md`](docs/references.md) and [`NOTICE.md`](NOTICE.md). The bundled `tei_all` schema and xmllint-wasm keep their own licences.

## Limitations

- Code guarantees character-level fidelity and conformant attribute names, not correct markup. Datatypes are caught only by the final validation, and Schematron rules are not checked; validate deliverables once more with Jing or oXygen.
- The evaluation rests on eight Korean stories and two short English and German excerpts with structural gold only, with at most two runs per condition.
- Dense coreference markup (`rs`) has low recall in a single automatic pass; scoped, repeated instructions to the agent work better.
- Model-generated identifiers are not trusted: authority identifiers are added only through Wikidata lookup, and bibliographic values absent from the source are marked for verification.
- Whether the division of roles saves editorial time has not yet been measured; a user study is the next step.

## Citation

If you use TEI Agent, please cite the paper (citation to be updated after review) and the software:

```bibtex
@software{ji_kim_tei_agent_2026,
  author  = {Ji, Haein and Kim, Byungjun},
  title   = {TEI Agent},
  version = {0.1.4},
  year    = {2026},
  url     = {https://github.com/AKS-DHLAB/tei-agent},
  license = {MIT}
}
```

The Korean gold standard and exemplars come from KNoTE: Kim, G., Park, S., Ji, H., Lee, H., Lee, B., Jeong, C., & Kim, B. (2026). KNoTE: A TEI Encoded XML Dataset of Modern Korean Novels. *Journal of Open Humanities Data*, 12, 102. https://doi.org/10.5334/johd.590

## Authors and licence

Haein Ji and Byungjun Kim (The Academy of Korean Studies). Code under the [MIT License](LICENSE), © 2026. Third-party schema, software, and exemplar licences are listed in [`NOTICE.md`](NOTICE.md).

Generative AI: TEI Agent calls commercial LLMs to propose markup. The authors used Claude (Anthropic) to assist with implementing parts of the software and with running and summarising the evaluation scripts; the authors designed the study and checked the code and results.
