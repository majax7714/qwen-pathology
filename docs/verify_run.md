# Clean-room verify transcript

A fresh `git clone` -> fresh venv -> offline `make verify` run, demonstrating the
Tier-1 guarantee: every note number reproduced exactly from the frozen data.

- Date: 2026-07-17
- Host Python: Python 3.14.6 (NOT the research 3.12 -- Tier-1 is
  pure-stdlib and version-portable; `make verify` needs no third-party package)
- Clone: 80 tracked files; data/pools = 36 files, 39 MB (in-repo, no download)
- Runtime: ~64 s wall (single core; the AST-novelty pass dominates)

```
$ git clone <repo> cleanroom && cd cleanroom
$ python3 -m venv .venv && . .venv/bin/activate
$ pip install -e ".[dev]"      # core = PyYAML; dev adds pytest

$ make fetch-pools
PYTHONPATH=src python3 -m verify pools
PASS: all 36 pool files match their recorded SHA-256.

$ make verify
PYTHONPATH=src python3 -m verify
  OK   4.1 artifact frac (copy expectation): computed 0.49448897062533426 ~ paper 0.494
  OK   4.1 Qwen i.i.d. frac: computed 0.4684714023350387 ~ paper 0.468
  OK   4.1 Qwen conditioned frac: computed 0.37376428811087903 ~ paper 0.374
  OK   4.1 Qwen delta cond-iid (-0.095): computed -0.09470711422415969 ~ paper -0.095
  OK   4.1 Qwen SINK vs copy p (~5e-5): computed 4.999750012499375e-05 ~ paper 5e-05
  OK   4.1 Qwen copy fidelity 0.57: computed 0.5697705853393846 ~ paper 0.57
  OK   4.1 DeepSeek i.i.d. frac: computed 0.3618037265764538 ~ paper 0.362
  OK   4.1 DeepSeek conditioned frac: computed 0.4684288880311608 ~ paper 0.468
  OK   4.1 DeepSeek delta cond-iid (+0.107): computed 0.10662516145470691 ~ paper 0.107
  OK   4.1 DeepSeek climb p (~0.003): computed 0.0031998400079996 ~ paper 0.003
  OK   4.1 StarCoder2 delta (+0.046 n.s.): computed 0.04619860884065429 ~ paper 0.046
  OK   4.1 StarCoder2 i.i.d. frac (paper [TK] -> resolved): computed 0.35849789415130323 ~ paper 0.358
  OK   4.1 StarCoder2 conditioned frac (paper [TK] -> resolved): computed 0.40469650299195753 ~ paper 0.405
  OK   4.2 Qwen unconditioned pass 0.540: computed 0.54 ~ paper 0.54
  OK   4.2 Qwen hint-conditioned pass 0.444: computed 0.444 ~ paper 0.444
  OK   4.2 Qwen hint delta -0.096: computed -0.096 ~ paper -0.096
  OK   4.2 Qwen hint harm p (~0.007 = 1 - uplift 0.993): computed 0.006999650017499137 ~ paper 0.007
  OK   4.2 DeepSeek unconditioned pass 0.306: computed 0.306 ~ paper 0.306
  OK   4.2 DeepSeek hint-conditioned pass 0.394: computed 0.394 ~ paper 0.394
  OK   4.2 DeepSeek hint delta +0.088: computed 0.088 ~ paper 0.088
  OK   4.2 DeepSeek hint lift p = 0.019: computed 0.01929903504824759 ~ paper 0.019
  OK   3/4.4 Qwen floor E[B1] = 2.01: computed 2.0140839265569372 ~ paper 2.01
  OK   3/4.4 Qwen floor observed B1 (h2a) = 2: computed 2 ~ paper 2
  OK   3/4.5 Qwen floor observed B1 (R3, 2nd hit) = 2: computed 2 ~ paper 2
  OK   3/4.5 DeepSeek floor E[B1] mixture = 0.00: computed 3.499939405749362e-05 ~ paper 0.0
  OK   3/4.5 DeepSeek floor pure-Beta upper = 0.35: computed 0.3468773002209624 ~ paper 0.35
  OK   3/4.5 DeepSeek floor observed B1 = 1 (in band 0-1): computed 1 ~ paper 1
  OK   4.4 Qwen stratum n = 68: computed 68 ~ paper 68
  OK   4.4 Qwen stratum B1 recoveries = 2: computed 2 ~ paper 2
  OK   4.4 Qwen stratum HINT recoveries = 13: computed 13 ~ paper 13
  OK   4.4 Qwen HINT vs B1 McNemar p = 4.9e-4: computed 0.00048828125 ~ paper 0.00049
  OK   4.4 Qwen 13/13 rerun-stable: computed '13/13' ~ paper '13/13'
  OK   4.4 Qwen 11/13 structurally novel >= 0.17 AST: computed '11/13' ~ paper '11/13'
  OK   4.4/4.5 Qwen self-hint production-adequate 0/68: computed '0/68' ~ paper '0/68'
  OK   4.5 Qwen four-arm i.i.d. control = 2: computed 2 ~ paper 2
  OK   4.5 Qwen four-arm execution-trace = 1: computed 1 ~ paper 1
  OK   4.5 Qwen four-arm oracle-hint = 13: computed 13 ~ paper 13
  OK   4.5 Qwen four-arm self-hint = 3: computed 3 ~ paper 3
  OK   4.5 Qwen production gap HINT vs SELFHINT p = 0.0032: computed 0.003173828125 ~ paper 0.0032
  OK   4.5 Qwen SELFHINT vs B1 p = 0.5 (floor): computed 0.5 ~ paper 0.5
  OK   4.5 DeepSeek four-arm B1 = 1: computed 1 ~ paper 1
  OK   4.5 DeepSeek four-arm TRACE = 2: computed 2 ~ paper 2
  OK   4.5 DeepSeek four-arm HINT = 9: computed 9 ~ paper 9
  OK   4.5 DeepSeek four-arm SELFHINT = 3: computed 3 ~ paper 3
  OK   4.5 DeepSeek HINT vs B1 McNemar p = 0.0039: computed 0.00390625 ~ paper 0.0039
  OK   4.5 DeepSeek 15/15 rerun-stable: computed '15/15' ~ paper '15/15'
  OK   4.5 DeepSeek HINT recoveries all novel (min AST 0.162): computed 0.162 ~ paper 0.162
  OK   4.5 DeepSeek self-hint production-adequate 1/76: computed '1/76' ~ paper '1/76'

PASS: all 48 canonical checks reproduce the note's numbers exactly.

$ make test
......................................................                   [100%]
54 passed in 62.07s (0:01:02)
```
