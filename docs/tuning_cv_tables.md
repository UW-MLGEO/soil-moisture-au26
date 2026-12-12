## NLDAS (surface)

604 cells, 753 stations, 26646 windows; 80 CV blocks. Value [cell 95% CI] / [block 95% CI].

| Model | Traj. RMSE | Skill vs uncorrected | Skill vs climatology | τ error, valid fits (d) | τ error, all fits (d) |
|---|---|---|---|---|---|
| Uncorrected | 0.1258 | – | 0.065 [0.043, 0.085] / [0.027, 0.103] | -3.03 [-3.65, -2.68] / [-3.80, -2.44] | -2.64 [-3.07, -2.34] / [-3.34, -2.03] |
| Climatology (pooled) | 0.1345 | -0.069 [-0.093, -0.045] / [-0.114, -0.028] | – | 2.12 [1.31, 2.58] / [0.53, 4.04] | 2.15 [1.38, 2.69] / [0.56, 4.01] |
| Global rescale | 0.1178 | 0.063 [0.053, 0.074] / [0.045, 0.083] | 0.124 [0.110, 0.138] / [0.102, 0.150] | -2.80 [-3.24, -2.41] / [-3.45, -2.12] | -2.42 [-2.80, -2.12] / [-3.02, -1.75] |
| Parametric e2e | 0.1185 | 0.058 [0.039, 0.076] / [0.025, 0.096] | 0.119 [0.106, 0.132] / [0.092, 0.145] | 2.27 [1.75, 3.05] / [1.01, 4.85] | 2.27 [1.81, 3.04] / [0.98, 4.82] |
| Boosting | 0.1108 | 0.119 [0.105, 0.134] / [0.096, 0.148] | 0.176 [0.163, 0.188] / [0.161, 0.196] | -0.69 [-1.01, -0.29] / [-1.13, -0.23] | -0.42 [-0.70, -0.18] / [-0.85, -0.13] |
| LSTM | 0.1094 | 0.131 [0.117, 0.146] / [0.107, 0.162] | 0.187 [0.173, 0.200] / [0.168, 0.210] | 2.73 [2.06, 3.15] / [1.69, 3.48] | 2.79 [2.21, 3.27] / [1.86, 3.61] |
| Boosting, no covariates | 0.1154 | 0.082 [0.067, 0.095] / [0.060, 0.106] | 0.142 [0.130, 0.153] / [0.125, 0.162] | -0.49 [-0.92, -0.07] / [-1.13, 0.31] | -0.22 [-0.67, -0.00] / [-0.95, 0.32] |

Pairwise skill (row model vs column reference):

| Model | vs Global rescale | vs Parametric e2e | vs Boosting |
|---|---|---|---|
| Parametric e2e | -0.006 [-0.021, 0.008] / [-0.032, 0.020] | – | -0.070 [-0.084, -0.056] / [-0.095, -0.045] |
| Boosting | 0.060 [0.050, 0.069] / [0.047, 0.074] | 0.065 [0.053, 0.077] / [0.043, 0.087] | – |
| LSTM | 0.072 [0.062, 0.082] / [0.058, 0.090] | 0.077 [0.064, 0.090] / [0.058, 0.098] | 0.013 [0.006, 0.020] / [0.004, 0.023] |

RQ3, skill of boosting vs boosting without covariates: 0.040 [0.033, 0.048] / [0.030, 0.050]

LSTM ablation: not in the run

Skill vs uncorrected by group (cell-equal; groups need >= 10 cells):

| Group | cells | Climatology (pooled) | Global rescale | Parametric e2e | Boosting | LSTM |
|---|---|---|---|---|---|---|
| Humid | 257 | 0.018 [-0.016, 0.054] | 0.097 [0.081, 0.114] | 0.126 [0.100, 0.153] | 0.180 [0.160, 0.202] | 0.193 [0.172, 0.216] |
| Dry subhumid | 113 | -0.078 [-0.137, -0.024] | 0.052 [0.026, 0.075] | 0.071 [0.035, 0.107] | 0.121 [0.092, 0.149] | 0.130 [0.102, 0.157] |
| Semi-arid | 217 | -0.127 [-0.162, -0.091] | 0.045 [0.029, 0.061] | 0.015 [-0.008, 0.037] | 0.074 [0.054, 0.094] | 0.079 [0.059, 0.098] |
| Arid | 30 | -0.334 [-0.511, -0.168] | -0.034 [-0.093, 0.026] | -0.214 [-0.343, -0.090] | -0.040 [-0.137, 0.044] | 0.008 [-0.053, 0.069] |
| DJF | 191 | 0.186 [0.107, 0.257] | 0.121 [0.092, 0.146] | 0.180 [0.120, 0.235] | 0.211 [0.156, 0.265] | 0.206 [0.158, 0.253] |
| MAM | 529 | 0.056 [0.006, 0.110] | 0.090 [0.072, 0.109] | 0.134 [0.101, 0.169] | 0.201 [0.171, 0.233] | 0.212 [0.181, 0.245] |
| JJA | 574 | -0.114 [-0.149, -0.078] | 0.036 [0.021, 0.050] | 0.019 [0.000, 0.039] | 0.078 [0.062, 0.094] | 0.093 [0.077, 0.110] |
| SON | 596 | -0.086 [-0.121, -0.055] | 0.093 [0.079, 0.107] | 0.063 [0.034, 0.090] | 0.131 [0.111, 0.151] | 0.135 [0.114, 0.155] |

τ error, valid fits (days), by group:

| Group | Uncorrected | Climatology (pooled) | Global rescale | Parametric e2e | Boosting | LSTM |
|---|---|---|---|---|---|---|
| all | -3.03 | 2.12 | -2.80 | 2.27 | -0.69 | 2.73 |
| Humid | -2.79 | 4.10 | -2.51 | 2.73 | -1.12 | 1.50 |
| Dry subhumid | -4.34 | 0.32 | -3.75 | 2.19 | -0.98 | 3.39 |
| Semi-arid | -3.08 | 0.49 | -3.00 | 2.20 | 0.03 | 4.00 |
| Arid | -3.34 | 2.10 | -1.19 | 2.41 | 0.45 | 1.79 |
| DJF | -0.49 | 10.22 | -0.45 | 11.45 | -0.37 | 1.55 |
| MAM | -4.96 | 3.37 | -4.30 | -0.56 | -0.85 | 1.78 |
| JJA | -2.80 | 1.96 | -2.42 | 0.44 | -0.52 | 2.60 |
| SON | -2.34 | 2.76 | -2.36 | 7.62 | -0.39 | 5.31 |

Input groups by RMSE rise when permuted (mean over folds; top 5 per model):

- Boosting: pet 5.4%, rain_antecedent 1.6%, vegetation 1.5%, product 1.1%, soil 0.5%
- Parametric e2e: product 17.9%, pet 5.8%, vegetation 1.9%, rain_window 1.3%, rain_antecedent 1.2%
- LSTM: pet 5.9%, product 5.7%, rain_antecedent 2.7%, vegetation 2.2%, soil 0.6%

Tuning: 2 extension round(s); final grids {"boosting": {"learning_rate": [0.01, 0.02, 0.05, 0.1], "max_leaf_nodes": [15, 31, 64], "min_samples_leaf": [20, 100, 500, 2500]}, "boosting_no_covariates": {"learning_rate": [0.01, 0.02, 0.05, 0.1], "max_leaf_nodes": [7, 15, 31], "min_samples_leaf": [20, 100]}, "parametric_end_to_end": {"lr": [0.001, 0.003, 0.01, 0.03, 0.1], "hidden": [32, 64]}, "sequence_lstm": {"lr": [3e-05, 0.0001, 0.0003, 0.001, 0.003], "hidden": [16, 32, 64, 128], "epochs": [20, 40, 80, 160]}}; unresolved edges {"sequence_lstm": {"lr": "low"}}

- Boosting, no covariates: 1: learning_rate=0.02, max_leaf_nodes=15, min_samples_leaf=20; 2: learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=100; 3: learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=20; 4: learning_rate=0.01, max_leaf_nodes=7, min_samples_leaf=20; 5: learning_rate=0.1, max_leaf_nodes=15, min_samples_leaf=100
- Boosting: 1: learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=500; 2: learning_rate=0.02, max_leaf_nodes=31, min_samples_leaf=100; 3: learning_rate=0.01, max_leaf_nodes=64, min_samples_leaf=2500; 4: learning_rate=0.02, max_leaf_nodes=15, min_samples_leaf=2500; 5: learning_rate=0.05, max_leaf_nodes=64, min_samples_leaf=500
- Parametric e2e: 1: lr=0.01, hidden=64; 2: lr=0.03, hidden=32; 3: lr=0.03, hidden=32; 4: lr=0.03, hidden=64; 5: lr=0.03, hidden=32
- LSTM: 1: lr=0.0003, hidden=128, epochs=20; 2: lr=0.0001, hidden=64, epochs=20; 3: lr=3e-05, hidden=128, epochs=80; 4: lr=3e-05, hidden=32, epochs=160; 5: lr=3e-05, hidden=64, epochs=80

## L4 surface

626 cells, 738 stations, 22614 windows; 80 CV blocks. Value [cell 95% CI] / [block 95% CI].

| Model | Traj. RMSE | Skill vs uncorrected | Skill vs climatology | τ error, valid fits (d) | τ error, all fits (d) |
|---|---|---|---|---|---|
| Uncorrected | 0.1916 | – | -0.370 [-0.421, -0.321] / [-0.489, -0.233] | -4.78 [-5.43, -4.18] / [-5.86, -3.31] | -4.54 [-4.96, -3.80] / [-5.28, -3.12] |
| Climatology (pooled) | 0.1399 | 0.270 [0.243, 0.296] / [0.189, 0.328] | – | 3.28 [2.43, 3.89] / [1.70, 6.05] | 3.40 [2.46, 4.08] / [1.70, 6.18] |
| Global rescale | 0.1290 | 0.327 [0.307, 0.346] / [0.261, 0.372] | 0.078 [0.065, 0.091] / [0.062, 0.097] | -3.52 [-4.00, -3.03] / [-4.30, -2.52] | -3.39 [-4.00, -2.71] / [-4.44, -2.43] |
| Parametric e2e | 0.1222 | 0.362 [0.341, 0.383] / [0.300, 0.410] | 0.126 [0.116, 0.137] / [0.110, 0.146] | 2.19 [1.65, 2.87] / [0.86, 4.04] | 2.51 [1.91, 3.21] / [1.21, 4.15] |
| Boosting | 0.1189 | 0.379 [0.359, 0.398] / [0.321, 0.424] | 0.150 [0.139, 0.160] / [0.137, 0.168] | -1.90 [-2.41, -1.46] / [-2.52, -1.32] | -1.84 [-2.51, -1.48] / [-2.57, -1.32] |
| LSTM | 0.1151 | 0.399 [0.381, 0.417] / [0.342, 0.441] | 0.177 [0.165, 0.189] / [0.163, 0.195] | 1.79 [1.38, 2.24] / [1.17, 2.31] | 2.03 [1.60, 2.51] / [1.53, 2.72] |
| Boosting, no covariates | 0.1251 | 0.347 [0.327, 0.366] / [0.285, 0.390] | 0.106 [0.094, 0.117] / [0.091, 0.124] | -1.03 [-1.46, -0.82] / [-1.57, -0.76] | -1.07 [-1.48, -0.86] / [-1.62, -0.75] |

Pairwise skill (row model vs column reference):

| Model | vs Global rescale | vs Parametric e2e | vs Boosting |
|---|---|---|---|
| Parametric e2e | 0.053 [0.041, 0.065] / [0.032, 0.076] | – | -0.028 [-0.037, -0.017] / [-0.041, -0.013] |
| Boosting | 0.078 [0.067, 0.088] / [0.061, 0.098] | 0.027 [0.017, 0.036] / [0.013, 0.039] | – |
| LSTM | 0.108 [0.097, 0.119] / [0.093, 0.124] | 0.058 [0.048, 0.068] / [0.044, 0.071] | 0.032 [0.025, 0.039] / [0.023, 0.040] |

RQ3, skill of boosting vs boosting without covariates: 0.050 [0.041, 0.059] / [0.035, 0.063]

LSTM ablation: not in the run

Skill vs uncorrected by group (cell-equal; groups need >= 10 cells):

| Group | cells | Climatology (pooled) | Global rescale | Parametric e2e | Boosting | LSTM |
|---|---|---|---|---|---|---|
| Humid | 267 | 0.127 [0.077, 0.175] | 0.194 [0.152, 0.232] | 0.240 [0.196, 0.278] | 0.270 [0.235, 0.302] | 0.287 [0.252, 0.319] |
| Dry subhumid | 113 | 0.328 [0.271, 0.378] | 0.386 [0.347, 0.421] | 0.417 [0.370, 0.458] | 0.431 [0.391, 0.466] | 0.451 [0.412, 0.486] |
| Semi-arid | 226 | 0.343 [0.307, 0.374] | 0.391 [0.366, 0.413] | 0.422 [0.393, 0.447] | 0.438 [0.410, 0.463] | 0.454 [0.427, 0.479] |
| Arid | 30 | 0.287 [0.153, 0.391] | 0.352 [0.279, 0.413] | 0.385 [0.299, 0.456] | 0.362 [0.264, 0.450] | 0.420 [0.344, 0.486] |
| DJF | 139 | 0.039 [-0.073, 0.144] | 0.049 [-0.056, 0.144] | 0.092 [-0.017, 0.189] | 0.164 [0.079, 0.247] | 0.171 [0.084, 0.247] |
| MAM | 481 | 0.221 [0.169, 0.268] | 0.242 [0.200, 0.279] | 0.299 [0.264, 0.332] | 0.332 [0.297, 0.364] | 0.345 [0.313, 0.377] |
| JJA | 590 | 0.275 [0.246, 0.302] | 0.321 [0.299, 0.341] | 0.370 [0.348, 0.389] | 0.380 [0.360, 0.399] | 0.400 [0.380, 0.420] |
| SON | 611 | 0.283 [0.252, 0.314] | 0.362 [0.340, 0.384] | 0.379 [0.349, 0.405] | 0.399 [0.374, 0.423] | 0.417 [0.391, 0.441] |

τ error, valid fits (days), by group:

| Group | Uncorrected | Climatology (pooled) | Global rescale | Parametric e2e | Boosting | LSTM |
|---|---|---|---|---|---|---|
| all | -4.78 | 3.28 | -3.52 | 2.19 | -1.90 | 1.79 |
| Humid | -3.29 | 5.96 | -2.64 | 2.72 | -2.55 | 1.14 |
| Dry subhumid | -7.00 | 1.25 | -4.15 | 2.19 | -1.10 | 3.71 |
| Semi-arid | -5.40 | 2.02 | -4.32 | 1.24 | -1.14 | 3.99 |
| Arid | -4.61 | 3.67 | -6.70 | 2.06 | -3.08 | -0.73 |
| DJF | -0.72 | 20.89 | -0.16 | 9.58 | -1.04 | 1.29 |
| MAM | -3.41 | 8.71 | -2.01 | -0.26 | -2.17 | 1.60 |
| JJA | -4.77 | 3.32 | -3.78 | 0.61 | -1.66 | 1.60 |
| SON | -4.20 | 3.76 | -3.17 | 8.25 | -1.57 | 2.61 |

Input groups by RMSE rise when permuted (mean over folds; top 5 per model):

- Boosting: rain_antecedent 5.0%, pet 4.3%, product 1.2%, vegetation 1.1%, soil 0.8%
- Parametric e2e: product 11.9%, rain_antecedent 4.6%, pet 4.5%, vegetation 2.8%, aridity 1.2%
- LSTM: rain_antecedent 7.9%, pet 7.0%, product 5.3%, vegetation 2.4%, soil 1.0%

Tuning: 2 extension round(s); final grids {"boosting": {"learning_rate": [0.01, 0.02, 0.05, 0.1], "max_leaf_nodes": [7, 15, 31], "min_samples_leaf": [20, 100, 500, 2500]}, "parametric_end_to_end": {"lr": [0.001, 0.003, 0.01, 0.03, 0.1], "hidden": [32, 64]}, "sequence_lstm": {"lr": [3e-05, 0.0001, 0.0003, 0.001, 0.003], "hidden": [16, 32, 64, 128], "epochs": [20, 40, 80, 160]}}; unresolved edges {"boosting": {"max_leaf_nodes": "high"}, "sequence_lstm": {"lr": "low"}}

- Boosting, no covariates: 1: learning_rate=0.1, max_leaf_nodes=15, min_samples_leaf=100; 2: learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=20; 3: learning_rate=0.02, max_leaf_nodes=15, min_samples_leaf=20; 4: learning_rate=0.1, max_leaf_nodes=15, min_samples_leaf=100; 5: learning_rate=0.01, max_leaf_nodes=31, min_samples_leaf=20
- Boosting: 1: learning_rate=0.01, max_leaf_nodes=31, min_samples_leaf=2500; 2: learning_rate=0.02, max_leaf_nodes=15, min_samples_leaf=100; 3: learning_rate=0.01, max_leaf_nodes=31, min_samples_leaf=500; 4: learning_rate=0.02, max_leaf_nodes=15, min_samples_leaf=500; 5: learning_rate=0.02, max_leaf_nodes=31, min_samples_leaf=2500
- Parametric e2e: 1: lr=0.01, hidden=64; 2: lr=0.03, hidden=32; 3: lr=0.03, hidden=64; 4: lr=0.01, hidden=64; 5: lr=0.03, hidden=32
- LSTM: 1: lr=3e-05, hidden=128, epochs=80; 2: lr=0.0001, hidden=64, epochs=40; 3: lr=0.0001, hidden=128, epochs=20; 4: lr=3e-05, hidden=64, epochs=80; 5: lr=3e-05, hidden=64, epochs=80

## L4 root zone

507 cells, 548 stations, 11213 windows; 75 CV blocks. Value [cell 95% CI] / [block 95% CI].

| Model | Traj. RMSE | Skill vs uncorrected | Skill vs climatology | τ error, valid fits (d) | τ error, all fits (d) |
|---|---|---|---|---|---|
| Uncorrected | 0.0717 | – | 0.011 [-0.023, 0.048] / [-0.066, 0.090] | -3.05 [-3.80, -2.10] / [-4.04, -1.53] | -2.39 [-3.53, -1.52] / [-3.94, -0.92] |
| Climatology (pooled) | 0.0725 | -0.011 [-0.050, 0.022] / [-0.099, 0.062] | – | 22.29 [19.98, 24.44] / [18.03, 32.37] | 22.31 [20.02, 24.49] / [18.03, 32.03] |
| Global rescale | 0.0638 | 0.110 [0.089, 0.128] / [0.059, 0.149] | 0.120 [0.101, 0.138] / [0.089, 0.150] | -0.39 [-1.81, 0.68] / [-2.10, 1.24] | -0.37 [-1.14, 0.44] / [-1.95, 1.07] |
| Parametric e2e | 0.0632 | 0.118 [0.087, 0.145] / [0.049, 0.178] | 0.128 [0.113, 0.143] / [0.099, 0.152] | 9.24 [8.08, 10.68] / [7.44, 11.05] | 9.39 [8.18, 11.00] / [7.55, 11.29] |
| Boosting | 0.0603 | 0.160 [0.134, 0.184] / [0.104, 0.210] | 0.169 [0.153, 0.186] / [0.146, 0.194] | -2.22 [-3.13, -1.36] / [-3.24, -1.26] | -1.74 [-2.66, -1.12] / [-2.69, -0.88] |
| LSTM | 0.0604 | 0.158 [0.133, 0.182] / [0.100, 0.206] | 0.167 [0.149, 0.186] / [0.142, 0.192] | 4.05 [2.80, 5.64] / [2.39, 5.89] | 5.07 [3.52, 6.24] / [3.14, 6.47] |
| Boosting, no covariates | 0.0626 | 0.128 [0.106, 0.149] / [0.077, 0.173] | 0.137 [0.121, 0.153] / [0.114, 0.164] | -3.61 [-4.62, -2.70] / [-4.40, -2.22] | -3.18 [-4.05, -2.07] / [-4.12, -1.66] |

Pairwise skill (row model vs column reference):

| Model | vs Global rescale | vs Parametric e2e | vs Boosting |
|---|---|---|---|
| Parametric e2e | 0.009 [-0.011, 0.029] / [-0.028, 0.041] | – | -0.050 [-0.066, -0.034] / [-0.077, -0.030] |
| Boosting | 0.056 [0.041, 0.070] / [0.032, 0.078] | 0.047 [0.033, 0.062] / [0.029, 0.071] | – |
| LSTM | 0.054 [0.040, 0.069] / [0.030, 0.075] | 0.045 [0.031, 0.059] / [0.029, 0.064] | -0.003 [-0.013, 0.008] / [-0.018, 0.009] |

RQ3, skill of boosting vs boosting without covariates: 0.037 [0.026, 0.046] / [0.019, 0.052]

LSTM ablation: not in the run

Skill vs uncorrected by group (cell-equal; groups need >= 10 cells):

| Group | cells | Climatology (pooled) | Global rescale | Parametric e2e | Boosting | LSTM |
|---|---|---|---|---|---|---|
| Humid | 206 | -0.203 [-0.254, -0.155] | -0.018 [-0.046, 0.009] | -0.054 [-0.085, -0.025] | 0.032 [0.016, 0.049] | 0.019 [-0.003, 0.040] |
| Dry subhumid | 87 | 0.000 [-0.071, 0.072] | 0.130 [0.088, 0.168] | 0.141 [0.084, 0.198] | 0.144 [0.096, 0.189] | 0.167 [0.123, 0.213] |
| Semi-arid | 199 | 0.139 [0.079, 0.201] | 0.201 [0.174, 0.229] | 0.255 [0.206, 0.302] | 0.273 [0.235, 0.313] | 0.269 [0.233, 0.307] |
| Arid | 24 | 0.025 [-0.102, 0.147] | 0.177 [0.093, 0.259] | 0.098 [-0.022, 0.219] | 0.146 [0.011, 0.268] | 0.157 [0.037, 0.271] |
| DJF | 70 | -0.112 [-0.229, -0.005] | -0.020 [-0.084, 0.042] | -0.062 [-0.157, 0.027] | 0.006 [-0.082, 0.084] | -0.013 [-0.105, 0.066] |
| MAM | 330 | -0.055 [-0.135, 0.017] | 0.039 [-0.003, 0.079] | 0.067 [0.010, 0.118] | 0.126 [0.079, 0.171] | 0.116 [0.070, 0.161] |
| JJA | 479 | 0.005 [-0.038, 0.047] | 0.107 [0.082, 0.133] | 0.142 [0.111, 0.173] | 0.176 [0.150, 0.202] | 0.181 [0.154, 0.208] |
| SON | 486 | -0.027 [-0.079, 0.021] | 0.140 [0.117, 0.163] | 0.117 [0.074, 0.160] | 0.176 [0.145, 0.204] | 0.154 [0.122, 0.183] |

τ error, valid fits (days), by group:

| Group | Uncorrected | Climatology (pooled) | Global rescale | Parametric e2e | Boosting | LSTM |
|---|---|---|---|---|---|---|
| all | -3.05 | 22.29 | -0.39 | 9.24 | -2.22 | 4.05 |
| Humid | 0.03 | 39.85 | 2.76 | 8.34 | -2.68 | 3.27 |
| Dry subhumid | -3.69 | 18.03 | -1.62 | 8.45 | -1.25 | 6.09 |
| Semi-arid | -7.24 | 16.71 | -4.03 | 9.64 | -1.37 | 5.95 |
| Arid | -8.57 | 19.16 | -8.14 | 15.12 | -1.72 | 2.89 |
| DJF | 1.35 | 62.26 | 5.87 | 21.19 | -0.10 | 2.23 |
| MAM | -1.05 | 53.78 | 3.38 | -0.10 | -0.24 | 7.18 |
| JJA | -4.49 | 23.26 | -1.74 | 5.87 | -3.15 | 3.79 |
| SON | -1.67 | 18.52 | 0.10 | 18.80 | -2.70 | 4.42 |

Input groups by RMSE rise when permuted (mean over folds; top 5 per model):

- Boosting: aridity 4.7%, pet 2.9%, rain_antecedent 1.3%, product 1.2%, soil 1.0%
- Parametric e2e: product 13.0%, pet 5.3%, aridity 4.4%, rain_window 2.2%, rain_antecedent 1.6%
- LSTM: product 7.1%, pet 5.6%, aridity 2.2%, rain_antecedent 2.1%, soil 0.5%

Tuning: 2 extension round(s); final grids {"boosting_no_covariates": {"learning_rate": [0.01, 0.02, 0.05, 0.1], "max_leaf_nodes": [3, 7, 15, 31], "min_samples_leaf": [20, 100]}, "parametric_end_to_end": {"lr": [0.0003, 0.001, 0.003, 0.01, 0.03], "hidden": [8, 16, 32, 64]}, "sequence_lstm": {"lr": [3e-05, 0.0001, 0.0003, 0.001, 0.003], "hidden": [16, 32, 64, 128], "epochs": [20, 40, 80, 160]}}; unresolved edges {"boosting_no_covariates": {"learning_rate": "high"}, "parametric_end_to_end": {"lr": "low"}, "sequence_lstm": {"hidden": "high", "epochs": "low"}}

- Boosting: 1: learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=20; 2: learning_rate=0.02, max_leaf_nodes=15, min_samples_leaf=20; 3: learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=20; 4: learning_rate=0.01, max_leaf_nodes=31, min_samples_leaf=100; 5: learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=100
- Boosting, no covariates: 1: learning_rate=0.1, max_leaf_nodes=7, min_samples_leaf=20; 2: learning_rate=0.1, max_leaf_nodes=3, min_samples_leaf=20; 3: learning_rate=0.05, max_leaf_nodes=7, min_samples_leaf=20; 4: learning_rate=0.1, max_leaf_nodes=7, min_samples_leaf=100; 5: learning_rate=0.05, max_leaf_nodes=7, min_samples_leaf=100
- Parametric e2e: 1: lr=0.0003, hidden=32; 2: lr=0.0003, hidden=32; 3: lr=0.0003, hidden=16; 4: lr=0.0003, hidden=16; 5: lr=0.001, hidden=8
- LSTM: 1: lr=0.0001, hidden=128, epochs=20; 2: lr=0.0001, hidden=128, epochs=20; 3: lr=0.0003, hidden=32, epochs=20; 4: lr=0.0001, hidden=128, epochs=20; 5: lr=0.0001, hidden=128, epochs=20

