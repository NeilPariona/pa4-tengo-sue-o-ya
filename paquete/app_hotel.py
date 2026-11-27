import pandas as pd
import streamlit as st
import plotly.express as px
from pathlib import Path

st.set_page_config(page_title="Hotel International Minitos", layout="wide")
DATOS = Path(__file__).parent / "datos"


@st.cache_data
def cargar():
    """Lee CheckInHotel y ConsumoHotel (de HotelInternational.accdb), reservas y geografía.
    Clientes no se usa y no se carga para no exponer datos personales."""
    ck = pd.read_csv(DATOS / "CheckInHotel.csv")
    co = pd.read_csv(DATOS / "ConsumoHotel.csv")
    r = pd.read_csv(DATOS / "reservas.csv")
    g = pd.read_csv(DATOS / "Geography.txt", encoding="utf-16")

    # Reserva + check-in + país
    d = r.merge(ck[["ReservaID", "Llego", "LateCheckIn", "HoraLlegada"]],
                left_on="id_reserva", right_on="ReservaID", how="left")
    d["llego"] = d["Llego"].eq("Si")
    d["late"] = d["LateCheckIn"].eq("Si")
    d["cancel"] = d["cancelo_reserva"].eq("Si")
    # No Show = reservó, no canceló y no llegó
    d["no_show"] = (~d["llego"]) & (~d["cancel"])
    d = d.merge(g[["GeographyKey", "EnglishCountryRegionName"]], on="GeographyKey", how="left")
    d = d.rename(columns={"EnglishCountryRegionName": "pais"})

    # Gasto total por reserva
    gasto = co.groupby("ReservaID")["Monto"].sum().rename("gasto")
    d = d.merge(gasto, left_on="id_reserva", right_index=True, how="left")
    d["gasto"] = d["gasto"].fillna(0)

    # Consumo con país y tipo de habitación
    cc = co.merge(d[["id_reserva", "pais", "tipo_habitacion"]],
                  left_on="ReservaID", right_on="id_reserva", how="left")
    return d, co, cc


try:
    d, co, cc = cargar()
except FileNotFoundError as e:
    st.error(f"Falta un archivo en la carpeta datos/: {e.filename}")
    st.stop()

st.title("Hotel International Minitos: Dashboard Ejecutivo (USD)")
st.caption("Fuente: HotelInternational.accdb (CheckInHotel, ConsumoHotel), reservas.csv y Geography.txt")

ll = d[d["llego"]]

# ======================= SECCIÓN 1: LLEGADAS Y NO SHOW =======================
st.header("1. Llegadas y No Show")

c1, c2 = st.columns(2)
c1.metric("1. Reservas que llegaron", f"{d['llego'].mean() * 100:.2f}%")
c2.metric("2. No Show (reservó, no canceló y no llegó)", f"{d['no_show'].mean() * 100:.2f}%")
st.caption(f"No Show = {int(d['no_show'].sum()):,} reservas sobre {len(d):,} totales. "
           f"Sobre reservas no canceladas: {d.loc[~d['cancel'], 'no_show'].mean() * 100:.2f}%.")

st.subheader("3. No Show por canal de reserva")
canal = (d.groupby("canal_reserva")["no_show"].mean() * 100).sort_values(ascending=False).reset_index()
canal.columns = ["canal", "% No Show"]
st.plotly_chart(px.bar(canal, x="canal", y="% No Show", text_auto=".2f"), use_container_width=True)

st.subheader("4. Países con más No Show")
pais_ns = d[d["no_show"]]["pais"].value_counts().head(10).reset_index()
pais_ns.columns = ["pais", "No Show"]
st.plotly_chart(px.bar(pais_ns, x="pais", y="No Show"), use_container_width=True)

st.subheader("5. Hora promedio de llegada")
h = pd.to_datetime(ll["HoraLlegada"], format="%H:%M")
seg = (h.dt.hour * 3600 + h.dt.minute * 60).mean()
st.metric("Hora promedio de llegada", f"{int(seg) // 3600:02d}:{(int(seg) % 3600) // 60:02d}")
horas = ll["HoraLlegada"].str.slice(0, 2).value_counts().sort_index().reset_index()
horas.columns = ["hora", "llegadas"]
st.plotly_chart(px.bar(horas, x="hora", y="llegadas", title="Llegadas por hora"), use_container_width=True)

st.subheader("6. Late Check-In")
st.metric("Late Check-In (sobre los que llegaron)", f"{ll['late'].mean() * 100:.2f}%")

# ======================= SECCIÓN 2: CONSUMO =======================
st.header("2. Consumo por categoría, nacionalidad y pago")

st.subheader("7. Categoría que genera más ingresos")
ingreso = co.groupby("Categoria")["Monto"].sum().sort_values(ascending=False).reset_index()
st.plotly_chart(px.bar(ingreso, x="Categoria", y="Monto", labels={"Monto": "USD"},
                       text_auto=".2s"), use_container_width=True)

st.subheader("8. Categoría más utilizada")
uso = co["Categoria"].value_counts().reset_index()
uso.columns = ["Categoria", "consumos"]
st.plotly_chart(px.bar(uso, x="Categoria", y="consumos"), use_container_width=True)

st.subheader("9. Nacionalidad que más consume")
nac = cc.groupby("pais")["Monto"].sum().sort_values(ascending=False).head(10).reset_index()
st.plotly_chart(px.bar(nac, x="pais", y="Monto", labels={"Monto": "USD"}), use_container_width=True)

st.subheader("10. Método de pago más utilizado")
pago = co["MetodoPago"].value_counts().reset_index()
pago.columns = ["MetodoPago", "consumos"]
st.plotly_chart(px.pie(pago, names="MetodoPago", values="consumos"), use_container_width=True)

st.subheader("11. Ticket promedio por categoría")
ticket = co.groupby("Categoria")["Monto"].mean().sort_values(ascending=False).reset_index()
st.plotly_chart(px.bar(ticket, x="Categoria", y="Monto", labels={"Monto": "Ticket promedio USD"},
                       text_auto=".2f"), use_container_width=True)

# ======================= SECCIÓN 3: RELACIONES =======================
st.header("3. Noches, gasto y tipo de habitación")

st.subheader("12. Noches vs. gasto total")
corr = d["noches"].corr(d["gasto"])
st.metric("Correlación noches-gasto", f"{corr:.3f}")
st.plotly_chart(px.box(d, x="noches", y="gasto", labels={"gasto": "Gasto total USD"}),
                use_container_width=True)

st.subheader("13. Tipo de habitación con más servicios adicionales")
hab = cc.groupby("tipo_habitacion")["Monto"].sum().sort_values(ascending=False).reset_index()
st.plotly_chart(px.bar(hab, x="tipo_habitacion", y="Monto", labels={"Monto": "USD"},
                       text_auto=".2s"), use_container_width=True)

# ======================= ADVERTENCIA DE CALIDAD =======================
st.header("Advertencias de calidad de datos")
st.warning(
    "Las fechas de ConsumoHotel (2005 a 2014) no coinciden con las de CheckInHotel (2025). "
    "Los consumos no pueden ocurrir antes de la llegada, así que la relación temporal entre "
    "llegada y consumo no es confiable. El análisis trata cada consumo como ligado a su ReservaID."
)
