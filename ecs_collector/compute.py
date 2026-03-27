import pandas as pd
import scipy.stats as stats
import numpy as np


def ip(type_name, df, st, label_y, label_x):
    """
    Function to plot the ratio of the same/different IPs assigned by service or location.
    """
    arr_same, arr_dif, type_arr = ([], [], [])
    for index, tmp_df in df.groupby([type_name]):
        type_arr.append(index)
        arr_same.append(0)
        arr_dif.append(0)
        for i, row in tmp_df.iterrows():
            if row['ip'] == row['ip_trace']:
                arr_same[-1] += 1
            else:
                arr_dif[-1] += 1
    new_df = (pd.DataFrame({type_name: type_arr, 'different assigned IP': arr_dif, 'same assigned IP': arr_same})
              .astype({'different assigned IP': int, 'same assigned IP': int}).sort_values('different assigned IP'))

    st.pyplot(new_df.plot(x=type_name, kind='bar', stacked=True,
                          title='Ratio of different/identical responses by service',
                          ylabel=label_y, xlabel=label_x).figure)


def remove_outliers(df, col1, col2):
    """
    Function to remove outliers from a dataframe using z-score.
    """
    df.loc[:, 'diff'] = df.apply(lambda row: row[col1] - row[col2], axis=1)
    return df[(np.abs(stats.zscore(df['diff'])) < 3)]


def ping_all(df, outliers):
    """
    Function to prepare mean time data for plotting out ping difference.
    """
    arr_min, arr_max, arr_avg, arr_service, arr_id = ([], [], [], [], [])
    not_first = False
    i = 0
    for service, tmp_df in df.groupby(['service']):
        if outliers:
            tmp_df = remove_outliers(tmp_df, 'med', 't_med')
        if not_first:
            if i == 0:
                i = 1
            arr_min[-1] /= i
            arr_max[-1] /= i
            arr_avg[-1] /= i
        else:
            not_first = True
        i = 0
        arr_id.append(tmp_df['service_id'].iloc[0])
        arr_service.append(service)
        arr_min.append(0)
        arr_max.append(0)
        arr_avg.append(0)
        for index, row in tmp_df.iterrows():
            i += 1
            arr_min[-1] += row['min'] - row['t_min']
            arr_max[-1] += row['max'] - row['t_max']
            arr_avg[-1] += row['med'] - row['t_med']
    if not_first:
        if i == 0:
            i = 1
        arr_min[-1] /= i
        arr_max[-1] /= i
        arr_avg[-1] /= i
    return pd.DataFrame({'service': arr_service, 'min': arr_min, 'avg': arr_avg,
                         'max': arr_max, 'id': arr_id}).astype({'min': float, 'avg': float,
                                                                'max': float}).sort_values(by=['id'])


def ping_service(df, outliers, sample):
    """
    Function to prepare ping time data for specific service per each location.
    """
    arr_min, arr_max, arr_avg, arr_service = ([], [], [], [])
    if outliers:
        df = remove_outliers(df, 'med', 't_med')
    if df.empty:
        return None
    else:
        for index, row in df.iterrows():
            arr_min.append(row['min'] - row['t_min'])
            arr_max.append(row['max'] - row['t_max'])
            arr_avg.append(row['med'] - row['t_med'])
            arr_service.append(row['location'])
        return (pd.DataFrame({'location': arr_service, 'min': arr_min, 'avg': arr_avg,
                              'max': arr_max}).astype({'min': float, 'avg': float, 'max': float})
                .sample(frac=sample / 100))


def ping_detail_all(df, outliers):
    """
    Function to prepare mean time data for ping per service.
    """
    arr_avg, trace_avg, arr_service, arr_id = ([], [], [], [])
    not_first = False
    i = 0
    for service, tmp_df in df.groupby(['service']):
        if outliers:
            tmp_df = remove_outliers(tmp_df, 'med', 't_med')
        if not_first:
            if i == 0:
                i = 1
            trace_avg[-1] /= i
            arr_avg[-1] /= i
        else:
            not_first = True
        i = 0
        arr_id.append(tmp_df['service_id'].iloc[0])
        arr_service.append(service)
        trace_avg.append(0)
        arr_avg.append(0)
        for index, row in tmp_df.iterrows():
            i += 1
            trace_avg[-1] += row['t_med']
            arr_avg[-1] += row['med']
    if not_first:
        if i == 0:
            i = 1
        trace_avg[-1] /= i
        arr_avg[-1] /= i
    return pd.DataFrame({'service': arr_service, 't_avg': trace_avg,
                         'avg': arr_avg, 'id': arr_id}).astype({'t_avg': float, 'avg': float}).sort_values(by=['id'])


def http_all(df, outliers):
    """
    Function to prepare mean time data for plotting out total http time difference.
    """
    arr_total, arr_service, arr_id = ([], [], [])
    not_first = False
    i = 0
    for service, tmp_df in df.groupby(['service']):
        if outliers:
            tmp_df = remove_outliers(tmp_df, 'total', 't_total')
        if not_first:
            if i == 0:
                i = 1
            arr_total[-1] /= i
        else:
            not_first = True
        i = 0
        arr_service.append(service)
        arr_id.append(tmp_df['service_id'].iloc[0])
        arr_total.append(0)
        for index, row in tmp_df.iterrows():
            i += 1
            arr_total[-1] += row['total'] - row['t_total']
    if not_first:
        if i == 0:
            i = 1
        arr_total[-1] /= i
    return (pd.DataFrame({'service': arr_service, 'total': arr_total, 'id': arr_id})
            .astype({'total': float}).sort_values(by='id'))


def http_service(df, outliers, sample):
    """
    Function to prepare total http time data for specified service per each location.
    """
    arr_total, arr_service = ([], [])
    if outliers:
        df = remove_outliers(df, 'total', 't_total')
    if df.empty:
        return None
    else:
        for index, row in df.iterrows():
            arr_total.append(row['total'] - row['t_total'])
            arr_service.append(row['location'])
        return (pd.DataFrame({'location': arr_service, 'total': arr_total})
                .astype({'total': float})
                .sample(frac=sample / 100, random_state=1))


def http_service_detail(df, outliers):
    """
    Function to prepare stacked http time data.
    """
    service_dict = {}
    prev_service = ""
    i = 0
    for service, tmp_df in df.groupby(['service']):
        service_id = tmp_df['service_id'].iloc[0]
        if outliers:
            tmp_df = remove_outliers(tmp_df, 'total', 't_total')
        if prev_service != "":
            if i == 0:
                i = 1
            for key in service_dict[prev_service].keys():
                if key != 'id':
                    service_dict[prev_service][key] /= i
        prev_service = service
        i = 0
        service_dict[service] = {'download': 0, 'firstByte': 0, 't_download': 0, 't_firstByte': 0, 'id': service_id}
        for index, row in tmp_df.iterrows():
            i += 1
            service_dict[service]['download'] += row['download']
            service_dict[service]['firstByte'] += row['firstByte']
            service_dict[service]['t_download'] += row['t_download']
            service_dict[service]['t_firstByte'] += row['t_firstByte']
    if prev_service != "":
        if i == 0:
            i = 1
        for key in service_dict[prev_service].keys():
            if key != 'id':
                service_dict[prev_service][key] /= i
    return pd.DataFrame(service_dict).T.reset_index().rename(columns={'index': 'service'}).sort_values(by=['id'])
