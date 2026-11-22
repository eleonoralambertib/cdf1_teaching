"""
Geometry basics -- reusable Rhino.Geometry functions for Grasshopper.

Adding a new function with Copilot
-----------------------------------
1. Open this file and select this chat model, then ask Copilot something like:
   "Add a function here, all in Rhino geometry, that builds a <your shape/idea>.
   Follow the same style as create_cone / create_fractal_tree (defaults for
   optional inputs, a docstring listing params, return a Rhino.Geometry object)."
2. Once the function is added, ask Copilot:
   "Give me the Python code to use this function in a Grasshopper GHPython 3
   component, importing it from computational_design_and_fabrication."
3. Copy the snippet Copilot gives you into a GHPython component, wire up the
   inputs as sliders/panels, and set the output variable (e.g. `a`).
"""

import math
import random
import System.Drawing as sd
import Rhino.Geometry as rg

def create_fractal_tree(
    base_point=None,
    base_plane=None,
    length=10.0,
    angle=25.0,
    length_factor=0.7,
    depth=8,
    branch_count=2,
):
    """
    Build a fractal (recursively branching) tree as a list of line segments.

    base_point    : Rhino.Geometry.Point3d -- start point of the trunk
    base_plane    : Rhino.Geometry.Plane   -- plane whose YAxis is the trunk
                     direction and ZAxis is the branching rotation axis
    length        : float -- trunk length
    angle         : float -- angle in degrees between sibling branches
    length_factor : float -- length multiplier applied at each new generation
    depth         : int   -- number of recursive branching generations
    branch_count  : int   -- number of branches spawned at each node

    Returns a list of Rhino.Geometry.Line.
    """
    if base_point is None:
        base_point = rg.Point3d(0, 0, 0)
    if base_plane is None:
        base_plane = rg.Plane.WorldXY

    lines = []

    def _grow(start, direction, branch_length, remaining_depth):
        if remaining_depth <= 0 or branch_length <= 1e-6:
            return

        end = start + direction * branch_length
        lines.append(rg.Line(start, end))

        if branch_count <= 1:
            offsets = [0.0]
        else:
            span = angle * (branch_count - 1)
            offsets = [-span / 2.0 + i * angle for i in range(branch_count)]

        for offset in offsets:
            rotated_direction = rg.Vector3d(direction)
            rotated_direction.Rotate(math.radians(offset), base_plane.ZAxis)
            _grow(end, rotated_direction, branch_length * length_factor, remaining_depth - 1)

    _grow(base_point, base_plane.YAxis, length, depth)

    return lines


def create_crochet_pseudosphere(
    rounds=4,
    first_round=12,
    increase=3,
    base_chain=4,
    stitch_width=1.0,
    stitch_height=2.0,
    iterations=150,
    seed=1,
    max_stitches=1500,
):
    """Build a crocheted hyperbolic form ("pseudosphere") as a mesh.

    The function follows the crochet pattern step by step:
      1. a small ring made of chain stitches,
      2. a first round of double crochets into the ring,
      3. more rounds, where every stitch gets `increase` new stitches.

    Each stitch is one mesh vertex. After every new round the stitches are
    relaxed like small springs: a stitch wants to keep its width and its
    height, and two stitches cannot be in the same place. Each round has more
    stitches than a flat circle has room for, so the surface has to ruffle.

    Params:
        rounds (int): Number of rounds worked into the ring. Default 4.
            Stitch count is multiplied by `increase` every round, so keep
            this low (5 rounds with increase 3 is already 972 stitches).
        first_round (int): Stitches in the first round. Default 12.
        increase (int): New stitches worked into each stitch. Default 3.
            1 gives a tube, 2 gives soft ruffles, 3 gives dense ruffles.
        base_chain (int): Chain stitches in the starting ring. Default 4.
            Only sets the size of the hole in the middle.
        stitch_width (float): Width of one stitch. Default 1.0.
        stitch_height (float): Height of one round. Default 2.0
            (a double crochet is about twice as tall as it is wide).
        iterations (int): Relaxation steps after each round. Default 150.
            More steps give a smoother result but take longer.
        seed (int): Seed for the small random offsets that let the surface
            ruffle. Same seed gives the same shape. Default 1.
        max_stitches (int): Safety limit on stitches in a single round.
            Rounds that would exceed it are skipped, so the form stops
            growing instead of freezing Rhino. Default 1500.

    Returns:
        Rhino.Geometry.Mesh: The crocheted surface. Each vertex is the top
        of one stitch, each ring of vertices is one round.
    """
    rng = random.Random(seed)

    points = []    # [x, y, z] of every stitch
    fixed = []     # True for stitches that must not move (the starting ring)
    springs = []   # (i, j, rest_length, stiffness)
    linked = set() # pairs joined by a spring, these are skipped in collision
    faces = []     # (a, b, c) vertex indices

    def add_spring(i, j, rest, stiffness):
        springs.append((i, j, rest, stiffness))
        linked.add((min(i, j), max(i, j)))

    # ------------------------------------------------------------------
    # 1 + 2. Starting ring (the joined chain). It stays fixed at the origin.
    # ------------------------------------------------------------------
    ring_radius = base_chain * stitch_width / (2.0 * math.pi)
    ring = []
    for i in range(first_round):
        angle = 2.0 * math.pi * i / first_round
        points.append([ring_radius * math.cos(angle),
                       ring_radius * math.sin(angle),
                       0.0])
        fixed.append(True)
        ring.append(i)

    # ------------------------------------------------------------------
    # Relaxation: springs keep stitch sizes, collisions keep stitches apart.
    # ------------------------------------------------------------------
    collision_distance = 0.9 * stitch_width

    def relax(steps):
        for _ in range(steps):
            # springs
            for i, j, rest, stiffness in springs:
                a = points[i]
                b = points[j]
                dx = b[0] - a[0]
                dy = b[1] - a[1]
                dz = b[2] - a[2]
                length = math.sqrt(dx * dx + dy * dy + dz * dz)
                if length < 1e-9:
                    continue
                move = stiffness * (length - rest) / length
                if fixed[i] and fixed[j]:
                    continue
                if fixed[i]:
                    b[0] -= dx * move
                    b[1] -= dy * move
                    b[2] -= dz * move
                elif fixed[j]:
                    a[0] += dx * move
                    a[1] += dy * move
                    a[2] += dz * move
                else:
                    move *= 0.5
                    a[0] += dx * move
                    a[1] += dy * move
                    a[2] += dz * move
                    b[0] -= dx * move
                    b[1] -= dy * move
                    b[2] -= dz * move

            # collisions: sort stitches into a grid, compare only neighbours
            cell = collision_distance
            grid = {}
            for index, p in enumerate(points):
                key = (int(math.floor(p[0] / cell)),
                       int(math.floor(p[1] / cell)),
                       int(math.floor(p[2] / cell)))
                grid.setdefault(key, []).append(index)

            for (cx, cy, cz), members in grid.items():
                for ox in (-1, 0, 1):
                    for oy in (-1, 0, 1):
                        for oz in (-1, 0, 1):
                            others = grid.get((cx + ox, cy + oy, cz + oz))
                            if not others:
                                continue
                            for i in members:
                                for j in others:
                                    if j <= i:
                                        continue
                                    if fixed[i] and fixed[j]:
                                        continue
                                    if (i, j) in linked:
                                        continue
                                    a = points[i]
                                    b = points[j]
                                    dx = b[0] - a[0]
                                    dy = b[1] - a[1]
                                    dz = b[2] - a[2]
                                    d2 = dx * dx + dy * dy + dz * dz
                                    if d2 >= cell * cell or d2 < 1e-12:
                                        continue
                                    dist = math.sqrt(d2)
                                    push = (cell - dist) / dist
                                    if fixed[i]:
                                        b[0] += dx * push
                                        b[1] += dy * push
                                        b[2] += dz * push
                                    elif fixed[j]:
                                        a[0] -= dx * push
                                        a[1] -= dy * push
                                        a[2] -= dz * push
                                    else:
                                        push *= 0.5
                                        a[0] -= dx * push
                                        a[1] -= dy * push
                                        a[2] -= dz * push
                                        b[0] += dx * push
                                        b[1] += dy * push
                                        b[2] += dz * push

    # ------------------------------------------------------------------
    # 3 + 4. Work the rounds. Round 1 puts one stitch on each ring position,
    # every later round puts `increase` stitches into each stitch.
    # ------------------------------------------------------------------
    grow_from = {}  # stitch index -> index of the stitch it was worked into

    for round_index in range(rounds):
        per_stitch = 1 if round_index == 0 else increase
        if len(ring) * per_stitch > max_stitches:
            break  # next round would be too big, stop at the last one that fits
        new_ring = []
        children_of = []

        for parent in ring:
            p = points[parent]

            # growth direction: continue the line from grandparent to parent
            if parent in grow_from:
                g = points[grow_from[parent]]
                direction = [p[0] - g[0], p[1] - g[1], p[2] - g[2]]
            else:
                direction = [p[0], p[1], 0.0]
            size = math.sqrt(sum(c * c for c in direction)) or 1.0
            direction = [c / size for c in direction]

            children = []
            for _ in range(per_stitch):
                jitter = 0.3 * stitch_width
                points.append([
                    p[0] + direction[0] * stitch_height + rng.uniform(-jitter, jitter),
                    p[1] + direction[1] * stitch_height + rng.uniform(-jitter, jitter),
                    p[2] + direction[2] * stitch_height + rng.uniform(-jitter, jitter),
                ])
                fixed.append(False)
                child = len(points) - 1
                grow_from[child] = parent
                children.append(child)
                new_ring.append(child)
                # the post of the stitch
                add_spring(parent, child, stitch_height, 1.0)
            children_of.append(children)

        count = len(new_ring)
        for k in range(count):
            # top of the round: every stitch is one stitch_width wide
            add_spring(new_ring[k], new_ring[(k + 1) % count], stitch_width, 1.0)
            # weak spring to the stitch after next, keeps the round smooth
            if count > 4:
                add_spring(new_ring[k], new_ring[(k + 2) % count],
                           2.0 * stitch_width, 0.15)

        # faces between the old round and the new round
        parents = len(ring)
        for j in range(parents):
            children = children_of[j]
            next_parent = ring[(j + 1) % parents]
            next_child = children_of[(j + 1) % parents][0]
            for k in range(len(children) - 1):
                faces.append((ring[j], children[k], children[k + 1]))
            faces.append((ring[j], children[-1], next_child))
            faces.append((ring[j], next_child, next_parent))

        ring = new_ring
        relax(iterations)

    # ------------------------------------------------------------------
    # Build the Rhino mesh
    # ------------------------------------------------------------------
    mesh = rg.Mesh()
    for p in points:
        mesh.Vertices.Add(p[0], p[1], p[2])
    for a, b, c in faces:
        mesh.Faces.AddFace(a, b, c)
    mesh.Normals.ComputeNormals()
    mesh.Compact()
    return mesh


# ======================================================================
# Tangent sphere growth
# ======================================================================


def random_unit_vector():
    """Return a random direction on the unit sphere."""
    z = random.uniform(-1.0, 1.0)
    t = random.uniform(0.0, 2.0 * math.pi)
    r = math.sqrt(1.0 - z * z)
    return rg.Vector3d(r * math.cos(t), r * math.sin(t), z)


def rotate_vector(v, axis, angle_rad):
    """Rotate vector v around axis by angle (radians).

    Params:
        v (Rhino.Geometry.Vector3d): Vector to rotate. It is not changed.
        axis (Rhino.Geometry.Vector3d): Rotation axis.
        angle_rad (float): Rotation angle in radians.

    Returns:
        Rhino.Geometry.Vector3d: The rotated copy of v.
    """
    # 1.1 -- copy the input vector and the axis
    vv = rg.Vector3d(v)
    ax = rg.Vector3d(axis)

    # 1.2 -- the axis must be unit length
    ax.Unitize()

    # 1.3 -- build a Rhino rotation transform around the world origin
    xform = rg.Transform.Rotation(
        angle_rad,
        ax,
        rg.Point3d.Origin,
    )

    # 1.4 -- apply the transform to the vector (in place)
    vv.Transform(xform)

    return vv


def random_deflect(dir_vec, angle_max):
    """Deflect a direction vector by a random small rotation.

    Idea:
      - build a plane perpendicular to the direction,
      - pick a random axis in that plane,
      - rotate by a random angle up to angle_max.

    Params:
        dir_vec (Rhino.Geometry.Vector3d): Direction to deflect.
        angle_max (float): Largest deflection angle in radians.

    Returns:
        Rhino.Geometry.Vector3d: The deflected direction.
    """
    # 1.5 -- copy and unitize the incoming direction
    d = rg.Vector3d(dir_vec)
    d.Unitize()

    # choose a helper vector that is not (nearly) parallel to d
    helper = rg.Vector3d(0, 0, 1)
    if abs(rg.Vector3d.Multiply(d, helper)) > 0.95:
        helper = rg.Vector3d(0, 1, 0)

    # 1.6 -- build a perpendicular frame U, V around d
    U = rg.Vector3d.CrossProduct(d, helper)
    U.Unitize()
    V = rg.Vector3d.CrossProduct(d, U)
    V.Unitize()

    # 1.7 -- pick a random axis in the perpendicular plane
    phi = random.uniform(0.0, 2.0 * math.pi)
    axis = U * math.cos(phi) + V * math.sin(phi)

    # 1.8 -- rotate by a random angle up to angle_max
    ang = random.uniform(0.0, angle_max)
    return rotate_vector(d, axis, ang)


def cell_key(pt, cs):
    """Map a 3D point to a grid cell index (ix, iy, iz) for cell size cs."""
    return (
        int(math.floor(pt.X / cs)),
        int(math.floor(pt.Y / cs)),
        int(math.floor(pt.Z / cs)),
    )


def neighbor_keys(k):
    """Yield the 27 cell keys around and including cell k (3x3x3)."""
    x, y, z = k
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                yield (x + dx, y + dy, z + dz)


def can_place_tangent(center, r_child, grid, cs, eps=1e-6):
    """Check whether a sphere can be placed without overlapping others.

    Touching is allowed, overlapping is not. Two spheres overlap when
        distance < r_child + r_existing - eps

    Params:
        center (Rhino.Geometry.Point3d): Center of the new sphere.
        r_child (float): Radius of the new sphere.
        grid (dict): Spatial hash, cell key -> list of (center, radius).
        cs (float): Cell size of the grid.
        eps (float): Tolerance so touching spheres count as free. Default 1e-6.

    Returns:
        bool: True if the sphere fits.
    """
    k = cell_key(center, cs)

    # 2.2 -- only check spheres in nearby grid cells
    for nk in neighbor_keys(k):
        if nk not in grid:
            continue

        for (c2, r2) in grid[nk]:
            # 2.1 -- overlap rule
            if center.DistanceTo(c2) < (r_child + r2 - eps):
                return False

    return True


def add_to_grid(center, radius, grid, cs):
    """Store (center, radius) in its grid cell for fast lookup later."""
    key = cell_key(center, cs)
    # 2.3 -- store center and radius
    grid.setdefault(key, []).append((center, radius))


def grow_tangent_spheres(
    seed_pt=None,
    seed_radius=5.0,
    iterations=30,
    radius_decay=0.92,
    branch_chance=0.2,
    angle_max=0.8,
    min_radius=0.5,
    seed_dir=None,
    seed=None,
):
    """Grow a branching chain of touching spheres from a seed sphere.

    Every generation, each tip places one child sphere (sometimes two) that
    touches its parent. The child is a bit smaller and points in a slightly
    deflected direction. Children that would overlap an existing sphere are
    retried in another direction; growth stops when nothing fits anymore.

    Params:
        seed_pt (Rhino.Geometry.Point3d): Start point. Default world origin.
        seed_radius (float): Radius of the first sphere. Default 5.0.
        iterations (int): Maximum number of generations. Default 30.
        radius_decay (float): Shrink factor per generation. Default 0.92.
        branch_chance (float): Chance (0-1) that a tip gets a second child.
            Default 0.2.
        angle_max (float): Largest deflection per generation, in radians.
            Default 0.8. Below about 0.6 a second child never fits beside
            its sibling, so the growth does not branch.
        min_radius (float): Stop growing a branch when spheres get smaller
            than this. Default 0.5.
        seed_dir (Rhino.Geometry.Vector3d): Initial direction. None picks a
            random one. Default None.
        seed (int): Random seed; the same seed gives the same result.
            None gives a new result every time. Default None.

    Returns:
        tuple: (spheres, lines, tip_points)
            spheres    -- list of Rhino.Geometry.Sphere
            lines      -- list of Rhino.Geometry.Line, parent to child
            tip_points -- list of Rhino.Geometry.Point3d, the last tips
    """
    if seed_pt is None:
        seed_pt = rg.Point3d(0, 0, 0)
    if seed is not None:
        random.seed(seed)

    # STEP 3 -- initial direction: use seed_dir if given, otherwise random
    if seed_dir:
        # 3.1 -- copy and unitize seed_dir
        d0 = rg.Vector3d(seed_dir)
        d0.Unitize()
    else:
        d0 = random_unit_vector()

    spheres, lines = [], []

    # 4.1 -- cell size for the spatial hash. Two spheres can only collide
    # when their centers are closer than the sum of their radii, which is
    # at most 2 * seed_radius. With cells at least that big, checking the
    # 3x3x3 neighbouring cells is enough to find every possible collision.
    cell_size = max(2.0 * seed_radius, 2.0 * min_radius)

    grid = {}

    # 4.2 -- create the seed sphere and store it in the grid
    spheres.append(rg.Sphere(seed_pt, seed_radius))
    add_to_grid(seed_pt, seed_radius, grid, cell_size)

    # 4.3 -- tips are the active growth states: (point, direction, radius)
    tips = [(seed_pt, d0, seed_radius)]

    for i in range(iterations):

        new_tips = []

        # 4.4 -- grow from each active tip
        for (pt, d, r_parent) in tips:

            # child radius shrinks
            r_child = r_parent * radius_decay
            if r_child < min_radius:
                continue

            # 4.5 -- branching: usually 1 child, sometimes 2
            n_children = 1 + (1 if random.random() < branch_chance else 0)

            for c in range(n_children):

                # 4.6 -- try up to 20 directions to find a free placement
                for t in range(20):

                    # new direction = deflected parent direction
                    d_child = random_deflect(d, angle_max)
                    d_child.Unitize()

                    # 4.7 -- tangency rule:
                    # distance between centers = r_parent + r_child
                    step = r_parent + r_child
                    new_pt = pt + d_child * step

                    # 4.8 -- accept only if nothing overlaps
                    if can_place_tangent(new_pt, r_child, grid, cell_size, eps=1e-4):

                        spheres.append(rg.Sphere(new_pt, r_child))
                        add_to_grid(new_pt, r_child, grid, cell_size)

                        # connection line from parent to child
                        lines.append(rg.Line(pt, new_pt))

                        # the child becomes a new tip
                        new_tips.append((new_pt, d_child, r_child))
                        break  # placed, stop trying

        # 4.9 -- stop early if nothing new could be placed
        if not new_tips:
            break

        tips = new_tips

    # STEP 5 -- output only the tip points
    tip_points = [pt for (pt, d, r) in tips]

    return spheres, lines, tip_points

import math
import random


# ======================================================================
# PARTE 1 -- Un fiore: punti (stitches), molle, relaxation
# ======================================================================
# Stessa idea dell'esempio: ogni giro ha `increase` volte i punti del giro
# precedente. Non c'e' spazio su un disco piatto, quindi la superficie si
# increspa. Qui pero' NON costruiamo una mesh: i punti vengono poi
# attraversati da un unico filo con spessore (vedi parte 2).


def neighbour_keys(k):
    """Le 27 celle della griglia attorno alla cella k (inclusa)."""
    x, y, z = k
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                yield (x + dx, y + dy, z + dz)


def nudge(a, b, d, f, fixed_a, fixed_b):
    """Sposta due punti lungo il vettore d = b - a.

    f > 0: i punti si avvicinano (molla troppo lunga).
    f < 0: i punti si allontanano (troppo vicini).
    Un punto fisso non si muove: l'altro fa tutto il movimento.
    """
    if fixed_a and fixed_b:
        return
    share = 1.0 if (fixed_a or fixed_b) else 0.5
    if not fixed_a:
        a[0] += d[0] * f * share
        a[1] += d[1] * f * share
        a[2] += d[2] * f * share
    if not fixed_b:
        b[0] -= d[0] * f * share
        b[1] -= d[1] * f * share
        b[2] -= d[2] * f * share


def relax(pts, fixed, springs, linked, steps, min_dist,
          external_points=None):
    """Rilassa i punti: le molle mantengono le misure, le collisioni
    impediscono che due punti stiano nello stesso posto.

    Params:
        pts (list): lista di [x, y, z], viene modificata.
        fixed (list): True per i punti che non si muovono.
        springs (list): (i, j, lunghezza_a_riposo, rigidita').
        linked (set): coppie (i, j) gia' unite da una molla.
        steps (int): numero di iterazioni.
        min_dist (float): distanza minima tra due punti.
        external_points (list): punti fissi di altri fiori da evitare.
    """
    external_grid = {}
    if external_points:
        for point in external_points:
            key = (int(math.floor(point[0] / min_dist)),
                   int(math.floor(point[1] / min_dist)),
                   int(math.floor(point[2] / min_dist)))
            external_grid.setdefault(key, []).append(point)

    for _ in range(steps):

        # molle
        for (i, j, rest, k) in springs:
            a = pts[i]
            b = pts[j]
            d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]]
            length = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2)
            if length < 1e-9:
                continue
            nudge(a, b, d, k * (length - rest) / length, fixed[i], fixed[j])

        # collisioni: griglia spaziale, si confrontano solo i vicini
        grid = {}
        for idx, p in enumerate(pts):
            key = (int(math.floor(p[0] / min_dist)),
                   int(math.floor(p[1] / min_dist)),
                   int(math.floor(p[2] / min_dist)))
            grid.setdefault(key, []).append(idx)

        for key, members in grid.items():
            for nk in neighbour_keys(key):
                others = grid.get(nk)
                if not others:
                    continue
                for i in members:
                    for j in others:
                        if j <= i or (i, j) in linked:
                            continue
                        a = pts[i]
                        b = pts[j]
                        d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]]
                        d2 = d[0] ** 2 + d[1] ** 2 + d[2] ** 2
                        if d2 >= min_dist * min_dist or d2 < 1e-12:
                            continue
                        dist = math.sqrt(d2)
                        nudge(a, b, d, -(min_dist - dist) / dist,
                              fixed[i], fixed[j])

        # Repel movable points from stitch points in already placed flowers.
        for i, point in enumerate(pts):
            if fixed[i]:
                continue
            key = (int(math.floor(point[0] / min_dist)),
                   int(math.floor(point[1] / min_dist)),
                   int(math.floor(point[2] / min_dist)))
            for nk in neighbour_keys(key):
                for other in external_grid.get(nk, ()):
                    dx = point[0] - other[0]
                    dy = point[1] - other[1]
                    dz = point[2] - other[2]
                    d2 = dx * dx + dy * dy + dz * dz
                    if d2 >= min_dist * min_dist or d2 < 1e-12:
                        continue
                    distance = math.sqrt(d2)
                    push = (min_dist - distance) / distance
                    point[0] += dx * push
                    point[1] += dy * push
                    point[2] += dz * push


def grow_flower_points(rounds, first_round, increase, stitch_width,
                       stitch_height, iterations, rng, max_stitches=400):
    """Fa crescere i punti di un fiore, giro dopo giro.

    Params:
        rounds (int): numero di giri.
        first_round (int): punti dell'anello iniziale (fisso).
        increase (int): punti nuovi per ogni punto del giro prima.
        stitch_width (float): larghezza di un punto.
        stitch_height (float): altezza di un giro.
        iterations (int): passi di relaxation dopo ogni giro.
        rng (random.Random): generatore casuale (per i piccoli offset).
        max_stitches (int): limite di sicurezza per giro.

    Returns:
        list: [[x, y, z], ...] in ordine di lavorazione (anello, poi giro 1,
        poi giro 2, ...). L'ordine serve per far passare il filo.
    """
    pts = []
    fixed = []
    springs = []
    linked = set()
    parent_of = {}

    def add_spring(i, j, rest, stiffness):
        springs.append((i, j, rest, stiffness))
        linked.add((min(i, j), max(i, j)))

    # anello iniziale, fisso, con raggio tale che i punti distino stitch_width
    ring_radius = first_round * stitch_width / (2.0 * math.pi)
    ring = []
    for i in range(first_round):
        ang = 2.0 * math.pi * i / first_round
        pts.append([ring_radius * math.cos(ang),
                    ring_radius * math.sin(ang),
                    0.0])
        fixed.append(True)
        ring.append(i)

    for _ in range(rounds):
        if len(ring) * increase > max_stitches:
            break
        new_ring = []

        for parent in ring:
            p = pts[parent]

            # direzione di crescita: continua la linea nonno -> genitore
            if parent in parent_of:
                g = pts[parent_of[parent]]
                direction = [p[0] - g[0], p[1] - g[1], p[2] - g[2]]
            else:
                direction = [p[0], p[1], 0.0]
            size = math.sqrt(sum(c * c for c in direction)) or 1.0
            direction = [c / size for c in direction]

            for _k in range(increase):
                jitter = 0.3 * stitch_width
                pts.append([p[c] + direction[c] * stitch_height
                            + rng.uniform(-jitter, jitter)
                            for c in range(3)])
                fixed.append(False)
                child = len(pts) - 1
                parent_of[child] = parent
                new_ring.append(child)
                add_spring(parent, child, stitch_height, 1.0)

        count = len(new_ring)
        for k in range(count):
            # larghezza del punto
            add_spring(new_ring[k], new_ring[(k + 1) % count],
                       stitch_width, 1.0)
            # molla debole al punto dopo il prossimo: tiene liscio il giro
            if count > 4:
                add_spring(new_ring[k], new_ring[(k + 2) % count],
                           2.0 * stitch_width, 0.15)

        ring = new_ring
        relax(pts, fixed, springs, linked, iterations, 0.9 * stitch_width)

    return pts


# ======================================================================
# PARTE 2 -- Il filo con spessore
# ======================================================================


def make_thread_curve(pts):
    """Un'unica curva liscia che passa per tutti i punti, in ordine.

    Nel crochet in tondo i giri sono una spirale continua: un solo filo.
    """
    points = [rg.Point3d(p[0], p[1], p[2]) for p in pts]
    return rg.Curve.CreateInterpolatedCurve(points, 3)


def make_tube(curve, radius, tol=0.01):
    """Trasforma una curva in un tubo (Brep) con raggio `radius`.

    Returns:
        list: lista di Brep (vuota se Rhino non riesce a fare il tubo;
        in quel caso prova a ridurre il raggio).
    """
    cap = getattr(rg.PipeCapMode, "Round")
    breps = rg.Brep.CreatePipe(curve, radius, False, cap, True, tol, tol)
    return list(breps) if breps else []


def breps_to_colored_mesh(breps, color):
    """Unisce dei Brep in una sola mesh e le da' un colore uniforme."""
    mesh = breps_to_mesh(breps)
    mesh.VertexColors.CreateMonotoneMesh(color)
    return mesh


def breps_to_mesh(breps):
    """Unisce dei Brep in una sola mesh senza impostare un colore."""
    mesh = rg.Mesh()
    params = rg.MeshingParameters.Smooth
    for b in breps:
        parts = rg.Mesh.CreateFromBrep(b, params)
        if parts:
            for m in parts:
                mesh.Append(m)
    mesh.Normals.ComputeNormals()
    return mesh


def _make_flower_thread_curve(points, loop_width, loop_height):
    """Create the yarn path through the raised loops of a flower."""
    loop_samples = 8
    path_points = []
    vertical = rg.Vector3d.ZAxis

    for index, point in enumerate(points):
        previous = points[max(0, index - 1)]
        following = points[min(len(points) - 1, index + 1)]
        tangent = rg.Vector3d(
            following[0] - previous[0],
            following[1] - previous[1],
            0.0,
        )
        if not tangent.Unitize():
            tangent = rg.Vector3d.XAxis

        center = rg.Point3d(point[0], point[1], point[2])
        for sample in range(loop_samples):
            angle = 2.0 * math.pi * sample / loop_samples
            loop_point = (
                center
                + tangent * (loop_width * math.cos(angle))
                + vertical * (loop_height * math.sin(angle))
            )
            path_points.append(loop_point)

    return rg.Curve.CreateInterpolatedCurve(path_points, 3)


def make_crochet_flower(
    rounds=2,
    first_round=8,
    increase=3,
    stitch_width=1.0,
    stitch_height=2.0,
    iterations=30,
    thread_radius=0.12,
    loop_width=None,
    loop_height=None,
    seed=1,
    max_stitches=400,
    base_point=None,
    angle_x_deg=0.0,
    angle_y_deg=0.0,
    stitch_points=None,
) -> rg.Mesh:
    """Build one crocheted flower as a Rhino mesh.

    Unlike make_bouquet, this function builds one flower only, so each
    Grasshopper component can control its own parameters. The thread passes
    through a series of raised loops around the stitch points.

    Params:
        rounds (int): Number of growth rounds. Default 2.
        first_round (int): Stitches in the starting ring. Default 8.
        increase (int): New stitches per existing stitch and round. Default 3.
        stitch_width (float): Spacing between stitches. Default 1.0.
        stitch_height (float): Growth height per round. Default 2.0.
        iterations (int): Relaxation steps after each round. Default 30.
        thread_radius (float): Radius of the yarn tube. Default 0.12.
        loop_width (float): Half-width of each yarn loop. Defaults to 0.35
            times stitch_width.
        loop_height (float): Half-height of each yarn loop. Defaults to 0.65
            times stitch_width.
        seed (int): Same seed gives the same flower. Default 1.
        max_stitches (int): Maximum stitches in one round. Default 400.
        base_point (Rhino.Geometry.Point3d): Position of the flower.
            Defaults to the world origin.
        angle_x_deg (float): Rotation around the world X axis, in degrees.
            Default 0.0.
        angle_y_deg (float): Rotation around the world Y axis, in degrees.
            Default 0.0.
        stitch_points (list): Optional precomputed [x, y, z] points in
            crochet order and local coordinates. When supplied, these are
            used instead of growing new points.

    Returns:
        Rhino.Geometry.Mesh: An uncolored mesh representing the flower's yarn.
    """
    if stitch_points is None:
        rng = random.Random(seed)
        points = grow_flower_points(
            rounds,
            first_round,
            increase,
            stitch_width,
            stitch_height,
            iterations,
            rng,
            max_stitches,
        )
    else:
        points = [list(point) for point in stitch_points]
        if any(len(point) != 3 for point in points):
            raise ValueError("Each stitch point must have three coordinates.")
    if len(points) < 2:
        raise ValueError("The flower needs at least two stitch points.")

    loop_width = loop_width if loop_width is not None else 0.35 * stitch_width
    loop_height = loop_height if loop_height is not None else 0.65 * stitch_width
    curve = _make_flower_thread_curve(points, loop_width, loop_height)
    if curve is None:
        raise RuntimeError("Rhino could not create the flower's thread curve.")

    breps = make_tube(curve, thread_radius)
    if not breps:
        raise RuntimeError("Rhino could not create a tube for the flower thread.")

    mesh = breps_to_mesh(breps)

    if base_point is None:
        base_point = rg.Point3d.Origin
    if angle_x_deg is None:
        angle_x_deg = 0.0
    if angle_y_deg is None:
        angle_y_deg = 0.0

    rotation_x = rg.Transform.Rotation(
        math.radians(angle_x_deg),
        rg.Vector3d.XAxis,
        rg.Point3d.Origin,
    )
    rotation_y = rg.Transform.Rotation(
        math.radians(angle_y_deg),
        rg.Vector3d.YAxis,
        rg.Point3d.Origin,
    )
    translation = rg.Transform.Translation(
        rg.Vector3d(base_point.X, base_point.Y, base_point.Z)
    )

    for transform in (rotation_x, rotation_y, translation):
        if not mesh.Transform(transform):
            raise RuntimeError("Rhino could not position or rotate the flower mesh.")

    return mesh


# ======================================================================
# PARTE 3 -- Controllo delle intersezioni (griglia spaziale)
# ======================================================================
# Idea: la curva del filo viene campionata senza creare una mesh a ogni
# tentativo. Due fili sono considerati troppo vicini se due campioni distano
# meno di 2 * raggio_filo + gioco. La mesh si crea solo dopo il posizionamento.
# Per non confrontare tutti con tutti, i punti stanno in una griglia
# (come nel tuo codice delle sfere tangenti): si controllano solo le
# 27 celle vicine.


def sample_curve(curve, spacing):
    """Punti equidistanti (circa `spacing`) lungo una curva."""
    params = curve.DivideByLength(spacing, True)
    if not params:
        return [curve.PointAtStart, curve.PointAtEnd]
    return [curve.PointAt(t) for t in params]


def cell_of(pt, cs):
    return (int(math.floor(pt.X / cs)),
            int(math.floor(pt.Y / cs)),
            int(math.floor(pt.Z / cs)))


def collides(points, kind, grid, cs, min_dist):
    """True se uno dei punti e' troppo vicino a punti gia' nella griglia.

    `kind` e' "thread" (filo del fiore) o "stem" (gambo). Due gambi non si
    controllano tra loro: si incontrano per forza nel punto del mazzo.
    """
    for p in points:
        for nk in neighbour_keys(cell_of(p, cs)):
            if nk not in grid:
                continue
            for (q, q_kind) in grid[nk]:
                if kind == "stem" and q_kind == "stem":
                    continue
                if p.DistanceTo(q) < min_dist:
                    return True
    return False


def add_to_grid(points, kind, grid, cs):
    for p in points:
        grid.setdefault(cell_of(p, cs), []).append((p, kind))


# ======================================================================
# PARTE 4 -- Il bouquet
# ======================================================================


def make_bouquet(
    n_flowers=5,
    rounds=3,
    first_round=8,
    increase=3,
    stitch_width=1.0,
    iterations=60,
    thread_radius=0.15,
    stem_radius=None,
    clearance=0.3,
    tilt_deg=55.0,
    h_start=8.0,
    h_step=1.0,
    h_max=200.0,
    palette=None,
    seed=1,
    base_point=None,
    include_stems=True,
) -> list[rg.Mesh]:
    """Build a bouquet of crocheted flowers made from thick thread.

    The first flower is central. Other flowers use the same stitch parameters,
    are placed in fixed radial directions, and move outward until they fit
    below the central flower's height. If needed, their round count is reduced.
    Bouquet loops are smaller relative to stitch spacing than standalone
    crochet flowers.

    Params:
        n_flowers (int): Number of flowers. Default 5.
        rounds, first_round, increase, stitch_width, iterations:
            Parameters for an individual flower (see grow_flower_points).
            Outer flowers may use fewer rounds, but never fewer than two.
            Each final flower mesh is built by make_crochet_flower.
        thread_radius (float): Thread radius. Default 0.15.
        stem_radius (float): Stem radius. Defaults to thread_radius.
        clearance (float): Minimum clearance between different flowers.
        tilt_deg (float): Tilt of the outer flowers from vertical, in
            degrees. Larger values spread the bouquet further.
        h_start (float): Initial distance of a flower from the origin and
            height of the central flower.
        h_step (float): Distance added after each placement attempt.
        h_max (float): Safety limit, further capped so an outer flower's
            center does not rise above the central flower.
        palette (list): One System.Drawing.Color per flower.
        seed (int): Same seed gives the same result.
        base_point (Rhino.Geometry.Point3d): Point where the flower stems
            start. Defaults to the world origin.
        include_stems (bool): Include the connecting stems in the output.
            Defaults to True.

    Returns:
        list[Rhino.Geometry.Mesh]: One colored mesh per flower.
    """
    if rounds < 2:
        raise ValueError("A bouquet needs at least two rounds per flower.")
    if h_step <= 0.0:
        raise ValueError("h_step must be greater than zero.")
    if stem_radius is None:
        stem_radius = thread_radius

    rng = random.Random(seed)

    if palette is None:
        palette = [
            sd.Color.FromArgb(235, 100, 150),   # rosa
            sd.Color.FromArgb(240, 150, 40),    # arancio
            sd.Color.FromArgb(245, 210, 60),    # giallo
            sd.Color.FromArgb(140, 90, 200),    # viola
            sd.Color.FromArgb(70, 130, 210),    # azzurro
        ]

    min_dist = 2.0 * thread_radius + clearance
    cs = min_dist                       # dimensione cella = distanza minima
    sample_spacing = 0.5 * min_dist     # campionamento fitto del filo
    loop_width = 0.25 * stitch_width
    loop_height = 0.45 * stitch_width
    max_stitches = 400

    # 1 -- piazza i fiori uno alla volta
    grid = {}
    if base_point is None:
        base_point = rg.Point3d.Origin
    gather = rg.Point3d(base_point)
    placed_meshes = []
    stems = []
    placed_stitch_points = []
    central_height = h_start

    def relaxation_structure(round_count):
        fixed = [True] * first_round
        springs = []
        linked = set()

        def add_spring(i, j, rest, stiffness):
            springs.append((i, j, rest, stiffness))
            linked.add((min(i, j), max(i, j)))

        ring = list(range(first_round))
        next_index = first_round
        for _ in range(round_count):
            new_ring = []
            for parent in ring:
                children = list(range(next_index, next_index + increase))
                next_index += increase
                fixed.extend([False] * increase)
                for child in children:
                    add_spring(parent, child, 2.0 * stitch_width, 1.0)
                new_ring.extend(children)

            for k in range(len(new_ring)):
                add_spring(new_ring[k], new_ring[(k + 1) % len(new_ring)],
                           stitch_width, 1.0)
                if len(new_ring) > 4:
                    add_spring(new_ring[k],
                               new_ring[(k + 2) % len(new_ring)],
                               2.0 * stitch_width, 0.15)
            ring = new_ring

        return fixed, springs, linked

    def realized_round_count(requested_rounds):
        ring_count = first_round
        realized = 0
        for _ in range(requested_rounds):
            if ring_count * increase > max_stitches:
                break
            ring_count *= increase
            realized += 1
        return realized

    for i in range(n_flowers):
        # Direzioni radiali equispaziate e ripetibili.
        if i == 0:
            tilt = 0.0
            azimuth = 0.0
        else:
            tilt = math.radians(tilt_deg)
            azimuth = 2.0 * math.pi * (i - 1) / (n_flowers - 1)
        u = rg.Vector3d(math.sin(tilt) * math.cos(azimuth),
                        math.sin(tilt) * math.sin(azimuth),
                        math.cos(tilt))

        round_counts = [rounds] if i == 0 else range(rounds, 1, -1)
        accepted = None

        for round_count in round_counts:
            base_local_points = grow_flower_points(
                round_count, first_round, increase, stitch_width,
                2.0 * stitch_width, iterations, rng, max_stitches)
            fixed, springs, linked = relaxation_structure(
                realized_round_count(round_count))

            if i == 0:
                max_h = h_start
            elif u.Z > 1e-9:
                max_h = min(h_max, central_height / u.Z)
            else:
                max_h = h_max

            h = h_start
            while h <= max_h + 1e-9:
                center = gather + u * h
                plane = rg.Plane(center, u)
                xform = rg.Transform.PlaneToPlane(rg.Plane.WorldXY, plane)

                local_points = [list(point) for point in base_local_points]
                local_external_points = []
                for point in placed_stitch_points:
                    relative = rg.Vector3d(
                        point[0] - center.X,
                        point[1] - center.Y,
                        point[2] - center.Z,
                    )
                    local_external_points.append([
                        rg.Vector3d.Multiply(relative, plane.XAxis),
                        rg.Vector3d.Multiply(relative, plane.YAxis),
                        rg.Vector3d.Multiply(relative, plane.ZAxis),
                    ])

                if i > 0:
                    relax(local_points, fixed, springs, linked, iterations,
                          0.9 * stitch_width, local_external_points)

                world_points = []
                for point in local_points:
                    world_point = rg.Point3d(point[0], point[1], point[2])
                    world_point.Transform(xform)
                    world_points.append(
                        [world_point.X, world_point.Y, world_point.Z])

                thread_curve = _make_flower_thread_curve(
                    local_points, loop_width, loop_height)
                if thread_curve is None:
                    raise RuntimeError(
                        "Rhino could not create the flower's thread curve.")
                if not thread_curve.Transform(xform):
                    raise RuntimeError(
                        "Rhino could not position or rotate the flower's thread.")
                thread_pts = sample_curve(thread_curve, sample_spacing)

                stem_line = rg.Line(gather, center)
                stem_pts = sample_curve(rg.LineCurve(stem_line),
                                        sample_spacing)

                free = (not collides(thread_pts, "thread", grid, cs, min_dist)
                        and not collides(stem_pts, "stem", grid, cs, min_dist))
                if free:
                    accepted = (local_points, xform, stem_line, thread_pts,
                                stem_pts, world_points)
                    break

                if h >= max_h - 1e-9:
                    break
                h = min(h + h_step, max_h)

            if accepted is not None:
                break

        if accepted is None:
            raise RuntimeError(
                "Could not place flower {0} without intersections while "
                "keeping at least two rounds below the central flower."
                .format(i))

        (local_points, xform, stem_line, thread_pts, stem_pts,
         world_points) = accepted
        flower_mesh = make_crochet_flower(
            rounds=round_count,
            first_round=first_round,
            increase=increase,
            stitch_width=stitch_width,
            stitch_height=2.0 * stitch_width,
            iterations=iterations,
            thread_radius=thread_radius,
            loop_width=loop_width,
            loop_height=loop_height,
            seed=seed,
            max_stitches=max_stitches,
            stitch_points=local_points,
        )
        if not flower_mesh.Transform(xform):
            raise RuntimeError(
                "Rhino could not position or rotate a bouquet flower.")
        if flower_mesh.Vertices.Count == 0:
            raise RuntimeError("Rhino could not create the bouquet flower mesh.")

        add_to_grid(thread_pts, "thread", grid, cs)
        add_to_grid(stem_pts, "stem", grid, cs)
        placed_meshes.append(flower_mesh)
        stems.append(stem_line)
        placed_stitch_points.extend(world_points)

    # 3 -- aggiungi i gambi e assegna il colore uniforme a ogni fiore.
    meshes = []
    for i in range(n_flowers):
        color = palette[i % len(palette)]
        mesh = placed_meshes[i]
        if include_stems:
            stem_mesh = breps_to_mesh(
                make_tube(rg.LineCurve(stems[i]), stem_radius))
            mesh.Append(stem_mesh)
        mesh.Normals.ComputeNormals()
        mesh.Compact()
        mesh.VertexColors.CreateMonotoneMesh(color)
        meshes.append(mesh)

    return meshes


# ======================================================================
# USO IN GRASSHOPPER
# ======================================================================
if __name__ == "__main__":
    bouquet = make_bouquet(
        n_flowers=5,
        rounds=3,
        first_round=8,
        increase=3,
        iterations=60,
        tilt_deg=55.0,
        seed=1,
    )


    import math
import random

import Rhino.Geometry as rg


# Parametri iniziali del pavimento. La dimensione delle tessere e' fissa.
GRID_NX = 10
GRID_NY = 10
TILE_SIZE = 5.0
FLOOR_SEED = 1


# ======================================================================
# PARTE 1 -- La libreria di tessere (tile)
# ======================================================================
# Ogni tessera vive in un quadrato di lato 1, da (0,0) a (1,1).
# Una tessera e' una funzione che restituisce una lista di curve.
# Per fare un'altra tessera basta scrivere un'altra funzione.


def _tile_point(x, y):
    return rg.Point3d(x, y, 0)


def _tile_loop(segments):
    loop = rg.PolyCurve()
    for segment in segments:
        loop.Append(segment)
    return loop


def _tile_line(start, end):
    return rg.LineCurve(start, end)


def _tile_arc(start, middle, end):
    return rg.ArcCurve(rg.Arc(start, middle, end))


def _tile_rectangle(x0, y0, x1, y1):
    p00 = _tile_point(x0, y0)
    p10 = _tile_point(x1, y0)
    p11 = _tile_point(x1, y1)
    p01 = _tile_point(x0, y1)
    return _tile_loop([
        _tile_line(p00, p10),
        _tile_line(p10, p11),
        _tile_line(p11, p01),
        _tile_line(p01, p00),
    ])


def _tile_semicircle(side, radius=1.0 / 6.0):
    if side == "bottom":
        start = _tile_point(0.5 - radius, 0)
        middle = _tile_point(0.5, radius)
        end = _tile_point(0.5 + radius, 0)
    elif side == "right":
        start = _tile_point(1, 0.5 - radius)
        middle = _tile_point(1 - radius, 0.5)
        end = _tile_point(1, 0.5 + radius)
    elif side == "top":
        start = _tile_point(0.5 - radius, 1)
        middle = _tile_point(0.5, 1 - radius)
        end = _tile_point(0.5 + radius, 1)
    else:
        start = _tile_point(0, 0.5 - radius)
        middle = _tile_point(radius, 0.5)
        end = _tile_point(0, 0.5 + radius)
    arc = _tile_arc(start, middle, end)
    loop = _tile_loop([arc, _tile_line(end, start)])
    return arc, loop


def _tile_quarter_circle(corner, radius=1.0 / 3.0):
    diagonal = radius / math.sqrt(2.0)
    if corner == "bottom_left":
        center = _tile_point(0, 0)
        start = _tile_point(radius, 0)
        middle = _tile_point(diagonal, diagonal)
        end = _tile_point(0, radius)
    elif corner == "bottom_right":
        center = _tile_point(1, 0)
        start = _tile_point(1 - radius, 0)
        middle = _tile_point(1 - diagonal, diagonal)
        end = _tile_point(1, radius)
    elif corner == "top_right":
        center = _tile_point(1, 1)
        start = _tile_point(1, 1 - radius)
        middle = _tile_point(1 - diagonal, 1 - diagonal)
        end = _tile_point(1 - radius, 1)
    else:
        center = _tile_point(0, 1)
        start = _tile_point(radius, 1)
        middle = _tile_point(diagonal, 1 - diagonal)
        end = _tile_point(0, 1 - radius)
    arc = _tile_arc(start, middle, end)
    loop = _tile_loop([
        arc,
        _tile_line(end, center),
        _tile_line(center, start),
    ])
    return arc, loop


def _tile_definition(tile_type):
    if tile_type == 0:
        lobes = [_tile_semicircle(side) for side in ("bottom", "right", "top")]
        bottom_arc, right_arc, top_arc = [item[0] for item in lobes]
        background = _tile_loop([
            _tile_line(_tile_point(0, 0), _tile_point(1.0 / 3.0, 0)),
            bottom_arc,
            _tile_line(_tile_point(2.0 / 3.0, 0), _tile_point(1, 0)),
            _tile_line(_tile_point(1, 0), _tile_point(1, 1.0 / 3.0)),
            right_arc,
            _tile_line(_tile_point(1, 2.0 / 3.0), _tile_point(1, 1)),
            _tile_line(_tile_point(1, 1), _tile_point(2.0 / 3.0, 1)),
            _tile_arc(
                _tile_point(2.0 / 3.0, 1),
                _tile_point(0.5, 1.0 - 1.0 / 6.0),
                _tile_point(1.0 / 3.0, 1),
            ),
            _tile_line(_tile_point(1.0 / 3.0, 1), _tile_point(0, 1)),
            _tile_line(_tile_point(0, 1), _tile_point(0, 0)),
        ])
        shape_loops = [item[1] for item in lobes]
        color_loops = {0: [background], 1: shape_loops}
        curves = [bottom_arc, right_arc, top_arc]
    elif tile_type == 1:
        quarters = [
            _tile_quarter_circle(corner)
            for corner in (
                "bottom_left",
                "bottom_right",
                "top_right",
                "top_left",
            )
        ]
        sw_arc, se_arc, ne_arc, nw_arc = [item[0] for item in quarters]
        center = _tile_loop([
            _tile_line(_tile_point(1.0 / 3.0, 0), _tile_point(2.0 / 3.0, 0)),
            _tile_arc(
                _tile_point(2.0 / 3.0, 0),
                _tile_point(1.0 - 1.0 / 3.0 / math.sqrt(2.0),
                            1.0 / 3.0 / math.sqrt(2.0)),
                _tile_point(1, 1.0 / 3.0),
            ),
            _tile_line(_tile_point(1, 1.0 / 3.0), _tile_point(1, 2.0 / 3.0)),
            _tile_arc(
                _tile_point(1, 2.0 / 3.0),
                _tile_point(1.0 - 1.0 / 3.0 / math.sqrt(2.0),
                            1.0 - 1.0 / 3.0 / math.sqrt(2.0)),
                _tile_point(2.0 / 3.0, 1),
            ),
            _tile_line(_tile_point(2.0 / 3.0, 1), _tile_point(1.0 / 3.0, 1)),
            _tile_arc(
                _tile_point(1.0 / 3.0, 1),
                _tile_point(1.0 / 3.0 / math.sqrt(2.0),
                            1.0 - 1.0 / 3.0 / math.sqrt(2.0)),
                _tile_point(0, 2.0 / 3.0),
            ),
            _tile_line(_tile_point(0, 2.0 / 3.0), _tile_point(0, 1.0 / 3.0)),
            _tile_arc(
                _tile_point(0, 1.0 / 3.0),
                _tile_point(1.0 / 3.0 / math.sqrt(2.0),
                            1.0 / 3.0 / math.sqrt(2.0)),
                _tile_point(1.0 / 3.0, 0),
            ),
        ])
        color_loops = {0: [item[1] for item in quarters], 1: [center]}
        curves = [sw_arc, se_arc, ne_arc, nw_arc]
    elif tile_type == 2:
        left_arc, left_loop = _tile_semicircle("left")
        right_arc, right_loop = _tile_semicircle("right")
        rectangle = _tile_rectangle(1.0 / 3.0, 0, 2.0 / 3.0, 1)
        left_background = _tile_loop([
            _tile_line(_tile_point(0, 0), _tile_point(1.0 / 3.0, 0)),
            _tile_line(_tile_point(1.0 / 3.0, 0), _tile_point(1.0 / 3.0, 1)),
            _tile_line(_tile_point(1.0 / 3.0, 1), _tile_point(0, 1)),
            _tile_line(_tile_point(0, 1), _tile_point(0, 2.0 / 3.0)),
            _tile_arc(
                _tile_point(0, 2.0 / 3.0),
                _tile_point(1.0 / 6.0, 0.5),
                _tile_point(0, 1.0 / 3.0),
            ),
            _tile_line(_tile_point(0, 1.0 / 3.0), _tile_point(0, 0)),
        ])
        right_background = _tile_loop([
            _tile_line(_tile_point(2.0 / 3.0, 0), _tile_point(1, 0)),
            _tile_line(_tile_point(1, 0), _tile_point(1, 1.0 / 3.0)),
            _tile_arc(
                _tile_point(1, 1.0 / 3.0),
                _tile_point(5.0 / 6.0, 0.5),
                _tile_point(1, 2.0 / 3.0),
            ),
            _tile_line(_tile_point(1, 2.0 / 3.0), _tile_point(1, 1)),
            _tile_line(_tile_point(1, 1), _tile_point(2.0 / 3.0, 1)),
            _tile_line(_tile_point(2.0 / 3.0, 1), _tile_point(2.0 / 3.0, 0)),
        ])
        color_loops = {
            0: [left_background, right_background],
            1: [left_loop, right_loop, rectangle],
        }
        curves = [
            left_arc,
            right_arc,
            _tile_line(_tile_point(1.0 / 3.0, 0),
                       _tile_point(1.0 / 3.0, 1)),
            _tile_line(_tile_point(2.0 / 3.0, 0),
                       _tile_point(2.0 / 3.0, 1)),
        ]
    elif tile_type == 3:
        top_left_arc, top_left_loop = _tile_quarter_circle("top_left")
        top_right_arc, top_right_loop = _tile_quarter_circle("top_right")
        rectangle = _tile_rectangle(0, 0, 1, 1.0 / 3.0)
        center = _tile_loop([
            _tile_line(_tile_point(0, 1.0 / 3.0), _tile_point(1, 1.0 / 3.0)),
            _tile_line(_tile_point(1, 1.0 / 3.0), _tile_point(1, 2.0 / 3.0)),
            _tile_arc(
                _tile_point(1, 2.0 / 3.0),
                _tile_point(1.0 - 1.0 / 3.0 / math.sqrt(2.0),
                            1.0 - 1.0 / 3.0 / math.sqrt(2.0)),
                _tile_point(2.0 / 3.0, 1),
            ),
            _tile_line(_tile_point(2.0 / 3.0, 1), _tile_point(1.0 / 3.0, 1)),
            _tile_arc(
                _tile_point(1.0 / 3.0, 1),
                _tile_point(1.0 / 3.0 / math.sqrt(2.0),
                            1.0 - 1.0 / 3.0 / math.sqrt(2.0)),
                _tile_point(0, 2.0 / 3.0),
            ),
            _tile_line(_tile_point(0, 2.0 / 3.0), _tile_point(0, 1.0 / 3.0)),
        ])
        color_loops = {
            0: [top_left_loop, top_right_loop, rectangle],
            1: [center],
        }
        curves = [
            top_left_arc,
            top_right_arc,
            _tile_line(_tile_point(0, 1.0 / 3.0), _tile_point(1, 1.0 / 3.0)),
        ]
    else:
        raise ValueError("Tipo di tessera non valido: {}".format(tile_type))

    return curves, color_loops


def tile_semicircles():
    return _tile_definition(0)[0]


def tile_corner_quarters():
    return _tile_definition(1)[0]


def tile_semicircles_rectangle():
    return _tile_definition(2)[0]


def tile_corner_quarters_rectangle():
    return _tile_definition(3)[0]


# L'indice corrisponde al tipo di tessera usato nella griglia.
TILE_LIBRARY = [
    tile_semicircles,
    tile_corner_quarters,
    tile_semicircles_rectangle,
    tile_corner_quarters_rectangle,
]


# ======================================================================
# PARTE 2 -- Scelta della tessera in base ai vicini e al seed
# ======================================================================


def _tile_edge_colors(tile_type, rotation):
    """Campiona i colori sui lati in tre fasce, dopo la rotazione."""
    edge_samples = {
        "bottom": ((1.0 / 6.0, 0), (0.5, 0), (5.0 / 6.0, 0)),
        "right": ((1, 1.0 / 6.0), (1, 0.5), (1, 5.0 / 6.0)),
        "top": ((1.0 / 6.0, 1), (0.5, 1), (5.0 / 6.0, 1)),
        "left": ((0, 1.0 / 6.0), (0, 0.5), (0, 5.0 / 6.0)),
    }
    quarter_turns = rotation % 4
    result = {}

    for side, samples in edge_samples.items():
        colors = []
        for x, y in samples:
            if quarter_turns == 1:
                x, y = y, 1 - x
            elif quarter_turns == 2:
                x, y = 1 - x, 1 - y
            elif quarter_turns == 3:
                x, y = 1 - y, x
            if tile_type == 0:
                colored = (
                    (y in (0, 1) and 1.0 / 3.0 < x < 2.0 / 3.0)
                    or (x == 1 and 1.0 / 3.0 < y < 2.0 / 3.0)
                )
                colors.append(int(colored))
            elif tile_type == 1:
                in_empty_quarter = any(
                    (x - cx) ** 2 + (y - cy) ** 2 < (1.0 / 3.0) ** 2
                    for cx, cy in ((0, 0), (1, 0), (1, 1), (0, 1))
                )
                colors.append(int(not in_empty_quarter))
            elif tile_type == 2:
                colored = (
                    (x in (0, 1) and 1.0 / 3.0 < y < 2.0 / 3.0)
                    or (y in (0, 1) and 1.0 / 3.0 < x < 2.0 / 3.0)
                )
                colors.append(int(colored))
            else:
                in_empty_rectangle = y < 1.0 / 3.0
                in_empty_quarter = any(
                    (x - cx) ** 2 + (y - 1) ** 2 < (1.0 / 3.0) ** 2
                    for cx in (0, 1)
                )
                colors.append(int(not (in_empty_rectangle or in_empty_quarter)))
        result[side] = tuple(colors)

    return result


def _tile_candidates(i, j, rng, grid):
    left = None
    bottom = None
    if i > 0:
        left = grid[i - 1][j]
    if j > 0:
        bottom = grid[i][j - 1]

    neighbor_types = [neighbor[0] for neighbor in (left, bottom) if neighbor]
    type_weights = [
        2 ** sum(neighbor_type == candidate for neighbor_type in neighbor_types)
        for candidate in range(len(TILE_LIBRARY))
    ]

    left_colors = _tile_edge_colors(*left)["right"] if left else None
    bottom_colors = _tile_edge_colors(*bottom)["top"] if bottom else None
    candidates = []
    for tile_type, weight in enumerate(type_weights):
        for rotation in range(4):
            edge_colors = _tile_edge_colors(tile_type, rotation)
            if left_colors and edge_colors["left"] != left_colors:
                continue
            if bottom_colors and edge_colors["bottom"] != bottom_colors:
                continue
            candidates.append(((tile_type, rotation), weight))

    return candidates


def _weighted_candidate_order(candidates, rng):
    remaining = list(candidates)
    ordered = []
    while remaining:
        choice = rng.choices(
            remaining,
            weights=[weight for _, weight in remaining],
            k=1,
        )[0]
        ordered.append(choice[0])
        remaining.remove(choice)
    return ordered


def choose_tile(i, j, rng, grid):
    """Sceglie una tessera compatibile con i vicini gia' posizionati."""
    candidates = _tile_candidates(i, j, rng, grid)
    if not candidates:
        raise RuntimeError("Nessuna rotazione combacia con i colori dei vicini")
    return rng.choices(
        [tile for tile, _ in candidates],
        weights=[weight for _, weight in candidates],
        k=1,
    )[0]


def _normalize_pattern_mode(pattern_mode):
    if pattern_mode is None:
        return "random"
    mode = str(pattern_mode).strip().lower().replace(" ", "_").replace("-", "_")
    aliases = {
        "random": "random",
        "casuale": "random",
        "repeat_2x2": "repeat_2x2",
        "modulo_2x2": "repeat_2x2",
        "diagonal": "diagonal",
        "fasce_diagonali": "diagonal",
        "concentric": "concentric",
        "anelli_concentrici": "concentric",
        "symmetric": "symmetric",
        "simmetria_centrale": "symmetric",
    }
    if mode not in aliases:
        raise ValueError(
            "pattern_mode deve essere uno tra: random, repeat_2x2, "
            "diagonal, concentric, symmetric"
        )
    return aliases[mode]


def _rotate_module_cell(x, y, turns):
    if turns == 1:
        return 1 - y, x
    if turns == 2:
        return 1 - x, 1 - y
    if turns == 3:
        return y, 1 - x
    return x, y


def _rotate_module_position(x, y, turns, block_count):
    for _ in range(turns):
        x, y = block_count - 1 - y, x
    return x, y


def _symmetric_module_turns(block_x, block_y, blocks_x, blocks_y):
    if blocks_x == blocks_y:
        orbit = [
            _rotate_module_position(block_x, block_y, turns, blocks_x)
            for turns in range(4)
        ]
        representative = min(orbit, key=lambda point: (point[1], point[0]))
        if len(set(orbit)) == 1:
            return None
        for turns in range(4):
            if _rotate_module_position(
                representative[0], representative[1], turns, blocks_x
            ) == (block_x, block_y):
                return turns
        raise RuntimeError("Impossibile determinare la simmetria del modulo")

    opposite = (blocks_x - 1 - block_x, blocks_y - 1 - block_y)
    if opposite == (block_x, block_y):
        return None
    representative = min(
        ((block_x, block_y), opposite),
        key=lambda point: (point[1], point[0]),
    )
    return 0 if representative == (block_x, block_y) else 2


def _ordered_tile_grid(nx, ny, pattern_mode):
    grid = [[None for _ in range(ny)] for _ in range(nx)]
    blocks_x = (nx + 1) // 2
    blocks_y = (ny + 1) // 2
    motif = ((0, 3), (1, 2))
    base_rotations = {0: 2, 1: 0, 2: 0, 3: 3}

    for block_x in range(blocks_x):
        for block_y in range(blocks_y):
            if pattern_mode == "repeat_2x2":
                turns = 0
            elif pattern_mode == "diagonal":
                turns = (block_x + block_y) % 4
            elif pattern_mode == "concentric":
                center_x = (blocks_x - 1) / 2.0
                center_y = (blocks_y - 1) / 2.0
                layer = max(
                    abs(block_x - center_x),
                    abs(block_y - center_y),
                )
                turns = int(layer) % 4
            else:
                turns = _symmetric_module_turns(
                    block_x, block_y, blocks_x, blocks_y
                )

            for local_y in range(2):
                for local_x in range(2):
                    if turns is None:
                        tile_type = 1
                        x, y = local_x, local_y
                        rotation = 0
                    else:
                        tile_type = motif[local_y][local_x]
                        x, y = _rotate_module_cell(local_x, local_y, turns)
                        rotation = (base_rotations[tile_type] + turns) % 4

                    i = 2 * block_x + x
                    j = 2 * block_y + y
                    if i < nx and j < ny:
                        grid[i][j] = (tile_type, rotation)

    return grid


# ======================================================================
# PARTE 3 -- Piazzare le tessere sulla griglia
# ======================================================================


def place_tile(curves, i, j, rotation):
    """Copia le curve di una tessera e le mette nella cella (i, j).

    Si ruota attorno al centro della tessera (0.5, 0.5), poi si scala
    alla dimensione fissa e infine si sposta nella cella.
    """
    xform = _tile_transform(i, j, rotation)

    placed = []
    for c in curves:
        copy = c.DuplicateCurve()
        copy.Transform(xform)
        placed.append(copy)
    return placed


def _tile_transform(i, j, rotation):
    rot = rg.Transform.Rotation(rotation * math.pi / 2.0,
                                rg.Vector3d.ZAxis,
                                rg.Point3d(0.5, 0.5, 0))
    scale = rg.Transform.Scale(rg.Point3d.Origin, TILE_SIZE)
    move = rg.Transform.Translation(i * TILE_SIZE, j * TILE_SIZE, 0)
    return rg.Transform.Multiply(move, rg.Transform.Multiply(scale, rot))


def _make_planar_region(loop):
    breps = rg.Brep.CreatePlanarBreps([loop], 1e-6)
    if not breps:
        raise RuntimeError("Impossibile creare una superficie planare della tessera")
    return breps[0]


def make_floor_surfaces(
    nx=GRID_NX,
    ny=GRID_NY,
    seed=FLOOR_SEED,
    pattern_mode="random",
):
    """Genera superfici delle quattro tessere, raggruppate per colore."""
    _, grid = make_floor_pattern(
        nx=nx,
        ny=ny,
        seed=seed,
        pattern_mode=pattern_mode,
    )
    base_regions = {}
    for tile_type in range(len(TILE_LIBRARY)):
        _, color_loops = _tile_definition(tile_type)
        base_regions[tile_type] = [
            (_make_planar_region(loop), color)
            for color, loops in color_loops.items()
            for loop in loops
        ]
    color_0_surfaces = []
    color_1_surfaces = []

    for i in range(nx):
        for j in range(ny):
            tile_type, rotation = grid[i][j]
            transform = _tile_transform(i, j, rotation)
            regions = base_regions[tile_type]
            for surface, base_color in regions:
                copy = surface.DuplicateBrep()
                copy.Transform(transform)
                if base_color == 0:
                    color_0_surfaces.append(copy)
                else:
                    color_1_surfaces.append(copy)

    return color_0_surfaces, color_1_surfaces


def make_floor_grid(nx=GRID_NX, ny=GRID_NY):
    """Crea le linee dei bordi delle celle della griglia."""
    lines = []
    for i in range(nx + 1):
        x = i * TILE_SIZE
        start = rg.Point3d(x, 0, 0)
        end = rg.Point3d(x, ny * TILE_SIZE, 0)
        lines.append(rg.LineCurve(start, end))

    for j in range(ny + 1):
        y = j * TILE_SIZE
        start = rg.Point3d(0, y, 0)
        end = rg.Point3d(nx * TILE_SIZE, y, 0)
        lines.append(rg.LineCurve(start, end))

    return lines


def make_floor_pattern(
    nx=GRID_NX,
    ny=GRID_NY,
    seed=FLOOR_SEED,
    pattern_mode="random",
):
    """Genera il pattern del pavimento.

    Params:
        nx, ny (int): numero di tessere in x e in y.
        seed (int): stesso seed = stesso pattern. Default 1.
        pattern_mode (str): random, repeat_2x2, diagonal, concentric o
            symmetric. Sono accettate anche le etichette italiane usate
            dalla Value List di Grasshopper.

    Returns:
        tuple: (curves, grid)
            curves -- lista di Rhino.Geometry.Curve del pattern
            grid   -- grid[i][j] = (tile_type, rotation), i dati del pattern
    """
    rng = random.Random(seed)
    pattern_mode = _normalize_pattern_mode(pattern_mode)

    if pattern_mode == "random":
        grid = [[None for _ in range(ny)] for _ in range(nx)]

        def fill_grid(i, j):
            if i >= nx:
                return True
            if j >= ny:
                return fill_grid(i + 1, 0)

            candidates = _tile_candidates(i, j, rng, grid)
            for tile in _weighted_candidate_order(candidates, rng):
                grid[i][j] = tile
                if fill_grid(i, j + 1):
                    return True
            grid[i][j] = None
            return False

        if not fill_grid(0, 0):
            raise RuntimeError(
                "Impossibile completare una griglia di tessere compatibili"
            )
    else:
        grid = _ordered_tile_grid(nx, ny, pattern_mode)

    curves = []
    tile_curves = [factory() for factory in TILE_LIBRARY]
    for i in range(nx):
        for j in range(ny):
            tile_type, rotation = grid[i][j]
            curves.extend(place_tile(tile_curves[tile_type], i, j, rotation))

    return curves, grid


# ======================================================================
# USO IN GRASSHOPPER
# ======================================================================
# Output del componente: curves

# Collega una Value List all'input "pattern_mode" di GhPython.
# Valori: random, repeat_2x2, diagonal, concentric, symmetric.
floor_pattern_mode = locals().get("pattern_mode", "random")
curves, grid = make_floor_pattern(pattern_mode=floor_pattern_mode)
