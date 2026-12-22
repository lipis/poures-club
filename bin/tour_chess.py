"""Renders the chess board of the club tour (/tour/) in 3D: the end of Morphy's
Opera Game on a wooden board, seen from White's side.

It needs Blender's Python module, which isn't one of the site's own:

  uv run --no-project --python 3.11 --with bpy==4.2.0 --with pillow bin/tour_chess.py

Give it a number to try it out faster: the share of the final size (0.4).
Writes main/static/img/tour/chess-board.webp.
"""

import math
import os
import random
import sys
import tempfile

import bpy
from mathutils import Vector
from PIL import Image

OUT = os.path.join(
  os.path.dirname(os.path.abspath(__file__)), '..', 'main/static/img/tour/chess-board.webp'
)
# 17.Rd8#, Paris 1858.
OPERA = '1n1Rkb1r/p4ppp/4q3/4p1B1/4P3/8/PPP2PPP/2K5'
WIDTH, HEIGHT = 1200, 1060
SAMPLES = 160

# Half of each piece's outline, (radius, height) from the bottom up, turned
# on a lathe. One square is 1 wide. Between two None's the line is a curve.
FOOT = [(0, 0), (0.37, 0), None, (0.385, 0.03), (0.385, 0.08), (0.36, 0.12), None]
OUTLINES = {
  'p': FOOT
  + [(0.31, 0.14), (0.3, 0.18), (0.2, 0.27), (0.135, 0.42), (0.115, 0.55), None]
  + [(0.2, 0.57), (0.21, 0.595), (0.19, 0.62), None, (0.11, 0.635), None]
  + [(0.115, 0.64), (0.185, 0.71), (0.2, 0.79), (0.17, 0.885), (0.1, 0.945), (0, 0.965)],
  'r': FOOT
  + [(0.33, 0.14), (0.32, 0.19), (0.235, 0.3), (0.2, 0.5), (0.195, 0.74), None]
  + [(0.25, 0.77), (0.26, 0.8), (0.24, 0.83), None, (0.265, 0.88), (0.28, 0.9), None]
  + [(0.28, 1.1), None, (0.19, 1.1), None, (0.18, 0.99), None, (0, 0.98)],
  'b': FOOT
  + [(0.33, 0.14), (0.32, 0.19), (0.21, 0.32), (0.14, 0.55), (0.125, 0.8), None]
  + [(0.22, 0.83), (0.23, 0.855), (0.21, 0.88), None, (0.14, 0.9), (0.15, 0.93), None]
  + [(0.13, 0.94), (0.195, 1.04), (0.2, 1.13), (0.15, 1.26), (0.06, 1.37), (0.04, 1.39), None]
  + [(0.04, 1.39), (0.065, 1.43), (0.05, 1.475), (0, 1.49)],
  'q': FOOT
  + [(0.35, 0.14), (0.34, 0.2), (0.23, 0.36), (0.155, 0.65), (0.14, 1.02), None]
  + [(0.24, 1.05), (0.25, 1.08), (0.23, 1.11), None, (0.17, 1.13), (0.18, 1.17), None]
  + [(0.15, 1.18), (0.165, 1.3), (0.21, 1.42), (0.265, 1.53), None, (0.225, 1.54), None]
  + [(0.2, 1.49), None, (0.16, 1.54), (0.09, 1.585), None]
  + [(0.05, 1.59), (0.075, 1.635), (0.055, 1.69), (0, 1.705)],
  'k': FOOT
  + [(0.35, 0.14), (0.34, 0.2), (0.24, 0.37), (0.165, 0.68), (0.15, 1.1), None]
  + [(0.25, 1.13), (0.26, 1.16), (0.24, 1.19), None, (0.18, 1.21), (0.19, 1.25), None]
  + [(0.16, 1.26), (0.175, 1.38), (0.22, 1.5), (0.25, 1.59), None]
  + [(0.235, 1.62), (0.15, 1.665), (0.06, 1.69), None, (0, 1.69)],
  'n': FOOT + [(0.34, 0.14), (0.335, 0.2), (0.29, 0.26), (0.27, 0.29), None, (0, 0.3)],
}
# The knight's head, facing right: strings of balls (x, y, z, radius) that melt
# into one shape. The y of the ears, the eyes and the cheeks is for both sides.
NECK = [(-0.02, 0, 0.3, 0.25), (-0.07, 0, 0.5, 0.215), (-0.07, 0, 0.72, 0.18), (0, 0, 0.93, 0.155)]
NOSE = [(0, 0, 0.95, 0.15), (0.13, 0, 0.88, 0.125), (0.26, 0, 0.78, 0.098), (0.33, 0, 0.72, 0.09)]
MANE = [
  (-0.24, 0, 0.4, 0.05),
  (-0.27, 0, 0.62, 0.05),
  (-0.22, 0, 0.86, 0.05),
  (-0.1, 0, 1.08, 0.045),
]
EARS = [(-0.03, 0.075, 1.04, 0.05), (-0.03, 0.09, 1.13, 0.035), (-0.01, 0.095, 1.22, 0.014)]
CHEEKS = [(0.04, 0.09, 0.86, 0.085)]
BROWS = [(0.1, 0.095, 0.97, 0.034)]


def rgb(hex_colour):
  """'#rrggbb' as the linear colour Blender works in."""
  values = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
  return (*[v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in values], 1)


def wood(name, dark, light, roughness=0.42, grain=9.0, lacquer=0.15):
  """Varnished wood: streaks along y, a bit different on every object."""
  material = bpy.data.materials.new(name)
  material.use_nodes = True
  nodes, link = material.node_tree.nodes, material.node_tree.links.new
  shader = nodes['Principled BSDF']
  where, info = nodes.new('ShaderNodeTexCoord'), nodes.new('ShaderNodeObjectInfo')
  shift = nodes.new('ShaderNodeVectorMath')
  shift.operation = 'MULTIPLY_ADD'
  link(info.outputs['Random'], shift.inputs[0])
  shift.inputs[1].default_value = (37, 91, 53)
  link(where.outputs['Object'], shift.inputs[2])
  stretch = nodes.new('ShaderNodeMapping')
  stretch.inputs['Scale'].default_value = (1, 0.09, 1)
  link(shift.outputs[0], stretch.inputs['Vector'])
  streaks = nodes.new('ShaderNodeTexNoise')
  streaks.inputs['Scale'].default_value = grain
  streaks.inputs['Detail'].default_value = 9
  streaks.inputs['Distortion'].default_value = 0.6
  link(stretch.outputs[0], streaks.inputs['Vector'])
  ramp = nodes.new('ShaderNodeValToRGB')
  ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.33, 0.68
  ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = rgb(dark), rgb(light)
  link(streaks.outputs['Fac'], ramp.inputs['Fac'])
  tone = nodes.new('ShaderNodeHueSaturation')
  spread = nodes.new('ShaderNodeMapRange')
  spread.inputs['To Min'].default_value, spread.inputs['To Max'].default_value = 0.84, 1.14
  link(info.outputs['Random'], spread.inputs['Value'])
  link(spread.outputs[0], tone.inputs['Value'])
  link(ramp.outputs['Color'], tone.inputs['Color'])
  link(tone.outputs['Color'], shader.inputs['Base Color'])
  shader.inputs['Roughness'].default_value = roughness
  shader.inputs['Coat Weight'].default_value = lacquer
  shader.inputs['Coat Roughness'].default_value = 0.12
  return material


def add(name, mesh, material, at=(0, 0, 0)):
  thing = bpy.data.objects.new(name, mesh)
  thing.location = at
  bpy.context.collection.objects.link(thing)
  mesh.materials.append(material)
  return thing


def box(name, size, at, material, bevel=0.0):
  x, y, z = (side / 2 for side in size)
  corners = [(a * x, b * y, c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
  faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
  mesh = bpy.data.meshes.new(name)
  mesh.from_pydata(corners, [], faces)
  thing = add(name, mesh, material, at)
  if bevel:
    edge = thing.modifiers.new('bevel', 'BEVEL')
    edge.width, edge.segments = bevel, 4
  return thing


def curve(points, steps=8):
  """A smooth line through the points (Catmull-Rom)."""
  if len(points) < 3:
    return points
  ends = [points[0], *points, points[-1]]
  line = []
  for a, b, c, d in zip(ends, ends[1:], ends[2:], ends[3:]):
    for step in range(steps):
      t = step / steps
      line.append(
        tuple(
          0.5
          * (
            2 * q
            + (r - p) * t
            + (2 * p - 5 * q + 4 * r - s) * t**2
            + (3 * q - p - 3 * r + s) * t**3
          )
          for p, q, r, s in zip(a, b, c, d)
        )
      )
  return [*line, points[-1]]


def lathe(kind, turns=96):
  line, run = [], []
  for point in [*OUTLINES[kind], None]:
    if point is None:
      line += curve(run)
      run = []
    else:
      run.append(point)
  line = [(max(r, 0), z) for i, (r, z) in enumerate(line) if not i or (r, z) != line[i - 1]]
  points, faces = [], []
  for r, z in line:
    for turn in range(turns):
      angle = 2 * math.pi * turn / turns
      points.append((r * math.cos(angle), r * math.sin(angle), z))
  for ring in range(len(line) - 1):
    for turn in range(turns):
      after = (turn + 1) % turns
      low, high = ring * turns, (ring + 1) * turns
      faces.append((low + turn, low + after, high + after, high + turn))
  mesh = bpy.data.meshes.new(kind)
  mesh.from_pydata(points, [], faces)
  mesh.validate()
  thing = bpy.data.objects.new(kind, mesh)
  bpy.context.collection.objects.link(thing)
  weld = thing.modifiers.new('weld', 'WELD')
  weld.merge_threshold = 0.0004
  return thing


def cut(thing, tools):
  for tool in tools:
    knife = thing.modifiers.new('cut', 'BOOLEAN')
    knife.operation, knife.object, knife.solver = 'DIFFERENCE', tool, 'EXACT'


def ball(radius, at):
  bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=radius, location=at)
  return bpy.context.object


def horse():
  """The knight's head, modelled out of balls like clay."""
  balls = []
  for string in (NECK, NOSE, MANE, EARS, CHEEKS, BROWS):
    line = curve(string, 7)
    balls += line
    if string[0][1]:
      balls += [(x, -y, z, r) for x, y, z, r in line]
  things = [ball(r, (x, y, z)) for x, y, z, r in balls]
  bpy.context.view_layer.update()
  head = bpy.data.objects.new('horse', baked(things))
  bpy.context.collection.objects.link(head)
  for thing in things:
    bpy.data.objects.remove(thing, do_unlink=True)
  clay = head.modifiers.new('clay', 'REMESH')
  clay.mode, clay.voxel_size, clay.use_smooth_shade = 'VOXEL', 0.011, True
  soft = head.modifiers.new('soft', 'SMOOTH')
  soft.factor, soft.iterations = 0.5, 6
  return head


def baked(things):
  """One mesh out of the things, with everything done to them."""
  graph = bpy.context.evaluated_depsgraph_get()
  points, faces = [], []
  for thing in things:
    mesh = bpy.data.meshes.new_from_object(thing.evaluated_get(graph))
    start = len(points)
    points += [tuple(thing.matrix_world @ vertex.co) for vertex in mesh.vertices]
    faces += [tuple(start + i for i in face.vertices) for face in mesh.polygons]
  mesh = bpy.data.meshes.new('piece')
  mesh.from_pydata(points, [], faces)
  mesh.shade_smooth()
  mesh.set_sharp_from_angle(angle=math.radians(38))
  return mesh


def piece(kind, plain):
  """The mesh of one kind of piece."""
  body, tools, more = lathe(kind), [], []
  if kind == 'r':
    for turn in range(3):
      tool = box('gap', (0.9, 0.1, 0.24), (0, 0, 1.15), plain)
      tool.rotation_euler.z = math.pi * turn / 3
      tools.append(tool)
  elif kind == 'q':
    for turn in range(9):
      angle = 2 * math.pi * turn / 9
      tools.append(ball(0.06, (0.262 * math.cos(angle), 0.262 * math.sin(angle), 1.56)))
  elif kind == 'b':
    slit = box('slit', (0.3, 0.6, 0.036), (0.14, 0, 1.23), plain)
    slit.rotation_euler.y = math.radians(-52)
    tools.append(slit)
  elif kind == 'k':
    more.append(box('post', (0.09, 0.075, 0.36), (0, 0, 1.84), plain, 0.016))
    more.append(box('arms', (0.29, 0.075, 0.09), (0, 0, 1.88), plain, 0.016))
  elif kind == 'n':
    more.append(horse())
  cut(body, tools)
  bpy.context.view_layer.update()
  mesh = baked([body, *more])
  for thing in [body, *tools, *more]:
    bpy.data.objects.remove(thing, do_unlink=True)
  return mesh


def light(at, size, power, colour='#ffffff', to=(0, 0, 0)):
  lamp = bpy.data.lights.new('light', 'AREA')
  lamp.size, lamp.energy, lamp.color = size, power, rgb(colour)[:3]
  thing = bpy.data.objects.new('light', lamp)
  thing.location = at
  thing.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
  bpy.context.collection.objects.link(thing)


def build():
  bpy.ops.wm.read_factory_settings(use_empty=True)
  plain = bpy.data.materials.new('plain')
  maple, walnut = wood('maple', '#c99b62', '#e8c793'), wood('walnut', '#4a2a17', '#7a4a2b')
  frame = wood('frame', '#2b160c', '#54301b', grain=6)
  inlay = wood('inlay', '#c99b62', '#e8c793', grain=20)
  sides = {
    True: wood('boxwood', '#d9ad6c', '#f0d3a0', roughness=0.26, grain=7, lacquer=0.6),
    False: wood('ebony', '#1a110d', '#3a251b', roughness=0.28, grain=7, lacquer=0.6),
  }

  for file in range(8):
    for rank in range(8):
      material = maple if (file + rank) % 2 else walnut
      box('square', (0.998, 0.998, 0.2), (file - 3.5, rank - 3.5, -0.1), material, 0.004)
  # A thin light line, then the frame with the letters and the numbers.
  for turn in range(4):
    angle = math.pi / 2 * turn
    for size, away, high, material, bevel in (
      ((8.1, 0.05, 0.2), 4.025, -0.098, inlay, 0.004),
      ((9.35, 0.65, 0.42), 4.375, -0.19, frame, 0.05),
    ):
      # The boards' grain runs along y, so they are made lying that way.
      length, width, thick = size
      if turn % 2:
        length -= 2 * width  # between the other two, not through them
      side = box('side', (width, length, thick), (0, 0, 0), material, bevel)
      side.location = (away * math.cos(angle), away * math.sin(angle), high)
      side.rotation_euler.z = angle
  for i in range(8):
    for text, at in (('abcdefgh'[i], (i - 3.5, -4.36)), (str(i + 1), (-4.36, i - 3.5))):
      letter = bpy.data.curves.new('letter', 'FONT')
      letter.body, letter.size, letter.extrude = text, 0.36, 0.002
      letter.align_x, letter.align_y = 'CENTER', 'CENTER'
      add('letter', letter, inlay, (*at, 0.022))

  meshes = {}
  tilt = random.Random(1858)
  for row, line in enumerate(OPERA.split('/')):
    file = 0
    for sign in line:
      if sign.isdigit():
        file += int(sign)
        continue
      kind, white = sign.lower(), sign.isupper()
      if kind not in meshes:
        meshes[kind] = piece(kind, plain)
      thing = add(sign, meshes[kind].copy(), sides[white], (file - 3.5, 3.5 - row, 0))
      # Nobody puts a piece down dead straight.
      thing.location.x += tilt.uniform(-0.035, 0.035)
      thing.location.y += tilt.uniform(-0.035, 0.035)
      turned = {'n': -32, 'b': -60}.get(kind, 0)
      thing.rotation_euler.z = math.radians(turned + tilt.uniform(-9, 9))
      file += 1

  light((-10, -1, 9), 3.5, 1500, '#fff1dc')
  light((9, -6, 8), 6, 420, '#dfe9ff')
  light((3, 12, 6), 5, 700, '#ffe3bd')
  world = bpy.data.worlds.new('room')
  world.use_nodes = True
  world.node_tree.nodes['Background'].inputs[0].default_value = rgb('#8f98a3')
  world.node_tree.nodes['Background'].inputs[1].default_value = 0.35
  bpy.context.scene.world = world

  eye = bpy.data.cameras.new('eye')
  eye.lens = 62
  camera = bpy.data.objects.new('eye', eye)
  camera.location = (0, -9.6, 17)
  look = Vector((0, 0.1, 0.1)) - camera.location
  camera.rotation_euler = look.to_track_quat('-Z', 'Y').to_euler()
  bpy.context.collection.objects.link(camera)
  bpy.context.scene.camera = camera


def render(share):
  scene = bpy.context.scene
  scene.render.engine = 'CYCLES'
  scene.cycles.device = 'CPU'
  scene.cycles.samples = max(24, int(SAMPLES * share))
  scene.cycles.use_denoising = True
  scene.render.film_transparent = True
  scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
  scene.render.resolution_percentage = int(100 * share)
  scene.view_settings.view_transform = 'AgX'
  scene.view_settings.look = 'AgX - Medium High Contrast'
  scene.render.image_settings.color_mode = 'RGBA'
  with tempfile.TemporaryDirectory() as folder:
    scene.render.filepath = os.path.join(folder, 'board.png')
    bpy.ops.render.render(write_still=True)
    picture = Image.open(scene.render.filepath)
    picture.crop(picture.getbbox()).save(OUT, quality=86, method=6)
  print(OUT, os.path.getsize(OUT) // 1024, 'KB')


if __name__ == '__main__':
  build()
  render(float(sys.argv[1]) if len(sys.argv) > 1 else 1.0)
