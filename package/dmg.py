# dmgbuild's settings for the Mac disk image. Run it with package/build-dmg.sh.
import os

here = defines["here"]
app = "Family School Hub.app"
help_file = "READ ME FIRST.txt"
files = [
    (os.path.join(here, "release", app), app),
    (os.path.join(here, "package", "READ ME FIRST (Mac app).txt"), help_file),
]
symlinks = {"Applications": "/Applications"}
format = "ULFO"
filesystem = "APFS"
icon = os.path.join(here, "package", "icon.icns")
background = os.path.join(here, "package", "dmg-background.tiff")
window_rect = ((200, 200), (680, 620))
icon_size = 96
text_size = 13
icon_locations = {app: (190, 172), "Applications": (490, 172), help_file: (140, 475)}
