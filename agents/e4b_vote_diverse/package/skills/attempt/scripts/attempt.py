"""Attempts and an agreement vote for one task (E4B-vote). Standard library only.

Run through two no-argument wrappers (a dict `args` broke the small model's tool calls): scripts/start.py before every
attempt, by the starter agents, and scripts/vote.py at the end, by the voter. A separate last agent submits the patch,
so submitting can't run in the same turn as the vote (vote3 submitted attempt 3's tree that way).

start: the first time, it records the clock and leaves the tree alone. After that it saves the tree's diff as the
       previous attempt's candidate and resets the tree to the baseline for a fresh attempt. When there is too little
       time left, or this was the last attempt, it applies the vote's winner instead and prints STOP.
vote:  saves the last attempt's diff, picks the largest group of matching candidates (ties: the smallest change;
       a candidate with no source change never wins) and applies it to the tree.
State and candidates live under the repository's git directory, so they are never part of the patch.
E4B-vote-diverse (#172): an attempt whose changed Python files don't compile can't win while another compiles.
"""
import json
import os
import re
import subprocess
import sys
import time

ATTEMPTS = 3
START_BY_SECONDS = {2: 170, 3: 330}  # an attempt starts only this soon after attempt 1 began (#170)
STATE_DIR = "e4b_vote"
SHOW_CHARS = 3000  # each attempt's diff, printed by vote into the trace so attempts can be graded afterwards


def _is_repo(path):
    return bool(path) and os.path.isdir(os.path.join(path, ".git"))


def repo_root():
    """The task's checkout. Skill scripts run from a temporary folder, so the working directory can't be used:
    the shell's PWD is the workspace in the subprocess sandbox, its venv sits beside the workspace, and /workspace
    is the workspace in a container."""
    venv = os.environ.get("VIRTUAL_ENV", "")
    for path in (os.environ.get("PWD"), os.path.join(os.path.dirname(venv), "workspace") if venv else "",
                 "/workspace", os.getcwd()):
        if _is_repo(path):
            return path
    return None


def git(root, *args, stdin=None):
    return subprocess.run(["git", *args], cwd=root, input=stdin, capture_output=True, text=True)


def base_ref(root):
    return "_swegemma_baseline" if git(root, "rev-parse", "--verify", "--quiet", "_swegemma_baseline").returncode == 0 \
        else "HEAD"


def current_diff(root):
    git(root, "add", "-N", ".")
    return git(root, "diff", "--binary", base_ref(root)).stdout


def reset(root):
    base = base_ref(root)
    git(root, "reset", "-q", "--hard", base)
    git(root, "clean", "-fdq")


def is_test_path(path):
    name = path.rsplit("/", 1)[-1]
    return bool(re.search(r"(^|/)(tests?|testing)/", path)) or name.startswith("test_") or name.endswith("_test.py") \
        or name in ("conftest.py", "pytest.ini", "tox.ini", "setup.cfg", "pyproject.toml")


def norm(patch):
    """What a change does, ignoring layout: (file, sign, line) for each added or removed source line, whitespace and
    comments stripped. Test files and new files at the repository's top level (scratch scripts) don't count."""
    out, cur, new_file = [], None, False
    for line in patch.splitlines():
        if line.startswith("diff --git "):
            cur, new_file = None, False
        elif line.startswith("new file mode"):
            new_file = True
        elif line.startswith("+++ "):
            path = line[4:].strip()
            path = path[2:] if path.startswith("b/") else path
            cur = None if path == "/dev/null" or is_test_path(path) or (new_file and "/" not in path) else path
        elif cur and line[:1] in "+-" and not line.startswith(("+++", "---")):
            text = re.sub(r"\s+", "", line[1:].split("#", 1)[0])
            if text:
                out.append((cur, line[0], text))
    return tuple(sorted(out))


def choose(patches):
    """Index of the winning candidate, or None when no candidate changes source."""
    keyed = [(i, norm(p)) for i, p in enumerate(patches)]
    keyed = [(i, k) for i, k in keyed if k]
    if not keyed:
        return None
    count = {}
    for _, k in keyed:
        count[k] = count.get(k, 0) + 1
    best = max(count.values())
    return min((i for i, k in keyed if count[k] == best), key=lambda i: (len(norm(patches[i])), i))


class State:
    def __init__(self, root):
        gitdir = git(root, "rev-parse", "--git-dir").stdout.strip() or ".git"
        self.dir = os.path.join(root, gitdir, STATE_DIR) if not os.path.isabs(gitdir) else os.path.join(gitdir, STATE_DIR)
        os.makedirs(self.dir, exist_ok=True)
        self.path = os.path.join(self.dir, "state.json")
        self.data = json.load(open(self.path)) if os.path.exists(self.path) else None

    def save(self):
        with open(self.path, "w") as fh:
            json.dump(self.data, fh)

    def candidates(self):
        return [open(os.path.join(self.dir, f"cand_{k}.patch")).read() for k in range(1, self.data["attempt"] + 1)
                if os.path.exists(os.path.join(self.dir, f"cand_{k}.patch"))]

    def close_attempt(self, root):
        if self.data["open"]:
            with open(os.path.join(self.dir, f"cand_{self.data['attempt']}.patch"), "w") as fh:
                fh.write(current_diff(root))
            self.data["open"] = False


def compiles(root, patch):
    """True when the patch applies and every Python file it changes or adds still compiles (syntax only)."""
    reset(root)
    if git(root, "apply", "--whitespace=nowarn", "-", stdin=patch).returncode != 0:
        return False
    changed = git(root, "diff", "--name-only", base_ref(root)).stdout.split() + \
        git(root, "ls-files", "--others", "--exclude-standard").stdout.split()
    for rel in changed:
        path = os.path.join(root, rel)
        if rel.endswith(".py") and os.path.isfile(path):
            try:
                with open(path, encoding="utf-8", errors="replace") as fh:
                    compile(fh.read(), rel, "exec")
            except (SyntaxError, ValueError):
                return False
    return True


def apply_winner(root, state):
    cands = state.candidates()
    sourced = [i for i in range(len(cands)) if norm(cands[i])]
    good = [i for i in sourced if compiles(root, cands[i])]
    pool = good or sourced
    order = []
    if pool:
        first = pool[choose([cands[i] for i in pool])]
        order = [first] + [i for i in pool if i != first] + [i for i in sourced if i not in pool]
    for i in order:
        reset(root)
        if git(root, "apply", "--whitespace=nowarn", "-", stdin=cands[i]).returncode == 0:
            agree = sum(norm(c) == norm(cands[i]) for c in cands if norm(c))
            return f"attempt {i + 1} applied ({agree} of {len(sourced)} attempts with a source change agree with it; " \
                   f"{len(good)} of {len(sourced)} compile)"
    reset(root)
    return "no attempt changed source code; the tree is left unchanged"


def start(root, now=None):
    now = time.time() if now is None else now
    state = State(root)
    if state.data is None:
        state.data = {"t0": now, "attempt": 1, "open": True, "stopped": False}
        state.save()
        return f"Attempt 1 of {ATTEMPTS}. Fix the issue now; reply DONE when your edit is in place."
    state.close_attempt(root)
    nxt = state.data["attempt"] + 1
    elapsed = now - state.data["t0"]
    cands = state.candidates()
    settled = nxt == ATTEMPTS and len(cands) == 2 and norm(cands[0]) and norm(cands[0]) == norm(cands[1])
    if state.data["stopped"] or nxt > ATTEMPTS or elapsed > START_BY_SECONDS.get(nxt, 0) or settled:
        state.data["stopped"] = True
        state.save()
        why = "attempts 1 and 2 agree, so a third can't change the vote. " if settled else ""
        return f"STOP. {why}{apply_winner(root, state)}. Reply DONE now and make no more tool calls."
    reset(root)
    state.data.update(attempt=nxt, open=True)
    state.save()
    return f"Attempt {nxt} of {ATTEMPTS}. The tree is reset to the original code. Fix the issue from scratch; " \
           "reply DONE when your edit is in place."


def vote(root):
    state = State(root)
    if state.data is None:
        return "no attempts were recorded; the tree is left as it is"
    state.close_attempt(root)
    state.data["stopped"] = True
    state.save()
    shown = "".join(f"\n=== attempt {i} ===\n{c[:SHOW_CHARS]}" for i, c in enumerate(state.candidates(), 1))
    return f"VOTE: {apply_winner(root, state)}. Reply DONE now.\n{shown}"


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    command = args[args.index("--command") + 1] if "--command" in args else (args[0] if args else "")
    root = repo_root()
    if root is None:
        print("attempt.py: no git checkout found; carry on without it")
        return 0
    try:
        print({"start": start, "vote": vote}.get(command, lambda r: f"unknown command {command!r}")(root))
    except Exception as exc:  # never derail the task: report and carry on
        print(f"attempt.py: {type(exc).__name__}: {exc}; carry on")
    return 0


if __name__ == "__main__":
    sys.exit(main())
