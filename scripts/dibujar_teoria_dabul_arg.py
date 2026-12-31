import json,re
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, matplotlib.dates as md, numpy as np, pandas as pd
from matplotlib.patches import Patch
L=open('/tmp/arg.log').read().splitlines(); g=[json.loads(l[l.index('@@G')+4:]) for l in L if '@@G' in l]; p=g[-1]; g=[x for x in g[:-1] if x['t']!='MIRG']
et=json.loads(next(l for l in L if 'PAIS_ETAPAS' in l).split('PAIS_ETAPAS ',1)[1]); p['tr']=[[k[0],a,z] for k in et for a,z,_ in et[k]]; p['t']='PROMEDIO DE LAS ARGENTINAS'
s=pd.Series(p['c'],p['f']); m=s.rolling(40).mean(); print('ultimo',s.index[-1],s.iloc[-1],'media 200 aprox',round(m.iloc[-1],1),'max año',s[-50:].max()); print(s[-14:].to_dict())
for k in et: print(k,len(et[k]),'mediana %',np.median([x[2] for x in et[k]]))
for x in g: print(x['t'],x['f'][0],x['e'])
CO={"s":"#2a78d6","b":"#e34948","m":"#a9a8a2"}; F="#fcfcfb"; G="#52514e"; P=[p]+g
fig,ax=plt.subplots(len(P),1,figsize=(11,1.8*len(P)+1.8),facecolor=F,gridspec_kw={'height_ratios':[2]+[1]*len(g)})
for a,v in zip(ax,P):
    x=np.array(v['f'],'datetime64[D]'); c=np.array(v['c'],float); a.set_facecolor(F); a.set_yscale('log')
    for k,i,j in v['tr']: a.axvspan(np.datetime64(i),np.datetime64(j),color=CO[k],alpha=.3 if k!='m' else .2,lw=0)
    a.plot(x,c,color='#0b0b0b',lw=1.1)
    if v is p: a.plot(x,m.to_numpy(),color='#eda100',lw=1.6); a.text(x[-1],m.iloc[-1],' media\n 200',color=G,fontsize=9,va='center')
    a.set_title(f"{v['t']}  desde {v['f'][0][:4]}",loc='left',fontsize=11.5,fontweight='bold',color='#0b0b0b'); a.set_yticks([c.min(),c.max()]); a.set_yticklabels([f"{c.min():.0f}",f"{c.max():,.0f}".replace(',','.')]); a.minorticks_off(); a.tick_params(length=0,labelcolor=G,labelsize=8.5); a.set_xlim(np.datetime64('2000-01-01'),np.datetime64('2027-01-01')); a.xaxis.set_major_locator(md.YearLocator(4)); a.xaxis.set_major_formatter(md.DateFormatter('%Y'))
    for q in a.spines.values(): q.set_visible(False)
fig.suptitle(f"Teoría Dabul en Argentina: {len(g)} acciones en dólares",fontsize=15,fontweight='bold',y=.997)
fig.legend(handles=[Patch(color=CO['s'],alpha=.4,label='Suba fuerte'),Patch(color=CO['b'],alpha=.4,label='Baja fuerte'),Patch(color=CO['m'],alpha=.35,label='Meseta')],loc='upper center',ncol=3,frameon=False,fontsize=11,bbox_to_anchor=(.5,.991))
fig.text(.5,.002,'En dólares CCL, base 100 al inicio de cada una, escala proporcional. Los colores se marcan mirando el pasado.',ha='center',fontsize=9,color=G)
fig.tight_layout(rect=(0,.006,1,.983)); fig.savefig('/home/claude/Teoria Dabul acciones argentinas.png',dpi=100)
