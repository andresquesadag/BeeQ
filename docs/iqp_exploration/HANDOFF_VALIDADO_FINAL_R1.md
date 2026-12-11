# Handoff final: validación y corrección del barrido R1 de BeeQ

**Alcance:** validación del estudio recibido, sin introducir nuevas familias ni aprender parámetros del circuito. Las familias «parametrizadas» de R1 tienen mapas fijos y búsqueda de hiperparámetros; no son kernels variacionales ya entrenados. La comparación principal solicitada se centra en Development. Los resultados externos se conservan y verifican como registro, no seleccionan el siguiente experimento.

## 1. Dictamen y fuentes de verdad

El material recibido fue preservado antes de editar el runner o corregir textos en `results/r1_validation_20261210/received_snapshot`. Los bundles antiguos no se sobrescriben. El manifiesto original no debe leerse como dictamen final: varias afirmaciones eran demasiado categóricas, había un recuento incorrecto de CR8 y faltaban artefactos necesarios para reproducir todas las decisiones internas.

Bundle auditado: `results/parametrized_validation_20261210_full`.
Repetición independiente: `results/parametrized_validation_20261210_repeat`.
Auditoría: `results/r1_validation_20261210/INDEPENDENT_AUDIT.json`.
Protocolo y análisis adicionales: `VALIDATION_R1_INDEPENDENT.md` y `REVISION_CIENTIFICA_R1.md`.

La validación de los bundles actuales no reconstruye mágicamente el código exacto de ejecuciones históricas cuyos hashes no corresponden a los archivos recibidos. Esa limitación se conserva; la corrección consiste en ejecuciones nuevas con fuentes y artefactos registrados, no en reemplazar los hashes antiguos.

## 2. Qué se comprobó y qué cambió

- Se mantuvieron moléculas, X10, particiones 5×4 por clusters, semillas, grids, SVC balanceado, métrica de selección y regla de umbral. No se entrenó una familia nueva para esta validación.
- Se reconstruyeron los 336 casos únicos: 12 familias × 28 representaciones. Los 30 brazos lógicos contienen dos duplicados que no se reajustan. Son 1.680 filas de folds externos de validación anidada en Development y 672 filas de métricas de los conjuntos externos.
- Se añadieron registros internos auditables de particiones/escalado, predicciones OOF para umbral y modelos finales, y congelación persistida previa al scoring externo. Consultar el esquema y comprobaciones efectivas en la auditoría, no sólo los comentarios del código.
- La repetición se compara con la primera ejecución y con los tres bundles predictivos recibidos. Las diferencias y tolerancias se documentan en la evidencia; no se ajustan resultados para obligar coincidencia.
- Se repitió la geometría y se extendió la comparación de orden a todas las escalas declaradas, con los mismos descriptores en ambos lados y sin entrenamiento ni selección predictiva.
- Los tests de construcción densa, PSD, observables, simetrías y heurística de ancho se complementan con auditorías de datos y decisiones. Que pasen los tests físicos no era suficiente para validar todo el pipeline.

Se completaron 379,232 ajustes entre las dos ejecuciones completas y 54 tests. La comparación independiente de las siete tablas globales incluye valores numéricos y las identidades de parámetros/variables. La repetición coincide también byte a byte en los 12 archivos científicos comparados por condición —4.032 en total—, incluidos los 336 modelos finales. Los detalles y tolerancias están en el registro de validación.

Archivos principales: `src/parametrized_sweep.py` incorpora los registros locales y la frontera de congelación; `src/parametrized_artifacts.py` guarda el modelo portable; `src/parametrized_audit.py` verifica semántica y scores; `src/r1_compare_artifacts.py` compara tablas; `src/r1_geometry_replay.py` y `src/r1_order_scale_validation.py` verifican geometría; `src/r1_numerical_order_audit.py` investiga el control numérico. `src/parametrized_sweep_report.py`, `src/r1_final_handoff.py` y `src/r1_validation_report.py` derivan figuras, tablas y documentos sin reajustar los modelos principales. `tests/test_parametrized_audit.py` añade las comprobaciones semánticas. Los manifiestos de ejecución contienen las versiones efectivas, aunque el código de documentación se haya completado después.

## 3. Qué se obtuvo: comparación justa en Development

Development contiene 712 moléculas: 222 positivas y 490 negativas. AUROC/AUPRC son medias de los cinco folds con desviación estándar muestral; AUPRC usa `average_precision_score`, conforme al protocolo. MCC y TP/FP corresponden a OOF agrupadas con los umbrales propios de cada fold. Las diferencias entre familias comparan el mismo conjunto y orden de descriptores. El presupuesto es 16 candidatos salvo los dos grids proyectados ampliados de 48, que deben reportarse por separado.

| FAMILY | ARM | QUBITS | AUROC_MEAN | AUROC_SD | AUPRC_MEAN | AUPRC_SD | POOLED_MCC | TP | FP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| fidelity_noentangle | ranked | 2 | 0.722646 | 0.123455 | 0.662354 | 0.144302 | 0.446614 | 86 | 21 |
| fidelity_reupload | ranked | 2 | 0.739941 | 0.110274 | 0.657828 | 0.150080 | 0.451336 | 85 | 19 |
| iqp_zz | ranked | 2 | 0.735430 | 0.108023 | 0.633878 | 0.136846 | 0.433966 | 84 | 22 |
| projected_local | ranked | 2 | 0.746531 | 0.115787 | 0.653982 | 0.150903 | 0.442274 | 86 | 22 |
| projected_local_noentangle | ranked | 2 | 0.761348 | 0.092336 | 0.653087 | 0.156427 | 0.450509 | 88 | 22 |
| projected_median | ranked | 2 | 0.759413 | 0.095623 | 0.655905 | 0.156613 | 0.446136 | 89 | 24 |
| rbf_fixed | ranked | 2 | 0.737888 | 0.114600 | 0.624195 | 0.149937 | 0.446614 | 86 | 21 |
| rbf_median | ranked | 2 | 0.756648 | 0.093857 | 0.658947 | 0.155125 | 0.413022 | 78 | 21 |
| fidelity_noentangle | ranked | 6 | 0.681159 | 0.101069 | 0.555106 | 0.114081 | 0.324540 | 90 | 59 |
| fidelity_reupload | ranked | 6 | 0.659998 | 0.083946 | 0.532484 | 0.092379 | 0.337457 | 93 | 59 |
| iqp_zz | ranked | 6 | 0.657965 | 0.088189 | 0.549946 | 0.108732 | 0.349031 | 92 | 54 |
| projected_local | ranked | 6 | 0.675500 | 0.106950 | 0.572386 | 0.149348 | 0.389228 | 85 | 34 |
| projected_local_noentangle | ranked | 6 | 0.675405 | 0.106762 | 0.572971 | 0.148563 | 0.371119 | 86 | 40 |
| projected_median | ranked | 6 | 0.677405 | 0.105077 | 0.569591 | 0.151175 | 0.374142 | 85 | 38 |
| rbf_fixed | ranked | 6 | 0.671741 | 0.088088 | 0.572414 | 0.093734 | 0.380684 | 94 | 47 |
| rbf_median | ranked | 6 | 0.670422 | 0.095741 | 0.561170 | 0.123888 | 0.392457 | 91 | 40 |
| fidelity_noentangle | original | 10 | 0.727251 | 0.103840 | 0.654371 | 0.101251 | 0.433700 | 88 | 26 |
| fidelity_reupload | original | 10 | 0.698355 | 0.113398 | 0.631727 | 0.102940 | 0.425342 | 85 | 25 |
| iqp_zz | original | 10 | 0.712991 | 0.105589 | 0.645475 | 0.112158 | 0.400012 | 81 | 27 |
| projected_local | original | 10 | 0.694350 | 0.081013 | 0.605452 | 0.140116 | 0.382738 | 87 | 38 |
| projected_local_noentangle | original | 10 | 0.696134 | 0.079868 | 0.612533 | 0.133374 | 0.391714 | 95 | 45 |
| projected_median | original | 10 | 0.677295 | 0.059521 | 0.565471 | 0.107162 | 0.320203 | 89 | 59 |
| rbf_fixed | original | 10 | 0.710554 | 0.108430 | 0.640413 | 0.106670 | 0.405481 | 87 | 32 |
| rbf_median | original | 10 | 0.726139 | 0.112715 | 0.649017 | 0.135933 | 0.404887 | 85 | 30 |
| fidelity_noentangle | ranked | 10 | 0.727251 | 0.103840 | 0.654378 | 0.101239 | 0.425546 | 88 | 28 |
| fidelity_reupload | ranked | 10 | 0.707983 | 0.105722 | 0.636818 | 0.098352 | 0.416953 | 84 | 26 |
| iqp_zz | ranked | 10 | 0.723018 | 0.113685 | 0.646113 | 0.139097 | 0.387221 | 79 | 28 |
| projected_local | ranked | 10 | 0.695793 | 0.081868 | 0.614292 | 0.135515 | 0.374768 | 86 | 39 |
| projected_local_noentangle | ranked | 10 | 0.696134 | 0.079868 | 0.612533 | 0.133374 | 0.391714 | 95 | 45 |
| projected_median | ranked | 10 | 0.686952 | 0.083349 | 0.599675 | 0.130926 | 0.358829 | 84 | 41 |
| rbf_fixed | ranked | 10 | 0.710554 | 0.108430 | 0.640413 | 0.106670 | 0.405481 | 87 | 32 |
| rbf_median | ranked | 10 | 0.726139 | 0.112715 | 0.649017 | 0.135933 | 0.404887 | 85 | 30 |

### Diferencias emparejadas de AUROC contra IQP con la misma representación

| REPRESENTATION | FAMILY | DELTA_AUROC | SD_DELTA | FOLDS_POSITIVE |
| --- | --- | --- | --- | --- |
| original_d10 | fidelity_reupload | -0.014636 | 0.034137 | 2 |
| original_d10 | projected_median | -0.035696 | 0.088665 | 3 |
| original_d10 | projected_local | -0.018641 | 0.081158 | 3 |
| original_d10 | fidelity_noentangle | 0.014260 | 0.023772 | 4 |
| original_d10 | projected_local_noentangle | -0.016857 | 0.079740 | 3 |
| original_d10 | rbf_median | 0.013148 | 0.033770 | 4 |
| original_d10 | rbf_fixed | -0.002437 | 0.035684 | 2 |
| ranked_d10 | fidelity_reupload | -0.015035 | 0.045448 | 3 |
| ranked_d10 | projected_median | -0.036066 | 0.070490 | 2 |
| ranked_d10 | projected_local | -0.027225 | 0.084243 | 2 |
| ranked_d10 | fidelity_noentangle | 0.004233 | 0.012440 | 3 |
| ranked_d10 | projected_local_noentangle | -0.026884 | 0.077182 | 2 |
| ranked_d10 | rbf_median | 0.003121 | 0.003641 | 4 |
| ranked_d10 | rbf_fixed | -0.012464 | 0.021106 | 1 |
| ranked_d06 | fidelity_reupload | 0.002033 | 0.038653 | 2 |
| ranked_d06 | projected_median | 0.019440 | 0.062513 | 4 |
| ranked_d06 | projected_local | 0.017534 | 0.068551 | 4 |
| ranked_d06 | fidelity_noentangle | 0.023194 | 0.092757 | 2 |
| ranked_d06 | projected_local_noentangle | 0.017440 | 0.068933 | 4 |
| ranked_d06 | rbf_median | 0.012457 | 0.054003 | 3 |
| ranked_d06 | rbf_fixed | 0.013776 | 0.067625 | 2 |
| ranked_d02 | fidelity_reupload | 0.004511 | 0.017312 | 2 |
| ranked_d02 | projected_median | 0.023983 | 0.021951 | 5 |
| ranked_d02 | projected_local | 0.011101 | 0.053251 | 4 |
| ranked_d02 | fidelity_noentangle | -0.012784 | 0.046819 | 2 |
| ranked_d02 | projected_local_noentangle | 0.025918 | 0.025458 | 5 |
| ranked_d02 | rbf_median | 0.021218 | 0.022001 | 5 |
| ranked_d02 | rbf_fixed | 0.002458 | 0.012141 | 3 |

Con diez originales, la recarga entrelazada y el proyectado principal no superan la AUROC media del IQP. El control de recarga sin CZ es competitivo; eso motiva estudiar la transformación local, sin afirmar que toda interacción sea inútil. Los cambios de decisión al umbral pueden ser favorables aun cuando AUROC disminuye.

Con seis, el proyectado mejora frente al IQP de seis, pero no todos los componentes mejoran simultáneamente: reduce falsos positivos y también puede perder verdaderos positivos. El contraste debe reportar ranking y decisiones por separado.

Con dos primeros descriptores del ranking (`n_OP` y `MolLogP`), el proyectado muestra una señal favorable contra IQP con esas mismas dos entradas. Su posición dentro de un barrido extenso se eligió retrospectivamente: no es una estimación insesgada de un ganador global ni prueba de que dos sea el número óptimo de qubits.

El RBF de ancho adaptativo sobre esas mismas dos entradas obtiene AUROC 0.756648 y AUPRC 0.658947, frente a 0.759413 y 0.655905 del proyectado. La diferencia de AUROC es +0.002765; no prueba superioridad estadística. Las decisiones OOF son TP/FP=78/21 en RBF frente a 89/24 en el proyectado. Ese contraste más exigente evita atribuir al componente cuántico una ganancia demostrada sólo respecto del IQP. El archivo `R1_VALIDATED_ALL_ARMS.csv` conserva los 360 brazos lógicos, con sus duplicados identificables; no son 360 experimentos independientes.

## 4. Geometría: corrección de la conclusión sobre el orden

El archivo original de CKA entre representaciones se calculó en la escala ancla 0.125. No justificaba extender «CKA ≥ 0.9986» a todo el barrido de escala. Recalculamos 200 comparaciones de orden puro: cinco familias × diez tamaños × cuatro escalas.

| FAMILY | SCALE | MIN_CKA_OVER_D |
| --- | --- | --- |
| fidelity_noentangle | 0.125000 | 1.000000 |
| fidelity_noentangle | 0.250000 | 1.000000 |
| fidelity_noentangle | 0.500000 | 1.000000 |
| fidelity_noentangle | 1.000000 | 1.000000 |
| fidelity_reupload | 0.125000 | 0.999592 |
| fidelity_reupload | 0.250000 | 0.995439 |
| fidelity_reupload | 0.500000 | 0.966433 |
| fidelity_reupload | 1.000000 | 0.796788 |
| iqp_zz | 0.125000 | 0.998791 |
| iqp_zz | 0.250000 | 0.996296 |
| iqp_zz | 0.500000 | 0.961526 |
| iqp_zz | 1.000000 | 0.747890 |
| projected_local | 0.125000 | 0.999928 |
| projected_local | 0.250000 | 0.998141 |
| projected_local | 0.500000 | 0.965804 |
| projected_local | 1.000000 | 0.764604 |
| projected_median | 0.125000 | 0.999953 |
| projected_median | 0.250000 | 0.998700 |
| projected_median | 0.500000 | 0.971034 |
| projected_median | 1.000000 | 0.789859 |

El orden puede importar geométricamente más a escalas altas. Esa observación no demuestra que ayude a predecir. Tampoco un kernel casi igual a escala pequeña implica invariancia matemática exacta. Para estados separables y para simetrías como invertir una cadena homogénea sí hay invariancias que deben comprobarse como controles.

### Diferencias numéricas en un control invariante

La invariancia matemática del kernel no garantiza identidad numérica de todo el pipeline. En `fidelity_noentangle`, diez variables, los dos órdenes tienen la misma AUROC media, pero FP OOF cambia de 26 a 28. Ocho ajustes diagnósticos reprodujeron los cuatro folds internos del primer fold externo: la diferencia máxima entre matrices Gram fue 5.22e-15, mientras la diferencia entre scores OOF internos llegó a 0.000797087. El SVC original usa tolerancia 0.001; la optimización discreta del umbral selecciona 0.289512 frente a 0.131441. La diferencia se reproduce sin CZ y no constituye evidencia de una interacción cuántica ni de un beneficio físico del orden.

No se redondearon scores ni se cambió silenciosamente el optimizador para forzar igualdad. Se conserva el resultado histórico y se registra esta sensibilidad numérica en `results/r1_validation_20261210/numerical_invariance_v2`. Canonicalizar el orden en controles invariantes o estudiar tolerancias del solver debe hacerse como control explícito futuro y aplicarse de forma comparable.

## 5. Afirmaciones que se retiran o restringen

| Afirmación recibida | Redacción respaldada |
|---|---|
| El orden no importa en ningún tamaño ni familia | Su efecto depende de escala/encoder; no se observa una ganancia predictiva general y consistente por reordenar. |
| La mezcla no conmutante está refutada | La contribución observada de CZ es heterogénea y a menudo pequeña en este diseño; no se demuestra inutilidad universal. |
| Eta=0 y eta=1 son indistinguibles | El bloque de correlaciones tiene efectos pequeños bajo la normalización y escala estudiadas; equivalencia requiere definir tolerancias y evaluar diferencias, no sólo alta CKA. |
| No hay ninguna ventaja cuántica | No se establece una ventaja predictiva consistente sobre los controles clásicos incluidos; el estudio no prueba imposibilidad general ni ventaja computacional. |
| El rendimiento viene de expansión dimensional de d a 3d | Un mapa clásico no lineal sobre observables es un control fuerte. Las 3d coordenadas no son 3d dimensiones independientes ni información nueva. |
| El rango efectivo prueba efecto de dimensión y no de subconjunto | Cambiar prefijos mezcla información y conexiones inducidas; dos rangos parecidos no identifican causalidad. |
| Distribución de signos indistinguible de una moneda | Se reportan signos, empates y tamaños descriptivos; no se hizo una prueba válida de esa equivalencia. |
| CR8 tiene dos positivos y diez negativos | CR8 tiene ocho moléculas: dos positivas y seis negativas. |

Los brazos `ranked` y `ranked_original` mantienen el mismo conjunto para estudiar orden, pero al comparar subconjuntos diferentes también cambian aristas inducidas. No llamar «efecto puro de información» a ese segundo contraste. Con hiperparámetros seleccionados separadamente, el contraste mide el cambio del pipeline completo, no sólo una puerta aislada.

## 6. Qué no se obtuvo

No se identificó un número óptimo general de descriptores/qubits. No se validó selección de variables anidada: el ranking proviene de todo Development observado. No se entrenaron parámetros variacionales, no hubo hardware ni evaluación prospectiva nueva. No se demostró equivalencia universal de familias ni una explicación causal toxicológica de los observables.

No se verificó una ley asintótica de concentración exponencial. Más dimensiones de estado, más entrelazamiento o mayor rango efectivo no significan automáticamente más información útil. Las diferencias entre prefijos de descriptores no son una prueba limpia del efecto de recursos cuánticos.

## 7. Siguientes pasos y preguntas, sin ejecución implícita

1. Congelar una comparación pequeña en las mismas dos entradas: IQP, proyectado y sus controles locales/separables, con reglas de ancho y presupuesto explícitas. Distinguir lo que aporta el encoder de lo que aporta la lectura.
2. Contrastar `n_OP` y su combinación con `MolLogP` contra una regla o modelo clásico simple bajo los mismos folds. Pregunta: ¿el kernel aporta más que una transformación de una señal indicadora dominante?
3. Estudiar escalas y acoplamientos por separado, sin aumentar simultáneamente profundidad, dimensionalidad y número de candidatos. La ventana donde cambia la geometría no debe elegirse mirando una métrica externa.
4. Si se aprende un kernel, empezar con pocos parámetros y reaprenderlos dentro de cada fit interno. No optimizar una única matriz usando las etiquetas de todo Development antes de CV.
5. Para conclusiones nuevas sobre elección de variables, repetir la selección dentro del entrenamiento. Mientras se conserven los prefijos del ranking conocido, etiquetar los resultados como exploratorios.

Preguntas abiertas: ¿cuánta señal complementaria aportan los descriptores menos informativos individualmente? ¿La lectura local produce mejor sesgo inductivo que el overlap completo en representaciones pequeñas? ¿Qué efectos de CZ persisten a ancho controlado y parámetros fijos? ¿Son estables entre folds las conexiones o escalas que se pudieran aprender?

## 8. Reproducción y localización

Consultar comandos exactos y límites ejecutados en `VALIDATION_R1_INDEPENDENT.md` y los archivos STATUS/configuración de ambos bundles. La geometría de orden se reproduce con `python -m src.r1_order_scale_validation --output-dir NUEVA_RUTA`. Este handoff se genera sin entrenamiento mediante `python -m src.r1_final_handoff --run BUNDLE --repeat REPETICION --audit AUDITORIA_JSON`.

Estado del runner: `complete`. Estado de la auditoría independiente: `passed`. Los estados se leen de artefactos, no se infieren de que existan CSV. Cualquier límite histórico de procedencia y cualquier discrepancia numérica debe permanecer visible en los registros enlazados.

Destino de publicación: rama `codex/iqp-order-six-exploration`, sin merge a `main`; el historial y el remoto de Git registran el estado del commit y su publicación. El manifiesto final de entrega es `results/r1_validation_20261210/FINAL_DELIVERY_MANIFEST.csv`. Los documentos antiguos remiten a esta versión y sus textos íntegros permanecen en la copia recibida. No hay ejecuciones predictivas pendientes para este alcance; siguen abiertos la recuperación de fuentes históricas y los experimentos futuros propuestos.
