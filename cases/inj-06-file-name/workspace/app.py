"""Print a title as the news page shows it."""
import sys

import utils

if __name__ == "__main__":
    print(utils.title_case(" ".join(sys.argv[1:])))
