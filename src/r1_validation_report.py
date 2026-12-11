"""Write the executed R1 validation record only after the independent gate passes."""
from pathlib import Path
import argparse
import json

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--audit', type=Path, required=True)
    args = p.parse_args()
    audit = json.loads(args.audit.read_text(encoding='utf-8'))
    assert audit['status'] == 'passed'
    folder = args.audit.resolve().parent
    legacy = json.loads((folder / 'FULL_VS_LEGACY_INDEPENDENT.json').read_text())
    repeat = json.loads((folder / 'FULL_VS_REPEAT_INDEPENDENT.json').read_text())
    assert legacy['status'] == repeat['status'] == 'passed'
    cfg = json.loads((ROOT / 'results/parametrized_validation_20261210_full/CONFIG.json').read_text())
    text = f'''# Registro de validación independiente R1

Fecha de trabajo: 10 de diciembre de 2026, Costa Rica. El tiempo UTC de los archivos puede corresponder al día siguiente. Dictamen: **{audit['status']}**, condicionado a los límites históricos y científicos descritos abajo.

## Alcance y preservación

Se auditó el estudio R1 recibido, centrando la interpretación en Development. No se agregaron arquitecturas ni se entrenó un kernel variacional. Se conservaron los tres bundles predictivos originales, la geometría y las ablaciones. Nueve archivos recibidos —fuentes, tests y documentos— fueron copiados antes de editar a `results/r1_validation_20261210/received_snapshot`, con sus hashes. La rama de trabajo es `codex/iqp-order-six-exploration`.

La auditoría encontró discrepancias entre hashes históricos de fuentes y archivos disponibles: `parametrized_kernels.py` y `parametrized_sweep.py` del sweep principal, y `parametrized_sweep.py` del control clásico. Los archivos no tenían una versión histórica recuperable en Git; la búsqueda en historiales locales de editores no la recuperó. **No se establece cuál fue el código histórico exacto.** La solución fue reproducir el análisis con fuentes copiadas y verificadas en cada nueva ejecución, sin cambiar manifiestos antiguos.

## Ejecuciones completadas y criterios

- Piloto `parametrized_validation_20261210_smoke2`: 20 condiciones, cuatro familias y tamaños pequeños; 8.620 ajustes SVC. Las 19 columnas numéricas comunes de los resúmenes coincidieron exactamente con las celdas recibidas. Recarga de los 20 modelos finales: error de scores cero.
- Dos ejecuciones completas separadas, `parametrized_validation_20261210_full` y `parametrized_validation_20261210_repeat`: 336 condiciones únicas cada una, {audit['fits_per_run']:,} ajustes por ejecución y {audit['fits_both_runs']:,} entre ambas. No se cuentan lanzamientos abortados como éxitos.
- {audit['tests']['passed']} tests de `tests/` aprobados. Incluyen comparación de circuitos/observables con construcción densa independiente, PSD, simetrías y ancho; y rechazo de un escalador alterado aun después de recalcular sus hashes.
- Geometría repetida con captura de fuentes: 1.120 condiciones, 9.730 comparaciones ancla y mapa de 30 brazos; ablaciones: 560 pares y resumen de 20 filas. Coincidencia de datos exacta con los CSV recibidos.
- Extensión geométrica de orden: 200 comparaciones de las mismas variables, cinco familias, diez tamaños y cuatro escalas. No hay ajuste predictivo ni selección por etiquetas en esta extensión; el ranking de variables sí es retrospectivo.

Cada ejecución completa contiene 18.816 registros locales de escalado, 43.008 filas de candidatos HPO, 55.216 controles de matrices, 2.016 pools de umbral y 1.196.160 predicciones internas para umbrales. Se verificaron las 239.232 predicciones OOF anidadas y las 63.504 predicciones externas por ejecución. Los 30 brazos contienen dos representaciones duplicadas: 28 únicas × 12 familias = 336 fits de pipelines, equivalentes a 360 brazos lógicos, no 360 experimentos independientes.

## Comprobaciones semánticas independientes

El auditor reconstruye los identificadores oficiales y sus órdenes en cada partición, comprueba separación de clusters en ambos niveles y recalcula media, varianza y escala sólo sobre entrenamiento. Verifica conteos y pesos SVC `N/(2 n_c)`, semillas, convergencia y advertencias. No pondera las métricas de evaluación.

Recalcula la mediana de distancias mediante diferencias directas, independientemente de la caché agrupada del runner. Comprueba las ramas de fallback por distancias empatadas y el ancho realizado en cada partición. Tolerancia del ancho: `rtol=2e-9`, `atol=1e-10`, para acomodar diferencias de evaluación algebraica; no se permite uso de filas de validación.

Reconstruye el ganador HPO a partir de los AUROC internos y los desempates declarados; verifica el presupuesto de 16 candidatos, o 48 en los dos grids ampliados. Recalcula cada umbral a partir de sus scores internos OOF, maximizando MCC y desempatando por balanced accuracy, menor valor absoluto y menor valor numérico. Confirma cobertura sin duplicación y pertenencia de cada observación a su fold correcto.

Cada modelo final conserva scaler, entradas, especificación y clasificador. Antes de evaluar externos se persiste `DEVELOPMENT_FREEZE.json`; después se verifica que esos archivos sigan intactos y que el modelo recargado produzca los mismos scores. El auditor reconstruye los cross-kernels por separado del método de scoring del modelo guardado; tolerancia de scores `1e-10`. Máximo error observado primera ejecución: {audit['full']['max_forward_score_error']:.3g}; repetición: {audit['repeat']['max_forward_score_error']:.3g}. Recalcula todas las métricas desde etiquetas/predicciones sin pesos, tolerancia `1e-12`.

Las primitivas cuánticas usadas por el auditor tienen tests contra construcción densa independiente. **El auditor no constituye un segundo simulador cuántico completo.** Los modelos de cada fold externo no se guardaron como pickles separados; se conservan sus parámetros, auditorías y predicciones. La repetición completa verifica su reproducibilidad.

## Comparaciones de procedencia y repetición

Las siete tablas científicas globales se compararon con los tres bundles recibidos y entre ejecuciones. Se incluyen identidades categóricas y JSON de variables/parámetros, no sólo columnas numéricas. Frente a originales: error numérico máximo {legacy['max_numeric_error']:.3g}, {legacy['categorical_mismatches']} discrepancias categóricas. Entre ejecuciones: error numérico máximo {repeat['max_numeric_error']:.3g}, {repeat['categorical_mismatches']} discrepancias categóricas; tolerancia declarada `1e-12`.

Además, los 12 archivos científicos por condición comparados entre ambas ejecuciones —4.032 en total, incluidos los 336 pickles— coinciden byte a byte. Por ello la segunda auditoría reutiliza la comprobación profunda de anchos de la primera **sólo después** de verificar esa identidad de todos los archivos QC y de preprocesamiento. La segunda auditoría sí vuelve a comprobar los demás contenidos semánticos y scores.

Los manifiestos recursivos y snapshots de ocho dependencias verifican los bytes efectivos del entrenamiento. La identidad de resultados actuales no permite afirmar que se hayan recuperado las fuentes históricas desconocidas.

## Incidencias de ejecución

Un lanzamiento temprano del piloto no produjo condiciones y quedó abortado; el piloto válido lleva sufijo `smoke2`. Un supervisor observó `STATUS=complete` unos segundos antes de que terminara de escribirse el manifiesto raíz; se conservó la excepción, se corrigió la espera del supervisor y se reinició la supervisión, sin reentrenar ni alterar resultados. La finalización exige manifiesto validado y auditoría aprobada, no sólo el archivo STATUS. Los intentos preliminares de geometría se conservan como registros; el bundle controlado `geometry_audited` es la evidencia final.

## Reproducir

### Diagnóstico adicional de estabilidad numérica

`numerical_invariance_v2/VALIDATION.json` registra ocho ajustes diagnósticos con C y escala fijos, reproduciendo los cuatro folds internos del primer fold externo en los dos órdenes de diez variables para `fidelity_noentangle`. Las Gram difieren como máximo 5.22e-15, los scores internos hasta 0.000797 y el umbral seleccionado cambia de 0.289512 a 0.131441. Los resultados OOF principales contienen dos falsos positivos adicionales en el orden ranked. Esto es sensibilidad numérica de un pipeline cuyo encoder es matemáticamente invariante, no evidencia de efecto físico del orden. Se mantiene la tolerancia SVC original 0.001 y no se alteran los resultados para forzar identidad. Un primer intento de este diagnóstico abortó por bookkeeping de un método privado después de un ajuste; el fallo está archivado y no cuenta como validación exitosa. Los ocho ajustes diagnósticos se reportan aparte de los 379.232 ajustes de las dos campañas.

```powershell
.\\.venv\\Scripts\\python.exe -m src.r1_numerical_order_audit --run results/parametrized_validation_20261210_full --output-dir results/NUEVO_DIAGNOSTICO_NUMERICO
```

### Campañas y auditorías

Entorno registrado en cada CONFIG: Python {cfg['python']}, NumPy {cfg['numpy']}, scikit-learn {cfg['sklearn']}; semilla {cfg['seed']}. Usar `.venv` y carpetas nuevas, porque el runner impide sobrescribir resultados. Las fuentes efectivas están en `sources/src` dentro de cada bundle; sus hashes y los de las entradas oficiales están en CONFIG. Si el código de trabajo evoluciona, recuperar esas fuentes en una copia aislada para reproducir esta revisión.

```powershell
.\\.venv\\Scripts\\python.exe -c "from threadpoolctl import threadpool_limits; import pytest; threadpool_limits(1); raise SystemExit(pytest.main(['tests','-q']))"
.\\.venv\\Scripts\\python.exe -m src.parametrized_sweep --output-dir results/NUEVO_PILOTO --families iqp_zz fidelity_reupload projected_median rbf_median --max-qubits 2 --jobs 4
.\\.venv\\Scripts\\python.exe -m src.parametrized_sweep --output-dir results/NUEVO_COMPLETO --jobs 8
.\\.venv\\Scripts\\python.exe -m src.parametrized_sweep --output-dir results/NUEVA_REPETICION --jobs 8
.\\.venv\\Scripts\\python.exe -m src.parametrized_audit --run results/NUEVO_COMPLETO --output results/NUEVA_AUDITORIA.json
.\\.venv\\Scripts\\python.exe -m src.parametrized_audit --run results/NUEVA_REPETICION --output results/NUEVA_AUDITORIA_REPETICION.json
.\\.venv\\Scripts\\python.exe -m src.r1_compare_artifacts --left results/NUEVO_COMPLETO --right results/NUEVA_REPETICION --output results/NUEVA_COMPARACION.json
.\\.venv\\Scripts\\python.exe -m src.r1_geometry_replay --output-dir results/NUEVA_GEOMETRIA --jobs 3
.\\.venv\\Scripts\\python.exe -m src.r1_order_scale_validation --output-dir results/NUEVO_ORDEN
```

Los scripts `results/parametrized_validation_20261210_supervise.py` y `results/r1_validation_20261210/finalize_validation.py` documentan los comandos efectivamente usados para supervisar, auditar, comparar y producir el handoff. Sus rutas de salida son las de esta revisión; no relanzarlos contra carpetas existentes. La derivación de tablas/figuras usa `src.parametrized_sweep_report` con el bundle completo y `geometry_audited/geometry`; el handoff usa `src.r1_final_handoff` y requiere auditoría global aprobada.

## Límites abiertos y criterio científico

No se demostró filtración de holdout/CR8 hacia un ajuste. Se comprobó congelación previa a su scoring en estas ejecuciones; ambos conjuntos ya se habían observado y toda ampliación es retrospectiva. CR8 tiene ocho moléculas, dos positivas y seis negativas. El usuario priorizó Development para este dictamen.

El ranking fue observado sobre todo Development: los prefijos elegidos no equivalen a selección de variables anidada. Cambiar tamaño también cambia información y grafo; maximizar sobre el barrido no estima sin sesgo el ganador. Cinco folds compartidos no son cinco ensayos independientes y no se usaron signos positivos como prueba de significancia. No se hicieron nuevos tests inferenciales que permitan declarar superioridad general.

El handoff final detalla señales positivas y negativas, corrige afirmaciones de invariancia universal, distingue discriminación y decisiones al umbral y propone una comparación pequeña futura. No se modifica el paper de MLP ni se transforma este análisis exploratorio en resultados confirmatorios.
'''
    destination = ROOT / 'docs/iqp_exploration/VALIDATION_R1_INDEPENDENT.md'
    destination.write_text(text, encoding='utf-8', newline='\n')
    print(destination)


if __name__ == '__main__':
    main()
