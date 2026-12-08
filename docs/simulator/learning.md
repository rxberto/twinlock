# Machine learning against the formula

Written by `scripts/learning.py`. Do not edit by hand.

**Question.** Can a model trained on the lab's measurements predict a handshake's time better than the simulator's formula, on links it has not seen?

**Data.** The lab's 48 measured runs ([lab.json](lab.json)): 12 link profiles x 4 changes, real Go TLS connections through Linux netem. None of them failed, so there is nothing to learn about failures: only time is predicted.

**Validation.** Leave one profile out: each model is trained on the other profiles and judged on the runs of the one it has not seen, once per profile. The models predict a correction on top of the formula, log(lab ÷ formula), from the round trip, the speeds, the loss and the bytes each way (as the formula counts them, since that is what it knows when it runs).

| | Mean error | Median error | Largest error | Less error than the formula |
|---|---|---|---|---|
| Formula (the simulator) | 8.3% | 9.8% | 14.3% | |
| Linear model (ridge) | 3.8% | 3.3% | 8.4% | 54.4% |
| Gradient-boosted trees | 1.6% | 1.1% | 6.0% | 80.7% |

**Rule.** A model is published only if it has at least 10.0% less mean error than the formula on unseen profiles, and only if it can be stored as plain numbers (JSON, nothing that runs code when opened): the linear model.

**Result: the linear model is published.** It is stored in `src/twinlock/data/learning/model.json` and corrects the formula's time (`twinlock simulate --profile NAME --learned` shows it next to the formula's time). The formula stays the default and decides every verdict.

## Error by profile (mean, unseen)

| Profile | Formula | Linear | Trees |
|---|---|---|---|
| 4g | 10.1% | 1.1% | 1.1% |
| 5g | 12.8% | 3.5% | 0.5% |
| adsl | 9.1% | 3.5% | 2.5% |
| cal-far | 2.3% | 2.5% | 0.4% |
| cal-lossy | 8.0% | 5.7% | 1.2% |
| cal-narrow | 4.7% | 3.3% | 2.6% |
| cal-near | 11.7% | 1.7% | 0.9% |
| fibre | 11.6% | 3.6% | 1.9% |
| geo | 0.9% | 6.9% | 5.5% |
| internet | 12.9% | 3.3% | 0.9% |
| iot_satellite | 3.5% | 8.0% | 1.3% |
| leo | 12.4% | 2.4% | 0.6% |

## When not to trust it

- Only 12 link profiles, with round trips from 10 to 1000 ms and losses up to 1.0%. Outside that range the published model makes no correction, and says so.
- The linear model learns the formula's bias (it gives too little time on short links). Verdicts (works, slower, breaks) still use the formula and its 15% margin; the corrected time is shown next to it.
- On some profiles the linear model is worse than the formula: cal-far (2.3% against 2.5%), geo (0.9% against 6.9%), iot_satellite (3.5% against 8.0%). Prefer the formula there.
- The trees do better still, but they can only be stored in formats that run code when opened (pickle), so they are not published.
- Only TLS 1.3 over TCP with Go's stack. QUIC, DTLS, other TLS libraries and the CPU cost of ML-DSA are not in the data.
- No run failed, so nothing here predicts failures.
