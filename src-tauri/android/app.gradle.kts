// Arquivo versionado aplicado ao projeto Android gerado pelo Tauri.
configure<com.android.build.api.dsl.ApplicationExtension> {
    packaging { jniLibs.useLegacyPackaging = true }
    buildTypes.getByName("debug") {
        applicationIdSuffix = ".preview"
        signingConfig = signingConfigs.getByName("debug").apply {
            storeFile = file("../../../target/android-tools/android-user/debug.keystore")
        }
    }
}
dependencies {
    add("implementation", "androidx.documentfile:documentfile:1.1.0")
}
