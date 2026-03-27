
import matplotlib.pyplot as plt

from compute import *


def ip_diff(st, df):
    """
    Pie chart: assigned IPs are the same/different.
    """
    fig, ax = plt.subplots()
    counts = [df.loc[df['ip'] == df['ip_trace']].shape[0], df.loc[df['ip'] != df['ip_trace']].shape[0]]
    ax.pie(counts, labels=['identical IP', 'different IP'], autopct='%1.1f%%')
    ax.set_title('Ratio of different/identical responses')
    st.pyplot(fig)


def ip_service(st, df):
    """
    Ratio of the same/different IPs assigned by service
    """
    ip('service', df, st, 'Number of locations', 'Services')


def ip_location(st, df):
    """
    Ratio of the same/different IPs assigned by location
    """
    ip('location', df, st, 'Number of services', 'Locations')


def ping_diff(st, df, min_max, service, outliers, sample):
    """
    Functions plotting out the mean ping difference per service or, when specific service is chosen,
    ping difference per location.
    @param st: Streamlit instance
    @param df: Dataframe containing data
    @param min_max: Flag to display min and max values along the average.
    @param service: Service specification
    @param outliers: Flag to remove outliers
    @param sample: Float to sample number of locations per service.
    """
    df = df.dropna(subset=['min', 'max', 'avg', 't_min', 't_max', 't_avg', 'med', 't_med'])
    fig, ax = plt.subplots()
    if service == 'all services':
        new_df = ping_all(df, outliers)
        plt.xticks(range(new_df.shape[0]), new_df['service'])
        plt.setp(ax.get_xticklabels(), rotation=30, horizontalalignment='right')
        ax.set_ylabel('ms')
        ax.set_title('Mean ping median difference by service')
    else:
        new_df = ping_service(df.loc[df.service == service], outliers, sample)
        if new_df is None:
            st.write("No data available")
            return
        else:
            plt.xticks(range(new_df.shape[0]), new_df['location'])
            plt.setp(ax.get_xticklabels(), rotation=90, horizontalalignment='right')
            ax.set_ylabel('ms')
            ax.set_title('Median of ping difference by location')
    if min_max:
        w = 0.3
        r = np.arange(new_df.shape[0])
        ax.bar(r, new_df['avg'], w, label='Ping median')
        ax.bar(r - w, new_df['min'], w, label='Ping min')
        ax.bar(r + w, new_df['max'], w, label='Ping max')
        ax.legend(loc='center left', bbox_to_anchor=(1, 0.5))
    else:
        ax.bar(range(new_df.shape[0]), new_df['avg'])
    st.pyplot(fig)
    st.write('positive -> assigned by trace is faster')


def ping_detail(st, df, min_max, service, outliers, sample):
    """
    Print out dual-bar graph to compare mean ping difference per service
    @param st: Streamlit instance
    @param df: Dataframe containing data
    @param service: Service specification
    @param outliers: Flag to remove outliers
    @param sample: Float to sample number of locations per service.
    """
    df = df.dropna(subset=['min', 'max', 'avg', 't_min', 't_max', 't_avg', 't_med', 'med'])
    fig, ax = plt.subplots()
    st.write('right column represents servers assigned with trace')
    if service == 'all services':
        new_df = ping_detail_all(df, outliers)
        plt.xticks(range(new_df.shape[0]), new_df.service)
        plt.setp(ax.get_xticklabels(), rotation=90, horizontalalignment='right')
        ax.set_ylabel('ms')
        ax.set_title('Mean of ping median time per location')
    else:
        new_df = df.loc[df.service == service]
        if outliers:
            new_df = remove_outliers(new_df, 'med', 't_med')
        new_df = new_df.sample(frac=sample / 100, random_state=1)
        plt.xticks(range(new_df.shape[0]), new_df.location)
        plt.setp(ax.get_xticklabels(), rotation=90, horizontalalignment='right')
        ax.set_ylabel('ms')
        ax.set_title('Median ping time per location')
    w = 0.2
    r = np.arange(new_df.shape[0])
    ax.bar(r - w, new_df['avg'], 0.3, label='Ping median')
    ax.bar(r + w, new_df['t_avg'], 0.3, label='Ping med with trace')
    ax.legend(loc='center left', bbox_to_anchor=(1, 0.5))
    st.pyplot(fig)


def http_diff(st, df, min_max, service, outliers, sample):
    """
    Functions plotting out the mean time difference of a http request per service or, when specific service is chosen,
    time difference per location.
    @param st: Streamlit instance
    @param df: Dataframe containing data
    @param service: Service specification
    @param outliers: Flag to remove outliers
    @param sample: Float to sample number of locations per service.
    """
    df = df.dropna(subset=['total', 't_total'])
    st.write('positive -> assigned by trace is faster')
    for index, tmp_df in df.groupby('file'):
        fig, ax = plt.subplots(figsize=(55, 30))
        if service == 'all services':
            new_df = http_all(tmp_df, outliers)
            plt.xticks(range(new_df.shape[0]), new_df['service'])
            plt.setp(ax.get_xticklabels(), rotation=30, horizontalalignment='right',  fontsize=60)
            plt.setp(ax.get_yticklabels(), fontsize=60)
            ax.set_ylabel('ms',  fontsize=80)
            ax.set_title('Mean difference by service of the complete http test for file ' + str(index),  fontsize=80)
            ax.bar(range(new_df.shape[0]), new_df['total'])
            st.pyplot(fig)
        else:
            new_df = http_service(tmp_df.loc[tmp_df.service == service], outliers, sample)
            if new_df is None:
                st.write("No data available")
                continue
            else:
                plt.xticks(range(new_df.shape[0]), new_df['location'])
                plt.setp(ax.get_xticklabels(), rotation=90, horizontalalignment='right',  fontsize=60)
                plt.setp(ax.get_yticklabels(), fontsize=60)
                ax.set_ylabel('ms',  fontsize=80)
                ax.set_title('Difference by location of the complete http test for file ' + str(index),  fontsize=60)
                ax.bar(range(new_df.shape[0]), new_df['total'])
                st.pyplot(fig)


def http_detail(st, df, min_max, service, outliers, sample):
    """
    Plots two-barred stacked char with mean time of Time to First Byte and Download time per service or,
    when specific service is chosen, prints measured times per location.
    @param st: Streamlit instance
    @param df: Dataframe containing data
    @param service: Service specification
    @param outliers: Flag to remove outliers
    @param sample: Float to sample number of locations per service.
    """
    df = df.dropna(subset=['firstByte', 't_firstByte', 'download', 't_download'])
    st.write('right column represents servers assigned with trace')
    for index, tmp_df in df.groupby('file'):
        fig, ax = plt.subplots(figsize=(55, 30))
        if service != 'all services':
            new_df = tmp_df.loc[tmp_df.service == service]
            if outliers:
                new_df = remove_outliers(new_df, 'total', 't_total')
            new_df = new_df.sample(frac=sample/100, random_state=1)
            plt.xticks(range(new_df.shape[0]), new_df.location)
            plt.setp(ax.get_xticklabels(), rotation=90, horizontalalignment='right', fontsize=60)
            plt.setp(ax.get_yticklabels(), fontsize=60)
            ax.set_ylabel('ms', fontsize=80)
            ax.set_title('Http process time per location for file ' + str(index), fontsize=80)
        else:
            new_df = http_service_detail(tmp_df, outliers)
            plt.xticks(range(new_df.shape[0]), new_df.service)
            plt.setp(ax.get_xticklabels(), rotation=30, horizontalalignment='right', fontsize=60)
            plt.setp(ax.get_yticklabels(), fontsize=60)
            ax.set_ylabel('ms', fontsize=80)
            ax.set_title('Mean http process time per service for file ' + str(index), fontsize=80)
        w = 0.2
        r = np.arange(new_df.shape[0])
        ax.bar(r - w, new_df['firstByte'], 0.3, label='first byte time', color='green')
        ax.bar(r - w, new_df['download'], 0.3, bottom=new_df['firstByte'], label='download time', color='blue')
        ax.bar(r + w, new_df['t_firstByte'], 0.3, color='green')
        ax.bar(r + w, new_df['t_download'], 0.3, bottom=new_df['t_firstByte'], color='blue')
        ax.legend(loc='center left', bbox_to_anchor=(1, 0.5), fontsize=60)
        st.pyplot(fig)


func = {'IP difference': ip_diff, 'IP difference by service': ip_service,
        'IP difference by location': ip_location, 'Ping difference': ping_diff, 'Ping detailed': ping_detail,
        'Http difference': http_diff, 'Http detailed': http_detail}


def plot_graphs(st, df, graph_box, min_max, hide_ip, service, outliers, sample):
    """
    Distributes the work by the specified visualization type.
    @param st: Streamlit instance
    @param df: Dataframe containing data
    @param graph_box: Selector of the visualization type.
    @param min_max: Flag to show min and max ping values along the average.
    @param hide_ip: Flag to hide rows where the assigned IPs are the same.
    @param service: Service specification
    @param outliers: Flag to remove outliers
    @param sample: Float to sample number of locations per service.
    """
    df = df.dropna(subset=['location', 'service', 'ip', 'ip_trace', 'service_id'])
    if hide_ip:
        df = df.loc[df.ip != df.ip_trace]
    if graph_box in ['IP difference', 'IP difference by service', 'IP difference by location']:
        func[graph_box](st, df)
    else:
        func[graph_box](st, df, min_max, service, outliers, sample)
