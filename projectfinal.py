import streamlit as st
import pandas as pd
import numpy as np
from scipy.stats import norm, skew, kurtosis
import plotly.graph_objects as go
import mysql.connector
from datetime import datetime

st.set_page_config(layout="wide")
st.title("Time Series & Distribution Plotter")

# Use session state to preserve filtered data across reruns
if 'filtered_df' not in st.session_state:
    st.session_state.filtered_df = None
    st.session_state.start_date = None
    st.session_state.end_date = None

def get_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="yourpassword"
    )

try:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SHOW DATABASES")
    databases = [db[0] for db in cursor.fetchall()]
    selected_db = st.selectbox("Select Database", databases)

    if selected_db:
        conn.database = selected_db
        cursor.execute("SHOW TABLES")
        tables = [t[0] for t in cursor.fetchall()]
        selected_table = st.selectbox("Select Table", tables)

        if selected_table:
            df = pd.read_sql(f"SELECT * FROM {selected_table}", conn)
            try:
                df["observation_time"] = pd.to_datetime(df["observation_time"], format="%d-%m-%Y %H:%M")
            except:
                try:
                    df["observation_time"] = pd.to_datetime(df["observation_time"])
                except Exception:
                    st.stop()

            df["date_only"] = df["observation_time"].dt.date
            min_date, max_date = df["date_only"].min(), df["date_only"].max()

            with st.form("date_filter_form"):
                col1, col2 = st.columns(2)
                with col1:
                    start_input = st.text_input("Start Date (DD-MM-YYYY)", st.session_state.start_date.strftime("%d-%m-%Y") if st.session_state.start_date else min_date.strftime("%d-%m-%Y"))
                with col2:
                    end_input = st.text_input("End Date (DD-MM-YYYY)", st.session_state.end_date.strftime("%d-%m-%Y") if st.session_state.end_date else max_date.strftime("%d-%m-%Y"))
                submitted = st.form_submit_button("Submit")

            if submitted:
                try:
                    start_date = datetime.strptime(start_input, "%d-%m-%Y").date()
                    end_date = datetime.strptime(end_input, "%d-%m-%Y").date()
                except ValueError:
                    st.error("Invalid date format. Please use DD-MM-YYYY.")
                    st.stop()

                if start_date > end_date:
                    st.error("Start date must be before end date.")
                    st.stop()

                st.session_state.start_date = start_date
                st.session_state.end_date = end_date
                st.session_state.filtered_df = df[(df["date_only"] >= start_date) & (df["date_only"] <= end_date)]

            if st.session_state.filtered_df is not None:
                df = st.session_state.filtered_df
                st.success(f"Loaded data from `{selected_db}.{selected_table}` between {st.session_state.start_date} and {st.session_state.end_date}")
                st.dataframe(df.drop(columns=["date_only"]))

                y_columns = st.multiselect("Select parameter to plot", df.columns.drop(["observation_time", "date_only"]))
                plot_types = st.multiselect("Select Plot Type(s)", ["Time Series", "Distribution"], key="plot_type_selector")

                if y_columns:
                    for col in y_columns:
                        df[col] = pd.to_numeric(df[col], errors="coerce")
                        clean_data = df[["observation_time", col]].dropna()
                        values = clean_data[col]
                        stats = {
                            "Mean": values.mean(),
                            "Median": values.median(),
                            "StdDev": values.std(),
                            "Variance": values.var(),
                            "Max": values.max(),
                            "Min": values.min(),
                            "Range": values.max() - values.min(),
                            "Skewness": skew(values),
                            "Kurtosis": kurtosis(values)
                        }
                        if "Time Series" in plot_types:
                            left_col, right_col = st.columns([3, 1])
                            fig = go.Figure()
                            fig.add_trace(go.Scatter(
                                x=clean_data["observation_time"],
                                y=clean_data[col],
                                mode='lines+markers',
                                name=col,
                                hovertemplate=f"<b>{col}</b><br>%{{x|%Y-%m-%d %H:%M}}<br>Value: %{{y:.2f}}<extra></extra>"
                            ))

                            fig.add_trace(go.Scatter(
                                x=clean_data["observation_time"],
                                y=[stats["Mean"]] * len(clean_data),
                                mode='lines',
                                name=f"Mean: {stats['Mean']:.2f}",
                                line=dict(color='red', dash='dash')
                            ))
                            fig.add_trace(go.Scatter(
                                x=clean_data["observation_time"],
                                y=[stats["Mean"] + stats["StdDev"]] * len(clean_data),
                                mode='lines',
                                name=f"+1σ: {(stats['Mean'] + stats['StdDev']):.2f}",
                                line=dict(color='green', dash='dot')
                            ))
                            fig.add_trace(go.Scatter(
                                x=clean_data["observation_time"],
                                y=[stats["Mean"] - stats["StdDev"]] * len(clean_data),
                                mode='lines',
                                name=f"-1σ: {(stats['Mean'] - stats['StdDev']):.2f}",
                                line=dict(color='green', dash='dot')
                            ))
                            fig.add_trace(go.Scatter(
                                x=clean_data["observation_time"],
                                y=[stats["Mean"]+2*stats["StdDev"]]*len(clean_data),
                                mode='lines',
                                name=f"+2σ: {(stats['Mean'] + stats['StdDev']):.2f}",
                                line=dict(color='green', dash='dot')
                            ))
                            fig.add_trace(go.Scatter(
                                x=clean_data["observation_time"],
                                y=[stats["Mean"]-2*stats["StdDev"]]*len(clean_data),
                                mode='lines',
                                name=f"+2σ: {(stats['Mean'] + stats['StdDev']):.2f}",
                                line=dict(color='green', dash='dot')
                            ))
                            stats_text = "<br>".join([f"{k}: {v:.2f}" for k, v in stats.items()])
                            fig.add_annotation(
                                text=stats_text, xref="paper", yref="paper", x=0.98, y=0.98,
                                showarrow=False, align='left',
                                bordercolor='black', borderwidth=1
                            )
                            fig.update_layout(
                                title=f"{col} - Time Series",
                                xaxis_title="Observation Time",
                                yaxis_title="Value",
                                hovermode="closest",
                                template="plotly_white",
                                height=600
                            )
                            st.plotly_chart(fig, use_container_width=True)
                        if "Distribution" in plot_types:
                            fig = go.Figure()
                            mean, stdev = stats['Mean'], stats['StdDev']
                            x_min, x_max = mean - 2 * stdev, mean + 2 * stdev
                            x_vals = np.linspace(x_min, x_max, 500)
                            y_vals = norm.pdf(x_vals, mean, stdev)

                            fig.add_trace(go.Scatter(x=x_vals, y=y_vals, mode='lines', name='Normal Dist', line=dict(color='blue')))

                            for val, label, color in [
                                (mean, "Mean", "red"),
                                (mean - stdev, "-1σ", "green"),
                                (mean + stdev, "+1σ", "green"),
                                (mean - 2 * stdev, "-2σ", "darkgreen"),
                                (mean + 2 * stdev, "+2σ", "darkgreen"),
                            ]:
                                y_val = norm.pdf(val, mean, stdev)
                                fig.add_trace(go.Scatter(x=[val, val], y=[0, y_val], mode='lines',
                                                         line=dict(dash='dash', color=color), name=f"{label}: {val:.2f}"))

                            data_within_range = values[(values >= x_min) & (values <= x_max)]
                            y_random = np.random.uniform(0, norm.pdf(data_within_range, mean, stdev))
                            hover_text = [
                                f"{col} at {ts}<br>Value: {v:.2f}"
                                for ts, v in zip(df.loc[data_within_range.index, 'observation_time'], data_within_range)
                            ]
                            fig.add_trace(go.Scatter(
                                x=data_within_range, y=y_random,
                                mode='markers', name='Data',
                                marker=dict(color='gray', opacity=0.6, size=5),
                                text=hover_text, hoverinfo='text'
                            ))
                            stats_text = "<br>".join([f"{k}: {v:.2f}" for k, v in stats.items()])
                            fig.add_annotation(
                                text=stats_text, xref="paper", yref="paper", x=0.98, y=0.98,
                                showarrow=False, align='left',
                                bordercolor='black', borderwidth=1
                            )
                            fig.update_layout(
                                title=f"{col} - Normal Distribution",
                                xaxis_title="Values",
                                yaxis_title="Probability Density",
                                hovermode="closest",
                                template="plotly_white",
                                height=600
                            )
                            st.plotly_chart(fig, use_container_width=True)
except mysql.connector.Error as err:
    st.error(f"MySQL connection failed: {err}")

finally:
    try:
        cursor.close()
        conn.close()
    except:
        pass
