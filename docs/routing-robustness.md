# Does a fine-tuned incident router follow the answer labels?

**Atlas technical report · December 2026**
[Questions and predictions](../results/robustness.jsonl) · [Scoring code](../evals/robustness_report.py) · [Study design](../evals/robustness.py)

## Abstract

An earlier 18-question holdout suggested that a LoRA adapter could improve Pythia-70M routing accuracy from 6/18 to 14/18. In a new balanced set of 1,440 synthetic questions, the adapter scored 435/1,440 against 480/1,440 for the frozen model. Across three cyclic assignments of the answer letters, neither model selected the same semantic route on all three presentations of any question. Fixed-label accuracy alone obscured a failure to use the supplied mapping.

## Task and controlled comparison

A router must decide whether a question requires documentation, metrics, or both. For example, asking when to page someone requires the written policy, asking how many requests succeeded requires measurements, and asking whether current readings warrant a page requires both.

The experiment crosses 12 manually specified question families with three intents, ten service names and four introductory frames. Each intent accounts for 480 questions. The new questions include exclusions, indirect requests and abbreviated phrasing. Four services occur in the 72 training examples. Six do not. The generator rejects literal training duplicates. Paraphrases can still overlap. The eight services beyond checkout and search are routing probes only. No services were queried.

For each example, the frozen and adapted models scored three next-token candidates with the same input format. The adapter came from the [existing training recipe](../tuning/generative.py). No weights were updated during evaluation. We rotated the meaning of A, B and C while keeping the question fixed, then mapped predictions back to intents before scoring. Each checkpoint made 4,320 decisions. Only the first mapping matched training.

## Results

| Meanings of A / B / C | Frozen correct | LoRA correct |
| --- | ---: | ---: |
| Documentation / metrics / both | 480 (33.33%) | 435 (30.21%) |
| Metrics / both / documentation | 480 (33.33%) | 439 (30.49%) |
| Both / documentation / metrics | 481 (33.40%) | 449 (31.18%) |

An always-first-choice rule scores exactly 33.33% on every mapping. The frozen model picked A on 4,318 of 4,320 trials. Under the training mapping, LoRA picked A only 45 times, B 891 times and C 504 times. Its recall was 45/480 for documentation, 259/480 for metrics and 131/480 for mixed questions. The adapter changed the model's preferred letters without demonstrating reliable instruction following.

### Uncertainty and sensitivity

The paired difference under the original mapping was −3.13 percentage points. Many examples share syntax. To avoid treating each paraphrase as independent, we resampled the 12 question families with replacement 10,000 times, retaining all 120 examples per selected family. The central 95% bootstrap range was −10.83 to +4.31 points. The range includes zero. The data do not establish that this adapter is generally worse. Removing a family or changing the phrasing mix could change the result.

Across the three assignments, a semantically stable router should pick three different letters that decode to one intent. Both checkpoints achieved 0/1,440 stable answers. That result concerns sensitivity to the prompt format. It does not measure the quality of generated incident reports.

## Implications and limits

Keep route validation and explicit tool policies in the execution path. Before promoting a learned router, compare against a lexical baseline and evaluate alternate mappings on independently written, anonymized questions. The current study uses one adapter, one small model, synthetic labels and three of six possible permutations. It does not estimate accuracy on actual outages. This is a project technical report without external peer review.

## Reproduction

From the repository root, prepare the local Pythia checkpoint and causal adapter as in the [earlier study](study.md). The second command works without model weights.

```sh
.venv/bin/python -m evals.robustness
.venv/bin/python -m evals.robustness_report
```

The JSONL labels 0, 1 and 2 mean documentation, metrics and both. Each prediction array contains decoded labels in table order. The [saved summary](../results/robustness-summary.json) includes letter counts and per-family paired differences.
