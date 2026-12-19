"""Procedural island generation, tile data, collision and the slime flow field.

Every run builds a fresh island from the seed:
  * shape archetypes       classic / oval / lobed / clover / islets (satellite islets)
  * coast & water          per-run harmonic coastlines, variable beaches, inland ponds
  * biomes                 smooth-noise forests (moss) and rocky highlands (stone)
  * landmark               flower meadow / dense grove / stone circle / none
  * slime portals          4 portals at a random rotated bearing + jitter, joined by carved paths
  * crystal nodes          8 nodes laid out spread / clusters / ring
  * scatter                biome- and noise-aware trees, bushes, boulders and decals

Every attempt guarantees: 4 reachable portals, 8 crystal nodes, open buildable
ground around the camp core, and one connected main island (plus optional
decorative islets).
"""

from __future__ import annotations

import math
from collections import deque

from settings import (
    WORLD_SIZE, WATER, SAND, GRASS, MOSS, PATH, COBBLE, STONE, WASTE,
    BUILDABLE_TILES, CRYSTAL_NODE_CHARGES, NODE_COUNT, MINE_RANGE,
)

NEIGHBORS4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
NEIGHBORS8 = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))
INF = 10 ** 9
DECALS = ("decal_rocks", "decal_flowers", "decal_grass")


class World:
    def __init__(self, size=WORLD_SIZE, rng=None, archetype=None, landmark=None,
                 node_layout=None, portal_count=4, node_count=NODE_COUNT,
                 pond_chance=0.62):
        import random
        self.size = size
        self.rng = rng if rng is not None else random.Random()
        self.req_archetype = archetype
        self.req_landmark = landmark
        self.req_node_layout = node_layout
        self.req_portal_count = max(1, int(portal_count))
        self.req_node_count = max(4, int(node_count))
        self.pond_chance = float(pond_chance)
        self.core = (size // 2, size // 2)
        self.archetype = archetype or "classic"
        self.landmark = landmark or "none"
        self.node_layout = node_layout or "spread"
        self.islets = []
        self.attempts = 0
        for attempt in range(12):
            self.attempts = attempt + 1
            self._reset_state()
            if self._generate():
                self.compute_flow()
                if all(self.dist[p[1]][p[0]] < INF for p in self.portals):
                    return
        # practically unreachable thanks to the retry loop; keep a usable world anyway
        self.compute_flow()

    # ------------------------------------------------------------------ queries
    def in_bounds(self, x, y):
        return 0 <= x < self.size and 0 <= y < self.size

    def tile(self, x, y):
        if not self.in_bounds(x, y):
            return WATER
        return self.grid[y][x]

    def walkable(self, x, y):
        return self.in_bounds(x, y) and not self.solid[y][x]

    def buildable(self, x, y):
        if not self.in_bounds(x, y):
            return False
        if self.solid[y][x]:
            return False
        if self.grid[y][x] not in BUILDABLE_TILES:
            return False
        if (x, y) in self.portal_set or (x, y) == self.core:
            return False
        return True

    # -------------------------------------------------------------- state init
    def _reset_state(self):
        n = self.size
        self.grid = [[WATER] * n for _ in range(n)]
        self.solid = [[True] * n for _ in range(n)]
        self.portals = []
        self.portal_set = set()
        self.props = []
        self.nodes = []
        self.node_at = {}
        self.grass_variant = {}
        self.water_info = {}
        self.dist = [[INF] * n for _ in range(n)]
        self.flow = [[None] * n for _ in range(n)]
        self.landmark = "none"
        self.node_layout = "spread"
        self.islets = []
        self.meadow_tiles = set()
        self.grove_tiles = set()
        self.stone_circle = None
        self.circle_boulders = set()

    # ------------------------------------------------------------- generation
    def _generate(self):
        n = self.size
        rng = self.rng
        c = (n - 1) / 2.0
        core = self.core
        grid = self.grid

        # ---------------- 1. island shape archetype
        if self.req_archetype is not None:
            archetype = self.req_archetype
        else:
            archetype = rng.choices(
                ["classic", "oval", "lobed", "clover", "islets"],
                weights=[28, 20, 20, 14, 18],
            )[0]
        self.archetype = archetype
        p = [rng.uniform(0.0, math.tau) for _ in range(4)]

        if archetype in ("classic", "islets"):
            base = rng.uniform(11.7, 12.5) if archetype == "classic" else rng.uniform(10.7, 11.5)

            def radius_fn(x, y):
                return math.hypot(x - c, y - c)

            def edge_fn(a):
                return (base + 1.25 * math.sin(3 * a + p[0])
                        + 0.72 * math.sin(5 * a + p[1]) + 0.42 * math.sin(2 * a + p[2]))

            beach = rng.uniform(1.5, 2.1)
        elif archetype == "oval":
            aspect = rng.uniform(1.28, 1.42)
            rot = rng.uniform(0.0, math.pi)
            cr, sr = math.cos(rot), math.sin(rot)
            base_b = 14.9 / aspect - 1.2

            def radius_fn(x, y):
                dx, dy = x - c, y - c
                xr = dx * cr + dy * sr
                yr = -dx * sr + dy * cr
                return math.hypot(xr / aspect, yr)

            def edge_fn(a):
                return base_b + 0.72 * math.sin(3 * a + p[0]) + 0.45 * math.sin(4 * a + p[1])

            beach = rng.uniform(1.4, 2.0)
        elif archetype == "lobed":
            base = rng.uniform(10.5, 11.3)

            def radius_fn(x, y):
                return math.hypot(x - c, y - c)

            def edge_fn(a):
                return (base + 1.85 * math.sin(3 * a + p[0])
                        + 0.95 * math.sin(2 * a + p[1]) + 0.42 * math.sin(7 * a + p[2]))

            beach = rng.uniform(1.3, 1.9)
        else:  # clover - three big lobes
            base = rng.uniform(10.7, 11.4)

            def radius_fn(x, y):
                return math.hypot(x - c, y - c)

            def edge_fn(a):
                return (base + 1.75 * math.cos(3 * a + p[0])
                        + 0.62 * math.sin(2 * a + p[1]) + 0.30 * math.sin(9 * a + p[2]))

            beach = rng.uniform(1.3, 1.9)

        for y in range(n):
            for x in range(n):
                r_eff = radius_fn(x, y)
                lim = edge_fn(math.atan2(y - c, x - c))
                if r_eff <= lim - beach:
                    grid[y][x] = GRASS
                elif r_eff <= lim:
                    grid[y][x] = SAND

        # clear a green camp pad around the core
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                px, py = core[0] + dx, core[1] + dy
                if self.in_bounds(px, py):
                    grid[py][px] = GRASS

        main = self._flood_land(grid, core)
        self._trim_to(main, grid)

        # ---------------- 2. inland ponds
        if rng.random() < self.pond_chance:
            spots = [(x, y) for y in range(n) for x in range(n)
                     if main[y][x] and grid[y][x] in (GRASS, MOSS, STONE)
                     and 4.8 <= math.hypot(x - core[0], y - core[1]) <= 9.6]
            rng.shuffle(spots)
            for _ in range(rng.choice((1, 1, 2))):
                if not spots:
                    break
                cx, cy = spots.pop()
                pr = rng.uniform(1.0, 1.55)
                clear = True
                span = int(pr + 2.0)
                for yy in range(int(cy) - span, int(cy) + span + 1):
                    for xx in range(int(cx) - span, int(cx) + span + 1):
                        if not self.in_bounds(xx, yy):
                            continue
                        if math.hypot(xx - cx, yy - cy) <= pr + 1.3:
                            if not main[yy][xx]:
                                clear = False
                                break
                    if not clear:
                        break
                if not clear:
                    continue
                pa, pb = rng.uniform(0.0, math.tau), rng.uniform(0.0, math.tau)
                for yy in range(int(cy - pr - 1), int(cy + pr + 2)):
                    for xx in range(int(cx - pr - 1), int(cx + pr + 2)):
                        if not self.in_bounds(xx, yy) or not main[yy][xx]:
                            continue
                        dx, dy = xx - cx, yy - cy
                        rr = math.hypot(dx, dy)
                        aa = math.atan2(dy, dx)
                        shape = pr * (1.0 + 0.22 * math.sin(2 * aa + pa) + 0.14 * math.sin(3 * aa + pb))
                        if rr <= shape:
                            grid[yy][xx] = WATER
            main = self._flood_land(grid, core)
            self._trim_to(main, grid)

        # shoreline sand: any land tile touching water becomes beach
        for y in range(n):
            for x in range(n):
                if grid[y][x] != GRASS:
                    continue
                for dx, dy in NEIGHBORS4:
                    nx, ny = x + dx, y + dy
                    if self.in_bounds(nx, ny) and grid[ny][nx] == WATER:
                        grid[y][x] = SAND
                        break

        # ---------------- 3. biomes from smooth noise fields
        forest_field = self._make_noise(rng, 0.55, 2)
        rock_field = self._make_noise(rng, 0.48, 2)
        self._forest_field = forest_field

        base_grass = [(x, y) for y in range(n) for x in range(n)
                      if main[y][x] and grid[y][x] == GRASS
                      and math.hypot(x - core[0], y - core[1]) > 3.1]

        def top_fraction(tiles, score, frac):
            if not tiles:
                return set()
            vals = sorted(((score(x, y) + rng.uniform(-0.08, 0.08), x, y) for x, y in tiles),
                          key=lambda v: v[0])
            k = max(0, int(len(vals) * frac))
            return {(x, y) for _, x, y in vals[-k:]} if k > 0 else set()

        moss_set = top_fraction(base_grass, forest_field, rng.uniform(0.17, 0.27))
        for x, y in moss_set:
            grid[y][x] = MOSS
        rest = [t for t in base_grass if t not in moss_set]
        stone_set = top_fraction(rest, rock_field, rng.uniform(0.09, 0.16))
        for x, y in stone_set:
            grid[y][x] = STONE

        # ---------------- 4. landmark
        def landmark_center(radius, kinds=(GRASS, MOSS, STONE)):
            spots = [(x, y) for y in range(n) for x in range(n)
                     if main[y][x] and grid[y][x] in kinds
                     and 4.8 <= math.hypot(x - core[0], y - core[1]) <= 9.4]
            rng.shuffle(spots)
            for cx, cy in spots:
                total = 0
                good = 0
                for yy in range(int(cy - radius - 1), int(cy + radius + 2)):
                    for xx in range(int(cx - radius - 1), int(cx + radius + 2)):
                        if math.hypot(xx - cx, yy - cy) <= radius:
                            total += 1
                            if (self.in_bounds(xx, yy) and main[yy][xx]
                                    and grid[yy][xx] != WATER):
                                good += 1
                if total and good / total >= 0.86:
                    return (cx, cy)
            return None

        if self.req_landmark is not None:
            landmark = self.req_landmark
        else:
            landmark = rng.choices(["meadow", "grove", "stone_circle", "none"],
                                   weights=[28, 24, 22, 26])[0]
        if landmark == "meadow":
            center = landmark_center(2.5)
            if center is not None:
                cx, cy = center
                self.landmark = "meadow"
                for yy in range(int(cy - 3), int(cy + 4)):
                    for xx in range(int(cx - 3), int(cx + 4)):
                        if not self.in_bounds(xx, yy) or not main[yy][xx]:
                            continue
                        if math.hypot(xx - cx, yy - cy) <= 2.5 and grid[yy][xx] in (GRASS, MOSS):
                            grid[yy][xx] = GRASS
                            self.meadow_tiles.add((xx, yy))
        elif landmark == "grove":
            center = landmark_center(2.7)
            if center is not None:
                cx, cy = center
                self.landmark = "grove"
                for yy in range(int(cy - 3), int(cy + 4)):
                    for xx in range(int(cx - 3), int(cx + 4)):
                        if (self.in_bounds(xx, yy) and main[yy][xx]
                                and grid[yy][xx] != WATER
                                and math.hypot(xx - cx, yy - cy) <= 2.7):
                            self.grove_tiles.add((xx, yy))
        elif landmark == "stone_circle":
            center = landmark_center(2.4)
            if center is not None:
                cx, cy = center
                self.landmark = "stone_circle"
                self.stone_circle = (cx, cy, 2.35)
                ring = []
                for yy in range(int(cy - 3), int(cy + 4)):
                    for xx in range(int(cx - 3), int(cx + 4)):
                        if not self.in_bounds(xx, yy) or not main[yy][xx]:
                            continue
                        d = math.hypot(xx - cx, yy - cy)
                        if 1.75 <= d <= 2.35 and grid[yy][xx] in (GRASS, MOSS, STONE):
                            grid[yy][xx] = STONE
                            ring.append((xx, yy))
                ring.sort(key=lambda t: math.atan2(t[1] - cy, t[0] - cx))
                for i, tile in enumerate(ring):
                    if i % 2 == 0:
                        self.circle_boulders.add(tile)

        # ---------------- 5. satellite islets (decorative, not part of main land)
        if archetype == "islets":
            target = rng.randint(2, 4)
            tries = 0
            while len(self.islets) < target and tries < 140:
                tries += 1
                ang = rng.uniform(0.0, math.tau)
                rad = rng.uniform(13.4, 15.0)
                icx = c + math.cos(ang) * rad
                icy = c + math.sin(ang) * rad
                ir = rng.uniform(1.25, 2.05)
                if not (ir + 2.2 <= icx <= n - 1 - ir - 2.2 and ir + 2.2 <= icy <= n - 1 - ir - 2.2):
                    continue
                clear = True
                span = int(ir + 2.3)
                for yy in range(int(icy) - span, int(icy) + span + 1):
                    for xx in range(int(icx) - span, int(icx) + span + 1):
                        if not self.in_bounds(xx, yy) or grid[yy][xx] == WATER:
                            continue
                        if math.hypot(xx - icx, yy - icy) <= ir + 2.2:
                            clear = False
                            break
                    if not clear:
                        break
                if not clear:
                    continue
                pa, pb = rng.uniform(0.0, math.tau), rng.uniform(0.0, math.tau)
                for yy in range(int(icy - ir - 1.5), int(icy + ir + 2)):
                    for xx in range(int(icx - ir - 1.5), int(icx + ir + 2)):
                        if not self.in_bounds(xx, yy):
                            continue
                        dx, dy = xx - icx, yy - icy
                        rr = math.hypot(dx, dy)
                        aa = math.atan2(dy, dx)
                        shape = ir * (1.0 + 0.26 * math.sin(2 * aa + pa) + 0.15 * math.sin(3 * aa + pb))
                        if rr <= shape - 0.85:
                            grid[yy][xx] = GRASS
                        elif rr <= shape:
                            grid[yy][xx] = SAND
                self.islets.append((icx, icy, ir))

        # ---------------- 6. portals around the compass, near the coast
        base_ang = rng.uniform(0.0, math.tau)
        portal_cands = []
        for y in range(n):
            for x in range(n):
                if not main[y][x]:
                    continue
                if grid[y][x] not in (GRASS, MOSS, STONE, SAND):
                    continue
                d = math.hypot(x - core[0], y - core[1])
                if d < 5.8:
                    continue
                land_neighbors = 0
                for dx, dy in NEIGHBORS4:
                    nx, ny = x + dx, y + dy
                    if self.in_bounds(nx, ny) and grid[ny][nx] != WATER:
                        land_neighbors += 1
                if land_neighbors >= 2:
                    portal_cands.append((x, y))

        portals = []
        portal_target = self.req_portal_count
        min_portal_sep = 4.8 if portal_target <= 4 else 4.0
        for k in range(portal_target):
            target = base_ang + k * math.tau / portal_target + rng.uniform(-0.34, 0.34)
            best = None
            best_score = -1e9
            for (x, y) in portal_cands:
                if (x, y) in self.portal_set:
                    continue
                if any(math.hypot(x - px, y - py) < min_portal_sep for px, py in portals):
                    continue
                a = math.atan2(y - c, x - c)
                diff = abs((a - target + math.pi) % math.tau - math.pi)
                if diff > 0.42:
                    continue
                d = math.hypot(x - core[0], y - core[1])
                score = d - 6.0 * diff
                if score > best_score:
                    best_score = score
                    best = (x, y)
            if best is None:  # relax the bearing constraint
                for (x, y) in portal_cands:
                    if (x, y) in self.portal_set:
                        continue
                    if any(math.hypot(x - px, y - py) < min_portal_sep for px, py in portals):
                        continue
                    a = math.atan2(y - c, x - c)
                    diff = abs((a - target + math.pi) % math.tau - math.pi)
                    d = math.hypot(x - core[0], y - core[1])
                    score = d - 3.0 * diff
                    if score > best_score:
                        best_score = score
                        best = (x, y)
            if best is None:
                return False
            portals.append(best)
            self.portal_set.add(best)
            grid[best[1]][best[0]] = WASTE
        self.portals = portals

        # ---------------- 7. camp plaza + paths from the core to every portal
        for dx, dy in NEIGHBORS8:
            px, py = core[0] + dx, core[1] + dy
            if self.in_bounds(px, py) and main[py][px] and (px, py) not in self.portal_set:
                grid[py][px] = COBBLE if (dx + dy) % 2 == 0 else PATH
        style = rng.choice(("checker", "dirt", "cobble"))
        path_off = rng.randrange(2)

        def mark_path(x, y):
            if grid[y][x] in (WASTE, WATER):
                return
            if style == "checker":
                grid[y][x] = COBBLE if (x + y + path_off) % 2 == 0 else PATH
            elif style == "dirt":
                grid[y][x] = COBBLE if rng.random() < 0.16 else PATH
            else:
                grid[y][x] = COBBLE if rng.random() < 0.55 else PATH

        for target in portals:
            if not self._carve_path(target, main, mark_path):
                return False

        # ---------------- 8. solid base + reserved zones
        solid = self.solid
        for y in range(n):
            for x in range(n):
                solid[y][x] = grid[y][x] == WATER
        solid[core[1]][core[0]] = True

        reserved = set()
        for y in range(n):
            for x in range(n):
                if math.hypot(x - core[0], y - core[1]) <= 2.7:
                    reserved.add((x, y))
        for px, py in portals:
            for dy in range(-1, 2):
                for dx in range(-1, 2):
                    reserved.add((px + dx, py + dy))

        # ---------------- 9. crystal nodes (spread / clusters / ring)
        cands = []
        for y in range(n):
            for x in range(n):
                if not main[y][x] or grid[y][x] not in (GRASS, MOSS, STONE):
                    continue
                if (x, y) in reserved:
                    continue
                d = math.hypot(x - core[0], y - core[1])
                if 3.4 <= d <= 11.8:
                    cands.append((x, y))
        rng.shuffle(cands)
        if self.req_node_layout is not None:
            layout = self.req_node_layout
        else:
            layout = rng.choices(["spread", "clusters", "ring"], weights=[40, 35, 25])[0]
        self.node_layout = layout
        node_target = self.req_node_count
        chosen = []

        def try_add(pool, min_space, limit=node_target):
            for (x, y) in pool:
                if len(chosen) >= limit:
                    break
                if (x, y) in chosen:
                    continue
                # never let two nodes sit orthogonally side by side (keeps every node approachable)
                if any((x == cx and abs(y - cy) == 1) or (y == cy and abs(x - cx) == 1)
                       for cx, cy in chosen):
                    continue
                if min_space > 0 and any(math.hypot(x - cx, y - cy) < min_space for cx, cy in chosen):
                    continue
                chosen.append((x, y))

        if layout == "spread":
            try_add(cands, 3.0)
        elif layout == "ring":
            pool = sorted(cands, key=lambda p: abs(math.hypot(p[0] - core[0], p[1] - core[1]) - 8.0))
            try_add(pool, 2.2)
        else:  # clusters of 2-3 crystals with a couple of far-apart centres
            centers = []
            center_pool = [p for p in cands
                           if 4.2 <= math.hypot(p[0] - core[0], p[1] - core[1]) <= 10.6]
            rng.shuffle(center_pool)
            want_centers = rng.randint(2, 3)
            for pt in center_pool:
                if len(centers) >= want_centers:
                    break
                if all(math.hypot(pt[0] - q[0], pt[1] - q[1]) >= 5.0 for q in centers):
                    centers.append(pt)
            if centers:
                def cdist(p):
                    return min(math.hypot(p[0] - q[0], p[1] - q[1]) for q in centers)
                near = sorted((p for p in cands if cdist(p) <= 2.25), key=cdist)
                try_add(near, 1.35)
        for min_space in (2.4, 1.6, 0.9, 0.0):
            if len(chosen) >= node_target:
                break
            try_add(cands, min_space)
        if len(chosen) < node_target:
            return False
        for (x, y) in chosen[:node_target]:
            node = {
                "kind": "node", "x": x, "y": y,
                "charges": CRYSTAL_NODE_CHARGES,
                "sprite": "prop_crystal_%d" % CRYSTAL_NODE_CHARGES,
            }
            self.nodes.append(node)
            self.node_at[(x, y)] = node
            self.props.append(node)
            solid[y][x] = True

        # ---------------- 10. scatter props & decals (biome / noise / landmark aware)
        meadow = self.meadow_tiles
        grove = self.grove_tiles
        circle = self.stone_circle
        boulders = self.circle_boulders
        node_ring = set()
        for nd in self.nodes:
            for dx, dy in NEIGHBORS4:
                node_ring.add((nd["x"] + dx, nd["y"] + dy))
        for y in range(n):
            for x in range(n):
                kind = grid[y][x]
                if kind not in (GRASS, MOSS, STONE):
                    continue
                if solid[y][x] or (x, y) in reserved or (x, y) == core or (x, y) in node_ring:
                    continue
                r = rng.random()
                choice = None
                nf = forest_field(x, y)
                if grove and (x, y) in grove:
                    if r < 0.40:
                        choice = "prop_tree" if rng.random() < 0.45 else "prop_pine"
                    elif r < 0.49:
                        choice = "prop_bush"
                    elif r < 0.62:
                        choice = rng.choice(("decal_grass", "decal_flowers"))
                elif meadow and (x, y) in meadow:
                    if r < 0.05:
                        choice = "prop_bush"
                    elif r < 0.075:
                        choice = "prop_tree"
                    elif r < 0.60:
                        choice = rng.choice(("decal_flowers", "decal_flowers", "decal_grass"))
                elif (x, y) in boulders:
                    choice = "prop_boulder"
                elif circle and math.hypot(x - circle[0], y - circle[1]) <= circle[2] - 0.7:
                    if r < 0.42:
                        choice = rng.choice(("decal_flowers", "decal_grass"))
                elif kind == MOSS:
                    r2 = r / max(0.45, 1.0 + 0.35 * nf)
                    if r2 < 0.125:
                        choice = "prop_pine"
                    elif r2 < 0.24:
                        choice = "prop_tree"
                    elif r2 < 0.31:
                        choice = "prop_bush"
                    elif r2 < 0.34:
                        choice = "prop_boulder"
                    elif r2 < 0.42:
                        choice = rng.choice(DECALS)
                elif kind == STONE:
                    r2 = r / max(0.55, 1.0 - 0.28 * nf)
                    if r2 < 0.14:
                        choice = "prop_boulder"
                    elif r2 < 0.165:
                        choice = "prop_pine"
                    elif r2 < 0.27:
                        choice = rng.choice(("decal_rocks", "decal_rocks", "decal_grass"))
                else:  # GRASS
                    r2 = r / max(0.48, 1.0 + 0.55 * nf)
                    if r2 < 0.045:
                        choice = "prop_pine"
                    elif r2 < 0.10:
                        choice = "prop_tree"
                    elif r2 < 0.15:
                        choice = "prop_bush"
                    elif r2 < 0.175:
                        choice = "prop_boulder"
                    elif r2 < 0.27:
                        choice = rng.choice(DECALS)
                if choice is None:
                    continue
                is_prop = choice.startswith("prop_")
                self.props.append({
                    "kind": "prop" if is_prop else "decal",
                    "x": x, "y": y, "sprite": choice,
                })
                if is_prop:
                    solid[y][x] = True

        # ---------------- 11. cosmetic variants + water animation info
        for y in range(n):
            for x in range(n):
                k = grid[y][x]
                if k == GRASS:
                    r = rng.random()
                    in_meadow = (x, y) in meadow
                    if r < (0.62 if in_meadow else 0.10):
                        self.grass_variant[(x, y)] = "tile_grass_flowers"
                    elif r < (0.86 if in_meadow else 0.52):
                        self.grass_variant[(x, y)] = "tile_grass_a"
                    else:
                        self.grass_variant[(x, y)] = "tile_grass_b"
                elif k == WATER:
                    self.water_info[(x, y)] = ((x * 2 + y * 3) % 3, (x * 7 + y * 13) % 2 == 0)

        # ---------------- 12. final sanity checks
        if len(self.portals) != self.req_portal_count or len(self.nodes) < self.req_node_count:
            return False
        open_tiles = 0
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                if 0 < math.hypot(dx, dy) <= 3.2 and self.buildable(core[0] + dx, core[1] + dy):
                    open_tiles += 1
        if open_tiles < 22:
            return False
        # every crystal node must be mineable from somewhere the player can stand
        reach = self._player_reach()
        for nd in self.nodes:
            nx, ny = nd["x"] + 0.5, nd["y"] + 0.5
            ok = False
            for yy in range(max(0, nd["y"] - 3), min(n, nd["y"] + 4)):
                for xx in range(max(0, nd["x"] - 3), min(n, nd["x"] + 4)):
                    if reach[yy][xx] and math.hypot(xx + 0.5 - nx, yy + 0.5 - ny) <= MINE_RANGE - 0.15:
                        ok = True
                        break
                if ok:
                    break
            if not ok:
                return False
        return True

    # --------------------------------------------------------------- helpers
    @staticmethod
    def _make_noise(rng, freq=0.55, octaves=2):
        """Smooth 2D noise field built from a few random plane waves in [-1, 1]."""
        terms = []
        for i in range(octaves + 1):
            ang = rng.uniform(0.0, math.tau)
            f = freq * (1.0 + 0.55 * i) * rng.uniform(0.88, 1.16)
            gx, gy = math.cos(ang) * f, math.sin(ang) * f
            terms.append((gx, gy, rng.uniform(0.0, math.tau), 1.0 / (1.0 + 0.8 * i)))
        total = sum(t[3] for t in terms)

        def field(x, y):
            acc = 0.0
            for gx, gy, ph, w in terms:
                acc += w * math.sin(gx * x + gy * y + ph)
            return acc / total

        return field

    def _flood_land(self, grid, start):
        n = self.size
        seen = [[False] * n for _ in range(n)]
        if not self.in_bounds(*start) or grid[start[1]][start[0]] == WATER:
            return seen
        seen[start[1]][start[0]] = True
        dq = deque([start])
        while dq:
            x, y = dq.popleft()
            for dx, dy in NEIGHBORS4:
                nx, ny = x + dx, y + dy
                if (0 <= nx < n and 0 <= ny < n and not seen[ny][nx]
                        and grid[ny][nx] != WATER):
                    seen[ny][nx] = True
                    dq.append((nx, ny))
        return seen

    def _player_reach(self):
        """Walkable tiles reachable on foot from the tiles around the camp core."""
        n = self.size
        seen = [[False] * n for _ in range(n)]
        start = None
        for dx, dy in NEIGHBORS8:
            x, y = self.core[0] + dx, self.core[1] + dy
            if self.in_bounds(x, y) and not self.solid[y][x]:
                start = (x, y)
                break
        if start is None:
            return seen
        seen[start[1]][start[0]] = True
        dq = deque([start])
        while dq:
            x, y = dq.popleft()
            for dx, dy in NEIGHBORS4:
                nx, ny = x + dx, y + dy
                if (0 <= nx < n and 0 <= ny < n and not seen[ny][nx]
                        and not self.solid[ny][nx]):
                    seen[ny][nx] = True
                    dq.append((nx, ny))
        return seen

    def _trim_to(self, main, grid):
        n = self.size
        for y in range(n):
            for x in range(n):
                if grid[y][x] != WATER and not main[y][x]:
                    grid[y][x] = WATER

    def _carve_path(self, target, main, mark):
        n = self.size
        start = self.core
        prev = {start: None}
        dq = deque([start])
        dirs = list(NEIGHBORS4)
        self.rng.shuffle(dirs)
        while dq:
            cur = dq.popleft()
            if cur == target:
                break
            for dx, dy in dirs:
                nx, ny = cur[0] + dx, cur[1] + dy
                if not (0 <= nx < n and 0 <= ny < n):
                    continue
                if not main[ny][nx] or (nx, ny) in prev:
                    continue
                if (nx, ny) in self.portal_set and (nx, ny) != target:
                    continue
                prev[(nx, ny)] = cur
                dq.append((nx, ny))
        if target not in prev:
            return False
        cur = prev[target]
        while cur is not None and cur != start:
            mark(cur[0], cur[1])
            cur = prev[cur]
        return True

    # ------------------------------------------------------------------- flow
    def compute_flow(self):
        n = self.size
        dist = [[INF] * n for _ in range(n)]
        flow = [[None] * n for _ in range(n)]
        cx, cy = self.core
        dist[cy][cx] = 0
        dq = deque([(cx, cy)])
        while dq:
            x, y = dq.popleft()
            nd = dist[y][x] + 1
            for dx, dy in NEIGHBORS4:
                nx, ny = x + dx, y + dy
                if 0 <= nx < n and 0 <= ny < n and dist[ny][nx] == INF and not self.solid[ny][nx]:
                    dist[ny][nx] = nd
                    dq.append((nx, ny))
        for y in range(n):
            for x in range(n):
                d = dist[y][x]
                if d == 0 or d >= INF:
                    continue
                best_d = d
                best = None
                for dx, dy in NEIGHBORS8:
                    nx, ny = x + dx, y + dy
                    if not (0 <= nx < n and 0 <= ny < n):
                        continue
                    if dist[ny][nx] >= best_d:
                        continue
                    if dx and dy and (self.solid[y][nx] or self.solid[ny][x]):
                        continue
                    best_d = dist[ny][nx]
                    best = (nx, ny)
                flow[y][x] = best
        self.dist = dist
        self.flow = flow

    def set_solid(self, x, y, value):
        if self.in_bounds(x, y):
            self.solid[y][x] = value
            self.compute_flow()

    def spawn_crystal_node(self, rng, avoid_pos=None):
        """Spawn a fresh crystal node on a valid walkable grass/moss/stone tile."""
        n = self.size
        cx, cy = self.core
        cands = []
        for y in range(n):
            for x in range(n):
                if self.solid[y][x] or (x, y) in self.portal_set or (x, y) == self.core:
                    continue
                if self.grid[y][x] not in (GRASS, MOSS, STONE):
                    continue
                if math.hypot(x - cx, y - cy) < 3.2:
                    continue
                if any(math.hypot(x - px, y - py) < 2.2 for px, py in self.portals):
                    continue
                if any(math.hypot(x - nd["x"], y - nd["y"]) < 1.8 for nd in self.nodes):
                    continue
                if avoid_pos is not None and math.hypot(x + 0.5 - avoid_pos[0], y + 0.5 - avoid_pos[1]) < 1.3:
                    continue
                cands.append((x, y))
        if not cands:
            return None
        rng.shuffle(cands)
        reach = self._player_reach()
        for (x, y) in cands:
            # must be reachable by the player from an adjacent tile
            nx, ny = x + 0.5, y + 0.5
            ok = False
            for yy in range(max(0, y - 2), min(n, y + 3)):
                for xx in range(max(0, x - 2), min(n, x + 3)):
                    if reach[yy][xx] and math.hypot(xx + 0.5 - nx, yy + 0.5 - ny) <= MINE_RANGE - 0.15:
                        ok = True
                        break
                if ok:
                    break
            if not ok:
                continue
            node = {
                "kind": "node", "x": x, "y": y,
                "charges": CRYSTAL_NODE_CHARGES,
                "sprite": "prop_crystal_%d" % CRYSTAL_NODE_CHARGES,
            }
            self.nodes.append(node)
            self.node_at[(x, y)] = node
            self.props.append(node)
            self.set_solid(x, y, True)
            return node
        return None

    # -------------------------------------------------------------- collision
    def circle_blocked(self, px, py, r):
        n = self.size
        x0 = int(math.floor(px - r))
        x1 = int(math.floor(px + r))
        y0 = int(math.floor(py - r))
        y1 = int(math.floor(py + r))
        for ty in range(y0, y1 + 1):
            for tx in range(x0, x1 + 1):
                if tx < 0 or ty < 0 or tx >= n or ty >= n or self.solid[ty][tx]:
                    nx = min(max(px, tx), tx + 1.0)
                    ny = min(max(py, ty), ty + 1.0)
                    if (px - nx) ** 2 + (py - ny) ** 2 < r * r:
                        return True
        return False

    def move_circle(self, px, py, dx, dy, r):
        """Axis-separated movement so the player slides smoothly along walls."""
        nx = px + dx
        if not self.circle_blocked(nx, py, r):
            px = nx
        ny = py + dy
        if not self.circle_blocked(px, ny, r):
            py = ny
        return px, py

    # ------------------------------------------------------------------ tiles
    def tile_sprite(self, x, y, t):
        kind = self.grid[y][x]
        if kind == WATER:
            return "tile_water_%d" % (int(t * 2.5) % 3)
        if kind == GRASS:
            return self.grass_variant.get((x, y), "tile_grass_a")
        return {
            SAND: "tile_sand", MOSS: "tile_moss", PATH: "tile_path",
            COBBLE: "tile_cobble", STONE: "tile_stone", WASTE: "tile_waste",
        }.get(kind, "tile_grass_a")
