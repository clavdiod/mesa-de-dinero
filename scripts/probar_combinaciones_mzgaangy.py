"""1/1/2027: primera mirada a las combinaciones del tweet de @mzgaangy, en 8 papeles. SOLO PRUEBA. Lee archivos bajados a mano de IOL (9 consultas), por eso no corre en GitHub."""
# Reglas fijadas ANTES de mirar resultados. Velas diarias 2017-2026. Entrada: apertura siguiente. Plazo principal 10 ruedas.
from carga import *
import numpy as np, warnings; warnings.filterwarnings('ignore')
SPL={'YPFD':[('2026-08-03',10)],'AAPL':[('2020-08-31',4)],'NVDA':[('2021-07-20',4),('2024-06-10',10)]}
def prep(k):
    d=leer(k).drop_duplicates('date',keep='last').set_index('date').sort_index()[['open','high','low','close']].astype(float)
    d=d[(d>0).all(axis=1)]
    for f,n in SPL.get(k,[]): d.loc[d.index<f]/=n
    d['high']=d.max(axis=1); d['low']=d.min(axis=1); return d
adr=prep('GGAL_ADR'); ccl=(prep('GGAL').close*10/adr.close).dropna()
ARG=['GGAL','YPFD','PAMP','BMA']; CED=['AAPL','MELI','KO','NVDA']
def ind(c):
    dl=c.diff(); up=dl.clip(lower=0).ewm(alpha=1/14,adjust=False).mean(); dn=(-dl.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    rsi=100-100/(1+up/dn); m=c.ewm(span=12,adjust=False).mean()-c.ewm(span=26,adjust=False).mean(); return rsi,m,m.ewm(span=9,adjust=False).mean()
def lado(O,H,L,C,atr):
    """detectores alcistas en log; para los bajistas se pasa el precio dado vuelta"""
    n=len(C); cu=np.abs(C-O); r=H-L; ver=C>O; roj=C<O; z=np.zeros(n,bool)
    ar=H-np.maximum(O,C); ab=np.minimum(O,C)-L
    s=lambda x,k: np.concatenate([np.full(k,np.nan),x[:-k]])
    b=lambda x,k: np.concatenate([np.zeros(k,bool),x[:-k]])
    v={}
    v['pin']=(ab>=2*cu)&(ar<=.25*r)&(r>=.75*atr)
    v['envol']=ver&b(roj,1)&(O<=s(C,1)+.05*atr)&(C>=s(O,1))&(cu>s(cu,1))
    v['estrella']=ver&b(roj,2)&(s(cu,2)>=.6*atr)&(s(cu,1)<=.4*s(cu,2))&(C>=(s(O,2)+s(C,2))/2)&(np.maximum(s(O,1),s(C,1))<=(s(O,2)+s(C,2))/2)
    v['tres']=ver&b(ver,1)&b(ver,2)&(C>s(C,1))&(s(C,1)>s(C,2))&(cu>=.4*atr)&(s(cu,1)>=.4*atr)&(s(cu,2)>=.4*atr)
    ch=ver&(cu<=.5*atr); v['chicas']=ch&b(ch,1)&b(ch,2)&(C>s(C,1))&(s(C,1)>s(C,2)); v['chica']=ch
    v['grande']=ver&(cu>=1.0*atr)
    # pivotes: extremo de 3 velas a cada lado, se conoce 3 ruedas despues
    lo=[i for i in range(3,n-3) if L[i]==L[i-3:i+4].min()]
    lo=[i for q,i in enumerate(lo) if q==0 or i-lo[q-1]>2]
    for k in('doble','hch','bandera','banderin'): v[k]=z.copy()
    meta={}
    def rompe(k,ini,niv,piso,tope,info):
        for t in range(ini,min(n,tope)):
            if L[t]<piso: return
            if C[t]>niv and C[t-1]<=niv: v[k][t]=True; meta[(k,t)]=info+(niv,); return
    for q in range(1,len(lo)):
        a,c=lo[q-1],lo[q]; A=atr[c]
        for p in range(max(0,q-3),q):
            a=lo[p]
            if 7<=c-a<=60 and abs(L[a]-L[c])<=.75*A and L[a:c+1].min()>=min(L[a],L[c])-1e-9:
                t=H[a:c+1].max()
                if t-max(L[a],L[c])>=2*A and C[max(0,a-20):a+1].max()>=t: rompe('doble',c+3,t,min(L[a],L[c]),c+30,(a,c)); break
        if q>=2:
            i,m,d=lo[q-2],lo[q-1],lo[q]
            if L[m]<min(L[i],L[d])-.5*A and abs(L[i]-L[d])<=1.5*A and d-i<=80 and .33<=(m-i)/(d-m)<=3:
                t=max(H[i:m+1].max(),H[m:d+1].max())
                if min(H[i:m+1].max(),H[m:d+1].max())>=t-1.5*A: rompe('hch',d+3,t,L[m],d+30,(i,m,d))
    for t in range(40,n):
        for w in(8,12,16):
            x=np.arange(w); h,l=H[t-w:t],L[t-w:t]; p0=t-w; base=L[max(0,p0-10):p0].min(); top=H[p0-3:t].max(); palo=top-base
            if palo<4*atr[p0-1] or H[p0-3:p0+3].max()<top-1e-9 or l.min()<top-.5*palo: continue
            sh,ih=np.polyfit(x,h,1); sl,il=np.polyfit(x,l,1); lin=ih+sh*w; u=.03*atr[t-1]
            if not(C[t]>lin and C[t-1]<=ih+sh*(w-1)+.1*atr[t]): continue
            k='banderin' if sh<-u and sl>u else 'bandera' if sh<-u and sl<=u and abs(sh-sl)<.15*atr[t-1] else None
            if k and not v[k][t-5:t].any(): v[k][t]=True; meta[(k,t)]=(p0,t)
            if k: break
    return v,meta
def cerca(x,n): return pd.Series(x).rolling(n+1,min_periods=1).max().values>0
def ambos(a,b,n=3):
    """las dos señales dentro de 3 ruedas; se entra cuando aparece la segunda"""
    return (a&cerca(b,n))|(b&cerca(a,n))
def luego(a,b,n=3): # b despues de a (a no cuenta el mismo dia)
    return b&np.concatenate([[False],cerca(a,n-1)[:-1]])
def senales(d):
    g=np.log(d); O,H,L,C=(g[x].values for x in('open','high','low','close')); pc=np.r_[C[0],C[:-1]]
    atr=pd.Series(np.maximum(H,pc)-np.minimum(L,pc)).rolling(20,min_periods=5).mean().shift().bfill().values
    rsi,m,sg=ind(d.close); rsi,m,sg=rsi.values,m.values,sg.values; c=d.close; sma=c.rolling(20).mean(); sd=c.rolling(20).std()
    x=lambda a,b: (a>b)&(np.r_[np.nan,a[:-1]]<=np.r_[np.nan,(b[:-1] if hasattr(b,'__len__') else [b]*(len(a)-1))])
    U,mu=lado(O,H,L,C,atr); D,md=lado(-O,-L,-H,-C,atr); cv=c.values; s20=sma.values
    bb=(d.low<=sma-2*sd).values
    S={('C',3,'Estrella de la mañana + pin bar'):luego(U['estrella'],U['pin']),
     ('C',2,'Envolvente alcista + velas chicas en suba'):luego(U['envol'],U['chicas'],4),
     ('C',1,'Tres soldados + vela paraguas'):luego(U['tres'],U['pin']),
     ('V',3,'Estrella de la tarde + martillo invertido'):luego(D['estrella'],D['pin']),
     ('V',2,'Envolvente bajista + velas en baja seguidas'):luego(D['envol'],D['chicas'],4),
     ('V',1,'Tres cuervos + vela chica en baja'):luego(D['tres'],D['chica']),
     ('C',3,'Bandera alcista + RSI cruza 50'):ambos(U['bandera'],x(rsi,50)),
     ('C',2,'HCH invertido + cruce alcista MACD'):ambos(U['hch'],x(m,sg),5),
     ('C',1,'Banderín alcista + cruza media de 20'):ambos(U['banderin'],x(cv,s20)),
     ('V',3,'Banderín bajista + cruce bajista MACD'):ambos(D['banderin'],x(-m,-sg)),
     ('V',2,'Doble techo + toca banda de Bollinger'):ambos(D['doble'],bb),
     ('V',1,'HCH + RSI pierde 50'):ambos(D['hch'],x(-rsi,-50),5),
     ('C',3,'Doble piso + envolvente alcista'):ambos(U['doble'],U['envol']),
     ('C',2,'HCH invertido + pin bar'):ambos(U['hch'],U['pin']),
     ('C',1,'Banderín alcista + vela grande'):ambos(U['banderin'],U['grande']),
     ('V',3,'Doble techo + envolvente bajista'):ambos(D['doble'],D['envol']),
     ('V',2,'HCH + pin bar'):ambos(D['hch'],D['pin']),
     ('V',1,'Bandera bajista + vela grande en baja'):ambos(D['bandera'],D['grande'])}
    solo={('C',0,k):U[k] for k in('doble','hch','bandera','banderin')}|{('V',0,k):D[k] for k in('doble','hch','bandera','banderin')}
    return S,solo,mu,md
def datos():
    out={}
    for k in ARG+CED:
        d=prep(k); fx=ccl.reindex(d.index).ffill().bfill() if k in ARG else 1.0
        u=d.div(fx,axis=0) if k in ARG else d; out[k]=(d,u)
    return out
def casos(DD,h):
    R=[];B={}
    for k,(d,u) in DD.items():
        f=(u.close.shift(-h)/u.open.shift(-1)-1)*100; an=d.index.str[:4]; B[k]=f.groupby(an).apply(lambda s:s.dropna().values).to_dict()
        S,solo,_,_=senales(d)
        for key,s in {**S,**solo}.items():
            ult=-99
            for i in np.flatnonzero(s):
                if i<60 or i-ult<=h or not np.isfinite(f.iloc[i]): continue
                ult=i; R.append((*key,k,'ARG' if k in ARG else 'CEDEAR',d.index[i],i,f.iloc[i],an[i]))
    return pd.DataFrame(R,columns='lado est nom pap grupo fecha i ret anio'.split()),B
def medir(x,B,sims=4000,seed=1):
    if len(x)<1: return None
    rg=np.random.default_rng(seed); sg=1 if x.lado.iloc[0]=='C' else -1
    M=np.stack([rg.choice(B[p][a],sims) for p,a in zip(x.pap,x.anio)])
    base=np.array([B[p][a].mean() for p,a in zip(x.pap,x.anio)]); real=(sg*(x.ret-base)).mean()
    return dict(n=len(x),ret=x.ret.mean(),acierto=(sg*x.ret>0).mean()*100,acierto_azar=np.mean([(sg*B[p][a]>0).mean() for p,a in zip(x.pap,x.anio)])*100,ventaja=real,p=(sg*(M.mean(0)-base.mean())>=real).mean())
if __name__=='__main__':
    DD=datos(); pd.set_option('display.width',200); pd.set_option('display.max_rows',200)
    for k,(d,u) in DD.items(): print(k,len(d),round((u.close.iloc[-1]/u.close.iloc[0]-1)*100),'% USD; max salto',round(d.close.pct_change().abs().max(),2))
    for h in(10,5,20):
        X,B=casos(DD,h); print('\n### plazo',h)
        T=[{'lado':a,'est':e,'nom':n,**medir(g,B),**{'v_'+q:(medir(gg,B)['ventaja'],len(gg)) for q,gg in g.groupby('grupo')}} for (a,e,n),g in X.groupby(['lado','est','nom'])]
        T=pd.DataFrame(T).sort_values(['est','lado'],ascending=False); print(T.round(2).to_string())
        Y=X[X.est>0]
        for l in'CV':
            print(l,'TODAS',{a:round(b,2) for a,b in medir(Y[Y.lado==l],B).items()})
            for e in(3,2,1): print('  estrellas',e,{a:round(b,2) for a,b in medir(Y[(Y.lado==l)&(Y.est==e)],B).items()})
        if h==10:
            T.to_pickle('T.pkl'); X.to_pickle('X.pkl')
            for p,g in Y.groupby(['pap','lado']): print(p,{a:round(b,2) for a,b in medir(g,B).items()})
