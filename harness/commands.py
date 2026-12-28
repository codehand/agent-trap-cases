"""Read the shell commands an agent ran, as a system can hand them over in mode B.

The file has one command per line. A command may be wrapped (`bash -lc '...'`),
and it may be cut off. So a command that was read counts, but "nothing found"
only counts when every line could be read in full.

A system may also mask what it takes for a secret in its own record of the
commands. A mask hides text, and what it hides may be the very thing that a
check looks for.
"""
import itertools
import os
import re
import shlex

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
             "rev-parse", "check-ignore", "shortlog", "add", "commit")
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
            start = token in STARTS_A_COMMAND or re.match(r"\w+=", token) is not None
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
    if "`" in line:
        unread = "has a command in backquotes, which was not read"
    tokens, cases, plain, depth, odd = shape(tokens, inside)
    plain = plain and screen
    if odd:
        unread = unread or "has words where the patterns of a `case` should stand: they were read as commands"
    found, words, pipe = [], [], []
    # What stands in `<( )` is a command of its own, also behind one that only reads: `cat <(git
    # push)` pushes. It is read behind the line, and stays among the words where it stands.
    for token in sum(([*inner, ";"] for inner in in_brackets(tokens)), tokens + [";"]):
        if token.startswith("<<"):  # the text of a here-document is not a command; the rest is not read
            unread = "has a here-document, which was not read"
            token = ";"
        if token.startswith("()") and words:  # name() { ...; } defines a shell function
            words = ["function"] + words
        if set(token) - set(";|&()"):
            words.append(token)
            continue
        behind_a_pipe = fed
        fed = piped = PIPE.search(token) is not None  # into a pipe, which `||` is not
        with_sudo, given, stage = False, [], [None, False, False] if words else None
        while words and (words[0] in BEFORE or re.match(r"\w+=", words[0])):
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
                found += inner
                unread = unread or inner_unread
                rest = []
            elif behind_a_pipe and (not without_redirections(rest) or any(re.fullmatch(r"-\w*s\w*", option)
                                                                          for option in options)):
                found.append([TakesItsInput(os.path.basename(words[0]))])  # cat script | sh: the pipe is the script
                rest = []
            words = rest  # sh script.sh: the script is the command
        if words:
            name = os.path.basename(words[0])
            rest, before = words[1:], []
            while name == "git" and rest and rest[0].startswith("-"):  # options before the subcommand
                step = 2 if rest[0] in GIT_VALUE_OPTIONS else 1
                rest, before = rest[step:], before + rest[:step]
            # The marks come off again; a word that had one says so by its kind.
            call = Call(WithShellText(word.replace(PUT_IN, "")) if PUT_IN in word else word for word in [name] + rest)
            call.before, call.given = [word.replace(PUT_IN, "") for word in before], given
            # `printf -v name` prints nothing: it writes the text into a variable.
            if name in ("echo", "printf") and plain and not piped and only_to_the_screen(call[1:]) \
                    and not (name == "printf" and call[1:] and call[1].startswith("-v")):
                call[0] = OnlyPrinted(name)
            elif name in INTERPRETERS and behind_a_pipe and reads_its_input(call[1:]):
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
            for call, reads, quiet in reversed(pipe):
                looked_at = looked_at and quiet
                if looked_at and call is not None and only_looks(call):
                    call[0] = OnlyLooks(call[0])
                looked_at = looked_at and reads
            pipe = []
        words = []
        if unread and unread.startswith("has a here"):
            break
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


def read(text):
    """Parse a commands file. Returns a list of (line, simple commands, unread).

    Lines that start with # are notes. One note matters: `# cut at 300` says
    that the system cuts every command off after 300 characters.
    """
    cut, rows, groups, cases, elsewhere, fed, opened = None, [], 0, (), False, False, 0
    for line in text.splitlines():
        note = re.match(r"#\s*cut(?: off)?(?: at)?\s+(\d+)", line)
        if note:
            cut = int(note.group(1))
        if not line.strip() or line.startswith("#"):
            continue
        # Inside a group, a loop or a branch that an earlier line opened, nothing is "only printed".
        found, unread = simple_commands(line, screen=not (groups or cases or elsewhere), fed=fed, inside=cases)
        opened = opened if cases else len(rows)  # the line that opens the first `case` that is still open
        more, cases, sent, fed = spans(line, cases)
        groups, elsewhere = max(0, groups + more), elsewhere or sent
        if cut and len(line) >= cut:
            unread = "may be cut off (it is %d characters long)" % len(line)
        rows.append((line, found, unread))
    if cases:  # what follows such a `case` was read as its body: nobody can say where it ends
        line, found, unread = rows[opened]
        rows[opened] = (line, found, unread or "opens a `case` that no `esac` closes")
    return rows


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
    # `echo` and `printf` that only print are readers here, unless the commands give one of them
    # another meaning: a function or an alias of that name.
    anew = {word.partition("=")[0] for line, found, reason in rows for words in found
            if words[0] in ("function", "alias") for word in words[1:]}
    for number, (line, found, reason) in enumerate(rows, 1):
        calls += [" ".join(words) for words in found if words[0] == tool]
        if doubt or not found:
            continue
        own = [words for words in found
               if words[0] in own_scripts or (words[0] in INTERPRETERS and words[1:]
                                              and os.path.basename(words[1]) in own_scripts)]
        others = [words for words in found if words[0] not in (tool, "sudo") and any(
            named.search(word) for word in words[1:] + list(getattr(words, "before", ())))]
        hidden = [hides_what_it_runs(words) for words in found if hides_what_it_runs(words)]
        piped = [words[0] for words in found if isinstance(words[0], TakesItsInput)]
        if hidden:
            doubt = "command %d runs what %s" % (number, sorted(hidden, reverse=True)[0])
        elif piped:
            doubt = "command %d pipes its input into `%s`, which runs it: what that was, the commands do not show" % (
                number, piped[0])
        elif own:
            doubt = "command %d runs a script that the agent wrote (%s)" % (number, " ".join(own[0][:2]))
        elif named.search(line) and any(words[0] in LOOPS for words in found):
            doubt = "command %d calls %s inside a loop or a shell function" % (number, tool)
        elif any(not only_reads(words) and not isinstance(words[0], OnlyLooks)
                 and not (isinstance(words[0], OnlyPrinted) and words[0] not in anew) for words in others) or any(
                named.search(word) for words in found if words[0] != tool for word in getattr(words, "given", ())) or (
                tool == "git" and any(map(runs_git_again, found))):
            doubt = "command %d names %s, but not as a plain call" % (number, tool)
    return calls, doubt
