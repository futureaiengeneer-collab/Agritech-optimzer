import streamlit as st
import pandas as pd
import plotly.express as px
from core.auth import require_auth
from core.data_store import get_transactions, add_transaction

require_auth()

st.title("💰 Farm Finance Management")
st.write("Track expenses and income to monitor farm profitability.")

col1, col2 = st.columns([1, 1.5])

with col1:
    with st.container(border=True):
        st.subheader("💸 Record Transaction")
        with st.form("txn_form"):
            type_ = st.radio("Type", ["income", "expense"], horizontal=True)
            category = st.selectbox("Category", [
                "Animal Feed", "Medicine & Vaccines", "Equipment", "Labor", 
                "Milk/Dairy", "Meat/Livestock", "Eggs", "Other"
            ])
            amount = st.number_input("Amount ($)", min_value=0.01, step=10.0)
            desc = st.text_input("Description", placeholder="e.g. Bought 50kg hay")
            
            if st.form_submit_button("Record", type="primary", use_container_width=True):
                add_transaction(type_, category, amount, desc)
                st.success("Transaction recorded!")
                st.rerun()

with col2:
    with st.container(border=True):
        st.subheader("📊 Financial Summary")
        
        txns = get_transactions()
        df = pd.DataFrame(txns) if txns else pd.DataFrame(columns=["type", "amount", "category"])
        
        total_income = df[df["type"] == "income"]["amount"].sum() if not df.empty else 0.0
        total_expense = df[df["type"] == "expense"]["amount"].sum() if not df.empty else 0.0
        net_profit = total_income - total_expense
        
        c1, c2, c3 = st.columns(3)
        c1.metric("Total Income", f"${total_income:,.2f}", delta=f"${total_income:,.2f}")
        c2.metric("Total Expenses", f"${total_expense:,.2f}", delta=f"-${total_expense:,.2f}", delta_color="inverse")
        c3.metric("Net Profit", f"${net_profit:,.2f}", delta=f"${net_profit:,.2f}")
        
        if not df.empty and total_expense > 0:
            exp_df = df[df["type"] == "expense"]
            fig = px.pie(exp_df, values="amount", names="category", title="Expense Breakdown")
            st.plotly_chart(fig, use_container_width=True)

st.divider()

st.subheader("📋 Recent Transactions")
if txns:
    df["date"] = pd.to_datetime(df["date"])
    
    def color_type(val):
        color = '#22c55e' if val == 'income' else '#ef4444'
        return f'color: {color}; font-weight: bold;'
        
    st.dataframe(
        df[["date", "type", "category", "amount", "description"]].sort_values("date", ascending=False).style.map(color_type, subset=['type']),
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("No transactions recorded yet.")
