# X2-NativeCursor: worked example and pseudocode

This note traces one input through text normalization, local matching and cursor
publication, and then states the training and inference procedures of the observer. It
describes the Qwen3-TTS configuration evaluated in the paper: one native frame is 80 ms,
the observer sees one future frame, and the offset set is K = {−2, …, +4}. For the
method overview see [native_cursor.md](native_cursor.md); for results see
[native_cursor_evaluation](native_cursor_evaluation/README.md).

## Notation

| Symbol | Meaning |
| --- | --- |
| `t` | Native-frame index (80 ms per frame). |
| `u` | Spoken-label index, starting at 1. Index 0 is a beginning-of-sequence state. |
| `z[u]`, `[a[u], b[u])` | Spoken label and the original-text span that owns it (zero-based, half-open). A label is one Mandarin syllable of the normalized reading or one English letter. |
| `M[t]` | Number of labels TNPlan has committed when frame `t` is processed. |
| `h[t]` | Native-token feature of frame `t`; it uses frame `t+1` as lookahead. |
| `mu[t]` | Internal position. Real-valued; it may decrease. |
| `c[t]` | Furthest label reached, `max(c[t-1], floor(mu[t]))`. |
| `r[t]` | Published cursor: the largest `b[u]` among labels `1..c[t]`. It never decreases. |

Frame indices (`t`) count speech; label indices (`u`) count text. `mu` is the revisable
estimate, and `(c, r)` is what the application receives.

## Worked example: `占比99%。`

The text arrives in three chunks: `占比`, `99`, `%。`.

1. **Chunk 1, `占比`.** Both characters have a fixed reading. TNPlan commits labels 1
   and 2 with spans `[0, 1)` and `[1, 2)`. `M = 2`.
2. **Chunk 2, `99`.** The digits end at the frontier of the arrived text. Their reading
   depends on what follows (`九十九` alone, `百分之九十九` before `%`), so TNPlan holds
   them. `M` stays 2 and the observer cannot move past label 2.
3. **Chunk 3, `%。`.** The percent sign and the sentence end close the expression. TNPlan
   normalizes it once and commits `百分之九十九` as labels 3–8. All six labels own the
   same source span `[2, 5)`, which covers `99%`. `M = 8`.

| Spoken label `u` | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| Spoken unit | 占 | 比 | 百 | 分 | 之 | 九 | 十 | 九 |
| Span end `b[u]` | 1 | 2 | 5 | 5 | 5 | 5 | 5 | 5 |

Matching and publication for three frames (positions are illustrative):

| Frame | `mu` | `c` | `r` | Published boundary `│` |
| --- | --: | --: | --: | --- |
| Before `百` | 2.4 | 2 | 2 | `占比│99%。` |
| First label of `99%` | 3.2 | 3 | 5 | `占比99%│。` |
| Internal estimate steps back | 2.8 | 3 | 5 | `占比99%│。` |

At `mu = 2.4` the search centre is label 2. The frame feature scores offsets −2 to +4
against the committed labels, and a probability-weighted step of +0.8 moves `mu` to 3.2.
Reaching the first label of `99%` publishes the end of its owner span, although the
remaining syllables are still being spoken. When `mu` later steps back to 2.8, `c` and
`r` keep their values.

## Training

Reference label positions `u*[t]` come from forced-alignment onsets. The search window of
frame `t` is centred on the **reference** position of the previous frame, with jitter.

```text
for each utterance, for each frame t:
    prev   <- u*[t-1]                      # 0 for the first frame
    jitter <- 0
    with probability 0.3:
        jitter <- draw from {-2, -1, +1, +2} with probabilities (0.2, 0.2, 0.4, 0.2)
    q      <- clip(prev + jitter, 0, M[t])           # search centre
    state  <- (random fractional part, dwell, recent steps), from the reference path
    p      <- match(h[t], q, state, M[t])            # distribution over offsets k in K
    k*     <- clip(u*[t] - q, -2, +4)
    L_off  += cross_entropy(p, k*)                   # masked, see below

L = L_off + 0.3 * L_content + 0.01 * L_rate
```

- **Jitter.** It is drawn independently per frame. The centre is therefore off by one
  or two labels on about 30% of frames, and the target `k*` points back to the
  reference.
- **Visible text.** For each batch a text-arrival rate `rho` is drawn, and at most
  `ceil(rho * (t + 1)) + 3` labels are visible at frame `t`. Candidates beyond `M[t]`
  are masked. A frame whose reference label is not visible yet has no offset loss.
- **Masks.** The offset loss also excludes padding frames and labels that the aligner
  collapsed.
- **`L_content`.** Frame-wise cross-entropy from `h[t]` alone to the reference label,
  on clean utterances.
- **`L_rate`.** For each utterance, the squared mean difference between the expected
  step `sum_k k * p[k]` and the reference step `u*[t] - u*[t-1]`.
- **Recipe.** 10 epochs, AdamW, learning rate 1e-3, batch size 24. Only the observer is
  trained.

## Inference

The search window is centred on the floor of the observer's **own** previous estimate.
No reference is used.

```text
mu <- 0; c <- 0; r <- 0; dwell <- 0; recent <- zeros(8)

on arrival of native token y[t+1]:           # one frame of lookahead
    q      <- floor(mu)
    state  <- (mu - floor(mu), dwell, mean(recent))
    p      <- match(h[t], q, state, M[t])    # candidates outside 0..M[t] are masked
    delta  <- sum over k in K of k * p[k]
    mu_new <- clip(mu + delta, 0, M[t])
    dwell  <- 0 if floor(mu_new) > floor(mu) else dwell + 1
    recent <- append delta, keep the last 8
    mu     <- mu_new
    c      <- max(c, floor(mu))
    r      <- max({0} and {b[u] for 1 <= u <= c})
    emit r
```

`match` adds the projected frame feature, the embeddings of the candidate labels, an
offset embedding and the projected state, and normalizes the valid scores.

## Training and inference compared

| | Training | Inference |
| --- | --- | --- |
| Search centre | Reference position of the previous frame, jittered | Floor of the previous estimate |
| Centre error seen | −2, −1, +1 or +2 labels on 30% of frames | Whatever the observer has accumulated |
| Correction range per frame | Offsets −2 to +4 | Offsets −2 to +4 |
| Text beyond `M[t]` | Masked | Masked |

Jitter exposes the matcher to centre errors of up to two labels. Larger errors are not
seen in training; the controlled six-label displacement test in the
[evaluation note](native_cursor_evaluation/README.md) measures recovery from them.
