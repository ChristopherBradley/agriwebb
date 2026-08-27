# Independent holdout — ORIGINAL farmer-drawn model, restricted to the rows the SAM run can also score

- model: `group4_map.joblib` — target **group4**, 2935 training paddocks, classes ['Canola', 'Cereal', 'Grazing', 'Legume']

- scored: **86 paddock-years**, 51 of 51 features present

- **macro F1 0.481** over the 3 classes actually present (Canola, Cereal, Legume)


| class | precision | recall | F1 | n |
|---|---|---|---|---|
| Canola | 0.67 | 0.44 | 0.53 | 18 |
| Cereal | 0.92 | 0.55 | 0.69 | 64 |
| Legume | 0.20 | 0.25 | 0.22 | 4 |

Confusion (row = truth, col = predicted):

| |Canola|Cereal|Grazing|Legume|
|---|---|---|---|---|
| **Canola** |8|1|9|0|
| **Cereal** |4|35|21|4|
| **Grazing** |0|0|0|0|
| **Legume** |0|2|1|1|

**36.0% of these known-cropped paddocks were called Grazing** — the cost side of adding the fourth class, measured on labels from outside NVT.


Confidence: median 1.000, 1.2% below 0.50.

