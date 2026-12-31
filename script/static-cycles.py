"""Blender-only entry point for the render-static CLI."""
import sys
import bpy
from mathutils import Vector

w,h,samples,path,kind = sys.argv[sys.argv.index('--')+1:]
scene = bpy.context.scene
if kind == 'fixture':
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0
    bpy.ops.mesh.primitive_torus_add(major_segments=256,minor_segments=96,
        major_radius=1,minor_radius=.18,rotation=(.97,.17,-.54))
    obj = bpy.context.object
    bpy.ops.object.shade_smooth()
    mat = bpy.data.materials.new('Graphite')
    mat.use_nodes = True
    shader = mat.node_tree.nodes['Principled BSDF']
    shader.inputs['Metallic'].default_value = .84
    shader.inputs['Roughness'].default_value = .23
    obj.data.materials.append(mat)
    bpy.ops.object.camera_add(location=(0,0,5))
    scene.camera = bpy.context.object
    scene.camera.data.type = 'ORTHO'
    scene.camera.data.ortho_scale = 2.8*max(int(w),int(h))/min(int(w),int(h))
    for pos,power,width in [((-2,2,3),280,3),((2,-1,1),95,1)]:
        bpy.ops.object.light_add(type='AREA',location=pos)
        lamp = bpy.context.object
        lamp.rotation_euler = (-Vector(pos)).to_track_quat('-Z','Y').to_euler()
        lamp.data.energy = power
        lamp.data.size = width
        lamp.data.shape = 'RECTANGLE'
        lamp.data.size_y = .3

render = scene.render
render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = int(samples)
scene.cycles.use_denoising = False
render.resolution_x,render.resolution_y = int(w),int(h)
render.resolution_percentage = 100
render.pixel_aspect_x = render.pixel_aspect_y = 1
render.use_border = render.use_multiview = False
render.use_compositing = render.use_sequencer = False
render.film_transparent = False
render.dither_intensity = 0
render.image_settings.file_format = 'PNG'
render.image_settings.color_mode = 'BW'
render.image_settings.color_depth = '8'
render.filepath = path
bpy.ops.render.render(write_still=True)
