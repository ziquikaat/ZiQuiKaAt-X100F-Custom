"""Host-only reference contract for a fail-closed preload publication.
No firmware bindings, memory addresses, camera commands, or boot artifact output.
A model success is explicitly not authorization for a real boot.
"""
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

class Receipt(Enum):
    OK="ok"
    REJECTED="rejected_known_completion"
    UNKNOWN="unknown_completion"

@dataclass(frozen=True)
class State:
    owner:int
    mask:int
    core:int
    controllable:bool

@dataclass(frozen=True)
class CacheReceipt:
    status:Receipt
    owner:int
    core:int
    barriers_verified:bool

@dataclass(frozen=True)
class Outcome:
    result:str
    detail:str
    original_mask_restored:bool
    modeled_publication_complete:bool=False
    actual_handoff_permitted:bool=False

class Adapter(Protocol):
    def observe(self)->State: ...
    def set_affinity(self,mask:int)->Receipt: ...
    def publish_cache(self,core:int)->CacheReceipt: ...

def _usable(s):
    return (isinstance(s,State) and type(s.owner) is int and s.owner>0
            and type(s.mask) is int and s.mask in (1,2,3)
            and type(s.core) is int and s.core in (0,1)
            and s.controllable is True)

def _paired(s,owner):
    return _usable(s) and s.owner==owner

def _consistent(s):
    return bool(s.mask & (1<<s.core))

def _unknown(detail):
    return Outcome("UNCERTAIN_STOP",detail,False)

def _restore(adapter,initial,detail):
    """Only known-completion failure paths may enter; no blind retry."""
    try:
        before=adapter.observe()
        if not _paired(before,initial.owner):
            return _unknown(detail+": rollback ownership/state not verified")
        if before.mask==initial.mask and _consistent(before):
            return Outcome("REJECTED_RESTORED",detail,True)
        status=adapter.set_affinity(initial.mask)
        if status is not Receipt.OK:
            return _unknown(detail+": restoration not acknowledged")
        after=adapter.observe()
        if not (_paired(after,initial.owner) and after.mask==initial.mask and _consistent(after)):
            return _unknown(detail+": restoration readback failed")
        return Outcome("REJECTED_RESTORED",detail,True)
    except Exception:
        return _unknown(detail+": restoration completion unknown")

def transact(adapter:Adapter)->Outcome:
    try:
        initial=adapter.observe()
    except Exception:
        return Outcome("REFUSED", "initial state unavailable; no change requested",False)
    if not (_usable(initial) and _consistent(initial)):
        return Outcome("REFUSED","initial state unqualified; no change requested",False)

    # An unqualified adapter cannot be used on a camera; this contract is host-only.
    try:
        for core in (0,1):
            target=1<<core
            status=adapter.set_affinity(target)
            if status is Receipt.REJECTED:
                return _restore(adapter,initial,"affinity change rejected")
            if status is not Receipt.OK:
                return _unknown("affinity change completion unknown")
            observed=adapter.observe()
            if not _paired(observed,initial.owner):
                return _unknown("affinity readback ownership/state lost")
            if observed.mask!=target or observed.core!=core:
                return _restore(adapter,initial,"affinity/current-core readback mismatch")
            confirmation=adapter.publish_cache(core)
            if not isinstance(confirmation,CacheReceipt):
                return _unknown("cache completion receipt missing")
            if confirmation.owner!=initial.owner:
                return _unknown("cache receipt ownership mismatch")
            if confirmation.status is Receipt.REJECTED:
                return _restore(adapter,initial,"cache publication rejected")
            if confirmation.status is not Receipt.OK:
                return _unknown("cache publication completion unknown")
            if confirmation.core!=core or confirmation.barriers_verified is not True:
                return _restore(adapter,initial,"cache proof mismatch")
        # Publication on both cores is insufficient until original mask is restored.
        status=adapter.set_affinity(initial.mask)
        if status is not Receipt.OK:
            return _unknown("final restoration not acknowledged")
        final=adapter.observe()
        if not (_paired(final,initial.owner) and final.mask==initial.mask and _consistent(final)):
            return _unknown("final restoration readback failed")
        return Outcome("MODEL_READY","both cache receipts and restoration verified in model",True,True)
    except Exception:
        return _unknown("adapter exception; completion unknown")
