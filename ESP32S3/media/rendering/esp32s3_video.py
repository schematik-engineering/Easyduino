"""Render a cel-shaded orthographic explosion of the Easyduino ESP32-S3.

Export the board first:

    kicad-cli pcb export glb --force \
        --output ESP32S3/media/rendering/easyduino_esp32s3.glb \
        --include-tracks --include-pads --include-zones \
        --include-silkscreen --include-soldermask --subst-models \
        ESP32S3/Easyduino_ESP32S3.kicad_pcb

Render review stills:

    /Applications/Blender.app/Contents/MacOS/Blender -b -noaudio \
        --python ESP32S3/media/rendering/esp32s3_video.py -- --preview

Render a 640x360 motion draft:

    /Applications/Blender.app/Contents/MacOS/Blender -b -noaudio \
        --python ESP32S3/media/rendering/esp32s3_video.py -- --draft

Render the final 1920x1080, 30 fps, 12-second H.264 video:

    /Applications/Blender.app/Contents/MacOS/Blender -b -noaudio \
        --python ESP32S3/media/rendering/esp32s3_video.py

The camera angle and board stay fixed while all top-level reference-designator
groups move. Complex models such as U1 remain intact as single assemblies.
"""

import subprocess
import sys
from pathlib import Path

import bpy
from mathutils import Vector


HERE = Path(__file__).resolve().parent
GLB = HERE / "easyduino_esp32s3.glb"
OUTPUT = HERE / "easyduino_esp32s3_exploded.mp4"
PREVIEW_DIR = HERE / "preview"
PREVIEW = "--preview" in sys.argv
DRAFT = "--draft" in sys.argv

FPS = 30
F_START = 1
F_HOLD_IN = 45
F_EXPLODE = 105
F_END = 360

LIFT_BASE = 3.5
LIFT_STEP = 0.85
RADIAL = 0.14


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def descendants(root):
    return [root, *root.children_recursive]


def world_bounds(root):
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    found = False
    for obj in descendants(root):
        if obj.type != "MESH":
            continue
        found = True
        for corner in obj.bound_box:
            point = obj.matrix_world @ Vector(corner)
            lo = Vector(map(min, lo, point))
            hi = Vector(map(max, hi, point))
    if not found:
        return Vector((0, 0, 0)), Vector((0, 0, 0))
    return lo, hi


def import_board():
    if not GLB.exists():
        raise FileNotFoundError(f"{GLB} does not exist; export it from KiCad first")

    bpy.ops.import_scene.gltf(filepath=str(GLB))
    rig = bpy.data.objects.new("EasyduinoRig", None)
    bpy.context.scene.collection.objects.link(rig)
    for obj in list(bpy.context.scene.objects):
        if obj.parent is None and obj is not rig:
            obj.parent = rig

    # KiCad GLB coordinates are metres. Work in millimetres and centre the board.
    rig.scale = (1000.0,) * 3
    bpy.context.view_layer.update()
    lo, hi = world_bounds(rig)
    rig.location -= (lo + hi) / 2
    bpy.context.view_layer.update()
    return rig, hi - lo


def input_value(shader, name, value):
    socket = shader.inputs.get(name)
    if socket is not None:
        socket.default_value = value


def material(name, color, *, metallic=0.0, roughness=0.4, coat=0.0):
    result = bpy.data.materials.new(name)
    result.use_nodes = True
    nodes = result.node_tree.nodes
    links = result.node_tree.links
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    input_value(shader, "Base Color", (*color, 1.0))
    input_value(shader, "Metallic", metallic)
    input_value(shader, "Roughness", roughness)
    input_value(shader, "Coat Weight", coat)
    input_value(shader, "Coat Roughness", min(0.3, roughness))
    links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    result.diffuse_color = (*color, 1.0)
    return result


def toon_material(source):
    """Replace a material with three stepped, light-reactive color bands."""
    if source.get("easyduino_toon"):
        return

    base = Vector(source.diffuse_color[:3])
    if source.use_nodes:
        for node in source.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                color = node.inputs.get("Base Color")
                if color is not None and not color.is_linked:
                    base = Vector(color.default_value[:3])
                break

    def band(multiplier, lift=0.0):
        return tuple(min(1.0, max(0.0, value * multiplier + lift)) for value in base)

    source.use_nodes = True
    nodes = source.node_tree.nodes
    links = source.node_tree.links
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    diffuse = nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.inputs["Color"].default_value = (*base, 1.0)
    diffuse.inputs["Roughness"].default_value = 0.72
    to_rgb = nodes.new("ShaderNodeShaderToRGB")
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements.remove(ramp.color_ramp.elements[1])
    dark = ramp.color_ramp.elements[0]
    dark.position = 0.0
    dark.color = (*band(0.34), 1.0)
    middle = ramp.color_ramp.elements.new(0.36)
    middle.color = (*band(0.76, 0.01), 1.0)
    light = ramp.color_ramp.elements.new(0.68)
    light.color = (*band(1.12, 0.025), 1.0)
    links.new(diffuse.outputs["BSDF"], to_rgb.inputs["Shader"])
    links.new(to_rgb.outputs["Color"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], output.inputs["Surface"])
    source.diffuse_color = (*base, 1.0)
    source["easyduino_toon"] = True


def toonify(root):
    materials = {
        slot.material
        for obj in descendants(root)
        if obj.type == "MESH"
        for slot in obj.material_slots
        if slot.material is not None
    }
    for surface in materials:
        toon_material(surface)
    print(f"[esp32s3_video] toon materials: {len(materials)}")


def srgb_channel(value):
    value /= 255.0
    if value <= 0.04045:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


def assign_material(obj, replacement):
    obj.data.materials.clear()
    obj.data.materials.append(replacement)


def apply_board_materials(root):
    orange = material(
        "PCBWayOrange_D25002",
        tuple(srgb_channel(value) for value in (0xD2, 0x50, 0x02)),
        roughness=0.30,
        coat=0.16,
    )
    silk = material("SilkscreenWhite", (0.92, 0.92, 0.92), roughness=0.55)
    enig = material(
        "ENIGGold", (0.62, 0.34, 0.035), metallic=0.92,
        roughness=0.20, coat=0.12,
    )
    substrate = material("FR4Core", (0.055, 0.025, 0.012), roughness=0.62)

    counts = {"soldermask": 0, "silkscreen": 0, "conductor": 0, "pcb": 0}
    for obj in descendants(root):
        if obj.type != "MESH":
            continue
        name = obj.data.name.lower()
        if "easyduino_esp32s3_soldermask" in name:
            assign_material(obj, orange)
            counts["soldermask"] += 1
        elif "easyduino_esp32s3_silkscreen" in name:
            assign_material(obj, silk)
            counts["silkscreen"] += 1
        elif (
            "easyduino_esp32s3_copper" in name
            or "easyduino_esp32s3_pad" in name
        ):
            assign_material(obj, enig)
            counts["conductor"] += 1
        elif "easyduino_esp32s3_pcb" in name:
            assign_material(obj, substrate)
            counts["pcb"] += 1

    if counts != {"soldermask": 2, "silkscreen": 1, "conductor": 2, "pcb": 1}:
        raise RuntimeError(f"unexpected exported board-layer meshes: {counts}")
    print(f"[esp32s3_video] board materials: {counts}")


def is_board_layer(obj):
    if obj.type == "MESH":
        name = obj.data.name.lower()
        if name.startswith("easyduino_esp32s3_"):
            return True
    return any(is_board_layer(child) for child in obj.children)


def component_groups(rig):
    parts = []
    for child in rig.children:
        if child.type == "EMPTY" and any(
            is_board_layer(descendant) for descendant in child.children
        ):
            parts.extend(
                descendant
                for descendant in child.children
                if not is_board_layer(descendant)
            )
        elif not is_board_layer(child):
            parts.append(child)

    def footprint_area(obj):
        lo, hi = world_bounds(obj)
        return max(hi.x - lo.x, 0.01) * max(hi.y - lo.y, 0.01)

    parts.sort(key=footprint_area)
    return parts


def action_curves(obj):
    action = obj.animation_data.action
    if hasattr(action, "fcurves"):
        return action.fcurves
    bag = action.layers[0].strips[0].channelbag(obj.animation_data.action_slot)
    return bag.fcurves


def ease(obj, *, linear=False):
    if not obj.animation_data or not obj.animation_data.action:
        return
    for curve in action_curves(obj):
        for point in curve.keyframe_points:
            point.interpolation = "LINEAR" if linear else "BEZIER"
            if not linear:
                point.easing = "EASE_IN_OUT"
                point.handle_left_type = "AUTO_CLAMPED"
                point.handle_right_type = "AUTO_CLAMPED"


def animate_components(parts):
    for rank, obj in enumerate(parts):
        home = obj.location.copy()
        centre = obj.matrix_world.translation
        outward = Vector((centre.x, centre.y, 0.0)) * RADIAL
        lift = Vector((0.0, 0.0, LIFT_BASE + rank * LIFT_STEP))
        exploded = home + (outward + lift) / 1000.0

        for frame, location in (
            (F_START, home),
            (F_HOLD_IN, home),
            (F_EXPLODE, exploded),
            (F_END, exploded),
        ):
            obj.location = location
            obj.keyframe_insert("location", frame=frame)
        obj.location = home
        ease(obj)

    return LIFT_BASE + max(len(parts) - 1, 0) * LIFT_STEP


def add_plane(name, size, z, surface):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    plane = bpy.context.object
    plane.name = name
    plane.data.materials.append(surface)
    return plane


def studio(size):
    lo, _ = world_bounds(bpy.data.objects["EasyduinoRig"])
    floor_surface = material(
        "StudioFloor", (0.004, 0.008, 0.016),
        metallic=0.03, roughness=0.34, coat=0.12,
    )
    floor = add_plane(
        "StudioFloor",
        max(size.x, size.y) * 8.0,
        lo.z - 3.5,
        floor_surface,
    )
    world = bpy.data.worlds.new("StudioWorld")
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.012, 0.022, 0.040, 1.0)
    background.inputs["Strength"].default_value = 0.34
    bpy.context.scene.world = world


def make_aim(stack_height):
    aim = bpy.data.objects.new("ProductAim", None)
    bpy.context.scene.collection.objects.link(aim)
    aim.location = (0, 0, stack_height * 0.42)
    return aim


def camera(size, stack_height, aim):
    reach = max(size.x, size.y) * 2.25 + stack_height
    assembled_scale = max(size.x, size.y) * 1.65
    exploded_scale = assembled_scale + stack_height * 0.72

    data = bpy.data.cameras.new("HeroCamera")
    data.type = "ORTHO"
    obj = bpy.data.objects.new("HeroCamera", data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = (reach * 0.78, -reach, reach * 0.82)
    direction = aim.location - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    for frame, scale in (
        (F_START, assembled_scale),
        (F_HOLD_IN, assembled_scale),
        (F_EXPLODE, exploded_scale),
        (F_END, exploded_scale),
    ):
        data.ortho_scale = scale
        data.keyframe_insert("ortho_scale", frame=frame)
    ease(data)

    bpy.context.scene.camera = obj
    return obj, reach


def validate_fixed_scene(rig, camera_obj):
    if rig.animation_data is not None:
        raise RuntimeError("the PCB rig must not have animation data")
    if camera_obj.data.type != "ORTHO":
        raise RuntimeError("the hero camera must use orthographic projection")
    if camera_obj.animation_data is not None or camera_obj.constraints:
        raise RuntimeError("the camera transform must remain fixed and unconstrained")

    animated_paths = {
        curve.data_path for curve in action_curves(camera_obj.data)
    }
    if animated_paths != {"ortho_scale"}:
        raise RuntimeError(
            f"only camera ortho_scale may be animated, found {animated_paths}"
        )
    print("[esp32s3_video] fixed orthographic camera validated")


def area_light(name, location, energy, size, color, aim):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    obj.location = location
    bpy.context.scene.collection.objects.link(obj)
    track = obj.constraints.new("TRACK_TO")
    track.target = aim
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"


def lights(reach, aim):
    scale = reach * reach
    area_light(
        "SoftboxKey", (reach * 0.72, -reach * 0.82, reach * 1.08),
        scale * 10.0, reach * 0.95, (1.0, 0.90, 0.74), aim,
    )
    area_light(
        "CoolFill", (-reach * 0.90, -reach * 0.20, reach * 0.46),
        scale * 3.0, reach * 1.15, (0.42, 0.62, 1.0), aim,
    )
    area_light(
        "EdgeStrip", (reach * 0.10, reach * 0.92, reach * 0.70),
        scale * 6.0, reach * 0.62, (0.42, 0.75, 1.0), aim,
    )


def outlines():
    scene = bpy.context.scene
    scene.render.use_freestyle = True
    freestyle = bpy.context.view_layer.freestyle_settings
    freestyle.mode = "EDITOR"
    lineset = freestyle.linesets[0]
    lineset.select_silhouette = True
    lineset.select_border = True
    lineset.select_crease = True
    lineset.select_material_boundary = True
    lineset.select_external_contour = True
    lineset.select_edge_mark = False
    linestyle = bpy.data.linestyles.new("CelOutline")
    lineset.linestyle = linestyle
    linestyle.color = (0.004, 0.007, 0.012)
    linestyle.thickness = 1.35


def compositor():
    tree = bpy.data.node_groups.new("CelEdgeComposite", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    layers = tree.nodes.new("CompositorNodeRLayers")
    sobel = tree.nodes.new("CompositorNodeFilter")
    sobel.inputs["Type"].default_value = "Sobel"
    sobel.inputs["Factor"].default_value = 1.0
    invert = tree.nodes.new("CompositorNodeInvert")
    invert.inputs["Factor"].default_value = 1.0
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.15
    output = tree.nodes.new("NodeGroupOutput")
    tree.links.new(layers.outputs["Image"], sobel.inputs["Image"])
    tree.links.new(sobel.outputs["Image"], invert.inputs["Color"])
    tree.links.new(layers.outputs["Image"], mix.inputs["Color1"])
    tree.links.new(invert.outputs["Color"], mix.inputs["Color2"])
    tree.links.new(mix.outputs["Color"], output.inputs["Image"])
    bpy.context.scene.compositing_node_group = tree


def render_settings():
    scene = bpy.context.scene
    low_quality = PREVIEW or DRAFT
    engines = bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys()
    scene.render.engine = (
        "BLENDER_EEVEE_NEXT"
        if "BLENDER_EEVEE_NEXT" in engines
        else "BLENDER_EEVEE"
    )
    scene.eevee.taa_render_samples = 12 if DRAFT else (32 if PREVIEW else 128)
    if hasattr(scene.eevee, "use_raytracing"):
        scene.eevee.use_raytracing = not low_quality

    scene.render.resolution_x = 640 if DRAFT else (960 if PREVIEW else 1920)
    scene.render.resolution_y = 360 if DRAFT else (540 if PREVIEW else 1080)
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start = F_START
    scene.frame_end = F_END
    scene.render.film_transparent = False
    if hasattr(scene.render, "use_motion_blur"):
        scene.render.use_motion_blur = not PREVIEW

    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 1.00
    outlines()
    compositor()

    if PREVIEW:
        scene.render.image_settings.file_format = "PNG"
        return

    scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    scene.render.ffmpeg.audio_codec = "NONE"
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(
        PREVIEW_DIR / ".motion_transition.mp4"
        if DRAFT
        else HERE / ".easyduino_esp32s3_transition.mp4"
    )


def render():
    scene = bpy.context.scene
    if not PREVIEW:
        # Only frames 45–150 contain unique motion. Render that range once,
        # then extend its endpoint frames to build the two static holds.
        scene.frame_start = F_HOLD_IN
        scene.frame_end = F_EXPLODE
        transition = Path(scene.render.filepath)
        bpy.ops.render.render(animation=True)
        output = PREVIEW_DIR / "motion_draft.mp4" if DRAFT else OUTPUT
        start_hold = (F_HOLD_IN - F_START) / FPS
        end_hold = (F_END - F_EXPLODE) / FPS
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(transition),
                "-vf",
                (
                    f"tpad=start_mode=clone:start_duration={start_hold}:"
                    f"stop_mode=clone:stop_duration={end_hold},fps={FPS}"
                ),
                "-frames:v", str(F_END - F_START + 1),
                "-an", "-c:v", "libx264", "-crf", "16", "-preset", "slow",
                "-pix_fmt", "yuv420p", str(output),
            ],
            check=True,
        )
        transition.unlink()
        print(f"[esp32s3_video] wrote {output}")
        return

    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    frames = {
        "assembled": F_HOLD_IN,
        "mid_explosion": (F_HOLD_IN + F_EXPLODE) // 2,
        "exploded": F_EXPLODE,
    }
    for name, frame in frames.items():
        scene.frame_set(frame)
        scene.render.filepath = str(PREVIEW_DIR / f"{name}.png")
        bpy.ops.render.render(write_still=True)
        print(f"[esp32s3_video] wrote {name} at frame {frame}")


def main():
    if F_EXPLODE - F_HOLD_IN != 2 * FPS:
        raise RuntimeError("the component explosion must last exactly two seconds")
    clear()
    rig, size = import_board()
    apply_board_materials(rig)
    toonify(rig)
    parts = component_groups(rig)
    if len(parts) != 34:
        raise RuntimeError(
            f"expected 34 top-level component groups, found {len(parts)}: "
            f"{[obj.name for obj in parts]}"
        )
    print(f"[esp32s3_video] components: {[obj.name for obj in parts]}")
    stack_height = animate_components(parts)
    studio(size)
    aim = make_aim(stack_height)
    camera_obj, reach = camera(size, stack_height, aim)
    validate_fixed_scene(rig, camera_obj)
    lights(reach, aim)
    render_settings()
    render()


main()
