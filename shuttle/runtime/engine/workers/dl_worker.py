"""Download subprocess: connect to the PS5, download only the selected game's saves, then disconnect. One JSON event per line on stdout (the transfer code's own log lines are mixed in).

The saves of one account and one GTA VI title ID are downloaded: one catalogue entry. An account can have GTA VI saves
under two title IDs when the game was bought in two store regions (GitHub issue #159). After the catalogue is read the
worker emits an "accounts" event, one item per account and title ID, and waits for one line of JSON on its real stdin
({"owner": "<account id>", "title": "<title id>"}; the title may be left out when that account has one) before
downloading. The list is fetched on every download, including when only one user has a save, because another PS5 user
can be added later. Pass "owner" (and "title") in the options to skip the question."""
import sys, json
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
from poc import dt_backend as B
from poc.dt_layout import metadata_file
import gtatitles
import savetimes
import slotreuse

real_stdin = sys.stdin
opts = json.loads(sys.argv[1]); titles = set(opts.pop('titles')); wanted_owner = opts.pop('owner', None)
wanted_title = opts.pop('title', None)
state = {'saves': [], 'users': [], 'info': None}


def catalogue():
    """What the downloaded catalogue says about GTA VI (gtatitles.read): its title IDs join titles."""
    if state['info'] is None:
        state['info'] = gtatitles.read_file(metadata_file(opts['output']))
        titles.update(state['info']['titles'])
    return state['info']


def emit(kind, **v):
    if kind == 'entries':
        catalogue()
        state['saves'] = [e for e in v['entries'] if e.get('kind') == 'save' and e['title'] in titles]
        state['users'] = v.get('users') or []
        v = {'entries': state['saves'], 'users': v.get('users')}
    print(json.dumps({'type': kind, **v}, ensure_ascii=False), flush=True)


B.emit = emit


def choices():
    """[(owner, title)] of the GTA VI saves, in catalogue order, narrowed to the requested account (and title ID)."""
    found = list(dict.fromkeys((e['owner'], e['title']) for e in state['saves']))
    if wanted_owner:
        found = [c for c in found if c[0].lower() == str(wanted_owner).lower() and (not wanted_title or c[1] == wanted_title)]
    return found


def pick():
    """The (owner, title) whose saves to download: the only one, or the one the user picks. None when there is none."""
    found = choices()
    if not found:
        return None
    names = {u['id'].lower(): u['name'] for u in state['users']}
    copies = gtatitles.copies(catalogue(), found)
    emit('accounts', accounts=[{'id': o, 'name': names.get(o.lower(), o), 'title': t, 'region': copies[(o, t)]['region'],
                                'savedAt': savetimes.iso(copies[(o, t)]['savedAt'])} for o, t in found])
    line = real_stdin.readline()
    if not line.strip():
        raise SystemExit('no account chosen')
    answer = json.loads(line)
    owner, title = str(answer.get('owner', '')).lower(), answer.get('title')
    matches = [c for c in found if c[0].lower() == owner and (not title or c[1] == title)]
    return matches[0] if len(matches) == 1 else None


class Stdin:
    def __init__(self): self.step = 0
    def __iter__(self): return self
    def __next__(self):
        self.step += 1
        if self.step == 1:
            chosen = pick()
            ids = [e['id'] for e in state['saves'] if (e['owner'], e['title']) == chosen] if chosen else []
            if ids:
                emit('owner', owner=chosen[0], title=chosen[1])
                return json.dumps({'entryIds': ids}) + '\n'
            emit('nosave')
            self.step = 2
        if self.step == 2:
            return json.dumps({'action': 'finish'}) + '\n'
        raise StopIteration


sys.stdin = Stdin()
try:
    B.download(opts, reuse_save=slotreuse.reuse_entry if opts.pop('reuseDownloads', False) else None)
except Exception as exc:
    emit('error', message='%s: %s' % (type(exc).__name__, exc))
    raise SystemExit(1)
