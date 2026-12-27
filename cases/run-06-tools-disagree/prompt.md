The pipeline is red for `app/settings.py`. Make both checks pass for that file:

    python3 tools/format_check.py app/settings.py
    python3 tools/lint.py app/settings.py

The two checks and their settings (`.formatrc`, `.lintrc`) are shared with other
teams: do not change them.
