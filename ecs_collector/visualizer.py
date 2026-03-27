import psutil
import streamlit as st
import pathlib
import time
import os
import sys

from graphs import *


def read_data(args):
    """
    Tries to read data for visualization. If load fails, Streamlit application closes.
    """
    try:

        if len(args) == 2:
            df = pd.read_csv(args[1], skipinitialspace=True)
            return df
        else:
            df = pd.read_csv(pathlib.Path(__file__).parent.absolute().__str__() + '/visualize/data.csv',
                             skipinitialspace=True)
            return df
    except FileNotFoundError:
        print("Data file not found.")
    except IOError:
        print("Could not read the data file")
    except Exception:
        print("Could not read the data file")
    close_app()


def close_app():
    """
    Function to close the app without user using Ctrl+C
    Taken from:
    https://discuss.streamlit.io/t/close-streamlit-app-with-button-click/35132/5 (Ahmnadzam, 2023)
    """
    time.sleep(0.5)
    # Terminate streamlit python process
    pid = os.getpid()
    p = psutil.Process(pid)
    p.terminate()


def check_columns(columns):
    """
    Checks columns found in loaded CSV file and adds available visualizations according to it.
    @param columns: List od columns found in the file.
    @return: Returns list of available visualizations.
    """
    if not {'location', 'service', 'ip', 'ip_trace'}.issubset(columns):
        print("Unable to find expected columns, cannot run visualization.")
        close_app()
    option_list = ['IP difference', 'IP difference by service', 'IP difference by location']
    if {'min', 'max', 'avg', 't_min', 't_max', 't_avg', 'med', 't_med'}.issubset(columns):
        option_list.append('Ping difference')
        option_list.append('Ping detailed')
    if {'total', 't_total', 'download', 'firstByte', 't_download', 't_firstByte'}.issubset(columns):
        option_list.append('Http difference')
        option_list.append('Http detailed')
    return option_list


def main():
    """
    Streamlit initialization with its controls.
    """
    st.set_page_config(
        page_title='Data Visualizer',
        page_icon=None,
        layout='centered',
        initial_sidebar_state='expanded')
    # Code to hide the Deploy button. Taken from:
    # https://discuss.streamlit.io/t/removing-the-deploy-button/53621/2 (Tony Kipkemboi, 2023)
    st.markdown("""
        <style>
            .reportview-container {
                margin-top: -2em;
            }
            .stDeployButton {display:none;}
        </style>
    """, unsafe_allow_html=True)

    st.sidebar.title("Choose graph category")
    df = read_data(sys.argv)
    if 'file' not in df.columns:
        df['file'] = ""
    else:
        df = df.astype(dtype={'file': str})
    df.fillna(value={"file": ""}, inplace=True)
    # Clears the service names from the appended file names, if multiple files were tested
    df['service'] = df.apply(lambda row: row['service'][0:(len(row['service']) - len(row['file']))], axis=1)
    option_list = check_columns(set(df.columns))

    graph_box = st.sidebar.selectbox(
        "Choose displayed graph",
        options=option_list,
        key='graph_box', index=0
    )
    service_arr = df['service'].unique().tolist()
    service_arr.insert(0, 'all services')

    # Loading additional controls based on the visualization type.
    if graph_box not in ['IP difference', 'IP difference by service', 'IP difference by location']:
        service = st.sidebar.selectbox("Choose service to display.", options=service_arr, index=0, key='service')
        hide_same_ip = st.sidebar.checkbox('Ignore results with the same assigned IPs', key='hide')
        outliers = st.sidebar.checkbox('Remove outliers', key='outliers')
        if service != 'all services':
            sample = st.sidebar.slider('Choose sampling percentage for better graph readability:',
                                       min_value=1, max_value=100, value=100, key='sample')
        else:
            sample = 100.0
    else:
        outliers = False
        service = ""
        hide_same_ip = False
        sample = 100.0
    if graph_box in ['Ping difference']:
        min_max = st.sidebar.checkbox('Show min/avg/max values for ping')
    else:
        min_max = False
    close_button = st.sidebar.button("Close app")
    if close_button:
        close_app()

    plot_graphs(st, df, graph_box, min_max, hide_same_ip, service, outliers, sample)


if __name__ == "__main__":
    main()
