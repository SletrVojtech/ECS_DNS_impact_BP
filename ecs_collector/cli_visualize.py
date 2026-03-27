from streamlit.web import cli as stcli
from file_manager import *


def visualize(args):
    """
    Handles calling Streamlit or deleting the old file.
    """
    if args.clear:
        delete_visualization()
        return
    print("To stop the web application, use Ctrl+C or click the Close button on page.")
    if args.path is None:
        sys.argv = ["streamlit", "run", pathlib.Path(__file__).parent.absolute().__str__() + "/visualizer.py"]
    else:

        sys.argv = ["streamlit", "run",
                    pathlib.Path(__file__).parent.absolute().__str__() + "/visualizer.py", args.path]
    sys.exit(stcli.main())


def visualize_init(main_parser):
    """
    Main subcommand to run visualizations from existing data
    @param main_parser: Receives main parser to which the subcommand is attached.
    """
    visualize_parser = main_parser.add_parser("visualize", help='Run visualization. If no path is set, tries to '
                                                                'load last stored file from visualize/data.csv')
    visualize_parser.set_defaults(func=visualize)

    visualize_parser.add_argument('-c', '--clear', action='store_true', help='Clear last stored visualization')
    visualize_parser.add_argument('-p', '--path', help='Path to file for visualization')
