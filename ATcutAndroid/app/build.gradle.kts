plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.plugin.compose")
}

android {
    namespace = "app.atcut.editor"
    compileSdk = 36
    defaultConfig {
        applicationId = "app.atcut.editor"
        minSdk = 29
        targetSdk = 36
        versionCode = 4
        versionName = "0.4"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        // Phones (and x86_64 for the test emulator): the person finder brings native code.
        // -PatcutAbi=arm64-v8a makes the lighter APK for today's phones.
        ndk { abiFilters += (findProperty("atcutAbi") as String?)?.split(",") ?: listOf("arm64-v8a", "armeabi-v7a", "x86_64") }
    }
    buildTypes {
        // What people install: optimised, so scrolling and dragging stay smooth. Signed with the test key for now.
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            signingConfig = signingConfigs.getByName("debug")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    buildFeatures { compose = true }
}

dependencies {
    val media3 = "1.11.2"
    implementation("androidx.media3:media3-common:$media3")
    implementation("androidx.media3:media3-exoplayer:$media3")
    implementation("androidx.media3:media3-effect:$media3")
    implementation("androidx.media3:media3-transformer:$media3")
    implementation(platform("androidx.compose:compose-bom:2026.05.00"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.activity:activity-compose:1.9.0")
    implementation("androidx.activity:activity-ktx:1.9.0")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:2.8.7")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")
    // Finds the person in a picture, on the phone; the model is inside the library.
    implementation("com.google.mlkit:segmentation-selfie:16.0.0-beta6")
    // Runs the on-device reading voices (the computer build of the same library is used by the tests).
    implementation("com.microsoft.onnxruntime:onnxruntime-android:1.23.2")
    testImplementation("com.microsoft.onnxruntime:onnxruntime:1.23.2")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
    androidTestImplementation("androidx.test:core:1.6.1")
    androidTestImplementation("androidx.test:runner:1.6.2")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
    androidTestImplementation(platform("androidx.compose:compose-bom:2026.05.00"))
    androidTestImplementation("androidx.compose.ui:ui-test-junit4")
    debugImplementation("androidx.compose.ui:ui-test-manifest")
}

// Tests on the computer use the desktop ONNX Runtime and the pronunciation library built for this computer.
configurations.matching { it.name.contains("UnitTest") }.configureEach { exclude(group = "com.microsoft.onnxruntime", module = "onnxruntime-android") }
tasks.withType<Test>().configureEach { systemProperty("java.library.path", rootProject.file("native/g2p/target/release").absolutePath) }
