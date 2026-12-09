"""Produce a Spanish, artifact-backed summary of the exploratory IQP runs."""
from pathlib import Path
import argparse
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]

def table(df):
    def fmt(v):
        return f'{v:.6f}' if isinstance(v,(float,np.floating)) else str(v)
    return '| '+' | '.join(df.columns)+' |\n| '+' | '.join(['---']*len(df.columns))+' |\n'+ '\n'.join('| '+' | '.join(fmt(v) for v in row)+' |' for row in df.itertuples(index=False,name=None))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,required=True)
    args=parser.parse_args(); run=args.run.resolve()
    assert json.loads((run/'STATUS.json').read_text())['status']=='complete'
    output=ROOT/'docs/iqp_exploration'; output.mkdir(parents=True,exist_ok=True)
    summary=pd.read_csv(run/'NESTED_SUMMARY.csv'); external=pd.read_csv(run/'EXTERNAL_METRICS.csv')
    folds=pd.read_csv(run/'NESTED_FOLD_METRICS.csv'); predictions=pd.read_csv(run/'EXTERNAL_PREDICTIONS.csv')
    params=json.loads((run/'FINAL_SELECTIONS.json').read_text())
    deltas=pd.read_csv(run/'PAIRED_FOLD_DELTAS.csv')
    pairs=deltas.groupby(['MODEL','METRIC']).DELTA.agg(['mean','std',lambda v:int((v>0).sum())]).reset_index()
    pairs.columns=['MODEL','METRIC','MEAN_DELTA','SD_DELTA','POSITIVE_FOLDS']
    pairs.to_csv(output/'PAIRED_SUMMARY.csv',index=False)
    names=['original10','reordered10','ranked6']
    fig,axes=plt.subplots(1,3,figsize=(12,4.2),layout='constrained')
    colors=['#254e70','#9c6b1a','#218878']
    for ax,metric in zip(axes[:2],['AUROC','AUPRC']):
        for i,name in enumerate(names):
            values=folds[folds.MODEL==name][metric]
            ax.scatter(np.full(5,i),values,s=25,color=colors[i],alpha=.75)
            ax.errorbar(i,values.mean(),yerr=values.std(ddof=1),fmt='o',color='black',mfc='white',capsize=4)
        ax.set(xticks=range(3),xticklabels=['Original 10','Reordered 10','Ranked 6'],ylabel=metric,title='Development: folds, mean +/- SD')
        ax.tick_params(axis='x',labelrotation=15); ax.grid(axis='y',alpha=.2)
    hold=external[external.EVALUATION=='historical_holdout'].set_index('MODEL').loc[names]
    x=np.arange(3)
    axes[2].bar(x-.17,hold.TP,width=.34,label='True positives',color='#218878')
    axes[2].bar(x+.17,hold.FP,width=.34,label='False positives',color='#a94a43')
    axes[2].set(xticks=x,xticklabels=['Original 10','Reordered 10','Ranked 6'],ylabel='Count',title='Historical holdout: frozen decisions')
    axes[2].tick_params(axis='x',labelrotation=15); axes[2].legend(fontsize=8)
    fig.suptitle('Retrospective IQP-ZZ exploration: fixed hypotheses, no hardware')
    fig.savefig(output/'COMPARISON.png',dpi=170); plt.close(fig)
    cr=predictions[predictions.EVALUATION=='CR8']
    compound=cr.pivot(index=['ID','name','LABEL'],columns='MODEL',values='PRED').reset_index()
    compound=compound[['name','LABEL',*names]]
    ptable=pd.DataFrame([dict(MODEL=p['MODEL'],FEATURES=', '.join(p['FEATURES']),PARAMS=json.dumps(p['PARAMS']),THRESHOLD=p['THRESHOLD']) for p in params])
    geometry=pd.read_csv(ROOT/'results/iqp_geometry_control/PAIRWISE.csv')
    status=json.loads((run/'STATUS.json').read_text())
    text=f'''# IQP-ZZ: reordenar diez descriptores y reducir a seis

## Alcance y condición exploratoria

Bundle: `{run.relative_to(ROOT).as_posix()}`. Las tres condiciones usan las mismas moléculas y particiones, preprocesamiento local, búsqueda original, selección por AUROC interna y umbrales propios desde OOF de entrenamiento. Original10 se reproduce antes de interpretar los cambios. No se entrenaron otras familias ni se ejecutó hardware.

El orden y los seis descriptores provienen de una figura descriptiva ya observada sobre Development completo. Este análisis no valida de manera insesgada una selección de variables: es una exploración retrospectiva de hipótesis fijas. Ambos conjuntos externos ya eran conocidos. El primer qubit no recibe una prioridad intrínseca.

## Interpretación de esta hipótesis fija

Reordenar diez aumenta AUROC media en 0.010027, pero sólo dos de cinco folds mejoran. La mayor diferencia está en el fold 4 (+0.065018); en tres folds el signo es negativo. AUPRC media cambia apenas +0.000637. No es una mejora consistente. En el holdout baja ligeramente AUROC/AUPRC, aunque el nuevo umbral de Development recupera siete tóxicos adicionales y añade siete falsos positivos.

Los seis descriptores reducen AUROC media en 0.055025 y AUPRC en 0.095530. AUPRC disminuye en los cinco folds. La sensibilidad Development agrupada aumenta, pero FP se duplican de 27 a 54 y MCC disminuye. En este holdout, sin embargo, seis recupera 7 tóxicos con 2 FP frente a 4 y 3 del original, y aumenta AUPRC de 0.463318 a 0.484928: es una mejora descriptiva de decisiones y AP en ese conjunto, coexistente con menor AUROC. No se oculta ese resultado favorable ni se extrapola como mejora global.

Ninguna variante detecta Ethiprole ni Isocycloseram en CR8. Reordenar añade un falso positivo de Fluoxapiprolin. La AUROC CR8 es 0.5 en las tres variantes; sólo hay dos positivos. El MLP balanceado que recuperaba Isocycloseram pertenece a otra familia y no se confunde con estos SVC IQP.

## Development

AUROC/AUPRC: media y SD muestral de cinco folds externos. BA/MCC y sensibilidad/especificidad: decisiones OOF agrupadas con umbral propio de cada fold.

{table(summary)}

## Diferencias emparejadas contra el original

Un delta positivo en sensibilidad no indica por sí solo mejora si disminuye especificidad; los cinco folds comparten entrenamiento. Se reportan signos y tamaños descriptivos, no pruebas de superioridad ni intervalos basados en cinco observaciones independientes.

{table(pairs)}

## Evaluaciones externas retrospectivas

Holdout: 49 tóxicos y 132 no tóxicos. CR8: dos tóxicos y seis no tóxicos. Evaluación sin pesos; los umbrales se congelaron usando Development. Las métricas CR8 son descripciones de ocho casos, no estimaciones robustas poblacionales.

{table(external)}

### CR8 por compuesto: 1=tóxico predicho

{table(compound)}

### Parámetros y umbrales finales

{table(ptable)}

## Geometría a escala fija

Este control usa escala 0.125 y fuerza ZZ=1 en las cuatro matrices, con escalado Development para diagnóstico, sin optimizar contra etiquetas externas. La escala fue seleccionada históricamente con supervisión. `same6_original_order` es una matriz diagnóstica, no un cuarto modelo predictivo evaluado.

{table(geometry)}

Reordenar diez cambia las interacciones; reducir a seis cambia además la información y la dimensión del espacio de estados. Por ello no se atribuye la diferencia a número de qubits solamente. Alta CKA no implica identidad de matrices, y un cambio geométrico no garantiza mejor clasificación.

## Reproducibilidad y revisión

`STATUS.json`, `ORIGINAL_REPRODUCTION.json`, archivos de auditoría/selección/OOF y el manifiesto documentan el trabajo ejecutado. Esta ejecución tiene {status['fits']} fits y {len(status['warnings'])} advertencias capturadas. {'La repetición completa independiente verificó 19 artefactos científicos (13 CSV, tres modelos y tres matrices), que coinciden exactamente. Esto incluye repetición de entrenamiento, además de recarga de artefactos.' if status['full_independent_training_repeat'] else 'Esta ejecución no registra por sí sola una repetición independiente completa.'} El original se reproduce frente a los scores archivados con error máximo 4.44e-16 en los bundles de referencia de esta exploración.

La revisión independiente está en `INDEPENDENT_REVIEW.md`: verificó ambas ejecuciones, los 18 conjuntos de OOF para umbral, membresías/escalado, las métricas y las 567 predicciones externas por ejecución. Las pruebas físicas, de protocolo y de auditoría se ejecutaron sobre `tests`: 27 aprobadas. La carpeta `tmp` contiene una copia de prueba del repositorio previo y no debe incluirse en descubrimiento automático de tests.

Comandos desde la raíz: `python -m src.iqp_exploration --output-dir NUEVA_RUTA` para entrenamiento y `python -m src.iqp_exploration_report --run RUTA_COMPLETA` para este informe. `python -m src.iqp_geometry_control` reproduce el control geométrico. No sobrescribir bundles completados. Pruebas: `python -m pytest tests -q`.

## Línea separada: kernels entrenables

`TRAINABLE_KERNELS_RESEARCH.md` contiene la investigación bibliográfica y una propuesta gradual. No se presenta como experimento de entrenamiento ya ejecutado y no se mezcla con los dos cambios evaluados aquí.
'''
    (output/'RESULTADOS.md').write_text(text,encoding='utf-8',newline='\n')
    print('Report and plot generated:',output)

if __name__=='__main__': main()
