def get_data_dir() -> str:
    """
    Returns the path to the data directory.
    """
    import os

    data_dir = os.path.join(os.getcwd(),"server", "data")
    os.makedirs(data_dir, exist_ok=True)
    return os.path.abspath(data_dir)