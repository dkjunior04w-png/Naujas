# dashboard.py
import streamlit as st
import pandas as pd
import yfinance as yf
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta

st.set_page_config(page_title="Akcijų Portfolio Dashboard", layout="wide")
st.title("📊 Akcijų Portfolio Ekspertų Sistema")

# Puslapio paaiškinimas
st.markdown("""
### Įkelkite savo portfolio CSV/Excel failą
Failo struktūra turi būti:
- **Simbolis** (pvz., AAPL, VOW.DE, TELIA.ST)
- **Kiekis** (turimų akcijų skaičius)
- **Vidutinė_pirkimo_kaina** (Eur arba USD)
- **Pirkimo_data** (YYYY-MM-DD, neprivaloma)
""")

uploaded_file = st.file_uploader("Pasirinkite failą", type=["csv", "xlsx"])

@st.cache_data
def load_data(file):
    if file.name.endswith('.csv'):
        return pd.read_csv(file)
    else:
        return pd.read_excel(file)

@st.cache_data
def get_stock_data(symbols):
    end = datetime.now()
    start = end - timedelta(days=365)
    data = {}
    for sym in symbols:
        try:
            stock = yf.Ticker(sym)
            hist = stock.history(start=start, end=end)
            if not hist.empty:
                data[sym] = {
                    'current_price': hist['Close'].iloc[-1],
                    'change_1d': hist['Close'].pct_change().iloc[-1] * 100,
                    'change_ytd': (hist['Close'].iloc[-1] / hist['Close'].iloc[0] - 1) * 100,
                    'high_52w': hist['High'].max(),
                    'low_52w': hist['Low'].min()
                }
        except:
            data[sym] = None
    return data

if uploaded_file:
    df = load_data(uploaded_file)
    
    # Normalizuojame stulpelių pavadinimus
    df.columns = [col.lower().strip() for col in df.columns]
    required = ['simbolis', 'kiekis', 'vidutinė_pirkimo_kaina']
    
    if all(col in df.columns for col in required):
        # Gauname realius laiko duomenis
        symbols = df['simbolis'].unique()
        with st.spinner("Apskaičiuojama portfolio vertė..."):
            market_data = get_stock_data(symbols)
        
        # Skaičiuojame portfolio metrikas
        portfolio = []
        total_invested = 0
        total_current = 0
        
        for _, row in df.iterrows():
            sym = row['simbolis']
            qty = row['kiekis']
            avg_price = row['vidutinė_pirkimo_kaina']
            invested = qty * avg_price
            total_invested += invested
            
            if market_data.get(sym):
                curr = market_data[sym]['current_price']
                current_value = qty * curr
                total_current += current_value
                profit_loss = current_value - invested
                pl_pct = (profit_loss / invested) * 100 if invested else 0
                
                portfolio.append({
                    'Simbolis': sym,
                    'Kiekis': qty,
                    'Vid. kaina': round(avg_price, 2),
                    'Dabartinė kaina': round(curr, 2),
                    'Vertė (€)': round(current_value, 2),
                    'Pelnas/Nuostolis (€)': round(profit_loss, 2),
                    'Pelnas/Nuostolis (%)': round(pl_pct, 2),
                    '1 d. pokytis (%)': round(market_data[sym]['change_1d'], 2),
                    'YTD pokytis (%)': round(market_data[sym]['change_ytd'], 2),
                    '52 sav. max': round(market_data[sym]['high_52w'], 2),
                    '52 sav. min': round(market_data[sym]['low_52w'], 2)
                })
            else:
                portfolio.append({
                    'Simbolis': sym, 'Kiekis': qty, 'Vid. kaina': avg_price,
                    'Dabartinė kaina': 'N/A', 'Vertė (€)': invested,
                    'Pelnas/Nuostolis (€)': 'N/A', 'Pelnas/Nuostolis (%)': 'N/A',
                    '1 d. pokytis (%)': 'N/A', 'YTD pokytis (%)': 'N/A',
                    '52 sav. max': 'N/A', '52 sav. min': 'N/A'
                })
        
        portfolio_df = pd.DataFrame(portfolio)
        total_pl = total_current - total_invested
        total_pl_pct = (total_pl / total_invested) * 100 if total_invested else 0
        
        # --- APŽVALGINĖ INFORMACIJA ---
        st.header("📈 Portfolio apžvalga")
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Bendra investuota suma", f"{total_invested:,.2f} €")
        col2.metric("Dabartinė vertė", f"{total_current:,.2f} €")
        col3.metric("Bendras pelnas/nuostolis", f"{total_pl:,.2f} €", 
                    delta=f"{total_pl_pct:.2f}%" if total_pl_pct else None)
        col4.metric("Portfolio grąža (absoliuti)", f"{total_pl_pct:.2f}%")
        
        # --- DETALI LENTELĖ ---
        st.subheader("📋 Detali akcijų ataskaita")
        st.dataframe(portfolio_df.style.format({
            'Vertė (€)': '{:,.2f}', 'Pelnas/Nuostolis (€)': '{:,.2f}',
            'Pelnas/Nuostolis (%)': '{:.2f}%', '1 d. pokytis (%)': '{:.2f}%',
            'YTD pokytis (%)': '{:.2f}%'
        }).applymap(lambda x: 'color: red' if isinstance(x, (int, float)) and x < 0 else 'color: green', 
                    subset=['Pelnas/Nuostolis (€)', 'Pelnas/Nuostolis (%)']))
        
        # --- VIZUALIZACIJOS ---
        st.subheader("📊 Portfolio pasiskirstymas")
        fig_pie = px.pie(portfolio_df, values='Vertė (€)', names='Simbolis', 
                         title='Akcijų svoris portfelyje')
        st.plotly_chart(fig_pie, use_container_width=True)
        
        # Pelnų/nuostolių juostinė diagrama
        fig_bar = px.bar(portfolio_df, x='Simbolis', y='Pelnas/Nuostolis (€)',
                         title='Pelnas/Nuostolis pagal akcijas',
                         color='Pelnas/Nuostolis (€)', color_continuous_scale='RdYlGn')
        st.plotly_chart(fig_bar, use_container_width=True)
        
        # Rizikos analizė
        st.subheader("⚠️ Rizikos analizė (52 savaičių diapazonas)")
        risk_df = portfolio_df[portfolio_df['52 sav. max'] != 'N/A'].copy()
        if not risk_df.empty:
            risk_df['Atstumas iki max (%)'] = ((risk_df['52 sav. max'] - risk_df['Dabartinė kaina']) / risk_df['52 sav. max']) * 100
            risk_df['Atstumas iki min (%)'] = ((risk_df['Dabartinė kaina'] - risk_df['52 sav. min']) / risk_df['52 sav. min']) * 100
            st.dataframe(risk_df[['Simbolis', '52 sav. max', '52 sav. min', 
                                 'Atstumas iki max (%)', 'Atstumas iki min (%)']].round(2))
        
        # Eksporto mygtukas
        csv = portfolio_df.to_csv(index=False).encode('utf-8')
        st.download_button("📥 Atsisiųsti ataskaitą (CSV)", csv, 
                          "portfolio_report.csv", "text/csv")
        
    else:
        st.error(f"Trūksta reikiamų stulpelių. Rasta: {df.columns.tolist()}. Reikia: {required}")
else:
    st.info("⬆️ Įkelkite CSV arba Excel failą, kad pradėtumėte analizę")