#!/usr/bin/env python3
"""Búsqueda de la colocación de las placas apiladas (placas_5x7.py): recocido simulado en paralelo.

Cada proceso parte de una colocación al azar y la va cambiando de poco en poco (mueve o gira una pieza, la pone de
pie o tumbada, la pasa a otra placa, cambia dos piezas iguales de sitio, cambia el orden de los pines de una tira,
mueve una tira, da la vuelta a la placa de abajo...). Se queda con el cambio si mejora y, a veces, también si
empeora un poco, cada vez menos según avanza (así no se queda atascado en lo primero que encuentra). Cada cierto
tiempo, los procesos más atrasados copian la mejor colocación de todas y siguen desde ahí. Lo mejor se guarda en
mejores_*.json (fuera de git) y se va diciendo por pantalla.

    python3 hardware/placas_5x7/busca.py PLACAS MINUTOS [PROCESOS] [SEMILLA] [TAMAÑOS] [DESDE]

PLACAS es 2 o 3; TAMAÑOS, el de las de debajo, separados por comas (5x7, 4x6 o 3x7; por omisión, todas de 5x7).
DESDE: un mejores_*.json del que partir para afinarlo (todos los procesos salen de ahí, con menos temperatura).
"""
import copy
import json
import math
import multiprocessing as mp
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import placas_5x7 as P  # noqa: E402

SAME = {}        # piezas intercambiables entre sí (misma huella), estén en la placa que estén
for group in ([f"R{k}" for k in range(1, 14)],
              ["D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8"], ["D9", "D10"], ["D11", "D12"], ["F1", "F2", "F3"],
              ["C1", "C3", "C4"], ["Q1", "Q2"], ["U1", "U2"]):
    for r in group:
        SAME[r] = group


def mutate(p, rng):
    """Un cambio pequeño. Devuelve (nueva, qué placas cambian)."""
    A = P.ARCH
    every = set(range(1, A.n + 1))
    q = copy.deepcopy(p)
    r = rng.random()
    if r < 0.56:
        ref = rng.choice(P.MOVABLE)
        x, y, o, s = q["parts"][ref]
        k = rng.random()
        if k < 0.6:
            d = rng.choice([1, 1, 1, 2, 3])
            dx, dy = rng.choice([(d, 0), (-d, 0), (0, d), (0, -d), (1, 1), (-1, 1), (1, -1), (-1, -1)])
            x, y = x + dx, y + dy
        elif k < 0.85:
            o = (o + rng.choice([1, 2, 3])) % 4
        elif ref.startswith("Q"):
            s = rng.randrange(4)
        elif ref in P.STANDABLE:
            s = 1 - s
        else:
            return q, set()
        q["parts"][ref] = [x, y, o, s]
        return q, {q["board"][ref]}
    if r < 0.62:
        # Pasar una pieza a otra placa, en un sitio al azar donde quepa.
        ref = rng.choice(P.MOVABLE)
        old = q["board"][ref]
        choices = [b for b in range(1, A.n + 1) if b != old and (b > 1 or ref in P.TOP_OK)]
        if not choices:
            return q, set()
        q["board"][ref] = rng.choice(choices)
        return finish_move(p, q, rng, [ref], {old, q["board"][ref]})
    if r < 0.72:
        # Cambiar de sitio dos piezas iguales, aunque estén en placas distintas.
        ref = rng.choice(list(SAME))
        other = rng.choice(SAME[ref])
        if other == ref:
            return q, set()
        q["parts"][ref], q["parts"][other] = q["parts"][other], q["parts"][ref]
        q["board"][ref], q["board"][other] = q["board"][other], q["board"][ref]
        return finish_move(p, q, rng, [], {q["board"][ref], q["board"][other]})
    if r < 0.84:
        if rng.random() < 0.8:
            key = rng.choice(["assignL", "assignR"])
            a = q[key]
            if len(a) < 2:
                return q, set()
            i, j = rng.sample(range(len(a)), 2)
            a[i], a[j] = a[j], a[i]
        else:
            # Pasar a la otra tira una de las redes que no tocan la placa de arriba.
            src, dst = rng.sample(["assignL", "assignR"], 2)
            cands = [x for x in q[src] if x != "GND" and all(P.board_of(pin, q) != 1 for pin in P.NETS[x])]
            if not cands:
                return q, set()
            name = rng.choice(cands)
            q[src].remove(name)
            q[dst].insert(rng.randrange(len(q[dst]) + 1), name)
            q["cn" + src[-1]]["n"] -= 1
            q["cn" + dst[-1]]["n"] += 1
        return q, every
    if r < 0.92:
        key = rng.choice(["cnL", "cnR"])
        c = q[key]
        if rng.random() < 0.2:
            c["o"] = "h" if c["o"] == "v" else "v"
        else:
            c[rng.choice(["x", "y"])] += rng.choice([-1, 1])
        return q, every
    if r < 0.95:
        k = rng.random()
        if k < 0.3:
            q["jorder"] = rng.sample(q["jorder"], 3)
        elif k < 0.45:
            q["jrev"] = 1 - q["jrev"]
        elif k < 0.7:
            j = q["j56"]
            key = rng.choice(["x0", "order", "rev"])
            if key == "x0":
                j["x0"] += rng.choice([-1, 1])
            elif key == "order":
                j["order"] = j["order"][::-1]
            else:
                j["rev"] = 1 - j["rev"]
        else:
            sw = q["sw"]
            key = rng.choice(["x1", "x2", "f1", "f2"])
            sw[key] = (sw[key] + rng.choice([-1, 1])) if key[0] == "x" else 1 - sw[key]
        return q, {1}
    movable = [b for b in range(2, A.n + 1) if A.dims[b - 1] != (P.W, P.H)]
    if movable and r < 0.97:
        # Mover una placa pequeña bajo la de arriba; sus piezas se mueven con las tiras, para no perder lo trazado.
        b = rng.choice(movable)
        low = q["lower"][b - 2]
        w, h = A.dims[b - 1]
        key, lim = rng.choice([("ox", P.W - w), ("oy", P.H - h)])
        step = rng.choice([-1, 1])
        if not 0 <= low[key] + step <= lim:
            return q, set()
        before = P.below((12, 9), low, (10 ** 3, 10 ** 3))
        low[key] += step
        after = P.below((12, 9), low, (10 ** 3, 10 ** 3))
        dx, dy = after[0] - before[0], after[1] - before[1]
        for ref in P.on_board(q, b):
            q["parts"][ref][0] += dx
            q["parts"][ref][1] += dy
        return q, set(range(2, A.n + 1))
    # Dar la vuelta a la última placa: sus piezas se reflejan con ella, para no perder lo trazado.
    low = q["lower"][-1]
    old = low["mirror"]
    new = rng.choice([m for m in ("none", "x", "y") if m != old])
    low["mirror"] = new
    axis = {frozenset({"none", "x"}): "x", frozenset({"none", "y"}): "y", frozenset({"x", "y"}): "xy"}[
        frozenset({old, new})]
    for ref in P.on_board(q, A.n):
        q["parts"][ref] = reflect(ref, q["parts"][ref], axis, A.dims[-1])
    return q, {A.n}


def finish_move(p, q, rng, place, boards):
    """Tras cambiar piezas de placa: pone al día las tiras y coloca al azar las piezas de place. Devuelve (nueva, qué
    placas cambian): las dos placas, o todas si las tiras han cambiado."""
    P.sync_bus(q, rng)
    for ref in place:
        if not P.place_one(q, ref, rng, 80):
            return q, set()
    if P.geometry(q) is None:
        return q, set()
    same_bus = q["assignL"] == p["assignL"] and q["assignR"] == p["assignR"]
    return q, (boards if same_bus else set(range(1, P.ARCH.n + 1)))


def reflect(ref, part, axis, dims):
    """La misma pieza vista en el espejo de la placa. Un DIP no tiene imagen en el espejo (la patilla 1 cambiaría de
    lado): se deja su caja en el sitio reflejado y que la búsqueda la afine."""
    x, y, o, s = part
    w, h = dims
    bw, bh = (7, 4) if o in (0, 2) else (4, 7)
    if "x" in axis:
        x = w + 1 - x - (bw - 1 if ref.startswith("U") else 0)
        o = {0: 2, 2: 0}.get(o, o)
    if "y" in axis:
        y = h + 1 - y - (bh - 1 if ref.startswith("U") else 0)
        o = {1: 3, 3: 1}.get(o, o)
    if ref.startswith("Q") and axis in ("x", "y"):
        s ^= 1
    return [x, y, o, s]


def worker(args):
    wid, n, sizes, minutes, seed, start, shared, lock = args
    P.set_arch(n, sizes)
    rng = random.Random(seed * 1000 + wid)
    cur = P.normalize(copy.deepcopy(start)) if start else P.random_p(rng)
    cur_cost, cur_sc = P.evaluate(cur, orders=2)
    best = (cur_cost, cur, cur_sc)
    t0 = time.time()
    end = t0 + minutes * 60
    T0, T1 = (1.5 if start else 6.0), 0.05
    it = 0
    last_sync = t0
    while time.time() < end:
        it += 1
        frac = (time.time() - t0) / (end - t0)
        T = T0 * (T1 / T0) ** frac
        q, changed = mutate(cur, rng)
        if not changed or P.geometry(q) is None:
            continue
        cache = {b: cur_sc[b - 1] for b in range(1, n + 1) if b not in changed}
        r = P.evaluate(q, orders=2, cache=cache)
        if r is None:
            continue
        c, sc = r
        if c <= cur_cost or rng.random() < math.exp((cur_cost - c) / T):
            cur, cur_cost, cur_sc = q, c, sc
            if c < best[0]:
                best = (c, copy.deepcopy(q), sc)
        if time.time() - last_sync > 60:
            last_sync = time.time()
            with lock:
                if best[0] < shared["cost"]:
                    shared["cost"] = best[0]
                    shared["p"] = json.dumps(best[1])
                    shared["sc"] = json.dumps(best[2])
                elif cur_cost > shared["cost"] * 1.3 + 2 and rng.random() < 0.5:
                    cur = json.loads(shared["p"])
                    cur_cost, cur_sc = shared["cost"], json.loads(shared["sc"])
    with lock:
        if best[0] < shared["cost"]:
            shared["cost"] = best[0]
            shared["p"] = json.dumps(best[1])
            shared["sc"] = json.dumps(best[2])
    return best[0], it


def save(path, shared):
    with open(path, "w") as f:
        json.dump({"cost": shared["cost"], "scores": json.loads(shared["sc"]), "p": json.loads(shared["p"])}, f)


def main():
    n = int(sys.argv[1])
    minutes = float(sys.argv[2])
    procs = int(sys.argv[3]) if len(sys.argv) > 3 else max(1, os.cpu_count() - 1)
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    sizes = sys.argv[5].split(",") if len(sys.argv) > 5 else ["5x7"] * (n - 1)
    start = json.load(open(sys.argv[6]))["p"] if len(sys.argv) > 6 else None
    if start:
        assert start["arch"] == n and start["sizes"] == sizes, "DESDE es de otra arquitectura"
        P.set_arch(n, sizes)
        assert P.evaluate(P.normalize(start), orders=2), "DESDE no vale con el modelo de ahora"
    out = os.path.join(HERE, f"mejores_{n}_{'_'.join(sizes)}_s{seed}.json")
    with mp.Manager() as man:
        shared = man.dict(cost=1e9, p="null", sc="null")
        lock = man.Lock()
        with mp.Pool(procs) as pool:
            res = pool.map_async(worker, [(k, n, sizes, minutes, seed, start, shared, lock) for k in range(procs)])
            t0 = time.time()
            while not res.ready():
                res.wait(60)
                if shared["p"] != "null":
                    print(f"[{(time.time() - t0) / 60:.0f} min] mejor coste {shared['cost']:.2f}: "
                          f"{json.loads(shared['sc'])}", flush=True)
                    save(out, shared)
            its = sum(i for _, i in res.get())
        print(f"Hecho: {its} pruebas. Mejor coste {shared['cost']:.2f}: {json.loads(shared['sc'])}")
        save(out, shared)


if __name__ == "__main__":
    main()
