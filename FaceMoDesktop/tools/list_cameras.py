from facemo.core.camera.camera_manager import CameraManager

if __name__ == "__main__":
    cm = CameraManager(max_index_probe=10)
    cams = cm.list_cameras()
    for c in cams:
        print(f"[{c.index}] {c.name}")
