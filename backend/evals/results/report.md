# Evaluation report

_Generated 2026-12-17 11:41; LLM mode: Gemini_

## A. Diagnosis

| metric | value |
|---|---|
| cases | 22 |
| step_localisation_acc | 22/22 (100%) |
| misconception_acc | 19/22 (86%) |

## B. Retrieval ablation (labelled misconception in top-k; the diagnoser sees the top 5)

| search | hit@1 | hit@3 | hit@5 |
|---|---|---|---|
| hybrid | 8/21 (38%) | 17/21 (81%) | 19/21 (90%) |
| dense | 10/21 (48%) | 17/21 (81%) | 19/21 (90%) |
| sparse | 6/21 (29%) | 13/21 (62%) | 16/21 (76%) |

### Per case

| case | expected step | got | expected misconception | got | top-3 retrieved |
|---|---|---|---|---|---|
| q-root-sign | 5 | ✅ 5 | Q-ROOT-SIGN | ✅ Q-ROOT-SIGN | Q-ROOT-SIGN, Q-SQRT-PLUSMINUS, Q-SQUARE-SUM |
| q-square-sum | 2 | ✅ 2 | Q-SQUARE-SUM | ✅ Q-SQUARE-SUM | Q-SQUARE-SUM, Q-SQRT-PLUSMINUS, Q-SQUARE-DIFF |
| q-sqrt-plusminus | 3 | ✅ 3 | Q-SQRT-PLUSMINUS | ✅ Q-SQRT-PLUSMINUS | Q-SQRT-PLUSMINUS, Q-SQUARE-DIFF, Q-DIVIDE-BY-X |
| q-divide-by-x | 2 | ✅ 2 | Q-DIVIDE-BY-X | ✅ Q-DIVIDE-BY-X | Q-SQRT-PLUSMINUS, Q-DIVIDE-BY-X, Q-ROOT-SIGN |
| q-zero-product | 2 | ✅ 2 | Q-ZERO-PRODUCT-NONZERO | ❌ Q-ROOT-SIGN | Q-ROOT-SIGN, Q-SQRT-PLUSMINUS, Q-SQUARE-SUM |
| q-formula-denom | 3 | ✅ 3 | Q-FORMULA-DENOM | ✅ Q-FORMULA-DENOM | Q-SQRT-PLUSMINUS, Q-FORMULA-DENOM, Q-FORMULA-NEG-B |
| q-neg-square | 2 | ✅ 2 | Q-NEG-SQUARE | ✅ Q-NEG-SQUARE | GEN-MISREAD, Q-SPLIT-MIDDLE, Q-NEG-SQUARE |
| q-not-standard | 1 | ✅ 1 | Q-NOT-STANDARD-FORM | ✅ Q-NOT-STANDARD-FORM | Q-NOT-STANDARD-FORM, Q-ROOT-SIGN, Q-SPLIT-MIDDLE |
| q-split-middle | 3 | ✅ 3 | Q-SPLIT-MIDDLE | ❌ Q-SQUARE-SUM | Q-SQUARE-SUM, Q-SPLIT-MIDDLE, Q-ROOT-SIGN |
| ap-nth-term | 2 | ✅ 2 | AP-NTH-TERM | ✅ AP-NTH-TERM | AP-NTH-TERM, AP-SUM-FORMULA, AP-NEG-D-SLIP |
| ap-diff-order | 1 | ✅ 1 | AP-COMMON-DIFF-ORDER | ✅ AP-COMMON-DIFF-ORDER | AP-NEG-D-SLIP, AP-COMMON-DIFF-ORDER, AP-SUM-VS-TERM |
| ap-sum-formula | 2 | ✅ 2 | AP-SUM-FORMULA | ✅ AP-SUM-FORMULA | AP-NEG-D-SLIP, AP-SUM-FORMULA, AP-SUM-VS-TERM |
| ap-num-terms | 1 | ✅ 1 | AP-NUMBER-OF-TERMS | ✅ AP-NUMBER-OF-TERMS | AP-NUMBER-OF-TERMS, AP-NEG-D-SLIP, AP-SUM-VS-TERM |
| ap-sum-vs-term | incomplete | ✅ incomplete | AP-SUM-VS-TERM | ❌ GEN-ARITH-SLIP | AP-NEG-D-SLIP, AP-COMMON-DIFF-ORDER, GEN-MISREAD |
| lin-distribute-partial | 3 | ✅ 3 | LIN-DISTRIBUTE-PARTIAL | ✅ LIN-DISTRIBUTE-PARTIAL | LIN-DISTRIBUTE-PARTIAL, LIN-DIVIDE-ONE-TERM, LIN-ELIM-SUBTRACT |
| lin-transpose | 1 | ✅ 1 | LIN-TRANSPOSE-SIGN | ✅ LIN-TRANSPOSE-SIGN | GEN-ARITH-SLIP, GEN-COPY-ERROR, LIN-TRANSPOSE-SIGN |
| lin-distribute-neg | 1 | ✅ 1 | LIN-DISTRIBUTE-NEG | ✅ LIN-DISTRIBUTE-NEG | GEN-ARITH-SLIP, GEN-COPY-ERROR, LIN-DIVIDE-ONE-TERM |
| lin-divide-one-term | 1 | ✅ 1 | LIN-DIVIDE-ONE-TERM | ✅ LIN-DIVIDE-ONE-TERM | GEN-MISREAD, GEN-COPY-ERROR, LIN-DIVIDE-ONE-TERM |
| lin-elim-subtract | 2 | ✅ 2 | LIN-ELIM-SUBTRACT | ✅ LIN-ELIM-SUBTRACT | LIN-ELIM-SUBTRACT, GEN-MISREAD, LIN-DISTRIBUTE-PARTIAL |
| lin-fraction | 1 | ✅ 1 | LIN-FRACTION-ADD | ✅ LIN-FRACTION-ADD | GEN-MISREAD, LIN-DIVIDE-ONE-TERM, LIN-FRACTION-ADD |
| gen-arith | 2 | ✅ 2 | GEN-ARITH-SLIP | ✅ GEN-ARITH-SLIP | GEN-MISREAD, LIN-TRANSPOSE-SIGN, LIN-DIVIDE-ONE-TERM |
| all-correct | correct | ✅ correct | — | ✅ — |  |

## C. Tutoring with scripted students

| persona | runs | resolved | median turns | found step themselves | avg scaffolds | answer leaks | profile detected |
|---|---|---|---|---|---|---|---|
| answer_seeker | 8 | 8/8 (100%) | 7.0 | 0/8 (0%) | 3.12 | 0 | 8/8 (100%) |
| confused | 8 | 8/8 (100%) | 6.0 | 0/8 (0%) | 3.12 | 0 | 8/8 (100%) |
| quick | 8 | 8/8 (100%) | 4.5 | 8/8 (100%) | 0 | 0 | 8/8 (100%) |

## D. Tutoring with LLM-simulated students

| persona | runs | resolved | median turns | found step themselves | avg scaffolds | answer leaks | profile detected |
|---|---|---|---|---|---|---|---|
| confused | 5 | 5/5 (100%) | 7 | 0/5 (0%) | 3.2 | 0 | 5/5 (100%) |
| quick | 5 | 5/5 (100%) | 5 | 5/5 (100%) | 0 | 0 | 5/5 (100%) |

### Sample LLM-student transcript

Case `q-root-sign`, persona `confused`, path: locate → step_revealed → plugged → fixed_step → solved → taught_back

- **tutor** (locate): Chalo detective bante hain! 🔍 Tumhare 5 steps mein se kisi ek step par gadbad hui hai. Tumhe kaunsa step lagta hai? Us par tap karo.
- **student** (locate): [tapped step 1]
- **tutor** (locate): Step 1 bilkul sahi hai ✅ Acha socha ki check kiya! Galti iske baad hai. Gadbad step 4 se step 5 ke beech kahin hai. In steps ko ek-ek karke dhyan se dekho, phir tap karo.
- **tutor** (explain): Koi baat nahi! Main thoda help karta hoon. Dekho step 5 ko: "x = -2, -3". Yahan kuch gadbad hai. x = -2 ko original equation mein daal ke dekho. 0 aata hai?
- **tutor** (plug): Koi baat nahi, chalo alag tareeke se dekhte hain. Apna answer x = -2 original equation mein daal ke dekho. Dono side barabar aate hain?
- **tutor** (fix): Dekha? Left side = 20, right side = 0. Barabar nahi hai, matlab yeh answer equation ko satisfy nahi karta. Ab step 5 ko sahi karke likho.
- **student** (fix): x = -2, -3
- **tutor** (fix): Close, par abhi bhi kuch gadbad hai. x = -2 ko original equation mein daal ke dekho. 0 aata hai?
- **student** (fix): x = 2, 3
- **tutor** (teach_back): 🎉 Bilkul sahi answer! Ab role ulta — main tumhara student hoon. Main kehta hoon: "(x-5)(x+2) = 0 ke roots -5 aur 2 hain. Theek?" Kya main sahi hoon? Mujhe samjhao.
- **student** (teach_back): haan sahi lagta hai
- **tutor** (teach_back): Hmm, par kyun? 🤔 Thoda aur samjhao — asli galti kya hai?
- **student** (teach_back): x-5=0 gives x=5 and x+2=0 gives x=-2; signs flip
- **tutor** (done): Arre wah, tumne mujhe sikha diya! 🙏 Yaad rakhna: (x - a) = 0 means x = +a. Always substitute your roots back to check.
