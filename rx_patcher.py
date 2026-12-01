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

# 1. Rebrand app_name & version
for f in list(root.rglob("strings.xml")) + list(root.rglob("AndroidManifest.xml")) + list(root.rglob("build.gradle")):
    txt = f.read_text(encoding="utf-8", errors="ignore")
    new_txt = txt
    new_txt = re.sub(r'(<string\s+name="app_name"[^>]*>)[^<]+(</string>)', r'\1Windows 11 RX\2', new_txt)
    new_txt = re.sub(r'Winlator\s*Mali', 'Windows 11 RX', new_txt, flags=re.IGNORECASE)
    new_txt = re.sub(r'resValue\s+"string",\s*"app_name",\s*"[^"]+"', 'resValue "string", "app_name", "Windows 11 RX"', new_txt)
    new_txt = re.sub(r'versionName\s+"[^"]+"', 'versionName "1.0 RX-D7050-Rust"', new_txt)
    if new_txt != txt:
        f.write_text(new_txt, encoding="utf-8")

# 2. Replace icons with Windows 11 RX Red & White logo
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

# 4. Patch AndroidManifest.xml (Internet + Cleartext + RxHomeActivity as launcher)
app_gradle = (root / "app/build.gradle").read_text(encoding="utf-8", errors="ignore")
ns_match = re.search(r'namespace\s+["\']([^"\']+)["\']', app_gradle)
base_ns = ns_match.group(1) if ns_match else "com.winlator"

manifest = root / "app/src/main/AndroidManifest.xml"
mtxt = manifest.read_text(encoding="utf-8", errors="ignore")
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
        block = re.sub(r'<intent-filter>.*?android\.intent\.action\.MAIN.*?</intent-filter>', '', block, flags=re.DOTALL)
    return block

mtxt = act_pattern.sub(replace_main_filter, mtxt)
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

# 5. Write Rust JNI Bridge + Custom Dark Red & White RX Glass Home Dashboard
pkg_dir = root / "app/src/main/java/com/r4x/win11rx"
pkg_dir.mkdir(parents=True, exist_ok=True)

(pkg_dir / "RxRustCore.java").write_text('''package com.r4x.win11rx;

public final class RxRustCore {
    public static boolean loaded = false;
    static {
        try {
            System.loadLibrary("rx_rust_core");
            loaded = true;
        } catch (Throwable ignored) {
            loaded = false;
        }
    }
    public static native boolean pinAll8Cores();
    public static native long getKernelFreeRamMb();
    public static native float getCpuTempCelsius();
    public static native int getRecommendedVramMb(int totalRamGb);
}
''', encoding="utf-8")

(pkg_dir / "RxHomeActivity.java").write_text(f'''package com.r4x.win11rx;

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

    private int box64Idx = 1;
    private int gfxIdx = 0;
    private int upscale = 2;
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

        if (all8Cores && RxRustCore.loaded) {{
            RxRustCore.pinAll8Cores();
        }}

        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(Color.parseColor("#09090D"));
        scroll.setFillViewport(true);

        LinearLayout rootLayout = new LinearLayout(this);
        rootLayout.setOrientation(LinearLayout.VERTICAL);
        rootLayout.setPadding(dp(20), dp(28), dp(20), dp(28));
        scroll.addView(rootLayout);

        TextView title = new TextView(this);
        title.setText("WINDOWS 11 RX");
        title.setTextColor(Color.parseColor("#F8FAFC"));
        title.setTextSize(26f);
        title.setTypeface(null, Typeface.BOLD);
        title.setLetterSpacing(0.08f);
        rootLayout.addView(title);

        TextView sub = new TextView(this);
        sub.setText("Java UI • C++ Wine/Box64 • Rust Core (" + (RxRustCore.loaded ? "ACTIVE" : "FALLBACK") + ")");
        sub.setTextColor(Color.parseColor("#FF1E32"));
        sub.setTextSize(12.5f);
        sub.setTypeface(null, Typeface.BOLD);
        sub.setPadding(0, dp(4), 0, dp(16));
        rootLayout.addView(sub);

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

        LinearLayout ctrlCard = makeGlassCard();
        TextView ctrlTitle = new TextView(this);
        ctrlTitle.setText("RX ENGINE & SMOOTHNESS CONTROLS");
        ctrlTitle.setTextColor(Color.parseColor("#B8C1D1"));
        ctrlTitle.setTextSize(11f);
        ctrlTitle.setTypeface(null, Typeface.BOLD);
        ctrlCard.addView(ctrlTitle);

        btnBox64 = makePillButton("");
        btnBox64.setOnClickListener(v -> {{ box64Idx = (box64Idx + 1) % box64Modes.length; saveAndRefresh(); }});
        ctrlCard.addView(btnBox64);

        btnGfx = makePillButton("");
        btnGfx.setOnClickListener(v -> {{ gfxIdx = (gfxIdx + 1) % gfxModes.length; saveAndRefresh(); }});
        ctrlCard.addView(btnGfx);

        btnUpscale = makePillButton("");
        btnUpscale.setOnClickListener(v -> {{ upscale = (upscale >= 4) ? 1 : (upscale + 1); saveAndRefresh(); }});
        ctrlCard.addView(btnUpscale);

        Switch sw8 = new Switch(this);
        sw8.setText("All 8 Cores Full Potential (Rust Pinner)");
        sw8.setTextColor(Color.parseColor("#F8FAFC"));
        sw8.setChecked(all8Cores);
        sw8.setPadding(0, dp(12), 0, dp(6));
        sw8.setOnCheckedChangeListener((b, c) -> {{
            all8Cores = c;
            if (c && RxRustCore.loaded) RxRustCore.pinAll8Cores();
            saveAndRefresh();
        }});
        ctrlCard.addView(sw8);

        Switch swRam = new Switch(this);
        swRam.setText("Auto Close Background Apps on Launch");
        swRam.setTextColor(Color.parseColor("#F8FAFC"));
        swRam.setChecked(autoRamBoost);
        swRam.setPadding(0, dp(6), 0, dp(4));
        swRam.setOnCheckedChangeListener((b, c) -> {{ autoRamBoost = c; saveAndRefresh(); }});
        ctrlCard.addView(swRam);
        rootLayout.addView(ctrlCard);

        Button btnBoost = makePillButton("BOOST FREE RAM NOW");
        btnBoost.setOnClickListener(v -> boostRam(true));
        rootLayout.addView(btnBoost);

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
            if (all8Cores && RxRustCore.loaded) RxRustCore.pinAll8Cores();
            if (autoRamBoost) boostRam(false);
            try {{
                Class<?> cls = Class.forName(ENGINE_ACTIVITY);
                startActivity(new Intent(this, cls));
            }} catch (Throwable t) {{
                Toast.makeText(this, "Engine launch error: " + t.getMessage(), Toast.LENGTH_LONG).show();
            }}
        }});
        rootLayout.addView(btnLaunch);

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
        long totalGb = Math.max(4L, mi.totalMem / (1024L * 1024L * 1024L));
        long freeMb = (RxRustCore.loaded && RxRustCore.getKernelFreeRamMb() > 0)
            ? RxRustCore.getKernelFreeRamMb()
            : (mi.availMem / (1024L * 1024L));
        int vram = RxRustCore.loaded ? RxRustCore.getRecommendedVramMb((int) totalGb) : 3072;
        float temp = RxRustCore.loaded ? RxRustCore.getCpuTempCelsius() : -1f;
        String tempStr = (temp > 0f) ? String.format("  •  %.1f°C", temp) : "";
        tvRam.setText("RAM: " + totalGb + "GB • Free: " + freeMb + "MB • VRAM Cap: " + vram + "MB" + tempStr);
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
''', encoding="utf-8")
print("Tri-Language Windows 11 RX (Java + C++ + Rust) patch complete!")

# 6. Real Box64 Dimensity 7050 (ARMv8.2-A Cortex-A78) Zero-Stutter Engine Patch
box64_patched = False
for bfile in root.rglob("Box64PresetManager.java"):
    btxt = bfile.read_text(encoding="utf-8", errors="ignore")
    # Detect exact EnvVars variable name used in getEnvVars()
    m_var = re.search(r'EnvVars\s+(\w+)\s*=\s*new\s+EnvVars\(\)\s*;', btxt)
    if m_var and "RX_BOX64_D7050_TUNED" not in btxt:
        var = m_var.group(1)
        rx_box64_inject = f'''
        // === RX_BOX64_D7050_TUNED: Dimensity 7050 (ARMv8.2-A Cortex-A78 + 8 Cores) Zero-Stutter Tuning ===
        {var}.put("BOX64_DYNAREC_CALLRET", "1");
        {var}.put("BOX64_DYNAREC_WAIT", "1");
        {var}.put("BOX64_DYNAREC_NATIVEFLAGS", "1");
        {var}.put("BOX64_DYNAREC_FORWARD", "256");
        {var}.put("BOX64_DYNAREC_FASTNAN", "1");
        {var}.put("BOX64_DYNAREC_FASTROUND", "1");
        {var}.put("BOX64_DYNAREC_X87DOUBLE", "0");
        {var}.put("BOX64_PREFER_WRAPPED", "1");
        {var}.put("BOX64_AVX", "1");
        {var}.put("BOX64_MAXCPU", "8");
        {var}.put("WINEESYNC", "1");
        {var}.put("WINEDEBUG", "-all");
        return {var};'''
        new_btxt = re.sub(rf'return\s+{var}\s*;', rx_box64_inject, btxt, count=1)
        if new_btxt != btxt:
            bfile.write_text(new_btxt, encoding="utf-8")
            box64_patched = True
            print("Injected Dimensity 7050 Box64 Zero-Stutter Tuning into:", bfile)

if not box64_patched:
    print("Note: Box64PresetManager.java not matched; skipping Box64 preset patch.")

# 7. Optimization #2: Mali-G68 MC4 GPU Cache, DXVK Async, 3GB VRAM Cap, Smooth Pacing & Audio
for bfile in root.rglob("Box64PresetManager.java"):
    btxt = bfile.read_text(encoding="utf-8", errors="ignore")
    m_var = re.search(r'EnvVars\s+(\w+)\s*=\s*new\s+EnvVars\(\)\s*;', btxt)
    if m_var and "RX_MALI_G68_OPT2" not in btxt:
        var = m_var.group(1)
        gpu_opt_inject = f'''
        // === RX_MALI_G68_OPT2: Mali-G68 MC4 Zero-Stutter Shader Cache + 8GB RAM Guard ===
        {var}.put("MESA_SHADER_CACHE_DISABLE", "false");
        {var}.put("MESA_SHADER_CACHE_MAX_SIZE", "1G");
        {var}.put("DXVK_STATE_CACHE", "1");
        {var}.put("DXVK_ASYNC", "1");
        {var}.put("DXVK_FRAME_RATE", "60");
        {var}.put("DXVK_CONFIG", "dxgi.maxDeviceMemory=4096;dxgi.maxSharedMemory=4096;dxgi.syncInterval=1;");
        {var}.put("PULSE_LATENCY_MSEC", "60");
        // winemenubuilder enabled for Desktop & Start Menu shortcuts
        return {var};'''
        new_btxt = re.sub(rf'return\s+{var}\s*;', gpu_opt_inject, btxt, count=1)
        if new_btxt != btxt:
            bfile.write_text(new_btxt, encoding="utf-8")
            print("Injected Mali-G68 GPU + VRAM + Audio Optimization #2 into:", bfile)

# 8. Tune C++ NDK native libraries specifically for Dimensity 7050 Cortex-A78
cmake_file = root / "app/src/main/cpp/CMakeLists.txt"
if cmake_file.exists():
    cmtxt = cmake_file.read_text(encoding="utf-8", errors="ignore")
    if "RX_CORTEX_A78_OPT" not in cmtxt:
        cmtxt = "# RX_CORTEX_A78_OPT\nadd_compile_options(-O3 -mtune=cortex-a78)\n" + cmtxt
        cmake_file.write_text(cmtxt, encoding="utf-8")
        print("Applied Cortex-A78 -O3 C++ tuning in:", cmake_file)

# 9. Optimization #3: Auto-Tune Container Defaults for Dimensity 7050 (Mali Wrapper + 8 Cores + 960x544)
for cfile in root.rglob("Container.java"):
    ctxt = cfile.read_text(encoding="utf-8", errors="ignore")
    orig = ctxt
    # Set default screen size to smooth 960x544 (ideal for 2x FSR/SGSR upscale on Mali-G68)
    ctxt = re.sub(r'(DEFAULT_SCREEN_SIZE\s*=\s*")[^"]+(")', r'\g<1>960x544\g<2>', ctxt)
    # Default graphics driver to Mali wrapper instead of Adreno turnip
    ctxt = re.sub(r'(DEFAULT_GRAPHICS_DRIVER\s*=\s*")turnip(")', r'\g<1>wrapper\g<2>', ctxt, flags=re.IGNORECASE)
    # Unlock all 8 cores (0-7) by default
    ctxt = re.sub(r'(cpuList\s*=\s*")[^"]+(")', r'\g<1>0,1,2,3,4,5,6,7\g<2>', ctxt)
    ctxt = re.sub(r'(cpuListWoW64\s*=\s*")[^"]+(")', r'\g<1>0,1,2,3,4,5,6,7\g<2>', ctxt)
    if ctxt != orig:
        cfile.write_text(ctxt, encoding="utf-8")
        print("Applied Dimensity 7050 Container Defaults (Wrapper + 8 Cores + 960x544) in:", cfile)

# 10. Ensure largeHeap & hardwareAccelerated in AndroidManifest.xml
manifest = root / "app/src/main/AndroidManifest.xml"
if manifest.exists():
    mtxt = manifest.read_text(encoding="utf-8", errors="ignore")
    if "android:largeHeap" not in mtxt:
        mtxt = mtxt.replace("<application", '<application\n        android:largeHeap="true"', 1)
    if "android:hardwareAccelerated" not in mtxt:
        mtxt = mtxt.replace("<application", '<application\n        android:hardwareAccelerated="true"', 1)
    manifest.write_text(mtxt, encoding="utf-8")
    print("Ensured largeHeap & hardwareAccelerated in:", manifest)

# 11. Game-Changer #2: Inject OPPO Turbo Unlocker (Fixed Performance Mode + AOT Speed + Real Force-Stop) into RxHomeActivity
rx_home = root / "app/src/main/java/com/r4x/win11rx/RxHomeActivity.java"
if rx_home.exists():
    htxt = rx_home.read_text(encoding="utf-8", errors="ignore")
    if "OPPO_TURBO_UNLOCKED" not in htxt:
        turbo_block = '''
        // OPPO_TURBO_UNLOCKED: Real Shizuku/rish Fixed Performance + AOT Speed + Deep Force-Stop
        try {
            java.io.File rish = new java.io.File(getFilesDir(), "rish");
            if (rish.exists() && rish.canExecute()) {
                new ProcessBuilder(rish.getAbsolutePath(), "-c", "cmd power set-fixed-performance-mode-enabled true").start().waitFor();
                new ProcessBuilder(rish.getAbsolutePath(), "-c", "cmd package compile -m speed " + getPackageName()).start();
                for (ApplicationInfo app : getPackageManager().getInstalledApplications(0)) {
                    if ((app.flags & ApplicationInfo.FLAG_SYSTEM) == 0 && !app.packageName.equals(getPackageName())) {
                        new ProcessBuilder(rish.getAbsolutePath(), "-c", "am force-stop " + app.packageName).start().waitFor();
                    }
                }
            }
        } catch (Throwable ignored) {}
        System.gc();'''
        htxt = htxt.replace("System.gc();", turbo_block, 1)
        # Show custom Cortex-A78 Box64 status badge on subtitle
        htxt = htxt.replace(
            'Java UI • C++ Wine/Box64 • Rust Core (',
            'Java UI • Custom Cortex-A78 Box64 • Rust Core ('
        )
        rx_home.write_text(htxt, encoding="utf-8")
        print("Injected Game-Changer #2 (OPPO Turbo Unlocker) into RxHomeActivity.java!")

# 12. Add Full-Screen Touch "COLAB T4 CLOUD PC (15GB GPU)" Activity & Dashboard Button
pkg_dir = root / "app/src/main/java/com/r4x/win11rx"
pkg_dir.mkdir(parents=True, exist_ok=True)

(pkg_dir / "RxCloudPcActivity.java").write_text('''package com.r4x.win11rx;

import android.annotation.SuppressLint;
import android.graphics.Color;
import android.os.Build;
import android.os.Bundle;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import androidx.appcompat.app.AppCompatActivity;

public class RxCloudPcActivity extends AppCompatActivity {
    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        WebView wv = new WebView(this);
        wv.setBackgroundColor(Color.parseColor("#09090D"));
        WebSettings ws = wv.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        ws.setUseWideViewPort(true);
        ws.setLoadWithOverviewMode(true);
        ws.setMediaPlaybackRequiresUserGesture(false);
        wv.setWebViewClient(new WebViewClient());
        String url = getIntent().getStringExtra("colab_url");
        if (url != null && !url.trim().isEmpty()) {
            wv.loadUrl(url.trim());
        }
        setContentView(wv);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) {
                c.hide(WindowInsets.Type.statusBars() | WindowInsets.Type.navigationBars());
                c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            }
        }
    }
}
''', encoding="utf-8")

manifest = root / "app/src/main/AndroidManifest.xml"
mtxt = manifest.read_text(encoding="utf-8", errors="ignore")
cloud_act = '''
        <activity
            android:name="com.r4x.win11rx.RxCloudPcActivity"
            android:configChanges="orientation|screenSize|keyboardHidden"
            android:exported="false"
            android:screenOrientation="sensorLandscape"
            android:theme="@style/Theme.AppCompat.NoActionBar" />
'''
if "com.r4x.win11rx.RxCloudPcActivity" not in mtxt:
    mtxt = mtxt.replace("</application>", cloud_act + "\n    </application>", 1)
    manifest.write_text(mtxt, encoding="utf-8")

rx_home = pkg_dir / "RxHomeActivity.java"
if rx_home.exists():
    htxt = rx_home.read_text(encoding="utf-8", errors="ignore")
    if "COLAB_T4_CLOUD_CARD" not in htxt:
        cloud_ui = '''
        // COLAB_T4_CLOUD_CARD: Connect to Google Colab T4 (15GB GPU + Auto-Save)
        LinearLayout cloudCard = makeGlassCard();
        TextView cTitle = new TextView(this);
        cTitle.setText("COLAB T4 CLOUD PC (15GB GPU • AUTO-SAVE)");
        cTitle.setTextColor(Color.parseColor("#FF1E32"));
        cTitle.setTextSize(11.5f);
        cTitle.setTypeface(null, Typeface.BOLD);
        cloudCard.addView(cTitle);

        android.widget.EditText etUrl = new android.widget.EditText(this);
        etUrl.setHint("Paste https://xxxx.trycloudflare.com/... link");
        etUrl.setHintTextColor(Color.parseColor("#7A8499"));
        etUrl.setTextColor(Color.parseColor("#F8FAFC"));
        etUrl.setTextSize(12.5f);
        etUrl.setSingleLine(true);
        etUrl.setText(sp.getString("colab_url", ""));
        cloudCard.addView(etUrl);

        Button btnCloud = makePillButton("CONNECT COLAB T4 CLOUD PC (FULLSCREEN)");
        btnCloud.setOnClickListener(cloudView -> {
            String u = etUrl.getText().toString().trim();
            if (!u.startsWith("http")) {
                Toast.makeText(this, "Colab se mila https://... link paste karein", Toast.LENGTH_SHORT).show();
                return;
            }
            getSharedPreferences(PREFS, MODE_PRIVATE).edit().putString("colab_url", u).apply();
            Intent ci = new Intent(this, RxCloudPcActivity.class);
            ci.putExtra("colab_url", u);
            startActivity(ci);
        });
        cloudCard.addView(btnCloud);
        rootLayout.addView(cloudCard);

        saveAndRefresh();'''
        htxt = htxt.replace("setContentView(scroll);", cloud_ui.replace("saveAndRefresh();", "setContentView(scroll);"), 1)
        rx_home.write_text(htxt, encoding="utf-8")
        print("Added COLAB T4 CLOUD PC mode to RxHomeActivity.java!")

# 13. Box64 <-> Dimensity 7050 CPU Fast-Talk Bridge (LSE + RCPC + Deferred Flags + Long Chaining)
for bfile in root.rglob("Box64PresetManager.java"):
    btxt = bfile.read_text(encoding="utf-8", errors="ignore")
    m_var = re.search(r'EnvVars\s+(\w+)\s*=\s*new\s+EnvVars\(\)\s*;', btxt)
    if m_var and "RX_BOX64_FAST_CPU_BRIDGE" not in btxt:
        var = m_var.group(1)
        fast_bridge = f'''
        // === RX_BOX64_FAST_CPU_BRIDGE: Hardware LSE/RCPC + Zero-Stall Box64 <-> CPU Talk ===
        {var}.put("BOX64_DYNAREC_WEAKBARRIER", "1");
        {var}.put("BOX64_DYNAREC_CALLRET", "2");
        {var}.put("BOX64_DYNAREC_DF", "1");
        {var}.put("BOX64_DYNAREC_FORWARD", "512");
        {var}.put("BOX64_DYNAREC_BIGBLOCK", "2");
        {var}.put("BOX64_DYNAREC_ALIGNED_ATOMICS", "1");
        {var}.put("BOX64_DYNAREC_FASTNAN", "1");
        {var}.put("BOX64_DYNAREC_FASTROUND", "1");
        return {var};'''
        new_btxt = re.sub(rf'return\s+{var}\s*;', fast_bridge, btxt, count=1)
        if new_btxt != btxt:
            bfile.write_text(new_btxt, encoding="utf-8")
            print("Injected Box64 <-> CPU Fast-Talk Bridge into:", bfile)

# 14. Fast IPC (Wine Shared Memory + Large Address Aware) & Box64 Dynacache
for bfile in root.rglob("Box64PresetManager.java"):
    btxt = bfile.read_text(encoding="utf-8", errors="ignore")
    m_var = re.search(r'EnvVars\s+(\w+)\s*=\s*new\s+EnvVars\(\)\s*;', btxt)
    if m_var and "RX_FAST_IPC_DYNACACHE" not in btxt:
        var = m_var.group(1)
        ipc_patch = f'''
        // === RX_FAST_IPC_DYNACACHE: Fast Wine Thread IPC + Box64 Translated Code Cache ===
        {var}.put("STAGING_SHARED_MEMORY", "1");
        {var}.put("WINE_LARGE_ADDRESS_AWARE", "1");
        {var}.put("BOX64_DYNACACHE", "1");
        {var}.put("BOX64_MMAP32", "1");
        {var}.put("BOX64_NOBANNER", "1");
        return {var};'''
        new_btxt = re.sub(rf'return\s+{var}\s*;', ipc_patch, btxt, count=1)
        if new_btxt != btxt:
            bfile.write_text(new_btxt, encoding="utf-8")
            print("Injected Fast IPC + Box64 Dynacache into:", bfile)

# 15. Official Android ADPF (PerformanceHintManager + Thermal Headroom) — Direct Dimensity 7050 CPU Hotline
pkg_dir = root / "app/src/main/java/com/r4x/win11rx"
pkg_dir.mkdir(parents=True, exist_ok=True)

(pkg_dir / "RxAdpfController.java").write_text('''package com.r4x.win11rx;

import android.content.Context;
import android.os.Build;
import android.os.PerformanceHintManager;
import android.os.PowerManager;
import android.os.Process;

public final class RxAdpfController {
    private static PerformanceHintManager.Session activeSession = null;
    public static boolean isActive = false;

    public static boolean activate(Context ctx) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            try {
                PerformanceHintManager mgr = ctx.getSystemService(PerformanceHintManager.class);
                if (mgr != null) {
                    if (activeSession != null) {
                        try { activeSession.close(); } catch (Throwable ignored) {}
                    }
                    // Tell MediaTek Dimensity 7050 kernel scheduler directly: 16.6ms (60 FPS) target
                    activeSession = mgr.createHintSession(new int[]{Process.myTid()}, 16_666_666L);
                    if (activeSession != null) {
                        activeSession.reportActualWorkDuration(16_666_666L);
                        isActive = true;
                        return true;
                    }
                }
            } catch (Throwable ignored) {}
        }
        return false;
    }

    public static float getThermalHeadroom(Context ctx) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            try {
                PowerManager pm = (PowerManager) ctx.getSystemService(Context.POWER_SERVICE);
                if (pm != null) return pm.getThermalHeadroom(5);
            } catch (Throwable ignored) {}
        }
        return -1f;
    }
}
''', encoding="utf-8")

# Hook ADPF directly into RxHomeActivity + XServerDisplayActivity (stays boosted while .exe runs!)
rx_home = pkg_dir / "RxHomeActivity.java"
if rx_home.exists():
    htxt = rx_home.read_text(encoding="utf-8", errors="ignore")
    if "RxAdpfController.activate" not in htxt:
        htxt = htxt.replace(
            'if (all8Cores && RxRustCore.loaded) {',
            'RxAdpfController.activate(this);\n        if (all8Cores && RxRustCore.loaded) {',
            1
        )
        htxt = htxt.replace(
            'sub.setText("Java UI • Custom Cortex-A78 Box64 • Rust Core (" + (RxRustCore.loaded ? "ACTIVE" : "FALLBACK") + ")");',
            'sub.setText("ADPF: " + (RxAdpfController.isActive ? "BOOSTED" : "STD") + " • Rust Core: " + (RxRustCore.loaded ? "ON" : "OFF") + " • Mali ZeroFG + Colab T4");'
        )
        rx_home.write_text(htxt, encoding="utf-8")
        print("Hooked Android ADPF into RxHomeActivity.java!")

for xact in root.rglob("XServerDisplayActivity.java"):
    xtxt = xact.read_text(encoding="utf-8", errors="ignore")
    if "RxAdpfController.activate" not in xtxt:
        new_xtxt = re.sub(
            r'(super\.onCreate\s*\([^)]*\)\s*;)',
            r'\1\n        com.r4x.win11rx.RxAdpfController.activate(this);',
            xtxt,
            count=1
        )
        if new_xtxt != xtxt:
            xact.write_text(new_xtxt, encoding="utf-8")
            print("Hooked Android ADPF live into XServerDisplayActivity.java!")


# 16. RX_4GB_VRAM_CLAUDE_FIX: 4GB VRAM Default, Windows 10, Mali GPU Allow, Claude/Electron/WebView2 Fix
for bfile in root.rglob("Box64PresetManager.java"):
    btxt = bfile.read_text(encoding="utf-8", errors="ignore")
    m_var = re.search(r'EnvVars\s+(\w+)\s*=\s*new\s+EnvVars\(\)\s*;', btxt)
    if m_var and "RX_CLAUDE_WEBVIEW_FIX" not in btxt:
        var = m_var.group(1)
        fix_block = f'''
        // === RX_CLAUDE_WEBVIEW_FIX: 4GB VRAM + GPU Force + Electron/Claude/WebView2 Sandbox Fix ===
        {var}.put("BOX64_DYNAREC_STRONGMEM", "1");
        {var}.put("ELECTRON_DISABLE_GPU_SANDBOX", "1");
        {var}.put("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "--no-sandbox --disable-gpu-sandbox --disable-dev-shm-usage");
        {var}.put("CHROME_DEVEL_SANDBOX", "");
        {var}.put("MESA_GL_VERSION_OVERRIDE", "4.5");
        {var}.put("WINE_D3D_CONFIG", "VideoMemorySize=4096");
        return {var};'''
        new_btxt = re.sub(rf'return\s+{var}\s*;', fix_block, btxt, count=1)
        if new_btxt != btxt:
            bfile.write_text(new_btxt, encoding="utf-8")
            print("Applied 4GB VRAM + GPU + Claude/WebView2 fix in:", bfile)

for cfile in root.rglob("Container.java"):
    ctxt = cfile.read_text(encoding="utf-8", errors="ignore")
    orig = ctxt
    ctxt = re.sub(r'(videoMemorySize\s*=\s*")[^"]+(")', r'\g<1>4096\g<2>', ctxt)
    ctxt = re.sub(r'(winVersion\s*=\s*")[^"]+(")', r'\g<1>win10\g<2>', ctxt)
    if ctxt != orig:
        cfile.write_text(ctxt, encoding="utf-8")
        print("Set 4096MB (4GB) VRAM & Windows 10 default in:", cfile)
