# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Routing for the key and save-crypto fallbacks when more than one is in play (ps5-pool/05 step C: GarlicSaves stays
primary, and behind it an ordered set of services can stand in).

Today Save Garage has exactly one fallback for keys (garlic.OracleRelay.local) and one for the save crypto
(garlic.FailoverGarlic.fallback): a worker on the user's own console, or the maintainer's relay at savegarage.dev. The
volunteer pool adds a third. Rather than build a parallel path, this module provides composite services that present the
very same interface as a single RelayWorker/RelayCrypto/LocalWorker and, inside, try an ordered list of members, each
behind its own consent/availability gate. So OracleRelay and FailoverGarlic are handed one `local`/`fallback` as before
and never learn there is a chain.

Consent is the point of the gates and is kept EXACT and testable: a member is used only when its gate says yes. The
pool's two gates are separate and both default off (engine/app.py pool_keys_allowed / pool_crypt_allowed): routing keys
to the pool (ppr_derive, which sends no save) needs the lighter keys consent; routing a save to the pool
(decrypt/encrypt/resign, which sends the save and its PSN account ID to a volunteer's console) needs the explicit crypt
consent. A chain with no gate open behaves as if there were no fallback at all, so with the pool off and nothing else
configured the behaviour is byte-for-byte today's (a single-member chain just forwards to that member).

Order is the list order (engine/app.py builds it: own worker, then pool, then the maintainer backup, by default)."""
import garlic


class Member:
    """One service in a chain, with the gate that must say yes before it is used. service is a RelayWorker/PoolWorker
    (keys) or RelayCrypto/PoolCrypto/LocalWorker (crypt); allow() is the consent/availability check."""

    def __init__(self, service, allow=None):
        self.service = service
        self.allow = allow

    def ok(self):
        """Whether this member may be used now: it exists, it is available (has a token, when it reports one) and its
        gate says yes. Any error in the gate counts as no."""
        s = self.service
        if s is None:
            return False
        avail = getattr(s, 'available', None)
        try:
            if avail is not None and not avail():
                return False
            return self.allow is None or bool(self.allow())
        except Exception:
            return False


class _Chain:
    """Common parts of the key and crypt chains: the ordered members, the service name of whichever member is working
    now (so the page and the job log can name it, e.g. a community console), and the open-gate check OracleRelay and
    FailoverGarlic use to decide whether to go to the fallback at all."""

    def __init__(self, members, default_service):
        self.members = list(members)
        self._default = default_service
        self._active = None

    def any_allowed(self):
        return any(m.ok() for m in self.members)

    @property
    def SERVICE(self):
        """The service name to show now: the member working (or that just worked) when one is set, else the first
        open-gate member (the one that will be tried first), else the default. So a log line written before the job
        runs still names the right service, not a gated-off one."""
        if self._active:
            return self._active
        for m in self.members:
            if m.ok():
                return getattr(m.service, 'SERVICE', self._default)
        return self._default

    def available(self):
        return any(m.service is not None for m in self.members)

    def reachable(self):
        for m in self.members:
            if not m.ok():
                continue
            fn = getattr(m.service, 'reachable', None)
            try:
                if fn is None or fn():
                    return True
            except Exception:
                continue
        return False


class KeyChain(_Chain):
    """A fallback key service for garlic.OracleRelay (its `local`): tries each open-gate member in order for the 40-byte
    key material. A member that can't serve (not signed in, no answer, down, rate limited) hands on to the next; a
    wrong-clock refusal stops the chain (the clock is this computer's, the same for every member). The SERVICE of the
    member that answers is recorded so OracleRelay logs the right name."""

    # a member failing for one of these means "try the next one"; anything else (a clock refusal) is about this computer
    PASS_ON = (garlic.NotSignedIn, garlic.NetworkError, garlic.Unavailable, garlic.RateLimited, garlic.KeyDisabled)

    def __init__(self, members, default_service='the Save Garage pool'):
        super().__init__(members, default_service)

    def derive(self, client_hex, server_hex, timeout=None, on_request=None, on_status=None, wanted=None):
        last = None
        for m in self.members:
            if not m.ok():
                continue
            self._active = getattr(m.service, 'SERVICE', self._default)
            try:
                return m.service.derive(client_hex, server_hex, timeout=timeout, on_request=on_request,
                                        on_status=on_status, wanted=wanted)
            except garlic.ClockRefused:
                raise
            except self.PASS_ON as e:
                last = e
                continue
        if last is not None:
            raise last
        raise garlic.NotSignedIn()


class CryptChain(_Chain):
    """A save-crypto fallback for garlic.FailoverGarlic (its `fallback`): decrypt, encrypt and resign tried across the
    open-gate members in order, plus the status() FailoverGarlic reads to decide a hedge. Each member is given only the
    keyword arguments it understands (the relay/pool take busy_tries and stop; a LocalWorker takes neither), so mixing a
    console worker with the pool is safe. The member that does the job sets SERVICE, which the page and the job log use
    to name it (the maintainer backup, or a community console in the pool)."""
    NOT_FREE = ('busy', 'queued', 'down', 'off')
    # a member failing for one of these means the save never left for it, so the next member may try; a job that failed
    # on the save itself (JobFailed) or a refusal propagates, as FailoverGarlic expects from a single fallback
    PASS_ON = (garlic.NotSignedIn, garlic.NetworkError, garlic.Unavailable)

    def __init__(self, members, default_service='the Save Garage pool'):
        super().__init__(members, default_service)

    @property
    def STOPPABLE(self):
        """True only when every member can be cancelled mid-job (the relay and the pool can; a LocalWorker cannot), so
        FailoverGarlic sets up Cancel exactly as it would for the members present."""
        got = [getattr(m.service, 'STOPPABLE', False) for m in self.members if m.service is not None]
        return bool(got) and all(got)

    @property
    def BUSY_TRIES(self):
        for m in self.members:
            v = getattr(m.service, 'BUSY_TRIES', None)
            if v:
                return v
        return None

    def status(self):
        """The best state across the open-gate members: 'idle' if any is idle, else 'unknown' if any can't say, else the
        first not-free state. 'unknown' when the chain is empty. FailoverGarlic uses this to decide a hedge."""
        seen = []
        for m in self.members:
            if not m.ok():
                continue
            fn = getattr(m.service, 'status', None)
            try:
                v = fn() if fn is not None else 'unknown'
            except Exception:
                v = 'unknown'
            if v == 'idle':
                return 'idle'
            seen.append(v if v in self.NOT_FREE + ('unknown',) else 'unknown')
        if not seen:
            return 'unknown'
        return 'unknown' if 'unknown' in seen else seen[0]

    def _member_kw(self, service, kw):
        out = dict(kw)
        if 'stop' in out and not getattr(service, 'STOPPABLE', False):
            out.pop('stop')
        if 'busy_tries' in out and getattr(service, 'BUSY_TRIES', None) is None:
            out.pop('busy_tries')
        return out

    def _run(self, op, args, kw):
        last = None
        for m in self.members:
            if not m.ok():
                continue
            self._active = getattr(m.service, 'SERVICE', self._default)
            try:
                return getattr(m.service, op)(*args, **self._member_kw(m.service, kw))
            except self.PASS_ON as e:
                last = e
                continue
        if last is not None:
            raise last
        raise garlic.NotSignedIn()

    def decrypt(self, image_path, out_dir, on_status=None, *, busy_tries=None, stop=None):
        return self._run('decrypt', (image_path, out_dir), {'on_status': on_status, 'busy_tries': busy_tries, 'stop': stop})

    def encrypt(self, workspace_zip, account_id_hex, out_path, on_status=None, *, busy_tries=None, stop=None):
        return self._run('encrypt', (workspace_zip, account_id_hex, out_path),
                         {'on_status': on_status, 'busy_tries': busy_tries, 'stop': stop})

    def resign(self, image_path, account_id_hex, out_path, on_status=None, *, busy_tries=None, stop=None):
        return self._run('resign', (image_path, account_id_hex, out_path),
                         {'on_status': on_status, 'busy_tries': busy_tries, 'stop': stop})
