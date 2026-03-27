from file_manager import *


def service_add(args):
    """
    Adds line to an internal service set.
    @param args: Requires args.serviceURL. Options args.name and args.downloadURL can be generated.
    """
    line = ""
    if args.name is None:
        line += args.serviceURL + ","
        line *= 2
    else:
        line += args.name + "," + args.serviceURL + ","
    if args.downloadURL is None:
        line += args.serviceURL
    else:
        line += args.downloadURL
    append_file(args.serviceset, line)


def service_del(args):
    """
    Deletes entire file or specified service from a file by its name.
    @param args: Uses parsed arguments args.serviceset to specify file and optional args.service to delete lines.
    """
    if args.service is None:
        delete_file(args.serviceset)
    else:
        delete_line(args.serviceset, "ServiceName", args.service)


def service_load(args):
    """
    Prints out an existing service set or copies services from another file.
    @param args: Uses parsed arguments args.serviceset to specify the destination file and mutually exclusive options
    args.copy - from existing service set or args.path -- from external csv file.
    """
    if args.path is None and args.copy is None:
        print_file(args.serviceset, ['ServiceName', 'ServiceURL', 'DownloadPath'])
    else:
        address = args.path if args.path else local_addr(args.copy)
        copy_file(address, ['ServiceName', 'ServiceURL', 'DownloadPath'], args.serviceset)


def service_list(args):
    """
    Prints out all stored service sets.
    """
    list_all("service_sets/")


def service_init(main_parser):
    """
    Composes the subcommands to manage service sets.
    @param main_parser: Receives main parser to which the subcommand is attached.
    """
    service_parser = main_parser.add_parser("service", help='Manage the service sets for which the test should be run.')
    """
    Location management is split into 4 subcommands: add, delete, load, list
    """
    service_subparser = service_parser.add_subparsers(title='Service subcommands', required=True)
    """
    Addition to internal service set, with optional service name and download path for http test.
    """
    add_service_parser = service_subparser.add_parser("add", help="Add a new service")
    add_service_parser.set_defaults(func=service_add)
    add_service_parser.add_argument("serviceURL", help="The URL of the service")
    add_service_parser.add_argument("-n", "--name", help="The optional name of the service")
    add_service_parser.add_argument("-d", "--DownloadPath", help="The optional path to test download metrics")
    add_service_parser.add_argument("serviceset", help="The name of the service set")
    """
    Deletion of a service set or a line from existing service set specified by service name.
    """
    del_service_parser = service_subparser.add_parser("del", help="Delete a service set")
    del_service_parser.set_defaults(func=service_del)
    del_service_parser.add_argument("-s", "--service", help="Delete only the specified service")
    del_service_parser.add_argument("serviceset", help="The name of the service set")
    """
    Load subcommand prints out a existing service set or copies services from another existing file.
    """
    load_service_parser = service_subparser.add_parser("load", help="Load an existing service set")
    load_service_parser.set_defaults(func=service_load)
    group_load_parser = load_service_parser.add_mutually_exclusive_group(required=False)
    group_load_parser.add_argument("-p", "--path", help="Import service set from a CSV file consisting of columns"
                                                        " named \"ServiceName\",\"ServiceURL\",\"DownloadPath\"",
                                   type=pathlib.Path)
    group_load_parser.add_argument("-c", "--copy", help="Copy from another service set")
    load_service_parser.add_argument("serviceset", help="The name of the service set")
    """
    Lists all stored service sets.
    """
    list_service_parser = service_subparser.add_parser("list", help="List service sets")
    list_service_parser.set_defaults(func=service_list)
