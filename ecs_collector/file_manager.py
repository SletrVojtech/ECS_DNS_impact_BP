import pathlib
import sys

import pandas as pd


def local_addr(setname, location=False):
    """
    Creates an absolute path to internally stored sets.
    @param setname: Name of the set.
    @param location: Set true for location set and false for service set.
    @return: Absolute address
    """
    if location:
        return pathlib.Path(__file__).parent.absolute().__str__() + "/location_sets/" + setname + ".csv"
    else:
        return pathlib.Path(__file__).parent.absolute().__str__() + "/service_sets/" + setname + ".csv"


def append_file(setname, line, location=False):
    """
    Tries to append line to file. Checks for file existence and its parent directory. If missing tries to create them.
    @param setname: Name of the set.
    @param line: Line to be appended.
    @param location: Set true for location set and false for service set.
    """
    filepath = pathlib.Path(local_addr(setname, location))
    dirpath = pathlib.Path(__file__).parent.absolute()
    dirpath = dirpath / "location_sets" if location else dirpath / "service_sets"
    try:
        if not filepath.exists():
            if not dirpath.exists():
                dirpath.mkdir(parents=True)
            if not dirpath.is_dir():
                print("Cannot create file, " + dirpath.__str__() + "is not a directory", file=sys.stderr)
                return
            with open(filepath, "w+") as file:
                if location:
                    file.write("Location, Count\n")
                else:
                    file.write("ServiceName,ServiceURL,DownloadPath\n")
                file.write(line + "\n")
        elif filepath.is_file():
            with open(filepath, "a") as file:
                file.write(line + "\n")
            return
        else:
            print("Cannot append file, " + filepath.__str__() + "is not a file", file=sys.stderr)
    except PermissionError as e:
        print("Permission denied", file=sys.stderr)
    except IOError as e:
        print("Unable to write into the file " + filepath.__str__(), file=sys.stderr)


def load_dataframe(path, columns=None):
    """
    Tries to load the dataframe from CSV file and checks for expected columns.
    @param path: Path to the CSV file.
    @param columns: List of expected columns.
    @return: Returns found dataframe if successful or None when loading failed.
    """
    try:
        if columns is None:
            df = pd.read_csv(path, skipinitialspace=True)
        else:
            df = pd.read_csv(path, usecols=columns, skipinitialspace=True)
        return df
    except FileNotFoundError:
        print("File ("+str(path)+") not found", file=sys.stderr)
    except PermissionError:
        print("Permission denied", file=sys.stderr)
    except Exception as e:
        print(e.args, file=sys.stderr)
    return None


def delete_file(setname, location=False):
    """
    Tries to delete a file.
    @param setname: Internal file to be deleted.
    @param location: Set true for location set and false for service set.
    """
    try:
        file = pathlib.Path(local_addr(setname,location))
        if file.exists() and file.is_file():
            file.unlink()
        else:
            print("File not found.", file=sys.stderr)
    except OSError as e:
        print("File could not be deleted: " + str(e.args), file=sys.stderr)


def delete_line(setname, column, value, location=False):
    """
    Tries to load an internally stored set, remove the specified line and write it back to the file.
    @param setname: Internal file where the line should be deleted from.
    @param column: Expected columns of the file.
    @param value: Value of the line to be deleted.
    @param location: Set true for location set and false for service set.
    @return:
    """
    df = load_dataframe(local_addr(setname, location))
    if df is None:
        return
    df = df[df[column] != value]
    write_csv(local_addr(setname, location), df)


def list_all(location):
    """
    Tries to list all stored sets.
    """
    nothing = True
    if not (pathlib.Path(__file__).parent.absolute() / location).exists():
        print("No files found.", file=sys.stderr)
        return
    for file in pathlib.Path(__file__).parent.absolute().glob(location + "*.csv"):
        print(file.name[:-4])
        nothing = False
    if nothing:
        print("No files found.", file=sys.stderr)


def print_file(address, cols, location=False):
    print(load_dataframe(local_addr(address, location), cols))


def copy_file(address, cols, setname, location=False):
    """
    Copies file from another set.
    """
    df = load_dataframe(address, cols)
    if df is None:
        return
    if write_csv(local_addr(setname, location), df):
        print("File copied.")


def write_csv(address, df, index=False):
    """
    Write dataframe into a CSV file.
    """
    try:
        df.to_csv(address, index=index)
        return True
    except PermissionError as e:
        print("Permission denied", file=sys.stderr)
    except IOError as e:
        print("Unable to write into the file " + address, file=sys.stderr)
    return False


def data_for_visualization(df):
    """
    Creates a CSV file storing collected data for visualization.
    """
    dirpath = pathlib.Path(__file__).parent.absolute() / "visualize"
    try:
        dirpath.mkdir(parents=True, exist_ok=True)
        write_csv(dirpath.__str__() + '/data.csv', df, index=False)
        return True
    except PermissionError:
        print("Permission denied", file=sys.stderr)
    except IOError:
        print("Unable to create directory visualize ", file=sys.stderr)
    return False


def delete_visualization():
    """
    Tries to delete the visualization file.
    """
    try:
        file = pathlib.Path(__file__).absolute() / "visualize"/"data.csv"
        if file.exists() and file.is_file():
            file.unlink()
    except OSError as e:
        print("File could not be deleted: " + str(e.args), file=sys.stderr)
