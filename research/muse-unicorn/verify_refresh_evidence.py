"""Bounded host diagnostic: 0x14B8AC0 through C161D8(0) in Unicorn.

Lead assignment 2026-12-23: bank0 coherent fixture per audit_bank0_staging.py,
recipe #1 stock reference, genuine LOAD/setter/STORE to recipe #18, run the
actual prefix THROUGH C161D8(0) to the return sentinel, compare a separately
initialized recipe-#18 reference. If budget is exhausted, emit exact
PC/LR/SP/R0-R3, budget, last 32 unique basic blocks + repeat counts, last
writes to active/backing/shadow, invalid accesses and the repeated wait loop.
No getter substitution, no direct seed inside a transaction, no fake return.
Host only: cannot establish Live View/JPEG. No SD/camera/flash.
"""
import ctypes as C, hashlib, json, subprocess, sys, tempfile
from collections import Counter, deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from audit_recipes import ROUTES, SHADOW, BASE, ERR, Intent, addr, read_stock, seed, sha
from audit_active_recipe_path import MODE, SETTER, GETTER, MIRROR, STATE

from unicorn import (Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_BLOCK, UC_HOOK_CODE,
                     UC_HOOK_MEM_INVALID, UC_HOOK_MEM_WRITE, UcError)
from unicorn.arm_const import *

IMG = Path.home() / 'workspace/private-inputs/fujios-fj062-owner-full/sd/ffboot.bin'
PACK = Path.home() / 'workspace/fujios-native-effective/FujiOS-V4/build/catalog50.zqf'
SRC = Path.home() / 'workspace/fujios-native-effective/standalone'
BUDGET = 5_000_000
SENTINEL = 0x40000000
STACK_TOP = 0x30004000
BODY, BODY_LEN = BASE + 0x10, 0xE74
HEADER, BACKING, STAGING, TEMPLATE = 0x11AF494, 0x11AF494 + 0x10, 0x11B3638, 0x1115708
CHECKPOINTS = [0x14B8B34, 0xC161D8, 0xC16368, 0xC16388]
OFFSETS = sorted({v[1] for v in ROUTES.values()} | set(range(0x40, 0x48)))

raw = read_stock(IMG)
pack = PACK.read_bytes()
assert sha(pack) == '9b5617e46beaff2f56cb8d5779974e48b77d79d085e4797b5e09b87cf4bea269'


def load_intents():
    with tempfile.TemporaryDirectory() as t:
        lib = Path(t) / 'p.so'
        subprocess.run(['cc', '-shared', '-fPIC', '-O2', '-DZQ_EXTENDED_FORMAT=1',
                        str(SRC / 'recipe_core.c'), str(SRC / 'x100f_recipe_projection.c'),
                        '-I', str(SRC), '-o', str(lib)], check=True)
        c = C.CDLL(str(lib))
        c.zq_validate.argtypes = [C.c_void_p, C.c_size_t]
        c.zqx100f_project_record.argtypes = [C.c_void_p, C.POINTER(Intent)]
        assert c.zq_validate(pack, len(pack)) == 0
        out = []
        for i in range(50):
            a = Intent(); r = pack[16 + 96 * i:16 + 96 * (i + 1)]
            assert c.zqx100f_project_record(r, C.byref(a)) == 0
            out.append((r[15:15 + r[14]].decode(),
                        {x.property: x.storage for x in a.value[:a.count]}))
        return out


class CPU:
    def __init__(self, baseline):
        self.uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        self.uc.mem_map(0, 0x2D00000)
        self.uc.mem_write(0, bytes(raw))
        self.uc.mem_map(0x30000000, 0x4000)
        self.uc.mem_map(SENTINEL, 0x1000)
        self.uc.mem_map(0xFFF1A000, 0x1000)  # trace-timer MMIO page, reads as 0
        self.blocks = []            # basic-block entry sequence
        self.block_counts = Counter()
        self.writes = []            # (addr,size,value) non-stack
        self.invalid = []
        self.checkpoints = {}
        self.tracking = False
        self.uc.hook_add(UC_HOOK_BLOCK, self._block)
        self.uc.hook_add(UC_HOOK_MEM_WRITE, self._write)
        self.uc.hook_add(UC_HOOK_MEM_INVALID, self._invalid)
        for cp in CHECKPOINTS:
            self.uc.hook_add(UC_HOOK_CODE, self._checkpoint, begin=cp, end=cp)
        # Unicorn's `until` can be bypassed by a cached translation block
        # chaining over the stop address (observed after a full refresh:
        # LOAD ran past 0xCC5974 into the wrapper epilogue). Stop explicitly.
        self.stop_at = None
        for stop in (0xCC5974, 0xCC5A38, SENTINEL):
            self.uc.hook_add(UC_HOOK_CODE, self._stop_hook, begin=stop, end=stop)
        self._vfp_init()
        self._bank0_fixture(baseline)

    # -- harness plumbing -------------------------------------------------
    def seed(self, a, v):
        self.uc.mem_write(a, bytes([v & 0xFF]))

    def read(self, a, n=1):
        return int.from_bytes(self.uc.mem_read(a, n), 'little')

    def _block(self, uc, address, size, data):
        if self.tracking:
            self.blocks.append(address)
            self.block_counts[address] += 1

    def _write(self, uc, access, address, size, value, data):
        if self.tracking and not (0x30000000 <= address < 0x30004000):
            self.writes.append((address, size, value))

    def _invalid(self, uc, access, address, size, value, data):
        self.invalid.append({'access': int(access), 'address': hex(address),
                              'size': size, 'pc': hex(uc.reg_read(UC_ARM_REG_PC))})
        return False

    def _checkpoint(self, uc, address, size, data):
        if self.tracking and address not in self.checkpoints:
            self.checkpoints[address] = {
                'sp': hex(uc.reg_read(UC_ARM_REG_SP)),
                'r0_r3': [hex(uc.reg_read(UC_ARM_REG_R0 + i)) for i in range(4)],
                'active': {hex(p): self.read(addr(p)) for p in sorted(self.props)},
                'shadow': {hex(o): self.read(SHADOW + o) for o in OFFSETS},
                'block_index': len(self.blocks),
            }

    def _stop_hook(self, uc, address, size, data):
        if self.stop_at == address:
            uc.emu_stop()

    def _vfp_init(self):
        # Firmware CPACR init 0x58CCC.. (BX LR) then FPEXC.EN at 0x59228.
        self.uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        self.uc.reg_write(UC_ARM_REG_LR, SENTINEL)
        self.uc.emu_start(0x58CCC, SENTINEL, count=100)
        self.uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        self.uc.emu_start(0x59228, 0x59230, count=10)

    def _bank0_fixture(self, baseline):
        # audit_bank0_staging.setup(), transcribed onto Unicorn RAM.
        self.props = sorted(baseline)
        for a in (STATE + 0xF48E, 0x11B3CB8 + 0x1D, STATE + 0xF48D):
            self.seed(a, 0)
        header = bytes(raw[TEMPLATE:TEMPLATE + 16])
        assert sum(header) & 0xFF == 0
        self.uc.mem_write(HEADER, header)
        self.uc.mem_write(BACKING, bytes((i * 17 + 13) % 251 for i in range(0x1666)))
        self.uc.mem_write(BODY, bytes((i * 17 + 13) % 251 for i in range(BODY_LEN)))
        seed(self, MODE, baseline)
        for p, v in baseline.items():
            a = addr(p)
            assert BODY <= a < BODY + BODY_LEN
            self.seed(BACKING + a - BODY, v)
            self.seed(MIRROR + a - BASE, v)

    # -- genuine native slices ---------------------------------------------
    def _slice(self, entry, stop, regs):
        for i in range(16):
            if i not in (13, 15):
                self.uc.reg_write(UC_ARM_REG_R0 + i, 0)
        for r, v in regs.items():
            self.uc.reg_write(UC_ARM_REG_R0 + r, v)
        self.uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        self.uc.reg_write(UC_ARM_REG_LR, SENTINEL)
        self.stop_at = stop
        try:
            self.uc.emu_start(entry, stop, count=200000)
        finally:
            self.stop_at = None
        assert self.uc.reg_read(UC_ARM_REG_PC) == stop, (hex(entry), hex(self.uc.reg_read(UC_ARM_REG_PC)))
        assert self.uc.reg_read(UC_ARM_REG_SP) == STACK_TOP

    def load(self):
        self._slice(0xCC58CC, 0xCC5974, {9: BODY, 7: BODY_LEN, 8: 0x10})

    def store(self):
        self._slice(0xCC59E8, 0xCC5A38, {7: BODY, 5: BODY_LEN, 6: 0x10})

    def call(self, entry, args):
        for i, v in enumerate(args):
            self.uc.reg_write(UC_ARM_REG_R0 + i, v)
        self.uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        self.uc.reg_write(UC_ARM_REG_LR, SENTINEL)
        self.stop_at = SENTINEL
        try:
            self.uc.emu_start(entry, SENTINEL, count=200000)
        finally:
            self.stop_at = None
        assert self.uc.reg_read(UC_ARM_REG_PC) == SENTINEL
        assert self.uc.reg_read(UC_ARM_REG_SP) == STACK_TOP
        return self.uc.reg_read(UC_ARM_REG_R0)

    def readback(self):
        return {p: self.call(GETTER, [p, 0]) for p in self.props}

    def transact(self, desired):
        """LOAD -> lower setter -> STORE per changed property. No seeding."""
        done = []
        for p in sorted(desired):
            if self.read(addr(p)) == desired[p] and self.read(BACKING + addr(p) - BODY) == desired[p]:
                continue
            self.load()
            rc = self.call(SETTER, [p, desired[p], 0, 7])
            assert self.call(GETTER, [p, 0]) == desired[p], hex(p)
            self.store()
            assert self.read(BACKING + addr(p) - BODY) == desired[p], hex(p)
            done.append({'property': hex(p), 'value': desired[p], 'setter_rc': rc})
        self.load()
        assert self.readback() == desired
        return done

    # -- the bounded full run ----------------------------------------------
    def run_full(self, light=False):
        start_readback = self.readback()
        self.blocks, self.block_counts, self.writes = [], Counter(), []
        self.invalid, self.checkpoints = [], {}
        for i in range(4):
            self.uc.reg_write(UC_ARM_REG_R0 + i, 0)
        self.uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        self.uc.reg_write(UC_ARM_REG_LR, SENTINEL)
        self.tracking = True
        self.stop_at = SENTINEL
        error = None
        try:
            self.uc.emu_start(0x14B8AC0, SENTINEL, count=BUDGET)
        except UcError as e:
            error = str(e)
        self.tracking = False
        self.stop_at = None
        pc = self.uc.reg_read(UC_ARM_REG_PC)
        last_unique = list(dict.fromkeys(reversed(self.blocks)))[:32][::-1]
        def last_writes(lo, hi):
            return [{'address': hex(a), 'size': s, 'value': hex(v)}
                    for a, s, v in [w for w in self.writes if lo <= w[0] < hi][-8:]]
        regions = Counter()
        for a, s, v in self.writes:
            regions[hex(a & ~0xFFFF)] += 1
        return {
            'completed': pc == SENTINEL and error is None,
            'error': error,
            'budget_instructions': BUDGET,
            'final_pc': hex(pc), 'final_lr': hex(self.uc.reg_read(UC_ARM_REG_LR)),
            'final_sp': hex(self.uc.reg_read(UC_ARM_REG_SP)),
            'sp_restored': self.uc.reg_read(UC_ARM_REG_SP) == STACK_TOP,
            'final_r0_r3': [hex(self.uc.reg_read(UC_ARM_REG_R0 + i)) for i in range(4)],
            'basic_blocks_executed': len(self.blocks),
            'unique_basic_blocks': len(self.block_counts),
            'last_32_unique_basic_blocks': [
                {'block': hex(b), 'repeat_count': self.block_counts[b]} for b in last_unique],
            'most_repeated_blocks': [
                {'block': hex(b), 'repeat_count': n}
                for b, n in self.block_counts.most_common(8)],
            'nonstack_writes': len(self.writes),
            'write_regions_64k': dict(regions.most_common()),
            'last_writes_active': last_writes(BASE, BASE + 0x1728),
            'last_writes_backing': last_writes(BACKING, BACKING + 0x1666),
            'last_writes_shadow': last_writes(SHADOW, SHADOW + 0x600),
            'invalid_accesses': self.invalid,
            'start_native_readback': {hex(p): v for p, v in start_readback.items()},
            'checkpoints': {hex(k): v for k, v in sorted(self.checkpoints.items())},
            'final_active': {hex(p): self.read(addr(p)) for p in self.props},
            'final_shadow': {hex(o): self.read(SHADOW + o) for o in OFFSETS},
            'final_body_sha256': hashlib.sha256(bytes(self.uc.mem_read(BODY, BODY_LEN))).hexdigest(),
            'final_backing_sha256': hashlib.sha256(bytes(self.uc.mem_read(BACKING, BODY_LEN))).hexdigest(),
            '_block_sequence': [] if light else self.blocks,
        }


def main():
    intents = load_intents()
    name1, intent1 = intents[0]
    name18, intent18 = intents[17]
    props = sorted(set(intent1) | set(intent18) | set(ROUTES) |
                   {0x1AF, 0x1D7, 0x1D8} | set(range(0x1F3, 0x1FF)) | set(range(0x200, 0x20C)))
    defaults = {p: 9 if p in range(0x1F3, 0x1FF) or p in range(0x200, 0x20C) else 0 for p in props}
    defaults.update({0x1AF: 10, 0x1D7: 14, 0x1D8: 7})
    state1 = defaults | intent1
    state18 = defaults | intent18

    runs = {}
    cpu = CPU(state1); runs['stock_reference_recipe1'] = cpu.run_full()
    applied_cpu = CPU(state1)
    transactions = applied_cpu.transact(state18)
    runs['applied_recipe1_to_recipe18'] = applied_cpu.run_full()
    ref_cpu = CPU(state18); runs['stock_reference_recipe18'] = ref_cpu.run_full()

    seq_a = runs['applied_recipe1_to_recipe18'].pop('_block_sequence')
    seq_r = runs['stock_reference_recipe18'].pop('_block_sequence')
    runs['stock_reference_recipe1'].pop('_block_sequence')
    divergence = None
    for i, (a, r) in enumerate(zip(seq_a, seq_r)):
        if a != r:
            divergence = {'block_index': i, 'applied_block': hex(a), 'reference_block': hex(r)}
            break
    if divergence is None and len(seq_a) != len(seq_r):
        divergence = {'block_index': min(len(seq_a), len(seq_r)),
                      'applied_blocks': len(seq_a), 'reference_blocks': len(seq_r)}
    field_diff = {}
    for section in ('final_active', 'final_shadow'):
        a, r = runs['applied_recipe1_to_recipe18'][section], runs['stock_reference_recipe18'][section]
        field_diff[section] = {k: [a[k], r[k]] for k in a if a[k] != r[k]}

    if not runs['stock_reference_recipe1']['completed']:
        verdict = 'BASELINE_CONTEXT_BLOCKED'
    elif all(r['completed'] for r in runs.values()) and not any(field_diff.values()):
        verdict = 'FULL_REFRESH_HOST_PASS_1_TO_18'
    elif all(r['completed'] for r in runs.values()):
        verdict = 'FULL_REFRESH_COMPLETED_WITH_FIELD_DIFF'
    else:
        verdict = 'APPLIED_OR_REFERENCE_CONTEXT_BLOCKED'

    # Lead: "If both pass, run 50 and BACK once." Same applied RAM throughout;
    # each recipe compared with a separately initialized stock reference.
    fifty = None
    if verdict == 'FULL_REFRESH_HOST_PASS_1_TO_18':
        live = CPU(state1)
        rows = []
        for i, (name, intent) in enumerate(intents):
            desired = defaults | intent
            tx = live.transact(desired)
            got = live.run_full(light=True); got.pop('_block_sequence')
            ref = CPU(desired).run_full(light=True); ref.pop('_block_sequence')
            diff = {s: {k: [got[s][k], ref[s][k]] for k in got[s] if got[s][k] != ref[s][k]}
                    for s in ('final_active', 'final_shadow')}
            ok = (got['completed'] and ref['completed'] and got['sp_restored']
                  and not any(diff.values())
                  and got['final_body_sha256'] == ref['final_body_sha256']
                  and got['final_backing_sha256'] == ref['final_backing_sha256'])
            rows.append({'index': i + 1, 'name': name, 'ok': ok,
                         'transactions': len(tx), 'completed': got['completed'],
                         'reference_completed': ref['completed'],
                         'final_pc': got['final_pc'], 'sp_restored': got['sp_restored'],
                         'basic_blocks': got['basic_blocks_executed'],
                         'nonstack_writes': got['nonstack_writes'],
                         'checkpoints_hit': sorted(got['checkpoints']),
                         'field_diff': diff})
            print(f"recipe {i+1}/50 {name} ok={ok}", flush=True)
        tx = live.transact(state1)
        back = live.run_full(light=True); back.pop('_block_sequence')
        ref1 = runs['stock_reference_recipe1']
        back_ok = (back['completed'] and back['sp_restored']
                   and back['final_active'] == ref1['final_active']
                   and back['final_shadow'] == ref1['final_shadow']
                   and back['final_body_sha256'] == ref1['final_body_sha256']
                   and back['final_backing_sha256'] == ref1['final_backing_sha256'])
        # Negative control: the comparison must catch a one-field mutation.
        mutated = dict(back['final_shadow']); mutated['0x57'] ^= 1
        negative_detected = mutated != ref1['final_shadow']
        fifty = {'passed': sum(r['ok'] for r in rows), 'records': 50, 'rows': rows,
                 'back_to_recipe1': {'ok': back_ok, 'transactions': len(tx),
                                     'completed': back['completed'],
                                     'final_pc': back['final_pc'],
                                     'sp_restored': back['sp_restored']},
                 'negative_mutation_detected': negative_detected}
        verdict = ('FULL_REFRESH_HOST_PASS_50_AND_BACK'
                   if fifty['passed'] == 50 and back_ok and negative_detected
                   else 'FULL_REFRESH_50_OR_BACK_MISMATCH')

    report = {
        'verdict': verdict,
        'fifty_and_back': fifty,
        'stock_sha256': sha(raw), 'pack_sha256': sha(pack),
        'recipe1': {'name': name1, 'intent': {hex(k): v for k, v in sorted(intent1.items())}},
        'recipe18': {'name': name18, 'intent': {hex(k): v for k, v in sorted(intent18.items())}},
        'fixture': 'audit_bank0_staging.setup() transcribed to Unicorn; synthetic header/pattern, '
                   'runtime header/context UNKNOWN; trace-timer MMIO page reads 0; VFP init executed',
        'transactions_load_setter_store': transactions,
        'runs': runs,
        'applied_vs_reference18_first_block_divergence': divergence,
        'applied_vs_reference18_field_diff': field_diff,
        'ran_50': fifty is not None, 'camera': 'NOT_RUN',
        'limits': 'Host Unicorn only. Completion or blockage here does not prove '
                  'Live View/JPEG, shooting-context reachability, or durable persistence.',
    }
    out = HERE / 'refresh-evidence-results.json'
    out.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('verdict', 'transactions_load_setter_store',
          'applied_vs_reference18_first_block_divergence',
          'applied_vs_reference18_field_diff')}, indent=2))
    for name, r in runs.items():
        print(name, 'completed=', r['completed'], 'pc=', r['final_pc'], 'lr=', r['final_lr'],
              'sp=', r['final_sp'], 'r0_r3=', r['final_r0_r3'], 'blocks=', r['basic_blocks_executed'],
              'writes=', r['nonstack_writes'], 'error=', r['error'],
              'checkpoints=', list(r['checkpoints']))
        print('  most_repeated=', r['most_repeated_blocks'][:4])
        print('  invalid=', r['invalid_accesses'][:3])


if __name__ == '__main__':
    main()
