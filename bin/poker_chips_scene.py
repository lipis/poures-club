# /// script
# requires-python = "==3.13.*"
# dependencies = [
#   "bpy==5.2.6",
#   "brotli==1.2.1",
#   "cairosvg==2.9.1",
#   "fonttools==4.69.1",
#   "manifold3d==4.0.0",
#   "pillow==13.0.0",
#   "pypdf==7.4.2",
#   "shapely==2.2.0",
#   "svgelements==1.9.6",
# ]
# ///
"""Takes the pictures of the Poures chips, with Blender and the drawing of bin/poker_chips.py.

  pnpm install                            # once, for the letters
  uv run bin/poker_chips_scene.py         # all of them, a few minutes
  uv run bin/poker_chips_scene.py case    # only one: bags, share, case, stack-1500 and so on
  uv run bin/poker_chips_scene.py case --blend scene.blend    # to look round in Blender

They go to main/static/img/chips/, and the one that a link to the page shows, `share`, to
main/og/pages/chips.jpg. A centimetre is one unit in Blender."""

import argparse
import io
import math
import os
import random
import sys
import tempfile

import bpy  # the ones below are in it

# isort: split
import bmesh
import cairosvg
import poker_chips as chips
from mathutils import Vector
from PIL import Image

# What the club says of them.
sys.path.append(os.path.join(chips.ROOT, 'main'))
import poker_tour  # noqa: E402
import poures_chips  # noqa: E402

# Where a picture goes, and as what.
SITE = os.path.join(chips.SITE, '%s.webp'), {'format': 'WEBP', 'quality': 84, 'method': 6}
SHARE = (
  os.path.join(chips.ROOT, 'main', 'og', 'pages', 'chips.jpg'),
  {'format': 'JPEG', 'quality': 88, 'optimize': True, 'progressive': True},
)
R, T, ROUND = chips.RADIUS / 10, chips.THICK / 10, chips.ROUND / 10
SCRATCH = tempfile.mkdtemp()
TONES = {**chips.TONES, 'steel': '#ced4da', 'sun': '#ffd43b', 'felt': '#2b8a3e', 'night': '#1a1d21'}


###############################################################################
# Materials
###############################################################################
def linear(tone):
  """A colour of the web as Blender counts it."""
  parts = [int(TONES.get(tone, tone)[i : i + 2], 16) / 255 for i in (1, 3, 5)]
  return [p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts] + [1]


def image(name, drawing, width):
  path = os.path.join(SCRATCH, name + '.png')
  cairosvg.svg2png(drawing.encode(), write_to=path, output_width=width)
  return bpy.data.images.load(path)


def material(name, tone='white', picture=None, uv='UVMap', bump=0, scale=60, **look):
  """tone or picture is its colour. look: roughness, metallic and whatever else the shader has."""
  if name in bpy.data.materials:
    return bpy.data.materials[name]
  made = bpy.data.materials.new(name)
  made.use_nodes = True
  nodes, links = made.node_tree.nodes, made.node_tree.links
  shader = nodes['Principled BSDF']
  shader.inputs['Base Color'].default_value = linear(tone)
  for key, value in {'Roughness': 0.4, **look}.items():
    shader.inputs[key].default_value = value
  if picture:
    where, colour = nodes.new('ShaderNodeUVMap'), nodes.new('ShaderNodeTexImage')
    where.uv_map, colour.image = uv, picture
    links.new(where.outputs['UV'], colour.inputs['Vector'])
    links.new(colour.outputs['Color'], shader.inputs['Base Color'])
    if picture.depth == 32:
      links.new(colour.outputs['Alpha'], shader.inputs['Alpha'])
  if bump:
    noise, height = nodes.new('ShaderNodeTexNoise'), nodes.new('ShaderNodeBump')
    noise.inputs['Scale'].default_value = scale
    height.inputs['Strength'].default_value = bump
    height.inputs['Distance'].default_value = 0.02
    links.new(nodes.new('ShaderNodeTexCoord').outputs['Object'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], height.inputs['Height'])
    links.new(height.outputs['Normal'], shader.inputs['Normal'])
  return made


def put(name, mesh, at=(0, 0, 0), turn=(0, 0, 0), order='XYZ'):
  made = bpy.data.objects.new(name, mesh)
  bpy.context.scene.collection.objects.link(made)
  made.rotation_mode = order
  made.location, made.rotation_euler = at, [math.radians(a) for a in turn]
  return made


###############################################################################
# A chip
###############################################################################
LETTERS = chips.Letters()


def chip(kind):
  """The mesh of a chip: the potato looks up, the puree down."""
  name = 'chip %d' % kind.value
  if name in bpy.data.meshes:
    return bpy.data.meshes[name]
  size = chips.RADIUS + 0.4
  box = '-%s -%s %s %s' % (size, size, 2 * size, 2 * size)
  faces = []
  for mashed in (False, True):
    drawing = chips.svg(chips.side(kind, LETTERS, mashed, size + 1), box)
    faces.append(image('%d-%d' % (kind.value, mashed), drawing, 1024))
  strip, long = chips.edge(kind, 0)
  faces.append(
    image('%d-edge' % kind.value, chips.svg(strip, '0 0 %s %s' % (long, chips.THICK)), 4096)
  )

  steps, curve = 128, 3
  half = [
    (R - ROUND * (1 - math.sin(a)), T / 2 - ROUND * (1 - math.cos(a)))
    for a in (math.pi / 2 * i / curve for i in range(curve + 1))
  ]
  profile = half + [(r, -z) for r, z in reversed(half)]
  bm = bmesh.new()
  layer = bm.loops.layers.uv.new('UVMap')
  rings = [
    [
      bm.verts.new((r * math.sin(a), r * math.cos(a), z))
      for a in (2 * math.pi * i / steps for i in range(steps))
    ]
    for r, z in profile
  ]
  # Clockwise from the top, so the potato's side is the one the other way round.
  for index, ring in ((0, rings[0][::-1]), (1, rings[-1])):
    face = bm.faces.new(ring)
    face.material_index = index
    for loop in face.loops:
      x, y = loop.vert.co.x * 10 / (2 * size), loop.vert.co.y * 10 / (2 * size)
      loop[layer].uv = (0.5 + (x if index == 0 else -x), 0.5 + y)
  for one, two in zip(rings, rings[1:]):
    for i in range(steps):
      face = bm.faces.new((one[i], one[(i + 1) % steps], two[(i + 1) % steps], two[i]))
      face.material_index, face.smooth = 2, True
      for loop, step in zip(face.loops, (i, i + 1, i + 1, i)):
        loop[layer].uv = (step / steps, 0.5 + loop.vert.co.z / T)
  mesh = bpy.data.meshes.new(name)
  bm.to_mesh(mesh)
  bm.free()
  for index, picture in enumerate(faces):
    mesh.materials.append(
      material(
        '%s %d' % (name, index),
        picture=picture,
        bump=0.12,
        scale=25,
        **{'Roughness': 0.38, 'Coat Weight': 0.25},
      )
    )
  return mesh


BY_VALUE = {kind.value: kind for kind in chips.CHIPS}


def pile(values, x, y, luck, mashed=False):
  """Chips on top of each other, as a hand leaves them."""
  for level, value in enumerate(values):
    at = (x + luck.uniform(-0.035, 0.035), y + luck.uniform(-0.035, 0.035), T * (level + 0.5))
    turn = luck.uniform(-14, 14) if level == len(values) - 1 else luck.uniform(0, 360)
    put('chip', chip(BY_VALUE[value]), at, (0, 180 if mashed else 0, turn))


###############################################################################
# The room, the light and the camera
###############################################################################
def stage():
  bpy.ops.wm.read_factory_settings(use_empty=True)
  scene = bpy.context.scene
  scene.render.engine = 'CYCLES'
  scene.cycles.use_denoising = True
  scene.cycles.max_bounces = 6
  scene.view_settings.view_transform = 'Standard'
  scene.view_settings.exposure = 0.22
  world = bpy.data.worlds.new('world')
  scene.world = world
  world.use_nodes = True
  world.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)
  world.node_tree.nodes['Background'].inputs[1].default_value = 0.35
  return scene


def lamp(at, to, size, power, tone='white'):
  light = bpy.data.lights.new('lamp', 'AREA')
  light.size, light.energy, light.color = size, power, linear(tone)[:3]
  aim(put('lamp', light, at), to)


def aim(thing, to):
  way = [b - a for a, b in zip(thing.location, to)]
  thing.rotation_euler = Vector(way).to_track_quat('-Z', 'Y').to_euler()


def camera(at, to, lens, blur=0):
  eye = bpy.data.cameras.new('eye')
  eye.lens = lens
  thing = put('eye', eye, at)
  aim(thing, to)
  if blur:
    eye.dof.use_dof, eye.dof.aperture_fstop = True, blur
    eye.dof.focus_distance = math.dist(at, to)
  bpy.context.scene.camera = thing


def ground(tone, back=None, bump=0.3, **look):
  """A floor that turns up into a wall, or only a floor."""
  bm = bmesh.new()
  far, bend, steps = 60, 14, 24
  line = [(-60, 0), (far - bend if back else 200, 0)]
  if back:
    line += [
      (far - bend + bend * math.sin(a), bend - bend * math.cos(a))
      for a in (math.pi / 2 * i / steps for i in range(1, steps + 1))
    ]
    line.append((far, 120))
  rows = [[bm.verts.new((x, y, z)) for x in (-150, 150)] for y, z in line]
  for one, two in zip(rows, rows[1:]):
    bm.faces.new((one[0], one[1], two[1], two[0])).smooth = True
  mesh = bpy.data.meshes.new('ground')
  bm.to_mesh(mesh)
  bm.free()
  floor = material('ground', tone, bump=bump, scale=9, **{'Roughness': 0.9, **look})
  mesh.materials.append(floor)
  # Only the camera sees its colour. The light that comes back from it is paler, or everything
  # white turns yellow.
  nodes, links = floor.node_tree.nodes, floor.node_tree.links
  ray, pale = nodes.new('ShaderNodeLightPath'), nodes.new('ShaderNodeBsdfDiffuse')
  mix = nodes.new('ShaderNodeMixShader')
  pale.inputs['Color'].default_value = linear('#fff3bf')
  links.new(ray.outputs['Is Camera Ray'], mix.inputs[0])
  links.new(pale.outputs[0], mix.inputs[1])
  links.new(nodes['Principled BSDF'].outputs[0], mix.inputs[2])
  links.new(mix.outputs[0], nodes['Material Output'].inputs['Surface'])
  put('ground', mesh)


def box(name, size, at, *looks, soft=0.0, turn=(0, 0, 0)):
  bm = bmesh.new()
  bmesh.ops.create_cube(bm, size=1)
  bmesh.ops.scale(bm, vec=size, verts=bm.verts)
  if soft:
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=soft, segments=4, profile=0.5, affect='EDGES')
  mesh = bpy.data.meshes.new(name)
  bm.to_mesh(mesh)
  bm.free()
  for look in looks:
    mesh.materials.append(look)
  for face in mesh.polygons:
    face.use_smooth = bool(soft)
  return put(name, mesh, at, turn)


###############################################################################
# The bags of crisps
###############################################################################
WIDE, TALL, SEAL = 15.0, 20.5, 1.4


def label(kind):
  """What is printed on a bag."""
  mark = kind.mark
  shapes = [chips.Shape(kind.body, 'M0 0H150V205H0Z')]
  # A sun of fries behind him.
  rays = ''
  for i in range(0, 24):
    a, b = (math.radians(i * 15 + d) for d in (-2.2, 2.2))
    rays += 'M%.1f %.1fL%.1f %.1fL%.1f %.1fL%.1f %.1fZ' % (
      *(
        75 + 46 * math.sin(a),
        112 - 46 * math.cos(a),
        75 + 190 * math.sin(a),
        112 - 190 * math.cos(a),
      ),
      *(
        75 + 190 * math.sin(b),
        112 - 190 * math.cos(b),
        75 + 46 * math.sin(b),
        112 - 46 * math.cos(b),
      ),
    )
  word = LETTERS.line('Poures', 20, 75, 40, 0.4) + LETTERS.line('Chips', 20, 75, 65, 0.4)
  shapes += [
    chips.Shape(mark, rays),
    chips.Shape('ink', word, 9, 'rotate(-5 75 52)'),
    chips.Shape('white', word, 0, 'rotate(-5 75 52)'),
  ]
  middle = 'translate(75 113) scale(1.45) translate(-32 -33.5) '
  shapes += [shape._replace(at=(middle + shape.at).strip()) for shape in chips.potato()]
  value = LETTERS.line(str(kind.value), 15, 75, 158, 0.3)
  shapes += [chips.Shape('ink', value, 8), chips.Shape('butter', value)]
  picture = chips.svg(shapes, '0 0 150 205')
  # The seals at the ends are bare foil, cut in teeth.
  teeth = 'M0 3' + ''.join('L%s 0L%s 3' % (x + 1.5, x + 3) for x in range(0, 150, 3))
  teeth += 'V202' + ''.join('L%s 205L%s 202' % (x - 1.5, x - 3) for x in range(150, 0, -3)) + 'Z'
  foil = ''.join(
    '<path d="M0 %sH150V%sH0Z" fill="%s" fill-opacity=".55"/>' % (y, y + 14, TONES['steel'])
    for y in (0, 191)
  )
  foil += ''.join(
    '<path d="M%s %sv14" stroke="#495057" stroke-opacity=".35" stroke-width=".7"/>' % (x, y)
    for y in (0, 191)
    for x in range(1, 150, 2)
  )
  return picture.replace(
    '<path',
    '<clipPath id="teeth"><path d="%s"/></clipPath><g clip-path="url(#teeth)"><path' % teeth,
    1,
  ).replace('</svg>', foil + '</g></svg>')


def pillow():
  """An empty bag, blown up."""
  across, up = 80, 110
  bm = bmesh.new()
  layer = bm.loops.layers.uv.new('UVMap')
  rows = [-TALL / 2 + TALL * j / up for j in range(up + 1)]
  cols = [-WIDE / 2 + WIDE * i / across for i in range(across + 1)]
  front = [[bm.verts.new((x, 0, z)) for x in cols] for z in rows]
  back = [
    [
      front[j][i] if i in (0, across) or abs(z) > TALL / 2 - SEAL else bm.verts.new((x, 0.02, z))
      for i, x in enumerate(cols)
    ]
    for j, z in enumerate(rows)
  ]
  for grid, way in ((front, 1), (back, -1)):
    for j in range(up):
      for i in range(across):
        corners = [grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]][::way]
        if way < 0 and all(
          corner in (front[j][i], front[j][i + 1], front[j + 1][i + 1], front[j + 1][i])
          for corner in corners
        ):
          continue
        face = bm.faces.new(corners)
        face.smooth = True
        for loop in face.loops:
          x = loop.vert.co.x / WIDE
          loop[layer].uv = (0.5 + (x if way > 0 else -x), 0.5 + loop.vert.co.z / TALL)
  mesh = bpy.data.meshes.new('bag')
  bm.to_mesh(mesh)
  bm.free()
  thing = put('bag', mesh)
  cloth = thing.modifiers.new('foil', 'CLOTH')
  look = cloth.settings
  look.quality, look.mass = 5, 0.15
  look.tension_stiffness = look.compression_stiffness = 60
  look.shear_stiffness, look.bending_stiffness = 20, 0.4
  look.tension_damping = look.compression_damping = look.shear_damping = 15
  look.air_damping, look.effector_weights.gravity = 2, 0
  look.use_pressure, look.uniform_pressure_force = True, 2.6
  for frame in range(1, 46):
    bpy.context.scene.frame_set(frame)
  full = bpy.data.meshes.new_from_object(thing.evaluated_get(bpy.context.evaluated_depsgraph_get()))
  bpy.data.objects.remove(thing)
  return full


def bags():
  ground('sun', back=True, bump=0)
  empty = pillow()
  lean = math.radians(-5)
  low = min(v.co.y * math.sin(lean) + v.co.z * math.cos(lean) for v in empty.vertices)
  for kind, x, y, turn in zip(
    chips.CHIPS, (-20.4, -6.8, 6.8, 20.4), (-1.5, 0, 0, -1.5), (12, 4, -4, -12)
  ):
    full = empty.copy()
    full.materials.clear()
    look = {'Roughness': 0.26, 'Metallic': 0.15, 'Coat Weight': 0.5, 'Coat Roughness': 0.12}
    picture = image('bag %d' % kind.value, label(kind), 1500)
    full.materials.append(material('bag %d' % kind.value, picture=picture, **look))
    put('bag', full, (x, y, -low - 1), (-5, 0, turn))
  # What fell out.
  for value, x, y, turn, mashed in (
    *((25, -21.4, -13, 10, 0), (100, -15.4, -10.4, -20, 1), (500, -9.2, -13.4, 14, 0)),
    *((1000, -3.2, -10.4, -8, 1), (100, 3, -13.4, 8, 0), (25, 9.2, -10.4, 24, 1)),
    *((1000, 15.3, -13.4, -12, 0), (500, 21.4, -10.6, 9, 1)),
  ):
    put('chip', chip(BY_VALUE[value]), (x, y, T / 2), (0, 180 * mashed, turn))
  camera((0, -92, 26), (0, -2, 7.2), 58)
  lamp((-45, -55, 60), (0, 0, 8), 40, 36000)
  lamp((50, -40, 45), (0, 0, 8), 40, 16000)
  lamp((0, 25, 75), (0, 0, 0), 60, 12000)
  return 1600, 800


def share():
  """The same as wide as a link's picture is, with more over them and under them."""
  bags()
  return 1200, 630


###############################################################################
# The case
###############################################################################
def extruded(name, line, left, right, look):
  """A line of (y, z) pulled along x, with its two ends closed. The line goes round once."""
  bm = bmesh.new()
  ends = [[bm.verts.new((x, y, z)) for y, z in line] for x in (left, right)]
  for i in range(len(line)):
    j = (i + 1) % len(line)
    bm.faces.new((ends[0][i], ends[0][j], ends[1][j], ends[1][i]))
  bm.faces.new(ends[0][::-1])
  bm.faces.new(ends[1])
  bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
  mesh = bpy.data.meshes.new(name)
  bm.to_mesh(mesh)
  bm.free()
  mesh.materials.append(look)
  return put(name, mesh)


def sheet(name, width, height, at, turn, look):
  """A picture lying flat."""
  bm = bmesh.new()
  layer = bm.loops.layers.uv.new('UVMap')
  corners = (-1, -1), (1, -1), (1, 1), (-1, 1)
  face = bm.faces.new([bm.verts.new((x * width / 2, y * height / 2, 0)) for x, y in corners])
  for loop, (x, y) in zip(face.loops, corners):
    loop[layer].uv = (0.5 + x / 2, 0.5 + y / 2)
  mesh = bpy.data.meshes.new(name)
  bm.to_mesh(mesh)
  bm.free()
  mesh.materials.append(look)
  return put(name, mesh, at, turn)


def lining():
  """What is printed inside the lid."""
  word = LETTERS.line('Poures', 34, 232, 78, 0.6) + LETTERS.line('Chips', 34, 232, 122, 0.6)
  him = [
    shape._replace(at=('translate(95 100) scale(2.5) translate(-32 -33.5) ' + shape.at).strip())
    for shape in chips.potato()
  ]
  rays = ''.join(
    'M%.1f %.1fL%.1f %.1fL%.1f %.1fZ'
    % (
      *(95, 100, 95 + 600 * math.sin(a - 0.05), 100 - 600 * math.cos(a - 0.05)),
      *(95 + 600 * math.sin(a + 0.05), 100 - 600 * math.cos(a + 0.05)),
    )
    for a in (2 * math.pi * i / 20 for i in range(20))
  )
  shapes = [
    chips.Shape('black', 'M0 0H375V200H0Z'),
    chips.Shape('ink', rays),
    *him,
    chips.Shape('white', word, 0, 'rotate(-4 232 100)'),
  ]
  return chips.svg(shapes, '0 0 375 200')


def cards(tone, at):
  """A deck, its back up: a white edge, and a potato in a net of diamonds."""
  net = ''.join(
    'M%s 0L%s 88' % (x, x + 44) + 'M%s 0L%s 88' % (x, x - 44) for x in range(-44, 110, 4)
  )
  drawing = chips.svg(
    [
      chips.Shape('white', 'M0 0H63V88H0Z'),
      chips.Shape(tone, 'M4 4H59V84H4Z'),
      chips.Shape('white', net, 0.35),
      chips.Shape(tone, 'M31.500 26L49 44L31.500 62L14 44Z'),
      *(
        s._replace(at='translate(31.5 44) scale(.4) translate(-32 -33.5) ' + s.at)
        for s in chips.potato()
      ),
    ],
    '0 0 63 88',
  ).replace(
    '<path d="M-44',
    '<clipPath id="in"><path d="M4 4H59V84H4Z"/></clipPath><path clip-path="url(#in)" d="M-44',
  )
  x, y, z = at
  box(
    'deck',
    (8.8, 6.3, 1.55),
    (x, y, z + 0.775),
    material('paper', 'white', Roughness=0.5),
    soft=0.12,
  )
  back = material('back ' + tone, picture=image('back ' + tone, drawing, 700), Roughness=0.3)
  sheet('back', 6.1, 8.6, (x, y, z + 1.556), (0, 0, 90), back)


def case():
  ground('sun', back=True, bump=0)
  steel = material('steel', '#dee2e6', bump=0.05, scale=40, Metallic=0.9, Roughness=0.28)
  panel = material('panel', '#ced4da', bump=0.3, scale=6, Metallic=0.6, Roughness=0.4)
  foam = material('foam', '#25282c', bump=0.6, scale=30, Roughness=0.95)
  long, deep, high, wall = 39.5, 22.4, 4.7, 0.7
  # The lower half.
  box('floor', (long, deep, 0.5), (0, 0, 0.45), panel, soft=0.15)
  for x, y, width, depth in (
    *((0, deep / 2 - wall / 2, long, wall), (0, -deep / 2 + wall / 2, long, wall)),
    *((long / 2 - wall / 2, 0, wall, deep), (-long / 2 + wall / 2, 0, wall, deep)),
  ):
    box('side', (width, depth, high - 0.5), (x, y, (high + 0.5) / 2 - 0.05), panel, soft=0.1)
    box('rim', (width + 0.12, depth + 0.12, 0.55), (x, y, high - 0.2), steel, soft=0.16)
    box('foot', (width + 0.12, depth + 0.12, 0.5), (x, y, 0.4), steel, soft=0.16)
  # The foam, with three round beds and a square one.
  top, bed, rows = 2.75, R + 0.12, (6.75, 2.35, -2.05)
  line = [
    (-deep / 2 + wall, 0.6),
    (-deep / 2 + wall, top),
    (-10.4, top),
    (-10.4, 1.5),
    (-4.1, 1.5),
    (-4.1, top),
  ]
  for y in rows[::-1]:
    turn = [math.pi + math.pi * i / 24 for i in range(25)]
    line += [(y + bed * math.cos(a), top + bed * math.sin(a) * 0.98) for a in turn]
  line += [(deep / 2 - wall, top), (deep / 2 - wall, 0.6)]
  inside = long / 2 - wall
  extruded('foam', line, -inside, inside, foam)
  for x, width in ((-inside + 1.35, 2.7), (0, 0.5), (inside - 1.35, 2.7)):
    box('end', (width, deep - 2 * wall - 0.1, top - 0.6), (x, 0, 0.62 + (top - 0.6) / 2), foam)
  for x in (-14.2, 14.2):
    box('end', (5, 6.2, top - 0.6), (x, -7.27, 0.63 + (top - 0.6) / 2), foam)
  # The chips, fifty in each half of a row.
  luck = random.Random(3)
  all_of_them = [value for value, count in poures_chips.CASE.items() for _ in range(count)]
  step = 15.6 / 50
  for half, (y, side) in enumerate((y, side) for y in rows for side in (-1, 1)):
    for i, value in enumerate(all_of_them[half * 50 : half * 50 + 50]):
      x = side * (0.42 + (i + 0.5) * step * 1.02)
      lean = luck.uniform(-1.2, 1.2)
      put(
        'chip',
        chip(BY_VALUE[value]),
        (x, y, top + luck.uniform(-0.03, 0.03)),
        (0, 90 + lean, luck.uniform(0, 360)),
        'ZYX',
      )
  cards('red', (-5.3, -7.25, 1.52))
  cards('navy', (5.3, -7.25, 1.52))
  # The lid stands open behind.
  hinge = bpy.data.objects.new('hinge', None)
  bpy.context.scene.collection.objects.link(hinge)
  hinge.location, hinge.rotation_euler = (0, deep / 2, high + 0.1), (math.radians(74), 0, 0)
  tall, thin = deep, 2.5
  lid = [box('lid', (long, tall, 0.4), (0, tall / 2, -thin), panel, soft=0.12)]
  for x, y, width, depth in (
    *((0, wall / 2, long, wall), (0, tall - wall / 2, long, wall)),
    *((long / 2 - wall / 2, tall / 2, wall, tall), (-long / 2 + wall / 2, tall / 2, wall, tall)),
  ):
    lid.append(box('side', (width, depth, thin), (x, y, -thin / 2), panel, soft=0.1))
    lid.append(box('rim', (width + 0.12, depth + 0.12, 0.5), (x, y, -0.2), steel, soft=0.16))
  look = material('lining', picture=image('lining', lining(), 1800), Roughness=0.8)
  lid.append(
    sheet('lining', long - 2 * wall, tall - 2 * wall, (0, tall / 2, -thin + 0.9), (0, 0, 0), look)
  )
  for part in lid:
    part.parent = hinge
  # Two locks and the handle, in front.
  for x in (-12.5, 12.5):
    box('lock', (2.6, 0.35, 2.4), (x, -deep / 2 - 0.12, high - 1.0), steel, soft=0.12)
  black = material('handle', '#212529', Roughness=0.4)
  box('handle', (9.5, 1.0, 0.75), (0, -deep / 2 - 1.5, 2.2), black, soft=0.3)
  for x in (-4.4, 4.4):
    box('arm', (0.8, 1.8, 0.8), (x, -deep / 2 - 0.8, 2.2), steel, soft=0.2)
  camera((0, -68, 66), (0, 6.0, 9.9), 51.5)
  lamp((-40, -40, 60), (0, 0, 4), 36, 26000)
  lamp((45, -35, 45), (0, 0, 4), 36, 12000)
  lamp((0, 10, 75), (0, 0, 0), 50, 12000)
  return 1600, 1120


###############################################################################
# What a player starts with
###############################################################################
def stack(worth):
  def shot():
    ground('sun', back=True, bump=0)
    luck, counts = random.Random(worth), poker_tour.chips_for(worth)
    apart = 4.5
    for index, (value, count) in enumerate(counts):
      x = (index - (len(counts) - 1) / 2) * apart
      pile([value] * count, x, 0.9 if index % 2 else -0.6, luck, mashed=index % 2)
    camera((0, -30, 14.5), (0, 0, 1.0), 62)
    lamp((-18, -18, 28), (0, 0, 1), 16, 5200)
    lamp((20, -14, 20), (0, 0, 1), 16, 2200)
    lamp((0, 10, 34), (0, 0, 0), 24, 2600)
    return 1000, 520

  return shot


SCENES = {
  'bags': bags,
  'share': share,
  'case': case,
  **{'stack-%d' % worth: stack(worth) for worth in poker_tour.STACKS},
}


def main():
  args = argparse.ArgumentParser()
  args.add_argument('names', nargs='*', default=[])
  args.add_argument('--blend')
  args.add_argument('--samples', type=int, default=64)
  args.add_argument('--part', type=float, default=1, help='smaller, for a quick look')
  args.add_argument('--out', help='another directory for them')
  args = args.parse_args()
  for name in args.names or SCENES:
    scene = stage()
    width, height = SCENES[name]()
    scene.render.resolution_x = int(width * args.part)
    scene.render.resolution_y = int(height * args.part)
    scene.cycles.samples = args.samples
    if args.blend:
      bpy.ops.file.pack_all()
      bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend), compress=True)
    scene.render.filepath = os.path.join(SCRATCH, name + '.png')
    bpy.ops.render.render(write_still=True)
    path, look = SHARE if name == 'share' else SITE
    path = path.replace('%s', name)
    out = io.BytesIO()
    Image.open(scene.render.filepath).convert('RGB').save(out, **look)
    chips.write(
      os.path.join(args.out or os.path.dirname(path), os.path.basename(path)), out.getvalue()
    )


if __name__ == '__main__':
  main()
