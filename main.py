import streamlit as st
import requests
import pandas as pd
from datetime import datetime
import ast

# --- CONFIGURAÇÃO ---
st.set_page_config(page_title="Rastreador de Arbitragem NBA", page_icon="🏀", layout="wide")

GAMMA_URL = "https://gamma-api.polymarket.com/events"
NBA_SERIES_ID = 10345

def to_decimal(price):
    """Converte preço de probabilidade em Odds Decimais."""
    try:
        p = float(price)
        return round(1/p, 2) if p > 0 else 0
    except:
        return 0

def calc_required_logic(current_price):
    """Calcula a odd e a porcentagem necessária no lado oposto para arbitragem."""
    try:
        p1 = float(current_price)
        # O preço p2 deve ser < (1 - p1) para haver lucro
        required_p2 = 1 - p1
        if required_p2 <= 0: return "N/A", "N/A"
        
        odd_alvo = round(1 / required_p2, 2)
        porcentagem_alvo = f"{round(required_p2 * 100, 1)}%"
        return f"{odd_alvo}x", porcentagem_alvo
    except:
        return "N/A", "N/A"

@st.cache_data(ttl=60)
def get_polymarket_data():
    params = {
        "series_id": NBA_SERIES_ID, 
        "active": "true", 
        "closed": "false", 
        "order": "id", 
        "ascending": "false", 
        "limit": 100
    }
    try:
        r = requests.get(GAMMA_URL, params=params)
        return r.json()
    except Exception as e:
        st.error(f"Erro na API: {e}")
        return []

def group_events_by_date(data):
    grouped = {}
    for event in data:
        raw_time = event.get('gameStartTime') or event.get('endDate')
        try:
            dt = pd.to_datetime(raw_time)
            day_key = dt.strftime('%A, %d de %b') # Ex: Quinta, 29 de Jan
            if day_key not in grouped: grouped[day_key] = []
            grouped[day_key].append(event)
        except: continue
    return grouped

# --- LOGICA DA INTERFACE ---
st.title("🏀 Dashboard de Odds NBA e Arbitragem")
st.info("A seção 'Valor e Time Alvo' mostra a odd mínima necessária no lado oposto para garantir lucro (Sure Bet).")

raw_data = get_polymarket_data()
daily_schedule = group_events_by_date(raw_data)

if not daily_schedule:
    st.warning("Nenhum mercado da NBA ativo ou futuro foi encontrado.")
else:
    # Tradução dos dias da semana no seletor lateral
    st.sidebar.markdown("### Navegação")
    selected_day = st.sidebar.selectbox("Pular para Data", list(daily_schedule.keys()))
    
    for day, events in daily_schedule.items():
        st.header(f"📅 {day}")
        for event in events:
            with st.expander(f"PARTIDA: {event['title']}", expanded=True):
                for market in event.get('markets', []):
                    outcomes = ast.literal_eval(market['outcomes']) if isinstance(market['outcomes'], str) else market['outcomes']
                    prices = ast.literal_eval(market['outcomePrices']) if isinstance(market['outcomePrices'], str) else market['outcomePrices']
                    
                    if len(outcomes) < 2: continue
                    
                    p1, p2 = float(prices[0]), float(prices[1])
                    o1, o2 = to_decimal(p1), to_decimal(p2)
                    
                    # Layout: Mercado | Time A | Time B | Valor Alvo
                    c1, c2, c3, c4 = st.columns([1.5, 1, 1, 1.5])
                    
                    with c1:
                        tipo = market.get('sportsMarketType', 'Mercado').replace('_', ' ').title()
                        st.write(f"**{tipo}**")
                        if 'line' in market: st.caption(f"Linha: {market['line']}")
                    
                    with c2:
                        st.metric(outcomes[0], f"{o1}x")
                    
                    with c3:
                        st.metric(outcomes[1], f"{o2}x")
                    
                    with c4:
                        # Identifica o favorito (menor preço/odd) para sugerir a zebra alvo
                        fav_index = 0 if p1 >= p2 else 1
                        odd_alvo, prob_alvo = calc_required_logic(min(p1, p2))
                        
                        st.metric(
                            label=f"🎯 Valor e Time Alvo ({outcomes[fav_index]})", 
                            value=f"> {odd_alvo}",
                            help=f"O outro lado precisa ser MAIOR que {odd_alvo} para lucro garantido."
                        )
                        st.caption(f"Probabilidade Máxima: {prob_alvo}")

if st.sidebar.button("Limpar Cache e Atualizar"):
    st.cache_data.clear()
    st.rerun()