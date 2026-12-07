import os, re, shutil

manifest_path = 'android/app/src/main/AndroidManifest.xml'
gradle_path = 'android/app/build.gradle'
pkg_dir = 'android/app/src/main/java/com/shawnhu/tps2027'

# 1. Inject Health Connect + Location permissions & rationale intent-filter into AndroidManifest.xml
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

# 2. Add Kotlin plugin & Health Connect dependency to android/app/build.gradle
gradle = open(gradle_path, 'r', encoding='utf-8').read()
if 'androidx.health.connect:connect-client' not in gradle:
    gradle = gradle.replace(
        'dependencies {',
        'dependencies {\n    implementation "androidx.health.connect:connect-client:1.1.0-alpha11"\n    implementation "org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1"',
        1
    )
open(gradle_path, 'w', encoding='utf-8').write(gradle)

# 3. Copy HealthConnectBridge.kt into Android package directory
os.makedirs(pkg_dir, exist_ok=True)
shutil.copy('HealthConnectBridge.kt', os.path.join(pkg_dir, 'HealthConnectBridge.kt'))
print('ANDROID_PATCHED_FOR_CLOUD_BUILD_OK')
