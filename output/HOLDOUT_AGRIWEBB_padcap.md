# Independent holdout — AgriWebb crop events, 4-class model, both classes capped at 300 ha

- model: `group4_map_padcap.joblib` — target **group4**, 2427 training paddocks, classes ['Canola', 'Cereal', 'Grazing', 'Legume']

- scored: **86 paddock-years**, 51 of 51 features present

- **macro F1 0.494** over the 3 classes actually present (Canola, Cereal, Legume)


| class | precision | recall | F1 | n |
|---|---|---|---|---|
| Canola | 0.67 | 0.44 | 0.53 | 18 |
| Cereal | 0.92 | 0.56 | 0.70 | 64 |
| Legume | 0.25 | 0.25 | 0.25 | 4 |

Confusion (row = truth, col = predicted):

| |Canola|Cereal|Grazing|Legume|
|---|---|---|---|---|
| **Canola** |8|1|9|0|
| **Cereal** |4|36|21|3|
| **Grazing** |0|0|0|0|
| **Legume** |0|2|1|1|

**36.0% of these known-cropped paddocks were called Grazing** — the cost side of adding the fourth class, measured on labels from outside NVT.


Confidence: median 1.000, 0.0% below 0.50.

