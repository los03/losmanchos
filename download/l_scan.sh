#!/data/data/com.termux/files/usr/bin/bash
cd ~
for L in 20 21 22 23 24 25 26 27 28 29 30 31 32 33 34 35 36 37 38 39 40; do
    python3 -c "
L = $L
A = 0x1003F
OFF = 0x93
MASK = (1 << 60) - 1
print('(set-logic QF_BV)')
for i in range(L): print(f'(declare-fun c{i} () (_ BitVec 32))')
for i in range(L): print(f'(assert (or (and (bvuge c{i} (_ bv48 32)) (bvule c{i} (_ bv57 32))) (and (bvuge c{i} (_ bv65 32)) (bvule c{i} (_ bv90 32)))))')
samples = [
    ('RabidSaint|asddsa03|M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2|', 669769236503014553),
    ('RabidSaint|asddsa03|D3vzDsRFWOVOqicod9ByRSgVaz3l2Rc0|', 870032125923870183),
]
for si, (prefix, target) in enumerate(samples):
    prev = '(_ bv6245 64)'
    idx = 0
    for ch in prefix.encode():
        cur = f'h{si}_{idx}'
        print(f'(declare-fun {cur} () (_ BitVec 64))')
        print(f'(assert (= {cur} (bvand (bvadd (bvmul {prev} (_ bv{A} 64)) (_ bv{ch + OFF} 64)) (_ bv{MASK} 64))))')
        prev = cur
        idx += 1
    for i in range(L):
        cur = f'h{si}_{idx}'
        print(f'(declare-fun {cur} () (_ BitVec 64))')
        print(f'(assert (= {cur} (bvand (bvadd (bvmul {prev} (_ bv{A} 64)) (bvadd ((_ zero_extend 32) c{i}) (_ bv{OFF} 64))) (_ bv{MASK} 64))))')
        prev = cur
        idx += 1
    print(f'(assert (= {prev} (_ bv{target} 64)))')
print('(check-sat)')
" > ~/ltest_$L.smt2
    result=$(timeout 60 z3 ~/ltest_$L.smt2 2>&1 | head -1)
    echo "L=$L: $result"
    rm -f ~/ltest_$L.smt2
done
