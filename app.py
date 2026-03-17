import streamlit as st
import pandas as pd
from snowflake.snowpark import Session

# -----------------------------
# PAGE CONFIG
# -----------------------------
st.set_page_config(
    page_title="OmniRetail Executive Dashboard",
    layout="wide"
)

# -----------------------------
# CUSTOM CSS
# -----------------------------
st.markdown("""
<style>
.metric-card {
    background-color:#f5f7fa;
    padding:15px;
    border-radius:10px;
    text-align:center;
    box-shadow:0px 1px 5px rgba(0,0,0,0.1);
}
</style>
""", unsafe_allow_html=True)

st.title("🛒 OmniRetail Executive Analytics Dashboard")

# -----------------------------
# SNOWFLAKE CONNECTION (STREAMLIT CLOUD)
# -----------------------------
connection_parameters = {
    "account": st.secrets["account"],
    "user": st.secrets["user"],
    "password": st.secrets["password"],
    "warehouse": st.secrets["warehouse"],
    "database": st.secrets["database"],
    "schema": st.secrets["schema"]
}

@st.cache_resource
def create_session():
    return Session.builder.configs(connection_parameters).create()

session = create_session()

@st.cache_data
def load_data(query):
    return session.sql(query).to_pandas()

# -----------------------------
# LOAD DATA
# -----------------------------
transactions = load_data("SELECT * FROM SILVER.TRANSACTIONS_CLEAN")
customers = load_data("SELECT * FROM SILVER.CUSTOMERS_CLEAN")
products = load_data("SELECT * FROM SILVER.PRODUCTS_CLEAN")
stores = load_data("SELECT * FROM SILVER.STORES_CLEAN")
inventory = load_data("SELECT * FROM SILVER.INVENTORY_CLEAN")

transactions['TRANSACTION_DATE'] = pd.to_datetime(transactions['TRANSACTION_DATE'])

# -----------------------------
# SIDEBAR FILTERS
# -----------------------------
st.sidebar.header("🔎 Filter Panel")

date_range = st.sidebar.date_input(
    "Date Range",
    (transactions['TRANSACTION_DATE'].min().date(),
     transactions['TRANSACTION_DATE'].max().date())
)

if isinstance(date_range, tuple):
    start_date = pd.to_datetime(date_range[0])
    end_date = pd.to_datetime(date_range[1])
else:
    start_date = pd.to_datetime(date_range)
    end_date = pd.to_datetime(date_range)

region_filter = st.sidebar.multiselect(
    "Region",
    stores["REGION"].unique(),
    default=stores["REGION"].unique()
)

category_filter = st.sidebar.multiselect(
    "Product Category",
    products["CATEGORY"].unique(),
    default=products["CATEGORY"].unique()
)

channel_filter = st.sidebar.radio(
    "Sales Channel",
    ["All","Online","Offline"]
)

# -----------------------------
# DATA FILTERING
# -----------------------------
df = transactions.copy()

df = df[
    (df["TRANSACTION_DATE"] >= start_date) &
    (df["TRANSACTION_DATE"] <= end_date)
]

df = df.merge(products,on="PRODUCT_ID")
df = df.merge(stores,on="STORE_ID")

df = df[df["REGION"].isin(region_filter)]
df = df[df["CATEGORY"].isin(category_filter)]

if channel_filter != "All":
    df = df[df["SALES_CHANNEL"] == channel_filter]

# -----------------------------
# KPI CALCULATIONS
# -----------------------------
revenue = df["REVENUE"].sum()
orders = df["TRANSACTION_ID"].nunique()
customers_count = df["CUSTOMER_ID"].nunique()
avg_order = revenue/orders if orders>0 else 0

top_product = "N/A"
top_region = "N/A"

if not df.empty:
    top_product = df.groupby("PRODUCT_NAME")["REVENUE"].sum().idxmax()
    top_region = df.groupby("REGION")["REVENUE"].sum().idxmax()

# -----------------------------
# KPI DASHBOARD
# -----------------------------
st.subheader("📊 Business KPIs")

k1,k2,k3,k4,k5,k6 = st.columns(6)

k1.metric("💰 Revenue",f"₹{revenue:,.0f}")
k2.metric("📦 Orders",orders)
k3.metric("👥 Customers",customers_count)
k4.metric("🧾 Avg Order",f"₹{avg_order:,.0f}")
k5.metric("🏆 Top Product",top_product)
k6.metric("🌎 Top Region",top_region)

st.divider()

# -----------------------------
# TABS
# -----------------------------
tab1,tab2,tab3,tab4 = st.tabs([
    "📊 Overview",
    "📈 Sales Analysis",
    "👥 Customer Insights",
    "📦 Inventory"
])

# -----------------------------
# TAB 1 OVERVIEW
# -----------------------------
with tab1:
    st.subheader("Revenue by Region")
    st.bar_chart(df.groupby("REGION")["REVENUE"].sum())

    st.subheader("Monthly Sales")
    df["MONTH"] = df["TRANSACTION_DATE"].dt.to_period("M").astype(str)
    st.line_chart(df.groupby("MONTH")["REVENUE"].sum())

# -----------------------------
# TAB 2 SALES
# -----------------------------
with tab2:
    st.subheader("Top Products")
    st.bar_chart(df.groupby("PRODUCT_NAME")["REVENUE"].sum().nlargest(10))

    st.subheader("Category Revenue")
    st.bar_chart(df.groupby("CATEGORY")["REVENUE"].sum())

    st.subheader("Channel Performance")
    st.bar_chart(df.groupby("SALES_CHANNEL")["REVENUE"].sum())

# -----------------------------
# TAB 3 CUSTOMER
# -----------------------------
with tab3:
    st.subheader("Customer Segmentation")
    st.bar_chart(customers.groupby("GENDER").size())

    st.subheader("Customer Lifetime Value")
    st.bar_chart(df.groupby("CUSTOMER_ID")["REVENUE"].sum().nlargest(10))

# -----------------------------
# TAB 4 INVENTORY
# -----------------------------
with tab4:
    st.subheader("Low Stock Products")
    risk = inventory[inventory["STOCK_AVAILABLE"] < inventory["REORDER_LEVEL"]]
    st.dataframe(risk)

# -----------------------------
# DOWNLOAD
# -----------------------------
st.subheader("📥 Export Data")

st.download_button(
    "Download CSV",
    df.to_csv(index=False),
    "filtered_sales.csv"
)

# -----------------------------
# DRILL DOWN
# -----------------------------
with st.expander("🔍 View Detailed Transactions"):
    st.dataframe(df)

st.divider()

st.caption("OmniRetail Dashboard | Snowflake + Streamlit | Built by Asad MD")