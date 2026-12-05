from pathlib import Path
import json
import pandas as pd
import plotly.express as px
import streamlit as st
from pipeline import analytics
import sqlite3
st.set_page_config(page_title='RetailIQ | Revenue intelligence',layout='wide')
root=Path(__file__).resolve().parent
st.title('RetailIQ | Revenue & Customer Intelligence')
mode=st.sidebar.radio('Dataset',['UCI real data','Synthetic demo'])
out=root/('output' if mode=='UCI real data' else 'demo_output')
if not (out/'metrics.json').exists():
    st.info('Run python pipeline.py for real data, or python pipeline.py --demo --output demo_output for the synthetic demo.'); st.stop()
meta=json.loads((out/'metrics.json').read_text()); st.caption(meta['audit']['source'])
if mode=='Synthetic demo': st.warning('Synthetic fixture — not real business findings.')
with sqlite3.connect(out/'retail.sqlite') as conn: d=pd.read_sql_query('SELECT * FROM transactions',conn,parse_dates=['InvoiceDate'])
all_countries=sorted(d.Country.unique()); countries=st.sidebar.multiselect('Country (empty = all)',all_countries)
months=sorted(d.month.unique()); start=st.sidebar.selectbox('From month',months); end=st.sidebar.selectbox('To month',months,index=len(months)-1)
if start>end: st.error('Choose a valid date range.'); st.stop()
f=d[d.month.between(start,end) & (d.Country.isin(countries) if countries else True)]
if not (f.kind=='sale').any(): st.info('No sales for this selection.'); st.stop()
k,m,r,h,p,c=analytics(f)
for col,(name,value) in zip(st.columns(4),[('Gross sales',f"£{k['gross_sales']:,.0f}"),('Net recorded sales',f"£{k['net_recorded_sales']:,.0f}"),('Orders',f"{k['orders']:,}"),('Known customers',f"{k['customers']:,}")]): col.metric(name,value)
st.caption(f"Average order value £{k['aov']:,.2f} · Cancellation value / gross sales {k['cancellation_value_ratio']:.1%}")
a,b,c_tab,q=st.tabs(['Revenue','Customer intelligence','Retention','Data quality'])
with a:
    st.plotly_chart(px.line(m,x='month',y=['gross_sales','net_recorded_sales'],markers=True,title='Monthly revenue | selected scope'),use_container_width=True)
    l,z=st.columns(2)
    l.plotly_chart(px.bar(p.head(10),x='revenue',y='description',orientation='h',title='Top product codes by sales').update_yaxes(autorange='reversed'),use_container_width=True)
    z.plotly_chart(px.bar(c.head(10),x='revenue',y='Country',orientation='h',title='Top countries').update_yaxes(autorange='reversed'),use_container_width=True)
    st.plotly_chart(px.bar(m,x='month',y='cancellation_value',title='Recorded cancellation value'),use_container_width=True)
with b:
    st.caption('RFM recalculated for the selected scope; segments are relative, not predictions.')
    if len(r):
        seg=r.groupby('segment').agg(customers=('CustomerID','size'),gross_sales=('monetary','sum')).reset_index()
        st.plotly_chart(px.bar(seg,x='segment',y='gross_sales',color='segment',hover_data=['customers'],title='Revenue by RFM segment'),use_container_width=True)
        risk=r[r.segment=='At-risk high value'].sort_values('monetary',ascending=False); st.dataframe(risk,use_container_width=True); st.download_button('Export re-engagement list',risk.to_csv(index=False),'reengagement.csv')
with c_tab:
    st.caption('Cohorts use first observed purchase within the selected scope. Final month may be incomplete; blank = not yet observable.')
    if len(h): st.plotly_chart(px.imshow(h,aspect='auto',zmin=0,zmax=1,color_continuous_scale='Blues',labels={'x':'Months since first purchase','y':'Cohort','color':'Retention'},title='Monthly cohort retention'),use_container_width=True)
with q:
    st.json(meta['audit']); st.caption('Audit covers full source, not dashboard filters. Exact duplicate removal is an assumption; non-cancellation negative lines are excluded from KPIs. Revenue is not profit.')
