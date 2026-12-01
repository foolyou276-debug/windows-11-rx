use jni::JNIEnv;
use jni::objects::JClass;
use jni::sys::{jboolean, jfloat, jint, jlong, JNI_FALSE, JNI_TRUE};
use std::fs;
use std::mem;

#[no_mangle]
pub extern "system" fn Java_com_r4x_win11rx_RxRustCore_pinAll8Cores(
    _env: JNIEnv,
    _class: JClass,
) -> jboolean {
    unsafe {
        let mut set: libc::cpu_set_t = mem::zeroed();
        libc::CPU_ZERO(&mut set);
        // Dimensity 7050: Cores 0-5 (Cortex-A55) + Cores 6-7 (Cortex-A78 @ 2.6GHz)
        for core in 0..8 {
            libc::CPU_SET(core, &mut set);
        }
        let rc = libc::sched_setaffinity(0, mem::size_of::<libc::cpu_set_t>(), &set);
        libc::setpriority(libc::PRIO_PROCESS, 0, -10);
        libc::prctl(libc::PR_SET_TIMERSLACK, 1, 0, 0, 0);
        if rc == 0 { JNI_TRUE } else { JNI_FALSE }
    }
}

#[no_mangle]
pub extern "system" fn Java_com_r4x_win11rx_RxRustCore_getKernelFreeRamMb(
    _env: JNIEnv,
    _class: JClass,
) -> jlong {
    if let Ok(content) = fs::read_to_string("/proc/meminfo") {
        for line in content.lines() {
            if let Some(rest) = line.strip_prefix("MemAvailable:") {
                if let Some(kb_str) = rest.split_whitespace().next() {
                    if let Ok(kb) = kb_str.parse::<i64>() {
                        return kb / 1024;
                    }
                }
            }
        }
    }
    -1
}

#[no_mangle]
pub extern "system" fn Java_com_r4x_win11rx_RxRustCore_getCpuTempCelsius(
    _env: JNIEnv,
    _class: JClass,
) -> jfloat {
    for zone in 0..6 {
        let path = format!("/sys/class/thermal/thermal_zone{}/temp", zone);
        if let Ok(val) = fs::read_to_string(&path) {
            if let Ok(raw) = val.trim().parse::<f32>() {
                let c = if raw > 1000.0 { raw / 1000.0 } else { raw };
                if c > 15.0 && c < 110.0 {
                    return c;
                }
            }
        }
    }
    -1.0
}

#[no_mangle]
pub extern "system" fn Java_com_r4x_win11rx_RxRustCore_getRecommendedVramMb(
    _env: JNIEnv,
    _class: JClass,
    total_ram_gb: jint,
) -> jint {
    if total_ram_gb >= 8 { 3072 } else { 2048 }
}
