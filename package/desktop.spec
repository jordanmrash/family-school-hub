# PyInstaller recipe for the desktop app. Run it with package/build-app.sh.
import os
import sys

here = os.path.dirname(SPECPATH)
sys.path.insert(0, os.path.join(here, "sync"))
from appdir import VERSION

MAC = sys.platform == "darwin"
a = Analysis([os.path.join(here, "sync", "desktop.py")], pathex=[os.path.join(here, "sync")],
             datas=[(os.path.join(here, "web"), "web"), (os.path.join(here, "LICENSE"), ".")], hiddenimports=["app", "main"], excludes=["tkinter", "pytest"])
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="Family School Hub", console=False,
          icon=os.path.join(SPECPATH, "icon.icns" if MAC else "icon.ico"))
folder = COLLECT(exe, a.binaries, a.datas, name="Family School Hub")
if MAC:
    BUNDLE(folder, name="Family School Hub.app", icon=os.path.join(SPECPATH, "icon.icns"), bundle_identifier="com.familyschoolhub.desktop",
           version=VERSION, info_plist={"NSHumanReadableCopyright": "Copyright © 2026 Jordan Rash", "NSHighResolutionCapable": True, "LSMinimumSystemVersion": "13.0", "LSArchitecturePriority": ["arm64"]})
