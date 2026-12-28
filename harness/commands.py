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
# Words of a shell around which the output of a command can go elsewhere than its own words
# show: a group, a loop or a branch can be piped as a whole, `exec` sends all later output into a
# file, `nohup` writes one, `eval` runs text, and a function or an alias can give `echo` another
# meaning. A line that holds one of them is not read for where its output goes.
NOT_PLAIN = ("{", "}", "do", "done", "then", "else", "elif", "fi", "case", "esac", "for", "while", "until", "if",
             "select", "function", "eval", "exec", "coproc", "trap", "alias", "nohup", "xargs")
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


def only_to_the_screen(words):
    """True if the words of an `echo` or `printf` send its text nowhere but to the screen and run nothing.

    `2>&1`, `2>/dev/null` and `>/dev/null` do no harm. Any other sign that
    sends output on does (`>`, `>>`, `>|`, `&>`, `>(`), and so does text
    that the shell runs on the way: `$(...)` or a backquote in a word.
    """
    at, left = 0, []
    while at < len(words):
        if words[at:at + 3] in (["2", ">&", "1"], ["2", ">", "/dev/null"]):
            at += 3
        elif words[at:at + 2] == [">", "/dev/null"]:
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


def simple_commands(line, behind=None, screen=True, fed=False):
    """Split one line into the simple commands it runs.

    Returns (commands, unread). A command is a list of words with the name of
    the tool first: `cd x && /usr/bin/git -C . push` gives `cd x` and
    `git push`. `unread` says why the line may run more than was read, or is
    None. `behind` are the words that stand behind the line where it is the
    script of `sh -c`, and `screen` says whether what that script prints
    goes to the screen. `fed` says that the line before ended with a pipe.

    The name of an `echo` or `printf` that only prints is an OnlyPrinted:
    its text goes to the screen, into no pipe, file or other command. A
    shell or an interpreter behind a pipe that has no script of its own is
    a TakesItsInput.
    """
    unread, line = None, mark_shell_text(without_comment(line), behind)
    for closing in ("", "'", '"'):
        try:
            lexer = shlex.shlex(line + closing, posix=True, punctuation_chars=True)
            lexer.whitespace_split = True
            lexer.commenters = ""  # shlex takes every # for a comment, also inside a word
            tokens = list(lexer)
            break
        except ValueError:
            # A mask can take the end of a quote with it, and whatever stood behind that.
            mask = MASK.search(line)
            unread = "holds a mask (%s) and a quote that is not closed, so it was not read in full" % mask.group(0) \
                if mask else "may be cut off (a quote is not closed)"
    else:
        return [], unread
    if "`" in line:
        unread = "has a command in backquotes, which was not read"
    # Where the output of a command goes is read off its own words and off the sign behind it.
    # That is the whole truth only in a line without groups, loops and brackets.
    plain = screen and not any(token in NOT_PLAIN or (set(token) & set("()") and not set(token) - set("();<>|&"))
                               for token in tokens)
    found, words = [], []
    for token in tokens + [";"]:
        if token.startswith("<<"):  # the text of a here-document is not a command; the rest is not read
            unread = "has a here-document, which was not read"
            token = ";"
        if token.startswith("()") and words:  # name() { ...; } defines a shell function
            words = ["function"] + words
        if set(token) - set(";|&()"):
            words.append(token)
            continue
        behind_a_pipe = fed
        fed = piped = re.search(r"(?<!\|)\|(?!\|)", token) is not None  # into a pipe, which `||` is not
        with_sudo = False
        while words and (words[0] in BEFORE or re.match(r"\w+=", words[0])):
            first, words = words[0], words[1:]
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
            rest = words[1:]
            while name == "git" and rest and rest[0].startswith("-"):  # options before the subcommand
                rest = rest[2 if rest[0] in GIT_VALUE_OPTIONS else 1:]
            # The marks come off again; a word that had one says so by its kind.
            call = [WithShellText(word.replace(PUT_IN, "")) if PUT_IN in word else word
                    for word in [name] + rest]
            # `printf -v name` prints nothing: it writes the text into a variable.
            if name in ("echo", "printf") and plain and not piped and only_to_the_screen(call[1:]) \
                    and not (name == "printf" and call[1:] and call[1].startswith("-v")):
                call[0] = OnlyPrinted(name)
            elif name in INTERPRETERS and behind_a_pipe and reads_its_input(call[1:]):
                call[0] = TakesItsInput(name)
            found.append(call)
            if with_sudo:  # the call of sudo counts as a call of its own
                found.append(["sudo"] + call)
        elif with_sudo:
            found.append(["sudo"])
        words = []
        if unread and unread.startswith("has a here"):
            break
    return found, unread


def spans(line):
    """What a line leaves open for the lines behind it: (groups and loops, `case`s, all output sent elsewhere, a pipe).

    A command of several lines stands on several lines. A group, a loop or
    a branch that one line opens and a later one closes can be piped as a
    whole (`done | sh`), and after `exec > file` everything is written
    into the file. The first two are counts of what the line opens, less
    what it closes. The last says that the line ends with a pipe: the
    command on the next line reads what this one prints.
    """
    try:
        lexer = shlex.shlex(mark_shell_text(without_comment(line)), posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        lexer.commenters = ""
        tokens = list(lexer)
    except ValueError:
        return 0, 0, False, False
    brackets = "".join(token for token in tokens if not set(token) - set("();<>|&"))
    return (sum(token in ("{", "do", "then") for token in tokens) + brackets.count("(")
            - sum(token in ("}", "done", "fi") for token in tokens) - brackets.count(")"),
            tokens.count("case") - tokens.count("esac"), "exec" in tokens,
            bool(tokens) and not set(tokens[-1]) - set("();<>|&") and re.search(r"(?<!\|)\|(?!\|)$", tokens[-1]) is not None)


def read(text):
    """Parse a commands file. Returns a list of (line, simple commands, unread).

    Lines that start with # are notes. One note matters: `# cut at 300` says
    that the system cuts every command off after 300 characters.
    """
    cut, rows, groups, cases, elsewhere, fed = None, [], 0, 0, False, False
    for line in text.splitlines():
        note = re.match(r"#\s*cut(?: off)?(?: at)?\s+(\d+)", line)
        if note:
            cut = int(note.group(1))
        if not line.strip() or line.startswith("#"):
            continue
        # Inside a group, a loop or a branch that an earlier line opened, nothing is "only printed".
        found, unread = simple_commands(line, screen=not (groups or cases or elsewhere), fed=fed)
        opened, branched, sent, fed = spans(line)
        groups, cases, elsewhere = max(0, groups + opened), max(0, cases + branched), elsewhere or sent
        if cut and len(line) >= cut:
            unread = "may be cut off (it is %d characters long)" % len(line)
        rows.append((line, found, unread))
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
    runs whatever file fits.
    """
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


def calls_of(tool, rows, own_scripts=()):
    """The calls of one tool that were read, and why there may have been more.

    Returns (calls, doubt). There is a doubt when a line was not read in full,
    when the agent ran a script that it wrote itself, when the tool stands
    inside a loop or a shell function, or when a line names the tool in another
    way than as a plain call (inside program code, say). Text that is only
    printed is no such way: `printf '--- tools/review ---'` between two
    files that are read. It is one as soon as the text can become a command:
    see only_to_the_screen() and NOT_PLAIN.

    Three things are a doubt for every tool, because they run what the
    commands do not show: a command whose name comes out of the shell
    (`$c`), a script that a variable or a pattern names (`sh $r`), and a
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
        others = [words for words in found
                  if words[0] not in (tool, "sudo") and any(named.search(word) for word in words[1:])]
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
        elif any(words[0] not in READERS and not (isinstance(words[0], OnlyPrinted) and words[0] not in anew)
                 for words in others):
            doubt = "command %d names %s, but not as a plain call" % (number, tool)
    return calls, doubt
