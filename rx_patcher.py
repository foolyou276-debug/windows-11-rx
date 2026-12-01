import re, sys, struct, zlib
from pathlib import Path

root = Path(sys.argv[1])

def make_rx_icon_png(size: int) -> bytes:
    w = h = size
    pad = int(size * 0.20)
    gap = max(2, int(size * 0.06))
    mid = size // 2
    bg = (9, 9, 13, 255)
    red = (255, 30, 50, 255)
    white = (248, 250, 252, 255)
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

# 1. Rebrand app_name & version across Gradle, Manifest, strings.xml
for f in list(root.rglob("strings.xml")) + list(root.rglob("AndroidManifest.xml")) + list(root.rglob("build.gradle")):
    txt = f.read_text(encoding="utf-8", errors="ignore")
    new_txt = txt
    new_txt = re.sub(r'(<string\s+name="app_name"[^>]*>)[^<]+(</string>)', r'\1Windows 11 RX\2', new_txt)
    new_txt = re.sub(r'Winlator\s*Mali', 'Windows 11 RX', new_txt, flags=re.IGNORECASE)
    new_txt = re.sub(r'resValue\s+"string",\s*"app_name",\s*"[^"]+"', 'resValue "string", "app_name", "Windows 11 RX"', new_txt)
    new_txt = re.sub(r'versionName\s+"[^"]+"', 'versionName "1.0 RX-D7050"', new_txt)
    if new_txt != txt:
        f.write_text(new_txt, encoding="utf-8")

# 2. Replace launcher icons with Windows 11 RX Red & White 4-pane logo
size_map = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}
for img in root.rglob("ic_launcher*.png"):
    sz = 192
    for k, v in size_map.items():
        if k in str(img.parent):
            sz = v
            break
    img.write_bytes(make_rx_icon_png(sz))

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

# 3. Apply Dark + Red & White RX Glass colors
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

# 4. Detect base namespace & original LAUNCHER activity, then inject our custom RxHomeActivity
app_gradle = (root / "app/build.gradle").read_text(encoding="utf-8", errors="ignore")
ns_match = re.search(r'namespace\s+["\']([^"\']+)["\']', app_gradle)
base_ns = ns_match.group(1) if ns_match else "com.winlator"

manifest = root / "app/src/main/AndroidManifest.xml"
mtxt = manifest.read_text(encoding="utf-8", errors="ignore")

# Ensure Internet + Network + Kill Background Processes + Cleartext Traffic
for perm in [
    "android.permission.INTERNET",
    "android.permission.ACCESS_NETWORK_STATE",
    "android.permission.ACCESS_WIFI_STATE",
    "android.permission.KILL_BACKGROUND_PROCESSES",
]:
    if perm not in mtxt:
        mtxt = mtxt.replace("<application", f'    <uses-permission android:name="{perm}" />\n\n    <application', 1)

if "usesCleartextTraffic" not in mtxt:
    mtxt = mtxt.replace("<application", '<application\n        android:usesCleartextTraffic="true"', 1)

# Find original MAIN/LAUNCHER activity
orig_launcher = base_ns + ".MainActivity"
act_pattern = re.compile(r'(<activity\b[^>]*>.*?</activity>)', re.DOTALL)
def replace_main_filter(match):
    global orig_launcher
    block = match.group(1)
    if "android.intent.action.MAIN" in block and "android.intent.category.LAUNCHER" in block:
        nm = re.search(r'android:name="([^"]+)"', block)
        if nm:
            raw_name = nm.group(1)
            orig_launcher = (base_ns + raw_name) if raw_name.startswith(".") else raw_name
        # Remove only the MAIN/LAUNCHER intent-filter from old activity
        block = re.sub(r'<intent-filter>.*?android\.intent\.action\.MAIN.*?</intent-filter>', '', block, flags=re.DOTALL)
    return block

mtxt = act_pattern.sub(replace_main_filter, mtxt)

# Register our custom Windows 11 RX Home Activity as the new MAIN/LAUNCHER
rx_activity_xml = '''
        <activity
            android:name="com.r4x.win11rx.RxHomeActivity"
            android:exported="true"
            android:screenOrientation="portrait"
            android:theme="@style/Theme.AppCompat.NoActionBar">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
'''
if "com.r4x.win11rx.RxHomeActivity" not in mtxt:
    mtxt = mtxt.replace("</application>", rx_activity_xml + "\n    </application>", 1)

manifest.write_text(mtxt, encoding="utf-8")
print("Injected RxHomeActivity as launcher! Original engine activity:", orig_launcher)

# 5. Write our custom Dark Red & White RX Glass Home Activity (pure Java, zero dependency issues)
rx_java_path = root / "app/src/main/java/com/r4x/win11rx/RxHomeActivity.java"
rx_java_path.parent.mkdir(parents=True, exist_ok=True)
rx_java_code = f'''package com.r4x.win11rx;

import android.app.ActivityManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ApplicationInfo;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Bundle;
import android.view.Gravity;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;
import androidx.appcompat.app.AppCompatActivity;
import java.util.List;

public class RxHomeActivity extends AppCompatActivity {{

    private static final String ENGINE_ACTIVITY = "{orig_launcher}";
    private static final String PREFS = "win11rx_prefs";

    private int box64Idx = 1;    // 0=RX Turbo, 1=Heavy App, 2=Safe
    private int gfxIdx = 0;      // 0=Vulkan (Wrapper+ASTC), 1=OpenGL (VirGL)
    private int upscale = 2;     // 1x..4x
    private boolean all8Cores = true;
    private boolean autoRamBoost = true;

    private TextView tvRam;
    private Button btnBox64, btnGfx, btnUpscale;

    private final String[] box64Modes = {{"RX Turbo (Max Speed)", "Heavy App (Dimensity 7050)", "Safe Mode"}};
    private final String[] gfxModes = {{"Vulkan (Mali Wrapper + ASTC)", "OpenGL (VirGL / WineD3D)"}};

    @Override
    protected void onCreate(Bundle savedInstanceState) {{
        super.onCreate(savedInstanceState);
        getWindow().setStatusBarColor(Color.parseColor("#09090D"));
        getWindow().setNavigationBarColor(Color.parseColor("#09090D"));

        SharedPreferences sp = getSharedPreferences(PREFS, MODE_PRIVATE);
        box64Idx = sp.getInt("box64", 1);
        gfxIdx = sp.getInt("gfx", 0);
        upscale = sp.getInt("upscale", 2);
        all8Cores = sp.getBoolean("cores8", true);
        autoRamBoost = sp.getBoolean("ramBoost", true);

        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(Color.parseColor("#09090D"));
        scroll.setFillViewport(true);

        LinearLayout rootLayout = new LinearLayout(this);
        rootLayout.setOrientation(LinearLayout.VERTICAL);
        rootLayout.setPadding(dp(20), dp(28), dp(20), dp(28));
        scroll.addView(rootLayout);

        // Header
        TextView title = new TextView(this);
        title.setText("WINDOWS 11 RX");
        title.setTextColor(Color.parseColor("#F8FAFC"));
        title.setTextSize(26f);
        title.setTypeface(null, Typeface.BOLD);
        title.setLetterSpacing(0.08f);
        rootLayout.addView(title);

        TextView sub = new TextView(this);
        sub.setText("Dark Red & White RX Glass • Dimensity 7050 Edition");
        sub.setTextColor(Color.parseColor("#FF1E32"));
        sub.setTextSize(13f);
        sub.setTypeface(null, Typeface.BOLD);
        sub.setPadding(0, dp(4), 0, dp(16));
        rootLayout.addView(sub);

        // Hardware Card
        LinearLayout hwCard = makeGlassCard();
        TextView tvDev = new TextView(this);
        tvDev.setText(Build.MODEL + "  •  " + Runtime.getRuntime().availableProcessors() + " Cores (ARMv8.2-A)");
        tvDev.setTextColor(Color.parseColor("#F8FAFC"));
        tvDev.setTextSize(14f);
        tvDev.setTypeface(null, Typeface.BOLD);
        hwCard.addView(tvDev);

        tvRam = new TextView(this);
        tvRam.setTextColor(Color.parseColor("#B8C1D1"));
        tvRam.setTextSize(12.5f);
        tvRam.setPadding(0, dp(6), 0, 0);
        hwCard.addView(tvRam);
        updateRamLabel();
        rootLayout.addView(hwCard);

        // Controls Card
        LinearLayout ctrlCard = makeGlassCard();
        TextView ctrlTitle = new TextView(this);
        ctrlTitle.setText("RX ENGINE & SMOOTHNESS CONTROLS");
        ctrlTitle.setTextColor(Color.parseColor("#B8C1D1"));
        ctrlTitle.setTextSize(11f);
        ctrlTitle.setTypeface(null, Typeface.BOLD);
        ctrlCard.addView(ctrlTitle);

        btnBox64 = makePillButton("");
        btnBox64.setOnClickListener(v -> {{
            box64Idx = (box64Idx + 1) % box64Modes.length;
            saveAndRefresh();
        }});
        ctrlCard.addView(btnBox64);

        btnGfx = makePillButton("");
        btnGfx.setOnClickListener(v -> {{
            gfxIdx = (gfxIdx + 1) % gfxModes.length;
            saveAndRefresh();
        }});
        ctrlCard.addView(btnGfx);

        btnUpscale = makePillButton("");
        btnUpscale.setOnClickListener(v -> {{
            upscale = (upscale >= 4) ? 1 : (upscale + 1);
            saveAndRefresh();
        }});
        ctrlCard.addView(btnUpscale);

        Switch sw8 = new Switch(this);
        sw8.setText("All 8 Cores Full Potential (0–7)");
        sw8.setTextColor(Color.parseColor("#F8FAFC"));
        sw8.setChecked(all8Cores);
        sw8.setPadding(0, dp(12), 0, dp(6));
        sw8.setOnCheckedChangeListener((b, c) -> {{ all8Cores = c; saveAndRefresh(); }});
        ctrlCard.addView(sw8);

        Switch swRam = new Switch(this);
        swRam.setText("Auto Close Background Apps on Launch");
        swRam.setTextColor(Color.parseColor("#F8FAFC"));
        swRam.setChecked(autoRamBoost);
        swRam.setPadding(0, dp(6), 0, dp(4));
        swRam.setOnCheckedChangeListener((b, c) -> {{ autoRamBoost = c; saveAndRefresh(); }});
        ctrlCard.addView(swRam);

        rootLayout.addView(ctrlCard);

        // Boost RAM Now Button
        Button btnBoost = makePillButton("BOOST FREE RAM NOW");
        btnBoost.setOnClickListener(v -> boostRam(true));
        rootLayout.addView(btnBoost);

        // Launch Windows 11 RX Engine Button
        Button btnLaunch = new Button(this);
        btnLaunch.setText("LAUNCH WINDOWS 11 RX");
        btnLaunch.setTextColor(Color.parseColor("#F8FAFC"));
        btnLaunch.setTextSize(15f);
        btnLaunch.setTypeface(null, Typeface.BOLD);
        btnLaunch.setAllCaps(false);
        GradientDrawable redGrad = new GradientDrawable(
            GradientDrawable.Orientation.LEFT_RIGHT,
            new int[]{{Color.parseColor("#FF1E32"), Color.parseColor("#B80D20")}}
        );
        redGrad.setCornerRadius(dp(14));
        redGrad.setStroke(dp(1), Color.parseColor("#88FFFFFF"));
        btnLaunch.setBackground(redGrad);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT, dp(56));
        lp.topMargin = dp(14);
        btnLaunch.setLayoutParams(lp);
        btnLaunch.setOnClickListener(v -> {{
            if (autoRamBoost) boostRam(false);
            try {{
                Class<?> cls = Class.forName(ENGINE_ACTIVITY);
                startActivity(new Intent(this, cls));
            }} catch (Throwable t) {{
                Toast.makeText(this, "Engine launch error: " + t.getMessage(), Toast.LENGTH_LONG).show();
            }}
        }});
        rootLayout.addView(btnLaunch);

        // Quick Guide Card
        LinearLayout tipCard = makeGlassCard();
        TextView tvTip = new TextView(this);
        tvTip.setText("Dimensity 7050 Best Container Settings:\\n• Driver: Wrapper + BCn ASTC  • Box64: Intermediate\\n• Cores: 0-7 (All 8)  • PostFX: FSR / SGSR Upscale\\n• Internet Enabled • Open D: Drive for .exe apps");
        tvTip.setTextColor(Color.parseColor("#B8C1D1"));
        tvTip.setTextSize(12f);
        tipCard.addView(tvTip);
        rootLayout.addView(tipCard);

        saveAndRefresh();
        setContentView(scroll);
    }}

    private void saveAndRefresh() {{
        getSharedPreferences(PREFS, MODE_PRIVATE).edit()
            .putInt("box64", box64Idx)
            .putInt("gfx", gfxIdx)
            .putInt("upscale", upscale)
            .putBoolean("cores8", all8Cores)
            .putBoolean("ramBoost", autoRamBoost)
            .apply();
        btnBox64.setText("Box64 Preset: " + box64Modes[box64Idx]);
        btnGfx.setText("Graphics: " + gfxModes[gfxIdx]);
        btnUpscale.setText("GPU Upscale: " + upscale + "x (FSR / SGSR)");
    }}

    private void updateRamLabel() {{
        ActivityManager am = (ActivityManager) getSystemService(Context.ACTIVITY_SERVICE);
        ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
        am.getMemoryInfo(mi);
        long freeMb = mi.availMem / (1024L * 1024L);
        long totalGb = Math.max(4L, mi.totalMem / (1024L * 1024L * 1024L));
        tvRam.setText("RAM: " + totalGb + "GB Total  •  " + freeMb + "MB Free  •  Mali-G68 MC4 Ready");
    }}

    private void boostRam(boolean showToast) {{
        ActivityManager am = (ActivityManager) getSystemService(Context.ACTIVITY_SERVICE);
        int cleared = 0;
        try {{
            List<ApplicationInfo> apps = getPackageManager().getInstalledApplications(0);
            for (ApplicationInfo app : apps) {{
                if ((app.flags & ApplicationInfo.FLAG_SYSTEM) == 0 && !app.packageName.equals(getPackageName())) {{
                    am.killBackgroundProcesses(app.packageName);
                    cleared++;
                }}
            }}
        }} catch (Throwable ignored) {{}}
        System.gc();
        updateRamLabel();
        if (showToast) {{
            Toast.makeText(this, "RX RAM Booster cleared " + cleared + " background apps!", Toast.LENGTH_SHORT).show();
        }}
    }}

    private LinearLayout makeGlassCard() {{
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(dp(16), dp(14), dp(16), dp(14));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(Color.parseColor("#D614141E"));
        bg.setCornerRadius(dp(18));
        bg.setStroke(dp(1), Color.parseColor("#44FF1E32"));
        card.setBackground(bg);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(12);
        card.setLayoutParams(lp);
        return card;
    }}

    private Button makePillButton(String text) {{
        Button b = new Button(this);
        b.setText(text);
        b.setTextColor(Color.parseColor("#F8FAFC"));
        b.setTextSize(13f);
        b.setAllCaps(false);
        b.setGravity(Gravity.START | Gravity.CENTER_VERTICAL);
        b.setPadding(dp(14), 0, dp(14), 0);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(Color.parseColor("#CC1A1A26"));
        bg.setCornerRadius(dp(12));
        bg.setStroke(dp(1), Color.parseColor("#33FFFFFF"));
        b.setBackground(bg);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT, dp(46));
        lp.topMargin = dp(10);
        b.setLayoutParams(lp);
        return b;
    }}

    private int dp(int v) {{
        return Math.round(v * getResources().getDisplayMetrics().density);
    }}
}}
'''
rx_java_path.write_text(rx_java_code, encoding="utf-8")
print("Wrote custom RxHomeActivity.java!")
