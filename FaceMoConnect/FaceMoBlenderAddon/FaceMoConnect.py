bl_info = {
    "name": "FaceMo Connect",
    "author": "Kawshal",
    "version": (1, 1, 0),
    "blender": (3, 6, 0),
    "location": "View3D > Sidebar > FaceMo",
    "description": "FaceMo Desktop ↔ Blender live facial mocap (ARP bone workflow)",
    "category": "Animation",
}

import bpy
import socket
import threading
import time
import json
import math
import mathutils
import struct

from bpy.types import Panel, Operator, PropertyGroup
from bpy.props import (
    PointerProperty,
    StringProperty,
    BoolProperty,
    IntProperty,
    FloatProperty,
)

# ============================================================
# GLOBAL RUNTIME
# ============================================================

_server_thread = None
_stop_flag = False
_last_data = {}
_data_lock = threading.Lock()

# ============================================================
# RIG LIMITS
# ============================================================

def rad(deg):
    return math.radians(deg)

def get_limits():
    # (BoneProp, Channel, Axis, (Min, Neu, Max), Mode)
    return [
        # 1) Head
        ("bone_head", "headPitch", 0, (-rad(63.444), 0, rad(47.722)), 'rot'),
        ("bone_head", "headYaw",   2, (-rad(48.601), 0, rad(56.283)), 'rot'),
        ("bone_head", "headRoll",  1, (-rad(20),     0, rad(20)),     'rot'),
        # 2) Eye Target
        # Limits were weirdly asymmetric. Setting standard symmetric box.
        # Range +/- 0.05m is usually enough for eye targets.
        ("bone_eye_target", "eyeLookUD", 1, (-0.05, 0, 0.05), 'loc'),
        ("bone_eye_target", "eyeLookLR", 2, (-0.05, 0, 0.05), 'loc'),
        # 3) Jaw
        ("bone_jaw", "jawOpen", 2, (0, 0, 0.016562), 'loc'),
        ("bone_jaw", "jawLR",   0, (-0.008478, 0, 0.008478), 'loc'),
        # 4) Eyelids
        # User screenshot: Top Lid Z = -0.022 (Closed), Bot Lid Z = 0.009 (Closed)
        ("bone_lid_top_l", "blink_L",    2, (0, 0, -0.0223), 'loc'),
        ("bone_lid_top_r", "blink_R",    2, (0, 0, -0.0223), 'loc'),
        ("bone_lid_bot_l", "lidLower_L", 2, (0, 0, 0.0093), 'loc'),
        ("bone_lid_bot_r", "lidLower_R", 2, (0, 0, 0.0093), 'loc'),
        # 5) Smile
        # User Screenshot: Y=0.0057, Z=-0.0097
        ("bone_smile_l", "smile_L", 1, (0, 0, 0.006),  'loc'),
        ("bone_smile_l", "smile_L", 2, (0, 0, -0.010), 'loc'),
        ("bone_smile_r", "smile_R", 1, (0, 0, 0.006),  'loc'),
        ("bone_smile_r", "smile_R", 2, (0, 0, -0.010), 'loc'),
        # 6-10) Others
        ("bone_lips_top",       "upperLipUp",   1, (0, 0, 0.00561),   'loc'),
        ("bone_lips_top_01_l",  "upperLipUp",   1, (0, 0, 0.007617),  'loc'),
        ("bone_lips_top_01_r",  "upperLipUp",   1, (0, 0, 0.007617),  'loc'),
        ("bone_lips_bot",       "lowerLipDown", 1, (0, 0, -0.008708), 'loc'),
        ("bone_lips_bot_l",     "lowerLipDown", 1, (0, 0, -0.009201), 'loc'),
        ("bone_lips_bot_r",     "lowerLipDown", 1, (0, 0, -0.009201), 'loc'),
        ("bone_lips_bot_01_l",  "lowerLipDown", 1, (0, 0, -0.008051), 'loc'),
        ("bone_lips_bot_01_r",  "lowerLipDown", 1, (0, 0, -0.008051), 'loc'),
        ("bone_chin_01",        "chin01",       2, (0, 0, -0.002761 * 2), 'loc'),
        ("bone_chin_02",        "chin02",       2, (0, 0, -0.004925), 'loc'),
        ("bone_nose",           "noseLift",     2, (0, 0, 0.001183),  'loc'),
        # Standardize Brow limits (symmetric)
        # User Screenshot: Y=0.009
        ("bone_brow_l",         "browUp_L",     1, (-0.009, 0, 0.009), 'loc'),
        ("bone_brow_r",         "browUp_R",     1, (-0.009, 0, 0.009), 'loc'),
    ]

# ============================================================
# PROPERTY GROUP
# ============================================================

class FACEMO_Properties(PropertyGroup):

    # Rig
    rig: PointerProperty(
        name="Rig",
        type=bpy.types.Object,
        description="Select ARP Face Rig (Armature)",
    )

    # Connection
    ip: StringProperty(name="IP", default="127.0.0.1")
    port: IntProperty(name="Port", default=9000, min=1, max=65535)

    is_running: BoolProperty(default=False)
    connected: BoolProperty(default=False)
    last_packet_time: FloatProperty(default=0.0)

    # Options
    smoothing: FloatProperty(name="Smoothing", default=0.3, min=0.0, max=1.0)
    scale: FloatProperty(name="Motion Scale", default=1.0, min=0.1, max=100.0)
    record_keys: BoolProperty(name="Record Keyframes", default=False)
    
    # Debug
    debug_val: StringProperty(name="Debug Val", default="")

    # ARP bones (PRIMARY)
    bone_head: StringProperty(name="Head", default="c_head.x")
    bone_eye_target: StringProperty(name="Eye Target", default="c_eye_target.x")
    bone_jaw: StringProperty(name="Jaw", default="c_jawbone.x")

    bone_lid_top_l: StringProperty(name="Lid Top L", default="c_eyelid_top.l")
    bone_lid_top_r: StringProperty(name="Lid Top R", default="c_eyelid_top.r")
    bone_lid_bot_l: StringProperty(name="Lid Bot L", default="c_eyelid_bot.l")
    bone_lid_bot_r: StringProperty(name="Lid Bot R", default="c_eyelid_bot.r")

    bone_brow_l: StringProperty(name="Brow L", default="c_eyebrow_full.l")
    bone_brow_r: StringProperty(name="Brow R", default="c_eyebrow_full.r")

    bone_smile_l: StringProperty(name="Smile L", default="c_lips_smile.l")
    bone_smile_r: StringProperty(name="Smile R", default="c_lips_smile.r")

    # Secondary / Derived
    bone_lips_top: StringProperty(name="Upper Lip", default="c_lips_top.x")
    bone_lips_top_01_l: StringProperty(name="Upper Lip 01 L", default="c_lips_top_01.l")
    bone_lips_top_01_r: StringProperty(name="Upper Lip 01 R", default="c_lips_top_01.r")

    bone_lips_bot: StringProperty(name="Lower Lip", default="c_lips_bot.x")
    bone_lips_bot_l: StringProperty(name="Lower Lip L", default="c_lips_bot.l")
    bone_lips_bot_r: StringProperty(name="Lower Lip R", default="c_lips_bot.r")
    bone_lips_bot_01_l: StringProperty(name="Lower Lip 01 L", default="c_lips_bot_01.l")
    bone_lips_bot_01_r: StringProperty(name="Lower Lip 01 R", default="c_lips_bot_01.r")

    bone_chin_01: StringProperty(name="Chin 01", default="c_chin_01.x")
    bone_chin_02: StringProperty(name="Chin 02", default="c_chin_02.x")
    
    bone_nose: StringProperty(name="Nose", default="c_nose_02.x")


# ============================================================
# TCP SERVER (BACKGROUND THREAD)
# ============================================================

def facemo_server_loop(context):
    global _stop_flag, _last_data

    props = context.scene.facemo_props

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    try:
        sock.bind((props.ip, props.port))
        sock.listen(1)
        sock.settimeout(0.5)
    except Exception as e:
        print("FaceMo server error:", e)
        return

    while not _stop_flag:
        try:
            conn, addr = sock.accept()
            # conn.settimeout(0.5) # keep timeout short for responsive stop
            
            # Helper to read N bytes exactly
            def recv_exact(n):
                buf = bytearray()
                while len(buf) < n:
                    chunk = conn.recv(n - len(buf))
                    if not chunk:
                        return None
                    buf.extend(chunk)
                return buf

            while not _stop_flag:
                try:
                    # 1. Read 4 bytes length
                    header = recv_exact(4)
                    if not header:
                        break
                    
                    (length,) = struct.unpack(">I", header)
                    
                    # Safety cap check (e.g. 2MB)
                    if length > 2 * 1024 * 1024: 
                        break
                        
                    # 2. Read payload
                    payload = recv_exact(length)
                    if not payload:
                        break
                        
                    # 3. Decode JSON
                    try:
                        # Protocol uses compact json
                        j = json.loads(payload.decode("utf-8"))
                        if "channels" in j:
                            with _data_lock:
                                _last_data = j
                    except Exception:
                        pass

                except socket.timeout:
                    pass
                except Exception as e:
                    print("FaceMo loop error (continuing):", e)
                    # Don't break, just reset buffer or continue
                    pass

            try:
                conn.close()
            except:
                pass

        except socket.timeout:
            pass
        except Exception:
            break

    sock.close()


# ============================================================
# MOTION UPDATE
# ============================================================

def remap(val, min_out, neu_out, max_out):
    if val >= 0:
        return neu_out + val * (max_out - neu_out)
    else:
        return neu_out + abs(val) * (min_out - neu_out)

def update_rig():
    if not bpy.context.scene or not hasattr(bpy.context.scene, "facemo_props"):
        return None
    props = bpy.context.scene.facemo_props
    if not props.is_running:
        return None

    now = time.time()
    data = {}
    with _data_lock:
        data = _last_data

    if not data:
        props.connected = False
        return 0.033

    ts = data.get("ts_ms", 0) / 1000.0
    if now - ts < 2.0:
        props.connected = True
    else:
        props.connected = False
        return 0.033

    rig = props.rig
    if not rig:
        return 0.033

    channels = data.get("channels", {})
    if not channels:
        return 0.033

    specs = get_limits()
    pb = rig.pose.bones
    alpha = 1.0 - props.smoothing
    alpha = max(0.01, min(1.0, alpha))
    scale = props.scale
    
    # Debug value (show Jaw Open)
    jv = channels.get("jawOpen", 0.0)
    props.debug_val = f"Jaw: {jv:.3f}"
    
    record = props.record_keys
    frame = bpy.context.scene.frame_current

    for prop_name, chan, axis, limits, mode in specs:
        bn = getattr(props, prop_name, "")
        if bn and bn in pb:
            bone = pb[bn]
            val = channels.get(chan, 0.0)
            
            # Apply scale to the delta from neutral
            # remap returns absolute target value.
            # But the limits are absolute offsets from rest (usually).
            # ARP control bones: 0 is neutral. 
            # So we scale the RESULT.
            
            target = remap(val, *limits) * scale
            
            if mode == 'loc':
                cur = bone.location[axis]
                bone.location[axis] = cur * (1-alpha) + target * alpha
                if record:
                    bone.keyframe_insert("location", index=axis, frame=frame)
            else:
                if bone.rotation_mode != 'XYZ': bone.rotation_mode = 'XYZ'
                cur = bone.rotation_euler[axis]
                bone.rotation_euler[axis] = cur * (1-alpha) + target * alpha
                if record:
                    bone.keyframe_insert("rotation_euler", index=axis, frame=frame)
    
    return 0.016



# ============================================================
# OPERATORS
# ============================================================

class FACEMO_OT_AutoDetectRig(Operator):
    bl_idname = "facemo.auto_detect_rig"
    bl_label = "Auto Detect ARP Bones"

    def execute(self, context):
        props = context.scene.facemo_props
        rig = props.rig

        if not rig or rig.type != "ARMATURE":
            self.report({"ERROR"}, "Select a valid armature first")
            return {"CANCELLED"}

        bones = rig.pose.bones

        def find(name):
            return name if name in bones else ""

        props.bone_head = find("c_head.x")
        props.bone_eye_target = find("c_eye_target.x")
        props.bone_jaw = find("c_jawbone.x")

        props.bone_lid_top_l = find("c_eyelid_top.l")
        props.bone_lid_top_r = find("c_eyelid_top.r")
        props.bone_lid_bot_l = find("c_eyelid_bot.l")
        props.bone_lid_bot_r = find("c_eyelid_bot.r")

        props.bone_brow_l = find("c_eyebrow_full.l")
        props.bone_brow_r = find("c_eyebrow_full.r")

        props.bone_smile_l = find("c_lips_smile.l")
        props.bone_smile_l = find("c_lips_smile.l")
        props.bone_smile_r = find("c_lips_smile.r")

        # Secondary
        props.bone_lips_top = find("c_lips_top.x")
        props.bone_lips_top_01_l = find("c_lips_top_01.l")
        props.bone_lips_top_01_r = find("c_lips_top_01.r")
        
        props.bone_lips_bot = find("c_lips_bot.x")
        props.bone_lips_bot_l = find("c_lips_bot.l")
        props.bone_lips_bot_r = find("c_lips_bot.r")
        props.bone_lips_bot_01_l = find("c_lips_bot_01.l")
        props.bone_lips_bot_01_r = find("c_lips_bot_01.r")

        props.bone_chin_01 = find("c_chin_01.x")
        props.bone_chin_02 = find("c_chin_02.x")
        
        props.bone_nose = find("c_nose_02.x")

        self.report({"INFO"}, "ARP bones detected from selected rig")
        return {"FINISHED"}


class FACEMO_OT_StartLive(Operator):
    bl_idname = "facemo.start_live"
    bl_label = "Start Live"

    def execute(self, context):
        global _server_thread, _stop_flag

        props = context.scene.facemo_props

        if props.is_running:
            return {"FINISHED"}

        _stop_flag = False
        props.is_running = True
        props.connected = False
        props.last_packet_time = 0.0

        _server_thread = threading.Thread(
            target=facemo_server_loop,
            args=(context,),
            daemon=True,
        )
        _server_thread.start()
        
        if not bpy.app.timers.is_registered(update_rig):
            bpy.app.timers.register(update_rig)

        self.report({"INFO"}, "FaceMo server started")
        return {"FINISHED"}


class FACEMO_OT_StopLive(Operator):
    bl_idname = "facemo.stop_live"
    bl_label = "Stop Live"

    def execute(self, context):
        global _stop_flag

        props = context.scene.facemo_props
        _stop_flag = True

        props.is_running = False
        props.connected = False
        
        if bpy.app.timers.is_registered(update_rig):
            bpy.app.timers.unregister(update_rig)

        self.report({"INFO"}, "FaceMo server stopped")
        return {"FINISHED"}


# ============================================================
# UI PANEL
# ============================================================

class FACEMO_PT_MainPanel(Panel):
    bl_label = "FaceMo Connect"
    bl_idname = "FACEMO_PT_MainPanel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "FaceMo"

    def draw(self, context):
        layout = self.layout
        props = context.scene.facemo_props

        # STATUS
        box = layout.box()
        box.label(text="Status", icon="INFO")
        if props.connected:
            box.label(text="● Connected", icon="LINKED")
        else:
            box.label(text="○ Disconnected", icon="UNLINKED")

        # RIG
        box = layout.box()
        box.label(text="Rig Selection", icon="ARMATURE_DATA")
        box.prop(props, "rig")
        box.operator("facemo.auto_detect_rig", icon="VIEWZOOM")

        # CONNECTION
        box = layout.box()
        box.label(text="Connection", icon="PLUGIN")
        box.prop(props, "ip")
        box.prop(props, "port")

        if not props.is_running:
            box.operator("facemo.start_live", icon="PLAY")
        else:
            box.operator("facemo.stop_live", icon="PAUSE")

        # OPTIONS
        box = layout.box()
        box.label(text="Options", icon="SETTINGS")
        box.prop(props, "smoothing")
        box.prop(props, "scale")
        box.prop(props, "record_keys")
        
        # Debug
        if props.is_running:
             box.label(text=props.debug_val)

        # MAPPING
        box = layout.box()
        box.label(text="Bone Mapping", icon="BONE_DATA")

        col = box.column(align=True)
        col.prop(props, "bone_head")
        col.prop(props, "bone_eye_target")
        col.prop(props, "bone_jaw")

        col.separator()
        col.prop(props, "bone_lid_top_l")
        col.prop(props, "bone_lid_top_r")
        col.prop(props, "bone_lid_bot_l")
        col.prop(props, "bone_lid_bot_r")

        col.separator()
        col.prop(props, "bone_brow_l")
        col.prop(props, "bone_brow_r")

        col.separator()
        col.prop(props, "bone_smile_l")  # Keep only one
        col.prop(props, "bone_smile_r")

        col.separator()
        col.label(text="Lips & Chin")
        col.prop(props, "bone_lips_top")
        col.prop(props, "bone_lips_top_01_l")
        col.prop(props, "bone_lips_top_01_r")
        
        col.prop(props, "bone_lips_bot")
        col.prop(props, "bone_lips_bot_l")
        col.prop(props, "bone_lips_bot_r")
        col.prop(props, "bone_lips_bot_01_l")
        col.prop(props, "bone_lips_bot_01_r")

        col.prop(props, "bone_chin_01")
        col.prop(props, "bone_chin_02")
        
        col.separator()
        col.prop(props, "bone_nose")


# ============================================================
# REGISTER
# ============================================================

classes = (
    FACEMO_Properties,
    FACEMO_OT_AutoDetectRig,
    FACEMO_OT_StartLive,
    FACEMO_OT_StopLive,
    FACEMO_PT_MainPanel,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.facemo_props = PointerProperty(type=FACEMO_Properties)

def unregister():
    global _stop_flag
    _stop_flag = True

    del bpy.types.Scene.facemo_props
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)

if __name__ == "__main__":
    register()
