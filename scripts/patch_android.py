import os, re

root_gradle_path = 'android/build.gradle'
manifest_path = 'android/app/src/main/AndroidManifest.xml'
gradle_path = 'android/app/build.gradle'
vars_path = 'android/variables.gradle'
pkg_dir = 'android/app/src/main/java/com/shawnhu/tps2027'

if os.path.exists(vars_path):
    v = open(vars_path, 'r', encoding='utf-8').read()
    v = re.sub(r'minSdkVersion\s*=\s*\d+', 'minSdkVersion = 26', v)
    open(vars_path, 'w', encoding='utf-8').write(v)

# 1. Root build.gradle 加入 Kotlin 1.9.22 外掛
rg = open(root_gradle_path, 'r', encoding='utf-8').read()
if 'kotlin-gradle-plugin' not in rg:
    rg = rg.replace('dependencies {', 'dependencies {\n        classpath "org.jetbrains.kotlin:kotlin-gradle-plugin:1.9.22"', 1)
open(root_gradle_path, 'w', encoding='utf-8').write(rg)

# 2. AndroidManifest 加入通知、Health Connect (Android 14+) 與定位權限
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

# 3. app/build.gradle 啟用 kotlin-android + Health Connect + Coroutines
gradle = open(gradle_path, 'r', encoding='utf-8').read()
if "kotlin-android" not in gradle:
    gradle = gradle.replace("apply plugin: 'com.android.application'", "apply plugin: 'com.android.application'\napply plugin: 'kotlin-android'", 1)
if "kotlinOptions" not in gradle:
    gradle = gradle.replace("android {", "android {\n    kotlinOptions { jvmTarget = '17' }", 1)
if 'androidx.health.connect:connect-client' not in gradle:
    gradle = gradle.replace('dependencies {', 'dependencies {\n    implementation "androidx.health.connect:connect-client:1.1.0-alpha07"\n    implementation "org.jetbrains.kotlinx:kotlinx-coroutines-android:1.7.3"', 1)
open(gradle_path, 'w', encoding='utf-8').write(gradle)

# 4. 寫入真實讀取 Health Connect 的 Kotlin 模組
os.makedirs(pkg_dir, exist_ok=True)
hc_reader_kt = """package com.shawnhu.tps2027

import android.app.Activity
import android.webkit.WebView
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.records.HeartRateRecord
import androidx.health.connect.client.records.SleepSessionRecord
import androidx.health.connect.client.records.StepsRecord
import androidx.health.connect.client.request.ReadRecordsRequest
import androidx.health.connect.client.time.TimeRangeFilter
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import org.json.JSONObject
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter

object HealthConnectReader {
    @JvmStatic
    fun readAndReturn(activity: Activity, webView: WebView, dateStr: String) {
        CoroutineScope(Dispatchers.IO).launch {
            try {
                val client = HealthConnectClient.getOrCreate(activity)
                val zone = ZoneId.systemDefault()
                val date = try { LocalDate.parse(dateStr) } catch (e: Exception) { LocalDate.now() }
                val start = date.atStartOfDay(zone).toInstant()
                val end = date.plusDays(1).atStartOfDay(zone).toInstant()
                val sleepStart = date.minusDays(1).atTime(12, 0).atZone(zone).toInstant()

                // 1. 官方去重聚合步數（不再把 Fit + Mi Fitness 重複相加）
                val aggSteps = client.aggregate(
                    androidx.health.connect.client.request.AggregateRequest(
                        metrics = setOf(StepsRecord.COUNT_TOTAL),
                        timeRangeFilter = TimeRangeFilter.between(start, end)
                    )
                )
                val totalSteps = aggSteps[StepsRecord.COUNT_TOTAL] ?: 0L

                // 2. 放寬跨夜/中班睡眠窗口並加總所有睡眠段
                val sleepResp = client.readRecords(ReadRecordsRequest(SleepSessionRecord::class, TimeRangeFilter.between(sleepStart, end)))
                val totalSleepMins = sleepResp.records.sumOf { (it.endTime.epochSecond - it.startTime.epochSecond) / 60 }
                val bedtime = sleepResp.records.firstOrNull()?.startTime?.atZone(zone)?.format(DateTimeFormatter.ofPattern("HH:mm")) ?: ""

                // 3. 心率平均
                val hrResp = client.readRecords(ReadRecordsRequest(HeartRateRecord::class, TimeRangeFilter.between(start, end)))
                val samples = hrResp.records.flatMap { it.samples }.map { it.beatsPerMinute }
                val avgHr = if (samples.isNotEmpty()) samples.average().toInt() else 0

                val payload = JSONObject().apply {
                    if (bedtime.isNotEmpty()) put("bedtime", bedtime)
                    if (totalSleepMins > 0) put("sleepHours", String.format("%.1f", totalSleepMins / 60.0).toDouble())
                    put("steps", totalSteps)
                    if (avgHr > 0) put("avgHr", avgHr)
                }
                val dbg = JSONObject.quote("同步完成：步數 ${totalSteps}｜睡眠 ${String.format("%.1f", totalSleepMins / 60.0)}H (${sleepResp.records.size}筆)｜心率 ${avgHr}bpm")
                activity.runOnUiThread {
                    webView.evaluateJavascript("window.onHealthConnectData(${JSONObject.quote(payload.toString())}); showToast($dbg);", null)
                }
            } catch (e: Exception) {
                val msg = JSONObject.quote("Health Connect 讀取失敗：" + (e.message ?: "請確認權限"))
                activity.runOnUiThread { webView.evaluateJavascript("showToast($msg)", null) }
            }
        }
    }
}
"""
open(os.path.join(pkg_dir, 'HealthConnectReader.kt'), 'w', encoding='utf-8').write(hc_reader_kt)

# 5. NativeBridge.java 接上 syncHealthData(dateStr)
bridge_java = """package com.shawnhu.tps2027;

import android.Manifest;
import android.app.Activity;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.Context;
import android.content.Intent;
import android.os.Build;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import androidx.core.app.ActivityCompat;
import androidx.core.app.NotificationCompat;

public class NativeBridge {
    private final Activity activity;
    private final WebView webView;
    private static final String CH_ID = "tps_2027_alerts";

    public NativeBridge(Activity activity, WebView webView) {
        this.activity = activity;
        this.webView = webView;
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
    public void syncHealthData(String dateStr) {
        HealthConnectReader.readAndReturn(activity, webView, dateStr);
    }

    @JavascriptInterface
    public void openHealthConnect() {
        try {
            activity.startActivity(new Intent("androidx.health.ACTION_HEALTH_CONNECT_SETTINGS"));
        } catch (Exception e) {
            activity.startActivity(new Intent("android.settings.SETTINGS"));
        }
    }
}
"""
open(os.path.join(pkg_dir, 'NativeBridge.java'), 'w', encoding='utf-8').write(bridge_java)

main_act = """package com.shawnhu.tps2027;

import android.os.Bundle;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (this.bridge != null && this.bridge.getWebView() != null) {
            this.bridge.getWebView().addJavascriptInterface(new NativeBridge(this, this.bridge.getWebView()), "AndroidNativeBridge");
        }
    }
}
"""
open(os.path.join(pkg_dir, 'MainActivity.java'), 'w', encoding='utf-8').write(main_act)
print('ANDROID_REAL_HC_V007_OK')
