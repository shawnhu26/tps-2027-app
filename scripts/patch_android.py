import os, re, shutil

manifest_path = 'android/app/src/main/AndroidManifest.xml'
gradle_path = 'android/app/build.gradle'
vars_path = 'android/variables.gradle'
pkg_dir = 'android/app/src/main/java/com/shawnhu/tps2027'

# 1. 將 minSdkVersion 升至 26（Health Connect 最低要求，小米 14 Ultra 為 API 34+）
if os.path.exists(vars_path):
    v = open(vars_path, 'r', encoding='utf-8').read()
    v = re.sub(r'minSdkVersion\s*=\s*\d+', 'minSdkVersion = 26', v)
    open(vars_path, 'w', encoding='utf-8').write(v)

# 2. 注入 Health Connect 與定位權限到 AndroidManifest.xml
manifest = open(manifest_path, 'r', encoding='utf-8').read()
perms = """
    <uses-permission android:name="android.permission.health.READ_SLEEP" />
    <uses-permission android:name="android.permission.health.READ_STEPS" />
    <uses-permission android:name="android.permission.health.READ_HEART_RATE" />
    <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />
    <uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />
    <uses-permission android:name="android.permission.ACCESS_BACKGROUND_LOCATION" />
    <queries>
        <package android:name="com.google.android.apps.healthdata" />
    </queries>
"""
if 'android.permission.health.READ_SLEEP' not in manifest:
    manifest = manifest.replace('<application', perms + '\n    <application', 1)

rationale_intent = """
            <intent-filter>
                <action android:name="androidx.health.ACTION_SHOW_PERMISSIONS_RATIONALE" />
            </intent-filter>
"""
if 'ACTION_SHOW_PERMISSIONS_RATIONALE' not in manifest:
    manifest = manifest.replace('</activity>', rationale_intent + '        </activity>', 1)
open(manifest_path, 'w', encoding='utf-8').write(manifest)

# 3. 改用相容 Android API 34 的 Health Connect 1.1.0-alpha07
gradle = open(gradle_path, 'r', encoding='utf-8').read()
if 'androidx.health.connect:connect-client' not in gradle:
    gradle = gradle.replace(
        'dependencies {',
        'dependencies {\n    implementation "androidx.health.connect:connect-client:1.1.0-alpha07"\n    implementation "org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1"',
        1
    )
open(gradle_path, 'w', encoding='utf-8').write(gradle)

print('ANDROID_PATCHED_API34_OK')
