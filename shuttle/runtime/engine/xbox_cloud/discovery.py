# Copyright (C) 2026 LotteWS. GNU GPL v3; see LICENSE.
"""Find GTA VI for the account the native Xbox broker verified. Other games in the history are skipped as they are
read: none is kept, shown or stored.

1.57.0 (fxtment, 1gorixxx, Discord, 10 Dec 2026: "No GTA VI cloud storage metadata was found for this account" on the
account they play GTA VI on, while another account worked). Before, GTA VI was offered only when this account's Title
Hub play history listed it with a service configuration ID (SCID) and package family name (PFN); otherwise the sign-in
ended with nothing to confirm. Nothing on this PC is read for this: GTA VI isn't on PC (Xbox Series only), so the Xbox
app never syncs its saves here. What the history gives for one account and not another is Microsoft's: a long history
(Title Hub answers 100 titles a page and may not give the next page), a game hidden from the history, or an entry the
service decorated without the SCID or PFN. Now:
- the history is still read first (it says whether this account ever played GTA VI);
- when it doesn't list GTA VI with both ids, GTA VI's own Title Hub entry is asked for directly (titles/titleid(...)),
  which doesn't depend on the history's length or order;
- an id Title Hub still leaves out is GTA VI's own: the PFN from the Microsoft Store catalog, the SCID the game itself
  uses (common.GTA6_PFN, GTA6_SCID).
So GTA VI is always offered, and Xbox cloud storage itself says whether this account has GTA VI saves (controller
confirm, which names the account and says why when it has none). `report` says what was found, for the job log.

Confirmed cause (fxtment, Discord, 10 Dec 2026, on 1.56.0: "if you have the achievements hidden on your profile, it won't
connect"): Xbox privacy settings that hide the account's game and app history (achievements) keep GTA VI out of what
Title Hub gives. The history then comes back empty, refused, or without GTA VI. That no longer stops anything here (the
lookup and GTA VI's own ids above), and when the history looks hidden the report says so (`hidden`: 'empty' or
'refused'), so the details and the cards can name the privacy setting."""
import base64
import json
import re
import uuid
from urllib.parse import urlencode
from .errors import native_parts
from .common import (GTA6_NAME, GTA6_PFN, GTA6_SCID, GTA6_SCID_SUFFIX, GTA6_TITLE_ID, ToolError, require_gta6,
                     target_metadata)

TITLEHUB = 'https://titlehub.xboxlive.com/users/xuid(%s)/titles/'
DECORATION = 'decoration/scid,image,detail'
HEADERS = {'x-xbl-contract-version': '2', 'accept-language': 'en-US', 'accept': 'application/json'}
PAGE = 100
PFN_RE = re.compile(r'[A-Za-z0-9.\-]+_[A-Za-z0-9]+')


class Unanswered(ToolError):
    """Title Hub answered, but not with a titles list (an HTTP status other than 200, or a body that isn't one)."""


def history_url(xuid):
    return TITLEHUB % xuid + 'titlehistory/' + DECORATION


def lookup_url(xuid):
    """GTA VI's own Title Hub entry for this account: the only title the broker lets this ask for."""
    return TITLEHUB % xuid + 'titleid(%s)/' % GTA6_TITLE_ID + DECORATION


def ask(broker, url):
    reply = broker.exchange({'command': 'http', 'method': 'GET', 'url': url, 'headers': dict(HEADERS), 'body_base64': ''})
    if reply['status'] != 200:
        raise Unanswered('HTTP ' + str(reply['status']))
    try:
        payload = json.loads(base64.b64decode(reply['body_base64']))
    except ValueError:
        raise Unanswered('not JSON') from None
    if not isinstance(payload, dict) or not isinstance(payload.get('titles'), list):
        raise Unanswered('no titles list')
    return payload


def is_gta6(raw):
    return isinstance(raw, dict) and str(raw.get('titleId', raw.get('title_id', ''))) == GTA6_TITLE_ID


def first(raw, *keys):
    for key in keys:
        if raw.get(key) not in (None, ''):
            return str(raw[key])
    return ''


def missing_ids(raw):
    """The ids a Title Hub entry for GTA VI lacks (or gives in a form that isn't GTA VI's): 'scid', 'pfn'."""
    out = []
    scid = first(raw, 'scid', 'serviceConfigId', 'service_config_id')
    try:
        ok = str(uuid.UUID(scid)).endswith(GTA6_SCID_SUFFIX)
    except ValueError:
        ok = False
    if not ok:
        out.append('scid')
    if not PFN_RE.fullmatch(first(raw, 'pfn', 'packageFamilyName')):
        out.append('pfn')
    return out


def played(raw):
    """True when a Title Hub entry says this account played the game (its titleHistory has a last time played)."""
    history = raw.get('titleHistory') if isinstance(raw, dict) else None
    return isinstance(history, dict) and bool(history.get('lastTimePlayed'))


def gta6_target(raw, xuid):
    """GTA VI's target from its Title Hub entry (or {}), with what the entry left out filled from GTA VI's own ids.
    Returns (target, [what was filled])."""
    raw = raw if isinstance(raw, dict) else {}
    gaps = missing_ids(raw) if raw else ['scid', 'pfn']
    entry = {'name': first(raw, 'name') or GTA6_NAME, 'titleId': GTA6_TITLE_ID,
             'scid': GTA6_SCID if 'scid' in gaps else first(raw, 'scid', 'serviceConfigId', 'service_config_id'),
             'pfn': GTA6_PFN if 'pfn' in gaps else first(raw, 'pfn', 'packageFamilyName'),
             'raw_titlehub_entry': raw}
    target = require_gta6(target_metadata(entry))
    target['xuid'] = xuid
    return target, gaps


def discover(broker, report=None):
    """[GTA VI's game], always one: {'id', 'name', 'devices', 'ready', 'target', 'inHistory', 'source'}. report (a dict)
    gets what was found: titles (history entries read), pages, history ('ok', or why it gave nothing), inHistory, lookup
    (what the direct ask gave), filled (ids that came from GTA VI's own), named (title IDs of other entries named GTA VI)."""
    report = {} if report is None else report
    xuid = broker.state['xuid']
    report.update(titles=0, pages=0, history='ok', inHistory=False, truncated=False, lookup=None, filled=[], named=[],
                  hidden='')
    entry = None
    url, seen, continuation = history_url(xuid), set(), None
    try:
        for _ in range(1000):
            query = {'maxItems': PAGE}
            if continuation:
                query['continuationToken'] = continuation
            payload = ask(broker, url + '?' + urlencode(query))
            report['pages'] += 1
            report['titles'] += len(payload['titles'])
            for raw in payload['titles']:
                if is_gta6(raw):
                    if entry is None:
                        entry = raw
                elif isinstance(raw, dict) and gta_vi_name(raw.get('name')) and len(report['named']) < 3:
                    report['named'].append(str(raw.get('titleId', ''))[:12])     # a GTA VI under another title ID
            continuation = (payload.get('pagingInfo') or {}).get('continuationToken') or payload.get('continuationToken')
            if not continuation:
                report['truncated'] = len(payload['titles']) >= PAGE        # a full page and no next one: maybe cut short
                break
            if continuation in seen:
                raise Unanswered('repeated continuation token')
            seen.add(continuation)
        else:
            raise Unanswered('pagination limit')
    except Unanswered as e:
        report['history'] = str(e)
    report['inHistory'] = entry is not None
    report['hidden'] = history_hidden(report)
    source = 'history'
    if entry is None or missing_ids(entry):
        try:
            found = next((t for t in ask(broker, lookup_url(xuid))['titles'] if is_gta6(t)), None)
            gaps = missing_ids(found) if found is not None else None
            report['lookup'] = 'not listed' if found is None else ('without ' + '+'.join(gaps)) if gaps else 'ok'
            if found is not None and (entry is None or len(gaps) < len(missing_ids(entry))):
                entry, source = found, 'lookup'
                report['inHistory'] = report['inHistory'] or played(found)
        except Unanswered as e:
            report['lookup'] = str(e)
        except ToolError as e:
            # the history answered, so a lookup the broker couldn't make (refused, signing or sending failed) doesn't end
            # the sign-in: GTA VI's own ids are used, and the details say the lookup failed and where
            parts = native_parts(str(e))
            report['lookup'] = 'failed (%s)' % ('%s %s' % (parts['stage'], parts['hresult']) if parts else type(e).__name__)
    target, filled = gta6_target(entry or {}, xuid)
    report['filled'] = filled
    if entry is None:
        source = 'known'
    return [{'id': GTA6_TITLE_ID, 'name': target['name'], 'ready': True, 'target': target, 'source': source,
             'inHistory': report['inHistory'], 'historyHidden': bool(report['hidden']) and not report['inHistory'],
             'devices': entry.get('devices') if isinstance(entry, dict) and isinstance(entry.get('devices'), list) else []}]


def history_hidden(report):
    """How the history looked when Xbox privacy settings may hide it (they hide the game and app history, achievements
    included, and GTA VI with it): 'refused' (Title Hub answered 401 or 403), 'empty' (it answered with no titles at
    all), else ''. Empty can also be an account that hasn't played anything; a history that lists other games but not
    GTA VI can't be told apart from one that never had it."""
    if report.get('history') in ('HTTP 401', 'HTTP 403'):
        return 'refused'
    if report.get('history', 'ok') == 'ok' and not report.get('titles'):
        return 'empty'
    return ''


HIDDEN = {'empty': 'history looks hidden or empty (Xbox privacy settings can hide it)',
          'refused': 'history looks hidden (Title Hub refused it; Xbox privacy settings can hide it)'}


def gta_vi_name(name):
    return isinstance(name, str) and re.sub(r'[^a-z0-9]', '', name.casefold()) in {'grandtheftautovi', 'grandtheftauto6', 'gtavi', 'gta6'}


def summary(report, gamertag=''):
    """One line for the job log and the error's details: what Title Hub gave for this account. Names no other game."""
    if not report:
        return ''
    parts = ['account ' + gamertag if gamertag else '',
             'game history: %s titles in %s page(s)%s, GTA VI %s' % (
                 report.get('titles', 0), report.get('pages', 0),
                 '' if report.get('history', 'ok') == 'ok' else ' (%s)' % report['history'],
                 'listed' if report.get('inHistory') else 'not listed'),
             HIDDEN.get(report.get('hidden'), '') if not report.get('inHistory') else '',
             'history may be cut short' if report.get('truncated') and not report.get('inHistory') else '',
             'direct lookup: ' + str(report['lookup']) if report.get('lookup') else '',
             'GTA VI ids filled in: ' + '+'.join(report['filled']) if report.get('filled') else '',
             'named GTA VI under title ID ' + ','.join(report['named']) if report.get('named') else '']
    return '; '.join(p for p in parts if p)
