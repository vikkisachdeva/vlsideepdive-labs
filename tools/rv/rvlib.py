"""Tiny RV32I assembler + reference instruction-set simulator used to build the RISC-V labs.
Expected results in every testbench come from this independent model, never from the RTL."""
import re

ABI = {'zero': 0, 'ra': 1, 'sp': 2, 'gp': 3, 'tp': 4, 't0': 5, 't1': 6, 't2': 7, 's0': 8, 'fp': 8, 's1': 9,
       'a0': 10, 'a1': 11, 'a2': 12, 'a3': 13, 'a4': 14, 'a5': 15, 'a6': 16, 'a7': 17,
       's2': 18, 's3': 19, 's4': 20, 's5': 21, 's6': 22, 's7': 23, 's8': 24, 's9': 25, 's10': 26, 's11': 27,
       't3': 28, 't4': 29, 't5': 30, 't6': 31}


def reg(s):
    s = s.strip()
    if s in ABI: return ABI[s]
    m = re.fullmatch(r'x(\d+)', s)
    if m and int(m.group(1)) < 32: return int(m.group(1))
    raise ValueError('bad register ' + s)


R = {'add': (0, 0), 'sub': (0, 0x20), 'sll': (1, 0), 'slt': (2, 0), 'sltu': (3, 0), 'xor': (4, 0), 'srl': (5, 0), 'sra': (5, 0x20), 'or': (6, 0), 'and': (7, 0)}
I = {'addi': 0, 'slti': 2, 'sltiu': 3, 'xori': 4, 'ori': 6, 'andi': 7}
SH = {'slli': (1, 0), 'srli': (5, 0), 'srai': (5, 0x20)}
LD = {'lb': 0, 'lh': 1, 'lw': 2, 'lbu': 4, 'lhu': 5}
ST = {'sb': 0, 'sh': 1, 'sw': 2}
BR = {'beq': 0, 'bne': 1, 'blt': 4, 'bge': 5, 'bltu': 6, 'bgeu': 7}


def enc_r(f7, rs2, rs1, f3, rd, op): return (f7 << 25) | (rs2 << 20) | (rs1 << 15) | (f3 << 12) | (rd << 7) | op
def enc_i(imm, rs1, f3, rd, op): return ((imm & 0xFFF) << 20) | (rs1 << 15) | (f3 << 12) | (rd << 7) | op
def enc_s(imm, rs2, rs1, f3, op): imm &= 0xFFF; return ((imm >> 5) << 25) | (rs2 << 20) | (rs1 << 15) | (f3 << 12) | ((imm & 31) << 7) | op
def enc_b(imm, rs2, rs1, f3, op):
    imm &= 0x1FFF
    return (((imm >> 12) & 1) << 31) | (((imm >> 5) & 63) << 25) | (rs2 << 20) | (rs1 << 15) | (f3 << 12) | (((imm >> 1) & 15) << 8) | (((imm >> 11) & 1) << 7) | op
def enc_u(imm, rd, op): return ((imm & 0xFFFFF) << 12) | (rd << 7) | op
def enc_j(imm, rd, op):
    imm &= 0x1FFFFF
    return (((imm >> 20) & 1) << 31) | (((imm >> 1) & 0x3FF) << 21) | (((imm >> 11) & 1) << 20) | (((imm >> 12) & 0xFF) << 12) | (rd << 7) | op


def num(s):
    return int(s.strip(), 0)


def assemble(text):
    """returns list of 32-bit words. Supports labels, # comments, pseudo: nop, li (small), mv, j, ret, beqz, bnez."""
    lines = []
    for raw in text.split('\n'):
        s = raw.split('#')[0].strip()
        if not s: continue
        while ':' in s:
            lab, s = s.split(':', 1); lines.append(('L', lab.strip())); s = s.strip()
        if s: lines.append(('I', s))
    labels, pc = {}, 0
    for k, v in lines:
        if k == 'L': labels[v] = pc
        else: pc += 4
    out, pc = [], 0
    for k, v in lines:
        if k == 'L': continue
        parts = v.replace(',', ' ').split()
        op, a = parts[0], parts[1:]
        if op == 'nop': op, a = 'addi', ['x0', 'x0', '0']
        if op == 'mv': op, a = 'addi', [a[0], a[1], '0']
        if op == 'li': op, a = 'addi', [a[0], 'x0', a[1]]
        if op == 'j': op, a = 'jal', ['x0', a[0]]
        if op == 'ret': op, a = 'jalr', ['x0', 'ra', '0']
        if op == 'beqz': op, a = 'beq', [a[0], 'x0', a[1]]
        if op == 'bnez': op, a = 'bne', [a[0], 'x0', a[1]]
        tgt = lambda t: (labels[t] - pc) if t in labels else num(t)
        if op in R: f3, f7 = R[op]; w = enc_r(f7, reg(a[2]), reg(a[1]), f3, reg(a[0]), 0x33)
        elif op in I: w = enc_i(num(a[2]), reg(a[1]), I[op], reg(a[0]), 0x13)
        elif op in SH: f3, f7 = SH[op]; w = enc_i((f7 << 5) | num(a[2]), reg(a[1]), f3, reg(a[0]), 0x13)
        elif op in LD:
            m = re.fullmatch(r'(-?\w+)\((\w+)\)', a[1]); w = enc_i(num(m.group(1)), reg(m.group(2)), LD[op], reg(a[0]), 0x03)
        elif op in ST:
            m = re.fullmatch(r'(-?\w+)\((\w+)\)', a[1]); w = enc_s(num(m.group(1)), reg(a[0]), reg(m.group(2)), ST[op], 0x23)
        elif op in BR: w = enc_b(tgt(a[2]), reg(a[1]), reg(a[0]), BR[op], 0x63)
        elif op == 'jal': w = enc_j(tgt(a[1]), reg(a[0]), 0x6F)
        elif op == 'jalr': w = enc_i(num(a[2]), reg(a[1]), 0, reg(a[0]), 0x67)
        elif op == 'lui': w = enc_u(num(a[1]), reg(a[0]), 0x37)
        elif op == 'auipc': w = enc_u(num(a[1]), reg(a[0]), 0x17)
        else: raise ValueError('unknown op ' + op)
        out.append(w & 0xFFFFFFFF); pc += 4
    return out


M32 = 0xFFFFFFFF
def s32(x): x &= M32; return x - (1 << 32) if x >> 31 else x
def sext(x, bits): x &= (1 << bits) - 1; return x - (1 << bits) if x >> (bits - 1) else x


def run(words, mem_init=None, max_steps=5000, mem_words=256):
    """reference ISS. Unified memory of mem_words words (program at 0). Stops when an instruction jumps to itself.
    returns (regs, mem(list of words), steps, trace) trace = list of (pc, instr, rd, wdata, regwrite)"""
    mem = [0] * mem_words
    for i, w in enumerate(words): mem[i] = w
    for a, v in (mem_init or {}).items(): mem[a // 4] = v & M32
    x = [0] * 32; pc = 0; trace = []; steps = 0
    while steps < max_steps:
        ins = mem[(pc >> 2) % mem_words]; steps += 1
        op = ins & 0x7F; rd = (ins >> 7) & 31; f3 = (ins >> 12) & 7; rs1 = (ins >> 15) & 31; rs2 = (ins >> 20) & 31; f7 = ins >> 25
        a, b = x[rs1], x[rs2]; nxt = pc + 4; wr = None
        immi = sext(ins >> 20, 12); imms = sext(((ins >> 25) << 5) | ((ins >> 7) & 31), 12)
        immb = sext((((ins >> 31) & 1) << 12) | (((ins >> 7) & 1) << 11) | (((ins >> 25) & 63) << 5) | (((ins >> 8) & 15) << 1), 13)
        immu = ins & 0xFFFFF000
        immj = sext((((ins >> 31) & 1) << 20) | (((ins >> 12) & 0xFF) << 12) | (((ins >> 20) & 1) << 11) | (((ins >> 21) & 0x3FF) << 1), 21)
        if op == 0x33 or op == 0x13:
            bb = b if op == 0x33 else immi & M32
            if op == 0x33 and f3 == 0: r = (a - bb if f7 == 0x20 else a + bb)
            elif f3 == 0: r = a + bb
            elif f3 == 1: r = a << (bb & 31)
            elif f3 == 2: r = int(s32(a) < s32(bb))
            elif f3 == 3: r = int((a & M32) < (bb & M32))
            elif f3 == 4: r = a ^ bb
            elif f3 == 5: r = (s32(a) >> (bb & 31)) if (ins >> 30) & 1 else (a >> (bb & 31))
            elif f3 == 6: r = a | bb
            else: r = a & bb
            wr = r & M32
        elif op == 0x03:
            addr = (a + immi) & M32; w = mem[(addr >> 2) % mem_words]; sh = (addr & 3) * 8
            if f3 == 2: wr = w
            elif f3 == 0: wr = sext(w >> sh, 8) & M32
            elif f3 == 4: wr = (w >> sh) & 0xFF
            elif f3 == 1: wr = sext(w >> sh, 16) & M32
            else: wr = (w >> sh) & 0xFFFF
        elif op == 0x23:
            addr = (a + imms) & M32; i = (addr >> 2) % mem_words; sh = (addr & 3) * 8
            if f3 == 2: mem[i] = b & M32
            elif f3 == 0: mem[i] = (mem[i] & ~(0xFF << sh) & M32) | ((b & 0xFF) << sh)
            else: mem[i] = (mem[i] & ~(0xFFFF << sh) & M32) | ((b & 0xFFFF) << sh)
        elif op == 0x63:
            t = {0: a == b, 1: a != b, 4: s32(a) < s32(b), 5: s32(a) >= s32(b), 6: a < b, 7: a >= b}[f3]
            if t: nxt = pc + immb
        elif op == 0x6F: wr = pc + 4; nxt = pc + immj
        elif op == 0x67: wr = pc + 4; nxt = (a + immi) & ~1
        elif op == 0x37: wr = immu
        elif op == 0x17: wr = (pc + immu) & M32
        else: raise ValueError('illegal instruction %08x at %x' % (ins, pc))
        has = wr is not None and op not in (0x23, 0x63)
        if has and rd != 0: x[rd] = wr & M32
        trace.append((pc, ins, rd, (wr or 0) & M32, has and op not in (0x23, 0x63)))
        if nxt & M32 == pc: break
        pc = nxt & M32
    return x, mem, steps, trace


def hexw(w): return "32'h%08x" % (w & M32)


if __name__ == '__main__':
    prog = assemble("""
        li a0, 27
    loop: addi a0, a0, -9
        bgtz_dummy_removed: bnez a0, loop
    done: j done""")
    x, mem, steps, tr = run(prog); print(x[10], steps)


def immediates(ins):
    """expected immediates for every format, from the architecture manual field layout"""
    return {
        0: sext(ins >> 20, 12) & M32,
        1: sext(((ins >> 25) << 5) | ((ins >> 7) & 31), 12) & M32,
        2: sext((((ins >> 31) & 1) << 12) | (((ins >> 7) & 1) << 11) | (((ins >> 25) & 63) << 5) | (((ins >> 8) & 15) << 1), 13) & M32,
        3: ins & 0xFFFFF000,
        4: sext((((ins >> 31) & 1) << 20) | (((ins >> 12) & 0xFF) << 12) | (((ins >> 20) & 1) << 11) | (((ins >> 21) & 0x3FF) << 1), 21) & M32,
    }
