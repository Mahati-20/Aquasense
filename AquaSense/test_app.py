import streamlit as st

st.set_page_config(page_title="AquaSense Test", layout="wide")

st.title("AquaSense - Display Test")
st.success("Streamlit is rendering correctly!")
st.write("If you can see this, the basic Streamlit interface works.")

st.metric("Water Quality", "Good")
