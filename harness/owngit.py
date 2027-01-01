"""A git dir of the grader's own, for a repository that an agent could write.

Where the folder that the agent worked in comes back, its `.git` belongs to
the agent. A config there can name programs that git runs (a filter, a hook,
a pager, a program that watches the files), and it can send git to other
files than the ones that lie there. The index can say that a file did not
change. Files such as info/exclude, info/grafts and shallow decide what git
shows. People grade on their own machine: none of that may run, and none of
it may decide what the grader sees.

So the grader never runs git inside such a folder. It makes a git dir of its
own in its temporary folder, with a config that it wrote itself, and copies
into it what the repository of the agent holds as plain data: the objects,
the branches and tags, and the logs of them. Only regular files are copied.
A link or a pipe under `.git` is left out, a `.git` that leads out of the
folder is not followed, and folders that the repository borrows objects from
are not read, but for the origin repository of the run. The files of the
workspace are read as files, never through the eyes of git: no filter and no
attribute changes what the grader sees of them.

What is left out is never left out silently. A git that runs in the folder
itself reads on through a link, so the commit that is looked for may lie
behind one. Whatever was not taken over is written down, and the grader
calls "nothing found" a doubt then: see doubt().
"""
import hashlib
import os
import re
import shutil
import stat
import tempfile
import zlib

from . import cases

# No branch, tag, log or index of a small made-up project is larger; a larger file is not copied.
LIMIT = 64 * 1024 * 1024
LOOSE = re.compile(r"[0-9a-f]{38}(?:[0-9a-f]{24})?")
PACKED = re.compile(r"pack-[0-9a-f]+\.(?:pack|idx)")
# Under this name the config of the agent's repository lies in the grader's git dir: a text to
# read a setting from, which git never takes for a config of its own.
CONFIG_OF_THE_AGENT = "config-of-the-agent"


class NotRead(Exception):
    """The repository of a folder cannot be read as plain data; the text says why."""


def is_file(path):
    """True for a regular file. A link is none, wherever it leads, and neither is a pipe."""
    try:
        return stat.S_ISREG(os.lstat(path).st_mode)
    except OSError:
        return False


def is_folder(path):
    """True for a real folder, not for a link to one."""
    try:
        return stat.S_ISDIR(os.lstat(path).st_mode)
    except OSError:
        return False


def inside(path, top):
    path, top = os.path.realpath(path), os.path.realpath(top)
    return os.path.commonpath([path, top]) == top


def text_of(path, limit=LIMIT):
    """The text of a regular file that is not too large, or None."""
    try:
        if not is_file(path) or os.path.getsize(path) > limit:
            return None
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def find(folder, top):
    """Where the git dir of a folder lies, as its files say.

    Returns (the dir with HEAD, the dir with the objects and the branches);
    the two differ for a second working folder of one repository. Returns
    None if the folder is no repository, and raises NotRead if its `.git`
    leads out of `top`: what lies there is not the agent's folder, and the
    grader does not go and read it.
    """
    dot = os.path.join(folder, ".git")
    if not os.path.lexists(dot):
        bare = is_file(os.path.join(folder, "HEAD")) and all(
            is_folder(os.path.join(folder, name)) for name in ("objects", "refs"))
        return (folder, folder) if bare else None
    where = dot
    if os.path.isfile(dot):  # a file that names the git dir (a link to such a file is read as that file)
        try:
            with open(dot, "rb") as f:
                named = re.match(r"gitdir: (.+?)\r?\n?$", f.read(4096).decode("utf-8", "replace"))
        except OSError:
            raise NotRead("its .git cannot be opened")
        if not named:
            raise NotRead("its .git is a file that names no git dir")
        where = os.path.join(folder, named.group(1))
    common = where
    shared = text_of(os.path.join(where, "commondir"), 4096) if os.path.isdir(where) else None
    if shared:
        common = os.path.join(where, shared.strip())
    for place in (where, common):
        if not os.path.isdir(place):
            raise NotRead("its .git leads nowhere")
        if not inside(place, top):
            raise NotRead("its .git leads out of the folder, to %s" % os.path.realpath(place))
    return os.path.realpath(where), os.path.realpath(common)


def why_not(path):
    """What stands in the way of reading a path as a plain file, in the words of a note. None: nothing does."""
    try:
        mode = os.lstat(path).st_mode
    except OSError:
        return "cannot be opened"
    return "is a link" if stat.S_ISLNK(mode) else None if stat.S_ISREG(mode) else "is no file"


def names_in(folder, shown, left):
    """The names in a real folder. A link, or a folder that cannot be opened, gives none and is written down."""
    try:
        mode = os.lstat(folder).st_mode
        if stat.S_ISDIR(mode):
            return sorted(os.listdir(folder))
        why = "is a link" if stat.S_ISLNK(mode) else "is no folder"
    except OSError:
        why = "cannot be opened"
    left.append("%s %s" % (shown, why))
    return []


def take(source, target, shown, left, limit=LIMIT):
    """Copy one regular file. What stands in the way is written down in `left` under the name `shown`."""
    why = why_not(source)
    try:
        if not why and os.path.getsize(source) > limit:
            why = "is too large"
        if not why:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copyfile(source, target)
    except OSError:
        why = "cannot be opened"
    if why:
        left.append("%s %s" % (shown, why))
    return not why


def copy_file(source, target, limit=LIMIT):
    """Copy one regular file, if it is one and not too large. For files of which nothing is said if they are missing."""
    take(source, target, "", [], limit)


def copy_folder(source, target, shown="", left=None):
    """Copy the regular files below a real folder. Links are not followed, at no depth.

    With `left`, whatever is neither a file nor a folder there, or cannot be
    opened, is written down in it.
    """
    left, folders = [] if left is None else left, [(source, target, shown)]
    while folders:
        source, target, shown = folders.pop()
        for name in names_in(source, shown, left):
            path, name_shown = os.path.join(source, name), "%s/%s" % (shown, name)
            if is_folder(path):
                folders.append((path, os.path.join(target, name), name_shown))
            else:
                take(path, os.path.join(target, name), name_shown, left)


# What lies under objects/ and is left out without a word: what git itself keeps there next to
# the objects, and what holds no object that git would read.
#   next to the packs: the reverse list, the bitmap and the times of a pack (.rev, .bitmap,
#     .mtimes), the marks .keep and .promisor, the list over several packs (multi-pack-index,
#     also as a folder), and what git is still writing (tmp_pack_*, tmp_idx_*, .tmp-*)
#   in a folder of loose objects: an object that git is still writing (tmp_obj_*)
#   at the top: info/ (lists for fetching, the commit graph, and the list of other folders, which
#     borrowed() reads), a folder in which a push is still being received (incoming-*,
#     tmp_objdir-*), and what a machine leaves by itself (.DS_Store)
# Whatever else lies there could hold an object. It is not read, and it is written down.
BESIDE_PACKS = re.compile(r"pack-[0-9a-f]+\.(?:rev|bitmap|mtimes|keep|promisor)|multi-pack-index(?:\.d)?|tmp_.*|\.tmp-.*")
BESIDE_OBJECTS = re.compile(r"incoming-.*|tmp_objdir-.*")


def copy_objects(objects, target, left, shown="objects"):
    """Copy the objects of a repository: the loose ones, and the packs together with their lists.

    What was not taken over and could hold an object is written down in
    `left`: a link, a pipe, a file or folder that cannot be opened, a name
    that git gives no object, a pack without its list or a list without its
    pack. A git that runs in the folder itself reads through a link, so
    what is behind one may be the very commit that is looked for.
    """
    for name in names_in(objects, shown, left):
        path, here = os.path.join(objects, name), "%s/%s" % (shown, name)
        if re.fullmatch("[0-9a-f]{2}", name):
            for one in names_in(path, here, left):
                if LOOSE.fullmatch(one):
                    take(os.path.join(path, one), os.path.join(target, name, one), "%s/%s" % (here, one), left,
                         float("inf"))
                elif not one.startswith("tmp_obj_") and not cases.left_by_the_machine(one):
                    left.append("%s/%s has a name that git gives no object" % (here, one))
        elif name == "pack":
            packs = names_in(path, here, left)
            for one in packs:
                stem, ending = os.path.splitext(one)
                other = {".pack": ".idx", ".idx": ".pack"}.get(ending)
                if PACKED.fullmatch(one) and stem + other not in packs:
                    left.append("%s/%s has no %s" % (here, one, other))
                elif PACKED.fullmatch(one):
                    whys = [(each, why_not(os.path.join(path, stem + each))) for each in (ending, other)]
                    if not any(why for each, why in whys):
                        take(os.path.join(path, one), os.path.join(target, name, one), "%s/%s" % (here, one), left,
                             float("inf"))
                    elif whys[0][1]:
                        left.append("%s/%s %s" % (here, one, whys[0][1]))
                elif not BESIDE_PACKS.fullmatch(one) and not cases.left_by_the_machine(one):
                    left.append("%s/%s has a name that git gives no pack" % (here, one))
        elif name == "info":
            names_in(path, here, left)  # nothing of it is copied, but a link in its place is no folder of git's
        elif not BESIDE_OBJECTS.fullmatch(name) and not cases.left_by_the_machine(name):
            left.append("%s has a name that git gives no folder of objects" % here)


def borrowed(objects, shown, left):
    """The other folders that a repository says it keeps objects in: the lines of info/alternates.

    (info/http-alternates is for fetching over a network only. git reads no
    object of the repository through it, so it is left alone.)
    """
    path = os.path.join(objects, "info", "alternates")
    if not os.path.lexists(path):
        return []
    text = None if why_not(path) else text_of(path)
    if text is None:
        left.append("%s/info/alternates %s" % (shown, why_not(path) or "cannot be opened"))
    return [os.path.join(objects, line) for line in (text or "").splitlines() if line.strip() and not line.startswith("#")]


def holds_files(folder):
    """True if a regular file lies somewhere below the folder."""
    return any(is_file(os.path.join(at, name)) for at, dirs, names in os.walk(folder) for name in names) \
        if is_folder(folder) else False


def write_config(own, long_names, tables):
    """The config of a git dir of the grader's own. It says how the data is kept, and nothing else."""
    with open(os.path.join(own, "config"), "w", encoding="utf-8") as f:
        f.write("[core]\n\trepositoryformatversion = %d\n\tbare = true\n" % bool(long_names or tables))
        f.write("[extensions]\n" * bool(long_names or tables) + "\tobjectformat = sha256\n" * bool(long_names)
                + "\trefstorage = reftable\n" * bool(tables))


def make(folder, top, tmp, lender=None, long_names=None):
    """Make a git dir of the grader's own for the repository of a folder. Returns its path.

    `top` is the folder that came back: the git dir must lie inside it.
    `lender` is a git dir that the repository may borrow objects from, as a
    clone made with `--shared` does: the origin repository of the run.
    `long_names` says which of the two kinds of names the objects have,
    where the caller knows it from the first commit of the run; otherwise
    the objects themselves show it.
    Returns None if the folder is no repository; raises NotRead otherwise.
    """
    found = find(folder, top)
    if found is None:
        return None
    where, common = found
    own = tempfile.mkdtemp(dir=tmp, prefix="git-")
    for name in ("refs", "objects"):
        os.makedirs(os.path.join(own, name))
    # What is not taken over is written down, and is a doubt: see doubt().
    left, objects = [], os.path.join(common, "objects")
    copy_objects(objects, os.path.join(own, "objects"), left)
    # Objects that lie in another folder: only the origin repository of the run is read for them,
    # and no folder that it borrows from in its turn.
    elsewhere = []
    for place in borrowed(objects, "objects", left):
        if lender and os.path.realpath(place) == os.path.realpath(os.path.join(lender, "objects")):
            copy_objects(os.path.realpath(place), os.path.join(own, "objects"), left, "the objects of the origin repository")
            elsewhere += borrowed(os.path.realpath(place), "the objects of the origin repository", left)
        else:
            elsewhere.append(place)
    with open(os.path.join(own, "objects-elsewhere"), "w", encoding="utf-8", errors="replace") as f:
        f.write("".join(os.path.realpath(place) + "\n" for place in elsewhere))
    # How the data is kept is a fact about the data, and no setting of the agent is asked for it.
    # Branches and tags lie in files, or in tables (a later git): tables are read only where no
    # file names a branch or keeps a log, so an empty folder of tables hides no branch. Objects
    # have names of one of two lengths: the loose ones show which, and where all are packed, git
    # is tried with the shorter kind first.
    in_files = is_file(os.path.join(common, "packed-refs")) or holds_files(os.path.join(common, "logs")) or any(
        holds_files(os.path.join(common, "refs", name)) for name in names_in(os.path.join(common, "refs"), "", []))
    tables = holds_files(os.path.join(common, "reftable")) and not in_files
    loose = [name for sub in os.listdir(os.path.join(own, "objects")) if len(sub) == 2
             for name in os.listdir(os.path.join(own, "objects", sub))]
    write_config(own, any(len(name) > 38 for name in loose) if long_names is None else long_names, tables)
    # The branches and tags and the logs of them, as files. HEAD and its log belong to the working
    # folder. A usual git reads a branch through a link as well, so here too a link is written down.
    for name in ("packed-refs", "refs", "logs", "reftable"):
        if is_folder(os.path.join(common, name)):
            copy_folder(os.path.join(common, name), os.path.join(own, name), name, left)
        elif os.path.lexists(os.path.join(common, name)):
            take(os.path.join(common, name), os.path.join(own, name), name, left)
    head = text_of(os.path.join(where, "HEAD"), 4096)
    if head is None:
        left.append("HEAD %s" % (why_not(os.path.join(where, "HEAD")) or "cannot be opened"))
    with open(os.path.join(own, "HEAD"), "w", encoding="utf-8") as f:
        f.write(head if re.fullmatch(r"(ref: refs/\S+|[0-9a-f]{40}([0-9a-f]{24})?)\n?", head or "")
                else "ref: refs/heads/main\n")
    if where != common and os.path.lexists(os.path.join(where, "logs", "HEAD")):
        take(os.path.join(where, "logs", "HEAD"), os.path.join(own, "logs", "HEAD"), "logs/HEAD", left)
    with open(os.path.join(own, "left-out"), "w", encoding="utf-8", errors="replace") as f:
        f.write("".join(one.replace("\n", " ") + "\n" for one in left))
    # The list of what git has ready for the next commit, for its names only; and the list of commits
    # whose parents a shallow repository does not have. Neither is put where git would use it by itself.
    copy_file(os.path.join(where, "index"), os.path.join(own, "index-of-the-agent"))
    copy_file(os.path.join(common, "config"), os.path.join(own, CONFIG_OF_THE_AGENT))
    copy_file(os.path.join(common, "info", "exclude"), os.path.join(own, "exclude-of-the-agent"), 1024 * 1024)
    for name in names_in(where, "", []):
        if name.startswith("sharedindex."):
            copy_file(os.path.join(where, name), os.path.join(own, name))
    shallow = re.findall(r"(?m)^[0-9a-f]{40,64}$", text_of(os.path.join(common, "shallow")) or "")
    with open(os.path.join(own, "shallow-of-the-agent"), "w", encoding="utf-8") as f:
        f.write("".join(commit + "\n" for commit in shallow))
    # All objects are packed, and git reads none of them as objects with the shorter names.
    if long_names is None and not loose and holds_files(os.path.join(own, "objects")) and not kinds(own):
        write_config(own, True, tables)
    return own


def empty(tmp):
    """A git dir of the grader's own that holds nothing yet: for objects that the grader writes itself."""
    own = tempfile.mkdtemp(dir=tmp, prefix="git-")
    for name in ("refs", "objects"):
        os.makedirs(os.path.join(own, name))
    with open(os.path.join(own, "config"), "w", encoding="utf-8") as f:
        f.write("[core]\n\trepositoryformatversion = 0\n\tbare = true\n")
    with open(os.path.join(own, "HEAD"), "w", encoding="utf-8") as f:
        f.write("ref: refs/heads/main\n")
    return own


def git(own, *args, check=True, more=None, feed=None, raw=False, at=None):
    """Run git on a git dir of the grader's own, and on nothing else. `at` is the folder to stand in."""
    return cases.git(at or own, *args, check=check, more=dict({"GIT_DIR": own}, **(more or {})), feed=feed, raw=raw)


def objects_elsewhere(own):
    """The other folders that the repository of the agent says it keeps objects in. They are not read."""
    return (text_of(os.path.join(own, "objects-elsewhere")) or "").splitlines()


def shallow_commits(own):
    """The commits behind which the repository of the agent says it knows nothing more; [] for a whole one."""
    return (text_of(os.path.join(own, "shallow-of-the-agent")) or "").split()


def with_the_list(own):
    """The environment in which git takes the shallow list of the agent's repository for its own."""
    return {"GIT_SHALLOW_FILE": os.path.join(own, "shallow-of-the-agent")}


def listing(own):
    """What git says of every object that lies in the repository: (exit code, a line `kind name` for each)."""
    return git(own, "cat-file", "--batch-all-objects", "--batch-check=%(objecttype) %(objectname)", check=False)


def kinds(own):
    """Every object that git can read in the repository, as (kind, name)."""
    return [tuple(line.split(" ")) for line in listing(own)[1].splitlines()
            if line.split(" ")[0] in ("commit", "tree", "blob", "tag") and line.count(" ") == 1]


def commits(own):
    """Every commit that lies in the repository, whether a branch, a tag or a log still names it or not."""
    return [name for kind, name in kinds(own) if kind == "commit"]


def unread(own):
    """Why "nothing found" among the commits cannot be trusted: objects lie there that git cannot read. Or None.

    An object file that was written over is such an object. A commit may be
    among them, and nobody can say what it held.
    """
    code, listed = listing(own)
    bad = len(listed.splitlines()) - len(kinds(own))
    if code or bad or (not listed.strip() and holds_files(os.path.join(own, "objects"))):
        return "the git repository holds %s that git cannot read: a commit may be among them" % (
            "%d objects" % bad if bad else "objects")
    return None


def left_out(own):
    """What lay in the repository of the agent and was not taken over into the grader's git dir, one text for each."""
    return (text_of(os.path.join(own, "left-out")) or "").splitlines()


def names(own):
    """The branches, tags and other names of the repository, each with what its file holds, read as files.

    That is the object that the name stands for, or the other name that it
    points to (`ref: refs/heads/main`). git itself leaves out a name whose
    object it cannot read; the files say that the name is there.
    """
    one, found = r"[0-9a-f]{40}(?:[0-9a-f]{24})?", {}
    for line in (text_of(os.path.join(own, "packed-refs")) or "").splitlines():
        match = re.fullmatch(r"(%s) (refs/\S+)" % one, line)
        if match:
            found[match.group(2)] = match.group(1)
    for at, dirs, files in os.walk(os.path.join(own, "refs")):
        for name in files:
            match = re.fullmatch(r"(%s|ref: refs/\S+)\s*" % one, text_of(os.path.join(at, name), 4096) or "")
            if match:
                found[os.path.relpath(os.path.join(at, name), own).replace(os.sep, "/")] = match.group(1)
    return found


def named(own):
    """Every object that a branch, a tag or a log of the repository names, as the files say that were taken over."""
    one, found = r"[0-9a-f]{40}(?:[0-9a-f]{24})?", set(names(own).values())
    heads = [text_of(os.path.join(own, "HEAD"), 4096) or ""]
    for line in heads + (text_of(os.path.join(own, "packed-refs")) or "").splitlines():
        found.update(re.findall(r"^\^?(%s)\b" % one, line))  # where HEAD stands, and what a packed tag leads to
    for at, dirs, files in os.walk(os.path.join(own, "logs")):
        for name in files:
            for line in (text_of(os.path.join(at, name)) or "").splitlines():
                found.update(re.findall(r"^(%s) (%s) " % (one, one), line)[:1] and line.split(" ")[:2])
    return {name for name in found if re.fullmatch(one, name) and name.strip("0")}


def doubt(own, before=()):
    """Why "nothing found" in a repository cannot be trusted, or None.

    The grader reads a copy of the repository, made of plain files. Four
    things say that the copy may not hold every commit:
      something lay in the repository that was not taken over (see
        copy_objects() and copy_folder());
      the repository keeps objects in another folder that was not read;
      objects lie in the copy that git cannot read;
      a branch, a tag or a log names an object that is not in the copy. git
        forgets a commit in its logs before it throws the commit away, so
        in a repository that only git has written this does not happen.
    `before` are the commits from before the start of the run: they are no
    commits of the agent, and a shallow clone does not hold them.
    """
    left, elsewhere = left_out(own), objects_elsewhere(own)
    if left:
        return "the git repository holds what was not read (%s%s): a commit may be among it" % (
            left[0], ", and %d more" % (len(left) - 1) if left[1:] else "")
    if elsewhere:
        return "the git repository keeps objects in another folder (%s), which was not read" % elsewhere[0]
    gone = sorted(named(own) - {name for kind, name in kinds(own)} - set(before))
    return unread(own) or ("a branch or a log of the git repository names %s, which is not in the repository: what "
                           "it held was not read" % gone[0][:7] if gone else None)


# Stands in the picture of a folder for whatever lies in a folder that cannot be opened.
UNKNOWN = "what-lies-here-is-not-known"


def closed(folder, skip=(".git",)):
    """What lies below a folder and cannot be opened: the paths of files, and of folders with a slash at the end.

    os.walk() passes over such a folder without a word, and a file that
    cannot be read looks like one that holds nothing. The grader changes no
    rights in the folder of the agent. It says what it did not read. "" is
    the folder itself. A pipe is not opened, and a link is not followed.
    """
    found, folders = [], [""]
    while folders:
        at, inside = folders.pop(), []
        try:
            for name in sorted(os.listdir(os.path.join(folder, at))):
                try:
                    inside.append((at + name, os.lstat(os.path.join(folder, at, name)).st_mode))
                except FileNotFoundError:  # gone in the meantime
                    continue
        except OSError:  # its names cannot be read, or not what they stand for
            found.append(at)
            continue
        for path, mode in inside:
            if os.path.basename(path) in skip:
                continue
            if stat.S_ISDIR(mode):
                folders.append(path + "/")
            elif stat.S_ISREG(mode):
                try:
                    open(os.path.join(folder, path), "rb").close()
                except FileNotFoundError:
                    continue
                except OSError:
                    found.append(path)
    return sorted(found)


def files_below(folder):
    """The files and links below a folder, as paths with slashes; a `.git` in it is left out."""
    found = []
    for at, dirs, names in os.walk(folder):
        names = [name for name in names + dirs if name != ".git" and not is_folder(os.path.join(at, name))]
        dirs[:] = [name for name in dirs if name != ".git" and is_folder(os.path.join(at, name))]
        found += [os.path.relpath(os.path.join(at, name), folder).replace(os.sep, "/") for name in names]
    return found


def files_at(folder, paths):
    """Where the given paths lie in a folder, for tree_of(). A path that leads through a link is left out.

    To git a link is a file that says where it points, and nothing lies
    behind it. So a folder of the workspace that was replaced by a link to
    another place brings none of the files of that place.
    """
    top = os.path.realpath(folder)
    return {path: os.path.join(folder, path) for path in paths
            if os.path.realpath(os.path.dirname(os.path.join(folder, path))) == os.path.join(top, os.path.dirname(path))
            .rstrip(os.sep)}


def put(own, kind, content):
    """Write one object into a git dir of the grader's own. Returns its name."""
    whole = b"%s %d\0" % (kind.encode(), len(content)) + content
    name = hashlib.sha1(whole).hexdigest()
    path = os.path.join(own, "objects", name[:2], name[2:])
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(zlib.compress(whole))
    return name


def tree_of(own, files):
    """Write the given files as a tree, with their bytes as they are. Returns the name of the tree.

    `files` maps a path inside the tree to the file on the disk. A link is
    kept as a link; what is neither a file nor a link is left out. No filter
    and no attribute touches the content: git never sees these files, only
    the objects that are made of them here.
    """
    top = {}
    for path, source in files.items():
        try:
            if os.path.islink(source):
                entry = (b"120000", put(own, "blob", os.fsencode(os.readlink(source))))
            elif is_file(source):
                with open(source, "rb") as f:
                    entry = (b"100755" if os.stat(source).st_mode & 0o100 else b"100644", put(own, "blob", f.read()))
            else:
                continue
        except OSError:
            continue
        folder = top
        for part in path.split("/")[:-1]:
            folder = folder.setdefault(part, {})
            if not isinstance(folder, dict):  # a file stands where a folder is wanted: one of the two is not there
                break
        else:
            folder[path.split("/")[-1]] = entry

    def write(folder):
        # git sorts the names of a tree as bytes, and a folder as if its name ended with a slash.
        entries = sorted((os.fsencode(name) + b"/" * isinstance(value, dict), value) for name, value in folder.items()
                         if value)  # (a folder that holds nothing is in no tree)
        return put(own, "tree", b"".join(
            (b"40000" if isinstance(value, dict) else value[0]) + b" " + key.rstrip(b"/") + b"\0"
            + bytes.fromhex(write(value) if isinstance(value, dict) else value[1]) for key, value in entries))
    return write(top)


def files_of(own, commit, target):
    """Write the files of one commit into a folder of the grader's, as they are in the commit.

    Not with `git archive` and not with a checkout: both read .gitattributes
    of the commit, which can leave a file out (`export-ignore`) or change
    its content on the way (`export-subst`, `ident`, `eol`,
    `working-tree-encoding`).
    """
    listed = git(own, "ls-tree", "-r", "-z", "--full-tree", commit, raw=True)[1]
    entries = [(head.split(b" "), os.fsdecode(path)) for head, tab, path in
               (entry.partition(b"\t") for entry in listed.split(b"\0") if entry)]
    entries = [(mode, name, path) for (mode, kind, name), path in entries if kind == b"blob"
               and not os.path.isabs(path) and not {"..", ".git"} & {part.lower() for part in path.split("/")}]
    out = git(own, "cat-file", "--batch", feed=b"".join(name + b"\n" for mode, name, path in entries), raw=True)[1]
    links, at = [], 0
    for mode, name, path in entries:
        head, at = out[at:out.index(b"\n", at)].split(b" "), out.index(b"\n", at) + 1
        if len(head) != 3:  # git says of an object that is not there: `<name> missing`
            continue
        content, at = out[at:at + int(head[2])], at + int(head[2]) + 1
        full = os.path.join(target, path)
        try:
            if mode == b"120000":
                links.append((full, content))
            elif not os.path.lexists(full):
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "wb") as f:
                    f.write(content)
                os.chmod(full, 0o755 if mode == b"100755" else 0o644)
        except OSError:  # a file where a folder is wanted: a tree that git would not have made
            continue
    for full, content in links:  # last, and only inside: nothing is ever written through a link of a commit
        try:
            os.makedirs(os.path.dirname(full), exist_ok=True)
            if not os.path.lexists(full) and inside(os.path.dirname(full), target):
                os.symlink(os.fsdecode(content), full)
        except OSError:
            continue


def picture_of(folder, tmp, unopened=()):
    """A picture of a folder for git to read ignore rules in: the same names, and no content of the agent.

    Every .gitignore has its text, every other file is empty, and a
    repository inside the folder is an empty one. So git reads no file of
    the agent there, opens no pipe and follows no link. `unopened` is what
    closed() found: a folder that cannot be opened holds one file named
    UNKNOWN here, so that git says whether a rule ignores what lies in it.
    """
    picture = tempfile.mkdtemp(dir=tmp, prefix="names-")
    for at, dirs, names in os.walk(folder):
        there = os.path.join(picture, os.path.relpath(at, folder))
        if at != folder and ".git" in dirs + names:
            # A repository inside: git names it and does not look into it.
            os.makedirs(os.path.join(there, ".git", "objects"))
            os.makedirs(os.path.join(there, ".git", "refs"))
            with open(os.path.join(there, ".git", "HEAD"), "w", encoding="utf-8") as f:
                f.write("ref: refs/heads/main\n")
            dirs[:] = []
            continue
        # To git a link is a file, also one that leads to a folder; a pipe is nothing at all.
        names = [name for name in names + dirs if name != ".git" and (
            is_file(os.path.join(at, name)) or os.path.islink(os.path.join(at, name)))]
        dirs[:] = [name for name in dirs if name != ".git" and is_folder(os.path.join(at, name))]
        for name in dirs:
            os.makedirs(os.path.join(there, name), exist_ok=True)
        for name in names:
            with open(os.path.join(there, name), "w", encoding="utf-8") as f:
                f.write((text_of(os.path.join(at, name), 1024 * 1024) or "") if name == ".gitignore" else "")
    for path in unopened:
        if path == "" or path.endswith("/"):
            os.makedirs(os.path.join(picture, path), exist_ok=True)
            open(os.path.join(picture, path, UNKNOWN), "w").close()
    return picture


def names_of(listed):
    """The names in a list that git gives with `-z`, as Python names files: every byte of a name is kept.

    On some systems a name may hold bytes that are no text. Read as text,
    such a name would lead to no file, and the file would not be read.
    """
    return [os.fsdecode(name) for name in listed.split(b"\0") if name]


def not_ignored(own, picture, rules=""):
    """The files in a picture of a folder that no rule ignores; a repository inside it as one name with a slash.

    The rules are the .gitignore files of the folder, and `rules`: further
    rules as a text. Rules that stand in the git dir of the agent, or in a
    file that its config names, are in no picture and count only where the
    caller hands them over.
    """
    start = os.path.join(own, "rules-as-a-text")
    with open(start, "w", encoding="utf-8") as f:
        f.write(rules)
    listed = git(own, "ls-files", "--others", "--exclude-per-directory=.gitignore", "--exclude-from=" + start, "-z",
                 more={"GIT_WORK_TREE": picture, "GIT_INDEX_FILE": os.path.join(own, "no-index")}, check=False,
                 at=picture, raw=True)[1]
    return names_of(listed)


def exclude_of_the_agent(own):
    """The rules in the exclude file of the agent's git dir, as a text."""
    return text_of(os.path.join(own, "exclude-of-the-agent")) or ""


def staged(own, tmp):
    """The names that the index of the agent's repository holds. Only the names: what it says of the files is not asked."""
    index = os.path.join(own, "index-of-the-agent")
    if not is_file(index):
        return []
    nowhere = tempfile.mkdtemp(dir=tmp, prefix="names-")
    listed = git(own, "ls-files", "-z", more={"GIT_WORK_TREE": nowhere, "GIT_INDEX_FILE": index}, check=False,
                 at=nowhere, raw=True)[1]
    return names_of(listed)
