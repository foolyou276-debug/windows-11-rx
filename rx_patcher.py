import re, sys, struct, zlib
from pathlib import Path

root = Path(sys.argv[1])

def make_rx_icon_png(size: int) -> bytes:
    """Pure-Python crisp Dark Obsidian + Red & White 4-pane Windows 11 RX icon."""
    w = h = size
    pad = int(size * 0.20)
    gap = max(2, int(size * 0.06))
    mid = size // 2
    bg = (9, 9, 13, 255)        # #09090D
    red = (255, 30, 50, 255)    # #FF1E32
    white = (248, 250, 252, 255)# #F8FAFC
    rows = []
    for y in range(h):
        row = bytearray([0])
        for x in range(w):
            in_left = pad <= x < (mid - gap // 2)
            in_right = (mid + gap // 2) <= x < (w - pad)
            in_top = pad <= y < (mid - gap // 2)
            in_bot = (mid + gap // 2) <= y < (h - pad)
            if (in_left and in_top) or (in_right and in_bot):
                c = red
            elif (in_right and in_top) or (in_left and in_bot):
                c = white
            else:
                c = bg
            row.extend(c)
        rows.append(bytes(row))
    raw = b"".join(rows)
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")

# 1. Rebrand app_name everywhere: strings.xml, AndroidManifest.xml, app/build.gradle
for f in list(root.rglob("strings.xml")) + list(root.rglob("AndroidManifest.xml")) + list(root.rglob("build.gradle")):
    txt = f.read_text(encoding="utf-8", errors="ignore")
    new_txt = txt
    new_txt = re.sub(r'(<string\s+name="app_name"[^>]*>)[^<]+(</string>)', r'\1Windows 11 RX\2', new_txt)
    new_txt = re.sub(r'Winlator\s*Mali', 'Windows 11 RX', new_txt, flags=re.IGNORECASE)
    new_txt = re.sub(r'resValue\s+"string",\s*"app_name",\s*"[^"]+"', 'resValue "string", "app_name", "Windows 11 RX"', new_txt)
    new_txt = re.sub(r'versionName\s+"[^"]+"', 'versionName "1.0 RX-D7050"', new_txt)
    if new_txt != txt:
        f.write_text(new_txt, encoding="utf-8")
        print("Rebranded text in:", f)

# 2. Replace all launcher PNG/WebP icons with Windows 11 RX Red & White icon
size_map = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}
for img in root.rglob("ic_launcher*.png"):
    sz = 192
    for k, v in size_map.items():
        if k in str(img.parent):
            sz = v
            break
    img.write_bytes(make_rx_icon_png(sz))
    print("Replaced icon:", img)

# Replace adaptive icon foreground vector if present
rx_vector = '''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp" android:height="108dp"
    android:viewportWidth="108" android:viewportHeight="108">
    <path android:fillColor="#09090D" android:pathData="M0,0h108v108h-108z"/>
    <path android:fillColor="#FF1E32" android:pathData="M24,24h26v26h-26z"/>
    <path android:fillColor="#F8FAFC" android:pathData="M58,24h26v26h-26z"/>
    <path android:fillColor="#F8FAFC" android:pathData="M24,58h26v26h-26z"/>
    <path android:fillColor="#FF1E32" android:pathData="M58,58h26v26h-26z"/>
</vector>
'''
for vec in root.rglob("ic_launcher_foreground.xml"):
    vec.write_text(rx_vector, encoding="utf-8")
    print("Replaced adaptive foreground:", vec)

# 3. Apply Dark + Red & White RX Glass colors across colors.xml
rx_colors = {
    "colorPrimary": "#FF1E32",
    "colorPrimaryDark": "#09090D",
    "colorAccent": "#FF1E32",
    "colorSecondary": "#F8FAFC",
    "window_background_color": "#09090D",
    "window_background_color_dark": "#09090D",
    "background_dark": "#09090D",
    "surface_dark": "#14141E",
    "card_background_dark": "#14141E",
}
for cxml in root.rglob("colors.xml"):
    txt = cxml.read_text(encoding="utf-8", errors="ignore")
    changed = False
    for key, val in rx_colors.items():
        new_txt = re.sub(rf'(<color\s+name="{key}"[^>]*>)#[0-9A-Fa-f]+(</color>)', rf'\1{val}\2', txt)
        if new_txt != txt:
            txt = new_txt
            changed = True
    if changed:
        cxml.write_text(txt, encoding="utf-8")
        print("Applied Dark Red & White RX Glass colors in:", cxml)

print("Deep Windows 11 RX rebrand complete!")

# 4. Ensure full Internet + Network + Cleartext Traffic for Windows apps & browsers
manifest = root / "app/src/main/AndroidManifest.xml"
if manifest.exists():
    mtxt = manifest.read_text(encoding="utf-8", errors="ignore")
    for perm in [
        "android.permission.INTERNET",
        "android.permission.ACCESS_NETWORK_STATE",
        "android.permission.ACCESS_WIFI_STATE",
    ]:
        if perm not in mtxt:
            mtxt = mtxt.replace("<application", f'    <uses-permission android:name="{perm}" />\n\n    <application', 1)
    if "usesCleartextTraffic" not in mtxt:
        mtxt = mtxt.replace("<application", '<application\n        android:usesCleartextTraffic="true"', 1)
    manifest.write_text(mtxt, encoding="utf-8")
    print("Enabled full Internet + Cleartext Traffic in:", manifest)
