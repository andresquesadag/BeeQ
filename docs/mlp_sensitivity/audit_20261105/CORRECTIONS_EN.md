# Proposed corrections for the supplied final PDF

These are reviewable proposals, not edits applied to the manuscript. They assume that the main-table MLP is the balanced, fully retuned variant B, as indicated by its numerical results.

## Methods II-D: insert after the MLP search description

The MLP results reported in the revised main comparison correspond to an additional class-weighted analysis with repeated hyperparameter selection (balanced B). The original MLP was unweighted; its outputs remain available separately. For each training fit, we assigned sample weights w_c = N_fit/(2 n_c,fit), using only that fit's training labels, and passed them to scikit-learn 1.9.0 MLPClassifier. Scaling and evaluation metrics remained unweighted, with no resampling. The same original 12-candidate search, frozen five outer/four inner cluster folds, seeds, and mean inner AUROC selection criterion were retained. A separate fixed-hyperparameter analysis (A) isolates native weighted training under the original selected configurations; B also permits selected hyperparameters to change. Native early stopping was retained, including its molecule-level rather than cluster-level reservation and the implementation's weighted stopping and regularization behavior. Each variant's threshold was selected independently from Development-only OOF scores using the stated MCC tie-breaking rule. The added holdout and CR8 evaluations are retrospective: a freeze within this rerun does not undo prior observation of the original external results.

## Abstract: replace the historical-holdout range

When we evaluated the revised six-model comparison on the historical holdout, AUROCs ranged from 0.482 for the balanced, retuned MLP to 0.706, while toxic-compound sensitivity was 0.082–0.265. The original unweighted MLP had holdout AUROC 0.462 and is retained as a separate baseline.

## Results III-B: replace the mixed MLP transfer sentence

The balanced, retuned MLP had mean outer-fold Development AUROC 0.679 and historical-holdout AUROC 0.482, with holdout AUPRC 0.329. At its frozen threshold of 0.528334, it identified 13 of 49 toxic compounds and produced 22 false positives among 132 non-toxic compounds (sensitivity 0.265, specificity 0.833). The original unweighted MLP identified 4 toxic compounds with 4 false positives, AUROC 0.462 and AUPRC 0.302. Thus toxic recovery increased at a substantial specificity cost, while holdout discrimination remained weak.

## Results III-E: insert after the compound-level decisions

Relative to the original unweighted MLP, the balanced, retuned variant changed two CR8 decisions: Isocycloseram became a true positive and Fluoxapiprolin became a false positive. Ethiprole remained a false negative and Florylpicoxamid remained a false positive. Sensitivity consequently rose from 0/2 to 1/2, while specificity fell from 5/6 to 4/6 and overall accuracy remained 5/8. Descriptive AUROC/AUPRC decreased from 0.833/0.583 to 0.583/0.367. Detecting one previously missed compound at a selected threshold therefore did not imply improved ranking. With only two toxic compounds and retrospective evaluation, these observations do not establish a consistent or population-level improvement.

Replace the phrase “these two external false negatives” with “the two toxic CR8 compounds, which remain false negatives for most of the evaluated models”.

## Figure 2 and main table

Label the MLP row as the balanced, retuned variant. Regenerate all its outer-fold points, mean/SD and historical-holdout cross in both panels. AUROC folds: 0.535825, 0.645469, 0.780835, 0.667547, 0.766513; mean/SD 0.679238/0.099729; holdout 0.482066. AUPRC folds: 0.450419, 0.532285, 0.630842, 0.607962, 0.749341; mean/SD 0.594170/0.111923; holdout 0.329039. Preserve original and fixed-hyperparameter A results as distinct sensitivity comparisons.
