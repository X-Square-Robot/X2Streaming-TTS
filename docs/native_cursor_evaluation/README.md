# Matched-lookahead evaluation of X2-NativeCursor

Two codec baselines were retrained for ten epochs with one 80 ms frame of right context. A separate ablation replaced the observer's acoustic convolution stack with a linear projection of two adjacent frames. Evaluation used 800 frozen development and 800 test utterances, one training seed, and the same audio and text schedules across methods. In incremental replay, each arriving prefix was expanded before newly committed labels were appended. Using the final sentence to construct the partial inventory would change labels or character positions at one or more observed updates in 222 of the 800 test utterances.

## Raw-character MAE against independent timestamps

Lower is better. The Mandarin subset uses unshifted MMS forced-alignment anchors. The English-word subset uses wav2vec 2.0 word anchors and measures cursor error in source characters. Each row uses shared anchors for the four observers.

| Text | Reference | Clock | NativeCursor | CodecCTC | Cross-attention | Two-frame projection |
|---|---|---|---:|---:|---:|---:|
| Complete | Mandarin, 599 | Original | 0.385 | 0.271 | 0.257 | 0.383 |
| Complete | Mandarin, 599 | Calibrated | 0.385 | 0.388 | 0.386 | 0.383 |
| Incremental | Mandarin, 599 | Original | 0.335 | 0.200 | 0.189 | 0.338 |
| Incremental | Mandarin, 599 | Calibrated | 0.335 | 0.338 | 0.340 | 0.338 |
| Incremental | English-word anchors, 158 | Original | 2.210 | 1.289 | 1.325 | 2.230 |
| Incremental | English-word anchors, 158 | Calibrated | 2.210 | 1.921 | 1.952 | 2.230 |

Each method's offset was chosen once on development data against Qwen forced alignment and held fixed on test. Offsets were 0 ms for NativeCursor and the projection, and +80 ms for both codec baselines. This offline clock adjustment does not measure deployment latency. On incremental Mandarin, the paired 95% bootstrap intervals for calibrated baseline MAE minus NativeCursor MAE were [−0.015, 0.023] characters for CodecCTC and [−0.011, 0.022] for cross-attention. These intervals cover test-utterance sampling variability. All experiments in this comparison used one training seed.

## Waveform tracking and coverage

The incremental waveform tracker's maximum measured acoustic lookahead was 75 ms. It decoded 784/800 development and 781/800 test items. The 19 test failures involved changes in romanization of previously committed text. On the 581 Mandarin test items with both predictions and independent reference anchors, MAE was 0.334 for NativeCursor and 2.468 for the waveform tracker on the original clock. After calibration the waveform MAE was 2.378; the paired difference was 2.043 characters (95% CI 1.884–2.201).

All 800 development items were also decoded individually. Serial and batched decoding agreed on success or failure for every item and on the acoustic input cutoff for all 250,648 comparable frames. Published character positions differed on 29 frames across five items, with a maximum difference of nine characters. Both runs selected the same +220 ms waveform offset, giving identical test metrics when applied to the same test predictions.

## Speaker adaptation, errors and text normalization

- **Held-out voices.** In each of three folds, adaptation used 30 texts from each of two voices; five additional texts per voice were reserved for development. Testing used the same 25 disjoint texts across the three held-out voices. Original → adapted observer MAE was 0.377 → 0.304 for Serena, 1.398 → 0.792 for Uncle Fu, and 0.606 → 0.397 for Vivian. The adapted CodecCTC baseline scored 0.690 on Uncle Fu.
- **Natural skips and repeats.** Of 7,064 stress recordings, 7,056 had scorable inputs. Among ASR-tagged skips with clean same-text controls (112 recordings, 58 texts), the cursor stopped short on 41.8% versus 13.7% of recordings, averaged per text. The paired difference was 28.1 percentage points (95% CI 16.8–39.3). For repeats (15 recordings, ten texts), the difference was 19 points (95% CI −4 to 46). These labels are automatic.
- **Controlled recovery.** Among 770 eligible utterances, following a forced six-label backward or forward displacement, 566 and 770 respectively recovered to within one reference label for three consecutive frames by the end. Following forward displacement, speech took a median 2.00 s to catch the published cursor.
- **Text commitment.** Eight normalization rules each passed ten curated variants. Across 31,482 source characters on 800 schedules, 26.0% waited for later text before commitment. Median wait was 0 ms, p95 was 232 ms, and the mean per utterance was 35.9 ms (95% CI 32.9–39.0).
- **Paired synthesis.** On ten curated texts with three seeds each, normalized ASR character error rate went from 4.86% with raw input to 0% with expanded input. Exact transcriptions went from 25/30 to 30/30 (text-clustered 95% CI for the gain 0–40 percentage points). These are automatic measurements on targeted cases; listener ratings are pending.
- **Template overlap.** Across 20,235 training-manifest entries and 800 test items there were no repeated IDs or normalized text strings. Replacing numeric runs with a placeholder identified 176 test items sharing a training template. On the 429 Mandarin items with independent anchors and no such match, calibrated incremental MAEs were 0.335, 0.338 and 0.345 for NativeCursor, CodecCTC and cross-attention.

[Machine-readable results](metrics.json) include calibration offsets, signed and tail errors, paired intervals, stress-group counts and coverage. Run `python3 check_table.py` in this directory to check the table against the exported metrics.
