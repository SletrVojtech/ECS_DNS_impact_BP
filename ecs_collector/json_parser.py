import pandas as pd
import string_int_map as sim
import sys

"""
Global variable to suppress error messages when -m flag is set.
"""
suppress_errors = False


def error_print(message):
    """
    Prints out the error message only when allowed.
    """
    global suppress_errors
    if not suppress_errors:
        print(message, file=sys.stderr)


def set_error_level(mute):
    """
    Function called at the beginning to set the global variable.
    """
    global suppress_errors
    suppress_errors = mute


def data_dns(target, locations_df=pd.DataFrame(), loc_from_id="", resolver="", trace=False):
    """
    Constructs json data for dns query. Differentiates between multiple locations that fit under 200 tests per location
    and one location with up to 500 tests.
    @param target: Targeted service URL.
    @param locations_df: Dataframe of location specification.
    @param loc_from_id: Optional argument when locations are set by previous measurement.
    @param resolver: Substitute resolver instead of the default one.
    @param trace: If the DNS query should be run in a trace mode.
    @return:
    """
    data = {
        "type": "dns",
        "target": target
    }
    if loc_from_id != "":
        data["locations"] = loc_from_id
    else:
        location_list = []
        for index, row in locations_df.iterrows():
            if row['Count'] > 200:
                location_list.append({"magic": row['Location']})
                data['limit'] = row['Count']
                break
            location_list.append({"magic": row['Location'], "limit": row['Count']})
        data["locations"] = location_list
    options = {"trace": trace}
    if resolver != "":
        options["resolver"] = resolver
    data["measurementOptions"] = options
    return data


def store_locations(response):
    """
    Stores location in their string version and maps them to an integer.
    @param response: Results of the DNS query.
    @return:
    """
    location_map = sim.StringIntMap()
    for row in response['results']:
        if 'probe' in row and all(l in row['probe'] for l in ['country', 'city', 'asn']):
            location_map.string(row["probe"]["country"], row["probe"]["city"], row["probe"]["asn"])
    return location_map


def parse_dns_response(response, response_trace, location_enum: sim.StringIntMap, service):
    """
    Parses responses from DNS queries both with/without trace option and assigns them to the [service, location]
    @param response: Results from the DNS query.
    @param response_trace: Results from the DNS trace query.
    @param location_enum: Location enumerator.
    @param service: Name of the service.
    @return: Returns dataframe with appended locations for given service.
    """
    loc_ip, loc_ip_trace = ({}, {})
    service_url = set()
    service_url.add(service['ServiceURL'] + ".")
    for row in response['results']:
        if ('result' not in row or not all(l in row['result'] for l in ['status', 'answers'])
                or row['result']['status'] != "finished"):
            error_print(service["ServiceName"] + ' DNS query failed in one location and got skipped.')
            continue
        if 'probe' not in row or not all(l in row['probe'] for l in ['country', 'city', 'asn']):
            error_print(service["ServiceName"] + ' DNS query failed in one location and got skipped.')
            continue

        for record in row["result"]["answers"]:
            """
            Tries to find a A record in the response for given service or its CNAME
            """
            if not all(l in record for l in ['name', 'type', 'value']):
                continue

            if record['name'] in service_url and record['type'] == 'A':
                loc_ip[location_enum.string(row["probe"]["country"], row["probe"]["city"], row["probe"]["asn"])] \
                    = record['value']
                break
            if record['name'] in service_url and record['type'] == 'CNAME':
                service_url.add(record['value'])
    for row in response_trace['results']:
        """
        Iterates over the DNS trace results.
        """
        if ('result' not in row or not all(l in row['result'] for l in ['status', 'hops']) or
                row['result']['status'] != "finished"):
            error_print(service["ServiceName"] + ' DNS trace query failed in one location and got skipped.')
            continue
        if len(row['result']['hops']) == 0 or 'answers' not in row['result']['hops'][-1]:
            error_print(service["ServiceName"] + ' DNS trace query failed in one location and got skipped.')
            continue
        if 'probe' not in row or not all(l in row['probe'] for l in ['country', 'city', 'asn']):
            error_print(service["ServiceName"] + ' DNS trace query failed in one location and got skipped.')
            continue
        for record in row['result']['hops'][-1]["answers"]:
            if not all(l in record for l in ['name', 'type', 'value']):
                continue
            if record['name'] in service_url and record['type'] == 'A':
                loc_ip_trace[location_enum.string(row["probe"]["country"], row["probe"]["city"], row["probe"]["asn"])] \
                    = record['value']
                break
    df = pd.DataFrame([loc_ip, loc_ip_trace]).T
    df.rename({0: 'ip', 1: 'ip_trace'}, axis=1, inplace=True)
    df.index.names = ['location']
    df.dropna(inplace=True)
    return pd.concat({service['ServiceName']: df}, names=['service'])


def data_ping(target: str, location: int = 0, location_enum=sim.StringIntMap, loc_id=""):
    data = {
        "type": "ping",
        "target": target
    }
    if loc_id != "":
        data["locations"] = loc_id
    else:
        loc_dict = location_enum.detail(location)
        loc_dict['limit'] = 1
        data["locations"] = [loc_dict]
    data["measurementOptions"] = {'packets': 16}
    return data


def data_http(target: str, parsed_url, loc_id: str = "", location: int = 0, location_enum=sim.StringIntMap()):
    """
    Constructs a json data for a http test. Uses parsed download URL to fill out separate fields.
    """
    data = {
        'type': 'http',
        'target': target,
    }
    if loc_id != "":
        data["locations"] = loc_id
    else:
        loc_dict = location_enum.detail(location)
        loc_dict['limit'] = 1
        data["locations"] = [loc_dict]

    data["measurementOptions"] = {'port': 443}
    if parsed_url.scheme == "http":
        data["measurementOptions"]["protocol"] = parsed_url.scheme
        data["measurementOptions"]['port'] = 80
    elif parsed_url.scheme != "":
        data["measurementOptions"]["protocol"] = parsed_url.scheme

    if parsed_url.port is not None:
        data["measurementOptions"]['port'] = int(parsed_url.port)
    header_dict = {}
    if parsed_url.path != "":
        header_dict["path"] = parsed_url.path
    if parsed_url.query != "":
        header_dict["query"] = parsed_url.query
    header_dict['host'] = parsed_url.netloc
    header_dict['method'] = 'GET'
    data["measurementOptions"]["request"] = header_dict
    return data


def results_ping(name, loc_id, timings, t_timings, stats, t_stats):
    """
    Creates a tuple of metrics collected from ping measurement to be appended to the list of results.
    """
    arr = [name, loc_id]
    lt = len(timings)
    ltt = len(t_timings)

    for i in range(0, 16):
        arr.append(timings[i]['rtt'] if i < lt else None)
    for i in range(0, 16):
        arr.append(t_timings[i]['rtt'] if i < ltt else None)
    arr.extend([stats['avg'], stats['max'], stats['min'], t_stats['avg'], t_stats['max'], t_stats['min']])
    arr.append(arr[2 + lt // 2])
    arr.append(arr[18 + ltt // 2])
    return tuple(arr)


def results_http(name, loc_id, stats, t_stats):
    """
    Creates a tuple of metrics collected from http measurement to be appended to the list of results.
    """
    if (stats['download'] is None or stats['firstByte'] is None
            or t_stats['download'] is None or t_stats['firstByte'] is None):
        return name, loc_id, None, None, None, None, None, None
    return (name, loc_id, stats['download'] + stats['firstByte'], stats['download'], stats['firstByte'],
            t_stats['download'] + t_stats['firstByte'], t_stats['download'], t_stats['firstByte'])
