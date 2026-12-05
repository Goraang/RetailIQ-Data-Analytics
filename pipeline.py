"""Reproducible UCI Online Retail ETL. Run from the project directory."""
import argparse, io, json, sqlite3, urllib.request, zipfile
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parent
URL='https://archive.ics.uci.edu/static/public/352/online+retail.zip'
COLS=['InvoiceNo','StockCode','Description','Quantity','InvoiceDate','UnitPrice','CustomerID','Country']

def load(path=None):
    if path: return pd.read_csv(path) if str(path).endswith('.csv') else pd.read_excel(path)
    raw=ROOT/'data'/'Online Retail.xlsx'; raw.parent.mkdir(exist_ok=True)
    if not raw.exists():
        with urllib.request.urlopen(URL,timeout=120) as response: payload=response.read()
        with zipfile.ZipFile(io.BytesIO(payload)) as z:
            name=next(n for n in z.namelist() if n.lower().endswith('.xlsx'))
            raw.write_bytes(z.read(name))
    return pd.read_excel(raw)

def clean(raw):
    d=raw[COLS].copy(); n=len(d)
    d=d.drop_duplicates(); duplicates=n-len(d)
    d['InvoiceDate']=pd.to_datetime(d.InvoiceDate,errors='coerce')
    for c in ['Quantity','UnitPrice']: d[c]=pd.to_numeric(d[c],errors='coerce')
    d=d.dropna(subset=['InvoiceNo','StockCode','InvoiceDate','Quantity','UnitPrice','Country'])
    d=d[d.UnitPrice>0].copy()
    d['InvoiceNo']=d.InvoiceNo.astype(str); d['StockCode']=d.StockCode.astype(str)
    d['Description']=d.Description.fillna('Unknown')
    d['CustomerID']=pd.to_numeric(d.CustomerID,errors='coerce').astype('Int64').astype('string')
    cancel=d.InvoiceNo.str.upper().str.startswith('C')
    d['kind']='other'; d.loc[(d.Quantity>0)&~cancel,'kind']='sale'; d.loc[(d.Quantity<0)&cancel,'kind']='cancellation'
    d['amount']=d.Quantity*d.UnitPrice
    d['month']=d.InvoiceDate.dt.strftime('%Y-%m')
    audit={'raw_rows':n,'exact_duplicates_removed':duplicates,'invalid_or_nonpositive_price_removed':n-duplicates-len(d),'retained_rows':len(d),'missing_customer_rows':int(d.CustomerID.isna().sum()),'other_rows':int((d.kind=='other').sum()),'sale_rows':int((d.kind=='sale').sum()),'cancellation_rows':int((d.kind=='cancellation').sum())}
    assert n==duplicates+audit['invalid_or_nonpositive_price_removed']+len(d)
    return d,audit

def analytics(d):
    s=d[d.kind=='sale'].copy(); c=d[d.kind=='cancellation']; known=s.dropna(subset=['CustomerID']).copy()
    gross=float(s.amount.sum()); loss=float(-c.amount.sum()); orders=s.InvoiceNo.nunique()
    k={'gross_sales':gross,'cancellation_value':loss,'net_recorded_sales':gross-loss,'orders':int(orders),'customers':int(known.CustomerID.nunique()),'aov':gross/orders if orders else 0,'cancellation_value_ratio':loss/gross if gross else 0}
    monthly=s.groupby('month').amount.sum().rename('gross_sales').to_frame().join((-c.groupby('month').amount.sum()).rename('cancellation_value'),how='outer').fillna(0).sort_index().reset_index(); monthly['net_recorded_sales']=monthly.gross_sales-monthly.cancellation_value
    r=known.groupby('CustomerID').agg(last_purchase=('InvoiceDate','max'),frequency=('InvoiceNo','nunique'),monetary=('amount','sum')).reset_index()
    if len(r):
        r['recency']=(s.InvoiceDate.max().normalize()+pd.Timedelta(days=1)-r.last_purchase.dt.normalize()).dt.days
        for col,asc in [('recency',False),('frequency',True),('monetary',True)]: r[col+'_score']=(r[col].rank(pct=True,ascending=asc)*5).apply(lambda x: max(1,min(5,int(__import__('math').ceil(x)))))
        r['segment']='Developing'; r.loc[r.recency_score<=2,'segment']='Dormant'; r.loc[(r.recency_score<=2)&(r.monetary_score>=4),'segment']='At-risk high value'; r.loc[(r.recency_score>=4)&(r.frequency_score>=4)&(r.monetary_score>=4),'segment']='Champions'
    else: r['segment']=pd.Series(dtype=str)
    known['period']=known.InvoiceDate.dt.to_period('M'); known['cohort']=known.groupby('CustomerID').period.transform('min'); known['age']=(known.period.dt.year-known.cohort.dt.year)*12+known.period.dt.month-known.cohort.dt.month
    cohort=known.groupby(['cohort','age']).CustomerID.nunique().unstack(); retention=cohort.div(cohort[0],axis=0) if 0 in cohort else cohort
    if len(retention):
        last=s.InvoiceDate.max().to_period('M'); retention=retention.reindex(columns=range((last.ordinal-known.cohort.min().ordinal)+1))
        for p in retention.index:
            for age in retention.columns:
                if p+int(age)<=last and pd.isna(retention.loc[p,age]): retention.loc[p,age]=0
        retention.index=retention.index.astype(str)
    products=s.groupby('StockCode').agg(revenue=('amount','sum'),description=('Description','first')).sort_values('revenue',ascending=False).reset_index()
    countries=s.groupby('Country').amount.sum().sort_values(ascending=False).rename('revenue').reset_index()
    return k,monthly,r,retention,products,countries

def main():
    p=argparse.ArgumentParser(); p.add_argument('--input'); p.add_argument('--output',default='output'); p.add_argument('--demo',action='store_true'); args=p.parse_args()
    if args.demo and not args.input: args.input=str(ROOT/'tests'/'fixture.csv')
    out=ROOT/args.output; out.mkdir(parents=True,exist_ok=True)
    raw=load(args.input); d,audit=clean(raw); k,m,r,h,products,countries=analytics(d)
    audit['source']='SYNTHETIC TEST FIXTURE' if args.demo else (str(args.input) if args.input else URL)
    (out/'metrics.json').write_text(json.dumps({'audit':audit,'kpis':k},indent=2))
    for name,frame in [('monthly',m),('customers',r),('retention',h),('products',products),('countries',countries)]: frame.to_csv(out/f'{name}.csv',index=name=='retention')
    with sqlite3.connect(out/'retail.sqlite') as conn:
        d.to_sql('transactions',conn,index=False,if_exists='replace'); conn.execute('CREATE INDEX IF NOT EXISTS ix_month ON transactions(month)'); conn.execute('CREATE INDEX IF NOT EXISTS ix_customer ON transactions(CustomerID)')
        sql=conn.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE kind='sale'").fetchone()[0]; assert abs(sql-k['gross_sales'])<0.01
    print(json.dumps({'audit':audit,'kpis':k},indent=2))
if __name__=='__main__': main()
