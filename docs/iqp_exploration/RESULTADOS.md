# IQP-ZZ: reordenar diez descriptores y reducir a seis

## Alcance y condición exploratoria

Bundle: `results/iqp_exploration/full_20261208_repeat`. Las tres condiciones usan las mismas moléculas y particiones, preprocesamiento local, búsqueda original, selección por AUROC interna y umbrales propios desde OOF de entrenamiento. Original10 se reproduce antes de interpretar los cambios. No se entrenaron otras familias ni se ejecutó hardware.

El orden y los seis descriptores provienen de una figura descriptiva ya observada sobre Development completo. Este análisis no valida de manera insesgada una selección de variables: es una exploración retrospectiva de hipótesis fijas. Ambos conjuntos externos ya eran conocidos. El primer qubit no recibe una prioridad intrínseca.

## Interpretación de esta hipótesis fija

Reordenar diez aumenta AUROC media en 0.010027, pero sólo dos de cinco folds mejoran. La mayor diferencia está en el fold 4 (+0.065018); en tres folds el signo es negativo. AUPRC media cambia apenas +0.000637. No es una mejora consistente. En el holdout baja ligeramente AUROC/AUPRC, aunque el nuevo umbral de Development recupera siete tóxicos adicionales y añade siete falsos positivos.

Los seis descriptores reducen AUROC media en 0.055025 y AUPRC en 0.095530. AUPRC disminuye en los cinco folds. La sensibilidad Development agrupada aumenta, pero FP se duplican de 27 a 54 y MCC disminuye. En este holdout, sin embargo, seis recupera 7 tóxicos con 2 FP frente a 4 y 3 del original, y aumenta AUPRC de 0.463318 a 0.484928: es una mejora descriptiva de decisiones y AP en ese conjunto, coexistente con menor AUROC. No se oculta ese resultado favorable ni se extrapola como mejora global.

Ninguna variante detecta Ethiprole ni Isocycloseram en CR8. Reordenar añade un falso positivo de Fluoxapiprolin. La AUROC CR8 es 0.5 en las tres variantes; sólo hay dos positivos. El MLP balanceado que recuperaba Isocycloseram pertenece a otra familia y no se confunde con estos SVC IQP.

## Development

AUROC/AUPRC: media y SD muestral de cinco folds externos. BA/MCC y sensibilidad/especificidad: decisiones OOF agrupadas con umbral propio de cada fold.

| MODEL | AUROC_MEAN | AUROC_SD | AUPRC_MEAN | AUPRC_SD | POOLED_BA | POOLED_MCC | SENSITIVITY | SPECIFICITY | TP | TN | FP | FN |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| original10 | 0.712991 | 0.105589 | 0.645475 | 0.112158 | 0.654881 | 0.400012 | 0.364865 | 0.944898 | 81 | 463 | 27 | 141 |
| reordered10 | 0.723018 | 0.113685 | 0.646113 | 0.139097 | 0.649356 | 0.387221 | 0.355856 | 0.942857 | 79 | 462 | 28 | 143 |
| ranked6 | 0.657965 | 0.088189 | 0.549946 | 0.108732 | 0.652105 | 0.349031 | 0.414414 | 0.889796 | 92 | 436 | 54 | 130 |

## Diferencias emparejadas contra el original

Un delta positivo en sensibilidad no indica por sí solo mejora si disminuye especificidad; los cinco folds comparten entrenamiento. Se reportan signos y tamaños descriptivos, no pruebas de superioridad ni intervalos basados en cinco observaciones independientes.

| MODEL | METRIC | MEAN_DELTA | SD_DELTA | POSITIVE_FOLDS |
| --- | --- | --- | --- | --- |
| ranked6 | AUPRC | -0.095530 | 0.090306 | 0 |
| ranked6 | AUROC | -0.055025 | 0.090446 | 1 |
| ranked6 | BALANCED_ACCURACY | -0.005770 | 0.017067 | 2 |
| ranked6 | MCC | -0.057452 | 0.053877 | 0 |
| ranked6 | SENSITIVITY | 0.036835 | 0.088731 | 3 |
| ranked6 | SPECIFICITY | -0.048376 | 0.071043 | 1 |
| reordered10 | AUPRC | 0.000637 | 0.047320 | 3 |
| reordered10 | AUROC | 0.010027 | 0.031677 | 2 |
| reordered10 | BALANCED_ACCURACY | -0.007641 | 0.027556 | 1 |
| reordered10 | MCC | -0.018181 | 0.059798 | 1 |
| reordered10 | SENSITIVITY | -0.013220 | 0.050683 | 1 |
| reordered10 | SPECIFICITY | -0.002062 | 0.004610 | 0 |

## Evaluaciones externas retrospectivas

Holdout: 49 tóxicos y 132 no tóxicos. CR8: dos tóxicos y seis no tóxicos. Evaluación sin pesos; los umbrales se congelaron usando Development. Las métricas CR8 son descripciones de ocho casos, no estimaciones robustas poblacionales.

| MODEL | EVALUATION | THRESHOLD | AUROC | AUPRC | BALANCED_ACCURACY | MCC | SENSITIVITY | SPECIFICITY | TP | TN | FP | FN |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| original10 | historical_holdout | 0.383521 | 0.696197 | 0.463318 | 0.529453 | 0.135743 | 0.081633 | 0.977273 | 4 | 129 | 3 | 45 |
| reordered10 | historical_holdout | -0.028266 | 0.691868 | 0.455923 | 0.574366 | 0.206358 | 0.224490 | 0.924242 | 11 | 122 | 10 | 38 |
| ranked6 | historical_holdout | 0.974050 | 0.656153 | 0.484928 | 0.563853 | 0.261042 | 0.142857 | 0.984848 | 7 | 130 | 2 | 42 |
| original10 | CR8 | 0.383521 | 0.500000 | 0.392857 | 0.500000 | 0.000000 | 0.000000 | 1.000000 | 0 | 6 | 0 | 2 |
| reordered10 | CR8 | -0.028266 | 0.500000 | 0.392857 | 0.416667 | -0.218218 | 0.000000 | 0.833333 | 0 | 5 | 1 | 2 |
| ranked6 | CR8 | 0.974050 | 0.500000 | 0.333333 | 0.500000 | 0.000000 | 0.000000 | 1.000000 | 0 | 6 | 0 | 2 |

### CR8 por compuesto: 1=tóxico predicho

| name | LABEL | original10 | reordered10 | ranked6 |
| --- | --- | --- | --- | --- |
| Isotianil | 0 | 0 | 0 | 0 |
| Fluoxapiprolin | 0 | 0 | 1 | 0 |
| Ethiprole | 1 | 0 | 0 | 0 |
| Cyclobutrifluram | 0 | 0 | 0 | 0 |
| Isoprothiolane | 0 | 0 | 0 | 0 |
| Isocycloseram | 1 | 0 | 0 | 0 |
| Spiropidion | 0 | 0 | 0 | 0 |
| Florylpicoxamid | 0 | 0 | 0 | 0 |

### Parámetros y umbrales finales

| MODEL | FEATURES | PARAMS | THRESHOLD |
| --- | --- | --- | --- |
| original10 | MolLogP, MolWt, TPSA_SP, NumHDonors, NumRotatableBonds, NumAromaticRings, nHalogen, n_OP, LiPHEX_prediction, sasa002_frac_polar_hetero_only | {"C": 1.0, "feature_scale": 0.125, "interaction_strength": 1.0} | 0.383521 |
| reordered10 | n_OP, MolLogP, NumHDonors, NumRotatableBonds, TPSA_SP, sasa002_frac_polar_hetero_only, NumAromaticRings, MolWt, nHalogen, LiPHEX_prediction | {"C": 1.0, "feature_scale": 0.125, "interaction_strength": 1.0} | -0.028266 |
| ranked6 | n_OP, MolLogP, NumHDonors, NumRotatableBonds, TPSA_SP, sasa002_frac_polar_hetero_only | {"C": 10.0, "feature_scale": 0.125, "interaction_strength": 1.0} | 0.974050 |

## Geometría a escala fija

Este control usa escala 0.125 y fuerza ZZ=1 en las cuatro matrices, con escalado Development para diagnóstico, sin optimizar contra etiquetas externas. La escala fue seleccionada históricamente con supervisión. `same6_original_order` es una matriz diagnóstica, no un cuarto modelo predictivo evaluado.

| LEFT | RIGHT | CKA | RELATIVE_FROBENIUS_DELTA | MAX_ABSOLUTE_DELTA |
| --- | --- | --- | --- | --- |
| original10 | reordered10 | 0.999315 | 0.006014 | 0.130004 |
| original10 | ranked6 | 0.853753 | 0.163202 | 0.840307 |
| original10 | same6_original_order | 0.854242 | 0.163373 | 0.840362 |
| reordered10 | ranked6 | 0.854244 | 0.163473 | 0.841298 |
| reordered10 | same6_original_order | 0.853496 | 0.163715 | 0.841354 |
| ranked6 | same6_original_order | 0.999174 | 0.005532 | 0.126756 |

Reordenar diez cambia las interacciones; reducir a seis cambia además la información y la dimensión del espacio de estados. Por ello no se atribuye la diferencia a número de qubits solamente. Alta CKA no implica identidad de matrices, y un cambio geométrico no garantiza mejor clasificación.

## Reproducibilidad y revisión

`STATUS.json`, `ORIGINAL_REPRODUCTION.json`, archivos de auditoría/selección/OOF y el manifiesto documentan el trabajo ejecutado. Esta ejecución tiene 1293 fits y 0 advertencias capturadas. La repetición completa independiente verificó 19 artefactos científicos (13 CSV, tres modelos y tres matrices), que coinciden exactamente. Esto incluye repetición de entrenamiento, además de recarga de artefactos. El original se reproduce frente a los scores archivados con error máximo 4.44e-16 en los bundles de referencia de esta exploración.

La revisión independiente está en `INDEPENDENT_REVIEW.md`: verificó ambas ejecuciones, los 18 conjuntos de OOF para umbral, membresías/escalado, las métricas y las 567 predicciones externas por ejecución. Las pruebas físicas, de protocolo y de auditoría se ejecutaron sobre `tests`: 27 aprobadas. La carpeta `tmp` contiene una copia de prueba del repositorio previo y no debe incluirse en descubrimiento automático de tests.

Comandos desde la raíz: `python -m src.iqp_exploration --output-dir NUEVA_RUTA` para entrenamiento y `python -m src.iqp_exploration_report --run RUTA_COMPLETA` para este informe. `python -m src.iqp_geometry_control` reproduce el control geométrico. No sobrescribir bundles completados. Pruebas: `python -m pytest tests -q`.

## Línea separada: kernels entrenables

`TRAINABLE_KERNELS_RESEARCH.md` contiene la investigación bibliográfica y una propuesta gradual. No se presenta como experimento de entrenamiento ya ejecutado y no se mezcla con los dos cambios evaluados aquí.
