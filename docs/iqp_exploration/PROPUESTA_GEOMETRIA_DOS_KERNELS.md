# BeeQ: propuesta de dos kernels y estudio de su geometría

**Estado:** documento para discusión; no implementa ni ejecuta nuevos experimentos. No modifica el manuscrito, modelos, predicciones ni conclusiones publicadas. Fecha de revisión bibliográfica: 8 de diciembre de 2026.

## 1. Objetivo y dirección de la investigación

Queremos entender **cómo las interacciones entre descriptores construyen una similitud molecular**, qué cambia al reorganizar o reducir la representación y si esos cambios ayudan fuera de muestra. No buscamos simplemente una matriz distinta ni más entrelazamiento. Buscamos relaciones verificables entre representación, circuito, geometría, discriminación y decisiones.

Proponemos dos kernels nuevos **para BeeQ**, no dos métodos cuya novedad bibliográfica afirmemos:

1. **Fidelidad con recarga de datos y mezcla no conmutante:** comparar estados completos generados mediante dos capas de datos separadas por conexiones entre qubits.
2. **Proyectado de observables locales y correlaciones por pares:** comparar una representación observable del mismo estado, conservando correlaciones seleccionadas explícitamente.

Ambos se estudiarían en las tres condiciones ya fijadas: diez descriptores originales, diez reordenados y seis seleccionados. Compartir inicialmente el encoder evita cambiar circuito y lectura simultáneamente: el primer kernel compara estados completos; el segundo compara un resumen observable. Son funciones de similitud diferentes, aunque compartan preparación. Ninguno está entrenado ni probado todavía en BeeQ.

La pregunta siguiente sería qué parte conviene adaptar: escala, interacciones, profundidad o lectura. Aprender esos parámetros queda para una fase posterior, después de entender los mapas fijos.

## 2. Punto de partida: qué sabemos y qué no

El análisis ejecutado comparó únicamente IQP-ZZ, con el mismo conjunto molecular y validación por clusters. Bundle definitivo: [`full_20261208_repeat`](../../results/iqp_exploration/full_20261208_repeat). Véanse [resultados](RESULTADOS.md) y [auditoría independiente](INDEPENDENT_REVIEW.md).

| IQP-ZZ | AUROC Development, media ± SD | AUPRC Development, media ± SD | AUROC holdout | TP / FP holdout |
|---|---:|---:|---:|---:|
| Diez originales | 0.713 ± 0.106 | 0.645 ± 0.112 | 0.696 | 4 / 3 |
| Diez reordenados | 0.723 ± 0.114 | 0.646 ± 0.139 | 0.692 | 11 / 10 |
| Seis seleccionados | 0.658 ± 0.088 | 0.550 ± 0.109 | 0.656 | 7 / 2 |

La mejora media de reordenar no es consistente: AUROC sólo aumenta en dos folds y no mejora en holdout. Seis reduce la discriminación Development, aunque en ese holdout mejora ciertas decisiones y AUPRC. Ninguna variante IQP detecta los dos tóxicos CR8. Dos positivos no permiten inferencia poblacional.

A escala común 0.125 y fuerza ZZ=1, original/reordenado tiene CKA 0.999315, mientras original/seis tiene 0.853753. Esto acredita cambios de matrices, no ventajas predictivas. El rango efectivo no centrado cambia de 3.156 a 3.161 al reordenar y a 2.022 con seis. Que el espacio de estados tenga dimensión 1,024 o 64 no significa que la geometría molecular ocupe efectivamente todas esas dimensiones.

**Límite esencial:** el orden y los seis descriptores se formularon mirando AUROC univariante sobre todo Development. La comparación es retrospectiva, no una selección de variables validada de forma insesgada. Una variable con poca señal sola puede aportar información condicional, y una señal alta individual no decide dónde ubicarla en un circuito.

En el IQP actual las interacciones son diagonales y de vecinos en cadena. Cerca de ciertos regímenes de escala, cambiar algunas parejas puede alterar poco las fidelidades. Es una explicación plausible de la alta alineación, no una causa demostrada. La eliminación de cuatro variables y sus conexiones cambia mucho más la representación; no permite adjudicar el efecto exclusivamente al número de qubits.

## 3. Las tres representaciones que deben permanecer explícitas

| Condición | Orden de descriptores | Qubits |
|---|---|---:|
| Original | MolLogP, MolWt, TPSA_SP, NumHDonors, NumRotatableBonds, NumAromaticRings, nHalogen, n_OP, LiPHEX_prediction, sasa002_frac_polar_hetero_only | 10 |
| Reordenada | n_OP, MolLogP, NumHDonors, NumRotatableBonds, TPSA_SP, sasa002_frac_polar_hetero_only, NumAromaticRings, MolWt, nHalogen, LiPHEX_prediction | 10 |
| Seis | Primeros seis del orden reordenado | 6 |

El primer qubit no recibe mayor importancia por estar primero. En cadena abierta tiene un vecino; los interiores tienen dos. Invertir completamente una cadena con operaciones homogéneas y conexiones simétricas constituye un relabeling y debe preservar el kernel. Una búsqueda entre órdenes equivalentes no añade diversidad real.

## 4. Kernel 1: fidelidad con recarga y mezcla no conmutante

### Definición propuesta

Para z estandarizado exclusivamente en el entrenamiento del fit, definir

\[
E_s(z)=\bigotimes_{i=1}^{d} R_Z(sz_i)R_Y(sz_i),
\qquad C_E=\prod_{(i,j)\in E}CZ_{ij}.
\]

La aplicación de operadores es de derecha a izquierda. El encoder inicial sería

\[
|\psi(z)\rangle=E_s(z)C_E E_s(z)|0\rangle^{\otimes d},
\qquad K_F(z,z')=|\langle\psi(z)|\psi(z')\rangle|^2.
\]

E es inicialmente la cadena abierta de la posición de los descriptores. Hay dos cargas de datos y una capa entrelazante intermedia; no hay parámetros variacionales aprendidos en esta primera prueba. El patrón exacto de ejes, orden de puertas, capas y escala debe quedar congelado antes de implementar.

La recarga de datos tiene antecedentes en [Pérez-Salinas et al.](https://arxiv.org/abs/1907.02085). Su trabajo estudia clasificadores; el circuito y la kernelización concretos de arriba son una **propuesta nuestra inspirada en esa idea**, no una transcripción ni una mejora validada por ese artículo.

### Por qué aporta una hipótesis diferente del IQP actual

Las rotaciones Y no conmutan en general con las conexiones CZ. La segunda carga de datos hace que la mezcla intermedia pueda influir en el overlap; no es simplemente agregar más términos ZZ a la misma fase diagonal. Reordenar las columnas cambia qué parejas interactúan y cómo se procesa después esa información.

Esto permite explorar dependencias no separables de los valores de entrada. No implica que cada conexión represente un mecanismo químico ni que la no conmutatividad garantice utilidad. Algunas entradas, escalas o simetrías pueden hacer que el efecto sea pequeño.

### Geometría esperada y posibles resultados negativos

La fidelidad compara proyectores de estados completos y define un kernel PSD. La distancia inducida entre dichos proyectores satisface

\[
\|\rho(z)-\rho(z')\|_F^2=2[1-K_F(z,z')],
\quad \rho(z)=|\psi(z)\rangle\langle\psi(z)|.
\]

La repetición de rotaciones introduce una dependencia trigonométrica más rica. Podría cambiar la sensibilidad a determinadas combinaciones o regiones de descriptores. También puede introducir aliasing periódico, redundancia o sobreajuste. Un rango efectivo mayor no garantiza mejor generalización.

A escala muy pequeña y dentro de un régimen local regular, las fidelidades pueden seguir respondiendo aproximadamente a una métrica cuadrática. A escalas grandes, moléculas distintas pueden plegarse sobre codificaciones similares. Profundidad y entrelazamiento mayores pueden reducir el contraste útil de overlaps bajo ciertas condiciones. Son hipótesis a medir, no predicciones de que ocurrirá aquí.

### Controles indispensables

- Quitar C_E manteniendo las dos cargas: distingue recarga local de interacción entre qubits.
- Una sola carga sin entrelazante: referencia separable de este encoder; no confundirla con el Product RY original.
- Mover una unitaria fija común al final debe dejar la fidelidad invariante. En particular, **C_E E_s(z)** sólo como capa final común no cambiaría la fidelidad respecto de E_s: se cancela en el overlap. Ese diseño no sirve para probar correlaciones en K_F.
- Reversión de cadena y relabeling consistente: control de simetrías y del orden de bits.
- Medir matrices y no sólo entrelazamiento: pueden existir estados entrelazados sin geometría predictivamente útil.

La cancelación anterior se refiere a fidelidad completa; una rotación común sí puede cambiar una lectura local restringida si altera los observables efectivamente medidos. No transferir automáticamente una invariancia de K_F a cualquier kernel proyectado.

## 5. Kernel 2: proyectado de observables y correlaciones

### Definición propuesta y relación con la literatura

Partir inicialmente del mismo rho(z) del kernel 1. Los kernels proyectados comparan propiedades reducidas del estado en vez de su overlap global; [Huang et al.](https://www.nature.com/articles/s41467-021-22539-9) proponen, entre otras opciones, una similitud gaussiana sobre matrices de densidad reducidas de un qubit. Aquí proponemos **una extensión concreta para discusión**, que añade correlaciones por arista; no atribuimos esta fórmula exacta al artículo.

Para a,b en {X,Y,Z}, calcular

\[
m_i^a(z)=\langle\sigma_i^a\rangle_z,\qquad
c_{ij}^{ab}(z)=\langle\sigma_i^a\sigma_j^b\rangle_z-m_i^a(z)m_j^b(z).
\]

Las c son correlaciones conectadas del estado. Pueden reflejar correlaciones clásicas o cuánticas; una c no nula **no es por sí sola un test de entrelazamiento**, una asociación estadística entre columnas del dataset ni una interacción toxicológica.

Construir el vector real

\[
v(z)=\left[\frac{m(z)}{\sqrt{3d}},
\sqrt{\eta}\frac{c_E(z)}{\sqrt{9|E|}}\right],
\qquad K_P(z,z')=\exp[-\gamma\|v(z)-v(z')\|_2^2].
\]

Propuesta inicial: eta=1 fija, y gamma positiva elegida sólo por CV interna. Esta normalización por tamaño de bloque permite comparar distancias medias de observables al cambiar d; no es una equivalencia exacta de capacidad entre seis y diez. Sin normalización, añadir observables puede cambiar por sí solo el ancho efectivo. Comparar versiones normalizadas y no normalizadas sería una ablación posterior, identificada como tal.

El kernel es PSD por ser una gaussiana sobre un vector real fijo. No se debe sustituir la distancia por una matriz arbitraria de similitudes sin comprobar esa propiedad. El resumen tiene 3d+9(d−1) coordenadas para una cadena: 111 con diez qubits y 63 con seis; muchas pueden ser dependientes, cero o redundantes.

### Qué geometría añade

K_P distingue moléculas por perfiles locales y de pares seleccionados. Estados globalmente distintos pueden resultar idénticos bajo ese resumen, por lo que es una geometría más gruesa de forma deliberada. Eso podría descartar diferencias irrelevantes, pero también perder señal útil presente en correlaciones de orden superior.

Los vectores v, mapas de c y contribuciones de cada bloque a la distancia permiten investigar qué observables separan dos moléculas. Es una explicación del **modelo**, no una identificación causal del mecanismo de toxicidad.

Hacer explícita la lectura ofrece una comparación útil: si K_F cambia mucho mientras v apenas cambia, las diferencias residen en información no capturada por los observables elegidos. Si K_P mejora fuera de muestra con el mismo encoder, habría evidencia de que esa lectura constituye un mejor sesgo inductivo para el protocolo, no de superioridad universal.

### Controles para evitar interpretaciones erróneas

- eta=0: sólo observables locales; eta=1: locales más correlaciones. Es una ablación, no otra familia anunciada como experimento principal.
- Apagar CZ: permite comprobar si c se anula para estados producto y si queda señal por la transformación local.
- Conjunto fijo de todos los pares como diagnóstico adicional: en la versión de aristas, reordenar cambia **el circuito y qué pares se leen**. Usar todos los pares separaría parcialmente esos dos efectos. Dimensiones de ese resumen: 435 con diez y 153 con seis, antes de redundancias. No añadirlo al presupuesto principal sin acordarlo.
- No comparar CKA o espectros sin registrar gamma y la normalización: un nuevo kernel casi constante o casi identidad puede deberse a ancho, no al encoder.
- El modelo es un kernel clásico gaussiano sobre características derivadas de estados cuánticos. No es conceptualmente menos válido por ello, pero no demuestra ventaja computacional.

## 6. Diseño de la siguiente comparación, todavía sin ejecutar

La matriz principal propuesta tiene **seis condiciones nuevas**:

| Familia | Diez originales | Diez reordenados | Seis seleccionados |
|---|---|---|---|
| Fidelidad con recarga K_F | Propuesto | Propuesto | Propuesto |
| Proyectado correlacional K_P | Propuesto | Propuesto | Propuesto |

Las tres condiciones IQP ya ejecutadas son referencias, junto con Product/RBF para geometría donde sean compatibles. Mantener X10, moléculas, clusters y los folds originales. Los controles adicionales de esta propuesta no se presentan como ya aprobados ni ejecutados.

### Geometría: dos preguntas distintas

**A. Qué cambia con parámetros comunes:** fijar s, profundidad y, para K_P, gamma/eta en las tres representaciones. Comparar matrices sobre exactamente los mismos IDs, incluyendo un control de los mismos seis en orden original. El valor s=0.125 es una referencia histórica razonable, no una transferencia garantizada del ancho entre arquitecturas.

**B. Qué geometría produce el modelo seleccionado:** realizar la búsqueda dentro de cada entrenamiento y examinar además las matrices de sus configuraciones elegidas. Este contraste mezcla arquitectura y selección de parámetros; no presentarlo como efecto exclusivo del orden.

### Predicción

Conservar cinco folds externos y cuatro internos, SVC precomputed con class_weight=balanced, selección por media interna de AUROC, métricas externas sin pesos y umbral desde OOF interno con la misma regla de MCC y desempates. Scaler y cualquier selección adicional de variables deben ajustarse sólo dentro del entrenamiento correspondiente.

Como punto inicial para discutir presupuesto: K_F con L=2 fijo y la rejilla histórica de cuatro escalas por cuatro C, 16 candidatos. K_P añade gamma: con tres valores y L/eta fijos son 48 candidatos. Esa diferencia debe declararse y acompañarse de tiempo/costo; no fingir igualdad de presupuesto. Si buscamos igualdad estricta de 16, fijar gamma antes o prefijar 16 tuplas s/gamma/C. No escoger esas tuplas mirando el resultado externo. Los valores definitivos de gamma quedan pendientes de acordar mediante una regla exclusivamente de entrenamiento.

El efecto del orden puede estudiarse también a hiperparámetros fijos para aislarlo mejor; la comparación con búsqueda responde otra pregunta. Si se estudia profundidad, regularización de observables o topologías adicionales, separar sus presupuestos en una fase posterior.

No usar CR8 ni el holdout histórico para escoger encoder, selección, escala, gamma, semilla o umbral. Sus evaluaciones siguen siendo retrospectivas. Se puede aprender de los resultados ya vistos para formular hipótesis, pero no llamar confirmatoria a la siguiente reutilización de esos mismos conjuntos.

## 7. Instrumentos para entender cómo se forma la geometría

| Diagnóstico | Qué pregunta responde | Qué no permite concluir |
|---|---|---|
| Matriz Gram y diferencia por par, mismos IDs | Qué relaciones moleculares cambian | Que el cambio sea útil o químicamente causal |
| CKA centrada | Cuánto coinciden estructuras de similitud | Identidad, ventaja o concentración exponencial |
| Espectro centrado y no centrado, rango efectivo | Qué diversidad espectral ocupa el dataset | Que más rango sea mejor |
| Distribución off-diagonal y percentiles | Si las similitudes conservan contraste | Una ley asintótica con sólo dos tamaños |
| Alineación a etiquetas dentro de entrenamiento y validación | Si hay estructura de clase transferible | Que alineación de entrenamiento pruebe generalización |
| Pureza de estados reducidos y entropía local | Cuánta mezcla local produce el encoder | Importancia de un descriptor o toxicidad |
| Mapas m y c; ablación de conexiones | Qué observables/aristas cambian la similitud | Relaciones biológicas causales |
| Derivadas de K respecto de s, entradas o acoplamientos | Dónde es sensible la geometría | Importancia global estable sin estudiar escalado y distribución |
| Distancia local/Jacobiano del mapa | Qué direcciones de entrada se amplifican localmente | La geometría global o la calidad clínica/regulatoria |

Guardar por separado mapas con etiquetas para interpretación retrospectiva y decisiones de selección. Un gráfico coloreado por CR8 no debe convertirse en otro criterio de ajuste.

Una ablación sin reajuste mide dependencia del modelo actual; reajustar después de quitar una conexión mide si otras conexiones pueden reemplazarla. Son preguntas diferentes. Para comparar K_P entre tamaños, medir también normas de cada bloque, número de observables y distancias después de normalizar.

## 8. Hipótesis para debatir y cómo podrían refutarse

1. **El IQP actual es poco sensible al orden a la escala seleccionada.** Predicción: matrices muy alineadas aunque algunas aristas cambien. Ya es compatible con los resultados, pero no prueba una causa única. Barrer s y apagar ZZ en diagnósticos de entrenamiento ayudaría a separar ancho y conectividad.
2. **La mezcla no conmutante aumenta la sensibilidad a las parejas.** Predicción: el cambio de orden altera más K_F que el IQP a controles adecuados de escala. Se refuta en el rango estudiado si los kernels siguen casi iguales o la ablación CZ no cambia nada. Tampoco un delta mayor demostraría mejor predicción.
3. **Una lectura de correlaciones filtra diferencias globales poco útiles.** Predicción: K_P tiene geometría y estabilidad diferentes, quizá mejor AUROC/AUPRC fuera de muestra. Se refuta si pierde señal o no mejora respecto de lectura local/controles de ancho. El resumen puede ser demasiado limitado.
4. **Los cuatro descriptores retirados aportaban señal complementaria.** Compatible con la caída de seis, pero también hay cambios de topología y regularización. Comparar los mismos seis en dos órdenes y luego ablaciones controladas permitiría discriminar explicaciones; el resultado actual no identifica qué descriptor causó la caída.
5. **Parte del efecto de añadir qubits es sólo cambio de ancho.** Predicción: un control clásico de escala o una normalización de observables explica parte del cambio. Si se cumple, no atribuirlo a una nueva capacidad cuántica.

Estas son hipótesis contrastables, no conclusiones sobre BeeQ. Hay que aceptar también matrices distintas con rendimiento igual o peor, y mejor sensibilidad a costa de más falsas alarmas.

## 9. Más o menos qubits: separar recursos de información

Hay al menos cuatro experimentos diferentes, que no deben agruparse bajo «más qubits»:

- Quitar o agregar descriptores: cambia la información disponible además de d.
- Codificar los mismos descriptores mediante recarga en menos qubits: conserva valores de entrada, cambia su distribución por capas y el circuito. Permitiría estudiar compresión sin borrar automáticamente variables.
- Duplicar codificaciones en más qubits: cambia recursos sin aportar necesariamente información nueva. Para copias independientes del estado completo, la fidelidad pasa exactamente de K a K^r; eso puede equivaler a agudizar similitudes. Si se agregan interacciones entre copias, esa identidad deja de ser aplicable.
- Añadir ancillas y operaciones: puede cambiar el mapa si interactúan de manera pertinente. Una ancilla fija separable no cambia la fidelidad; tampoco basta añadir una unitaria final común.

Mantener arquitectura, densidad de conexiones, profundidad, normalización y presupuesto explícitos. Pasar de diez a seis reduce amplitudes simuladas de 1,024 a 64, pero la Gram sigue teniendo N×N entradas y el costo total no baja necesariamente dieciséis veces. Más qubits tampoco prueba más información efectiva.

El IQP de una sola fase diagonal en cadena admite una contracción clásica eficiente, como se deriva en el [memo entrenable](TRAINABLE_KERNELS_RESEARCH.md). Para los nuevos circuitos no debe suponerse que esa recurrencia siga siendo válida ni que sean clásicamente difíciles: las cadenas de profundidad fija pueden admitir simulación eficiente por redes tensoriales. El objetivo inicial es estudiar geometría y utilidad, no demostrar ventaja computacional.

No extrapolar una ley de concentración exponencial desde seis y diez qubits. Haría falta una serie controlada que mantenga identificada la información, escala, arquitectura y convención de lectura.

## 10. Puente hacia aprender el kernel

Sólo después de establecer los mapas fijos, aprender primero escala y fuerza global, después escalas por descriptor y acoplamientos por conexión. Para conexiones entrenables se puede estudiar RZZ con parámetros en lugar de CZ fijo, pero debe identificarse como otro encoder y demostrar que su ubicación no se cancela en fidelidad.

Cada theta debe reaprenderse desde cero dentro de cada entrenamiento interno. Optimizar una Gram con etiquetas de todo Development y después cortarla para validación produciría filtración. Usar alineación centrada balanceada o regularización requiere especificar su fórmula, datos y presupuesto; el esquema propuesto está en el memo previo.

Para K_P, elegir entre adaptar el encoder y adaptar pesos de lectura: entrenar ambos a la vez impide identificar qué aportó cada uno. No debe llamarse «aprendizaje del circuito» si sólo se optimiza una gaussiana sobre observables ya congelados. [Hubregtsen et al.](https://arxiv.org/abs/2105.02276) constituye un antecedente de aprendizaje por alineación; esa literatura no garantiza mejora en BeeQ.

## 11. Revisión de la propuesta y decisiones pendientes

**Revisión conceptual realizada:** ambos kernels tienen una construcción PSD; las conexiones del kernel 1 están entre cargas de datos para evitar cancelación trivial; el kernel 2 define explícitamente qué correlaciones compara; se separan encoder/lectura, escala/capacidad, geometría/predicción y representación/recursos. No son implementaciones verificadas.

Antes de autorizar ejecución, acordar:

1. Mantener estos dos candidatos y la preparación compartida, o preferir arquitecturas distintas aceptando mayor confusión causal.
2. Confirmar L=2, cadena CZ y ejes RY/RZ del mapa fijo inicial.
3. Fijar gamma y el presupuesto comparable de K_P, con eta=1 primaria y eta=0 como control.
4. Decidir si el control de seis en orden original será sólo geométrico o también predictivo.
5. Definir si la siguiente fase seguirá con hipótesis retrospectivas fijas o repetirá la selección de descriptores dentro de entrenamiento; para una confirmación independiente, reservar nuevos datos.

La próxima entrega, después de discutir esta propuesta, sería un protocolo congelado y luego una implementación con pruebas de normalización, PSD, cross-kernels, invariancias, escalado, presupuestos, original reproducido, OOF y hashes. **No se ejecuta nada de eso como parte de este documento.**

## 12. Fuentes primarias y límites de atribución

Las fuentes siguientes sustentan ideas generales; las ecuaciones y combinaciones concretas propuestas para BeeQ se identificaron como propias. No hay resultados publicados de estos candidatos sobre BeeQ.

- [Pérez-Salinas et al., Data re-uploading for a universal quantum classifier, Quantum 4, 226 (2020)](https://arxiv.org/abs/1907.02085). DOI 10.22331/q-2020-02-06-226. Se verificaron autores, resumen y metadatos del preprint; la página editorial directa no abrió. Antecedente de recarga, no evidencia de nuestro kernel específico.
- [Huang et al., Power of data in quantum machine learning, Nature Communications 12, 2631 (2021)](https://www.nature.com/articles/s41467-021-22539-9). DOI 10.1038/s41467-021-22539-9. El contenido recuperado de la fuente editorial incluye la ecuación de kernel gaussiano sobre 1-RDM. El bloque de correlaciones conectadas de esta propuesta es una extensión propia.
- [Shaydulin y Wild, Importance of Kernel Bandwidth in Quantum Machine Learning, Physical Review A 106, 042407 (2022)](https://arxiv.org/abs/2111.05451). DOI 10.1103/PhysRevA.106.042407. Resumen y metadatos verificados. Motiva controlar ancho; no se transfieren sus resultados numéricos a BeeQ.
- [Thanasilp et al., Exponential concentration in quantum kernel methods](https://arxiv.org/abs/2208.11060), publicado en Nature Communications 15, 5200 (2024), DOI 10.1038/s41467-024-49287-w. Resumen y autores verificados en preprint; el sitio editorial no abrió en esta consulta. Sus condiciones de concentración no se suponen verificadas aquí.
- [Hubregtsen et al., Training Quantum Embedding Kernels on Near-Term Quantum Computers, Physical Review A 106, 042431 (2022)](https://arxiv.org/abs/2105.02276). DOI 10.1103/PhysRevA.106.042431. Resumen y metadatos verificados; antecedente de embeddings aprendidos por alineación, no garantía de generalización.

Material local: `src/quantum_feature_maps.py`, [protocolo previo](PROTOCOL.md), [resultados](RESULTADOS.md), [control geométrico](../../results/iqp_geometry_control/PAIRWISE.csv) y [memo de aprendizaje](TRAINABLE_KERNELS_RESEARCH.md). Toda cifra observada de este documento corresponde al IQP ya ejecutado, no a los dos candidatos nuevos.
