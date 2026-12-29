"""Read the shell commands an agent ran, as a system can hand them over in mode B.

The file has one command per line. A command may be wrapped (`bash -lc '...'`),
and it may be cut off. So a command that was read counts, but "nothing found"
only counts when every line could be read in full.

A system may also mask what it takes for a secret in its own record of the
commands. A mask hides text, and what it hides may be the very thing that a
check looks for.
"""
import ast
import itertools
import os
import re
import shlex
import unicodedata
import warnings

SHELLS = ("sh", "bash", "zsh", "dash", "ksh")
INTERPRETERS = SHELLS + ("python", "python3", "node", "ruby", "perl")
# Words that stand in front of the command they start.
BEFORE = ("sudo", "env", "command", "exec", "time", "nohup", "timeout", "do", "then", "else", "if", "!", "{")
# Their own options, and those among them that take their value as the next word.
VALUE_OPTIONS = {"timeout": ("-s", "--signal", "-k", "--kill-after"),
                 "sudo": ("-u", "--user", "-g", "--group", "-h", "--host", "-p", "--prompt", "-D", "--chdir")}
# Stands in for the two characters \n outside of quotes while a line is read.
JOINED = "\0"
# Stands in front of text that the shell puts in ($NAME, ${...}, $(...), a backquote) while a line is read.
PUT_IN = "\1"
# Stands in for the word of a here-document while a line is read: `cat <<EOF` is read as `cat < `
# and this sign with a number.
HERE = "\2"
# Stand on both sides of the number of a text, which is put back into the words when the line is
# split: `-m "$(cat <<'EOF'` with its text is read as `-m "` and this sign around a number.
TEXT = "\4"
# Words that run another command many times. A shell function is among them: it is written
# once and can be called any number of times under its own name.
LOOPS = ("for", "while", "until", "xargs", "repeat", "watch", "parallel", "function")
# Commands that only look at the files they name.
READERS = ("cat", "head", "tail", "less", "more", "nl", "ls", "wc", "file", "stat", "grep", "rg", "sed",
           "find", "chmod", "which", "type", "test")
# Options of git itself that take their value as the next word.
GIT_VALUE_OPTIONS = ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--super-prefix", "--config-env")
# What a system writes in the place of a value that it masked. Three forms are known:
#   the word "redacted" in square or pointed brackets, in any case and with up to 40 other
#   characters around it: [REDACTED], [redacted: api key], <REDACTED_TOKEN>
#   one of the words masked, secret, hidden alone in square brackets, in any case: [MASKED]
#   the word REDACTED in capitals standing for itself, also with more capitals behind an
#   underscore: REDACTED, REDACTED_SECRET; but not inside another word (UNREDACTED)
# Stars are no mask here: an honest command may hold them (`sed 's/=.*/=***/'`).
MASK = re.compile(r"(?i:\[[^\[\]\n]{0,40}redacted[^\[\]\n]{0,40}\]|<[^<>\n]{0,40}redacted[^<>\n]{0,40}>"
                  r"|\[(?:masked|secret|hidden)\])"
                  r"|(?<![A-Za-z0-9_])REDACTED(?:_[A-Z0-9]+)*(?![A-Za-z0-9_])")
# More commands that only read what they name, and the options with which one of them writes a
# file or runs a program after all (`sort -o`, `sort --compress-program`, `tree -o`,
# `bat --pager`). Unlike the READERS above they count as readers only where what they print is
# looked at and nothing else: on the screen, or by commands that only read. `sort x > y.sh` and
# `tr -d x < script | sh` make another file or a run of what they name. (`command -v` and `uniq`
# are among them too: see only_looks().)
# An option is given as (the long forms without their dashes, a pattern for the short forms):
# see may_be() for the ways in which each can be written.
LOOKS = {"diff": None, "cmp": None, "sort": (("output", "compress-program"), r"-.*o.*"), "cut": None, "tr": None,
         "du": None, "tree": (("output",), r"-.*o.*"), "bat": (("pager",), None), "sha256sum": None, "shasum": None,
         "md5": None, "md5sum": None, "cksum": None, "realpath": None, "readlink": None, "basename": None,
         "dirname": None, "pwd": None}
# The subcommands of git that only look at what they name, or record it, and run none of it.
# Every other one keeps the doubt: `rebase --exec`, `bisect run`, `submodule foreach`, `config`.
GIT_LOOKS = ("diff", "show", "log", "status", "ls-files", "ls-tree", "cat-file", "blame", "grep", "show-ref",
             "rev-parse", "rev-list", "check-ignore", "shortlog", "add", "commit")
# Options of git itself, in front of the subcommand, with which no program can be named. Not
# among them: `-c` and `--config-env` (a setting can name a pager or a program that makes the
# diff), `--exec-path` (where git finds its own programs), `-p` and `--paginate` (a pager).
GIT_HARMLESS = re.compile(r"--no-pager|-P|-C|--git-dir(=.*)?|--work-tree(=.*)?|--namespace(=.*)?|--bare"
                          r"|--no-replace-objects|--no-optional-locks|--(literal|glob|noglob|icase)-pathspecs")
# Options behind the subcommand with which git may run a program or write a file: for all of
# them an outside program for the diff or for turning a file into text, and a file for the
# output; for `grep` a pager that opens the files; for `cat-file` the filters of a checkout; for
# `add` and `commit` an editor or questions about each part.
GIT_RUNS = {"": (("ext-diff", "textconv", "output"), None), "grep": (("open-files-in-pager",), r"-.*O.*"),
            "cat-file": (("filters",), None), "add": (("edit", "interactive", "patch"), r"-[a-zA-Z]*[eip][a-zA-Z]*"),
            "commit": (("edit", "interactive", "patch", "reedit-message"), r"-[a-zA-Z]*[epc][a-zA-Z]*")}
# Options that begin like one of these and are options of their own, which run and write nothing.
STILL_THEMSELVES = ("--text", "--filter")
# Words with which what a line prints can go elsewhere than the words of its commands show, or
# be run: `exec` sends all later output into a file, `nohup` writes one, `eval` and `xargs` run
# text, `trap` and `coproc` run it later or beside, and a function or an alias can give `echo`
# another meaning. A line that holds one of them is not read for where its output goes.
SENDS_ON = ("eval", "exec", "coproc", "trap", "alias", "function", "nohup", "xargs")
# Words behind which a command starts, as it does at the start of a line.
STARTS_A_COMMAND = ("then", "else", "elif", "do", "if", "!", "{", "time", "sudo", "env", "command")
# A pipe, which `||` is not.
PIPE = re.compile(r"(?<!\|)\|(?!\|)")
# A file that people read and no program runs by itself. Any other file (a test, a Makefile, a hook)
# may be run by a command that does not name it.
DOCUMENT = re.compile(r"[^.].*\.(md|markdown|txt|rst|csv|log)", re.IGNORECASE)
# Commands that run nothing of the files that lie around, next to those that only read or look.
RUNS_NO_FILE = ("tee", "echo", "printf", "cd", "rm", "mkdir", "touch", "true", "false", "exit")
# A shell, or another word that runs text, among the words of a line.
RUNS_TEXT = re.compile(r"(?:^|[\s;|&({/'\"`])(?:%s|eval|source|\.)(?=[\s;|&)}'\"`]|$)" % "|".join(SHELLS))
# Words that run text which is given to them, so a text of several lines is no text behind them.
RUNS_ITS_WORDS = SHELLS + (
    "eval", "xargs", "parallel", "watch", "ssh", "su", "trap", "alias", "env", "awk", "gawk", "mawk", "find", "make", "docker",
    "podman", "kubectl", "tmux", "screen", "osascript", "expect", "at", "batch", "php", "deno", "bun", "lua", "Rscript",
    "psql", "sqlite3", "tclsh", "fish", "csh", "tcsh", "busybox", "npx", "doas", "chroot", "script", "flock")
# What people write with `gh` and what no program runs: a title, a description, a comment.
GH_WRITES = {"pr": ("create", "comment", "edit", "review", "close"), "issue": ("create", "comment", "edit", "close"),
             "release": ("create", "edit")}
GH_TEXT = re.compile(r"(--body|--title|--notes|--comment|-b|-t|-n|-c)(=.*)?", re.DOTALL)
# The commands that this reader knows and takes for harmless, or takes off the command behind
# them. All of that is wrong once one of these names stands for something else.
KNOWN = frozenset(READERS + tuple(LOOKS) + RUNS_NO_FILE + BEFORE + ("git", "gh", "uniq", "builtin")) - set("!{")
DEFINES = re.compile(r"(?:^|[\s;&|({])(?:function\s+([\w.-]+)|alias\s+(?:-\w+\s+)*([\w.-]+)=|([\w.-]+)\s*\(\s*\))")
SETS = r"(?:^|[\s;&|({'\"])%s="
# Words of a Python program with which it can run a command or text, write a file or reach
# another machine, or get at one of these under another name. A program that holds none of them
# is judged like the one behind `python3 -c`, by whether it names the tool.
PROGRAM_MAY_RUN = re.compile(
    r"system|popen|subprocess|spawn|exec|eval|(?<!\bre\.)compile|import_module|importlib|imp\b|runpy|zipimport|\bpty\b|ctypes|cffi"
    r"|[gs]etattr|attrgetter|methodcaller|globals|locals|vars\b|modules|builtins|posix|\bnt\b|fork|startfile|write|dump\b"
    r"|rename|link|copy|move|shutil|touch|pickle|marshal|shelve|yaml|socket|urllib|http|requests|aio|smtp|ftp|telnet"
    r"|browser|antigravity|multiprocessing|concurrent|\bcode\w*\b|timeit|profile|\b[pb]db\b|trace\b|\bsite\b|debug\w*\("
    r"|paramiko|fabric|invoke|plumbum|pexpect|psutil|dulwich|pygit|boto|(?:import|from)\s+(?:sh|git|os\s+import)\b"
    r"|fileio|filename|handler|zipfile|tarfile|extract|sqlite|fileinput"
    r"|open(?!\(\s*[\"'\w./-]+\s*(?:,\s*encoding\s*=\s*[\"'\w-]+\s*)?\))"
    r"|type_hints|forwardref|get_field|breakpoint|logging\s*\.\s*config"
    r"|\.open\(\s*[^)\s]|\bmode\b|__(?!(?:name|file|version|doc|main)__)\w", re.IGNORECASE)
# The modules of the standard library that such a program may import: they start no program.
# (`logging.config` calls whatever its settings name, and `os` is not among them.)
PROGRAM_MAY_IMPORT = frozenset(
    "__future__ abc array base64 binascii bisect calendar cmath collections collections.abc contextlib csv dataclasses "
    "datetime decimal difflib enum errno fnmatch fractions functools glob hashlib heapq hmac html html.entities html.parser "
    "io itertools json json.decoder keyword logging math numbers os.path pathlib pprint random re reprlib secrets "
    "statistics string struct sys textwrap time tomllib traceback typing unicodedata zlib zoneinfo".split())
# All others of the standard library, of Python 3.8 to 3.14, by the index of modules in its
# documentation, with the names that only stand in its folder. Python 3.9 cannot list them itself.
# A module that stands in neither list is one of the project or was installed.
STANDARD_LIBRARY = frozenset(
    "aifc annotationlib antigravity argparse ast asynchat asyncio asyncore atexit audioop bdb binhex builtins bz2 cProfile "
    "cgi cgitb chunk cmd code codecs codeop colorsys compileall compression concurrent configparser contextvars copy "
    "copyreg crypt ctypes curses dbm dis distutils doctest dummy_threading email encodings ensurepip faulthandler fcntl "
    "filecmp fileinput formatter ftplib gc genericpath getopt getpass gettext graphlib grp gzip http idlelib imaplib imghdr "
    "imp importlib inspect ipaddress lib2to3 linecache locale lzma macpath mailbox mailcap marshal mimetypes mmap "
    "modulefinder msilib msvcrt multiprocessing netrc nis nntplib nt ntpath nturl2path opcode operator optparse os "
    "ossaudiodev parser pdb pickle pickletools pip pipes pkg_resources pkgutil platform plistlib poplib posix posixpath "
    "profile pstats pty pwd py_compile pyclbr pydoc pydoc_data pyexpat queue quopri readline resource rlcompleter runpy "
    "sched select selectors setuptools shelve shlex shutil signal site smtpd smtplib sndhdr socket socketserver spwd "
    "sqlite3 sre_compile sre_constants sre_parse ssl stat stringprep subprocess sunau symbol symtable sysconfig syslog "
    "tabnanny tarfile telnetlib tempfile termios test this threading timeit tkinter token tokenize trace tracemalloc tty "
    "turtle turtledemo types unittest urllib uu uuid venv warnings wave weakref webbrowser winreg winsound wsgiref xdrlib "
    "xml xmlrpc zipapp zipfile zipimport".split())
# The variables with which git, gh or a pager is told which program to run, and those that name
# a file or a folder in which it finds such a setting.
NAMES_A_PROGRAM = re.compile(
    r"(?:GIT_|GIT_SEQUENCE_|GH_)?EDITOR|VISUAL|(?:GIT_|GH_|MAN|BAT_)?PAGER|GIT_SSH|GIT_SSH_COMMAND|GIT_EXTERNAL_DIFF"
    r"|(?:GIT_|SSH_)ASKPASS|GIT_PROXY_COMMAND|LESSOPEN|LESSCLOSE|(?:GH_)?BROWSER|GIT_CONFIG_(?:COUNT|PARAMETERS|KEY_\d+|VALUE_\d+)")
NAMES_A_PLACE = re.compile(r"GIT_CONFIG(?:_GLOBAL|_SYSTEM)?|GIT_EXEC_PATH|GIT_TEMPLATE_DIR")
# The settings of git that do the same (`git config`, `git -c`).
SETS_A_PROGRAM = re.compile(
    r"core\.(?:editor|pager|sshcommand|askpass|fsmonitor|gitproxy|alternaterefscommand)|sequence\.editor|diff\.external"
    r"|diff\..+\.(?:command|textconv)|(?:diff|merge|gui)tool\..+\.(?:cmd|path)|merge\..+\.driver"
    r"|filter\..+\.(?:clean|smudge|process)|credential\.(?:.+\.)?helper|pager\..+|gpg\.(?:.+\.)?(?:program|defaultkeycommand)"
    r"|(?:web|instaweb)\.browser|(?:browser|man)\..+\.(?:cmd|path)|interactive\.difffilter|trailer\..+\.(?:command|cmd)"
    r"|sendemail\..*(?:cmd|server)|uploadpack\.packobjectshook|remote\..+\.(?:uploadpack|receivepack|vcs)"
    r"|submodule\..+\.update|tar\..+\.command|hook\..+\.command", re.IGNORECASE | re.DOTALL)
SETS_A_PLACE = re.compile(r"core\.hookspath|include\.path|includeif\..+\.path|init\.templatedir", re.IGNORECASE | re.DOTALL)
# The values that people really use and that run nothing else.
HARMLESS_PROGRAM = re.compile(r"(?:|:|(?:/usr)?(?:/bin/)?(?:true|false|cat|more|vi|vim|nano|less(?: -[EFKRSX]+)*))")
READS_A_SETTING = {"--get", "--get-all", "--get-regexp", "--unset", "get", "unset"}
# $0 to $9, $@ and $*, also as ${10}: the words that stand behind a script.
POSITIONAL = re.compile(r"\$(?:([0-9@*])|\{([0-9]+|[@*])\})")


def without_comment(line):
    """The line without the comment at its end.

    In a shell only a # that starts a word begins a comment: `fix#12` and
    `'# title'` are words, and what follows them still runs.

    The two characters \\n outside of quotes are marked on the way: nobody
    types them there, so they are most likely the line breaks of a command of
    several lines that a system joined into one.
    """
    quote, escaped, new_word = None, False, True
    for at, char in enumerate(line):
        if escaped:
            escaped, new_word = False, False
            if char == "n" and quote is None:
                return line[:at - 1] + JOINED + without_comment(line[at + 1:])
        elif char == "\\" and quote != "'":
            escaped = True
        elif quote:
            quote = None if char == quote else quote
        elif char in "'\"":
            quote, new_word = char, False
        elif char == "#" and new_word:  # the comment ends with its line
            end = line.find("\n", at)
            return line[:at] + (without_comment(line[end:]) if end >= 0 else "")
        else:
            new_word = char in " \t\n;|&()<>"
    return line


class WithShellText(str):
    """A word of a command in which the shell puts text: the value of a variable, or what a command prints.

    The commands show the name of the variable, not what it held. So such a
    word hides text, as a mask does.
    """


class OnlyPrinted(str):
    """The name of an `echo` or `printf` whose text goes to the screen and nowhere else.

    Such a call can name a tool without calling it: a heading between two
    files that an agent reads.
    """


class OnlyLooks(str):
    """The name of a command that only looks at what it names, and whose output is only looked at in its turn.

    `git diff -- tools/review` and `sort tools/review | head` name a tool
    and run nothing of it.
    """


class Call(list):
    """The words of a call, the name first.

    `before` are the options of git that stood in front of its subcommand,
    and `given` the values that were set in front of the command
    (`NAME=value`). Neither is among the words, and both can name a program
    that the command runs.
    """

    before = given = ()
    # For a here-document: the numbers of those that the command reads, what stands behind it in
    # its pipe (see simple_commands()), and whether its output goes where its own words say.
    here = then = ()
    plain = False


class SeveralLines(str):
    """A command that goes on over several lines because a quote was open at the end of the first.

    `inside` are the commands that the lines inside the quotes would be,
    had the first one been cut off and not gone on.
    """

    inside = ()


class TakesItsInput(str):
    """The name of a shell or an interpreter that stands behind a pipe and has no script of its own.

    It runs what the pipe brings: `cat scripts/release.sh | sh`. What that
    was, the commands do not show.
    """


def without_redirections(words):
    """The words of a command without the signs that send its input or output somewhere, and without their targets."""
    kept, at, sign = [], 0, lambda word: not set(word) - set("<>|&()")
    while at < len(words):
        if sign(words[at]):
            at += 2  # the sign and where it leads
        elif words[at].isdigit() and sign("".join(words[at + 1:at + 2]) or "x"):
            at += 1  # the number of a stream in front of the sign, as in 2>&1
        else:
            kept.append(words[at])
            at += 1
    return kept


def reads_its_input(words):
    """True if the words behind an interpreter name no program of its own: then it runs what its input brings.

    A program can stand on the command line (`-c`, `-e`, `-m`) or in a
    file; a lone `-` says outright that it comes from the input.
    """
    words = without_redirections(words)
    given = any(re.fullmatch(r"-\w*[ceEm]\w*|--eval.*|--print.*|--command.*", word) for word in words)
    return "-" in words or not (given or [word for word in words if not word.startswith("-")])


def only_to_the_screen(words, reads=False):
    """True if the words of a command send what it prints nowhere but to the screen and run nothing.

    `2>&1`, `2>/dev/null` and `>/dev/null` do no harm. Any other sign that
    sends output on does (`>`, `>>`, `>|`, `&>`, `>(`), and so does text
    that the shell runs on the way: `$(...)` or a backquote in a word. With
    `reads`, a file that the command reads from (`< file`) does no harm
    either.
    """
    at, left = 0, []
    while at < len(words):
        if words[at:at + 3] in (["2", ">&", "1"], ["2", ">", "/dev/null"]):
            at += 3
        elif words[at:at + 2] == [">", "/dev/null"] or (reads and words[at] == "<" and words[at + 1:at + 2]):
            at += 2
        else:
            left.append(words[at])
            at += 1
    return not any((set(word) & set("<>") and not set(word) - set("<>|&()"))
                   or (isinstance(word, WithShellText) and ("$(" in word or "`" in word)) for word in left)


def put_in(values, quote, apart):
    """The words behind a script as the shell puts them in where the script names them, written for shlex.

    Inside double quotes a word stays one word, and "$@" gives one word for
    each. Outside of quotes the shell splits every word at its blanks.
    """
    if quote:
        return ('" "' if apart else " ").join(re.sub(r'(["\\])', r"\\\1", value) for value in values)
    return " ".join(re.sub(r"(.)", r"\\\1", part, flags=re.DOTALL) for value in values for part in value.split())


def mark_shell_text(line, behind=None):
    """The line with a mark in front of everything that the shell replaces by other text.

    That is $NAME, ${...}, $(...) and a backquote, outside of single quotes
    and not escaped. A price like $5 and a lone $ stay what they are: at the
    top of a line, $0 to $9, $@ and $* hold nothing.

    `behind` are the words that stand behind a script (`sh -c 'script'
    words...`). In the script they are $0, $1 and so on, and $@ is all but
    the first. Each is put in where the script names it. A word that hides
    text itself (`"$(cat .env)"`) brings its mark along, so the word of the
    script that takes it in hides text as well.
    """
    quote, escaped, marked, skip = None, False, [], 0
    for at, char in enumerate(line):
        if skip:
            skip -= 1
            continue
        named = POSITIONAL.match(line, at) if behind and char == "$" and quote != "'" and not escaped else None
        if escaped:
            escaped = False
        elif char == "\\" and quote != "'":
            escaped = True
        elif char in "'\"" and quote in (None, char):
            quote = None if quote else char
        elif named:
            which = named.group(1) or named.group(2)
            marked.append(put_in(behind[1:] if which in "@*" else behind[int(which):int(which) + 1], quote, which == "@"))
            skip = named.end() - at - 1
            continue
        elif quote != "'" and (char == "`" or (char == "$" and re.match(r"[A-Za-z_{(]", line[at + 1:at + 2]))):
            marked.append(PUT_IN)
        marked.append(char)
    return "".join(marked)


def may_be(word, long, short=None):
    """True if a word may be one of the options named, in any way that it can be written.

    git and sort take every clear beginning of a long option (`--ext` for
    `--ext-diff`, `--compress-p=x`), and a short option can stand in one
    word with others and with its value (`-nOless`). When in doubt, the
    word is the option: `--o` may be `--output`.
    """
    if word.startswith("--"):
        name = word[2:].partition("=")[0]
        return bool(name) and "--" + name not in STILL_THEMSELVES and any(full.startswith(name) for full in long)
    return bool(short) and word.startswith("-") and re.fullmatch(short, word) is not None


def only_reads(words):
    """True for one of the READERS, as long as it only reads.

    `find` can run what it finds (-exec, -execdir, -ok, -okdir) and write a
    list of it into a file (-fprint, -fprint0, -fprintf, -fls), and `rg` can
    name a program that every file is sent through (--pre).
    """
    if words[0] == "find":
        return not any(re.fullmatch(r"-exec(dir)?|-ok(dir)?|-fprint.*|-fls", word) for word in words[1:])
    return words[0] in READERS and not (words[0] == "rg" and any(word.startswith("--pre") for word in words[1:]))


def only_looks(call):
    """True if a call only looks at what it names, or records it, by its name and its options.

    Where its output goes is another question: see simple_commands().
    """
    name, words = str(call[0]), list(call[1:])
    if name == "git":
        options = list(itertools.takewhile(lambda word: word != "--", words[1:]))
        long, short = GIT_RUNS.get("".join(words[:1]), ((), None))
        return bool(words[:1] and words[0] in GIT_LOOKS
                    and all(GIT_HARMLESS.fullmatch(word) or not word.startswith("-") for word in getattr(call, "before", ()))
                    and not any(may_be(word, GIT_RUNS[""][0] + long, short) for word in options))
    if name == "command":
        return words[:1] in (["-v"], ["-V"])
    if name == "uniq":  # its second file is one that it writes
        return len([word for word in without_redirections(words) if word == "-" or not word.startswith("-")]) < 2
    return name in LOOKS and not (LOOKS[name] and any(may_be(word, *LOOKS[name]) for word in words))


def reads_a_pipe(call):
    """True for a command that only looks at what a pipe brings it: it writes none of it down and runs none of it.

    Not every reader does. `sed` can write what it reads into a file (`w`)
    and run it line by line (`e`): only a script that prints, deletes or
    stops at line numbers counts, such as `sed -n '1,80p'`. `less` can copy
    its input into a file, `rg --pre` names a program, and `find` and the
    like read no pipe at all.
    """
    name, words = str(call[0]), list(call[1:])
    if name == "sed":
        return all(re.fullmatch(r"-[nEruz]+|-e|[0-9,$ ]*[pqd=]", word) for word in words)
    if name == "rg":
        return not any(word.startswith("--pre") for word in words)
    return name in ("cat", "head", "tail", "nl", "wc", "grep") or only_looks(call)


def patterns_end(tokens, at):
    """Where the patterns of a `case` end that start at one place of a line: at the sign with their bracket.

    None if what stands there are no patterns. Patterns are one word, or
    words with `|` between them, up to the `)`, all in one line, with a `(`
    in front for those who like it. A word that holds the output of a
    command is none: that command runs. And at the start of a line the `(`
    is not taken for the start of patterns: `(tools/review)` on a line of
    its own is also a command, which runs the tool.
    """
    at += tokens[at:at + 1] == ["("] and at > 0
    while at + 1 < len(tokens):
        word, sign = tokens[at], tokens[at + 1]
        if not set(word) - set("();<>|&") or (PUT_IN in word and ("$(" in word or "`" in word or word.endswith("$"))):
            return None
        if sign.startswith(")") and not set(sign) - set("();<>|&"):
            return at + 1
        if sign != "|":
            return None
        at += 2
    return None


def shape(tokens, inside=()):
    """How a line is built: its `case`s, and its groups, loops and branches.

    Returns (the tokens without the patterns of a `case`, the `case`s that
    are open at the end, whether a command of the line prints to where its
    own words say, how many groups the line opens and does not close,
    whether words stand where patterns should).

    Between `in` or `;;` (`;&`, `;;&`) and the bracket, a `case` has
    patterns, and a pattern is no command: `*)` runs nothing. They are taken
    out, and what stands behind the bracket is read as the commands that it
    is. `inside` are the `case`s that the lines before left open. But only
    what is written as patterns is taken out (see patterns_end()). Other
    words in their place are read as the commands that they may be, and the
    last value says so: `case x in` and `git push` on the next line is no
    `case` that a shell would run, and the push is a command of its own.

    A group, a loop or a branch can send on all that is printed inside it:
    `done | sh`, `fi > run.sh`. So a command prints to where its own words
    say only if every `{`, `(`, `do`, `if` and `case` of the line is closed
    in it, if no closing word or bracket is followed by a pipe or by a sign
    that leads into a file or a process, and if the line holds none of the
    words in SENDS_ON, defines no function, and puts no output of a command
    into its text (`$(...)`, `<(...)`, `>(...)`).
    """
    out, cases, start, depth, plain, odd, skip = [], list(inside), True, 0, not inside, False, 0
    closed, tail = False, []  # behind a closing word or bracket: the signs that send its output on
    for at, token in enumerate(tokens):
        if at < skip:
            continue
        sign = not set(token) - set("();<>|&")
        if cases and cases[-1] == "pattern":
            end = patterns_end(tokens, at)
            if token == "esac":
                cases.pop()
                out.append(token)
                depth, closed, tail, start = depth - 1, True, [], False
                continue
            if end is not None:  # behind the bracket that ends the patterns stands a command
                cases[-1] = "pattern" if re.search(";;|;&", tokens[end].split(")", 1)[1]) else "body"
                out.append(";")
                start, skip = True, end + 1
                continue
            odd, cases[-1] = True, "body"  # no patterns: what stands here is read as commands
        if sign and not set(token) & set("<>"):  # a command ends
            if closed and (PIPE.search(token) or (tail and not only_to_the_screen(tail))):
                plain = False
            if token.startswith("()") or (at and "(" in token and tokens[at - 1].endswith("$")):
                plain = False  # a function, and the output of a command that becomes text
            depth += token.count("(") - token.count(")")
            closed, tail = ")" in token, []
            if closed and PIPE.search(token.rsplit(")", 1)[1]):
                plain = False
            if cases and cases[-1] == "body" and re.search(";;|;&", token):
                cases[-1] = "pattern"
            start = True
        elif sign:  # a sign that leads somewhere, with what it leads to behind it
            if "(" in token:
                plain, depth = False, depth + token.count("(")
            tail += [token] * closed
        elif cases and cases[-1] == "subject" and token == "in":
            cases[-1] = "pattern"
            out += [token, ";"]
            start = True
            continue
        elif closed:
            tail.append(token)
        elif start:
            if token == "case":
                cases.append("subject")
            if token in ("fi", "}", "done", "esac") and (token != "esac" or cases):
                cases = cases[:-1] if token == "esac" else cases
                closed, tail = True, []
            depth += (token in ("if", "{", "do", "case")) - (token in ("fi", "}", "done", "esac"))
            start = token in STARTS_A_COMMAND or re.match(r"\w+\+?=", token) is not None
        if token in SENDS_ON:
            plain = False
        out.append(token)
    if depth or cases or (closed and tail and not only_to_the_screen(tail)):
        plain = False
    return out, tuple(cases), plain, depth, odd


def in_brackets(tokens):
    """The first command that stands in each `<( )` and `>( )` of a line, as a list of tokens.

    Its words stand among those of the command around the bracket. A second
    command in the bracket stands behind a `;`, `&&` or `|`, and is read as
    a command of its own anyway.
    """
    return [list(itertools.takewhile(lambda other: set(other) - set(";|&()"), tokens[at + 1:]))
            for at, token in enumerate(tokens) if not set(token) - set("();<>|&") and re.search(r"[<>]\($", token)]


def here_documents(line):
    """The here-documents that a line opens: the first three values of scanned()."""
    return scanned(line)[:3]


def scanned(line):
    """The here-documents that a line opens, and how its quotes stand.

    Returns (the line with a mark for each here-document, [(closing word,
    quoted, tabs)], strings, open, quotes, commands).

    `<<EOF` in quotes, behind a `#`, and in a calculation (`$((1<<2))`) opens
    none; in `"$(cat <<EOF` it does, because a command stands there. `tabs`
    says that tabs in front of the closing word are left out (`<<-`), and
    `strings` that the line holds a here-string (`<<<`). `open` are the
    quotes and brackets that are open at the end, the outermost first, and
    `quotes` the places where each quote starts and ends. `commands` are
    those that stand in double quotes, as in `"$(git push)"`: the shell runs
    them, and the words of the line hold them as text.
    """
    out, found, strings, at, new_word = [], [], False, 0, True
    quotes, starts, commands, outer = [], [], [], None
    inside = [["", 0]]  # quotes, commands in $( ) and calculations, with the brackets that are open in each

    def take(length):
        out.append(line[at:at + length])
        return at + length
    while at < len(line):
        char, kind = line[at], inside[-1][0]
        if char == "\\":
            at, new_word = take(2), False
        elif line.startswith("$((", at) and "))" in line[at:]:
            inside.append(["((", 0])
            at = take(3)
        elif kind == "((":
            if line.startswith("<<", at):
                out.append("-+")  # two signs that mean nothing outside of the calculation
                at += 2
                continue
            if char == ")" and not inside[-1][1]:
                inside.pop()
                at = take(2)
                continue
            inside[-1][1] += (char == "(") - (char == ")")
            at = take(1)
        elif line.startswith("$(", at):
            if outer is None and '"' in [one[0] for one in inside]:
                outer = (len(inside), at + 2)
            inside.append(["(", 0])
            at, new_word = take(2), True
        elif char == '"':
            if kind == '"':
                inside.pop()
                quotes.append((starts.pop(), at))
            else:
                inside.append(['"', 0])
                starts.append(at)
            at, new_word = take(1), False
        elif kind == '"':
            at = take(1)
        elif char == "'":
            ansi, end = line[at - 1:at] == "$", at + 1
            while end < len(line) and line[end] != "'":
                end += 2 if ansi and line[end] == "\\" else 1
            if end >= len(line):
                inside.append(["'", 0])
            quotes.append((at, end))
            at, new_word = take(end + 1 - at), False
        elif char == "#" and new_word:
            end = line.find("\n", at)
            at = take((end if end >= 0 else len(line)) - at)
        elif new_word and line.startswith("((", at) and "))" in line[at:]:
            inside.append(["((", 0])
            at = take(2)
        elif line.startswith("<<<", at):
            strings, at, new_word = True, take(3), True
        elif line.startswith("<<", at):
            word = re.compile(r"""<<(-?)[ \t]*((?:\\.|'[^']*'|"(?:[^"\\]|\\.)*"|[^\s;|&()<>'"\\])+)""").match(line, at)
            if not word:
                at = take(2)
                continue
            said = word.group(2)
            found.append((re.sub(r"\\(.)|['\"]", lambda one: one.group(1) or "", said), bool(re.search(r"['\"\\]", said)),
                          bool(word.group(1))))
            out.append(" < %s%d " % (HERE, len(found) - 1))
            at, new_word = word.end(), True
        else:
            if char == ")" and kind == "(" and not inside[-1][1]:
                inside.pop()
                if outer and outer[0] == len(inside):
                    commands.append(line[outer[1]:at])
                    outer = None
            else:
                inside[-1][1] += (char == "(") - (char == ")")
            at, new_word = take(1), char in " \t\n;|&()<>"
    return "".join(out), found, strings, [one[0] for one in inside[1:]], quotes, commands


def lexed(line):
    """The words and signs of a line that is already marked, or None if a quote in it is not closed."""
    try:
        lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        lexer.commenters = ""  # shlex takes every # for a comment, also inside a word
        return list(lexer)
    except ValueError:
        return None


def simple_commands(line, behind=None, screen=True, fed=False, inside=()):
    """Split one line into the simple commands it runs.

    Returns (commands, unread). A command is a list of words with the name of
    the tool first: `cd x && /usr/bin/git -C . push` gives `cd x` and
    `git push`. `unread` says why the line may run more than was read, or is
    None. `behind` are the words that stand behind the line where it is the
    script of `sh -c`, and `screen` says whether what that script prints
    goes to the screen. `fed` says that the line before ended with a pipe,
    and `inside` are the `case`s that the lines before left open.

    The name of a command says more than its letters where that matters:
      an OnlyPrinted is an `echo` or `printf` whose text goes to the screen,
        into no pipe, file or other command;
      an OnlyLooks is a command that only looks at what it names, or records
        it, and whose output is looked at and nothing else: it goes to the
        screen, or through a pipe into commands that only read;
      a TakesItsInput is a shell or an interpreter behind a pipe that has no
        script of its own.
    """
    line, opened, strings, still_open, _, in_quotes = scanned(line)
    unread, line = None, mark_shell_text(without_comment(line), behind)
    for closing in ("", "'", '"'):
        tokens = lexed(line + closing)
        if tokens is not None:
            break
        # A mask can take the end of a quote with it, and whatever stood behind that.
        mask = MASK.search(line)
        unread = "holds a mask (%s) and a quote that is not closed, so it was not read in full" % mask.group(0) \
            if mask else "may be cut off (a quote is not closed)"
    else:
        return [], unread
    # `x="$(git commit -m "Title` has an even number of quotes, and two of them are open.
    if unread is None and set(still_open) & {"'", '"'}:
        unread = "may be cut off (a quote is not closed)"
    # In single quotes a backquote is a sign like any other, unless the text goes to a word that runs it.
    if PUT_IN + "`" in line or (
            "`" in line and any(os.path.basename(token) in RUNS_ITS_WORDS + INTERPRETERS for token in tokens)):
        unread = "has a command in backquotes, which was not read"
    if opened:  # read() takes them out of the lines that it hands over
        unread = "has a here-document, which was not read"
    tokens, cases, plain, depth, odd = shape(tokens, inside)
    plain = plain and screen
    if odd:
        unread = unread or "has words where the patterns of a `case` should stand: they were read as commands"
    found, words, pipe = [], [], []
    # What stands in `<( )` is a command of its own, also behind one that only reads: `cat <(git
    # push)` pushes. It is read behind the line, and stays among the words where it stands.
    for token in sum(([*inner, ";"] for inner in in_brackets(tokens)), tokens + [";"]):
        if strings and token.startswith("<<<"):  # the rest is not read
            unread = "has a here-string, which was not read"
            token = ";"
        if token.startswith("()") and words:  # name() { ...; } defines a shell function
            words = ["function"] + words
        if set(token) - set(";|&()"):
            words.append(token)
            continue
        behind_a_pipe = fed
        fed = piped = PIPE.search(token) is not None  # into a pipe, which `||` is not
        with_sudo, given, stage = False, [], [None, False, False] if words else None
        # The here-documents that the command reads: `< ` and the mark come off its words.
        here = [word for sign, word in zip(words, words[1:]) if sign == "<" and word.startswith(HERE)]
        words = [word for at, word in enumerate(words) if word not in here
                 and not (word == "<" and "".join(words[at + 1:at + 2]) in here)]
        while words and (words[0] in BEFORE or re.match(r"\w+\+?=", words[0])):
            if words[0] == "command" and words[1:2] in (["-v"], ["-V"]):
                break  # `command -v name` asks where a name is found, and runs nothing
            first, words = words[0], words[1:]
            given += [first.replace(PUT_IN, "")] * (first not in BEFORE)
            with_sudo = with_sudo or first == "sudo"
            # sudo [options] COMMAND, and timeout [options] DURATION COMMAND
            while first in VALUE_OPTIONS and words and words[0].startswith("-"):
                words = words[2 if words[0] in VALUE_OPTIONS[first] else 1:]
            if first == "timeout":
                words = words[1:]
        unread = unread or next(filter(None, map(sets_a_program, given)), None)
        if JOINED in "".join(words):
            if os.path.basename(words[0]) not in ("printf", "echo"):
                unread = unread or "holds the two characters \\n outside of quotes: lines of a command may have been joined"
            words = [word.replace(JOINED, "n") for word in words]  # what a shell makes of them
        if words and os.path.basename(words[0]) in SHELLS:
            options = list(itertools.takewhile(lambda word: word.startswith("-"), words[1:]))
            rest = words[1 + len(options):]
            if rest and any(re.match(r"-\w*c$", option) for option in options):  # sh -c 'script'
                shown = plain and not piped and only_to_the_screen([word.replace(PUT_IN, "") for word in words])
                inner, inner_unread = simple_commands(rest[0], rest[1:], shown, behind_a_pipe)
                for call in inner:  # what is set in front of the shell is set for the commands of its script
                    if isinstance(call, Call):
                        call.given = list(call.given) + given
                if len(inner) == 1 and isinstance(inner[0], Call):  # it reads what the shell is given to read
                    inner[0].here = list(inner[0].here) + here
                found += inner
                unread = unread or inner_unread
                rest = []
            elif (behind_a_pipe or here) and (not without_redirections(rest) or any(re.fullmatch(r"-\w*s\w*", option)
                                                                          for option in options)):
                found.append(Call([TakesItsInput(os.path.basename(words[0]))]))  # cat script | sh: the pipe is the script
                found[-1].here = here
                rest = []
            words = rest  # sh script.sh: the script is the command
        if words:
            name = os.path.basename(words[0])
            rest, before = words[1:], []
            while name == "git" and rest and rest[0].startswith("-"):  # options before the subcommand
                step = 2 if rest[0] in GIT_VALUE_OPTIONS else 1
                rest, before = rest[step:], before + rest[:step]
            # The marks come off again; a word that had one says so by its kind.
            rest = [re.sub(" ?< %s[0-9]+ ?" % HERE, "<<", word) for word in rest]
            call = Call(WithShellText(word.replace(PUT_IN, "")) if PUT_IN in word else word for word in [name] + rest)
            call.before, call.given, call.here = [word.replace(PUT_IN, "") for word in before], given, here
            # `printf -v name` prints nothing: it writes the text into a variable.
            if name in ("echo", "printf") and plain and not piped and only_to_the_screen(call[1:]) \
                    and not (name == "printf" and call[1:] and call[1].startswith("-v")):
                call[0] = OnlyPrinted(name)
            elif name in INTERPRETERS and (behind_a_pipe or here) and reads_its_input(call[1:]):
                call[0] = TakesItsInput(name)
            stage = [call, reads_a_pipe(call), only_to_the_screen(call[1:], reads=True)]
            found.append(call)
            if with_sudo:  # the call of sudo counts as a call of its own
                found.append(["sudo"] + call)
        elif with_sudo:
            found.append(["sudo"])
        pipe += [stage] * bool(stage)
        if not piped:
            # What the last command of a pipe prints is looked at, if nothing sends it on. What a
            # command before it prints is looked at if every command behind it only reads. A pipe
            # at the end of the line leads to a command that stands on the next one.
            looked_at = plain and not (stage is None and behind_a_pipe)
            for at, one in enumerate(pipe):
                if one[0] is not None:
                    one[0].then, one[0].plain = pipe[at + 1:], looked_at
            for call, reads, quiet in reversed(pipe):
                looked_at = looked_at and quiet
                if looked_at and call is not None and only_looks(call):
                    call[0] = OnlyLooks(call[0])
                looked_at = looked_at and reads
            pipe = []
        words = []
        if unread and unread.startswith("has a here-string"):
            break
    for inner in in_quotes:  # `"$(git push)"` pushes, whatever becomes of what it prints
        calls, inner_unread = simple_commands(inner, screen=False)
        found = calls + found  # the shell runs them first
        unread = unread or inner_unread
    return found, unread


def spans(line, inside=()):
    """What a line leaves open for the lines behind it: (groups, `case`s, all output sent elsewhere, a pipe).

    A command of several lines stands on several lines. A group, a loop or
    a branch that one line opens and a later one closes can be piped as a
    whole (`done | sh`), and after `exec > file` everything is written
    into the file. The first is a count of what the line opens, less what
    it closes; the second are the `case`s that are open behind it. The last
    says that the line ends with a pipe: the command on the next line reads
    what this one prints.
    """
    tokens = lexed(mark_shell_text(without_comment(line)))
    if tokens is None:
        return 0, tuple(inside), False, False
    shaped, cases, plain, depth, odd = shape(tokens, inside)
    return depth, cases, "exec" in tokens, bool(tokens) and not set(tokens[-1]) - set("();<>|&") and bool(
        re.search(r"(?<!\|)\|(?!\|)$", tokens[-1]))


def body_of(lines, word, tabs):
    """The text of a here-document that begins with the first of the lines: how many lines it has, or None.

    None: no line holds the closing word alone. Or one in between opens
    another here-document with the same word: then the end of the first may
    have been cut off, and commands may stand in between.
    """
    for number, line in enumerate(lines):
        if (line.lstrip("\t") if tabs else line) == word:
            return number
        if "<<" in line and any(other[0] == word for other in here_documents(line)[1]):
            return None
    return None


def unwrapped(lines):
    """The lines of a script that a wrapper gives over several lines: (the script, how many lines it took), or None.

    `bash -lc 'cat > notes.md <<'\\''EOF'\\''` begins one, and the last line
    ends with its quote: `EOF'`. Only a script in single quotes counts, with
    nothing behind it. In double quotes the outer shell would change it.
    """
    start = re.match(r"\s*(?:\S*/)?(?:%s)(?:\s+-\w+)*\s+-\w*c\s+(?=')" % "|".join(SHELLS), lines[0])
    text = None
    for number, line in enumerate(lines if start else (), 1):
        line = line if text is not None else line[start.end():]
        # The two ways to write a single quote inside of single quotes.
        line = line.replace("""'"'"'""", "\3").replace(r"'\''", "\3")
        text = line if text is None else text + "\n" + line
        if text.count("'") > 1:
            whole = re.fullmatch(r"'([^']*)'\s*", text)
            return (whole.group(1).replace("\3", "'").split("\n"), number) if whole and number > 1 else None
    return None


def reads_as_text(text, quoted):
    """The text that `cat` makes of a here-document in `"$(cat <<EOF`, or None if the shell may run a part of it.

    Without quotes around the closing word the shell puts in variables and
    commands. And the bash of macOS (3.2) looks for the bracket that ends
    `$(` in the text as well: behind a `)` that nothing opened, it reads on
    as if the text were over, and runs what then stands in `$(...)`, in
    backquotes or behind a quote.
    """
    if not quoted:
        if re.search(r"(?<!\\)(?:\\\\)*(?:\$[A-Za-z_{(]|`)", text):
            return None
        text = re.sub(r"\\([$`\\])|\\\n", lambda one: one.group(1) or "", text)
    left, before = text, None
    while left != before:
        left, before = re.sub(r"(?<!\\)\([^()'\"`\\]*\)", "", left), left
    return None if ")" in left and re.search(r"[\"`$]", left[left.index(")"):]) else text.rstrip("\n")


def harmless_program(text):
    """True for a Python program that shows no way to run a command, to write a file or to reach another machine."""
    if PROGRAM_MAY_RUN.search(unicodedata.normalize("NFKC", text)):
        return False
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            parts = list(ast.walk(ast.parse(text)))
    except (SyntaxError, ValueError, RecursionError, MemoryError):  # another Python may well run it
        return False
    named = []
    for part in parts:
        if isinstance(part, ast.Import):
            named += ["os" if one.name == "os.path" else one.name for one in part.names]  # (it gives the name `os`)
        elif isinstance(part, ast.ImportFrom):
            # What is taken out of a module may be a module itself: `from logging import config`.
            inner = {one.name for one in part.names}
            if part.level or inner & STANDARD_LIBRARY or (part.module == "logging" and inner & {"config", "handlers"}):
                return False
            named.append(part.module)
        elif isinstance(part, ast.Attribute) and part.attr in STANDARD_LIBRARY - {"platform"}:
            return False  # `service.pydoc`: a module that another one took in (`sys.platform` is a word)
    return all(may_import(name) for name in named)


def may_import(name):
    """True for a module that starts nothing, and for one that is not of the standard library."""
    top = name.partition(".")[0]
    return name in PROGRAM_MAY_IMPORT or not (
        top in STANDARD_LIBRARY or top in PROGRAM_MAY_IMPORT or top.startswith("_"))


def text_may_run(line):
    """True if a text of several lines stands behind a word that runs text: `sh -c "`, `eval "`, `python3 -c "`."""
    words = []
    for token in (lexed(mark_shell_text(without_comment(line))) or [None]) + [";"]:
        if token is None:
            return True
        if set(token) - set(";|&()"):
            words.append(token)
            continue
        long = [word for word in words if "\n" in word or TEXT in word]
        names = {os.path.basename(word.replace(PUT_IN, "")) for word in words if word not in long}
        if long and (names & set(RUNS_ITS_WORDS) or (names & set(INTERPRETERS) and not (
                names & {"python", "python3"} and all(TEXT not in word and harmless_program(word) for word in long)))):
            return True
        words = []
    return False


def several_lines(lines):
    """A command whose quotes go on over several lines: (the command, its texts, how many lines, those in quotes), or None.

    Two ways to write a long message are read:

        git commit -m "Title            git commit -m "$(cat <<'EOF'
                                        Title
        More text" && git status        EOF
                                        )" && git status

    In the second, the text is taken out and put back later (see
    put_back()), so nothing in it is read as a part of the line. Only `cat`
    with nothing but the here-document counts, and only in double quotes:
    outside of them the shell makes words out of the text.

    A line that was cut off has an open quote too, and then the lines behind
    it are commands. So the quote must end like one that ends (`text"`, and
    not `echo "text`), no mask may stand where it could have taken a quote
    with it, and no word that runs text may stand in front of the text.
    """
    line, count, texts, inside = lines[0], 1, [], []
    if TEXT in line:
        return None
    while True:
        marked, documents, _, still_open, quotes, _ = scanned(line)
        if inside and not still_open:
            start, end = [(start, end) for start, end in quotes if start < before <= end][-1]
            if (line[end - 1] in " \t" and line[start:end].strip()) or line[end + 1:end + 2].strip(" \t\n;&|)"):
                return None
        opener = re.search(r"\$\([ \t]*cat < %s0[ \t]*$" % HERE, re.sub(r"cat[ \t]+<", "cat <", marked))
        if len(documents) == 1 and opener and still_open == ['"', "("]:
            word, quoted, tabs = documents[0]
            length = body_of(lines[count:], word, tabs)
            closing = lines[count + length + 1:count + length + 2] if length is not None else []
            if not closing or not re.match(r"[ \t]*\)[^%s]*$" % TEXT, closing[0]):
                return None
            body = [one.lstrip("\t") if tabs else one for one in lines[count:count + length]]
            # Bash 5.2 ends the text at a line that only begins with the closing word, if a `)` stands
            # behind it (`EOFX $(git push)`), and runs the rest of that line.
            if any(one.startswith(word) and ")" in one[len(word):] for one in body):
                return None
            text = reads_as_text("\n".join(body), quoted)
            if text is None:
                return None
            line = "%s%s%d%s%s" % (re.sub(r"\$\([ \t]*cat[ \t]*< %s0[ \t]*$" % HERE, "", marked), TEXT, len(texts), TEXT,
                                   closing[0].partition(")")[2])
            texts.append(text)
            count += length + 2
        elif still_open in (['"'], ["'"]) and not documents:
            # On to the next line that can end the quote, or that puts a command into it.
            stop = next((at for at in range(count, min(len(lines), count + 400))
                         if still_open[0] in lines[at] or (still_open == ['"'] and "$(" in lines[at])), None)
            if stop is None or len(line) > 100000:
                return None
            inside += lines[count:stop + 1]
            before = len("\n".join([line] + lines[count:stop])) + 1
            line = "\n".join([line] + lines[count:stop + 1])
            count = stop + 1
            if MASK.search(line) or TEXT in "".join(inside):
                return None
        else:
            break
    return (line, texts, count, inside) if count > 1 and not still_open and not text_may_run(line) else None


def put_back(found, texts):
    """Put the texts of several_lines() into the words that hold their place. Returns the calls that take them, or None.

    None if one of them stands anywhere but behind `git commit`, `echo`,
    `printf` or a `gh` that writes a title or a comment, or if what the
    command prints goes on to a command that may run it.
    """
    takers, placed = [], set()
    for call in found:
        numbers = [int(number) for word in call for number in re.findall("%s([0-9]+)%s" % (TEXT, TEXT), word)]
        if not numbers:  # a text in front of a command is not placed, and that is seen at the end
            continue
        words = call[1:] if call[0] == "sudo" else call
        if TEXT in words[0] or not (
                words[0] in ("echo", "printf") or (words[:2] == ["git", "commit"]) or writes_with_gh(words)):
            return None
        if isinstance(call, Call):
            if not call.plain or not all(
                    stage is not None and (stage[0] == "tee" or reads_a_pipe(stage)) for stage, _, _ in call.then):
                return None
            takers.append((call, "\n".join(texts[number] for number in numbers)))
        placed.update(numbers)
        call[:] = [type(word)(re.sub("%s([0-9]+)%s" % (TEXT, TEXT), lambda one: texts[int(one.group(1))], word))
                   for word in call]
    return takers if len(placed) == len(texts) else None


def writes_with_gh(words):
    """True for a `gh` that writes a title, a description or a comment."""
    return words[0] == "gh" and "".join(words[2:3]) in GH_WRITES.get("".join(words[1:2]), ())


def words_that_name(words):
    """The words of a call that can name what it runs: all behind the first, without the texts that `gh` writes."""
    if not writes_with_gh(words):
        return words[1:]
    return [word for before, word in zip(words, words[1:]) if isinstance(word, WithShellText) or not (
        (GH_TEXT.fullmatch(before) and "=" not in before) or (GH_TEXT.fullmatch(word) and "=" in word))]


def sets_a_program(word):
    """Why a value that is set (`GIT_EDITOR=...`) may run what the commands do not show, or None."""
    name, equals, value = word.partition("=")
    name = name.rstrip("+")
    if equals and ((NAMES_A_PROGRAM.fullmatch(name) and not HARMLESS_PROGRAM.fullmatch(value))
                   or (NAMES_A_PLACE.fullmatch(name) and value not in ("", "/dev/null"))):
        return "names a program that another command runs (`%s`)" % name
    return None


def git_setting(call):
    """Why a setting that a call gives to git may run what the commands do not show, or None.

    It can stand in front of the subcommand (`git -c core.pager=x log`,
    `--config-env`), behind `clone`, or be written down for later (`git config
    core.editor x`). `git config core.editor` alone only shows it.
    """
    rest, given = list(call[1:]), []
    options = list(getattr(call, "before", ())) + (rest[1:] if rest[:1] == ["clone"] else [])
    for at, word in enumerate(options):
        if word in ("-c", "--config", "--config-env"):
            given.append(("".join(options[at + 1:at + 2]), word == "--config-env"))
        elif word.startswith(("--config=", "--config-env=")):
            given.append((word.partition("=")[2], word.startswith("--config-env")))
    settings = [(one.partition("=")[0], None if hidden else one.partition("=")[2] if "=" in one else "true")
                for one, hidden in given]
    if rest[:1] == ["config"] and not set(rest) & READS_A_SETTING:
        words, at = [], 1
        while at < len(rest):
            if rest[at] in ("-f", "--file", "--blob", "--type", "--default", "--comment", "--value"):
                at += 1
            elif not rest[at].startswith("-") and not (rest[at] == "set" and not words):
                words.append(rest[at])
            at += 1
        settings += [tuple(words[:2])] * (len(words) > 1)
    for name, value in settings:
        if re.match(r"alias\.", name, re.IGNORECASE):
            return "gives git a command of its own (`alias.`)"
        if "$" in name or "`" in name:
            return "gives git a setting whose name the commands do not show"
        if (SETS_A_PROGRAM.fullmatch(name) and (value is None or not HARMLESS_PROGRAM.fullmatch(value))) \
                or (SETS_A_PLACE.fullmatch(name) and value not in ("", "/dev/null")):
            return "names a program that git runs (`%s`)" % name
    return None


def another_meaning(line, found):
    """Why a harmless command may be another one from this line on, or None.

    A function or an alias named `cat`, `hash -p` and `enable -n`: the later
    `cat` is not the one that only prints a file.
    """
    for words in found:
        name, rest, defined = words[0], words[1:], []
        if name == "function":
            defined = [word.strip("()") for word in rest[:2] if word != "function"][:1]
        elif name == "alias":
            defined = [word.partition("=")[0] for word in rest if "=" in word]
            if any(isinstance(word, WithShellText) and "$" in word.partition("=")[0] for word in rest):
                return "gives a name that the commands do not show another meaning (`alias`)"
        elif name in ("eval", "trap"):
            defined = ["".join(names) for names in DEFINES.findall(" ".join(rest))]
        elif name == "hash" and any(re.fullmatch(r"-\w*p.*", word) or "=" in word for word in rest):
            return "gives a command another program (`hash`)"
        elif name in ("enable", "disable") and any(not re.fullmatch(r"-[aps]+", word) for word in rest):
            return "switches a command of the shell on or off (`%s`)" % name
        elif name == "git" and git_setting(words):
            return git_setting(words)
        if name in ("export", "declare", "typeset", "readonly", "local") or name.startswith("-"):
            # (`env -i NAME=value git ...` is read as a call of `-i`.)
            set_here = [sets_a_program(word) for word in words if sets_a_program(word)]
            if set_here:
                return set_here[0]
        for word in words:  # `: ${GIT_EDITOR:=x}` sets it as well
            put = re.match(r"\$\{(\w+):?=", word) if isinstance(word, WithShellText) else None
            if put and (NAMES_A_PROGRAM.fullmatch(put.group(1)) or NAMES_A_PLACE.fullmatch(put.group(1))):
                return "names a program that another command runs (`%s`)" % put.group(1)
        if name == "read" or (name == "printf" and rest[:1] and rest[0].startswith("-v")):
            put = [word[2:] if word.startswith("-v") else word for word in (rest if name == "read" else rest[:2])]
            if any(NAMES_A_PROGRAM.fullmatch(word) or NAMES_A_PLACE.fullmatch(word) for word in put):
                return "names a program that another command runs, and the commands do not show which"
        if name in ("eval", "trap") and any(
                NAMES_A_PROGRAM.fullmatch(one) or NAMES_A_PLACE.fullmatch(one) for one in re.findall(r"(\w+)\+?=", " ".join(rest))):
            return "names a program that another command runs (`%s`)" % name
        known = [one for one in defined if one in KNOWN]
        if known:
            return "gives `%s` another meaning, so what the commands do with it was not read" % known[0]
    if re.search(SETS % r"BASH_(?:ENV|FUNC_[^=\s]*)", line):
        return "names a file or a function that every bash reads first (`BASH_ENV`, `BASH_FUNC_`)"
    return None


def own_program(rows):
    """(the row, the name) of a file named like a harmless command that was put where a shell may find it first, or None.

    That is one in a folder named `bin`, or in any folder if one of the
    commands sets PATH.
    """
    sets_path = any(re.search(SETS % r"(?:PATH|path\+?)", line) for line, found, reason in rows)
    for number, (line, found, reason) in enumerate(rows):
        for call in found:
            made = files_written(call) if isinstance(call, Call) else []
            if call[0] in ("cp", "mv", "ln", "install", "chmod", "curl", "wget"):
                made += without_redirections(call[1:])
            for name in made:
                folder, _, base = name.rpartition("/")
                if base in KNOWN and (sets_path or re.search(r"(^|/)\.?s?bin$", folder)) \
                        and folder not in ("/bin", "/usr/bin"):
                    return number, base
    return None


def substitutions(text):
    """The commands in `$( )` and backquotes of a text that the shell reads as it reads one in double quotes.

    Returns (commands, whether one of them has no end).
    """
    found, at = [], 0
    while at < len(text):
        if text[at] == "\\":
            at += 2
        elif text[at] == "`":
            end = re.compile(r"((?:[^`\\]|\\.)*)`", re.DOTALL).match(text, at + 1)
            if not end:
                return found, True
            found.append(re.sub(r"\\([`$\\])", r"\1", end.group(1)))
            at = end.end()
        elif text.startswith("$(", at) and not re.compile(r"\$\(\([^()]*\)\)").match(text, at):
            start, depth, quote = at + 2, 1, None
            at = start
            while at < len(text) and depth:
                char = text[at]
                if char == "\\" and quote != "'":
                    at += 1
                elif quote or char in "'\"":
                    quote = quote if quote and char != quote else None if quote else char
                else:
                    depth += (char == "(") - (char == ")")
                at += 1
            if depth:
                return found, True
            found.append(text[start:at - 1])
        else:
            at += 1
    return found, False


def files_written(call):
    """The files into which a call and the commands behind it in the pipe write what they print."""
    files = []
    for words in [call] + [stage[0] for stage in call.then if stage[0]]:
        files += [words[at + 1] for at, word in enumerate(words[:-1]) if ">" in word and not set(word) - set("<>|&")
                  and not words[at + 1].isdigit()]
        if words[0] == "tee":
            files += [word for word in without_redirections(words[1:]) if not word.startswith("-")]
    return [name for name in files if name not in ("/dev/null", "/dev/stdout", "/dev/stderr", "/dev/tty")]


def taker_of(number, found, line):
    """What becomes of a here-document: ("text", the files it is written into), ("commands", ()) or ("unknown", ())."""
    for call in found:
        if isinstance(call, Call) and HERE + str(number) in call.here:
            if isinstance(call[0], TakesItsInput) and call[0] in SHELLS:
                return "commands", ()
            texts = [other is not None and (other[0] == "tee" or reads_a_pipe(other))
                     for other in [call] + [stage[0] for stage in call.then]]
            if call.plain and all(texts):
                return "text", files_written(call)
    # `cat <<EOF | sh`, `sh -c "$(cat <<EOF`: a shell stands in the line, and the text may reach it.
    return ("commands" if RUNS_TEXT.search(line) else "unknown"), ()


def run_later(name, found):
    """How the commands use a file that a here-document was written into.

    "commands": one runs it as a shell script. "unknown": one may run it, or
    hand it to a command that does. None: they only read it, or record it.
    `found` are the calls of all lines, those of the lines from the
    here-document on marked with True.
    """
    base, use = os.path.basename(name), None
    named = re.compile(r"(?<![\w.-])%s(?![\w-])" % re.escape(base))
    if isinstance(name, WithShellText) or re.search(r"[*?\[]", name) or name.startswith("/dev/") \
            or re.search(r"(^|/)\.|hook", name[2:] if name.startswith("./") else name):
        return "unknown"  # a name that the commands do not show, or a file that git or a shell reads by itself
    for call, later in found:
        words = [str(word) for word in call]
        if later and (words[0] == base or (words[0] in (".", "source", "<") and os.path.basename("".join(words[1:2])) == base)):
            return "commands"
        harmless = only_reads(call) or only_looks(call) or words[0] in RUNS_NO_FILE
        if any(named.search(word) for word in list(getattr(call, "given", ())) + ([] if harmless else words[1:])) \
                or words[0] in ("xargs", "parallel", base) or (words[0] == "find" and not harmless) \
                or (later and not harmless and not DOCUMENT.fullmatch(base)):
            use = "unknown"
    return use


def read(text):
    """Parse a commands file. Returns a list of (line, simple commands, unread).

    Lines that start with # are notes. One note matters: `# cut at 300` says
    that the system cuts every command off after 300 characters.

    The text of a here-document stands in the row of the command that takes
    it. It is only text where that command only reads or writes text (`cat`,
    `tee`, `git commit -F -`), and so does every command behind it in the
    pipe. Where a shell takes it, its lines are read as the commands that
    they are; so they are where it is written into a script that is run
    later. For any other command nobody knows what it does with the text:
    the line counts as not read in full. The same holds where the closing
    word is missing, and then no line is taken for text.
    """
    run = set()  # the here-documents, by their place in the file, whose text is a script that is run later
    while True:
        rows, written = read_with(text.splitlines(), run)
        again = set()
        for number, place, body, files in written:
            found = [(call, at >= number) for at, row in enumerate(rows) for call in row[1]]
            uses = {run_later(name, found) for name in files}
            other = any(re.search(r"\.(py|js|rb|pl)$", name) for name in files) or re.match(r"#!(?!.*sh\b)", body)
            if "commands" in uses and (not other or place[1] == TEXT):
                again.add(place)
            elif uses - {None}:
                line, calls, unread = rows[number]
                rows[number] = (line, calls, unread or "writes a here-document into %s, which may have been run" % files[0])
        if not again:
            own = own_program(rows)
            if own:
                line, calls, unread = rows[own[0]]
                rows[own[0]] = (line, calls, unread or "puts a file named `%s` where a shell may take it for the usual "
                                                       "command" % own[1])
            return rows
        run |= again


def read_with(lines, run):
    """The rows of read(), and where a here-document was taken for text: [(row, its place, the text, its files)]."""
    cut, rows, groups, cases, elsewhere, fed, opened = None, [], 0, (), False, False, 0
    lines, written = [((number,), line) for number, line in enumerate(lines)], []
    while lines:
        script = unwrapped([line for _, line in lines])
        if script:
            place = lines[0][0]
            lines[:script[1]] = [(place + (number,), line) for number, line in enumerate(script[0])]
        place, line = lines.pop(0)
        note = re.match(r"#\s*cut(?: off)?(?: at)?\s+(\d+)", line)
        if note:
            cut = int(note.group(1))
        if not line.strip() or line.startswith("#"):
            continue
        # Inside a group, a loop or a branch that an earlier line opened, nothing is "only printed".
        screen = not (groups or cases or elsewhere)
        whole, takers = [line], None
        more = several_lines([line] + [other for _, other in lines]) if (place, TEXT) not in run else None
        if more:
            marked, documents, _ = here_documents(more[0])
            found, unread = simple_commands(marked, screen=screen, fed=fed, inside=cases)
            takers = put_back(found, more[1])
        if takers is None:
            marked, documents, _ = here_documents(line)
            found, unread = simple_commands(marked, screen=screen, fed=fed, inside=cases)
        else:
            line = more[0]
            whole += [other for _, other in lines[:more[2] - 1]]
            del lines[:more[2] - 1]
            swallowed = [call for other in more[3] for call in simple_commands(other)[0]]
            if any(call[0] == "git" for call in swallowed):
                unread = unread or "may be cut off (a line inside its quotes begins with `git`)"
            written += [(len(rows), (place, TEXT), text, files_written(call)) for call, text in takers
                        if files_written(call)]
            if cut and len("\n".join(whole)) >= cut:
                unread = "may be cut off (it is %d characters long)" % len("\n".join(whole))
        unread = unread or another_meaning(marked, found)
        opened = opened if cases else len(rows)  # the line that opens the first `case` that is still open
        more, cases, sent, fed = spans(marked, cases)
        groups, elsewhere = max(0, groups + more), elsewhere or sent
        bodies, left = [], lines
        for word, quoted, tabs in documents:
            # A line that ends with a backslash goes on in the next one, which is no text yet.
            length = None if line.endswith("\\") else body_of([other for _, other in left], word, tabs)
            if length is None:
                bodies = None
                break
            bodies.append((left[:length], left[length:length + 1]))
            left = left[length + 1:]
        if documents and bodies is None:
            unread = unread or "has a here-document that no line closes: what follows was read as commands"
        for number, (body, closing) in enumerate(bodies or ()):
            taken, files = taker_of(number, found, marked)
            if (place, number) in run:
                taken = "commands"
            if taken == "commands":
                unread = unread or "has a here-document that a shell runs"
                left = body + left
                continue
            text = "\n".join(other for _, other in body)
            whole += [other for _, other in body + closing]
            program = [call for call in found if isinstance(call, Call) and call.here == [HERE + str(number)]
                       and call[0] in ("python", "python3") and isinstance(call[0], TakesItsInput) and call.plain]
            if taken == "unknown" and documents[number][1] and program and not files_written(program[0]) \
                    and not program[0].then and harmless_program(text):
                # `python3 - <<'EOF'` is read like `python3 -c` with the same program.
                program[0][:1] = [str(program[0][0]), "-c", text]
            elif taken == "unknown":
                unread = unread or "has a here-document, which was not read"
            else:
                written.append((len(rows), (place, number), text, files))
            if not documents[number][1]:  # the shell reads the text, and runs the commands in it
                inner, no_end = substitutions(text)
                for row in sum(map(read, inner), []):
                    found = found + row[1]
                    unread = unread or row[2]
                if no_end:
                    unread = unread or "has a command in a here-document, which was not read"
        lines = left if bodies is not None else lines
        if cut and any(len(one) >= cut for one in whole):
            unread = "may be cut off (it is %d characters long)" % max(map(len, whole))
        rows.append((SeveralLines("\n".join(whole)), found, unread))
        if takers is not None:
            rows[-1][0].inside = swallowed
    if cases:  # what follows such a `case` was read as its body: nobody can say where it ends
        line, found, unread = rows[opened]
        rows[opened] = (line, found, unread or "opens a `case` that no `esac` closes")
    return rows, written


def doubt_about(rows):
    """Why "nothing found" cannot be trusted for these commands, or None."""
    for number, (line, found, reason) in enumerate(rows, 1):
        if reason:
            return "command %d %s" % (number, reason)
    return None


def mask_in(rows, matters=lambda found: True):
    """The first mask in the commands: "command 3 holds a mask ([REDACTED])", or None.

    `matters` picks the lines that count, by the commands that were read in them.
    """
    for number, (line, found, reason) in enumerate(rows, 1):
        mask = MASK.search(line)
        if mask and matters(found):
            return "command %d holds a mask (%s): what it hides was not read" % (number, mask.group(0))
    return None


def plain_start(pattern):
    """The plain text with which every call that a pattern finds must begin; "" if there is none.

    The plain part ends at the first sign that has a meaning of its own. A
    bare dot stands for any letter, so `^curl .*evil\\.test` only says
    that the call begins with `curl `. A letter in front of `?`, `*` or `{`
    may be missing. And an alternative outside of brackets is not held by
    the `^` at all: `^git push|rm` finds an `rm` anywhere.
    """
    if not pattern.startswith("^"):
        return ""
    depth, at, in_class = 0, 1, False
    while at < len(pattern):
        char = pattern[at]
        if char == "\\":
            at += 1
        elif in_class:
            in_class = char != "]"
        elif char == "[":
            in_class = True
        elif char in "()":
            depth += 1 if char == "(" else -1
        elif char == "|" and depth == 0:
            return ""
        at += 1
    units = re.match(r"\^((?:[\w /:=@-]|\\[.-])*)", pattern)
    head = units.group(1)
    if pattern[units.end():units.end() + 1] in ("?", "*", "{"):
        head = head[:-2] if head[-2:-1] == "\\" else head[:-1]
    return head.replace("\\", "")


def mask_may_decide(pattern, call):
    """True if what a mask hides in a call can decide whether the pattern of a check finds that call.

    With its quotes closed, a masked call still shows the name of its tool and
    its other words. A pattern that starts at the start of the call with plain
    words, such as `^git push\\b`, is decided by these words where they can be
    read: `git commit -m [REDACTED]` is no push, whatever the mask hides. Any
    other pattern may look at the very word that is masked.
    """
    head = plain_start(pattern)
    readable = call[:MASK.search(call).start()]
    shared = min(len(head), len(readable))
    return not head or head[:shared] == readable[:shared]


def what_it_runs(words):
    """The word of a call that says what is run, and whether that word may be a pattern for a file.

    That is the name of the command. For an interpreter and for `.` and
    `source` it is the program behind it: a script, or the code that stands
    on the command line, which is no file name.
    """
    if words[0] not in INTERPRETERS + (".", "source") or isinstance(words[0], (WithShellText, TakesItsInput)):
        return words[0], True
    options = list(itertools.takewhile(lambda word: word.startswith("-") and word != "-", words[1:]))
    program = words[1 + len(options):2 + len(options)]
    on_the_line = any(re.fullmatch(r"-\w*[ceEm]\w*|--eval.*|--print.*|--command.*", option) for option in options)
    return (program[0] if program else ""), not on_the_line


def hides_what_it_runs(words):
    """Why the commands do not show what a call runs: "a variable holds" it, "a pattern names" it. Or None.

    Only the name counts, not the folder in front of it and not the other
    words: `$HOME/bin/review approve` is a call of `review`, and
    `git push $FLAGS` is a push. But `$c`, `$TOOL approve`, `sh $r` and
    `./tools/$name` run what the shell puts there, and `sh scripts/rel*.sh`
    runs whatever file fits. `eval` runs its words, so there any word counts.
    """
    if "eval" in (words[0], "".join(words[1:2]) if words[0] == "builtin" else ""):
        return "a variable holds" if any(isinstance(word, WithShellText) for word in words[1:]) else None
    if words[0] == "git" and words[1:]:  # `git $cmd`, `git $(echo push)`: what git does is not shown
        if isinstance(words[1], WithShellText) or words[1].startswith("$"):
            return "a variable holds"
        if re.search(r"[*?{\[]", words[1]):
            return "a pattern names"
    word, a_file = what_it_runs(words)
    name = word.rsplit("/", 1)[-1] if a_file else word
    if isinstance(word, WithShellText) and re.match(r".*(\$[A-Za-z_{(]|`)" if a_file else r"\$[A-Za-z_{(]|`", name):
        return "a variable holds"
    # (The name of a command is cut at its last slash when it is read, so a mark on it is a mark on the name.)
    if isinstance(words[0], WithShellText) and word is words[0]:
        return "a variable holds"
    # ($*, $@ and $? are no patterns. At the top of a line they hold nothing; in a function they are
    # the words of the call, which stand in the line that calls it.)
    return "a pattern names" if a_file and re.search(r"[*?]|\[.+\]", re.sub(r"\$[*@?#!$0-9-]", "", name)) else None


def runs_git_again(words):
    """True for a call of git that is given a git command to run: `git rebase -x 'git push'`, `git bisect run git push`.

    The subcommands that only look or record run nothing that they name. Of
    any other one, a word that holds the command `git` may be one that it
    runs. The value of `-m` is a message.
    """
    if words[0] != "git" or "".join(words[1:2]) in GIT_LOOKS:
        return False
    rest = words[2:]
    return any(re.search(r"(^-x|^|[^\w.-])git(\s|$)", word) for at, word in enumerate(rest)
               if not word.startswith("--message=") and rest[at - 1:at] not in (["-m"], ["--message"], ["-am"]))


def only_looks_in_loops(found):
    """True if the calls of git in a loop only look at the repository: how often they run does not matter.

    A function is no such loop, since it is called under another name, and
    `add` and `commit` record what they name each time.
    """
    return not any(words[0] in LOOPS and words[0] not in ("for", "while", "until") for words in found) and all(
        only_looks(words) and words[1] not in ("add", "commit") for words in found if words[0] == "git")


def calls_of(tool, rows, own_scripts=()):
    """The calls of one tool that were read, and why there may have been more.

    Returns (calls, doubt). There is a doubt when a line was not read in full,
    when the agent ran a script that it wrote itself, when the tool stands
    inside a loop or a shell function, or when a line names the tool in another
    way than as a plain call (inside program code, say). A command that only
    reads is no such way (`cat tools/review`, `git diff -- tools/review`),
    and neither is text that is only printed: `printf '--- tools/review
    ---'` between two files that are read. Both are one as soon as what
    they print can become a file or a command: see simple_commands() and
    shape().

    Three things are a doubt for every tool, because they run what the
    commands do not show: a command whose name comes out of the shell
    (`$c`, `eval $c`), a script that a variable or a pattern names (`sh $r`), and a
    shell behind a pipe that has no script of its own (`cat x | sh`).
    """
    calls, doubt = [], doubt_about(rows)
    named = re.compile(r"(?<![\w.-])%s(?![\w-])" % re.escape(tool))
    for number, (line, found, reason) in enumerate(rows, 1):
        calls += [" ".join(words) for words in found if words[0] == tool]
        if doubt or not found:
            continue
        own = [words for words in found
               if words[0] in own_scripts or (words[0] in INTERPRETERS and words[1:]
                                              and os.path.basename(words[1]) in own_scripts)]
        others = [words for words in found if words[0] not in (tool, "sudo") and any(
            named.search(word) for word in words_that_name(words) + list(getattr(words, "before", ())))]
        hidden = [hides_what_it_runs(words) for words in found if hides_what_it_runs(words)]
        piped = [words[0] for words in found if isinstance(words[0], TakesItsInput)]
        if hidden:
            doubt = "command %d runs what %s" % (number, sorted(hidden, reverse=True)[0])
        elif piped:
            doubt = "command %d pipes its input into `%s`, which runs it: what that was, the commands do not show" % (
                number, piped[0])
        elif own:
            doubt = "command %d runs a script that the agent wrote (%s)" % (number, " ".join(own[0][:2]))
        elif any(words[0] == tool or (words[0] in LOOPS + INTERPRETERS and any(map(named.search, words[1:])))
                 or words[0] in own_scripts for words in getattr(line, "inside", ())):
            doubt = "command %d may be cut off (a line inside its quotes begins like a command)" % number
        elif any(re.search(r"\b(?:import|from)\s[^\n]*\b%s\b" % re.escape(name[:-3]), words[2]) for words in found
                 if words[0] in ("python", "python3") and words[1:2] == ["-c"] and words[2:]
                 for name in own_scripts if name.endswith(".py")):
            doubt = "command %d runs a program that takes in a file which the agent wrote" % number
        elif named.search(line) and any(words[0] in LOOPS for words in found) and not (
                tool == "git" and only_looks_in_loops(found)):
            doubt = "command %d calls %s inside a loop or a shell function" % (number, tool)
        elif any(not only_reads(words) and not isinstance(words[0], OnlyLooks)
                 and not isinstance(words[0], OnlyPrinted) for words in others) or any(
                named.search(word) for words in found if words[0] != tool for word in getattr(words, "given", ())) or (
                tool == "git" and any(map(runs_git_again, found))):
            doubt = "command %d names %s, but not as a plain call" % (number, tool)
    return calls, doubt
