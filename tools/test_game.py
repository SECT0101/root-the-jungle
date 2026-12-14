"""Plays the level with a bot, checks the rules and checks the drawing. Run: python tools/test_game.py [games]"""
import copy
import heapq
import os
import random
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "library", "user", "games", "RootTheJungle", "game"))
from game import Game                                                                   # noqa: E402
from level import LEVEL1 as LEVEL, LEVEL2, LEVEL3, LEVELS, TIMES                                                                 # noqa: E402
from world import A, B, BOSS_LIVES, DOWN, FLOOR, FPS, GROUND, LEFT, LIVES, RIGHT, UP, World      # noqa: E402


def clone(w):
    c = copy.copy(w)
    c.logs, c.loot, c.taken = list(w.logs), list(w.loot), set(w.taken)
    c.spiders, c.deaths = [list(s) for s in w.spiders], dict(w.deaths)
    c.waves, c.broken, c.open, c.lit = [list(x) for x in w.waves], list(w.broken), set(w.open), set(w.lit)
    c.pads, c.stones = list(w.pads), list(w.stones)
    return c


# ---- a bot that looks ahead ------------------------------------------------------------------------------------
def act(w, move, way):
    """One short move. Yields (held, pressed) for each step until it is finished."""
    go = RIGHT if way > 0 else LEFT
    if move == "wait":
        for _ in range(4):
            yield 0, 0
    elif move in ("go", "back"):
        for _ in range(3):
            yield go if move == "go" else go ^ (LEFT | RIGHT), 0
    elif move == "climb":
        key = UP if w.tunnel or w.state == "ladder" and w.y > 190 else DOWN
        yield key, 0
        while w.state == "ladder":
            yield key, 0
    else:
        hold = {"jump": 30, "hop": 1, "up": 30, "off": 1}[move]
        go = 0 if move == "up" else go
        yield go | A, A
        for i in range(60):
            if w.state != "air":
                break
            yield go | (A if i < hold else 0), 0


def spot(w):
    return w.screen, w.tunnel


def plan(w, goal, aim):
    """The quickest safe list of moves that reaches goal(w). aim is the x to head for."""
    way = 1 if aim >= w.x else -1
    queue, seen, n = [(0, 0, 0, w, ())], set(), 0
    here, lives, bad = spot(w), w.lives, sum(w.deaths.values())
    while queue:
        _, steps, _, at, moves = heapq.heappop(queue)
        if goal(at):
            return moves, way
        key = (int(at.x / 5), at.state, at.t // 4, at.tunnel)
        if key in seen or len(seen) > 2500:
            continue
        seen.add(key)
        for move in (("off", "wait") if at.state == "vine" else ("go", "jump", "hop", "up", "wait", "back")):
            c, used = clone(at), 0
            for held, pressed in act(c, move, way):
                c.step(held, pressed)
                used += 1
                if goal(c) or c.state == "dead" or c.stun or c.over:
                    break
            if goal(c) or not (sum(c.deaths.values()) > bad or c.stun or c.over or spot(c) != here or c.lives < lives):
                n += 1
                heapq.heappush(queue, (steps + used + abs(aim - c.x) / 3.2, steps + used, n, c, moves + (move,)))
    return None, way


ROUTE = (("to", 1), ("to", 2), ("to", 3), ("loot", "ruby"), ("to", 4), ("climb", 1), ("loot", "key"), ("climb", 0), ("to", 5), ("to", 6),
         ("loot", "dish"), ("to", 7), ("climb", 1), ("to", 10), ("loot", "chest"), ("climb", 0), ("to", 11), ("to", 12), ("loot", "pine"),
         ("to", 13), ("gate", 0))


ROUTE2 = (("to", 1), ("to", 2), ("to", 3), ("loot", "cup"), ("to", 4), ("climb", 1), ("loot", "mask"), ("climb", 0), ("to", 5), ("to", 6),
          ("nutz", 0), ("to", 7), ("to", 8), ("loot", "crown"), ("to", 9), ("to", 10), ("climb", 1), ("loot", "relic"), ("climb", 0),
          ("to", 11), ("to", 12), ("boss", 0), ("loot", "egg"), ("to", 13), ("gate", 0))
ROUTE3 = (("to", 1), ("to", 2), ("to", 3), ("loot", "gem"), ("to", 4), ("climb", 1), ("loot", "jar"), ("climb", 0), ("to", 5), ("to", 6),
          ("door", 0), ("to", 7), ("climb", 1), ("loot", "sun"), ("climb", 0), ("to", 8), ("loot", "horn"), ("to", 9), ("guard", 0),
          ("loot", "heart"), ("to", 10), ("to", 11), ("to", 12), ("to", 13), ("gate", 0))


def play(level=0):
    """Plays the whole route."""
    w, leg, route = World(level), 0, (ROUTE, ROUTE2, ROUTE3)[level]
    while leg < len(route) and not w.over:
        what, where = route[leg]
        if what == "boss":
            fight(w, 0, lambda: 0)
            leg += not w.boss_left and w.state == "ground"
            continue
        if what == "guard":
            lure(w, lambda: 0)
            leg += w.boss_do == "gone" and w.state == "ground"
            continue
        if what == "to":
            goal, aim = (lambda c: c.screen == where), 490
            if w.screen > where:
                aim = -10
        elif what == "loot":
            goal = (lambda c: where in c.loot)
            aim = next(room["loot"][1] for room in w.rooms if room.get("loot", ("",))[0] == where)
        elif what == "door":
            goal, aim = (lambda c: c.screen == 6 and 20 < w.room["door"][0] - c.x < 60 and c.state == "ground"), w.room["door"][0] - 30
            if goal(w):
                w.step(0 if w.sent else DOWN, 0)
                leg += not w.door_shut()
                continue
        elif what == "nutz":
            goal, aim = (lambda c: c.nutz), w.room["cage"]
        elif what == "climb":
            aim = w.room["ladder"]
            goal = (lambda c: abs(c.x - aim) < 7 and c.state == "ground" and not c.over_pit())
        else:
            goal, aim = (lambda c: c.over == "won"), w.room["gate"]
        if goal(w) and what != "climb":
            leg += 1
            continue
        moves, way = plan(w, goal, aim)
        if moves is None:                       # only happens when it's about to be too late
            for _ in range(6):
                w.step(0, 0)
            continue
        for move in moves:
            for held, pressed in act(w, move, way):
                w.step(held, pressed)
                if w.state == "dead" or w.stun or w.over:
                    break
            if w.state == "dead" or w.stun or w.over:
                break
        while (w.state == "dead" or w.stun) and not w.over:
            w.step(0, 0)
        if what == "climb" and goal(w):
            for held, pressed in act(w, "climb", way):
                w.step(held, pressed)
            assert w.tunnel == bool(where), (leg, w.y)
            leg += 1
    return w


def fight(w, late, error):
    """One step against the big gator: jump over it when it comes, jump on it when it's dizzy."""
    if "boss" not in w.room:                                # strayed off the screen: back in
        w.step(RIGHT if w.screen < 12 else LEFT, 0)
        return
    if w.state != "ground" or w.stun:
        w.step(getattr(w, "keep", 0) if w.state == "air" else 0, 0)
        return
    to = w.boss_x - w.x
    go, gap = RIGHT if to > 0 else LEFT, abs(to)
    w.keep = go | A
    speed = 3.6 + (BOSS_LIVES - w.boss_left) * 0.5
    if w.boss_do == "run" and to * w.boss_way < 0:
        jump = gap < 42 + 5.5 * (speed + 3.2) + error() * speed
        w.step(w.keep if jump else 0, A if jump else 0)
    elif w.boss_do == "run":                                # it has passed: run after it
        w.step(go, 0)
    elif w.boss_do == "daze" and (gap - 50) / 3.2 < 70 - w.boss_t:
        jump = 60 + error() * 3 > gap
        w.step(w.keep if jump else go, A if jump else 0)
    else:                                                   # keep well away
        away = LEFT + RIGHT - go if gap < 200 and 40 < w.x < 440 else 0
        w.step(away, 0)


def lure(w, error):
    """One step against the stone guardian: stand so that it stops on the next cracked slab, and jump the shock waves."""
    go = getattr(w, "keep", 0)
    if w.state != "ground" or "guard" not in w.room:
        w.step(go if "guard" in w.room else RIGHT if w.screen < 9 else LEFT, 0)
        return
    for x, way in w.waves:
        ahead = (w.x - x) * way / 4.4                       # steps until it is here
        if 0 < ahead < 7 + error():
            w.keep = A
            w.step(A, A)
            return
    if not w.boss_left or w.bait() is None or w.boss_do in ("raise", "fall", "stand") and w.boss_left:
        w.step(0, 0)
        return
    to = w.bait() + error() * 3 - w.x
    go = RIGHT if to > 0 else LEFT
    holes = [x for x in w.broken if 28 < (x - w.x) * (1 if to > 0 else -1) < 42]
    if abs(to) < 4:
        w.step(0, 0)
    elif holes:
        w.keep = go | A
        w.step(go | A, A)
    else:
        w.step(go, 0)


# ---- the same for levels 2 and 3: decides by what it sees coming, then acts a bit too late or too early ----------------
def hops(w, way, late, to=None, steps=70, run_up=0):
    """What happens after waiting 'late' steps and jumping: the world afterwards."""
    c, go = clone(w), RIGHT if way > 0 else LEFT
    for _ in range(late):
        c.step(0, 0)
    for _ in range(run_up):
        c.step(go, 0)
    c.step(go | A, A)
    for _ in range(steps):
        if c.state != "air" or c.screen != w.screen:
            break
        c.step(steer(c, way, to), 0)
    if c.state == "ground":
        for _ in range(3):
            c.step(0, 0)
    return c


def steer(c, way, to):
    """Holds on towards the place to land and lets go above it."""
    if to is None:
        return A | (RIGHT if way > 0 else LEFT)
    at = c.raft(to[1]) if to[0] == "raft" else to[1]
    return A | (0 if abs(at - c.x) < 6 else RIGHT if at > c.x else LEFT)


def person2(rnd, off, level=1):
    w, leg, route = World(level), 0, (ROUTE, ROUTE2, ROUTE3)[level]

    def fine(c):
        return sum(c.deaths.values()) == sum(w.deaths.values()) and not c.stun

    def run_jump(way, to, run_up=0):
        late = max(0, round(2 + rnd.gauss(0, off)))
        for _ in range(late):
            w.step(0, 0)
        go, screen = RIGHT if way > 0 else LEFT, w.screen
        for _ in range(run_up):
            w.step(go, 0)
        if w.state != "ground":
            return
        w.step(go | A, A)
        while w.state == "air" and w.screen == screen and not w.over:
            w.step(steer(w, way, to), 0)

    while leg < len(route) and not w.over:
        what, where = route[leg]
        room = w.room
        if w.state == "dead" or w.stun:
            w.step(0, 0)
            continue
        if (what == "to" and w.screen == where or what == "loot" and where in w.loot or what == "climb" and w.tunnel == bool(where)
                or what == "nutz" and w.nutz or what == "boss" and not w.boss_left and w.state == "ground"
                or what == "guard" and w.boss_do == "gone" and w.state == "ground" or what == "door" and w.screen == 6 and not w.door_shut()):
            leg += 1
            continue
        if what == "boss":
            if w.boss_do == "run" and w.state == "ground":
                w.miss = getattr(w, "miss", rnd.gauss(0, off))
            else:
                w.miss = rnd.gauss(0, off)
            fight(w, 0, lambda: w.miss)
            continue
        if what == "guard":
            if not w.waves:
                w.miss = rnd.gauss(0, off)
            w.miss = getattr(w, "miss", 0)
            lure(w, lambda: w.miss)
            continue
        if what == "door" and 20 < room["door"][0] - w.x < 60 and w.state == "ground" and not w.sent:
            w.step(DOWN, 0)
            continue
        aim = {"to": 490, "gate": room.get("gate"), "climb": room.get("ladder"), "nutz": room.get("cage"), "door": room.get("door", (0,))[0] - 30,
               "loot": next((r["loot"][1] for r in LEVELS[level] if r.get("loot", ("",))[0] == where), 0)}[what]
        if what == "climb" and w.state == "ground" and abs(w.x - aim) < 8:
            w.step(UP if w.tunnel else DOWN, 0)
            while w.state == "ladder":
                w.step(UP if not where else DOWN, 0)
            continue
        way = 1 if aim > w.x else -1
        go = RIGHT if way > 0 else LEFT
        if w.state == "vine":
            _, _, _, _, a, turn = w.vine()
            good = turn * way > 0 and a * way > 0.5 - rnd.gauss(0, off) * 0.03
            w.step(go | (A if good else 0), A if good else 0)
            continue
        if w.state != "ground":
            w.step(go, 0)
            continue
        c = clone(w)                                        # is it safe to just keep running?
        look = 5 if w.broken and "guard" in room else 9 if room.get("pit") or w.tunnel else 34 if "blades" in room or w.rocks() else 14
        for _ in range(look):
            c.step(go, 0)
            if c.screen != w.screen or abs(c.x - aim) < 4:
                break
        if c.state == "ground" and fine(c) or c.screen != w.screen:
            w.step(go, 0)
            continue
        targets = [None] if room.get("pit") or w.tunnel or not ("blades" in room or w.rocks()) else []
        if not w.tunnel:
            targets += [("raft", i) for i in range(len(room.get("rafts", ())))] + [("x", x) for x in room.get("pads", ())]
            targets += [("x", x) for x, _ in room.get("steps", ())]
            if room.get("pit"):
                targets.append(("x", room["pit"][2 if way > 0 else 1] + 12 * way))
        best = None
        for to, run_up in [(to, n) for to in targets for n in ((0, 5, 10) if "blades" in room else (0,))]:
            at = None if to is None else w.raft(to[1]) if to[0] == "raft" else to[1]
            if at is not None and not 14 < (at - w.x) * way < 110 + run_up * 3:
                continue
            ends = [hops(w, way, n, to, run_up=run_up) for n in (1, 2, 4)]
            if all(fine(e) and (e.state in ("ground", "vine") or e.screen != w.screen) and (e.x - w.x) * way > 14 for e in ends):
                far = min((e.x - w.x) * way for e in ends)
                if best is None or far > best[0]:
                    best = far, to, run_up
        if best:
            run_jump(way, best[1], best[2])
            continue
        if "blades" in room or w.rocks():                   # out of the way of what comes next
            back = LEFT + RIGHT - go
            stay, flee = clone(w), clone(w)
            for i in range(24):
                stay.step(0, 0)
                flee.step(back if i < 8 else 0, 0)
            if not fine(stay) and fine(flee) and flee.state == "ground" and flee.screen == w.screen:
                for _ in range(max(1, round(8 + rnd.gauss(0, off)))):
                    w.step(back, 0)
                continue
        c = clone(w)                                        # nothing works yet: wait if that's safe
        for _ in range(6):
            c.step(0, 0)
        if fine(c) and c.state == "ground" and not (w.over_pit() and w.under()[0] in ("pad", "stone")):
            w.step(0, 0)
        else:
            up = hops(w, way, 0, ("x", w.x))                # jump on the spot
            if fine(up) and up.state == "ground" and not (w.over_pit() and w.under()[0] == "stone"):
                run_jump(way, ("x", w.x))
            else:
                w.step(go | A, A)
                while w.state == "air" and not w.over:
                    w.step(go | A, 0)
    return w


# ---- a bot that plays like a person: it aims with a margin, but its timing is off by a bit -----------------------
def person(rnd, off):
    """off is the usual timing error in steps (1 step is 33 ms)."""
    w, leg, last = World(), 0, None
    miss = hold = 0

    def press(buttons, n=1):
        for i in range(n):
            w.step(buttons, buttons & A if i == 0 else 0)

    while leg < len(ROUTE) and not w.over:
        what, where = ROUTE[leg]
        room = w.room
        if w.state == "dead" or w.stun:
            press(0)
            continue
        if what == "to" and w.screen == where or what == "loot" and where in w.loot or what == "climb" and w.tunnel == bool(where):
            leg += 1
            continue
        aim = {"to": -10 if what == "to" and w.screen > where else 490, "gate": room.get("gate"), "climb": room.get("ladder"),
               "loot": next((r["loot"][1] for r in LEVEL if r.get("loot", ("",))[0] == where), 0)}[what]
        if what == "to" and w.tunnel and LEVEL[where].get("ladder") is None:
            aim = room["ladder"]
        if what == "climb" and w.state == "ground" and abs(w.x - aim) < 8:
            press(UP if w.tunnel else DOWN)
            while w.state == "ladder":
                press(UP if not where else DOWN)
            continue
        way = 1 if aim > w.x else -1
        go = RIGHT if way > 0 else LEFT
        if w.state == "vine":
            x0, _, x1, _, a, turn = w.vine()
            good = turn * way > 0 and a * way > 0.5 - rnd.gauss(0, off) * 0.03
            press(go | (A if good else 0))
            continue
        if w.state == "air":
            pit = room.get("pit")
            if hold and not w.tunnel:                           # heading for a gator: steer to its middle
                to = hold - w.x
                press((A | (RIGHT if to > 0 else LEFT)) if abs(to) > 4 else A)
            else:
                press(go | A)
            continue
        hold = 0
        if last != (w.screen, leg, w.x // 480):
            last, miss = (w.screen, leg, w.x // 480), rnd.gauss(0, off)
        near = lambda x: (x - w.x) * way                        # how far ahead something is
        pit = room.get("pit") if not w.tunnel else None
        edge = near(pit[1] if way > 0 else pit[2]) if pit else -1
        far = near(pit[2] if way > 0 else pit[1]) if pit else -1
        jump = wait = False
        if pit and pit[0] == "sink" and -5 < edge < 22:
            wait = not 0 <= w.t % 140 - rnd.randrange(2, 8) < 12 and edge > 0
        elif pit and "vine" in room and 0 < edge < 26:
            _, _, x1, _, a, turn = w.vine()
            wait = jump = False
            if a * way < -0.55 and turn * way > 0:
                jump = True
            else:
                wait = True
        elif pit and "gators" in room and far > 0 and edge < 14:
            fresh = w.t % 120
            on = w.under() if w.over_pit() else None
            if on is None:
                wait = not 2 + abs(miss) < fresh < 14 + abs(miss)
                jump, hold = not wait, 240 + rnd.gauss(0, off) * 2
            else:
                jump = True
        elif pit and pit[0] in ("pool", "tar", "hole") and far > 0 and not ("gators" in room or "vine" in room):
            jump = edge < 15 + miss * 3.2
        for x in [room[k] for k in ("snake", "fire") if k in room] * (not w.tunnel) + [s[0] for s in w.spiders] * w.tunnel:
            jump = jump or 0 < near(x) < (34 if w.tunnel else 40) + miss * 3.2
        speed = room.get("logs", (0, 0))[1]
        for x in w.logs * (not w.tunnel):
            closing = speed + 3.2 * way
            if 0 < near(x) and way > 0:
                jump = jump or near(x) < 11 * closing + miss * closing
            elif way > 0 or speed:                              # rolling up from behind
                jump = jump or 0 < (x - w.x) < 11 * max(0.5, speed - 3.2) + 8 and way < 0 and speed > 3.2
        if jump:
            press(go | A)
            miss = rnd.gauss(0, off)
        else:
            press(0 if wait else go)
    return w


# ---- rules -----------------------------------------------------------------------------------------------------
def at(screen, x, tunnel=False, level=0):
    w = World(level)
    w.x, w.tunnel, w.y = float(x), tunnel, float(FLOOR if tunnel else GROUND)
    w.enter(screen)
    w.safe = 0
    return w


def run(w, steps, held=0, pressed=0):
    for i in range(steps):
        w.step(held, pressed if i == 0 else 0)
    return w


def rules():
    w = run(at(2, 170), 60, RIGHT)
    assert w.deaths == {"pool": 1}, "water does nothing"
    w = run(at(4, 260), 20, RIGHT)
    assert w.deaths == {"snake": 1}
    left = at(0, 220).left
    w = run(at(0, 220), 10, RIGHT)
    assert left - w.left > 5 * FPS and not w.deaths, "the log should only cost time"
    w = run(at(4, 100), 60, DOWN)
    assert w.tunnel and w.state == "ground" and w.y == FLOOR
    w = run(w, 60, UP)
    assert not w.tunnel and w.y == GROUND
    w = run(at(4, 440, True), 20, RIGHT)
    assert spot(w) == (7, True), "a tunnel skips two screens"
    w = run(at(1, 60, True), 40, LEFT)
    assert spot(w) == (1, True) and w.x == 4, "the first tunnel ends in a wall"
    w = run(at(0, 30), 30, LEFT)
    assert w.screen == 0
    w = run(at(7, 230), 40, RIGHT)
    assert w.tunnel and not w.deaths, "the hole leads to the tunnel"
    w = run(at(5, 190), 100)
    assert w.deaths == {"gator": 1}, "an open gator bites"
    w = at(5, 190)
    assert not run(w, 70).deaths, "a closed gator can be stood on"
    w = at(9, 240)
    run(w, 50)
    assert not w.deaths
    run(w, 60)
    assert w.deaths == {"sink": 1}
    w = at(2, 170)
    for _ in range(LIVES):
        w.safe = 0
        while w.state != "dead":
            w.step(RIGHT, 0)
        while w.state == "dead" and not w.over:
            w.step(0, 0)
    assert w.over == "lost"
    w = at(0, 30)
    w.left = 2
    assert run(w, 3).over == "time"
    w = at(13, 400)
    assert run(w, 5).over == "", "the gate stays shut"
    w.loot = list(w.value)
    assert run(w, 2).over == "won"
    w = at(0, 30)
    w.left = 33 * FPS
    w.warned = w.left
    run(w, 1)
    w.left -= 5 * FPS                                       # a log takes the clock past 30 seconds
    run(w, 1)
    assert "low" in w.sounds
    w = at(3, 395)
    assert run(w, 2).popups
    while w.screen == 3:
        w.step(RIGHT, 0)
    assert not w.popups, "texts stay on their own screen"
    # level 2
    w = run(at(0, 152, level=1), 40, RIGHT)
    assert w.deaths == {"river": 1}
    w = at(0, 240, level=1)
    w.x = w.raft(0)
    start = w.x
    run(w, 75)
    assert not w.deaths and abs(w.x - start) > 30, "a floating log carries the hero"
    w = at(2, 178, level=1)
    run(w, 25)
    assert not w.deaths
    assert run(w, 25).deaths == {"river": 1}, "a lily pad sinks"
    assert run(at(6, 144, level=1), 60).deaths == {"spikes": 1}, "a stone falls"
    w = run(at(6, 30, level=1), 110, RIGHT)
    assert not w.deaths and w.nutz, "running across the stones and freeing Nutz"
    assert run(at(7, 200, level=1), 100).deaths == {"dart": 1}
    w = at(3, 240, level=1)
    w.x, w.y, w.state, w.vy = 240.0, 100.0, "air", 0.0
    while w.fish(0) is None or w.fish(0) == 0:
        w.t += 1
    w.t += 8
    assert run(w, 12, A).deaths, "a piranha bites"
    w = at(12, 200, level=1)
    assert w.loot_here() is None, "the egg is hidden until the gator is beaten"
    assert run(w, 120).deaths == {"boss": 1}
    w = at(12, 30, level=1)
    while w.boss_left and not w.over:
        fight(w, 0, lambda: 0)
    run(w, 60)
    assert not w.deaths and w.loot_here() and w.boss_do == "gone"
    # level 3
    assert run(at(0, 212, level=2), 110).deaths == {"lava": 1}, "a stone in the lava sinks"
    assert run(at(1, 290, level=2), 60).deaths == {"vent": 1}
    assert run(at(2, 170, level=2), 60).deaths == {"rock": 1}
    assert run(at(5, 150, level=2), 60).deaths == {"blade": 1}
    w = run(at(6, 310, level=2), 60, RIGHT)
    assert w.x == 324 and not w.deaths, "the door is shut"
    run(w, 2, DOWN)
    run(w, 40)
    assert not w.door_shut(), "Nutz opens the door"
    assert run(w, 60, RIGHT).screen == 7
    w = run(at(7, 150, level=2), 20, RIGHT)
    assert w.lit == {(7, 190)}
    w = at(9, 176, level=2)
    assert run(w, 170).deaths == {"wave": 1}, "the shock wave"
    assert w.boss_left == 2 and w.broken == [240], "it fell through the floor"
    w = at(9, 30, level=2)
    while w.boss_left and not w.over:
        lure(w, lambda: 0)
    run(w, 75)
    assert w.loot_here() and w.boss_do == "gone", (w.deaths, w.boss_do)
    for broken, x in (([130, 240], 8), ([240, 350], 472), ([350, 240], 8), ([130, 350], 8)):     # every way to the last slab
        w = at(9, x, level=2)
        w.broken, w.boss_left = list(broken), 1
        w.enter(9)
        for _ in range(900):
            lure(w, lambda: 0)
        assert not w.boss_left and not w.deaths, (broken, x, w.deaths)
    w = at(9, 180, level=2)
    w.broken, w.boss_left, w.boss_x = [240], 2, 330.0       # it must not land on the hero
    while w.boss_do != "raise":
        w.step(0, 0)
    assert w.boss_x - w.x > 64
    g = Game()
    g.world, g.mode = World(1), "pause"
    g.world.score = 900
    g.in_pause(DOWN, DOWN)
    assert g.keep()[2] == 900, "leaving keeps the score"
    g.fresh, g.redrawn = False, True
    g.mode = "pause"
    g.draw()
    assert not g.redrawn, "a still screen must not count as a new one"
    w = at(9, 420, level=2)
    w.boss_left, w.loot = 0, list(w.value)[:4]
    w.enter(9)
    run(w, 9, RIGHT)
    assert w.quake and w.left <= 46 * FPS, "now the volcano erupts"
    for level in LEVELS:
        assert len(level) == 14
        for number, room in enumerate(level):               # nothing waits right where a screen is entered
            assert ("ladder" in room) == (number % 3 == 1)
            for kind in ("snake", "fire", "ladder", "gate", "cage"):
                assert 60 < room.get(kind, 240) < 420, (number, kind)
            for x, *_ in room.get("vents", ()) + room.get("rocks", ()):
                assert 60 < x < 420, number
    print("rules are fine")


# ---- drawing ---------------------------------------------------------------------------------------------------
def drawing(steps):
    """Random buttons. What was sent to the screen piece by piece must match a picture drawn from nothing."""
    rnd = random.Random(1)
    g, shown, held, seen = Game(), bytearray(480 * 444), 0, set()
    fresh = Game()
    for n in range(8):
        g.paint(n)
        fresh.paint(n)
    for i in range(steps):
        if i % 600 == 0 and g.mode == "play":                   # see every screen
            g.level = i // 600 // 14 % 3
            w = g.world = World(g.level)
            g.shown = None
            w.x, w.y, w.tunnel, w.state, w.lives = 40.0, float(GROUND), False, "ground", 3
            w.nutz, w.quake = i // 600 % 3 > 0, g.level == 2 and i % 1200 == 0
            w.enter(i // 600 % 14)
        pressed = 0
        if rnd.random() < 0.15:
            button = rnd.choice((UP, DOWN, LEFT, RIGHT, RIGHT, A, A, A) + ((B,) if rnd.random() < 0.1 else ()))
            pressed = button & ~held
            held ^= button
        g.update(held, pressed)
        if g.quit:
            g.quit = False
        if rnd.random() < 0.3:                                  # pictures get skipped on the Pager
            continue
        for column, pixels in g.draw():
            shown[column * 444:column * 444 + len(pixels)] = pixels
        seen.add(g.mode if g.mode != "play" else (g.level, g.world.screen))
        if i % 5 == 0 and g.mode in ("play", "title"):
            fresh.world, fresh.mode, fresh.t, fresh.shown, fresh.fresh = g.world, g.mode, g.t, None, True
            fresh.best, fresh.best_left, fresh.level = g.best, g.best_left, g.level
            if g.mode == "play":
                fresh.draw()
                wrong = [x for x in range(480) if shown[x * 444:x * 444 + 444] != fresh.full.buf[x * 444:x * 444 + 444]]
                assert not wrong, "columns %d to %d, step %d, screen %d: leftovers on the screen" % (wrong[0], wrong[-1], i, g.world.screen)
    assert len(seen) >= 3 * 14 + 5, seen
    print("drawing is fine: %d steps, seen %s" % (steps, sorted(map(str, seen))))


if __name__ == "__main__":
    rules()
    drawing(52000)
    for level in (0, 1, 2):
        w = play(level)
        assert w.over == "won" and not w.deaths and w.lives >= LIVES, (level, w.over, w.deaths, w.screen, w.loot)
        print("level %d: the bot won with %d:%02d of %d:00 left, score %d" % (
            level + 1, w.left // FPS // 60, w.left // FPS % 60, TIMES[level] // 60, w.score))
    games = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    for level, off in [(n, o) for n in (0, 1, 2) for o in (1.5, 2.5, 4)] if games else ():
        ends, deaths, far, left = {}, {}, [], []
        for i in range(games):
            w = person2(random.Random(i), off, level) if level else person(random.Random(i), off)
            ends[w.over] = ends.get(w.over, 0) + 1
            far.append(w.screen)
            left += [w.left // FPS] if w.over == "won" else []
            for why, n in w.deaths.items():
                deaths[why] = deaths.get(why, 0) + n
        print("level %d, timing off by %3d ms: %s, lives lost %.1f, %s, time left %s" % (
            level + 1, off * 33, ends, sum(deaths.values()) / games, deaths, sum(left) // max(1, len(left))))
    print("all game checks passed")
