"""Build the final R1 handoff from validated artifacts; fits no models."""
from pathlib import Path
import argparse
import hashlib
import json
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]

def md(frame):
    def fmt(value):
        return f'{value:.6f}' if isinstance(value,(float,np.floating)) else str(value).replace('|','/')
    return '| '+' | '.join(frame.columns)+' |\n| '+' | '.join(['---']*len(frame.columns))+' |\n'+'\n'.join('| '+' | '.join(fmt(v) for v in row)+' |' for row in frame.itertuples(index=False,name=None))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',type=Path,required=True);p.add_argument('--repeat',type=Path,required=True)
    p.add_argument('--audit',type=Path,required=True);args=p.parse_args()
    run=args.run.resolve();repeat=args.repeat.resolve();audit=json.loads(args.audit.read_text())
    assert audit['status']=='passed', 'Final handoff requires independent audit to pass'
    for r in [run,repeat]: assert json.loads((r/'STATUS.json').read_text())['status']=='complete'
    summary=pd.read_csv(run/'NESTED_SUMMARY.csv');folds=pd.read_csv(run/'NESTED_FOLD_METRICS.csv')
    external=pd.read_csv(run/'EXTERNAL_METRICS.csv');mapping=pd.read_csv(run/'ARM_REPRESENTATION_MAP.csv')
    assert len(summary)==336 and len(folds)==1680 and len(external)==672
    arm=mapping[['ARM','QUBITS','REPRESENTATION','DUPLICATE_OF_ARM']].merge(summary.drop(columns=['QUBITS']),on='REPRESENTATION')
    selected=arm[((arm.ARM=='original')&(arm.QUBITS==10))|((arm.ARM=='ranked')&(arm.QUBITS.isin([2,6,10])))]
    columns=['FAMILY','ARM','QUBITS','AUROC_MEAN','AUROC_SD','AUPRC_MEAN','AUPRC_SD','POOLED_MCC','TP','FP']
    cols=[c for c in columns if c in selected]
    mainfamilies=['iqp_zz','fidelity_reupload','projected_median','projected_local','fidelity_noentangle','projected_local_noentangle','rbf_median','rbf_fixed']
    selected=selected[selected.FAMILY.isin(mainfamilies)].sort_values(['QUBITS','ARM','FAMILY'])
    p2=arm[(arm.FAMILY=='projected_median')&(arm.ARM=='ranked')&(arm.QUBITS==2)].iloc[0]
    c2=arm[(arm.FAMILY=='rbf_median')&(arm.ARM=='ranked')&(arm.QUBITS==2)].iloc[0]
    paired=[]
    for rep in ['original_d10','ranked_d10','ranked_d06','ranked_d02']:
        base=folds[(folds.REPRESENTATION==rep)&(folds.FAMILY=='iqp_zz')].set_index('OUTER_FOLD')
        for family in mainfamilies:
            f=folds[(folds.REPRESENTATION==rep)&(folds.FAMILY==family)].set_index('OUTER_FOLD')
            if family=='iqp_zz':continue
            delta=f.AUROC-base.AUROC
            paired.append(dict(REPRESENTATION=rep,FAMILY=family,DELTA_AUROC=delta.mean(),SD_DELTA=delta.std(ddof=1),FOLDS_POSITIVE=int((delta>0).sum())))
    geom=pd.read_csv(ROOT/'results/r1_validation_20261210/order_all_scales/ORDER_BY_SCALE.csv')
    minima=geom.groupby(['FAMILY','SCALE'],as_index=False).CKA.min().rename(columns={'CKA':'MIN_CKA_OVER_D'})
    out=ROOT/'docs/iqp_exploration';out.mkdir(exist_ok=True)
    selected[cols].to_csv(out/'R1_VALIDATED_COMPARISONS.csv',index=False,lineterminator='\n')
    arm.to_csv(out/'R1_VALIDATED_ALL_ARMS.csv',index=False,lineterminator='\n')
    pd.DataFrame(paired).to_csv(out/'R1_VALIDATED_PAIRED.csv',index=False,lineterminator='\n')
    status=json.loads((run/'STATUS.json').read_text())
    numeric=json.loads((ROOT/'results/r1_validation_20261210/numerical_invariance_v2/VALIDATION.json').read_text())
    assert numeric['status']=='passed'
    text=f'''# Handoff final: validación y corrección del barrido R1 de BeeQ

**Alcance:** validación del estudio recibido, sin introducir nuevas familias ni aprender parámetros del circuito. Las familias «parametrizadas» de R1 tienen mapas fijos y búsqueda de hiperparámetros; no son kernels variacionales ya entrenados. La comparación principal solicitada se centra en Development. Los resultados externos se conservan y verifican como registro, no seleccionan el siguiente experimento.

## 1. Dictamen y fuentes de verdad

El material recibido fue preservado antes de editar el runner o corregir textos en `results/r1_validation_20261210/received_snapshot`. Los bundles antiguos no se sobrescriben. El manifiesto original no debe leerse como dictamen final: varias afirmaciones eran demasiado categóricas, había un recuento incorrecto de CR8 y faltaban artefactos necesarios para reproducir todas las decisiones internas.

Bundle auditado: `{run.relative_to(ROOT).as_posix()}`.
Repetición independiente: `{repeat.relative_to(ROOT).as_posix()}`.
Auditoría: `{args.audit.resolve().relative_to(ROOT).as_posix()}`.
Protocolo y análisis adicionales: `VALIDATION_R1_INDEPENDENT.md` y `REVISION_CIENTIFICA_R1.md`.

La validación de los bundles actuales no reconstruye mágicamente el código exacto de ejecuciones históricas cuyos hashes no corresponden a los archivos recibidos. Esa limitación se conserva; la corrección consiste en ejecuciones nuevas con fuentes y artefactos registrados, no en reemplazar los hashes antiguos.

## 2. Qué se comprobó y qué cambió

- Se mantuvieron moléculas, X10, particiones 5×4 por clusters, semillas, grids, SVC balanceado, métrica de selección y regla de umbral. No se entrenó una familia nueva para esta validación.
- Se reconstruyeron los 336 casos únicos: 12 familias × 28 representaciones. Los 30 brazos lógicos contienen dos duplicados que no se reajustan. Son 1.680 filas de folds externos de validación anidada en Development y 672 filas de métricas de los conjuntos externos.
- Se añadieron registros internos auditables de particiones/escalado, predicciones OOF para umbral y modelos finales, y congelación persistida previa al scoring externo. Consultar el esquema y comprobaciones efectivas en la auditoría, no sólo los comentarios del código.
- La repetición se compara con la primera ejecución y con los tres bundles predictivos recibidos. Las diferencias y tolerancias se documentan en la evidencia; no se ajustan resultados para obligar coincidencia.
- Se repitió la geometría y se extendió la comparación de orden a todas las escalas declaradas, con los mismos descriptores en ambos lados y sin entrenamiento ni selección predictiva.
- Los tests de construcción densa, PSD, observables, simetrías y heurística de ancho se complementan con auditorías de datos y decisiones. Que pasen los tests físicos no era suficiente para validar todo el pipeline.

Se completaron {audit['fits_both_runs']:,} ajustes entre las dos ejecuciones completas y {audit['tests']['passed']} tests. La comparación independiente de las siete tablas globales incluye valores numéricos y las identidades de parámetros/variables. La repetición coincide también byte a byte en los 12 archivos científicos comparados por condición —4.032 en total—, incluidos los 336 modelos finales. Los detalles y tolerancias están en el registro de validación.

Archivos principales: `src/parametrized_sweep.py` incorpora los registros locales y la frontera de congelación; `src/parametrized_artifacts.py` guarda el modelo portable; `src/parametrized_audit.py` verifica semántica y scores; `src/r1_compare_artifacts.py` compara tablas; `src/r1_geometry_replay.py` y `src/r1_order_scale_validation.py` verifican geometría; `src/r1_numerical_order_audit.py` investiga el control numérico. `src/parametrized_sweep_report.py`, `src/r1_final_handoff.py` y `src/r1_validation_report.py` derivan figuras, tablas y documentos sin reajustar los modelos principales. `tests/test_parametrized_audit.py` añade las comprobaciones semánticas. Los manifiestos de ejecución contienen las versiones efectivas, aunque el código de documentación se haya completado después.

## 3. Qué se obtuvo: comparación justa en Development

Development contiene 712 moléculas: 222 positivas y 490 negativas. AUROC/AUPRC son medias de los cinco folds con desviación estándar muestral; AUPRC usa `average_precision_score`, conforme al protocolo. MCC y TP/FP corresponden a OOF agrupadas con los umbrales propios de cada fold. Las diferencias entre familias comparan el mismo conjunto y orden de descriptores. El presupuesto es 16 candidatos salvo los dos grids proyectados ampliados de 48, que deben reportarse por separado.

{md(selected[cols])}

### Diferencias emparejadas de AUROC contra IQP con la misma representación

{md(pd.DataFrame(paired))}

Con diez originales, la recarga entrelazada y el proyectado principal no superan la AUROC media del IQP. El control de recarga sin CZ es competitivo; eso motiva estudiar la transformación local, sin afirmar que toda interacción sea inútil. Los cambios de decisión al umbral pueden ser favorables aun cuando AUROC disminuye.

Con seis, el proyectado mejora frente al IQP de seis, pero no todos los componentes mejoran simultáneamente: reduce falsos positivos y también puede perder verdaderos positivos. El contraste debe reportar ranking y decisiones por separado.

Con dos primeros descriptores del ranking (`n_OP` y `MolLogP`), el proyectado muestra una señal favorable contra IQP con esas mismas dos entradas. Su posición dentro de un barrido extenso se eligió retrospectivamente: no es una estimación insesgada de un ganador global ni prueba de que dos sea el número óptimo de qubits.

El RBF de ancho adaptativo sobre esas mismas dos entradas obtiene AUROC {c2.AUROC_MEAN:.6f} y AUPRC {c2.AUPRC_MEAN:.6f}, frente a {p2.AUROC_MEAN:.6f} y {p2.AUPRC_MEAN:.6f} del proyectado. La diferencia de AUROC es {p2.AUROC_MEAN-c2.AUROC_MEAN:+.6f}; no prueba superioridad estadística. Las decisiones OOF son TP/FP={int(c2.TP)}/{int(c2.FP)} en RBF frente a {int(p2.TP)}/{int(p2.FP)} en el proyectado. Ese contraste más exigente evita atribuir al componente cuántico una ganancia demostrada sólo respecto del IQP. El archivo `R1_VALIDATED_ALL_ARMS.csv` conserva los 360 brazos lógicos, con sus duplicados identificables; no son 360 experimentos independientes.

## 4. Geometría: corrección de la conclusión sobre el orden

El archivo original de CKA entre representaciones se calculó en la escala ancla 0.125. No justificaba extender «CKA ≥ 0.9986» a todo el barrido de escala. Recalculamos 200 comparaciones de orden puro: cinco familias × diez tamaños × cuatro escalas.

{md(minima)}

El orden puede importar geométricamente más a escalas altas. Esa observación no demuestra que ayude a predecir. Tampoco un kernel casi igual a escala pequeña implica invariancia matemática exacta. Para estados separables y para simetrías como invertir una cadena homogénea sí hay invariancias que deben comprobarse como controles.

### Diferencias numéricas en un control invariante

La invariancia matemática del kernel no garantiza identidad numérica de todo el pipeline. En `fidelity_noentangle`, diez variables, los dos órdenes tienen la misma AUROC media, pero FP OOF cambia de 26 a 28. Ocho ajustes diagnósticos reprodujeron los cuatro folds internos del primer fold externo: la diferencia máxima entre matrices Gram fue {numeric['max_gram_difference']:.3g}, mientras la diferencia entre scores OOF internos llegó a {numeric['max_threshold_oof_score_difference']:.6g}. El SVC original usa tolerancia {numeric['svc_tol']}; la optimización discreta del umbral selecciona 0.289512 frente a 0.131441. La diferencia se reproduce sin CZ y no constituye evidencia de una interacción cuántica ni de un beneficio físico del orden.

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

Estado del runner: `{status['status']}`. Estado de la auditoría independiente: `{audit['status']}`. Los estados se leen de artefactos, no se infieren de que existan CSV. Cualquier límite histórico de procedencia y cualquier discrepancia numérica debe permanecer visible en los registros enlazados.

Destino de publicación: rama `codex/iqp-order-six-exploration`, sin merge a `main`; el historial y el remoto de Git registran el estado del commit y su publicación. El manifiesto final de entrega es `results/r1_validation_20261210/FINAL_DELIVERY_MANIFEST.csv`. Los documentos antiguos remiten a esta versión y sus textos íntegros permanecen en la copia recibida. No hay ejecuciones predictivas pendientes para este alcance; siguen abiertos la recuperación de fuentes históricas y los experimentos futuros propuestos.
'''
    (out/'HANDOFF_VALIDADO_FINAL_R1.md').write_text(text,encoding='utf-8',newline='\n')
    print('Final handoff generated from passed independent audit:',out/'HANDOFF_VALIDADO_FINAL_R1.md')

if __name__=='__main__':main()
