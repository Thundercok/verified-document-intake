# Rescore from disk

Written by `rescore.py summary`. Each row runs the version's frozen code (its pre-registration
commit, `frozen.json`) on the batch's cached reads, in a copy-on-write sandbox. Claim = the
Primary line of the RESULTS file; frozen code = what that code prints today; recount = this
script's own count of `records/b<N>_v<K>.csv`. Truth is the page as adjudicated on disk today.

| Batch | Version | Claim | Frozen code today | Recount | Coverage | Upper bound | p | Certified | Reproduces |
|---|---|---|---|---|---|---|---|---|---|
| 3 | v3 | 264/340, 3 wrong | 264/340, 3 wrong | 264/340, 3 wrong | 77.6% | 2.9% | 0.728 | no | yes |
| 4 | v4 | 395/500, 1 wrong | 395/500, 1 wrong | 395/500, 1 wrong | 79.0% | 1.2% | 0.094 | yes | yes |
| 5 | v5 | 328/500, 0 wrong | 328/500, 0 wrong | 328/500, 0 wrong | 65.6% | 0.9% | 0.037 | yes | yes |
| 6 | v6 | 355/500, 0 wrong | 355/500, 0 wrong | 355/500, 0 wrong | 71.0% | 0.8% | 0.028 | yes | yes |
| 7 | v7 | 350/500, 2 wrong | 350/500, 2 wrong | 350/500, 2 wrong | 70.0% | 1.8% | 0.319 | no | yes |
| 8 | v8 | 313/500, 0 wrong | 313/500, 0 wrong | 313/500, 0 wrong | 62.6% | 1.0% | 0.043 | yes | yes |
| 9 | v9 | 362/500, 1 wrong | 362/500, 1 wrong | 362/500, 1 wrong | 72.4% | 1.3% | 0.122 | no | yes |
| 10 | v10 | 324/500, 0 wrong | 324/500, 0 wrong | 324/500, 0 wrong | 64.8% | 0.9% | 0.039 | yes | yes |
| 11 | v11 | 399/500, 1 wrong | 399/500, 1 wrong | 399/500, 1 wrong | 79.8% | 1.2% | 0.091 | yes | yes |
| 12 | v12 | 387/500, 1 wrong | 387/500, 1 wrong | 387/500, 1 wrong | 77.4% | 1.2% | 0.100 | no | yes |
| 13 | v13 | 359/500, 0 wrong | 359/500, 0 wrong | 359/500, 0 wrong | 71.8% | 0.8% | 0.027 | yes | yes |
| 14 | v13 | 382/500, 1 wrong | 382/500, 1 wrong | 382/500, 1 wrong | 76.4% | 1.2% | 0.105 | no | yes |
| 3 | v13 (in-sample) | — | — | 272/340, 0 wrong | 80.0% | 1.1% | 0.065 | yes | — |
| 4 | v13 (in-sample) | — | — | 405/500, 0 wrong | 81.0% | 0.7% | 0.017 | yes | — |
| 5 | v13 (in-sample) | — | — | 342/500, 0 wrong | 68.4% | 0.9% | 0.032 | yes | — |
| 6 | v13 (in-sample) | — | — | 329/500, 0 wrong | 65.8% | 0.9% | 0.037 | yes | — |
| 7 | v13 (in-sample) | — | — | 370/500, 0 wrong | 74.0% | 0.8% | 0.024 | yes | — |
| 8 | v13 (in-sample) | — | — | 337/500, 0 wrong | 67.4% | 0.9% | 0.034 | yes | — |
| 9 | v13 (in-sample) | — | — | 382/500, 0 wrong | 76.4% | 0.8% | 0.022 | yes | — |
| 10 | v13 (in-sample) | — | — | 382/500, 0 wrong | 76.4% | 0.8% | 0.022 | yes | — |
| 11 | v13 (in-sample) | — | — | 397/500, 0 wrong | 79.4% | 0.8% | 0.019 | yes | — |
