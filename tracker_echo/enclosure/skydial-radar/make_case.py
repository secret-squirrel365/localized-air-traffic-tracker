"""Sky Dial radar-station case for the Freenove ESP32 Display 4.0" (FNK0114/FNK0103).

Original design. Units: mm. Building coords: X = width (right = +X, the USB-C side
when looking at the screen), Y = depth (front -> back), Z = up.

Parts:
  screen_pod_front   - holds the board, screen window (print window-side down)
  screen_pod_lid     - presses the board into the pod from behind (print flat)
  building           - station body, screen tilted back 15 deg (print ROOF-DOWN)
  back_panel         - snaps into the open back (print flat, outside down)
  base               - concrete pad the building glues onto (print flat)
  antenna_radome     - screw-in radome ball (print upright, thread down)
  antenna_dish_mast  - screw-in mast with tilted tab (print upright, thread down)
  antenna_dish       - dish, glues onto the mast tab (print flat back down)
  thread_test        - small nut + check of the screw thread (print first!)
"""
import math, sys, os
import numpy as np
import trimesh
from manifold3d import Manifold, CrossSection, Mesh, JoinType

OUT = sys.argv[1] if len(sys.argv) > 1 else "out"
os.makedirs(OUT, exist_ok=True)
SEG = 96

# ---------------- key measurements (edit here) ----------------
PCB_W, PCB_H   = 111.0, 61.0      # board outline (measured ~111 x 61)
FIT            = 0.6              # total clearance around the board
STACK          = 9.5              # glass front face -> back of PCB (measured 3/8 in)
BACK_PARTS     = 7.5              # room behind PCB for connectors
WIN_W, WIN_H   = 84.5, 58.5       # screen window = picture area (83.5 mm) + ~0.5 mm each side (from screen-on test)
WIN_DX         = -1.3             # picture sits 1.3 mm toward the antenna side of the board centre
HOLE_INSET     = 4.0              # PCB corner mounting holes, inset from edges (approx)
TILT           = 15.0             # screen tilt back
FACE_T         = 1.6              # pod front face thickness
POD_WALL       = 2.4

# Building
BW, BD, BH = 136.0, 82.0, 92.0    # width, depth (bottom), height (to roof top)
WALL, ROOF = 3.0, 3.5
POD_ZC = 46.0                     # height of the screen centre on the front wall

# Thread (same for all antennas)
TH_MAJOR, TH_PITCH, TH_DEPTH, TH_LEN = 16.0, 3.0, 1.0, 10.0   # flanks ~44 deg from vertical: prints without drooping
TH_CLEAR = 0.35                   # radial clearance for the female thread
MAST_X, MAST_Y = 30.0, 62.0       # where the antenna screws into the roof
SOCKET_R = 11.0                   # outer radius of the glued-in roof socket

def M(mesh_or_manifold): return mesh_or_manifold
def box(x0, y0, z0, x1, y1, z1):
    return Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])
def cyl(h, r, r2=-1.0, seg=SEG):
    return Manifold.cylinder(h, r, r2, seg)
def union(parts):
    out = parts[0]
    for p in parts[1:]: out = out + p
    return out
def from_trimesh(tm):
    return Manifold(Mesh(vert_properties=np.asarray(tm.vertices, dtype=np.float32),
                         tri_verts=np.asarray(tm.faces, dtype=np.uint32)))
def save(man, name):
    mm = man.to_mesh()
    tm = trimesh.Trimesh(vertices=np.asarray(mm.vert_properties)[:, :3], faces=np.asarray(mm.tri_verts), process=False)
    tm.export(os.path.join(OUT, name + ".stl"))
    b = man.bounding_box()
    print(f"{name:20s} {b[3]-b[0]:6.1f} x {b[4]-b[1]:6.1f} x {b[5]-b[2]:6.1f} mm  watertight={tm.is_watertight} status={man.status()}  vol={man.volume()/1000:.1f} cm3")
    return tm

# ---------------- thread ----------------
def thread_solid(major, length, clear=0.0):
    """Single-start thread along +Z. clear>0 makes it fatter (for cutting a nut)."""
    rmaj = major / 2 + clear
    rmin = rmaj - TH_DEPTH
    n = 120
    pts = []
    for i in range(n):
        t = i / n
        tri = 1 - abs(2 * t - 1)                     # 0..1..0
        tri = min(1.0, max(0.0, (tri - 0.15) / 0.7))  # flat crest/root
        r = rmin + TH_DEPTH * tri
        a = 2 * math.pi * t
        pts.append([r * math.cos(a), r * math.sin(a)])
    cs = CrossSection([pts])
    turns = length / TH_PITCH
    return Manifold.extrude(cs, length, int(round(turns * n)), 360.0 * turns)   # twist step = profile step -> smooth flanks

def male_stud(length=TH_LEN):
    s = thread_solid(TH_MAJOR, length)
    # 45 deg lead-in chamfer at the tip (bottom)
    tip = cyl(1.2, TH_MAJOR / 2 - TH_DEPTH - 0.2, TH_MAJOR / 2 + 0.5)
    s = s ^ (tip + cyl(length, TH_MAJOR).translate([0, 0, 1.2]))
    return s

def female_cut(length):
    c = thread_solid(TH_MAJOR, length + 2, TH_CLEAR).translate([0, 0, -1])
    # entry chamfer
    c = c + cyl(1.5, TH_MAJOR / 2 + TH_CLEAR + 1.0, TH_MAJOR / 2 + TH_CLEAR - TH_DEPTH).translate([0, 0, length - 1.5 + 0.01])
    return c

# ---------------- screen pod (local: x right, y depth from face, z up) ----------------
PKT_W, PKT_H = PCB_W + FIT, PCB_H + FIT
POD_W, POD_H = PKT_W + 2 * POD_WALL, PKT_H + 2 * POD_WALL
PCB_BACK_Y = FACE_T + STACK
POD_D = PCB_BACK_Y + BACK_PARTS + 2.0             # + lid thickness
USB_Y = PCB_BACK_Y - 0.8                          # mid-mount USB-C: centred on the PCB (from test print)
PLUG_W, PLUG_T = 10.4, 6.0                        # USB-C plug head (wide x thick) - slim cable, +1 mm after test fit
USB_HOLE_N, USB_HOLE_U = PLUG_T + 0.8, PLUG_W + 0.8   # hole = plug + 0.4 mm each side

def usb_cutter_local(x_from, x_to):
    # rounded rectangle prism along X
    r = 2.0
    # x -> along the board edge, y -> depth
    prof = CrossSection.square([USB_HOLE_U - 2 * r, USB_HOLE_N - 2 * r], center=True).offset(r, JoinType.Round, 2.0, 24)
    p = Manifold.extrude(prof, x_to - x_from).rotate([0, 90, 0]).translate([x_from, USB_Y, 0])
    return p

def screen_pod_front():
    outer = box(-POD_W / 2, 0, -POD_H / 2, POD_W / 2, POD_D, POD_H / 2)
    pocket = box(-PKT_W / 2, FACE_T, -PKT_H / 2, PKT_W / 2, POD_D + 1, PKT_H / 2)
    # window with a 45 deg outward chamfer on the face
    win = box(-WIN_W / 2 + WIN_DX, -1, -WIN_H / 2, WIN_W / 2 + WIN_DX, FACE_T + 1, WIN_H / 2)
    ch = Manifold.hull_points([[x + WIN_DX, y, z]
                               for x in (-WIN_W / 2 - 1.0, WIN_W / 2 + 1.0) for z in (-WIN_H / 2 - 1.0, WIN_H / 2 + 1.0) for y in (-0.01,)]
                              + [[x + WIN_DX, 1.0, z] for x in (-WIN_W / 2, WIN_W / 2) for z in (-WIN_H / 2, WIN_H / 2)])
    pod = outer - pocket - win - ch
    pod = pod - usb_cutter_local(POD_W / 2 - POD_WALL - 1, POD_W / 2 + 1)
    # lid seat: deepen the pocket slightly at the very back so the lid sits flush
    return pod

def lid_hole_points():
    xs = (-PCB_W / 2 + HOLE_INSET, PCB_W / 2 - HOLE_INSET)
    zs = (-PCB_H / 2 + HOLE_INSET, PCB_H / 2 - HOLE_INSET)
    return [(x, z) for x in xs for z in zs]

def screen_pod_lid():
    # built lying flat: plate in XY (x across, y = pod z), legs up +Z
    t = 2.0
    lw, lh = PKT_W - 0.3, PKT_H - 0.3
    plate = box(-lw / 2, -lh / 2, 0, lw / 2, lh / 2, t)
    legs = []
    leg_len = BACK_PARTS - 0.2               # slight squeeze on the board
    for x, z in lid_hole_points():
        legs.append(cyl(leg_len, 2.6).translate([x, z, t]))
        legs.append(cyl(1.2, 3.6, 2.6).translate([x, z, t]))   # fillet
    # friction bumps on the 4 edges
    bumps = []
    for sx in (-1, 1):
        for zz in (-lh / 4, lh / 4):
            bumps.append(Manifold.sphere(0.9, 24).scale([0.6, 1.6, 0.8]).translate([sx * lw / 2, zz, t / 2]))
    for sy in (-1, 1):
        for xx in (-lw / 3, 0, lw / 3):
            bumps.append(Manifold.sphere(0.9, 24).scale([1.6, 0.6, 0.8]).translate([xx, sy * lh / 2, t / 2]))
    # finger notch to pull it out
    notch = box(-8, -lh / 2 - 1, -1, 8, -lh / 2 + 3, t + 1)
    lid = union([plate] + legs + bumps) - notch
    return lid

# ---------------- building ----------------
TT = math.tan(math.radians(TILT))
N = np.array([0, math.cos(math.radians(TILT)), -math.sin(math.radians(TILT))])   # inward normal of front wall
U = np.array([0, math.sin(math.radians(TILT)), math.cos(math.radians(TILT))])    # up along the wall
O_OUT = np.array([0, POD_ZC * TT, POD_ZC])
O_IN = O_OUT + WALL * N

def place_pod(m):
    """local pod coords -> building coords (face at the inner side of the front wall)"""
    return m.rotate([-TILT, 0, 0]).translate(list(O_IN))

def place_on_face(m):
    """local coords with y=0 on the OUTER face of the front wall"""
    return m.rotate([-TILT, 0, 0]).translate(list(O_OUT))

def building():
    yf_top = BH * TT
    outer = Manifold.hull_points([[x, y, z] for x in (-BW / 2, BW / 2)
                                  for (y, z) in ((0, 0), (BD, 0), (BD, BH - 1.0), ((BH - 1.0) * TT, BH - 1.0))])
    off = WALL / math.cos(math.radians(TILT))
    zt = BH - 1.0 - ROOF
    inner = Manifold.hull_points([[x, y, z] for x in (-BW / 2 + WALL, BW / 2 - WALL)
                                  for (y, z) in ((off - 1 * TT, -1), (BD + 5, -1), (BD + 5, zt), (off + zt * TT, zt))])
    shell = outer - inner
    # roof eave / trim
    # front of the eave lies exactly in the front-wall plane (front prints flat on the bed)
    eave = Manifold.hull_points([[x, y, z] for x in (-BW / 2 - 3, BW / 2 + 3)
                                 for (y, z) in (((BH - 3.0) * TT, BH - 3.0), (BD + 3, BH - 3.0), (BD + 3, BH + 1.0), ((BH + 1.0) * TT, BH + 1.0))])
    shell = shell + eave
    # screen opening (smaller than the pod -> the pod presses on the inside of the wall)
    # screen opening framed tightly around the screen window (holder hides behind the wall)
    ww, wh = WIN_W + 2 * TRIM_MARGIN, WIN_H + 2 * TRIM_MARGIN
    opening = box(-ww / 2 + WIN_DX, -5, -wh / 2, ww / 2 + WIN_DX, WALL + 5, wh / 2)
    bevel = Manifold.hull_points([[x + WIN_DX, -0.01, z] for x in (-ww / 2 - 1.2, ww / 2 + 1.2) for z in (-wh / 2 - 1.2, wh / 2 + 1.2)]
                                 + [[x + WIN_DX, 1.2, z] for x in (-ww / 2, ww / 2) for z in (-wh / 2, wh / 2)])
    shell = shell - place_on_face(opening.translate([0, -2, 0])) - place_on_face(bevel)
    # USB-C hole in the right wall, lined up with the board's port
    shell = shell - place_pod(usb_cutter_local(POD_W / 2 - 2, BW / 2 + 12))
    # plain hole through the roof for the glued-in threaded socket (separate part)
    shell = shell - cyl(30, SOCKET_R + 0.25, seg=6).translate([MAST_X, MAST_Y, BH - 20])   # hex: post can't spin
    # --- details ---
    # door on the left wall (engraved outline + step)
    door = box(-BW / 2 - 1, 40, 0, -BW / 2 + 0.8, 62, 46) - box(-BW / 2 - 2, 41.2, -1, -BW / 2 + 2, 60.8, 44.8)
    shell = shell - door
    shell = shell - box(-BW / 2 - 1, 43, 30, -BW / 2 + 0.6, 59, 31.2)       # door panel line
    knob = cyl(1.2, 1.4).rotate([0, -90, 0]).translate([-BW / 2, 58, 22])
    shell = shell + knob
    # louvre vents on the right wall (above and behind the USB hole)
    for i in range(6):
        z = 56 + i * 4.2
        shell = shell - box(BW / 2 - 0.8, 50, z, BW / 2 + 1, 74, z + 1.8)
    # horizontal panel seams all round
    for z in (8.0,):
        shell = shell - box(-BW / 2 - 1, -1, z, -BW / 2 + 0.6, BD + 1, z + 0.8)
        shell = shell - box(BW / 2 - 0.6, -1, z, BW / 2 + 1, BD + 1, z + 0.8)
    # rivet dots along the eave front
    return shell

TRIM_MARGIN = 1.0      # green edge sits 1 mm outside the screen window

def trim_frame():
    """Olive frame that presses into the building's screen opening so the green
    wall frames the screen closely (hides the black holder). Front face on z=0,
    print it as exported (front face down). The small dimple on the back goes toward
    the USB-C side."""
    ow, oh, t = (POD_W - 4.0) - 0.3, (POD_H - 4.0) - 0.3, WALL
    plate = box(-ow / 2, -oh / 2, 0, ow / 2, oh / 2, t)
    ww, wh = WIN_W + 2 * TRIM_MARGIN, WIN_H + 2 * TRIM_MARGIN
    # model is built as seen from the FRONT (x right = USB side); the front face is on the bed
    win = box(-ww / 2 + WIN_DX, -wh / 2, -1, ww / 2 + WIN_DX, wh / 2, t + 1)
    # 45 deg chamfer on the front edge of the window (on the bed side)
    ch = Manifold.hull_points([[x + WIN_DX, y, -0.01] for x in (-ww / 2 - 1.0, ww / 2 + 1.0) for y in (-wh / 2 - 1.0, wh / 2 + 1.0)]
                              + [[x + WIN_DX, y, 1.0] for x in (-ww / 2, ww / 2) for y in (-wh / 2, wh / 2)])
    f = plate - win - ch
    # orientation mark on the back, near the USB-side edge (a small dimple, so it can't hold the frame proud)
    f = f - Manifold.sphere(1.2, 24).translate([ow / 2 - 4.0, 0, t])
    # tiny friction ribs on the outside edges
    for sy in (-1, 1):
        for x in (-ow / 3, 0, ow / 3):
            f = f + box(x - 3, sy * oh / 2 - 0.15, 0.6, x + 3, sy * oh / 2 + 0.15, t - 0.6)
    for sx in (-1, 1):
        f = f + box(sx * ow / 2 - 0.15, -6, 0.6, sx * ow / 2 + 0.15, 6, t - 0.6)
    return f

def corner_bracket():
    """Snap bracket for one corner of the screen holder. Glue the flat base to the
    inside of the front wall, snug against a holder corner. The thin walls flex
    and the lip snaps over the holder's back edge. Print 4, base down (as exported).
    Local coords: the holder corner is at the origin and the holder fills x>0, y>0."""
    t_base, t_wall, arm = 2.0, 1.8, 16.0
    catch = POD_D + 0.3                       # holder depth + a little play
    lip_t, lip_out = 1.6, 1.4
    flange = box(-6.0, -6.0, 0, arm, 0, t_base) + box(-6.0, -6.0, 0, 0, arm, t_base)
    walls = box(-t_wall, -t_wall, 0, arm, 0, catch + lip_t) + box(-t_wall, -t_wall, 0, 0, arm, catch + lip_t)
    # lips: flat underside catches the holder; 45 deg ramp on top so it snaps on
    def lip(along_x):
        prof = [[0, catch], [lip_out, catch], [0, catch + lip_t + lip_out]] if False else None
        p = Manifold.hull_points([[x, y, z] for x in (4.0, arm - 1.0) for (y, z) in
                                  ((0, catch), (lip_out, catch), (lip_out, catch + 0.4), (0, catch + lip_t))])
        return p if along_x else p.rotate([0, 0, 90]).scale([-1, 1, 1])
    b = union([flange, walls, lip(True), lip(False)])
    # small gusset so the walls don't snap off the base (45 deg, outside)
    for g in (box(-6.0, -6.0, 0, arm, -t_wall, 0.01), box(-6.0, -6.0, 0, -t_wall, arm, 0.01)):
        pass
    return b

STOP_EXTRA = 0.3     # stop is 0.3 mm long on purpose: sand the end if the screen sits low

def top_bracket(mirror=False):
    """Corner bracket for the ROOF-side corners. Its stop block reaches up and touches
    the ceiling, so the holder can only sit at the centred height.
    Local: holder corner at origin, holder in x>0, y>0; -y points up toward the roof."""
    T = math.tan(math.radians(TILT))
    oz = POD_ZC - WALL * math.sin(math.radians(TILT))
    gap = (BH - 1.0 - ROOF - oz) / math.cos(math.radians(TILT)) - POD_H / 2   # holder top -> ceiling (10.57)
    G = gap + STOP_EXTRA
    t = 3.0
    # end face follows the ceiling (it leans back 15 deg relative to the wall)
    pts = [[x, y, z] for x in (-6.0, 16.0) for (y, z) in ((0, 0), (0, t), (-G, 0), (-(G + t * T), t))]
    block = Manifold.hull_points(pts)
    b = corner_bracket() + block
    return b.scale([-1, 1, 1]) if mirror else b

def top_bracket_pair():
    return top_bracket(False) + top_bracket(True).translate([50, 0, 0])

# ---------------- stylus holder ----------------
PEN_D   = 6.0      # DS-style stylus barrel (measured ~5.5-6 mm on the tape)
PEN_FIT = 0.6      # inner ring = pen + 0.6
PEN_OPEN = 5.0     # snap opening (a bit narrower than the pen -> it clicks in)

def horseshoe_profile():
    ri = (PEN_D + PEN_FIT) / 2
    ro = ri + 2.0
    rm = (ri + ro) / 2                       # middle of the horseshoe arm
    tx = PEN_OPEN / 2 + 1.0                  # tip centre -> opening = PEN_OPEN
    ty = math.sqrt(rm ** 2 - tx ** 2)
    ring = CrossSection.circle(ro, 64) - CrossSection.circle(ri, 64)
    ring = ring - CrossSection.square([2 * ro + 2, ro + 2]).translate([-ro - 1, ty])
    for s in (-1, 1):                        # rounded heels (no sharp tips)
        ring = ring + CrossSection.circle(1.0, 32).translate([s * tx, ty])
    return ring, ro

def pen_holder():
    """Two horseshoes on a low bar. Glue the bar to the base between the groove
    and the building. The stylus lies sideways and clicks in from the top.
    Print as exported (bar flat on the bed), no supports."""
    prof, ro = horseshoe_profile()
    th, t_bar, span = 6.0, 2.0, 24.0
    zc = t_bar + ro - 1.2
    parts = []
    for x in (-span, span):
        s = Manifold.extrude(prof, th).rotate([90, 0, 0]).rotate([0, 0, 90])
        parts.append(s.translate([x - th / 2, 0, zc]))
    bar = Manifold.hull_points([[x, y, z] for x in (-span - th / 2, span + th / 2)
                                for y in (-ro, ro) for z in (0, t_bar)])
    # keep the pen channel clear between the shoes
    return union([bar] + parts)

def bracket_set():
    """All 4 brackets on one plate."""
    parts = []
    for i, (dx, dy) in enumerate(((0, 0), (32, 0), (0, 32), (32, 32))):
        parts.append(corner_bracket().translate([dx, dy, 0]))
    return union(parts)

def back_panel():
    # plate that closes the back. Built flat: outside face on z=0.
    w_in = BW - 2 * WALL - 0.4
    h_in = BH - 1.0 - ROOF - 0.2
    face_h = BH - 3.0 - 0.4                                   # stop under the roof overhang (it sticks out 3 mm at the back)
    face = box(-BW / 2, 0, 0, BW / 2, face_h, 2.0)        # covers the back edge
    plug = box(-w_in / 2, 0, 2.0, w_in / 2, h_in, 4.0) - box(-w_in / 2 + 2, 2, 1.9, w_in / 2 - 2, h_in - 2, 4.1)
    p = face + plug
    # friction bumps
    for x in (-w_in / 3, 0, w_in / 3):
        p = p + Manifold.sphere(0.8, 24).scale([1.5, 0.6, 1.0]).translate([x, h_in, 3.0])
    for y in (h_in / 3, 2 * h_in / 3):
        for sx in (-1, 1):
            p = p + Manifold.sphere(0.8, 24).scale([0.6, 1.5, 1.0]).translate([sx * w_in / 2, y, 3.0])
    # vent slots + engraved panel
    for i in range(8):
        x = -35 + i * 10
        p = p - box(x, 50, -1, x + 4, 80, 5)
    p = p - box(-50, 10, -0.1, 50, 11, 0.7) - box(-50, 40, -0.1, 50, 41, 0.7)
    # cable notch at the bottom right (if you'd rather route the USB cable out the back)
    p = p - box(BW / 2 - 20, -1, -1, BW / 2 - 8, 6, 5)
    return p

def base():
    bw, bd, t = 176.0, 124.0, 6.0
    y0 = -28.0
    slab = Manifold.hull_points([[x, y, 0] for x in (-bw / 2, bw / 2) for y in (y0, y0 + bd)] +
                                [[x, y, t] for x in (-bw / 2 + 2, bw / 2 - 2) for y in (y0 + 2, y0 + bd - 2)])
    # recess the building sits in (1 mm), slightly oversized
    rec = Manifold.hull_points([[x, y, z] for x in (-BW / 2 - 0.3, BW / 2 + 0.3) for y in (-0.3, BD + 0.3) for z in (t - 1.0, t + 1)])
    slab = slab - rec
    # concrete expansion joints
    for y in (y0 + 14,):
        slab = slab - box(-bw / 2 + 4, y, t - 0.7, bw / 2 - 4, y + 1.0, t + 1)
    slab = slab - box(-0.5, y0 + 2, t - 0.7, 0.5, -1, t + 1)
    # runway-style stripe blocks on the front apron (raised 0.8)
    for i in range(7):
        x = -63 + i * 21
        slab = slab + box(x, y0 + 5, t, x + 11, y0 + 9, t + 0.8)
    # small rubber-foot recesses underneath
    for x in (-bw / 2 + 12, bw / 2 - 12):
        for y in (y0 + 12, y0 + bd - 12):
            slab = slab - cyl(1.2, 5.2).translate([x, y, -0.1])
    return slab

# ---------------- antennas ----------------
FLANGE_R, FLANGE_T = 13.0, 3.0

def antenna_radome():
    """Screw is part of the radome. Print upright (screw down) with supports
    'on build plate only' - they only touch the hidden underside of the drum."""
    z0 = TH_LEN
    stud = male_stud(TH_LEN + 0.5)
    drum_r, drum_h = 24.0, 18.0
    drum = cyl(drum_h, drum_r)
    for k in range(12):
        a = 360 * k / 12
        drum = drum + box(-0.8, drum_r - 0.6, 0, 0.8, drum_r + 0.8, drum_h).rotate([0, 0, a])
    R = 30.0
    ball = from_trimesh(trimesh.creation.icosphere(subdivisions=2, radius=R)).translate([0, 0, drum_h + 0.6 * R])
    ball = ball - box(-50, -50, -10, 50, 50, drum_h - 0.01)
    collar = cyl(2.0, drum_r + 1.5).translate([0, 0, drum_h - 1.0]) + cyl(1.6, drum_r, drum_r + 1.5).translate([0, 0, drum_h - 2.6])
    top = union([drum, ball, collar]).translate([0, 0, z0])
    return stud + top

DISH_TILT = 35.0
def antenna_dish_mast():
    """Screw is part of the mast. Print upright (screw down) with supports
    'on build plate only' - they only touch the hidden underside of the pedestal."""
    z0 = TH_LEN
    stud = male_stud(TH_LEN + 0.5)
    ped = cyl(4.0, 13.0) + cyl(6.0, 13.0, 5.0).translate([0, 0, 4.0])
    mast = cyl(26.0, 5.0, 4.2).translate([0, 0, 10.0])
    tt_z = 36.0
    under = cyl(4.0, 4.2, 8.0).translate([0, 0, tt_z - 4.0])
    turntable = cyl(5.0, 8.0).translate([0, 0, tt_z])
    neck = cyl(4.0, 4.0).translate([0, 0, tt_z + 4.0])
    tab = box(-4.0, -2.0, 0, 4.0, 2.0, 12.0).rotate([DISH_TILT, 0, 0]).translate([0, 0, tt_z + 5.0])
    top = union([ped, mast, under, turntable, neck, tab]).translate([0, 0, z0])
    return stud + top

def antenna_dish():
    R, depth, back_t = 34.0, 9.0, 7.0
    n = 40
    top = back_t + depth + 0.8
    # outer: flat back (prints on the bed) with a 45 deg cone up to the rim
    outer_pts = [[0, 0], [21.0, 0], [R + 1.5, R + 1.5 - 21.0], [R + 1.5, top], [0, top]]
    solid = Manifold.revolve(CrossSection([outer_pts]), SEG)
    bowl_pts = [[0, back_t]] + [[R * i / n, back_t + depth * (i / n) ** 2] for i in range(1, n + 1)] + [[R, top + 5], [0, top + 5]]
    dish = solid - Manifold.revolve(CrossSection([bowl_pts]), SEG)
    dish = dish + (cyl(1.2, R + 2.2) - cyl(3, R)).translate([0, 0, top - 1.2])      # rim ring
    focus = R * R / (4 * depth)
    rod_h = min(focus, 26.0)
    rod = cyl(rod_h, 1.6).translate([0, 0, back_t])
    horn = cyl(5.0, 3.0, 4.5).translate([0, 0, back_t + rod_h - 1.0])
    dish = union([dish, rod, horn])
    # slot in the flat back for the mast tab
    dish = dish - box(-4.3, -2.3, -1, 4.3, 2.3, 6.0)
    return dish

def roof_socket():
    """Female threaded socket. Push it up through the hex hole in the roof from
    INSIDE until the flange stops against the ceiling; glue the flange once. Its
    top ends flush with the roof. Print as exported (narrow sleeve end down)."""
    above = (BH + 1.0) - (BH - 1.0 - ROOF)   # ceiling -> roof top (5.5 mm)
    below, fl = 5.0, 2.0
    lower = cyl(below, SOCKET_R)
    cone = cyl(5.0, SOCKET_R, SOCKET_R + 5.0).translate([0, 0, below - 5.0])   # 45 deg under the flange
    flange = cyl(fl, SOCKET_R + 5.0).translate([0, 0, below])
    hexs = cyl(above, SOCKET_R - 0.05, seg=6).translate([0, 0, below + fl])
    body = union([lower, cone, flange, hexs])
    total = below + fl + above
    r = TH_MAJOR / 2 + TH_CLEAR
    body = body - thread_solid(TH_MAJOR, total + 2.0, TH_CLEAR).translate([0, 0, -1.0])
    body = body - cyl(1.2, r - 0.6, r + 0.6).translate([0, 0, total - 1.19])     # lead-in at the roof top
    return body

def roof_post():
    """(old design, no longer used)"""
    above = (BH + 1.0) - (BH - 1.0 - ROOF)
    flange = cyl(2.0, SOCKET_R + 5.0)
    hexs = cyl(above, SOCKET_R, seg=6).translate([0, 0, 2.0])
    stud = male_stud(TH_LEN).rotate([180, 0, 0]).translate([0, 0, 2.0 + above + TH_LEN])
    return union([flange, hexs, stud])

def antenna_hole():
    """Blind threaded hole opening at z=0 (the flat bottom that sits on the bed)."""
    h = TH_LEN + 0.6
    r = TH_MAJOR / 2 + TH_CLEAR
    th = thread_solid(TH_MAJOR, h, TH_CLEAR).translate([0, 0, -0.01])
    entry = cyl(1.2, r + 0.6, r - 0.6).translate([0, 0, -0.01])       # 45 deg lead-in, also eats elephant foot
    cone = cyl(r, r, 0.4).translate([0, 0, h - 0.02])                   # 45 deg pointed top: no flat ceiling
    return th + entry + cone + cyl(h, r - TH_DEPTH)

def thread_test():
    r = TH_MAJOR / 2 + TH_CLEAR
    nut = cyl(10.0, 13.0, seg=6 * 8) - thread_solid(TH_MAJOR, 12.0, TH_CLEAR).translate([0, 0, -1]) \
          - cyl(1.2, r + 0.6, r - 0.6).translate([0, 0, -0.01]) - cyl(1.2, r - 0.6, r + 0.6).translate([0, 0, 8.81])
    nut = nut.translate([-20, 0, 0])
    # base disc at the bottom, thread on top (no overhanging cap)
    stud = cyl(3.0, 11.0) + male_stud(TH_LEN).rotate([180, 0, 0]).translate([0, 0, 3.0 + TH_LEN])
    stud = stud.translate([20, 0, 0])
    return nut + stud

if __name__ == "__main__":
    parts = {
        "screen_pod_front": screen_pod_front().rotate([90, 0, 0]),   # face down
        "screen_pod_lid": screen_pod_lid(),
        "building": building(),
        "back_panel": back_panel(),
        "base": base(),
        "antenna_radome": antenna_radome(),
        "antenna_dish_mast": antenna_dish_mast(),
        "antenna_dish": antenna_dish(),
        "roof_socket": roof_socket(),
        "trim_frame": trim_frame(),
        "corner_brackets_x4": bracket_set(),
        "top_brackets_x2": top_bracket_pair(),
        "stylus_holder": pen_holder(),
        "thread_test": thread_test(),
    }
    for k, v in parts.items():
        save(v, k)
    print("USB centre (building coords):", O_IN + (POD_W/2)*np.array([1,0,0]) + USB_Y*N)
    print("POD depth", POD_D, " pod outer", POD_W, POD_H)
