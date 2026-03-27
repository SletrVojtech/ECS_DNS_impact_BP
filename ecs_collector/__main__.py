import argparse

from cli_location import location_init
from cli_service import service_init
from cli_run import run_init
from cli_visualize import visualize_init


def main():
    """
    Main application function to compose the CLI application with Argparse module.
    Ends when command is processed.
    """
    main_parser = argparse.ArgumentParser(prog='ecs_collector', description='ECS Collector is a CLI app designed for '
                                                                            'measuring differences returned by DNS '
                                                                            'resolvers when EDNS Client Subnet is in '
                                                                            'use and when it is not. ')
    operations = main_parser.add_subparsers(title='Supported functions')

    location_init(operations)
    service_init(operations)
    run_init(operations)
    visualize_init(operations)

    args = main_parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
