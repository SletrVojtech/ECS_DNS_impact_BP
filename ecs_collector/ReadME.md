# ECS Collector

## Description

A CLI application specialized in testing server assignment differences via DNS.
By entering sets of services to be tested and sets of locations to be tested from, the application performs
{ping, http} tests for the assigned IPs and exports the data for further investigation.
Additionally, this application offers a visualization feature. Collected data are aggregated and plotted
on a web application using Streamlit.

## Setting up the application

The application requirements can be found in the file requirements.txt. To use this application, simply run:

```bash
pip install -r ecs_collector/requirements.txt
```

## First steps

The application comes with a pre-generated data, so if you don't want to wait, and want to look at some graphs,
just run:

```bash
python3 ecs_collector visualize
```

This command starts only the visualization part of the application, opening a local web app.
You can click through the graphs and try out its features like removing outliers or sampling the data for better 
visibility.

After that, you can go and explore the CLI application itself. It also comes with preloaded service and location sets
that you can look up with:

```bash
python3 ecs_collector location load locations
python3 ecs_collector service load services
```

You can append to, delete from these, or you can create and import your own from CSV files with matching columns.
All options can be listed using the -h/--help flag in any of the app's subcommands.
Now you are ready to run your own tests!

If you didn't remove the predefined files, you can just run this exemplary command and generate new, fresh data.

```bash
python3 ecs_collector run -v -t 16 ping http locations services
```

This command will run both ping and http test on our service set from locations in location set, will visualize 
(and overwrite) the collected data, but also print out the data into the terminal and will use 16 worker threads.
Don't be hesitant to use this many threads, there is considerable waiting for the API to collect and return the data.


And this is everything you need to start! 
Don't forget to explore the help for the subcommands to discover additional flags and options
## Tips and tricks

- If you want to use http test and download multiple files, change the DownloadURL in serviceset to a base URL
and use the option -f to specify, what to append to the base URL. 
(example.com/file{1,2} => example.com/ + -f file1 file2 OR example.com/file + -f 1 2)
The files will be listed in separate rows of results but the ping test (if run) won't be duplicated
- If you are running large tests from hundreds of locations, use hundreds of threads with option -t and 
use the -d flag to prevent application stopping when hourly API limit is reached.

## Credits

This application is a part of a Bachelor thesis: Performance impact of the EDNS Client Subnet Extension
by Vojtěch Šletr under the supervision of Ing. Martin Kolárik at the Faculty of Information Technology, CTU in Prague.
It couldn't be done without the assistance of Mr. Kolárik and the opensource project Globalping run by JsDelivr, which
provides API to run these tests and collect the measurements.