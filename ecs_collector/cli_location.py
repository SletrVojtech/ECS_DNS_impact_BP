from file_manager import *


def location_add(args):
    """
    Adds line to an internal location set.
    @param args: Uses parsed arguments args.location and args.count (default=1)
    """
    append_file(args.locationset, "\"" + args.location + "\"," + str(args.count), True)


def location_del(args):
    """
    Deletes entire file or specified location from a file.
    @param args: Uses parsed arguments args.locationset to specify file and optional args.location to delete lines.
    """
    if args.location is None:
        delete_file(args.locationset, True)
    else:
        delete_line(args.locationset, "Location", args.location, True)


def location_load(args):
    """
    Prints out an existing location set or copies locations from another file.
    @param args: Uses parsed arguments args.locationset to specify the destination file and mutually exclusive options
    args.copy - from existing location set or args.path -- from external csv file.
    """
    if args.path is None and args.copy is None:
        print_file(args.locationset, ["Location", "Count"], True)
    else:
        address = args.path if args.path else local_addr(args.copy, True)
        copy_file(address, ["Location", "Count"], args.locationset, True)


def location_list(args):
    """
    Prints out all stored location sets.
    """
    list_all("location_sets/")


def location_init(main_parser):
    """
    Composes the subcommands to manage location sets.
    @param main_parser: Receives main parser to which the subcommand is attached.
    """
    location_parser = main_parser.add_parser("location",
                                             help='Manage the location sets from where the test should be run')
    """
    Location management is split into 4 subcommands: add, delete, load, list
    """
    location_subparser = location_parser.add_subparsers(title='Location subcommands', required=True)
    """
    Addition to internal location set, with optional amount of probes requested for the location.
    """
    add_location_parser = location_subparser.add_parser("add", help="Add a new location")
    add_location_parser.set_defaults(func=location_add)
    add_location_parser.add_argument("location", help="Location specification")
    add_location_parser.add_argument("-c", "--count", help="The number of probes to be run from given location",
                                     type=int, default=1)
    add_location_parser.add_argument("locationset", help="The name of the location set")
    """
    Deletion of a location set or a line from existing location set specified by location name.
    """
    del_location_parser = location_subparser.add_parser("del", help="Delete a location set")
    del_location_parser.set_defaults(func=location_del)
    del_location_parser.add_argument("-l", "--location", help="Delete only the specified location")
    del_location_parser.add_argument("locationset", help="The name of the location set")
    """
    Load subcommand prints out a existing location set or copies locations from another existing file.
    """
    load_location_parser = location_subparser.add_parser("load", help="Load an existing location set")
    load_location_parser.set_defaults(func=location_load)
    group_load_parser = load_location_parser.add_mutually_exclusive_group(required=False)
    group_load_parser.add_argument("-p", "--path", help="Import location set from a CSV file consisting of columns"
                                                        " named \"Location\",\"Count\"", type=pathlib.Path)
    group_load_parser.add_argument("-c", "--copy", help="Copy from another location set")
    load_location_parser.add_argument("locationset", help="The name of the location set")
    """
    Lists all stored location sets.
    """
    list_location_parser = location_subparser.add_parser("list", help="List location sets")
    list_location_parser.set_defaults(func=location_list)
