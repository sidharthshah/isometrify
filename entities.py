"""Gameplay entities: player, slimes, towers, projectiles, particles, texts."""

from __future__ import annotations

import math

from settings import (
    PLAYER_SPEED, PLAYER_RADIUS, ENEMY_DEFS, BUILD_DEFS, ENEMY_ATTACK_INTERVAL,
    DASH_SPEED_MULT, DASH_DURATION, DASH_COOLDOWN, AURA_RATE_MULT,
)
from world import INF

SLOW_FACTOR = 0.5


# ----------------------------------------------------------------------------
# Player
# ----------------------------------------------------------------------------
class Player:
    def __init__(self, x, y):
        self.x = float(x)
        self.y = float(y)
        self.facing = "se"
        self.hdir = 1
        self.vertical = "s"
        self.anim_t = 0.0
        self.frame = 0
        self.moving = False
        self.mining = False
        self.mine_frame = 0
        self.dash_t = 0.0
        self.dash_cd = 0.0
        self.dash_dir = (0.0, 0.0)
        self.strike_cd = 0.0
        self.strike_anim = 0.0

    def start_dash(self, mx, my, cd_mult=1.0):
        if self.dash_cd > 0.0 or self.dash_t > 0.0:
            return False
        mag = math.hypot(mx, my)
        if mag > 1e-6:
            dx, dy = mx / mag, my / mag
        else:
            # dash in current facing direction (screen-space iso -> world)
            sdx = 1.0 if self.hdir > 0 else -1.0
            sdy = 1.0 if self.vertical == "s" else -1.0
            dx = (sdx + sdy) * 0.5
            dy = (sdy - sdx) * 0.5
            m = math.hypot(dx, dy) or 1.0
            dx, dy = dx / m, dy / m
        self.dash_dir = (dx, dy)
        self.dash_t = DASH_DURATION
        self.dash_cd = DASH_COOLDOWN * cd_mult
        return True

    def update(self, game, mx, my, dt):
        world = game.world
        if self.dash_cd > 0.0:
            self.dash_cd = max(0.0, self.dash_cd - dt)
        if self.strike_cd > 0.0:
            self.strike_cd = max(0.0, self.strike_cd - dt)
        if self.strike_anim > 0.0:
            self.strike_anim = max(0.0, self.strike_anim - dt)

        spd_mult = 1.18 if game.has_tech("pro_boots") else 1.0
        self.moving = False
        if self.dash_t > 0.0:
            self.dash_t = max(0.0, self.dash_t - dt)
            dx, dy = self.dash_dir
            speed = PLAYER_SPEED * spd_mult * DASH_SPEED_MULT * dt
            old_x, old_y = self.x, self.y
            self.x, self.y = world.move_circle(self.x, self.y, dx * speed, dy * speed, PLAYER_RADIUS)
            self.moving = math.hypot(self.x - old_x, self.y - old_y) > 1e-5
            game.burst(self.x, self.y, (190, 232, 255), 1, speed=24, size=2.4, life=0.22, y_off=-8, g=30.0)
        else:
            mag = math.hypot(mx, my)
            if mag > 1e-6:
                mx /= mag
                my /= mag
                speed = PLAYER_SPEED * spd_mult * dt
                old_x, old_y = self.x, self.y
                self.x, self.y = world.move_circle(self.x, self.y, mx * speed, my * speed, PLAYER_RADIUS)
                # facing from screen-space direction (2:1 iso)
                sdx = mx - my
                sdy = mx + my
                if abs(sdx) > 1e-6:
                    self.hdir = 1 if sdx > 0 else -1
                if sdy > 1e-6:
                    self.vertical = "s"
                elif sdy < -1e-6:
                    self.vertical = "n"
                self.facing = self.vertical + ("e" if self.hdir > 0 else "w")
                if math.hypot(self.x - old_x, self.y - old_y) > 1e-5:
                    self.moving = True
        if self.moving:
            self.anim_t += dt * 8.5
            self.frame = int(self.anim_t) % 4
        else:
            self.anim_t = 0.0
            self.frame = 0

    def sprite_name(self):
        if self.mining or self.strike_anim > 0.0:
            return "player_%s_mine%d" % (self.facing, 1 if self.strike_anim > 0.08 else self.mine_frame)
        return "player_%s_walk%d" % (self.facing, self.frame)


# ----------------------------------------------------------------------------
# Enemies
# ----------------------------------------------------------------------------
class Enemy:
    def __init__(self, kind, x, y, hp_mult=1.0, phase=0.0, jitter=(0.0, 0.0), speed_mult=1.0):
        d = ENEMY_DEFS[kind]
        self.kind = kind
        self.defn = d
        self.x = float(x)
        self.y = float(y)
        self.jx, self.jy = jitter
        self.max_hp = max(1, int(round(d["hp"] * hp_mult)))
        self.hp = self.max_hp
        self.speed = d["speed"] * speed_mult
        self.damage = d["damage"]
        self.reward = d["reward"]
        self.radius = d["radius"]
        self.slow_t = 0.0
        self.stun_t = 0.0
        self.heal_t = d.get("heal_interval", 0.0) * 0.6
        self.summon_t = d.get("summon_interval", 0.0)
        self.armor = float(d.get("armor", 0.0))
        self.magic_resist = float(d.get("magic_resist", 0.0))
        self.shield_hits = int(d.get("shield_hits", 0))
        self.flash_t = 0.0
        self.attack_t = 0.0
        self.lunge_t = 0.0
        self.anim_t = phase
        self.alive = True
        # cached waypoint path used when the core is walled off and the slime hunts a tower
        self.path = []
        self.path_stamp = -1
        self.path_tower = None

    @property
    def boss(self):
        return bool(self.defn.get("boss"))

    def update(self, dt, game):
        if self.slow_t > 0:
            self.slow_t -= dt
        if self.stun_t > 0:
            self.stun_t = max(0.0, self.stun_t - dt)
        if self.flash_t > 0:
            self.flash_t -= dt
        if self.lunge_t > 0:
            self.lunge_t -= dt
        self.anim_t += dt * self.defn["anim_fps"] * (0.45 if self.stun_t > 0 else 1.0)

        # healer / overlord periodic pulse
        if "heal_amount" in self.defn and self.stun_t <= 0.0:
            self.heal_t -= dt
            if self.heal_t <= 0.0:
                self.heal_t += self.defn["heal_interval"]
                game.healer_pulse(self)

        # overlord periodic summon
        if "summon_interval" in self.defn and self.stun_t <= 0.0:
            self.summon_t -= dt
            if self.summon_t <= 0.0:
                self.summon_t += self.defn["summon_interval"]
                game.overlord_summon(self)

        if self.stun_t > 0.0:
            return

        world = game.world
        speed = self.speed * (SLOW_FACTOR if self.slow_t > 0 else 1.0)
        tx = int(self.x)
        ty = int(self.y)
        if not world.in_bounds(tx, ty):
            self.alive = False
            return
        cix, ciy = world.core[0] + 0.5, world.core[1] + 0.5
        dist = world.dist[ty][tx]

        if dist == 1:
            # gather around the core at a slightly different spot per slime
            gx, gy = tx + 0.5 + self.jx, ty + 0.5 + self.jy
            dx, dy = gx - self.x, gy - self.y
            d = math.hypot(dx, dy)
            if d > 0.08:
                step = min(speed * dt, d)
                self.x += dx / d * step
                self.y += dy / d * step
            self._attack(dt, game, "core", cix, ciy)
            return

        if dist >= INF:
            tower = game.nearest_tower(self.x, self.y)
            if tower is not None:
                txw, tyw = tower.x + 0.5, tower.y + 0.5
                d = math.hypot(txw - self.x, tyw - self.y)
                if d <= 1.30:
                    self.path = []
                    self._attack(dt, game, tower, txw, tyw)
                    return
                # route around trees / water with a cached BFS path to the tower
                if (not self.path or self.path_stamp != game.tower_stamp
                        or self.path_tower is not tower or not tower.alive):
                    self.path = game.path_to_tower(self.x, self.y, tower) or []
                    self.path_stamp = game.tower_stamp
                    self.path_tower = tower
                if self.path:
                    wx, wy = self.path[0]
                    gx, gy = wx + 0.5, wy + 0.5
                    ddx, ddy = gx - self.x, gy - self.y
                    dd = math.hypot(ddx, ddy)
                    step = speed * dt
                    if dd <= step:
                        self.x, self.y = gx, gy
                        self.path.pop(0)
                    else:
                        self.x += ddx / dd * step
                        self.y += ddy / dd * step
                    return
                # no path at all (isolated pocket): shuffle straight toward the tower
                step = min(speed * dt, d)
                self.x += (txw - self.x) / max(d, 1e-6) * step
                self.y += (tyw - self.y) / max(d, 1e-6) * step
                return
            d = math.hypot(cix - self.x, ciy - self.y)
            if d <= 1.5:
                self._attack(dt, game, "core", cix, ciy)
                return
            step = min(speed * dt, d)
            self.x += (cix - self.x) / max(d, 1e-6) * step
            self.y += (ciy - self.y) / max(d, 1e-6) * step
            return

        nxt = world.flow[ty][tx]
        if nxt is None:
            self._attack(dt, game, "core", cix, ciy)
            return
        gx, gy = nxt[0] + 0.5, nxt[1] + 0.5
        dx = gx - self.x
        dy = gy - self.y
        d = math.hypot(dx, dy)
        step = speed * dt
        if d <= step:
            self.x, self.y = gx, gy
        else:
            self.x += dx / d * step
            self.y += dy / d * step

    @staticmethod
    def _settle(x, y, tx, ty):
        """Snap to the tile centre when hugging it (prevents jitter at the core)."""
        cx, cy = tx + 0.5, ty + 0.5
        if math.hypot(x - cx, y - cy) < 0.2:
            return cx, cy
        return x, y

    def _attack(self, dt, game, target, wx, wy):
        self.attack_t += dt
        if self.attack_t >= ENEMY_ATTACK_INTERVAL:
            self.attack_t -= ENEMY_ATTACK_INTERVAL
            self.lunge_t = 0.2
            if target == "core":
                game.damage_core(self.damage, self)
            else:
                game.damage_tower(target, self.damage, self)

    def hit(self, amount, game, show_number=False, dmg_type="normal"):
        if not self.alive:
            return
        if self.shield_hits > 0:
            self.shield_hits -= 1
            self.flash_t = 0.08
            game.burst(self.x, self.y, (130, 224, 255), 6, speed=46, size=2.2, life=0.25, y_off=-18)
            if show_number:
                game.add_float(self.x, self.y, "BLOCK", (140, 226, 255), size=13, bold=True, y_off=-36)
            return
        if dmg_type == "arrow" and self.armor > 0.0:
            amount = max(1.0, amount * (1.0 - self.armor))
        elif dmg_type in ("magic", "frost") and self.magic_resist > 0.0:
            amount = max(1.0, amount * (1.0 - self.magic_resist))
        self.hp -= amount
        self.flash_t = 0.09
        if show_number:
            game.add_float(self.x, self.y, "-%d" % int(round(amount)), (255, 236, 170), size=17, bold=True,
                           y_off=-34)
        if self.hp <= 0:
            self.hp = 0
            self.alive = False
            game.on_enemy_killed(self)


# ----------------------------------------------------------------------------
# Towers
# ----------------------------------------------------------------------------
class Tower:
    def __init__(self, kind, x, y, build_time=None):
        self.kind = kind
        self.defn = BUILD_DEFS[kind]
        self.x = int(x)
        self.y = int(y)
        self.level = 1
        self.max_hp = self.defn["hp"][0]
        self.hp = self.max_hp
        self.cooldown = 0.0
        self.flash_t = 0.0
        self.invested = self.defn["costs"][0]
        self.buffed = False
        self.laser_target = None
        self.laser_ramp = 0.0
        bt = float(self.defn.get("build_time", 0.0)) if build_time is None else float(build_time)
        self.build_total = max(0.0, bt)
        self.build_t = self.build_total
        self.alive = True

    @property
    def building(self):
        return self.build_t > 0.0

    @property
    def build_progress(self):
        if self.build_total <= 0.0:
            return 1.0
        return max(0.0, min(1.0, 1.0 - self.build_t / self.build_total))

    def stat(self, key):
        return self.defn[key][self.level - 1]

    def sprite_name(self):
        return self.defn["sprite"][self.level - 1]

    @property
    def upgrade_cost(self):
        if self.level >= 3:
            return None
        return self.defn["costs"][self.level]

    @property
    def sell_value(self):
        return int(self.invested * 0.5)

    def upgrade(self):
        if self.level >= 3:
            return False
        cost = self.upgrade_cost
        old_max = self.max_hp
        self.level += 1
        self.invested += cost
        self.max_hp = self.defn["hp"][self.level - 1]
        self.hp = min(self.max_hp, self.hp + (self.max_hp - old_max) + 20)
        return True

    def update(self, dt, game):
        if self.flash_t > 0:
            self.flash_t -= dt
        if self.build_t > 0.0:
            rate = (1.35 if game.has_tech("pro_aura") else AURA_RATE_MULT) if self.buffed else 1.0
            self.build_t = max(0.0, self.build_t - dt * rate)
            if self.build_t == 0.0:
                game.on_tower_built_complete(self)
            return
        if self.kind == "wall":
            return
        if self.cooldown > 0:
            rate = (1.35 if game.has_tech("pro_aura") else AURA_RATE_MULT) if self.buffed else 1.0
            self.cooldown -= dt * rate
            return
        cx, cy = self.x + 0.5, self.y + 0.5
        rng = self.stat("range")
        if self.kind == "spire":
            target = game.pick_enemy(cx, cy, rng)
            if target is not None:
                self.cooldown = self.stat("cooldown")
                game.spawn_arrow(self, target)
        elif self.kind == "frost":
            hits = game.enemies_in_range(cx, cy, rng)
            if hits:
                self.cooldown = self.stat("cooldown")
                game.cast_frost(self, hits)
        elif self.kind == "mortar":
            target = game.pick_mortar_target(cx, cy, rng)
            if target is not None:
                self.cooldown = self.stat("cooldown")
                game.spawn_mortar(self, target)
        elif self.kind == "tesla":
            target = game.pick_enemy(cx, cy, rng)
            if target is not None:
                self.cooldown = self.stat("cooldown")
                game.cast_lightning(self, target)
        elif self.kind == "laser":
            target = game.pick_strongest(cx, cy, rng)
            if target is not None:
                self.cooldown = self.stat("cooldown")
                game.fire_laser(self, target)
            else:
                self.laser_target = None
                self.laser_ramp = 0.0
        elif self.kind == "trap":
            hits = game.enemies_in_range(cx, cy, rng)
            if hits:
                self.cooldown = self.stat("cooldown")
                game.trigger_trap(self, hits)
        elif self.kind == "harvester":
            self.cooldown = self.stat("cooldown")
            game.harvest_crystals(self)


# ----------------------------------------------------------------------------
# Projectiles & effects
# ----------------------------------------------------------------------------
class Arrow:
    def __init__(self, x, y, target, damage):
        self.x = float(x)
        self.y = float(y)
        self.target = target
        self.last = (target.x, target.y)
        self.damage = damage
        self.speed = 11.5
        self.angle = 0.0
        self.alive = True
        dx, dy = target.x - x, target.y - y
        self._aim(dx, dy)

    def _aim(self, dx, dy):
        sdx = dx - dy
        sdy = (dx + dy) * 0.5
        if abs(sdx) + abs(sdy) > 1e-6:
            self.angle = -math.degrees(math.atan2(sdy, sdx))

    def update(self, dt, game):
        tgt = self.target
        if tgt is not None and tgt.alive:
            self.last = (tgt.x, tgt.y)
        gx, gy = self.last
        dx = gx - self.x
        dy = gy - self.y
        d = math.hypot(dx, dy)
        step = self.speed * dt
        self._aim(dx, dy)
        if d <= step:
            self.x, self.y = gx, gy
            self.alive = False
            game.audio.play("hit")
            if tgt is not None and tgt.alive:
                tgt.hit(self.damage, game, dmg_type="arrow")
            game.burst(self.x, self.y, (244, 236, 206), 4, speed=45, size=2.0, life=0.28)
        else:
            self.x += dx / d * step
            self.y += dy / d * step


class MortarShell:
    def __init__(self, sx, sy, tx, ty, damage, splash, flight=0.72):
        self.sx, self.sy = sx, sy
        self.tx, self.ty = tx, ty
        self.damage = damage
        self.splash = splash
        self.flight = flight
        self.t = 0.0
        self.alive = True

    def update(self, dt, game):
        self.t += dt / self.flight
        if self.t >= 1.0:
            self.alive = False
            game.explode(self.tx, self.ty, self.damage, self.splash)

    def current(self):
        t = min(1.0, max(0.0, self.t))
        return self.sx + (self.tx - self.sx) * t, self.sy + (self.ty - self.sy) * t


class Effect:
    def __init__(self, x, y, anim, fps=16.0, ground=True, z=0.0):
        from spritesheet import ANIMATIONS
        self.x = float(x)
        self.y = float(y)
        self.frames = ANIMATIONS[anim]
        self.fps = fps
        self.t = 0.0
        self.ground = ground
        self.z = z
        self.alive = True

    def update(self, dt):
        self.t += dt
        if int(self.t * self.fps) >= len(self.frames):
            self.alive = False

    def frame_name(self):
        idx = min(len(self.frames) - 1, int(self.t * self.fps))
        return self.frames[idx]


class Particle:
    __slots__ = ("ix", "iy", "vx", "vy", "g", "life", "max_life", "size", "color")

    def __init__(self, ix, iy, vx, vy, life, color, size=3.0, g=150.0):
        self.ix = ix
        self.iy = iy
        self.vx = vx
        self.vy = vy
        self.g = g
        self.life = life
        self.max_life = life
        self.size = size
        self.color = color

    def update(self, dt):
        self.ix += self.vx * dt
        self.iy += self.vy * dt
        self.vy += self.g * dt
        self.life -= dt
        return self.life > 0


class FloatText:
    __slots__ = ("ix", "iy", "text", "color", "life", "max_life", "size", "bold", "rise", "vy")

    def __init__(self, ix, iy, text, color, life, size, bold, rise):
        self.ix = ix
        self.iy = iy
        self.text = text
        self.color = color
        self.life = life
        self.max_life = life
        self.size = size
        self.bold = bold
        self.vy = -rise

    def update(self, dt):
        self.iy += self.vy * dt
        self.vy *= max(0.0, 1.0 - 1.5 * dt)
        self.life -= dt
        return self.life > 0


class LightningArc:
    """Short-lived jagged lightning chain beam rendered between world coords."""
    __slots__ = ("points", "life", "max_life", "color")

    def __init__(self, points, life=0.22, color=(150, 238, 255)):
        self.points = list(points)
        self.life = life
        self.max_life = life
        self.color = color

    def update(self, dt):
        self.life -= dt
        return self.life > 0
