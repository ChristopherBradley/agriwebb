# Independent holdout — AgriWebb crop events, 4-class model

- model: `group4_map.joblib` — target **group4**, 2935 training paddocks, classes ['Canola', 'Cereal', 'Grazing', 'Legume']

- scored: **104 paddock-years**, 51 of 51 features present

- **macro F1 0.468** over the 3 classes actually present (Canola, Cereal, Legume)


| class | precision | recall | F1 | n |
|---|---|---|---|---|
| Canola | 0.73 | 0.44 | 0.55 | 25 |
| Cereal | 0.93 | 0.53 | 0.67 | 74 |
| Legume | 0.17 | 0.20 | 0.18 | 5 |

Confusion (row = truth, col = predicted):

| |Canola|Cereal|Grazing|Legume|
|---|---|---|---|---|
| **Canola** |11|1|13|0|
| **Cereal** |4|39|26|5|
| **Grazing** |0|0|0|0|
| **Legume** |0|2|2|1|

**39.4% of these known-cropped paddocks were called Grazing** — the cost side of adding the fourth class, measured on labels from outside NVT.


Confidence: median 0.999, 1.0% below 0.50.

