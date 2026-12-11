# Resultados R1: barrido parametrizado de dos kernels, d = 1..10

Ejecución del protocolo [`PROTOCOL_R1_PARAMETRIZED.md`](PROTOCOL_R1_PARAMETRIZED.md),
que implementa [`PROPUESTA_GEOMETRIA_DOS_KERNELS.md`](PROPUESTA_GEOMETRIA_DOS_KERNELS.md).

**Naturaleza de estos resultados.** Todo lo que sigue es exploratorio y
retrospectivo. El orden de descriptores se fijó mirando AUROC univariante sobre
todo Development, y tanto el holdout histórico como CR8 ya se habían observado
antes de diseñar este barrido. Ningún número de este documento es
confirmatorio, y reutilizar el holdout o CR8 no los vuelve confirmatorios. Dos
positivos CR8 no permiten inferencia poblacional.

Bundles: [`results/parametrized_geometry`](../../results/parametrized_geometry)
(etapa A, geometría a parámetros comunes),
[`results/parametrized_sweep`](../../results/parametrized_sweep) (etapa B,
protocolo anidado congelado, 224 condiciones),
[`results/parametrized_classical`](../../results/parametrized_classical)
(controles clásicos bajo el mismo protocolo),
[`results/parametrized_noentangle`](../../results/parametrized_noentangle)
(controles proyectados sin entrelazador),
[`results/parametrized_ablation`](../../results/parametrized_ablation)
(ablaciones emparejadas sobre toda la rejilla de escala) y
[`results/parametrized_report`](../../results/parametrized_report) (tablas
derivadas y figura).

## Resumen en cinco líneas

1. **El orden de los descriptores en la cadena no importa**, ni geométrica ni
   predictivamente, en ningún `d` y en ninguna familia. Lo que importa es qué
   descriptores entran, y sólo mientras son pocos.
2. **El entrelazador intermedio de K_F no llega al kernel**, aunque el encoder
   entrelace de verdad. Lo que mueve K_F es la segunda carga de datos, no la
   interacción que la separa.
3. **El bloque de correlaciones por pares de K_P no aporta nada medible**: es el
   elemento menos consecuente de todos los probados. Lo que sí aporta es el
   resumen de observables locales con ancho adaptativo, que además resiste la
   concentración que ahoga al kernel de estado completo.
4. **En Development no hay ninguna ventaja cuántica**: un RBF clásico con la
   misma regla de ancho es estrictamente mejor en 5 de los 10 valores de `d` y
   queda dentro de 0.005 de AUROC en 9 de 10.
5. **Tampoco el margen de holdout es cuántico.** La lectura proyectada sí gana
   0.026 de AUROC a `d` ≥ 7 sobre el RBF clásico, pero apagando el
   entrelazador el margen se mantiene: el entrelazamiento aporta una mediana de
   +0.0001. Lo que gana es la expansión trigonométrica de `d` a `3d` rasgos,
   que es clásica.

## 0. Validación antes de interpretar

El arnés nuevo reproduce exactamente los artefactos publicados, lo que es la
condición que el protocolo previo exige antes de leer cualquier condición
nueva.

Predictivo, familia `iqp_zz` bajo el protocolo anidado:

| Condición | AUROC media ± SD, este barrido | Publicado en `full_20261208_repeat` |
|---|---|---|
| `original_d10` | 0.712991 ± 0.105589 | 0.712991 ± 0.105589 |
| `ranked_d10` | 0.723018 ± 0.113685 | 0.723018 ± 0.113685 |
| `ranked_d06` | 0.657965 ± 0.088189 | 0.657965 ± 0.088189 |

Geometría, contra `results/iqp_geometry_control/PAIRWISE.csv`:

| Par | CKA aquí | CKA publicado |
|---|---|---|
| `original_d10` / `ranked_d10` | 0.999315 | 0.9993150667 |
| `original_d10` / `ranked_d06` | 0.853753 | 0.8537534609 |
| `ranked_d10` / `ranked_d06` | 0.854244 | 0.8542441048 |
| `ranked_d06` / `ranked_original_d06` | 0.999174 | 0.9991738934 |

Los rangos efectivos 3.156, 3.161 y 2.022 citados en la propuesta también se
reproducen.

## 1. El orden casi no cambia la geometría, en ningún d

Contraste de **orden puro**: brazo `ranked` contra `ranked_original`, es decir
el mismo conjunto exacto de descriptores colocado en dos posiciones distintas
de la cadena. CKA a s = 0.125:

| d | `iqp_zz` | `fidelity_reupload` | `projected_median` |
|---:|---:|---:|---:|
| 2 | 1.000000 | 1.000000 | 1.000000 |
| 3 | 0.999973 | 0.999955 | 0.999997 |
| 4 | 0.999955 | 0.999965 | 0.999995 |
| 5 | 0.998791 | 0.999592 | 0.999977 |
| 6 | 0.999174 | 0.999736 | 0.999971 |
| 7 | 0.999272 | 0.999742 | 0.999961 |
| 8 | 0.999102 | 0.999687 | 0.999955 |
| 9 | 0.999195 | 0.999730 | 0.999955 |
| 10 | 0.999315 | 0.999780 | 0.999953 |

Contraste de **conjunto**: `ranked_original` contra `original`, ambos en orden
relativo original, distinto conjunto:

| d | `iqp_zz` | `fidelity_reupload` | `projected_median` |
|---:|---:|---:|---:|
| 1 | 0.006330 | 0.006705 | 0.006740 |
| 2 | 0.510908 | 0.495655 | 0.548529 |
| 3 | 0.471972 | 0.482144 | 0.500096 |
| 4 | 0.575762 | 0.584309 | 0.567537 |
| 5 | 0.837311 | 0.838702 | 0.825534 |
| 6 | 0.728974 | 0.728878 | 0.718452 |
| 7 | 0.779100 | 0.785681 | 0.780391 |
| 8 | 0.925687 | 0.928832 | 0.927597 |
| 9 | 0.947184 | 0.947725 | 0.945949 |

**Lectura.** Cambiar qué descriptores entran mueve la geometría entre dos y
tres órdenes de magnitud más que cambiar dónde se colocan. El efecto de orden
no desaparece —no es cero— pero es del tamaño del cuarto decimal del CKA en
todo el rango de d, y no sólo en d = 10 como mostraba el control previo. A
d = 2 el CKA es exactamente 1.000000 con diferencia máxima 0.000000, que es la
predicción teórica: en dos qubits permutar es invertir la cadena, y la
inversión de cadena es un relabeling que preserva el kernel. Esto queda
verificado también como test unitario.

Esto generaliza la hipótesis 1 de la propuesta de una condición a todo el
barrido, y refuerza el aviso de la sección 3: buscar entre órdenes equivalentes
no añade diversidad real.

## 2. El rango efectivo sigue a d, no al subconjunto elegido

Rango efectivo del Gram IQP a s = 0.125, por brazo:

| d | `original` | `ranked` | `ranked_original` |
|---:|---:|---:|---:|
| 1 | 1.144 | 1.136 | 1.136 |
| 2 | 1.308 | 1.302 | 1.302 |
| 3 | 1.465 | 1.444 | 1.443 |
| 4 | 1.608 | 1.642 | 1.642 |
| 5 | 1.817 | 1.827 | 1.828 |
| 6 | 2.063 | 2.022 | 2.021 |
| 7 | 2.306 | 2.298 | 2.299 |
| 8 | 2.580 | 2.548 | 2.549 |
| 9 | 2.872 | 2.845 | 2.842 |
| 10 | 3.156 | 3.161 | 3.156 |

**Lectura.** La propuesta registra en su sección 2 que el rango efectivo baja de
3.156 a 2.022 al pasar de diez a seis descriptores, y advierte con razón que no
puede adjudicarse al número de qubits. El barrido lo resuelve: a d = 6 el
prefijo original da 2.063 y el prefijo ranked 2.022. La caída es la tendencia
monótona en d, prácticamente independiente de qué seis descriptores sean. El
rango efectivo es un contador de dimensión, no un indicador de qué subconjunto
es mejor.

## 3. El entrelazador no llega al kernel de fidelidad, aunque sí entrelaza

El encoder K_F entrelaza de verdad, y más conforme crece la escala. En
`original_d10`, pureza media de un qubit y correlación conectada media:

| s | pureza media 1-qubit | media de \|c\| | entropía local media (bits) |
|---:|---:|---:|---:|
| 0.125 | 0.999614 | 0.003336 | 0.001891 |
| 0.25 | 0.996255 | 0.013077 | 0.014843 |
| 0.5 | 0.972500 | 0.041147 | 0.085301 |
| 1.0 | 0.890965 | 0.088804 | 0.279041 |

Y sin embargo quitar `C_E` dejando las dos cargas apenas mueve el kernel. A
s = 0.125, CKA(`fidelity_reupload`, `fidelity_noentangle`) tiene mínimo 0.99903
y mediana 0.99982 sobre las 28 representaciones. Las huellas globales a
`original_d10` quedan así:

| s | rango efectivo, CZ activo | rango efectivo, CZ apagado | media off-diag, CZ activo | media off-diag, CZ apagado |
|---:|---:|---:|---:|---:|
| 0.125 | 3.090 | 3.101 | 0.763056 | 0.763630 |
| 0.25 | 12.717 | 13.071 | 0.439970 | 0.439598 |
| 0.5 | 77.169 | 84.033 | 0.173477 | 0.166366 |
| 1.0 | 305.072 | 298.409 | 0.050305 | 0.053239 |

**Lectura.** Esto es exactamente el aviso que la propuesta pide no olvidar
(«pueden existir estados entrelazados sin geometría predictivamente útil»),
medido. A s = 1.0 la pureza baja a 0.891 en original_d10, hay entrelazamiento
real, y el kernel
de fidelidad sigue casi indistinguible del separable de dos cargas. La
hipótesis 2 queda refutada **en el régimen estudiado**: la mezcla no conmutante
no aumenta materialmente la sensibilidad del overlap. El efecto no es
idénticamente nulo y crece con s —la sección 6 lo cuantifica por pares— pero no
es el mecanismo que la propuesta esperaba.

La comparación `fidelity_single` contra `fidelity_reupload` sí es grande: a
s = 0.125 el rango efectivo pasa de 1.510 a 3.090. Es decir, **la segunda carga
de datos cambia mucho el kernel, y el entrelazador intermedio casi nada.** Lo
que importa de la recarga es la repetición de las rotaciones, no la interacción
que separa las cargas.

## 4. El bloque de correlaciones de K_P no aporta nada medible

CKA(`projected_median` con eta = 1, `projected_median_local` con eta = 0) a
s = 0.125: mínimo 0.99999, mediana 1.00000 sobre las 28 representaciones.

Rango efectivo a `original_d10`:

| s | eta = 1 | eta = 0 | sin CZ, eta = 1 |
|---:|---:|---:|---:|
| 0.125 | 14.526 | 14.475 | 14.540 |
| 0.25 | 17.066 | 16.840 | 17.126 |
| 0.5 | 25.279 | 24.168 | 24.456 |
| 1.0 | 38.502 | 33.731 | 33.203 |

**Lectura.** La hipótesis 3 se sostiene sólo en su mitad. La lectura proyectada
sí produce una geometría distinta y mejor condicionada (sección 5), pero **no
por las correlaciones por pares**: el bloque `c` está normalizado por
`sqrt(9|E|)` y sus valores son de orden 0.003 a s = 0.125, de modo que no mueve
la distancia. A s = 1.0 empieza a notarse (rango efectivo 38.5 frente a 33.7,
un 14%), lo que da la condición para que importe: hace falta escala grande, y
la escala grande es justo donde el kernel de estado completo se concentra.

Que `projected_median_noentangle` coincida con `projected_median_local`
confirma numéricamente lo que el test unitario fija: sin CZ el estado es
producto y toda correlación conectada es exactamente cero.

## 5. Lo que sí cambia la geometría es la lectura, y resiste la concentración

CKA entre familias en la misma representación, a s = 0.125:

| Par | mínimo | mediana | máximo |
|---|---:|---:|---:|
| `fidelity_noentangle` / `fidelity_reupload` | 0.99903 | 0.99982 | 1.00000 |
| `fidelity_reupload` / `iqp_zz` | 0.96478 | 0.99418 | 0.99659 |
| `projected_median` / `projected_median_local` | 0.99999 | 1.00000 | 1.00000 |
| `fidelity_reupload` / `projected_median` | 0.57738 | 0.86699 | 0.98727 |
| `iqp_zz` / `projected_median` | 0.49615 | 0.84569 | 0.97114 |

Y el contraste decisivo, cómo responde cada familia a la escala en
`original_d10`:

| s | media off-diag `iqp_zz` | media off-diag `fidelity_reupload` | media off-diag `projected_median` |
|---:|---:|---:|---:|
| 0.125 | 0.750491 | 0.763056 | 0.397623 |
| 0.25 | 0.379361 | 0.439970 | 0.400871 |
| 0.5 | 0.077112 | 0.173477 | 0.395065 |
| 1.0 | 0.006495 | 0.050305 | 0.380903 |

**Lectura.** Sobre un rango de escala de 8×, la similitud media fuera de la
diagonal de IQP se desploma de 0.7505 a 0.0065, un factor 115: el Gram se
vuelve casi la identidad, con rango efectivo 559 de 712. K_F cae un factor 15.
K_P se mueve de 0.3993 a 0.3833, es decir nada. La razón es estructural y no un
truco: el ancho de K_P se fija por la heurística de la mediana sobre la
partición de entrenamiento, así que el kernel se reescala solo cuando el mapa
cambia de escala.

De las tres palancas que la propuesta plantea —interacción entre qubits,
correlaciones en la lectura, y lectura observable frente a estado completo— la
única que mueve la geometría de forma apreciable es la tercera. Ni el
entrelazador ni el bloque de correlaciones; el paso a observables locales con
ancho adaptativo.

Esto es relevante para el límite que señalan Thanasilp et al.: en este dataset
la lectura proyectada evita el régimen concentrado que el kernel de estado
completo alcanza al crecer la escala. No es una demostración de sus condiciones
de concentración, que no se verifican aquí, ni una ventaja computacional.

## 6. Ranking de ablaciones: qué pieza del diseño mueve el kernel

Pares emparejados sobre las 28 representaciones y las cuatro escalas; en cada
par sólo cambia un elemento declarado. CKA mediana, menor significa más efecto:

| Par ablacionado | s = 0.125 | s = 0.25 | s = 0.5 | s = 1.0 |
|---|---:|---:|---:|---:|
| Número de cargas de datos (`L=2` vs `L=1`) | 0.96672 | 0.92468 | 0.76872 | 0.56240 |
| Conjunto de aristas (cadena vs todos los pares) | 0.99928 | 0.99571 | 0.96557 | 0.83748 |
| Entrelazador `C_E` (activo vs apagado) | 0.99982 | 0.99781 | 0.97631 | 0.84550 |
| Lectura observable vs estado completo, a `gamma = 1` | 0.99398 | 0.98029 | 0.95223 | 0.88553 |
| Bloque de correlaciones (`eta = 1` vs `eta = 0`) | 0.99998 | 0.99994 | 0.99913 | 0.99055 |

**Lectura.** El orden de importancia es inequívoco y estable: **la profundidad
de recarga domina a cualquier escala**, el entrelazador y el conjunto de
aristas sólo aparecen cuando la escala es grande, y el bloque de correlaciones
por pares es el elemento **menos** consecuente de todos los probados, con CKA
mediana ≥ 0.9906 incluso a s = 1.0.

Dicho de otro modo: de las dos ideas que dan nombre a los kernels propuestos
—recarga con mezcla no conmutante, y correlaciones por pares en la lectura— lo
que funciona es la recarga, y lo que no aporta es ni la mezcla ni las
correlaciones.

## 7. Por qué la rejilla de ancho absoluta falla, y qué hace la heurística

La propuesta avisa de no comparar espectros sin registrar `gamma` y la
normalización. Registrado, en `original_d10` a s = 0.125:

| gamma | media off-diag | SD off-diag | CKA contra K_F | CKA contra −d² | rango efectivo |
|---:|---:|---:|---:|---:|---:|
| 0.1 | 0.996374 | 0.002758 | 0.976310 | 0.999994 | 1.03 |
| 1.0 | 0.964654 | 0.026070 | 0.982298 | 0.999430 | 1.26 |
| 10.0 | 0.718247 | 0.161322 | 0.996951 | 0.964005 | 3.81 |
| 32.72 (heurística) | 0.397623 | 0.230484 | 0.918374 | 0.833039 | 14.53 |
| 100.0 | 0.127123 | 0.172533 | 0.692229 | 0.592862 | 74.00 |

**Lectura.** Con `v` normalizado por bloque la mediana de distancias² en
Development es ≈ 0.031, así que la heurística pide `gamma ≈ 33`. A `gamma`
de 0.1 y 1 el kernel está en régimen **lineal**: su CKA contra −d² es 0.9999 y
0.9994, es decir es prácticamente una función afín de la distancia al cuadrado,
con SD fuera de la diagonal de 0.003 y 0.026 y rango efectivo 1.03 y 1.26. Es
el kernel casi constante del que la propuesta advierte.

Y el valor más alto de la rejilla absoluta, `gamma = 10`, es precisamente el que
**más se parece al kernel de fidelidad** (CKA 0.99695). La rejilla
`{0.1, 1, 10}` acordada para el brazo de 48 candidatos no contiene el ancho que
los datos piden, y su mejor opción es la que más imita al kernel del que debía
diferenciarse. Medido sobre el barrido: la heurística realiza anchos de 10 a 35
según el pliegue, mientras el brazo absoluto satura en el borde superior de su
rejilla, con media realizada ≈ 5.

Esto es un hallazgo sobre la rejilla, no sobre el kernel. El brazo
`projected_grid_median`, con multiplicadores `{0.5, 1, 2}` de la heurística,
sí cubre el régimen correcto.

## 8. Resultados predictivos del barrido d = 1..10

224 condiciones (8 familias × 28 representaciones distintas), protocolo
anidado congelado, 803 s, **cero warnings**, 40 544 filas de QC de kernel todas
aprobadas (error de simetría máximo 5.1e-15, error de diagonal máximo 8.9e-15,
autovalor mínimo −1.0e-12).

AUROC media de los cinco pliegues externos, brazo `ranked`:

| d | `iqp_zz` | `fidelity_reupload` | `fidelity_single` | `projected_median` | `projected_local` |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.6711 | 0.6659 | 0.6712 | 0.6671 | 0.6671 |
| 2 | 0.7354 | 0.7399 | 0.7362 | **0.7594** | 0.7465 |
| 3 | 0.7281 | 0.7131 | 0.7101 | 0.7298 | 0.7318 |
| 4 | 0.7210 | 0.7007 | 0.7329 | 0.7098 | 0.7082 |
| 5 | 0.6983 | 0.6889 | 0.6495 | 0.7059 | 0.6919 |
| 6 | 0.6580 | 0.6600 | 0.6756 | 0.6774 | 0.6755 |
| 7 | 0.6755 | 0.6736 | 0.6930 | 0.6626 | 0.6620 |
| 8 | 0.6954 | 0.6678 | 0.6919 | 0.6682 | 0.6698 |
| 9 | 0.7235 | 0.6815 | 0.6943 | 0.6594 | 0.6685 |
| 10 | 0.7230 | 0.7080 | 0.7162 | 0.6870 | 0.6958 |

Y el brazo `original`, mismo d, para contraste:

| d | `iqp_zz` | `fidelity_reupload` | `projected_median` |
|---:|---:|---:|---:|
| 1 | 0.5986 | 0.5984 | 0.5424 |
| 2 | 0.5697 | 0.5723 | 0.5518 |
| 5 | 0.6852 | 0.6691 | 0.6940 |
| 10 | 0.7130 | 0.6984 | 0.6773 |

**Lectura 1: el máximo de Development no está en d = 10.** En las ocho
familias el máximo del brazo `ranked` cae en d = 2 a 4, no en d = 10. El mejor
valor de todo el barrido es `projected_median` en `ranked_d02`, con
0.7594 ± 0.0956 de AUROC media, MCC agrupado 0.4461, TP 89 y FP 24, frente a
0.7130 de la condición publicada `original_d10`. Dos qubits que codifican
`n_OP` y `MolLogP` discriminan mejor en Development que los diez.

**Este resultado hay que leerlo con cuidado.** Es el máximo sobre 30 celdas
(10 valores de d × 3 brazos) por familia, elegido después de verlas todas, de
modo que está sesgado al alza por selección. Lo que sí es informativo es que el
patrón «el máximo está en d pequeño del brazo ranked» aparece en las ocho
familias independientemente, y que en el brazo `original` d = 1 y d = 2 son los
**peores** valores (0.54 a 0.60). No es un efecto del número de qubits: es
`n_OP` entrando primero.

**Lectura 2: Development y holdout no coinciden en qué d prefieren.** AUROC de
holdout, media sobre brazos:

| d | `iqp_zz` | `fidelity_reupload` | `projected_median` | `projected_local` |
|---:|---:|---:|---:|---:|
| 1 | 0.5769 | 0.5744 | 0.5703 | 0.5703 |
| 2 | 0.5745 | 0.5791 | 0.5716 | 0.5899 |
| 3 | 0.6064 | 0.5842 | 0.5916 | 0.5934 |
| 4 | 0.5943 | 0.5986 | 0.5986 | 0.5983 |
| 5 | 0.5984 | 0.5958 | 0.5974 | 0.5810 |
| 6 | 0.6756 | 0.6537 | 0.6643 | 0.6647 |
| 7 | 0.6791 | 0.6813 | **0.7278** | **0.7284** |
| 8 | 0.6942 | 0.6811 | 0.6885 | 0.7199 |
| 9 | 0.6964 | 0.6857 | 0.7029 | 0.7255 |
| 10 | 0.6948 | 0.6790 | 0.7182 | 0.7185 |

El óptimo de Development (d = 2) es de los **peores** en holdout (≈ 0.57-0.59),
y el holdout prefiere d = 7 a 10 (0.68-0.73). Las dos particiones no están de
acuerdo, y como el holdout es una reutilización retrospectiva no puede
arbitrar. Lo honesto es decir que **el barrido no identifica un d óptimo**: da
dos respuestas distintas según qué partición se mire.

**Lectura 3: la lectura proyectada es la única familia que mejora el holdout.**
A d ≥ 7 las familias proyectadas superan a IQP-ZZ en holdout por 0.02 a 0.04
de AUROC (`projected_local` 0.7284 / 0.7255 / 0.7185 a d = 7 / 9 / 10 frente a
0.6791 / 0.6964 / 0.6948 de IQP). Las mejores condiciones individuales de
holdout son todas proyectadas: 0.7689 (`projected_local`, `ranked_original`,
d = 9) y 0.7573 (`projected_local`, `original`, d = 8). Pero en Development esas
mismas familias quedan **por debajo** de IQP a d ≥ 7 (−0.02 a −0.05). La señal
es consistente en dirección pero no se puede llamar confirmatoria.

## 9. El orden tampoco tiene efecto predictivo

Contraste de orden emparejado por pliegue, `ranked` menos `ranked_original`,
conjunto de descriptores idéntico: 72 contrastes (8 familias × 9 valores de d
con representaciones distintas).

* delta de AUROC medio **+0.0028**, mediana exactamente **0.0000**;
* |delta| máximo **0.0365**;
* 52 de 72 contrastes con |delta| < 0.01;
* pliegues mejorados de 5: distribución {0: 13, 1: 18, 2: 19, 3: 14, 4: 6, 5: 2},
  centrada en 1-2 de 5, indistinguible de una moneda;
* a d = 2 el delta es 0.0000 en todas las familias, como exige la invariancia
  por relabeling.

En cambio el contraste de **conjunto** (`ranked_original` menos `original`, misma
convención de orden) da +0.07 a +0.21 de AUROC a d = 1 y d = 2, y se desvanece
hacia 0 a partir de d = 5.

**Lectura.** Geometría y predicción coinciden: el orden en la cadena no es una
palanca, ni a escala de matriz ni a escala de decisión, en ningún d. Lo que
decide es qué descriptores entran, y sólo mientras son pocos.

## 10. Discretitud de descriptores: por qué los d pequeños no son un efecto de d

Diagnósticos calculados dentro de la partición de entrenamiento de cada
pliegue, promediados:

| Descriptor | valores distintos | fracción de pares empatados | pos. original | pos. ranked |
|---|---:|---:|---:|---:|
| `n_OP` | 5.0 | 0.7792 | 8 | 1 |
| `MolLogP` | 566.0 | 0.0000 | 1 | 2 |
| `NumHDonors` | 10.4 | 0.3605 | 4 | 3 |
| `NumRotatableBonds` | 17.2 | 0.1001 | 5 | 4 |
| `TPSA_SP` | 366.8 | 0.0044 | 3 | 5 |
| `sasa002_frac_polar_hetero_only` | 552.2 | 0.0010 | 10 | 6 |
| `NumAromaticRings` | 5.8 | 0.2967 | 6 | 7 |
| `MolWt` | 551.4 | 0.0001 | 2 | 8 |
| `nHalogen` | 11.8 | 0.3415 | 7 | 9 |
| `LiPHEX_prediction` | 568.8 | 0.0000 | 9 | 10 |

El descriptor que el ranking univariante retrospectivo pone primero, `n_OP`,
tiene cinco valores distintos y 624 de 712 moléculas comparten uno: 77.9% de
los pares empatan exactamente. Y sin embargo es el que más alineación de clase
aporta. Alineación centrada kernel-etiqueta dentro de entrenamiento, IQP a
s = 0.125:

| d | brazo `original` | brazo `ranked` |
|---:|---:|---:|
| 1 | 0.0324 | 0.2259 |
| 2 | 0.0324 | 0.1874 |
| 3 | 0.0307 | 0.1719 |
| 5 | 0.0401 | 0.1327 |
| 7 | 0.0385 | 0.1122 |
| 8 | 0.1118 | 0.1081 |
| 10 | 0.1019 | 0.1019 |

**Lectura.** `n_OP` solo da una alineación de 0.2259, siete veces la de
`MolLogP` solo. Y al añadir descriptores al prefijo ranked la alineación
**decrece monótonamente** hasta 0.1019 en d = 10, mientras que en el brazo
original **crece** — y el salto del brazo original está justo en d = 8, que es
donde `n_OP` entra (posición 8 del orden original). Las dos curvas convergen en
d = 10 porque ahí el conjunto es el mismo.

Es decir: **la estructura de clase del kernel es máxima con un solo descriptor
y se diluye al añadir los demás.** Eso explica geométricamente por qué el
máximo de Development aparece en d pequeño, y confirma que los d pequeños miden
identidad y discretitud del descriptor, no tamaño de representación ni orden de
circuito. No deben leerse como un efecto aislado del número de qubits.

La regla de ancho declarada activó su respaldo de mediana separada en 24 de 672
ajustes proyectados, todos en d = 1 del brazo ranked, con fracción de empate
registrada de 0.3896 en las particiones de entrenamiento.

## 11. El control clásico, que es la prueba que de verdad decide

La ventaja de holdout de K_P podía venir del estado cuántico o de su regla de
ancho. Son separables: basta aplicar **la misma heurística de la mediana
directamente a los diez descriptores estandarizados**, sin estado y sin
circuito. Ese control corre en el mismo protocolo anidado congelado, con los
mismos pliegues, el mismo SVC y los mismos 16 candidatos, en
[`results/parametrized_classical`](../../results/parametrized_classical).

Nota técnica: con la heurística de la mediana el RBF clásico es **exactamente
invariante a la escala de los descriptores**, porque la escala se cancela entre
las distancias y el ancho. No tiene parámetro de escala, así que sus 16
candidatos salen de cuatro multiplicadores de ancho por cuatro valores de C.
Está verificado como test.

AUROC media de Development, promediada sobre brazos:

| d | `iqp_zz` | `fidelity_reupload` | `projected_median` | `projected_local` | `rbf_median` | `rbf_fixed` |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.6469 | 0.6434 | 0.6255 | 0.6255 | 0.6364 | 0.6467 |
| 2 | 0.6802 | 0.6841 | 0.6902 | 0.6785 | **0.6977** | 0.6855 |
| 3 | 0.7087 | 0.6978 | 0.7120 | 0.7142 | **0.7233** | 0.7171 |
| 4 | 0.6982 | 0.6809 | 0.7003 | 0.7071 | 0.7200 | **0.7232** |
| 5 | 0.6911 | 0.6727 | **0.6964** | 0.6944 | 0.6934 | 0.6841 |
| 6 | 0.6690 | 0.6541 | 0.6707 | 0.6714 | 0.6738 | **0.6767** |
| 7 | **0.6932** | 0.6708 | 0.6656 | 0.6683 | 0.6833 | 0.6804 |
| 8 | 0.7010 | 0.6580 | 0.6658 | 0.6690 | **0.7117** | 0.6973 |
| 9 | **0.7151** | 0.6627 | 0.6699 | 0.6795 | 0.7141 | 0.6963 |
| 10 | 0.7163 | 0.7016 | 0.6805 | 0.6948 | **0.7261** | 0.7106 |

Mejor condición de Development por familia:

| Familia | brazo / d | AUROC media ± SD | MCC agrupado |
|---|---|---:|---:|
| `projected_median` | ranked, d = 2 | 0.7594 ± 0.0956 | 0.4461 |
| `rbf_median` | ranked, d = 2 | 0.7566 ± 0.0939 | 0.4130 |
| `projected_local` | ranked_original, d = 2 | 0.7465 ± 0.1158 | 0.4423 |
| `rbf_fixed` | ranked, d = 4 | 0.7401 ± 0.1110 | 0.3517 |
| `fidelity_reupload` | ranked_original, d = 2 | 0.7400 ± 0.1101 | 0.4513 |
| `iqp_zz` | ranked, d = 2 | 0.7354 ± 0.1080 | 0.4340 |

**Lectura 1, y es el resultado central del estudio: en Development no hay
ninguna ventaja cuántica.** Comparando en cada d la mejor de las ocho familias
cuánticas contra la mejor de las dos clásicas:

| d | mejor cuántica | familia | mejor clásica | familia | delta |
|---:|---:|---|---:|---|---:|
| 1 | 0.6470 | `fidelity_single` | 0.6467 | `rbf_fixed` | −0.0002 |
| 2 | 0.6902 | `projected_median` | 0.6977 | `rbf_median` | **+0.0075** |
| 3 | 0.7172 | `projected_grid_median` | 0.7233 | `rbf_median` | **+0.0061** |
| 4 | 0.7224 | `projected_grid_absolute` | 0.7232 | `rbf_fixed` | +0.0008 |
| 5 | 0.6964 | `projected_median` | 0.6934 | `rbf_median` | −0.0030 |
| 6 | 0.6714 | `projected_local` | 0.6767 | `rbf_fixed` | **+0.0052** |
| 7 | 0.6933 | `fidelity_single` | 0.6833 | `rbf_median` | **−0.0100** |
| 8 | 0.7010 | `iqp_zz` | 0.7117 | `rbf_median` | **+0.0108** |
| 9 | 0.7151 | `iqp_zz` | 0.7141 | `rbf_median` | −0.0010 |
| 10 | 0.7273 | `fidelity_noentangle` | 0.7261 | `rbf_median` | −0.0011 |

El control clásico es **estrictamente mejor en 5 de los 10** valores de d, y
queda dentro de 0.005 de AUROC o por encima en **9 de 10**. El único d donde
alguna familia cuántica saca más de 0.005 es d = 7, y son 0.010 de
`fidelity_single`, que es el control separable de una sola carga, es decir la
variante **sin** entrelazamiento ni recarga. Su mejor condición global queda
además a 0.003 de la mejor condición cuántica del barrido entero
(0.7566 frente a 0.7594). Un kernel gaussiano sobre diez descriptores
estandarizados, sin estado y sin circuito, hace el mismo trabajo.

AUROC de holdout, promediada sobre brazos:

| d | `iqp_zz` | `fidelity_reupload` | `projected_median` | `projected_local` | `rbf_median` | `rbf_fixed` |
|---:|---:|---:|---:|---:|---:|---:|
| 6 | **0.6756** | 0.6537 | 0.6643 | 0.6647 | 0.6626 | 0.6529 |
| 7 | 0.6791 | 0.6813 | 0.7278 | **0.7284** | 0.7036 | 0.6871 |
| 8 | 0.6942 | 0.6811 | 0.6885 | **0.7199** | 0.6933 | 0.6908 |
| 9 | 0.6964 | 0.6857 | 0.7029 | **0.7255** | 0.6975 | 0.7062 |
| 10 | 0.6948 | 0.6790 | 0.7182 | **0.7185** | 0.6923 | 0.7058 |

Medias a d ≥ 7: `projected_local` **0.7231**, `projected_median` 0.7094,
`rbf_fixed` 0.6975, `rbf_median` 0.6967, `iqp_zz` 0.6911,
`fidelity_reupload` 0.6818.

Mejor condición individual de holdout: `projected_local`, brazo
`ranked_original`, d = 9, AUROC 0.7689, AUPRC 0.5967, TP 14, FP 2
(especificidad 0.985). La mejor clásica es `rbf_median`, `original`, d = 7,
AUROC 0.7338, AUPRC 0.5409, TP 13, FP 8.

**Lectura 2: la única cosa que sobrevive al control es la lectura proyectada en
holdout a d ≥ 7.** Ahí `projected_local` supera a `rbf_median` por 0.026 de
AUROC y a IQP-ZZ por 0.032, y la regla de ancho sola no lo explica: aplicada al
RBF clásico da 0.6967, apenas por encima de los 0.6911 de IQP. Es decir, la
mejora **no** es sólo la heurística de la mediana.

Pero: es una reutilización retrospectiva de un holdout ya observado, con 49
positivos, y es la mejor de varias celdas examinadas. Es una hipótesis para
datos nuevos, no un hallazgo. Y conviene notar que la misma familia que gana en
holdout es de las peores en Development, lo que no es el perfil de un modelo que
uno elegiría por protocolo.

## 12. Y el margen que sobrevivía tampoco es cuántico

La sección 11 deja una sola afirmación en pie: la lectura proyectada gana en
holdout a d >= 7 y la regla de ancho no lo explica. Queda una explicación
alternativa que ningún control anterior puede descartar, porque el RBF clásico
corre sobre `d` descriptores mientras K_P corre sobre `3d` observables. El
margen podía ser del **entrelazamiento** o simplemente de la **expansión
trigonométrica** a más dimensiones.

Son separables apagando el entrelazador. Sin `C_E` el estado es un producto,
cada expectación local depende solo de su propio descriptor, y el kernel se
reduce a un RBF clásico sobre una expansión trigonométrica de la misma
dimensión `3d`. Mismo protocolo, misma regla de ancho, misma dimensión: lo
único que cambia es si hay entrelazamiento. Resultados en
[`results/parametrized_noentangle`](../../results/parametrized_noentangle).

AUROC de holdout, media sobre brazos:

| d | `projected_local` (entrelazado) | `projected_local_noentangle` | `projected_local_single` | `rbf_median` | `iqp_zz` |
|---:|---:|---:|---:|---:|---:|
| 6 | 0.6647 | 0.6639 | 0.6631 | 0.6626 | **0.6756** |
| 7 | 0.7284 | 0.7265 | **0.7292** | 0.7036 | 0.6791 |
| 8 | **0.7199** | 0.7002 | 0.6967 | 0.6933 | 0.6942 |
| 9 | **0.7255** | 0.7011 | 0.7147 | 0.6975 | 0.6964 |
| 10 | **0.7185** | 0.7175 | 0.6863 | 0.6923 | 0.6948 |
| media d >= 7 | **0.7231** | 0.7113 | 0.7067 | 0.6967 | 0.6911 |

Contraste emparejado celda a celda, `projected_local` menos
`projected_local_noentangle`, misma representación y mismo d:

* sobre las 30 celdas: media **+0.0009**, mediana **+0.0001**, |delta| máximo
  0.0680, el entrelazado gana en **16 de 30** — una moneda;
* restringido a d >= 7: media +0.0117, mediana **+0.0015**, gana en 10 de 12.

**Lectura.** El entrelazador aporta una mediana de +0.0001 de AUROC sobre todas
las celdas y +0.0015 donde más debería aportar. Lo que separa a la lectura
proyectada del RBF sobre descriptores no es el entrelazamiento: es la expansión
de `d` descriptores a `3d` rasgos trigonométricos locales, que es enteramente
clásica y se calcula sin simular ningún estado. `projected_local_single`, que
es una sola carga sin entrelazador —el mapa más simple posible— da 0.7292 en
d = 7, el mejor valor de esa columna, por encima de cualquier variante
entrelazada.

La mejor condición individual del estudio sigue siendo entrelazada
(`projected_local`, `ranked_original`, d = 9, AUROC 0.7689, TP 14, FP 2) y en
esa celda el entrelazador vale +0.068. Pero es **una celda de 30** cuya
distribución emparejada está centrada en cero: tomarla como evidencia sería
exactamente el error contra el que la propuesta advierte en su sección de
límites. Con los datos de este estudio, el margen de holdout es atribuible a la
representación, no al circuito.

## 13. CR8

De 240 celdas evaluadas, 61 detectan al menos uno de los dos positivos CR8, y
varias detectan los dos: `fidelity_single`/`original_d03`,
`fidelity_noentangle`/`original_d03`, y las familias proyectadas en
`original_d01` y `original_d02`. La condición publicada no detectaba ninguno.

**Esto no es evidencia de nada.** Con dos positivos y diez negativos, detectar
los dos viene acompañado de 5 o 6 falsos positivos, y el AUROC CR8 se mueve
entre 0.33 y 0.75 sin patrón. Es un artefacto de umbral y sensibilidad, no una
mejora de detección. CR8 no seleccionó nada en este barrido y sus cifras se
reportan sólo por completitud del registro.

## 14. Resumen de las hipótesis de la propuesta

| Hipótesis de la sección 8 | Resultado |
|---|---|
| 1. El IQP es poco sensible al orden a la escala elegida | **Confirmada y ampliada.** No sólo a s = 0.125 ni sólo en d = 10: CKA de orden ≥ 0.9986 en todo d y toda familia, delta de AUROC mediano 0.0000 en 72 contrastes. |
| 2. La mezcla no conmutante aumenta la sensibilidad a las parejas | **Refutada en el régimen estudiado.** CKA(CZ activo, CZ apagado) mediana 0.99982 a s = 0.125; crece a 0.8455 a s = 1.0, donde además el kernel de estado completo ya se concentra. El encoder entrelaza (pureza 0.891 a s = 1.0) sin que el overlap lo note. |
| 3. Una lectura de correlaciones filtra diferencias globales poco útiles | **Mitad confirmada, mitad refutada.** La lectura proyectada sí da geometría distinta, mejor condicionada y mejor holdout a d ≥ 7; pero **no por las correlaciones**: eta = 0 y eta = 1 son casi indistinguibles (CKA mediana 0.99998 a s = 0.125, 0.99055 a s = 1.0). Lo que aporta es el resumen local con ancho adaptativo. |
| 4. Los cuatro descriptores retirados aportaban señal complementaria | **No sostenida como se planteaba.** El contraste de conjunto se desvanece a partir de d = 5, y la alineación de clase **baja** al añadir descriptores al prefijo ranked. En Development quitar descriptores ayuda; en holdout perjudica. |
| 5. Parte del efecto de añadir qubits es sólo cambio de ancho | **Confirmada.** El rango efectivo sigue a d casi independientemente del subconjunto (2.063 vs 2.022 a d = 6), y la media off-diagonal de IQP cae un factor 115 sobre la rejilla de escala mientras K_P, con ancho adaptativo, no se mueve. |

Y la hipótesis que la propuesta no se planteaba y que el control clásico fuerza
a añadir:

| Hipótesis añadida | Resultado |
|---|---|
| 6. Alguna de estas familias cuánticas aporta sobre un kernel clásico comparable | **Refutada.** El RBF clásico con la heurística de la mediana es estrictamente mejor en 5 de 10 valores de d en Development y queda dentro de 0.005 en 9 de 10. El margen de holdout de la lectura proyectada a d ≥ 7 es real frente a ese control, pero sobrevive intacto al apagar el entrelazador (mediana del contraste emparejado +0.0001 sobre 30 celdas), así que es de la expansión trigonométrica a 3d rasgos, no del entrelazamiento. |

## 15. Preguntas abiertas para la investigación siguiente

1. **¿Qué hace `n_OP` que los demás no?** Cinco valores distintos, 78% de pares
   empatados, y la mayor alineación de clase del conjunto. Parece una variable
   casi indicadora. Habría que mirar si su señal es un grupo químico concreto y
   si un modelo de una sola regla la iguala, porque si la iguala, el kernel
   cuántico no está aportando sobre ella.
2. **¿Por qué Development prefiere d = 2 y el holdout d = 7-10?** Es la
   discrepancia más grande del barrido. Hace falta una partición nueva, no
   observada, para arbitrar; con las que hay no se puede.
3. **¿La ventaja de holdout de la lectura proyectada sobrevive a datos nuevos?**
   Es la única señal direccionalmente consistente del estudio y la única que
   justificaría seguir con K_P. Es también la que más necesita una confirmación
   independiente.
4. **¿Dónde empieza a importar el entrelazador?** Entre s = 0.5 y s = 1.0 el CKA
   del par ablacionado baja de 0.976 a 0.845, pero ahí el kernel de fidelidad
   ya está concentrado. ¿Existe una ventana donde la interacción influya y la
   concentración todavía no? Eso requiere barrer s más fino y medir contraste y
   efecto conjuntamente, no por separado.
5. **¿Puede una lectura de correlaciones diseñada sí aportar?** El bloque `c`
   actual no mueve nada porque sus valores son de orden 0.003 y la
   normalización por `sqrt(9|E|)` los diluye más. Un peso aprendido por bloque,
   o una normalización por la varianza observada de `c` en entrenamiento,
   cambiaría eso; pero entonces hay que decidir si se adapta el encoder o la
   lectura, no ambos, como ya señala la sección 10 de la propuesta.
6. **¿Qué queda del kernel cuántico una vez hechos los controles?** Está
   contestado en las secciones 11 y 12, y la respuesta es que no queda nada
   atribuible al circuito: ni en Development frente al RBF clásico, ni en
   holdout frente a la misma lectura sin entrelazador. La pregunta que queda es
   constructiva y no de validación: **¿existe algún régimen de este dataset
   donde el entrelazamiento sí pague?** Todo lo medido aquí vive en escalas
   donde o el entrelazador no llega al kernel, o el kernel ya está concentrado.
   Si ese régimen no existe para 712 moléculas y 10 descriptores, conviene
   decirlo explícitamente en el paper en lugar de dejarlo abierto.
7. **¿Por qué la familia que gana en holdout pierde en Development?**
   `projected_local` es la mejor en holdout a d ≥ 7 y de las peores en
   Development en ese mismo rango. O el holdout tiene una estructura que
   Development no representa, o es una fluctuación de una celda afortunada
   entre varias. Distinguirlo requiere datos nuevos, no más análisis de estos.
8. **¿El barrido se puede hacer no retrospectivo?** Todo lo de aquí hereda que
   el orden se eligió mirando Development completo. Repetir la selección de
   descriptores dentro de cada entrenamiento convertiría el eje d en una
   pregunta limpia, al coste de perder comparabilidad con lo publicado.
