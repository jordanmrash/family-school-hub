# dmgbuild's settings for the Mac disk image. Run it with package/build-dmg.sh.
import os

here = defines["here"]
app = "Family School Hub.app"
help_file = "If it won’t open.txt"
files = [os.path.join(here, "release", app), os.path.join(here, "package", help_file)]
symlinks = {"Applications": "/Applications"}
format = "ULFO"
filesystem = "APFS"
icon = os.path.join(here, "package", "icon.icns")
background = os.path.join(here, "package", "dmg-background.tiff")
window_rect = ((200, 200), (640, 440))
icon_size = 96
text_size = 13
icon_locations = {app: (170, 205), "Applications": (470, 205), help_file: (320, 325)}
