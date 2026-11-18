"""Publication plots from existing cached scores/results; no fitting or encoder inference."""
from pathlib import Path
import json
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'docs'))
import make_v2_figures as saved

def main():
    plt.rcParams.update({'font.size':9,'axes.titlesize':9.5,'axes.labelsize':9,
                         'xtick.labelsize':8.5,'ytick.labelsize':8.5,'legend.fontsize':8.5,
                         'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
    y,_,logits,probs=saved.holdout_scores()
    for m in ('v1','v2a','v2'):
        assert round(saved.auroc(y,logits[m]),3)==round(saved.RES['results']['all_200']['models'][m]['auroc'],3)
    fig,axs=plt.subplots(1,2,figsize=(7.0,2.8))
    for m,label in [('v1','v1'),('v2a','Frozen v2'),('v2','Tuned v2')]:
        x,t=saved.roc_points(y,logits[m]);axs[0].plot(x,t,lw=1.5,color=saved.COL[m],label=f'{label}: {saved.auroc(y,logits[m]):.3f}')
    axs[0].plot([0,1],[0,1],':',color='gray');axs[0].set(xlabel='1 - specificity',ylabel='Sensitivity',title='(a) Holdout ROC (n=200)')
    axs[0].legend(frameon=False,loc='lower right')
    edges=np.linspace(0,1,11)
    for m,label in [('v1','v1 (uncalibrated)'),('v2','Tuned v2 (temperature)')]:
        p=probs[m];idx=np.clip(np.digitize(p,edges)-1,0,9)
        xs=[p[idx==b].mean() for b in range(10) if (idx==b).any()]
        ys=[y[idx==b].mean() for b in range(10) if (idx==b).any()]
        axs[1].plot(xs,ys,'o-',ms=3,color=saved.COL[m],label=label)
    axs[1].plot([0,1],[0,1],':',color='gray');axs[1].set(xlabel='Mean predicted probability',ylabel='Observed positive fraction',title='(b) Reliability (10 fixed bins)',xlim=(0,1),ylim=(0,1.14))
    axs[1].legend(frameon=False,loc='upper left')
    fig.tight_layout();fig.savefig(ROOT/'figures/fig_final_holdout.pdf');plt.close(fig)

    lc=json.loads((ROOT/'outputs/v2_learning_curve.json').read_text())
    fam=json.loads((ROOT/'outputs/v2_familiarity_evidence_corrected.json').read_text())['bands_exact_lookup']
    fig,axs=plt.subplots(1,2,figsize=(7.0,2.8))
    for key,label,color in [('known','Known genera','#237a36'),('unseen','Unseen genera (calib.)','#bb3030'),('selection','Unseen genera (selection)','#666666')]:
        sizes=sorted(lc,key=int)
        axs[0].errorbar([int(n) for n in sizes],[lc[n][key][0] for n in sizes],yerr=[lc[n][key][1] for n in sizes],fmt='o-',ms=3,capsize=2,color=color,label=label)
    axs[0].set(xlabel='Training genomes',ylabel='AUROC',title='(a) Frozen-encoder learning curve',ylim=(.5,.99))
    axs[0].set_xticks([700,1400,2800,5600]);axs[0].legend(frameon=False,loc='center right')
    vals=[b['auroc'] for b in fam]
    axs[1].bar(range(4),vals,color=['#237a36','#83aa37','#eda12a','#bd3333'])
    for i,b in enumerate(fam):axs[1].text(i,vals[i]+.012,f"{b['auroc']:.3f}\nn={b['n']}",ha='center',fontsize=8.5)
    axs[1].set(xticks=range(4),xticklabels=['Very\nfamiliar','Familiar','Distant','Unfamiliar'],ylim=(.5,1.09),ylabel='AUROC',title='(b) Familiarity (post hoc correction)')
    fig.tight_layout();fig.savefig(ROOT/'figures/fig_final_diagnostics.pdf');plt.close(fig)

    fig,ax=plt.subplots(figsize=(7.0,2.6))
    for name,folder,color in [('A (selected)','v2_lora_A','#bd3333'),('B','v2_lora_B','#237a36'),('C','v2_lora_C','#7953a4'),('A, seed 2','v2_lora_A_seed2','#d08017')]:
        rows=[json.loads(s) for s in (ROOT/'outputs'/folder/'training_log.jsonl').read_text().splitlines()]
        ax.plot([r['epoch'] for r in rows],[r['selection']['auroc'] for r in rows],'o-',label=name,color=color)
    ax.axhline(.710,color='black',ls=':',label='6-mer development reference')
    ax.set(xlabel='Epoch',ylabel='Selection AUROC',xticks=[1,2,3,4],ylim=(.58,.79))
    ax.legend(frameon=False,ncol=2,loc='upper center');fig.tight_layout();fig.savefig(ROOT/'figures/fig_final_lora.pdf');plt.close(fig)
    print('Built three vector plot files; cached-score AUROCs match original result')

if __name__=='__main__':main()
