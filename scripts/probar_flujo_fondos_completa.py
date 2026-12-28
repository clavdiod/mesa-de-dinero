# 28/12/2026: repeticion con todos los fondos (repo publico mfriedB/cafci, rama datos). SOLO PRUEBA. Se corrio a mano: usa historias de precios bajadas de IOL que no estan en el repo.
from local import *
import glob, probar_flujo_fondos as Q
d=pd.concat([pd.read_csv(f,compression='gzip',usecols=['fecha','codigo_cnv','categoria','moneda_fondo','patrimonio','flujo','arrastrado_de']) for f in sorted(glob.glob('/home/claude/fd/2*.gz'))]); d=d[d.arrastrado_de.isna()]
print('filas',len(d),d.fecha.min(),d.fecha.max(),'fondos',d.codigo_cnv.nunique())
def tasa(m):
    g=d[m].groupby('fecha').agg(p=('patrimonio','sum'),f=('flujo','sum'),n=('codigo_cnv','nunique')); g=g[g.n>=.8*g.n.rolling(20,min_periods=5).median()]; t=g.f/g.p
    a=t.rolling(120,min_periods=30).median().shift(1); s=1.4826*(t-a).abs().rolling(120,min_periods=30).median().shift(1); return t.clip(a-6*s,a+6*s).where(s>0)
c=d.categoria
M={'RV':c=='Renta Variable','RF':c=='Renta Fija','RFusd':(c=='Renta Fija')&d.moneda_fondo.isin(['USD','USB']),'MM':c=='Money Market'}
PP.OPC.update(entrada='C',monto=1e5); P,t,fe0=panel(A); fe=[f for f in fe0 if f>='2020-01-02']; k=len(fe0)-len(fe)
Ia=X.canasta(P)[k:]; Pb,tb,fb=panel(B); Ib=pd.Series(X.canasta(Pb),fb).reindex(fe0).ffill().to_numpy()[k:]
s=pd.Series(sp); S=s.reindex(sorted(set(s.index)|set(fe))).ffill().reindex(fe).to_numpy(float)
Q.P_MAX=.0083; Z={}
for n,m in M.items():
    Z[n],f20=Q.zeta(tasa(m),fe); v=np.flatnonzero(np.isfinite(Z[n])); b=lambda I:np.r_[np.full(20,np.nan),I[20:]/I[:-20]-1]
    print(n,'desde',fe[v[0]],'hoy',fe[v[-1]],'z',round(Z[n][v[-1]],2),'flujo20 %',round(f20[v[-1]]*100,2),'sigue acc',round(pd.Series(Z[n]).corr(pd.Series(b(Ia))),2),'bonos',round(pd.Series(Z[n]).corr(pd.Series(b(Ib))),2))
Q.examinar('RV -> acciones',Z['RV'],Ia,S,fe); Q.examinar('RF -> bonos',Z['RF'],Ib,S,fe); Q.examinar('RF en dolares -> bonos',Z['RFusd'],Ib,S,fe)
Q.examinar('INFORMA MM -> acciones',Z['MM'],Ia,S,fe,False); Q.examinar('INFORMA RFusd -> acciones',Z['RFusd'],Ia,S,fe,False)
Q.episodios('RV -> acciones',Z['RV'],Ia,fe); Q.episodios('RF -> bonos',Z['RF'],Ib,fe); Q.episodios('RFusd -> bonos',Z['RFusd'],Ib,fe)
