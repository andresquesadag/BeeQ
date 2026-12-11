# Revisión científica del material R1 recibido

Este análisis distingue evidencia numérica, alcance de los controles e interpretación. La validación predictiva definitiva y su repetición se registran por separado; este texto no las da por aprobadas anticipadamente. La copia íntegra recibida está en `results/r1_validation_20261210/received_snapshot`.

## Resultados que se conservan

Las cifras de los artefactos recibidos no se sustituyen por conveniencia editorial. La primera revisión reprodujo exactamente las tres condiciones IQP anteriores a nivel de scores OOF, umbrales y decisiones, y recalculó las 672 filas de métricas externas de los tres bundles con diferencias menores a 1e-16. Los 24 tests de los encoders pasaron. Eso no era todavía una validación de todas las decisiones internas ni una recuperación de las fuentes históricas cuyos hashes discrepan.

La repetición geométrica reconstruyó exactamente las 1.120 filas de GEOMETRY, las 9.730 comparaciones entre matrices ancla, las 560 ablaciones y las 20 filas de resumen de ablaciones. Los archivos de comparación correspondientes se conservan bajo `results/r1_validation_20261210`.

## Qué cambia en las conclusiones

### El efecto del orden depende de la escala

Las comparaciones ancla no justifican una casi invariancia universal. Se recalcularon 200 comparaciones: cinco familias, diez tamaños, cuatro escalas, manteniendo el mismo conjunto de variables en ambos órdenes. En fidelidad con recarga, diez variables, CKA original/reordenado es 0.999780 a escala 0.125 y 0.884973 a escala 1. En lectura proyectada se observan efectos mayores en algunos tamaños. Esto cambia una afirmación geométrica, no prueba que reordenar mejore predicción.

Hay invariancias exactas bajo hipótesis concretas —por ejemplo, inversión de una cadena homogénea o permutación de factores separables— que deben distinguirse de diferencias simplemente pequeñas a una escala particular. El recuento de folds con delta positivo no constituye una prueba de equivalencia ni un experimento de moneda; los empates y entrenamiento compartido importan.

### Recarga, CZ y correlaciones son contribuciones diferentes

Un control sin CZ es pertinente, pero comparar dos pipelines que seleccionan escala y C por separado no identifica exclusivamente el efecto físico de la puerta. Es un efecto del procedimiento completo. Un contraste a parámetros comunes responde otra pregunta y debe acompañarlo cuando se atribuya un mecanismo.

Las contribuciones observadas de CZ o del bloque de correlaciones pueden ser pequeñas bajo ciertas normalizaciones sin que los estados sean separables o sin que sus efectos sean exactamente cero. CKA elevada no es una prueba de equivalencia predictiva. Hay que conservar las diferencias favorables y desfavorables por condición, en vez de resumirlas como «no aporta nada».

### Coordenadas no equivalen a información nueva

Sin entrelazador, el proyectado local es una gaussiana sobre una transformación clásica de cada descriptor. Es un control fuerte. Sin embargo, sus 3d coordenadas de Bloch no son 3d variables independientes: un descriptor parametriza una curva de observables relacionados. El mapeo es determinista y no añade información ausente en los datos originales. Lo que puede cambiar es el sesgo inductivo y la métrica accesible al clasificador.

La competitividad de este control no demuestra que todas las mejoras procedan exclusivamente de «expansión dimensional», ni que las interacciones sean irrelevantes en cada condición. Tampoco más entrelazamiento demuestra utilidad. Una conclusión defendible es que no se establece una ventaja predictiva consistente y atribuible a esos componentes frente a los controles incluidos.

### Tamaño, subconjunto y grafo siguen parcialmente confundidos

`ranked` frente a `ranked_original` mantiene las variables y modifica su orden: es un control útil. `ranked_original` frente a `original`, a igual d, modifica el conjunto y también las parejas adyacentes inducidas. No identifica un efecto puro de información separado de topología. Dos rangos efectivos parecidos no prueban que todo sea un efecto de dimensión.

Los prefijos conocidos no constituyen selección de variables anidada. El máximo sobre familias, brazos y tamaños es una elección retrospectiva adicional al HPO interno. Debe reportarse descriptivamente y sin llamar a ese máximo una estimación insesgada del procedimiento que lo eligió. Los grids de 48 y 16 candidatos tampoco deben describirse como presupuesto idéntico.

## Lectura centrada en Development

Con diez originales, los candidatos principales de recarga entrelazada y proyectado no superan AUROC media de IQP; un control de recarga separable sí es competitivo. Con seis, el proyectado mejora frente al IQP de seis y cambia la recuperación/falsas alarmas. Con dos entradas (`n_OP`, `MolLogP`), el proyectado muestra una señal favorable en los cinco folds frente al IQP de las mismas entradas. Estas observaciones merecen seguimiento, pero no un ganador universal ni una explicación causal por número de qubits.

El término «no hay ninguna ventaja cuántica» debe reemplazarse por una conclusión acotada a estas familias, controles y protocolo. Este estudio tampoco evalúa ventaja computacional o hardware. Las hipótesis «confirmadas» o «refutadas» del handoff recibido deben formularse con el régimen preciso, tamaños de efecto y resultados negativos, evitando conclusiones universales.

## Correcciones factuales y de procedencia

- CR8 contiene ocho moléculas, dos positivas y seis negativas; el texto de diez negativas era incorrecto.
- El texto «exactamente a seis decimales» mezcla igualdad numérica con redondeo. En las tres anclas IQP se verificó igualdad efectiva de los scores OOF guardados; para otros casos hay que consultar las comparaciones ejecutadas, no extender esa propiedad por analogía.
- Manifiestos de payload válidos no resuelven hashes de fuentes discordantes. Las fuentes desconocidas se declaran desconocidas; la repetición auditada registra las nuevas fuentes efectivas, no reescribe las antiguas.
- Un orden correcto en el código —seleccionar antes de evaluar— debe complementarse con congelación y artefactos persistidos para reconstruir esa frontera. No conservarlos era una brecha de evidencia, no una filtración demostrada.
- Los fracasos iniciales de lanzamiento o pilotos no son corridas completas y se registran como tales. No se incluyen como éxitos en los recuentos.

## Próximas preguntas, después de validar

La validación posterior completó dos campañas de 336 condiciones con identidad
de los resultados y 4.032 archivos científicos comparados entre ejecuciones.
El dictamen ejecutado está en `VALIDATION_R1_INDEPENDENT.md`; este texto conserva
la separación entre las comprobaciones iniciales y las completadas después.

Un diagnóstico adicional reprodujo ocho ajustes internos de
`fidelity_noentangle`, diez variables. Dos órdenes matemáticamente equivalentes
producen diferencias Gram de hasta 5.22e-15, pero scores internos que difieren
hasta 0.000797 y umbrales 0.289512 frente a 0.131441. Cambian dos falsos positivos
OOF. La invariancia del encoder no implica identidad numérica del solver y de
la selección discreta de umbral. No atribuir esa diferencia a interacciones;
un control de orden canónico o tolerancias sería un cambio de protocolo aparte.

Primero aislar señal del descriptor y transformación de lectura en una comparación pequeña de las mismas dos variables. Después separar ancho, recarga, CZ y peso de correlaciones con controles a parámetros fijos y con búsqueda, identificando ambos análisis. Sólo entonces proponer aprendizaje de escalas/acoplamientos dentro de cada entrenamiento. No ampliar simultáneamente familias, tamaños, topología y optimización para perseguir el mejor número observado.

La prioridad es explicar un contraste reproducible y limitado, no confirmar de antemano que más componentes cuánticos o menos qubits deben ayudar.
