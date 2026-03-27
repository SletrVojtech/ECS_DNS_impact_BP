from file_manager import *
from api_interface import *
from streamlit.web import cli as stcli


def load_locations(args):
    """
    Load locations from internal location set / external CSV / replaces it with ID of previous measurement
    @param args: Uses args.locationset and by additional flags args.id and args.locationImport distinguishes the type.
    @return: Returns dataframe with loaded locations except when ID is provided. Returns None if it failed.
    """
    if args.id:
        return pd.DataFrame()
    address = args.locationset if args.locationImport else local_addr(args.locationset, True)
    pd_locations = load_dataframe(address, ['Location', 'Count'])
    if pd_locations is None:
        return None
    try:
        pd_locations = pd_locations.astype(dtype={'Count': int})
    except ValueError:
        print("Incorrect values in Count column.", file=sys.stderr)
        return None

    pd_locations.dropna(subset=['Location'], inplace=True)
    pd_locations.fillna({'Count': 1}, inplace=True)
    if pd_locations[(pd_locations['Count'] < 1) | (pd_locations['Count'] > 500)].shape[0] > 0:
        print("Amount of locations has to be in the range of <1,200> or single location up to 500.",
              file=sys.stderr)
        return None
    if pd_locations['Count'].sum() > 500:
        print("Total number of locations exceeds 500!", file=sys.stderr)
        return None
    if pd_locations.shape[0] > 1 and pd_locations.loc[pd_locations['Count'] > 200].shape[0] > 0:
        print("To run up to 500 tests from a single location, don't include any other locations.", file=sys.stderr)
        return None
    if pd_locations.empty:
        print("No locations loaded.", file=sys.stderr)
        return None
    return pd_locations


def load_services(args):
    """
    Loads services from internal service set / external CSV and removes non-unique service names.
    Fills in missing download URLs.
    @return Returns dataframe with services or None if loading failed.
    """
    address = args.serviceset if args.serviceImport else local_addr(args.serviceset)
    if 'http' in args.testtype:
        pd_services = load_dataframe(address, ['ServiceName', 'ServiceURL', 'DownloadPath'])
        pd_services.dropna(subset=["ServiceURL"], inplace=True)

        pd_services.loc[pd_services.DownloadPath.isnull(), 'DownloadPath'] = ("htpps://" +
                                                                              pd_services.ServiceURL + "/")
    else:
        pd_services = load_dataframe(address, ['ServiceName', 'ServiceURL'])
        pd_services.dropna(subset=["ServiceURL"], inplace=True)

    pd_services.loc[pd_services.ServiceName.isnull(), 'ServiceName'] = pd_services.ServiceURL

    tmp = pd_services.size
    pd_services.drop_duplicates(subset='ServiceName', inplace=True)
    if tmp != pd_services.size:
        error_print("Service names are not unique, duplicates got deleted!")

    return pd_services


def run(args):
    """
    Loads services and location where the test should be performed from. Then launches the tests and exports them.
    """
    set_error_level(args.mute)

    pd_locations = load_locations(args)
    if pd_locations is None:
        return

    pd_services = load_services(args)
    if pd_services is None:
        return

    location_enum = sim.StringIntMap()
    headers = {}
    if args.key is not None:
        headers['Authorization'] = 'Bearer ' + args.key

    """
    Firstly collects the IP addresses from DNS and then launches requested tests.
    """
    try:
        if args.id:
            results, location_enum = collect_service_addresses(pd_services, pd_locations,
                                                               args.threads, headers, args.daemonize, args.locationset)
        else:
            results, location_enum = collect_service_addresses(pd_services, pd_locations,
                                                               args.threads, headers, args.daemonize)
        if 'ping' in args.testtype:
            print("Starting ping test.")
            results = collect_ping(location_enum, args.threads, headers, args.daemonize)
        if 'http' in args.testtype:
            if args.files is not None and args.files:
                df = pd.DataFrame(columns=['ServiceName', 'ServiceURL', 'DownloadPath'])
                for l in args.files:
                    df = df.append(pd_services.assign(ServiceName=pd_services.ServiceName + l,
                                                      DownloadPath=pd_services.DownloadPath + l))
                pd_services = df
                multiple_files(args.files)
            set_error_level(True)
            cache_warmup(location_enum, pd_services, args.threads, headers, args.daemonize, args.cache)
            set_error_level(args.mute)
            print("Starting http test.")
            results = collect_http(location_enum, pd_services, args.threads, headers, args.daemonize)
    except requests.exceptions.RequestException as e:
        print(e, file=sys.stderr)
        return
    except Exception as e:
        print(e, file=sys.stderr)
        return
    """
    Enumerates locations from integers to string format "Country,City,ASN" and prints results out / exports them
    """
    results.reset_index(inplace=True)
    results.sort_values(['service_id', 'service', 'location'], inplace=True)
    results['location'] = results['location'].apply(lambda x: location_enum.print(x))
    if args.export is None:
        print(results)
    else:
        write_csv(args.export, results, False)
    """
    If visualization flag is set, stores the collected data and relaunches the app through Streamlit.
    """
    if args.visualize:
        if data_for_visualization(results):
            print("To stop the web application, use Ctrl+C or click the Close button on page.")
            sys.argv = ["streamlit", "run", pathlib.Path(__file__).parent.absolute().__str__() + "/visualizer.py"]
            sys.exit(stcli.main())
        else:
            print("Couldn't store data for visualization")


def run_init(main_parser):
    """
    Main subcommand to run tests.
    @param main_parser: Receives main parser to which the subcommand is attached.
    """
    run_parser = main_parser.add_parser("run", help='Run the tests.')
    run_parser.set_defaults(func=run)
    """
    Specify locations where to run the tests from. By default searches a internal location set.
    Can be substituted by a id of a previous measurement or external csv file.
    """
    group_run_parser = run_parser.add_mutually_exclusive_group(required=False)
    group_run_parser.add_argument('-i', '--id', help='Enter id of previous measurement instead of locationset',
                                  action='store_true')
    group_run_parser.add_argument("-l", "--locationImport",
                                  help='Import location set from CSV file consisting of columns '
                                       'named "Location","Count"', action='store_true')

    run_parser.add_argument("-r", "--resolver", help='Resolver address')
    run_parser.add_argument("-c", "--cache", help='Amount of rounds of cache warmup before http test is counted.',
                            type=int, default=0, choices=range(0, 9), metavar='[0-8]')
    run_parser.add_argument("-e", "--export", help='Export the results into a CSV file', type=pathlib.Path)
    """
    Even though the number of threads can look big, most of the time is spent passively waiting for API 
    to generate the response. Because of that, it is recommended to run at least 64 threads.
    """
    run_parser.add_argument("-t", "--threads", help='Number of threads to be used, default=16',
                            type=int, default=16, choices=range(1, 1025), metavar='[1-1024]')
    """
    Globalping API is free to use, but has hourly limits in place. To overcome this, the application can be daemonized
    and wait out the limits or key can be inserted. 
    When limit is reached, credits start to be consumed from the account.
    """
    run_parser.add_argument("-k", "--key", help="Use key to unlock Globalping API limits.")
    run_parser.add_argument("-d", "--daemonize", action='store_true', help="Don't exit the script when Globalping API "
                                                                           "limit is reached and wait till its reset. "
                                                                           "The limits reset hourly.")

    run_parser.add_argument("-m", "--mute", action='store_true', help='Supress warnings for skipped tests')
    run_parser.add_argument("-v", "--visualize", action='store_true', help="Visualize the results using Streamlit")
    run_parser.add_argument('testtype', nargs='+', choices=['ping', 'http'], help='Choose what tests to run.')

    run_parser.add_argument("locationset", help="Location set name, path to CSV file when -l flag is used "
                                                "or id of previous measurement when -i flag is used ")
    run_parser.add_argument("-s", "--serviceImport", help='Import service set from CSV file consisting of columns ' +
                                                          'named "ServiceName","ServiceURL", "DownloadPath". ' +
                                                          'DownloadPath is  not required for ping test',
                            action='store_true')
    run_parser.add_argument("serviceset", help="Service set name or path to CSV file when -s flag is used")

    run_parser.add_argument("-f", "--files", nargs="*", help="List of names to be appended to the DownloadPath"
                                                             " for testing of multiple files at once.")
