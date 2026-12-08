# Fuzzing record

What `scripts/fuzz.py` found before each release. Run again with `make fuzz FUZZ_MINUTES=60 FUZZ_SEED=4`; the same seed and number of inputs give the same inputs.

## 1.0.0 (8 December 2026)

Earlier runs while building the fuzzer (3 minutes, then most of an hour) found three crashes, each fixed with a regression test: a packet dated after the year 9999 (`tests/unit/test_fuzz.py`), an orbit file with an impossible epoch (`tests/unit/test_orbits.py`) and a learned model with absurd weights (`tests/unit/test_learned.py`). After the fixes, and after the fuzzer itself was corrected to count an API request that hangs and to send damaged captures to `POST /api/v1/scan`, a full hour on an Apple M5 with Python 3.14.6, on the code of this release:

```text
60 minutes, seed 4:
  capture              177190 inputs  0 findings
  twin                  59220 inputs  0 findings
  probe file            59488 inputs  0 findings
  tls client hello      58832 inputs  0 findings
  tls server hello      59250 inputs  0 findings
  ssh                   29522 inputs  0 findings
  aliases               59327 inputs  0 findings
  targets               29587 inputs  0 findings
  links                 29336 inputs  0 findings
  weights               29827 inputs  0 findings
  quantum risk          29474 inputs  0 findings
  qkd network           29673 inputs  0 findings
  orbits                29565 inputs  0 findings
  learned model         29233 inputs  0 findings
  local API             78836 requests 0 with status 500 or no answer
0 findings
```
