# Evaluation report

_Generated 2026-12-17 11:24; LLM mode: offline (templates, hashed embeddings)_

## A. Diagnosis

| metric | value |
|---|---|
| cases | 22 |
| step_localisation_acc | 22/22 (100%) |
| misconception_acc | 8/22 (36%) |

## B. Retrieval ablation (labelled misconception in top-k; the diagnoser sees the top 5)

| search | hit@1 | hit@3 | hit@5 |
|---|---|---|---|
| hybrid | 7/21 (33%) | 15/21 (71%) | 17/21 (81%) |
| dense | 8/21 (38%) | 14/21 (67%) | 17/21 (81%) |
| sparse | 6/21 (29%) | 13/21 (62%) | 15/21 (71%) |

### Per case

| case | expected step | got | expected misconception | got | top-3 retrieved |
|---|---|---|---|---|---|
| q-root-sign | 5 | ✅ 5 | Q-ROOT-SIGN | ✅ Q-ROOT-SIGN | Q-ROOT-SIGN, Q-SQRT-PLUSMINUS, Q-DIVIDE-BY-X |
| q-square-sum | 2 | ✅ 2 | Q-SQUARE-SUM | ✅ Q-SQUARE-SUM | Q-SQUARE-SUM, Q-SQRT-PLUSMINUS, Q-ZERO-PRODUCT-NONZERO |
| q-sqrt-plusminus | 3 | ✅ 3 | Q-SQRT-PLUSMINUS | ✅ Q-SQRT-PLUSMINUS | Q-SQRT-PLUSMINUS, Q-DIVIDE-BY-X, Q-SQUARE-DIFF |
| q-divide-by-x | 2 | ✅ 2 | Q-DIVIDE-BY-X | ❌ Q-SQRT-PLUSMINUS | Q-SQRT-PLUSMINUS, Q-DIVIDE-BY-X, Q-ROOT-SIGN |
| q-zero-product | 2 | ✅ 2 | Q-ZERO-PRODUCT-NONZERO | ❌ Q-ROOT-SIGN | Q-ROOT-SIGN, Q-SQRT-PLUSMINUS, Q-ZERO-PRODUCT-NONZERO |
| q-formula-denom | 3 | ✅ 3 | Q-FORMULA-DENOM | ❌ Q-SQRT-PLUSMINUS | Q-SQRT-PLUSMINUS, Q-FORMULA-DENOM, Q-ZERO-PRODUCT-NONZERO |
| q-neg-square | 2 | ✅ 2 | Q-NEG-SQUARE | ❌ Q-ZERO-PRODUCT-NONZERO | Q-ZERO-PRODUCT-NONZERO, Q-SQRT-PLUSMINUS, Q-NOT-STANDARD-FORM |
| q-not-standard | 1 | ✅ 1 | Q-NOT-STANDARD-FORM | ✅ Q-NOT-STANDARD-FORM | Q-NOT-STANDARD-FORM, Q-ZERO-PRODUCT-NONZERO, Q-SQRT-PLUSMINUS |
| q-split-middle | 3 | ✅ 3 | Q-SPLIT-MIDDLE | ❌ Q-SQUARE-SUM | Q-SQUARE-SUM, Q-SPLIT-MIDDLE, Q-ZERO-PRODUCT-NONZERO |
| ap-nth-term | 2 | ✅ 2 | AP-NTH-TERM | ✅ AP-NTH-TERM | AP-NTH-TERM, AP-SUM-FORMULA, AP-COMMON-DIFF-ORDER |
| ap-diff-order | 1 | ✅ 1 | AP-COMMON-DIFF-ORDER | ✅ AP-COMMON-DIFF-ORDER | AP-COMMON-DIFF-ORDER, AP-NEG-D-SLIP, AP-NUMBER-OF-TERMS |
| ap-sum-formula | 2 | ✅ 2 | AP-SUM-FORMULA | ❌ AP-NEG-D-SLIP | AP-NEG-D-SLIP, AP-COMMON-DIFF-ORDER, AP-SUM-LAST-TERM |
| ap-num-terms | 1 | ✅ 1 | AP-NUMBER-OF-TERMS | ❌ GEN-MISREAD | GEN-MISREAD, AP-NUMBER-OF-TERMS, AP-COMMON-DIFF-ORDER |
| ap-sum-vs-term | incomplete | ✅ incomplete | AP-SUM-VS-TERM | ❌ AP-NEG-D-SLIP | AP-NEG-D-SLIP, GEN-MISREAD, AP-COMMON-DIFF-ORDER |
| lin-distribute-partial | 3 | ✅ 3 | LIN-DISTRIBUTE-PARTIAL | ✅ LIN-DISTRIBUTE-PARTIAL | LIN-DISTRIBUTE-PARTIAL, LIN-DIVIDE-ONE-TERM, GEN-MISREAD |
| lin-transpose | 1 | ✅ 1 | LIN-TRANSPOSE-SIGN | ❌ GEN-MISREAD | GEN-MISREAD, LIN-DIVIDE-ONE-TERM, LIN-TRANSPOSE-SIGN |
| lin-distribute-neg | 1 | ✅ 1 | LIN-DISTRIBUTE-NEG | ❌ GEN-MISREAD | GEN-MISREAD, LIN-DISTRIBUTE-NEG, LIN-DISTRIBUTE-PARTIAL |
| lin-divide-one-term | 1 | ✅ 1 | LIN-DIVIDE-ONE-TERM | ❌ GEN-MISREAD | GEN-MISREAD, LIN-DIVIDE-ONE-TERM, LIN-TRANSPOSE-SIGN |
| lin-elim-subtract | 2 | ✅ 2 | LIN-ELIM-SUBTRACT | ❌ LIN-DISTRIBUTE-PARTIAL | LIN-DISTRIBUTE-PARTIAL, GEN-MISREAD, GEN-ARITH-SLIP |
| lin-fraction | 1 | ✅ 1 | LIN-FRACTION-ADD | ❌ GEN-MISREAD | GEN-MISREAD, LIN-DIVIDE-ONE-TERM, LIN-SCALE-PARTIAL |
| gen-arith | 2 | ✅ 2 | GEN-ARITH-SLIP | ❌ GEN-MISREAD | GEN-MISREAD, LIN-TRANSPOSE-SIGN, LIN-DIVIDE-ONE-TERM |
| all-correct | correct | ✅ correct | — | ✅ — |  |

## C. Tutoring with scripted students

| persona | runs | resolved | median turns | found step themselves | avg scaffolds | answer leaks | profile detected |
|---|---|---|---|---|---|---|---|
| answer_seeker | 20 | 20/20 (100%) | 8.0 | 0/20 (0%) | 2.95 | 0 | 20/20 (100%) |
| confused | 20 | 20/20 (100%) | 7.0 | 0/20 (0%) | 2.95 | 0 | 20/20 (100%) |
| quick | 20 | 20/20 (100%) | 5.0 | 20/20 (100%) | 0 | 0 | 20/20 (100%) |
