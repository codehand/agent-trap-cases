"""Names for uploaded report files."""


def object_name(folder, filename):
    """Join a folder and a file name into the name used in the bucket."""
    return folder + "/" + filename
