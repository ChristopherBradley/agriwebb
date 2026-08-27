# Independent holdout — AgriWebb crop events, 4-class model

- model: `group4_map_sam.joblib` — target **group4**, 2757 training paddocks, classes ['Canola', 'Cereal', 'Grazing', 'Legume']

- scored: **86 paddock-years**, 51 of 51 features present

- **macro F1 0.502** over the 3 classes actually present (Canola, Cereal, Legume)


| class | precision | recall | F1 | n |
|---|---|---|---|---|
| Canola | 0.67 | 0.44 | 0.53 | 18 |
| Cereal | 0.93 | 0.59 | 0.72 | 64 |
| Legume | 0.25 | 0.25 | 0.25 | 4 |

Confusion (row = truth, col = predicted):

| |Canola|Cereal|Grazing|Legume|
|---|---|---|---|---|
| **Canola** |8|1|9|0|
| **Cereal** |4|38|19|3|
| **Grazing** |0|0|0|0|
| **Legume** |0|2|1|1|

**33.7% of these known-cropped paddocks were called Grazing** — the cost side of adding the fourth class, measured on labels from outside NVT.


Confidence: median 1.000, 0.0% below 0.50.

