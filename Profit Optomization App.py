"""OTMaster Streamlit web interface (ENMF 514 teaching example).

Based on the supplied Overtime_Scheduling_App.py. The mathematical model
is imported from Overtime_Scheduling_Core.py: both programs use one solver.
"""

from io import BytesIO
import pandas as pd
import streamlit as st

#importing the methods from out main script
from Optomal_solver import (
    DATA_PATH,
    DEFAULTS,
    REQUIRED_COLUMNS,
    solve_overtime,
    validate_product_data,
)

st.set_page_config(page_title="HomeShop Solver | Production Optimization", layout="wide")
st.title("HomeShop Solver | Production Optimization")
st.write("Maximize profit from manufacturing output using an integer optimization model (OR-Tools CBC).")

with st.sidebar:
    st.subheader("Product data")
    st.write("Required Excel columns:")
    for column in REQUIRED_COLUMNS:
        st.write(f"- {column}")
    with open(DATA_PATH, "rb") as example_file:
        st.download_button(
            "Download example Excel data", data=example_file.read(),
            file_name="Products.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    uploaded_file = st.file_uploader("Upload an Excel file", type=["xlsx"])

try:
    if uploaded_file is None:
        frame = pd.read_excel(DATA_PATH)
        st.caption("Showing the 6-Product example dataset. Upload an Excel file to replace it.")
    else:
        frame = pd.read_excel(BytesIO(uploaded_file.getvalue()))
    data = validate_product_data(frame)
except (ValueError, OSError, ImportError) as exc:
    st.error(f"Could not read employee data: {exc}")
    st.stop()

st.subheader("Product data preview")
st.dataframe(data, hide_index=True, use_container_width=True)

# These FIVE controls match the FIVE console prompts in the base Python file.
with st.form("overtime_parameters"):
    st.subheader("Optimization settings")
    col1, col2,col3 = st.columns(3)
    with col1:
        Weekly_Hours_Max = st.number_input("Maximum number of hours that you are willing to work in the week: ", min_value=0,
                                       value=int(DEFAULTS["Weekly Hours Max"]), step=1)
        Weekly_Hours_Min = st.number_input("Minimum number of hours that you want to work in the week", min_value=0,
                                      value=DEFAULTS["Weekly Hours Min"], step=1)
        Available_Wood = st.number_input("Avlaliable wood blanks on hand for the week", min_value=0,
                                        value=DEFAULTS["Available Wood"], step=1)
    with col2:
        Available_Acrylic = st.number_input("Avlaliable acrylic blanks on hand for the week", min_value=0,
                                        value=DEFAULTS["Available Acrylic"], step=1)
        Available_Standard_Pen_Kits = st.number_input("Avaliable standard pen kits on hand", min_value=0,
                                             value=DEFAULTS["Available Standard Pen Kits"], step=1)
        Available_Standard_Pencil_Kits = st.number_input("Avaliable standard pencil kits on hand", min_value=0,
                                            value=DEFAULTS["Available Standard Pencil Kits"], step=1)
    with col3:
        Available_Standard_Fountain_Pen_Kits = st.number_input("Avaliable fountain pen kits on hand", min_value=0,
                                                     value=DEFAULTS["Available Standard Fountain Pen Kits"], step=1)
        Minimum_Productivity = st.number_input("Minimum number of pens to make in the week", min_value=0,
                                                     value=DEFAULTS["Minimum Productivity"], step=1)
    submitted = st.form_submit_button("Run optimization", type="primary")



if submitted:
    try:
        answer = solve_overtime(
            data,
            Weekly_Hours_Max=Weekly_Hours_Max,
            Weekly_Hours_Min=Weekly_Hours_Min,
            Available_Wood=Available_Wood,
            Available_Acrylic=Available_Acrylic,
            Available_Standard_Pen_Kits=Available_Standard_Pen_Kits,
            Available_Standard_Pencil_Kits= Available_Standard_Pencil_Kits,
            Available_Standard_Fountain_Pen_Kits=Available_Standard_Fountain_Pen_Kits,
            Minimum_Productivity=Minimum_Productivity,
        )
    except (ValueError, RuntimeError) as exc:
        st.error(str(exc))
        st.stop()

    if answer["table"] is None:
        st.warning("No proven optimal solution found. Review the data and constraints.")
    else:
        st.success("Optimal solution found.")
        c1,c2,c3 = st.columns(3)
        #calling up the return value from our solver by using the keys of the things we asked for as printable values
        c1.metric("Total prodcuts made: ", f"{answer['total_Product']:,}")
        c2.metric("The number of hours worked: ",f"{answer['Total Hours Worked']:,}" )
        c3.metric("The total profit " ,f"{answer['total Profit']:,} $" )
        
        st.subheader("Optimal Production Goals")
        st.dataframe(answer["table"], hide_index=True, use_container_width=True)
        st.bar_chart(answer["table"].set_index("Product Name")["Number To Produce"])
        st.download_button(
            "Download results as CSV", data=answer["table"].to_csv(index=False),
            file_name="optimal_production.csv", mime="text/csv",
        )
