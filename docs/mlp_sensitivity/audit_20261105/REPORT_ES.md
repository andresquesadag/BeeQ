# Auditoría del nuevo PDF: detección de Isocycloseram y métricas del MLP

Fecha: 5 de noviembre de 2026. Alcance: verificar el PDF suministrado y los modelos, scores, umbrales y métricas locales de la sensibilidad MLP. No se entrenaron modelos ni se modificó el manuscrito.

## Dictamen

**La detección de Isocycloseram es real y reproducible para las dos variantes balanceadas guardadas. El nuevo PDF mezcla resultados del MLP original y del balanceado B.** La aritmética de los artefactos es coherente; el principal gap confirmado está en la sincronización del reporte y en la documentación del cambio experimental. Detectar este compuesto no demuestra una mejora global del clasificador.

PDF auditado: `C:/Users/johnn/Downloads/BeeQ (2).pdf`, ocho páginas, SHA256 `0bfb93a8cea64136a44cebeb2d44c8fddbaec14711466c75d4ef2608ab323765`.

Resultados de referencia: `results/mlp_sensitivity/full_20261009_v2`. La correspondencia numérica identifica la variante B como la fuente compatible con Table I y los nuevos conteos del holdout. El PDF no etiqueta esta variante; sin su fuente editorial no se demuestra cómo se ensambló el documento.

## Comprobación independiente

Se ejecutó `.venv/Scripts/python.exe docs/mlp_sensitivity/audit_20261105/recompute.py`.

- 32 archivos del manifiesto conservan sus hashes.
- Se recalcularon seis filas de métricas externas y 15 filas de métricas por fold, sin pesos de evaluación.
- Se verificaron 567 predicciones externas (543 de holdout y 24 de CR8) y 2.136 predicciones OOF anidadas, con cobertura y decisiones coherentes.
- Se cargaron los tres modelos guardados y se volvieron a calcular sus scores para ambos conjuntos externos: error máximo inferior a 1e-16 frente a CSV y decisiones idénticas.
- Se reprodujeron los tres umbrales finales mediante 712 predicciones internas de Development por variante. Una implementación independiente maximiza MCC, después BA, después menor valor absoluto del umbral y menor umbral numérico. No usa holdout ni CR8.
- No se reentrenó ni optimizó nada sobre los conjuntos externos. El paso anterior verifica artefactos guardados; no es un nuevo rerun del entrenamiento completo. La evidencia de la repetición completa previa permanece en `REPEAT_COMPARISON.json`.

Resultados verificables en `AUDIT.json`, `RECOMPUTED_EXTERNAL_METRICS.csv`, `RECOMPUTED_DEVELOPMENT.csv`, `CR8_RANKS_AND_DECISIONS.csv` y `CR8_AUROC_PAIRS.csv`.

## Qué cambió en Isocycloseram

| Variante | Score de Isocycloseram | Umbral de Development | Margen score-umbral | Decisión |
|---|---:|---:|---:|---|
| Original | 0.510647 | 0.524583 | -0.013936 | No tóxico, FN |
| A: pesos, parámetros originales | 0.576028 | 0.536224 | +0.039804 | Tóxico, TP |
| B: pesos y búsqueda repetida | 0.572987 | 0.528334 | +0.044653 | Tóxico, TP |

El umbral de B es ligeramente MAYOR que el original, no menor. La nueva clasificación se explica por el cambio del modelo y sus scores respecto del umbral seleccionado para esa variante; no por haber bajado el umbral para acertar el compuesto. Los scores de las variantes no se han demostrado calibrados como probabilidades de riesgo y su diferencia no es una medida de cambio biológico.

La detección también ocurre en A, con hiperparámetros originales fijos. Por ello no requiere exclusivamente la nueva configuración seleccionada en B. No obstante, comparar sólo original frente a B no aísla el balanceo: B cambia además los hiperparámetros seleccionados. Los efectos nativos de los pesos sobre stopping y regularización siguen incluidos en A.

## CR8: cómo pueden mejorar decisiones y empeorar AUROC/AUPRC

| Métrica CR8 | Original | A | B |
|---|---:|---:|---:|
| TP/FN/TN/FP | 0/2/5/1 | 1/1/4/2 | 1/1/4/2 |
| Sensibilidad | 0.000 | 0.500 | 0.500 |
| Especificidad | 0.833 | 0.667 | 0.667 |
| Exactitud | 0.625 | 0.625 | 0.625 |
| Balanced Accuracy | 0.417 | 0.583 | 0.583 |
| MCC | -0.218 | 0.149 | 0.149 |
| AUROC | 0.833 | 0.667 | 0.583 |
| AUPRC (average precision) | 0.583 | 0.450 | 0.367 |

Los cambios de decisión son exactamente dos: Isocycloseram pasa de FN a TP, y Fluoxapiprolin de TN a FP. Florylpicoxamid sigue siendo FP y Ethiprole sigue siendo FN. La exactitud permanece 5/8; BA y MCC cambian porque varía el reparto de aciertos entre clases.

La AUROC depende del orden completo de los scores, no del umbral. CR8 tiene 2×6=12 pares tóxico/no tóxico. El original ordena correctamente 10/12; A, 8/12; B, 7/12. En el original Isocycloseram y Ethiprole ocupan los puestos 2 y 3 por score descendente; en B, los puestos 3 y 5. Es posible no detectar ninguno al umbral y aun así ordenarlos relativamente bien.

En B, Fluoxapiprolin (no tóxico, score 0.574717) queda ligeramente por encima de Isocycloseram (0.572987); Florylpicoxamid también queda por encima (0.653233). Cualquier umbral sobre esos scores que incluya Isocycloseram también incluye esos dos falsos positivos. No sería correcto describir su recuperación como mejora de discriminación.

CR8 sólo tiene dos positivos: cambiar una decisión positiva altera sensibilidad 50 puntos porcentuales, y cada par afecta AUROC en 1/12 cuando no hay empates. No permite concluir superioridad consistente ni sensibilidad poblacional o regulatoria. El análisis es retrospectivo, pues los resultados externos originales ya se habían observado.

## Holdout: efecto y gap de transferencia que persiste

| Métrica | Original | A | B |
|---|---:|---:|---:|
| AUROC | 0.462430 | 0.481447 | 0.482066 |
| AUPRC | 0.302428 | 0.332075 | 0.329039 |
| Sensibilidad | 0.081633 | 0.224490 | 0.265306 |
| Especificidad | 0.969697 | 0.878788 | 0.833333 |
| TP/FN/TN/FP | 4/45/128/4 | 11/38/116/16 | 13/36/110/22 |
| MCC | 0.110965 | 0.128810 | 0.110975 |

De original a B hay 9 tóxicos recuperados netos más y 18 falsos positivos netos más. Los totales no prueban que todos los TP originales sean un subconjunto de los nuevos TP. MCC prácticamente no cambia. El aumento de sensibilidad tiene un costo real en especificidad.

Development B: AUROC media 0.679238 ± SD 0.099729, AUPRC 0.594170 ± 0.111923. BA/MCC agrupados 0.632184/0.337587. Estas cifras coinciden con Table I nueva. La diferencia descriptiva entre media de AUROC externa de Development y AUROC de holdout es 0.197172; no debe confundirse con una prueba estadística de deterioro ni con una comparación de estimandos idénticos. El holdout conserva discriminación cercana al azar. Development B recupera 75/222 tóxicos, exactamente el total original, y aumenta FP de 15 a 36. No hay una mejora general consistente.

## Discrepancias verificadas del PDF

| Ubicación | Hallazgo | Corrección necesaria si MLP significa B |
|---|---|---|
| Abstract, p. 1 | Rango de AUROC holdout empieza en 0.462 (MLP), valor original. | 0.482–0.706 para los seis modelos con B. Si se conserva 0.462, etiquetarlo explícitamente como baseline original adicional. |
| Table I, p. 4 | MLP 0.679±0.100 / 0.594±0.112 / BA 0.632 / MCC 0.338. | Numéricamente correcto para B; etiquetar variante y procedencia retrospectiva. |
| Results III-B, p. 5 | Une Development 0.679 de B, AUROC holdout 0.462 original y AUPRC holdout 0.329 de B en una misma descripción del MLP. | AUROC holdout B = 0.482, o presentar columnas separadas original/B. |
| Fig. 2, p. 5 | Revisión visual: MLP conserva puntos de folds originales y cruces externos originales (~0.462 AUROC y ~0.302 AUPRC), en desacuerdo con Table I y el texto parcialmente actualizado. | Regenerar toda la fila MLP: cinco puntos, media, SD y cruz de holdout en ambos paneles desde B. No basta mover una cruz. |
| Fig. 4A, p. 7, y III-E, p. 6 | Isocycloseram correcto, Ethiprole incorrecto, Fluoxapiprolin y Florylpicoxamid FP. | Coherente con las decisiones de A y B; los conteos solos no distinguen ambas. Identificar B por el resto de resultados. |
| Methods II-D, p. 3 | Describe scaler, ReLU, Adam y búsqueda, pero no declara pesos del MLP, fórmula local, variante original/balanceada ni versión instalada. | Incorporar entrenamiento ponderado y distinguir historia original y ampliación retrospectiva. |
| Methods II-D y declaraciones generales | Afirma freeze previo a evaluación sin aclarar que la nueva elección de análisis sigue a la observación de los resultados originales externos. | Distinguir congelación dentro del rerun de independencia prospectiva. |
| III-E, p. 6 | Mantiene la expresión «these two external false negatives», aunque el MLP ya acierta Isocycloseram. | Referirse a los dos compuestos tóxicos y especificar para qué modelos siguen siendo FN. |

Para Fig. 2, los cinco valores correctos de B son AUROC [0.535825, 0.645469, 0.780835, 0.667547, 0.766513] y AUPRC [0.450419, 0.532285, 0.630842, 0.607962, 0.749341]. La figura actual muestra, por ejemplo, un fold AUROC MLP próximo a 0.489, compatible con el original y ausente en B. La inspección se hizo sobre las páginas 4–7 renderizadas del PDF, no sólo sobre texto extraído.

## Corrección mínima científicamente defendible

1. Identificar `MLP balanced B` donde se haya reemplazado la fila principal; conservar original y A en suplemento y declarar qué pregunta responde cada contraste.
2. Sincronizar Abstract, Results, Table I, Fig. 2 y la tabla externa con una única variante explícita. La AUROC 0.462 no puede representar B.
3. Añadir pesos de entrenamiento, cálculo local, umbrales congelados y condición retrospectiva en Methods.
4. Reportar conjuntamente TP recuperado y FP añadido en CR8, así como AUROC/AUPRC descriptivas o una explicación clara de que no se está afirmando mejor ranking.
5. Evitar atribuir a nueva información toxicológica, a expansión de X10 o a generalización mejorada lo que demuestra sólo una decisión de un modelo distinto.

`CORRECTIONS_EN.md` contiene bloques propuestos. Son propuestas para revisión, no ediciones aplicadas al PDF ni a las fuentes.

## Límite de esta auditoría y hallazgo separado

El PDF también introduce una nueva Table II y afirma haber reejecutado seis representaciones alternativas. Eso no formó parte de la sensibilidad MLP previa; no se encontraron artefactos locales correspondientes en esta revisión. No se califica esas cifras como falsas: su procedencia y compatibilidad quedan sin verificar. El DOI Zenodo citado por este PDF y su URL de registro se intentaron abrir y no fueron accesibles con la herramienta web disponible; ese fallo no demuestra que el depósito no exista. Un suplemento o campaña externa podría aportar la evidencia que no está en el workspace.

No se encontró la fuente editorial exacta de `BeeQ (2).pdf`; la fuente `manuscript/final_revision/BeeQ_FINAL.tex` corresponde a la revisión reconstruida anterior, con otro título y estructura. No se modifica esa fuente suponiendo que sea la del PDF recién suministrado.

El gap confirmado es doble: **reporte desincronizado entre variantes** y **transferencia predictiva débil que el balanceo no resuelve**. La detección adicional no es una anomalía numérica de los modelos guardados.
