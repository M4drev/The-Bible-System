package org.thebiblesystem.app

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.os.IBinder
import android.os.PowerManager
import androidx.core.app.NotificationCompat

/** Mantém operações solicitadas pelo usuário vivas ao alternar de aplicativo. */
class NativeJobService : Service() {
    private var wakeLock: PowerManager.WakeLock? = null
    override fun onCreate() {
        super.onCreate()
        getSystemService(NotificationManager::class.java).createNotificationChannel(NotificationChannel("processing", "Downloads e cortes", NotificationManager.IMPORTANCE_LOW))
        startForeground(12, NotificationCompat.Builder(this, "processing")
            .setSmallIcon(android.R.drawable.stat_sys_download)
            .setContentTitle("The Bible System")
            .setContentText("Processando mídia. Acompanhe ou cancele pelo aplicativo.")
            .setOngoing(true).build())
        wakeLock = (getSystemService(POWER_SERVICE) as PowerManager).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "thebiblesystem:processing").apply { acquire(6 * 60 * 60 * 1000L) }
    }
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int = START_NOT_STICKY
    override fun onBind(intent: Intent?): IBinder? = null
    override fun onDestroy() { wakeLock?.let { if (it.isHeld) it.release() }; super.onDestroy() }
}
