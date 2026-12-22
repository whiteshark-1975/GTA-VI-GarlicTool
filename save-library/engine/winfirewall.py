"""Windows Firewall and pairing (1.52.0): players hit CE-112025-1 ("can't find your other console") when Windows has no
inbound rule that lets the PS5 reach Save Garage on TCP 1004-1005 and UDP 1006.

status() reads, never changes: the inbound rules that cover those ports for Save Garage's program on the Private
profile, the network profiles in use (a Public network gets none of the Private rules), whether the firewall is on for
the Private profile, and the third-party firewalls Windows Security Center reports as actually on (Avast, Norton and
others have their own firewalls, which these rules don't reach); a product that is listed but switched off, expired or
half-removed is not named, so a stale registration can't be mistaken for an active firewall (1.56.0 false positive). It runs one PowerShell command and parses its JSON, so nothing depends on
the language Windows is in.

allow() adds the two rules, only when the player clicks the button for it: one elevated PowerShell run (Start-Process
-Verb RunAs, so Windows shows its UAC prompt) of New-NetFirewallRule (until 1.57.0, netsh with a script file).
Cancelling the prompt changes nothing. Afterwards status() is read again, so the page shows what Windows really has. Experimental: not tested on a Windows PC by us yet.

1.53.0: status() also names the rules that block Save Garage (DisplayName, group, program, ports, profile, and where the
rule comes from: this computer, or group policy / MDM, which an administrator controls), because a block rule is often a
broad one (any program, any port) that wf.msc doesn't list under Python. A block rule counts on the Private profile and on
every profile a network is using now (a Public network's block rules apply to it). disable_blocks() turns off exactly the
local block rules the player was shown, by their unique Name, in one elevated PowerShell run (UAC prompt), after the
player clicked for it; it never deletes a rule and leaves group-policy rules alone. allow(public=True) also adds the two
rules for Public networks, only when the player chose that (off by default). Third-party firewalls are named with the
vendor, so the page can say where in each one to allow Save Garage.

1.57.0 (a player whose "The firewall rules couldn't be added" stayed after saying Yes, also with python.exe added by
hand, on a Private network, from a moved folder): three ways a path with a non-English letter (a user folder such as
C:/Users/José) broke it. status() read PowerShell's output in the wrong code page (PowerShell writes the console's OEM one, Python read the
ANSI one), so the program in every rule came back changed and none matched; it now gets the JSON as base64 of UTF-8.
allow() handed the rules to netsh in a UTF-8 file, which netsh reads in the ANSI code page, so the rule named a program
that doesn't exist; the rules are now added by New-NetFirewallRule in an -EncodedCommand (UTF-16, no file, no code page).
And the program the rules name is now this process's own image (GetModuleFileNameW, long form): under a venv or the
Microsoft Store Python, sys.executable is a launcher and the program that listens is another one. evaluate() also names
the Save Garage rules that are there for another program path (a moved or older copy), so the page can say so.

1.58.0 (lowgraphiics, a PC with only Windows Security, told another firewall was installed): productState is decoded
as Windows defines it (the state bits are exactly on, so an expired product no longer counts; the owner bits say
Microsoft for Windows' own firewall whatever its name), a product whose program is gone from disk is a leftover
registration, a name with Windows or Microsoft in it is Windows' own, and a failed add is 'refused', never blamed on
another firewall. The products left out are in thirdPartyIgnored, with why.

All take run= (a function like subprocess.run) so the tests can mock Windows."""
import base64
import json
import ntpath
import os
import re
import subprocess
import sys
from pathlib import Path

# the two rules, by name: the TCP one has the name the Help's PowerShell command used since 1.37.2, so a player who ran
# that already has it
RULE_TCP = 'Save Garage PS5 TCP 1004-1005'
RULE_UDP = 'Save Garage PS5 UDP 1006'
RULE_TCP_PUBLIC = RULE_TCP + ' Public'            # the same two for Public networks, only when the player asks for them
RULE_UDP_PUBLIC = RULE_UDP + ' Public'
MAX_DISABLE = 24                                  # rule Names per elevated run (they go on its command line)
NEEDED = (('TCP', 1004), ('TCP', 1005), ('UDP', 1006))
NOWIN = 0x08000000 if os.name == 'nt' else 0      # CREATE_NO_WINDOW
CANCELLED = 1223                                  # ERROR_CANCELLED: the UAC prompt was answered No

PS_STATUS = r"""
$ErrorActionPreference = 'SilentlyContinue'
$o = [ordered]@{}
$o.profiles = @(Get-NetConnectionProfile | ForEach-Object { [ordered]@{alias = [string]$_.InterfaceAlias; category = [string]$_.NetworkCategory} })
$o.firewall = @(Get-NetFirewallProfile | ForEach-Object { [ordered]@{name = [string]$_.Name; enabled = [string]$_.Enabled} })
$ports = @{}; Get-NetFirewallPortFilter -All | ForEach-Object { $ports[$_.InstanceID] = $_ }
$apps = @{}; Get-NetFirewallApplicationFilter -All | ForEach-Object { $apps[$_.InstanceID] = $_ }
$o.rules = @(Get-NetFirewallRule -Direction Inbound -Enabled True | ForEach-Object {
  $p = $ports[$_.InstanceID]; $a = $apps[$_.InstanceID]
  [ordered]@{name = [string]$_.DisplayName; action = [string]$_.Action; profile = [string]$_.Profile;
             protocol = [string]$p.Protocol; port = (@($p.LocalPort) -join ','); program = [string]$a.Program;
             id = [string]$_.Name; group = [string]$_.DisplayGroup; source = [string]$_.PolicyStoreSource;
             sourceType = [string]$_.PolicyStoreSourceType} })
$o.thirdParty = @(Get-CimInstance -Namespace root/SecurityCenter2 -ClassName FirewallProduct | ForEach-Object {
  $x = [Environment]::ExpandEnvironmentVariables([string]$_.pathToSignedProductExe)
  [ordered]@{name = [string]$_.displayName; state = [string]$_.productState; exe = [string]$_.pathToSignedProductExe;
             found = $(if ($x -match '^[A-Za-z]:\\') { [string](Test-Path -LiteralPath $x) } else { '' })} })
$o.localRules = @(Get-NetFirewallProfile -PolicyStore ActiveStore | ForEach-Object { [ordered]@{name = [string]$_.Name; allow = [string]$_.AllowLocalFirewallRules} })
$o.service = [string](Get-Service -Name mpssvc).Status
$j = ConvertTo-Json -InputObject $o -Depth 4 -Compress
[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($j))
"""


def supported():
    return sys.platform == 'win32'


def _long(path):
    """A Windows path in its long form (C:\\Users\\JOHNSM~1 is C:\\Users\\John Smith), as is anywhere else."""
    path = str(path)
    if sys.platform != 'win32' or '~' not in path:
        return path
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(32768)
        n = ctypes.windll.kernel32.GetLongPathNameW(path, buf, len(buf))
        return buf.value if 0 < n < len(buf) else path
    except Exception:
        return path


def this_program():
    """The program the rules have to name: the image this process runs from, which is the one that listens (the workers
    start from sys.executable too, and land in the same image). Under a venv or the Microsoft Store Python, sys.executable
    is a launcher that starts another python.exe, and a rule for the launcher lets nothing in."""
    exe = sys.executable
    if sys.platform == 'win32':
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(32768)
            n = ctypes.windll.kernel32.GetModuleFileNameW(None, buf, len(buf))
            if 0 < n < len(buf):
                exe = buf.value
        except Exception:
            pass
        if exe.startswith('\\\\?\\') and not exe.startswith('\\\\?\\UNC\\'):
            exe = exe[4:]
    return _long(os.path.abspath(exe)) if exe else exe


def _as_list(v):
    """ConvertTo-Json gives one item where a list of one was meant; nothing gives null."""
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def _proto_ok(rule_proto, proto):
    p = str(rule_proto or 'Any').strip().upper()
    return p in ('ANY', '') or p == proto or p == {'TCP': '6', 'UDP': '17'}[proto]


def _port_ok(rule_port, port):
    """LocalPort as Windows gives it: Any, 1005, 1004-1005, a comma list of those, or keywords (RPC, PlayToDiscovery...)
    that never cover our ports."""
    for part in str(rule_port or 'Any').split(','):
        part = part.strip()
        if part.lower() in ('any', ''):
            return True
        m = re.fullmatch(r'(\d+)(?:-(\d+))?', part)
        if m and int(m[1]) <= port <= int(m[2] or m[1]):
            return True
    return False


def _profile_ok(rule_profile, profile='Private'):
    p = str(rule_profile or 'Any')
    return 'any' in p.lower() or profile.lower() in [x.strip().lower() for x in p.split(',')]


def _norm_path(x):
    """A Windows path for comparing: variables expanded (%USERPROFILE%), either slash, any case, no . or .. or doubled
    backslash, long form."""
    x = ntpath.expandvars(str(x).strip().strip('"')).replace('/', '\\')     # %VAR%, as Windows writes them
    head = '\\\\' if x.startswith('\\\\') else ''
    parts = []
    for part in x[len(head):].split('\\'):
        if part in ('', '.'):
            continue
        if part == '..' and parts:
            parts.pop()
            continue
        parts.append(part)
    return _long(head + '\\'.join(parts)).lower()


def _any_program(rule_program):
    return str(rule_program or 'Any').strip().strip('"').lower() in ('any', '')


def _program_ok(rule_program, program):
    return _any_program(rule_program) or _norm_path(rule_program) == _norm_path(program)


# the programs a Save Garage rule (or one a player adds by hand) names: the bundled Python, or the packaged executable
OUR_PROGRAMS = ('python.exe', 'pythonw.exe', 'savegarage.exe')


def _ours_elsewhere(rule, program):
    """An enabled allow rule that is Save Garage's (by its name, or one for a python.exe or SaveGarage.exe) but names
    another program path than this one: a moved or older copy, a rule added by hand for another Python, or a path a
    code page mangled."""
    if not _is(rule, 'allow') or _any_program(rule.get('program')) or _program_ok(rule.get('program'), program):
        return False
    name = str(rule.get('name') or '')
    base = _norm_path(rule.get('program')).rsplit('\\', 1)[-1]
    return name.startswith('Save Garage PS5') or base in OUR_PROGRAMS


# the profile each kind of network uses (Get-NetConnectionProfile's NetworkCategory)
CATEGORY = {'public': 'Public', 'private': 'Private', 'domainauthenticated': 'Domain'}

# third-party firewalls the page has a line for (where in each to allow Save Garage), by a word in the product's name
VENDORS = (('avast', 'avast'), ('avg', 'avg'), ('norton', 'norton'), ('symantec', 'norton'), ('mcafee', 'mcafee'),
           ('bitdefender', 'bitdefender'), ('eset', 'eset'), ('kaspersky', 'kaspersky'), ('comodo', 'comodo'),
           ('zonealarm', 'zonealarm'))


def vendor_of(name):
    words = re.findall(r'[a-z0-9]+', str(name).lower())
    joined = ''.join(words)
    for key, vendor in VENDORS:
        if key in words or (len(key) > 4 and key in joined):
            return vendor
    return ''


# productState, as Windows Security Center gives it (wscapi's WSC_SECURITY_PRODUCT_STATE and friends): bits 12-15 are the
# product's state, bits 8-11 who owns it, bits 4-7 whether its definitions are up to date
STATE_MASK, STATE_ON = 0xF000, 0x1000             # 0x0000 off, 0x1000 on, 0x2000 snoozed, 0x3000 expired
OWNER_MASK, OWNER_MS = 0x0F00, 0x0100             # 0x0000 another vendor, 0x0100 Microsoft (Windows itself)
# a firewall Windows itself provides, by a word in its name (as Windows writes it in any language: "Microsoft Defender
# Firewall", "Pare-feu Windows Defender", "Брандмауэр Защитника Windows", "Microsoft Defender ファイアウォール")
MS_WORDS = ('windows', 'microsoft')


def _state_int(state):
    """productState as a number (PowerShell gives it in decimal; hex is read too), or None when there is none."""
    s = str(state if state is not None else '').strip()
    for base in (10, 16):
        try:
            return int(s, base)
        except ValueError:
            pass
    return None


def _state_enabled(state):
    """Whether a Security Center product is actually on, from its productState: its state bits are exactly ON. Windows
    keeps the registration of a product that is switched off, snoozed, expired or improperly removed (an OEM McAfee
    trial, a half-removed Kaspersky), and that entry still carries a displayName: naming it as an active firewall is the
    1.56.0 false positive. Until 1.58.0 only the 0x1000 bit was tested, so an expired product (0x3000) read as on. A
    blank or unreadable state can't show it is on, so it doesn't count (1.58.0)."""
    v = _state_int(state)
    return v is not None and v & STATE_MASK == STATE_ON


def _is_microsoft(name, state=None, exe=''):
    """Whether a Security Center product is Windows' own (Microsoft Defender Firewall, Defender for Endpoint): its
    productState says Microsoft owns it, its name has Windows or Microsoft in it, or its program is Defender's."""
    v = _state_int(state)
    if v is not None and v & OWNER_MASK == OWNER_MS:
        return True
    if any(w in MS_WORDS for w in re.findall(r'[^\W_]+', str(name).lower())):
        return True
    e = str(exe or '').strip().strip('"').lower().replace('/', '\\')
    return e.startswith('windowsdefender:') or '\\windows defender' in e     # Defender, Defender for Endpoint (Advanced Threat Protection)


def _fw_product(entry):
    """A Security Center FirewallProduct as {'name', 'state': 'on'|'off'|'microsoft'|'missing'}: 'on' only for another
    vendor's firewall that Security Center reports as on and whose program is still on disk. New shape: {'name', 'state',
    'exe', 'found'} from PS_STATUS ('found' is 'False' when the product's program is gone: a registration an uninstall
    left behind). Old shape (the tests' plain strings, and any cached status from before 1.56.0): a bare name, taken as
    on unless the name is Windows' own, since no state is known."""
    if isinstance(entry, dict):
        name, state, exe = str(entry.get('name') or '').strip(), entry.get('state'), entry.get('exe') or ''
        if _is_microsoft(name, state, exe):
            return {'name': name, 'state': 'microsoft'}
        if not _state_enabled(state):
            return {'name': name, 'state': 'off'}
        if str(entry.get('found') or '').strip().lower() == 'false':
            return {'name': name, 'state': 'missing'}
        return {'name': name, 'state': 'on'}
    name = str(entry).strip()
    return {'name': name, 'state': 'microsoft' if _is_microsoft(name) else 'on'}


def _source(rule):
    """Where a rule comes from: 'local' (this computer, so it can be turned off here), 'policy' (group policy or MDM: an
    administrator controls it) or 'system' (Windows or a program keeps it: dynamic, generated, hard-coded)."""
    t = str(rule.get('sourceType') or '').strip().lower()
    if t in ('', 'local', 'none', 'hostfirewalllocal'):
        return 'local'
    if 'grouppolicy' in t or 'mdm' in t:
        return 'policy'
    return 'system'


def _matches(rule, proto, port, profile, program):
    return (_proto_ok(rule.get('protocol'), proto) and _port_ok(rule.get('port'), port)
            and _profile_ok(rule.get('profile'), profile) and _program_ok(rule.get('program'), program))


def _is(rule, action):
    return str(rule.get('action', '')).lower() == action


def evaluate(raw, program):
    """The page's view of status()'s raw JSON: what is missing, which rules block, and what to tell the player.
    missing: ports with no allow rule on the Private profile. blocked: ports a block rule covers on the Private profile or
    on a profile a network uses now (a block rule wins over any allow rule). blockRules: those rules, by name.
    publicMissing: when a network is Public, the ports with no allow rule on the Public profile."""
    rules = [r for r in _as_list(raw.get('rules')) if isinstance(r, dict)]
    fw = {str(f.get('name', '')).lower(): str(f.get('enabled', '')) for f in _as_list(raw.get('firewall')) if isinstance(f, dict)}
    on = lambda prof: fw.get(prof.lower(), 'True').lower() != 'false'   # NotConfigured means the default, which is on
    firewall_on = on('Private')
    profiles = [p for p in _as_list(raw.get('profiles')) if isinstance(p, dict)]
    in_use = {CATEGORY.get(str(p.get('category', '')).lower()) for p in profiles} - {None}
    public = sorted({str(p.get('alias', '')) for p in profiles if str(p.get('category', '')).lower() == 'public'})
    watch = [prof for prof in ('Private', 'Public', 'Domain') if (prof == 'Private' or prof in in_use) and on(prof)]

    missing, public_missing, blocked, block_rules = [], [], [], {}
    for proto, port in NEEDED:
        what = '%s %d' % (proto, port)
        hit = False
        for prof in watch:
            for r in rules:
                if _is(r, 'block') and _matches(r, proto, port, prof, program):
                    hit = True
                    key = r.get('id') or (r.get('name'), r.get('protocol'), r.get('port'), r.get('profile'), r.get('program'))
                    entry = block_rules.setdefault(str(key), {'rule': r, 'ports': []})
                    if what not in entry['ports']:
                        entry['ports'].append(what)
        if hit:
            blocked.append(what)
        elif firewall_on and not any(_is(r, 'allow') and _matches(r, proto, port, 'Private', program) for r in rules):
            missing.append(what)
        if public and on('Public') and not hit and not any(_is(r, 'allow') and _matches(r, proto, port, 'Public', program) for r in rules):
            public_missing.append(what)

    listed = []
    for entry in block_rules.values():
        r, src = entry['rule'], _source(entry['rule'])
        prog = str(r.get('program') or 'Any').strip().strip('"') or 'Any'
        listed.append({'id': str(r.get('id') or ''), 'name': str(r.get('name') or ''), 'group': str(r.get('group') or ''),
                       'program': prog, 'protocol': str(r.get('protocol') or 'Any'), 'port': str(r.get('port') or 'Any'),
                       'profile': str(r.get('profile') or 'Any'), 'source': str(r.get('source') or ''),
                       'sourceType': str(r.get('sourceType') or ''), 'from': src,
                       'local': src == 'local' and bool(r.get('id')), 'anyProgram': prog.lower() in ('any', ''),
                       'ports': entry['ports']})
    # only firewalls Security Center reports as actually on: a switched-off, expired or half-removed product is still
    # listed but isn't in charge, so naming it would be the 1.56.0 false positive (McAfee/Kaspersky claimed when absent)
    # 1.58.0 (lowgraphiics, a PC with only Windows Security): Windows' own firewall listed under a name without
    # "Windows" in it (Microsoft Defender Firewall), an expired product and a registration whose program is gone are
    # not another firewall either. The ones left out are kept, with why, for the card's details.
    products = [_fw_product(n) for n in _as_list(raw.get('thirdParty')) if n]
    third = sorted({x['name'] for x in products if x['name'] and x['state'] == 'on'})
    ignored = sorted({(x['name'], x['state']) for x in products if x['name'] and x['state'] != 'on'})
    # 1.56.0: an administrator's policy (group policy, Intune, Defender for Business) can say that only its own rules count:
    # AllowLocalFirewallRules False on the Private profile in the active store. Rules added here are then ignored.
    local = {str(x.get('name', '')).lower(): str(x.get('allow', '')) for x in _as_list(raw.get('localRules')) if isinstance(x, dict)}
    service = str(raw.get('service') or '')
    # Save Garage's rules (and python.exe rules) for another program path: they don't count, and the page says so
    elsewhere = sorted({str(r.get('program')).strip().strip('"') for r in rules if _ours_elsewhere(r, program)})
    return {'supported': True, 'checked': True, 'firewallOn': firewall_on, 'program': str(program),
            'needed': ['%s %d' % x for x in NEEDED], 'elsewhere': elsewhere,
            'localRulesOff': local.get('private', '').lower() == 'false',
            'serviceOff': bool(service) and service.lower() != 'running',
            'missing': missing, 'blocked': blocked, 'blockRules': listed,
            'needsRules': bool(missing or blocked),
            'public': public, 'publicMissing': public_missing,
            'thirdParty': third, 'thirdPartyInfo': [{'name': n, 'vendor': vendor_of(n)} for n in third],
            'thirdPartyIgnored': [{'name': n, 'why': w} for n, w in ignored]}


def status(program=None, run=subprocess.run):
    """What Windows has now (read only). Off Windows: {'supported': False}."""
    if not supported() and run is subprocess.run:
        return {'supported': False}
    program = program or this_program()
    try:
        out = run(['powershell', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-Command', PS_STATUS],
                  capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60, creationflags=NOWIN)
        raw = parse_status(out.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return {'supported': True, 'checked': False}
    if not isinstance(raw, dict):
        return {'supported': True, 'checked': False}
    return evaluate(raw, program)


def parse_status(stdout):
    """PS_STATUS's answer: base64 of the UTF-8 JSON (so no code page can change a path or a rule name on the way), on its
    last line. Plain JSON is read too. Raises ValueError when it is neither."""
    lines = [x.strip() for x in str(stdout or '').splitlines() if x.strip()]
    if not lines:
        return {}
    last = lines[-1]
    if last.startswith(('{', '[')):
        return json.loads(last)
    try:
        text = base64.b64decode(last, validate=True).decode('utf-8-sig')
    except (ValueError, UnicodeDecodeError) as e:
        raise ValueError('not base64 JSON') from e
    return json.loads(text)


def _ps_quote(s):
    return "'" + str(s).replace("'", "''") + "'"


def _elevated(exe, args):
    """PowerShell that runs exe with args elevated (UAC prompt), waits, and exits with its code, or 1223 when the prompt
    was answered No."""
    return ("try { $p = Start-Process -FilePath %s -ArgumentList @(%s) -Verb RunAs -WindowStyle Hidden "
            "-Wait -PassThru -ErrorAction Stop; exit $p.ExitCode } catch { $e = $_.Exception; "
            "while ($e -and -not $e.NativeErrorCode) { $e = $e.InnerException }; "
            "if ($e -and $e.NativeErrorCode -eq 1223) { exit 1223 }; exit 2 }") % (_ps_quote(exe), ', '.join(_ps_quote(x) for x in args))


def _rules(program, private=True, public=False):
    """(DisplayName, protocol, ports, profile) of each rule to add: the two for private networks, and the two for Public
    networks when the player chose that."""
    out = []
    for want, profile, tcp, udp in ((private, 'Private', RULE_TCP, RULE_UDP), (public, 'Public', RULE_TCP_PUBLIC, RULE_UDP_PUBLIC)):
        if want:
            out += [(tcp, 'TCP', '1004-1005', profile), (udp, 'UDP', '1006', profile)]
    return out


def add_script(program, private=True, public=False):
    """PowerShell, run elevated, that adds the rules for program (kept to Save Garage itself, and to the network this
    computer is on): exit 0 when every one was added, 4 when Windows refused any. New-NetFirewallRule takes the path as
    it is (no netsh script file, so no code page)."""
    adds = '; '.join("New-NetFirewallRule -DisplayName %s -Direction Inbound -Action Allow -Program $p -Profile %s "
                     "-Protocol %s -LocalPort %s -RemoteAddress LocalSubnet -Enabled True -ErrorAction Stop | Out-Null"
                     % (_ps_quote(name), profile, proto, ports) for name, proto, ports, profile in _rules(program, private, public))
    return "$p = %s; try { %s } catch { exit 4 }; exit 0" % (_ps_quote(program), adds)


def elevate_command(program, private=True, public=False):
    """The elevated PowerShell for add_script, handed over as -EncodedCommand (UTF-16: any letter in the path survives,
    and there is no script file to write or tamper with)."""
    enc = base64.b64encode(add_script(program, private, public).encode('utf-16-le')).decode('ascii')
    return _elevated('powershell.exe', ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-EncodedCommand', enc])


def disable_script(ids):
    """PowerShell, run elevated, that turns off (never deletes) each local rule by its unique Name; exit 0 when all were
    turned off, 3 when any wasn't. The Names are compared as they are (-Name would read [ ] and * in them as wildcards)."""
    return ("$ids = @(%s); try { $r = @(Get-NetFirewallRule -PolicyStore PersistentStore -ErrorAction Stop | "
            "Where-Object { $ids -contains $_.Name }) } catch { exit 3 }; $bad = $ids.Count - $r.Count; "
            "foreach ($x in $r) { try { $x | Disable-NetFirewallRule -ErrorAction Stop } catch { $bad++ } }; "
            "if ($bad) { exit 3 }; exit 0") % ', '.join(_ps_quote(i) for i in ids)


def disable_command(ids):
    """The elevated PowerShell for disable_script(ids), handed over as -EncodedCommand (no script file to tamper with)."""
    enc = base64.b64encode(disable_script(ids).encode('utf-16-le')).decode('ascii')
    return _elevated('powershell.exe', ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-EncodedCommand', enc])


def _powershell(command, run, timeout):
    out = run(['powershell', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-Command', command],
              capture_output=True, text=True, timeout=timeout, creationflags=NOWIN)
    return out.returncode


def manual_command(program, public=False):
    """PowerShell that adds the two rules by hand, for an administrator PowerShell window (Run as administrator), with
    Save Garage's own program path in it: what allow() does, for when it can't (1.56.0)."""
    out = []
    for profile, tcp, udp in (('Private', RULE_TCP, RULE_UDP),) + ((('Public', RULE_TCP_PUBLIC, RULE_UDP_PUBLIC),) if public else ()):
        for name, proto, port in ((tcp, 'TCP', '1004-1005'), (udp, 'UDP', '1006')):
            out.append("New-NetFirewallRule -DisplayName %s -Direction Inbound -Action Allow -Program %s -Profile %s "
                       "-Protocol %s -LocalPort %s -RemoteAddress LocalSubnet" % (_ps_quote(name), _ps_quote(program), profile, proto, port))
    return '\n'.join(out)


# why allow() couldn't add the rules (1.56.0, 0enj: "the firewall rules couldn't be added" said nothing more), for the page:
#   path        Save Garage's program path has a character the rule can't hold (a double quote or a line break)
#   powershell  PowerShell couldn't be started (missing, or blocked by an administrator)
#   timeout     nothing happened for 5 minutes: the permission prompt was left open
#   elevation   Windows didn't start the elevated run at all (not the No of the prompt): an account that can't
#               become administrator, or elevation blocked by policy
#   policy      an administrator's policy says only its own firewall rules count, so rules added here are ignored
#   service     the Windows Defender Firewall service isn't running, so Windows can't add rules
#   refused     the elevated add ran and Windows refused the rules (New-NetFirewallRule failed)
#   third_party Windows said yes, but the rules aren't there, and another vendor's firewall is on (Security Center)
#   blocked     the rules were added, but a block rule still wins (the page lists it)
#   unchecked   the rules may be there, but Windows didn't say (its status couldn't be read)
#   program     Windows said yes, but the Save Garage rules it lists name another program path (a moved or older
#               copy, or a path a code page changed), and none names this one
#   missing     Windows said yes, but the rules still aren't there
FAIL_ELEVATION = 2                                # _elevated's exit code when Start-Process -Verb RunAs itself failed


def allow(data_dir, program=None, run=subprocess.run, public=False, private=True):
    """Add the rules, elevated, after the player clicked for it: the two for private networks, and with public=True the
    two for Public networks too. {'result': 'added'|'cancelled'|'failed', 'status': ..., 'manual': the PowerShell to do
    it by hand, and on 'failed' 'reason': why (see above)}"""
    if not supported() and run is subprocess.run:
        return {'result': 'failed', 'reason': 'powershell', 'status': {'supported': False}}
    program = program or this_program()
    manual = manual_command(program, public)
    if '"' in program or '\n' in program or '\r' in program or not (private or public):
        return {'result': 'failed', 'reason': 'path', 'status': status(program, run), 'manual': manual}
    reason = None
    try:
        code = _powershell(elevate_command(program, private, public), run, 300)
    except subprocess.TimeoutExpired:
        reason, code = 'timeout', -1
    except (OSError, subprocess.SubprocessError):
        reason, code = 'powershell', -1
    try:                                    # an older version's script file, if one was left behind
        (Path(data_dir) / 'firewall_rules.txt').unlink()
    except OSError:
        pass
    now = status(program, run)
    if code == CANCELLED:
        return {'result': 'cancelled', 'status': now, 'manual': manual}
    # status() reads the rules on this computer (the persistent store), so under a policy that ignores them the new rules
    # look present while Windows doesn't use them: that is no success
    ok = (now.get('checked') and not now.get('missing') and not now.get('blocked') and not (public and now.get('publicMissing'))
          and not now.get('localRulesOff'))
    if code == 0 and ok:
        return {'result': 'added', 'status': now, 'manual': manual}
    return {'result': 'failed', 'reason': fail_reason(reason, code, now), 'code': code, 'status': now, 'manual': manual}


def fail_reason(reason, code, now):
    """Why allow() failed (the list above), from what went wrong running it and what Windows has afterwards. A policy that
    ignores local rules or a stopped firewall service explains a failed add as well as one that 'worked'."""
    if reason:
        return reason
    if code == FAIL_ELEVATION:
        return 'elevation'
    if now.get('localRulesOff'):
        return 'policy'
    if now.get('serviceOff'):
        return 'service'
    if not now.get('checked'):
        return 'unchecked'
    if code != 0:
        # the elevated add itself failed: that is Windows refusing the rules, whatever else is installed. Until 1.58.0
        # this said another firewall was in charge whenever one was listed, which named one on a PC that has none
        return 'refused'
    if now.get('blocked'):
        return 'blocked'
    if now.get('thirdParty'):
        return 'third_party'
    return 'program' if now.get('elsewhere') else 'missing'


def disable_blocks(ids, program=None, run=subprocess.run):
    """Turn off the block rules the player was shown, after they clicked for it: only those of ids that still block Save
    Garage and come from this computer (group-policy rules are left alone), elevated, never deleted. Then read status()
    again. {'result': 'disabled'|'cancelled'|'failed', 'status': ..., 'skipped': [names an administrator controls]}"""
    if not supported() and run is subprocess.run:
        return {'result': 'failed', 'status': {'supported': False}}
    program = program or this_program()
    before = status(program, run)
    if not before.get('checked'):
        return {'result': 'failed', 'status': before, 'skipped': []}
    wanted = {str(i) for i in (ids or []) if isinstance(i, str) and i}
    shown = [r for r in before.get('blockRules', []) if r['id'] in wanted]
    targets = [r['id'] for r in shown if r['local']][:MAX_DISABLE]
    skipped = [r['name'] for r in shown if not r['local']]
    if not targets:
        return {'result': 'failed' if before.get('blockRules') else 'disabled', 'status': before, 'skipped': skipped}
    try:
        code = _powershell(disable_command(targets), run, 300)
    except (OSError, subprocess.SubprocessError):
        code = -1
    now = status(program, run)
    if code == CANCELLED:
        return {'result': 'cancelled', 'status': now, 'skipped': skipped}
    left = {r['id'] for r in now.get('blockRules', [])} & set(targets)
    ok = code == 0 and now.get('checked') and not left
    return {'result': 'disabled' if ok else 'failed', 'status': now, 'skipped': skipped}
