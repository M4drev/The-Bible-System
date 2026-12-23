package org.thebiblesystem.app

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.provider.DocumentsContract
import android.system.Os
import androidx.activity.result.ActivityResult
import androidx.core.content.ContextCompat
import androidx.documentfile.provider.DocumentFile
import app.tauri.annotation.ActivityCallback
import app.tauri.annotation.Command
import app.tauri.annotation.InvokeArg
import app.tauri.annotation.TauriPlugin
import app.tauri.plugin.Channel
import app.tauri.plugin.Invoke
import app.tauri.plugin.JSObject
import app.tauri.plugin.Plugin
import java.io.File
import java.security.MessageDigest
import java.util.concurrent.Executors
import java.util.zip.ZipInputStream
import org.json.JSONObject

@InvokeArg
class FolderArgs { var importExisting: Boolean = false; var events: Channel? = null }
@InvokeArg
class PathArgs { lateinit var path: String; var exportsOnly: Boolean = false }
@InvokeArg
class JobArgs { var active: Boolean = false }

/** Acesso somente a árvores escolhidas no seletor do Android e arquivos privados do app. */
@TauriPlugin
class NativeAccessPlugin(private val activity: Activity) : Plugin(activity) {
    private val worker = Executors.newSingleThreadExecutor()
    private val preferences = activity.getSharedPreferences("storage-grants", 0)
    private val roots = File(activity.filesDir, "Materiais").apply { mkdirs() }
    private val imports = File(activity.cacheDir, "Materiais").apply { mkdirs() }
    private val importCancelled = java.util.concurrent.atomic.AtomicBoolean(false)
    private val transfers = java.util.concurrent.ConcurrentHashMap<String, java.util.concurrent.atomic.AtomicBoolean>()
    private var jobs = 0

    private fun background(invoke: Invoke, task: () -> JSObject) {
        worker.execute {
            try { invoke.resolve(task()) }
            catch (error: Exception) { invoke.reject(error.message ?: "Não foi possível acessar os arquivos.") }
        }
    }

    @Command
    fun environment(invoke: Invoke) = background(invoke) {
        val stamp = activity.assets.open("tbs-runtime.sha256").bufferedReader().use { it.readText().trim() }
        val runtime = File(activity.noBackupFilesDir, "runtime/$stamp")
        if (!File(runtime, ".ready").isFile) {
            runtime.deleteRecursively()
            runtime.mkdirs()
            ZipInputStream(activity.assets.open("tbs-runtime.zip")).use { archive ->
                while (true) {
                    val entry = archive.nextEntry ?: break
                    val file = File(runtime, entry.name)
                    require(file.canonicalPath.startsWith(runtime.canonicalPath + "/")) { "Pacote de ferramentas inválido." }
                    if (entry.isDirectory) file.mkdirs() else {
                        file.parentFile?.mkdirs()
                        file.outputStream().use { archive.copyTo(it, 1024 * 1024) }
                    }
                }
            }
            val links = JSONObject(File(runtime, "runtime-links.json").readText())
            for (name in links.keys()) {
                val link = File(runtime, name)
                val target = links.getString(name)
                require(File(link.parentFile, target).canonicalPath.startsWith(runtime.canonicalPath + "/")) { "Link fora do pacote Android." }
                Os.symlink(target, link.path)
            }
            File(runtime, ".ready").writeText(stamp)
        }
        runtime.parentFile?.listFiles()?.filter { it.isDirectory && it != runtime }?.forEach { it.deleteRecursively() }
        val bin = File(runtime, "bin").apply { mkdirs() }
        for (name in listOf("python", "ffmpeg", "ffprobe", "qjs")) {
            val link = File(bin, name)
            // Uma atualização troca nativeLibraryDir, mesmo quando o runtime é idêntico.
            // File.exists não reconhece links quebrados; sempre renovar estes quatro aliases.
            link.delete()
            Os.symlink(File(activity.applicationInfo.nativeLibraryDir, "lib$name.so").path, link.path)
        }
        val fontConfig = File(runtime, "fonts.conf")
        fontConfig.writeText("""<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><dir>${File(runtime, "fonts").path}</dir><cachedir>${File(activity.cacheDir, "fontconfig").path}</cachedir></fontconfig>""")
        JSObject().put("runtime", runtime.path).put("native", activity.applicationInfo.nativeLibraryDir)
    }

    @Command
    fun pickFolder(invoke: Invoke) {
        if (invoke.parseArgs(FolderArgs::class.java).importExisting) importCancelled.set(false)
        val intent = Intent(Intent.ACTION_OPEN_DOCUMENT_TREE)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION or Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION or Intent.FLAG_GRANT_PREFIX_URI_PERMISSION)
            .putExtra(DocumentsContract.EXTRA_INITIAL_URI, DocumentsContract.buildDocumentUri("com.android.externalstorage.documents", "primary:Download"))
        startActivityForResult(invoke, intent, "folderResult")
    }

    @ActivityCallback
    fun folderResult(invoke: Invoke, result: ActivityResult) {
        if (result.resultCode != Activity.RESULT_OK) { invoke.resolve(JSObject().put("path", JSONObject.NULL)); return }
        val uri = result.data?.data ?: run { invoke.reject("Nenhuma pasta selecionada."); return }
        try {
            val flags = result.data!!.flags and (Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
            activity.contentResolver.takePersistableUriPermission(uri, flags)
            val args = invoke.parseArgs(FolderArgs::class.java)
            background(invoke) {
                val tree = DocumentFile.fromTreeUri(activity, uri) ?: error("Pasta indisponível.")
                require(tree.canRead() && tree.canWrite()) { "Escolha uma pasta com permissão de leitura e gravação." }
                val hash = MessageDigest.getInstance("SHA-256").digest(uri.toString().toByteArray()).joinToString("") { "%02x".format(it) }
                val name = (tree.name ?: "Materiais").replace(Regex("[^\\p{L}\\p{N} ._-]"), "_").take(80)
                val local = if (args.importExisting) File(imports, "$name-${java.util.UUID.randomUUID()}")
                    else File(roots, "$name-${hash.take(16)}")
                local.mkdirs()
                preferences.edit().putString(local.canonicalPath, uri.toString()).putString("name:${local.canonicalPath}", tree.name).apply()
                if (args.importExisting) {
                    // A pasta selecionada deve ser de um único material; mídia é copiada em blocos para disco.
                    try { importTree(tree, local, intArrayOf(5000), 0, args.events) }
                    catch (error: Exception) { local.deleteRecursively(); throw error }
                }
                JSObject().put("path", local.canonicalPath).put("name", tree.name)
            }
        } catch (error: Exception) { invoke.reject(error.message ?: "Não foi possível autorizar a pasta.") }
    }

    private fun importTree(source: DocumentFile, target: File, budget: IntArray, depth: Int, events: Channel?) {
        require(depth <= 12) { "Escolha a pasta de um único material." }
        check(!importCancelled.get()) { "Abertura cancelada." }
        for (entry in source.listFiles()) {
            check(!importCancelled.get()) { "Abertura cancelada." }
            require(--budget[0] >= 0) { "Pasta muito grande. Escolha um único material." }
            val name = entry.name ?: continue
            if (name.startsWith('.') || name.equals("Cortes", true)) continue
            require(name != ".." && '/' !in name && '\\' !in name) { "Nome de arquivo inválido." }
            val output = File(target, name)
            if (entry.isDirectory) { output.mkdirs(); importTree(entry, output, budget, depth + 1, events) }
            else if (name.substringAfterLast('.', "").lowercase() in setOf("mp4", "m4v", "mov", "mkv", "webm", "mp3", "m4a", "opus", "ogg", "wav", "flac", "vtt", "json", "jpg", "jpeg", "png", "webp")) {
                val length = entry.length()
                require(length < target.usableSpace - 64 * 1024 * 1024) { "Espaço insuficiente para abrir o material. Libere espaço no celular." }
                activity.contentResolver.openInputStream(entry.uri)!!.use { input -> output.outputStream().use { sink ->
                    val buffer = ByteArray(1024 * 1024)
                    var copied = 0L
                    var lastPercent = -1
                    while (true) {
                        check(!importCancelled.get()) { "Abertura cancelada." }
                        val count = input.read(buffer)
                        if (count < 0) break
                        sink.write(buffer, 0, count)
                        copied += count
                        val percent = if (length > 0) minOf(100, (copied * 100 / length).toInt()) else 0
                        if (percent != lastPercent) {
                            events?.send(JSObject().put("message", "Copiando $name · $percent%"))
                            lastPercent = percent
                        }
                    }
                } }
            }
        }
    }

    private fun resolveRoot(path: String): Pair<File, DocumentFile> {
        val file = File(path).canonicalFile
        require(file.parentFile == roots.canonicalFile || file.parentFile == imports.canonicalFile) { "Pasta não autorizada pelo seletor do Android." }
        val uri = preferences.getString(file.path, null) ?: error("Selecione novamente a pasta para renovar o acesso.")
        val tree = DocumentFile.fromTreeUri(activity, Uri.parse(uri)) ?: error("Pasta indisponível.")
        require(tree.canWrite()) { "Sem acesso à pasta. Selecione novamente o destino." }
        return file to tree
    }

    @Command
    fun cancelImport(invoke: Invoke) { importCancelled.set(true); invoke.resolve() }

    @Command
    fun preparePublish(invoke: Invoke) {
        val path = invoke.parseArgs(PathArgs::class.java).path
        transfers[path] = java.util.concurrent.atomic.AtomicBoolean(false)
        invoke.resolve()
    }

    @Command
    fun cancelPublish(invoke: Invoke) {
        val path = invoke.parseArgs(PathArgs::class.java).path
        transfers.computeIfAbsent(path) { java.util.concurrent.atomic.AtomicBoolean(false) }.set(true)
        invoke.resolve()
    }

    @Command
    fun publish(invoke: Invoke) = background(invoke) {
        val args = invoke.parseArgs(PathArgs::class.java)
        val (source, target) = resolveRoot(args.path)
        val cancelled = transfers.computeIfAbsent(source.path) { java.util.concurrent.atomic.AtomicBoolean(false) }
        try {
            if (args.exportsOnly) {
                val cuts = File(source, "Cortes")
                require(cuts.isDirectory && cuts.canonicalFile == cuts.absoluteFile) { "A pasta do corte não está disponível." }
                val directory = target.findFile("Cortes") ?: target.createDirectory("Cortes") ?: error("Não foi possível criar a pasta Cortes.")
                require(directory.isDirectory) { "Já existe um arquivo chamado Cortes no destino." }
                publishTree(cuts, directory, 0, cancelled)
            } else publishTree(source, target, 0, cancelled)
        }
        finally { transfers.remove(source.path, cancelled) }
        JSObject().put("name", target.name)
    }

    private fun publishTree(source: File, target: DocumentFile, depth: Int, cancelled: java.util.concurrent.atomic.AtomicBoolean) {
        require(depth <= 16) { "Estrutura de material inválida." }
        check(!cancelled.get()) { "Cópia cancelada; arquivos já finalizados foram preservados." }
        for (file in source.listFiles().orEmpty().sortedBy { it.name == "manifest.json" }) {
            check(!cancelled.get()) { "Cópia cancelada; arquivos já finalizados foram preservados." }
            if (file.name.startsWith('.') || file.name.endsWith(".part") || file.name.endsWith(".ytdl") || file.canonicalFile != file.absoluteFile) continue
            val existing = target.findFile(file.name)
            if (file.isDirectory) {
                val directory = existing ?: target.createDirectory(file.name) ?: error("Não foi possível criar ${file.name}.")
                require(directory.isDirectory) { "Já existe um arquivo com o nome da pasta ${file.name}." }
                publishTree(file, directory, depth + 1, cancelled)
            } else {
                // Revisões e cortes têm nomes únicos. Nunca substituir um arquivo que o usuário já possui.
                if (existing != null) {
                    require(existing.isFile && existing.length() == file.length()) { "Já existe um arquivo diferente chamado ${file.name}. Os arquivos anteriores foram preservados." }
                    continue
                }
                val mime = when (file.extension.lowercase()) {
                    "vtt" -> "text/vtt"
                    "json" -> "application/json"
                    "mkv" -> "video/x-matroska"
                    else -> android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(file.extension.lowercase()) ?: "application/octet-stream"
                }
                val output = target.createFile(mime, file.name) ?: error("Não foi possível salvar ${file.name}.")
                try {
                    activity.contentResolver.openOutputStream(output.uri, "w")!!.use { sink -> file.inputStream().use { input ->
                        val buffer = ByteArray(1024 * 1024)
                        while (true) {
                            check(!cancelled.get()) { "Cópia cancelada; arquivos já finalizados foram preservados." }
                            val count = input.read(buffer)
                            if (count < 0) break
                            sink.write(buffer, 0, count)
                        }
                    } }
                } catch (error: Exception) { output.delete(); throw error }
            }
        }
    }

    @Command
    fun label(invoke: Invoke) {
        try {
            val (_, tree) = resolveRoot(invoke.parseArgs(PathArgs::class.java).path)
            invoke.resolve(JSObject().put("name", tree.name))
        } catch (error: Exception) { invoke.reject(error.message ?: "Pasta não autorizada.") }
    }

    @Command
    fun showExports(invoke: Invoke) {
        try {
            val (_, tree) = resolveRoot(invoke.parseArgs(PathArgs::class.java).path)
            val target = tree.findFile("Cortes") ?: error("Exporte um corte antes de abrir a pasta.")
            val intent = Intent(Intent.ACTION_VIEW).setDataAndType(target.uri, DocumentsContract.Document.MIME_TYPE_DIR).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            if (intent.resolveActivity(activity.packageManager) != null) activity.startActivity(intent)
            else activity.startActivity(Intent(Intent.ACTION_OPEN_DOCUMENT).setType("video/mp4").addCategory(Intent.CATEGORY_OPENABLE).putExtra(DocumentsContract.EXTRA_INITIAL_URI, target.uri))
            invoke.resolve()
        } catch (error: Exception) { invoke.reject(error.message ?: "Não foi possível abrir os cortes.") }
    }

    @Command
    fun job(invoke: Invoke) {
        val active = invoke.parseArgs(JobArgs::class.java).active
        jobs = if (active) jobs + 1 else maxOf(0, jobs - 1)
        if (jobs > 0) ContextCompat.startForegroundService(activity, Intent(activity, NativeJobService::class.java))
        else activity.stopService(Intent(activity, NativeJobService::class.java))
        invoke.resolve()
    }
}
