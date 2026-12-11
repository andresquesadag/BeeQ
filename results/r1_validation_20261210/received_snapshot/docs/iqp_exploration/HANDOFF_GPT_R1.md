# Manifiesto de traspaso a GPT — barrido parametrizado R1

Documento autocontenido. Resume qué se implementó de la
`PROPUESTA_GEOMETRIA_DOS_KERNELS.md`, qué decisiones de diseño se tomaron y por
qué, qué salió, y qué habría que cambiar en la propuesta. Está escrito para que
se entienda sin haber visto ninguno de los archivos nuevos.

Todas las cifras de aquí salen de artefactos en disco con manifiesto SHA256.
Donde hay interpretación, está marcada como tal.

---

## 1. Qué hay nuevo en la rama

Rama `codex/iqp-order-six-exploration`. Quince paths **sin trackear**, ninguno
de ellos tuyo, ninguno modifica archivo existente:

```
src/parametrized_kernels.py           núcleo: ambos kernels como statevector exacto
src/parametrized_sweep.py             etapa B: CV anidado congelado
src/parametrized_geometry.py          etapa A: geometría a parámetros comunes
src/parametrized_ablation.py          pares emparejados de ablación
src/parametrized_sweep_report.py      tablas derivadas y figura
tests/test_parametrized_kernels.py    24 tests, todos pasan

docs/iqp_exploration/PROTOCOL_R1_PARAMETRIZED.md   revisión de protocolo (inglés)
docs/iqp_exploration/RESULTADOS_R1_PARAMETRIZADO.md resultados completos (español)
docs/iqp_exploration/HANDOFF_GPT_R1.md             este archivo

results/parametrized_geometry/     etapa A, 1120 condiciones, 168 s
results/parametrized_sweep/        etapa B, 224 condiciones, 803 s
results/parametrized_classical/    controles RBF clásicos, 56 condiciones, 89 s
results/parametrized_noentangle/   controles proyectados sin CZ, 56 condiciones, 190 s
results/parametrized_ablation/     560 comparaciones emparejadas, 42 s
results/parametrized_report/       7 CSV derivados + SWEEP_OVERVIEW.png
```

Nada está commiteado.

---

## 2. Decisiones de diseño que hay que aceptar o discutir

### 2.1 Tres brazos, no dos

La propuesta contempla el orden original y el reordenado. Eso **no separa el
efecto de conjunto del de orden** a ningún `d < 10`, porque el prefijo de los
primeros `d` descriptores de dos órdenes distintos es un conjunto distinto.

Se corrieron tres brazos por cada `d`:

| brazo | qué es |
|---|---|
| `original` | prefijo de los primeros `d` del orden original |
| `ranked` | prefijo de los primeros `d` del orden reordenado |
| `ranked_original` | **el mismo conjunto que `ranked`**, reordenado al orden relativo original |

`ranked` contra `ranked_original` es un contraste de **orden puro**: conjunto de
descriptores idéntico, solo cambia la posición en la cadena. `ranked_original`
contra `original` es un contraste de **conjunto** con convención de orden
común. Esto generaliza el diagnóstico `same6_original_order` del repo a todo
`d`, y es la única forma de atribuir causalmente lo que se observa.

Las 30 celdas (10 valores de `d` × 3 brazos) se reducen a **28 órdenes de
descriptores distintos**: a `d=10` el brazo `ranked_original` coincide con
`original`, y a `d=1` coincide con `ranked`. Los duplicados se registran y no
se reajustan.

### 2.2 Dos etapas separadas

* **Etapa A**, geometría a parámetros comunes fijos: responde la pregunta A de
  la propuesta (¿se parecen los kernels entre sí?) sin ningún ajuste, sobre una
  rejilla de escala `s ∈ {0.125, 0.25, 0.5, 1.0}`.
* **Etapa B**, CV anidado congelado: responde la pregunta B (¿discrimina
  mejor?). Protocolo intacto — 5 pliegues externos `STRICT_CV_FOLD`, 4 internos
  `StratifiedGroupKFold` sobre `BUTINA_CLUSTER_ID`,
  `SVC(kernel='precomputed', class_weight='balanced')`, umbral por MCC desde
  OOF interno, desempate por BA.

Mezclar las dos invalida ambas. La propuesta no lo decía explícitamente.

### 2.3 Familias corridas

Ocho cuánticas y cuatro de control:

| familia | qué es | candidatos |
|---|---|---:|
| `iqp_zz` | el feature map publicado, como ancla de validación | 16 |
| `fidelity_reupload` | K_F de la propuesta: `L=2`, CZ en cadena | 16 |
| `fidelity_noentangle` | K_F con el entrelazador apagado | 16 |
| `fidelity_single` | K_F con una sola carga (separable) | 16 |
| `projected_median` | K_P con ancho por heurística de la mediana | 16 |
| `projected_local` | K_P con `eta=0` (sin bloque de correlaciones) | 16 |
| `projected_grid_absolute` | K_P con tu rejilla `gamma ∈ {0.1, 1, 10}` | 48 |
| `projected_grid_median` | K_P con `gamma ∈ {0.5, 1, 2} ×` la heurística | 48 |
| `projected_local_noentangle` | **control**: K_P `eta=0`, `L=2`, sin CZ | 16 |
| `projected_local_single` | **control**: K_P `eta=0`, `L=1`, sin CZ | 16 |
| `rbf_median` | **control clásico**: la misma regla de ancho sobre los descriptores | 16 |
| `rbf_fixed` | **control clásico**: la rejilla histórica de gamma | 16 |

Los cuatro controles **no estaban en la propuesta**. Son los que cambian la
conclusión; ver sección 6.

### 2.4 Regla de ancho declarada

Con `v` normalizado por bloque, `gamma = 1 / mediana(distancias² en
entrenamiento)`, calculada **solo dentro de la partición de entrenamiento de
cada pliegue**. Si esa mediana es cero o indistinguible de cero —que pasa, ver
sección 7— se usa la mediana de las distancias separadas, con tolerancia
relativa `1e-9 × media(D)`. El respaldo se activó en **24 de 672** ajustes
proyectados, todos en `d=1` del brazo `ranked`, con fracción de empate
registrada de 0.3896.

---

## 3. Validación antes de interpretar nada

El arnés nuevo reproduce lo publicado **exactamente**, a seis decimales:

| condición publicada | reproducido |
|---|---|
| AUROC anidado | 0.712991 ± 0.105589 |
| AUROC anidado | 0.723018 ± 0.113685 |
| AUROC anidado | 0.657965 ± 0.088189 |
| CKA `iqp_geometry_control` | 0.999315 |
| CKA `iqp_geometry_control` | 0.853753 |
| CKA `iqp_geometry_control` | 0.854244 |
| CKA `iqp_geometry_control` | 0.999174 |

Etapa B: 224 condiciones, 803 s, **cero warnings**, 40 544 filas de QC de kernel
todas aprobadas (error de simetría máx. 5.11e-15, error de diagonal máx.
8.88e-15, autovalor mínimo −1.02e-12).

Los 24 tests verifican contra una construcción densa `kron` independiente, con
convención de bits declarada por separado: coincidencia densa para
`L ∈ {1,2,3}` × CZ on/off × cadena/todos los pares, cancelación del `C_E`
final en `K_F`, invariancia por inversión de cadena, expectaciones Pauli
densas, `eta=0` elimina el bloque de pares, PSD/simetría/diagonal unidad en
todas las familias, identidad `K^r` para copias independientes, y que la
familia `iqp_zz` reproduce el feature map histórico.

---

## 4. Dos bugs reales encontrados

Ambos con test de regresión. Ninguno era visible con los kernels publicados.

1. **Convención de bits invertida.** El camino rápido de estado producto
   construía los qubits del menos significativo al más significativo, mientras
   las puertas asumían little-endian, así que el qubit `i` no estaba en el bit
   `i`. `IQP` y `Product` son invariantes a ese relabeling y nunca lo
   expusieron; `K_F` y `K_P` no lo son.

2. **Test de empate por cero exacto.** Con `n_OP` en la representación, las
   distancias "positivas" eran ruido de cancelación de orden 1.11e-16, así que
   `gamma` salía 9e15 y `K_P` colapsaba a la identidad (rango efectivo 97.21).
   El diagnóstico reportaba 1.1% de pares empatados cuando el valor real era
   77.9%. Corregido con tolerancia relativa; tras la corrección la fracción
   registrada (0.779046) coincide con la calculada independientemente sobre los
   descriptores crudos (0.7790), `gamma` baja a 5.65 y el rango efectivo a
   1.402.

---

## 5. Resultados contra las hipótesis de tu sección 8

### Hipótesis 1 — el IQP es poco sensible al orden. **Confirmada y ampliada.**

No solo a `s=0.125` ni solo en `d=10`. CKA de orden puro (`ranked` contra
`ranked_original`, conjunto idéntico) **≥ 0.9986 en todo `d` y toda familia**;
exactamente 1.000000 a `d=2`, como exige la invariancia por relabeling.

Predictivamente, 72 contrastes emparejados por pliegue: delta de AUROC medio
**+0.0028**, mediana **exactamente 0.0000**, |delta| máximo 0.0365, 52 de 72 con
|delta| < 0.01. Distribución de pliegues mejorados de 5:
`{0:13, 1:18, 2:19, 3:14, 4:6, 5:2}` — centrada en 1-2, indistinguible de una
moneda.

El contraste de **conjunto**, en cambio, da +0.07 a +0.21 de AUROC a `d=1` y
`d=2`, y se desvanece a partir de `d=5`.

### Hipótesis 2 — la mezcla no conmutante aumenta la sensibilidad. **Refutada en el régimen estudiado.**

CKA(CZ activo, CZ apagado), mediana sobre las 28 representaciones:

| s | CKA |
|---:|---:|
| 0.125 | 0.99982 |
| 0.25 | 0.99781 |
| 0.5 | 0.97631 |
| 1.0 | 0.84550 |

El encoder **sí entrelaza**: pureza media de un qubit 0.891 a `s=1.0` en
`original_d10` (0.9996 a `s=0.125`). El
overlap de fidelidad apenas lo nota. Y a `s=1.0` el kernel de estado completo ya
está concentrado, así que el régimen donde el entrelazador empieza a verse es el
mismo donde el kernel deja de ser útil.

Lo que sí mueve `K_F` es **la segunda carga de datos**, no la interacción que la
separa.

### Hipótesis 3 — una lectura de correlaciones filtra diferencias globales. **Mitad confirmada, mitad refutada.**

La lectura proyectada sí da geometría distinta y mejor condicionada. Pero **no
por las correlaciones**: `eta=0` y `eta=1` son indistinguibles.

### Hipótesis 4 — los cuatro descriptores retirados aportaban señal complementaria. **No sostenida como se planteaba.**

El contraste de conjunto se desvanece a partir de `d=5`, y la alineación de
clase **baja** al añadir descriptores al prefijo reordenado. En Development
quitar descriptores ayuda; en holdout perjudica.

### Hipótesis 5 — parte del efecto de añadir qubits es cambio de ancho. **Confirmada.**

El rango efectivo sigue a `d` casi independientemente del subconjunto: 2.063
(`original`) contra 2.022 (`ranked`) a `d=6`. La caída publicada de 3.156 a
2.022 es un efecto de dimensión, no del subconjunto elegido.

Sobre la rejilla de escala, la similitud media fuera de la diagonal de IQP cae
un factor 115 (0.7505 → 0.0065) mientras `K_P` con ancho adaptativo apenas se
mueve (0.3993 → 0.3833). Ambas cifras son de `original_d10`.

### Ranking completo de ablaciones (CKA mediana; menor = más efecto)

| elemento ablacionado | s=0.125 | s=0.25 | s=0.5 | s=1.0 |
|---|---:|---:|---:|---:|
| cargas de datos (`L=2` vs `L=1`) | 0.96672 | 0.92468 | 0.76872 | **0.56240** |
| conjunto de aristas (cadena vs todos) | 0.99928 | 0.99571 | 0.96557 | 0.83748 |
| entrelazador `C_E` | 0.99982 | 0.99781 | 0.97631 | 0.84550 |
| lectura proyectada vs fidelidad (a `gamma=1`) | 0.99398 | 0.98029 | 0.95223 | 0.88553 |
| bloque de correlaciones (`eta=1` vs `eta=0`) | 0.99998 | 0.99994 | 0.99913 | 0.99055 |

De las dos ideas que dan nombre a los kernels —recarga con mezcla no conmutante,
y correlaciones por pares en la lectura— **lo que funciona es la recarga, y lo
que no aporta es ni la mezcla ni las correlaciones**.

---

## 6. El resultado que cambia la conclusión

### 6.1 El control clásico

Añadí `rbf_median`: la **misma heurística de ancho** aplicada directamente a los
diez descriptores estandarizados, sin estado y sin circuito, bajo el protocolo
anidado idéntico.

Nota técnica: con la heurística de la mediana este kernel es **exactamente
invariante a la escala** de los descriptores, porque la escala se cancela entre
las distancias y el ancho. No tiene parámetro de escala; sus 16 candidatos salen
de cuatro multiplicadores de ancho × cuatro valores de `C`. Está verificado como
test.

Development, mejor de las ocho familias cuánticas contra mejor de las dos
clásicas, en cada `d`:

| d | mejor cuántica | familia | mejor clásica | delta |
|---:|---:|---|---:|---:|
| 1 | 0.6470 | `fidelity_single` | 0.6467 | −0.0002 |
| 2 | 0.6902 | `projected_median` | 0.6977 | **+0.0075** |
| 3 | 0.7172 | `projected_grid_median` | 0.7233 | **+0.0061** |
| 4 | 0.7224 | `projected_grid_absolute` | 0.7232 | +0.0008 |
| 5 | 0.6964 | `projected_median` | 0.6934 | −0.0030 |
| 6 | 0.6714 | `projected_local` | 0.6767 | **+0.0052** |
| 7 | 0.6933 | `fidelity_single` | 0.6833 | **−0.0100** |
| 8 | 0.7010 | `iqp_zz` | 0.7117 | **+0.0108** |
| 9 | 0.7151 | `iqp_zz` | 0.7141 | −0.0010 |
| 10 | 0.7273 | `fidelity_noentangle` | 0.7261 | −0.0011 |

El control clásico es **estrictamente mejor en 5 de 10** valores de `d`, y queda
dentro de 0.005 de AUROC o por encima en **9 de 10**. El único `d` donde algo
cuántico saca más de 0.005 es `d=7`, por 0.0100, y es `fidelity_single` — la
variante separable de una sola carga, es decir **sin** entrelazamiento ni
recarga. Mejor condición clásica global 0.7566 contra mejor cuántica 0.7594.

**En Development no hay ninguna ventaja cuántica.**

### 6.2 El control de entrelazamiento

Quedaba una afirmación en pie: `K_P` gana en holdout a `d ≥ 7` y la regla de
ancho no lo explica (aplicada al RBF clásico da 0.6967, apenas sobre los 0.6911
de IQP). Pero el RBF clásico corre sobre `d` descriptores y `K_P` sobre `3d`
observables, así que el margen podía ser del **entrelazamiento** o de la
**expansión dimensional**.

Se separan apagando el entrelazador: sin `C_E` el estado es un producto, cada
expectación local depende solo de su propio descriptor, y el kernel se reduce a
un RBF clásico sobre una expansión trigonométrica de **la misma dimensión `3d`**.
Mismo protocolo, misma regla de ancho, misma dimensión; lo único que cambia es
si hay entrelazamiento.

AUROC de holdout, media sobre brazos:

| d | `projected_local` | sin CZ | 1 carga sin CZ | `rbf_median` | `iqp_zz` |
|---:|---:|---:|---:|---:|---:|
| 6 | 0.6647 | 0.6639 | 0.6631 | 0.6626 | **0.6756** |
| 7 | 0.7284 | 0.7265 | **0.7292** | 0.7036 | 0.6791 |
| 8 | **0.7199** | 0.7002 | 0.6967 | 0.6933 | 0.6942 |
| 9 | **0.7255** | 0.7011 | 0.7147 | 0.6975 | 0.6964 |
| 10 | **0.7185** | 0.7175 | 0.6863 | 0.6923 | 0.6948 |
| **media d≥7** | **0.7231** | 0.7113 | 0.7067 | 0.6967 | 0.6911 |

Contraste emparejado celda a celda, entrelazado menos no entrelazado, misma
representación y mismo `d`:

* 30 celdas: media **+0.0009**, mediana **+0.0001**, |delta| máx. 0.0680, el
  entrelazado gana en **16 de 30**;
* restringido a `d ≥ 7`: media +0.0117, mediana **+0.0015**, gana en 10 de 12.

**El entrelazamiento aporta una mediana de +0.0001 de AUROC.** Lo que separa a
la lectura proyectada del RBF sobre descriptores es la expansión de `d` a `3d`
rasgos trigonométricos locales, que es enteramente clásica.
`projected_local_single` —una carga, sin entrelazador, el mapa más simple
posible— da 0.7292 en `d=7`, el mejor valor de esa columna, por encima de
cualquier variante entrelazada.

La mejor condición individual del estudio sigue siendo entrelazada
(`projected_local`, `ranked_original`, `d=9`, AUROC 0.7689, TP 14, FP 2) y ahí
el entrelazador vale +0.068. Pero es **una celda de 30** cuya distribución
emparejada está centrada en cero. Tomarla como evidencia sería exactamente el
error contra el que la propuesta advierte.

---

## 7. Problemas concretos de la propuesta que conviene corregir

### 7.1 La rejilla `gamma ∈ {0.1, 1, 10}` no sirve

Con `v` normalizado por bloque, la mediana de distancias² en Development es
≈ 0.031, así que la heurística pide `gamma ≈ 33`; los anchos realizados por
pliegue van de 10 a 35. Medido en `original_d10`, `s=0.125`:

| gamma | media off-diag | SD off-diag | CKA vs `K_F` | CKA vs `−d²` | rango efectivo |
|---:|---:|---:|---:|---:|---:|
| 0.1 | 0.996374 | 0.002758 | 0.976310 | 0.999994 | 1.03 |
| 1.0 | 0.964654 | 0.026070 | 0.982298 | 0.999430 | 1.26 |
| 10.0 | 0.718247 | 0.161322 | **0.996951** | 0.964005 | 3.81 |
| 32.72 | 0.397623 | 0.230484 | 0.918374 | 0.833039 | 14.53 |
| 100.0 | 0.127123 | 0.172533 | 0.692229 | 0.592862 | 74.00 |

A `gamma` de 0.1 y 1 el kernel está en **régimen lineal**: CKA contra `−d²` de
0.9999 y 0.9994, es decir es prácticamente una función afín de la distancia al
cuadrado. Es el kernel casi constante del que tu propia propuesta advierte.

Y `gamma = 10`, el tope de tu rejilla, es justo el valor que **más imita al
kernel de fidelidad** (CKA 0.99695). O sea: el brazo de 48 candidatos satura en
el borde superior de su rejilla y su mejor opción es la que más se parece al
kernel del que debía diferenciarse. Su media de ancho realizado es ≈ 5.

**Sugerencia: reemplazar la rejilla absoluta por multiplicadores de la
heurística.** El brazo `projected_grid_median` (`{0.5, 1, 2} ×` la heurística)
cubre el régimen correcto.

### 7.2 El límite de discretitud es más fuerte de lo que parecía

| descriptor | valores distintos | fracción de pares empatados | pos. original | pos. ranked |
|---|---:|---:|---:|---:|
| `n_OP` | 5.0 | **0.7792** | 8 | 1 |
| `MolLogP` | 566.0 | 0.0000 | 1 | 2 |
| `NumHDonors` | 10.4 | 0.3605 | 4 | 3 |
| `NumRotatableBonds` | 17.2 | 0.1001 | 5 | 4 |
| `TPSA_SP` | 366.8 | 0.0044 | 3 | 5 |
| `sasa002_frac_polar_hetero_only` | 552.2 | 0.0010 | 10 | 6 |
| `NumAromaticRings` | 5.8 | 0.2967 | 6 | 7 |
| `MolWt` | 551.4 | 0.0001 | 2 | 8 |
| `nHalogen` | 11.8 | 0.3415 | 7 | 9 |
| `LiPHEX_prediction` | 568.8 | 0.0000 | 9 | 10 |

`n_OP` tiene cinco valores distintos y 624 de 712 moléculas comparten uno: el
77.9% de los pares empatan exactamente. Y sin embargo es el que más alineación
de clase aporta. Alineación centrada kernel-etiqueta, dentro de entrenamiento,
IQP a `s=0.125`:

| d | brazo `original` | brazo `ranked` |
|---:|---:|---:|
| 1 | 0.0324 | **0.2259** |
| 2 | 0.0324 | 0.1874 |
| 3 | 0.0307 | 0.1719 |
| 5 | 0.0401 | 0.1327 |
| 7 | 0.0385 | 0.1122 |
| 8 | **0.1118** | 0.1081 |
| 10 | 0.1019 | 0.1019 |

`n_OP` solo da 0.2259, siete veces la de `MolLogP` solo. Añadir descriptores al
prefijo reordenado **diluye la alineación monótonamente** hasta 0.1019 en
`d=10`. El brazo original **crece**, y su salto está exactamente en `d=8`, que
es donde `n_OP` entra. Las dos curvas convergen en `d=10` porque ahí el conjunto
es el mismo.

La estructura de clase del kernel es **máxima con un solo descriptor y se
diluye al añadir los demás**. Los `d` pequeños miden identidad y discretitud del
descriptor, no tamaño de representación.

### 7.3 Development y holdout no coinciden sobre `d`

En las ocho familias el máximo de Development del brazo `ranked` cae en `d=2` a
`4`. El mejor del barrido entero es `projected_median` en `ranked_d02`:
AUROC 0.7594 ± 0.0956, MCC agrupado 0.4461, TP 89, FP 24 — contra 0.7130 de la
condición publicada `original_d10`.

El holdout prefiere `d = 7` a `10` (0.68-0.73) y pone `d=2` entre los peores
(≈ 0.57-0.59).

**El barrido no identifica un `d` óptimo**: da dos respuestas según la
partición, y el holdout es reutilización retrospectiva, así que no puede
arbitrar. El máximo de Development además está sobre 30 celdas elegidas después
de verlas todas, así que está sesgado al alza por selección. Lo informativo es
que el patrón aparece en las ocho familias independientemente, y que en el brazo
`original` `d=1` y `d=2` son los **peores** valores (0.54-0.60): no es un efecto
del número de qubits, es `n_OP` entrando primero.

### 7.4 CR8 no selecciona nada

De 240 celdas, 61 detectan al menos uno de los dos positivos, y varias detectan
los dos. **No es evidencia de nada**: con dos positivos y diez negativos,
detectar los dos viene con 5 o 6 falsos positivos, y el AUROC CR8 se mueve entre
0.33 y 0.75 sin patrón. Se reporta solo por completitud del registro.

---

## 8. Resumen de la situación

Las seis hipótesis quedan así:

| hipótesis | resultado |
|---|---|
| 1. Insensibilidad al orden | confirmada y generalizada a todo `d` |
| 2. La mezcla no conmutante ayuda | refutada en el régimen estudiado |
| 3. Las correlaciones filtran lo inútil | refutada en su mecanismo; la lectura local sí ayuda |
| 4. Los descriptores retirados aportaban | no sostenida como se planteaba |
| 5. Parte del efecto de `d` es ancho | confirmada |
| 6. *(añadida)* Algo cuántico aporta sobre un kernel clásico comparable | **refutada** |

Esto **no invalida el trabajo publicado**: el arnés lo reproduce a seis
decimales. Lo que dice es que el mecanismo que se le atribuía no es el que
opera. Interpretación mía, discutible: eso sigue siendo publicable como estudio
de ablación sistemático que identifica qué componente hace el trabajo, con el
control clásico que casi nunca se hace.

---

## 9. Lo que NO se hizo, y límites que siguen en pie

* Todo hereda que el orden de descriptores se eligió mirando Development
  completo. El eje `d` no es una pregunta limpia mientras eso siga así.
* El holdout histórico es reutilización retrospectiva, con 49 positivos. No
  arbitra nada.
* No se verificaron las condiciones de concentración de Thanasilp et al.; solo
  se observa que `K_P` con ancho adaptativo no se concentra en esta rejilla de
  escala.
* No hay ninguna afirmación de ventaja computacional, ni de hardware.
* No se tocó ningún archivo existente ni se commiteó nada.

---

## 10. Preguntas abiertas, por prioridad

1. **¿Existe algún régimen de este dataset donde el entrelazamiento pague?**
   Todo lo medido vive en escalas donde o el entrelazador no llega al kernel
   (`s ≤ 0.5`), o el kernel ya está concentrado (`s = 1.0`). ¿Hay una ventana
   intermedia? Requiere barrer `s` más fino y medir contraste y efecto
   conjuntamente. Si no existe para 712 moléculas y 10 descriptores, conviene
   decirlo explícitamente en el paper en vez de dejarlo abierto.
2. **¿Qué hace `n_OP` que los demás no?** Cinco valores, 78% de pares
   empatados, y la mayor alineación de clase. Parece casi una variable
   indicadora. Si un modelo de una sola regla la iguala, el kernel no está
   aportando sobre ella.
3. **¿Por qué Development prefiere `d=2` y el holdout `d=7-10`?** Solo se
   resuelve con una partición nueva no observada.
4. **¿Por qué la familia que gana en holdout pierde en Development?**
   `projected_local` es la mejor en holdout a `d ≥ 7` y de las peores en
   Development en ese mismo rango. O el holdout tiene estructura que Development
   no representa, o es una celda afortunada.
5. **¿Puede una lectura de correlaciones diseñada sí aportar?** El bloque `c`
   actual no mueve nada porque sus valores son de orden 0.003 y la normalización
   por `sqrt(9|E|)` los diluye más. Un peso aprendido por bloque cambiaría eso,
   pero entonces hay que decidir si se adapta el encoder o la lectura, no ambos.
6. **¿Se puede hacer el barrido no retrospectivo?** Repetir la selección de
   descriptores dentro de cada entrenamiento, al coste de perder comparabilidad
   con lo publicado.

---

## 11. Qué necesito de ti

1. ¿Aceptas estos resultados como los que van a la propuesta? ¿Hay alguno que
   creas que está sobreleído, en particular la refutación de la hipótesis 6?
2. ¿Aceptas reemplazar la rejilla `gamma` absoluta por multiplicadores de la
   heurística, y el tercer brazo `ranked_original` como parte del diseño?
3. ¿Cuál de las seis preguntas abiertas pondrías primero?
4. ¿Commiteamos, y en qué granularidad — uno solo, o separando arnés /
   resultados / documentación?
