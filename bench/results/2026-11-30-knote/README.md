# KNoTE runs for the DH2027 paper (30 November 2026)

Model: DeepSeek-V4.1-Flash (`deepseek-flash`, temperature 0.1, thinking off). TEI Agent 0.1.4.
Gold: KNoTE commit 5508acce (stories 03, 13, 15, 18, 22, 28; fetch from https://github.com/AKS-DHLAB/KNoTE into `data/ko-knote-NN.xml`).

- `baseline_r1`, `baseline_r2`: prompt-only baseline (`baseline.py`): one call per story, detailed instructions, the `knote_conventions` preset and one KNoTE exemplar, no code-side checks.
- `agent_neutral_r1/r2`: `scripts/eval_gold.py --no-presets --accept rs,measure,time`
- `agent_preset_r1/r2`: `scripts/eval_gold.py --accept rs,measure,time` (manifest presets: `knote_conventions`)
- `summ.py` → Table 2; `table3.py agent_preset_r1` → Table 3 (automatic classification of disagreements).

Development stories: 03, 15, 28 (rules developed on them), 13, 18 (inspected later). Held out: 22.

## Added later the same day
- `long/`: held-out long stories 24 (*Salt*) and 08 (*The Sorrows of the Weak*); `baseline_r1` (`baseline_gen.py`, KNoTE conventions, exemplar knote-dongbaek) and `agent_preset_r1`.
- `other/`: English (ELTeC Tupper) and German (GerDraCor Kleist), first 6,000 characters (`manifest_other.json`); `baseline_en/`, `baseline_de/` (exemplars eltec-eng-trollope, gerdracor-emilia) and `agent_r1/r2` (general rules).
- `case/`: agent case study on story 22 (`case.py`): first pass with project rules, then one instruction to the agent.
- `manual_sample.csv`: 100 randomly sampled disagreements (seed 7) for manual classification.

- `retry/`: baseline + post-hoc check + one whole-document retry (`retry.py`), reusing the baseline outputs as first attempts.

## Error classification (Table 4)

`errors/` holds the automatic classification of gold elements without an exact match (`table3.py RUN_DIR`), for TEI Agent with project rules (run 1) and the prompt-only baseline (runs 1 and 2). Baseline bodies were extracted from `baseline_r*/{id}_raw.txt` into `errors/bl_pred_r*/{id}_pred.xml` (all twelve were well-formed).

The three fidelity failures that the whole-document retry did not repair (ko-knote-15 run 1, ko-knote-18 runs 1 and 2) are all places where the source's quotation marks are unbalanced (a speech with no closing mark; a closing mark whose opening is in the preceding paragraph); the model added or dropped a mark to balance them.

Cost at list price (short Korean stories, per story): baseline US$0.0112, baseline + one retry US$0.0188, TEI Agent with project rules US$0.0537.

## Extra statistics (`v9stats.py` → `errors/extra_stats.json`)

Three-decimal exact entity F1 and a lenient F1 (same element name, any overlap, one-to-one) per condition and run; editorial content (note, supplied, reg, corr, ex, expan, gloss, rt) inside the body of every prediction (none in any of the 30 TEI Agent runs; the English and German runs were checked separately); mean seconds per short story (baseline about 38 s, TEI Agent about 60 s); speaker agreement counts. `who_err.py` lists speaker mismatches; the drop with project rules is concentrated in the two first-person stories (ko-knote-13, ko-knote-22).

## Person-reference F1 and speaker agreement

`person_f1.py` → `errors/person_f1.json`: exact entity F1 with persName and rs counted as one label ("merged") and as separate labels, plus F1 for person references alone, per condition and run (Table 3, Section 6.4). `speaker_agreement.py` → `errors/speaker_agreement.json`: speaker agreement for all conditions with `eval_gold.who_accuracy`; for the baseline the registry is read from the baseline's own listPerson (Table 3).

## Bootstrap intervals (`bootstrap.py`, `bootstrap_person.py`)

Paired paragraph-level bootstrap (5,000 resamples) of the F1 difference between TEI Agent with project rules and the baseline, both runs pooled for short stories, one run for long texts; spans are assigned to the gold paragraph in which they start. `errors/bootstrap.json` covers entity F1 (labels separate and merged), `errors/bootstrap_person.json` person references (persName and rs as one label). The intervals reflect sampling of paragraphs, not variation between runs. Cost note: TEI Agent used about 15 times the input tokens of the baseline but only about 3.2 times the output tokens, which dominate the price; its cached share of input (47%) is lower than the baseline's (58%). The run logs do not record why a block was re-requested (source check or attributes).

## Ablations added after review (same day, same model and settings)

- `wrapper/` (`wrapper.py`): lightweight block-and-check wrapper (condition 1c). The baseline's prompt and single exemplar,
  sent per block of about 2,500 characters; each answer is checked against the source and a failing block is re-requested
  once with the exact difference; a block that still fails keeps unmarked text. No registry, rule layers, allow-lists or
  recommendations; the header is built by code. Each report records the first-attempt fidelity per block
  (`first_attempt_changed_text`), which separates the effect of the smaller unit from that of the check. 18 runs
  (6 short Korean x2, 2 long x1, English x2, German x2): source kept 18/18, valid 9/18; a block was altered on the first
  attempt in 9/18 runs. Scores: `errors/wrapper_scores.json`.
- `agent_preset_noaccept_r1/r2`: TEI Agent with project rules, step-6 recommendations not accepted (condition 3-),
  `scripts/eval_gold.py --manifest manifest.json` without `--accept`. Scores: `errors/step6.json` (`step6.py`).
  These two runs re-requested 168 and 87 of 540 blocks (vs 0 in the morning runs of the same configuration) and kept one
  block per run without markup; the source was kept in all runs. An earlier pair started while the wrapper was running
  concurrently (`agent_preset_noaccept_under_load/`) shows similar re-request rates and, in one run, 36 blocks left
  untagged because the model returned no output; it is not used in the paper.
- `ref_consistency.py` -> `errors/ref_consistency.json`: consistency of person identifiers (@ref). Mentions are
  persName/rs with @ref matched to gold by exact span; for every pair we ask whether gold and prediction agree on
  same/different person (pairwise precision, recall, F1), overall and by distance (< 2,500 and > 5,000 characters).
- `case/`: agent case-study reports, including tool sequence (`actions`) and the agent's reply, in which it reports
  over-application (우리, 우리들, 그) and a datatype error left from the first pass.

## Diagnostics added after the second review

- `rerequest_reasons.py` -> `errors/rerequest_reasons.json`: TEI Agent with project rules (as in 3-) rerun on three
  stories (ko-knote-03, -15, -28) with the code-side block check logged. First answers failed the check in 0, 24 and 11
  blocks (35 in all): 33 because the XML was not well-formed (an element left unclosed) and 2 because the source text was
  altered (a dropped character, an added quotation mark). The status `repaired` in the run reports counts blocks whose
  final markup came from the repair round; since the model returns the whole chunk when repairing, it exceeds the
  number of blocks that failed.
- `sorrows_diag.py`: per-element scores on ko-knote-08 for baseline, wrapper and TEI Agent. The wrapper tagged 350
  mentions that the gold marks as persName as rs (e.g. 엘리자베트 82, 남작 119), against 21 for the baseline.
- Agent case (`case/ko-knote-22_r2.json`): the gold tags only 나 as persName for the narrator (45) and 내 (7) and 나 (8)
  as rs, so the instruction used in the case did not match the gold exactly; of 36 persName added in run 2, 9 match the
  gold (precision x count before/after: 0.722 x 36 = 26, 0.486 x 72 = 35).
