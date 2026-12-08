import os, re

manifest_path = 'android/app/src/main/AndroidManifest.xml'
gradle_path = 'android/app/build.gradle'
vars_path = 'android/variables.gradle'
pkg_dir = 'android/app/src/main/java/com/shawnhu/tps2027'

if os.path.exists(vars_path):
    v = open(vars_path, 'r', encoding='utf-8').read()
    v = re.sub(r'minSdkVersion\s*=\s*\d+', 'minSdkVersion = 26', v)
    open(vars_path, 'w', encoding='utf-8').write(v)

manifest = open(manifest_path, 'r', encoding='utf-8').read()
perms = """
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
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
if 'POST_NOTIFICATIONS' not in manifest:
    manifest = manifest.replace('<application', perms + '\n    <application', 1)
if 'ACTION_SHOW_PERMISSIONS_RATIONALE' not in manifest:
    manifest = manifest.replace('</activity>', '<intent-filter><action android:name="androidx.health.ACTION_SHOW_PERMISSIONS_RATIONALE" /></intent-filter></activity>\n        <activity-alias android:name="ViewPermissionUsageActivity" android:exported="true" android:targetActivity=".MainActivity" android:permission="android.permission.START_VIEW_PERMISSION_USAGE"><intent-filter><action android:name="android.intent.action.VIEW_PERMISSION_USAGE" /><category android:name="android.intent.category.HEALTH_PERMISSIONS" /></intent-filter></activity-alias>', 1)
open(manifest_path, 'w', encoding='utf-8').write(manifest)

gradle = open(gradle_path, 'r', encoding='utf-8').read()
if 'androidx.health.connect:connect-client' not in gradle:
    gradle = gradle.replace('dependencies {', 'dependencies {\n    implementation "androidx.health.connect:connect-client:1.1.0-alpha07"', 1)
open(gradle_path, 'w', encoding='utf-8').write(gradle)

# 建立純 Java 原生橋接：打通小米系統推播通知 + Health Connect 授權頁
os.makedirs(pkg_dir, exist_ok=True)
bridge_java = """package com.shawnhu.tps2027;

import android.Manifest;
import android.app.Activity;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.Context;
import android.content.Intent;
import android.os.Build;
import android.webkit.JavascriptInterface;
import androidx.core.app.ActivityCompat;
import androidx.core.app.NotificationCompat;

public class NativeBridge {
    private final Activity activity;
    private static final String CH_ID = "tps_2027_alerts";

    public NativeBridge(Activity activity) {
        this.activity = activity;
        createChannel();
    }

    private void createChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationChannel ch = new NotificationChannel(CH_ID, "TPS 2027 日程推播", NotificationManager.IMPORTANCE_HIGH);
            NotificationManager nm = (NotificationManager) activity.getSystemService(Context.NOTIFICATION_SERVICE);
            if (nm != null) nm.createNotificationChannel(ch);
        }
    }

    @JavascriptInterface
    public void requestNotificationPermission() {
        if (Build.VERSION.SDK_INT >= 33) {
            ActivityCompat.requestPermissions(activity, new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1001);
        }
    }

    @JavascriptInterface
    public void sendNotification(String title, String body) {
        NotificationManager nm = (NotificationManager) activity.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return;
        NotificationCompat.Builder b = new NotificationCompat.Builder(activity, CH_ID)
            .setSmallIcon(android.R.drawable.ic_dialog_info)
            .setContentTitle(title)
            .setContentText(body)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setAutoCancel(true);
        nm.notify((int) (System.currentTimeMillis() % 100000), b.build());
    }

    @JavascriptInterface
    public void openHealthConnect() {
        try {
            Intent i = new Intent("androidx.health.ACTION_HEALTH_CONNECT_SETTINGS");
            activity.startActivity(i);
        } catch (Exception e) {
            Intent fallback = new Intent("android.settings.SETTINGS");
            activity.startActivity(fallback);
        }
    }
}
"""
open(os.path.join(pkg_dir, 'NativeBridge.java'), 'w', encoding='utf-8').write(bridge_java)

main_act_path = os.path.join(pkg_dir, 'MainActivity.java')
main_act = """package com.shawnhu.tps2027;

import android.os.Bundle;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (this.bridge != null && this.bridge.getWebView() != null) {
            this.bridge.getWebView().addJavascriptInterface(new NativeBridge(this), "AndroidNativeBridge");
        }
    }
}
"""
open(main_act_path, 'w', encoding='utf-8').write(main_act)
print('ANDROID_NATIVE_BRIDGE_V003_OK')
