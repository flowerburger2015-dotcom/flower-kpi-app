
import io
import re
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Operator KPI – Official (Single Table, Quantità)", layout="wide")

st.title("📊 Operator KPI – Official")
st.caption("Formato fisso: **Operatore | Prodotto | Categoria | Listino | Quantità** (una sola tabella). KPI su *Quantità*, inclusi DESSERTS/(BURGER+MENU).")

with st.sidebar:
    st.header("🔤 Opzioni parole chiave (fallback su nome Prodotto)")
    kw_menu    = st.text_input("Parole chiave MENU", value="\bmenu\b|menù|combo")
    kw_burger  = st.text_input("Parole chiave BURGER", value="burger|panino|sandwich")
    kw_add     = st.text_input("Parole chiave ADDITIONS", value="aggiunta|aggiunte|extra|topping|salsa|salse|sauces|mayo|maionese|bbq|cheese\s*sauce|formaggio|formaggi")
    kw_appet   = st.text_input("Parole chiave APPETIZERS", value="appetizer|antipasto|antipasti|starter|patatine|fries|anelli|onion\s*rings|nuggets")
    kw_dessert = st.text_input("Parole chiave DESSERTS", value="dessert|dolce|dolci|brownie|cookie|torta|cheesecake|gelato|ice cream|tiramisù|tiramisu")
    case_sensitive = st.checkbox("Case sensitive", value=False)

uploaded = st.file_uploader("Carica il file Excel 📎 (una tabella con 5 colonne fisse)", type=["xlsx","xls"])
if not uploaded:
    st.stop()

# Read first sheet without assuming header row
try:
    raw = pd.read_excel(uploaded, sheet_name=0, header=None)
except Exception as e:
    st.error(f"Errore nel leggere il file: {e}")
    st.stop()

def norm(x):
    if pd.isna(x): return ""
    return str(x).strip()

normed = raw.applymap(norm)

# Detect header row that contains required column names (case-insensitive)
header_idx = None
for i in range(len(normed)):
    row_vals = [normed.iloc[i, j].lower() for j in range(normed.shape[1])]
    has_all = ("operatore" in row_vals and "prodotto" in row_vals and "categoria" in row_vals and ("quantità" in row_vals or "quantita" in row_vals))
    if has_all and "listino" in row_vals:
        header_idx = i
        break

if header_idx is None:
    st.error("Non trovo l'intestazione. Mi aspetto una riga con: **Operatore | Prodotto | Categoria | Listino | Quantità**.")
    st.stop()

# Build dataframe with detected columns
df = raw.iloc[header_idx+1:, :].copy()
df.columns = [norm(c) for c in raw.iloc[header_idx, :]]

# Keep only expected columns in the target order
expected = ["Operatore","Prodotto","Categoria","Listino","Quantità"]
missing = [c for c in expected if c not in df.columns]
if missing:
    st.error(f"Mancano colonne obbligatorie: {missing}. Attese: {expected}")
    st.stop()

df = df[expected].copy()

# Clean numbers
def to_num(x):
    try:
        return float(str(x).replace("€","").replace(".","").replace(",",".").strip())
    except:
        return 0.0

df["Quantità"] = pd.to_numeric(df["Quantità"].apply(to_num), errors="coerce").fillna(0.0)
df["Listino"]  = pd.to_numeric(df["Listino"].apply(to_num), errors="coerce").fillna(0.0)

# Standardize categories via mapping
def std_cat(value):
    s = str(value).strip().lower()
    if s in {"burger","burgers","panino","panini","sandwich"}: return "BURGER"
    if s in {"menu","menù","combo","menus"}: return "MENU"
    if s in {"additions","aggiunta","aggiunte","extra","topping","salsa","salse","sauces","mayo","maionese","bbq","cheese sauce","formaggio","formaggi"}: return "ADDITIONS"
    if s in {"appetizers","appetizer","antipasto","antipasti","starter","starters","patatine","fries","anelli","onion rings","nuggets"}: return "APPETIZERS"
    if s in {"dessert","desserts","dolce","dolci","brownie","cookie","torta","cheesecake","gelato","ice cream","tiramisù","tiramisu"}: return "DESSERTS"
    if s.upper() in {"BURGER","MENU","ADDITIONS","APPETIZERS","DESSERTS"}: return s.upper()
    return ""

df["Categoria_std"] = df["Categoria"].apply(std_cat)

# Fallback: classify from product name if needed
flags = 0 if case_sensitive else re.IGNORECASE
def classify_from_name(name):
    name = str(name)
    if re.search(kw_menu, name, flags=flags):    return "MENU"
    if re.search(kw_burger, name, flags=flags):  return "BURGER"
    if re.search(kw_add, name, flags=flags):     return "ADDITIONS"
    if re.search(kw_appet, name, flags=flags):   return "APPETIZERS"
    if re.search(kw_dessert, name, flags=flags): return "DESSERTS"
    return "ALTRO"

mask_empty = (df["Categoria_std"] == "") | df["Categoria_std"].isna()
df.loc[mask_empty, "Categoria_std"] = df.loc[mask_empty, "Prodotto"].apply(classify_from_name)

st.subheader("👀 Anteprima dati (prime 20 righe)")
st.dataframe(df.head(20))

# Aggregate Quantità
g = df.groupby(["Operatore","Categoria_std"]).agg(Pezzi=("Quantità","sum")).reset_index()
pivot = g.pivot_table(index="Operatore", columns="Categoria_std", values="Pezzi", aggfunc="sum", fill_value=0.0)

for c in ["BURGER","MENU","ADDITIONS","APPETIZERS","DESSERTS"]:
    if c not in pivot.columns: pivot[c] = 0.0

denom = (pivot["BURGER"] + pivot["MENU"]).replace(0, 1e-9)

kpi = pd.DataFrame(index=pivot.index)
kpi["BURGER"]     = pivot["BURGER"].round(0)
kpi["MENU"]       = pivot["MENU"].round(0)
kpi["ADDITIONS"]  = pivot["ADDITIONS"].round(0)
kpi["APPETIZERS"] = pivot["APPETIZERS"].round(0)
kpi["DESSERTS"]   = pivot["DESSERTS"].round(0)
kpi["DENOM (BURGER+MENU)"] = (pivot["BURGER"] + pivot["MENU"]).round(0)

kpi["1) ADDITIONS/(BURGER+MENU)"]   = (pivot["ADDITIONS"]  / denom)
kpi["2) APPETIZERS/(BURGER+MENU)"]  = (pivot["APPETIZERS"] / denom)
kpi["3) MENU/(BURGER+MENU)"]        = (pivot["MENU"]       / denom)
kpi["4) DESSERTS/(BURGER+MENU)"]    = (pivot["DESSERTS"]   / denom)

view = kpi.copy()
for c in ["1) ADDITIONS/(BURGER+MENU)","2) APPETIZERS/(BURGER+MENU)","3) MENU/(BURGER+MENU)","4) DESSERTS/(BURGER+MENU)"]:
    view[c] = (view[c]*100).round(1).astype(str) + "%"

st.markdown("---")
st.subheader("📈 KPI per Operatore (Quantità)")
st.dataframe(view.reset_index())

# Export
out = io.BytesIO()
with pd.ExcelWriter(out, engine="xlsxwriter") as writer:
    kpi.reset_index().to_excel(writer, sheet_name="KPI_QTY", index=False)
    pivot.reset_index().to_excel(writer, sheet_name="Qty_Categoria", index=False)
    df.to_excel(writer, sheet_name="Base_Unita", index=False)

st.download_button("⬇️ Scarica Excel KPI", data=out.getvalue(), file_name="operator_kpi_output.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
