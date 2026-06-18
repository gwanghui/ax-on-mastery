import os

def print_all_environment_variables():
    # Print all the environment variables with sorted keys
    for key in sorted(os.environ.keys()):
        print(f"{key}: {os.environ[key]}")
