# The simulator against the lab

Written by `scripts/lab_compare.py` from `lab.json` (made by `scripts/lab.py`). Do not edit by hand.

- Lab: Real TLS 1.3 connections (Go crypto/tls) through Linux netem; time until the first answer.
- Where: Darwin arm64, container kernel 7.0.14-linuxkit; 15 connections per combination; made 2026-12-08T11:11:49Z.
- Model constants: overhead 2 ms, link factor 1 (`CALIBRATION` in `twinlock.core.simulate`). They were chosen before the lab ran. A fit on the calibration set (overhead 13 ms, factor 1.05) made the exam worse (20.2% on fibre), so it was not adopted: see decision 54.
- Acceptance: median error at most 15% on every exam combination.

## Exam: the link profiles Twinlock ships (never used to fit)

| Link | Change | Lab median | Model median | Error |
|---|---|---:|---:|---:|
| fibre | today | 36 ms | 32 ms | 11.7% |
| fibre | hybrid | 36 ms | 32 ms | 10.5% |
| fibre | hybrid-mldsa44 | 37 ms | 32 ms | 12.3% |
| fibre | hybrid-mldsa87-full-client | 48 ms | 42 ms | 12.0% |
| adsl | today | 110 ms | 98 ms | 10.9% |
| adsl | hybrid | 123 ms | 111 ms | 10.0% |
| adsl | hybrid-mldsa44 | 128 ms | 116 ms | 9.3% |
| adsl | hybrid-mldsa87-full-client | 291 ms | 273 ms | 6.2% |
| internet | today | 106 ms | 92 ms | 13.3% |
| internet | hybrid | 108 ms | 93 ms | 14.3% |
| internet | hybrid-mldsa44 | 107 ms | 93 ms | 13.0% |
| internet | hybrid-mldsa87-full-client | 141 ms | 126 ms | 10.9% |
| 4g | today | 154 ms | 138 ms | 10.2% |
| 4g | hybrid | 157 ms | 140 ms | 11.0% |
| 4g | hybrid-mldsa44 | 159 ms | 142 ms | 10.6% |
| 4g | hybrid-mldsa87-full-client | 219 ms | 201 ms | 8.4% |
| 5g | today | 125 ms | 107 ms | 13.8% |
| 5g | hybrid | 124 ms | 108 ms | 13.1% |
| 5g | hybrid-mldsa44 | 125 ms | 109 ms | 13.3% |
| 5g | hybrid-mldsa87-full-client | 169 ms | 151 ms | 10.9% |
| leo | today | 139 ms | 122 ms | 12.3% |
| leo | hybrid | 142 ms | 123 ms | 13.5% |
| leo | hybrid-mldsa44 | 143 ms | 124 ms | 13.4% |
| leo | hybrid-mldsa87-full-client | 189 ms | 169 ms | 10.6% |
| geo | today | 2062 ms | 2043 ms | 0.9% |
| geo | hybrid | 2067 ms | 2046 ms | 1.0% |
| geo | hybrid-mldsa44 | 2064 ms | 2047 ms | 0.8% |
| geo | hybrid-mldsa87-full-client | 2770 ms | 2751 ms | 0.7% |
| iot_satellite | today | 3486 ms | 3330 ms | 4.5% |
| iot_satellite | hybrid | 4054 ms | 3896 ms | 3.9% |
| iot_satellite | hybrid-mldsa44 | 4973 ms | 4797 ms | 3.5% |
| iot_satellite | hybrid-mldsa87-full-client | 11206 ms | 10946 ms | 2.3% |

32 combinations; largest error 14.3%; mean 9.2%.

## Calibration: made-up links (only these may be used to fit the constants)

| Link | Change | Lab median | Model median | Error |
|---|---|---:|---:|---:|
| cal-near | today | 71 ms | 62 ms | 12.5% |
| cal-near | hybrid-mldsa65 | 95 ms | 83 ms | 13.2% |
| cal-near | hybrid-mldsa65-full | 95 ms | 84 ms | 12.0% |
| cal-near | x25519-mldsa44-client | 72 ms | 65 ms | 9.3% |
| cal-far | today | 777 ms | 757 ms | 2.7% |
| cal-far | hybrid-mldsa65 | 1043 ms | 1012 ms | 3.0% |
| cal-far | hybrid-mldsa65-full | 1045 ms | 1021 ms | 2.3% |
| cal-far | x25519-mldsa44-client | 811 ms | 799 ms | 1.4% |
| cal-narrow | today | 278 ms | 263 ms | 5.2% |
| cal-narrow | hybrid-mldsa65 | 427 ms | 405 ms | 5.1% |
| cal-narrow | hybrid-mldsa65-full | 474 ms | 451 ms | 4.8% |
| cal-narrow | x25519-mldsa44-client | 468 ms | 451 ms | 3.6% |
| cal-lossy | today | 201 ms | 183 ms | 8.8% |
| cal-lossy | hybrid-mldsa65 | 272 ms | 246 ms | 9.5% |
| cal-lossy | hybrid-mldsa65-full | 271 ms | 248 ms | 8.4% |
| cal-lossy | x25519-mldsa44-client | 209 ms | 198 ms | 5.2% |
