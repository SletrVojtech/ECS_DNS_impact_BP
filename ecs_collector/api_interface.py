import requests
import time
import threading
import queue
from urllib.parse import urlparse
from json_parser import *

"""
Global variables for thread management
"""
q = queue.Queue()
thread_lock = threading.Lock()
thread_end = threading.Event()
global_df = (pd.DataFrame(columns=["service", "location", "ip", "ip_trace"])
             .set_index(['service', 'location']))
results_arr = []
ping_col = []


def send_request(data, headers, daemonize: bool):
    """
    Specialized function to send POST request to Globalping API and treat responses and/or exceptions
    Throws RequestException when request fails and tests can't continue  as expected.
    @param data: Data in json format to be sent.
    @param headers: Header optionally consisting of the auth key.
    @param daemonize: Boolean to keep application running even when API hourly limit is reached.
    @return: Returns response retrieved from API, or None when request fails but tests can be continued.
    """
    try:
        response = requests.post("https://api.globalping.io/v1/measurements", json=data, headers=headers)
    except requests.exceptions.Timeout:
        raise requests.exceptions.RequestException("Request timeout-ed, check connection and try again.")
    except requests.exceptions.ConnectionError:
        raise requests.exceptions.RequestException("Request failed, connection error raised,"
                                                   " check connection and try again.")
    except Exception:
        raise requests.exceptions.RequestException("Request failed, check connection and try again.")

    if response.status_code == 202:
        return response.json()
    if response.status_code == 400:
        error_print("Bad Request: " + str(response.json()['error']['params']) + ' when these data were sent: ' +
                    str(data))
        return None
    if response.status_code == 401:
        raise requests.exceptions.RequestException("Incorrect key.")
    if response.status_code == 422:
        error_print("No suitable probes were found for: " + str(data['locations'])
                    + " when targeting: " + data['target'])
        return None
    if response.status_code == 429:
        till_reset = int(response.headers['X-RateLimit-Reset'])
        if daemonize:
            print("Hourly limit depleted, going to sleep for: " + str(till_reset) + " seconds")
            time.sleep(till_reset)
            return send_request(data, headers, daemonize)
        else:
            raise requests.exceptions.RequestException("Globalping API Limit Exceeded, wait " + str(till_reset) +
                                                       " seconds and try again or run the tests with -d flag."
                                                       " If you have valid authentication key for Globalping"
                                                       " API and sufficient credits, use parameter -k.")
    raise requests.exceptions.RequestException("Request returned unknown status code: " + str(response.status_code))


def get_response(response=dict, response_id=""):
    """
    Specialized function to retrieve measurement data and treat possible response codes and/or exceptions.
    When data aren't ready, sleeps for 0.5s as recommended in Globalping API documentation.
    Throws RequestException when request fails and tests can't continue  as expected.
    @param response: To retrieve measurement ID from.
    @param response_id: To request the measurement data.
    @return: Returns retrieved response or None, if retrieval failed.
    """
    response_id = response['id'] if response_id == "" else response_id
    while True:
        try:
            response = requests.get(url="https://api.globalping.io/v1/measurements/" + response_id)
        except requests.exceptions.Timeout:
            raise requests.exceptions.RequestException("Request timeout-ed, check connection and try again.")
        except requests.exceptions.ConnectionError:
            raise requests.exceptions.RequestException("Connection error.")
        except Exception:
            raise requests.exceptions.RequestException("Request failed, check connection and try again.")
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise requests.exceptions.RequestException(
                "Request returned unknown status code: " + str(response.status_code))
        if response.json()['status'] == 'in-progress':
            time.sleep(0.5)
        elif response.json()['status'] == 'finished':
            return response.json()
        else:
            return None


def worker_addresses(measurement_id, resolver, location_enum, headers, daemonize: bool):
    """
    Retrieves IP addresses assigned by DNS from standard and traced query.
    Runs for each service placed in the queue.
    @param measurement_id: ID of a pre-run test to ensure the same probes are used for all tests.
    @param resolver: Substitute DNS resolver to be used instead of default one.
    @param location_enum: Enumerator of locations.
    @param headers: Headers with optional auth key.
    @param daemonize: Flag to continue measurements even when API limits are reached.
    @return:
    """
    global global_df, thread_end, thread_lock, q
    while not thread_end.is_set():
        tup = q.get()
        if tup is None:
            q.task_done()
            return
        service, index = tup
        try:

            """
            Request DNS with/without trace flag.
            """
            response = send_request(data_dns(service["ServiceURL"], resolver=resolver, loc_from_id=measurement_id),
                                    headers, daemonize)

            response_trace = send_request(data_dns(service["ServiceURL"], resolver=resolver, trace=True,
                                                   loc_from_id=measurement_id), headers, daemonize)
        except requests.exceptions.RequestException as e:
            thread_end.set()
            error_print("DNS request [" + service["ServiceName"] + "] failed: " + str(e))
            return
        if response is None or response_trace is None or 'id' not in response or 'id' not in response_trace:
            error_print(service["ServiceName"] + ' DNS query failed and got skipped.')
            q.task_done()
            continue
        try:
            """
            Retrieve responses from the DNS queries.
            """
            response = get_response(response)
            response_trace = get_response(response_trace)
        except requests.exceptions.RequestException as e:
            thread_end.set()
            error_print("DNS request [" + service["ServiceName"] + "] failed: " + str(e))
            return
        if response is None or response_trace is None or 'results' not in response or 'results' not in response_trace:
            error_print(service["ServiceName"] + ' DNS query failed and got skipped.')
            q.task_done()
            continue
        """
        When IP collection is successful, acquire global dataframe and write the results.
        """
        thread_lock.acquire()
        global_df = pd.concat([global_df, parse_dns_response(response,
                                                             response_trace,
                                                             location_enum,
                                                             service)], ignore_index=False, sort=False)
        thread_lock.release()
        q.task_done()


def worker_test(location_enum: sim.StringIntMap):
    """
    Threaded worker to collect measurement data for each [service,location] separately when http or ping test is run.
    Worker receives data from queue [service, location, test_type, request_id] + if trace query returned different IP,
    additional request ID is present.
    @param location_enum: Object mapping addresses to integers
    """
    global results_arr
    local_results = []
    while not thread_end.is_set():
        param_arr = q.get()
        if param_arr is None:
            thread_lock.acquire()
            results_arr.extend(local_results)
            thread_lock.release()
            q.task_done()
            return
        try:
            response = get_response(response_id=param_arr[3])
        except requests.exceptions.RequestException as e:
            thread_end.set()
            error_print("Test request failed on [" + param_arr[0] + ", " +
                        str(location_enum.detail(param_arr[1])) + "]: " + str(e))
            return

        if response is None or 'results' not in response or len(response['results']) == 0:
            error_print("No response for measurement id " + str(param_arr[3]) + "was returned. [" + param_arr[0]
                        + ", " + str(location_enum.detail(param_arr[1])) + "] is skipped")
            q.task_done()
            continue
        row = response['results'][0]
        if len(param_arr) == 5:
            """
            DNS trace query returned different IP - another measurement is run.
            Otherwise the results get copied from the non-trace query.
            """
            try:
                tmp_results = get_response(response_id=param_arr[4])
            except requests.exceptions.RequestException as e:
                thread_end.set()
                error_print("Test request failed on [" + param_arr[0] + ", " +
                            str(location_enum.detail(param_arr[1])) + "]: " + str(e))
                return
            if response is None or 'results' not in response or len(response['results']) == 0:
                error_print("No response for measurement id " + str(param_arr[4]) + "was returned. [" + param_arr[0]
                            + ", " + str(location_enum.detail(param_arr[1])) + "] is skipped")
                q.task_done()
                continue
            tmp_row = tmp_results['results'][0]

        else:
            tmp_row = row

        if 'result' not in row or 'result' not in tmp_row:
            error_print("Wrong response for measurement id " + str(param_arr[3]) + "was returned. [" + param_arr[0]
                        + ", " + str(location_enum.detail(param_arr[1])) + "] is skipped")
            q.task_done()
            continue
        """
        Data get parsed from json format by the type and are loaded to a global list of results.
        """
        if (param_arr[2] == 0 and all(l in row['result'] for l in ['timings', 'stats']) and
                all(i in tmp_row['result'] for i in ['timings', 'stats'])):
            tmp = results_ping(param_arr[0], param_arr[1], row['result']['timings'], tmp_row['result']['timings'],
                               row['result']['stats'], tmp_row['result']['stats'])
        elif param_arr[2] == 1 and 'timings' in row['result'] and 'timings' in tmp_row['result']:
            tmp = results_http(param_arr[0], param_arr[1], row['result']['timings'], tmp_row['result']['timings'])
        else:
            error_print("Measurement failed. [" + param_arr[0] + ", " +
                        str(location_enum.detail(param_arr[1])) + "] is skipped")
            q.task_done()
            continue
        local_results.append(tmp)
        q.task_done()


def warmup_worker():
    """
    Waits for the completion of the warmup http tests.
    """
    while not thread_end.is_set():
        row = q.get()
        if row is None:
            q.task_done()
            return
        try:
            get_response(response_id=row[3])
            if len(row) == 5:
                get_response(response_id=row[4])
            q.task_done()
        except requests.exceptions.RequestException as e:
            thread_end.set()
            print(str(e) + "\nDuring cache warmup.")
            return


def collect_service_addresses(service_df: pd.DataFrame, location_df: pd.DataFrame,
                              thread_limit: int, headers, daemonize, loc_id="", resolver=""):
    """
    Collects IPs assigned by DNS with/without trace flag. Distributes work between worker threads.
    Throws Exception when no locations couldn't be used or the API connection fails.
    @param service_df: Dataframe with service URLs and other information.
    @param location_df: Dataframe with location specifications.
    @param thread_limit: Number of threads to be used.
    @param headers: Header with optional auth key.
    @param daemonize: Flag to continue measurements even when API limits are reached.
    @param loc_id: ID of previous measurement pointing to probes which will be reused.
    @param resolver: Substitute DNS resolver to be used instead of default one.
    @return: Returns dataframe of services and IPs assigned to them in given locations and the location enumerator.
    """
    global global_df, thread_end, ping_col
    """
    Collect probes that will be used in the tests from entered locations with static verified target.
    """
    response = send_request(data_dns('cdn.jsdelivr.net', location_df, loc_from_id=loc_id), headers, daemonize)
    if response is None or 'id' not in response:
        raise Exception("Could not get valid DNS response for given locations, check specified locations.")
    response_id = response['id']
    response = get_response(response)
    if response is None or 'results' not in response:
        raise Exception("Could not get valid DNS response for given locations, check specified locations.")
    location_enum = store_locations(response)
    print("Measurement ID addressing used locations, that can be used for upcoming tests: " + response_id)
    for l in "p", "t_p":
        for i in range(0, 16):
            ping_col.append(l + str(i))
    ping_col.extend(['avg', 'max', 'min', 't_avg', 't_max', 't_min', 'med', 't_med'])
    """
    Launches worker threads and enqueues the services
    """
    threads = []
    for i in range(thread_limit):
        t = threading.Thread(target=worker_addresses,
                             args=(response_id, resolver, location_enum, headers, daemonize), daemon=True)
        t.start()
        threads.append(t)
    name_dict = {}
    for index, service in service_df.iterrows():
        name_dict[service['ServiceName']] = index
        if not thread_end.is_set():
            q.put((service, index))
    for i in range(thread_limit):
        if not thread_end.is_set():
            q.put(None)
    for t in threads:
        t.join()
    if thread_end.is_set():
        raise Exception("Application stopped due to a exception in one of its worker threads.")
    global_df.reset_index(inplace=True)
    global_df['service_id'] = global_df['service'].apply(lambda x: name_dict[x])
    global_df.set_index(['service', 'location'], inplace=True)
    return global_df, location_enum


def collect_ping(location_enum, thread_limit: int, headers, daemonize):
    """
    Creates ping measurements for every [service, location] and hands over the measurement ID to its worker threads.
    Throws Exception when worker threads fail.
    @param location_enum: Location enumerator
    @param thread_limit: Number of threads to be used.
    @param headers: Header with optional auth key.
    @param daemonize: Flag to continue measurements even when API limits are reached.
    @return: Returns dataframe with all the collected data
    """
    global global_df, q, results_arr, thread_end, ping_col
    results_arr = []
    threads = []
    for i in range(thread_limit):
        t = threading.Thread(target=worker_test, args=[location_enum], daemon=True)
        t.start()
        threads.append(t)
    for index, row in global_df.iterrows():
        try:
            """
            Queries the API for measurement and treats possible exceptions.
            """
            post_response = send_request(data_ping(row['ip'], index[1], location_enum), headers, daemonize)
        except requests.exceptions.RequestException as e:
            thread_end.set()
            error_print("Ping request failed on [" + index[0] + ", " +
                        str(location_enum.detail(index[1])) + "]: " + str(e))
            raise Exception("Application stopped.")
        if post_response is None or 'id' not in post_response:
            error_print("Ping test skipped for: " + index[0])
            continue
        response_id = post_response['id']
        param_arr = [index[0], index[1], 0, response_id]
        if row['ip'] != row['ip_trace']:
            """
            Creates second query, if the assigned IPs differ.
            """
            try:
                post_trace_response = send_request(data_ping(row['ip_trace'], loc_id=response_id), headers, daemonize)
            except requests.exceptions.RequestException as e:
                thread_end.set()
                error_print("Ping request failed on [" + index[0] + ", " +
                            str(location_enum.detail(index[1])) + "]: " + str(e))
                raise Exception("Application stopped.")
            if post_trace_response is None or 'id' not in post_trace_response:
                error_print("Ping test skipped for: " + index[0])
                continue
            trace_response_id = post_trace_response['id']
            param_arr.append(trace_response_id)
        q.put(param_arr)
    """
    Waits for workers to retrieve and parse all results.
    """
    for i in range(thread_limit):
        q.put(None)
    for t in threads:
        t.join()
    if thread_end.is_set():
        raise Exception("Application stopped due to a exception in one of its worker threads.")
    col = ['service', 'location']
    col.extend(ping_col)
    df2 = pd.DataFrame(results_arr, columns=col)
    df2.index.names = ['num']
    df2.set_index(['service', 'location'], inplace=True)
    global_df = global_df.join(df2)
    return global_df


def fill_http_q(location_enum: sim.StringIntMap, services: pd.DataFrame, headers, daemonize):
    """
    Creates http measurements and places them into the queue for workers.
    Throws Exception when measurement creation fails and consistency can't be ensured.
    @param location_enum: Location enumerator
    @param services: Dataframe with service information
    @param headers: Header with optional auth key.
    @param daemonize: Flag to continue measurements even when API limits are reached.
    """
    global q, thread_end, global_df
    for index, row in global_df.iterrows():
        """
        Parses download URL into parts.
        """
        parsed_url = urlparse(services.loc[services['ServiceName'] == index[0]]['DownloadPath'].item())
        try:
            """
            Queries the API for measurement and treats possible exceptions.
            """
            post_response = send_request(data_http(row['ip'], parsed_url, location=index[1],
                                                   location_enum=location_enum), headers, daemonize)
        except requests.exceptions.RequestException as e:
            thread_end.set()
            error_print("Http request failed on [" + index[0] + ", " +
                        str(location_enum.detail(index[1])) + "]: " + str(e))
            raise Exception("Application stopped.")
        if post_response is None or 'id' not in post_response:
            error_print("Http test skipped for: " + index[0])
            continue
        response_id = post_response['id']
        param_arr = [index[0], index[1], 1, response_id]
        if row['ip'] != row['ip_trace']:
            """
            Creates second query, if the assigned IPs differ.
            """
            try:
                post_trace_response = send_request(data_http(row['ip'], parsed_url, response_id), headers, daemonize)
            except requests.exceptions.RequestException as e:
                thread_end.set()
                error_print("Http request failed on [" + index[0] + ", " +
                            str(location_enum.detail(index[1])) + "]: " + str(e))
                raise Exception("Application stopped.")
            if post_trace_response is None or 'id' not in post_trace_response:
                error_print("Http test skipped for: " + index[0])
                continue
            trace_response_id = post_trace_response['id']
            param_arr.append(trace_response_id)
        q.put(param_arr)


def collect_http(location_enum: sim.StringIntMap, services: pd.DataFrame, thread_limit: int, headers, daemonize):
    """
    Creates worker threads and delegates the http measurements to them.
    Throws Exception when worker threads fail.
    @param location_enum: Location enumerator
    @param services: Dataframe with service information
    @param thread_limit: Number of threads to be used.
    @param headers: Header with optional auth key.
    @param daemonize: Flag to continue measurements even when API limits are reached.
    @return: Returns a dataframe with all the collected data
    """
    global global_df, q, results_arr
    results_arr = []
    threads = []
    for i in range(thread_limit):
        t = threading.Thread(target=worker_test, args=[location_enum], daemon=True)
        t.start()
        threads.append(t)

    fill_http_q(location_enum, services, headers, daemonize)
    """
    Waits for workers to retrieve and parse all results.
    """
    for i in range(thread_limit):
        q.put(None)
    for t in threads:
        t.join()
    if thread_end.is_set():
        raise Exception("Application stopped due to a exception in one of its worker threads.")

    df2 = pd.DataFrame(results_arr, columns=['service', 'location', 'total', 'download', 'firstByte',
                                             't_total', 't_download', 't_firstByte'])
    df2.index.names = ['num']
    df2.set_index(['service', 'location'], inplace=True)
    global_df = global_df.join(df2)
    return global_df


def cache_warmup(location_enum: sim.StringIntMap, services: pd.DataFrame, thread_limit, headers, daemonize, rounds):
    """
    Handles set number of cache warmup rounds to prepare for http measurements.
    @param location_enum: Location enumerator
    @param services: Dataframe with service information
    @param thread_limit: Number of threads to be used.
    @param headers: Header with optional auth key.
    @param daemonize: Flag to continue measurements even when API limits are reached.
    @param rounds: Number of rounds of warmup to be run.
    """
    global global_df, q, thread_end, results_arr
    results_arr = []
    threads = []
    if rounds == 0:
        return
    print("Entering cache warmup, warnings muted.")
    for i in range(thread_limit):
        t = threading.Thread(target=warmup_worker, daemon=True)
        t.start()
        threads.append(t)
    for i in range(rounds):
        fill_http_q(location_enum, services, headers, daemonize)
    for i in range(thread_limit):
        q.put(None)
    for t in threads:
        t.join()

    if thread_end.is_set():
        raise Exception("Aplicattion stopped due to a exception in one of its worker threads.")


def multiple_files(file_list):
    """
    Duplicates resolved services for every file, to be downloaded from the same server.
    @param file_list: List of string to be appended to the DownloadURL
    """
    global global_df, ping_col
    g = global_df.copy().reset_index()
    if 'avg' in g.columns.tolist():
        col = ['service', 'location', 'ip', 'ip_trace', 'service_id']
        col.extend(ping_col)
        df = pd.DataFrame(columns=col)
    else:
        df = pd.DataFrame(columns=['service', 'location', 'ip', 'ip_trace', 'service_id'])

    first = True
    for l in file_list:
        df = df.append(g.assign(service=g.service + l, file=l))
        if first:
            first = False
            g.drop(columns=ping_col, inplace=True, errors='ignore')
    global_df = df.set_index(['service', 'location'])
