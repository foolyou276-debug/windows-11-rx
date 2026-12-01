import re, sys
from pathlib import Path

root = Path(sys.argv[1])

# 1. Rebrand app_name -> Windows 11 RX (keeps JNI package intact!)
for sxml in root.rglob("strings.xml"):
    txt = sxml.read_text(encoding="utf-8", errors="ignore")
    new_txt = re.sub(r'(<string\s+name="app_name"[^>]*>)[^<]+(</string>)', r'\1Windows 11 RX\2', txt)
    if new_txt != txt:
        sxml.write_text(new_txt, encoding="utf-8")
        print("Patched app_name in:", sxml)

# 2. Apply Dark + Red & White RX Glass palette safely to existing color keys
rx_color_map = {
    "colorPrimary": "#FF1E32",
    "colorPrimaryDark": "#09090D",
    "colorAccent": "#FF1E32",
    "window_background_color": "#09090D",
    "window_background_color_dark": "#09090D",
    "background_dark": "#09090D",
    "surface_dark": "#14141E",
    "card_background_dark": "#14141E",
}
for cxml in root.rglob("colors.xml"):
    txt = cxml.read_text(encoding="utf-8", errors="ignore")
    changed = False
    for key, hexval in rx_color_map.items():
        new_txt = re.sub(
            rf'(<color\s+name="{key}"[^>]*>)#[0-9A-Fa-f]+(</color>)',
            rf'\1{hexval}\2',
            txt,
        )
        if new_txt != txt:
            txt = new_txt
            changed = True
    if changed:
        cxml.write_text(txt, encoding="utf-8")
        print("Patched Dark Red & White RX colors in:", cxml)

print("Windows 11 RX patch completed cleanly!")
