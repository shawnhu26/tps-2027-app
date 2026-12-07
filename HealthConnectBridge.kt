package com.shawnhu.tps2027

import android.webkit.JavascriptInterface
import android.webkit.WebView
import androidx.activity.ComponentActivity
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.PermissionController
import androidx.health.connect.client.permission.HealthPermission
import androidx.health.connect.client.records.HeartRateRecord
import androidx.health.connect.client.records.SleepSessionRecord
import androidx.health.connect.client.records.StepsRecord
import androidx.health.connect.client.request.ReadRecordsRequest
import androidx.health.connect.client.time.TimeRangeFilter
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import org.json.JSONObject
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter

class HealthConnectBridge(
    private val activity: ComponentActivity,
    private val webView: WebView
) {
    private val client by lazy { HealthConnectClient.getOrCreate(activity) }

    val permissions = setOf(
        HealthPermission.getReadPermission(SleepSessionRecord::class),
        HealthPermission.getReadPermission(StepsRecord::class),
        HealthPermission.getReadPermission(HeartRateRecord::class)
    )

    private val requestPermissions = activity.registerForActivityResult(
        PermissionController.createRequestPermissionResultContract()
    ) { granted ->
        if (granted.containsAll(permissions)) {
            syncToday(LocalDate.now().toString())
        }
    }

    @JavascriptInterface
    fun syncToday(dateStr: String) {
        CoroutineScope(Dispatchers.IO).launch {
            val granted = client.permissionController.getGrantedPermissions()
            if (!granted.containsAll(permissions)) {
                activity.runOnUiThread { requestPermissions.launch(permissions) }
                return@launch
            }
            val zone = ZoneId.systemDefault()
            val date = LocalDate.parse(dateStr)
            val start = date.atStartOfDay(zone).toInstant()
            val end = date.plusDays(1).atStartOfDay(zone).toInstant()
            val sleepStartWindow = date.minusDays(1).atTime(18, 0).atZone(zone).toInstant()

            val stepsResp = client.readRecords(ReadRecordsRequest(StepsRecord::class, TimeRangeFilter.between(start, end)))
            val totalSteps = stepsResp.records.sumOf { it.count }

            val sleepResp = client.readRecords(ReadRecordsRequest(SleepSessionRecord::class, TimeRangeFilter.between(sleepStartWindow, end)))
            var sleepMins = 0L
            var bedtime = "23:20"
            sleepResp.records.lastOrNull()?.let { s ->
                sleepMins = (s.endTime.epochSecond - s.startTime.epochSecond) / 60
                bedtime = s.startTime.atZone(zone).format(DateTimeFormatter.ofPattern("HH:mm"))
            }

            val hrResp = client.readRecords(ReadRecordsRequest(HeartRateRecord::class, TimeRangeFilter.between(start, end)))
            val samples = hrResp.records.flatMap { it.samples }.map { it.beatsPerMinute }
            val avgHr = if (samples.isNotEmpty()) samples.average().toInt() else 0

            val payload = JSONObject().apply {
                put("bedtime", bedtime)
                put("sleepHours", String.format("%.1f", sleepMins / 60.0).toDouble())
                put("steps", totalSteps)
                put("avgHr", avgHr)
            }
            activity.runOnUiThread {
                webView.evaluateJavascript("window.onHealthConnectData(${JSONObject.quote(payload.toString())})", null)
            }
        }
    }
}
