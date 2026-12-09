# Revisión independiente de la exploración IQP-ZZ

## Alcance y separación de preguntas

La comparación tiene tres variantes: diez descriptores en orden original,
diez en el orden fijado por el gráfico descriptivo de la presentación y seis
descriptores seleccionados como el prefijo de ese orden. Los modelos son SVC
con kernel de fidelidad IQP-ZZ exacto; no se introduce hardware.

El orden exploratorio es n_OP, MolLogP, NumHDonors, NumRotatableBonds, TPSA_SP,
sasa002_frac_polar_hetero_only, NumAromaticRings, MolWt, nHalogen y
LiPHEX_prediction. Seis entradas corresponden a seis qubits y estados de 64
amplitudes, frente a 1.024 para diez. Esto no promete una reducción idéntica
del tiempo total: siguen existiendo búsqueda SVC, matrices de pares y auditoría.

### Límites interpretativos obligatorios

- El gráfico usa señal univariada observada en Development completo. Este
  orden y este subconjunto son hipótesis retrospectivas, no una selección de
  variables anidada y libre de la información de los folds externos.
- Una AUROC univariada mayor no establece importancia condicional ni ausencia
  de interacciones útiles en los descriptores descartados.
- El primer qubit no tiene prioridad predictiva intrínseca. Los extremos de
  una cadena tienen un vecino y los interiores dos; las parejas determinan
  los términos ZZ. Ordenar señal univariada no optimiza esas parejas.
- Revertir toda la cadena es una simetría: cambia el nombre de los qubits,
  pero no el kernel. Una nueva variante debe cambiar realmente las adyacencias.
- Diez reordenados frente a diez originales mantiene la información marginal
  y cambia las parejas. Si además se retoca la escala seleccionada, la
  diferencia observada incluye esa selección; la geometría debe contrastarse
  también a parámetros comunes.
- Seis frente a diez cambia información y grafo simultáneamente. No permite
  atribuir una diferencia sólo al número de qubits o sólo al reordenamiento.
  Un futuro factorial incluiría seis en orden original y seis reordenados,
  además de controles sin ZZ y kernels clásicos sobre el mismo subconjunto.
- El holdout histórico y CR8 ya fueron observados. Ni un freeze posterior ni
  un split reproducible los convierten en nuevas pruebas prospectivas.

## Controles independientes ejecutados

`python -m pytest tests/test_iqp_exploration.py -q`: cinco pruebas iniciales
aprobadas antes de disponer del runner nuevo.

1. Product y RBF isotrópico no cambian al permutar las mismas entradas.
2. IQP-ZZ no cambia al invertir la cadena completa.
3. Una permutación que cambia vecinos altera IQP-ZZ con ZZ; sin interacción,
   se recupera la invariancia a permutaciones.
4. Seis qubits producen estados normalizados, Gram simétrica, diagonal uno,
   espectro no negativo dentro de tolerancia y cross-kernel consistente con
   las submatrices del Gram completo.
5. Las cinco particiones externas y veinte internas originales conservan
   disyunción de clusters y cobertura única de evaluación.

Estas pruebas comprueban propiedades físicas y las particiones existentes.
Por sí solas no validan que el runner nuevo haya usado correctamente escalado,
selección, umbrales o etiquetas externas. La auditoría de artefactos y del
runner se documenta a continuación, separada de esas pruebas iniciales.

## Auditoría independiente del control geométrico a escala fija

Se inspeccionó `src/iqp_geometry_control.py` y se recalcularon de forma
independiente los archivos de `results/iqp_geometry_control/`:

- Coinciden orden e identidad de los 712 IDs de Development.
- Coinciden los seis valores de CKA y diferencias relativas de Frobenius
  usando la función de alineación ya existente en `src/kernels.py`.
- Coinciden los cuatro rangos efectivos con una implementación distinta de
  la del script de generación, dentro de tolerancia numérica.
- Cuatro bloques 12×12 se reconstruyeron directamente desde los CSV originales,
  escalado de Development y los estados IQP a escala 0.125, interacción 1.

| Contraste, escala común | CKA | Diferencia relativa Frobenius |
|---|---:|---:|
| original10 / reordered10 | 0.999315 | 0.006014 |
| original10 / ranked6 | 0.853753 | 0.163202 |
| ranked6 / same6_original_order | 0.999174 | 0.005532 |

Este diagnóstico incluye un cuarto kernel de control geométrico, con los
mismos seis descriptores conservando su orden relativo original. No es un
cuarto predictor entrenado. A esta escala, la reducción del subconjunto cambia
la geometría mucho más que cambiar su orden. No demuestra que el nuevo kernel
prediga mejor, ni que no puedan existir otras escalas con comportamientos
distintos. La escala común fue seleccionada históricamente con supervisión;
el diagnóstico post hoc no constituye selección no supervisada original.

## Auditoría de los dos entrenamientos completos

Se auditó `results/iqp_exploration/full_20261208` y su repetición independiente
`full_20261208_repeat`, ambas completas. Se inspeccionó el runner
`src/iqp_exploration.py`; no se modificó desde esta revisión.

El helper independiente `audit_run` de `tests/test_iqp_exploration.py` verifica
en cada ejecución:

- Manifiesto de todos los artefactos y freeze de Development inalterado.
- 168 registros de escalado: IDs de entrenamiento y validación coinciden
  exactamente con los cinco folds externos y los veinte internos originales,
  sin clusters compartidos. Media y escala se recalculan usando sólo los IDs
  de entrenamiento y los descriptores ordenados declarados.
- Cobertura única de 2.136 predicciones OOF y 567 externas; etiquetas e IDs
  se contrastan con los CSV oficiales, además de los conteos esperados.
- Las 21 filas de métricas se recalculan desde scores y decisiones, sin
  ponderación de evaluación, con AUROC, average precision, BA, MCC,
  sensibilidad, especificidad y matriz de confusión.
- Los 18 pools de umbrales se reconstruyen: cobertura completa del
  entrenamiento correspondiente y optimización independiente de MCC, BA,
  menor umbral absoluto y menor umbral numérico, sin etiquetas externas.
- Los 18 ganadores de búsqueda corresponden al máximo AUROC interno entre
  las 16 combinaciones originales, con el desempate declarado.
- Los 1.293 fits por ejecución tienen estado de SVC satisfactorio y cero
  advertencias capturadas; todas las comprobaciones geométricas registradas
  pasan. Esto no implica garantía de rendimiento poblacional.
- Original10 reproduce, de forma independiente, scores y umbrales anidados,
  de holdout y de CR8 de la campaña archivada con tolerancia 1e-10 y
  decisiones exactamente iguales.
- Los tres modelos guardados tienen class_weight balanced y la semilla
  registrada. Sus tres matrices finales se reconstruyen directamente desde
  estados IQP sin el wrapper del runner. Se recalculan los 567 scores externos
  desde los modelos guardados, coincidiendo a tolerancia 1e-10 y con todas las
  decisiones idénticas.

Invocación para cualquier directorio completo:

```powershell
python -c "import runpy; print(runpy.run_path('tests/test_iqp_exploration.py')['audit_run']('results/iqp_exploration/full_20261208_repeat'))"
python -m pytest tests/test_iqp_exploration.py -q
```

La hipótesis de mejora no se confirma de forma general. Reordered10 aumenta
la AUROC media de Development de 0.713 a 0.723, pero el holdout pasa de 0.696
a 0.692. Ranked6 obtiene 0.658 en Development y 0.656 en holdout. Ninguna
variante recupera los dos tóxicos CR8; las tres fallan ambos. Reordered10 añade
un falso positivo. Los cambios al umbral y de discriminación deben reportarse
por separado, sin llamar mejora consistente a una media numérica mayor.

No se ejecutó desde esta revisión una evaluación prospectiva, otro método de
selección de variables ni kernels entrenables. El aprendizaje futuro de pesos
de aristas o escalas debe incorporar la optimización dentro de la validación,
sin usar el resultado externo para elegir topología.
