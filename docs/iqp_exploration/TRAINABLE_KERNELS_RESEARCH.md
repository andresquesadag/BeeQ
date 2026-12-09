# BeeQ: investigación separada de kernels entrenables

Estado: investigación y diseño, **sin entrenamiento de kernels nuevos ni resultados predictivos**. Este documento no altera la comparación original/reordenada/seis qubits que se ejecuta en paralelo. Fecha de consulta: 8 de diciembre de 2026. Fuentes verificadas y sus límites de acceso: `SOURCES.json`.

## Qué pregunta conviene responder

La pregunta inicial es si adaptar la geometría a las etiquetas de entrenamiento mejora la discriminación y la recuperación de tóxicos, y si podemos localizar qué interacciones explican el cambio. No es suficiente observar que cambió una matriz Gram o que aumentó la alineación en entrenamiento. Tampoco es necesario aumentar primero la profundidad o usar hardware.

Proponemos una progresión controlada: aprender dos parámetros globales, después escalas por descriptor y acoplamientos por arista; dejar las topologías más amplias, capas no conmutantes y kernels proyectados para pruebas separadas. El caso de seis descriptores y el de diez deben permanecer separados para distinguir representación de adaptación del kernel.

La diapositiva utiliza AUROC univariante sobre Development. No determina importancia condicional ni relaciones causales. Los seis primeros descriptores elegidos a partir de esa figura constituyen una hipótesis retrospectiva; incluso una nueva validación anidada con esa selección prefijada no borra que se observaron las etiquetas de todo Development para formularla. Una estimación independiente de selección requiere elegir descriptores de nuevo dentro de cada entrenamiento o usar un conjunto nuevo al final.

## Lo que implementa BeeQ y qué se puede aprender realmente

`src/quantum_feature_maps.py` implementa un estado uniforme al que aplica una fase diagonal con términos Z locales y ZZ sólo entre vecinos. Para entradas estandarizadas z y signos de base sigma_i en {-1,+1}:

\[
\phi_\theta(z,\sigma)=\sum_i a_i z_i\sigma_i+
\sum_{(i,j)\in E}b_{ij}z_iz_j\sigma_i\sigma_j,
\quad \psi_\theta(z,\sigma)=2^{-d/2}\exp(i\phi_\theta(z,\sigma)).
\]

El original corresponde a una cadena E, a_i=s y b_ij=lambda*s², con lambda=1 y s seleccionado por CV. Es una parametrización de investigación propuesta a partir del código, no un circuito ya entrenado. El kernel K_theta(z,z')=|<psi_theta(z)|psi_theta(z')>|² permanece PSD porque sigue siendo un producto interno de matrices densidad, para un mismo theta congelado aplicado a todos los compuestos. La simetría y PSD no dependen de que la optimización encuentre un mínimo global.

Hay dos cambios inútiles que evitar:

- Una unitaria V_theta común al final de todos los circuitos se cancela exactamente: <V_theta psi(x)|V_theta psi(x')>=<psi(x)|psi(x')>. Hacerla entrenable no modifica un kernel de fidelidad exacto.
- Una fase diagonal aditiva independiente de x también se cancela en las diferencias de fase de este mapa conmutante. No basta agregar ángulos libres al final de la capa actual.

Para cambiar fidelidades hay que modificar la dependencia respecto de los datos, o intercalar transformaciones que no se cancelen. Asimismo, permutar todos los descriptores en Product o en un RBF isotrópico no cambia esos kernels. En una cadena ZZ importan las parejas vecinas, aunque revertir toda la cadena es una simetría exacta, no una topología nueva. Estas afirmaciones se deducen de las fórmulas implementadas; no requieren atribuir una propiedad universal a todos los circuitos IQP.

## Evidencia primaria y su alcance

[Hubregtsen et al., Phys. Rev. A 106, 042431 (2022)](https://arxiv.org/abs/2105.02276) optimizan parámetros del embedding mediante kernel-target alignment. Es un antecedente directo para aprender el mapa, no prueba de que lo aprendido generalice en BeeQ ni de que mayor alineación implique mayor sensibilidad. [Cortes, Mohri y Rostamizadeh, JMLR 13, 795–828 (2012)](https://www.jmlr.org/papers/v13/cortes12a.html) proporcionan el marco de alineación centrada; sus garantías y algoritmos no convierten cualquier ansatz cuántico no convexo en un problema convexo.

[Shaydulin y Wild, Phys. Rev. A 106, 042407 (2022)](https://arxiv.org/abs/2111.05451) muestran el papel de la escala o bandwidth sobre el comportamiento del modelo. Por ello, un control que sólo aprende bandwidth debe preceder a uno con muchos parámetros. No se debe atribuir a una topología nueva una mejora explicable por escala.

[Huang et al., Nature Communications 12, 2631 (2021)](https://www.nature.com/articles/s41467-021-22539-9) estudian geometría y proponen kernels proyectados. Esa familia ofrece otra vía para cambiar la similitud mediante observables reducidos; no es una modificación equivalente a reordenar el circuito de BeeQ.

[Thanasilp et al., Nature Communications 15, 5200 (2024)](https://www.nature.com/articles/s41467-024-49287-w) identifican mecanismos de concentración y señalan que el entrenamiento por alineación también puede sufrirla. La simulación exacta a seis y diez qubits no comprueba por sí sola una ley exponencial, ruido o complejidad de shots.

## Secuencia de experimentos propuesta

| Etapa | Parámetros nuevos | Pregunta y control |
|---|---|---|
| T0 | Ninguno | Terminar comparación original, orden alternativo y seis descriptores. Constituye baseline, no resultado entrenable. |
| T1 | Escala global s y acoplamiento global lambda | ¿Hay beneficio más allá de la búsqueda discreta original de s? Incluir la misma optimización continua sólo de s y un control RBF con bandwidth optimizado. |
| T2a | Escala a_i por descriptor, aristas fijadas | ¿Aprender relevancias anisotrópicas basta? Comparar con RBF anisotrópico sobre los mismos descriptores, entrenamiento y presupuesto. |
| T2b | Acoplamientos por arista, escalas fijas | ¿Qué aporta aprender interacciones una vez fijado bandwidth? Comparar cadena original, reordenada y varias cadenas aleatorias prefijadas con igual número de aristas. |
| T2c | Escalas y aristas conjuntas | ¿Hay un efecto adicional? Una cadena con d descriptores tiene 2d−1 parámetros: 19 en diez qubits, 11 en seis, sin contar hiperparámetros del optimizador/SVC. |
| T3 | Grafo candidato más amplio o mapa con capas intercaladas | Sólo si T1/T2 muestran utilidad reproducible. Grafo completo: d+d(d−1)/2 parámetros antes de restricciones (55/21 para diez/seis). Más capacidad exige más control de sobreajuste. |
| P | Observables locales y kernel proyectado | Línea alternativa separada; no interpretar su diferencia como efecto de la misma fidelidad entrenada. |

Los rangos, penalización, iteraciones y semillas deben prefijarse y registrarse antes de correr cada etapa. Las cotas de escalas/acoplamientos son cambios explícitos de modelo y deben declararse. Primero usar escalas y acoplamientos no negativos acotados, compatibles con el original; permitir signos o suprimir aristas sería otra extensión. No iniciar explorando simultáneamente dimensionalidad, topología, reuploading y umbrales.

## Objetivo entrenable con desbalance de clases

Propuesta concreta, que debe identificarse como una elección metodológica propia y no como una fórmula prescrita por los artículos:

1. Con las n muestras del **entrenamiento del fit actual**, calcular n_1 y n_0. Construir t_i=+1/n_1 para tóxicos y t_i=−1/n_0 para no tóxicos. Así cada clase aporta la misma magnitud total al vector objetivo y sum(t)=0.
2. Definir H=I−11^T/n, Kc=HK_theta H y T=tt^T. T es un objetivo PSD centrado, aunque sus entradas entre clases sean negativas.
3. Maximizar A(theta)=<Kc,T>_F/(||Kc||_F ||T||_F), con una penalización hacia las escalas/aristas originales. Registrar por separado el valor de A y la penalización. Una Gram centrada con norma prácticamente nula se considera degenerada y no una solución útil.
4. El vector t, el escalador, theta y cualquier reserva de stopping pertenecen exclusivamente a ese entrenamiento. Esta normalización del objetivo es distinta de los pesos de clase del SVC; mantener SVC `class_weight=balanced` y evaluación sin pesos conforme al protocolo.

La elección de objetivo balanceado frente a y_i en {-1,+1} cambia el problema de aprendizaje; si se comparan ambos, sus variantes deben estar identificadas y presupuestadas. No corregir el objetivo usando prevalencias de CR8 o holdout.

La alineación es un objetivo sustituto: después se ajusta el SVC y se evalúa AUROC/AUPRC fuera de muestra. No usar MCC en CR8 para decidir theta. Mantener la selección del umbral en OOF de entrenamiento, con MCC máximo y los mismos desempates de BeeQ. Para una utilidad de screening distinta, definir primero una nueva regla de costo y evaluarla como análisis separado.

## Validación anidada y reproducibilidad

En cada fold externo, los cuatro folds internos seleccionan regularización, presupuesto, parametrización y C del SVC. **Cada fit interno vuelve a aprender theta desde cero usando sólo su partición de entrenamiento.** Optimizar una única Gram con todas las etiquetas del outer-training y luego cortar sus filas para CV interna filtraría las etiquetas de validación interna. Aprender theta una vez sobre todo Development y luego realizar CV externa sería una filtración aún mayor.

Si hay stopping basado en rendimiento, crear una reserva por clusters dentro del entrenamiento interno; incluirla y su semilla en el registro. Puede evitarse una reserva adicional usando un presupuesto fijo de optimización seleccionado internamente. En ambos casos, las reglas deben ser idénticas entre controles y variantes. Las reinicializaciones forman parte del presupuesto del método; no elegir una semilla mirando el fold externo.

Tras elegir la configuración en Development, producir OOF finales reaprendiendo theta dentro de cada fold, seleccionar el umbral y ajustar una vez sobre Development completo. Congelar orden de columnas, escalador, theta, C, umbral, versión y hashes antes del scoring externo. Todo análisis con el holdout histórico y CR8 sigue siendo retrospectivo. Un nuevo test prospectivo requiere otra reserva todavía no inspeccionada.

Guardar train IDs/clusters, parámetros inicial/final por fold, trayectoria de alineación/pérdida/norma de gradientes, tiempo, número de evaluaciones, semillas, warnings, matrices de QC, predicciones y todas las configuraciones candidatas. Reportar AUROC/AUPRC por fold y media±SD, BA/MCC agrupados, TP/FN/TN/FP, sensibilidad, especificidad, umbrales y diferencias emparejadas. No convertir cinco folds o dos positivos CR8 en una afirmación de superioridad general.

## Cómo entender los patrones sin confundirlos con mecanismos tóxicos

Para cada fit y sobre un conjunto de referencia bien identificado:

- Comparar Gram inicial/final, matriz delta, CKA respecto del original, Product y RBF; registrar escalas elegidas, distribución de valores fuera de diagonal y espectro/rango efectivo. Distinguir rangos de matrices centradas y no centradas.
- Mostrar mapas de a_i y b_ij con variabilidad entre folds/semillas. La magnitud bruta de b_ij no es una importancia: la distribución de z_i*z_j, interdependencia y periodicidad de fase también importan.
- Ablacionar cada arista poniéndola a cero **sin reajustar** para medir dependencia local del modelo. En una segunda prueba, reajustar tras retirar la arista mide si su función es reemplazable. Las dos pruebas responden preguntas distintas y cualquier selección de aristas debe permanecer dentro del entrenamiento.
- Registrar ||dK/dtheta_j||_F y el cambio de alineación al perturbar un parámetro; comparar contra aristas/órdenes aleatorios con el mismo presupuesto. La estabilidad entre folds es más informativa que una única matriz visualmente atractiva.
- Analizar vecinos que cambian y pares TP/FN/TN/FP antes/después. No elegir el siguiente circuito porque corrige Isocycloseram: ese compuesto ya fue observado. No llamar a una arista descriptor-descriptor una interacción molecular causal o un mecanismo toxicológico.

Se puede derivar el gradiente exacto en el simulador. Si O(x,x')=mean_sigma exp(i[phi(x',sigma)−phi(x,sigma)]), entonces dK/dtheta=2 Re[conj(O) dO/dtheta] y dO/dtheta=i mean_sigma[(dphi(x')−dphi(x)) exp(i Delta phi)]. Esto evita asumir una regla parameter-shift simple para un parámetro que puede aparecer en múltiples términos. Comprobar gradientes analíticos contra diferencias finitas centrales en ejemplos pequeños antes de optimizar datos reales.

## Coste y una simplificación exacta específica del código actual

El simulador general almacena n×2^d amplitudes: seis qubits usan 64 amplitudes y diez usan 1.024 por compuesto. Eso reduce un factor 16 el tamaño del estado, pero no demuestra un factor 16 de velocidad total: selección, QC espectral y SVC también consumen tiempo. Cada actualización del kernel agrega costo al entrenamiento y debe contabilizarse.

**Derivación propia para esta cadena:** el overlap implementado es una suma de Ising unidimensional con coeficientes complejos:

\[
O(x,x')=2^{-d}\sum_{\sigma}\exp\{i[\sum_i\Delta h_i\sigma_i+\sum_{i=1}^{d-1}\Delta J_i\sigma_i\sigma_{i+1}]\}.
\]

Puede contraerse con mensajes de dos estados: v_1(s)=exp(i Delta h_1 s)/2; después v_j(t)=exp(i Delta h_j t) sum_s[v_{j−1}(s) exp(i Delta J_{j−1}st)]/2; finalmente O=sum_t v_d(t). El costo aritmético por par es O(d), no O(2^d), sin aproximación, para esta única capa diagonal de cadena. Escalas/aristas entrenables no rompen esa propiedad. Un grafo general o capas no conmutantes requieren otro análisis.

Se verificó un prototipo transitorio de esta identidad, sin escribir código de producción ni entrenar: once entradas aleatorias estandarizadas simuladas, diez qubits, semilla 123, escala 0.25; diferencia máxima de kernel respecto de `iqp_zz_linear_statevectors` y `fidelity_kernel`: **4.44e−16**. Es una comprobación numérica de la identidad, no un experimento predictivo ni un benchmark de velocidad. Antes de sustituir el backend habría que ampliar tests a cross-kernels, varias dimensiones/escalas/aristas y gradientes, y reproducir las predicciones originales.

Esta vía permite explorar entrenabilidad con menos costo clásico, pero también limita las afirmaciones: el mapa actual de cadena admite evaluación clásica eficiente. No corresponde inferir dureza computacional o ventaja cuántica de la mera palabra IQP ni de tener un espacio de Hilbert grande.

## Decisiones propuestas al terminar los dos experimentos actuales

1. Si el orden o el subconjunto sólo cambian la Gram pero no las métricas consistentemente, mantener el resultado negativo y usar T1 como prueba de sensibilidad de bandwidth; no ampliar el circuito para perseguir un acierto externo.
2. Si hay un cambio estable entre folds, llevar **la misma** representación a T1/T2 con controles de escala y RBF anisotrópico. Separar evidencia de geometría de evidencia predictiva.
3. Aprobar un piloto T1 con gradiente comprobado, número fijo de pasos y pocas semillas; su producto es una estimación de costo y estabilidad, no una nueva evaluación confirmatoria. No ejecutarlo implícitamente como parte de este memo.
4. Sólo después decidir entre aprender aristas/topología o probar observables proyectados. No hay resultados de este estudio que permitan afirmar hoy cuál opción ganará.

El progreso de esta línea debe medirse por una comparación verificable, con incertidumbre y costo explícitos, tanto si mejora como si empeora o deja de cambiar las predicciones.
